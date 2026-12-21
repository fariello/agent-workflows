"""Multi-model research fan-out and synthesis runner (`aw research run` & `aw research roster`).

Aligned with reviewed spec `37jip-mej96` (`aw synth`): runs N independent researchers (often
across different hosts: `oc`, `agy`, `kiro`, `codex`) in parallel isolated worktrees with explicit
web-access posture reporting, publishes each candidate report as a conforming `.aw/records/research/`
sibling via `research_cmd` owner machinery, and runs a chosen synthesizer model to produce the
final `reconciliation-report` sibling citing each candidate's minted `id6`.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import contextlib
from dataclasses import asdict, dataclass
from datetime import date, datetime, timezone
import io
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import threading
import time
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

from agent_workflows import artifact_core as _core
from agent_workflows import artifact_meta as _meta
from agent_workflows import config as _config
from agent_workflows import prompt_run as _prompt_run
from agent_workflows import research_cmd as _research_cmd
from agent_workflows import research_contract as _rc
from agent_workflows import run_dispatch as _run_dispatch
from agent_workflows import runner_profiles as _runner_profiles
from agent_workflows import worktree_lease as _worktree_lease
from agent_workflows.project_context import resolve_verb_repo_root
from agent_workflows.term import Term

KNOWN_HOST_TOKENS = frozenset(
    {
        "oc",
        "opencode",
        "agy",
        "antigravity",
        "kiro",
        "kiro-cli",
        "codex",
        "openai-codex",
    }
)
OUTBOX_REL_DIR = ".aw-research-outbox"
INPUTS_REL_DIR = ".aw-research-inputs"
MAX_INLINE_BRIEF_BYTES = 16_384
ROSTERS_FILENAME = "research-rosters.json"
DEFAULT_CONCURRENCY = 3
MAX_CONCURRENCY = 8

_LABEL_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_-]{0,31}$")
_ROSTER_NAME_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_-]{0,39}$")


@dataclass(frozen=True)
class ParticipantSpec:
    """Resolved launch specification for one researcher or synthesizer."""

    label: str
    raw_spec: str
    runner: str  # canonical: "oc" | "agy" | "kiro" | "codex"
    model: Optional[str]
    effort: Optional[str]
    profile_name: Optional[str]
    model_token: str  # research-contract valid [a-z0-9-]+ token


@dataclass(frozen=True)
class WebAccessPosture:
    """Honest per-participant web-access assessment."""

    status: str  # "host-managed" | "blocked" | "disabled"
    detail: str


@dataclass(frozen=True)
class ResolvedBrief:
    """Frozen input brief for a research run."""

    text: str
    source_label: str
    slug: str
    summary: str
    existing_research_id6: Optional[str] = None
    existing_research_path: Optional[Path] = None
    existing_set_id: Optional[str] = None
    existing_date: Optional[str] = None


@dataclass(frozen=True)
class ParticipantResult:
    """Outcome of one researcher or synthesizer turn."""

    spec: ParticipantSpec
    ok: bool
    exit_code: int
    report_text: str
    elapsed_seconds: float
    web_access: WebAccessPosture
    source: str  # "outbox" | "stdout" | "none"
    error: Optional[str] = None


@dataclass(frozen=True)
class PublishedRecord:
    """One tracked `.aw/records/research/` record created during the run."""

    role: str  # "prompt" | "candidate" | "synthesis"
    label: str
    id6: str
    rel_path: str
    meta_rel_path: str
    model_token: Optional[str]
    runner: Optional[str] = None
    model: Optional[str] = None


# --------------------------------------------------------------------------------------
# Roster persistence (<config_dir>/research-rosters.json)
# --------------------------------------------------------------------------------------


def rosters_path() -> Path:
    return _config.config_dir() / ROSTERS_FILENAME


def load_rosters() -> Dict[str, Dict[str, Any]]:
    path = rosters_path()
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"malformed {ROSTERS_FILENAME} at {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"{ROSTERS_FILENAME} root must be a JSON object")
    rosters = data.get("rosters", data)
    if not isinstance(rosters, dict):
        raise ValueError(f"{ROSTERS_FILENAME} 'rosters' must be a JSON object")
    return {str(k): dict(v) for k, v in rosters.items() if isinstance(v, dict)}


def save_rosters(rosters: Dict[str, Dict[str, Any]]) -> Path:
    path = rosters_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {"version": 1, "rosters": dict(sorted(rosters.items()))}
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    os.replace(tmp, path)
    return path


# --------------------------------------------------------------------------------------
# Participant spec parsing and web-access assessment
# --------------------------------------------------------------------------------------


def _sanitize_model_token(raw: str, fallback: str = "model") -> str:
    """Turn a model identifier or profile label into a valid `[a-z0-9-]+` research model token."""
    text = (raw or "").strip().lower()
    if "/" in text:
        text = text.rsplit("/", 1)[-1]
    token = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    if len(token) > 32:
        token = token[:32].rstrip("-")
    if not token or not re.match(r"^[a-z0-9-]+$", token):
        return fallback
    return token


def expand_spec_tokens(raw_values: Optional[Sequence[str]]) -> List[str]:
    """Expand repeatable and/or comma-separated `--with` values into ordered spec strings."""
    out: List[str] = []
    for item in raw_values or []:
        if item is None:
            continue
        for part in str(item).split(","):
            tok = part.strip()
            if tok:
                out.append(tok)
    return out


def parse_participant_spec(
    raw_spec: str,
    cfg: _runner_profiles.ProfileConfig,
    *,
    default_label: Optional[str] = None,
) -> ParticipantSpec:
    """Parse `<[label=]profile|host:model[@effort]|host>` into a resolved ParticipantSpec."""
    spec = (raw_spec or "").strip()
    if not spec:
        raise ValueError("empty participant specification")

    explicit_label: Optional[str] = None
    target = spec
    if "=" in spec:
        lhs, rhs = spec.split("=", 1)
        lhs = lhs.strip()
        rhs = rhs.strip()
        if not lhs or not _LABEL_RE.match(lhs):
            raise ValueError(
                f"invalid participant label {lhs!r} in {raw_spec!r}; "
                "labels must match [a-zA-Z0-9][a-zA-Z0-9_-]{0,31}"
            )
        if not rhs:
            raise ValueError(f"missing participant target after '=' in {raw_spec!r}")
        explicit_label = lhs
        target = rhs

    # Case 1: explicit `host:model[@effort]`
    if ":" in target:
        host_part, model_part = target.split(":", 1)
        host_low = host_part.strip().lower()
        if host_low not in KNOWN_HOST_TOKENS:
            raise ValueError(
                f"unknown runner host {host_part!r} in {raw_spec!r} "
                "(expected oc, opencode, agy, antigravity, kiro, kiro-cli, codex, or openai-codex)"
            )
        canonical_runner = _runner_profiles.canonical_runner(host_low)
        model_raw = model_part.strip()
        effort: Optional[str] = None
        if "@" in model_raw:
            model_raw, effort_raw = model_raw.rsplit("@", 1)
            model_raw = model_raw.strip()
            effort = effort_raw.strip() or None
        if not model_raw:
            raise ValueError(f"missing model after '{host_part}:' in {raw_spec!r}")
        token = _sanitize_model_token(
            f"{model_raw}-{effort}" if effort else model_raw,
            fallback=canonical_runner,
        )
        label = explicit_label or default_label or token
        return ParticipantSpec(
            label=label,
            raw_spec=raw_spec,
            runner=canonical_runner,
            model=model_raw,
            effort=effort,
            profile_name=None,
            model_token=token,
        )

    # Case 2: saved profile name in runner-profiles.json
    if target in cfg.profiles:
        prof = cfg.get(target)
        canonical_runner = _runner_profiles.canonical_runner(prof.runner)
        effort = prof.effort or prof.variant
        token = _sanitize_model_token(target, fallback=canonical_runner)
        label = explicit_label or default_label or target
        return ParticipantSpec(
            label=label,
            raw_spec=raw_spec,
            runner=canonical_runner,
            model=prof.model,
            effort=effort,
            profile_name=target,
            model_token=token,
        )

    # Case 3: bare runner host name (`oc`, `agy`, `kiro`, `codex`)
    target_low = target.lower()
    if target_low in KNOWN_HOST_TOKENS:
        canonical_runner = _runner_profiles.canonical_runner(target_low)
        label = explicit_label or default_label or canonical_runner
        return ParticipantSpec(
            label=label,
            raw_spec=raw_spec,
            runner=canonical_runner,
            model=None,
            effort=None,
            profile_name=None,
            model_token=canonical_runner,
        )

    known_profiles = sorted(cfg.profiles.keys())
    prof_hint = (
        f" Saved profiles: {', '.join(known_profiles)}."
        if known_profiles
        else " No saved profiles in runner-profiles.json."
    )
    raise ValueError(
        f"unknown participant {raw_spec!r}: expected a saved profile name, "
        f"<host>:<model>[@effort] (host in oc|agy|kiro|codex), or a bare host name.{prof_hint}"
    )


def deduplicate_participants(specs: Sequence[ParticipantSpec]) -> List[ParticipantSpec]:
    """Ensure unique labels and unique research model tokens across a roster."""
    seen_labels: Dict[str, int] = {}
    seen_tokens: Dict[str, int] = {}
    out: List[ParticipantSpec] = []
    for sp in specs:
        lbl = sp.label
        if lbl in seen_labels:
            seen_labels[lbl] += 1
            lbl = f"{lbl}-{seen_labels[lbl]}"
        else:
            seen_labels[lbl] = 1

        tok = sp.model_token
        if tok in seen_tokens:
            seen_tokens[tok] += 1
            tok = f"{tok}-{seen_tokens[tok]}"
        else:
            seen_tokens[tok] = 1

        out.append(
            ParticipantSpec(
                label=lbl,
                raw_spec=sp.raw_spec,
                runner=sp.runner,
                model=sp.model,
                effort=sp.effort,
                profile_name=sp.profile_name,
                model_token=tok,
            )
        )
    return out


def assess_web_access(
    runner: str,
    *,
    sandbox: bool = False,
    no_web: bool = False,
) -> WebAccessPosture:
    """Honestly classify expected web-search capability for a runner posture."""
    if no_web:
        return WebAccessPosture(
            status="disabled",
            detail="web search disabled by --no-web (repository-only research)",
        )
    canonical = _runner_profiles.canonical_runner(runner)
    if canonical == "kiro" and sandbox:
        return WebAccessPosture(
            status="blocked",
            detail="kiro --sandbox restricts network access; web search is unavailable",
        )
    if canonical == "agy":
        return WebAccessPosture(
            status="host-managed",
            detail="agy provides built-in web search when host network is enabled",
        )
    if canonical == "oc":
        return WebAccessPosture(
            status="host-managed",
            detail="opencode web search depends on enabled web/MCP tools in your OpenCode config",
        )
    if canonical == "kiro":
        return WebAccessPosture(
            status="host-managed",
            detail="kiro web search depends on enabled tools/MCP in your Kiro agent config",
        )
    if canonical == "codex":
        return WebAccessPosture(
            status="host-managed",
            detail=(
                "codex web search depends on web_search configuration and is unavailable "
                "when network access is restricted by sandbox mode"
            ),
        )
    return WebAccessPosture(
        status="host-managed",
        detail=f"{canonical} web access is host-managed and not directly verified by aw",
    )


# --------------------------------------------------------------------------------------
# Brief / prompt resolution
# --------------------------------------------------------------------------------------


def _derive_slug_and_summary(
    text: str, explicit_slug: Optional[str], explicit_summary: Optional[str]
) -> Tuple[str, str]:
    first_heading = ""
    first_line = ""
    for line in (text or "").splitlines():
        s = line.strip()
        if not s:
            continue
        if not first_line:
            first_line = s
        if s.startswith("#"):
            first_heading = s.lstrip("#").strip()
            break
    basis = first_heading or first_line or "research-topic"
    slug_raw = explicit_slug or basis
    slug = _rc.kebab(slug_raw)
    if len(slug) > 48:
        slug = slug[:48].rstrip("-")
    if not slug:
        slug = "research-topic"
    summary = (explicit_summary or basis).replace("\n", " ").strip()
    if len(summary) > 140:
        summary = summary[:137].rstrip() + "..."
    return slug, summary


def _find_existing_research_record(
    repo_root: Path, selector: str
) -> Optional[Tuple[str, Path, _rc.ResearchName]]:
    """Resolve `selector` to an existing `.aw/records/research/` doc, or None."""
    research_root = _rc.resolve_research_root(repo_root)
    if not research_root.is_dir():
        return None
    sel = selector.strip()
    norm_id = _core.normalize_artifact_id_lookup(sel)
    sel_path_cands = [Path(sel)]
    if not Path(sel).is_absolute():
        sel_path_cands.append(repo_root / sel)
    resolved_cands: set[Path] = set()
    for c in sel_path_cands:
        with contextlib.suppress(OSError):
            if c.is_file():
                resolved_cands.add(c.resolve())

    matches: List[Tuple[str, Path, _rc.ResearchName]] = []
    for p in sorted(research_root.rglob("*.md")):
        if _rc.companion_owner_stem(p, research_root) is not None:
            continue
        parsed, _err = _rc.parse_name(p.name)
        if parsed is None:
            continue
        p_res = p.resolve()
        if (
            p_res in resolved_cands
            or (norm_id is not None and parsed.id6 == norm_id)
            or p.name == sel
        ):
            matches.append((parsed.id6, p_res, parsed))
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        raise ValueError(
            f"ambiguous research selector {selector!r}: matched {', '.join(m[0] for m in matches)}"
        )
    return None


def resolve_research_brief(
    repo_root: Path,
    *,
    target: Optional[str],
    file_arg: Optional[str],
    text_arg: Optional[str],
    explicit_slug: Optional[str],
    explicit_summary: Optional[str],
) -> ResolvedBrief:
    """Resolve the input brief from a research-prompt, staged prompt, file, stdin, or --text."""
    provided = sum(
        1 for v in (target, file_arg, text_arg) if v is not None and str(v) != ""
    )
    if provided == 0:
        raise ValueError(
            "specify a research prompt id6/path, staged prompt id6, brief file, '-', or --text"
        )
    if provided > 1:
        raise ValueError(
            "pass only one brief source (positional target, --file, or --text)"
        )

    if text_arg is not None:
        clean = _prompt_run.strip_prompt_record_headers(str(text_arg)).strip()
        if not clean:
            raise ValueError("--text is empty")
        slug, summary = _derive_slug_and_summary(clean, explicit_slug, explicit_summary)
        return ResolvedBrief(
            text=clean, source_label="inline (--text)", slug=slug, summary=summary
        )

    if file_arg is not None:
        fp = Path(str(file_arg))
        fp = (repo_root / fp).resolve() if not fp.is_absolute() else fp.resolve()
        if not fp.is_file():
            raise ValueError(f"brief file not found: {file_arg}")
        existing_res = _find_existing_research_record(repo_root, str(fp))
        clean = _prompt_run.strip_prompt_record_headers(
            fp.read_text(encoding="utf-8")
        ).strip()
        if not clean:
            raise ValueError(f"brief file is empty: {file_arg}")
        if existing_res is not None:
            id6, res_path, parsed = existing_res
            slug, summary = _derive_slug_and_summary(
                clean, explicit_slug or parsed.slug, explicit_summary
            )
            return ResolvedBrief(
                text=clean,
                source_label=f"research {id6} ({res_path.name})",
                slug=slug,
                summary=summary,
                existing_research_id6=id6,
                existing_research_path=res_path,
                existing_set_id=parsed.set_id,
                existing_date=parsed.date,
            )
        slug, summary = _derive_slug_and_summary(clean, explicit_slug, explicit_summary)
        return ResolvedBrief(
            text=clean, source_label=str(file_arg), slug=slug, summary=summary
        )

    assert target is not None
    sel = str(target).strip()
    if sel == "-":
        clean = _prompt_run.strip_prompt_record_headers(sys.stdin.read()).strip()
        if not clean:
            raise ValueError("stdin brief is empty")
        slug, summary = _derive_slug_and_summary(clean, explicit_slug, explicit_summary)
        return ResolvedBrief(
            text=clean, source_label="stdin (-)", slug=slug, summary=summary
        )

    # 1. Existing research record in `.aw/records/research/`
    existing_res = _find_existing_research_record(repo_root, sel)
    if existing_res is not None:
        id6, res_path, parsed = existing_res
        clean = _prompt_run.strip_prompt_record_headers(
            res_path.read_text(encoding="utf-8")
        ).strip()
        if not clean:
            raise ValueError(
                f"research prompt {id6} ({res_path.name}) has an empty body"
            )
        slug, summary = _derive_slug_and_summary(
            clean, explicit_slug or parsed.slug, explicit_summary
        )
        return ResolvedBrief(
            text=clean,
            source_label=f"research {id6} ({res_path.name})",
            slug=slug,
            summary=summary,
            existing_research_id6=id6,
            existing_research_path=res_path,
            existing_set_id=parsed.set_id,
            existing_date=parsed.date,
        )

    # 2. Existing staged prompt in `.aw/records/prompts/`
    tracked_prompt = _prompt_run.resolve_tracked_prompt(repo_root, sel)
    if tracked_prompt is not None:
        clean = _prompt_run.strip_prompt_record_headers(
            tracked_prompt.path.read_text(encoding="utf-8")
        ).strip()
        if not clean:
            raise ValueError(f"staged prompt {tracked_prompt.id6} has an empty body")
        slug, summary = _derive_slug_and_summary(
            clean, explicit_slug or tracked_prompt.summary, explicit_summary
        )
        return ResolvedBrief(
            text=clean,
            source_label=f"prompt {tracked_prompt.id6} ({tracked_prompt.rel_path})",
            slug=slug,
            summary=summary,
        )

    # 3. Arbitrary file path
    fp = Path(sel)
    fp = (repo_root / fp).resolve() if not fp.is_absolute() else fp.resolve()
    if fp.is_file():
        clean = _prompt_run.strip_prompt_record_headers(
            fp.read_text(encoding="utf-8")
        ).strip()
        if not clean:
            raise ValueError(f"brief file is empty: {sel}")
        slug, summary = _derive_slug_and_summary(clean, explicit_slug, explicit_summary)
        return ResolvedBrief(text=clean, source_label=sel, slug=slug, summary=summary)

    raise ValueError(
        f"no research record, staged prompt, or file matched {sel!r}. "
        "Pass a research/prompt id6, a file path, --file <path>, --text \"...\", or '-'."
    )


# --------------------------------------------------------------------------------------
# Prompt rendering for researchers and synthesizer
# --------------------------------------------------------------------------------------


def render_researcher_prompt(
    *,
    brief: ResolvedBrief,
    participant: ParticipantSpec,
    outbox_rel_path: str,
    as_of: str,
    web_posture: WebAccessPosture,
    no_web: bool,
    brief_input_path: Optional[str] = None,
) -> str:
    web_rules = (
        "- Web search is DISABLED (`--no-web`). Rely only on the local repository and clearly "
        "mark any external facts as `[unverified - no web access]`."
        if no_web
        else (
            "- Use your web search / documentation lookup tools whenever up-to-date external facts, "
            "releases, benchmarks, or specifications matter. Cite concrete URLs and publication/access "
            "dates for every external claim.\n"
            "- If web search is unavailable or fails in this environment, do NOT fabricate URLs or "
            "pretend you checked live sources; explicitly mark unverified claims as "
            "`[unverified - no web access]`."
        )
    )
    brief_section = (
        f"Read the complete originating research brief from `{brief_input_path}` "
        "(relative to your current working directory).\n"
        if brief_input_path
        else f"{brief.text}\n"
    )
    return (
        f"# Independent Research Assignment ({participant.label})\n\n"
        f"- Date (UTC): {as_of}\n"
        f"- Runner / Model: `{participant.runner}` / `{participant.model or 'host-default'}`"
        + (f" (effort/variant: `{participant.effort}`)" if participant.effort else "")
        + f"\n- Web-access posture: `{web_posture.status}` ({web_posture.detail})\n"
        f"- Output path (REQUIRED): `{outbox_rel_path}`\n\n"
        "## Instructions\n"
        "1. Conduct thorough, independent research on the brief below.\n"
        f"{web_rules}\n"
        "3. Distinguish verified facts (with file paths or URLs) from inferences or open uncertainties.\n"
        "4. Write your complete markdown report to the exact repo-relative path "
        f"`{outbox_rel_path}` (create parent directories if needed). Do NOT edit tracked repository "
        "files, do NOT run `git commit`, and do NOT push.\n"
        "5. Include sections for: Executive Summary, Detailed Findings, Trade-offs & Risks, "
        "Open Questions / Unverified Claims, and Sources & References.\n\n"
        "---\n\n"
        "## Research Brief\n\n"
        f"{brief_section}"
    )


def _build_researcher_inputs(
    brief: ResolvedBrief,
) -> Tuple[Dict[str, str], Optional[str]]:
    """Materialize an oversized research brief to a worktree-local input file."""
    if len(brief.text.encode("utf-8")) <= MAX_INLINE_BRIEF_BYTES:
        return {}, None
    rel_brief = f"{INPUTS_REL_DIR}/brief.md"
    return {rel_brief: brief.text.rstrip("\n") + "\n"}, rel_brief


def _build_synthesizer_inputs(
    brief: ResolvedBrief,
    candidates: Sequence[Tuple[ParticipantResult, PublishedRecord]],
) -> Tuple[Dict[str, str], Dict[str, str], Optional[str]]:
    """Materialize every candidate report (and oversized brief) as worktree-local input files.

    Returns ``(input_files, candidate_input_paths, brief_input_path)`` where ``input_files``
    maps worktree-relative paths under ``.aw-research-inputs/`` to markdown text, and
    ``candidate_input_paths`` maps each candidate's ``id6`` to its worktree-relative file path.
    """
    input_files: Dict[str, str] = {}
    candidate_input_paths: Dict[str, str] = {}
    used_rel_paths: set[str] = set()

    brief_input_path: Optional[str] = None
    if len(brief.text.encode("utf-8")) > MAX_INLINE_BRIEF_BYTES:
        brief_input_path = f"{INPUTS_REL_DIR}/brief.md"
        input_files[brief_input_path] = brief.text.rstrip("\n") + "\n"
        used_rel_paths.add(brief_input_path)

    for idx, (res, pub) in enumerate(candidates, start=1):
        safe_label = _rc.kebab(res.spec.label) or f"candidate-{idx}"
        safe_id6 = _rc.kebab(pub.id6) or f"cand{idx:02d}"
        rel_path = f"{INPUTS_REL_DIR}/{safe_id6}-{safe_label}.md"
        if rel_path in used_rel_paths:
            rel_path = f"{INPUTS_REL_DIR}/{safe_id6}-{safe_label}-{idx}.md"
        used_rel_paths.add(rel_path)

        effort_part = f", effort: `{res.spec.effort}`" if res.spec.effort else ""
        header = (
            f"# Candidate `{res.spec.label}` (id6: `{pub.id6}`, runner: `{res.spec.runner}`, "
            f"model: `{res.spec.model or 'host-default'}`{effort_part}, "
            f"web: `{res.web_access.status}`)\n\n"
        )
        input_files[rel_path] = header + res.report_text.strip() + "\n"
        candidate_input_paths[pub.id6] = rel_path

    return input_files, candidate_input_paths, brief_input_path


def render_synthesizer_prompt(
    *,
    brief: ResolvedBrief,
    synthesizer: ParticipantSpec,
    candidates: Sequence[Tuple[ParticipantResult, PublishedRecord]],
    failed: Sequence[ParticipantResult],
    outbox_rel_path: str,
    as_of: str,
    candidate_input_paths: Optional[Mapping[str, str]] = None,
    brief_input_path: Optional[str] = None,
) -> str:
    use_file_inputs = candidate_input_paths is not None
    step1 = (
        "1. Read EVERY candidate report file listed under `## Candidate Reports` from disk "
        "(all paths are relative to your current working directory) and synthesize them into ONE "
        "authoritative reconciliation report. Do not rely on metadata alone."
        if use_file_inputs
        else "1. Synthesize the independent candidate research reports below into ONE authoritative reconciliation report."
    )
    brief_block = (
        f"Read the complete originating research brief from `{brief_input_path}` "
        "(relative to your current working directory)."
        if brief_input_path
        else brief.text
    )
    sections = [
        f"# Research Synthesis Assignment ({synthesizer.label})",
        "",
        f"- Date (UTC): {as_of}",
        f"- Synthesizer: `{synthesizer.runner}` / `{synthesizer.model or 'host-default'}`"
        + (f" (effort/variant: `{synthesizer.effort}`)" if synthesizer.effort else ""),
        f"- Output path (REQUIRED): `{outbox_rel_path}`",
        "",
        "## Instructions",
        step1,
        "2. Do NOT decide by majority vote; weigh the quality of evidence, citations, and concrete verification.",
        "3. Cite candidate records by their exact `id6` whenever attributing a claim, conflict, or unique insight.",
        "4. Include these required sections:",
        "   - `## Executive Summary`",
        "   - `## Candidate Comparison Matrix` (table comparing candidates across key dimensions and evidence quality)",
        "   - `## Points of Agreement`",
        "   - `## Conflicts, Gaps, and Trade-offs` (resolve where evidence is decisive; flag genuinely open decisions)",
        "   - `## Evidence & Citation Audit` (verified URLs/repo paths vs. `[unverified]` claims)",
        "   - `## Recommendation & Next Steps`",
        f"5. Write the complete markdown synthesis to `{outbox_rel_path}`. Do NOT edit other repository files or commit.",
        "",
        "---",
        "",
        "## Originating Research Brief",
        "",
        brief_block,
        "",
    ]
    if failed:
        sections.append("## Failed / Missing Participants")
        sections.append("")
        for fr in failed:
            sections.append(
                f"- `{fr.spec.label}` (`{fr.spec.runner}` / `{fr.spec.model or 'host-default'}`): "
                f"FAILED (exit {fr.exit_code}): {fr.error or 'no report produced'}"
            )
        sections.append("")

    if use_file_inputs:
        assert candidate_input_paths is not None
        sections.extend(
            [
                "---",
                "",
                "## Candidate Reports (read each file from disk)",
                "",
            ]
        )
        for res, pub in candidates:
            rel_in = candidate_input_paths.get(pub.id6, pub.rel_path)
            body_text = res.report_text.strip()
            byte_count = len(body_text.encode("utf-8"))
            line_count = len(body_text.splitlines()) if body_text else 0
            effort_part = f", effort: `{res.spec.effort}`" if res.spec.effort else ""
            sections.extend(
                [
                    f"- Candidate `{res.spec.label}` (id6: `{pub.id6}`, runner: `{res.spec.runner}`, "
                    f"model: `{res.spec.model or 'host-default'}`{effort_part}, "
                    f"web: `{res.web_access.status}`, size: {byte_count} bytes / {line_count} lines)",
                    f"  - File: `{rel_in}`",
                ]
            )
        sections.append("")
    else:
        for res, pub in candidates:
            sections.extend(
                [
                    "---",
                    "",
                    f"## Candidate `{res.spec.label}` (id6: `{pub.id6}`, runner: `{res.spec.runner}`, "
                    f"model: `{res.spec.model or 'host-default'}`, web: `{res.web_access.status}`)",
                    "",
                    res.report_text.strip(),
                    "",
                ]
            )
    return "\n".join(sections) + "\n"


# --------------------------------------------------------------------------------------
# Turn execution in isolated worktrees
# --------------------------------------------------------------------------------------


def _default_host_turn_runner(
    *,
    participant: ParticipantSpec,
    work_dir: Path,
    prompt_file: Path,
    profile_cfg: _runner_profiles.ProfileConfig,
    args: argparse.Namespace,
) -> Tuple[int, str]:
    """Launch one headless prompt turn via the participant's host `main_prompt`."""
    adapter_fn = _prompt_run._prompt_adapter_for(participant.runner)
    ns = argparse.Namespace(
        model=participant.model if participant.profile_name is None else None,
        variant=participant.effort if participant.profile_name is None else None,
        effort=participant.effort if participant.profile_name is None else None,
        sandbox=bool(getattr(args, "sandbox", False)),
        isolate_worktree=False,  # research_run owns the isolated worktree per participant
        add_dir=list(getattr(args, "add_dir", None) or []),
        audit=False,
        verify_only=False,
        session=None,
        continue_session=False,
        timeout=getattr(args, "timeout", None),
        stall_timeout=getattr(args, "stall_timeout", None),
        quiet=True,
        raw=False,
        verbose=0,
        title_style="none",
    )
    argv = _prompt_run._build_host_prompt_argv(
        runner=participant.runner,
        repo_root=work_dir,
        prompt_file=prompt_file,
        args=ns,
        profile_name=participant.profile_name,
        profile_cfg=profile_cfg,
    )
    from agent_workflows import runner_shared as _runner_shared

    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = adapter_fn(argv)
    if rc == _runner_shared.EXIT_PROMPT_TRANSPORT_OK:
        rc = 0
    return rc, buf.getvalue()


