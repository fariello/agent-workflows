"""Packaged prompt templates, safe policy overrides, SYNTH-DATA isolation, and prompt validation.

Implements specification ``37jip-mej96`` prompt rendering, override safety, delimiter isolation,
and pre-dispatch validation requirements (``R-22``, ``R-23``, ``R-82``, ``R-83``).

Pure stdlib plus existing ``agent_workflows`` seams:
- ``lane_containment.LANE_SUBMISSION_SUBDIR`` for the single per-dispatch outbox prefix;
- ``synth_config.SynthConfigError`` and ``synth_config.load_project_policy`` for typed refusals
  and policy ``template_dir`` resolution;
- ``synth_budget.ParticipantBudget`` (optional budget check);
- ``synth_freeze.PromptRenderContext`` and ``synth_freeze.PromptRenderer`` for the injectable
  ``--prepare-only`` prompt rendering seam.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import secrets
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import (
    TYPE_CHECKING,
    Any,
    Callable,
    Dict,
    List,
    Mapping,
    Optional,
    Sequence,
    Tuple,
    Union,
)

from agent_workflows import lane_containment as _lane_containment
from agent_workflows import synth_config as _synth_config

if TYPE_CHECKING:
    from agent_workflows import synth_budget as _synth_budget
    from agent_workflows import synth_freeze as _synth_freeze

# ==================================================================================================
# Constants and closed allowlists
# ==================================================================================================

PACKAGE_DATA_ROOT: Path = Path(__file__).resolve().parent / "data" / "synth"
TEMPLATES_DIR: Path = PACKAGE_DATA_ROOT / "templates"
SCHEMAS_DIR: Path = PACKAGE_DATA_ROOT / "schemas"

TEMPLATE_VERSION = "v1"

ALLOWED_STAGES: Tuple[str, ...] = (
    "generate-spec",
    "generate-research",
    "review",
    "revise",
    "integrate-review",
    "synthesize-spec",
    "synthesize-research",
    "select-synthesis",
    "verify",
)

DOCUMENT_PRODUCING_STAGES: frozenset[str] = frozenset(
    {
        "generate-spec",
        "generate-research",
        "revise",
        "synthesize-spec",
        "synthesize-research",
    }
)

ALLOWED_TEMPLATE_FILENAMES: Tuple[str, ...] = tuple(
    f"{stage}.{TEMPLATE_VERSION}.md" for stage in ALLOWED_STAGES
)

ALLOWED_SCHEMA_FILENAMES: Tuple[str, ...] = (
    "run.json",
    "packet.json",
    "obligations.json",
    "findings.json",
    "claims.json",
    "journal.json",
    "dispatch-summary.json",
    "unit-index.json",
    "outcome.json",
)

QUALITY_OBJECTIVES: Tuple[Tuple[str, str], ...] = (
    ("Q-1", "security"),
    ("Q-2", "privacy"),
    ("Q-3", "correctness"),
    ("Q-4", "performance"),
    ("Q-5", "maintainability"),
    ("Q-6", "usability"),
    ("Q-7", "accessibility"),
    ("Q-8", "operability"),
    ("Q-9", "cost"),
)

REPOSITORY_CONSTRAINTS: Tuple[str, ...] = (
    "No machine-local absolute paths, home paths, or file:// Uniform Resource Identifiers (URIs) in any output.",
    "No em or en dashes in user-facing prose.",
    "Tests must verify observable outcomes rather than code structure.",
)

OUTBOX_SUBDIR: str = _lane_containment.LANE_SUBMISSION_SUBDIR
SYNTH_INPUTS_SUBDIR = ".aw/state/synth-inputs"
END_MARKER = "<!-- synth:end -->"
AGY_MAX_PROMPT_BYTES = 96 * 1024  # 98,304 UTF-8 bytes (R-83)

DATA_BLOCK_PLACEHOLDERS: frozenset[str] = frozenset(
    {
        "brief",
        "obligations",
        "packet",
        "sources",
        "document",
        "prior_findings",
        "open_findings",
        "unit_index",
        "candidates",
        "assessments",
        "incumbent",
        "matrix",
        "claims",
        "alternatives",
    }
)

_TOKEN_HEX_RE = re.compile(r"^[0-9a-f]{16}$")
_DISPATCH_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
_PLACEHOLDER_RE = re.compile(r"\{\{([A-Za-z0-9_.-]+)\}\}")
_DATA_BLOCK_RULE_RE = re.compile(
    r"SYNTH-DATA[^\n.]{0,80}\b(?:is|are)\s+data[,\s]+(?:and\s+)?not\s+instructions",
    re.IGNORECASE,
)
_NON_MOD_RULE_RE = re.compile(
    r"\b(?:do\s+not|must\s+not|never)\s+modify\s+the\s+repository\b",
    re.IGNORECASE,
)
_OUTBOX_REF_RE = re.compile(re.escape(OUTBOX_SUBDIR) + r"/([A-Za-z0-9_.-]+)/")
_URL_RE = re.compile(r"https?://[^\s\"'`<>)]+")
_FILE_URI_RE = re.compile(r"file://[^\s\"'`<>)]+", re.IGNORECASE)
_WIN_ABS_PATH_RE = re.compile(r"(?<![A-Za-z0-9_])[A-Za-z]:[\\/]")
_POSIX_ABS_PATH_RE = re.compile(
    r"(?:^|[\s\"'`(=,\[])(/(?:[A-Za-z0-9._-]+(?:/[A-Za-z0-9._-]*)*))"
)


# ==================================================================================================
# Error class
# ==================================================================================================


class SynthTemplateError(_synth_config.SynthConfigError):
    """Fail-closed refusal for template loading, override containment, delimiter, or prompt checks."""


# ==================================================================================================
# Data records
# ==================================================================================================


@dataclass(frozen=True)
class LoadedTemplate:
    """Resolved prompt template metadata and raw text."""

    template_id: str
    stage: str
    filename: str
    source: str  # "packaged" | "override"
    path: str  # repo-relative POSIX path for override, or package-relative path
    sha256: str
    text: str

    def to_run_manifest_entry(self) -> Dict[str, Any]:
        """Return metadata entry suitable for run.json['templates']."""
        return {
            "id": self.template_id,
            "stage": self.stage,
            "filename": self.filename,
            "source": self.source,
            "path": self.path,
            "sha256": self.sha256,
        }


@dataclass(frozen=True)
class RenderedPrompt:
    """Validated rendered prompt ready to persist in <C>/prompts/ and pass to dispatch."""

    stage: str
    template: LoadedTemplate
    runner: str
    dispatch_id: str
    outbox_path: str
    delimiter_token: str
    text: str
    utf8_bytes: int
    sha256: str
    estimated_tokens: int

    def to_dict(self) -> Dict[str, Any]:
        return {
            "stage": self.stage,
            "template_id": self.template.template_id,
            "template_source": self.template.source,
            "template_sha256": self.template.sha256,
            "runner": self.runner,
            "dispatch_id": self.dispatch_id,
            "outbox_path": self.outbox_path,
            "utf8_bytes": self.utf8_bytes,
            "sha256": self.sha256,
            "estimated_tokens": self.estimated_tokens,
        }


# ==================================================================================================
# Helpers
# ==================================================================================================


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _is_strictly_within(child: Path, parent: Path) -> bool:
    """Return True iff resolved child is strictly inside resolved parent."""
    try:
        rel = child.relative_to(parent)
    except ValueError:
        return False
    return bool(rel.parts)


def outbox_path_for(dispatch_id: str) -> str:
    """Return the canonical worktree-relative outbox directory path for a dispatch."""
    did = str(dispatch_id or "").strip()
    if not _DISPATCH_ID_RE.match(did):
        raise SynthTemplateError(
            "template-unsafe",
            f"invalid dispatch_id {dispatch_id!r}; expected safe identifier token",
            exit_code=2,
        )
    return f"{OUTBOX_SUBDIR}/{did}/"


def synth_inputs_dir_for(dispatch_id: str) -> str:
    """Return the canonical worktree-relative synth-inputs directory path for a dispatch."""
    did = str(dispatch_id or "").strip()
    if not _DISPATCH_ID_RE.match(did):
        raise SynthTemplateError(
            "template-unsafe",
            f"invalid dispatch_id {dispatch_id!r}; expected safe identifier token",
            exit_code=2,
        )
    return f"{SYNTH_INPUTS_SUBDIR}/{did}/"


def validate_stage_name(stage: str) -> str:
    """Validate stage belongs to the closed 9-template allowlist."""
    clean = str(stage or "").strip()
    if clean not in ALLOWED_STAGES:
        raise SynthTemplateError(
            "template-unknown",
            f"unknown synth prompt stage {stage!r}; allowed stages: {', '.join(ALLOWED_STAGES)}",
            exit_code=2,
            detail={"stage": clean, "allowed": list(ALLOWED_STAGES)},
        )
    return clean


# ==================================================================================================
# 1. Packaged templates, schemas, and confined policy overrides (E-02.1)
# ==================================================================================================


def load_packaged_template(stage: str) -> LoadedTemplate:
    """Load one packaged v1 prompt template from agent_workflows/data/synth/templates/."""
    clean_stage = validate_stage_name(stage)
    filename = f"{clean_stage}.{TEMPLATE_VERSION}.md"
    tpl_path = TEMPLATES_DIR / filename
    if not tpl_path.is_file():
        raise SynthTemplateError(
            "template-missing",
            f"packaged template not found: {filename}",
            exit_code=2,
        )
    text = tpl_path.read_text(encoding="utf-8")
    return LoadedTemplate(
        template_id=f"{clean_stage}.{TEMPLATE_VERSION}",
        stage=clean_stage,
        filename=filename,
        source="packaged",
        path=f"agent_workflows/data/synth/templates/{filename}",
        sha256=_sha256_text(text),
        text=text,
    )


def load_packaged_schema(filename: str) -> Dict[str, Any]:
    """Load one packaged JSON schema from agent_workflows/data/synth/schemas/."""
    clean = str(filename or "").strip()
    if clean not in ALLOWED_SCHEMA_FILENAMES:
        raise SynthTemplateError(
            "schema-unknown",
            f"unknown synth schema {filename!r}; allowed: {', '.join(ALLOWED_SCHEMA_FILENAMES)}",
            exit_code=2,
        )
    schema_path = SCHEMAS_DIR / clean
    if not schema_path.is_file():
        raise SynthTemplateError(
            "schema-missing",
            f"packaged schema not found: {clean}",
            exit_code=2,
        )
    data = json.loads(schema_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise SynthTemplateError(
            "schema-invalid",
            f"packaged schema {clean} is not a JSON object",
            exit_code=2,
        )
    return data


def load_all_schemas() -> Dict[str, Dict[str, Any]]:
    """Load all nine packaged synth companion and outcome JSON schemas."""
    return {name: load_packaged_schema(name) for name in ALLOWED_SCHEMA_FILENAMES}


def _resolve_confined_override_dir(
    repo_root: Path,
    template_dir: Union[str, Path],
) -> Tuple[Path, Path]:
    """Resolve and verify template_dir stays strictly inside repo_root.resolve()."""
    resolved_repo = Path(repo_root).resolve()
    raw_str = str(template_dir).strip()
    if not raw_str:
        raise SynthTemplateError(
            "template-unsafe",
            "template_dir must be a non-empty path inside the repository root",
            exit_code=2,
        )
    raw_path = Path(raw_str)
    if ".." in raw_path.parts:
        raise SynthTemplateError(
            "template-unsafe",
            f"template_dir {raw_str!r} must not contain '..' traversal segments",
            exit_code=2,
            detail={"template_dir": raw_str},
        )
    candidate_dir = raw_path if raw_path.is_absolute() else (resolved_repo / raw_path)
    try:
        resolved_dir = candidate_dir.resolve()
    except OSError as exc:
        raise SynthTemplateError(
            "template-unsafe",
            f"cannot resolve template_dir {raw_str!r}: {exc}",
            exit_code=2,
        ) from exc
    if not _is_strictly_within(resolved_dir, resolved_repo):
        raise SynthTemplateError(
            "template-unsafe",
            f"template_dir {raw_str!r} resolves outside repository root",
            exit_code=2,
            detail={"template_dir": raw_str},
        )
    return resolved_repo, resolved_dir


def load_template(
    stage: str,
    *,
    repo_root: Optional[Path] = None,
    template_dir: Optional[Union[str, Path]] = None,
    use_project_policy: bool = True,
) -> LoadedTemplate:
    """Load a stage template, permitting a confined same-name override from template_dir.

    Restricts template names strictly to ALLOWED_STAGES and verifies that any override file
    resolves strictly inside BOTH template_dir.resolve() and repo_root.resolve() (rejecting
    path traversal and symlink escapes with 'template-unsafe').
    """
    clean_stage = validate_stage_name(stage)
    filename = f"{clean_stage}.{TEMPLATE_VERSION}.md"

    eff_template_dir: Optional[Union[str, Path]] = template_dir
    if eff_template_dir is None and repo_root is not None and use_project_policy:
        policy = _synth_config.load_project_policy(Path(repo_root))
        eff_template_dir = policy.template_dir

    if eff_template_dir is None:
        return load_packaged_template(clean_stage)

    if repo_root is None:
        raise SynthTemplateError(
            "template-unsafe",
            "repo_root is required when loading template overrides from template_dir",
            exit_code=2,
        )

    resolved_repo, resolved_tdir = _resolve_confined_override_dir(
        Path(repo_root), eff_template_dir
    )

    if not resolved_tdir.exists():
        return load_packaged_template(clean_stage)
    if not resolved_tdir.is_dir():
        raise SynthTemplateError(
            "template-unsafe",
            f"template_dir {str(eff_template_dir)!r} is not a directory",
            exit_code=2,
        )

    candidate_file = resolved_tdir / filename
    if not candidate_file.exists() and not candidate_file.is_symlink():
        return load_packaged_template(clean_stage)

    try:
        resolved_file = candidate_file.resolve()
    except OSError as exc:
        raise SynthTemplateError(
            "template-unsafe",
            f"cannot resolve template override {filename}: {exc}",
            exit_code=2,
        ) from exc

    if not _is_strictly_within(resolved_file, resolved_tdir) or not _is_strictly_within(
        resolved_file, resolved_repo
    ):
        raise SynthTemplateError(
            "template-unsafe",
            f"template override {filename} escapes template_dir or repository root",
            exit_code=2,
            detail={"filename": filename, "template_dir": str(eff_template_dir)},
        )

    if not resolved_file.is_file():
        raise SynthTemplateError(
            "template-unsafe",
            f"template override {filename} is not a regular file",
            exit_code=2,
            detail={"filename": filename},
        )

    try:
        text = resolved_file.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise SynthTemplateError(
            "template-unsafe",
            f"cannot read template override {filename} as UTF-8: {exc}",
            exit_code=2,
        ) from exc

    rel_posix = resolved_file.relative_to(resolved_repo).as_posix()
    return LoadedTemplate(
        template_id=f"{clean_stage}.{TEMPLATE_VERSION}",
        stage=clean_stage,
        filename=filename,
        source="override",
        path=rel_posix,
        sha256=_sha256_text(text),
        text=text,
    )


def load_all_templates(
    *,
    repo_root: Optional[Path] = None,
    template_dir: Optional[Union[str, Path]] = None,
    use_project_policy: bool = True,
) -> Dict[str, LoadedTemplate]:
    """Load all nine allowlisted templates (applying confined overrides when configured)."""
    return {
        stage: load_template(
            stage,
            repo_root=repo_root,
            template_dir=template_dir,
            use_project_policy=use_project_policy,
        )
        for stage in ALLOWED_STAGES
    }


def collect_template_manifest(
    stages: Optional[Sequence[str]] = None,
    *,
    repo_root: Optional[Path] = None,
    template_dir: Optional[Union[str, Path]] = None,
    use_project_policy: bool = True,
) -> List[Dict[str, Any]]:
    """Collect run.json['templates'] entries (id, source, path, sha256) for selected stages."""
    target_stages = tuple(stages) if stages is not None else ALLOWED_STAGES
    return [
        load_template(
            st,
            repo_root=repo_root,
            template_dir=template_dir,
            use_project_policy=use_project_policy,
        ).to_run_manifest_entry()
        for st in target_stages
    ]


# ==================================================================================================
# 2. CSPRNG SYNTH-DATA delimiters and data-block wrapping (E-02.2, R-82)
# ==================================================================================================


def generate_delimiter_token(*, token_fn: Optional[Callable[[], str]] = None) -> str:
    """Generate a 16-hex-character run delimiter token using CSPRNG secrets.token_hex(8)."""
    raw = token_fn() if token_fn is not None else secrets.token_hex(8)
    token = str(raw).strip().lower()
    if not _TOKEN_HEX_RE.match(token):
        raise SynthTemplateError(
            "invalid-delimiter-token",
            f"delimiter token must be 16 lowercase hexadecimal characters (got {raw!r})",
            exit_code=2,
        )
    return token


def opening_delimiter(token: str) -> str:
    """Return the opening SYNTH-DATA block delimiter for a run token."""
    return f"<<<SYNTH-DATA-{token}"


def closing_delimiter(token: str) -> str:
    """Return the closing SYNTH-DATA block delimiter for a run token."""
    return f"SYNTH-DATA-{token}>>>"


def bare_delimiter_token(token: str) -> str:
    """Return the bare SYNTH-DATA-<16 hex> token string."""
    return f"SYNTH-DATA-{token}"


def check_delimiter_collision(
    payload: str,
    token: str,
    *,
    block_name: str = "data",
) -> None:
    """Refuse any data payload containing the opening, closing, or bare SYNTH-DATA token."""
    open_d = opening_delimiter(token)
    close_d = closing_delimiter(token)
    bare_d = bare_delimiter_token(token)
    collided: Optional[str] = None
    if open_d in payload:
        collided = "opening"
    elif close_d in payload:
        collided = "closing"
    elif bare_d in payload:
        collided = "token"
    if collided is not None:
        raise SynthTemplateError(
            "delimiter-collision",
            f"data payload {block_name!r} contains the run's SYNTH-DATA delimiter ({collided})",
            exit_code=2,
            detail={"block": block_name, "collision_kind": collided},
        )


def wrap_data_block(
    payload: str,
    token: str,
    *,
    block_name: str = "data",
) -> str:
    """Validate payload for delimiter collision and wrap it inside a SYNTH-DATA block."""
    if not _TOKEN_HEX_RE.match(token):
        raise SynthTemplateError(
            "invalid-delimiter-token",
            f"delimiter token must be 16 lowercase hexadecimal characters (got {token!r})",
            exit_code=2,
        )
    text = str(payload)
    check_delimiter_collision(text, token, block_name=block_name)
    body = text.rstrip("\n")
    if body:
        return f"{opening_delimiter(token)}\n{body}\n{closing_delimiter(token)}"
    return f"{opening_delimiter(token)}\n\n{closing_delimiter(token)}"


def _validate_agy_staged_path(raw_path: str, dispatch_id: str) -> str:
    """Validate an agy worktree-relative staged input path under .aw/state/synth-inputs/<did>/."""
    if not isinstance(raw_path, str) or not raw_path.strip():
        raise SynthTemplateError(
            "template-unsafe",
            "agy staged input path must be a non-empty worktree-relative path",
            exit_code=2,
        )
    cleaned = raw_path.strip()
    if (
        cleaned.startswith("/")
        or cleaned.startswith("\\")
        or _WIN_ABS_PATH_RE.search(cleaned)
        or _FILE_URI_RE.search(cleaned)
    ):
        raise SynthTemplateError(
            "template-unsafe",
            f"agy prompt must not contain absolute paths or file:// URIs: {cleaned!r}",
            exit_code=2,
            detail={"path": cleaned},
        )
    if "\\" in cleaned:
        raise SynthTemplateError(
            "template-unsafe",
            f"agy staged input path must use POSIX separators: {cleaned!r}",
            exit_code=2,
        )
    posix = PurePosixPath(cleaned)
    if ".." in posix.parts:
        raise SynthTemplateError(
            "template-unsafe",
            f"agy staged input path must not contain '..': {cleaned!r}",
            exit_code=2,
        )
    expected_prefix = synth_inputs_dir_for(dispatch_id)
    norm = posix.as_posix()
    if not norm.startswith(expected_prefix) or norm == expected_prefix.rstrip("/"):
        raise SynthTemplateError(
            "template-unsafe",
            f"agy staged input path {norm!r} must stay under {expected_prefix!r}",
            exit_code=2,
            detail={"path": norm, "expected_prefix": expected_prefix},
        )
    return norm


# ==================================================================================================
# 3. Single-pass rendering and pre-dispatch validation (E-02.2, E-02.3, E-02.4)
# ==================================================================================================


def extract_skeleton_and_blocks(
    rendered_text: str,
    token: str,
) -> Tuple[str, List[str]]:
    """Split rendered prompt into skeleton text outside SYNTH-DATA blocks and enclosed blocks.

    Refuses any unclosed opening delimiter, stray closing delimiter, or nested opening delimiter
    with SynthTemplateError('template-unsafe').
    """
    if not _TOKEN_HEX_RE.match(token):
        raise SynthTemplateError(
            "invalid-delimiter-token",
            f"delimiter token must be 16 lowercase hexadecimal characters (got {token!r})",
            exit_code=2,
        )
    open_d = opening_delimiter(token)
    close_d = closing_delimiter(token)
    delim_re = re.compile(f"({re.escape(open_d)}|{re.escape(close_d)})")

    skeleton_parts: List[str] = []
    blocks: List[str] = []
    in_block = False
    pos = 0
    block_start = 0

    for m in delim_re.finditer(rendered_text):
        marker = m.group(1)
        if marker == open_d:
            if in_block:
                raise SynthTemplateError(
                    "template-unsafe",
                    "nested or unclosed SYNTH-DATA opening delimiter in rendered prompt",
                    exit_code=2,
                )
            skeleton_parts.append(rendered_text[pos : m.start()])
            in_block = True
            block_start = m.end()
            pos = m.end()
        else:
            if not in_block:
                raise SynthTemplateError(
                    "template-unsafe",
                    "stray SYNTH-DATA closing delimiter without matching opener",
                    exit_code=2,
                )
            blocks.append(rendered_text[block_start : m.start()])
            in_block = False
            pos = m.end()

    if in_block:
        raise SynthTemplateError(
            "template-unsafe",
            "unclosed SYNTH-DATA block in rendered prompt",
            exit_code=2,
        )

    skeleton_parts.append(rendered_text[pos:])
    return "\n".join(skeleton_parts), blocks


def _find_absolute_paths_in_text(text: str) -> List[str]:
    """Detect absolute local paths or file:// URIs in rendered text (used for agy checks)."""
    found: List[str] = []
    for m in _FILE_URI_RE.finditer(text):
        found.append(m.group(0))
    scrubbed = _URL_RE.sub(" ", text)
    for m in _WIN_ABS_PATH_RE.finditer(scrubbed):
        found.append(m.group(0))
    for m in _POSIX_ABS_PATH_RE.finditer(scrubbed):
        cand = m.group(1)
        if cand != "/":
            found.append(cand)
    return found