def _execute_participant_in_lane(
    *,
    repo_root: Path,
    run_id: str,
    lane_suffix: str,
    participant: ParticipantSpec,
    prompt_builder: Callable[[str], str],
    web_posture: WebAccessPosture,
    profile_cfg: _runner_profiles.ProfileConfig,
    args: argparse.Namespace,
    turn_runner: Optional[Callable[..., Tuple[int, str]]] = None,
    input_files: Optional[Mapping[str, str]] = None,
) -> ParticipantResult:
    """Allocate an isolated worktree, execute one participant turn, read outbox, and tear down."""
    started = time.monotonic()
    lane_id = f"research-{run_id}-{lane_suffix}"
    wt_handle = None
    tmp_prompt: Optional[Path] = None
    outbox_rel = f"{OUTBOX_REL_DIR}/{participant.label}.md"
    runner_fn = turn_runner or _default_host_turn_runner
    try:
        wt_handle = _worktree_lease.allocate_worktree(
            repo_root, lane_id=lane_id, base_commit="HEAD"
        )
        if input_files:
            for rel_in, content in input_files.items():
                in_abs = wt_handle.path / rel_in
                in_abs.parent.mkdir(parents=True, exist_ok=True)
                in_abs.write_text(content, encoding="utf-8")
        outbox_abs = wt_handle.path / outbox_rel
        outbox_abs.parent.mkdir(parents=True, exist_ok=True)
        prompt_text = prompt_builder(outbox_rel)

        fd, tmp_name = tempfile.mkstemp(
            prefix=f"aw-res-{participant.label}-", suffix=".md"
        )
        tmp_prompt = Path(tmp_name)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(prompt_text)

        rc, captured_out = runner_fn(
            participant=participant,
            work_dir=wt_handle.path,
            prompt_file=tmp_prompt,
            profile_cfg=profile_cfg,
            args=args,
        )
        elapsed = round(time.monotonic() - started, 2)

        report_text = ""
        source = "none"
        if outbox_abs.is_file():
            content = outbox_abs.read_text(encoding="utf-8", errors="replace").strip()
            if content:
                report_text = content
                source = "outbox"
        if not report_text and captured_out.strip():
            report_text = captured_out.strip()
            source = "stdout"

        if rc != 0:
            return ParticipantResult(
                spec=participant,
                ok=False,
                exit_code=rc,
                report_text=report_text,
                elapsed_seconds=elapsed,
                web_access=web_posture,
                source=source,
                error=f"runner '{participant.runner}' exited with code {rc}",
            )
        if not report_text:
            return ParticipantResult(
                spec=participant,
                ok=False,
                exit_code=1,
                report_text="",
                elapsed_seconds=elapsed,
                web_access=web_posture,
                source="none",
                error=f"participant wrote no report to '{outbox_rel}' and emitted empty output",
            )
        return ParticipantResult(
            spec=participant,
            ok=True,
            exit_code=0,
            report_text=report_text,
            elapsed_seconds=elapsed,
            web_access=web_posture,
            source=source,
        )
    except Exception as exc:
        elapsed = round(time.monotonic() - started, 2)
        return ParticipantResult(
            spec=participant,
            ok=False,
            exit_code=2,
            report_text="",
            elapsed_seconds=elapsed,
            web_access=web_posture,
            source="none",
            error=str(exc),
        )
    finally:
        if tmp_prompt is not None:
            with contextlib.suppress(OSError):
                tmp_prompt.unlink(missing_ok=True)
        if wt_handle is not None:
            with contextlib.suppress(Exception):
                _worktree_lease.teardown_worktree(repo_root, wt_handle, force=True)


# --------------------------------------------------------------------------------------
# Publishing via `research_cmd` owner machinery
# --------------------------------------------------------------------------------------


def _publish_research_doc(
    *,
    repo_root: Path,
    research_root: Path,
    kind: str,
    slug: str,
    summary: str,
    set_id: str,
    model: Optional[str],
    topic: List[str],
    date_str: str,
    body: str,
    role: str,
    label: str,
    runner: Optional[str] = None,
    raw_model: Optional[str] = None,
) -> PublishedRecord:
    """Create and persist one `.aw/records/research/` doc + meta log via `research_cmd`."""
    planned_list, err = _research_cmd.plan_new(
        research_root=research_root,
        kind=kind,
        slug=slug,
        summary=summary,
        set_id=set_id,
        model=model,
        topic=topic,
        date_str=date_str,
    )
    if err or not planned_list:
        raise RuntimeError(f"failed to plan research record ({kind}): {err}")
    planned = planned_list[0]
    full_content = planned.content.rstrip("\n") + "\n\n" + body.strip() + "\n"
    to_write = _research_cmd.PlannedFile(
        path=planned.path,
        content=full_content,
        fields=planned.fields,
        id6=planned.id6,
    )
    _research_cmd._write_planned_research_file(
        to_write, research_root=research_root, overwrite=False
    )
    id6 = planned.id6 or _meta.file_id6(planned.path) or ""
    rel_path = _research_cmd._rel_posix(planned.path, repo_root)
    meta_rel = f".aw/records/meta/{id6}.jsonl"
    return PublishedRecord(
        role=role,
        label=label,
        id6=id6,
        rel_path=rel_path,
        meta_rel_path=meta_rel,
        model_token=model,
        runner=runner,
        model=raw_model,
    )