def validate_rendered_prompt(
    rendered_text: str,
    *,
    stage: str,
    dispatch_id: str,
    delimiter_token: str,
    runner: str = "oc",
    budget: Optional["_synth_budget.ParticipantBudget"] = None,
    max_input_tokens: Optional[int] = None,
    reserve_fraction: float = 0.5,
) -> Tuple[int, int]:
    """Validate a rendered prompt before writing to <C>/prompts/ or launching a dispatch.

    Checks:
      1. Every opened SYNTH-DATA block is cleanly closed and balanced ('template-unsafe');
      2. Zero unfilled '{{...}}' placeholders remain in the skeleton outside data blocks
         ('template-unfilled');
      3. Skeleton outside data blocks retains the data-block rule, repository non-modification
         rule, exact single outbox path (.aw/state/lane-submissions/<did>/), stage outcome.json
         schema, and (for document-producing stages) '<!-- synth:end -->' ('template-unsafe');
      4. Heuristic token count ceil(len(utf8_bytes)/4) fits participant usable input budget,
         and for 'agy' utf8_bytes <= 96 KiB ('prompt-too-large');
      5. For 'agy', no absolute path or file:// URI appears anywhere in the rendered prompt
         ('template-unsafe').

    Returns (utf8_bytes, estimated_tokens).
    """
    clean_stage = validate_stage_name(stage)
    expected_outbox = outbox_path_for(dispatch_id)

    skeleton, _blocks = extract_skeleton_and_blocks(rendered_text, delimiter_token)

    # 1. Unfilled placeholders strictly in skeleton (data blocks may legitimately contain '{{...}}')
    unfilled = sorted(set(_PLACEHOLDER_RE.findall(skeleton)))
    if unfilled:
        raise SynthTemplateError(
            "template-unfilled",
            f"rendered prompt has unfilled placeholder(s): {', '.join('{{' + k + '}}' for k in unfilled)}",
            exit_code=2,
            detail={"placeholders": unfilled, "stage": clean_stage},
        )

    # 2. Required safety rules in skeleton outside SYNTH-DATA blocks
    if not _DATA_BLOCK_RULE_RE.search(skeleton):
        raise SynthTemplateError(
            "template-unsafe",
            "rendered prompt is missing the required SYNTH-DATA data-not-instructions rule",
            exit_code=2,
            detail={"missing": "data-block-rule", "stage": clean_stage},
        )

    if not _NON_MOD_RULE_RE.search(skeleton):
        raise SynthTemplateError(
            "template-unsafe",
            "rendered prompt is missing the required repository non-modification rule",
            exit_code=2,
            detail={
                "missing": "repository-non-modification-rule",
                "stage": clean_stage,
            },
        )

    if expected_outbox not in skeleton:
        raise SynthTemplateError(
            "template-unsafe",
            f"rendered prompt is missing the exact outbox path {expected_outbox!r}",
            exit_code=2,
            detail={"missing": "outbox-path", "expected_outbox": expected_outbox},
        )

    referenced_outboxes = {
        f"{OUTBOX_SUBDIR}/{m.group(1)}/" for m in _OUTBOX_REF_RE.finditer(skeleton)
    }
    foreign_outboxes = sorted(referenced_outboxes - {expected_outbox})
    if foreign_outboxes:
        raise SynthTemplateError(
            "template-unsafe",
            f"rendered prompt references multiple outbox paths: {', '.join(foreign_outboxes)}",
            exit_code=2,
            detail={
                "expected_outbox": expected_outbox,
                "foreign_outboxes": foreign_outboxes,
            },
        )

    if (
        "outcome.json" not in skeleton
        or '"synth_outcome"' not in skeleton
        or '"input_digest"' not in skeleton
        or '"documents"' not in skeleton
    ):
        raise SynthTemplateError(
            "template-unsafe",
            "rendered prompt is missing the required stage outcome.json schema",
            exit_code=2,
            detail={"missing": "outcome-schema", "stage": clean_stage},
        )

    if clean_stage in DOCUMENT_PRODUCING_STAGES and END_MARKER not in skeleton:
        raise SynthTemplateError(
            "template-unsafe",
            f"document-producing stage {clean_stage!r} prompt is missing the {END_MARKER} rule",
            exit_code=2,
            detail={"missing": "end-marker-rule", "stage": clean_stage},
        )

    # 3. UTF-8 byte count, agy 96 KiB ceiling, agy absolute-path prohibition, and token budget
    encoded = rendered_text.encode("utf-8")
    utf8_bytes = len(encoded)
    estimated_tokens = math.ceil(utf8_bytes / 4)

    eff_runner = str(runner or "oc").strip().lower()
    if eff_runner == "agy":
        if utf8_bytes > AGY_MAX_PROMPT_BYTES:
            raise SynthTemplateError(
                "prompt-too-large",
                f"agy rendered prompt is {utf8_bytes} UTF-8 bytes, exceeding the "
                f"{AGY_MAX_PROMPT_BYTES}-byte (96 KiB) -p ceiling",
                exit_code=2,
                detail={
                    "runner": "agy",
                    "utf8_bytes": utf8_bytes,
                    "max_bytes": AGY_MAX_PROMPT_BYTES,
                },
            )
        abs_hits = _find_absolute_paths_in_text(rendered_text)
        if abs_hits:
            raise SynthTemplateError(
                "template-unsafe",
                f"agy rendered prompt must not contain absolute paths or file:// URIs "
                f"(found: {', '.join(abs_hits[:3])})",
                exit_code=2,
                detail={"runner": "agy", "absolute_paths": abs_hits[:5]},
            )

    usable_tokens: Optional[float] = None
    if budget is not None:
        usable_tokens = float(budget.usable_input_tokens)
    elif max_input_tokens is not None:
        usable_tokens = float(max_input_tokens) * (1.0 - float(reserve_fraction))

    if usable_tokens is not None and estimated_tokens > usable_tokens:
        raise SynthTemplateError(
            "prompt-too-large",
            f"rendered prompt heuristic size ({estimated_tokens} tokens) exceeds "
            f"participant usable budget ({usable_tokens:.0f} tokens)",
            exit_code=2,
            detail={
                "estimated_tokens": estimated_tokens,
                "usable_input_tokens": usable_tokens,
                "utf8_bytes": utf8_bytes,
            },
        )

    return utf8_bytes, estimated_tokens