def _format_candidate_body(
    res: ParticipantResult,
    *,
    run_id: str,
    prompt_id6: str,
    as_of: str,
) -> str:
    prov = [
        f"> Produced by `aw research run` (`{run_id}`, {as_of})",
        f"> - Participant: `{res.spec.label}` | Runner: `{res.spec.runner}` | Model: `{res.spec.model or 'host-default'}`"
        + (f" | Effort/Variant: `{res.spec.effort}`" if res.spec.effort else ""),
        f"> - Web access: `{res.web_access.status}` ({res.web_access.detail})",
        f"> - Originating prompt: `{prompt_id6}` | Elapsed: {res.elapsed_seconds:.1f}s",
        "",
    ]
    return "\n".join(prov) + res.report_text.strip() + "\n"


def _format_synthesis_body(
    synth_res: ParticipantResult,
    *,
    run_id: str,
    prompt_id6: str,
    candidates: Sequence[Tuple[ParticipantResult, PublishedRecord]],
    failed: Sequence[ParticipantResult],
    as_of: str,
) -> str:
    cand_refs = ", ".join(f"`{pub.id6}` ({res.spec.label})" for res, pub in candidates)
    prov = [
        f"> Synthesized by `aw research run` (`{run_id}`, {as_of})",
        f"> - Synthesizer: `{synth_res.spec.label}` | Runner: `{synth_res.spec.runner}` | Model: `{synth_res.spec.model or 'host-default'}`"
        + (
            f" | Effort/Variant: `{synth_res.spec.effort}`"
            if synth_res.spec.effort
            else ""
        ),
        f"> - Originating prompt: `{prompt_id6}` | Candidates: {cand_refs}",
    ]
    if failed:
        prov.append(
            "> - Failed participants (omitted under `--allow-partial`): "
            + ", ".join(f"`{fr.spec.label}`" for fr in failed)
        )
    prov.append("")
    return "\n".join(prov) + synth_res.report_text.strip() + "\n"


# --------------------------------------------------------------------------------------
# CLI entry points: `aw research run` and `aw research roster`
# --------------------------------------------------------------------------------------


def _parse_topics(raw_topics: Optional[Sequence[str]]) -> List[str]:
    out: List[str] = []
    for item in raw_topics or []:
        for part in str(item).split(","):
            tok = _rc.kebab(part)
            if tok and tok not in out:
                out.append(tok)
    return out


def run_roster_command(
    args: argparse.Namespace,
    term: Optional[Term] = None,
) -> int:
    """Manage saved multi-model research rosters (`aw research roster list|set|rm`)."""
    if term is None:
        term = Term()
    sub = getattr(args, "research_roster_command", None)
    try:
        rosters = load_rosters()
    except ValueError as exc:
        term.status("fail", f"aw research roster: {exc}")
        return 2

    if sub == "list":
        from agent_workflows.renderers import get_renderer
        from agent_workflows.result_types import CommandResult, select_output

        ctx = select_output(args)
        if ctx.is_agent or ctx.is_json:
            rows = [
                {
                    "name": name,
                    "participants": list(entry.get("participants") or []),
                    "synthesizer": entry.get("synthesizer"),
                    "concurrency": entry.get("concurrency", DEFAULT_CONCURRENCY),
                }
                for name, entry in sorted(rosters.items())
            ]
            res = CommandResult(
                command="research roster list",
                status="ok",
                exit_code=0,
                summary=f"{len(rows)} saved research roster(s)",
                data={"rosters": rows},
            )
            return get_renderer(ctx).emit(res, ctx)
        if not rosters:
            term.status(
                "info",
                f"No saved research rosters in {rosters_path().name}. "
                "Create one with: aw research roster set <name> --with <spec>... --synthesizer <spec>",
            )
            return 0
        for name, entry in sorted(rosters.items()):
            members = ", ".join(entry.get("participants") or [])
            synth = entry.get("synthesizer") or "(none)"
            conc = entry.get("concurrency", DEFAULT_CONCURRENCY)
            print(
                f"{name:16s}  researchers=[{members}]  synthesizer={synth}  concurrency={conc}"
            )
        return 0

    if sub == "set":
        name = str(getattr(args, "name", "") or "").strip()
        if not name or not _ROSTER_NAME_RE.match(name):
            term.status(
                "fail",
                f"aw research roster set: invalid roster name {name!r} "
                "(must match [a-zA-Z0-9][a-zA-Z0-9_-]{0,39}).",
            )
            return 2
        raw_members = expand_spec_tokens(getattr(args, "participants", None))
        if not raw_members:
            term.status(
                "fail",
                "aw research roster set: at least one researcher via --with is required.",
            )
            return 2
        synth_raw = getattr(args, "synthesizer", None)
        conc = getattr(args, "concurrency", None)
        if conc is not None and (conc < 1 or conc > MAX_CONCURRENCY):
            term.status(
                "fail",
                f"aw research roster set: --concurrency must be between 1 and {MAX_CONCURRENCY}.",
            )
            return 2
        try:
            cfg = _run_dispatch._load_config()
            for tok in raw_members:
                parse_participant_spec(tok, cfg)
            if synth_raw:
                parse_participant_spec(str(synth_raw), cfg)
        except (ValueError, _run_dispatch.RunDispatchError) as exc:
            term.status("fail", f"aw research roster set: {exc}")
            return 2
        rosters[name] = {
            "participants": raw_members,
            "synthesizer": str(synth_raw).strip() if synth_raw else None,
            "concurrency": conc
            if conc is not None
            else min(len(raw_members), DEFAULT_CONCURRENCY),
        }
        saved = save_rosters(rosters)
        term.status(
            "ok",
            f"Saved research roster '{name}' ({len(raw_members)} researcher(s)"
            + (f", synthesizer={synth_raw}" if synth_raw else "")
            + f") to {saved.name}.",
        )
        return 0

    if sub == "rm":
        name = str(getattr(args, "name", "") or "").strip()
        if name not in rosters:
            term.status("fail", f"aw research roster rm: roster '{name}' not found.")
            return 2
        del rosters[name]
        save_rosters(rosters)
        term.status("ok", f"Removed research roster '{name}'.")
        return 0

    term.status("fail", "aw research roster: choose one of list, set, rm.")
    return 2