def render_prompt(
    stage: str,
    *,
    run_id: str,
    dispatch_id: str,
    input_digest: str,
    source_commit: str,
    delimiter_token: Optional[str] = None,
    token_fn: Optional[Callable[[], str]] = None,
    data_blocks: Optional[Mapping[str, Optional[str]]] = None,
    staged_input_paths: Optional[Mapping[str, str]] = None,
    variables: Optional[Mapping[str, Optional[Any]]] = None,
    runner: str = "oc",
    repo_root: Optional[Path] = None,
    template_dir: Optional[Union[str, Path]] = None,
    use_project_policy: bool = True,
    template: Optional[LoadedTemplate] = None,
    budget: Optional["_synth_budget.ParticipantBudget"] = None,
    max_input_tokens: Optional[int] = None,
    reserve_fraction: float = 0.5,
) -> RenderedPrompt:
    """Render and validate a stage prompt using single-pass placeholder substitution.

    - All entries in ``data_blocks`` (and ``staged_input_paths`` for ``agy``) are scanned for
      delimiter collisions and wrapped exclusively inside ``<<<SYNTH-DATA-<16 hex>`` ...
      ``SYNTH-DATA-<16 hex>>>>`` blocks.
    - Single-pass ``re.sub`` ensures literal ``{{...}}`` inside untrusted data payloads is
      never expanded and never triggers false ``template-unfilled`` refusals.
    - When ``runner == "agy"``, ``staged_input_paths`` references under
      ``.aw/state/synth-inputs/<did>/`` are rendered instead of inlining large documents; any
      raw ``data_blocks`` also passed are still checked for delimiter collision before choosing
      the relative path reference, and the final prompt is checked for zero absolute paths and
      the 96 KiB UTF-8 byte ceiling.
    """
    clean_stage = validate_stage_name(stage)
    eff_template = (
        template
        if template is not None
        else load_template(
            clean_stage,
            repo_root=repo_root,
            template_dir=template_dir,
            use_project_policy=use_project_policy,
        )
    )
    token = (
        generate_delimiter_token(token_fn=lambda: str(delimiter_token))
        if delimiter_token is not None
        else generate_delimiter_token(token_fn=token_fn)
    )
    outbox_path = outbox_path_for(dispatch_id)
    eff_runner = str(runner or "oc").strip().lower()

    # Build skeleton variables (None means intentionally omitted -> caught if referenced)
    subst: Dict[str, str] = {
        "run_id": str(run_id),
        "dispatch_id": str(dispatch_id),
        "stage": clean_stage,
        "outbox_path": outbox_path,
        "input_digest": str(input_digest),
        "source_commit": str(source_commit),
    }

    if variables is not None:
        for k, v in variables.items():
            if v is None:
                continue
            val_str = str(v)
            check_delimiter_collision(val_str, token, block_name=f"variable:{k}")
            subst[str(k)] = val_str

    raw_data = dict(data_blocks or {})
    raw_staged = dict(staged_input_paths or {})

    # Always scan all supplied raw data payloads for delimiter collisions (even when agy stages them)
    for key, payload in raw_data.items():
        if payload is not None:
            check_delimiter_collision(str(payload), token, block_name=str(key))

    if eff_runner == "agy" and raw_staged:
        for key, rel_path in raw_staged.items():
            safe_rel = _validate_agy_staged_path(rel_path, dispatch_id)
            ref_payload = (
                f"Read worktree-relative staged input file ({key}): {safe_rel}"
            )
            subst[str(key)] = wrap_data_block(ref_payload, token, block_name=str(key))
        # Any remaining non-staged data blocks (e.g. small metadata blocks) are still wrapped
        for key, payload in raw_data.items():
            if str(key) in subst or payload is None:
                continue
            subst[str(key)] = wrap_data_block(str(payload), token, block_name=str(key))
    else:
        for key, payload in raw_data.items():
            if payload is None:
                continue
            subst[str(key)] = wrap_data_block(str(payload), token, block_name=str(key))
        for key, rel_path in raw_staged.items():
            if str(key) in subst:
                continue
            safe_rel = _validate_agy_staged_path(rel_path, dispatch_id)
            ref_payload = (
                f"Read worktree-relative staged input file ({key}): {safe_rel}"
            )
            subst[str(key)] = wrap_data_block(ref_payload, token, block_name=str(key))

    # Single-pass replacement: values inserted here are NEVER re-scanned for '{{...}}'
    def _replace_once(match: re.Match[str]) -> str:
        key = match.group(1)
        if key in subst:
            return subst[key]
        return match.group(0)

    rendered_text = _PLACEHOLDER_RE.sub(_replace_once, eff_template.text)

    utf8_bytes, estimated_tokens = validate_rendered_prompt(
        rendered_text,
        stage=clean_stage,
        dispatch_id=dispatch_id,
        delimiter_token=token,
        runner=eff_runner,
        budget=budget,
        max_input_tokens=max_input_tokens,
        reserve_fraction=reserve_fraction,
    )

    return RenderedPrompt(
        stage=clean_stage,
        template=eff_template,
        runner=eff_runner,
        dispatch_id=dispatch_id,
        outbox_path=outbox_path,
        delimiter_token=token,
        text=rendered_text,
        utf8_bytes=utf8_bytes,
        sha256=_sha256_text(rendered_text),
        estimated_tokens=estimated_tokens,
    )