_PROV_PARTICIPANT_RE = re.compile(
    r"^>\s*-\s*Participant:\s*`([^`]+)`\s*\|\s*Runner:\s*`([^`]+)`\s*\|\s*Model:\s*`([^`]+)`"
    r"(?:\s*\|\s*Effort/Variant:\s*`([^`]+)`)?",
    re.MULTILINE,
)
_PROV_WEB_RE = re.compile(
    r"^>\s*-\s*Web access:\s*`([^`]+)`\s*\(([^)]*)\)",
    re.MULTILINE,
)


def _load_existing_set_for_resynthesis(
    repo_root: Path,
    research_root: Path,
    set_id: str,
    *,
    explicit_slug: Optional[str] = None,
    explicit_summary: Optional[str] = None,
) -> Tuple[
    ResolvedBrief,
    str,
    List[Tuple[ParticipantResult, PublishedRecord]],
    List[str],
    str,
]:
    """Load an existing research Set's originating prompt and saved candidate reports from disk.

    Used by ``aw research run --re-synthesize <set-id>`` to reconcile already-published candidate
    reports (for example after a failed synthesis turn or a late rerun candidate) without
    re-running completed researchers.
    """
    prompt_docs: List[Tuple[int, str, Path, Any]] = []
    report_docs: List[Tuple[int, str, Path, Any]] = []

    if research_root.is_dir():
        for path in sorted(research_root.rglob("*.md")):
            if path.name in ("README.md", "INDEX.md") or not path.is_file():
                continue
            parsed, perr = _rc.parse_name(path.name)
            if perr is not None or parsed is None or parsed.set_id != set_id:
                continue
            if parsed.kind == "research-prompt":
                prompt_docs.append((parsed.order, path.name, path, parsed))
            elif parsed.kind == "research-report":
                report_docs.append((parsed.order, path.name, path, parsed))

    prompt_docs.sort(key=lambda t: (t[0], t[1]))
    report_docs.sort(key=lambda t: (t[0], t[1]))

    if not report_docs:
        raise ValueError(
            f"no candidate research-report records found for set '{set_id}' under "
            f"{_research_cmd._rel_posix(research_root, repo_root)}"
        )

    topics: List[str] = []
    date_str = date.today().strftime("%Y%m%d")
    prompt_id6 = ""

    if prompt_docs:
        _, _, prompt_path, p_parsed = prompt_docs[0]
        raw_prompt = prompt_path.read_text(encoding="utf-8", errors="replace")
        clean_brief = _prompt_run.strip_prompt_record_headers(raw_prompt).strip()
        slug, summary = _derive_slug_and_summary(
            clean_brief or p_parsed.slug,
            explicit_slug or p_parsed.slug,
            explicit_summary,
        )
        prompt_id6 = p_parsed.id6
        date_str = p_parsed.date or date_str
        brief = ResolvedBrief(
            text=clean_brief or f"# Research Set {set_id}\n",
            source_label=f"research prompt {p_parsed.id6} ({_research_cmd._rel_posix(prompt_path, repo_root)})",
            slug=slug,
            summary=summary,
            existing_research_id6=p_parsed.id6,
            existing_research_path=prompt_path,
            existing_set_id=set_id,
            existing_date=p_parsed.date,
        )
    else:
        _, _, first_path, f_parsed = report_docs[0]
        date_str = f_parsed.date or date_str
        slug = (
            _rc.kebab(explicit_slug or f_parsed.slug) or _rc.kebab(set_id) or "research"
        )
        summary = (
            explicit_summary or f"Re-synthesis of research set {set_id}."
        ).strip()
        brief = ResolvedBrief(
            text=f"# Re-synthesis of research set `{set_id}`\n\nSynthesize the saved candidate reports.\n",
            source_label=f"research set {set_id} ({len(report_docs)} saved candidate report(s))",
            slug=slug,
            summary=summary,
            existing_set_id=set_id,
            existing_date=f_parsed.date,
        )

    candidate_pairs: List[Tuple[ParticipantResult, PublishedRecord]] = []
    for _, _, rpath, r_parsed in report_docs:
        raw_text = rpath.read_text(encoding="utf-8", errors="replace")
        body_text = _prompt_run.strip_prompt_record_headers(raw_text).strip()
        m_part = _PROV_PARTICIPANT_RE.search(raw_text)
        if m_part:
            label = m_part.group(1).strip()
            runner = m_part.group(2).strip()
            raw_model_s = m_part.group(3).strip()
            raw_model: Optional[str] = (
                None if raw_model_s in ("", "host-default") else raw_model_s
            )
            effort: Optional[str] = m_part.group(4).strip() if m_part.group(4) else None
        else:
            label = r_parsed.model or r_parsed.id6
            runner = "saved"
            raw_model = r_parsed.model
            effort = None
        m_web = _PROV_WEB_RE.search(raw_text)
        if m_web:
            web_posture = WebAccessPosture(
                status=m_web.group(1).strip(),
                detail=m_web.group(2).strip(),
            )
        else:
            web_posture = WebAccessPosture(
                status="host-managed",
                detail="loaded from saved candidate report",
            )
        spec = ParticipantSpec(
            label=label,
            raw_spec=f"{runner}:{raw_model or 'default'}",
            runner=runner,
            model=raw_model,
            effort=effort,
            profile_name=None,
            model_token=r_parsed.model or _rc.kebab(label) or "unknown",
        )
        res = ParticipantResult(
            spec=spec,
            ok=True,
            exit_code=0,
            report_text=body_text,
            elapsed_seconds=0.0,
            web_access=web_posture,
            source="saved",
        )
        pub = PublishedRecord(
            role="candidate",
            label=label,
            id6=r_parsed.id6,
            rel_path=_research_cmd._rel_posix(rpath, repo_root),
            meta_rel_path=f".aw/records/meta/{r_parsed.id6}.jsonl",
            model_token=r_parsed.model,
            runner=runner,
            model=raw_model,
        )
        candidate_pairs.append((res, pub))

    return brief, prompt_id6, candidate_pairs, topics, date_str