# ==================================================================================================
# 4. Injectable prompt_renderer adapter for synth_freeze.freeze_run (E-02.1)
# ==================================================================================================


def _format_obligations_text(obligations: Sequence[Any]) -> str:
    lines: List[str] = []
    for ob in obligations:
        if hasattr(ob, "id"):
            lines.append(f"- {ob.id} ({ob.section}): {ob.text}")
        elif isinstance(ob, Mapping):
            lines.append(
                f"- {ob.get('id', '')} ({ob.get('section', '')}): {ob.get('text', '')}"
            )
    return "\n".join(lines) if lines else "(none)"


def _compute_prepare_input_digest(
    *,
    brief_body: str,
    obligations_text: str,
    packet: Mapping[str, Any],
    source_commit: str,
    as_of: str,
) -> str:
    payload = json.dumps(
        {
            "brief_body": brief_body,
            "obligations": obligations_text,
            "packet": dict(packet),
            "source_commit": source_commit,
            "as_of": as_of,
        },
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return f"sha256:{hashlib.sha256(payload).hexdigest()}"


def make_prompt_renderer(
    *,
    repo_root: Path,
    template_dir: Optional[Union[str, Path]] = None,
    use_project_policy: bool = True,
    delimiter_token: Optional[str] = None,
    token_fn: Optional[Callable[[], str]] = None,
) -> "_synth_freeze.PromptRenderer":
    """Return a PromptRenderer callback compatible with synth_freeze.freeze_run(--prepare-only)."""
    repo = Path(repo_root)

    def _renderer(ctx: "_synth_freeze.PromptRenderContext") -> Dict[str, str]:
        stage = "generate-spec" if ctx.kind == "spec" else "generate-research"
        run_token = (
            generate_delimiter_token(token_fn=lambda: str(delimiter_token))
            if delimiter_token is not None
            else generate_delimiter_token(token_fn=token_fn)
        )
        obligations_text = _format_obligations_text(ctx.obligations)
        packet_json = json.dumps(ctx.packet, indent=2, sort_keys=True)
        ext_sources = ctx.packet.get("external_sources") or []
        sources_text = (
            json.dumps(ext_sources, indent=2, sort_keys=True) if ext_sources else "None"
        )
        input_digest = _compute_prepare_input_digest(
            brief_body=ctx.brief_body,
            obligations_text=obligations_text,
            packet=ctx.packet,
            source_commit=ctx.source_commit,
            as_of=ctx.as_of,
        )

        raw_participants = ctx.resolved_config.get("participants") or []
        if not isinstance(raw_participants, Sequence) or not raw_participants:
            raise SynthTemplateError(
                "template-unsafe",
                "resolved_config.participants must be a non-empty sequence for prompt rendering",
                exit_code=2,
            )

        out: Dict[str, str] = {}
        for idx, participant in enumerate(raw_participants, start=1):
            p_map = participant if isinstance(participant, Mapping) else {}
            label = str(p_map.get("label") or f"p{idx}").strip()
            launch = (
                p_map.get("launch") if isinstance(p_map.get("launch"), Mapping) else {}
            )
            runner = (
                str(launch.get("runner") or p_map.get("runner") or "oc").strip().lower()
            )
            budget_map = (
                p_map.get("budget") if isinstance(p_map.get("budget"), Mapping) else {}
            )
            max_in_raw = budget_map.get("max_input_tokens")
            max_in: Optional[int] = (
                int(max_in_raw)
                if isinstance(max_in_raw, int) and not isinstance(max_in_raw, bool)
                else None
            )
            res_raw = budget_map.get("reserve_fraction")
            res_frac = (
                float(res_raw)
                if isinstance(res_raw, (int, float)) and not isinstance(res_raw, bool)
                else 0.5
            )
            task_size = str(budget_map.get("task_size") or "normal")
            budget_summary = (
                f"max_input_tokens={max_in or 'default'}, "
                f"reserve_fraction={res_frac}, task_size={task_size}"
            )

            did = f"d{idx:03d}"
            staged_paths: Optional[Dict[str, str]] = None
            if runner == "agy":
                prefix = synth_inputs_dir_for(did)
                staged_paths = {
                    "brief": f"{prefix}brief.md",
                    "obligations": f"{prefix}obligations.json",
                    "packet": f"{prefix}packet.json",
                    "sources": f"{prefix}sources.json",
                }

            rendered = render_prompt(
                stage,
                run_id=ctx.run_id,
                dispatch_id=did,
                input_digest=input_digest,
                source_commit=ctx.source_commit,
                delimiter_token=run_token,
                data_blocks={
                    "brief": ctx.brief_body,
                    "obligations": obligations_text,
                    "packet": packet_json,
                    "sources": sources_text,
                },
                staged_input_paths=staged_paths,
                variables={
                    "as_of": ctx.as_of,
                    "budget_summary": budget_summary,
                    "unit_assignment": "all obligations (unsplit)",
                },
                runner=runner,
                repo_root=repo,
                template_dir=template_dir,
                use_project_policy=use_project_policy,
                max_input_tokens=max_in,
                reserve_fraction=res_frac,
            )
            fname = f"{did}-generate-{label}.md"
            out[fname] = rendered.text

        return out

    return _renderer