def run_research_command(
    args: argparse.Namespace,
    repo_root: Optional[Path] = None,
    term: Optional[Term] = None,
    *,
    turn_runner: Optional[Callable[..., Tuple[int, str]]] = None,
) -> int:
    """Execute multi-model research fan-out + synthesis (`aw research run`)."""
    if term is None:
        term = Term()
    if repo_root is None:
        repo_root = resolve_verb_repo_root(getattr(args, "dir", None))
    repo_root = Path(repo_root).resolve()
    research_root = _rc.resolve_research_root(repo_root)

    # 1. Load optional named roster + parse --with / --synthesizer / --re-synthesize specs.
    re_synth_set = getattr(args, "re_synthesize", None)
    roster_name = getattr(args, "roster", None)
    roster_entry: Dict[str, Any] = {}
    if roster_name:
        try:
            rosters = load_rosters()
        except ValueError as exc:
            term.status("fail", f"aw research run: {exc}")
            return 2
        if roster_name not in rosters:
            avail = ", ".join(sorted(rosters)) or "(none)"
            term.status(
                "fail",
                f"aw research run: unknown roster '{roster_name}'. Saved rosters: {avail}",
            )
            return 2
        roster_entry = rosters[roster_name]

    no_synthesize = bool(getattr(args, "no_synthesize", False))
    if re_synth_set and no_synthesize:
        term.status(
            "fail",
            "aw research run: --re-synthesize and --no-synthesize cannot be combined.",
        )
        return 2

    raw_with = expand_spec_tokens(getattr(args, "participants", None))
    if re_synth_set:
        if raw_with:
            term.status(
                "fail",
                "aw research run: --with cannot be combined with --re-synthesize "
                "(existing saved candidate reports are reused without running researchers).",
            )
            return 2
    else:
        if not raw_with:
            raw_with = expand_spec_tokens(roster_entry.get("participants"))
        if not raw_with:
            term.status(
                "fail",
                "aw research run: specify at least one researcher via --with <profile|host:model[@effort]> "
                "(repeatable or comma-separated) or --roster <name>.",
            )
            return 2

    raw_synth = getattr(args, "synthesizer", None) or roster_entry.get("synthesizer")
    if not no_synthesize and not raw_synth:
        term.status(
            "fail",
            "aw research run: --synthesizer <profile|host:model[@effort]> is required "
            "(or pass --no-synthesize to run researchers only).",
        )
        return 2

    try:
        cfg = _run_dispatch._load_config()
        parsed_researchers = (
            []
            if re_synth_set
            else deduplicate_participants(
                [parse_participant_spec(tok, cfg) for tok in raw_with]
            )
        )
        synthesizer: Optional[ParticipantSpec] = (
            None
            if no_synthesize
            else parse_participant_spec(
                str(raw_synth), cfg, default_label="synthesizer"
            )
        )
    except (ValueError, _run_dispatch.RunDispatchError) as exc:
        term.status("fail", f"aw research run: {exc}")
        return 2

    # 2. Validate concurrency and web-access posture BEFORE spending tokens.
    conc_arg = getattr(args, "concurrency", None)
    if conc_arg is None:
        conc_arg = roster_entry.get("concurrency", DEFAULT_CONCURRENCY)
    concurrency = int(conc_arg)
    if concurrency < 1 or concurrency > MAX_CONCURRENCY:
        term.status(
            "fail",
            f"aw research run: --concurrency must be between 1 and {MAX_CONCURRENCY} (got {concurrency}).",
        )
        return 2
    effective_concurrency = (
        min(concurrency, len(parsed_researchers)) if parsed_researchers else 1
    )

    no_web = bool(getattr(args, "no_web", False))
    require_web = bool(getattr(args, "require_web", False))
    sandbox = bool(getattr(args, "sandbox", False))
    if no_web and require_web:
        term.status(
            "fail",
            "aw research run: --require-web and --no-web cannot be combined.",
        )
        return 2

    web_postures = {
        sp.label: assess_web_access(sp.runner, sandbox=sandbox, no_web=no_web)
        for sp in parsed_researchers
    }
    if require_web:
        blocked = [
            f"{sp.label} ({web_postures[sp.label].detail})"
            for sp in parsed_researchers
            if web_postures[sp.label].status == "blocked"
        ]
        if blocked:
            term.status(
                "fail",
                "aw research run: --require-web refused because participant web access is blocked: "
                + "; ".join(blocked),
            )
            return 2

    # 3. Resolve input brief and target Set ID (or load saved set for --re-synthesize).
    as_of = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    saved_candidate_pairs: List[Tuple[ParticipantResult, PublishedRecord]] = []
    saved_prompt_id6 = ""
    if re_synth_set:
        try:
            (
                brief,
                saved_prompt_id6,
                saved_candidate_pairs,
                inferred_topics,
                today_yyyymmdd,
            ) = _load_existing_set_for_resynthesis(
                repo_root,
                research_root,
                str(re_synth_set).strip(),
                explicit_slug=getattr(args, "slug", None),
                explicit_summary=getattr(args, "summary", None),
            )
        except ValueError as exc:
            term.status("fail", f"aw research run: {exc}")
            return 2
        target_set_id = str(re_synth_set).strip()
        topics = _parse_topics(getattr(args, "topic", None)) or inferred_topics
    else:
        try:
            brief = resolve_research_brief(
                repo_root,
                target=getattr(args, "target", None),
                file_arg=getattr(args, "file", None),
                text_arg=getattr(args, "text", None),
                explicit_slug=getattr(args, "slug", None),
                explicit_summary=getattr(args, "summary", None),
            )
        except ValueError as exc:
            term.status("fail", f"aw research run: {exc}")
            return 2

        explicit_set = getattr(args, "set_id", None)
        if explicit_set:
            set_err, _set_warn = _config.validate_setid_for_authoring(
                repo_root, explicit_set, verb="aw research run"
            )
            if set_err:
                term.status("fail", f"aw research run: {set_err}")
                return 2
            target_set_id = explicit_set
        elif brief.existing_set_id:
            target_set_id = brief.existing_set_id
        else:
            from agent_workflows import artifact_naming as _naming

            forbidden = _research_cmd._existing_id6s(
                research_root
            ) | _core.global_artifact_ids(repo_root)
            target_set_id = _naming.derive_mnemonic_set_id(
                brief.slug, default="research", forbidden_ids=forbidden
            )

        topics = _parse_topics(getattr(args, "topic", None))
        today_yyyymmdd = brief.existing_date or date.today().strftime("%Y%m%d")

    # 4. Dry-run preview (zero worktrees, zero tokens, zero files written).
    if getattr(args, "dry_run", False):
        print("Research run plan (DRY-RUN)")
        print(f"  Brief:       {brief.source_label}")
        print(f"  Set:         {target_set_id} (slug: {brief.slug})")
        if re_synth_set:
            print(
                f"  Mode:        re-synthesize ({len(saved_candidate_pairs)} saved candidate report(s))"
            )
            for i, (res, pub) in enumerate(saved_candidate_pairs, start=1):
                print(f"    {i}. {res.spec.label} ({pub.id6}) <- {pub.rel_path}")
        else:
            print(f"  Concurrency: {effective_concurrency}")
            print(f"  Researchers ({len(parsed_researchers)}):")
            for i, sp in enumerate(parsed_researchers, start=1):
                wp = web_postures[sp.label]
                eff_str = f"@{sp.effort}" if sp.effort else ""
                print(
                    f"    {i}. {sp.label} -> {sp.runner}:{sp.model or 'default'}{eff_str} "
                    f"(model_token={sp.model_token}, web={wp.status})"
                )
        if synthesizer is not None:
            eff_str = f"@{synthesizer.effort}" if synthesizer.effort else ""
            print(
                f"  Synthesizer: {synthesizer.label} -> {synthesizer.runner}:{synthesizer.model or 'default'}{eff_str}"
            )
        else:
            print("  Synthesizer: skipped (--no-synthesize)")
        return 0

    # 5. Initialize run directory under `.aw/records/runs/`.
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_id = f"research-{ts}-{os.getpid()}"
    run_dir = repo_root / ".aw" / "records" / "runs" / run_id
    run_dir.mkdir(parents=True, exist_ok=True)

    published: List[PublishedRecord] = []
    candidate_pairs: List[Tuple[ParticipantResult, PublishedRecord]] = []
    ordered_results: List[ParticipantResult] = []
    succeeded: List[ParticipantResult] = []
    failed: List[ParticipantResult] = []
    prompt_id6 = saved_prompt_id6
    research_root.mkdir(parents=True, exist_ok=True)

    if re_synth_set:
        candidate_pairs = list(saved_candidate_pairs)
        ordered_results = [res for res, _ in candidate_pairs]
        succeeded = list(ordered_results)
    else:
        # Warn honestly on web-access posture before fan-out.
        for sp in parsed_researchers:
            wp = web_postures[sp.label]
            if wp.status == "blocked":
                term.status("warn", f"[{sp.label}] web access BLOCKED: {wp.detail}")
            elif wp.status == "host-managed":
                term.status("info", f"[{sp.label}] web access: {wp.detail}")

        # 6. Execute researchers in parallel isolated worktrees.
        researcher_inputs, researcher_brief_path = _build_researcher_inputs(brief)
        print_lock = threading.Lock()
        results_by_index: Dict[int, ParticipantResult] = {}

        def _run_indexed(
            idx: int, sp: ParticipantSpec
        ) -> Tuple[int, ParticipantResult]:
            wp = web_postures[sp.label]
            with print_lock:
                print(
                    f"[{idx}/{len(parsed_researchers)}] starting researcher '{sp.label}' "
                    f"({sp.runner}:{sp.model or 'default'})...",
                    file=sys.stderr,
                    flush=True,
                )
            res = _execute_participant_in_lane(
                repo_root=repo_root,
                run_id=run_id,
                lane_suffix=f"r{idx:02d}-{sp.label}",
                participant=sp,
                prompt_builder=lambda outbox_rel: render_researcher_prompt(
                    brief=brief,
                    participant=sp,
                    outbox_rel_path=outbox_rel,
                    as_of=as_of,
                    web_posture=wp,
                    no_web=no_web,
                    brief_input_path=researcher_brief_path,
                ),
                web_posture=wp,
                profile_cfg=cfg,
                args=args,
                turn_runner=turn_runner,
                input_files=researcher_inputs or None,
            )
            with print_lock:
                glyph = "OK" if res.ok else "FAIL"
                detail = (
                    f"{res.elapsed_seconds:.1f}s ({res.source})"
                    if res.ok
                    else (res.error or "failed")
                )
                print(
                    f"[{idx}/{len(parsed_researchers)}] {glyph} researcher '{sp.label}': {detail}",
                    file=sys.stderr,
                    flush=True,
                )
            return idx, res

        with ThreadPoolExecutor(max_workers=effective_concurrency) as pool:
            futures = [
                pool.submit(_run_indexed, idx, sp)
                for idx, sp in enumerate(parsed_researchers, start=1)
            ]
            for fut in as_completed(futures):
                idx, res = fut.result()
                results_by_index[idx] = res

        ordered_results = [
            results_by_index[i] for i in range(1, len(parsed_researchers) + 1)
        ]
        succeeded = [r for r in ordered_results if r.ok]
        failed = [r for r in ordered_results if not r.ok]

        # 7. Publish originating prompt (if new) + every succeeded candidate report sequentially.
        with _core.artifact_allocation_lock(repo_root):
            if (
                brief.existing_research_id6 is not None
                and brief.existing_research_path is not None
            ):
                prompt_id6 = brief.existing_research_id6
            else:
                pub_prompt = _publish_research_doc(
                    repo_root=repo_root,
                    research_root=research_root,
                    kind="research-prompt",
                    slug=brief.slug,
                    summary=f"{brief.summary} Originating prompt.",
                    set_id=target_set_id,
                    model=None,
                    topic=topics,
                    date_str=today_yyyymmdd,
                    body=brief.text,
                    role="prompt",
                    label="prompt",
                )
                published.append(pub_prompt)
                prompt_id6 = pub_prompt.id6

            for res in succeeded:
                body = _format_candidate_body(
                    res, run_id=run_id, prompt_id6=prompt_id6, as_of=as_of
                )
                pub = _publish_research_doc(
                    repo_root=repo_root,
                    research_root=research_root,
                    kind="research-report",
                    slug=brief.slug,
                    summary=f"{brief.summary} ({res.spec.label} report).",
                    set_id=target_set_id,
                    model=res.spec.model_token,
                    topic=topics,
                    date_str=today_yyyymmdd,
                    body=body,
                    role="candidate",
                    label=res.spec.label,
                    runner=res.spec.runner,
                    raw_model=res.spec.model,
                )
                published.append(pub)
                candidate_pairs.append((res, pub))

    # 8. Decide synthesis eligibility.
    allow_partial = bool(getattr(args, "allow_partial", False))
    synth_result: Optional[ParticipantResult] = None
    synth_published: Optional[PublishedRecord] = None
    final_rc = 0

    if not succeeded:
        term.status(
            "fail", "aw research run: all researcher turns failed; skipping synthesis."
        )
        final_rc = 1
    elif failed and not allow_partial and synthesizer is not None:
        term.status(
            "fail",
            f"aw research run: {len(failed)} of {len(ordered_results)} researcher(s) failed "
            f"({', '.join(fr.spec.label for fr in failed)}); saved {len(succeeded)} completed "
            "report(s) and skipped synthesis (pass --allow-partial to synthesize surviving reports).",
        )
        final_rc = 1
    elif synthesizer is not None:
        synth_web = assess_web_access(synthesizer.runner, sandbox=sandbox, no_web=True)
        (
            synth_input_files,
            candidate_input_paths,
            synth_brief_input_path,
        ) = _build_synthesizer_inputs(brief, candidate_pairs)
        print(
            f"[synthesis] starting '{synthesizer.label}' "
            f"({synthesizer.runner}:{synthesizer.model or 'default'}) over {len(candidate_pairs)} report(s)...",
            file=sys.stderr,
            flush=True,
        )
        synth_result = _execute_participant_in_lane(
            repo_root=repo_root,
            run_id=run_id,
            lane_suffix=f"synth-{synthesizer.label}",
            participant=synthesizer,
            prompt_builder=lambda outbox_rel: render_synthesizer_prompt(
                brief=brief,
                synthesizer=synthesizer,
                candidates=candidate_pairs,
                failed=failed,
                outbox_rel_path=outbox_rel,
                as_of=as_of,
                candidate_input_paths=candidate_input_paths,
                brief_input_path=synth_brief_input_path,
            ),
            web_posture=synth_web,
            profile_cfg=cfg,
            args=args,
            turn_runner=turn_runner,
            input_files=synth_input_files,
        )
        if synth_result.ok:
            synth_body = _format_synthesis_body(
                synth_result,
                run_id=run_id,
                prompt_id6=prompt_id6,
                candidates=candidate_pairs,
                failed=failed,
                as_of=as_of,
            )
            with _core.artifact_allocation_lock(repo_root):
                synth_published = _publish_research_doc(
                    repo_root=repo_root,
                    research_root=research_root,
                    kind="reconciliation-report",
                    slug=brief.slug,
                    summary=f"{brief.summary} Synthesis of {len(candidate_pairs)} model report(s).",
                    set_id=target_set_id,
                    model="reconciliation",
                    topic=topics,
                    date_str=today_yyyymmdd,
                    body=synth_body,
                    role="synthesis",
                    label=synthesizer.label,
                    runner=synthesizer.runner,
                    raw_model=synthesizer.model,
                )
            published.append(synth_published)
            print(
                f"[synthesis] OK '{synthesizer.label}': {synth_result.elapsed_seconds:.1f}s -> {synth_published.rel_path}",
                file=sys.stderr,
                flush=True,
            )
        else:
            term.status(
                "fail",
                f"aw research run: synthesis failed ({synth_result.error or 'unknown error'}); "
                f"{len(candidate_pairs)} candidate report(s) were saved.",
            )
            final_rc = 1

    # 9. Persist audit manifest in `.aw/records/runs/<run-id>/research-run.json`.
    manifest_payload = {
        "run_id": run_id,
        "at": datetime.now(timezone.utc).isoformat(),
        "set_id": target_set_id,
        "slug": brief.slug,
        "brief_source": brief.source_label,
        "prompt_id6": prompt_id6,
        "concurrency": effective_concurrency,
        "researchers": [
            {
                "label": r.spec.label,
                "runner": r.spec.runner,
                "model": r.spec.model,
                "effort": r.spec.effort,
                "model_token": r.spec.model_token,
                "ok": r.ok,
                "exit_code": r.exit_code,
                "elapsed_seconds": r.elapsed_seconds,
                "source": r.source,
                "web_access": asdict(r.web_access),
                "error": r.error,
            }
            for r in ordered_results
        ],
        "synthesizer": (
            {
                "label": synth_result.spec.label,
                "runner": synth_result.spec.runner,
                "model": synth_result.spec.model,
                "effort": synth_result.spec.effort,
                "ok": synth_result.ok,
                "exit_code": synth_result.exit_code,
                "elapsed_seconds": synth_result.elapsed_seconds,
                "source": synth_result.source,
                "error": synth_result.error,
            }
            if synth_result is not None
            else None
        ),
        "published": [asdict(p) for p in published],
    }
    (run_dir / "research-run.json").write_text(
        json.dumps(manifest_payload, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    # 10. Optional opt-in commit of published research records + meta logs.
    if getattr(args, "commit", False) and published:
        from agent_workflows import work_cmd

        commit_paths: List[str] = []
        for pub in published:
            commit_paths.append(pub.rel_path)
            if (repo_root / pub.meta_rel_path).is_file():
                commit_paths.append(pub.meta_rel_path)
        commit_paths = list(dict.fromkeys(commit_paths))
        c_args = argparse.Namespace(
            no_plan=True,
            message=f"research({target_set_id}): add {len(published)} multi-model research record(s)",
            path_argv=["--", *commit_paths],
            dir=str(repo_root),
            commit=True,
            no_commit=False,
            trailers=[],
        )
        c_rc = work_cmd.run_commit(c_args)
        if c_rc != 0:
            term.status(
                "warn",
                f"aw research run: --commit failed with exit {c_rc}; files remain on disk.",
            )
            final_rc = final_rc or c_rc

    # 11. Concise summary output.
    print(f"Research run {run_id} (set: {target_set_id}):")
    for pub in published:
        print(f"  [{pub.role:9s}] {pub.id6}  {pub.rel_path}")
    print(f"Run record: .aw/records/runs/{run_id}/research-run.json")
    return final_rc
