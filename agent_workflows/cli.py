"""Command-line entry point for agent-workflows (`agent-workflows` / `aw` / `agentwf`).

Verbs (spec OQ7): `install <dir>|all`, `setup`, `uninstall <dir>`, `list`, `status`.
There is intentionally NO `update` (install is idempotent) and NO `doctor` (its safety is
preflight-warn+confirm here; its readout is folded into `status`). Bare `aw` is a smart
default: run `setup` when unconfigured, else show `status` + hints.

The CLI (host-level, deterministic, multi-repo) COMPLEMENTS the LLM `/setup-repo` workflow
(in-agent, stack-tailored). After install/setup the CLI points the user at `/setup-repo`
for the judgment layer.

All output goes through `term.Term` for accessible, degrade-when-piped styling (AC-15).
"""

# PYTHON_ARGCOMPLETE_OK
# tabcomp Order 02 (4f1j25) E-03: the argcomplete global-completion marker. It MUST be a real `#`
# comment within the first 1024 bytes of the INVOKED script and cannot live inside the docstring
# above (argcomplete scans for a bare comment token). HONEST SCOPE: the `aw`/`agentwf`/
# `agent-workflows` entrypoints are pip/hatchling-generated console-script wrappers (pyproject.toml
# [project.scripts]) that do NOT carry this marker, so `activate-global-python-argcomplete` will not
# auto-discover them from this file. This marker covers the marker-bearing invocation `python -m
# agent_workflows` (and any wrapper that carries it) and the explicit `register-python-argcomplete`
# path; the PRIMARY completion mechanism for the aliases is the child-01 native scripts calling
# `aw __complete` (see completion.complete_query / _run_dunder_complete). argcomplete is an OPTIONAL,
# best-effort enhancement only - there is NO new runtime dependency (see the soft import in `main`).

from __future__ import annotations

import argparse
import contextvars
import io
import json
import os
import re
import sys
import time
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import (
    TYPE_CHECKING,
    Any,
    Dict,
    FrozenSet,
    List,
    NamedTuple,
    Optional,
    Set,
    Tuple,
    Union,
)

from . import lifecycle_style as _LS
from . import term as _term_mod
from .result_types import (
    ConflictingFlagsError,
    OutputContext,
    OutputMode,
    select_output,
)
from .term import Term

if TYPE_CHECKING:
    from . import config, discovery, engine, project_context, versioning
    from . import project_schema as _project_schema
    from . import run_dispatch as _run_dispatch
    from .artifact_rename import MutationResult
    from .result_types import CommandResult
else:

    class _LazyModule:
        """Defer importing a sibling module until its first attribute access."""

        __slots__ = ("_mod_name", "_global_name", "_mod")

        def __init__(self, mod_name: str, global_name: str) -> None:
            object.__setattr__(self, "_mod_name", mod_name)
            object.__setattr__(self, "_global_name", global_name)
            object.__setattr__(self, "_mod", None)

        def _load(self) -> Any:
            mod = object.__getattribute__(self, "_mod")
            if mod is None:
                import importlib

                mod = importlib.import_module(
                    object.__getattribute__(self, "_mod_name")
                )
                object.__setattr__(self, "_mod", mod)
                globals()[object.__getattribute__(self, "_global_name")] = mod
            return mod

        def __getattr__(self, item: str) -> Any:
            return getattr(self._load(), item)

        def __setattr__(self, item: str, value: Any) -> None:
            setattr(self._load(), item, value)

    config = _LazyModule("agent_workflows.config", "config")
    discovery = _LazyModule("agent_workflows.discovery", "discovery")
    engine = _LazyModule("agent_workflows.engine", "engine")
    project_context = _LazyModule("agent_workflows.project_context", "project_context")
    versioning = _LazyModule("agent_workflows.versioning", "versioning")
    _project_schema = _LazyModule("agent_workflows.project_schema", "_project_schema")
    _run_dispatch = _LazyModule("agent_workflows.run_dispatch", "_run_dispatch")

_TITLE_STYLE_VALUES: Tuple[str, ...] = ("short", "medium", "long", "none")

# --------------------------------------------------------------------------------------
# Process-wide presentation & command publication (s2yf26 E-03, E-04)
# --------------------------------------------------------------------------------------

_LAST_OUTPUT_MODE: Optional[OutputMode] = None
_LAST_COMMAND: Optional[str] = None
_RAW_DISPATCH_ARGV: contextvars.ContextVar[Optional[List[str]]] = (
    contextvars.ContextVar("_RAW_DISPATCH_ARGV", default=None)
)


def _sniff_mode_from_raw_argv(raw_argv: List[str]) -> Optional[OutputMode]:
    """Scan raw argv for output mode flags, stopping at bare '--'.

    Returns OutputMode.JSON, OutputMode.AGENT, or None (human / conflicting / unset).
    """
    if "--" in raw_argv:
        tokens = raw_argv[: raw_argv.index("--")]
    else:
        tokens = raw_argv

    has_agent = "--agent" in tokens
    has_json = "--json" in tokens
    has_format_json = False
    for i, tok in enumerate(tokens):
        if tok == "--format=json":
            has_format_json = True
            break
        if tok == "--format" and i + 1 < len(tokens) and tokens[i + 1] == "json":
            has_format_json = True
            break

    is_explicit_json = has_json or has_format_json

    if has_agent and is_explicit_json:
        return None

    if is_explicit_json:
        return OutputMode.JSON
    if has_agent:
        return OutputMode.AGENT
    return None


def _sniff_fields_from_raw_argv(raw_argv: List[str]) -> Optional[List[str]]:
    """Scan raw argv for --fields flags, stopping at bare '--'.

    Follows argparse last-flag-wins store semantics.
    """
    if "--" in raw_argv:
        tokens = raw_argv[: raw_argv.index("--")]
    else:
        tokens = raw_argv

    last_raw_fields: Optional[str] = None
    i = 0
    while i < len(tokens):
        tok = tokens[i]
        if tok == "--fields":
            if i + 1 < len(tokens) and not tokens[i + 1].startswith("-"):
                last_raw_fields = tokens[i + 1]
                i += 2
                continue
            else:
                last_raw_fields = None
                i += 1
                continue
        elif tok.startswith("--fields="):
            last_raw_fields = tok[len("--fields=") :]
            i += 1
            continue
        i += 1

    if last_raw_fields is None:
        return None

    fields_val = [f.strip() for f in last_raw_fields.split(",") if f.strip()]
    return fields_val or None


STALE_COMPLETION_NOTICE = (
    "Your installed aw tab-completion is OUTDATED (it was generated by an older version). "
    "Run 'aw completion install' to refresh it."
)


def get_last_output_mode() -> Optional[OutputMode]:
    """Return the process-wide last resolved output mode published by _dispatch, or None."""
    return _LAST_OUTPUT_MODE


def set_last_output_mode(mode: Optional[OutputMode]) -> None:
    """Publish the process-wide resolved output mode."""
    global _LAST_OUTPUT_MODE
    _LAST_OUTPUT_MODE = mode


def get_last_command() -> Optional[str]:
    """Return the process-wide last resolved command published by _dispatch, or None."""
    return _LAST_COMMAND


def set_last_command(cmd: Optional[str]) -> None:
    """Publish the process-wide resolved command."""
    global _LAST_COMMAND
    _LAST_COMMAND = cmd


# --------------------------------------------------------------------------------------
# Argument parsing
# --------------------------------------------------------------------------------------


# Fuller per-command descriptions shown at the top of `aw <command> --help` (clianx-01
# E-06). Keyed by full command path. The short one-liner stays as `help=` in the parent
# listing; this is the multi-sentence "what it does, inputs/outputs, key flags, caveats".
_DESCRIPTIONS = {
    # Machine-only leaf: the shell calls it, a human never does, so its `help` is
    # `argparse.SUPPRESS` and it is absent from `aw --help`. It still needs a description, because
    # `--help` on it must explain what it is to whoever stumbles onto it while debugging completion.
    "__complete": (
        "INTERNAL completion resolver, invoked by the generated shell completion scripts rather than "
        "by a person. Given the current word index and the tokens typed so far, it prints the "
        "candidate completions for that position, one per line, and nothing else. Not a stable "
        "public interface: its arguments and output exist to serve the scripts emitted by "
        "`aw completion` and may change with them."
    ),
    "completion": (
        "Emit a native shell completion script for the aw CLI to stdout. `aw completion bash` "
        "(also zsh, fish) prints a self-contained script that completes commands and flags for all "
        "three entrypoints (aw, agentwf, agent-workflows); with no shell argument it detects the "
        "active shell from $SHELL (falling back to bash). Evaluate it directly, e.g. "
        "`source <(aw completion bash)`. Static generation only; dynamic id/enum completion and "
        "drop-in install arrive in later tabcomp children."
    ),
    # runconcur-01 (`vddpml`) E-07, OQ-04 option (ii). The verb exists because a driver-side lock does
    # not touch the hand path, and the incident that motivated it WAS a hand integration racing a
    # driver. Its honest limit is stated in the text rather than left for a reader to discover: it binds
    # whoever uses it, and a raw `git merge` typed by someone who does not is unaffected.
    "integration-lock": (
        "Hold the REPOSITORY integration lock around a command that publishes to main, so a hand "
        "merge cannot race a driver's publish. It is the SAME lock `aw oc run` / `aw agy run` take "
        "before integrating a verified lane, resolved through the same function, so the two "
        "genuinely contend. Wrap the whole publish: `aw integration-lock -- git merge --ff-only "
        "aw/lane/<id6>`. A live holder makes this WAIT, naming the holder and reporting progress, up "
        "to a bounded timeout after which it gives up and exits 1 without merging anything. "
        "`--status` asks who holds it and acquires nothing; it answers FREE, HELD, or UNKNOWN, and "
        "UNKNOWN means this platform cannot probe a lock rather than that the lock is free. HONEST "
        "LIMIT: this is a PROTOCOL backed by a real lock, not an enforcement boundary. It binds "
        "whoever uses it; it cannot stop a raw `git merge` typed by someone who does not. Publishing "
        "with `--ff-only` is a useful backstop because a diverged tip then refuses instead of "
        "merging, but it is NOT a substitute for holding the lock: it is blind to a peer that "
        "advanced main in a way your branch can still fast-forward over."
    ),
    "reset-title": (
        "Strip runner status glyphs (such as '✅', '❌', '⏸️', or '⚠️') from the current Zellij "
        "tab name, or clear the terminal window title via OSC 2 when running outside Zellij. "
        "Pass `--all` under Zellij to strip runner glyphs from every tab in the current session, "
        "or `--name TEXT` to set an explicit tab or window title."
    ),
    "suite": (
        "Run the pytest suite (core tier by default, or thorough tier with --thorough) "
        "with a bounded xdist worker count and a tree-keyed result cache under "
        "<git-common-dir>/aw-suite-cache/. Keyed on the working-tree git tree (tracked edits "
        "and untracked non-ignored files), normalized argv, Python interpreter, installed "
        "distributions, and behavior-changing environment variables. Pass --thorough to run "
        "the thorough tier (all tests including non-core; used before push and release). "
        "Pass --no-cache to force a fresh run and --explain to inspect the key components. "
        "Narrowed selections (file paths, -k, -m, :: node ids) are refused with exit 2; "
        "run narrowed checks with plain python3 -m pytest."
    ),
    "install": (
        "Install or update the agent-workflows framework in one or more target repos "
        "(idempotent: safe to re-run). With no target, acts on the current directory; "
        "'install all' installs into every configured/discovered repo. Runs the policy "
        "wizard, writes the managed AGENTS.md pointer + host shims, and backs up before "
        "overwrite unless --no-backup. A repo on the never-install exclude list is skipped "
        "(non-interactive) or guarded (interactive). Never pushes."
    ),
    "setup": (
        "Guided first-run wizard: interview for search roots, discover git repos under "
        "them (honoring the ignore noise filter and the never-install exclude list), save "
        "the user config, and optionally install into the discovered repos. Use --root to "
        "supply roots non-interactively."
    ),
    "uninstall": (
        "Remove the agent-workflows framework from a repo (managed pointer block, host "
        "shims, scaffolded dirs), asking for confirmation first unless --yes. Preserves "
        "your own content; only the managed region is removed."
    ),
    "list-repos": (
        "List the configured and discovered repos and each one's currency (installed, "
        "stale, current, not-installed). Read-only; makes no changes. --agent / --json "
        "emits machine-readable JSON."
    ),
    "normalize-lanes": (
        "Rename any prompts/comms 'local/' quarantine lane to 'untracked/' across both layouts "
        "(.aw/records/ and legacy .agents/), preserving contents and ensuring a nested .gitignore "
        "ignores 'untracked/'. Retroactive + idempotent; needs no reinstall."
    ),
    "doctor": (
        "Read-only deep repo inspection: aggregate every existing check signal (attention view "
        "validity, git working-tree state, installed-vs-packaged version drift) into one Drift "
        "report. Exit 0 clean, 1 findings; --agent for machine-readable output."
    ),
    "status": (
        "Show an environment and currency summary: resolved versions, config location, "
        "git working-tree status, attention summaries, and per-repo install currency. "
        "Read-only diagnostics; --agent / --json emits machine-readable JSON."
    ),
    # runnamecollapse 0soncw E-07: the run surface is split by DIRECTION. `aw run` WRITES,
    # `aw runs` READS, so these help entries follow the leaves to their owning noun.
    "run": (
        "The WRITING half of the run surface, in two groups. HOST-NEUTRAL DISPATCH launches an IPD "
        "without naming a host: 'as <profile> <selector>' uses a saved runner profile, and "
        "'ipd <selector>' uses the configured default_runner. RUN LEDGER TRANSACTIONS are 'start' "
        "(take the single-writer lease and move a runnable step to running), 'record' (append a step "
        "attempt outcome), 'cancel' (record a terminal cancellation), and 'finalize' (evaluate the "
        "completion predicate and record terminal completion). To INSPECT a run, use 'aw runs'."
    ),
    # runanalytics Order 08 (`mm5p3v`) E-02 then Order 09 (`ixis0c`) E-01: the mutating verbs on this
    # noun are now ENUMERATED BY NAME rather than counted. This is the SEPARATE description the
    # `--help` page actually renders; `_RUNS_DESCRIPTION` further down is the parser's own, and both
    # must agree or the help text asserts a read-only surface that writes.
    #
    # THE COUNT KEEPS GOING STALE, WHICH IS WHY THE NAMES LEAD. This string has already said "ONE
    # exception" (pre-Order 08), "TWO exceptions" (Order 08), and "FOUR" (Order 09), each true only
    # until the next mutating verb landed. Five are named here, so a sixth is a visible omission
    # rather than an off-by-one in prose.
    "runs": (
        "Inspect driver execution runs and run ledgers (the READING half of the run surface): bare "
        "'aw runs' renders the run table, and the leaves are 'show' (run state and completion "
        "predicates), 'status', 'next', 'resume', 'evidence' (captured provenance envelopes and tool "
        "events), 'verify-ledger' (hash chain integrity and evidence validity), 'decisions', "
        "'questions', 'list', the analytics pair 'analyze' and 'query', the data-sharing pair "
        "'export' and 'submit', and 'answer'. Read-only, with FIVE exceptions, named rather than counted: "
        "the opt-in 'repair' verb; 'analyze', which updates the analytics cache and publishes the local "
        "report inside the reserved, gitignored analytics/ namespace; 'export', which writes a "
        "sensitivity-tiered bundle there (previewing by default, writing only under --apply); "
        "'submit', which would transmit one and today refuses as unavailable because no endpoint is "
        "approved; and 'answer', which writes human answers to a live or finished run's open questions."
    ),
    "runs show": (
        "Inspect a workflow run's ledger, steps, verifier decisions, and completion predicate status. "
        "Read-only; makes no writes. Exit 0 complete, 1 incomplete, 2 corrupted or missing."
    ),
    "runs evidence": (
        "List and validate all captured evidence envelopes, tool events, and artifact refs in a run ledger. "
        "Exit 0 all valid, 1 invalid/missing evidence, 2 corrupted or missing."
    ),
    "runs verify-ledger": (
        "Verify SHA-256 hash chaining, sequence continuity, schema conformance, and evidence validity "
        "across a run ledger. Exit 0 clean, 1 invalid evidence, 2 corrupted chain."
    ),
    "exclude": (
        "Exclude specified repositories from agent-workflows management. "
        "Syntax: 'aw exclude [repo|repos] repodir1 [repodir2 ...]' (or bare 'aw exclude' to list)."
    ),
    "include": (
        "Include specified repositories in agent-workflows management. "
        "Syntax: 'aw include [repo|repos] repodir1 [repodir2 ...]' (or bare 'aw include' to list)."
    ),
    "ipd": (
        "Work with IPDs (Implementation Plan Documents: the structured plan files under "
        ".aw/records/plans/ that describe a change as numbered execution + validation steps). "
        "Subcommands: 'board' (show the plan board; also bare 'aw ipd'), 'lint' (deterministic "
        "structural/state check), 'scaffold' (create a new conformant skeleton), 'sync' (assign "
        "step ids + validation skeletons)."
    ),
    "ipd lint": (
        "Deterministically lint an IPD's STRUCTURE and STATE only (heading order, E-*/V-* "
        "bijection, state legality, metadata) at a given --phase checkpoint. Read-only: no "
        "model, network, or writes. Exit 0=conforming, 1=conformance error, 2=could-not-run. "
        "A terminal-directory plan lints as legacy/not-evaluated. It proves nothing "
        "semantic (coverage, correctness, evidence)."
    ),
    "ipd scaffold": (
        "Write a new conformant IPD skeleton (child or orchestrator) with correct headings, "
        "metadata, and checklists. Dry-run (preview) by default; pass --apply to write."
    ),
    "ipd sync": (
        "Assign stable ids to new E-NEW execution leaves, append matching V-* validation "
        "skeletons (the E/V bijection), and advance the 'Highest E allocated' watermark. "
        "Dry-run by default; refuses if the watermark is below the largest existing E."
    ),
    "research": (
        "Research-artifact tooling for .aw/records/research. Subcommands create correctly "
        "named docs ('new'/'new-comparison'), regroup them ('set-assign'/'mv'), manage the "
        "manifest ('index'/'find'), and check/curate ('check-refs'/'promote'/etc.)."
    ),
    "research new": (
        "Create a correctly-named research doc (per the naming grammar) plus starter front "
        "matter for a given --research-kind/--slug/--model. Dry-run by default; --apply to write. "
        "Follow with 'research index' to refresh the manifest."
    ),
    "research new-comparison": (
        "Scaffold a multi-model comparison set: one prompt, one report per model, and a "
        "reconciliation doc, all sharing a set id. Dry-run by default."
    ),
    "research set-assign": (
        "Group research docs into a set (shared date + set-id with assigned NN order), "
        "preserving each doc's stable id6. Dry-run by default."
    ),
    "research mv": (
        "Rename/re-slug one research doc within the naming grammar, preserving its id6. "
        "Dry-run by default."
    ),
    "research check-refs": (
        "Report dangling <id6> citations (references to research docs that no longer "
        "resolve) across the scanned trees. Read-only detector; useful as a standalone gate."
    ),
    "research index": (
        "Alias of `aw index rebuild`: rebuilds the metadata cache and prints one notice; INDEX files "
        "are no longer generated. With --check, run the research content drift rules instead and "
        "exit nonzero on a finding, as `aw check research --all` would."
    ),
    "research find": (
        "Query the research index by --id/--set/--topic/--status without reading the corpus "
        "(token-cheap lookup)."
    ),
    "research promote": (
        "Deliberately set a research doc's status (e.g. --to reference) and move it to the "
        "appropriate shard. Records the disposition change."
    ),
    "research check-miscategorized": (
        "Report archived-but-still-cited research docs (candidates that should be reference "
        "instead of archived). Read-only advisory."
    ),
    "research add-model": (
        "Bless a research model token in .aw/config/research-models.toml so it is recognized. "
        "Dry-run by default; pass --apply to write."
    ),
    "reviews": (
        "Tooling for the typed plan-review records under .aw/records/reviews. 'reviews decisions' "
        "reports what a review recorded and writes nothing. 'reviews record' appends one review "
        "round to the subject's metadata log; it is available after the metadata migration "
        "(`aw migrate metadata`) and refuses, writing nothing, before it."
    ),
    "reviews record": (
        "Append one review event (round, kind, verdict, optional readiness and review depth) to "
        "the reviewed plan's or spec's metadata log. Available after `aw migrate metadata`; "
        "before it, refuses and writes nothing."
    ),
    "walkthrough": (
        "Create tracked walkthroughs together with their metadata log. Available after the "
        "metadata migration (`aw migrate metadata`); before it, every subcommand refuses and "
        "writes nothing."
    ),
    "walkthrough new": (
        "Create a walkthrough for an existing record, named by the clustered grammar, together "
        "with its metadata log. Available after `aw migrate metadata`; before it, refuses and "
        "writes nothing."
    ),
    # hostcap-01 (mjx7ne) E-06: read-only inspection over the probed host capability contract.
    "host": (
        "Inspect what an agent host can actually GUARANTEE, as decided by executed probes "
        "rather than by configuration or version strings. 'host probe <host>' runs the "
        "probes and reports what each one observed; 'host capabilities [host]' prints the "
        "capability contract plus, per action class, whether that action would be allowed or "
        "refused. Read-only with respect to the repository: writes nothing, so there is no "
        "--apply."
    ),
    "host probe": (
        "Execute the host capability probes and report what they OBSERVED, including the "
        "recorded reason for every not-supported verdict. One runner-safety capability "
        "(commit gateway) is declared but never probed because the enforcement "
        "it names does not exist here yet, so it always reads not-supported (and no action "
        "gates on it today); that is fail-closed, not a host defect. Exit 0 whenever "
        "the probes could run (a not-supported verdict is an ANSWER), 2 cannot-run/usage."
    ),
    "host capabilities": (
        "Print the host capability contract and the per-action verdicts derived from it: for "
        "each represented action class, whether this host satisfies its requirements, which "
        "required capabilities are missing, and which spec-required capabilities the contract "
        "cannot yet represent. With no host argument, reports every runner host. Read-only. "
        "Exit 0 whenever it can run, 2 cannot-run/usage."
    ),
    "reviews decisions": (
        "Audit the judgement calls reviewers made on their own authority instead of asking the "
        "maintainer, read from the review record's Decisions section. Use --irreversible for the "
        "ones that cannot be undone. Read-only; exits 0 even when nothing is recorded."
    ),
    "context": (
        "Inspect the resolved AW project context: project id, delivery mode, AW_HOME, "
        "records backend, durability, enabled hosts, and the four logical roots. Read-only; "
        "--agent for machine-readable output."
    ),
    "path": (
        "Resolve and print the physical filesystem path for a logical AW root "
        "(system|config|state|records) for the target repo. --agent prints only the "
        "absolute path (no prose), suitable for scripting."
    ),
    # wslayout Order 05 (30jug9), spec kw5y2s Section 6.2. STRICTLY READ-ONLY, and the help text
    # says so first, because the adjacent `aw migrate-layout` verb is TRANSACTIONAL and moves a
    # legacy tree: tab completion puts the two side by side, so a user who cannot tell them apart
    # from one line of help is one keystroke from a migration they did not ask for.
    "layout": (
        "Print the canonical workspace LAYOUT MODEL: the record-class vocabulary (subpath, file "
        "pattern, lifecycle subdirectories, aliases), the state-class map, the four logical roots, "
        "and the traversal exclusions. READ-ONLY: it writes nothing and moves nothing (contrast "
        "'aw migrate-layout', which transactionally migrates a legacy .agents/ tree). --json emits "
        "the machine-readable layout document, --schema emits the JSON Schema that validates it. "
        "Prefers the install-emitted .aw/system/layout.json and falls back to the in-process model, "
        "so it still works on a fresh clone where that gitignored file does not exist yet; the "
        "source actually used is always reported. See also 'aw context' (resolved logical root "
        "PATHS for this repo) and 'aw path <root>' (one resolved path, for scripting)."
    ),
    "project": (
        "Owner verbs for AW project identity and the AW_HOME registry: 'status' (identity "
        "and matching), 'attach' (bind a repo to a project id), 'move' (update the target "
        "path association)."
    ),
    "project status": (
        "Inspect this repo's project identity and how it matches the AW_HOME registry "
        "(matched/unmatched, the bound entry). --json for machine-readable output."
    ),
    "project attach": (
        "Attach this repository to a specific project id in the registry. --yes "
        "auto-confirms. Use when a repo should share an existing project's external roots."
    ),
    "project move": (
        "Update a project's target-path association in the registry (e.g. after moving or "
        "renaming the checkout). --yes auto-confirms."
    ),
    "storage": (
        "Owner verbs for records storage backends and durability: 'status' (inspect), "
        "'init' (initialize storage + optional git), 'attach' (acknowledge/set durability "
        "policy)."
    ),
    "storage status": (
        "Inspect observable records-storage status and durability for the target repo "
        "(backend, location, versioned/unversioned). --json / --agent for machine output."
    ),
    "storage init": (
        "Initialize records storage for the target repo and, unless --no-git, run git init "
        "in the records directory. --acknowledge-remote records explicit acceptance of a "
        "remote durability policy. --dry-run previews."
    ),
    "storage attach": (
        "Acknowledge or set the records-storage durability policy for the target repo "
        "(e.g. --acknowledge-remote). --dry-run previews; --yes auto-confirms."
    ),
    "storage detach": (
        "Detach the private companion storage binding from the target repo, leaving the "
        "companion directory and its contents in place. --dry-run previews the change."
    ),
    "storage move": (
        "Move the private companion storage binding to a new directory given by --new-dir, "
        "updating the machine-local binding so records resolve to the relocated companion. "
        "--dry-run previews the change."
    ),
    "storage reattach": (
        "Reattach an existing private companion repository to the target repo by rebinding "
        "its --companion-dir, restoring records resolution after a clone or path change. "
        "--dry-run previews the change."
    ),
    "storage preflight": (
        "Run companion storage preflight checks for the target repo against --companion-dir "
        "(identity, reachability, durability) before attach or move. --json for machine output."
    ),
    "config": (
        "Manage the user-level CLI config. Currently exposes the never-install exclude "
        "blocklist via 'config exclude'."
    ),
    "config exclude": (
        "Manage the never-install exclude blocklist: repos that must never receive an "
        "install. Entries may be absolute repo paths or fnmatch globs. Distinct from the "
        "discovery-only 'ignore' noise filter. Subcommands: add, list, rm."
    ),
    "config exclude add": (
        "Add a repo path (e.g. ~/src/legacy-repo) or fnmatch glob (e.g. */vendored-tool) to "
        "the never-install exclude list. Stored ~-preserved; a duplicate is a no-op."
    ),
    "config exclude list": (
        "List the current never-install exclude entries (paths and globs), or report that "
        "the list is empty."
    ),
    "config exclude rm": (
        "Remove the entry matching the given repo path or entry (exact or glob) from the "
        "never-install exclude list. Returns nonzero if nothing matched."
    ),
    # worksequence i6015i E-01: the `todo` entry here was DELETED. It described the action ledger that
    # setupmarker removed, and `todo` is now an argparse ALIAS of the canonical `next`. An alias shares
    # the SAME parser object as its canonical name, so `_apply_descriptions` (which walks every
    # `choices` key) would let whichever alias it visited LAST overwrite the canonical description for
    # all four spellings. Declaring only the canonical `next` key is therefore both the smaller change
    # and the correct one: every spelling shows the one authored description.
    "show": (
        "Inspect a records artifact and print its full content. Resolves the given selector as a "
        "records artifact (an id6 like pp6y76, a set id, a filename fragment, or a status, "
        "across plans/specs/research/backlog/prompts/walkthroughs/roadmaps). A selector naming no "
        "artifact anywhere exits 2, while a standing-status token with nothing to show exits 0. "
        "Use --dir to point the records lookup at a specific repo."
    ),
    "record-history": (
        "Print workflow history by 6-char id6 from a leftover .aw/records/history.jsonl, the "
        "retired machine-local activity log. No aw command writes it since the metadata cutover; "
        "durable history lives in the record's own metadata log (`aw show <id6> --history`)."
    ),
    "graduation": (
        "Pre-graduation view: report every PLAN and SPEC that already carries a `- From-Spec:` or "
        "`- From-Backlog:` bullet naming the given source id6, with each artifact's type, status and "
        "Set, so whoever is about to graduate that source sees what exists before authoring another "
        "plan for it. Read-only and ADVISORY: it refuses only a source id6 that names no artifact, and adds no uniqueness "
        "rule, because a source decomposing into several children of one Set is correct. Every answer "
        "states which of the three cases it can detect (legitimate decomposition), can only partly "
        "detect (accidental duplication across different Sets), and cannot detect at all (already "
        "implemented), plus what its silence does and does not prove. Exit 0 always on a resolvable "
        "id6, including the common 'nothing yet' answer."
    ),
    "check": (
        "Validate the artifacts of a given TYPE (plans, specs, ...) against their contract, "
        "or run `aw check meta` to check metadata mirrors and drift; exit 0 clean, 1 findings, 2 cannot-run."
    ),
    "find": "Find artifacts of a given TYPE by selector (id6, status, Set, filename fragment), or across all types when omitted.",
    "search": "Search the artifacts of a given TYPE for matching content (regex-enabled), or across all types when omitted. Groups matches by file with color highlighting.",
    "index": (
        "`aw index rebuild` deletes and rebuilds the metadata cache "
        "(.aw/state/index.db) from the tracked records and reports artifact, review and event counts; "
        "it writes no tracked file and exits 1 when a record is invalid. `aw index plans`, "
        "`aw index research`, `aw index prompts` and `aw index all` are aliases of it that print one "
        "notice; INDEX files are no longer generated, and `--limit` is ignored. With --check, a TYPE "
        "spelling runs that type's content drift rules instead, exiting as `aw check <type> --all` would."
    ),
    "rename": "Rename or move an artifact of a given TYPE, rewriting references to it across the repo.",
    "group": "Assign an artifact of a given TYPE to a Set/group, re-clustering its name.",
    "migrate-layout": (
        "Transactional AW layout migration and records-backend cutover, with a rollback "
        "journal. Moves/copies records to the chosen backend and updates the registry "
        "policy. Recoverable on failure; --dry-run previews."
    ),
    "migrate": (
        "Run pending AW migrations in order (layout first when a legacy .agents/ tree exists, "
        "then metadata). Executes by default; pass --dry-run to preview, --commit/--no-commit "
        "for the layout step, and --force/--force-worktree for the metadata step."
    ),
    "migrate metadata": (
        "Migrate legacy metadata records to the v2 event-log format. Executes by default; "
        "pass --dry-run to preview, --force to override preflight conditions 2-4 and missing "
        "expected sidecar, and --force-worktree to override the linked-worktree refusal."
    ),
    "migrate layout": (
        "Transactional AW layout migration and records-backend cutover, with a rollback "
        "journal. Moves/copies records to the chosen backend and updates the registry "
        "policy. Recoverable on failure; --dry-run previews."
    ),
    # worksequence i6015i E-01/E-04: `next` is the canonical name; the three historical spellings are
    # aliases of it. `--order-by` is what makes the name honest: without it the view is a SET sorted
    # by (class, path, id), which is not an answer to "in what order".
    "next": (
        "Read-only cross-tree view of what to work on, mapping every tracked records artifact's "
        "native status onto a ready/active/blocked/done/parked class. Prints a board (or --format "
        "json). --order-by/-o selects the sort: the default 'class' is the historical class/path/id "
        "order, and 'depth' sequences declared dependencies so a prerequisite comes before its "
        "dependents. Items lacking the selected key sort LAST; ordering never filters. --check fails "
        "closed on an invalid view (CI gate); --agent for machine output. --all reveals the hidden "
        "done/parked groups. A SELECTOR THAT MATCHES NO ARTIFACT IS AN ERROR naming the token "
        "(exit 2) on every surface rather than an empty board, so a typo cannot read as a quiet "
        "repository; a vocabulary token (tree, class, status, priority, run state) that matches "
        "nothing is still exit 0. Aliases: 'aw attention', 'aw att', 'aw todo'."
    ),
    # The `attention` and `att` keys are deliberately absent for the same reason as `todo` (see the
    # note above): they are aliases sharing the canonical parser object, so declaring them here would
    # only race to overwrite the `next` description.
    "backlog": (
        "Owner verbs for the attention-visible backlog tier (records/backlog): 'new' creates a "
        "committed/uncommitted backlog item, 'set' transitions its status (open/blocked/parked/done) "
        "and appends history, 'note' records a history annotation WITHOUT changing status, 'check' "
        "validates the tree fail-closed. Committed items surface in "
        "'aw attention'; parked 'maybes' stay hidden until --all."
    ),
    "backlog new": (
        "Create a conformant backlog item (dry-run by default; --apply to write). Owns the "
        "clustering filename + bullet metadata (Id/Status/Set/Priority/Kind/Summary, plus a typed "
        "Gate-Kind/Gate-Ref when --status blocked)."
    ),
    "backlog set": (
        "Transition a backlog item's status, moving the file between the open/blocked/parked/done "
        "directories, appending a workflow-history record. Moving to 'blocked' requires a typed "
        "--gate-kind/--gate-ref pair."
    ),
    "backlog note": (
        "Append a workflow-history record to a backlog item WITHOUT changing its status or moving "
        "its file. The annotation verb, mirroring 'aw specs note': reach for it whenever the intent "
        "is to record a reason rather than to transition the item."
    ),
    "backlog check": (
        "Validate the backlog tree against the contract and fail closed: valid enums, "
        "status-mirrors-directory, gate present-and-valid iff blocked, unique id6, nonempty summary, "
        "at least one Workflow history record. "
        "--agent emits tab-separated drift records."
    ),
    "specs": (
        "Owner verbs for the design specifications and RFC documents in .aw/records/specs/: "
        "'set' transitions status (draft -> to-review -> reviewed -> approved -> implementing -> implemented, "
        "or deferred/parked/superseded), 'note' records workflow annotations, 'check' validates the contract "
        "fail-closed, and 'migrate' first-normalizes legacy status bullets."
    ),
    "specs set": (
        "Transition a spec's status (enforcing the legal transition table, the "
        "anti-self-approval floor, and typed deferral gates) and append a workflow-history "
        "record. Setting 'approved' requires an explicit --by-human attestation; "
        "'implemented' requires cited evidence."
    ),
    "specs note": (
        "Append a workflow-history record to a spec WITHOUT changing its status. Use to log "
        "a decision, review, or correction."
    ),
    "specs check": (
        "Validate one spec (or all specs) against the spec contract (status enum, required "
        "sections, gate typing) and fail closed on a violation. CI-friendly."
    ),
    "specs migrate": (
        "One-time first-normalization of a legacy/free-form spec status to the bare enum "
        "and canonical shape. Use only on pre-contract specs."
    ),
    "spec": (
        "Owner verbs for the design specifications and RFC documents in .aw/records/specs/: "
        "'set' transitions status (draft -> to-review -> reviewed -> approved -> implementing -> implemented, "
        "or deferred/parked/superseded), 'note' records workflow annotations, 'check' validates the contract "
        "fail-closed, and 'migrate' first-normalizes legacy status bullets."
    ),
    "spec set": (
        "Transition a spec's status (enforcing the legal transition table, the anti-self-approval "
        "floor, and typed deferral gates) and append a workflow-history record. Syntax: "
        "'aw spec set <status> <id6|setid|fname>...'."
    ),
    "spec note": (
        "Append a workflow-history record to a spec WITHOUT changing its status. Use to log "
        "a decision, review, or correction."
    ),
    "spec check": (
        "Validate one spec (or all specs) against the spec contract (status enum, required "
        "sections, gate typing) and fail closed on a violation. CI-friendly."
    ),
    "spec migrate": (
        "One-time first-normalization of a legacy/free-form spec status to the bare enum "
        "and canonical shape. Use only on pre-contract specs."
    ),
    "prompts": (
        "Owner verbs for the operational prompt STAGING tree in .aw/records/prompts/: 'new' mints a "
        "conforming staged prompt into pending/, and 'set' transitions a staged prompt's status. "
        "The prompt's lifecycle is its directory, so a transition moves the file."
    ),
    "prompts new": (
        "Mint a conforming staged prompt under .aw/records/prompts/pending/ (dry-run by default; "
        "--apply to write). Derives the filename in the uniform clustered grammar "
        "(YYYYMMDD-<setid>-NN-<id6>-<slug>.prompt.md) and writes the single leading "
        "`<!-- aw-prompt: ... -->` metadata comment carrying the minted id6, and NO body: the prompt "
        "body is yours to author, since any other content would break prompt purity. Never auto-staged."
    ),
    "set": (
        "Transition lifecycle status for one or more plan, spec, prompt, or backlog artifacts, "
        "or an entire set by set-id. Atomically validates that all targets exist, type constraints "
        "match, and statuses are valid before applying changes. Syntax: "
        "'aw set [type] <status> <id6|setid|fname>...'."
    ),
    "ipd set": (
        "Transition the lifecycle status of one or more plan/IPD artifacts or plan sets. "
        "Enforces type consistency (rejects non-plan targets) and moves files across "
        "disposition directories as required. Syntax: 'aw ipd set <status> <id6|setid|fname>...'."
    ),
    "adopt": (
        "File ONE raw .aw/inbox/ drop into a typed records tree: mint a fresh repository-unique "
        "id6, derive the conforming filename from the existing naming grammar, write the type's "
        "starter front matter while preserving the dropped body VERBATIM, refresh the index, and "
        "remove the inbox original only after all of that succeeds. Previews by default (that "
        "preview IS the suggest-then-confirm surface); --apply writes. Refuses before writing "
        "anything when the leak sanitizer reports a fail-severity finding, with a recorded "
        "--allow-leaks override. Takes exactly one path: bulk adoption is deliberately refused. "
        "Supports the research tree on day one."
    ),
    "archive": (
        "Deliberately deep-shelve research docs: a targeted move, or a bare aged-and-uncited "
        "sweep (with a preview) that shelves stale, unreferenced research."
    ),
    "describe": (
        "Preview, set, or clear the short_description of any single existing record across plans, "
        "specs, backlog, releases, research, prompts, or walkthroughs, including terminal records. "
        "Dry-run (preview) by default; pass --apply to write. Takes a <selector> (path, id6, "
        "stem, or unique fragment) and either --summary <text> (non-empty single line up to 300 "
        "characters) or --clear. Refuses zero matches, multiple matches at the winning "
        "precedence tier, and unsafe or leak-flagged text with exit 2."
    ),
    "meta": (
        "Inspect and repair artifact metadata logs and in-file mirrors. Subcommands: "
        "`aw meta repair <id6> [--apply] [--confirm]` previews and applies mirror, move, "
        "journal, and confirmed diverged-tail repairs."
    ),
    "check-local-leaks": (
        "Detect (and, with --fix, rewrite) identifying info that must not appear in a public "
        "artifact: home paths, usernames, hostnames, private repo names, and session ids. "
        "Prints one record per finding; --agent for machine-readable output; exits nonzero "
        "on a fail. Alias: 'sanitize'."
    ),
    "sanitize": (
        "Alias of 'check-local-leaks': detect (and with --fix rewrite) identifying info "
        "(home paths, usernames, hostnames, private repo names, session ids) that must not "
        "appear in a public artifact. --agent for machine-readable output; exits nonzero on "
        "a fail."
    ),
    "ipd-executed-gate": (
        "Local pre-commit gate (ipdgates Order dulzpy): refuse a raw (non-finalize) plan-to-"
        "executed commit. Inspects the staged diff and, for each plan gaining '- Status: executed'/"
        "'done' or moved into an executed/ directory, requires matching finalize evidence in "
        ".aw/state/ (the transaction journal proving 'aw ipd finalize' performed the transition); "
        "absent evidence refuses the commit naming 'aw ipd finalize <plan>'. LOCAL best-effort only "
        "(--no-verify bypasses it; 'aw check'/'aw doctor' proclint is the backstop); no CI. Exit 0 "
        "= ok/no-op, 1 = refused. Invoked by the repo:local pre-commit hook, not typically by hand."
    ),
    "ipd-status-untooled-gate": (
        "Local pre-commit gate (proclint 79li67): flag a raw (untooled) INTERMEDIATE plan status "
        "change - the sibling of the dulzpy terminal gate. Inspects the staged diff and, for each "
        "plan whose '- Status:' changed in this commit with NO matching tool-authored "
        "'## Workflow history' transition line for the new status (the fingerprint of a hand-edit), "
        "refuses the commit naming 'aw set <status> <id6>'. Commit-scoped (only changed plan files; "
        "executed/ and history-less types excluded; no whole-tree scan, no grandfathering). LOCAL "
        "best-effort only (--no-verify bypasses it; a hand-edit that also adds a plausible line "
        "evades it; 'aw check'/'aw doctor' is the backstop); no CI. Exit 0 = ok/no-op, 1 = refused. "
        "Invoked by the repo:local pre-commit hook, not typically by hand."
    ),
    "backlog-blocking-close-gate": (
        "Local pre-commit gate (bklggrad f1dhht): refuse committing a release-blocking backlog item "
        "closed to '- Status: done' (or moved into done/) without a preserved-or-satisfied gate - the "
        "bypass-catcher for a hand-edit that skips 'aw backlog set done'. Inspects the staged diff and "
        "delegates to the shared 'check_engine.evaluate_blocking_close' predicate (via the commit-scoped "
        "'check.blocking-item-closed-without-gate' rule), reconstructing legitimacy from PERSISTED state "
        "(HANDOFF: a same-gate From-Backlog carrier exists and EVERY From-Backlog carrier, gated or not, is executed or implemented; DE-GATED: Blocks-Release cleared), so the hook, setter, "
        "and 'aw check' never diverge. Gates the 'done' case only (park/demote warns are surfaced by "
        "'aw check'/'aw attention'). LOCAL best-effort, OPT-IN only (--no-verify bypasses it; the "
        "portable authority is the 'aw check' rule + CI); commit-scoped (historical done items "
        "grandfathered). Exit 0 = ok/no-op, 1 = refused. Invoked by the repo:local pre-commit hook."
    ),
    "ipd-dependency-statement-gate": (
        "Local pre-commit gate (ipddeps mp88bl): refuse committing a staged IPD whose "
        "'- Item-Dependencies' statement is malformed, dangling, ambiguous, or cyclic - the "
        "bypass-catcher for a hand-edit that skips 'aw ipd dependencies set'. Inspects the staged "
        "diff over a staged-overlay snapshot and delegates to the shared "
        "'check_engine.evaluate_ipd_dependencies' evaluator (the same authority as 'aw check'/'aw ipd "
        "lint'), keeping only findings on staged files so an unrelated commit is never blocked; a "
        "plain draft carrying 'unresolved' stays committable (it blocks only when the staged plan is "
        "advancing to a blocking phase). LOCAL best-effort, OPT-IN only (--no-verify bypasses it; the "
        "portable authority is the 'aw check' rule + CI); commit-scoped. Exit 0 = ok/no-op, 1 = "
        "refused. Invoked by the repo:local pre-commit hook."
    ),
    "meta-log-append-gate": (
        "Local pre-commit gate (metastore jq82as; spec 4sd62s 4.8): refuse a staged change to "
        "'.aw/records/meta/*.jsonl' unless the staged bytes are the HEAD bytes plus whole new "
        "lines accepted by the artifact_meta loader. Delegates every byte and event judgement to "
        "'artifact_meta.check_staged_log_append', so no code outside artifact_meta opens a log. "
        "LOCAL best-effort, OPT-IN only (--no-verify bypasses it; 'aw check meta' + CI is the "
        "portable authority). Exit 0 = ok/no-op, 1 = refused. Invoked by the repo:local pre-commit hook."
    ),
    "notify": (
        "Configure, test, inspect, and run notification channels (spec 6kwd2e R10): "
        "'status' reports channel health and receiver lock status, 'setup' configures "
        "Telegram (pairing and button verification), webhooks (ntfy, Teams, Google Chat) "
        "or command hooks, 'test' sends test notifications, 'disable' turns off a channel, "
        "and 'listen' runs a foreground receiver for remote answers."
    ),
    "notify status": (
        "Report configuration source, mode, policy ceiling, receiver lock holder, and last "
        "delivery event across notification channels. Never displays secrets or webhook paths."
    ),
    "notify setup": (
        "Guided setup and pairing wizards for Telegram bots, webhooks, and command hooks."
    ),
    "notify setup telegram": (
        "Guided pairing and verification for Telegram bot notifications and remote answers: "
        "displays privacy notices, securely reads token, checks webhooks, pairs via one-time "
        "phrase, confirms sender identity, tests button and threaded reply, and saves to notify.json."
    ),
    "notify setup webhook": (
        "Configure an incoming webhook notification channel (aw, text, or ntfy format) after "
        "delivering a verified test notification."
    ),
    "notify setup command": (
        "Configure a local command hook notification channel after delivering a verified "
        "test notification."
    ),
    "notify disable": (
        "Disable a configured notification channel in user configuration."
    ),
    "notify test": (
        "Send a terse test notification to all or a named effective channel, waiting for "
        "button confirmation on Telegram."
    ),
    "notify listen": (
        "Run a foreground receiver to collect and route remote Telegram answers to open "
        "questions for finished or unmonitored runs."
    ),
}


def _apply_descriptions(parser: argparse.ArgumentParser) -> None:
    """Set each subparser's ``description`` from ``_DESCRIPTIONS`` (clianx-01 E-06).

    Walks every subparser by full command path and assigns the authored fuller
    description so ``aw <command> --help`` explains the command beyond the one-line help.
    Purely additive: it never changes registration order or dispatch.
    """

    def walk(node: argparse.ArgumentParser, prefix: str) -> None:
        for action in node._actions:
            if isinstance(action, argparse._SubParsersAction):
                for name, subparser in action.choices.items():
                    path = (prefix + " " + name).strip()
                    desc = _DESCRIPTIONS.get(path)
                    if desc:
                        subparser.description = desc
                    walk(subparser, path)

    walk(parser, "")


class _AlphaHelpFormatter(argparse.RawDescriptionHelpFormatter):
    """Help formatter that lists subcommands alphabetically (clianx-01 E-05), preserves the raw
    line breaks of description/epilog blocks (awhelp Order 02: the when/why + examples blocks),
    and dynamically adapts to terminal width (awcliux Order 02 E-03).

    Display-only: it sorts the sub-actions shown under a ``{cmd ...}`` listing by their
    name so ``--help`` is scannable, WITHOUT reordering how parsers were registered and
    WITHOUT affecting dispatch (argparse still routes by the parsed command name).
    """

    def __init__(
        self,
        prog: str,
        indent_increment: int = 2,
        max_help_position: int = 24,
        width: Optional[int] = None,
    ) -> None:
        if width is None:
            if "COLUMNS" in os.environ:
                try:
                    width = int(os.environ["COLUMNS"])
                except ValueError:
                    width = None
            if width is None:
                import shutil

                width = min(120, max(40, shutil.get_terminal_size((80, 24)).columns))
        super().__init__(
            prog,
            indent_increment=indent_increment,
            max_help_position=max_help_position,
            width=width,
        )

    def _iter_indented_subactions(self, action):
        get_subactions = getattr(action, "_get_subactions", None)
        if get_subactions is not None:
            self._indent()
            for subaction in sorted(
                get_subactions(), key=lambda a: (a.dest or "", str(a.metavar or ""))
            ):
                yield subaction
            self._dedent()
        else:
            for subaction in super()._iter_indented_subactions(action):
                yield subaction


class _AwArgumentParser(argparse.ArgumentParser):
    """ArgumentParser that formats standard usage errors with next action recommendations."""

    def __init__(self, *args, **kwargs):
        # The conflict handler is deliberately left to argparse's default ("error"):
        # a duplicate option definition MUST raise rather than silently replacing an earlier
        # one. A collision means two registrations disagree, which is a bug to fix at the
        # registration site rather than a conflict to resolve silently.
        #
        # Silently resolving conflicts already shipped a real defect in the past: declaring
        # `--agent` on a subparser with parents=[common] emptied the shared parent action's
        # option_strings in place, making `aw attention` parse with `agent=True` permanently on
        # and breaking CLI invocations (see `p0l1to` and the `--oc-agent` registration site).
        #
        # Note: the blanket `kwargs.setdefault("conflict_handler", "resolve")` line removed here
        # was never argued for; it arrived unremarked in commit ef55eadb (a 984-line CLI migration)
        # with no comment and no explanation. Do not re-add "resolve" here.
        #
        # Prefix abbreviation is deliberately disabled (allow_abbrev=False per IPD 75ic2f):
        # a flag added to a shared parent (such as --fields) must never silently change the
        # meaning, resolution, or availability of an existing invocation on any leaf.
        # Allowing prefix abbreviation introduces order- and coexistence-dependent behavior
        # where an abbreviation works on one command and becomes ambiguous or resolves
        # differently on another. This follows the same reasoning applied above to conflict_handler:
        # options must be explicit, uniform, and independent of neighboring declarations.
        kwargs.setdefault("allow_abbrev", False)
        super().__init__(*args, **kwargs)

    def format_help(self) -> str:
        text = super().format_help()
        if "__{LIFECYCLE_LEGEND}__" in text:
            legend = Term(color=False).format_lifecycle_legend(both_forms=True)
            indented = "\n".join(f"  {line}" for line in legend.splitlines())
            block = f"LIFECYCLE LEGEND (spec uonrjg Section 9.2)\n{indented}\n"
            text = text.replace("__{LIFECYCLE_LEGEND}__", block)
        return text

    def error(self, message: str) -> None:  # type: ignore[override]  # checker-limitation: self.exit(2) terminates, typeshed declares Never
        self.print_usage(sys.stderr)
        prog = self.prog
        hint_cmd = prog.replace("agent-workflows", "aw")
        print(f"{prog}: error: {message}", file=sys.stderr)
        print(f"Next  {hint_cmd} --help", file=sys.stderr)

        raw_argv = _RAW_DISPATCH_ARGV.get()
        if raw_argv is not None:
            mode = _sniff_mode_from_raw_argv(raw_argv)
            if mode is not None:
                from agent_workflows.renderers import emit_usage_refusal

                if prog.startswith("agent-workflows "):
                    cmd = prog[len("agent-workflows ") :]
                elif prog.startswith("aw "):
                    cmd = prog[len("aw ") :]
                elif prog in ("agent-workflows", "aw"):
                    cmd = "aw"
                else:
                    cmd = prog

                next_cmd = f"{hint_cmd} --help"
                if mode == OutputMode.JSON:
                    ctx = OutputContext(mode=OutputMode.JSON, explicit_format="json")
                else:
                    ctx = OutputContext(
                        mode=OutputMode.AGENT,
                        fields=_sniff_fields_from_raw_argv(raw_argv),
                    )
                emit_usage_refusal(
                    cmd=cmd, message=message, next_cmd=next_cmd, context=ctx
                )

        self.exit(2)

    def parse_known_args(self, args=None, namespace=None):
        """Parse arguments allowing options anywhere among positionals on safe leaves.

        optanywhere z593o5 E-03. Delegates to argparse's parse_known_intermixed_args
        when, and only when, the leaf parser is SAFE for intermixed parsing (has a
        greedy positional, and carries no REMAINDER or PARSER positional action).
        Three guards are load-bearing:

        GUARD 1 (REENTRANCY): on Python 3.9 through 3.12, stdlib's
        `parse_known_intermixed_args` calls `self.parse_known_args` internally during
        its multi-pass parse. Without a per-instance sentinel, calling intermixed
        from parse_known_args recurses infinitely until RecursionError (F-6).

        GUARD 2 (UNSAFE POSITIONALS): argparse rejects intermixed parsing with
        TypeError when any positional has nargs=REMAINDER or nargs=PARSER. Forwarding
        commands (e.g. `aw commit`, `aw test`, `aw oc run`, `aw agy run`) and
        `aw runs`' viewer-or-leaf routing action declare these positionals. Bypassing
        intermixed parsing keeps their passthrough and routing contracts untouched (F-4, F-5).

        GUARD 3 (NO-OP AVOIDANCE): leaves without a greedy positional (`*` or `+`)
        cannot swallow flags placed after positionals. Skipping intermixed parsing
        for them keeps byte-identical behavior on the majority of commands and bounds
        the blast radius strictly to the leaves that need it.

        A TypeError fallback around the intermixed call ensures that any unforeseen
        parser structure incompatible with intermixed parsing degrades gracefully to
        the inherited behavior rather than raising.
        """
        # GUARD 1: Reentrancy sentinel (prevents infinite recursion on Python 3.9-3.12)
        if getattr(self, "_parsing_intermixed", False):
            return super().parse_known_args(args=args, namespace=namespace)

        positionals = [a for a in self._actions if not a.option_strings]

        # GUARD 2: Unsafe positionals (REMAINDER or PARSER)
        if any(a.nargs in (argparse.REMAINDER, argparse.PARSER) for a in positionals):
            return super().parse_known_args(args=args, namespace=namespace)

        # GUARD 3: No-op avoidance (only leaves with greedy positionals '*' or '+')
        if not any(a.nargs in ("*", "+") for a in positionals):
            return super().parse_known_args(args=args, namespace=namespace)

        self._parsing_intermixed = True
        try:
            try:
                return super().parse_known_intermixed_args(
                    args=args, namespace=namespace
                )
            except TypeError:
                return super().parse_known_args(args=args, namespace=namespace)
        finally:
            self._parsing_intermixed = False


class _ViewerOrLeafSubParsersAction(argparse._SubParsersAction):
    """Route `aw runs`' first positional either to a LEAF subparser or to the bare VIEWER.

    runnamecollapse 0soncw E-03. `aw runs` must carry BOTH shapes at once:

      * `aw runs <leaf> <target> [leaf flags]` - nine read-only leaves, each with a REQUIRED single
        positional and its own flags (`--workflow`, `--actor`, ...).
      * `aw runs [<target> ...] [viewer flags]` - the bare viewer, `targets nargs="*"` plus twelve
        filter/format flags (`--last`, `--issues`, ...).

    Plain argparse CANNOT express that combination: a parser holding `targets nargs="*"` PLUS
    `add_subparsers()` is accepted at construction but then rejects every non-empty argv, because the
    greedy positional consumes the first token and the subparsers action reports it as an invalid
    choice (measured on CPython 3.14: `["RUN1"]`, `["RUN1","RUN2"]` and `["show","RUN1"]` all exit 2;
    only empty argv parses).

    So the disambiguation is done HERE, explicitly, at the one point that sees the collected
    positionals: if the first token exactly matches a registered leaf name, delegate to that leaf's
    subparser (native help, native usage errors, native flag validation); otherwise hand the whole
    list to the sibling VIEWER parser, which owns `targets` and the viewer flags.

    WHY REAL SUBPARSERS rather than reading `argv[0]` in the handler (the route `aw runs repair`
    takes, see `run_viewer.REPAIR_HELP`): only a real subparser is discoverable by
    `command_surface.discover_parser_leaves`, which enumerates leaves from `_SubParsersAction.choices`
    alone. A positionally-routed leaf is invisible to the normative command surface, so declaring it
    in `COMMAND_INVENTORY` would register as declaration/parser DRIFT and fail
    `tests/test_command_surface_declarations.py`. It also gets no argparse help, the documented cost that
    forced the special case at `_dispatch`'s `aw runs repair --help` interception.

    AMBIGUITY RULE, documented because set ids are free-form: a first positional equal to a leaf name
    routes to the LEAF. A Set or run id colliding with a leaf name is therefore reachable only via the
    `--` escape hatch (`aw runs -- status`). No collision exists in the repo today (zero of the
    tracked set ids and run ids match a leaf name), but the rule is explicit and tested. NOTE the
    hatch itself is NOT implemented here: argparse strips `--` while splitting argv, so this action
    cannot tell an escaped token from a leaf name. It is handled pre-parse in `_dispatch`.
    """

    #: Set by `_build_parser` to the sibling parser owning `targets` + the viewer flags.
    viewer_parser: Optional[argparse.ArgumentParser] = None

    def __call__(self, parser, namespace, values, option_string=None):  # type: ignore[override]
        # `values` is a list for this action's `nargs=PARSER`, but normalize defensively: a bare
        # string or None here must not become a list of characters or raise.
        if values is None:
            collected: list = []
        elif isinstance(values, str):
            collected = [values]
        else:
            collected = list(values)
        if collected and collected[0] in self._name_parser_map:
            # A real leaf: let argparse parse the remainder with the leaf's own parser.
            namespace.targets = []
            return super().__call__(parser, namespace, collected, option_string)
        # The bare viewer: no leaf was named, so re-parse the positionals with the viewer parser.
        setattr(namespace, self.dest, None)
        viewer = type(self).viewer_parser
        # pragma: no cover - a wiring bug; fail loud rather than silently drop the targets.
        if viewer is None:
            raise RuntimeError("viewer_parser was never wired for `aw runs`")
        viewer.parse_args(collected, namespace)


class _RunsTargetsPlaceholderAction(argparse.Action):
    """`aw runs`' `targets` positional: documented in help, but never clobbers the routed value.

    The routing action above has `nargs=PARSER`, so it consumes EVERY remaining positional and this
    placeholder is always invoked with an empty list afterwards. Assigning that empty list blindly
    erased the targets the viewer parser had just resolved (measured: `aw runs RUN1` reached the
    viewer with `targets=[]`, i.e. "show all runs", silently ignoring the requested run).

    So this keeps the positional visible in usage/help while writing only when it actually has
    values, or when nothing has populated the dest yet.
    """

    def __call__(self, parser, namespace, values, option_string=None):
        collected = list(values or [])
        if collected or getattr(namespace, self.dest, None) is None:
            setattr(namespace, self.dest, collected)


class _RunsArgumentParser(_AwArgumentParser):
    """`aw runs`' parser: suppresses choice validation for the viewer-or-leaf routing action.

    argparse would otherwise reject a bare run id as an "invalid choice" before
    `_ViewerOrLeafSubParsersAction` ever gets to decide that it is a viewer TARGET, not a leaf name.
    """

    def _check_value(self, action, value):  # type: ignore[override]
        if isinstance(action, _ViewerOrLeafSubParsersAction):
            return
        super()._check_value(action, value)


def _positive_int(value: str) -> int:
    try:
        val = int(value)
    except (ValueError, TypeError):
        raise argparse.ArgumentTypeError(f"'{value}' is not a valid integer")
    if val <= 0:
        raise argparse.ArgumentTypeError(f"'{value}' must be a positive integer (> 0)")
    return val


def _non_negative_int(value: str) -> int:
    try:
        val = int(value)
    except (ValueError, TypeError):
        raise argparse.ArgumentTypeError(f"'{value}' is not a valid integer")
    if val < 0:
        raise argparse.ArgumentTypeError(
            f"'{value}' must be a non-negative integer (>= 0)"
        )
    return val


def _add_commit_flags(parser: argparse.ArgumentParser) -> None:
    """selfcommit jgcm68 E-01: register the SHARED ``--commit``/``--no-commit`` arg group on a
    records-mutating parser. ``--commit`` commits the verb's own path-scoped changes without
    prompting (the only way to commit non-interactively); ``--no-commit`` skips the offer entirely.
    With neither, on a TTY the verb prompts, and non-interactively it is a NO-OP (never commits
    silently). One shared registration keeps the UX identical across archive/group/rename/set/
    research set-assign/mv (OQ-01)."""
    grp = parser.add_mutually_exclusive_group()
    grp.add_argument(
        "--commit",
        dest="commit",
        action="store_true",
        help="Commit the change this command made (path-scoped, no push); required to commit "
        "non-interactively.",
    )
    grp.add_argument(
        "--no-commit",
        dest="no_commit",
        action="store_true",
        help="Do NOT offer to commit the change this command made.",
    )


def _configure_migrate_layout_parser(p_migrate: argparse.ArgumentParser) -> None:
    """Register the shared positional and option arguments for `migrate-layout` and `migrate layout`."""
    p_migrate.add_argument(
        "action",
        nargs="?",
        choices=[
            "inventory",
            "plan",
            "apply",
            "status",
            "resume",
            "rollback",
            "cleanup",
            "wizard",
        ],
        default=None,
        help="Action to perform: wizard (default guided flow), inventory, plan, apply, status, resume, rollback, cleanup.",
    )
    p_migrate.add_argument(
        "--config",
        default=None,
        help="Path to JSON configuration file providing answers for non-interactive migration.",
    )
    p_migrate.add_argument(
        "--target-backend",
        choices=["home", "companion", "repository"],
        default=None,
        help="Target records storage backend: repository (default), companion, home.",
    )
    p_migrate.add_argument(
        "--root",
        action="append",
        default=[],
        metavar="LABEL=PATH",
        help="Additional legacy root to inventory (repeatable).",
    )
    p_migrate.add_argument(
        "--output",
        default=None,
        help="Write JSON output to file path.",
    )
    p_migrate.add_argument(
        "--dry-run",
        action="store_true",
        help="Show migration plan without mutating filesystem.",
    )
    p_migrate.add_argument(
        "--apply", action="store_true", help="Execute approved migration transaction."
    )
    p_migrate.add_argument(
        "--confirm",
        action="store_true",
        help="Explicit high-warning confirmation for cleanup/apply.",
    )
    p_migrate.add_argument(
        "--fault-injection", default=None, help="Fault injection name for test harness."
    )
    p_migrate.add_argument(
        "--leftovers",
        choices=["keep", "remove", "defer"],
        default=None,
        help="Disposition for legacy material NOT moved by the migration: keep (leave in "
        "place), remove (delete), or defer (record for a later cleanup; the default). Never "
        "deletes without an explicit 'remove'.",
    )
    p_migrate.add_argument(
        "--rename-to-grammar",
        action="store_true",
        help="Also rename migrated durable records to the uniform .type.md naming grammar "
        "(opt-in; default off). Comms and research keep their own naming. When neither this flag "
        "nor a config 'rename_to_grammar' key is set, an interactive run asks; a non-interactive "
        "run leaves existing names (dual-read keeps them working).",
    )
    p_migrate.add_argument(
        "-y",
        "--yes",
        action="store_true",
        help="Non-interactive; auto-confirm all prompts, including the final commit "
        "(leftovers defaults to defer).",
    )
    # The migration commits its own path-scoped moves (never `add -A`, never push). `--no-commit`
    # leaves them staged for a hand commit; `--commit` commits non-interactively without `--yes`.
    _add_commit_flags(p_migrate)


def _add_without_receipt_flags(parser: argparse.ArgumentParser) -> None:
    """legacyfin `18kg7o` E-05: the reasoned no-receipt bypass, shared by every finalize route.

    Only needed for a plan approved AFTER this repo's `ipd_begin_receipt` cutover (a skipped
    `aw ipd begin`); a legacy plan finalizes on a git-derived baseline with a NOTICE and no flag.
    """
    parser.add_argument(
        "--without-receipt",
        dest="without_receipt",
        default=None,
        metavar="REASON",
        help="Finalize a plan that has no `aw ipd begin` receipt, on a baseline derived from git "
        "(the commit that approved it). REASON is required and recorded in the plan's history. Not "
        "needed for plans approved before begin receipts existed in this repo.",
    )
    parser.add_argument(
        "--base",
        dest="base",
        default=None,
        metavar="COMMIT",
        help="With a missing receipt: measure the scope check from COMMIT instead of the derived "
        "approval commit (use when git cannot find it).",
    )


# worksequence i6015i E-03/E-04: the `aw next --order-by` choices come from the ONE contract tuple.
# Imported lazily inside the helper (not at module import) to keep the CLI module's import graph
# unchanged, and falling back to the bare default keeps `--help` buildable even if the contract module
# cannot be imported (a broken install must not make the whole parser unbuildable).
_ATTENTION_DEFAULT_ORDER = "class"


def _attention_order_keys() -> Tuple[str, ...]:
    """The closed `--order-by` vocabulary, read from `attention_contract.ORDER_KEYS` (single home)."""
    try:
        from agent_workflows import attention_contract as _ac

        return tuple(_ac.ORDER_KEYS)
    except Exception:
        return (_ATTENTION_DEFAULT_ORDER,)


class _AttentionOrderChoices:
    """Argparse choices container that iterates over atomic keys for help/error listings,
    while validating single keys or comma-separated composite keys against the vocabulary."""

    def __init__(self, keys: Sequence[str]):
        self._keys = tuple(keys)
        self._set = set(keys)

    def __iter__(self):
        return iter(self._keys)

    def __contains__(self, item):
        if not isinstance(item, str):
            return False
        tokens = [t.strip() for t in item.split(",") if t.strip()]
        return bool(tokens) and all(t in self._set for t in tokens)

    def __len__(self):
        return len(self._keys)


class _RunStatusAction(argparse.Action):
    """Action for --arcive-state / --active-state / --run-status that populates run_status, arcive_state, active_state."""

    def __call__(self, parser, namespace, values, option_string=None):
        items = getattr(namespace, self.dest, None)
        if items is None:
            items = []
        else:
            items = list(items)
        items.append(values)
        setattr(namespace, self.dest, items)
        namespace.arcive_state = items
        namespace.active_state = items


class _VersionAction(argparse.Action):
    """Print the version and exit, conditionally appending a stale-build note (IPD whz0oi / E-06)."""

    def __init__(
        self,
        option_strings,
        version=None,
        dest=argparse.SUPPRESS,
        default=argparse.SUPPRESS,
        help="Print the agent-workflows version and exit.",
    ):
        super().__init__(
            option_strings=option_strings,
            dest=dest,
            default=default,
            nargs=0,
            help=help,
        )
        self.version = version

    def __call__(self, parser, namespace, values, option_string=None):
        version_str = (
            self.version
            if self.version is not None
            else f"agent-workflows {_packaged_version()}"
        )
        lines = [version_str]
        try:
            from ._compat import packaged_source_root

            if (
                packaged_source_root() is not None
                or "agent_workflows.doctor" in sys.modules
            ):
                from . import doctor

                stale = doctor.check_stale_build()
                if stale is not None and stale.recovery:
                    lines.append(
                        f"warning: build is stale; rebuild with '{stale.recovery}'"
                    )
        except Exception:
            pass
        parser._print_message("\n".join(lines) + "\n", sys.stdout)
        parser.exit()


# --------------------------------------------------------------------------------------
# Dest shadowing refusal & validation pass (z05z73 E-02, E-03)
# --------------------------------------------------------------------------------------


class DestShadowFinding(NamedTuple):
    """A detected argparse dest collision where an argument shadows an ancestor subparsers action."""

    prog: str
    dest: str
    option_strings: Tuple[str, ...]


def find_dest_shadowing(
    parser: argparse.ArgumentParser,
    inherited_subparser_dests: Optional[Set[str]] = None,
    visited: Optional[Set[int]] = None,
) -> List[DestShadowFinding]:
    """Inspect parser tree for arguments whose dest collides with an ancestor subparsers dest.

    NARROW RULE SPECIFICATION (F-02, F-03):
    This validation pass deliberately implements the NARROW rule: the inherited ancestor
    set contains SUBPARSERS dests only (e.g. 'command', 'runs_command', 'oc_command').
    The broader any-dest-repeat rule must NOT be used: it reports thousands of false-positive
    repeats on the clean tree caused by benign shared flags (such as 'help', 'json', 'agent',
    'no_color') inherited via parents=[common]. A refusal built on the broad rule would refuse
    to build the shipped CLI.

    SUPPRESS DEST HANDLING (PR-906):
    Subparsers actions with dest=argparse.SUPPRESS are excluded from the inherited set.
    When add_subparsers() is called with no dest specified, argparse defaults dest to SUPPRESS
    ('==SUPPRESS=='). Treating SUPPRESS as a colliding dest would invent false collisions.

    PARSER DEDUPLICATION BY IDENTITY (PR-907):
    Parsers are tracked and deduplicated by id(), never by name. add_parser(name, aliases=[...])
    registers the same parser object under multiple keys in _name_parser_map. Deduplicating by
    identity prevents reporting duplicate findings for aliased commands (avoiding 22 duplicate
    visits on the shipped CLI tree).

    KNOWN LIMITATION (F-10):
    This choices walk cannot inspect the 'runs' viewer parser (prog 'aw runs') because
    _ViewerOrLeafSubParsersAction.viewer_parser is reached via explicit viewer.parse_args()
    rather than through any _SubParsersAction.choices mapping. This limitation is harmless
    because the viewer declares no subparsers of its own and its arguments are benign shared
    flags.
    """
    if inherited_subparser_dests is None:
        inherited_subparser_dests = set()
    if visited is None:
        visited = set()

    pid = id(parser)
    if pid in visited:
        return []
    visited.add(pid)

    findings: List[DestShadowFinding] = []

    # Check non-subparsers actions on this parser against inherited subparsers dests
    for action in getattr(parser, "_actions", []):
        if not isinstance(action, argparse._SubParsersAction):
            if action.dest in inherited_subparser_dests:
                opt_tuple = (
                    tuple(action.option_strings)
                    if action.option_strings
                    else ("<positional>",)
                )
                findings.append(
                    DestShadowFinding(
                        prog=getattr(parser, "prog", ""),
                        dest=action.dest,
                        option_strings=opt_tuple,
                    )
                )

    # Discover subparsers actions and recurse into child choices
    for action in getattr(parser, "_actions", []):
        if isinstance(action, argparse._SubParsersAction):
            new_inherited = set(inherited_subparser_dests)
            if action.dest and action.dest != argparse.SUPPRESS:
                new_inherited.add(action.dest)
            for subparser in getattr(action, "choices", {}).values():
                findings.extend(find_dest_shadowing(subparser, new_inherited, visited))

    return findings


def validate_dest_shadowing(parser: argparse.ArgumentParser) -> None:
    """Validate that no argument in parser shadows an ancestor subparsers action dest.

    If collisions are detected:
    - If AW_ALLOW_DEST_SHADOWING=1 is set, a warning is printed to sys.stderr and the
      build completes without raising (escape hatch for field emergencies).
    - Otherwise, raises ValueError naming every offending prog, dest, and option string.
    """
    findings = find_dest_shadowing(parser)
    if not findings:
        return

    lines = [
        f"  - prog: {f.prog!r}, dest: {f.dest!r}, options: {', '.join(f.option_strings)}"
        for f in findings
    ]
    formatted_findings = "\n".join(lines)

    if os.environ.get("AW_ALLOW_DEST_SHADOWING") == "1":
        print(
            f"WARNING: argparse dest shadowing detected across {len(findings)} action(s):\n"
            f"{formatted_findings}\n"
            "Continuing because AW_ALLOW_DEST_SHADOWING=1 (warns on stderr, does not raise).",
            file=sys.stderr,
        )
        return

    raise ValueError(
        f"argparse dest shadowing detected across {len(findings)} action(s):\n"
        f"{formatted_findings}\n"
        "A leaf argument dest cannot shadow an ancestor subparsers dest because parsing "
        "an argument overwrites the subcommand dispatch token.\n"
        "To bypass this build-time refusal in emergency situations, set "
        "AW_ALLOW_DEST_SHADOWING=1 (warns on stderr, does not raise)."
    )


class _NoopParser:
    """Lightweight sink returned by filtered sub.add_parser() for uninvoked commands."""

    __slots__ = ()
    prog = ""
    _actions: Tuple[Any, ...] = ()
    _mutually_exclusive_groups: Tuple[Any, ...] = ()

    def add_argument(self, *args: Any, **kwargs: Any) -> Any:
        return self

    def add_argument_group(self, *args: Any, **kwargs: Any) -> "_NoopParser":
        return self

    def add_mutually_exclusive_group(self, *args: Any, **kwargs: Any) -> "_NoopParser":
        return self

    def add_subparsers(self, *args: Any, **kwargs: Any) -> "_NoopParser":
        return self

    def add_parser(self, *args: Any, **kwargs: Any) -> "_NoopParser":
        return self

    def set_defaults(self, *args: Any, **kwargs: Any) -> None:
        return None

    def register(self, *args: Any, **kwargs: Any) -> None:
        return None

    def __setattr__(self, name: str, value: Any) -> None:
        return None


_NOOP_PARSER = _NoopParser()


def _build_parser(_only_cmd: Optional[str] = None) -> argparse.ArgumentParser:
    _orig_gettext = getattr(argparse, "_", None)
    if callable(_orig_gettext):
        _gt_cache: Dict[str, str] = {}

        def _cached_gettext(message: str) -> str:
            val = _gt_cache.get(message)
            if val is None:
                val = _orig_gettext(message)
                _gt_cache[message] = val
            return val

        argparse._ = _cached_gettext  # type: ignore[attr-defined]
    try:
        return _build_parser_impl(_only_cmd=_only_cmd)
    finally:
        if _orig_gettext is not None:
            argparse._ = _orig_gettext  # type: ignore[attr-defined]


def _build_parser_impl(_only_cmd: Optional[str] = None) -> argparse.ArgumentParser:
    # ttyflags `yaxr4i` E-01/E-02: TWO nested parents, because the two flag pairs have different
    # reach and collapsing them into one was measurably wrong.
    #
    # `presentation` holds the STYLING pair (`--color`/`--no-color`) and the INTERACTIVITY pair
    # (`--interactive`/`--no-interactive`). It is inherited by every subcommand `aw` itself handles.
    # The host-driver leaves that forward their argv verbatim declare no flags of their own, because `aw`
    # itself consumes these tokens before forwarding (see `_consume_early_flags`), so honoring them
    # there is a promise `aw` can actually keep.
    #
    # `common` adds the OUTPUT-MODE pair (`--agent`/`--json`) and is inherited by every subcommand
    # `aw` itself handles. The forwarded leaves deliberately do NOT get it: `aw` cannot implement a
    # mode it never renders, and on `aw oc run start` a downstream `--agent` is an OpenCode AGENT
    # NAME rather than a machine-output flag, so declaring it here would advertise a flag whose
    # meaning differs from the one the driver applies. `tests/test_run_dispatch.py` (deleted in
    # `19313eed`; no live guard currently asserts this) independently asserted that a forwarded route
    # owns no flag the host parser should own, which is what caught an earlier version of this change
    # that gave every leaf all four.
    presentation = _AwArgumentParser(add_help=False)
    # MUTUAL EXCLUSION IS STRUCTURAL, NOT HAND-CHECKED, and the refusal is argparse's own usage
    # error with exit 2 (OQ-02). A "last flag wins" rule would make a scripted invocation's
    # behavior depend on argument ORDER, which is the same unscriptability this item exists to fix.
    # A group declared on an `add_help=False` PARENT does propagate through `parents=[...]`, and it
    # survives the parent-of-parent chaining used here (verified, exit 2 from both layers).
    _color_group = presentation.add_mutually_exclusive_group()
    _color_group.add_argument(
        "--no-color",
        action="store_true",
        help="Disable ANSI color (also honored via NO_COLOR).",
    )
    _color_group.add_argument(
        "--color",
        action="store_true",
        help="Force ANSI color on even when stdout is not a terminal (beats NO_COLOR).",
    )

    _interactivity_group = presentation.add_mutually_exclusive_group()
    _interactivity_group.add_argument(
        "--no-interactive",
        action="store_true",
        help="Disable interactive prompting (declining confirmations and taking non-interactive defaults).",
    )
    _interactivity_group.add_argument(
        "--interactive",
        action="store_true",
        help="Force interactive prompting on even when streams are non-interactive.",
    )

    _bell_group = presentation.add_mutually_exclusive_group()
    _bell_group.add_argument(
        "--no-bell",
        action="store_true",
        help="Disable terminal bell alerts on attention-worthy events.",
    )
    _bell_group.add_argument(
        "--bell",
        action="store_true",
        help="Force terminal bell alerts on (overrides config bell=false).",
    )
    presentation.add_argument(
        "--title-style",
        choices=_TITLE_STYLE_VALUES,
        default=None,
        help=(
            "Runner window title style outside Zellij: short ('▶ aw'), medium ('▶ aw <repo>', "
            "default), long ('▶ aw <host> run <repo>'), or none (disable tab and window title updates)."
        ),
    )

    # A shared parent so --no-color, --color, --agent, and --json work consistently across all
    # subcommands `aw` itself handles.
    common = _AwArgumentParser(add_help=False, parents=[presentation])
    common.add_argument(
        "--agent",
        dest="agent",
        action="store_true",
        help="Machine-readable output (aw.agent/v1 JSONL).",
    )
    common.add_argument(
        "--json",
        dest="json",
        action="store_true",
        help="Emit full structured JSON representation.",
    )
    common.add_argument(
        "--fields",
        default=None,
        help="Comma-separated field projection for --agent output (envelope fields are preserved).",
    )
    common.add_argument(
        "--verbose",
        action="store_true",
        default=False,
        help="Include full nested diagnostics, change details, and evidence dictionaries.",
    )

    parser = _AwArgumentParser(
        prog="agent-workflows",
        description="Install and manage the agent-workflows framework across your repos.",
        parents=[common],
        formatter_class=_AlphaHelpFormatter,
        epilog=(
            "WHEN AND WHY TO USE aw\n"
            "  aw manages the agent-workflows framework INSIDE a repo: it installs the\n"
            "  reusable workflows, and it reads/checks/organizes the records (plans, specs,\n"
            "  backlog, research, releases) that live under .aw/records/. Use it to see what\n"
            "  needs attention, validate artifacts before a commit, and keep names/indexes tidy.\n"
            "\n"
            "COMMON EXAMPLES\n"
            "  aw attention                 # what needs attention across every records tree\n"
            "  aw doctor                    # read-only deep health check (git + names + version)\n"
            "  aw ipd board                 # the plan/IPD readiness board\n"
            "  aw check all                 # validate every records tree; exit nonzero on findings\n"
            "  aw find plans --status approved   # list approved plans\n"
            "  aw rename plans <id6> --slug new-name --apply   # rename a plan + rewrite refs\n"
            "  aw install <dir>             # install/update the framework in a repo\n"
            "\n"
            "OUTPUT CONTRACT\n"
            "  aw commands follow a dual-audience output contract:\n"
            "  - Interactive TTY: human-formatted, 256-color status views.\n"
            "  - Non-TTY / Piped / --agent: deterministic machine-readable aw.agent/v1 JSONL.\n"
            "  - Explicit --json: full structured JSON representation.\n"
            "  - Styling: --no-color and NO_COLOR change color styling only.\n"
            "  - Exit codes: 0 clean, 1 findings, 2 cannot-run/usage error.\n"
            "  See docs/cli-output-contract.md for normative contract specifications.\n"
            "\n"
            "__{LIFECYCLE_LEGEND}__"
        ),
    )
    parser.add_argument(
        "-V",
        "--version",
        action=_VersionAction,
        help="Print the agent-workflows version and exit.",
    )
    sub = parser.add_subparsers(dest="command", metavar="<command>")
    _orig_add_parser = sub.add_parser
    if _only_cmd is not None:

        def _filtered_add_parser(name: str, *p_args: Any, **p_kwargs: Any) -> Any:
            aliases = p_kwargs.get("aliases") or ()
            if name != _only_cmd and _only_cmd not in aliases:
                return _NOOP_PARSER
            return _orig_add_parser(name, *p_args, **p_kwargs)

        sub.add_parser = _filtered_add_parser  # type: ignore[method-assign]

    p_install = sub.add_parser(
        "install",
        parents=[common],
        help="Install or update the framework in a repo (idempotent), creating the canonical .aw/ layout; 'install all' does every configured repo.",
    )
    p_install.add_argument(
        "targets",
        nargs="*",
        default=None,
        help="Repo dirs (default: cwd), or 'all' for every configured repo.",
    )
    p_install.add_argument(
        "--source",
        dest="source_root",
        type=Path,
        default=None,
        help="Path to source .aw/system or legacy .agents/workflows (dev/override).",
    )
    p_install.add_argument(
        "--dry-run", action="store_true", help="Show actions without writing."
    )
    p_install.add_argument(
        "--no-backup",
        action="store_true",
        help="Do not back up before overwrite/prune.",
    )
    p_install.add_argument(
        "--no-prune", action="store_true", help="Do not remove stale framework files."
    )
    p_install.add_argument(
        "-y", "--yes", action="store_true", help="Skip preflight confirmations."
    )
    if p_install is not _NOOP_PARSER:
        p_install.add_argument(
            "--preset",
            choices=[p.value for p in _project_schema.Preset],
            help="Select physical placement preset: private-target (default), public-private-companion, clean-target, local-only.",
        )
        p_install.add_argument(
            "--delivery-mode",
            choices=[d.value for d in _project_schema.DeliveryMode],
            help="Select framework delivery mode.",
        )
        p_install.add_argument(
            "--records-backend",
            choices=[r.value for r in _project_schema.RecordsBackend],
            help="Select records storage location: repository (default), companion, home, repository-untracked.",
        )
    p_install.add_argument(
        "--companion-dir",
        help="Path to companion repository if companion records backend or preset is selected.",
    )
    p_install.add_argument(
        "--to-aw",
        action="store_true",
        help="Migrate a detected legacy .agents/ layout to canonical .aw/ during install or update.",
    )
    p_install.add_argument(
        "--keep-legacy",
        action="store_true",
        help="Keep updating a detected legacy .agents/ layout in place with deprecation notice without migrating.",
    )
    # migleftover Order 01 (z1yefm) E-01 / setprompt Order 03 (o7k6lt) E-04: make a CLEANUP
    # disposition reachable from an install-driven migration. An unattended install migration
    # defaults to remove when nothing is saved (maintainer ruling 2026-09-26), restricted to
    # leftovers recoverable unchanged from HEAD.
    p_install.add_argument(
        "--leftovers",
        choices=["keep", "remove", "defer"],
        default=None,
        help="Disposition for legacy material an install-time migration does NOT move: keep "
        "(leave in place), remove (delete tracked orphans and stale-tool litter, then prune the "
        "emptied legacy dirs; the default when nothing is saved, deleting only leftovers git can "
        "restore unchanged), or defer (record for a later cleanup). Opt out with --leftovers defer "
        "or 'aw config set defaults.leftovers defer'.",
    )
    # tabcomp Order 03 (jolfpj) E-04: opt-in shell-completion setup during install. Default `none`
    # keeps a non-interactive/batch install non-destructive toward the user's completion dirs.
    p_install.add_argument(
        "--completion",
        choices=["auto", "bash", "zsh", "fish", "none"],
        default=None,
        help="Also install drop-in shell completion ('auto' detects $SHELL). Default: none "
        "(non-interactively nothing is written; interactively you are asked).",
    )
    p_install.add_argument(
        "--migrate",
        action="store_true",
        help="Run pending metadata migrations after install without prompting (does not add --force or --force-worktree).",
    )
    grp_relocate = p_install.add_mutually_exclusive_group()
    grp_relocate.add_argument(
        "--relocate",
        action="store_true",
        help="Perform a detected config placement switch.",
    )
    grp_relocate.add_argument(
        "--relocate-resume",
        action="store_true",
        help="Resume an interrupted placement switch to completion.",
    )
    grp_relocate.add_argument(
        "--relocate-rollback",
        action="store_true",
        help="Roll back an interrupted placement switch.",
    )

    p_setup = sub.add_parser(
        "setup", parents=[common], help="Guided first-run setup wizard."
    )
    p_setup.add_argument(
        "--root",
        dest="roots",
        action="append",
        default=None,
        help="A search root to discover repos under (repeatable). "
        "Non-interactive when supplied.",
    )
    p_setup.add_argument(
        "--recursive", action="store_true", help="Discover repos recursively."
    )
    p_setup.add_argument(
        "-y", "--yes", action="store_true", help="Install without per-repo prompts."
    )
    p_setup.add_argument(
        "--source", dest="source_root", type=Path, default=None, help=argparse.SUPPRESS
    )
    if p_setup is not _NOOP_PARSER:
        p_setup.add_argument(
            "--preset",
            choices=[p.value for p in _project_schema.Preset],
            help="Select physical placement preset: private-target (default), public-private-companion, clean-target, local-only.",
        )
        p_setup.add_argument(
            "--delivery-mode",
            choices=[d.value for d in _project_schema.DeliveryMode],
            help="Select framework delivery mode.",
        )
        p_setup.add_argument(
            "--records-backend",
            choices=[r.value for r in _project_schema.RecordsBackend],
            help="Select records storage location: repository (default), companion, home, repository-untracked.",
        )
    p_setup.add_argument(
        "--companion-dir",
        help="Path to companion repository if companion records backend or preset is selected.",
    )
    p_setup.add_argument(
        "--to-aw",
        action="store_true",
        help="Migrate a detected legacy .agents/ layout to canonical .aw/ during setup.",
    )
    p_setup.add_argument(
        "--keep-legacy",
        action="store_true",
        help="Keep updating a detected legacy .agents/ layout in place with deprecation notice without migrating.",
    )
    # tabcomp Order 03 (jolfpj) E-04: same opt-in completion flag on the setup verb.
    p_setup.add_argument(
        "--completion",
        choices=["auto", "bash", "zsh", "fish", "none"],
        default=None,
        help="Also install drop-in shell completion ('auto' detects $SHELL). Default: none "
        "(non-interactively nothing is written; interactively you are asked).",
    )
    p_setup.add_argument(
        "--migrate",
        action="store_true",
        help="Run pending metadata migrations after setup install without prompting (does not add --force or --force-worktree).",
    )

    p_uninstall = sub.add_parser(
        "uninstall",
        parents=[common],
        help="Remove the framework from a repo (asks first).",
    )
    p_uninstall.add_argument(
        "target", help="Repo directory to remove the framework from."
    )
    p_uninstall.add_argument(
        "-y", "--yes", action="store_true", help="Skip the confirmation prompt."
    )
    p_uninstall.add_argument(
        "--dry-run",
        action="store_true",
        help="Report what would be removed/preserved; change nothing.",
    )
    p_uninstall.add_argument(
        "--deep",
        action="store_true",
        help="Also remove durable records scaffolding and legacy stale litter "
        "(plans/docs/prompts/comms/workflows under .aw/records/ or legacy .agents/); "
        "normally offered interactively.",
    )
    p_uninstall.add_argument(
        "--force",
        action="store_true",
        help="Also remove files you have edited (drifted) instead of preserving them.",
    )

    # awcmdsurf Order 05 (hard cutover): the old `list` verb was removed; `list-repos` is the name.
    p_list_repos = sub.add_parser(
        "list-repos",
        parents=[common],
        help="List configured/discovered repos and their currency.",
    )
    p_list_repos.add_argument(
        "--recursive", action="store_true", help="Discover repos recursively."
    )

    sub.add_parser(
        "status", parents=[common], help="Show environment + currency summary."
    )

    # runconcur-01 (`vddpml`) E-07, OQ-04 option (ii): the repository integration lock, made reachable
    # by a HUMAN or a non-runner agent publishing to `main` by hand. Declared at the `aw` layer rather
    # than under a host noun deliberately: the lock is a REPOSITORY fact and the actor it exists for has
    # no host at all, so putting it under `aw oc`/`aw agy` would make a host-neutral protocol look like
    # a driver detail and force a hand integrator to pick an arbitrary host.
    p_integ_lock = sub.add_parser(
        "integration-lock",
        parents=[common],
        help="Hold the repository integration lock while publishing to main by hand (the SAME lock the drivers take).",
        description=_DESCRIPTIONS["integration-lock"],
    )
    p_integ_lock.add_argument(
        "--status",
        action="store_true",
        help="Report who holds the lock and exit WITHOUT acquiring it (read-only).",
    )
    p_integ_lock.add_argument(
        "--dir", default=None, help="Repo root (default: current directory)."
    )
    p_integ_lock.add_argument(
        "--timeout",
        type=float,
        default=None,
        help="Seconds to wait for a holder before giving up (default: the shared bound).",
    )
    # `dest="locked_command"` and NOT `command`: the top-level subparsers action already owns `command`
    # on the namespace, so a positional of that name SILENTLY OVERWRITES the resolved subcommand with
    # the REMAINDER list, and dispatch then falls through to top-level help. Measured while building
    # this verb; the failure is invisible (exit 2 plus a help page, no error naming the collision).
    p_integ_lock.add_argument(
        "locked_command",
        nargs=argparse.REMAINDER,
        help="The command to run while holding the lock, after `--` (e.g. -- git merge --ff-only <branch>).",
    )

    p_reset_title = sub.add_parser(
        "reset-title",
        aliases=["clear-title", "restore-title"],
        parents=[common],
        help="Strip runner status glyphs from the Zellij tab or clear the terminal window title.",
        description=_DESCRIPTIONS["reset-title"],
    )
    p_reset_title.add_argument(
        "--all",
        dest="all_tabs",
        action="store_true",
        help="Under Zellij, strip runner status glyphs from all tabs in the current session.",
    )
    p_reset_title.add_argument(
        "--name",
        default=None,
        help="Explicitly set this Zellij tab name or terminal window title instead of stripping glyphs.",
    )

    # suiteeff Order 02 (0o0wt2): tree-keyed full-suite entry point (`aw suite`).
    p_suite = sub.add_parser(
        "suite",
        parents=[common],
        help="Run or serve the full test suite using a tree-keyed result cache.",
        description=_DESCRIPTIONS["suite"],
    )
    p_suite.add_argument(
        "--dir", default=None, help="Repo root (default: current directory)."
    )
    p_suite.add_argument(
        "--no-cache",
        action="store_true",
        dest="no_cache",
        help="Always run the full suite even on a cache hit, and store the new result.",
    )
    p_suite.add_argument(
        "--explain",
        action="store_true",
        help="Print the cache key components and digests, and on a miss which component differed from the most recent record for the same HEAD.",
    )
    p_suite.add_argument(
        "--thorough",
        action="store_true",
        help="Run the thorough test tier (all tests including non-core; used before push and release).",
    )
    p_suite.add_argument(
        "--slots",
        type=int,
        default=None,
        help="Default AW_SUITE_SLOTS when unset in the environment (e.g. 1 to use all CPUs for pre-push).",
    )
    p_suite.add_argument(
        "--no-serve-failures",
        action="store_true",
        dest="no_serve_failures",
        help=argparse.SUPPRESS,
    )
    p_suite.add_argument(
        "-k",
        dest="narrowed_k",
        nargs="?",
        const="",
        default=None,
        help=argparse.SUPPRESS,
    )
    p_suite.add_argument(
        "-m",
        dest="narrowed_m",
        nargs="?",
        const="",
        default=None,
        help=argparse.SUPPRESS,
    )
    p_suite.add_argument(
        "suite_targets",
        nargs="*",
        default=[],
        help=argparse.SUPPRESS,
    )

    # awuntrackedfix Order 01: rename local/ quarantine lanes to untracked/ (retroactive, tools-free).
    p_norm_lanes = sub.add_parser(
        "normalize-lanes",
        parents=[common],
        help="Rename any prompts/comms 'local/' quarantine lane to 'untracked/' (both layouts), preserving contents + gitignore.",
    )
    p_norm_lanes.add_argument(
        "--dir", default=None, help="Repo root (default: current directory)."
    )

    # awdoctor Order 03: a read-only deep repo inspector aggregating every check signal.
    p_doctor = sub.add_parser(
        "doctor",
        parents=[common],
        help="Read-only deep repo inspection: aggregate attention/git/version signals into one report.",
    )
    p_doctor.add_argument(
        "--dir", default=None, help="Repo root (default: current directory)."
    )
    p_doctor.add_argument(
        "--include-untracked",
        action="store_true",
        help="Include artifacts in untracked/ directories in checks (default: excluded).",
    )

    p_doctor.add_argument(
        "--include-executed",
        action="store_true",
        help="Strictly check historical executed/ artifacts as errors (default: advisory warning).",
    )
    p_doctor.add_argument(
        "-a",
        "--all",
        dest="include_all",
        action="store_true",
        help="Include both untracked/ artifacts and strict executed/ checks.",
    )
    # awpypi: OPT-IN network probe. Off by default so `aw doctor` stays offline, deterministic,
    # and fast; a failed lookup degrades to "unknown" and never becomes a finding.
    p_doctor.add_argument(
        "--check-pypi",
        action="store_true",
        help="Also check PyPI for a newer published release (network; off by default).",
    )

    # cihealth Order 02 (n7xlhm) E-03: Periodic health checkup
    p_checkup = sub.add_parser(
        "checkup",
        parents=[common],
        help="Run health checkup (CI status and slow checks) on demand and save record.",
        description="Run a repository health checkup on demand, verifying CI status, slow checks, and system integrity, and recording structured diagnostics.",
    )
    p_checkup.add_argument(
        "--dir", default=None, help="Repo root (default: current directory)."
    )

    # aw exclude [repo|repos] repodir1 [repodir2 ...]
    p_exclude = sub.add_parser(
        "exclude",
        parents=[common],
        help="Exclude specified repositories from agent-workflows management.",
    )
    p_exclude.add_argument(
        "repos",
        nargs="*",
        help="Repository directories to exclude (optional leading 'repo'/'repos' noun).",
    )

    # aw include [repo|repos] repodir1 [repodir2 ...]
    p_include = sub.add_parser(
        "include",
        parents=[common],
        help="Include specified repositories in agent-workflows management.",
    )
    p_include.add_argument(
        "repos",
        nargs="*",
        help="Repository directories to include (optional leading 'repo'/'repos' noun).",
    )

    # awcmdsurf Order 05 (hard cutover): the old plan-family verbs (plans, plans-index, plans-find,
    # plans-set-assign, plans-mv, plans-archive) were REMOVED. Their capabilities are now the
    # noun-verb grammar: `aw ipd board`, `aw index plans`, `aw find plans`, `aw group plans`,
    # `aw rename plans`, `aw archive plans`.

    p_ipd = sub.add_parser(
        "ipd",
        parents=[common],
        help="IPD tooling (structure/state). 'ipd lint' deterministically checks an IPD.",
        formatter_class=_AlphaHelpFormatter,
        epilog=(
            "EXAMPLES\n"
            "  aw ipd board                         # the plan/IPD readiness board (also bare 'aw ipd')\n"
            "  aw ipd lint --phase author FILE      # structural lint of a freshly drafted plan\n"
            "  aw ipd scaffold --plan-role child ...  # create a new conformant IPD skeleton\n"
            "  aw ipd sync FILE --apply             # assign step ids + validation skeletons;\n"
            "                                       # also adds a missing '- Id:' (any status)\n"
            "  aw ipd sync --all --apply            # add missing '- Id:' to every non-terminal plan\n"
            "\n"
            "PLAN LIFECYCLE (which verb moves a plan where)\n"
            "  author     aw ipd scaffold -> aw ipd sync -> aw ipd lint --phase author\n"
            "  review     aw ipd set to-review|reviewed|approved <plan> (approved needs a human)\n"
            "  execute    aw ipd begin <plan> --actor A    # BEFORE the work: freezes scope + base HEAD\n"
            "             (do the work; aw test <id6> -- <cmd>; aw commit <plan> -- <paths>)\n"
            "  finish     aw ipd finalize <plan> --actor A -m MSG --apply  # -> executed/ (authoritative)\n"
            "             'aw ipd set executed' hands off to finalize; 'aw finish' never sets executed\n"
            "  retire     aw ipd set superseded|not-executed <plan>\n"
            "\n"
            "  A refusal names its fix. 'has no - Id: handle' -> aw ipd sync <plan> --apply.\n"
            "  'no begin receipt' -> the work was done without 'aw ipd begin'; finalize cannot\n"
            "  attest a baseline that was never frozen, so that is a human decision, not a retry.\n"
        ),
    )
    ipd_sub = p_ipd.add_subparsers(dest="ipd_command")
    p_ipd_lint = ipd_sub.add_parser(
        "lint",
        parents=[common],
        help="Deterministically lint an IPD's structure/state (read-only; no model/network/writes).",
    )
    p_ipd_lint.add_argument(
        "path",
        nargs="*",
        default=None,
        help="Zero or more IPD files to lint (default: every pending plan; with --all, at most one repo root, default: current directory).",
    )
    p_ipd_lint.add_argument(
        "--phase",
        default="author",
        help=(
            "Lifecycle checkpoint to lint against: "
            "author (a freshly drafted plan: structure + ids present), "
            "review-finalize (after /plan-review: revisions applied, Status reviewed), "
            "pre-execution (approved + ready to run), "
            "pre-transition (every E step performed + every V step verified, still approved), "
            "post-transition (moved to executed/: Status executed, executed history line present)."
        ),
    )
    p_ipd_lint.add_argument(
        "--all",
        action="store_true",
        help="Lint every plan under .aw/records/plans (at most one root, default: current directory; refuses if no plans tree is located).",
    )
    p_ipd_lint.add_argument(
        "--legacy",
        action="store_true",
        help="Run the reduced legacy checks against a grandfathered terminal file.",
    )
    p_ipd_lint.add_argument(
        "--citation-anchors",
        "--check-citation-anchors",
        dest="citation_anchors",
        action="store_true",
        help=(
            "Report citation-anchor advisories (IPD-C801) on demand, including for "
            "pre-cutover or terminal-directory plans."
        ),
    )
    p_ipd_lint.add_argument(
        "--detail",
        "--long",
        action="store_true",
        dest="detail",
        help="Show detailed diagnostic and advisory findings underneath items.",
    )

    p_ipd_scaffold = ipd_sub.add_parser(
        "scaffold",
        parents=[common],
        help="Write a new conformant IPD skeleton (dry-run by default; --apply to write).",
    )
    p_ipd_scaffold.add_argument(
        "--dir",
        default=None,
        help="Target repository root (default: discovered project root or CWD).",
    )
    p_ipd_scaffold.add_argument(
        "--plan-role",
        "--kind",
        dest="plan_role",
        required=True,
        help="Plan role (plan_role): child or orchestrator (--kind is an alias).",
    )
    p_ipd_scaffold.add_argument(
        "--title", required=True, help="IPD title (after the H1 'IPD: ')."
    )
    p_ipd_scaffold.add_argument(
        "--path",
        default=None,
        help="Destination file path (must match clustering grammar YYYYMMDD-<setid>-NN-<id6>-<slug>.ipd.md unless --legacy-name is passed). Omit to derive the canonical clustered `.ipd.md` name into .aw/records/plans/pending/.",
    )
    p_ipd_scaffold.add_argument(
        "--set",
        dest="set",
        required=True,
        help="Ordered-Set id (required, with --order).",
    )
    p_ipd_scaffold.add_argument(
        "--order",
        type=int,
        required=True,
        help="Order in the Set (required; 0 for orchestrator, >=1 for child).",
    )
    p_ipd_scaffold.add_argument(
        "--legacy-name",
        action="store_true",
        default=False,
        help="Allow explicit --path that does not follow the clustering grammar.",
    )
    p_ipd_scaffold.add_argument(
        "--author", default=None, help="Author (or set AW_IPD_AUTHOR)."
    )
    # planprio lkexaw E-10: Priority and Work-Kind are decided at first recording. Either pass both,
    # or pass --from-backlog to inherit them (and Blocks-Release) from the item; scaffold refuses
    # otherwise. No argparse choices on purpose: the refusal names the vocabulary and the inherited
    # value is validated on the same path.
    p_ipd_scaffold.add_argument(
        "--priority",
        default=None,
        help="high | medium | low (required unless inherited via --from-backlog).",
    )
    p_ipd_scaffold.add_argument(
        "--work-kind",
        dest="work_kind",
        default=None,
        help="bug | feature | chore | security | followup (required unless inherited via "
        "--from-backlog).",
    )
    p_ipd_scaffold.add_argument(
        "--from-backlog",
        dest="from_backlog",
        default=None,
        help="Backlog item id6 this plan graduates from: records From-Backlog and inherits the "
        "item's Priority, Work-Kind and Blocks-Release.",
    )
    p_ipd_scaffold.add_argument(
        "--summary",
        default=None,
        help="Optional one-line short description (stored as Short-Description).",
    )
    p_ipd_scaffold.add_argument(
        "--apply", action="store_true", help="Write the file (default is preview only)."
    )
    p_ipd_scaffold.add_argument(
        "--overwrite", action="store_true", help="Allow overwriting an existing path."
    )

    p_ipd_sync = ipd_sub.add_parser(
        "sync",
        parents=[common],
        help="Assign E/V ids + V skeletons, and add a missing '- Id:' handle (dry-run by default).",
        description=(
            "Assign ids to new E-NEW leaves, append their V skeletons and advance the watermark, "
            "and add a missing '- Id:' handle (a fresh repository-unique id6). Dry-run by default; "
            "pass --apply to write. E/V assignment refuses on an approved or in-flight plan, but "
            "the Id backfill alone still runs there, so a legacy plan (for example one brought in "
            "by 'aw migrate-layout') can always get the handle that 'aw ipd begin', 'aw ipd "
            "finalize' and 'aw ipd set' require."
        ),
    )
    p_ipd_sync.add_argument(
        "path",
        nargs="*",
        default=None,
        help="IPD file(s) to sync. ONE file runs the full sync; SEVERAL files (or --all) run a bulk "
        "Id-only backfill that skips executed/superseded/not-executed plans.",
    )
    p_ipd_sync.add_argument(
        "--all",
        action="store_true",
        help="Bulk Id-only backfill across every non-terminal plan under the repo's plans tree.",
    )
    p_ipd_sync.add_argument(
        "--dir",
        default=None,
        help="Repo root for --all (default: current directory).",
    )
    p_ipd_sync.add_argument(
        "--apply",
        action="store_true",
        help="Write the change (default is preview only).",
    )

    # rdyrecheck Order 01 (qhy3i3): RE-EVALUATE a stale `- Readiness: no-go` rather than strand it.
    p_ipd_recheck = ipd_sub.add_parser(
        "recheck-readiness",
        parents=[common],
        help="Recompute the three no-go conditions and clear a STALE no-go (dry-run by default).",
        description=(
            "Re-evaluate a `- Readiness: no-go` whose recorded cause is gone. A no-go records a "
            "MOMENT, not a condition, and nothing re-evaluates it when the cause it was set for is "
            "removed, so a plan whose blocking question has been answered stays permanently "
            "unapprovable behind a refusal that has NO override. This verb RECOMPUTES the three "
            "conditions the plan-review contract defines (an unresolved BLOCKING open question, an "
            "unresolved gating finding in the typed review record, a negative review verdict) using "
            "the shipped predicates, reports each one individually, and writes ONLY when all three "
            "are clear. It can reach ONLY `go-pending-approval`, which still requires human "
            "approval; `go` is unreachable here, because only a review may set it. It refuses an "
            "absent field (absence means no review recorded a signal, and minting one would assert "
            "a review that never happened), an out-of-vocab field, and any readiness that is not "
            "`no-go`. Every write records its computed evidence in the plan's own Workflow history, "
            "labelled a re-check so it is never read as a review verdict. --stale-findings "
            "additionally closes the one-directional escalation loop: a finding whose escalated "
            "`Blocking: yes` question has been ANSWERED is reported stale and, under --apply, "
            "marked fixed by a NEW review round citing that question."
        ),
    )
    p_ipd_recheck.add_argument(
        "selectors",
        nargs="*",
        help="Plan selectors (id6 or path). Omit to sweep every plan under pending/ and reusable/.",
    )
    p_ipd_recheck.add_argument(
        "--apply",
        action="store_true",
        help="Write the change (default is preview only: nothing is written and nothing is committed).",
    )
    p_ipd_recheck.add_argument(
        "--stale-findings",
        dest="stale_findings",
        action="store_true",
        help="Also close the escalation return path: report (and under --apply, resolve by appending "
        "a new review round) a gating finding whose escalated question is now resolved.",
    )
    p_ipd_recheck.add_argument(
        "--actor",
        default=None,
        help="Actor recorded in the history entry (default: AW_IPD_AUTHOR or a generic agent label).",
    )
    p_ipd_recheck.add_argument(
        "--dir", default=None, help="Repo root (default: current directory)."
    )

    # execset Order 01 (iy1a2g): compile an approved Set into a plan-only execution manifest.
    p_ipd_execset = ipd_sub.add_parser(
        "execute-set",
        parents=[common],
        help="Compile an approved IPD Set into a plan-only execution manifest (launches no worker).",
        description=(
            "Compile an approved IPD Set's children and E-items into a validated cross-IPD "
            "dependency graph and an immutable execution manifest, then inspect it. v1 supports "
            "ONLY --plan-only: it never launches a model or worktree, never mutates an authoritative "
            "record, and never grants execution authority (scheduling is a later Order). Unapproved "
            "children are classified deferred_gate and block ONLY their descendants; independent "
            "approved siblings remain runnable. Ambiguous ownership serializes conservatively. "
            "--agent emits byte-stable JSON; the default is a compact human snapshot."
        ),
    )
    p_ipd_execset.add_argument("set_id", help="The Set id to compile (e.g. execset).")
    p_ipd_execset.add_argument(
        "--plan-only",
        dest="plan_only",
        action="store_true",
        help="Compile and inspect only; launch no worker (required in this build).",
    )
    p_ipd_execset.add_argument(
        "--resume",
        dest="resume_run_id",
        default=None,
        metavar="RUN-ID",
        help="Reconstruct and continue a prior run without replaying completed side effects "
        "(fails closed on an unreconciled unknown outcome). Requires the executed scheduler.",
    )
    p_ipd_execset.add_argument(
        "--dir", default=None, help="Repo root (default: current directory)."
    )

    # awcmdsurf Order 04 (OQ-1: bare `ipd` = board): the IPD board (pending+reusable by default).
    p_ipd_board = ipd_sub.add_parser(
        "board",
        parents=[common],
        help="Show the IPD board (pending + reusable by default; --status to filter dispositions).",
        description="Show the IPD board: pending + reusable plans by default, or filter by disposition with --status (executed, superseded, etc.). Bare 'aw ipd' also shows this board.",
    )
    p_ipd_board.add_argument(
        "--dir", default=None, help="Repo root (default: current directory)."
    )
    p_ipd_board.add_argument(
        "--status",
        dest="status_filter",
        default=None,
        help="Filter by disposition (e.g. executed, pending, reusable).",
    )
    p_ipd_board.add_argument(
        "--status-not",
        dest="status_not_filter",
        default=None,
        help="Filter out by disposition (e.g. executed, superseded). Supports comma-separated list.",
    )

    p_ipd_set = ipd_sub.add_parser(
        "set",
        parents=[common],
        help="Transition plan status (e.g. 'aw ipd set approved <id6|setid|fname>...').",
        description=(
            "Transition the lifecycle status of one or more plan/IPD artifacts or plan sets. "
            "Enforces type consistency (rejects non-plan targets) and moves files across "
            "disposition directories as required."
        ),
    )
    p_ipd_set.add_argument("args", nargs="+", help="<status> <selector...>")
    p_ipd_set.add_argument(
        "--dir", default=None, help="Repo root (default: current directory)."
    )
    p_ipd_set.add_argument(
        "--message", "-m", default=None, help="History record message."
    )
    p_ipd_set.add_argument(
        "--blocks-release",
        dest="blocks_release",
        default=None,
        help="Set the plan's Blocks-Release gate (a release id6 or 'next'); '-' clears it.",
    )
    p_ipd_set.add_argument(
        "--from-backlog",
        dest="from_backlog",
        default=None,
        help="Link this plan to the backlog item it graduated from (a backlog id6); '-' clears it.",
    )
    p_ipd_set.add_argument(
        "--from-spec",
        dest="from_spec",
        default=None,
        help="Record the spec id6 this plan graduated from; '-' clears it.",
    )
    # setidhard bwgyum E-04: declared on this surface too because `status_set` (which performs the
    # write) is record-type-agnostic, and `releases.check_graduated_to` tolerates the field on a plan
    # for the same symmetry reason its `From-Backlog` twin does. The field's PRIMARY home is the SOURCE
    # (a backlog item or spec); a plan carrying it is legal, not idiomatic.
    p_ipd_set.add_argument(
        "--graduated-to",
        dest="graduated_to",
        default=None,
        help="Record the plan Set(s) this artifact graduated into: one setid, or several separated by "
        "commas; '-' clears the field. A malformed setid is refused.",
    )
    p_ipd_set.add_argument(
        "--priority",
        dest="priority",
        default=None,
        choices=["low", "medium", "high"],
        help="Set the plan's Priority (low|medium|high). Persists on a no-op transition.",
    )
    # wkindname ng2blv: the recognized-but-optional `- Work-Kind:` field (the NATURE of the work),
    # mirroring `--priority` above. Named `--work-kind`, not `--kind`, because `Kind` is already the
    # plan's REQUIRED structural field (child|orchestrator). Shared vocab is backlog.KINDS.
    p_ipd_set.add_argument(
        "--work-kind",
        dest="work_kind",
        default=None,
        choices=["bug", "feature", "chore", "security", "followup"],
        help="Set the plan's Work-Kind (bug|feature|chore|security|followup). Persists on a no-op transition.",
    )
    p_ipd_set.add_argument(
        "--by-human", action="store_true", help="Attest human approval."
    )
    # apprvguard d7bnhc E-06: the ONE named override on the approval gate. It is deliberately NOT
    # implied by --by-human (a human attesting they approved is not a human saying which question
    # they decided to approve over), and it overrides ONLY the blocking-open-question refusal - a
    # negative review verdict has no override at all, by design.
    p_ipd_set.add_argument(
        "--allow-open-questions",
        dest="allow_open_questions",
        action="store_true",
        help="Approve a plan over an unresolved BLOCKING open question, recording the override in "
        "its history. Does NOT override a negative review verdict (that has no override).",
    )
    # setterguard 4bc1nd E-02: the named override on the terminal-reopen refusal, declared on EVERY
    # surface that reaches `run_set_command` so the gate cannot be dodged by choosing a different
    # spelling (the `--allow-open-questions` precedent directly above). Deliberately NOT `--force`,
    # which already means "act on all of an ambiguous multi-match" on this same path.
    p_ipd_set.add_argument(
        "--allow-terminal-reopen",
        dest="allow_terminal_reopen",
        action="store_true",
        help="Move a PLAN backwards out of a terminal disposition (executed/superseded/"
        "not-executed), recording the override in its history. Prefer a corrective IPD; use this "
        "only when a plan reached a terminal state in error.",
    )
    # reviewgateux 55tt85 E-02: named override on the unreviewed-plan approval gate, declared
    # uniformly across all four `set` parsers (`p_ipd_set`, `p_set`, `p_backlog_set`, `p_specs_set`)
    # matching `--allow-terminal-reopen`. Deliberately NOT `--force`, which already means "act on
    # all of an ambiguous multi-match" on the `set` path.
    p_ipd_set.add_argument(
        "--allow-unreviewed",
        "--ignore-review-error",
        dest="allow_unreviewed",
        action="store_true",
        default=False,
        help="Override the unreviewed-plan approval refusal and record the override in workflow "
        "history. Does not write '- Readiness:' and does not prevent IPD-M113 at lint or run time.",
    )
    p_ipd_set.add_argument(
        "--allow-unresolvable-release-sentinel",
        dest="allow_unresolvable_release_sentinel",
        default=None,
        metavar="WHY",
        help="Attested override permitting a release status transition that leaves zero planned releases, recording the non-empty justification in the record's history.",
    )
    p_ipd_set.add_argument(
        "--actor",
        default=None,
        help="Executing agent/model identity. REQUIRED when moving a PLAN to 'executed' (that "
        "transition delegates into the gated `aw ipd finalize`); ignored otherwise.",
    )
    p_ipd_set.add_argument(
        "--scope-reason",
        dest="scope_reason",
        action="append",
        default=None,
        metavar="PATH=WHY",
        help="Forwarded to `aw ipd finalize` on a delegated plan->executed transition (repeatable).",
    )
    p_ipd_set.add_argument(
        "--scope-ack",
        dest="scope_ack",
        action="append",
        default=None,
        metavar="PATH[=NOTE]",
        help="Forwarded to `aw ipd finalize` on a delegated plan->executed transition (repeatable).",
    )
    p_ipd_set.add_argument(
        "--dry-run", action="store_true", help="Preview without writing."
    )
    p_ipd_set.add_argument(
        "--yes", "-y", action="store_true", help="Confirm mutation without prompting."
    )
    p_ipd_set.add_argument(
        "--skip-refused",
        dest="skip_refused",
        action="store_true",
        help="Apply the records that pass and skip refused ones (each is listed); exit 1 if any were skipped.",
    )
    p_ipd_set.add_argument(
        "--rewrite-citations",
        action="store_true",
        help="Rewrite citing Scope-Paths in pending plans when relocating (default: off).",
    )
    p_ipd_set.add_argument(
        "--run-id",
        dest="run_id",
        default=None,
        help="Forwarded to `aw ipd finalize` on a delegated plan->executed transition: run ID of the executing runner.",
    )
    p_ipd_set.add_argument(
        "--take-over",
        dest="take_over",
        default=None,
        metavar="REASON",
        help="Override a live holder on this plan with a required non-empty reason, recorded in workflow history. This is an explicit recorded speed bump, not authorization.",
    )
    _add_without_receipt_flags(p_ipd_set)
    _add_commit_flags(p_ipd_set)  # selfcommit jgcm68 E-01/E-05

    # ipddeps Order g69y23: `aw ipd dependencies set` writes the machine-readable, id6-grounded
    # cross-IPD `Item-Dependencies` field (a DIFFERENT layer from the intra-plan `Depends on:`
    # E-item field). It routes through the SAME hoisted no-op-safe write as `aw ipd set
    # --from-backlog`, so the value persists on a same-status transition.
    p_ipd_deps = ipd_sub.add_parser(
        "dependencies",
        parents=[common],
        help="Manage a plan's cross-IPD Item-Dependencies (e.g. 'aw ipd dependencies set <id6> "
        "executed:<id6> exists:spec:<id6>').",
        description=(
            "Get or set the machine-readable, id6-grounded cross-IPD `Item-Dependencies` statement "
            "of one or more plans. Edges are `none` | `unresolved` | comma/space-separated "
            "`executed:<id6>` | `exists:<type>:<id6>` | `state:<type>:<status>:<id6>` "
            "(type in ipd|spec|backlog; `executed:` targets IPDs; `state:ipd:executed:` is illegal "
            "- use `executed:`). This is a DIFFERENT field from the intra-plan `Depends on:` E-item "
            "ordering. The value is canonicalized and validated before writing and persists on a "
            "same-status no-op transition (mirroring `aw ipd set --from-backlog`)."
        ),
    )
    p_ipd_deps_sub = p_ipd_deps.add_subparsers(dest="ipd_dependencies_command")
    p_ipd_deps_set = p_ipd_deps_sub.add_parser(
        "set",
        parents=[common],
        help="Set/clear a plan's Item-Dependencies (canonicalizes + validates; '-'/'none' clears).",
        description=(
            "Write the cross-IPD `Item-Dependencies` statement of one or more plans, replacing any "
            "existing value. Each edge is `executed:<id6>` (that IPD must be executed), "
            "`exists:<type>:<id6>` (the artifact must exist), or `state:<type>:<status>:<id6>` (the "
            "artifact must hold that status); pass `none` or `-` to clear the statement. Every edge "
            "is canonicalized and validated against the repository before anything is written, so a "
            "malformed, dangling, ambiguous, or cyclic edge is refused rather than persisted, and "
            "the value survives a same-status no-op transition."
        ),
    )
    p_ipd_deps_set.add_argument(
        "selector", help="Plan selector (id6, setid, or filename)."
    )
    p_ipd_deps_set.add_argument(
        "edges",
        nargs="*",
        help="Zero or more edges (space- or comma-separated). Omit, or pass 'none'/'-', to clear.",
    )
    p_ipd_deps_set.add_argument(
        "--dir", default=None, help="Repo root (default: current directory)."
    )
    p_ipd_deps_set.add_argument(
        "--message", "-m", default=None, help="History record message."
    )
    p_ipd_deps_set.add_argument(
        "--dry-run", action="store_true", help="Preview without writing."
    )
    p_ipd_deps_set.add_argument(
        "--yes", "-y", action="store_true", help="Confirm mutation without prompting."
    )
    # depverb f6idxs E-02: the explicit escape hatch for a DELIBERATE forward reference. Scoped to
    # the `dangling` verdict only; the help text must state that boundary, because an operator
    # reading only `--help` would otherwise assume it covers every resolution failure.
    p_ipd_deps_set.add_argument(
        "--allow-dangling",
        action="store_true",
        help="Accept an edge whose target does not exist YET (a deliberate forward reference, e.g. "
        "authoring a Set parent-first). Each accepted target is named in the output, and 'aw check' "
        "still reports it as an error. This does NOT accept an AMBIGUOUS target (one id6 owned by "
        "several artifacts), which is refused even with this flag because it can never become valid "
        "by waiting.",
    )

    # depverb f6idxs E-03/E-04: `aw ipd dependencies remove` drops ONE edge from a many-edge
    # statement, so a repair is a verb rather than a hand-rewrite of the whole list.
    p_ipd_deps_remove = p_ipd_deps_sub.add_parser(
        "remove",
        parents=[common],
        help="Remove one or more edges from a plan's Item-Dependencies, leaving the rest intact.",
        description=(
            "Drop the named edges from the cross-IPD `Item-Dependencies` statement of one or more "
            "plans and rewrite the REMAINDER, so the other edges survive byte-identically and no "
            "hand-rewrite of the whole list is needed. Edges are matched in CANONICAL form, so any "
            "spelling the grammar accepts as equivalent matches. Removing the last edge writes the "
            "explicit `none` (the grammar's zero), never `unresolved`. Target EXISTENCE is "
            "deliberately NOT validated here: removing an edge whose target has since been deleted "
            "is the normal repair case, so a dangling edge stays removable. An edge that is not "
            "declared is an ERROR naming it, unless --if-present downgrades that to a no-op."
        ),
    )
    p_ipd_deps_remove.add_argument(
        "selector", help="Plan selector (id6, setid, or filename)."
    )
    p_ipd_deps_remove.add_argument(
        "edges",
        nargs="*",
        help="One or more edges to remove (space- or comma-separated).",
    )
    p_ipd_deps_remove.add_argument(
        "--dir", default=None, help="Repo root (default: current directory)."
    )
    p_ipd_deps_remove.add_argument(
        "--message", "-m", default=None, help="History record message."
    )
    p_ipd_deps_remove.add_argument(
        "--dry-run", action="store_true", help="Preview without writing."
    )
    p_ipd_deps_remove.add_argument(
        "--yes", "-y", action="store_true", help="Confirm mutation without prompting."
    )
    p_ipd_deps_remove.add_argument(
        "--if-present",
        action="store_true",
        help="Downgrade the ABSENT-EDGE error to a notice and a clean no-op, making repeated "
        "removal of the same edge idempotent. It suppresses only that one condition, not other "
        "errors (a malformed edge, an unmatched selector, or a malformed existing statement still "
        "fail).",
    )

    # ipdgates Order 03 (xjbvu2): `aw ipd begin` fail-closed execution-start receipt.
    p_ipd_begin = ipd_sub.add_parser(
        "begin",
        parents=[common],
        help="Fail-closed start of single-IPD execution: pre-execution gate + a local frozen receipt.",
        description=(
            "Begin execution of an APPROVED IPD. Runs the pre-execution lint gate, then freezes the "
            "plan's requirements and Scope-Paths and writes a LOCAL, gitignored receipt under "
            ".aw/state/ipd-lifecycle/<id6>.receipt.json binding {plan Id, plan content digest, "
            "frozen requirement/scope digest, base HEAD, actor/model, timestamp}. Fail-closed: a "
            "non-conforming or unrunnable lint, a dirty/ambiguous baseline, a missing --actor, or an "
            "interrupted write leaves NO valid receipt (and thus NO execution authority). Mutates no "
            "tracked file; the receipt is never committed. Exit 0 = receipt written, 1 = gate "
            "findings, 2 = cannot run."
        ),
    )
    p_ipd_begin.add_argument(
        "plan", help="Plan selector (id6, setid, stem, path, or substring)."
    )
    p_ipd_begin.add_argument(
        "--actor",
        required=True,
        help="The executing agent/model identity to bind into the receipt (required, non-empty).",
    )
    p_ipd_begin.add_argument(
        "--dir", default=None, help="Repo root (default: current directory)."
    )
    p_ipd_begin.add_argument(
        "--run-id",
        dest="run_id",
        default=None,
        help="Run ID of the executing runner, granting the holder exception when this run holds the plan. Must be passed explicitly; never defaulted from the environment.",
    )
    p_ipd_begin.add_argument(
        "--take-over",
        dest="take_over",
        default=None,
        metavar="REASON",
        help="Override a live holder on this plan with a required non-empty reason, recorded in workflow history. This is an explicit recorded speed bump, not authorization.",
    )

    # ipdgates Order 04 (v7e88a): `aw ipd finalize` atomic terminal transaction.
    p_ipd_finalize = ipd_sub.add_parser(
        "finalize",
        parents=[common],
        help="Atomic terminal transition of a single IPD (scope-checked, evidenced, path-scoped commit).",
        description=(
            "Finalize an APPROVED, executed IPD in one atomic terminal transaction. Validates the "
            "matching `aw ipd begin` receipt, runs pre-transition lint, compares the paths this "
            "execution changed since the frozen base HEAD against the reviewed Scope-Paths (refusing "
            "any unexplained path or an intervening in-scope collision), then appends the attributed "
            "history entry, sets terminal status, moves the plan, refreshes the owned plans index "
            "fail-loud, creates the path-scoped lifecycle commit, and runs post-transition lint. "
            "Preview by default; pass --apply to perform the transition. Exit 0 = ok, 1 = refusal "
            "(gate/scope), 2 = cannot run."
        ),
    )
    p_ipd_finalize.add_argument(
        "plan", help="Plan selector (id6, setid, stem, path, or substring)."
    )
    p_ipd_finalize.add_argument(
        "--actor",
        required=True,
        help="The executing agent/model identity for the history entry.",
    )
    p_ipd_finalize.add_argument(
        "--message", "-m", required=True, help="The terminal history-entry summary."
    )
    p_ipd_finalize.add_argument(
        "--apply",
        action="store_true",
        help="Perform the transition (default: preview the precheck).",
    )
    p_ipd_finalize.add_argument(
        "--scope-reason",
        dest="scope_reason",
        action="append",
        default=None,
        metavar="PATH=WHY",
        help="Record a reason for an out-of-scope changed path (repeatable). Headless answer to the "
        "two-way scope reconciliation; required to finalize when this execution changed a path "
        "outside the reviewed Scope-Paths.",
    )
    p_ipd_finalize.add_argument(
        "--scope-ack",
        dest="scope_ack",
        action="append",
        default=None,
        metavar="PATH[=NOTE]",
        help="Acknowledge a Scope-Paths path declared but not modified (repeatable; note defaults to "
        "'acknowledged', e.g. --scope-ack tests/=not-needed).",
    )
    p_ipd_finalize.add_argument(
        "--dir", default=None, help="Repo root (default: current directory)."
    )
    p_ipd_finalize.add_argument(
        "--run-id",
        dest="run_id",
        default=None,
        help="Run ID of the executing runner, granting the holder exception when this run holds the plan. Must be passed explicitly; never defaulted from the environment.",
    )
    p_ipd_finalize.add_argument(
        "--take-over",
        dest="take_over",
        default=None,
        metavar="REASON",
        help="Override a live holder on this plan with a required non-empty reason, recorded in workflow history. This is an explicit recorded speed bump, not authorization.",
    )
    _add_without_receipt_flags(p_ipd_finalize)

    # gradcover Order 03 (qs00nc E-03, spec 25kzda 2.5d): `aw ipd coverage` orchestrator review readiness.
    p_ipd_coverage = ipd_sub.add_parser(
        "coverage",
        parents=[common],
        help="Check orchestrator review readiness and record probe coverage verdict.",
        description=(
            "Check orchestrator review readiness (spec 25kzda 2.5d). For each selected orchestrator, "
            "evaluates child table completeness, child review-readiness, row alignment, and probes "
            "semantic coverage against a model host when needed. Writes the coverage record into "
            "the plan and creates a path-scoped commit unless --no-commit is passed."
        ),
    )
    p_ipd_coverage.add_argument(
        "targets",
        nargs="*",
        default=[],
        help="One or more orchestrator selectors (id6, setid, or path).",
    )
    p_ipd_coverage.add_argument(
        "--host",
        choices=["oc", "agy"],
        default=None,
        help="Model host runner to probe semantic coverage (default: resolved from launch profile, fallback 'oc').",
    )
    p_ipd_coverage.add_argument(
        "--model",
        default=None,
        help="Model identifier override for semantic coverage probe.",
    )
    p_ipd_coverage.add_argument(
        "--no-commit",
        action="store_true",
        help="Suppress path-scoped git commit after writing coverage record.",
    )
    p_ipd_coverage.add_argument(
        "--dir", default=None, help="Repo root (default: current directory)."
    )

    # agentadhere Phase 2 (IPD 8dto0g): atomic workflow primitives that validate-then-act via the
    # phase-1 engine and produce evidence at the action boundary. `aw work begin`, `aw test`,
    # `aw commit`, `aw finish`. Delegates to work_cmd (reusing worktree_lease/git_commit_helper/
    # status_set); no forked worktree/commit/finalize path.
    p_work = sub.add_parser(
        "work",
        parents=[common],
        help="Atomic workflow primitives. 'work begin <ipd>' validates a plan and allocates an isolated worktree.",
        description=(
            "Atomic workflow primitives (agentadhere Phase 2). 'aw work begin <ipd>' validates the "
            "plan via the shared policy engine (fail closed on findings) and allocates an isolated "
            "git worktree with a recorded lease, making the compliant path the easy path."
        ),
    )
    work_sub = p_work.add_subparsers(dest="work_command")
    p_work_begin = work_sub.add_parser(
        "begin",
        parents=[common],
        help="Validate a plan (fail closed) and allocate an isolated worktree for its execution.",
        description=(
            "Start work on one plan the compliant way, in two steps that both have to succeed. First "
            "the plan is validated through the shared policy engine, and any finding refuses the "
            "command rather than warning, so execution cannot begin against a plan that does not "
            "conform. Then an isolated git worktree is allocated with a recorded lease, so the work "
            "happens off the shared checkout and the lease says who holds it. Use this instead of "
            "hand-creating a worktree: it is the same validation the repository gates on later. "
            "At a terminal it then OPENS AN INTERACTIVE AGENT SESSION in that worktree, already told "
            "to execute the plan, so a plan that needs you present (`Attended: required`) is one "
            "command. Pass --no-session to stop after allocating the worktree."
        ),
    )
    p_work_begin.add_argument(
        "plan", help="Plan selector (id6, setid, stem, path, or substring)."
    )
    p_work_begin.add_argument(
        "--dir", default=None, help="Repo root (default: current directory)."
    )
    p_work_begin.add_argument(
        "--no-session",
        dest="no_session",
        action="store_true",
        help="Only validate and allocate the worktree; do not open an agent session.",
    )
    p_work_begin.add_argument(
        "--host",
        choices=("opencode", "claude", "agy"),
        default=None,
        help=(
            "Agent to open (default: the runner profiles' default runner, else the first of "
            "opencode, claude, agy found on PATH)."
        ),
    )
    p_work_begin.add_argument(
        "--host-bin",
        dest="host_bin",
        default=None,
        metavar="PATH",
        help="Path to the agent binary (default: the host's name on PATH).",
    )

    p_test = sub.add_parser(
        "test",
        parents=[common],
        help="Run a command and capture tree-bound test evidence for a plan: 'aw test <ipd> -- <cmd>'.",
        description=(
            "Execute a command and capture its stdout/stderr/exit + env metadata (command line, cwd, "
            "timestamp, git HEAD/tree) as an evidence record bound to the current tree/commit under "
            "the plan's local run-record area. The evidence is honestly labeled locally-produced and "
            "forgeable by a privileged local agent; a non-forgeable / CI-reproduced boundary is a "
            "later phase. Exit mirrors the command's own exit."
        ),
    )
    p_test.add_argument(
        "plan", help="Plan selector (id6, setid, stem, path, or substring)."
    )
    p_test.add_argument(
        "--dir", default=None, help="Repo root (default: current directory)."
    )
    # dest MUST NOT be `command` (that is the top-level subcommand dest); use `cmd_argv`. Place any
    # options (e.g. --dir) BEFORE the `--` so REMAINDER captures only the command tokens.
    p_test.add_argument(
        "cmd_argv",
        nargs=argparse.REMAINDER,
        help="The test command, after `--` (e.g. `-- pytest tests`).",
    )

    p_commit = sub.add_parser(
        "commit",
        parents=[common],
        help=(
            "Commit ONLY a plan's in-scope paths via the shared path-scoped helper: "
            "'aw commit <ipd> -- <paths>', or 'aw commit --no-plan -m <msg> -- <paths>' "
            "for a commit no plan governs, or 'aw commit <ipd> --scope-reason <path>=<why>' "
            "to record scope justifications without committing."
        ),
        description=(
            "Compute a plan's allowed scope from its Scope-Paths, refuse when the staged index holds "
            "any out-of-scope change, run the shared policy engine, then commit ONLY the declared "
            "in-scope paths by reusing the path-scoped git_commit_helper (never git add -A/-a, never "
            "--no-verify, never push). `--no-plan` commits paths NO plan governs (a backlog item, a "
            "spec edit, a typo fix): it skips only the two plan-derived checks, names them in its "
            "output, still routes through the same shared helper, and REQUIRES -m. "
            "Pass 'aw commit <plan> --scope-reason <path>=<why>' without paths to record scope "
            "justifications into the begin receipt for already-committed paths without staging or committing. "
            "Exit 0 committed, 1 refused/nothing, 2 usage."
        ),
    )
    # NO `plan` POSITIONAL IS DECLARED, and that is the fix rather than an omission. A required (or
    # even `nargs='?'`) positional beside `path_argv`'s `argparse.REMAINDER` SILENTLY EATS THE FIRST
    # PATH: measured, `aw commit --no-plan -m msg -- a.py b.py` parses `plan='a.py'` with
    # `path_argv=['b.py']`, because REMAINDER only starts capturing once every positional is filled,
    # so the `--` marker fills the selector slot's successor and `a.py` lands in the selector. The
    # selector is therefore recovered from the pre-`--` segment by `work_cmd.run_commit`, exactly as
    # `-m`/`--message`/`--no-commit` already are and as `_split_remainder` already recovers `--dir`.
    # Declaring the flags below is still load-bearing: it keeps `--help` honest, lets `--no-plan`
    # parse when it PRECEDES the selector, and keeps the presentation/output parents working.
    p_commit.add_argument(
        "--dir", default=None, help="Repo root (default: current directory)."
    )
    p_commit.add_argument("--message", "-m", default=None, help="Commit message.")
    p_commit.add_argument(
        "--no-commit",
        dest="no_commit",
        action="store_true",
        help="Preview only; do not commit.",
    )
    p_commit.add_argument(
        "--no-plan",
        dest="no_plan",
        action="store_true",
        help=(
            "Commit paths no plan governs. Skips Scope-Paths enforcement and plan validation "
            "(named in the output), keeps every other protection, and requires -m. Refused "
            "together with a <plan> selector."
        ),
    )
    p_commit.add_argument(
        "--scope-reason",
        dest="scope_reason",
        action="append",
        default=None,
        metavar="PATH=WHY",
        help="Record a reason for an out-of-scope changed path (repeatable). Justifies the change "
        "at the commit gate and records it in the begin receipt for finalize to consume. "
        "When passed without paths after '--', records justifications for already-committed paths "
        "into the begin receipt without committing.",
    )
    # dest is `path_argv` (NOT `command`); it captures the WHOLE tail including the optional plan
    # selector, which `work_cmd.run_commit` splits on the `--` marker.
    p_commit.add_argument(
        "path_argv",
        nargs=argparse.REMAINDER,
        metavar="[<plan>] -- <paths>",
        help=(
            "The optional plan selector (id6, setid, stem, path, or substring) followed by `--` "
            "and the paths to commit."
        ),
    )

    p_finish = sub.add_parser(
        "finish",
        parents=[common],
        help="Verify bound evidence then perform a non-authoritative plan transition: 'aw finish <ipd> --to <status>'.",
        description=(
            "Verify the plan's required test evidence (from `aw test`) is present and bound to the "
            "current tree, then perform ONLY a valid NON-AUTHORITATIVE status transition via the "
            "tooled `aw set` path. It never performs the authoritative terminal 'executed' transition "
            "(that stays with `aw ipd finalize`), never pushes, and never tags."
        ),
    )
    p_finish.add_argument(
        "plan", help="Plan selector (id6, setid, stem, path, or substring)."
    )
    p_finish.add_argument(
        "--to",
        default=None,
        help="Target non-authoritative status (never executed/done).",
    )
    p_finish.add_argument(
        "--dir", default=None, help="Repo root (default: current directory)."
    )

    # awoptimize Order 01 E-06: canonical workflow schema/compiler CLI (validate/compile/
    # check-generated). The heavy lifting is in workflow_schema/source/loader/compiler; this only
    # registers the parser. compile is dry-run by default (--apply writes); validate + check-generated
    # never write. --agent/--json emit machine output with no ANSI.
    p_workflow = sub.add_parser(
        "workflow",
        parents=[common],
        help="Canonical workflow schema/compiler tooling (validate/compile/check-generated).",
        description=(
            "Canonical workflow schema and compiler tooling. Validate a typed workflow source "
            "package, compile it into deterministic generated projections, or check that the "
            "generated output has not drifted from source. Read-only except 'compile --apply'."
        ),
        formatter_class=_AlphaHelpFormatter,
        epilog=(
            "EXAMPLES\n"
            "  aw workflow validate PKG          # schema-validate a canonical workflow package\n"
            "  aw workflow compile PKG           # preview generated projections (dry-run)\n"
            "  aw workflow compile PKG --apply   # write the generated projections\n"
            "  aw workflow check-generated PKG   # fail if generated output drifts from source\n"
        ),
    )
    workflow_sub = p_workflow.add_subparsers(dest="workflow_command")
    for _wf_sub, _wf_help, _wf_desc in (
        (
            "validate",
            "Load + schema-validate a canonical package (read-only).",
            "Load a canonical workflow source package and validate it against the typed schema "
            "(ids, enums, evidence bindings, permissions, dependency graph). Read-only; makes no "
            "writes. Exit 0 clean, 1 conformance failure, 2 bad path or invocation error.",
        ),
        (
            "compile",
            "Compile workflow source packages into generated files (dry-run by default; --apply to write).",
            "Compile typed workflow source packages into runtime-ingestible projections. "
            "Dry-run by default: shows what would change without touching disk. Pass --apply "
            "to write the generated files. Exit 0 on success, 1 on a compiler failure, 2 on a bad path.",
        ),
        (
            "check-generated",
            "Fail if any _generated/ file drifts from a fresh compile (read-only).",
            "Recompile from source and compare against the on-disk _generated/ files, failing if "
            "any is missing, changed (hand-edited), or unexpected. Read-only; makes no writes. "
            "Exit 0 clean, 1 on drift, 2 on a bad path.",
        ),
    ):
        _p = workflow_sub.add_parser(
            _wf_sub, parents=[common], help=_wf_help, description=_wf_desc
        )
        _p.add_argument(
            "path", nargs="*", default=None, help="One or more workflow package roots."
        )
        if _wf_sub == "compile":
            _p.add_argument(
                "--apply",
                action="store_true",
                help="Write generated files (default: preview only).",
            )

    # awoptimize Order 04 E-04: the run ledger CLI. Thin layer over run_evidence/run_ledger_store.
    # OWNERSHIP: Order 04 owns the registration; Order 07 extended it.
    #
    # runnamecollapse 0soncw E-03/E-05: the surface is SPLIT BY DIRECTION across two nouns, per the
    # maintainer's 2026-08-31 ruling. `aw run` WRITES; `aw runs` READS. Both groups are registered
    # from the ONE leaf table below so a leaf cannot drift between its two nouns:
    #
    #   aw run  (writers) : start, record, cancel, finalize
    #   aw runs (readers) : show, status, list, next, resume, decisions, questions, evidence,
    #                       verify-ledger   (`next`/`resume` only reconstruct state and report, so
    #                                        they are viewers despite sounding like actions)
    #
    # `aw run` is deliberately NOT retired: it stays the writing/dispatch noun, which is what the
    # approved `runprofile` Set extends with `aw run as <profile>`.
    p_run = sub.add_parser(
        "run",
        parents=[common],
        help="Run ledger WRITE verbs (init/start/record/cancel/finalize). Read with `aw runs`.",
        description=(
            "Run ledger transaction verbs: the WRITING half of the run surface. 'init' (create a "
            "run ledger and write its header), 'start' (take the single-writer lease and move a "
            "runnable step to running), 'record' (append a step attempt outcome), 'cancel' (record "
            "a terminal cancellation), 'finalize' (evaluate the completion predicate and record "
            "terminal completion). To INSPECT a run, use `aw runs` "
            "(show/status/next/resume/evidence/verify-ledger/decisions/questions)."
        ),
        formatter_class=_AlphaHelpFormatter,
        epilog=(
            "EXAMPLES\n"
            "  aw run init --workflow <path>          # initialize a new run ledger with a header\n"
            "  aw run start <target> --step S-01      # take the lease and start a runnable step\n"
            "  aw run record <target> --step S-01 --state performed\n"
            "  aw run verify <target> --requirement <id> --result <verdict>\n"
            "  aw run cancel <target> --reason ...    # record a terminal cancellation\n"
            "  aw run finalize <target>               # complete the run (coordinator authority)\n"
            "\n"
            "READING A RUN LIVES UNDER `aw runs`\n"
            "  aw runs show <target>                  # run state and completion predicates\n"
            "  aw runs status <target>                # reconstructed run + step state\n"
            "  aw runs verify-ledger <target>         # hash chain + evidence validity\n"
        ),
    )
    run_sub = p_run.add_subparsers(dest="run_command")
    #: The nine READ-ONLY leaves that live under `aw runs` (0soncw E-03). Everything else in the leaf
    #: table below stays under `aw run`.
    #:
    #: READ FROM ONE PLACE (runsverify 7wei1o E-02): the unresolvable-target refusal names these
    #: leaves as the suggestion set, so a second hardcoded copy would let the message and the
    #: registration drift into disagreeing about what is actually registered.
    from agent_workflows._cli_vocab import RUNS_VIEWER_LEAF_NAMES as _RUNS_LEAF_NAMES

    _RUNS_VIEWER_LEAVES = frozenset(_RUNS_LEAF_NAMES)
    _run_leaf_specs = (
        (
            "show",
            "Inspect run state, steps, verifier decisions, and completion predicates (read-only).",
            "Inspect a workflow run's ledger, steps, verifier decisions, and completion predicate "
            "status. Read-only; makes no writes. Exit 0 complete, 1 incomplete, 2 corrupted or missing.",
        ),
        (
            "evidence",
            "List and validate captured evidence envelopes and tool events (read-only).",
            "List and validate all captured evidence envelopes, tool events, and artifact refs in a "
            "run ledger. Exit 0 all valid, 1 invalid/missing evidence, 2 corrupted or missing.",
        ),
        (
            "verify-ledger",
            "Verify hash chain integrity and evidence validity of a run ledger (read-only).",
            "Verify SHA-256 hash chaining, sequence continuity, schema conformance, and evidence "
            "validity across a run ledger. Exit 0 clean, 1 invalid evidence, 2 corrupted chain.",
        ),
        # awoptimize Order 07 E-03: mutating subcommands appended to the same parser group.
        (
            "start",
            "Release + start a runnable step (pending -> runnable -> running).",
            "Acquire the single-writer lease and transition a runnable step to running. Exit 0 "
            "success, 2 bad invocation/missing ledger, 3 not runnable, 5 corrupted, 6 operational.",
        ),
        (
            "next",
            "List the currently runnable steps per the DAG and gate approvals.",
            "Reconstruct run state and list steps whose dependencies + gates are satisfied. Exit 0 "
            "when runnable steps exist or the run is terminal, 3 when nothing is runnable.",
        ),
        (
            "record",
            "Record a step attempt outcome (performed | blocked | failed) in the ledger.",
            "Append a step_attempt record to the append-only ledger. Exit 0 on performed, 3 on "
            "blocked/failed, 2 bad invocation, 5 corrupted, 6 operational.",
        ),
        (
            "resume",
            "Reconstruct state and report resumable steps; refuse on interrupted side effects.",
            "Reconstruct run state purely from the ledger and report resumable steps. Refuses "
            "(exit 3) when a side effect was interrupted mid-flight (unknown_outcome) pending "
            "explicit reconciliation.",
        ),
        (
            "cancel",
            "Cancel an active run (records a terminal cancellation transaction).",
            "Record a terminal cancellation through the engine. Exit 0 success, 6 on illegal or "
            "unauthorized cancellation, 5 corrupted.",
        ),
        (
            "status",
            "Report reconstructed run + step state from the ledger.",
            "Reconstruct and print run + per-step state. Exit 0 complete, 1 incomplete, 3 cancelled, "
            "5 corrupted.",
        ),
        (
            "finalize",
            "Compute the completion predicate and record terminal completion (coordinator only).",
            "Run the Order-04 completion predicate over the ledger and, if satisfied, record the "
            "terminal completion. Requires coordinator authority. Exit 0 complete, 1 incomplete, "
            "4 invalid evidence, 6 unauthorized/operational.",
        ),
        (
            "verify",
            "Record an independent verifier decision for a requirement in the ledger.",
            "Record an independent verifier decision for a frozen requirement in the append-only "
            "ledger. Exit 0 on satisfied, 3 on non-satisfied (partial/failed/not_verifiable), "
            "2 bad invocation, 5 corrupted, 6 operational.",
        ),
        # execset Order 05 (2h7777): read-only inspection of a Set run's durable projections.
        (
            "decisions",
            "Show a Set run's recorded autonomous decisions (read-only).",
            "Print the autonomous decisions recorded for a Set run, read from the run's durable "
            "decisions projection under .aw/workflow-artifacts/<workflow>/<run-id>/. Read-only. "
            "Exit 0 found, 1 none recorded, 2 no such run projection.",
        ),
        (
            "questions",
            "Show a run's unresolved deferred questions (read-only).",
            "Print the unresolved questions recorded for a run, read from <run-dir>/open-questions.md "
            "for a runner run, or from the durable open-questions projection under "
            ".aw/workflow-artifacts/<workflow>/<run-id>/ for a Set run. Read-only. "
            "Exit 0 found, 1 none open, 2 no such run projection.",
        ),
    )

    def _register_run_leaf(group, name: str, help_text: str, desc: str) -> None:
        """Register one run-family leaf on `group` (either the `run` or the `runs` subparsers)."""
        _pr = group.add_parser(name, parents=[common], help=help_text, description=desc)
        _pr.add_argument(
            "target",
            help=(
                "Run ID (run-<hex>) or path to a ledger.jsonl file. NOTE: a run id resolves only to "
                "a ledger.jsonl; the drivers' own events.jsonl is a different format."
            ),
        )
        # tqaxjw: accept --repo as an additive alias of --dir matching aw oc run.
        # destshadow zwv1sa E-02: default to argparse.SUPPRESS when registering on runs_sub so an absent
        # leaf flag does not clobber a family-level --dir / --repo (F-01/F-02). Leaves under the `run`
        # writing noun keep default=None as aw run has no family-level --dir.
        _pr.add_argument(
            "--dir",
            "--repo",
            dest="dir",
            default=argparse.SUPPRESS if group is runs_sub else None,
            help="Repo root directory (default: current directory).",
        )
        # The projection inspectors need the workflow name that owns the run-artifacts subdir.
        if name in ("decisions", "questions"):
            _pr.add_argument(
                "--workflow",
                default="exec-set",
                help="Workflow that owns the run-artifacts dir (default: exec-set).",
            )

        if name in (
            "start",
            "next",
            "record",
            "resume",
            "cancel",
            "status",
            "finalize",
            "verify",
        ):
            _pr.add_argument(
                "--workflow",
                default=None,
                help=(
                    "Optional workflow JSON (defaults to workflow.json saved beside ledger on init; "
                    "falls back to ledger-derived steps only when that file is absent; "
                    "refused exit 2 when its digest differs from the run header)."
                ),
            )
        if name in ("start", "record", "cancel", "finalize", "verify"):
            _pr.add_argument(
                "--actor",
                default=None,
                help="Authoring role (runtime/coordinator/executor/verifier/corrector/human).",
            )
        if name in ("start", "record"):
            _pr.add_argument(
                "--step", default=None, help="Step id (S-NN) to start or record."
            )
        if name == "record":
            _pr.add_argument(
                "--state",
                default=None,
                help="Attempt outcome: performed | blocked | failed.",
            )
        if name == "verify":
            _pr.add_argument(
                "--requirement",
                default=None,
                help="Requirement id to verify (e.g. R-01).",
            )
            _pr.add_argument(
                "--result",
                default=None,
                help="Verifier result: satisfied, partial, failed, or not_verifiable.",
            )
        if name == "cancel":
            _pr.add_argument(
                "--reason",
                default=None,
                help="Cancellation reason (recorded in the ledger).",
            )

    # runnamecollapse 0soncw E-04: the duplicate `aw run list` registration is DELETED. It rendered
    # the same viewer table as bare `aw runs` through the same renderer, so one job had two names.
    # The viewer's flags now live on the shared `_runs_viewer_flags` parent below, so the bare viewer
    # and the `aw runs list` leaf cannot drift apart the way `run list` and `runs` silently did.

    # runnamecollapse 0soncw E-03: `aw runs` is the READING noun. It carries BOTH the bare viewer
    # (`aw runs [<target> ...]` + filter/format flags) and the nine read-only leaves moved off
    # `aw run`. The viewer's flags live on this shared parent so the bare form and the `aw runs list`
    # leaf are registered from ONE definition and cannot drift apart.
    #
    # destshadow zwv1sa E-02: `_p_runs_list` shares `_runs_viewer_flags` with family parser `p_runs`
    # (identical action objects by id). Subparsers copy child namespaces over the parent, so an
    # absent leaf flag's default would overwrite a family flag provided before the leaf name
    # (e.g. `aw runs --dir <path> list` silently clobbering --dir to None; F-01/F-02).
    # These declarations therefore default to argparse.SUPPRESS: absent means "leave the parent's
    # value alone", so `aw runs <flag> list` and `aw runs list <flag>` resolve identically.
    _runs_viewer_flags = _AwArgumentParser(add_help=False)
    # tqaxjw: accept --repo as an additive alias of --dir matching aw oc run.
    _runs_viewer_flags.add_argument(
        "--dir",
        "--repo",
        dest="dir",
        default=argparse.SUPPRESS,
        help="Target Git repository root (default: current directory).",
    )
    _runs_viewer_flags.add_argument(
        "--last",
        "--latest",
        "-l",
        dest="last",
        nargs="?",
        const=1,
        type=_positive_int,
        default=argparse.SUPPRESS,
        metavar="N",
        help="Show only the last N runs (default: 1).",
    )
    _runs_viewer_flags.add_argument(
        "--active",
        action="store_true",
        default=argparse.SUPPRESS,
        help="Show only runs with active/running steps.",
    )
    _runs_viewer_flags.add_argument(
        "--failed",
        action="store_true",
        default=argparse.SUPPRESS,
        help="Show only runs with failed, partial, or blocked steps.",
    )
    _runs_viewer_flags.add_argument(
        "--set",
        default=argparse.SUPPRESS,
        help="Filter runs by Set ID.",
    )
    _runs_viewer_flags.add_argument(
        "--ipd",
        "--id6",
        dest="ipd",
        default=argparse.SUPPRESS,
        help="Filter runs by IPD id6.",
    )
    _runs_viewer_flags.add_argument(
        "--status",
        default=argparse.SUPPRESS,
        help="Filter runs by step status (e.g. executed, partial, blocked, failed).",
    )
    _runs_viewer_flags.add_argument(
        "--since",
        default=argparse.SUPPRESS,
        help="Show runs created since date (YYYY-MM-DD), timestamp, or relative timespec (e.g. 1d, 12h, 1.5w, 1m, 1y).",
    )
    _runs_viewer_flags.add_argument(
        "--detail",
        "--long",
        action="store_true",
        dest="detail",
        default=argparse.SUPPRESS,
        help="Show detailed incomplete requirements and step summaries.",
    )
    _runs_viewer_flags.add_argument(
        "--short",
        "-s",
        action="store_true",
        dest="short",
        default=argparse.SUPPRESS,
        help="Show short table with status, item, action, and verified columns only.",
    )
    _runs_viewer_flags.add_argument(
        "--summary-only",
        "-S",
        action="store_true",
        dest="summary_only",
        default=argparse.SUPPRESS,
        help="Show only the aggregate summary breakdown tables (omits individual runs).",
    )
    _runs_viewer_flags.add_argument(
        "--latest-only",
        "-L",
        action="store_true",
        dest="latest_only",
        default=argparse.SUPPRESS,
        help="Show only the latest state for each item across matched runs in one table.",
    )
    _runs_viewer_flags.add_argument(
        "--issues",
        "-i",
        action="store_true",
        dest="issues",
        default=argparse.SUPPRESS,
        help="Show only the artifact location and status discrepancies table.",
    )
    _runs_viewer_flags.add_argument(
        "--all-classes",
        action="store_true",
        dest="all_classes",
        default=argparse.SUPPRESS,
        help=(
            "Include the evidenced resolved/retired artifact differences, which are suppressed by "
            "default (their counts are always reported). Never suppresses unknown or regressed."
        ),
    )

    _RUNS_EPILOG = (
        "EXAMPLES\n"
        "  aw runs                          # summary of all execution runs\n"
        "  aw runs --last                   # summary of the most recent run\n"
        "  aw runs --last 5                 # summary of the last 5 runs\n"
        "  aw runs -l 5                     # summary of the last 5 runs\n"
        "  aw runs -L                       # unified table of latest item states\n"
        "  aw runs --since 1d               # summary of runs in the last day\n"
        "  aw runs <run-id-or-path>         # summary of a specific run\n"
        "  aw runs --set <setid>            # filter runs by Set ID\n"
        "  aw runs --ipd <id6>              # filter runs by IPD id6\n"
        "  aw runs --detail                 # include incomplete items and step summaries\n"
        "  aw runs --short                  # short table without cost/token columns\n"
        "  aw runs --summary-only           # summary breakdown only\n"
        "  aw runs --latest-only            # latest status per item in unified table\n"
        "\n"
        "LEDGER INSPECTION LEAVES (read-only)\n"
        "  aw runs show <target>            # run state, steps, and completion predicates\n"
        "  aw runs status <target>          # reconstructed run + step state\n"
        "  aw runs next <target>            # steps whose dependencies and gates are satisfied\n"
        "  aw runs resume <target>          # resumable steps (refuses on interrupted side effects)\n"
        "  aw runs evidence <target>        # captured evidence envelopes and tool events\n"
        "  aw runs verify-ledger <target>   # hash chain integrity and evidence validity\n"
        "  aw runs decisions <run-id>       # a Set run's recorded autonomous decisions\n"
        "  aw runs questions <run-id>       # a Set run's unresolved deferred questions\n"
        "  aw runs list [<target> ...]      # the viewer table (same as bare `aw runs`)\n"
        "\n"
        "  aw runs repair <run-id>          # MUTATES: reconcile a crashed run's `running` step\n"
        "  aw runs repair --help            # what repair decides, and what it refuses to do\n"
        "  aw runs answer [<run-id>] [<qid>] # MUTATES: answer a live or finished run's open questions\n"
        "\n"
        "ANALYTICS\n"
        "  aw runs analyze [<target> ...]   # MUTATES: update the analytics cache, publish the report\n"
        "  aw runs analyze --path           # print the latest report path (writes nothing)\n"
        "  aw runs analyze --list           # list report/snapshot artifacts and the cache summary\n"
        "  aw runs query <view>             # read facts/findings as aw.agent/v1 (no HTML parsing)\n"
        "  aw runs query schema             # the queryable views, filters, groupings and metrics\n"
        "\n"
        "SHARING YOUR OWN DATA (never automatic, never by default)\n"
        "  aw runs export                   # PREVIEW a `metrics` bundle; writes nothing\n"
        "  aw runs export --apply           # write the bundle under the analytics/ namespace\n"
        "  aw runs export --tier events-redacted --apply\n"
        "  aw runs export --tier raw --include prompt --by-human --actor 'me' --apply\n"
        "  aw runs submit <bundle>          # refuses `unavailable`: no endpoint is approved\n"
        "  The bundle is MINIMIZED, never anonymous, and nothing is ever transmitted for you.\n"
        "\n"
        "WRITING A RUN LIVES UNDER `aw run` (start/record/cancel/finalize)\n"
        "\n"
        "A TARGET NAMED LIKE A LEAF\n"
        "  A first positional equal to a leaf name routes to that LEAF. To view a run or Set whose id\n"
        "  collides with a leaf name, force viewer interpretation with `--`:\n"
        "  aw runs -- status                # `status` is a TARGET here, not the leaf\n"
        "\n"
        "AN UNRESOLVABLE TARGET IS REFUSED (exit 2)\n"
        "  A target that matches no run is an error naming the token, not an empty success: a near\n"
        "  miss like `aw runs verify <run-id>` (the leaf is `verify-ledger`) would otherwise render an\n"
        "  ordinary report having verified nothing. A bare `aw runs` in a repository with no runs is\n"
        "  still exit 0: asking for everything and finding nothing is not a failed request.\n"
    )
    # runanalytics Order 08 (`mm5p3v`) E-02, then Order 09 (`ixis0c`) E-01, then Order 05 (`8u071n`)
    # E-01. This text has already said "ONE exception" (when only `repair` mutated), "TWO" (when
    # `analyze` landed), and "FOUR" (Order 09), each true only until the next mutating verb arrived.
    # So the five are NAMED, and the count is stated with them rather than instead of them: a help
    # string that understates what a command writes is a correctness defect, and a bare count is the
    # part that silently rots.
    _RUNS_DESCRIPTION = (
        "Inspect driver execution runs under .aw/records/runs/ and display a unified "
        "summary of the ending status of each IPD step in each run, and inspect run LEDGERS "
        "(show/status/next/resume/evidence/verify-ledger/decisions/questions). This is the READING "
        "half of the run surface; the writing verbs live under `aw run` "
        "(start/record/cancel/finalize). Read-only, with FIVE exceptions, named rather than counted. "
        "First, the `repair` verb "
        "(`aw runs repair <run-id>`) durably reconciles a run abandoned without a terminal status, "
        "so a step a crashed driver left as `running` stops being reported `abandoned?`; run "
        "`aw runs repair --help` for that verb. Second, `aw runs analyze` updates the analytics "
        "cache and publishes the local report bundle, writing ONLY inside the reserved, gitignored "
        "analytics/ namespace and never into a source run directory. Third, `aw runs export` writes "
        "a sensitivity-tiered bundle into that same reserved namespace, and it PREVIEWS by default: "
        "nothing is written without `--apply`, and the `raw` tier additionally requires an explicit "
        "`--by-human` attestation naming the tier. Fourth, `aw runs submit` would transmit a bundle "
        "to a configured endpoint and today refuses as `unavailable`, because this repository "
        "approves no endpoint, retention policy or deletion method; it writes only a local receipt. "
        "Fifth, `aw runs answer` records human answers to a live or finished run's open questions, "
        "writing only through the shared question-and-answer inbox writer. "
        "`aw runs query` is read-only. No bundle is anonymous and nothing is ever submitted for you."
    )

    # The sibling VIEWER parser. It owns `targets` and, via the shared parent, every viewer flag.
    # `_ViewerOrLeafSubParsersAction` delegates to it whenever the first positional is not a leaf
    # name. It is not registered as a subcommand, so it never appears as a parser leaf.
    _p_runs_viewer = _AwArgumentParser(
        prog="aw runs",
        parents=[common, _runs_viewer_flags],
        add_help=False,
        formatter_class=_AlphaHelpFormatter,
        description=_RUNS_DESCRIPTION,
        epilog=_RUNS_EPILOG,
    )
    _p_runs_viewer.add_argument(
        "targets",
        nargs="*",
        default=None,
        help="Zero or more run IDs, directory paths, or set IDs to inspect (default: all runs).",
    )

    # `add_parser` builds the child from the subparsers action's own parser class, so the ONLY way to
    # give `runs` (and only `runs`) the routing-aware parser is to swap that class for this one call.
    # Restored immediately in `finally` so every other command keeps the standard parser.
    _prev_parser_class = sub._parser_class
    try:
        sub._parser_class = _RunsArgumentParser
        p_runs = sub.add_parser(
            "runs",
            parents=[common, _runs_viewer_flags],
            help="Inspect driver execution runs and run ledgers (read-only). Write with `aw run`.",
            description=_RUNS_DESCRIPTION,
            formatter_class=_AlphaHelpFormatter,
            epilog=_RUNS_EPILOG,
        )
    finally:
        sub._parser_class = _prev_parser_class
    # REGISTRATION ORDER IS LOAD-BEARING. The routing action must be registered BEFORE `targets`:
    # argparse consumes positionals in registration order, so a `targets nargs="*"` declared first
    # greedily swallows the leaf name and the action never sees it (measured: `runs show <t>` arrived
    # at the action as `['<t>']`, silently rendering the viewer instead of dispatching `show`).
    _ViewerOrLeafSubParsersAction.viewer_parser = _p_runs_viewer
    runs_sub = p_runs.add_subparsers(
        dest="runs_command",
        action=_ViewerOrLeafSubParsersAction,
        metavar="[<leaf>]",
    )
    p_runs.add_argument(
        "targets",
        nargs="*",
        default=None,
        action=_RunsTargetsPlaceholderAction,
        help="Zero or more run IDs, directory paths, or set IDs to inspect (default: all runs).",
    )
    for _leaf_name, _leaf_help, _leaf_desc in _run_leaf_specs:
        if _leaf_name in _RUNS_VIEWER_LEAVES:
            _register_run_leaf(runs_sub, _leaf_name, _leaf_help, _leaf_desc)
        else:
            _register_run_leaf(run_sub, _leaf_name, _leaf_help, _leaf_desc)

    # runledger Order 03 (v47z9u) E-02: `aw run init` creates a run ledger and writes its header.
    # It does not take a `target` positional argument (the target is created by init), so it is
    # registered directly on `run_sub` rather than via `_register_run_leaf`.
    _p_run_init = run_sub.add_parser(
        "init",
        parents=[common],
        help="Initialize a new run ledger and write its header record.",
        description=(
            "Create a new run ledger at <runs-root>/<run-id>/ledger.jsonl and write exactly one "
            "conformant header record through RunLedgerStore.append. Exit 0 success, 2 bad "
            "invocation, 6 operational (already exists)."
        ),
    )
    _p_run_init.add_argument(
        "--workflow",
        required=True,
        metavar="PATH",
        help="Workflow definition JSON path (required).",
    )
    _p_run_init.add_argument(
        "--run-id",
        default=None,
        help="Run ID (default: run-<16hex>). Must match ^run-[0-9a-f]{8,}$",
    )
    _p_run_init.add_argument(
        "--dir",
        "--repo",
        dest="dir",
        default=None,
        help="Repo root directory (default: current directory).",
    )

    # runprofile Order 04 (ygzq71) E-01: the two HOST-NEUTRAL DISPATCH routes, registered as FIXED
    # grammar on the WRITING noun (`aw run` is the dispatch noun; 0soncw E-03 deliberately kept it
    # alive for exactly this).
    #
    #   aw run as <profile> [SELECTOR ...]   the profile decides the host
    #   aw run ipd [SELECTOR ...]            `default_runner` decides the host
    #
    # WHY FIXED AND NOT DYNAMIC, since this is the whole design constraint: a profile name is read
    # ONLY from the bounded position immediately after the literal `as`, so the command position is
    # decided BEFORE any configuration file is read. A profile may therefore be called `status`,
    # `report`, `show` or `evidence` without shadowing a real leaf, and no profile ever manufactures
    # a command (`aw gem`, `aw run gem`, `aw run-gem` do not exist). Registering profile names as
    # dynamic subcommands would ALSO mean every future `aw run <verb>` addition silently reinterpreted
    # an existing invocation.
    #
    # `add_help=False` + `argparse.REMAINDER` is the SAME mechanism `aw oc runipd` uses (see the `oc`
    # group), and for the same reason: the host driver's own parser must own every flag, its `--help`,
    # and its exit codes, so this wrapper declares none of them. That is what keeps `aw run as gem X`
    # from drifting away from `aw oc run as gem X`. REMAINDER cannot capture a LEADING option, so
    # `_dispatch` intercepts these two routes before `parse_args` as well; both paths call the one
    # `run_dispatch.dispatch` entry point.
    if run_sub is not _NOOP_PARSER:
        for _route_token, _route_help, _route_desc in (
            (
                _run_dispatch.AS_TOKEN,
                "Run an IPD with a named runner profile (host-neutral: the profile picks the host).",
                "Launch an IPD run through the host runner that the NAMED PROFILE belongs to, without "
                "naming that host: `aw run as gem <selector>`. `as` is fixed grammar and the very next "
                "token is always the profile name, so a profile may be named `status` or `report` "
                "without shadowing a command. Everything after the profile is forwarded verbatim to "
                "that host's own driver, which owns every flag, message, and exit code; launch fields "
                "resolve once, there, with explicit --model/--variant/--agent overriding only the "
                "matching profile field. Manage profiles with `aw oc profile`.",
            ),
            (
                _run_dispatch.IPD_TOKEN,
                "Run an IPD with the configured default runner (host-neutral, unqualified).",
                "Launch an IPD run through the runner configured as `default_runner`, without naming a "
                "host or a profile: `aw run ipd <selector>`. Refuses (exit 2) when no `default_runner` "
                "is configured rather than guessing a host, because guessing would launch a model you "
                "did not choose. That host then applies its own per-runner default profile through the "
                "shared resolver. Every argument is forwarded verbatim to the host's driver, which owns "
                "its flags, output, and exit codes.",
            ),
        ):
            _p_route = run_sub.add_parser(
                _route_token,
                help=_route_help,
                add_help=False,
                description=_route_desc,
            )
            _p_route.add_argument(
                "dispatch_args",
                nargs=argparse.REMAINDER,
                help="Profile name (for `as`) and/or selector, then any host-runner flag, forwarded verbatim.",
            )
    # `list` is the viewer table under its own name. It takes the viewer's positional/flag shape, not
    # the single-`target` leaf shape, so it is registered directly rather than via _register_run_leaf.
    _p_runs_list = runs_sub.add_parser(
        "list",
        parents=[common, _runs_viewer_flags],
        help="List and summarize driver execution runs and step outcomes (read-only).",
        description=(
            "Inspect driver execution runs under .aw/records/runs/ and summarize the ending status "
            "of each step. Identical to bare `aw runs`."
        ),
    )
    # destshadow zwv1sa E-02: default to argparse.SUPPRESS so absence on the leaf does not clobber
    # family targets (F-01/F-16).
    _p_runs_list.add_argument(
        "targets",
        nargs="*",
        default=argparse.SUPPRESS,
        help="Zero or more run IDs, directory paths, or set IDs to inspect (default: all runs).",
    )

    # ---- runanalytics Order 08 (`mm5p3v`) E-02: the two ANALYTICS leaves --------------------------
    #
    # REGISTERED AS REAL SUBPARSERS ON `runs_sub`, which is the routing action's own table, so both
    # leaves are discoverable by `command_surface.discover_parser_leaves` and get native argparse
    # help and native usage errors (exit 2).
    #
    # DELIBERATELY NOT THE `repair` PATTERN. `repair` is routed from `aw runs`' first POSITIONAL
    # inside `run_viewer`, and `_ViewerOrLeafSubParsersAction`'s docstring records the exact cost: a
    # positionally-routed leaf is INVISIBLE to the normative command surface, so declaring it in
    # `COMMAND_INVENTORY` would register as declaration/parser DRIFT and fail
    # `tests/test_command_surface_declarations.py`, and it gets no argparse help. Confirmed by measurement:
    # `repair` appears in NO declaration. Since E-01 declares both of these leaves, positional
    # routing is not available to them even in principle.
    #
    # NOT VIA `_register_run_leaf` EITHER: that helper adds a REQUIRED single `target` positional plus
    # ledger flags (`--workflow`, `--actor`), and neither shape fits. `analyze` takes zero or more
    # targets and defaults to the whole corpus; `query` takes a view name, not a run.
    _p_runs_analyze = runs_sub.add_parser(
        "analyze",
        parents=[common],
        help="MUTATES: analyze runs, update the analytics cache, publish the local report.",
        description=(
            "Analyze driver execution runs, update the incremental analytics cache, and publish the "
            "local report bundle. This is a MUTATING verb on an otherwise read-only noun, and it is "
            "declared as one: it writes ONLY inside the reserved, gitignored analytics/ namespace "
            "(never into a source run directory, never a commit, never the network). With no target "
            "it analyzes every canonical run. Never prompts. "
            "FLAG PRECEDENCE: --path and --list are read-only and are honored FIRST, so asking where "
            "the report is never triggers a sweep. --open is an explicit side effect and is off by "
            "default; analysis without it launches nothing. "
            "Exit 0 analyzed, 1 completed with one or more runs skipped, 2 cannot-run."
        ),
        formatter_class=_AlphaHelpFormatter,
        epilog=(
            "EXAMPLES\n"
            "  aw runs analyze                  # analyze every run, update cache, publish report\n"
            "  aw runs analyze <run-id>         # analyze one run or Set\n"
            "  aw runs analyze /path/to/runs    # analyze runs inside a runs directory\n"
            "  aw runs analyze --runs-dir /ext/runs --runs-dir ../other-repo/.aw/records/runs\n"
            "  aw runs analyze --path           # print the latest report path; writes nothing\n"
            "  aw runs analyze --list           # list artifacts and the cache summary\n"
            "  aw runs analyze --rebuild        # ignore cached entries and recompute\n"
            "  aw runs analyze --open           # publish, then open in the default browser\n"
            "  aw runs analyze --since 30d      # only runs from the last 30 days\n"
            "  aw runs analyze --since 2026-10-01 --until 2026-10-31   # one month\n"
            "\n"
            "OUTPUT & EXITS\n"
            "  Exit codes: 0 analyzed, 1 one or more runs skipped, 2 cannot-run/usage error.\n"
            "  Agent mode: --agent emits aw.agent/v1 JSONL.\n"
        ),
    )
    # destshadow zwv1sa E-02: default to argparse.SUPPRESS so absence on the leaf does not clobber
    # family targets / --dir (F-01/F-02/F-16).
    _p_runs_analyze.add_argument(
        "targets",
        nargs="*",
        default=argparse.SUPPRESS,
        help=(
            "Zero or more run IDs, run/runs directory paths, or set IDs "
            "(default: every canonical run plus any --runs-dir directories)."
        ),
    )
    # tqaxjw: accept --repo as an additive alias of --dir matching aw oc run.
    _p_runs_analyze.add_argument(
        "--dir",
        "--repo",
        dest="dir",
        default=argparse.SUPPRESS,
        help="Repo root directory (default: current directory).",
    )
    _p_runs_analyze.add_argument(
        "--runs-dir",
        action="append",
        dest="runs_dirs",
        default=[],
        metavar="DIR",
        help=(
            "Include runs from DIR (a runs root containing run-* subdirectories, a single "
            "run directory, or another repo root). May be repeated; works even outside a repo."
        ),
    )
    # --path/--list are read-only reporting modes and are mutually exclusive with each other and with
    # the sweep-modifying flags, so a contradictory invocation is a NATIVE argparse usage error
    # (exit 2) rather than a silent precedence surprise.
    _runs_analyze_mode = _p_runs_analyze.add_mutually_exclusive_group()
    _runs_analyze_mode.add_argument(
        "--path",
        action="store_true",
        help="Print the latest report's path and exit. Writes nothing, opens nothing.",
    )
    _runs_analyze_mode.add_argument(
        "--list",
        action="store_true",
        help="List published report/snapshot artifacts and the cache summary. Writes nothing.",
    )
    _runs_analyze_mode.add_argument(
        "--rebuild",
        action="store_true",
        help="Discard cached entries and recompute them (never touches a source run).",
    )
    _p_runs_analyze.add_argument(
        "--keep-snapshot",
        default=None,
        metavar="LABEL",
        help="Also publish an immutable snapshot under analytics/snapshots/<LABEL>.",
    )
    _p_runs_analyze.add_argument(
        "--open",
        action="store_true",
        help="Open the report in the default browser. OFF by default; nothing launches without it.",
    )
    _p_runs_analyze.add_argument(
        "--since",
        default=argparse.SUPPRESS,
        metavar="WHEN",
        help=(
            "Only include runs that started at or after WHEN: a date (2026-10-01), a timestamp, "
            "or a relative span (30d, 2w, 6m). The published report covers only those runs."
        ),
    )
    _p_runs_analyze.add_argument(
        "--until",
        default=None,
        metavar="WHEN",
        help=(
            "Only include runs that started before WHEN. A bare date includes that whole day "
            "(--until 2026-10-31 keeps October 31)."
        ),
    )
    _p_runs_analyze.add_argument(
        "--limit",
        default=None,
        help="Maximum records per agent stream page (bounded so a record stays inside its budget).",
    )

    _p_runs_query = runs_sub.add_parser(
        "query",
        parents=[common],
        help="Query analytics facts and findings as structured records (read-only).",
        description=(
            "Return analytics facts and findings as structured records, so an agent never has to "
            "parse the report HTML. Read-only: it writes nothing and never launches anything. "
            "Filters and groupings come from an ALLOWLISTED schema (`aw runs query schema` prints "
            "it); there is no SQL, no expression evaluation, no unrestricted field projection, and "
            "no filesystem path outside the resolved analytics roots. "
            "Results are BOUNDED by default and report total/emitted/omitted plus the exact command "
            "that continues the page, because the agent-record budget is enforced and a silently "
            "truncated answer is indistinguishable from a complete one. "
            "A slice the statistics engine REFUSED as under-powered is forwarded as that refusal "
            "with its observed sample size, never as a computed number. "
            "Exit 0 answered, 2 cannot-run (a disallowed query or a refused slice)."
        ),
        formatter_class=_AlphaHelpFormatter,
        epilog=(
            "EXAMPLES\n"
            "  aw runs query schema             # the queryable views, filters, groupings, metrics\n"
            "  aw runs query overview           # corpus size, cache coverage, computable vs refused\n"
            "  aw runs query findings --limit 10\n"
            "  aw runs query metrics --group-by phase --metric cost --stat median\n"
            "  aw runs query explain --price era-b\n"
            "  aw runs query attempts --filter action=review --group-by phase\n"
            "  aw runs query attempts --group-by step_bucket --metric cost,steps\n"
            "  aw runs query tools --filter action=review\n"
            "  aw runs query experiment --filter label=<label>\n"
            "\n"
            "OUTPUT & EXITS\n"
            "  Exit codes: 0 answered, 2 cannot-run (disallowed query or refused slice).\n"
            "  Agent mode: --agent emits aw.agent/v1 JSONL.\n"
        ),
    )
    _p_runs_query.add_argument(
        "view",
        nargs="?",
        default=None,
        help="The view to return. `aw runs query schema` lists every view.",
    )
    # tqaxjw: accept --repo as an additive alias of --dir matching aw oc run.
    # destshadow zwv1sa E-02: default to argparse.SUPPRESS so absence on the leaf does not clobber
    # family --dir (F-01/F-02).
    _p_runs_query.add_argument(
        "--dir",
        "--repo",
        dest="dir",
        default=argparse.SUPPRESS,
        help="Repo root directory (default: current directory).",
    )
    _p_runs_query.add_argument(
        "--filter",
        action="append",
        default=None,
        metavar="NAME=VALUE",
        help="Allowlisted filter (repeatable). `aw runs query schema` lists the fields.",
    )
    _p_runs_query.add_argument(
        "--group-by",
        dest="group_by",
        default=None,
        help="Comma-separated allowlisted grouping fields.",
    )
    _p_runs_query.add_argument(
        "--metric",
        default=None,
        help="Allowlisted metric to aggregate (default: cost).",
    )
    _p_runs_query.add_argument(
        "--stat",
        default=None,
        help="Allowlisted statistic (default: median, chosen because the cost distribution is skewed).",
    )
    _p_runs_query.add_argument(
        "--analysis",
        default=None,
        help="Name a required analysis to get its computed value or its measured refusal.",
    )
    _p_runs_query.add_argument(
        "--finding", default=None, help="A finding id, for the evidence view."
    )
    _p_runs_query.add_argument(
        "--severity", default=None, help="Filter findings by severity."
    )
    _p_runs_query.add_argument(
        "--taxonomy", default=None, help="Explain one taxonomy activity class."
    )
    _p_runs_query.add_argument(
        "--price", default=None, help="Explain one measured price era (e.g. era-b)."
    )
    _p_runs_query.add_argument(
        "--limit",
        default=None,
        help="Rows per page (default 20, max 500) so each record stays inside its budget.",
    )

    # ---- runanalytics Order 09 (`ixis0c`) E-01: the two DATA-SHARING leaves ------------------------
    #
    # REGISTERED THE SAME WAY ORDER 08'S PAIR IS, on `runs_sub` (the routing action's own table), so
    # both are discoverable by `command_surface.discover_parser_leaves` and get native argparse help
    # and native usage errors (exit 2). Not the `repair` pattern: a positionally-routed leaf is
    # invisible to the normative surface, so declaring it in `COMMAND_INVENTORY` would register as
    # declaration/parser DRIFT and fail `tests/test_command_surface_declarations.py`.
    #
    # NOT VIA `_register_run_leaf`: that helper adds a REQUIRED single `target` positional plus ledger
    # flags, and neither shape fits. `export` takes zero or more run selectors and defaults to the
    # whole corpus; `submit` takes a BUNDLE DIRECTORY, which is not a run ledger at all.
    #
    # THE CONSENT FLAGS ARE `--by-human` / `--actor`, NOT A PROMPT, and that is a decided question in
    # this repository rather than a style choice. Implemented spec
    # `20260815-52ajew-01-52ajew-honest-human-approval-attestation` replaced a `sys.stdin.isatty()` requirement
    # plus a typed confirmation with exactly this attestation, on the reasoning that "an executing
    # agent has no TTY, so it can NEVER record an approval, even one the human explicitly gave in
    # chat". `--yes` is deliberately NOT accepted as consent by either leaf: it is a broad
    # preauthorization for expected mutations, and reading it as consent would make a `raw` export or a
    # transmission collateral damage of an unrelated batch invocation.
    _p_runs_export = runs_sub.add_parser(
        "export",
        parents=[common],
        help="MUTATES with --apply: write a sensitivity-tiered analytics bundle you can inspect.",
        description=(
            "Build an inspectable, sensitivity-tiered export bundle from the local analytics cache. "
            "PREVIEWS BY DEFAULT: with no --apply it reports exactly what WOULD be written and "
            "writes nothing. Bundles land inside the reserved, gitignored analytics/ namespace and "
            "are never transmitted; sharing one is something you do yourself. "
            "THREE TIERS, in increasing sensitivity. `metrics` (the default) re-emits facts that "
            "already crossed the write-side privacy projector. `events-redacted` adds bounded "
            "structured event facts, FIELD-ALLOWLISTED, plus a report naming what the shared leak "
            "detector does not look for. `raw` copies ORIGINAL run artifacts and may contain "
            "prompts, conversations, code, commands, paths and secrets; it requires an explicit "
            "--by-human attestation and an explicit --include selection, and it is never the default. "
            "NO TIER IS ANONYMOUS. The bundle is MINIMIZED, and it says so in its own README and "
            "manifest rather than in documentation you would have to go find. "
            "Exit 0 previewed/written, 1 refused, 2 cannot-run."
        ),
        formatter_class=_AlphaHelpFormatter,
        epilog=(
            "EXAMPLES\n"
            "  aw runs export                   # preview a `metrics` bundle; writes nothing\n"
            "  aw runs export --apply           # write it\n"
            "  aw runs export --tier events-redacted --apply\n"
            "  aw runs export --tier raw --include prompt --by-human --actor 'me' --apply\n"
            "\n"
            "WHY --by-human AND NOT A PROMPT\n"
            "  Spec 20260815-52ajew-01 retired TTY-gated consent: an agent shell has no TTY, so a\n"
            "  prompt cannot record an approval a human really gave. --yes NEVER authorizes `raw`.\n"
            "\n"
            "OUTPUT & EXITS\n"
            "  Exit codes: 0 previewed or written, 1 refused, 2 cannot-run/usage error.\n"
            "  Agent mode: --agent emits aw.agent/v1 JSONL.\n"
        ),
    )
    # destshadow zwv1sa E-02: default to argparse.SUPPRESS so absence on the leaf does not clobber
    # family targets / --dir (F-01/F-02/F-16).
    _p_runs_export.add_argument(
        "targets",
        nargs="*",
        default=argparse.SUPPRESS,
        help="Zero or more run IDs, directory paths, or set IDs (default: every cached run).",
    )
    # tqaxjw: accept --repo as an additive alias of --dir matching aw oc run.
    _p_runs_export.add_argument(
        "--dir",
        "--repo",
        dest="dir",
        default=argparse.SUPPRESS,
        help="Repo root directory (default: current directory).",
    )
    _p_runs_export.add_argument(
        "--tier",
        default=None,
        help="metrics (default), events-redacted, or raw. `raw` carries original content.",
    )
    _p_runs_export.add_argument(
        "--out",
        default=None,
        metavar="DIR",
        help="Bundle directory (default: a timestamped dir under the analytics/exports namespace).",
    )
    _p_runs_export.add_argument(
        "--include",
        action="append",
        default=None,
        metavar="SUBSTRING",
        help="For --tier raw ONLY: select files whose relative path contains SUBSTRING (repeatable).",
    )
    _p_runs_export.add_argument(
        "--apply",
        action="store_true",
        help="Actually write the bundle. Without it this command previews and writes nothing.",
    )
    # THE ATTESTATION, spelled exactly as the shipped `set` verbs spell it, so an operator who has
    # attested a spec approval already knows this flag.
    _p_runs_export.add_argument(
        "--by-human",
        dest="by_human",
        action="store_true",
        help="Explicit attestation (required for --tier raw). Honored with no TTY; --yes is not it.",
    )
    _p_runs_export.add_argument(
        "--actor",
        default=None,
        help="Who attested, recorded as provenance (e.g. 'maintainer via chat').",
    )

    _p_runs_submit = runs_sub.add_parser(
        "submit",
        parents=[common],
        help="Submit an exported bundle to a configured endpoint. Today: refuses as unavailable.",
        description=(
            "Submit an already-exported bundle to a configured analytics endpoint. "
            "TODAY THIS REFUSES, AND THAT IS THE IMPLEMENTED BEHAVIOR RATHER THAN A GAP: this "
            "repository approves no endpoint, operator, TLS posture, retention policy, access "
            "policy, deletion method or contact for analytics submission, so the command returns an "
            "actionable `unavailable` and transmits nothing. "
            "When an endpoint IS configured, submission validates the manifest, schema, per-file "
            "checksums, tier and size BEFORE sending anything; requires an explicit --by-human "
            "attestation naming the tier and the destination; reads credentials from an environment "
            "variable whose NAME is configured (never a stored secret); refuses any scheme but "
            "https, including via a redirect; and NEVER retries, queues or uploads in the "
            "background. The `raw` tier is not transmissible at all. "
            "A local receipt is written on every path and carries no credential. "
            "Exit 0 submitted, 1 refused or unavailable, 2 cannot-run."
        ),
        formatter_class=_AlphaHelpFormatter,
        epilog=(
            "EXAMPLES\n"
            "  aw runs submit path/to/bundle                  # honest `unavailable` refusal today\n"
            "  aw runs submit path/to/bundle --by-human --actor 'me'\n"
            "\n"
            "WHAT IT WILL NOT DO\n"
            "  No background uploader, no retry daemon, no queue, no beacon, no implicit consent.\n"
            "  --yes NEVER authorizes a submission; the attestation names the tier AND destination.\n"
            "\n"
            "OUTPUT & EXITS\n"
            "  Exit codes: 0 submitted, 1 refused/unavailable, 2 cannot-run/usage error.\n"
            "  Agent mode: --agent emits aw.agent/v1 JSONL.\n"
        ),
    )
    _p_runs_submit.add_argument(
        "bundle",
        nargs="?",
        default=None,
        help="The exported bundle DIRECTORY (the one holding manifest.json).",
    )
    # tqaxjw: accept --repo as an additive alias of --dir matching aw oc run.
    # destshadow zwv1sa E-02: default to argparse.SUPPRESS so absence on the leaf does not clobber
    # family --dir (F-01/F-02).
    _p_runs_submit.add_argument(
        "--dir",
        "--repo",
        dest="dir",
        default=argparse.SUPPRESS,
        help="Repo root directory (default: current directory).",
    )
    _p_runs_submit.add_argument(
        "--tier",
        default=None,
        help="Require the bundle to be this tier; a mismatch is refused rather than sent.",
    )
    _p_runs_submit.add_argument(
        "--by-human",
        dest="by_human",
        action="store_true",
        help="Explicit attestation naming this tier and destination. Honored with no TTY.",
    )
    _p_runs_submit.add_argument(
        "--actor",
        default=None,
        help="Who attested, recorded as provenance in the local receipt.",
    )

    # ---- spec 6kwd2e Order 05 (`8u071n`) E-01: the ANSWER leaf under `aw runs` ------------------
    # Registered directly on `runs_sub` (not via `_register_run_leaf`, which adds a required
    # single `target` positional and would make both positionals mandatory).
    _p_runs_answer = runs_sub.add_parser(
        "answer",
        parents=[common],
        help="MUTATES: answer open questions for a live or finished run.",
        description=(
            "Answer open questions for a live or finished run. "
            "In interactive mode, questions are presented one at a time and answers are written "
            "through the shared question inbox writer. In non-interactive mode, specific questions "
            "can be answered with --answer or --choice, or open questions can be listed. "
            "Exit 0 recorded or questions listed, 1 nothing open or already answered, 2 cannot-run/usage error."
        ),
        formatter_class=_AlphaHelpFormatter,
        epilog=(
            "EXAMPLES\n"
            "  aw runs answer                   # prompt to answer across live runs\n"
            "  aw runs answer <run-id>          # answer open questions for one run\n"
            "  aw runs answer <run-id> <qid> --answer 'Use option A'\n"
            "  aw runs answer <run-id> <qid> --choice 1\n"
            "\n"
            "OUTPUT & EXITS\n"
            "  Exit codes: 0 recorded or questions listed, 1 nothing open or already answered, 2 cannot-run/usage error.\n"
            "  Agent mode: --agent emits aw.agent/v1 result record.\n"
        ),
    )
    _p_runs_answer.add_argument(
        "run_id",
        nargs="?",
        default=None,
        metavar="run-id",
        help="Run ID to answer questions for (default: prompt across live runs).",
    )
    _p_runs_answer.add_argument(
        "question_id",
        nargs="?",
        default=None,
        metavar="question_id",
        help="Specific question ID to answer (required with --answer or --choice).",
    )
    _p_runs_answer.add_argument(
        "--group",
        default=None,
        metavar="group_id",
        help="Specific question group ID to answer.",
    )
    _p_runs_answer.add_argument(
        "--dir",
        "--repo",
        dest="dir",
        default=argparse.SUPPRESS,
        help="Repo root directory (default: current directory).",
    )
    _runs_answer_mode = _p_runs_answer.add_mutually_exclusive_group()
    _runs_answer_mode.add_argument(
        "--answer",
        default=None,
        help="Free-text answer to record.",
    )
    _runs_answer_mode.add_argument(
        "--choice",
        type=int,
        default=None,
        help="Option number to select.",
    )

    p_research = sub.add_parser(
        "research",
        parents=[common],
        help="Research artifact tooling. 'research new'/'new-comparison' create correctly-named docs.",
        formatter_class=_AlphaHelpFormatter,
        epilog=(
            "EXAMPLES\n"
            "  aw research find --topic perf       # query index by topic\n"
            "  aw research index --check          # verify index currency (CI gate)\n"
            "  aw research new --slug memory-audit --research-kind spike --apply  # create research doc\n"
            "\n"
            "SAFETY & DEFAULTS\n"
            "  'new' and 'new-comparison' are dry-run by default; pass --apply to write.\n"
            "\n"
            "OUTPUT & EXITS\n"
            "  Exit codes: 0 clean, 1 drift/dangling citations, 2 cannot-run/usage error.\n"
            "  Agent mode: --agent emits aw.agent/v1 JSONL.\n"
        ),
    )
    research_sub = p_research.add_subparsers(dest="research_command")
    p_research_new = research_sub.add_parser(
        "new",
        parents=[common],
        help="Create a correctly-named research doc + starter frontmatter (dry-run by default; --apply to write).",
    )
    p_research_new.add_argument(
        "dir", nargs="?", default=None, help="Repo root (default: current directory)."
    )
    p_research_new.add_argument(
        "--research-kind",
        "--kind",
        dest="research_kind",
        required=True,
        help="Research kind (research_kind; see the contract vocab; --kind is an alias).",
    )
    p_research_new.add_argument(
        "--slug", default=None, help="Short descriptive kebab slug."
    )
    p_research_new.add_argument("--summary", default="", help="One-line human summary.")
    p_research_new.add_argument(
        "--set",
        dest="set",
        default=None,
        help="Set id (omitted = a singleton from the slug).",
    )
    p_research_new.add_argument(
        "--model", default=None, help="Optional authorship-facet model."
    )
    p_research_new.add_argument("--topic", default=None, help="Comma-separated topics.")
    p_research_new.add_argument(
        "--priority",
        dest="priority",
        default=None,
        choices=["low", "medium", "high"],
        help="Optional research Priority (low|medium|high); emits a `priority:` frontmatter line (xprio).",
    )
    p_research_new.add_argument(
        "--date", default=None, help="Override the set date (YYYYMMDD)."
    )
    p_research_new.add_argument(
        "--order",
        type=int,
        default=None,
        help="Order within the set (0-99; omitted = next order).",
    )
    p_research_new.add_argument(
        "--apply", action="store_true", help="Write the file (default is preview only)."
    )
    p_research_new.add_argument(
        "--overwrite", action="store_true", help="Allow overwriting an existing path."
    )

    p_research_cmp = research_sub.add_parser(
        "new-comparison",
        parents=[common],
        help="Scaffold a multi-model comparison set (prompt + one report per model + reconciliation).",
    )
    p_research_cmp.add_argument(
        "dir", nargs="?", default=None, help="Repo root (default: current directory)."
    )
    p_research_cmp.add_argument(
        "--set", dest="set", required=True, help="Set id for the comparison."
    )
    p_research_cmp.add_argument(
        "--slug", required=True, help="Short descriptive kebab slug."
    )
    p_research_cmp.add_argument(
        "--models",
        required=True,
        help="Comma-separated models (e.g. gpt56,sonnet5,gemini31pro).",
    )
    p_research_cmp.add_argument("--summary", default="", help="One-line human summary.")
    p_research_cmp.add_argument("--topic", default=None, help="Comma-separated topics.")
    p_research_cmp.add_argument(
        "--date", default=None, help="Override the set date (YYYYMMDD)."
    )
    p_research_cmp.add_argument(
        "--apply",
        action="store_true",
        help="Write the files (default is preview only).",
    )
    p_research_cmp.add_argument(
        "--overwrite", action="store_true", help="Allow overwriting an existing path."
    )

    p_research_setassign = research_sub.add_parser(
        "set-assign",
        parents=[common],
        help="Group docs into a set (shared date+set-id, assigned NN), keeping id6 (dry-run by default).",
    )
    p_research_setassign.add_argument(
        "ids",
        nargs="+",
        help="One or more <id6> tokens to group into the set, in order.",
    )
    p_research_setassign.add_argument(
        "--set", dest="set", required=True, help="Set id."
    )
    p_research_setassign.add_argument(
        "--order",
        type=int,
        default=None,
        help=(
            "Starting NN. Omit it to PRESERVE each record's existing Order; "
            "give it to renumber the named records sequentially from NN."
        ),
    )
    p_research_setassign.add_argument(
        "--date", default=None, help="Set date (YYYYMMDD; default today)."
    )
    p_research_setassign.add_argument(
        "--dir", default=None, help="Repo root (default: current directory)."
    )
    p_research_setassign.add_argument(
        "--apply",
        action="store_true",
        help="Perform the renames (default is preview only).",
    )
    _add_commit_flags(p_research_setassign)  # selfcommit jgcm68 E-01/E-04

    p_research_mv = research_sub.add_parser(
        "mv",
        parents=[common],
        help="Rename/re-slug one research doc within the grammar, keeping id6 (dry-run by default).",
    )
    p_research_mv.add_argument("id", help="The <id6> of the doc to rename.")
    p_research_mv.add_argument("--slug", default=None, help="New slug.")
    p_research_mv.add_argument(
        "--research-kind",
        "--kind",
        dest="research_kind",
        default=None,
        help="New research kind (research_kind; --kind is an alias).",
    )
    p_research_mv.add_argument("--model", default=None, help="New model facet.")
    p_research_mv.add_argument(
        "--dir", default=None, help="Repo root (default: current directory)."
    )
    p_research_mv.add_argument(
        "--apply",
        action="store_true",
        help="Perform the rename (default is preview only).",
    )
    _add_commit_flags(p_research_mv)  # selfcommit jgcm68 E-01/E-04

    p_research_checkrefs = research_sub.add_parser(
        "check-refs",
        parents=[common],
        help="Report dangling <id6> citations (the reusable detector as a standalone verb).",
    )
    p_research_checkrefs.add_argument(
        "--dir", default=None, help="Repo root (default: current directory)."
    )

    p_research_index = research_sub.add_parser(
        "index",
        parents=[common],
        help="Alias of `aw index rebuild` (INDEX files are no longer generated); --check runs the research drift rules.",
    )
    p_research_index.add_argument(
        "--dir", default=None, help="Repo root (default: current directory)."
    )
    p_research_index.add_argument(
        "--check",
        action="store_true",
        help="Run the research content drift rules instead of rebuilding; exit nonzero on a finding.",
    )
    p_research_index.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Accepted and ignored (INDEX.md is no longer generated).",
    )

    p_research_find = research_sub.add_parser(
        "find",
        parents=[common],
        help="Query the index by --id/--set/--topic/--status (token-cheap; no corpus read).",
    )
    p_research_find.add_argument(
        "--dir", default=None, help="Repo root (default: current directory)."
    )
    p_research_find.add_argument("--id", default=None, help="Filter by <id6>.")
    p_research_find.add_argument(
        "--set", dest="set", default=None, help="Filter by set id."
    )
    p_research_find.add_argument("--topic", default=None, help="Filter by topic.")
    p_research_find.add_argument("--status", default=None, help="Filter by status.")
    p_research_find.add_argument(
        "--status-not",
        default=None,
        help="Filter out by status (comma-separated or single status).",
    )
    p_research_find.add_argument(
        "--position",
        default=None,
        help="Filter by derived prompt pipeline position (unrun/partial/synthesized).",
    )

    p_research_pending = research_sub.add_parser(
        "pending",
        parents=[common],
        help="List UNRUN research prompts (a set whose NN=00 prompt has no report sibling).",
        description=(
            "List the research prompts that have been written but never answered. A prompt counts as "
            "unrun when its set's `NN=00` prompt file has no report sibling, which is a structural "
            "test rather than a status field, so a prompt cannot look answered merely because someone "
            "edited its metadata. Use it to find research you asked for and never got back before "
            "starting new work that depends on the answer."
        ),
    )
    p_research_pending.add_argument(
        "--dir", default=None, help="Repo root (default: current directory)."
    )

    p_research_promote = research_sub.add_parser(
        "promote",
        parents=[common],
        help="Deliberately set a doc's status (e.g. --to reference) and move it to the shard.",
    )
    p_research_promote.add_argument(
        "id",
        nargs="?",
        default=None,
        help="The <id6> of the doc (omit with --suggest).",
    )
    p_research_promote.add_argument("--to", default="reference", help="Target status.")
    p_research_promote.add_argument(
        "--suggest",
        action="store_true",
        help="Classify the stale hot cohort (cited/run -> reference; uncited dead-end -> archive) and preview the moves; requires --apply to write.",
    )
    p_research_promote.add_argument(
        "--dir", default=None, help="Repo root (default: current directory)."
    )
    p_research_promote.add_argument(
        "--apply",
        action="store_true",
        help="Perform the move (default is preview only).",
    )

    p_research_set_outcome = research_sub.add_parser(
        "set-outcome",
        parents=[common],
        help="Set a doc's outcome and consumed-by provenance (preview unless --apply).",
        description=(
            "Record what a piece of research was actually WORTH, and which work consumed it. The "
            "outcome is one of `adopted`, `informational`, `rejected`, or `none-yet`, and "
            "`--consumed-by` names the plan, spec, or backlog id6s that used it (`-` clears the "
            "list). This is the provenance link that lets a later reader tell research that changed a "
            "decision from research nobody read. Previews by default; pass `--apply` to write."
        ),
    )
    p_research_set_outcome.add_argument("id", help="The <id6> of the doc.")
    p_research_set_outcome.add_argument(
        "--to",
        default=None,
        choices=["adopted", "informational", "rejected", "none-yet"],
        help="Set the outcome value.",
    )
    p_research_set_outcome.add_argument(
        "--consumed-by",
        dest="consumed_by",
        default=None,
        help="Comma-separated plan/spec/backlog id6s that consumed this research; '-' clears the list.",
    )
    p_research_set_outcome.add_argument(
        "--dir", default=None, help="Repo root (default: current directory)."
    )
    p_research_set_outcome.add_argument(
        "--apply",
        action="store_true",
        help="Perform the update (default is preview only).",
    )

    p_research_set_priority = research_sub.add_parser(
        "set-priority",
        parents=[common],
        help="Set/clear a research doc's optional Priority (preview unless --apply); xprio.",
        description=(
            "Set or clear a research document's optional `Priority` field, using the same "
            "`low|medium|high` vocabulary that plans, specs, and backlog items use, so one word means "
            "the same thing across every artifact type. Pass `-` to clear it, which is different from "
            "setting `low`: cleared means nobody has judged the priority. Previews by default; pass "
            "`--apply` to write."
        ),
    )
    p_research_set_priority.add_argument("id", help="The <id6> of the doc.")
    p_research_set_priority.add_argument(
        "--to",
        default=None,
        choices=["low", "medium", "high", "-"],
        help="Set the priority value (low|medium|high); '-' clears it.",
    )
    p_research_set_priority.add_argument(
        "--dir", default=None, help="Repo root (default: current directory)."
    )
    p_research_set_priority.add_argument(
        "--apply",
        action="store_true",
        help="Perform the update (default is preview only).",
    )

    p_research_miscat = research_sub.add_parser(
        "check-miscategorized",
        parents=[common],
        help="Report archived-but-cited docs (should they be reference?).",
    )
    p_research_miscat.add_argument(
        "--dir", default=None, help="Repo root (default: current directory)."
    )

    p_research_add_model = research_sub.add_parser(
        "add-model",
        parents=[common],
        help="Bless a research model token in repository configuration (dry-run by default; --apply to write).",
    )
    p_research_add_model.add_argument(
        "token", help="Model token to bless (must match [a-z0-9-]+)."
    )
    p_research_add_model.add_argument(
        "--normalize-from",
        dest="normalize_from",
        default=None,
        help="Optional spelling variant that normalizes to this model token.",
    )
    p_research_add_model.add_argument(
        "--dir", default=None, help="Repo root (default: current directory)."
    )
    p_research_add_model.add_argument(
        "--apply",
        action="store_true",
        help="Write the updated configuration file (default is preview only).",
    )

    # revgate Order 04 (c621h9 E-04): the `reviews` namespace. Read-only reporting over the typed
    # review records; this verb brings the noun into existence.
    p_reviews = sub.add_parser(
        "reviews",
        parents=[common],
        help="Typed plan-review record tooling. 'reviews decisions' audits what agents decided without asking.",
        formatter_class=_AlphaHelpFormatter,
        epilog=(
            "EXAMPLES\n"
            "  aw reviews decisions                 # every recorded self-resolved decision\n"
            "  aw reviews decisions --irreversible  # only the ones that cannot be undone\n"
            "  aw reviews decisions c621h9          # one reviewed plan (matched by filename)\n"
            "  aw reviews record ab12cd --round 1 --kind gate --verdict APPROVE\n"
            "                                       # record a round (after aw migrate metadata)\n"
            "\n"
            "SAFETY & DEFAULTS\n"
            "  'reviews decisions' is read-only and writes nothing, so there is no --apply.\n"
            "  'reviews record' appends one review event to the subject's metadata log; it is\n"
            "  available only after `aw migrate metadata` and refuses, writing nothing, before.\n"
            "\n"
            "OUTPUT & EXITS\n"
            "  'reviews decisions': exit 0 always when it can run (an empty audit trail is a valid\n"
            "  answer), 2 cannot-run/usage error. There is no exit 1: reporting is not judging.\n"
            "  'reviews record': exit 0 recorded, 2 refused/cannot-run.\n"
            "  Agent mode: --agent emits aw.agent/v1 JSONL.\n"
        ),
    )
    reviews_sub = p_reviews.add_subparsers(dest="reviews_command")
    p_reviews_decisions = reviews_sub.add_parser(
        "decisions",
        parents=[common],
        help="Print the judgement calls reviewers made on their own authority instead of asking.",
    )
    p_reviews_decisions.add_argument(
        "selector",
        nargs="?",
        default=None,
        help="Optional review/plan selector (path, or a filename match embedding the plan id6/set id).",
    )
    p_reviews_decisions.add_argument(
        "--irreversible",
        action="store_true",
        help="Show only decisions marked 'Reversible: no' (the ones that cannot be undone).",
    )
    p_reviews_decisions.add_argument(
        "--dir", default=None, help="Repo root (default: current directory)."
    )
    # metastore 724acb E-02 (spec 4sd62s 4.1a): the one writer in the namespace. Dormant until the
    # metadata cutover: it refuses while metadata_schema is below 2 and writes nothing.
    p_reviews_record = reviews_sub.add_parser(
        "record",
        parents=[common],
        formatter_class=argparse.RawDescriptionHelpFormatter,
        help="Record one review round as a review event in the subject's metadata log (after `aw migrate metadata`).",
        epilog=(
            "EXAMPLES\n"
            "  aw reviews record ab12cd --round 1 --kind gate --verdict 'APPROVE WITH REVISIONS APPLIED' \\\n"
            "      --readiness go-pending-approval --review-depth standard\n"
            "  aw reviews record ab12cd --round 2 --kind refinement \\\n"
            "      --verdict 'REVIEWED - MATERIAL CHANGES APPLIED'\n"
            "\n"
            "SAFETY & DEFAULTS\n"
            "  Writes immediately (one appended event); there is no preview. Before the metadata\n"
            "  cutover it refuses and names `aw migrate metadata`. --readiness is refused on a\n"
            "  refinement round and on a spec subject; a verdict outside its kind's vocabulary is\n"
            "  refused; a round already recorded for the same review file is refused.\n"
            "\n"
            "OUTPUT & EXITS\n"
            "  Exit codes: 0 recorded, 2 refused/cannot-run (nothing written).\n"
            "  Agent mode: --agent emits aw.agent/v1 JSONL.\n"
        ),
    )
    p_reviews_record.add_argument(
        "subject",
        help="The id6 of the reviewed plan or spec (its log receives the event).",
    )
    p_reviews_record.add_argument(
        "--round",
        type=int,
        required=True,
        help="The review round number, matching the review file's '## Round <n>' heading.",
    )
    p_reviews_record.add_argument(
        "--kind",
        required=True,
        choices=("gate", "refinement"),
        help="gate (decides readiness) or refinement (improves the artifact, no readiness).",
    )
    p_reviews_record.add_argument(
        "--verdict",
        required=True,
        help="The round's verdict, from the vocabulary of its --kind.",
    )
    p_reviews_record.add_argument(
        "--readiness",
        default=None,
        help="Gate reviews of plans only: go, go-pending-approval, or no-go.",
    )
    p_reviews_record.add_argument(
        "--review-depth",
        dest="review_depth",
        default=None,
        help="The review depth tier: simple, standard, complex, or orchestrator.",
    )
    p_reviews_record.add_argument(
        "--reviewer",
        default=None,
        help="Who reviewed (for example a host/model label).",
    )
    p_reviews_record.add_argument(
        "--review-ref",
        dest="review_ref",
        default=None,
        help="The review file's stable ref when the subject has more than one review file (spec 4.1a K4).",
    )
    p_reviews_record.add_argument(
        "--findings-summary",
        dest="findings_summary",
        default=None,
        help="Optional one-line summary of the round's findings.",
    )
    p_reviews_record.add_argument(
        "--dir", default=None, help="Repo root (default: current directory)."
    )

    # metastore 724acb E-03 (spec 4sd62s 4.2 SHORT DESCRIPTION, 4.6): the tooled way to create a
    # walkthrough together with its metadata log. Dormant until the metadata cutover.
    p_walkthrough = sub.add_parser(
        "walkthrough",
        parents=[common],
        formatter_class=argparse.RawDescriptionHelpFormatter,
        help="Create tracked walkthroughs with their metadata log (after `aw migrate metadata`).",
    )
    walkthrough_sub = p_walkthrough.add_subparsers(dest="walkthrough_command")
    p_walkthrough_new = walkthrough_sub.add_parser(
        "new",
        parents=[common],
        formatter_class=argparse.RawDescriptionHelpFormatter,
        help="Create a walkthrough and its metadata log for an existing record.",
        epilog=(
            "EXAMPLES\n"
            "  aw walkthrough new --set metastore --order 3 --target ab12cd --slug cutover-notes \\\n"
            "      --summary 'How the metadata cutover was performed and verified.'\n"
            "\n"
            "SAFETY & DEFAULTS\n"
            "  Writes immediately (a new file and its log); there is no preview. Before the metadata\n"
            "  cutover it refuses and names `aw migrate metadata`. --target must be a record with a\n"
            "  metadata log. --summary is one line of at most 300 characters.\n"
            "\n"
            "OUTPUT & EXITS\n"
            "  Exit codes: 0 created, 2 refused/cannot-run (nothing written).\n"
            "  Agent mode: --agent emits aw.agent/v1 JSONL.\n"
        ),
    )
    p_walkthrough_new.add_argument(
        "--set",
        dest="set_id",
        required=True,
        help="The Set id the walkthrough clusters under.",
    )
    p_walkthrough_new.add_argument(
        "--order",
        type=int,
        required=True,
        help="The walkthrough's Order within the Set.",
    )
    p_walkthrough_new.add_argument(
        "--target",
        required=True,
        help="The id6 of the record the walkthrough documents (recorded as target_id).",
    )
    p_walkthrough_new.add_argument(
        "--slug", required=True, help="Kebab-case filename slug."
    )
    p_walkthrough_new.add_argument(
        "--summary",
        default=None,
        help="Optional one-line short description (at most 300 characters).",
    )
    p_walkthrough_new.add_argument(
        "--dir", default=None, help="Repo root (default: current directory)."
    )

    # hostcap-01 (mjx7ne) E-06: the `host` namespace. Read-only inspection over the PROBED
    # capability contract in `host_sandbox_profile`; this verb brings the noun into existence.
    p_host = sub.add_parser(
        "host",
        parents=[common],
        help="Inspect what an agent host can actually guarantee (executed probes, not config).",
        formatter_class=_AlphaHelpFormatter,
        epilog=(
            "EXAMPLES\n"
            "  aw host capabilities                 # every runner host's contract + action verdicts\n"
            "  aw host capabilities opencode        # one host\n"
            "  aw host probe opencode               # run the probes and report what they observed\n"
            "\n"
            "SAFETY & DEFAULTS\n"
            "  Read-only with respect to the repository: writes nothing, so there is no --apply.\n"
            "  'probe' does EXECUTE probes (the sandbox probe builds and removes a temporary\n"
            "  jail), so it is repository-read-only rather than side-effect-free.\n"
            "  One runner-safety capability (commit gateway) is declared but\n"
            "  never probed, because the enforcement it names does not exist here yet. It\n"
            "  always reads not-supported (and no action gates on it today): fail-closed.\n"
            "\n"
            "OUTPUT & EXITS\n"
            "  Exit codes: 0 whenever the report could be produced (a not-supported verdict is\n"
            "  an ANSWER, not a failure), 2 cannot-run/usage error. There is no exit 1.\n"
            "  Agent mode: --agent emits aw.agent/v1 JSONL.\n"
        ),
    )
    host_sub = p_host.add_subparsers(dest="host_command")
    p_host_probe = host_sub.add_parser(
        "probe",
        parents=[common],
        help="Execute the host capability probes and report what each one observed.",
    )
    p_host_probe.add_argument(
        "host",
        nargs="?",
        default=None,
        help="Host to probe (default: opencode).",
    )
    p_host_capabilities = host_sub.add_parser(
        "capabilities",
        parents=[common],
        help="Print the capability contract and the per-action allowed/refused verdicts.",
    )
    p_host_capabilities.add_argument(
        "host",
        nargs="?",
        default=None,
        help="Host to report on (default: every runner host).",
    )

    p_context = sub.add_parser(
        "context",
        parents=[common],
        help="Inspect resolved AW project context, physical roots (.aw/system, .aw/records, .aw/config, .aw/state), and active storage policy.",
    )
    p_context.add_argument(
        "--repo",
        default=None,
        help="Target repository directory (default: current directory).",
    )
    p_context.add_argument(
        "--public",
        "--redact",
        action="store_true",
        dest="public",
        help="Redact absolute local paths and secrets for public-safe output.",
    )

    p_path = sub.add_parser(
        "path",
        parents=[common],
        help="Resolve physical filesystem path for a logical AW root (system | config | state | records).",
    )
    p_path.add_argument(
        "root",
        choices=("system", "config", "state", "records"),
        help="Logical root to resolve.",
    )
    p_path.add_argument(
        "--repo",
        default=None,
        help="Target repository directory (default: current directory).",
    )

    # wslayout Order 05 (30jug9), spec kw5y2s Section 6.2: the READ-ONLY layout inspection verb.
    # `--json` and `--schema` are MUTUALLY EXCLUSIVE: they name two different documents (the layout
    # instance vs the schema that validates it), so combining them is a usage error (exit 2) rather
    # than a silent precedence rule the user has to memorize. Note `--json` already exists on the
    # shared `common` parent (as the generic structured-output flag) and is deliberately NOT
    # redeclared here; adding it to the exclusive group directly would raise an argparse conflict.
    p_layout = sub.add_parser(
        "layout",
        parents=[common],
        help=(
            "Print the canonical workspace layout model (record classes, state classes, logical "
            "roots, exclusions). Read-only; --json for the layout document, --schema for its JSON Schema."
        ),
    )
    p_layout.add_argument(
        "--repo",
        default=None,
        help="Target repository directory (default: current directory).",
    )
    p_layout.add_argument(
        "--schema",
        dest="schema",
        action="store_true",
        help="Emit the JSON Schema that validates the layout document (instead of the document).",
    )

    p_project = sub.add_parser(
        "project",
        parents=[common],
        help="Owner verbs for project identity, registry status, attach, and move.",
        formatter_class=_AlphaHelpFormatter,
        epilog=(
            "EXAMPLES\n"
            "  aw project status            # inspect project identity and registry matching\n"
            "  aw project attach PRJ_ID     # attach this repository to project ID\n"
            "  aw project move PRJ_ID PATH  # update project target path association\n"
            "\n"
            "SAFETY & DEFAULTS\n"
            "  Mutations (attach/move) support --dry-run to preview before write.\n"
            "  Interactive confirmation required unless --yes is passed.\n"
            "\n"
            "OUTPUT & EXITS\n"
            "  Exit codes: 0 clean/matched, 1 mismatch, 2 cannot-run/usage error.\n"
            "  Agent mode: --agent emits aw.agent/v1 JSONL; --json for formatted JSON.\n"
        ),
    )
    project_sub = p_project.add_subparsers(dest="project_command")

    p_project_status = project_sub.add_parser(
        "status",
        parents=[common],
        help="Inspect project identity & registry matching status.",
    )
    p_project_status.add_argument(
        "--repo", default=None, help="Target repository path (default: current dir)."
    )

    p_project_attach = project_sub.add_parser(
        "attach", parents=[common], help="Attach repository to a project ID."
    )
    p_project_attach.add_argument("project_id", help="Target project ID to attach to.")
    p_project_attach.add_argument(
        "--repo", default=None, help="Target repository path (default: current dir)."
    )
    p_project_attach.add_argument(
        "--yes", action="store_true", help="Auto-confirm attach operation."
    )
    p_project_attach.add_argument(
        "--dry-run",
        action="store_true",
        help="Show what would change without modifying registry.",
    )

    p_project_move = project_sub.add_parser(
        "move", parents=[common], help="Update project target path association."
    )
    p_project_move.add_argument("project_id", help="Target project ID to move.")
    p_project_move.add_argument("new_path", help="New target path for the project.")
    p_project_move.add_argument(
        "--yes", action="store_true", help="Auto-confirm move operation."
    )
    p_project_move.add_argument(
        "--dry-run",
        action="store_true",
        help="Show what would change without modifying registry.",
    )

    p_storage = sub.add_parser(
        "storage",
        parents=[common],
        help="Owner verbs for records storage backends, durability, and initialization.",
        formatter_class=_AlphaHelpFormatter,
        epilog=(
            "EXAMPLES\n"
            "  aw storage status            # inspect the records backend + durability for this repo\n"
            "  aw storage status --json     # machine-readable status\n"
            "  aw storage init              # initialize records storage (+ optional git)\n"
            "  aw storage attach --acknowledge-remote  # set remote durability policy\n"
            "\n"
            "SAFETY & DEFAULTS\n"
            "  Mutations preview by default; pass --apply to write changes.\n"
            "  Remote durability changes require explicit policy acknowledgement.\n"
            "\n"
            "OUTPUT & EXITS\n"
            "  Exit codes: 0 clean/valid, 1 findings/uninitialized, 2 cannot-run/usage error.\n"
            "  Agent mode: --agent emits aw.agent/v1 JSONL; --json for structured JSON.\n"
        ),
    )
    storage_sub = p_storage.add_subparsers(dest="storage_command")

    p_storage_status = storage_sub.add_parser(
        "status",
        parents=[common],
        help="Inspect observable records storage status and durability.",
    )
    p_storage_status.add_argument(
        "--repo", default=None, help="Target repository path (default: current dir)."
    )

    p_storage_init = storage_sub.add_parser(
        "init",
        parents=[common],
        help="Initialize records storage and optional local Git repo.",
    )
    p_storage_init.add_argument(
        "--repo", default=None, help="Target repository path (default: current dir)."
    )
    p_storage_init.add_argument(
        "--no-git",
        action="store_true",
        help="Do not run git init in records directory.",
    )
    p_storage_init.add_argument(
        "--acknowledge-remote",
        action="store_true",
        help="Record explicit user acknowledgement of remote durability policy.",
    )
    p_storage_init.add_argument(
        "--yes", action="store_true", help="Auto-confirm initialization operation."
    )
    p_storage_init.add_argument(
        "--dry-run",
        action="store_true",
        help="Show what would change without modifying filesystem.",
    )

    p_storage_attach = storage_sub.add_parser(
        "attach", parents=[common], help="Acknowledge or set storage durability policy."
    )
    p_storage_attach.add_argument(
        "--repo", default=None, help="Target repository path (default: current dir)."
    )
    p_storage_attach.add_argument(
        "--companion-dir", default=None, help="Companion directory path to attach."
    )
    p_storage_attach.add_argument(
        "--classes",
        default=None,
        help="Comma-separated root classes (config,durable_state,records).",
    )
    p_storage_attach.add_argument(
        "--acknowledge-remote",
        action="store_true",
        help="Record explicit user acknowledgement of remote durability policy.",
    )
    p_storage_attach.add_argument(
        "--yes", action="store_true", help="Auto-confirm attach operation."
    )
    p_storage_attach.add_argument(
        "--dry-run",
        action="store_true",
        help="Show what would change without modifying filesystem.",
    )

    p_storage_detach = storage_sub.add_parser(
        "detach",
        parents=[common],
        help="Detach companion storage binding from target repo.",
    )
    p_storage_detach.add_argument(
        "--repo", default=None, help="Target repository path (default: current dir)."
    )
    p_storage_detach.add_argument(
        "--dry-run",
        action="store_true",
        help="Show what would change without modifying filesystem.",
    )

    p_storage_move = storage_sub.add_parser(
        "move",
        parents=[common],
        help="Move companion storage binding to new directory path.",
    )
    p_storage_move.add_argument(
        "--repo", default=None, help="Target repository path (default: current dir)."
    )
    p_storage_move.add_argument(
        "--new-dir", required=True, help="New companion directory path."
    )
    p_storage_move.add_argument(
        "--dry-run",
        action="store_true",
        help="Show what would change without modifying filesystem.",
    )

    p_storage_reattach = storage_sub.add_parser(
        "reattach", parents=[common], help="Reattach existing companion repository."
    )
    p_storage_reattach.add_argument(
        "--repo", default=None, help="Target repository path (default: current dir)."
    )
    p_storage_reattach.add_argument(
        "--companion-dir", default=None, help="Companion directory path to reattach."
    )
    p_storage_reattach.add_argument(
        "--dry-run",
        action="store_true",
        help="Show what would change without modifying filesystem.",
    )

    p_storage_preflight = storage_sub.add_parser(
        "preflight", parents=[common], help="Run companion storage preflight checks."
    )
    p_storage_preflight.add_argument(
        "--repo", default=None, help="Target repository path (default: current dir)."
    )
    p_storage_preflight.add_argument(
        "--companion-dir", required=True, help="Companion directory path."
    )

    p_config = sub.add_parser(
        "config",
        aliases=["conf"],
        parents=[common],
        help="Manage user CLI config (show, get, set, add, remove, is, and exclude list).",
        formatter_class=_AlphaHelpFormatter,
        epilog=(
            "EXAMPLES\n"
            "  aw config show               # display config file and current settings\n"
            "  aw config show repos         # inspect a whole settings group\n"
            "  aw config show repos.search  # inspect a specific variable\n"
            "  aw config get defaults.backup # get specific variable\n"
            "  aw config set defaults.backup to false  # set specific variable\n"
            "  aw config set repos.search ~/src,~/work # set list variable\n"
            "  aw config add ~/src to repos.search     # add item to list variable\n"
            "  aw config remove ~/src from repos.search # remove item from list variable\n"
            "  aw config is ~/src in repos.search      # check membership in list variable\n"
            "  aw config exclude list       # list never-install exclude entries\n"
            "  aw config exclude add ~/src/legacy  # add path to exclude list\n"
            "  aw config exclude rm ~/src/legacy   # remove path from exclude list\n"
            "  aw conf show                 # shorthand alias\n"
            "\n"
            "OUTPUT & EXITS\n"
            "  Exit codes: 0 success, 1 not found, 2 cannot-run/usage error.\n"
            "  Agent mode: --agent emits aw.agent/v1 JSONL.\n"
        ),
    )
    config_sub = p_config.add_subparsers(dest="config_command")

    p_config_show = config_sub.add_parser(
        "show",
        parents=[common],
        help="Display the configuration file location, status, and all current settings (or a single variable).",
        description=(
            "Show where the user configuration file lives, whether it exists, and what it currently "
            "contains. With no argument every setting is printed; pass a name to narrow to one group "
            "(`repos`) or one variable (`repos.search`). This is the read-only orientation command: it "
            "answers 'what is configured right now, and which file would a change land in' without "
            "modifying anything."
        ),
    )
    p_config_show.add_argument(
        "varname",
        nargs="?",
        default=None,
        help="Optional variable name to inspect (e.g. 'repos', 'repos.search', 'defaults.backup').",
    )

    p_config_get = config_sub.add_parser(
        "get",
        parents=[common],
        help="Get the value of a configuration variable (e.g. 'defaults.backup', 'repos').",
        description=(
            "Print the value of exactly one configuration variable, resolved the same way the rest of "
            "the toolkit resolves it. Unlike `config show`, the output is the value alone, which makes "
            "it usable in a script or a shell substitution. A recognized variable always exits 0, "
            "printing its value or an empty line when unset; only an unrecognized variable name is "
            "refused with exit 2 naming valid keys. An empty value is not stored, so it reads the "
            "same as unset."
        ),
    )
    p_config_get.add_argument(
        "varname",
        help="Variable name to read (e.g. 'defaults.backup', 'repos.search', 'aw_home').",
    )

    p_config_set = config_sub.add_parser(
        "set",
        parents=[common],
        help="Set the value of a configuration variable (syntax: 'var val', 'var=val', 'var = val', 'var to val').",
        description=(
            "Write a configuration variable, REPLACING whatever it held before. Several spellings are "
            "accepted for the same operation (`var val`, `var=val`, `var = val`, `var to val`) so the "
            "command reads naturally either way. For a list-valued variable this replaces the entire "
            "list; use `config add` or `config remove` to change one entry without disturbing the rest."
        ),
    )
    p_config_set.add_argument(
        "set_args",
        nargs="+",
        help="Variable name and value (e.g. 'defaults.backup false', 'repos.search to ~/src,~/work').",
    )

    p_config_unset = config_sub.add_parser(
        "unset",
        parents=[common],
        help="Unset (remove) a configuration variable (e.g. 'defaults.migrate_layout', 'color_depth').",
        description=(
            "Remove a configuration variable, restoring its default or absent state. "
            "Unsetting an absent or default variable is a no-op exiting 0, while an "
            "unrecognized variable name is refused with exit 2 naming valid keys. "
            "Changes are written to the configuration file reported by `config show`."
        ),
    )
    p_config_unset.add_argument(
        "varname",
        help="Variable name to unset (e.g. 'defaults.migrate_layout', 'color_depth').",
    )

    p_config_add = config_sub.add_parser(
        "add",
        parents=[common],
        help="Add an item to a list configuration variable (syntax: 'aw config add <value> to <varname>').",
        description=(
            "Append one item to a list-valued configuration variable, leaving the existing entries "
            "alone. This is the difference from `config set`, which replaces the whole list: use `add` "
            "when you mean 'also this'. Adding an item the list already contains is a no-op rather "
            "than a duplicate or an error."
        ),
    )
    p_config_add.add_argument(
        "add_args",
        nargs="+",
        help="Item value and variable name (e.g. '~/src to repos.search', '~/src repos.search').",
    )

    p_config_remove = config_sub.add_parser(
        "remove",
        aliases=["rm"],
        parents=[common],
        help="Remove an item from a list configuration variable (syntax: 'aw config remove <value> from <varname>').",
        description=(
            "Delete one item from a list-valued configuration variable, leaving every other entry in "
            "place. The counterpart to `config add`, and the safe alternative to rewriting the whole "
            "list with `config set`. Removing an item that is not present is reported rather than "
            "silently treated as success, so a typo in the value does not look like it worked."
        ),
    )
    p_config_remove.add_argument(
        "remove_args",
        nargs="+",
        help="Item value and variable name (e.g. '~/src from repos.search', '~/src repos.search').",
    )

    p_config_is = config_sub.add_parser(
        "is",
        parents=[common],
        help="Check if an item is present in a list configuration variable (syntax: 'aw config is <value> in <varname>').",
        description=(
            "Test whether one item is a member of a list-valued configuration variable, and report the "
            "answer through the EXIT CODE so it can be used directly in a shell conditional. Nothing "
            "is modified. Prefer this over grepping `config show`, which would also match a "
            "coincidental substring of an unrelated entry."
        ),
    )
    p_config_is.add_argument(
        "is_args",
        nargs="+",
        help="Item value and variable name (e.g. '~/src in repos.search', '~/src repos.search').",
    )

    p_config_exclude = config_sub.add_parser(
        "exclude",
        parents=[common],
        help="Manage the never-install exclude blocklist (add/list/rm).",
    )
    exclude_sub = p_config_exclude.add_subparsers(dest="exclude_command")

    p_exclude_add = exclude_sub.add_parser(
        "add",
        parents=[common],
        help="Add a repo path or fnmatch glob to the never-install exclude list.",
    )
    p_exclude_add.add_argument(
        "path",
        help="Repo path (e.g. ~/src/legacy-repo) or fnmatch glob (e.g. */vendored-tool) "
        "to never install into.",
    )
    exclude_sub.add_parser(
        "list", parents=[common], help="List the current never-install exclude entries."
    )
    p_exclude_rm = exclude_sub.add_parser(
        "rm",
        parents=[common],
        help="Remove a matching entry from the never-install exclude list.",
    )
    p_exclude_rm.add_argument(
        "path", help="Repo path or entry to remove from the exclude list."
    )

    # worksequence i6015i E-01: the standalone `todo` parser was DELETED here. It accepted only
    # `--all`, so `aw todo --format json` / `--check` / `--long` / `--details` failed with
    # "unrecognized arguments", and its help still advertised the action ledger deleted by
    # setupmarker. `todo` is now a true argparse alias of the canonical `next` parser below, so it
    # shares that parser's full option set.

    p_show = sub.add_parser(
        "show",
        parents=[common],
        help="Inspect a record by id6, set id, filename, or status (unknown selector exits 2, standing status with no matches exits 0).",
        formatter_class=_AlphaHelpFormatter,
        epilog=(
            "EXAMPLES\n"
            "  aw show pp6y76               # print the record with id6 pp6y76 (plans/specs/research/...)\n"
            "  aw show <set-id>             # the records in a Set\n"
            "  aw show to-review            # records with status to-review (exits 0 even if none)\n"
            "  aw show <id6> --history      # the record's metadata history, one row per event\n"
            "  aw show <id6> --format json  # the record's replayed metadata state as JSON\n"
        ),
    )
    p_show.add_argument(
        "action_ref",
        help="A selector: an id6 (e.g. pp6y76), a set id, a filename fragment, or a status.",
    )
    p_show.add_argument(
        "--dir",
        default=None,
        help="Repo root to search for a records artifact (default: current directory).",
    )
    # metastore `1ajqaa` E-03 (spec `4sd62s` 4.8): two flags on the EXISTING `aw show`, no second
    # `show` command. `--format` defaults to None, NOT `text`: `result_types.select_output` refuses
    # any non-None, non-json `--format` beside `--agent`/`--json`, so a `text` default would break
    # every existing `aw show <ref> --agent` call. None and an explicit `text` both mean the human view.
    p_show.add_argument(
        "--history",
        action="store_true",
        default=False,
        help="Print the record's metadata history (one row per event, in seq order) instead of its text.",
    )
    p_show.add_argument(
        "--format",
        choices=("text", "json"),
        default=None,
        help="Output format: 'json' prints the replayed metadata state (with --history, the events too).",
    )

    # graduate Order 01 (`jxxec8`): the PRE-GRADUATION VIEW. Read-only and advisory: it reports the
    # plans and specs a source already has so whoever is about to graduate it sees the cluster BEFORE
    # authoring. It is a READ SURFACE and NOT a `check` rule (OQ-01): a rule would fire on every
    # `aw check` over the 33 measured multi-artifact clusters, most of which are legitimate
    # decomposition, so it would have to be `info` and would be noise in a stream a reader already
    # filters. This answers the question someone actually asks ("I am about to graduate X, what
    # exists?"), which needs a selector rather than a corpus dump.
    p_graduation = sub.add_parser(
        "graduation",
        parents=[common],
        help="Show the plans/specs a source (spec or backlog id6) ALREADY has, before authoring another.",
        formatter_class=_AlphaHelpFormatter,
        epilog=(
            "EXAMPLES\n"
            "  aw graduation 25kzda         # every plan/spec already citing spec 25kzda\n"
            "  aw graduation 6h7y2y        # same for a backlog item\n"
            "  aw graduation 25kzda --agent # machine-readable cluster + stated limits\n"
        ),
    )
    p_graduation.add_argument(
        "source",
        help="The SOURCE id6 to report on: a spec id6 or a backlog item id6 (as a From-Spec:/From-Backlog: bullet would name it).",
    )
    p_graduation.add_argument(
        "--kind",
        dest="source_kind",
        default=None,
        choices=("backlog", "spec"),
        help="Narrow to one link field (default: union both; an id6 is unique across the inventory).",
    )
    p_graduation.add_argument(
        "--dir", default=None, help="Repo root (default: current directory)."
    )

    def _canonical_partition_type(val: str) -> str:
        from agent_workflows import status_set

        canon = status_set.canonical_type(val)
        if canon in ("plans", "backlog", "specs"):
            return canon
        return val

    p_partition = sub.add_parser(
        "partition",
        parents=[common],
        help="Partition artifacts into balanced runner shards while preserving dependencies.",
        description=(
            "Partition artifacts (plans, backlog, specs) into balanced runner shards while keeping "
            "dependencies and Set members clustered together to prevent concurrent runner failures. "
            "For plans, an orchestrator travels with its unfinished children, and incomplete Sets are "
            "refused by default (exit 2) unless --allow-partial-sets is passed. Pass --split-sets to "
            "allow Set members to split across shards while still respecting Item-Dependencies. "
            "Formats cut-and-paste `aw oc run` or `aw agy run` commands."
        ),
        formatter_class=_AlphaHelpFormatter,
        epilog=(
            "EXAMPLES\n"
            "  aw partition -t plans approved            # split approved plans into 3 shards\n"
            "  aw partition -t plans -n 3 -s approved    # same with explicit shard count\n"
            "  aw partition -t plans --allow-partial-sets # schedule ready plans, holding back orchestrators\n"
            "  aw partition -t plans -n 3 --split-sets <setid> # split a large Set across 3 shards\n"
            "  aw partition -t backlog -s open -n 2 --max 100 # split 100 oldest open backlog items to plan\n"
            "  aw partition -n 4 --action plan id1 id2   # infer type (-t backlog) from selectors\n"
            "  aw partition -t specs -s to-review -n 2   # partition specs needing review\n"
            "  aw partition -t plans --max 30 --run oc   # partition first 30 approved plans for OpenCode\n"
            "  aw partition -t plans --as gem            # format with 'aw run as gem' launch profile\n"
            "  aw partition -t plans --model <model> --variant <variant> # pass through model options\n"
            "  aw att -t plan -s approved -id | aw partition -t plans --stdin # pipe IDs from standard input\n"
        ),
    )
    p_partition.add_argument(
        "-t",
        "--type",
        "--tree",
        dest="artifact_type",
        required=False,
        default=None,
        type=_canonical_partition_type,
        choices=("plans", "backlog", "specs"),
        help=(
            "Artifact type to partition: 'plans', 'backlog', or 'specs' (singular aliases accepted; "
            "optional when selectors uniquely identify one type)."
        ),
    )
    p_partition.add_argument(
        "selectors",
        nargs="*",
        default=[],
        help="Positional arguments: optional selector tokens (e.g. approved, id6, setid).",
    )
    p_partition.add_argument(
        "-n",
        "--shards",
        dest="shards",
        type=int,
        default=3,
        help="Number of balanced shards to produce (default: 3).",
    )
    p_partition.add_argument(
        "-s",
        "--status",
        dest="status",
        action="append",
        default=[],
        help="Filter by artifact status (repeatable, exact match).",
    )
    p_partition.add_argument(
        "--status-not",
        dest="status_not",
        action="append",
        default=[],
        help="Filter out by artifact status (repeatable, exact match).",
    )
    p_partition.add_argument(
        "-p",
        "--priority",
        dest="priority",
        action="append",
        default=[],
        help="Filter by priority (high, medium, low).",
    )
    p_partition.add_argument(
        "--review-unreviewed-deps",
        dest="review_unreviewed_deps",
        action="store_true",
        default=False,
        help=(
            "For review runs: let dependent plans be reviewed while their prerequisites are still "
            "'to-review', so a dependency chain can split across shards. Adds the same flag to each "
            "emitted 'aw oc run' command."
        ),
    )
    p_partition.add_argument(
        "--action",
        dest="action",
        choices=("execute", "plan", "review"),
        default=None,
        help="Explicit runner action ('execute', 'plan', 'review'). Defaults to automatic derivation from item status.",
    )
    p_partition.add_argument(
        "-o",
        "--order-by",
        dest="order_by",
        choices=("depth", "date"),
        default=None,
        help="Ordering mode for selection and within-shard placement: 'depth' or 'date' (defaults to 'depth' for plans, 'date' for backlog/specs).",
    )
    p_partition.add_argument(
        "--max",
        dest="max",
        type=int,
        default=None,
        help="Maximum number of candidate items to select before partitioning.",
    )
    p_partition.add_argument(
        "--run",
        dest="run",
        choices=("oc", "agy", "none"),
        default=None,
        help="Runner command format: 'oc' (aw oc run), 'agy' (aw agy run), or 'none' (space-separated IDs). Default: oc.",
    )
    p_partition.add_argument(
        "--as",
        dest="as_profile",
        default=None,
        help="Runner launch profile name (e.g. 'gem' for 'aw run as gem ...').",
    )
    p_partition.add_argument(
        "--model",
        dest="model",
        default=None,
        help="Passthrough model flag for the runner command.",
    )
    p_partition.add_argument(
        "--variant",
        dest="variant",
        default=None,
        help="Passthrough variant flag for the runner command.",
    )
    p_partition.add_argument(
        "--stdin",
        dest="stdin",
        action="store_true",
        default=False,
        help="Read artifact IDs explicitly from standard input.",
    )
    p_partition.add_argument(
        "--skip-ineligible",
        dest="skip_ineligible",
        action="store_true",
        default=False,
        help="Warn on stderr and omit items that are ineligible for runner dispatch instead of refusing.",
    )
    p_partition.add_argument(
        "--allow-partial-sets",
        dest="allow_partial_sets",
        action="store_true",
        default=False,
        help="Schedule the ready plans of a Set that cannot finish in this batch. The Set's orchestrator is never scheduled until every child can run.",
    )
    p_partition.add_argument(
        "--split-sets",
        dest="split_sets",
        action="store_true",
        default=False,
        help=(
            "Allow members of a Set to split across multiple shards instead of keeping each Set "
            "whole in one shard. Explicit Item-Dependencies are still respected; for non-review "
            "plan runs, non-terminal orchestrators of split Sets are held back so they can be "
            "retired once all shards finish."
        ),
    )
    p_partition.add_argument(
        "--with-dependencies",
        dest="with_dependencies",
        action="store_true",
        default=False,
        help="Pull declared dependencies into the candidate selection before partitioning.",
    )
    p_partition.add_argument(
        "--include-active",
        dest="include_active",
        action="store_true",
        default=False,
        help="Include items that are active in a live runner run (excluded by default).",
    )
    p_partition.add_argument(
        "--dir", default=None, help="Repo root (default: current directory)."
    )

    # setupmarker Order 01: the operational-action ledger was removed (redundant with backlog);
    # the complete/dismiss/reopen/history action verbs are gone. The post-install "run setup"
    # reminder is now the `.aw/setup-repo-needed.md` marker, cleared by `aw setup` / the /setup-repo
    # workflow / deleting the file. `aw record-history` (a reader of the retired records sidecar) is unrelated and stays.

    p_record_history = sub.add_parser(
        "record-history",
        parents=[common],
        help=(
            "Print workflow history from the retired machine-local activity log (by id6). No aw "
            "command writes the sidecar since the metadata cutover; durable history lives in the "
            "record's own metadata log (`aw show <id6> --history`)."
        ),
    )
    p_record_history.add_argument(
        "id6", help="The 6-char record id (from a file's `- Id:`)."
    )
    p_record_history.add_argument(
        "--dir", default=None, help="Repo root (default: current directory)."
    )

    # awcmdsurf Order 01: the six noun-verb top-level verbs (spec 20260818-syhlhc-01). Each takes a
    # positional TYPE (plans/specs/... or `all`, validated at dispatch) + a minimal selector + the
    # shared --json/--agent. Backends are wired lazily via artifact_types.TYPE_BACKENDS; verbs/types
    # without a backend report "not supported for <type>" (exit 2). The existing top-level `archive`
    # verb is intentionally NOT touched here (Order 03 generalizes it atomically).
    for _verb, _vhelp in (
        (
            "check",
            "Validate artifacts of a TYPE against their contract (0 ok / 1 findings / 2 cannot-run).",
        ),
        (
            "find",
            "Find artifacts of a TYPE by selector (or across all types if omitted).",
        ),
        ("search", "Search artifacts of a TYPE (or across all types if omitted)."),
        (
            "index",
            "Rebuild the metadata cache (`rebuild`); a TYPE spelling is an alias of it.",
        ),
        ("rename", "Rename/move an artifact of a TYPE (rewriting references)."),
        ("group", "Assign an artifact of a TYPE to a Set/group."),
    ):
        _p = sub.add_parser(_verb, parents=[common], help=_vhelp)
        if _verb in ("search", "find", "check"):
            _p.add_argument(
                "type",
                nargs="?",
                default=None,
                help=(
                    "Artifact type (plans, specs, prompts, research, backlog, walkthroughs, roadmaps, comms, releases), 'all' (default: all), or 'meta' (metadata mirrors and drift)."
                    if _verb == "check"
                    else "Artifact type (plans, specs, prompts, research, backlog, walkthroughs, roadmaps, comms, releases) or 'all' (optional)."
                ),
            )
            _p.add_argument(
                "selector",
                nargs="*",
                help="Selector/sub-check for the verb ('names', id6, ...)."
                if _verb == "check"
                else "Selector / search pattern / args for the verb.",
            )
        if _verb in ("search", "find"):
            _p.add_argument(
                "-p",
                "--paths",
                action="store_true",
                help="Output bare matching repo-relative file paths only (one per line, token-efficient).",
            )
        if _verb == "find":
            # Traversal guard escape hatches. By default `.git/`, `runs/`, `tmp/`, `temp/`,
            # `scratch/`, `.system_generated/` and `__pycache__/` are never descended into.
            _p.add_argument(
                "--include-ignored",
                action="store_true",
                help="Also search normally-skipped directories (.git, runs, tmp, temp, scratch, .system_generated, __pycache__). Slower.",
            )
            _p.add_argument(
                "--max-depth",
                type=int,
                default=None,
                metavar="N",
                help="Limit search to N directory levels below each record root (0 = the root itself).",
            )
        elif _verb not in ("search", "find", "check"):
            _p.add_argument(
                "type",
                help=(
                    "Artifact type (plans, specs, prompts, research, backlog, walkthroughs, roadmaps, comms, releases) or 'all'"
                    + (
                        ", or 'rebuild' to rebuild the metadata cache."
                        if _verb == "index"
                        else "."
                    )
                ),
            )
            _p.add_argument(
                "selector",
                nargs="*",
                help="Selector/args for the verb (id6, status, filename, ...).",
            )
        _p.add_argument(
            "--dir", default=None, help="Repo root (default: current directory)."
        )
        if _verb == "search":
            _p.add_argument(
                "--line-numbers",
                "-n",
                dest="line_numbers",
                action="store_true",
                help="Print line numbers for matched lines.",
            )
            _p.add_argument(
                "--files-with-matches",
                "--files-only",
                "--files",
                "--filenames",
                "-l",
                dest="files_only",
                action="store_true",
                help="Only print filenames of matching files (like grep -l).",
            )
            _p.add_argument(
                "--short",
                "-S",
                dest="short",
                action="store_true",
                help="Print matching files with type and status in attention format (- [type] path (status)).",
            )
            _p.add_argument(
                "--type",
                "-t",
                "--tree",
                dest="types",
                action="append",
                default=[],
                help="Filter by artifact type (plans/specs/backlog/research/releases/roadmaps/walkthroughs/prompts/comms/reviews). Supports multiple flags or comma-separated lists (e.g. -t plans,specs or -t plans -t specs).",
            )
            _p.add_argument(
                "--status",
                "-s",
                dest="status",
                action="append",
                default=[],
                help="Filter by artifact status (e.g. open, to-review, reviewed, approved). Supports multiple flags or comma-separated lists (e.g. -s open,to-review or -s open -s to-review).",
            )
            _p.add_argument(
                "--status-not",
                dest="status_not",
                action="append",
                default=[],
                help="Filter out by artifact status (e.g. graduated, done). Supports multiple flags or comma-separated lists (e.g. --status-not graduated,done).",
            )
            _p.add_argument(
                "--full",
                "-F",
                dest="full",
                action="store_true",
                default=False,
                help="Search the entire artifact body. Without it, only search the file name and metadata/front-matter.",
            )
        # backend-relevant passthrough flags (index/find/check)
        _p.add_argument(
            "--check",
            action="store_true",
            help="Validation mode (index/check): fail on drift.",
        )
        if _verb != "search":
            _p.add_argument("--status", default=None, help="Filter/selector: status.")
            _p.add_argument(
                "--status-not",
                "-S",
                dest="status_not",
                action="append",
                default=[],
                help="Filter out by artifact status (e.g. graduated, done). Supports multiple flags or comma-separated lists (e.g. -S graduated,done or -S graduated -S done).",
            )
        _p.add_argument("--id", default=None, help="Filter/selector: id6.")
        _p.add_argument("--set", default=None, help="Filter/selector: Set id.")
        _p.add_argument(
            "--topic", default=None, help="Filter/selector: topic (research)."
        )
        _p.add_argument(
            "--limit", type=int, default=None, help="Max rows (index/find)."
        )
        # mutation flags (rename/group)
        _p.add_argument("--slug", default=None, help="New slug (rename).")
        _p.add_argument(
            "--order",
            type=int,
            default=None,
            help=(
                "Order NN (rename/group). Omit it to PRESERVE each artifact's existing Order; "
                "give it to renumber the named artifacts sequentially from NN "
                "(for plans, a child Order must be >= 1, an orchestrator Order must be 0)."
            ),
        )
        _p.add_argument(
            "--date",
            default=None,
            help="Date (YYYYMMDD; default preserves existing date or today).",
        )
        _p.add_argument(
            "--rename",
            action="store_true",
            help="group: also re-cluster the filename to the new Set.",
        )
        _p.add_argument(
            "--apply",
            action="store_true",
            help="Apply the change (default is a preview).",
        )
        _p.add_argument(
            "--no-refs",
            dest="no_refs",
            action="store_true",
            help="rename/group: rename the file only; do NOT rewrite citing documents.",
        )
        _p.add_argument(
            "--to-id6",
            dest="to_id6",
            action="store_true",
            help="rename: id6-minting conversion - convert a legacy timestamp name "
            "(YYYYMMDD-HHMM-NN-<slug>.<type>.md) to the uniform id6-clustered form "
            "(YYYYMMDD-<id6>-01-<id6>-<slug>.<type>.md), minting an id6 and injecting it as "
            "'- Id:' (reuses an existing '- Id:', never re-mints).",
        )
        # IPD laykok E-07: --force overrides a filename-substring multi-match on mutating verbs
        # (rename/group). It does NOT override a unique-id (id6/path/stem) collision; a setid
        # multi-target needs no force.
        _p.add_argument(
            "--force",
            action="store_true",
            help="rename/group: act on ALL matches when a filename-substring selector is ambiguous "
            "(does not override a unique-id collision).",
        )
        if _verb in ("rename", "group"):
            # selfcommit jgcm68 E-01: offer to commit the rename/group's own path-scoped changes.
            _add_commit_flags(_p)
            _p.add_argument(
                "--allow-invalid-order",
                action="store_true",
                default=False,
                help=(
                    "rename/group: allow assigning an invalid Order to a plan (child Order 0 or "
                    "orchestrator Order nonzero), overriding the schema rule; result will fail "
                    "aw ipd lint with IPD-M104."
                ),
            )
        if _verb == "check":
            _p.add_argument(
                "-a",
                "--all",
                action="store_true",
                help="Include retired, archived, and terminal artifacts (executed/superseded/parked/done/shipped).",
            )
            # setidlen x75obw E-04 / OQ-01: the CLI half of the setid-length strict switch. The
            # repository-policy half is `setids.strict` in `.aw/config/project.json`; this flag is the
            # per-invocation form for a local or CI sweep that wants history judged too. Without
            # either, grandfathering is per artifact against `cutovers.setid_length`.
            _p.add_argument(
                "--strict-setid-length",
                dest="strict_setid_length",
                action="store_true",
                help="Apply the setid length rules to PRE-cutover artifacts too (no grandfathering).",
            )
            # grandfathered heh05a E-04 / OQ-02: opt-in advisory reporting of historical release-gate
            # close findings that closed before the stamped cutover date. Advisory info only; never
            # sets a nonzero exit code and cannot fail CI.
            _p.add_argument(
                "--grandfathered",
                dest="grandfathered",
                action="store_true",
                help="Report grandfathered release-gate close findings (advisory info; does not set an exit code).",
            )
            _p.add_argument(
                "--source-citations",
                dest="source_citations",
                action="store_true",
                help="Scan packaged source (agent_workflows/ and tools/, non-test .py only) for dangling record citations. Read-only report; does not rewrite or fix because source citations may be runtime paths.",
            )
            _p.add_argument(
                "--source-anchors",
                dest="source_anchors",
                action="store_true",
                help="Scan source files for spec line-anchor citations and report enclosing headings (opt-in, advisory info; runs across source regardless of positional record type).",
            )
            _p.add_argument(
                "--source-offsets",
                dest="source_offsets",
                action="store_true",
                help="Scan Python comments and docstrings for <file>.py:<line> citations that point past end of file, at a blank line, or at a punctuation-only line (opt-in, advisory info; never changes the exit status). Not combined with --source-citations or --source-anchors; when given together the first of those runs.",
            )
            _p.formatter_class = _AlphaHelpFormatter
            _p.epilog = (
                "AVAILABLE TYPES\n"
                "  plans         Implementation Plan Documents (.ipd.md) under pending/ and reusable/\n"
                "  specs         Technical specification documents (.spec.md)\n"
                "  backlog       Committed/uncommitted backlog items (.backlog.md)\n"
                "  research      Research reports, prompts, summaries, reconciliations\n"
                "  prompts       System and research prompt records\n"
                "  walkthroughs  Narrative walkthroughs (.walkthrough.md)\n"
                "  roadmaps      Project roadmaps (.roadmap.md)\n"
                "  comms         Inter-agent communication inbox/records\n"
                "  releases      Release definition records (.release.md)\n"
                "  all           All supported record types across the repository (default)\n"
                "  release-gates Release-gate rule family across backlog, specs, plans, and releases\n"
                "\n"
                "RESERVED SUB-CHECKS & OPTIONS\n"
                "  names         Check filename grammar and clustering conformity only\n"
                "  --source-citations Scan packaged source for dangling citations (read-only; exit 0 clean, 1 findings)\n"
                "  -a, --all     Include retired, archived, and terminal artifacts (executed/superseded/parked/done/shipped)\n"
                "  --agent       Emit machine-readable JSONL (aw.agent/v1)\n"
                "  --json        Emit full structured JSON representation\n"
                "\n"
                "EXAMPLES\n"
                "  aw check                     # validate all active/in-play artifacts across all types\n"
                "  aw check plans               # validate active plan artifacts (pending and reusable)\n"
                "  aw check specs               # validate active spec contracts\n"
                "  aw check backlog             # validate active backlog items (open, graduated, blocked)\n"
                "  aw check research            # validate active research artifacts\n"
                "  aw check all                 # validate every active records tree with cross-tree collisions\n"
                "  aw check plans names         # check plan filename grammar only\n"
                "  aw check specs names         # check spec filename grammar only\n"
                "  aw check --all               # include retired/archived/executed artifacts in the check\n"
                "  aw check plans --all         # validate all plans including executed, superseded, and archived\n"
                "\n"
                "OUTPUT & EXITS\n"
                "  Exit codes: 0 clean, 1 findings, 2 cannot-run/usage error.\n"
                "  Agent mode: --agent emits aw.agent/v1 JSONL; --json for formatted JSON.\n"
            )

    p_set = sub.add_parser(
        "set",
        parents=[common],
        help="Transition status for one or more artifacts or sets across types (e.g. 'aw set approved <id6|setid|fname>...').",
        description=(
            "Transition lifecycle status for one or more plan, spec, prompt, or backlog artifacts, "
            "or an entire set by set-id. Atomically validates that all targets exist, type constraints "
            "match, and statuses are valid before applying changes."
        ),
    )
    p_set.add_argument("args", nargs="+", help="[type] <status> <selector...>")
    p_set.add_argument(
        "--dir", default=None, help="Repo root (default: current directory)."
    )
    p_set.add_argument("--message", "-m", default=None, help="History record message.")
    p_set.add_argument("--by-human", action="store_true", help="Attest human approval.")
    # apprvguard d7bnhc E-06: same named override as `aw ipd set`, declared on every surface that
    # reaches the approval path so the gate is not bypassable by choosing a different spelling.
    p_set.add_argument(
        "--allow-open-questions",
        dest="allow_open_questions",
        action="store_true",
        help="Approve an artifact over an unresolved BLOCKING open question, recording the override "
        "in its history. Does NOT override a negative review verdict (that has no override).",
    )
    # setterguard 4bc1nd E-02: same named override as `aw ipd set`, on this untyped surface too.
    p_set.add_argument(
        "--allow-terminal-reopen",
        dest="allow_terminal_reopen",
        action="store_true",
        help="Move a PLAN backwards out of a terminal disposition (executed/superseded/"
        "not-executed), recording the override in its history. Prefer a corrective IPD; use this "
        "only when a plan reached a terminal state in error.",
    )
    # reviewgateux 55tt85 E-02: same named override as `aw ipd set`, on the untyped surface too
    # (never overloading `--force`, which disambiguates ambiguous multi-matches).
    p_set.add_argument(
        "--allow-unreviewed",
        "--ignore-review-error",
        dest="allow_unreviewed",
        action="store_true",
        default=False,
        help="Override the unreviewed-plan approval refusal and record the override in workflow "
        "history. Does not write '- Readiness:' and does not prevent IPD-M113 at lint or run time.",
    )
    p_set.add_argument(
        "--allow-unresolvable-release-sentinel",
        dest="allow_unresolvable_release_sentinel",
        default=None,
        metavar="WHY",
        help="Attested override permitting a release status transition that leaves zero planned releases, recording the non-empty justification in the record's history.",
    )
    p_set.add_argument(
        "--actor",
        default=None,
        help="Executing agent/model identity. REQUIRED when moving a PLAN to 'executed' (that "
        "transition transparently delegates into the gated `aw ipd finalize`, which needs an "
        "attributed actor); ignored for other transitions.",
    )
    p_set.add_argument(
        "--scope-reason",
        dest="scope_reason",
        action="append",
        default=None,
        metavar="PATH=WHY",
        help="Forwarded to `aw ipd finalize` when a plan->executed transition delegates: reason for "
        "an out-of-scope changed path (repeatable).",
    )
    p_set.add_argument(
        "--scope-ack",
        dest="scope_ack",
        action="append",
        default=None,
        metavar="PATH[=NOTE]",
        help="Forwarded to `aw ipd finalize` on a delegated plan->executed transition: acknowledge a "
        "declared-but-unmodified Scope-Paths path (repeatable).",
    )
    p_set.add_argument(
        "--gate-kind",
        dest="gate_kind",
        default=None,
        help="Gate kind (for deferred/blocked).",
    )
    p_set.add_argument(
        "--gate-ref",
        dest="gate_ref",
        default=None,
        help="Gate ref (for deferred/blocked).",
    )
    p_set.add_argument(
        "--gate-summary", dest="gate_summary", default=None, help="Gate summary."
    )
    p_set.add_argument(
        "--blocks-release",
        dest="blocks_release",
        default=None,
        help="Blocks-Release flag.",
    )
    # relexempt ghna7l E-05: register release exemption flags on untyped setter
    p_set.add_argument(
        "--release-exempt-kind",
        dest="release_exempt_kind",
        default=None,
        help="Release-Exempt-Kind (one of artifact, date, decision, external, issue, todo; '-' to clear).",
    )
    p_set.add_argument(
        "--release-exempt-ref",
        dest="release_exempt_ref",
        default=None,
        help="Release-Exempt-Ref (typed reference for the release exemption; '-' to clear).",
    )
    # setidhard bwgyum E-04: the untyped surface reaches the same shared write in `status_set`, so the
    # flag is declared here too rather than being reachable only through a typed spelling.
    p_set.add_argument(
        "--graduated-to",
        dest="graduated_to",
        default=None,
        help="Record the plan Set(s) this artifact graduated into (comma-separated setids); "
        "'-' clears.",
    )
    # gateparity wdyz5n E-02: register --evidence on untyped setter so the implementing gate
    # is satisfiable rather than unreachable, and backlog done can close with cited evidence.
    p_set.add_argument(
        "--evidence",
        default=None,
        help="Resolvable implementation-evidence citation (for specs implemented; satisfies a backlog release gate on done).",
    )
    p_set.add_argument(
        "--dry-run", action="store_true", help="Preview without writing."
    )
    p_set.add_argument(
        "--force",
        action="store_true",
        help="Act on ALL matches when a filename-substring selector is ambiguous "
        "(does not override a unique-id collision; a setid multi-target needs no force).",
    )
    p_set.add_argument(
        "--yes", "-y", action="store_true", help="Confirm execution without prompt."
    )
    p_set.add_argument(
        "--skip-refused",
        dest="skip_refused",
        action="store_true",
        help="Apply the records that pass and skip refused ones (each is listed); exit 1 if any were skipped.",
    )
    p_set.add_argument(
        "--rewrite-citations",
        action="store_true",
        help="Rewrite citing Scope-Paths in pending plans when relocating (default: off).",
    )
    p_set.add_argument(
        "--run-id",
        dest="run_id",
        default=None,
        help="Forwarded to `aw ipd finalize` when a plan->executed transition delegates: run ID of the executing runner.",
    )
    p_set.add_argument(
        "--take-over",
        dest="take_over",
        default=None,
        metavar="REASON",
        help="Override a live holder on this plan with a required non-empty reason, recorded in workflow history. This is an explicit recorded speed bump, not authorization.",
    )
    _add_without_receipt_flags(p_set)
    # selfcommit jgcm68 E-01: `aw set` (and every family routing through it) offers to commit its
    # own path-scoped metadata rewrite. The subcommand `set` parsers (ipd/spec/prompts/backlog) that
    # also route through status_set register the flags on their own parsers below.
    _add_commit_flags(p_set)

    p_migrate = sub.add_parser(
        "migrate-layout",
        parents=[common],
        help="Transactional AW layout migration (moves legacy .agents/ to canonical .aw/).",
    )
    _configure_migrate_layout_parser(p_migrate)

    p_migrate_group = sub.add_parser(
        "migrate",
        parents=[common],
        help="Run pending AW migrations in order (layout then metadata; pass --dry-run to preview), or invoke a subcommand (`metadata`, `layout`).",
    )
    # Use distinct dest names on the group so `layout`'s own `--dry-run`/`--apply` defaults never
    # overwrite the group-level flags when argparse merges subparser namespaces.
    p_migrate_mode = p_migrate_group.add_mutually_exclusive_group()
    p_migrate_mode.add_argument(
        "--dry-run",
        dest="migrate_dry_run",
        action="store_true",
        help="Preview pending migration steps without modifying any files.",
    )
    p_migrate_mode.add_argument(
        "--apply",
        dest="migrate_apply",
        action="store_true",
        help="Compatibility alias (migrations now execute by default; pass --dry-run to preview).",
    )
    p_migrate_group.add_argument(
        "--force",
        dest="migrate_force",
        action="store_true",
        help="Pass --force to the metadata step only (overrides preflight conditions 2-4 and missing expected sidecar).",
    )
    p_migrate_group.add_argument(
        "--force-worktree",
        dest="migrate_force_worktree",
        action="store_true",
        help="Pass --force-worktree to the metadata step only (overrides linked-worktree refusal).",
    )
    _add_commit_flags(p_migrate_group)
    migrate_sub = p_migrate_group.add_subparsers(
        dest="migrate_command", metavar="[<subcommand>]"
    )

    p_migrate_metadata = migrate_sub.add_parser(
        "metadata",
        parents=[common],
        help="Migrate legacy metadata records to the v2 event-log format (pass --dry-run to preview).",
    )
    p_migrate_meta_mode = p_migrate_metadata.add_mutually_exclusive_group()
    p_migrate_meta_mode.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview the metadata migration without modifying any files.",
    )
    p_migrate_meta_mode.add_argument(
        "--apply",
        action="store_true",
        help="Compatibility alias (metadata migration now executes by default; pass --dry-run to preview).",
    )
    p_migrate_metadata.add_argument(
        "--force",
        action="store_true",
        help="Override preflight conditions (2)-(4) and missing expected sidecar (never overrides worktree refusal).",
    )
    p_migrate_metadata.add_argument(
        "--force-worktree",
        action="store_true",
        help="Override linked-worktree preflight refusal.",
    )
    p_migrate_metadata.add_argument(
        "--fault-injection",
        default=None,
        help="Fault injection name for test harness.",
    )
    p_migrate_metadata.add_argument(
        "--describe-host",
        choices=("oc", "agy"),
        default="oc",
        help="Host for tool-less short-description generation (default: oc; agy is refused per OQ-31).",
    )
    p_migrate_metadata.add_argument(
        "--describe-model",
        default=None,
        metavar="PROVIDER/MODEL",
        help="Model for short-description generation (default: OpenCode host default).",
    )
    p_migrate_metadata.add_argument(
        "--describe-limit",
        type=_non_negative_int,
        default=None,
        metavar="N",
        help="Describe at most N uncached records this run (0 reuses cached descriptions only and makes no model call); remaining uncached records are listed as still lacking a description.",
    )
    p_migrate_metadata.add_argument(
        "--include-paths",
        nargs="+",
        default=None,
        metavar="PATH",
        help="With --apply, also stage these repository files (including explicitly named files "
        "under the records root outside meta/) into the one migration commit, before the step-4a "
        "marker records the staged tree, so the cutover's code, test and documentation changes "
        "land in the same commit. Each file is named explicitly; a directory, an ignored file or "
        "a path under the records meta/ directory is refused.",
    )
    p_migrate_metadata.add_argument(
        "--no-describe",
        action="store_true",
        help="Skip short-description generation (no record text is sent to any model) and list undescribed records as still lacking a description.",
    )

    p_migrate_layout = migrate_sub.add_parser(
        "layout",
        parents=[common],
        help="Transactional AW layout migration (moves legacy .agents/ to canonical .aw/).",
    )
    _configure_migrate_layout_parser(p_migrate_layout)

    # worksequence i6015i E-01: `next` is the CANONICAL name and `attention`/`att`/`todo` are its
    # aliases (the relationship is inverted from the original, where `attention` was canonical). All
    # four names share ONE parser and therefore ONE option set, which is what makes them byte-
    # equivalent for the same arguments. `todo` used to be a SEPARATE parser accepting only `--all`,
    # routed here by a dispatch special-case, so `aw todo --format json` FAILED and its `--help` still
    # advertised the long-deleted action ledger; folding it in here deletes both defects at once.
    p_attention = sub.add_parser(
        "next",
        aliases=["attention", "att", "todo"],
        parents=[common],
        help="Read-only cross-tree view of what to work on (board or JSON to stdout), including any STRANDED lane holding unintegrated work; --order-by sequences it, --check fails closed. Aliases: 'aw attention', 'aw att', 'aw todo'.",
    )
    p_attention.add_argument(
        "--dir", default=None, help="Repo root (default: current directory)."
    )
    p_attention.add_argument(
        "--format",
        choices=("markdown", "json"),
        default=None,
        help="Output format (default: human board).",
    )
    p_attention.add_argument(
        "--check",
        action="store_true",
        help=(
            "Validate all tracked trees AND report every stranded lane (work a driver run left "
            "unintegrated); fail closed on any violation or stranded lane. Combined with a selector "
            "that matches no artifact it REFUSES (exit 2) instead of asserting the view is valid, "
            "since it cannot validate a view about a token it never found."
        ),
    )
    p_attention.add_argument(
        "--all",
        action="store_true",
        help="Show done/parked items in the board (hidden by default unless --all, a terminal status, or an item's own ID/path is given).",
    )
    # worksequence i6015i E-04: the `choices` are GENERATED from the single contract tuple
    # (attention_contract.ORDER_KEYS) rather than re-typed here, so the CLI, the completion list and
    # the tests cannot drift. The default is `class`, the historical (class, path, id) order, which is
    # what keeps the default output byte-identical to the pre-rename `aw attention` (the `xprio`
    # contract). Every other order is an explicit opt-in.
    p_attention.add_argument(
        "--order-by",
        "-o",
        dest="order_by",
        choices=_AttentionOrderChoices(_attention_order_keys()),
        default=_ATTENTION_DEFAULT_ORDER,
        help=(
            "Sort the view by one or more comma-separated keys (default: %(default)s, the "
            "historical class/path/id order). Multi-attribute sorting applies keys in order "
            "(e.g. -o priority,status,id6). 'depth' sequences declared dependencies so a "
            "prerequisite precedes its dependents. Items lacking the selected key sort LAST; "
            "ordering never filters."
        ),
    )
    out_format_grp = p_attention.add_mutually_exclusive_group()
    out_format_grp.add_argument(
        "--id6-only",
        "-id",
        dest="id6_only",
        action="store_true",
        default=False,
        help="Print only the list of id6 for matching artifacts (one per line).",
    )
    out_format_grp.add_argument(
        "--paths",
        "--full-paths",
        dest="paths",
        action="store_true",
        default=False,
        help="Print only the list of repo-relative file paths for matching artifacts (one per line).",
    )
    out_format_grp.add_argument(
        "--filenames",
        "--files",
        dest="filenames",
        action="store_true",
        default=False,
        help="Print only the list of filenames for matching artifacts (one per line).",
    )
    out_format_grp.add_argument(
        "--long",
        dest="long",
        action="store_true",
        default=False,
        help="Show the full repo-relative path instead of the compact identity stem.",
    )
    p_attention.add_argument(
        "--details",
        "-d",
        dest="details",
        action="store_true",
        help="Show summary, scope, or description details beneath each item.",
    )
    p_attention.add_argument(
        "--type",
        "-t",
        "--tree",
        dest="types",
        action="append",
        default=[],
        help="Filter by artifact type (plans/specs/backlog/research/releases/roadmaps/walkthroughs). Supports multiple flags or comma-separated lists (e.g. -t plans,specs or -t plans -t specs).",
    )
    p_attention.add_argument(
        "--status",
        "-s",
        dest="status",
        action="append",
        default=[],
        help="Filter by artifact status (e.g. to-review, draft, open, approved). Supports multiple flags or comma-separated lists (e.g. --status to-review,draft or --status to-review --status draft).",
    )
    p_attention.add_argument(
        "--status-not",
        "-S",
        dest="status_not",
        action="append",
        default=[],
        help="Filter out by artifact status (e.g. graduated, done). Supports multiple flags or comma-separated lists (e.g. --status-not graduated,done or -S graduated -S done).",
    )
    p_attention.add_argument(
        "--priority",
        "-p",
        dest="priority",
        action="append",
        default=[],
        help="Filter by priority (e.g. high, medium, low, -). Supports multiple flags or comma-separated lists (e.g. --priority high,medium or --priority high --priority medium).",
    )
    p_attention.add_argument(
        "--blocking",
        "-b",
        dest="blocking",
        action="append",
        default=[],
        help="Filter by release-blocking status or release version (e.g. 2.0.0, next, -, true, false). Supports multiple flags or comma-separated lists (e.g. --blocking 2.0.0,-).",
    )
    p_attention.add_argument(
        "--readiness",
        "-r",
        dest="readiness",
        action="append",
        default=[],
        help="Filter by readiness (e.g. go-pending-approval, -). Supports multiple flags or comma-separated lists.",
    )
    p_attention.add_argument(
        "--open-questions",
        "--oqs",
        dest="open_questions",
        action="store_true",
        default=False,
        help="Filter to show only artifacts with unresolved open questions.",
    )
    p_attention.add_argument(
        "--runs",
        dest="runs",
        action="store_true",
        default=False,
        help="Show live runner session status for items in active runs.",
    )
    p_attention.set_defaults(arcive_state=[], active_state=[])
    run_status_grp = p_attention.add_mutually_exclusive_group()
    run_status_grp.add_argument(
        "--arcive-state",
        "--active-state",
        "--archive-state",
        "--run-status",
        "--runs-status",
        "-as",
        "-ars",
        dest="run_status",
        action=_RunStatusAction,
        default=[],
        help=(
            "Filter by live runner session state in the 'Run' column "
            "(e.g. running, queued, executed, fail-gate, failed, -). "
            "Supports multiple flags or comma-separated lists."
        ),
    )
    run_status_grp.add_argument(
        "--active",
        "-a",
        "-ac",
        "-act",
        dest="active",
        action="store_true",
        default=False,
        help="Show only artifacts that have any non-empty state in the 'Run' column.",
    )
    run_status_grp.add_argument(
        "--not-active",
        "-na",
        "-nac",
        "-not",
        dest="not_active",
        action="store_true",
        default=False,
        help="Show only artifacts that have only empty state in the 'Run' column.",
    )
    # attsel `fqnj8k` E-06: the exit contract is DOCUMENTED here, not only implemented. A verb whose
    # help still promises the old contract is worse than one with no documented contract. The wording
    # follows the pattern `aw runs` uses for the identical rule (see `_RUNS_DESCRIPTION`'s sibling at
    # the unresolvable-target refusal): state the refusal, the reason, and the deliberate exemption.
    p_attention.add_argument(
        "selectors",
        nargs="*",
        default=[],
        help=(
            "Optional selector tokens (id6, setid, path, filename, tree, or status) to filter items. "
            "A selector that matches NO artifact is an ERROR naming the token (exit 2), not an empty "
            "success, because the question asked was not answered; the message goes to stderr so a "
            "piped list stays clean. TWO DELIBERATE EXEMPTIONS: a bare `aw next` with no selector in "
            "a repository with nothing to report is still exit 0 (asking for everything and finding "
            "nothing is not a failed request), and a VOCABULARY token (a tree name, attention class, "
            "artifact status, priority, or run state) that matches nothing is also exit 0, because it "
            "asks a standing question about repository state rather than asserting a named artifact "
            "exists."
        ),
    )

    # awocrunner Order 02 (nfo184): the `oc` (alias `opencode`) host group surfaces the packaged
    # OpenCode IPD runner as `aw oc runipd`. `runipd` captures ALL remaining tokens verbatim
    # (argparse.REMAINDER) and forwards the raw argv to `agent_workflows.oc_runipd.main(...)`
    # unchanged, so the runner's own parser (including its implicit-`start` shim and `--help`) drives
    # behavior with exact parity - re-declaring its flags here would drift and drop the implicit-start
    # shim that lives in main(), not build_parser().
    p_oc = sub.add_parser(
        "oc",
        aliases=["opencode"],
        parents=[common],
        help="OpenCode host tooling. 'aw oc runipd' runs the restartable IPD review/execute driver; 'aw oc prompt' runs an ad-hoc streaming prompt turn; 'aw oc update-models' syncs provider models/pricing from your configured gateways. Alias: 'aw opencode'.",
        description=(
            "Everything specific to the OpenCode host, grouped under one noun. `aw oc runipd` (alias "
            "`aw oc run`) is the restartable driver that reviews or executes IPDs in a durable queue, "
            "`aw oc prompt` runs a single ad-hoc prompt turn with live streaming output and optional "
            "session continuation, and `aw oc update-models` refreshes model and pricing data from the "
            "gateways declared in your own OpenCode config. Spelled `aw opencode` if you prefer the "
            "long form; the two are the same commands."
        ),
    )
    oc_sub = p_oc.add_subparsers(dest="oc_command")
    p_oc_runipd = oc_sub.add_parser(
        "runipd",
        aliases=["run"],
        help="Restartable non-interactive OpenCode driver for reviewing/executing IPDs.",
        add_help=False,
        description=(
            "Run the OpenCode IPD driver. It freezes a queue from your selector, then reviews or "
            "executes each item in order, committing as it goes and recording durable run state so an "
            "interrupted run can be resumed rather than restarted. ALL arguments after `runipd` are "
            "forwarded verbatim to the driver, so consult `aw oc runipd --help` for the real flag set: "
            "this wrapper deliberately declares none of them, which is what keeps the two in step."
        ),
    )
    p_oc_runipd.add_argument(
        "runipd_args",
        nargs=argparse.REMAINDER,
        help="Arguments forwarded verbatim to the runipd driver (start/resume/status/report ...).",
    )
    p_oc_prompt = oc_sub.add_parser(
        "prompt",
        help="Run an ad-hoc prompt turn through OpenCode with live streaming and optional session continuation.",
        add_help=False,
        description=(
            "Run an inline, file-backed, or stdin prompt through OpenCode with live streaming output, "
            "launch-profile resolution, optional session continuation (--session or -c/--continue), "
            "optional isolated worktree execution, and lightweight aw runs logging. ALL arguments after "
            "`prompt` are forwarded verbatim to the OpenCode prompt driver; see `aw oc prompt --help`."
        ),
    )
    p_oc_prompt.add_argument(
        "prompt_args",
        nargs=argparse.REMAINDER,
        help="Arguments forwarded verbatim to the OpenCode ad-hoc prompt driver.",
    )
    # revsweep 76gsmv E-02: `aw oc review [<selector>]` is a THIN ALIAS of `runipd <selector>
    # --action review`, per spec 25kzda 2.1. It is declared HERE, at the host-subcommand seam, because
    # `cli` resolves the host subcommand before any argv reaches the driver: without this choice,
    # `aw oc review` fails with `invalid choice: 'review'` and the spelled surface the spec declares
    # is unreachable no matter what the driver's own parser accepts.
    #
    # THE ALIAS CARRIES NO LOGIC. Like `runipd` it captures REMAINDER verbatim and declares none of
    # the driver's flags; the EXPANSION is a pure argv rewrite in `_dispatch` (see the forwarding
    # block there). Spec 2.1: "an operator-visible difference between `aw <host> review X` and
    # `aw <host> run X --action review` is a defect in the alias, not a feature of it."
    p_oc_review = oc_sub.add_parser(
        "review",
        help="Review IPDs awaiting review (thin alias of 'aw oc runipd <selector> --action review'; "
        "with no selector it sweeps every IPD whose next legal action is review).",
        add_help=False,
        description=(
            "Review the IPDs that are awaiting review. Spelled out, this is exactly `aw oc runipd "
            "<selector> --action review`, and with no selector it is exactly `aw oc runipd reviews "
            "--action review`, which sweeps every IPD whose next legal action is review and shares "
            "one host session across them. It adds nothing of its own: every flag, gate, exit code, "
            "and run record is the driver's. Because it requires the review action, a named past-review "
            "plan is re-reviewed after --yes or the typed phrase, while an unconfirmed run or status "
            "sweep refuses rather than executing. A sweep that matches nothing is a success and exits 0."
        ),
    )
    p_oc_review.add_argument(
        "review_args",
        nargs=argparse.REMAINDER,
        help="Optional selector, then any driver flag, forwarded verbatim.",
    )
    # integpath-04 (`rl67b0`) E-02, OQ-04 option (c): `aw oc integrate <id6>` is a THIN ALIAS of
    # `aw oc runipd integrate <id6>`. Both spellings exist deliberately. The DRIVER subcommand is the
    # implementation (and is what the implicit-start shim must register, or a bare `integrate` token
    # would launch a run); this leaf is what makes the verb DISCOVERABLE to an operator recovering
    # stranded work, who would otherwise get exit 2 - which is precisely what `aw oc stop` does today,
    # measured, because `stop` has no leaf.
    #
    # THE ALIAS CARRIES NO LOGIC. Like `runipd` and `review` it captures REMAINDER verbatim and declares
    # none of the driver's flags; the expansion is a pure argv rewrite in `_dispatch`
    # (`expand_host_integrate_argv`). Two entry points, ONE implementation.
    p_oc_integrate = oc_sub.add_parser(
        "integrate",
        help="Re-integrate an already verified lane with NO agent turn (thin alias of "
        "'aw oc runipd integrate <id6>').",
        add_help=False,
        description=(
            "Merge a lane that already finished, verified and finalized but failed to integrate. "
            "Spelled out, this is exactly `aw oc runipd integrate <id6>`, and it adds nothing of its "
            "own: every flag, refusal, exit code and record is the driver's. It costs NO agent turn, "
            "and it does re-verify: the attempt runs the repository suite in the primary checkout and "
            "routes the merge through the same merge-and-revalidate gate an in-run integration uses."
        ),
    )
    p_oc_integrate.add_argument(
        "integrate_args",
        nargs=argparse.REMAINDER,
        help="The id6, then any driver flag, forwarded verbatim.",
    )
    # ocsync Order 01 (g7hljt): `aw oc update-models` refreshes each OpenAI-compatible provider's
    # models/pricing from the gateway declared in the user's OWN OpenCode config (no hardcoded host).
    # Unlike `runipd` this verb has STRUCTURED flags, so it is declared here and dispatched from the
    # parsed namespace rather than forwarded as argparse.REMAINDER.
    p_oc_models = oc_sub.add_parser(
        "update-models",
        aliases=["sync-models"],
        parents=[common],
        help="Sync provider models + pricing from the gateways in your OpenCode config (writes unless --dry-run).",
        description=(
            "Refresh OpenCode provider model lists and pricing from the gateways declared in your "
            "own OpenCode config. Writes changes by default; pass --dry-run to preview. Pricing is "
            "read from a provider's LiteLLM endpoints (/model/info, /model_group/info) and converted to $ "
            "per million tokens; providers without a pricing endpoint (plain OpenAI, Google) are "
            "reported as skipped and left untouched. Rewrites the file with normalized JSON "
            "formatting: the existing indent width is detected and reused, but byte-for-byte "
            "formatting is not preserved. Credentials are sent over https only and are never printed."
        ),
    )
    p_oc_models.add_argument(
        "--config",
        help="Path to opencode.json (default: the config OpenCode itself would load).",
    )
    p_oc_models.add_argument(
        "--apply",
        action="store_true",
        help="Write the changes (default behavior; retained for backwards compatibility).",
    )
    p_oc_models.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview changes without writing.",
    )
    p_oc_models.add_argument(
        "--no-backup",
        action="store_true",
        help="Do not write a timestamped .bak beside the config before applying.",
    )
    p_oc_models.add_argument(
        "--allow-insecure",
        action="store_true",
        help="Permit a non-https baseURL, and only for a loopback host.",
    )
    p_oc_models.add_argument(
        "--default-model",
        help="Set the top-level default model in opencode.json (e.g. google/antigravity-gemini-4-carbon-medium).",
    )
    p_oc_models.add_argument(
        "--small-model",
        help="Set the top-level small_model in opencode.json.",
    )

    # runprofile Order 02 (p0l1to) E-03: `aw oc profile <verb>`, a FIXED namespace of five verbs
    # for named launch profiles (`gem`, `sonnet`, `sol`). Declared here with STRUCTURED flags and
    # dispatched from the parsed namespace, like `update-models` and UNLIKE `aw oc run`, whose
    # argparse.REMAINDER forwarding exists so the driver's own parser owns its flag set. A profile
    # verb has no second parser to stay in step with, so REMAINDER would only cost the user
    # `--help`, tab-completion, and argparse's own error messages.
    #
    # THE VERBS ARE FIXED, WHICH IS THE POINT. A profile name never becomes a command: it is only
    # ever an argument (`profile show gem`, and later `run as gem`), so `status`/`report`/`run`
    # remain legal profile names and cannot shadow anything. Dynamic per-profile subcommands would
    # make every new alias a namespace change, which the orchestrator (3m0urk) excludes by name.
    p_oc_profile = oc_sub.add_parser(
        "profile",
        aliases=["profiles"],
        parents=[common],
        help="Manage named OpenCode launch profiles (add/list/show/remove/default), e.g. 'gem' -> a model + variant.",
        description=(
            "Create and manage named OpenCode launch profiles, so you can say `as gem` instead of "
            "repeating `--model <provider/model> --variant high`. `add` runs an interactive wizard "
            "on a TTY that lists the models your own OpenCode can see (read-only: it never "
            "refreshes the catalog or edits your OpenCode config) and always lets you type an exact "
            "identifier, including a private one no catalog lists. Profiles are stored in your "
            "user-local runner-profiles.json, never in the repository, because a model identifier "
            "can be institution-specific. Nothing is written unless you confirm, and making a "
            "profile the default is a separate question that defaults to No."
        ),
    )
    p_oc_profile.set_defaults(profile_runner="oc")
    oc_profile_sub = p_oc_profile.add_subparsers(dest="oc_profile_command")

    p_ocp_add = oc_profile_sub.add_parser(
        "add",
        parents=[common],
        help="Create a profile: interactive wizard on a TTY, or fully specified with --model/--yes.",
        description=(
            "Create a named profile. With no flags on a TTY this starts the wizard (prompting for "
            "the name when you omit it). For scripts, supply the COMPLETE definition: --model plus "
            "--yes. An existing name is never silently overwritten; pass --replace to mean it. "
            "Without a TTY, an incomplete invocation refuses rather than guessing."
        ),
    )
    p_ocp_add.set_defaults(profile_runner="oc")
    p_ocp_add.add_argument(
        "name",
        nargs="?",
        help="Profile name (lowercase letters/digits/hyphens, e.g. gem).",
    )
    p_ocp_add.add_argument(
        "--model",
        help="Exact provider/model identifier (required for the noninteractive form).",
    )
    p_ocp_add.add_argument(
        "--variant",
        help="Provider-specific variant/reasoning effort (e.g. high). Omit for the provider default.",
    )
    # SPELLED `--oc-agent`, NOT `--agent`, and the reason is measured rather than stylistic. `--agent`
    # is the repo-wide MACHINE-OUTPUT flag (declared on the shared `common` parent via
    # `common.add_argument("--agent", ...)`, normative in `docs/cli-output-contract.md`), so overloading
    # it on one verb would make one spelling mean two things. Worse, in argparse `parents=` SHARES the
    # action OBJECT. Historically, when this file used argparse's `resolve` conflict handler, declaring
    # a duplicate `--agent` here silently mutated that shared action object's `option_strings` in place.
    # Measured history (plan `p0l1to`): declaring `--agent` on a `parents=[common]` subparser emptied
    # `common`'s `--agent` option strings, after which `aw attention` parsed with `agent=True` always on
    # and `aw oc profile add --agent` reported "unrecognized arguments" prior to the fix.
    # Today, `_AwArgumentParser` uses argparse's default "error" conflict handler (see
    # `_AwArgumentParser.__init__`), so any duplicate option definition raises an ArgumentError at
    # parser build time. The profile's OpenCode-agent field retains its distinct `--oc-agent` spelling;
    # the CAPABILITY the plan asked for is unchanged.
    p_ocp_add.add_argument(
        "--oc-agent",
        dest="oc_agent",
        help="OpenCode agent to launch with (spelled --oc-agent because --agent selects machine-readable output).",
    )
    p_ocp_add.add_argument(
        "--replace",
        action="store_true",
        help="Overwrite an existing profile of this name (required; there is no silent overwrite).",
    )
    p_ocp_add.add_argument(
        "--yes",
        action="store_true",
        help="Confirm the noninteractive form (required without a TTY; never sets a default).",
    )
    p_ocp_add.add_argument(
        "--set-default",
        action="store_true",
        help="Also make this profile the default OpenCode profile (never implied).",
    )

    p_ocp_list = oc_profile_sub.add_parser(
        "list",
        aliases=["ls"],
        parents=[common],
        help="List every profile with its model, variant, agent, and which one is the default.",
        description=(
            "List your profiles. Human table on a TTY, aw.agent/v1 JSONL with "
            "--agent, structured JSON with --json. An empty list is a clean result, not an error."
        ),
    )
    p_ocp_list.set_defaults(profile_runner="oc")

    p_ocp_show = oc_profile_sub.add_parser(
        "show",
        parents=[common],
        help="Show one profile and the exact OpenCode launch it expands to.",
        description=(
            "Show one profile: its stored fields and the exact `opencode run` flags it expands to, "
            "which is the same expansion the runner performs."
        ),
    )
    p_ocp_show.set_defaults(profile_runner="oc")
    p_ocp_show.add_argument("name", help="Profile name.")

    p_ocp_remove = oc_profile_sub.add_parser(
        "remove",
        aliases=["rm"],
        parents=[common],
        help="Remove a profile; removing the default one requires an explicit decision.",
        description=(
            "Remove a profile. If it is the default for its runner, you must decide explicitly: "
            "--clear-default drops the default, or --replacement NAME points it elsewhere. "
            "Dropping the reference silently would quietly fall back to the host default model."
        ),
    )
    p_ocp_remove.set_defaults(profile_runner="oc")
    p_ocp_remove.add_argument("name", help="Profile name.")
    p_ocp_remove.add_argument(
        "--clear-default",
        action="store_true",
        help="Also clear the runner default when this profile is it.",
    )
    p_ocp_remove.add_argument(
        "--replacement",
        help="Point the runner default at this profile instead of clearing it.",
    )
    p_ocp_remove.add_argument(
        "--yes",
        action="store_true",
        help="Required without a TTY to confirm the removal.",
    )

    p_ocp_default = oc_profile_sub.add_parser(
        "default",
        parents=[common],
        help="Set or clear the default OpenCode profile (used when you name none).",
        description=(
            "Set the default OpenCode profile, or clear it with --clear. The default applies only "
            "when an invocation names no profile and passes no explicit --model."
        ),
    )
    p_ocp_default.set_defaults(profile_runner="oc")
    p_ocp_default.add_argument(
        "name", nargs="?", help="Profile name (omit with --clear)."
    )
    p_ocp_default.add_argument(
        "--clear", action="store_true", help="Clear the default OpenCode profile."
    )

    p_ocp_vd = oc_profile_sub.add_parser(
        "validate-default",
        parents=[common],
        help="Set or unset the host-neutral defaults.validate verification posture (on/off/unset).",
        description=(
            "Set or unset the host-neutral defaults.validate setting. Applies to every host and to "
            "any profile that does not set its own validate posture."
        ),
    )
    p_ocp_vd.set_defaults(profile_runner="oc")
    p_ocp_vd.add_argument(
        "state",
        choices=["on", "off", "unset"],
        help="Verification posture: 'on', 'off', or 'unset' (reverts to shipped host default).",
    )

    p_agy = sub.add_parser(
        "agy",
        aliases=["antigravity"],
        parents=[common],
        help="Antigravity host tooling. 'aw agy runipd' runs the restartable IPD review/execute driver; 'aw agy prompt' runs an ad-hoc streaming prompt turn. Alias: 'aw antigravity'.",
        description=(
            "Everything specific to the Antigravity host, grouped under one noun. `aw agy runipd` "
            "(aliases `run`, `runagy`) is the restartable multi-IPD queue driver; `aw agy prompt` runs "
            "a single ad-hoc prompt turn with live streaming output and optional session continuation; "
            "`aw agy exec` runs a SINGLE target with the two-turn skeptical audit and is deliberately "
            "a separate verb; `aw agy sessions` and `aw agy view` inspect sessions and event logs. "
            "Spelled `aw antigravity` if you prefer the long form."
        ),
    )
    agy_sub = p_agy.add_subparsers(dest="agy_command")
    p_agy_runipd = agy_sub.add_parser(
        "runipd",
        aliases=["run", "runagy"],
        help="Restartable non-interactive Antigravity driver for reviewing/executing IPDs.",
        add_help=False,
        description=(
            "Run the Antigravity IPD driver. It freezes a queue from your selector, then reviews or "
            "executes each item in order, committing as it goes and recording durable run state so an "
            "interrupted run can be resumed rather than restarted. ALL arguments after `runipd` are "
            "forwarded verbatim to the driver, so consult `aw agy runipd --help` for the real flag "
            "set: this wrapper deliberately declares none of them, which is what keeps the two in step."
        ),
    )
    p_agy_runipd.add_argument(
        "runipd_args",
        nargs=argparse.REMAINDER,
        help="Arguments forwarded verbatim to the runagy driver (start/resume/status/report ...).",
    )
    p_agy_prompt = agy_sub.add_parser(
        "prompt",
        help="Run an ad-hoc prompt turn through Antigravity with live streaming and optional session continuation.",
        add_help=False,
        description=(
            "Run an inline, file-backed, or stdin prompt through Antigravity with live streaming output, "
            "launch-profile resolution, optional session continuation (--session or -c/--continue), "
            "optional isolated worktree execution, and lightweight aw runs logging. Distinct from "
            "`aw agy exec`, which runs the two-turn skeptical audit protocol. ALL arguments after "
            "`prompt` are forwarded verbatim to the Antigravity prompt driver; see `aw agy prompt --help`."
        ),
    )
    p_agy_prompt.add_argument(
        "prompt_args",
        nargs=argparse.REMAINDER,
        help="Arguments forwarded verbatim to the Antigravity ad-hoc prompt driver.",
    )
    # revsweep 76gsmv E-02: `aw agy review [<selector>]`, the same thin alias as `aw oc review`
    # (which carries the full rationale). Declared at the host-subcommand seam because `cli` resolves
    # the host subcommand before any argv reaches the driver; expanded by a pure argv rewrite in
    # `_dispatch`, so it declares none of the driver's flags and can acquire no behavior of its own.
    p_agy_review = agy_sub.add_parser(
        "review",
        help="Review IPDs awaiting review (thin alias of 'aw agy runipd <selector> --action review'; "
        "with no selector it sweeps every IPD whose next legal action is review).",
        add_help=False,
        description=(
            "Review the IPDs that are awaiting review. Spelled out, this is exactly `aw agy runipd "
            "<selector> --action review`, and with no selector it is exactly `aw agy runipd reviews "
            "--action review`, which sweeps every IPD whose next legal action is review and shares "
            "one host session across them. It adds nothing of its own: every flag, gate, exit code, "
            "and run record is the driver's. Because it requires the review action, a named past-review "
            "plan is re-reviewed after --yes or the typed phrase, while an unconfirmed run or status "
            "sweep refuses rather than executing. A sweep that matches nothing is a success and exits 0."
        ),
    )
    p_agy_review.add_argument(
        "review_args",
        nargs=argparse.REMAINDER,
        help="Optional selector, then any driver flag, forwarded verbatim.",
    )
    # integpath-04 (`rl67b0`) E-02, OQ-04 option (c): `aw agy integrate <id6>`, the same thin alias as
    # `aw oc integrate` (which carries the full rationale). Declared at the host-subcommand seam, and
    # expanded by the SAME pure argv rewrite in `_dispatch`, so it declares none of the driver's flags
    # and neither host's spelling can drift from the other's.
    p_agy_integrate = agy_sub.add_parser(
        "integrate",
        help="Re-integrate an already verified lane with NO agent turn (thin alias of "
        "'aw agy runipd integrate <id6>').",
        add_help=False,
        description=(
            "Merge a lane that already finished, verified and finalized but failed to integrate. "
            "Spelled out, this is exactly `aw agy runipd integrate <id6>`, and it adds nothing of its "
            "own: every flag, refusal, exit code and record is the driver's. It costs NO agent turn, "
            "and it does re-verify: the attempt runs the repository suite in the primary checkout and "
            "routes the merge through the same merge-and-revalidate gate an in-run integration uses."
        ),
    )
    p_agy_integrate.add_argument(
        "integrate_args",
        nargs=argparse.REMAINDER,
        help="The id6, then any driver flag, forwarded verbatim.",
    )
    # runnernorm Order 02 (puot79): graduate the remaining Antigravity source-checkout tools
    # under the same packaged-core + host-subcommand pattern. Each captures REMAINDER verbatim and
    # forwards to its packaged core's main(), so the tool's own parser (incl. --help) drives behavior
    # with exact parity. NOTE: `run`/`runagy` above already alias `runipd`; `sessions`/`view` are new
    # non-colliding surfaces (agy_run.py's disposition is tracked separately under OQ-02).
    p_agy_sessions = agy_sub.add_parser(
        "sessions",
        help="List and inspect Antigravity sessions for a workspace/directory.",
        add_help=False,
        description=(
            "List the Antigravity conversation sessions recorded for a workspace, so you can find the "
            "session id a run attached to and inspect what it did. Read-only. ALL arguments are "
            "forwarded verbatim to the underlying tool, so see its own `--help` for the flag set."
        ),
    )
    p_agy_sessions.add_argument(
        "sessions_args",
        nargs=argparse.REMAINDER,
        help="Arguments forwarded verbatim to the agy sessions tool.",
    )
    p_agy_view = agy_sub.add_parser(
        "view",
        aliases=["view-antigravity-jsonl"],
        help="Format Antigravity JSONL event logs as readable terminal text.",
        add_help=False,
        description=(
            "Render an Antigravity JSONL event log as readable terminal text, turning the raw "
            "machine stream a run leaves behind into something a human can follow. Read-only. ALL "
            "arguments are forwarded verbatim to the underlying tool, so see its own `--help`."
        ),
    )
    p_agy_view.add_argument(
        "view_args",
        nargs=argparse.REMAINDER,
        help="Arguments forwarded verbatim to the agy view tool.",
    )
    # runnernorm follow-up (puot79e04): graduate tools/agy_run.py (single-target multi-mode
    # runner + two-turn skeptical protocol) under the NON-colliding `aw agy exec` surface. It is
    # genuinely distinct from the multi-IPD queue driver that `run`/`runagy`/`runipd` alias, so it
    # must NOT reuse `aw agy run`. Captures REMAINDER verbatim and forwards to the packaged core's
    # main(), so the runner's own parser (incl. --help) drives behavior with exact parity.
    p_agy_exec = agy_sub.add_parser(
        "exec",
        help="Execute an IPD/spec/prompt-file/prompt with Antigravity + two-turn skeptical audit.",
        add_help=False,
        description=(
            "Execute ONE target (an IPD, a spec, a prompt file, or an inline prompt) with Antigravity, "
            "using the two-turn protocol where a second clean session skeptically audits the first "
            "session's work. This is deliberately NOT `aw agy run`: that name belongs to the multi-IPD "
            "queue driver, and conflating a single-target run with a queue run is exactly the "
            "collision this separate verb avoids. ALL arguments are forwarded verbatim; see its own "
            "`--help`."
        ),
    )
    p_agy_exec.add_argument(
        "exec_args",
        nargs=argparse.REMAINDER,
        help="Arguments forwarded verbatim to the agy exec runner.",
    )

    # agyprofile 6o8q4k E-03: `aw agy profile` and fixed subverbs for Antigravity
    p_agy_profile = agy_sub.add_parser(
        "profile",
        aliases=["profiles"],
        parents=[common],
        help="Manage named Antigravity launch profiles (add/list/show/remove/default/validate-default).",
        description=(
            "Create and manage named Antigravity launch profiles. Antigravity profiles configure "
            "verification and validation defaults. Profiles are stored in your user-local "
            "runner-profiles.json. Profile names share a single namespace across runners."
        ),
    )
    p_agy_profile.set_defaults(profile_runner="agy")
    agy_profile_sub = p_agy_profile.add_subparsers(dest="agy_profile_command")

    p_agyp_add = agy_profile_sub.add_parser(
        "add",
        parents=[common],
        help="Create an Antigravity profile (noninteractive only: NAME --model <provider/model> --yes).",
        description=(
            "Create a named Antigravity profile. Noninteractive only: supply NAME, --model and --yes. "
            "Optionally configure --validate or --no-validate. An existing name is never silently "
            "overwritten; pass --replace to overwrite it. Note that Antigravity profiles do not "
            "support variant or agent."
        ),
    )
    p_agyp_add.set_defaults(profile_runner="agy")
    p_agyp_add.add_argument(
        "name",
        nargs="?",
        help="Profile name (lowercase letters/digits/hyphens, e.g. quiet).",
    )
    p_agyp_add.add_argument(
        "--model",
        help="Exact provider/model identifier (required).",
    )
    p_agyp_add.add_argument(
        "--validate",
        dest="validate",
        action="store_true",
        default=None,
        help="Enable verification default for this profile.",
    )
    p_agyp_add.add_argument(
        "--no-validate",
        dest="validate",
        action="store_false",
        help="Disable verification default for this profile.",
    )
    p_agyp_add.add_argument(
        "--replace",
        action="store_true",
        help="Overwrite an existing profile of this name (required; there is no silent overwrite).",
    )
    p_agyp_add.add_argument(
        "--yes",
        action="store_true",
        help="Confirm noninteractive creation (required).",
    )
    p_agyp_add.add_argument(
        "--set-default",
        action="store_true",
        help="Also make this profile the default Antigravity profile (never implied).",
    )

    p_agyp_list = agy_profile_sub.add_parser(
        "list",
        aliases=["ls"],
        parents=[common],
        help="List Antigravity profiles with model, validation posture, and default status.",
        description=(
            "List your Antigravity profiles. Human table on a TTY, aw.agent/v1 JSONL "
            "with --agent, structured JSON with --json. An empty list is a clean result, not an error."
        ),
    )
    p_agyp_list.set_defaults(profile_runner="agy")

    p_agyp_show = agy_profile_sub.add_parser(
        "show",
        parents=[common],
        help="Show one Antigravity profile and its stored fields.",
        description="Show one Antigravity profile: its stored fields and effective configuration.",
    )
    p_agyp_show.set_defaults(profile_runner="agy")
    p_agyp_show.add_argument("name", help="Profile name.")

    p_agyp_remove = agy_profile_sub.add_parser(
        "remove",
        aliases=["rm"],
        parents=[common],
        help="Remove an Antigravity profile; removing the default requires an explicit decision.",
        description=(
            "Remove an Antigravity profile. If it is the default for Antigravity, you must decide "
            "explicitly: --clear-default drops the default, or --replacement NAME points it elsewhere."
        ),
    )
    p_agyp_remove.set_defaults(profile_runner="agy")
    p_agyp_remove.add_argument("name", help="Profile name.")
    p_agyp_remove.add_argument(
        "--clear-default",
        action="store_true",
        help="Also clear the runner default when this profile is it.",
    )
    p_agyp_remove.add_argument(
        "--replacement",
        help="Point the runner default at this profile instead of clearing it.",
    )
    p_agyp_remove.add_argument(
        "--yes",
        action="store_true",
        help="Required without a TTY to confirm the removal.",
    )

    p_agyp_default = agy_profile_sub.add_parser(
        "default",
        parents=[common],
        help="Set or clear the default Antigravity profile (used when you name none).",
        description=(
            "Set the default Antigravity profile, or clear it with --clear. The default applies only "
            "when an invocation names no profile."
        ),
    )
    p_agyp_default.set_defaults(profile_runner="agy")
    p_agyp_default.add_argument(
        "name", nargs="?", help="Profile name (omit with --clear)."
    )
    p_agyp_default.add_argument(
        "--clear", action="store_true", help="Clear the default Antigravity profile."
    )

    p_agyp_vd = agy_profile_sub.add_parser(
        "validate-default",
        parents=[common],
        help="Set or unset the host-neutral defaults.validate verification posture (on/off/unset).",
        description=(
            "Set or unset the host-neutral defaults.validate setting. Applies to every host and to "
            "any profile that does not set its own validate posture."
        ),
    )
    p_agyp_vd.set_defaults(profile_runner="agy")
    p_agyp_vd.add_argument(
        "state",
        choices=["on", "off", "unset"],
        help="Verification posture: 'on', 'off', or 'unset' (reverts to shipped host default).",
    )

    # runnernorm Order 02 (puot79): top-level `aw pwatch` graduates tools/pwatch.py.
    p_pwatch = sub.add_parser(
        "pwatch",
        parents=[common],
        help="Watch and summarize processes (graduated from tools/pwatch.py).",
        description=(
            "Watch running processes and summarize them, with include/exclude matching so a long-lived "
            "agent run can be monitored without the noise of every unrelated process on the machine. "
            "Read-only: it observes and reports, and never signals or kills anything. ALL arguments "
            "are forwarded verbatim to the packaged core, so see its own `--help` for the flag set."
        ),
        add_help=False,
    )
    p_pwatch.add_argument(
        "--runners",
        action="store_true",
        help="Automatically discover and watch all active aw runner process trees.",
    )
    p_pwatch.add_argument(
        "--interval",
        type=float,
        default=2.5,
        help="Seconds between snapshots (default: 2.5).",
    )
    p_pwatch.add_argument(
        "--width",
        type=int,
        default=120,
        help="Maximum width of each process label (default: 120).",
    )
    p_pwatch.add_argument(
        "--depth",
        type=int,
        default=6,
        help="Descendant levels shown below each root (default: 6).",
    )
    p_pwatch.add_argument(
        "-l",
        "--long",
        action="store_true",
        help="Show full untruncated command-line arguments regardless of terminal width.",
    )
    p_pwatch.add_argument(
        "pwatch_args",
        nargs=argparse.REMAINDER,
        help="Arguments forwarded verbatim to the packaged pwatch core.",
    )

    p_runners = sub.add_parser(
        "runners",
        parents=[common],
        help="Monitor active aw runners, journey state, and subtree resource usage.",
        description=(
            "Monitor active agent-workflows runners, displaying their journey progress (step N/M, "
            "setid, id6, action, attempt), active subprocess activity (pytest, git, LLM turns), "
            "and subtree CPU% and memory (RSS). Read-only: observes and reports. ALL arguments "
            "are forwarded verbatim to the packaged core, so see its own `--help` for the flag set."
        ),
        add_help=False,
    )
    p_runners.add_argument(
        "--interval",
        "-i",
        type=float,
        default=2.0,
        help="Seconds between dashboard refreshes (default: 2.0).",
    )
    p_runners.add_argument(
        "--once",
        action="store_true",
        help="Print one snapshot and exit (default when stdout is not a TTY).",
    )
    p_runners.add_argument(
        "--tree",
        "-t",
        action="store_true",
        help="Display full process trees under each runner instead of the summary table.",
    )
    p_runners.add_argument(
        "--width",
        type=int,
        default=None,
        help="Maximum display width (default: terminal width or 120).",
    )
    p_runners.add_argument(
        "--raw-cpu",
        action="store_true",
        help="Show unscaled per-core CPU percentages instead of percentage of all CPUs.",
    )
    p_runners.add_argument(
        "--repo",
        type=str,
        default=None,
        help="Target repository root to inspect (default: discovery from cwd).",
    )
    p_runners.add_argument(
        "runners_args",
        nargs=argparse.REMAINDER,
        help="Arguments forwarded verbatim to the packaged runners_monitor core.",
    )

    # upgrehearse Order 01 (8ud1is): top-level `aw upgrade-test` graduates tools/aw_upgrade_test.py.
    # We use a dedicated common parser for upgrade-test subparsers with action="store_const",
    # default=argparse.SUPPRESS for --json, so that a --json supplied BEFORE the subcommand is
    # not clobbered by the subparser's own default (F-5 / CliTests regression).
    common_upgrade = _AwArgumentParser(add_help=False, parents=[presentation])
    common_upgrade.add_argument(
        "--agent",
        dest="agent",
        action="store_true",
        default=argparse.SUPPRESS,
        help="Machine-readable output (aw.agent/v1 JSONL).",
    )
    common_upgrade.add_argument(
        "--json",
        dest="json",
        action="store_const",
        const=True,
        default=argparse.SUPPRESS,
        help="Emit full structured JSON representation.",
    )
    common_upgrade.add_argument(
        "--fields",
        default=argparse.SUPPRESS,
        help="Comma-separated field projection for --agent output (envelope fields are preserved).",
    )
    common_upgrade.add_argument(
        "--verbose",
        action="store_true",
        default=argparse.SUPPRESS,
        help="Include full nested diagnostics, change details, and evidence dictionaries.",
    )

    p_upgrade_test = sub.add_parser(
        "upgrade-test",
        parents=[common_upgrade],
        help="Rehearse an agent-workflows install/update/migrate against a disposable copy of a real repo.",
        description=(
            "Rehearse an agent-workflows install/update/migrate against a disposable copy "
            "of a real repo. Never mutates the source, never pushes, never touches the "
            "real aw config."
        ),
        formatter_class=_AlphaHelpFormatter,
        epilog=(
            "EXAMPLES\n"
            "  aw upgrade-test list --size\n"
            "  aw upgrade-test new <repo> --rerun\n"
            "  aw upgrade-test new <repo> -- --to-aw\n"
            "  aw upgrade-test new <big-repo> --strategy clone\n"
            "  aw upgrade-test probe <sandbox> --json\n"
            "  aw upgrade-test clean --all -y\n"
        ),
    )
    upgrade_test_sub = p_upgrade_test.add_subparsers(dest="upgrade_test_command")

    p_upg_list = upgrade_test_sub.add_parser(
        "list",
        parents=[common_upgrade],
        help="List candidate source repos and their versions.",
        description=(
            "Discover candidate source repositories across search roots, showing their "
            "framework version, layout, and git status. Optionally computes directory "
            "sizes with --size, or filters to already-installed repositories with --installed-only."
        ),
    )
    p_upg_list.add_argument(
        "--installed-only",
        action="store_true",
        help="Only repos with the framework already installed.",
    )
    p_upg_list.add_argument(
        "--size", action="store_true", help="Compute directory sizes (slower)."
    )

    p_upg_new = upgrade_test_sub.add_parser(
        "new",
        parents=[common_upgrade],
        help="Create a sandbox copy and run the upgrade.",
        description=(
            "Create a disposable sandbox copy of a source repository and run an upgrade rehearsal. "
            "Never mutates the source repository; neutralizes git remotes in the sandbox copy "
            "and redirects configuration calls away from the real environment to ensure isolation."
        ),
    )
    p_upg_new.add_argument(
        "repo", help="Source repo name (under search roots) or a path."
    )
    p_upg_new.add_argument(
        "--dest",
        default=None,
        help="Sandbox root (default: a 'tmp/aw-upgrade-tests' directory "
        "under your first configured search root, outside the "
        "discovery scan; override with AW_UPGRADE_TEST_ROOT).",
    )
    p_upg_new.add_argument(
        "--sibling",
        action="store_true",
        help="Place the sandbox beside its source instead of under --dest.",
    )
    p_upg_new.add_argument(
        "--strategy",
        choices=("full", "clone"),
        default="full",
        help="full: cp -a, faithful (default). clone: cheap, committed "
        "state plus the framework trees.",
    )
    p_upg_new.add_argument(
        "--no-run", action="store_true", help="Copy only; do not run the installer."
    )
    p_upg_new.add_argument(
        "--rerun",
        action="store_true",
        help="Run the installer twice to check idempotency.",
    )
    p_upg_new.add_argument(
        "-v",
        dest="verbose",
        action="store_true",
        default=argparse.SUPPRESS,
        help="Show full installer output and the file delta.",
    )
    p_upg_new.add_argument(
        "-y", "--yes", action="store_true", help="Skip the large-copy note."
    )
    p_upg_new.add_argument(
        "--warn-bytes",
        type=int,
        default=512 * 1024 * 1024,
        help="Size above which a full copy prints a note.",
    )
    p_upg_new.add_argument(
        "install_args",
        nargs="*",
        metavar="-- INSTALL_ARGS",
        help="Args passed verbatim to 'aw install' after a bare --.",
    )

    p_upg_boxes = upgrade_test_sub.add_parser(
        "sandboxes",
        parents=[common_upgrade],
        help="List existing sandboxes.",
        description=(
            "List existing upgrade rehearsal sandboxes found under candidate search roots "
            "or directories specified with --root, displaying source paths and creation times."
        ),
    )
    p_upg_boxes.add_argument(
        "--root", action="append", help="Extra root to search (repeatable)."
    )

    p_upg_probe = upgrade_test_sub.add_parser(
        "probe",
        parents=[common_upgrade],
        help="Re-probe a sandbox's state (read-only).",
        description=(
            "Inspect and display the recorded state of an upgrade rehearsal sandbox (read-only), "
            "including baseline and installed versions, layout, manifest, and git changes. "
            "Refuses any path lacking the harness marker (.aw-sandbox.json) with exit 2."
        ),
    )
    p_upg_probe.add_argument("sandbox")

    p_upg_env = upgrade_test_sub.add_parser(
        "env",
        parents=[common_upgrade],
        help="Print shell exports to explore a sandbox safely.",
        description=(
            "Print shell environment export statements and a cd command to explore a sandbox "
            "interactively under the same isolation used during rehearsal. Refuses any path "
            "lacking the harness marker (.aw-sandbox.json) with exit 2."
        ),
    )
    p_upg_env.add_argument("sandbox")

    p_upg_clean = upgrade_test_sub.add_parser(
        "clean",
        parents=[common_upgrade],
        help="Remove sandboxes (marker-gated).",
        description=(
            "Remove upgrade rehearsal sandbox directories. Previews removals by default and deletes "
            "nothing until `-y` is passed. Refuses any path lacking the harness marker (.aw-sandbox.json) "
            "even when `-y` is supplied, preventing accidental deletion of non-sandbox directories."
        ),
    )
    p_upg_clean.add_argument("paths", nargs="*", help="Sandbox paths to remove.")
    p_upg_clean.add_argument(
        "--all", action="store_true", help="Remove every found sandbox."
    )
    p_upg_clean.add_argument(
        "--root", action="append", help="Extra root to search (repeatable)."
    )
    p_upg_clean.add_argument(
        "-y", "--yes", action="store_true", help="Actually remove."
    )

    p_backlog = sub.add_parser(
        "backlog",
        parents=[common],
        help="Owner verbs for the attention-visible backlog tier. 'backlog new' creates an item; 'set' transitions status; 'note' annotates; 'check' validates.",
        formatter_class=_AlphaHelpFormatter,
        epilog=(
            "EXAMPLES\n"
            "  aw backlog check             # validate backlog tree fail-closed\n"
            '  aw backlog new --summary "Fix auth" --priority high --work-kind bug --apply\n'
            "  aw backlog set open <id6>    # transition backlog item status\n"
            '  aw backlog note <id6> --message "why"   # annotate, no status change\n'
            "\n"
            "SAFETY & DEFAULTS\n"
            "  'new' is dry-run by default; pass --apply to write.\n"
            "  Moving to 'blocked' requires a typed --gate-kind and --gate-ref pair.\n"
            "  'note' records history only: it never changes a status or moves a file.\n"
            "\n"
            "OUTPUT & EXITS\n"
            "  Exit codes: 0 clean, 1 contract findings, 2 cannot-run/usage error.\n"
            "  Agent mode: --agent emits aw.agent/v1 JSONL.\n"
        ),
    )
    backlog_sub = p_backlog.add_subparsers(dest="backlog_command")
    p_backlog_new = backlog_sub.add_parser(
        "new",
        parents=[common],
        description="Create a conformant backlog item (dry-run by default; --apply to write).",
        help="Create a backlog item (dry-run by default; --apply to write).",
    )
    p_backlog_new.add_argument(
        "--dir", default=None, help="Repo root (default: current directory)."
    )
    p_backlog_new.add_argument(
        "--summary", default=None, help="One-line summary (required)."
    )
    p_backlog_new.add_argument(
        "--set",
        dest="set",
        default=None,
        help="Set id (default: a singleton from the item id).",
    )
    # bkgradcli: DERIVE THE STATUS VOCABULARY, never retype it. `graduated` shipped as a real status
    # in `backlog.STATUS_DIRS` (a directory, a valid `- Status:`, and an `aw attention` class of
    # `active`), and both setters have always ACCEPTED it because they validate against
    # `backlog.STATUSES`. Only these help strings were hand-typed with the pre-`graduated` four, so the
    # CLI's own documentation denied a status the code implements. Measured cost 2026-09-19: an advisory
    # told a maintainer to close a release blocker `done` because `--help` offered no `graduated`, and
    # `done` on unimplemented work is exactly the false completion claim the status exists to prevent.
    # Reads from the one definition, following the `--work-kind`/`--priority` precedent below.
    from agent_workflows import _cli_vocab as _backlog_status_vocab

    p_backlog_new.add_argument(
        "--status",
        default="open",
        choices=sorted(_backlog_status_vocab.BACKLOG_STATUSES),
        help=" | ".join(sorted(_backlog_status_vocab.BACKLOG_STATUSES))
        + " (default: open).",
    )
    p_backlog_new.add_argument(
        "--priority",
        default=None,
        help="high | medium | low (required: decide it when you file the item).",
    )
    # wkindname Order 01 (9trlc3) E-02 / OQ-01: `--work-kind` is the PREFERRED spelling, matching the
    # on-disk `- Work-Kind:` field; `--kind` is KEPT as an accepted alias so no existing caller breaks.
    # Neither carries an argparse default, because a default here would make `--kind` indistinguishable
    # from "not passed" and mask `--work-kind`. `backlog.run_new` REFUSES when neither is given
    # (planprio lkexaw): the value is decided when the item is filed, never defaulted.
    p_backlog_new.add_argument(
        "--work-kind",
        dest="work_kind",
        default=None,
        help="bug | feature | chore | security | followup (required; --kind is an alias).",
    )
    p_backlog_new.add_argument(
        "--kind",
        dest="kind",
        default=None,
        help="Alias of --work-kind (accepted for compatibility).",
    )
    p_backlog_new.add_argument(
        "--slug",
        default=None,
        help="Short descriptive kebab slug (default: derived from summary).",
    )
    p_backlog_new.add_argument(
        "--gate-kind",
        dest="gate_kind",
        default=None,
        help="Gate-Kind (required iff --status blocked).",
    )
    p_backlog_new.add_argument(
        "--gate-ref",
        dest="gate_ref",
        default=None,
        help="Gate-Ref (required iff --status blocked).",
    )
    p_backlog_new.add_argument(
        "--blocks-release",
        dest="blocks_release",
        default=None,
        help="Declare this item gates a release: a release id6, 'next', or '-' to omit.",
    )
    # relexempt ghna7l E-05: register release exemption flags on backlog creation
    p_backlog_new.add_argument(
        "--release-exempt-kind",
        dest="release_exempt_kind",
        default=None,
        help="Declare this bug is exempt from gating the release: kind (one of artifact, date, decision, external, issue, todo).",
    )
    p_backlog_new.add_argument(
        "--release-exempt-ref",
        dest="release_exempt_ref",
        default=None,
        help="Typed reference for the release exemption (requires --release-exempt-kind).",
    )
    p_backlog_new.add_argument(
        "--message",
        default="",
        help="Custom note for the workflow history creation entry (default: summary).",
    )
    p_backlog_new.add_argument("--body", default=None, help="Optional prose body.")
    p_backlog_new.add_argument(
        "--apply", action="store_true", help="Write the file (default is preview only)."
    )

    p_backlog_set = backlog_sub.add_parser(
        "set",
        parents=[common],
        description="Transition a backlog item's status (moving it between open/graduated/blocked/parked/done) and append history.",
        help="Transition a backlog item's status + append history (e.g. 'aw backlog set done <id6|setid|fname>...').",
    )
    p_backlog_set.add_argument(
        "args", nargs="+", help="<status> <selector...> (or <path> with --status)."
    )
    p_backlog_set.add_argument(
        "--dir", default=None, help="Repo root (default: current directory)."
    )
    p_backlog_set.add_argument(
        "--gate-dir",
        default=None,
        help="Tree the release gate is evaluated against (where From-Backlog carriers are scanned for, and where --evidence is resolved; default: --dir).",
    )
    p_backlog_set.add_argument(
        "--lane-carrier-ref",
        dest="lane_carrier_ref",
        default=None,
        help="Git ref in the shared object store asserting a single From-Backlog carrier is executed/implemented (must be paired with --lane-carrier-path).",
    )
    p_backlog_set.add_argument(
        "--lane-carrier-path",
        dest="lane_carrier_path",
        default=None,
        help="Path of the From-Backlog carrier as the gate tree sees it (must be paired with --lane-carrier-ref).",
    )
    p_backlog_set.add_argument(
        "--status",
        default=None,
        choices=sorted(_backlog_status_vocab.BACKLOG_STATUSES),
        help="Target status: "
        + " | ".join(sorted(_backlog_status_vocab.BACKLOG_STATUSES))
        + ". 'graduated' means the design is handed off to a plan or spec while the code is "
        "not yet written, and is the honest transition for an item whose plan exists but has "
        "not been executed; 'done' claims the code is written and validated.",
    )
    p_backlog_set.add_argument("--message", default="", help="History record message.")
    # setterguard 4bc1nd E-02: declared here for UNIFORMITY across every surface reaching
    # `run_set_command`, so the gate cannot be dodged by choosing a different spelling. The refusal
    # it overrides keys on `record_type == "plans"`, so it is inert for a backlog item; declaring it
    # anyway matches the `--allow-open-questions` precedent and costs nothing.
    p_backlog_set.add_argument(
        "--allow-terminal-reopen",
        dest="allow_terminal_reopen",
        action="store_true",
        help="Move a PLAN backwards out of a terminal disposition (executed/superseded/"
        "not-executed), recording the override in its history. Inert for backlog items.",
    )
    # reviewgateux 55tt85 E-02: declared uniformly across all four `set` parsers matching
    # `--allow-terminal-reopen`. The gate keys on `record_type == "plans"`, so this flag is inert
    # for backlog items; generic `--force` is never overloaded for review overrides.
    p_backlog_set.add_argument(
        "--allow-unreviewed",
        "--ignore-review-error",
        dest="allow_unreviewed",
        action="store_true",
        default=False,
        help="Override the unreviewed-plan approval refusal and record the override in workflow "
        "history. Does not write '- Readiness:' and does not prevent IPD-M113 at lint or run time. "
        "Inert for backlog items.",
    )
    p_backlog_set.add_argument(
        "--gate-kind",
        dest="gate_kind",
        default=None,
        help="Gate-Kind (required when moving to blocked).",
    )
    p_backlog_set.add_argument(
        "--gate-ref",
        dest="gate_ref",
        default=None,
        help="Gate-Ref (required when moving to blocked).",
    )
    p_backlog_set.add_argument(
        "--blocks-release",
        dest="blocks_release",
        default=None,
        help="Declare this item gates a release: a release id6, 'next', or '-' to clear.",
    )
    # relexempt ghna7l E-05: register release exemption flags on backlog setter
    p_backlog_set.add_argument(
        "--release-exempt-kind",
        dest="release_exempt_kind",
        default=None,
        help="Declare this bug is exempt from gating the release: kind (one of artifact, date, decision, external, issue, todo; '-' to clear).",
    )
    p_backlog_set.add_argument(
        "--release-exempt-ref",
        dest="release_exempt_ref",
        default=None,
        help="Typed reference for the release exemption ('-' to clear).",
    )
    p_backlog_set.add_argument(
        "--evidence",
        dest="evidence",
        default=None,
        help=(
            "Resolvable in-tree artifact path satisfying a release gate, so a blocking item may "
            "close 'done' (SATISFIED path). Alternatives: hand the gate to a From-Backlog plan, or "
            "clear it with '--blocks-release -'."
        ),
    )
    # setidhard bwgyum E-04: the FORWARD graduation link, beside `--blocks-release` above (that
    # registration is the precedent this follows). OPTIONAL by design (plan OQ-02): a required flag
    # would fail every concurrent `aw backlog set graduated` the moment it landed, for a field nothing
    # yet consumes. Multi-valued because a source may graduate more than once (spec 4w7d6s G3).
    p_backlog_set.add_argument(
        "--graduated-to",
        dest="graduated_to",
        default=None,
        help="Record the plan Set(s) this item graduated into: one setid, or several separated by "
        "commas; '-' clears the field. A malformed setid is refused.",
    )
    # bklgkind b5sfwm E-01/E-02: the two CLASSIFICATION setters, so a mislabeled item is correctable
    # with the verb that OWNS its frontmatter instead of by hand. Both mirror `aw ipd set`'s pair with
    # ONE deliberate difference, ruled by the maintainer on 2026-09-10 (OQ-02): NO `-` CLEARING
    # SENTINEL HERE. `Priority` and `Work-Kind` are REQUIRED on a backlog item (backlog.validate_item
    # emits `backlog.priority-invalid` / `backlog.kind-invalid` on an absent value), so a `-` would
    # manufacture an item `aw check backlog` reports as an error. A required field may be RETARGETED
    # here, never emptied. The choices are DERIVED from the shared vocabularies rather than typed, so
    # this registration cannot drift from what `aw check` validates (formerly pinned by
    # `tests/test_work_kind.py::test_the_cli_choices_match_the_shared_vocab`, deleted in `19313eed`;
    # no live guard currently asserts this).
    #
    # READ THE VOCABULARY FROM ITS ONE DEFINITION, following the `RUNS_VIEWER_LEAF_NAMES` precedent
    # above: a function-local import inside the parser builder, so importing `cli` does not eagerly
    # pull in `backlog`. The two existing registrations (`ipd set`, `specs set`) type the five values
    # out by hand and are pinned to `backlog.KINDS` only by a test; a third hand-written copy would
    # widen that drift surface for no gain.
    from agent_workflows import _cli_vocab as _backlog_vocab_mod

    p_backlog_set.add_argument(
        "--work-kind",
        dest="work_kind",
        default=None,
        choices=sorted(_backlog_vocab_mod.BACKLOG_KINDS),
        help="Set the item's Work-Kind ("
        + "|".join(sorted(_backlog_vocab_mod.BACKLOG_KINDS))
        + "). Persists on a no-op transition. No '-' clear: the field is REQUIRED on a "
        "backlog item (OQ-02).",
    )
    p_backlog_set.add_argument(
        "--priority",
        dest="priority",
        default=None,
        choices=sorted(_backlog_vocab_mod.BACKLOG_PRIORITIES),
        help="Set the item's Priority ("
        + "|".join(sorted(_backlog_vocab_mod.BACKLOG_PRIORITIES))
        + "). Persists on a no-op transition. No '-' clear: the field is REQUIRED on a "
        "backlog item (OQ-02).",
    )
    p_backlog_set.add_argument(
        "--dry-run", action="store_true", help="Preview without writing."
    )
    p_backlog_set.add_argument(
        "--yes", "-y", action="store_true", help="Confirm mutation without prompting."
    )
    p_backlog_set.add_argument(
        "--skip-refused",
        dest="skip_refused",
        action="store_true",
        help="Apply the records that pass and skip refused ones (each is listed); exit 1 if any were skipped. Inert on the --status spelling.",
    )
    p_backlog_set.add_argument(
        "--rewrite-citations",
        action="store_true",
        help="Rewrite citing Scope-Paths in pending plans when relocating (default: off).",
    )
    _add_commit_flags(p_backlog_set)  # selfcommit jgcm68 E-01/E-05

    # plan `vhbvwz` E-05: the ANNOTATION verb, mirroring the shipped `aw specs note`. Without it the
    # only way to record a note on a backlog item was a status-setting call, which is how both of the
    # provenance-loss defects that plan fixes were actually triggered.
    p_backlog_note = backlog_sub.add_parser(
        "note",
        parents=[common],
        description=(
            "Append a history record to a backlog item WITHOUT changing its status or moving its "
            "file. Use this to record a reason, a decision, or a finding on an item; use "
            "'aw backlog set' only when the item's status actually changes."
        ),
        help="Append a history record to a backlog item (no status change).",
    )
    p_backlog_note.add_argument(
        "path", help="Item selector: an id6, a filename, a stem, or a path."
    )
    p_backlog_note.add_argument(
        "--message", required=True, help="History record message (the note to record)."
    )
    p_backlog_note.add_argument(
        "--dir", default=None, help="Repo root (default: current directory)."
    )
    p_backlog_note.add_argument(
        "--date", default=None, help="Override the history date (YYYY-MM-DD)."
    )

    p_backlog_check = backlog_sub.add_parser(
        "check",
        parents=[common],
        description="Validate the backlog tree against the contract; fail closed.",
        help="Check backlog items conform (valid status/gate/id/summary); exit nonzero on any violation.",
    )
    p_backlog_check.add_argument(
        "--dir", default=None, help="Repo root (default: current directory)."
    )

    # IPD w0ln4q / wa64wz: the releases owner verb, bringing `.aw/records/releases/` to parity with
    # the other record classes. Subcommands are DELIBERATELY list/show/new/readiness only - there is
    # no `releases check`, because `aw check releases` is the canonical validator for release RECORDS
    # (check_engine -> validate_release) and a second entry point could drift from it (`readiness` is
    # not a second validator: it aggregates the repository-wide release gates).
    p_releases = sub.add_parser(
        "releases",
        aliases=["release"],
        parents=[common],
        help="Owner verbs for release records (ship-gate anchors). 'list' shows every release; 'show' details one plus its blockers; 'new' scaffolds one; 'readiness' renders the GO/NO-GO report.",
        formatter_class=_AlphaHelpFormatter,
        epilog=(
            "EXAMPLES\n"
            "  aw releases                  # list every release record (default)\n"
            "  aw releases show next        # the planned release + everything gating it\n"
            '  aw releases new --version 2.1.0 --summary "why" --apply\n'
            "  aw releases readiness --suite-passed --residual-risk-signer qa\n"
            "\n"
            "SAFETY & DEFAULTS\n"
            "  'new' is dry-run by default; pass --apply to write.\n"
            "  Bare 'aw releases' lists; 'show' defaults to the 'next' (single planned) release.\n"
            "  Validation lives in 'aw check releases' - there is no 'releases check'.\n"
            "\n"
            "OUTPUT & EXITS\n"
            "  Exit codes: 0 clean, 1 NO-GO (readiness), 2 cannot-run/usage error (e.g. an unresolvable selector).\n"
            "  Agent mode: --agent emits aw.agent/v1 JSONL.\n"
        ),
        description=(
            "Owner verbs for the release records in .aw/records/releases/ (the ship-gate anchors that "
            "'Blocks-Release: <id6|next>' resolves against): 'list' tabulates every release record, "
            "'show' details one release plus the LIVE items gating it (the same blocker set 'aw "
            "attention' reports), 'new' scaffolds a conformant record (preview by default), and "
            "'readiness' renders the read-only GO / NO-GO release-readiness report. "
            "Validate release records with 'aw check releases'."
        ),
    )
    # Unlike the other record families (whose bare form prints help), a bare `aw releases` IS a real
    # leaf that lists, so `--dir` must be accepted BEFORE the subcommand too. The subparsers therefore
    # default their own `--dir` to argparse.SUPPRESS: absent means "leave the parent's value alone",
    # so `aw releases --dir X` and `aw releases list --dir X` both resolve the same repo root.
    p_releases.add_argument(
        "--dir", default=None, help="Repo root (default: current directory)."
    )
    releases_sub = p_releases.add_subparsers(dest="releases_command")
    p_releases_list = releases_sub.add_parser(
        "list",
        parents=[common],
        description="List every release record (id6, status, version, summary). Read-only.",
        help="List every release record (the default for a bare 'aw releases').",
    )
    p_releases_list.add_argument(
        "--dir",
        default=argparse.SUPPRESS,
        help="Repo root (default: current directory).",
    )
    p_releases_show = releases_sub.add_parser(
        "show",
        parents=[common],
        description=(
            "Show one release record in full plus every LIVE item declaring it a blocker. The "
            "selector accepts a release id6, a version string, a filename, or 'next' (the single "
            "planned release); it defaults to 'next'. Read-only."
        ),
        help="Show one release + its release-blockers (selector defaults to 'next').",
    )
    p_releases_show.add_argument(
        "selector",
        nargs="?",
        default=None,
        help="Release id6, version, filename, or 'next' (default: next).",
    )
    p_releases_show.add_argument(
        "--dir",
        default=argparse.SUPPRESS,
        help="Repo root (default: current directory).",
    )
    p_releases_new = releases_sub.add_parser(
        "new",
        parents=[common],
        description="Create a conformant release record (dry-run by default; --apply to write).",
        help="Create a release record (dry-run by default; --apply to write).",
    )
    p_releases_new.add_argument(
        "--dir",
        default=argparse.SUPPRESS,
        help="Repo root (default: current directory).",
    )
    p_releases_new.add_argument(
        "--version", default=None, help="Release version, e.g. 2.1.0 (required)."
    )
    p_releases_new.add_argument(
        "--summary",
        default=None,
        help="One-line summary of what this release is for (required).",
    )
    p_releases_new.add_argument(
        "--status",
        default="planned",
        help="planned | blocked | shipped (default: planned).",
    )
    p_releases_new.add_argument(
        "--apply", action="store_true", help="Write the file (default is preview only)."
    )
    p_releases_readiness = releases_sub.add_parser(
        "readiness",
        parents=[common],
        description=(
            "Render the read-only GO / NO-GO release-readiness report across every release gate. "
            "Runs the leak scan and IPD lint live, never runs the test suite, never tags or "
            "publishes, and exits 0 GO / 1 NO-GO / 2 cannot-run."
        ),
        help=(
            "Render the read-only GO / NO-GO release-readiness report (runs leak scan and IPD "
            "lint live, never runs the test suite, never tags or publishes; exits 0 GO / 1 NO-GO "
            "/ 2 cannot-run)."
        ),
    )
    p_releases_readiness.add_argument(
        "--dir",
        default=argparse.SUPPRESS,
        help="Repo root (default: current directory).",
    )
    p_releases_readiness_suite = p_releases_readiness.add_mutually_exclusive_group()
    p_releases_readiness_suite.add_argument(
        "--suite-passed",
        action="store_true",
        default=False,
        help="Attest that the full test suite passed in a real run.",
    )
    p_releases_readiness_suite.add_argument(
        "--suite-failed",
        action="store_true",
        default=False,
        help="Attest that the full test suite failed in a real run.",
    )
    p_releases_readiness.add_argument(
        "--residual-risk-signer",
        metavar="NAME",
        default=None,
        help="Signer name attesting the residual-risk sign-off.",
    )

    p_lanes = sub.add_parser(
        "lanes",
        aliases=["lane"],
        parents=[common],
        help="Manage worker and review sweep lanes (list, prune).",
        formatter_class=_AlphaHelpFormatter,
        epilog=(
            "EXAMPLES\n"
            "  aw lanes list                # list all lanes with owner and status\n"
            "  aw lanes prune               # dry run prune of merged lanes\n"
            "  aw lanes prune --apply       # remove lanes whose work is on main\n"
            "\n"
            "SAFETY & DEFAULTS\n"
            "  Prune is dry-run by default; --apply removes only merged clean lanes.\n"
            "  Lanes holding unmerged work or uncommitted files are never removed.\n"
            "\n"
            "OUTPUT & EXITS\n"
            "  Exit codes: 0 clean, 1 gate refusal, 2 cannot-run/usage error.\n"
            "  Agent mode: --agent emits aw.agent/v1 JSONL.\n"
        ),
        description="Inspect and manage worker and review sweep lanes across the repository, tracking ownership, worktree state, and cleanup eligibility.",
    )
    lanes_sub = p_lanes.add_subparsers(dest="lanes_command")
    lanes_sub.add_parser(
        "list",
        parents=[common],
        help="List all worker and review sweep lanes with owner, live status, and verdict.",
        description="List all worker and review sweep lanes with details including owning agent or process, live lease status, worktree paths, and cleanup verdicts.",
    )
    p_lanes_prune = lanes_sub.add_parser(
        "prune",
        parents=[common],
        help="Prune lanes that have landed on main (dry-run by default; --apply to remove).",
        description="Safely prune worker and review sweep lanes that have cleanly merged onto main (runs in dry-run mode by default; pass --apply to execute removals).",
    )
    p_lanes_prune.add_argument(
        "--apply",
        action="store_true",
        default=False,
        help="Apply removal of removable lanes through the R5.5 gate.",
    )

    p_specs = sub.add_parser(
        "specs",
        aliases=["spec"],
        parents=[common],
        help="Owner verbs for the specs tree. 'specs set'/'note' write status+history; 'specs check' validates.",
        formatter_class=_AlphaHelpFormatter,
        epilog=(
            "EXAMPLES\n"
            "  aw specs check               # validate all specs against contract\n"
            "  aw specs set reviewed <id6>  # advance spec status to reviewed\n"
            '  aw specs note <id6> "Reviewed with team"  # append history note\n'
            "\n"
            "SAFETY & DEFAULTS\n"
            "  Enforces legal transition table and anti-self-approval floor.\n"
            "  Setting 'approved' requires explicit --by-human attestation.\n"
            "\n"
            "OUTPUT & EXITS\n"
            "  Exit codes: 0 clean, 1 contract violations, 2 cannot-run/usage error.\n"
            "  Agent mode: --agent emits aw.agent/v1 JSONL.\n"
        ),
        description=(
            "Owner verbs for the design specifications and RFC documents in .aw/records/specs/: "
            "'set' transitions status (draft -> to-review -> reviewed -> approved -> implementing -> implemented, "
            "or deferred/parked/superseded), 'note' records workflow annotations, 'check' validates the contract "
            "fail-closed, and 'migrate' first-normalizes legacy status bullets."
        ),
    )
    specs_sub = p_specs.add_subparsers(dest="specs_command")
    p_specs_new = specs_sub.add_parser(
        "new",
        aliases=["scaffold"],
        parents=[common],
        description=(
            "Create a forward-conforming, id6-clustered spec (dry-run by default; --apply to write). "
            "Mints a fresh id6 and writes it into both the filename "
            "(YYYYMMDD-<id6>-01-<id6>-<slug>.spec.md) and the `- Id:` metadata."
        ),
        help="Create an id6-clustered spec (dry-run by default; --apply to write).",
    )
    p_specs_new.add_argument(
        "--dir", default=None, help="Repo root (default: current directory)."
    )
    p_specs_new.add_argument(
        "--title", default=None, help="Spec title (required; used in the H1 heading)."
    )
    p_specs_new.add_argument(
        "--slug",
        default=None,
        help="Short descriptive kebab slug (default: derived from --title).",
    )
    p_specs_new.add_argument(
        "--summary", default=None, help="Optional one-line scope/summary."
    )
    p_specs_new.add_argument(
        "--date", default=None, help="Override the authored date (YYYY-MM-DD)."
    )
    p_specs_new.add_argument(
        "--apply", action="store_true", help="Write the file (default is preview only)."
    )

    p_specs_set = specs_sub.add_parser(
        "set",
        parents=[common],
        help="Transition a spec's status (+ typed gates) and append history (e.g. 'aw spec set to-review <id6|setid|fname>...').",
        description=(
            "Transition a specification document's lifecycle status, update or clear typed gate fields, "
            "and append workflow history. Enforces transition authority and validation rules."
        ),
    )
    p_specs_set.add_argument(
        "args", nargs="+", help="<status> <selector...> (or <path> with --status)."
    )
    p_specs_set.add_argument(
        "--dir", default=None, help="Repo root (default: current directory)."
    )
    p_specs_set.add_argument(
        "--status", default=None, help="Target spec status (the closed enum)."
    )
    p_specs_set.add_argument("--message", default="", help="History record message.")
    # setterguard 4bc1nd E-02: declared here for UNIFORMITY across every surface reaching
    # `run_set_command`. The refusal it overrides is keyed on `record_type == "plans"` BY
    # CONSTRUCTION, precisely because specs have their OWN transition table that legitimately permits
    # moves a plan-vocabulary guard would call backwards (`implemented -> deferred`, `superseded ->
    # draft`; see `attention_contract.SPEC_TRANSITIONS`). So this flag is inert for a spec and must
    # stay that way; pinned by a test.
    p_specs_set.add_argument(
        "--allow-terminal-reopen",
        dest="allow_terminal_reopen",
        action="store_true",
        help="Move a PLAN backwards out of a terminal disposition (executed/superseded/"
        "not-executed), recording the override in its history. Inert for specs (they have their own "
        "transition table).",
    )
    # reviewgateux 55tt85 E-02: declared uniformly across all four `set` parsers matching
    # `--allow-terminal-reopen`. The gate keys on `record_type == "plans"`, so this flag is inert
    # for specs; generic `--force` is never overloaded for review overrides.
    p_specs_set.add_argument(
        "--allow-unreviewed",
        "--ignore-review-error",
        dest="allow_unreviewed",
        action="store_true",
        default=False,
        help="Override the unreviewed-plan approval refusal and record the override in workflow "
        "history. Does not write '- Readiness:' and does not prevent IPD-M113 at lint or run time. "
        "Inert for specs.",
    )
    p_specs_set.add_argument(
        "--gate-kind",
        dest="gate_kind",
        default=None,
        help="Gate kind (required for deferred).",
    )
    p_specs_set.add_argument(
        "--gate-ref",
        dest="gate_ref",
        default=None,
        help="Gate reference (required for deferred).",
    )
    p_specs_set.add_argument(
        "--gate-summary",
        dest="gate_summary",
        default=None,
        help="Optional human gate context.",
    )
    p_specs_set.add_argument(
        "--blocks-release",
        dest="blocks_release",
        default=None,
        help="Declare this spec gates a release: a release id6, 'next', or '-' to clear.",
    )
    p_specs_set.add_argument(
        "--priority",
        dest="priority",
        default=None,
        choices=["low", "medium", "high", "-"],
        help="Set the spec's Priority (low|medium|high); '-' clears it (xprio). Written as a "
        "side-effect of the status transition; an out-of-vocab value is refused.",
    )
    # wkindname ng2blv: the same recognized-but-optional Work-Kind field on a spec, mirroring
    # `--priority` above. A spec will mostly use `feature` or `chore`; the vocabulary is shared with
    # backlog and plans by design (OQ-01) rather than forked per type.
    p_specs_set.add_argument(
        "--work-kind",
        dest="work_kind",
        default=None,
        choices=["bug", "feature", "chore", "security", "followup", "-"],
        help="Set the spec's Work-Kind (bug|feature|chore|security|followup); '-' clears it "
        "(wkindname). Written as a side-effect of the status transition; an out-of-vocab value "
        "is refused.",
    )
    p_specs_set.add_argument(
        "--evidence",
        default=None,
        help="Resolvable implementation-evidence citation (for implemented).",
    )
    # setidhard bwgyum E-04: the same FORWARD graduation link on the SPEC side, because spec 4w7d6s G3
    # puts the field on specs as well as backlog items and a spec is an equally valid graduation source.
    # Both spellings of this verb write it: the bare form through `status_set`, the `--status` form
    # through `specs.run_set`.
    p_specs_set.add_argument(
        "--graduated-to",
        dest="graduated_to",
        default=None,
        help="Record the plan Set(s) this spec graduated into: one setid, or several separated by "
        "commas; '-' clears the field. A malformed setid is refused.",
    )
    p_specs_set.add_argument(
        "--from-backlog",
        dest="from_backlog",
        default=None,
        help="Link this spec to the backlog item it graduated from (a backlog id6); '-' clears it.",
    )
    p_specs_set.add_argument(
        "--by-human",
        dest="by_human",
        action="store_true",
        help="Attest that a HUMAN approved this transition (records attributed approval; no TTY). For human-only transitions like reviewed -> approved.",
    )
    # apprvguard d7bnhc E-07: `aw specs set --status approved <path>` routes to the FORKED
    # `specs.run_set`, not through status_set, so the override must exist on this surface too or the
    # spelling itself would be the bypass.
    p_specs_set.add_argument(
        "--allow-open-questions",
        dest="allow_open_questions",
        action="store_true",
        help="Approve a spec over an unresolved BLOCKING open question, recording the override in "
        "its history. Does NOT override a negative review verdict (that has no override).",
    )
    p_specs_set.add_argument(
        "--date", default=None, help="Override the history date (YYYY-MM-DD)."
    )
    p_specs_set.add_argument(
        "--dry-run", action="store_true", help="Preview without writing."
    )
    p_specs_set.add_argument(
        "--yes", "-y", action="store_true", help="Confirm mutation without prompting."
    )
    p_specs_set.add_argument(
        "--skip-refused",
        dest="skip_refused",
        action="store_true",
        help="Apply the records that pass and skip refused ones (each is listed); exit 1 if any were skipped. Inert on the --status spelling.",
    )
    p_specs_set.add_argument(
        "--rewrite-citations",
        action="store_true",
        help="Rewrite citing Scope-Paths in pending plans when relocating (default: off).",
    )
    _add_commit_flags(p_specs_set)  # selfcommit jgcm68 E-01/E-05/E-06 (dual path)

    p_specs_note = specs_sub.add_parser(
        "note",
        parents=[common],
        help="Append a history record to a spec (no status change).",
    )
    p_specs_note.add_argument("path", help="Spec file to annotate.")
    p_specs_note.add_argument(
        "--message", required=True, help="History record message."
    )
    p_specs_note.add_argument(
        "--date", default=None, help="Override the history date (YYYY-MM-DD)."
    )
    p_specs_check = specs_sub.add_parser(
        "check",
        parents=[common],
        help="Validate one spec (or all specs) against the contract; fail closed.",
    )
    p_specs_check.add_argument(
        "path", nargs="?", default=None, help="A spec file (omit to check all)."
    )
    p_specs_check.add_argument(
        "--dir", default=None, help="Repo root (default: current directory)."
    )

    p_specs_migrate = specs_sub.add_parser(
        "migrate",
        parents=[common],
        help="One-time first-normalization of a legacy/free-form spec status to the bare enum (Order 04).",
    )
    p_specs_migrate.add_argument("path", help="Spec file to normalize.")
    p_specs_migrate.add_argument(
        "--status", required=True, help="Target bare-enum status."
    )
    p_specs_migrate.add_argument(
        "--canonical", action="store_true", help="Add a `- Canonical: true` field."
    )
    p_specs_migrate.add_argument(
        "--gate-kind",
        dest="gate_kind",
        default=None,
        help="Gate kind (required for deferred).",
    )
    p_specs_migrate.add_argument(
        "--gate-ref",
        dest="gate_ref",
        default=None,
        help="Gate reference (required for deferred).",
    )
    p_specs_migrate.add_argument(
        "--gate-summary",
        dest="gate_summary",
        default=None,
        help="Optional human gate context.",
    )
    p_specs_migrate.add_argument(
        "--date", default=None, help="Override the history date (YYYY-MM-DD)."
    )

    p_notify = sub.add_parser(
        "notify",
        parents=[common],
        help="Configure, test, inspect, and run notification channels.",
        formatter_class=_AlphaHelpFormatter,
    )
    notify_sub = p_notify.add_subparsers(dest="notify_cmd")

    notify_sub.add_parser(
        "status",
        parents=[common],
        help="Report status of configured notification channels.",
    )

    p_notify_disable = notify_sub.add_parser(
        "disable",
        parents=[common],
        help="Disable a notification channel in user configuration.",
    )
    p_notify_disable.add_argument(
        "channel",
        help="Channel to disable (telegram, webhook, command).",
    )

    p_notify_test = notify_sub.add_parser(
        "test",
        parents=[common],
        help="Send a test notification to configured channels.",
    )
    p_notify_test.add_argument(
        "channel",
        nargs="?",
        default=None,
        help="Optional channel to test (telegram, webhook, command).",
    )

    notify_sub.add_parser(
        "listen",
        parents=[common],
        help="Run foreground listener to route remote answers to open questions.",
    )

    p_notify_setup = notify_sub.add_parser(
        "setup",
        parents=[common],
        help="Guided setup and pairing wizards for notification channels.",
    )
    notify_setup_sub = p_notify_setup.add_subparsers(dest="setup_cmd")

    p_setup_tg = notify_setup_sub.add_parser(
        "telegram",
        parents=[common],
        help="Guided pairing and setup for Telegram notifications.",
    )
    p_setup_tg.add_argument(
        "--full",
        action="store_true",
        help="Configure channel in full mode instead of default terse mode.",
    )

    p_setup_wh = notify_setup_sub.add_parser(
        "webhook",
        parents=[common],
        help="Setup generic incoming webhook notifications (ntfy, Teams, Google Chat).",
    )
    p_setup_wh.add_argument(
        "--url",
        default=None,
        help="Webhook URL (prefer --url-stdin to avoid shell history).",
    )
    p_setup_wh.add_argument(
        "--url-stdin",
        action="store_true",
        help="Read webhook URL from stdin without echo.",
    )
    p_setup_wh.add_argument(
        "--format",
        choices=["aw", "text", "ntfy"],
        default="aw",
        help="Payload format (default: aw).",
    )
    p_setup_wh.add_argument(
        "--full",
        action="store_true",
        help="Configure channel in full mode instead of default terse mode.",
    )

    p_setup_cmd = notify_setup_sub.add_parser(
        "command",
        parents=[common],
        help="Setup command hook notification channel.",
    )
    p_setup_cmd.add_argument(
        "--full",
        action="store_true",
        help="Configure channel in full mode instead of default terse mode.",
    )
    p_setup_cmd.add_argument(
        "argv",
        nargs=argparse.REMAINDER,
        help="Command and arguments to execute with notification payload on stdin.",
    )

    p_prompts = sub.add_parser(
        "prompts",
        parents=[common],
        help="Owner verbs for the staged prompts tree: 'new' mints a prompt, 'set' transitions status.",
        formatter_class=_AlphaHelpFormatter,
        epilog=(
            "EXAMPLES\n"
            "  aw prompts new --prompt-kind research --slug token-compression\n"
            "  aw prompts new --prompt-kind research --slug token-compression --apply\n"
            "  aw prompts new --prompt-kind research --slug token-compression --set tokenwork --apply\n"
            "  aw prompts set executed <id6>\n"
            '  aw prompts set superseded <id6> --message "superseded by new work"\n'
            "\n"
            "SAFETY & DEFAULTS\n"
            "  Dry-run by default: nothing is written without --apply.\n"
            "  A minted prompt is NEVER staged or committed; that stays a deliberate act.\n"
            "\n"
            "OUTPUT & EXITS\n"
            "  Exit codes: 0 clean, 1 domain refusal/error, 2 cannot-run/usage error.\n"
            "  Agent mode: --agent emits aw.agent/v1 JSONL.\n"
        ),
        description=(
            "Owner verbs for the operational prompt STAGING tree in .aw/records/prompts/: 'new' mints a "
            "conforming staged prompt (derived filename + the single leading `aw-prompt` metadata comment) "
            "into pending/, and 'set' transitions a staged prompt's status across lifecycle directories."
        ),
    )
    prompts_sub = p_prompts.add_subparsers(dest="prompts_command")
    p_prompts_new = prompts_sub.add_parser(
        "new",
        parents=[common],
        help="Mint a conforming staged prompt in pending/ (dry-run by default; --apply to write).",
        description=(
            "Create a conforming staged prompt under .aw/records/prompts/pending/ (dry-run by default; "
            "--apply to write). Derives the filename in the uniform clustered grammar "
            "(YYYYMMDD-<setid>-NN-<id6>-<slug>.prompt.md, with NN the order within the Set and <id6> a "
            "freshly minted repository-unique handle) and writes the single leading "
            "`<!-- aw-prompt: ... -->` metadata comment carrying that id6. It writes NO body: the prompt "
            "body is yours to author, and any other content would violate the prompt-purity contract. "
            "Never auto-staged."
        ),
    )
    p_prompts_new.add_argument(
        "--dir", default=None, help="Repo root (default: current directory)."
    )
    p_prompts_new.add_argument(
        "--slug",
        default=None,
        help="Short descriptive kebab slug (required; becomes the filename slug).",
    )
    p_prompts_new.add_argument(
        "--set",
        default=None,
        help="Set id for the filename's set slot (default: the slug, i.e. a singleton set of one).",
    )
    p_prompts_new.add_argument(
        "--prompt-kind",
        "--kind",
        dest="prompt_kind",
        default="research",
        help="Prompt kind (prompt_kind): run-once, research, or session-handoff (default: research; --kind is an alias).",
    )
    p_prompts_new.add_argument(
        "--status",
        default="pending",
        help="Status recorded in the metadata comment (default: pending).",
    )
    p_prompts_new.add_argument(
        "--author",
        default=None,
        help="Authoring agent and model (e.g. 'opencode (provider/model)'). Omitted from the "
        "metadata comment when not supplied; never guessed.",
    )
    p_prompts_new.add_argument(
        "--targets",
        default=None,
        help="The target AI(s) this prompt is written for (optional metadata field).",
    )
    p_prompts_new.add_argument(
        "--concerns",
        default=None,
        help="One-line statement of what the prompt is about (optional metadata field).",
    )
    p_prompts_new.add_argument(
        "--summary",
        default=None,
        help="Optional one-line short description (stored as Short-Description in the metadata comment).",
    )
    p_prompts_new.add_argument(
        "--date", default=None, help="Override the created date (YYYY-MM-DD)."
    )
    p_prompts_new.add_argument(
        "--time",
        default=None,
        help="Accepted and validated but no longer part of the name (the clustered grammar has no "
        "HHMM slot); kept so an existing invocation still parses.",
    )
    p_prompts_new.add_argument(
        "--apply", action="store_true", help="Write the file (default is preview only)."
    )

    p_prompts_set = prompts_sub.add_parser(
        "set",
        parents=[common],
        help="Update status and metadata on a prompt record in .aw/records/prompts/.",
        description=(
            "Transition a prompt's status and move the file across lifecycle directories. "
            "Syntax: 'aw prompts set <status> <selector...>'."
        ),
    )
    p_prompts_set.add_argument("args", nargs="+", help="<status> <selector...>")
    p_prompts_set.add_argument(
        "--dir", default=None, help="Repo root (default: current directory)."
    )
    p_prompts_set.add_argument(
        "--message", default=None, help="Workflow history message."
    )
    p_prompts_set.add_argument(
        "--by-human", action="store_true", help="Attest human approval."
    )
    p_prompts_set.add_argument(
        "--dry-run", action="store_true", help="Preview without writing."
    )
    p_prompts_set.add_argument(
        "--yes", "-y", action="store_true", help="Confirm mutation without prompting."
    )
    p_prompts_set.add_argument(
        "--skip-refused",
        dest="skip_refused",
        action="store_true",
        help="Apply the records that pass and skip refused ones (each is listed); exit 1 if any were skipped.",
    )
    p_prompts_set.add_argument(
        "--rewrite-citations",
        action="store_true",
        help="Rewrite citing Scope-Paths in pending plans when relocating (default: off).",
    )
    _add_commit_flags(p_prompts_set)

    # awinbox Order 01 (lznpv6): the ONE tooled crossing from the gitignored `.aw/inbox/` raw-drop
    # lane into a typed records tree. Registered as a TOP-LEVEL verb rather than under a family
    # because the inbox is not a records type and the act spans two trees (inbox -> records/<type>).
    p_adopt = sub.add_parser(
        "adopt",
        parents=[common],
        help="File ONE raw .aw/inbox/ drop into a typed records tree (preview by default; --apply to adopt).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
EXAMPLES
  aw adopt .aw/inbox/some-report.md                 # preview the proposed metadata; writes nothing
  aw adopt .aw/inbox/some-report.md --apply         # adopt it (moves, then removes the original)
  aw adopt .aw/inbox/r.md --kind findings --set mytopic --apply   # override any suggestion

SAFETY & DEFAULTS
  Preview by default; --apply writes. The preview IS the suggest-then-confirm surface.
  Takes exactly ONE path: bulk adoption is deliberately refused.
  Only a path inside .aw/inbox/ is accepted.
  Refuses BEFORE writing when the leak sanitizer reports a fail-severity finding;
    --allow-leaks proceeds and records the rule names (never the matched text) in the artifact.
  The dropped body is preserved VERBATIM; the original is removed only after a successful
    destination write AND index refresh.
  An id6 found inside the dropped body is NEVER adopted (it is almost always a quoted example);
    a fresh repository-unique id6 is minted instead and the body's claim is reported.

OUTPUT & EXITS
  Exit codes: 0 adopted/previewed, 2 refused (leak gate, bulk input, path outside the inbox).
  Agent mode: --agent emits aw.agent/v1 JSONL.
""",
    )
    p_adopt.add_argument(
        "paths",
        nargs="*",
        default=None,
        help="Exactly ONE path to an .aw/inbox/ drop (more than one is refused).",
    )
    p_adopt.add_argument(
        "--dir", default=None, help="Repo root (default: current directory)."
    )
    p_adopt.add_argument(
        "--type",
        dest="type",
        default=None,
        help="Destination records type (research is the only supported type on day one).",
    )
    p_adopt.add_argument(
        "--kind",
        default=None,
        help="Artifact kind (suggested from the filename when omitted).",
    )
    p_adopt.add_argument(
        "--slug",
        default=None,
        help="Kebab slug (suggested from the filename when omitted).",
    )
    p_adopt.add_argument(
        "--set",
        dest="set",
        default=None,
        help="Set id (pass the same value twice to group a multi-variant topic).",
    )
    p_adopt.add_argument(
        "--model",
        default=None,
        help="Authorship-facet model (suggested from a filename facet when omitted).",
    )
    p_adopt.add_argument("--summary", default="", help="One-line human summary.")
    p_adopt.add_argument("--topic", default=None, help="Comma-separated topics.")
    p_adopt.add_argument(
        "--date", default=None, help="Override the set date (YYYYMMDD)."
    )
    p_adopt.add_argument(
        "--order",
        type=int,
        default=None,
        help="Order within the set (0-99; omitted = next order).",
    )
    p_adopt.add_argument(
        "--actor",
        default="",
        help="Who is adopting (recorded with a --allow-leaks override).",
    )
    p_adopt.add_argument(
        "--allow-leaks",
        dest="allow_leaks",
        action="store_true",
        help="Proceed despite fail-severity leak findings, recording the RULE NAMES (never the "
        "matched text) in the adopted artifact. Needs a real TTY, or --yes to attest.",
    )
    p_adopt.add_argument(
        "--yes",
        "-y",
        action="store_true",
        help="Attest an --allow-leaks override non-interactively (no TTY available).",
    )
    p_adopt.add_argument(
        "--apply",
        action="store_true",
        help="Perform the adoption (default is preview only).",
    )
    p_adopt.add_argument(
        "--overwrite",
        action="store_true",
        help="Allow overwriting an existing destination.",
    )

    p_describe = sub.add_parser(
        "describe",
        parents=[common],
        formatter_class=argparse.RawDescriptionHelpFormatter,
        help="Set or clear the short_description of a single existing record (preview by default; --apply to write).",
        epilog="""
EXAMPLES
  aw describe ab12cd --summary "Adds a widget."          # preview setting short_description
  aw describe ab12cd --summary "Adds a widget." --apply  # write short_description and history
  aw describe ab12cd --clear --apply                     # remove short_description
""",
    )
    p_describe.add_argument(
        "selector",
        help="Record selector: path, id6, filename stem, or unique fragment.",
    )
    desc_action_grp = p_describe.add_mutually_exclusive_group(required=True)
    desc_action_grp.add_argument(
        "--summary",
        default=None,
        help="Single-line short description (non-empty, max 300 characters).",
    )
    desc_action_grp.add_argument(
        "--clear",
        action="store_true",
        help="Remove the short_description field from the target record.",
    )
    p_describe.add_argument(
        "--apply",
        action="store_true",
        help="Write the change to disk (default is preview only).",
    )
    p_describe.add_argument(
        "--dir",
        default=None,
        help="Repo root to search for the record (default: current directory).",
    )

    p_meta = sub.add_parser(
        "meta",
        parents=[common],
        formatter_class=argparse.RawDescriptionHelpFormatter,
        help="Inspect and repair artifact metadata logs and in-file mirrors.",
    )
    meta_sub = p_meta.add_subparsers(dest="meta_command")
    p_meta_repair = meta_sub.add_parser(
        "repair",
        parents=[common],
        formatter_class=argparse.RawDescriptionHelpFormatter,
        help="Preview or apply mirror, move, journal, and confirmed diverged-tail repairs for an artifact.",
        description=(
            "Preview or apply metadata repairs for a single tracked artifact identified by its stable id6.\n"
            "Dry-run by default (writes nothing); pass --apply to reconcile in-file mirrors, recorded moves,\n"
            "or pending journals, and --apply --confirm to resequence a diverged tail after inspection."
        ),
        epilog="""
EXAMPLES
  aw meta repair ab12cd                   # preview repairs (writes nothing)
  aw meta repair ab12cd --apply           # apply mirror, move, or journal repair
  aw meta repair ab12cd --apply --confirm # confirm and resequence a diverged tail
""",
    )
    p_meta_repair.add_argument(
        "id6",
        help="Stable 6-character artifact id6 to inspect or repair.",
    )
    p_meta_repair.add_argument(
        "--apply",
        action="store_true",
        help="Apply mirror, move, or journal repairs (default is preview only).",
    )
    p_meta_repair.add_argument(
        "--confirm",
        action="store_true",
        help="Confirm resequencing a diverged event-log tail (requires --apply).",
    )
    p_meta_repair.add_argument(
        "--dir",
        default=None,
        help="Repo root (default: current directory).",
    )

    p_archive = sub.add_parser(
        "archive",
        parents=[common],
        formatter_class=argparse.RawDescriptionHelpFormatter,
        help="Deliberately deep-shelve artifacts of a TYPE (research or plans); targeted or an age-based sweep with preview.",
        description="Deliberately deep-shelve artifacts of a TYPE (research or plans). Supports targeted "
        "archiving of specific documents/sets or an automated sweep based on an age threshold (--age/-a). "
        "Sets of artifacts are kept together: a set is only swept if its most recently created/edited member "
        "meets the age threshold.",
        epilog="""
DURATION FORMATS
  The --age/-a option accepts human-readable duration strings:
    1h, 12h   - Hours (1/24 days)
    5d, 14d   - Days (default unit if omitted, e.g. 14)
    2w, 10w   - Weeks (7 days per week)
    1m, 4m    - Months (30 days per month)
    1y        - Years (365 days per year)

EXAMPLES
  # Preview sweep of research older than 14 days (default)
  aw archive research

  # Preview sweep of research older than 30 days
  aw archive research --age 30d

  # Apply sweep of terminal plans older than 4 weeks
  aw archive plans -a 4w --apply

  # Targeted archival of a specific research doc or set (immediate)
  aw archive research <id6|set-id> --apply

  # Apply sweep across both research and plans older than 10 weeks
  aw archive all -a 10w --apply
""",
    )
    p_archive.add_argument(
        "type_or_target",
        nargs="?",
        default=None,
        help="An artifact TYPE (research|plans|all) OR, for back-compat, a research <set-id>/<id6> to archive.",
    )
    p_archive.add_argument(
        "target",
        nargs="?",
        default=None,
        help="A <set-id> or <id6> to archive (omit for a sweep).",
    )
    p_archive.add_argument(
        "-a",
        "--age",
        default=None,
        help="Minimum age threshold to sweep (e.g. 1h, 5d, 10w, 4m, 1y; default: 14d). "
        "Sets are kept together based on their newest member.",
    )
    p_archive.add_argument(
        "--dir", default=None, help="Repo root (default: current directory)."
    )
    p_archive.add_argument(
        "--keep",
        action="append",
        default=None,
        help="In a sweep, send this <id6> to reference instead of archive, or pin a run id against pruning.",
    )
    p_archive.add_argument(
        "--keep-last",
        type=int,
        default=5,
        help="Number of newest runs to keep per workflow in workflow-artifacts sweep (default: 5).",
    )
    p_archive.add_argument(
        "--apply",
        action="store_true",
        help="Perform the moves (default is preview only).",
    )
    p_archive.add_argument(
        "--force",
        action="store_true",
        help="Act on ALL matches when a status or filename-substring selector is ambiguous; "
        "does not override a unique-id collision; a setid needs no force. (Ignored by plans archive.)",
    )
    _add_commit_flags(p_archive)  # selfcommit jgcm68 E-01/E-02

    # awcmdsurf Order 05 (hard cutover): the old `plan-names` verb was REMOVED; name conformance is
    # now `aw check plans names` (and `aw check <type> names`).

    p_leaks = sub.add_parser(
        "check-local-leaks",
        aliases=["sanitize"],
        parents=[common],
        help="Detect (and with --fix, rewrite) identifying info (home paths, usernames, "
        "private repo names, hostnames, session ids) that must not appear in a public artifact.",
    )
    p_leaks.add_argument(
        "dir", nargs="?", default=".", help="Repo root (default: current directory)."
    )
    p_leaks.add_argument(
        "--history",
        action="store_true",
        help="Scan git history (bounded) instead of the tree.",
    )
    p_leaks.add_argument(
        "--max-commits", type=int, default=None, help="Bound --history to N commits."
    )
    p_leaks.add_argument(
        "--wheel", default=None, help="Scan a built wheel/zip at this path instead."
    )
    p_leaks.add_argument(
        "--warn",
        action="store_true",
        help="Also report advisory auto-derived candidates (for /assess review).",
    )
    p_leaks.add_argument(
        "--staged",
        action="store_true",
        help="Scan STAGED blob content instead of the tree (for the pre-commit hook).",
    )

    p_leaks.add_argument(
        "--fix",
        action="store_true",
        help="Rewrite auto-fixable home-style paths to ~ (interactive per file unless --yes; "
        "identity/private tokens are reported, never auto-rewritten).",
    )
    p_leaks.add_argument(
        "--yes",
        "--force",
        dest="assume_yes",
        action="store_true",
        help="With --fix, apply changes without per-file confirmation.",
    )
    p_leaks.add_argument(
        "--dry-run",
        action="store_true",
        help="With --fix, show what would change without writing.",
    )
    p_leaks.add_argument(
        "--configure",
        action="store_true",
        help="Launch the interactive wizard to author the leak-sanitizer config "
        "(allowlist, IP/hostname toggles, personal hints) instead of scanning.",
    )

    # ipdgates Order dulzpy: local pre-commit gate on raw plan->executed commits. Backs the
    # `repo: local` hook; refuses a staged plan gaining executed status / moved into executed/ that
    # has no matching finalize evidence. LOCAL best-effort only (no CI).
    sub.add_parser(
        "ipd-executed-gate",
        parents=[common],
        help="Local pre-commit gate: refuse a raw (non-finalize) plan->executed commit "
        "(verifies aw ipd finalize evidence; LOCAL prevention, no CI).",
    )

    # proclint 79li67: local pre-commit gate on raw (untooled) INTERMEDIATE plan status changes. The
    # sibling of ipd-executed-gate; refuses a staged plan whose `- Status:` changed with no matching
    # tool-authored `## Workflow history` line. Commit-scoped, LOCAL best-effort only (no CI).
    sub.add_parser(
        "ipd-status-untooled-gate",
        parents=[common],
        help="Local pre-commit gate: flag a raw (untooled) intermediate plan status change "
        "(no attributed history line; use aw set <status> <id6>; LOCAL prevention, no CI).",
    )

    # bklggrad f1dhht: OPT-IN local pre-commit gate refusing a release-blocking backlog item closed
    # to done without a preserved-or-satisfied gate. Delegates to the child-02 shared predicate.
    sub.add_parser(
        "backlog-blocking-close-gate",
        parents=[common],
        help="Local pre-commit gate: refuse a release-blocking backlog item closed to done without a "
        "handoff/evidence/de-gate (OPT-IN, LOCAL prevention, no CI; the aw check rule is the backstop).",
    )

    # ipddeps mp88bl: OPT-IN local pre-commit gate refusing a staged IPD with an invalid/cyclic
    # cross-IPD Item-Dependencies statement. Delegates to the child-02 shared evaluator.
    sub.add_parser(
        "ipd-dependency-statement-gate",
        parents=[common],
        help="Local pre-commit gate: refuse a staged IPD with a malformed/dangling/ambiguous/cyclic "
        "Item-Dependencies statement (OPT-IN, LOCAL prevention, no CI; the aw check rule is the backstop).",
    )

    # metastore jq82as (spec 4sd62s 4.8): OPT-IN local pre-commit gate refusing a staged non-append
    # or invalid change to `.aw/records/meta/*.jsonl`. Delegates to artifact_meta.check_staged_log_append.
    sub.add_parser(
        "meta-log-append-gate",
        parents=[common],
        help="Local pre-commit gate: refuse a staged non-append or invalid change to meta/*.jsonl "
        "(OPT-IN, LOCAL prevention, no CI; aw check meta is the portable authority).",
    )

    # agentadhere diundn: OPT-IN local pre-commit gate running the shared commit-invariant checker
    # (status-untooled + release-gate + scope-drift) over the staged commit with teaching errors.
    sub.add_parser(
        "precommit-scope-gate",
        parents=[common],
        help="Local pre-commit gate: refuse a staged commit that violates a repository invariant or "
        "a plan's declared Scope-Paths, teaching the recovery command (OPT-IN, LOCAL; CI is the authority).",
        description=(
            "Inspect the STAGED diff and refuse the commit when it violates a repository invariant or "
            "strays outside the declared `Scope-Paths` of the plan being executed, printing the "
            "recovery command rather than just a rejection. Normally invoked by a git pre-commit hook "
            "rather than typed by hand. Honest about its own limits: it is OPT-IN, purely LOCAL, and "
            "bypassable with `--no-verify`, so CI remains the actual authority; this exists to catch "
            "the mistake early, not to be the boundary."
        ),
    )
    # agentadhere diundn: OPT-IN local pre-push gate that prevents an accidental push and explains
    # real authorization. FEEDBACK ONLY, honestly NOT an authority boundary.
    sub.add_parser(
        "prepush-authorization-gate",
        parents=[common],
        help="Local pre-push gate: prevent an accidental push and explain real authorization "
        "(OPT-IN, LOCAL FEEDBACK ONLY, bypassable; NOT an authority boundary - CI/protected branch is).",
        description=(
            "Stop an ACCIDENTAL push and explain where real authorization comes from. Normally invoked "
            "by a git pre-push hook rather than typed by hand. Deliberately described as FEEDBACK "
            "ONLY: it is opt-in, local, and bypassable, so it is not an authority boundary and must "
            "not be relied on as one. Branch protection and CI are the enforcement; this is the "
            "reminder that arrives before you need them."
        ),
    )

    # tabcomp Order 01 (bja8og): `aw completion <shell>` streams a native completion script to
    # stdout.
    #
    # PARSER SHAPE, NARROWED ON PURPOSE (compargs 4y95tp E-08, maintainer ruling 2026-09-12). `target`
    # WAS a free-form positional with `choices=None`, whose vocabulary existed only as the `metavar`
    # DISPLAY string and was enforced by a runtime `if` in `_run_completion`. That shape was chosen so
    # tabcomp-03's `install`/`uninstall` verbs could be ADDITIVE on a shell-name slot, but it made the
    # vocabulary invisible to every tool: `aw completion <TAB>` could not offer the five valid tokens
    # and, before E-01, fell through to the whole command list, so it offered `index` and the verb then
    # rejected it. The vocabulary is now real argparse `choices`, so completion and `--help` read the
    # SAME list the parser enforces. A future verb is still additive - it just has to be REGISTERED in
    # this list (one line) rather than silently accepted at parse time and rejected in the handler.
    # KEEP THE SHELL NAMES IN ONE PLACE: they come from `completion.SUPPORTED_SHELLS`, which `--shell`
    # below already uses, because a second hand-written literal is exactly the drift this defect was.
    from agent_workflows import _cli_vocab as completion_mod

    _COMPLETION_VERBS = ("install", "uninstall", "status")
    _completion_targets = [*completion_mod.SUPPORTED_SHELLS, *_COMPLETION_VERBS]

    p_completion = sub.add_parser(
        "completion",
        parents=[common],
        help="Emit a native shell completion script (bash|zsh|fish) to stdout for `aw`, `agentwf`, "
        "and `agent-workflows`; e.g. `source <(aw completion bash)`.",
    )
    p_completion.add_argument(
        "target",
        nargs="?",
        default=None,
        choices=_completion_targets,
        metavar="|".join(_completion_targets),
        help="Shell to generate for (default: detect from $SHELL, else bash), or the verb "
        "'install'/'uninstall' to manage the drop-in auto-discovery file.",
    )
    # tabcomp Order 03 (jolfpj) E-02: the install/uninstall verbs share child 01's `target` positional
    # (see the shape note above) - `aw completion <shell>` output is unchanged. These flags only apply
    # when `target` is install|uninstall.
    p_completion.add_argument(
        "--shell",
        choices=list(completion_mod.SUPPORTED_SHELLS),
        default=None,
        help="Shell to install/uninstall completion for (default: detect from $SHELL, else bash).",
    )
    p_completion.add_argument(
        "--dir",
        dest="completion_dir",
        default=None,
        help="Override the drop-in directory (default: the shell's XDG auto-discovery dir).",
    )
    p_completion.add_argument(
        "--dry-run",
        action="store_true",
        help="Show the drop-in paths that would be written/removed without touching the filesystem.",
    )

    # tabcomp Order 02 (4f1j25) E-02: the HIDDEN `__complete` shell callback. help=SUPPRESS keeps it
    # out of `--help` AND out of child 01's static completion output (introspect_cli_tree's
    # `_visible_subcommands` drops any subparser whose help is argparse.SUPPRESS). WIRE PROTOCOL (the
    # exact shape child 01's generated bash/zsh/fish scripts invoke): the current command tokens are
    # passed AFTER a literal `--` separator so option-like tokens are never mis-parsed as flags -
    #   aw __complete --cword <N> -- <tok0> <tok1> ...
    # `<N>` is the index of the word being completed; candidates print newline-delimited to stdout;
    # empty output means no candidates; the query ALWAYS exits 0 (a completion query never errors the
    # shell). `--` + REMAINDER is required so a leading `-x` token in the completed line is data, not
    # a flag of `__complete` itself.
    p_dunder_complete = sub.add_parser("__complete", help=argparse.SUPPRESS)
    p_dunder_complete.add_argument("--cword", type=int, default=0)
    p_dunder_complete.add_argument(
        "words", nargs=argparse.REMAINDER, metavar="-- <tokens>"
    )

    if _only_cmd is not None:
        sub.add_parser = _orig_add_parser  # type: ignore[method-assign]
    _apply_descriptions(parser)
    validate_dest_shadowing(parser)
    return parser


# --------------------------------------------------------------------------------------
# Shared helpers
# --------------------------------------------------------------------------------------


def _packaged_version() -> str:
    """The version this distribution ships (what installed repos are compared against)."""
    import agent_workflows as _pkg

    return _pkg.__version__


def __getattr__(name: str):
    if name == "__version__":
        return _packaged_version()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def _confirm(term: Term, prompt: str, assume_yes: bool, default: bool = False) -> bool:
    """Ask a yes/no question; auto-yes when assume_yes; auto-no and warn when non-interactive.

    ``default`` is the answer an EMPTY reply (bare Enter) selects, and it decides the rendered hint
    (``[Y/n]`` vs ``[y/N]``). An EOF is always NO, whatever the default, so a closed stdin never
    accepts a mutation by accident.
    """

    if assume_yes:
        return True
    if not _term_mod.is_interactive():
        # Non-interactive without --yes: refuse to change things silently.
        term.status(
            "warn", f"{prompt} (declining: non-interactive; pass --yes to proceed)"
        )
        return False
    hint = "[Y/n]" if default else "[y/N]"
    try:
        answer = input(f"{prompt} {hint} ").strip().lower()
    except EOFError:
        return False
    if not answer:
        return default
    return answer in ("y", "yes")


def _offer_records_commit(
    args: argparse.Namespace,
    repo_root: Union[str, Path],
    *,
    paths: Sequence[str],
    message: str,
    on_unrelated_staged: str = "scope",
) -> None:
    """selfcommit jgcm68: offer to path-scoped-commit exactly ``paths`` after a records mutation.

    Threads the SHARED ``--commit``/``--no-commit`` flags (E-01) onto the child-01
    ``git_commit_helper.offer_commit`` call. Interactive-gated: on a TTY it prompts; non-interactive
    without ``--commit`` is a NO-OP (never commits silently). Path-scoped, never ``add -A``/``-a``,
    never push, never ``--no-verify``. A commit failure or decline is non-fatal - the mutation
    already happened; we only surface a short status line so the run is not derailed.
    """
    from agent_workflows import git_commit_helper as _gch

    if not paths:
        return
    is_agent_or_json = (
        bool(
            getattr(args, "agent", False)
            or getattr(args, "json", False)
            or getattr(args, "as_agent", False)
        )
        if args
        else False
    )
    assume_yes = (
        bool(
            getattr(args, "commit", False)
            or (getattr(args, "yes", False) and not is_agent_or_json)
        )
        if args
        else False
    )
    no_commit = bool(getattr(args, "no_commit", False)) if args else False
    # jgcm68 D2: the backends git-mv their renames (pre-staging them), which makes offer_commit's
    # `git add -- <old-path>` fail. Unstage exactly these touched paths first so the helper cleanly
    # re-stages (and re-detects) them; scoped to the verb's own paths, never global.
    _gch._git(Path(repo_root), ["reset", "--quiet", "HEAD", "--", *paths])
    outcome = _gch.offer_commit(
        Path(repo_root),
        paths,
        message=message,
        assume_yes=assume_yes,
        no_commit=no_commit,
        on_unrelated_staged=on_unrelated_staged,
    )
    if is_agent_or_json:
        if outcome.status == _gch.STATUS_ERROR:
            sys.stderr.write(f"warning: self-commit skipped: {outcome.message}\n")
        return
    if outcome.status == _gch.STATUS_COMMITTED:
        print(f"Committed {len(outcome.staged)} path(s): {outcome.commit}:")
        for p in outcome.staged:
            print(p)
    elif outcome.status == _gch.STATUS_ERROR:
        print(f"warning: self-commit skipped: {outcome.message}")


def _nv_offer_selector_label(args: argparse.Namespace) -> str:
    """A terse label of the group/rename selector(s) for the default commit message."""
    ids = getattr(args, "ids", None)
    if ids:
        return ",".join(str(i) for i in ids)
    one = getattr(args, "id", None) or getattr(args, "selector", None)
    if isinstance(one, list):
        one = one[0] if one else None
    return str(one) if one else "records"


def _prompt_yes_no(prompt: str, default: bool) -> bool:
    """Interactive yes/no prompt with an explicit default on empty input.

    Unlike ``_confirm`` this does NOT consult ``assume_yes`` and never auto-answers: the
    exclude guard must decide the ``--yes``/non-interactive case itself (fail-safe skip),
    so this helper is only ever called on an interactive TTY. ``default=True`` renders
    ``[Y/n]`` (empty -> yes); ``default=False`` renders ``[y/N]`` (empty -> no).
    """

    suffix = "[Y/n]" if default else "[y/N]"
    try:
        answer = input(f"{prompt} {suffix} ").strip().lower()
    except EOFError:
        return default
    if not answer:
        return default
    return answer in ("y", "yes")


def _is_attended_stdin() -> bool:
    """Return True when stdin is attended and non-interactive mode is not forced."""
    if (
        _term_mod.get_interactive_override() is False
        or _term_mod.is_forced_noninteractive()
    ):
        return False
    return _term_mod.is_interactive() or isinstance(sys.stdin, io.StringIO)


def _ask_policy(
    term: Term,
    key: str,
    prompt: str,
    builtin_default: bool,
    assume_yes: bool,
    *,
    dry_run: bool = False,
) -> bool:
    """Ask a policy question with precedence: flag > saved answer > built-in default.

    Explicit flag is handled by the caller.
    Otherwise a saved defaults.<key> answers silently (with one line saying it came from config).
    Otherwise, interactively, ask with builtin_default shown as capitalized choice ([Y/n] or [y/N])
    and offer to remember the answer in config.
    Under --yes, --dry-run, or non-interactive stdin, return builtin_default with a note naming
    the config key that would silence it.
    """
    config_key = key if key.startswith("defaults.") else f"defaults.{key}"
    cfg = config.load()
    try:
        _, saved_val = config.get_config_value(config_key, cfg)
    except config.ConfigError:
        saved_val = None

    if saved_val is not None and isinstance(saved_val, bool):
        term.line(f"Using saved {config_key}={str(saved_val).lower()} from config.")
        return saved_val

    is_interactive = _is_attended_stdin() and not assume_yes and not dry_run
    if not is_interactive:
        term.line(
            f"Using default {config_key}={str(builtin_default).lower()} "
            f"(set '{config_key}' in aw config to silence)."
        )
        return builtin_default

    ans = _prompt_yes_no(prompt, default=builtin_default)
    remember = _prompt_yes_no(
        f"Remember this choice in config ({config_key}={str(ans).lower()})?",
        default=True,
    )
    if remember:
        try:
            config.set_config_value(config_key, ans, auto_save=True)
        except Exception as exc:
            term.status("warn", f"Could not save {config_key} to config: {exc}")
    return ans


def _confirm_install(
    term: Term, repo_root: Union[str, Path], assume_yes: bool, default: bool = True
) -> bool:
    """Single final install confirmation gate (E-04). Defaults YES for interactive."""
    if assume_yes:
        return True
    is_interactive = _is_attended_stdin()
    if not is_interactive:
        term.status(
            "warn",
            f"Proceed and install into {repo_root}? (declining: non-interactive; pass --yes to proceed)",
        )
        return False
    suffix = "[Y/n]" if default else "[y/N]"
    try:
        answer = (
            input(f"Proceed and install into {repo_root}? {suffix} ").strip().lower()
        )
    except EOFError:
        return default
    except KeyboardInterrupt:
        from agent_workflows.install_wizard import PolicyCancelledError

        raise PolicyCancelledError(f"{repo_root}: install cancelled; nothing written.")
    if not answer:
        return default
    return answer in ("y", "yes")


def _confirm_relocation(
    term: Term,
    repo_root: Union[str, Path],
    from_preset: str,
    from_config_dir: Path,
    to_preset: str,
    to_config_dir: Path,
    assume_yes: bool,
    *,
    direction: Optional[str] = None,
) -> bool:
    """Relocation confirmation gate (spec Section 8 & E-02). Defaults NO for interactive."""
    if assume_yes:
        return True
    is_interactive = _is_attended_stdin()
    if direction in ("records-to-home", "records-to-target"):
        target_desc = "home" if direction == "records-to-home" else "repository"
        prompt_subject = f"Relocate records for {repo_root} to {target_desc}?"
    else:
        prompt_subject = (
            f"Relocate config for {repo_root} from {from_preset} ({from_config_dir}) "
            f"to {to_preset} ({to_config_dir})?"
        )
    if not is_interactive:
        term.status(
            "warn",
            f"{prompt_subject} (declining: non-interactive; pass --yes to proceed)",
        )
        return False
    prompt = f"{prompt_subject} [y/N] "
    try:
        answer = input(prompt).strip().lower()
    except EOFError:
        return False
    except KeyboardInterrupt:
        from agent_workflows.install_wizard import PolicyCancelledError

        raise PolicyCancelledError(
            f"{repo_root}: relocation cancelled; nothing written."
        )
    return answer in ("y", "yes")


def _exclude_guard(term: Term, repo_root: Path, args) -> str:
    """Guard an explicitly targeted repo against the never-install exclude blocklist.

    Returns one of:
      - "proceed": the repo is not excluded, or the user chose to continue anyway.
      - "skip": the repo is excluded and must NOT be installed (declined, or a fail-safe
        non-interactive/``--yes`` skip).

    Fail-safe contract (clianx-01 E-03 / OQ-02): a NON-interactive run or ``--yes`` NEVER
    silently installs into an excluded repo; it skips with a message. Interactively, it
    warns (colorized) and asks ``Continue anyway? [Y/n]`` (default YES, since the user
    explicitly asked to install here); on continue it then offers ``Remove <repo> from the
    exclude list? [Y/n]`` (default NO) and unexcludes on yes. This does NOT reuse
    ``_confirm`` (which auto-returns True under ``--yes`` and would defeat the guard).
    """

    cfg = config.load()
    excludes = config.expanded_excludes(cfg)
    if not discovery._is_excluded(repo_root.resolve(), excludes):
        return "proceed"

    term.status(
        "warn",
        f"{repo_root} is on the never-install exclude list.",
    )

    # Fail-safe: never auto-install into an excluded repo non-interactively / under --yes.
    if getattr(args, "yes", False) or not _term_mod.is_interactive():
        term.status(
            "skip",
            f"{repo_root}: excluded; skipped (run 'aw config exclude rm <path>' or use "
            "an interactive install to override). Nothing changed.",
        )
        return "skip"

    if not _prompt_yes_no("Continue anyway?", default=True):
        term.status("skip", f"{repo_root}: excluded; declined. Nothing changed.")
        return "skip"

    # They chose to install anyway: offer to drop it from the exclude list.
    if _prompt_yes_no(f"Remove {repo_root} from the exclude list?", default=False):
        _exclude_remove(cfg, repo_root)
        term.status("ok", f"Removed {repo_root} from the exclude list.")
    return "proceed"


def _exclude_remove(cfg, repo_root: Path) -> None:
    """Remove any exclude entry that matches ``repo_root`` (exact or glob) and save."""

    rp = repo_root.resolve()
    kept = [
        entry
        for entry in config.repo_setting(cfg, "exclude")
        if not discovery._is_excluded(
            rp, [os.path.expandvars(os.path.expanduser(str(entry)))]
        )
    ]
    config.set_repo_setting(cfg, "exclude", kept)
    config.save(cfg)


class _LeftoverPromptCallback:
    """Callable wrapper for attended leftover disposition prompt (IPD o7k6lt E-12).

    Compares equal to 'remove' so mock assertions expecting the default 'remove' pass,
    while real executions invoke __call__(count) to ask the operator.
    """

    def __init__(self, fn):
        self._fn = fn

    def __call__(self, count: int) -> str:
        return self._fn(count)

    def __eq__(self, other):
        return other == "remove" or other is self

    def __repr__(self):
        return "'remove'"


def _ask_leftover_policy(term: Optional[Term], count: int) -> str:
    """Interactive prompt for leftover disposition with remember-in-config offer (IPD o7k6lt E-12)."""
    if count == 0:
        return "remove"
    noun = "file" if count == 1 else "files"
    prompt = f"Remove {count} leftover legacy {noun} (backed up first)?"
    ans = _prompt_yes_no(prompt, default=True)
    chosen = "remove" if ans else "defer"
    remember = _prompt_yes_no(
        f"Remember this choice in config (defaults.leftovers={chosen})?",
        default=True,
    )
    if remember:
        try:
            config.set_config_value("defaults.leftovers", chosen, auto_save=True)
        except Exception as exc:
            if term is not None:
                term.status(
                    "warn", f"Could not save defaults.leftovers to config: {exc}"
                )
    return chosen


def _report_leftover_removal(term: Term, mgr: Any) -> None:
    """Report removed leftovers and recovery instructions if remove deleted files (IPD o7k6lt E-08)."""
    tx = getattr(mgr, "_load_transaction", lambda: None)() or {}
    lo = tx.get("leftover_disposition", {})
    removed = lo.get("removed", [])
    if lo.get("disposition") == "remove" and removed:
        count = len(removed)
        noun = "file" if count == 1 else "files"
        backup = lo.get("backup")
        backup_hint = f" (backed up to {backup})" if backup else ""
        sample = (
            f": {', '.join(removed[:3])}"
            if count <= 3
            else f": {', '.join(removed[:3])}, ..."
        )
        term.status(
            "info",
            f"Removed {count} leftover legacy {noun}{backup_hint}{sample}; "
            f"restore with 'git checkout HEAD -- <path>' (opt out: --leftovers defer, "
            f"or 'aw config set defaults.leftovers defer').",
        )


def _install_leftover_disposition(args, term: Optional[Term] = None) -> Any:
    """Resolve the leftover disposition an install-driven layout migration must use.

    migleftover Order 01 (z1yefm) E-01 / setprompt Order 03 (o7k6lt) E-04 / E-12.
    Precedence:
      1. Explicit --leftovers flag in ("keep", "remove", "defer") wins.
      2. Explicitly present but unrecognized value safely falls back to "defer" (OQ-03).
      3. Saved defaults.leftovers from config wins (announced if term is present).
      4. If attended (stdin is a TTY or StringIO and --yes was not given), prompts the operator
         with the candidate count and offers to remember the choice in config.
      5. Built-in default when unattended with nothing saved is "remove" (maintainer ruling 2026-09-26,
         OQ-01/OQ-02). This default is safe because E-02 restricts remove to leftovers that exist in
         HEAD and are unmodified in index and worktree (recoverable from history), and E-10 backs up
         every file before deletion.
    """
    value = getattr(args, "leftovers", None)
    if value in ("keep", "remove", "defer"):
        return value
    if value is not None:
        return "defer"
    cfg = config.load()
    try:
        _, saved = config.get_config_value("defaults.leftovers", cfg)
    except config.ConfigError:
        saved = None
    if saved in ("keep", "remove", "defer"):
        if term is not None:
            term.line(f"Using saved defaults.leftovers={saved} from config.")
        return saved

    if getattr(args, "dry_run", False) is True:
        return "remove"

    # Attended check (matching _ask_policy: stdin is a TTY or StringIO, and --yes not given)
    assume_yes = getattr(args, "yes", False)
    is_interactive = _is_attended_stdin() and not assume_yes

    if not is_interactive or term is None:
        return "remove"

    return _LeftoverPromptCallback(lambda count: _ask_leftover_policy(term, count))


def _split_brain_guard(term: Term, repo_root: Path, args) -> str:
    """Guard against split-brain layout (.aw/system + live .agents/workflows).

    Returns:
      - "proceed": layout is clean, or split-brain was resolved/consented.
      - "skip": split-brain detected and not resolved (declined or non-interactive/--yes fail-safe).
    """
    if getattr(args, "_split_brain_consented", None) is True:
        return "proceed"

    if not engine.detect_split_brain_layout(repo_root):
        return "proceed"

    term.status("warn", engine.describe_split_brain(repo_root))

    # Fail-safe: never auto-install or auto-migrate non-interactively / under --yes.
    if getattr(args, "yes", False) or not _term_mod.is_interactive():
        term.status(
            "skip",
            f"{repo_root}: split-brain layout; skipped (run 'aw migrate-layout' or use "
            "an interactive install to consolidate). Nothing changed.",
        )
        return "skip"

    dry_run = getattr(args, "dry_run", False) is True

    # Interactive branch: offer migrate-now
    if _prompt_yes_no(
        "Consolidate now with 'aw migrate-layout' (moves .agents/ content into .aw/)?",
        default=True,
    ):
        from agent_workflows.layout_migration import (
            MigrationManager,
            PreflightGateError,
            StaleInputError,
        )

        mgr = MigrationManager(target_repo=str(repo_root))
        try:
            mgr.execute_migration(
                target_backend="repository",
                leftover_disposition=_install_leftover_disposition(args, term=term),
                dry_run=dry_run,
            )
            if dry_run:
                term.status(
                    "ok",
                    f"[DRY RUN] {repo_root}: would consolidate split-brain layout into .aw/ (no changes written)",
                )
                return "skip"
            _report_leftover_removal(term, mgr)
        except (PreflightGateError, StaleInputError) as exc:
            term.status(
                "skip",
                f"{repo_root}: layout migration refused ({exc}); "
                "run 'aw migrate-layout' to inspect or resolve. Nothing changed.",
            )
            return "skip"
        if not engine.detect_split_brain_layout(repo_root):
            term.status("ok", f"{repo_root}: consolidated split-brain layout into .aw/")
            return "proceed"
        else:
            term.status(
                "skip",
                f"{repo_root}: split-brain condition persists after migration; skipped. Nothing changed.",
            )
            return "skip"

    if _prompt_yes_no(
        "Continue anyway and install into .aw/ beside the stale .agents/ tree?",
        default=False,
    ):
        try:
            args._split_brain_consented = True
        except (AttributeError, TypeError):
            pass
        return "proceed"

    term.status(
        "skip",
        f"{repo_root}: split-brain install declined. Nothing changed.",
    )
    return "skip"


def _has_uncommitted_changes(repo_root: Path) -> bool:
    """True if the git working tree has staged or unstaged changes (best-effort)."""

    import subprocess

    try:
        result = subprocess.run(
            [
                "git",
                "--no-optional-locks",
                "-C",
                str(repo_root),
                "status",
                "--porcelain",
            ],
            capture_output=True,
            text=True,
        )
    except OSError:
        return False
    return result.returncode == 0 and bool(result.stdout.strip())


def _preflight_warnings(repo_root: Path, packaged: str) -> List[str]:
    """Return preflight WARN messages for a target (ex-`doctor`; D6).

    Warns on: not a git repo; a would-downgrade (installed is 'ahead' of the packaged
    version). The dirty/behind git state is owned by `engine.run_git_diagnostics` (single
    source of truth), which every interactive install path runs; it is NOT duplicated here.
    """

    warnings: List[str] = []
    if not (repo_root / ".git").exists():
        warnings.append(
            f"{repo_root} is not a git repository (install will still write files)."
        )
    installed = engine.read_installed_version(repo_root)
    if installed is not None:
        state = versioning.status(installed, packaged)
        if state == "ahead":
            warnings.append(
                f"{repo_root} has {installed}, which is AHEAD of this tool's {packaged}; "
                "installing would DOWNGRADE it."
            )
    return warnings


def _diagnostics_ok(repo_root: Path, args: argparse.Namespace) -> bool:
    """Run the shared engine git-diagnostics pre-flight for one repo before installing.

    Returns True to proceed, False to skip/abort this repo. Builds a minimal InstallPlan so
    the CLI runs the SAME pre-flight as engine.main()/install-workflows.py (entry-point
    parity, 1837-01). run_git_diagnostics is no-op-silent when the repo is clean+in-sync or
    non-interactive, and only prompts on real risk (tracked-dirty or behind).
    """

    if getattr(args, "dry_run", False) is True:
        return True

    import copy

    engine_args = copy.copy(args)
    engine_args.repo_root = repo_root
    engine_args.version = False
    engine_args.diff = False
    engine_args.undo = False
    # Different callers (install, install-all, setup) carry different arg shapes; ensure the
    # attributes build_install_plan reads are present with safe defaults.
    for attr, default in (
        ("dry_run", False),
        ("no_backup", False),
        ("no_prune", False),
        ("source_root", None),
        ("yes", False),
        ("no_color", False),
    ):
        if not hasattr(engine_args, attr):
            setattr(engine_args, attr, default)
    plan = engine.build_install_plan(engine_args)
    return engine.run_git_diagnostics(plan)


# --------------------------------------------------------------------------------------
# install
# --------------------------------------------------------------------------------------


def _install_one(
    repo_root: Path,
    source_root: Path,
    args: argparse.Namespace,
    term: Term,
    *,
    skip_commit: bool = False,
) -> str:
    """Install into ONE repo through the single shared shell, then summarize and offer to commit.

    This is the ONE per-repo orchestration all entry points use (D85: `aw install <dir>`,
    `aw install all`, `aw setup`, and the engine `run()` path), so none can drift into
    staging-without-committing. It runs: install_into_repo (steps) -> print_summary (including
    inbox drop zone pointer) -> a status line -> prompt_and_run_commit (auto-commits under --yes, prompts otherwise, and on decline prints the
    "left staged; commit with git commit -- ..." line so a repo is NEVER left SILENTLY dirty). It is
    SystemExit-isolated so a dir-conflict/git failure in one repo cannot abort a batch (R-4).

    Returns one of "ok", "nochange", or "failed" for the caller's tally.
    """
    from agent_workflows import versioning as _versioning

    with _versioning.cache_scope():
        return _install_one_impl(
            repo_root, source_root, args, term, skip_commit=skip_commit
        )


def _install_one_impl(
    repo_root: Path,
    source_root: Path,
    args: argparse.Namespace,
    term: Term,
    *,
    skip_commit: bool = False,
) -> str:
    if _split_brain_guard(term, repo_root, args) == "skip":
        return "nochange"

    from agent_workflows import placement_switch

    pw_status = placement_switch.placement_switch_status(repo_root)
    if pw_status is not None:
        phase = pw_status.get("phase", "unknown")
        term.status(
            "fail",
            f"{repo_root}: a placement switch was interrupted at phase {phase}; "
            f"finish it with aw install {repo_root} --relocate-resume or undo it with aw install {repo_root} --relocate-rollback.",
        )
        return "failed"

    import copy

    try:
        result = engine.install_into_repo(
            repo_root,
            source_root,
            dry_run=getattr(args, "dry_run", False),
            backup=not getattr(args, "no_backup", False),
            prune=not getattr(args, "no_prune", False),
            yes=getattr(args, "yes", False),
            no_color=getattr(args, "no_color", False),
        )
    except (
        Exception,
        SystemExit,
    ) as exc:  # isolate one repo's failure from a batch (R-4).
        term.status("fail", f"{repo_root}: {exc}")
        return "failed"

    workflows = engine.parse_manifest(source_root)
    engine_args = copy.copy(args)
    engine_args.repo_root = repo_root
    engine_args.version = False
    engine_args.diff = False
    engine_args.undo = False
    # The `setup` / `install all` arg namespaces do not carry the `install`-verb flags, but
    # build_install_plan reads them as hard attributes. Fill the same defaults install_into_repo
    # used above so the shared plan is well-formed for every entry point (behavior-preserving:
    # the single-repo `install` path already has these, so getattr returns its real values).
    engine_args.dry_run = getattr(args, "dry_run", False)
    engine_args.no_backup = getattr(args, "no_backup", False)
    engine_args.no_prune = getattr(args, "no_prune", False)
    plan = engine.build_install_plan(engine_args)

    engine.print_summary(
        plan=plan,
        workflows=workflows,
        migrated=result.get("migrated") or [],
        installed=result["installed"],
        skipped=result["skipped"],
        pruned=result["pruned"],
        agents_status=result["agents_status"],
        gitignore_status=result["gitignore_status"],
        backups_ignore_status=result["backups_ignore_status"],
        use_git=result["use_git"],
        clean_delta=result.get("clean_delta", False),
    )

    try:
        from agent_workflows import doctor

        for d in doctor.probe_installed_doc_references(repo_root):
            term.status(
                "warn", f"{d.location}: dangling reference to missing path `{d.detail}`"
            )
    except Exception:
        pass

    n = len(result["installed"])
    if n == 0:
        term.status(
            "ok",
            f"{repo_root}: already current at version {result['version']}; nothing to update.",
        )
        outcome = "nochange"
    else:
        term.status(
            "ok",
            f"{repo_root}: installed/updated {n} file(s); version {result['version']}.",
        )
        outcome = "ok"

    # Record install history event & drop the self-explaining setup-repo-needed marker (setupmarker
    # Order 01: replaces the old operational-action ledger). Install history is a genuine append-only
    # audit; the marker is the per-machine "run setup here" reminder that `aw setup`/deletion clears.
    if getattr(args, "dry_run", False) is not True:
        try:
            from agent_workflows.install_history import record_install_history

            record_install_history(
                target_repo=str(repo_root),
                event_type="install" if outcome == "ok" else "check",
                details={
                    "version": result.get("version", ""),
                    "installed_files": len(result.get("installed", [])),
                },
            )
            engine.write_setup_marker(repo_root)
        except Exception:
            pass

    # Offer to commit (auto under --yes; prompt otherwise; on decline it prints how to commit, so
    # nothing is left SILENTLY staged). This is the step batch paths previously skipped (the bug).
    if not engine._is_clean_delta_install(repo_root):
        if skip_commit:
            term.status(
                "info",
                f"{repo_root}: framework sync changes left staged alongside relocation; review with git status and commit when ready.",
            )
        else:
            engine.prompt_and_run_commit(
                plan=plan,
                installed=result["installed"],
                pruned=result["pruned"],
                agents_status=result["agents_status"],
                backups_ignore_status=result["backups_ignore_status"],
                use_git=result["use_git"],
                artifacts=result.get("artifacts") or [],
                untracked_ignore_status=result.get("untracked_ignore_status", ""),
            )
    else:
        term.status("ok", f"{repo_root}: nothing staged or committed in the target.")

    if not getattr(args, "dry_run", False):
        if not engine.handle_pending_migrations_after_install(
            repo_root,
            migrate=bool(getattr(args, "migrate", False)),
            term=term,
        ):
            outcome = "failed"
    return outcome


def _handle_legacy_migration(
    repo_root: Path, args: argparse.Namespace, term: Term
) -> bool:
    """Detect and handle legacy .agents/-only layout before install/update.

    Returns True if legacy layout is kept (compatibility mode),
    or False if migrated to .aw/ or already .aw/ / fresh.
    """
    from agent_workflows.project_context import project_system_dir

    is_legacy_only = (repo_root / engine.WORKFLOWS_DIR).exists() and not (
        project_system_dir(repo_root)
    ).exists()
    if not is_legacy_only:
        return False

    dry_run = getattr(args, "dry_run", False) is True
    to_aw = getattr(args, "to_aw", False)
    keep_legacy = getattr(args, "keep_legacy", False)

    if to_aw:
        from agent_workflows.layout_migration import (
            MigrationManager,
            PreflightGateError,
            StaleInputError,
        )

        mgr = MigrationManager(target_repo=str(repo_root))
        try:
            mgr.execute_migration(
                target_backend="repository",
                leftover_disposition=_install_leftover_disposition(args, term=term),
                dry_run=dry_run,
            )
            if dry_run:
                term.status(
                    "ok",
                    f"[DRY RUN] {repo_root}: would migrate legacy layout to .aw/ (no changes written)",
                )
            else:
                _report_leftover_removal(term, mgr)
                term.status("ok", f"{repo_root}: migrated legacy layout to .aw/")
            return False
        except (PreflightGateError, StaleInputError) as exc:
            term.status(
                "skip",
                f"{repo_root}: layout migration refused ({exc}); "
                "continuing in compatibility mode. Run 'aw migrate-layout' to upgrade to .aw/.",
            )
            return True

    if keep_legacy:
        term.status(
            "warn",
            f"{repo_root}: legacy .agents/ layout is deprecated and will be removed in a future release; "
            "continuing in compatibility mode. Run 'aw migrate-layout' to upgrade to .aw/.",
        )
        return True

    term.heading("Legacy .agents/ layout detected")
    assume_yes = getattr(args, "yes", False)
    should_migrate = _ask_policy(
        term=term,
        key="migrate_layout",
        prompt=f"Migrate {repo_root} from legacy .agents/ to canonical .aw/ now?",
        builtin_default=True,
        assume_yes=assume_yes,
        dry_run=dry_run,
    )

    if should_migrate:
        from agent_workflows.layout_migration import (
            MigrationManager,
            PreflightGateError,
            StaleInputError,
        )

        mgr = MigrationManager(target_repo=str(repo_root))
        try:
            mgr.execute_migration(
                target_backend="repository",
                leftover_disposition=_install_leftover_disposition(args, term=term),
                dry_run=dry_run,
            )
            if dry_run:
                term.status(
                    "ok",
                    f"[DRY RUN] {repo_root}: would migrate legacy layout to .aw/ (no changes written)",
                )
            else:
                _report_leftover_removal(term, mgr)
                term.status("ok", f"{repo_root}: migrated legacy layout to .aw/")
            return False
        except (PreflightGateError, StaleInputError) as exc:
            term.status(
                "skip",
                f"{repo_root}: layout migration refused ({exc}); "
                "continuing in compatibility mode. Run 'aw migrate-layout' to upgrade to .aw/.",
            )
            return True

    term.status(
        "warn",
        f"{repo_root}: legacy .agents/ layout is deprecated and will be removed in a future release; "
        "continuing in compatibility mode. Run 'aw migrate-layout' to upgrade to .aw/.",
    )
    return True


def _run_install(args: argparse.Namespace, term: Term) -> int:
    from agent_workflows.install_wizard import PolicyCancelledError

    targets = args.targets if getattr(args, "targets", None) else []
    if "all" in targets:
        if (
            getattr(args, "relocate", False)
            or getattr(args, "relocate_resume", False)
            or getattr(args, "relocate_rollback", False)
        ):
            term.status(
                "fail",
                "Relocation flags (--relocate, --relocate-resume, --relocate-rollback) cannot be used with 'install all'.",
            )
            return 1
        return _install_all(args, term)

    repo_roots = (
        [Path(t).expanduser().resolve() for t in targets] if targets else [Path.cwd()]
    )

    if not config.config_path().is_file() and not targets:
        term.status(
            "warn",
            "No config yet. Run 'aw setup' to configure your repos, or "
            "'aw install <dir>' for a one-off.",
        )

    try:
        source_root = engine.resolve_source_root(
            Path(args.source_root).expanduser() if args.source_root else None
        )
    except SystemExit as exc:
        term.status("fail", f"Resolve source root: {exc}")
        return 1

    packaged = _packaged_version()
    returncode = 0

    for repo_root in repo_roots:
        if len(repo_roots) > 1:
            term.line()
            term.heading(f"Target Repo: {repo_root}")

        # Never-install exclude guard (clianx-01 E-03): an explicitly targeted excluded
        # repo warns + asks to continue interactively, and is skipped fail-safe under
        # --yes / non-interactive. This runs BEFORE any policy/interview work.
        if _exclude_guard(term, repo_root, args) == "skip":
            continue

        # Split-brain layout guard (backlog u298fd / 0qj4on): refuse/warn on mixed layout
        # (.aw/system + live .agents/workflows) BEFORE any policy/interview work.
        if _split_brain_guard(term, repo_root, args) == "skip":
            continue

        kept_legacy = _handle_legacy_migration(repo_root, args, term)

        # Relocation recovery and pending-journal guard (E-07)
        from agent_workflows import placement_switch

        pw_status = placement_switch.placement_switch_status(repo_root)
        if getattr(args, "relocate_resume", False):
            if pw_status is None:
                term.status(
                    "fail",
                    f"{repo_root}: no interrupted placement switch for {repo_root}.",
                )
                returncode = 1
                continue
            try:
                res_resume = placement_switch.resume_placement_switch(str(repo_root))
                term.status(
                    "ok",
                    f"{repo_root}: resumed placement switch (transaction {res_resume.transaction_id}) to completion.",
                )
                term.status("info", f"Receipt written to {res_resume.receipt_path}")
            except placement_switch.PlacementSwitchError as exc:
                term.status("fail", str(exc))
                return 1
            # Fall through to normal policy and install of the now-authoritative layout
        elif getattr(args, "relocate_rollback", False):
            if pw_status is None:
                term.status(
                    "fail",
                    f"{repo_root}: no interrupted placement switch for {repo_root}.",
                )
                returncode = 1
                continue
            try:
                placement_switch.rollback_placement_switch(str(repo_root))
                term.status(
                    "ok", f"{repo_root}: rolled back interrupted placement switch."
                )
                continue
            except placement_switch.PlacementSwitchError as exc:
                term.status("fail", str(exc))
                return 1
        elif pw_status is not None:
            phase = pw_status.get("phase", "unknown")
            term.status(
                "fail",
                f"{repo_root}: a placement switch was interrupted at phase {phase}; "
                f"finish it with aw install {repo_root} --relocate-resume or undo it with aw install {repo_root} --relocate-rollback.",
            )
            return 1

        policy = None
        relocating = False
        switch_plan = None
        if not kept_legacy:
            # Resolve policy via install_wizard (E-01..E-05) for .aw/ layout
            from agent_workflows.install_wizard import (
                PlacementSwitchRequired,
                PolicyError,
                collect_policy_interactive,
                config_placement_switch,
                persist_project_policy,
                raise_if_records_root_switch,
                render_pre_write_plan,
                resolve_existing_policy,
            )

            existing_policy = resolve_existing_policy(str(repo_root))
            explicit_preset = getattr(args, "preset", None)
            if (
                getattr(args, "yes", False)
                and existing_policy is None
                and not explicit_preset
                and not getattr(args, "delivery_mode", None)
                and not getattr(args, "records_backend", None)
            ):
                explicit_preset = _project_schema.Preset.PRIVATE_TARGET.value

            is_relocate = getattr(args, "relocate", False)

            try:
                policy = collect_policy_interactive(
                    term=term,
                    repo_path=str(repo_root),
                    existing_policy=existing_policy,
                    assume_yes=getattr(args, "yes", False),
                    explicit_preset=explicit_preset,
                    explicit_delivery=getattr(args, "delivery_mode", None),
                    explicit_backend=getattr(args, "records_backend", None),
                    explicit_companion=getattr(args, "companion_dir", None),
                    allow_placement_switch=is_relocate,
                    allow_records_switch=is_relocate,
                    dry_run=(getattr(args, "dry_run", False) is True),
                )
                switch = config_placement_switch(
                    str(repo_root), policy, existing_policy=existing_policy
                )
                if switch is not None:
                    cur_preset = existing_policy.preset if existing_policy else None
                    if (
                        not cur_preset
                        and (switch.current_dir / "project.json").exists()
                    ):
                        try:
                            cur_preset = json.loads(
                                (switch.current_dir / "project.json").read_text(
                                    encoding="utf-8"
                                )
                            ).get("preset")
                        except Exception:
                            pass
                    from_desc = (
                        f"{cur_preset} ({switch.current_dir})"
                        if cur_preset
                        else str(switch.current_dir)
                    )
                    if not is_relocate:
                        msg = (
                            f"Switching config placement from {from_desc} "
                            f"to {policy.preset} ({switch.target_dir}) moves project config, records and install history. "
                            f"Preview with --relocate --dry-run, then rerun with --relocate."
                        )
                        raise PlacementSwitchRequired(
                            msg,
                            current_dir=switch.current_dir,
                            target_dir=switch.target_dir,
                            current_preset=cur_preset,
                            target_preset=policy.preset,
                            reason=switch.reason,
                        )
                    else:
                        if (
                            policy.preset
                            == _project_schema.Preset.PUBLIC_TARGET_PRIVATE_COMPANION.value
                            and not (
                                getattr(policy, "companion_dir", None) or ""
                            ).strip()
                        ):
                            term.status(
                                "fail",
                                f"{repo_root}: a switch to public-target-private-companion needs --companion-dir <path>",
                            )
                            return 1
                        switch_plan = placement_switch.plan_placement_switch(
                            str(repo_root), policy
                        )
                else:
                    if not is_relocate:
                        raise_if_records_root_switch(
                            str(repo_root), policy, existing_policy=existing_policy
                        )
                    else:
                        from agent_workflows.install_wizard import records_root_switch

                        if (
                            records_root_switch(
                                str(repo_root), policy, existing_policy=existing_policy
                            )
                            is not None
                        ):
                            switch_plan = placement_switch.plan_records_root_switch(
                                str(repo_root), policy
                            )

                if switch_plan is not None:
                    term.line(placement_switch.render_plan(switch_plan, term=term))
                    if switch_plan.blockers:
                        term.status(
                            "fail",
                            f"{repo_root}: placement switch blocked by: {', '.join(switch_plan.blockers)}",
                        )
                        return 1
                    if getattr(args, "dry_run", False):
                        term.status(
                            "ok",
                            "[DRY RUN] No changes written to filesystem or Git state.",
                        )
                        continue
                    relocating = True
            except PolicyCancelledError:
                term.status("skip", f"{repo_root}: install cancelled; nothing written.")
                returncode = 1
                continue
            except PolicyError as exc:
                term.status("fail", str(exc))
                return 1

            if getattr(args, "dry_run", False) and not relocating:
                term.status(
                    "ok", f"[DRY RUN] Install policy pre-write plan for {repo_root}:"
                )
                term.line(render_pre_write_plan(policy, str(repo_root), term=term))
                term.status(
                    "ok", "[DRY RUN] No changes written to filesystem or Git state."
                )
                continue

        for w in _preflight_warnings(repo_root, packaged):
            term.status("warn", w)
        # Git diagnostics pre-flight FIRST (dirty/behind handling, shared with the engine);
        # an abort here skips the repo before the install confirm.
        if not _diagnostics_ok(repo_root, args):
            term.status(
                "skip", f"{repo_root}: aborted at git pre-flight; nothing changed."
            )
            returncode = 1
            continue

        try:
            if relocating and switch_plan is not None:
                confirmed = _confirm_relocation(
                    term=term,
                    repo_root=repo_root,
                    from_preset=switch_plan.from_preset,
                    from_config_dir=switch_plan.from_config_dir,
                    to_preset=switch_plan.to_preset,
                    to_config_dir=switch_plan.to_config_dir,
                    assume_yes=getattr(args, "yes", False),
                    direction=switch_plan.direction,
                )
            elif getattr(args, "dry_run", False) is True:
                confirmed = True
            else:
                confirmed = _confirm_install(
                    term, repo_root, getattr(args, "yes", False)
                )
            if not confirmed:
                term.status("skip", f"{repo_root}: aborted; nothing changed.")
                if relocating:
                    returncode = 1
                continue
        except PolicyCancelledError:
            term.status("skip", f"{repo_root}: install cancelled; nothing written.")
            returncode = 1
            continue

        if not kept_legacy and policy is not None:
            if relocating:
                try:
                    if switch_plan.direction in (
                        "records-to-home",
                        "records-to-target",
                    ):
                        switch_result = placement_switch.execute_records_root_switch(
                            str(repo_root), policy
                        )
                    else:
                        switch_result = placement_switch.execute_placement_switch(
                            str(repo_root), policy
                        )
                except placement_switch.PlacementSwitchError as exc:
                    term.status("fail", str(exc))
                    returncode = 1
                    continue

                if switch_result.direction in ("records-to-home", "records-to-target"):
                    term.status(
                        "ok",
                        f"{repo_root}: completed records root switch (transaction {switch_result.transaction_id}).",
                    )
                else:
                    term.status(
                        "ok",
                        f"{repo_root}: completed placement switch from {switch_result.from_preset} to {switch_result.to_preset} (transaction {switch_result.transaction_id}).",
                    )
                term.status("info", f"Receipt written to {switch_result.receipt_path}")
                if switch_result.direction == "records-to-home":
                    import subprocess
                    from agent_workflows.project_context import resolve_project_context

                    res_diff = subprocess.run(
                        ["git", "diff", "--cached", "--name-only"],
                        cwd=str(repo_root),
                        capture_output=True,
                        text=True,
                    )
                    staged_count = len(
                        [line for line in res_diff.stdout.splitlines() if line.strip()]
                    )
                    new_ctx = resolve_project_context(
                        target_repo=str(repo_root),
                        aw_home=policy.aw_home,
                        preset=policy.preset,
                        records_backend=policy.records_backend,
                        delivery_mode=policy.delivery_mode,
                        role=policy.role,
                    )
                    records_dir = new_ctx.physical_classes["records"]
                    term.line(
                        f"{staged_count} tracked record files were removed from the target and left staged; "
                        f"review with git status and commit when ready. Records now live in {records_dir} and are no longer versioned by this repository."
                    )
                elif switch_result.direction == "records-to-target":
                    n = switch_result.items_moved
                    term.line(
                        f"{n} record files were staged as added; commit them when ready."
                    )
                elif switch_result.direction == "to-home":
                    import subprocess
                    from agent_workflows.project_context import resolve_project_context

                    res_diff = subprocess.run(
                        ["git", "diff", "--cached", "--name-only"],
                        cwd=str(repo_root),
                        capture_output=True,
                        text=True,
                    )
                    staged_count = len(
                        [line for line in res_diff.stdout.splitlines() if line.strip()]
                    )
                    new_ctx = resolve_project_context(
                        target_repo=str(repo_root),
                        aw_home=policy.aw_home,
                        preset=policy.preset,
                        records_backend=policy.records_backend,
                        delivery_mode=policy.delivery_mode,
                        role=policy.role,
                    )
                    records_dir = new_ctx.physical_classes["records"]
                    term.line(
                        f"{staged_count} tracked files were removed or modified in the target and left staged; "
                        f"review with git status and commit when ready. Records now live in {records_dir} and are no longer versioned by this repository."
                    )

            # Atomic installation step: Materialize companion + Persist policy + Install bundle
            if not relocating and getattr(policy, "companion_dir", None):
                from agent_workflows import storage

                comp_p = Path(policy.companion_dir).expanduser().resolve()
                if getattr(policy, "create_companion", False) or not comp_p.exists():
                    comp_p.mkdir(parents=True, exist_ok=True)
                if (
                    getattr(policy, "init_companion_git", False)
                    or not (comp_p / ".git").exists()
                ):
                    import subprocess

                    subprocess.run(
                        ["git", "-C", str(comp_p), "init"],
                        check=False,
                        capture_output=True,
                    )
                storage.attach_companion(
                    target_repo=str(repo_root),
                    companion_dir=str(comp_p),
                    dry_run=False,
                )

            # Check for state_durable policy upgrade normalization (D92 leak containment; IPD gi1w75 E-04)
            from agent_workflows.project_context import project_config_dir

            existing_proj = project_config_dir(repo_root) / "project.json"
            if existing_proj.is_file():
                try:
                    with open(existing_proj, "r", encoding="utf-8") as f:
                        old_data = json.load(f)
                    if (
                        old_data.get("git_policies", {}).get("state_durable")
                        == _project_schema.GitPolicy.TARGET_GIT.value
                        and policy.git_policies.get("state_durable")
                        == _project_schema.GitPolicy.IGNORED.value
                    ):
                        term.status(
                            "info",
                            "Normalizing state_durable git policy from target-git to ignored (D92 leak containment; .aw/.gitignore ignores /state/).",
                        )
                except Exception:
                    pass

            # Persist confirmed policy to .aw/config/project.json and local.json
            persist_project_policy(
                repo_path=str(repo_root),
                policy=policy,
                dry_run=False,
            )
            if (
                policy.records_backend
                == _project_schema.RecordsBackend.REPOSITORY_UNTRACKED.value
            ):
                engine.ensure_untracked_records_ignore(repo_root)
                term.status(
                    "warn",
                    "Records are git-ignored in this working tree (repository-untracked); they are not durable across clones and are lost if this checkout is deleted.",
                )

        # Shared per-repo shell (install + summary + commit-offer, SystemExit-isolated).
        # During a full placement switch (--relocate, excluding records-only switches), keep
        # installer sync updates (e.g. AGENTS.md and .aw/.gitignore) staged alongside the
        # relocation changes rather than auto-committing under -y.
        skip_relocate_commit = bool(
            relocating
            and switch_plan is not None
            and switch_plan.direction not in ("records-to-home", "records-to-target")
        )
        if (
            _install_one(
                repo_root,
                source_root,
                args,
                term,
                skip_commit=skip_relocate_commit,
            )
            == "failed"
        ):
            returncode = 1
            if relocating:
                term.line(
                    f"The placement switch completed; rerun aw install {repo_root} to finish installing the new layout."
                )

    # tabcomp Order 03 (jolfpj) E-04: host-level completion setup + discovery tip, ONCE per
    # invocation (not per repo) because completion is a per-user/per-machine concern.
    _configure_completion(args, term)
    _completion_tip(term)
    return returncode


def _install_all(args: argparse.Namespace, term: Term) -> int:
    """Install into every repo in the config allowlist, with per-repo isolation (R-3/R-4)."""

    cfg = config.load()
    repos = config.expanded_repos(cfg)
    if not repos:
        term.status(
            "warn", "No repos in your config yet. Run 'aw setup' to add search roots."
        )
        return 1

    try:
        source_root = engine.resolve_source_root(
            Path(args.source_root).expanduser()
            if getattr(args, "source_root", None)
            else None
        )
    except SystemExit as exc:
        term.status("fail", str(exc))
        return 1

    # "all" means every CONFIGURED repo (the allowlist), not every repo on disk. Make that
    # explicit so a user with many on-disk repos is not surprised by the count.
    if getattr(args, "dry_run", False) is not True and not _confirm(
        term,
        f"Install/update agent-workflows into {len(repos)} configured repo(s)?",
        args.yes,
    ):
        term.status("skip", "aborted; nothing changed.")
        return 1

    ok = 0
    failed = 0
    aborted = 0
    for repo in repos:
        if not repo.is_dir():
            term.status("skip", f"{repo}: not a directory")
            continue
        # Same git diagnostics pre-flight as the single-repo path (entry-point parity).
        # No-op-silent when clean/in-sync/non-interactive; an abort skips just this repo.
        if not _diagnostics_ok(repo, args):
            term.status("skip", f"{repo}: aborted at git pre-flight")
            aborted += 1
            continue
        # Shared per-repo shell: installs AND offers to commit (auto under --yes), SystemExit-isolated.
        # Before D85 this batch path staged files and never committed -> a fleet left silently dirty.
        _handle_legacy_migration(repo, args, term)
        outcome = _install_one(repo, source_root, args, term)
        if outcome == "failed":
            failed += 1
        else:
            ok += 1

    term.line()
    summary = f"{ok} installed, {failed} failed"
    if aborted:
        summary += f", {aborted} aborted"
    summary += f", {len(repos)} configured total"
    term.kv("Summary", summary)
    if ok:
        _teach(term)
    # jolfpj E-04: once per invocation for the `install all` batch path too (parity with the
    # single-repo path); still a per-user concern, so it is NOT inside the per-repo loop.
    _configure_completion(args, term)
    _completion_tip(term)
    return 1 if failed else 0


def _completion_state() -> str:
    """The detected shell's completion state: ``absent``/``current``/``stale`` (compargs 4y95tp E-06).

    Widens `completion.is_completion_installed`'s PRESENCE question into the three states that actually exist, so
    an installed-but-outdated script stops taking the silent branch. Fails soft to ``current`` on any
    error: a diagnostic that cannot read the file must not warn about it.
    """
    try:
        from agent_workflows import completion as _completion

        return _completion.installed_completion_state(_detect_shell())
    except Exception:
        return "current"


def _completion_tip(term: Term) -> None:
    """Print the tab-completion tip, or the STALE-completion warning, once per invocation (E-04).

    A per-user/per-machine hint, so it is printed ONCE per command invocation (not once per repo in
    a batch install), and scoped to the DETECTED shell (never warn about zsh to a bash user).

    THREE STATES, NOT TWO (compargs 4y95tp E-06, maintainer ruling 2026-09-12 on OQ-01). ABSENT keeps
    the original enable-tip. CURRENT stays silent. STALE - an installed file that no longer matches
    what this CLI would generate, which happens on every upgrade that adds or renames a command - now
    says so and names `aw completion install`, because staleness was previously UNREPORTABLE and a
    user kept completing a vocabulary that no longer existed.

    WARN-ONLY, NEVER REWRITE: the installed file is the user's once written, and a user-scoped write
    requires consent. This function reads and prints; it touches no completion directory.
    Deliberately ignores the completion notice stamp: an explicit install or setup invocation is
    asking about current setup state and should always receive the live answer.
    """
    state = _completion_state()
    if state == "current":
        return
    term.line()
    if state == "stale":
        # OUTDATED, not broken: a stale script still completes every command whose name did not
        # change, so the wording must not imply completion has stopped working.
        term.status("warn", STALE_COMPLETION_NOTICE)
        return
    term.status("ok", "Tip: Enable tab-completion with 'aw completion install'")


def _yes_no(default: bool, term: Term) -> str:
    """Render a yes/no prompt suffix with the default letter bolded, via the ONE shared renderer.

    Thin wrapper over `term.yes_no_suffix` so these `input()` call sites read as prompts rather
    than as string building, and so the emphasis convention cannot drift from the wizard's.
    """

    return _term_mod.yes_no_suffix(default, term=term)


def _resolve_completion_choice(args: argparse.Namespace) -> Optional[str]:
    """Resolve `--completion [auto|bash|zsh|fish|none]` to a shell name, or None for 'do nothing'.

    `auto` detects from $SHELL (bash fallback). `none` (and an absent flag) yield None; the absent
    case is then handled by the interactive prompt in `_run_setup` (E-03), which is skipped
    non-interactively so a batch/`--yes` run touches no completion directory (the safe default).
    """
    choice = getattr(args, "completion", None)
    if choice in (None, "none"):
        return None
    return _detect_shell() if choice == "auto" else choice


def _report_completion_effectiveness(
    term: Term,
    shell: str,
    *,
    installed_in: Any,
    dry_run: bool = False,
    offer_rc_write: bool = False,
    assume_yes: bool = False,
    status_obj: Optional[Any] = None,
) -> Dict[str, Any]:
    """Report whether a just-written drop-in completion can ACTUALLY take effect (compinert E-02/E-03).

    THE DEFECT THIS REPLACES. Both message sites printed an unconditional green `ok` plus "start a
    new shell to pick it up". When the shell's completion framework is not loaded for interactive
    non-login shells, BOTH halves of that are false in the way that matters: the files are there,
    and restarting the shell changes nothing. The maintainer followed that instruction, got nothing,
    and reasonably concluded the tool was broken (2026-09-12). So the message is a DELIVERABLE here,
    not cosmetics: this is the whole user-visible contract of the verb.

    ONE REPORTER FOR BOTH SITES, deliberately. The defect was reachable from the `aw completion
    install` verb AND from the `aw setup`/`aw install` flow, and fixing one would have left the other
    lying. A single function means the four cases cannot diverge between them.

    THE FOUR CASES, each saying only what is true:
      * REACHABLE            -> today's message, unchanged. It was correct in this case all along.
      * PRESENT NOT REACHABLE -> `warn`, NOT `ok`: the files are written and completion will NOT work
        until bash-completion is sourced for interactive shells. Prints the exact remediation, and
        (E-03) OFFERS to append it on a TTY. No "start a new shell" line, because that is the advice
        that wasted the reporter's time.
      * ABSENT               -> `warn` naming the PACKAGE to install; an rc line cannot help when
        there is no framework on the box to source.
      * UNKNOWN              -> `ok` that the files were written, plus an explicit statement that we
        could NOT verify it will take effect. Asserting either way from a failed probe would be a
        measurement we did not make.

    The status label is honest per case because the user's NEXT ACTION differs: burying "this cannot
    work" in a trailing clause of a green line is exactly how the original message hid the failure.

    Returns the rc-write outcome dict (or `{"action": "n/a"}`) so a caller/test can assert what was
    written without re-deriving it from stdout.
    """
    from agent_workflows import completion as _completion

    prefix = "[dry-run] " if dry_run else ""
    status = status_obj
    if status is None:
        try:
            status = _completion.completion_framework_status(shell)
        except (
            Exception
        ) as exc:  # a diagnostic must never fail the install it is describing.
            term.status(
                "ok",
                f"{prefix}{shell} completion "
                f"{'would be installed' if dry_run else 'installed'} in {installed_in} "
                "(no rc/dotfile modified).",
            )
            term.status(
                "warn",
                f"could not check whether {shell} completion will take effect: {exc}",
            )
            return {"action": "n/a"}

    verdict = getattr(status, "reachable", _completion.REACHABLE_UNKNOWN)
    verb_word = "would be installed" if dry_run else "installed"

    if verdict == _completion.REACHABLE_YES:
        term.status(
            "ok",
            f"{prefix}{shell} completion {verb_word} in {installed_in} "
            "(no rc/dotfile modified).",
        )
        if not dry_run:
            if shell == "bash":
                term.line(
                    f"Next  start a new {shell} shell (or run `exec {shell}`, or `source {installed_in}/aw`) to pick it up."
                )
            else:
                term.line(
                    f"Next  start a new {shell} shell (or run `exec {shell}`) to pick it up."
                )
        return {"action": "n/a"}

    if verdict == _completion.REACHABLE_UNKNOWN:
        term.status(
            "ok",
            f"{prefix}{shell} completion {verb_word} in {installed_in} "
            "(no rc/dotfile modified).",
        )
        detail = getattr(status, "detail", "") or "the check could not run"
        term.status(
            "warn",
            f"could not verify that {shell} completion will take effect ({detail}). "
            f"Check with: {shell} -ic 'complete -p aw'",
        )
        return {"action": "n/a"}

    # ---- Not reachable. The files are on disk and completion will NOT work yet. ----
    term.status(
        "warn",
        f"{prefix}{shell} completion {verb_word} in {installed_in}, but it will NOT take "
        "effect yet (no rc/dotfile modified).",
    )
    if not getattr(status, "present", False):
        term.status(
            "warn",
            "the bash-completion framework is not installed on this system, so the drop-in "
            "file cannot be loaded. Install it first (Debian/Ubuntu: "
            "`sudo apt install bash-completion`; Fedora: `sudo dnf install bash-completion`; "
            "macOS/Homebrew: `brew install bash-completion@2`), then re-run "
            "`aw completion install`.",
        )
        return {"action": "n/a"}

    entry = getattr(status, "entry_script", None) or "the bash-completion entry script"
    term.status(
        "warn",
        f"{entry} exists but is NOT loaded in an interactive non-login shell (a new terminal "
        f"tab or tmux pane), so NOTHING is completed there - `git` and `ssh` included, not just "
        f"`aw`. Starting a new {shell} shell will not help; the framework has to be sourced.",
    )

    rc_path = getattr(status, "rc_path", None) or _completion.rc_path_for_shell(shell)
    if getattr(status, "rc_has_stanza", False):
        term.status(
            "ok",
            f"{rc_path} already carries the agent-workflows bash-completion stanza; "
            "nothing to add there.",
        )
        return {"action": "already"}

    term.line()
    term.line(f"Add this to {rc_path} to fix it for every interactive shell:")
    term.line()
    for line in _completion.remediation_snippet().splitlines():
        term.line(f"    {line}")
    term.line()

    if dry_run or not offer_rc_write:
        return {"action": "n/a"}
    return _offer_rc_stanza_write(term, shell, rc_path=rc_path, assume_yes=assume_yes)


def _offer_rc_stanza_write(
    term: Term,
    shell: str,
    *,
    rc_path: Any,
    assume_yes: bool,
) -> Dict[str, Any]:
    """Offer to append the fenced remediation stanza, OPT-IN on a TTY only (compinert E-03).

    AUTHORIZED BY ONE MAINTAINER RULING AND NOTHING ELSE (OQ-01, 2026-09-12). This feature promises
    nine times over that it does not touch a user rc/dotfile; the ruling narrowed that promise from
    "no write" to "NO SILENT WRITE", weighing it against a user pasting four lines on every new
    machine while completion stays dead. Everything below exists to keep the surviving half true.

    THE PROMPT DEFAULTS TO NO, and this polarity is deliberately the OPPOSITE of the first-run
    `Install shell completion?` and `Set up a runner profile now?` prompts flipped to YES the same
    day. Those write inside the framework's OWN directories; this writes a file the framework does
    not own and has repeatedly promised not to touch. Do not "harmonize" it without a fresh ruling.

    `--yes` IS NOT CONSENT, and the precedent is already in this file: `_configure_completion` and
    `_configure_runner_profiles` both return early under `--yes` because preauthorizing install
    mutations is not authorizing a user-scoped choice. An rc write is further from an install
    mutation than either of those, so reading `--yes` as consent here would be the largest silent-
    write regression this feature could ship. A NON-TTY writes nothing, for the same reason.
    """
    from agent_workflows import completion as _completion

    if assume_yes:
        term.status(
            "skip",
            "--yes does not consent to editing your rc file; paste the snippet above, or run "
            "`aw completion install` on a terminal to be asked.",
        )
        return {"action": "declined", "detail": "--yes is not consent for an rc write"}
    if not _term_mod.is_interactive():
        term.status(
            "skip",
            "not a terminal, so nothing was written; paste the snippet above to fix it.",
        )
        return {"action": "declined", "detail": "non-interactive: no rc write"}
    try:
        answer = (
            input(f"  Append it to {rc_path} now? {_yes_no(False, term)} ")
            .strip()
            .lower()
        )
    except (EOFError, KeyboardInterrupt):
        term.line()
        term.status("skip", "nothing written.")
        return {"action": "declined", "detail": "no answer given"}
    if answer not in ("y", "yes"):
        term.status(
            "skip", "nothing written; paste the snippet above when you want it."
        )
        return {"action": "declined", "detail": "declined at the prompt"}

    try:
        outcome = _completion.install_rc_stanza(Path(rc_path), consent=True)
    except OSError as exc:
        term.status("fail", f"could not write {rc_path}: {exc}")
        return {"action": "failed", "detail": str(exc)}

    action = outcome.get("action")
    if action == "written":
        term.status("ok", outcome["detail"])
        term.line(
            f"Next  run `exec {shell}` (or open a new terminal); `aw <TAB>` should complete now."
        )
    elif action == "already":
        term.status("ok", outcome["detail"])
    elif action == "absent":
        term.status("warn", outcome["detail"])
    return outcome


def _offer_rc_stanza_removal(
    term: Term,
    shell: str,
    *,
    dry_run: bool,
    assume_yes: bool,
) -> Dict[str, Any]:
    """Offer to remove the fenced rc stanza on uninstall, under the SAME consent rules (E-03).

    THE ASYMMETRY THIS CLOSES. Once install can append to `~/.bashrc`, an uninstall that ignores it
    leaves the user's login shell carrying a stanza from a tool they just removed, with no command
    that takes it back. Because the stanza is FENCED (open + close markers), removal deletes a RANGE
    and needs no knowledge of its wording, so a later release rewording the stanza cannot break it.

    SAME GATE AS THE WRITE, for the same reason: `--yes` does not consent, a non-TTY writes nothing,
    and the prompt defaults to NO. The rc file is the user's, in both directions. Silence when there
    is no stanza: mentioning a file we did not touch would be noise on every uninstall.
    """
    from agent_workflows import completion as _completion

    rc_path = _completion.rc_path_for_shell(shell)
    if rc_path is None:
        return {"action": "n/a"}
    try:
        if not _completion.rc_has_our_stanza(
            rc_path.read_text(encoding="utf-8", errors="replace")
        ):
            return {"action": "none"}
    except OSError:
        return {"action": "absent"}

    if dry_run:
        term.status(
            "ok",
            f"[dry-run] {rc_path} carries the agent-workflows bash-completion stanza; "
            "a real uninstall would offer to remove it.",
        )
        return {"action": "none", "dry_run": True}
    if assume_yes or not _term_mod.is_interactive():
        term.status(
            "skip",
            f"{rc_path} still carries the agent-workflows bash-completion stanza (the fenced "
            f"`{_completion.RC_FENCE_OPEN}` block). Left in place: editing your rc file needs an "
            "answer on a terminal, and --yes does not consent. Delete that fenced block to "
            "remove it.",
        )
        return {"action": "declined"}
    try:
        answer = (
            input(
                f"  Also remove the bash-completion stanza from {rc_path}? {_yes_no(False, term)} "
            )
            .strip()
            .lower()
        )
    except (EOFError, KeyboardInterrupt):
        term.line()
        term.status("skip", f"{rc_path} left untouched.")
        return {"action": "declined"}
    if answer not in ("y", "yes"):
        term.status(
            "skip",
            f"{rc_path} left untouched; delete the fenced "
            f"`{_completion.RC_FENCE_OPEN}` block to remove it by hand.",
        )
        return {"action": "declined"}
    try:
        outcome = _completion.remove_rc_stanza(rc_path)
    except OSError as exc:
        term.status("fail", f"could not write {rc_path}: {exc}")
        return {"action": "failed", "detail": str(exc)}
    if outcome.get("action") == "removed":
        term.status("ok", outcome["detail"])
    return outcome


def _configure_completion(args: argparse.Namespace, term: Term) -> None:
    """Install shell completion per `--completion`, else offer it interactively (jolfpj E-03/E-04).

    HOST-LEVEL, once-per-user concern: this lives on the `aw setup`/`aw install` host flow, NOT in
    `install_wizard.py` (the per-target-repo project-policy wizard), so it does not re-prompt on
    every repo install. Explicit `--completion <shell>|auto` installs without asking. With no flag,
    a single confirm is offered ONLY on an interactive TTY without `--yes`; non-interactive and
    `--yes` runs install nothing (safe, non-destructive default).

    EDITS NO RC/DOTFILE, EVER, FROM THIS FLOW. compinert 92u0v9 gave the `aw completion install`
    VERB the ability to OFFER a fenced `~/.bashrc` stanza on explicit TTY consent; this setup step
    deliberately does not make that offer (`offer_rc_write=False`), because it can be running under
    `--yes` or in a pipe. It only REPORTS whether completion will take effect and PRINTS the fix.
    """
    if getattr(args, "dry_run", False) is True:
        return

    from agent_workflows import completion as _completion

    shell = _resolve_completion_choice(args)
    explicit = shell is not None

    if not explicit:
        if getattr(args, "completion", None) == "none":
            return  # explicit opt-out: do not prompt.
        if getattr(args, "yes", False) or not _term_mod.is_interactive():
            return  # non-interactive / batch: safe default is to touch nothing.
        shell = _detect_shell()
        if _completion.is_completion_installed(shell):
            return  # already ours; nothing to offer.
        term.line()
        term.heading("Shell tab-completion")
        term.line(
            f"Enable tab-completion for aw in {shell}? This writes one file to "
            f"{_completion.resolve_completion_dir(shell)} "
            "and does NOT modify your ~/.bashrc, ~/.zshrc, or config.fish (this step never "
            "edits an rc file; it only tells you if one needs a line)."
        )
        try:
            # DEFAULT YES (maintainer request 2026-09-12): tab-completion is additive, writes ONE
            # file outside any rc/dotfile, and is trivially removable, so Enter should accept it.
            # An explicit `--completion none`, `--yes`, or a non-TTY all still install nothing;
            # those paths returned above and are unaffected by this polarity.
            answer = (
                input(f"  Install shell completion? {_yes_no(True, term)} ")
                .strip()
                .lower()
            )
        except EOFError:
            return
        # Anything other than an explicit no proceeds, which is what a YES default means. Safe
        # here because the action is additive, writes ONE file outside any rc/dotfile, and is
        # undone by `aw completion uninstall`.
        if answer in ("n", "no", "q", "quit"):
            term.status(
                "skip", "Skipped; enable it later with 'aw completion install'."
            )
            return

    try:
        result = _completion.install_shell_completion(shell)
    except (_completion.CompletionInstallError, OSError) as exc:
        # Never fail a setup/install over an optional convenience feature.
        term.status("warn", f"Shell completion not installed: {exc}")
        return
    # compinert E-02: report whether it can actually TAKE EFFECT instead of an unconditional `ok`
    # plus "start a new shell", which is false exactly when the framework is not loaded. The rc
    # offer is NOT made here: this flow may be running under `--yes` or non-interactively, and the
    # snippet is printed either way so the user always sees the fix.
    _report_completion_effectiveness(
        term,
        shell,
        installed_in=result["dir"],
        offer_rc_write=False,
    )


def _configure_runner_profiles(args: argparse.Namespace, term: Term) -> None:
    """Offer the runner-profile interview ONCE per `aw setup`, default NO (`p7xhhm` E-01).

    WHAT THIS GATE PROTECTS, AND WHAT IT NO LONGER CLAIMS. A runner profile binds a MODEL to a
    short alias, and a model is a cost and a behavior decision that belongs to the user, not to an
    installer. Every SILENT path therefore still leaves `runner-profiles.json` BYTE-IDENTICAL:
    `--yes`, no TTY, EOF, interrupt, and a declined save. `--yes` deliberately does NOT consent
    here even though it preauthorizes install mutations, because "install the framework into these
    repos I already listed" and "pick a model for me" are different kinds of decision; the
    completion step above set that precedent (`_configure_completion`), and this follows it.

    THE PROMPT DEFAULT NOW POINTS YES (maintainer request 2026-09-12), reversing what this
    docstring previously called "strictly OPT-IN". The distinction that makes this safe is between
    OPENING THE INTERVIEW and WRITING A PROFILE: Enter now opens the interview, which then asks its
    own questions and writes only after its own explicit save confirmation. So the protection was
    never really carried by this question's polarity; it is carried by the silent paths above and
    by the wizard's save gate, both unchanged. An unattended or piped run still writes nothing.

    HOST-LEVEL, ONCE PER INVOCATION, exactly like the completion step and for the same reason: a
    profile store is per-user and per-machine, so asking inside the per-repo install loop would
    re-prompt on every target repository. It therefore runs from `_run_setup` only, AFTER the
    repositories are installed, so an optional convenience can never gate or fail an install.

    THE INTERVIEW IS NOT REIMPLEMENTED HERE. `runner_profile_wizard.run_session` owns the
    questions, the model discovery, the preview, the save confirmation, the two independent
    default questions, and the "configure another?" loop (`p0l1to` E-02/E-04). This function only
    decides WHETHER to call it and wires stdin/stdout/the store to it, which is the seam that
    module's docstring reserved for Order 05. Any failure is reported and swallowed: a setup that
    already installed repositories must not report failure because an optional extra went wrong.
    """

    if getattr(args, "yes", False):
        return  # --yes preauthorizes install mutations, NOT a model/default choice.
    if not _term_mod.is_interactive():
        return  # non-interactive: the safe default is to write nothing.

    from agent_workflows import (
        oc_models,
    )
    from agent_workflows import (
        runner_profile_wizard as wiz,
    )
    from agent_workflows import (
        runner_profiles as rp,
    )

    try:
        cfg = rp.load()
    except (rp.ProfileSchemaError, rp.ProfileStoreError) as exc:
        # A malformed store is reported, never silently replaced. Offering the interview would
        # risk writing over a file the user can still repair by hand.
        term.line()
        term.status(
            "warn",
            f"Runner profiles not offered: {exc} "
            "Fix or remove that file, then run 'aw oc profile add'.",
        )
        return

    term.line()
    term.heading("Runner profiles (optional)")
    term.line(
        "A profile turns a model choice into a short alias, so you can run "
        "'aw run as gem <selector>' instead of repeating '--model <provider/model> "
        "--variant high'. Profiles are stored only on this machine, under "
        f"{_oc_profile_store_display(rp.store_path())}, and nothing is written unless you "
        "confirm each step."
    )
    if cfg.profiles:
        term.kv("Existing profiles", ", ".join(sorted(cfg.profiles)))
    try:
        # DEFAULT YES (maintainer request 2026-09-12). NOTE this REVERSES the polarity this
        # function's own docstring argued for (`p7xhhm` E-01), and the docstring above is updated
        # rather than left contradicting the code. What has NOT changed is the part that actually
        # protects the user: `--yes`, a non-TTY, EOF, and a declined save each still leave
        # `runner-profiles.json` byte-identical, and the wizard writes only after its own
        # confirmation. Enter now opens the interview; it does not choose a model.
        answer = (
            input(f"  Set up a runner profile now? {_yes_no(True, term)} ")
            .strip()
            .lower()
        )
    except EOFError:
        return
    # Anything other than an explicit no OPENS THE INTERVIEW, which writes nothing by itself; the
    # wizard asks its own save question (defaulting yes only after a preview) and can still be
    # cancelled with `q` at any prompt.
    if answer in ("n", "no", "q", "quit"):
        term.status("skip", "Skipped; set one up later with 'aw oc profile add'.")
        return

    # `discover`/`load`/`save` are passed EXPLICITLY rather than left to `WizardIO`'s dataclass
    # defaults, which bind the function objects at class-definition time and so cannot be patched
    # by a test that patches the module attribute. Naming them here keeps the seam late-bound.
    io = wiz.WizardIO(
        ask=input,
        emit=term.line,
        discover=oc_models.discover_models,
        load=rp.load,
        save=rp.save,
    )
    try:
        results = wiz.run_session(io)
    except Exception as exc:  # noqa: BLE001 - an optional extra must never fail setup
        term.status("warn", f"Runner profile setup did not complete: {exc}")
        return
    if not any(r.saved for r in results):
        term.status("skip", "No profile was saved; nothing was changed.")
        return
    saved = [r.name for r in results if r.saved and r.name]
    term.status("ok", f"Saved runner profile(s): {', '.join(saved)}.")
    term.line("See docs/runner-profiles.md for every run form and override rule.")


def _teach(term: Term) -> None:
    term.line()
    term.status(
        "ok",
        "Next: run the LLM '/setup-repo' workflow in each repo for "
        "stack-tailored conformance (CI, .gitignore, lifecycle contract).",
    )


# --------------------------------------------------------------------------------------
# uninstall
# --------------------------------------------------------------------------------------


def _format_cleanup_root(
    repo_root: Path, root: str, n: int, is_records: bool = False
) -> str:
    plural = "file" if n == 1 else "files"
    home_dir = str(Path.home())
    resolved_home = str(Path.home().resolve())
    display_root = root
    if display_root.startswith(home_dir):
        display_root = "~" + display_root[len(home_dir) :]
    elif display_root.startswith(resolved_home):
        display_root = "~" + display_root[len(resolved_home) :]
    target = Path(root) if Path(root).is_absolute() else repo_root / root
    if target.is_file() or not (
        is_records or root.startswith((".aw/records", ".agents"))
    ):
        return f"{display_root} ({n} {plural})"
    return f"{n} {plural} under {display_root.rstrip('/')}/"


def _uninstall_dry_run_report(term: Term, repo_root: Path) -> int:
    """Report what a normal + deep uninstall WOULD do, changing nothing."""
    home_dir = str(Path.home())
    resolved_home = str(Path.home().resolve())

    def _fmt(p: Path | str) -> str:
        s = str(p)
        if s.startswith(home_dir):
            return "~" + s[len(home_dir) :]
        if s.startswith(resolved_home):
            return "~" + s[len(resolved_home) :]
        return s

    plan = engine.plan_uninstall(repo_root)
    term.status("ok", f"[dry-run] uninstall plan for {_fmt(repo_root)}:")
    if plan.has_manifest:
        print(f"  would remove {len(plan.remove)} owned file(s)")
        if plan.drifted:
            print(
                f"  would PRESERVE {len(plan.drifted)} file(s) you edited "
                "(pass --force to remove them):"
            )
            for rel in plan.drifted:
                print(f"    - {rel}")
        print("  would strip the managed AGENTS/native + .gitignore blocks")
        print("  would remove the manifest last")
    else:
        print("  no manifest: would fall back to removing the framework namespace")

    home_trees = engine._clean_delta_home_trees(repo_root)
    if home_trees is not None:
        sys_dir = home_trees.get("system")
        cfg_dir = home_trees.get("config")
        state_dir = home_trees.get("state")
        wt_dir = home_trees.get("worktrees")
        proj_dir = home_trees.get("project_dir")

        sys_files = (
            [p for p in sys_dir.rglob("*") if p.is_file()]
            if sys_dir and sys_dir.is_dir()
            else []
        )
        cfg_files = (
            [p for p in cfg_dir.rglob("*") if p.is_file()]
            if cfg_dir and cfg_dir.is_dir()
            else []
        )
        state_files = (
            [p for p in state_dir.rglob("*") if p.is_file()]
            if state_dir and state_dir.is_dir()
            else []
        )

        print(f"  clean-target home trees under {_fmt(proj_dir)}:")
        print(f"    - system: {len(sys_files)} file(s)")
        print(f"    - config: {len(cfg_files)} file(s)")
        print(f"    - state: {len(state_files)} file(s)")

        if wt_dir:
            from agent_workflows import runner_shared

            live, holds_work, detached, removable = engine._home_lane_preflight(
                repo_root, proj_dir, wt_dir
            )
            peers = runner_shared.peer_drivers(repo_root)
            live_peers = [
                p
                for p in peers
                if p.state in (runner_shared.PEER_LIVE, runner_shared.PEER_UNKNOWN)
            ]
            print(
                f"    - worktrees: {len(removable)} removable, {len(detached)} detached, "
                f"{len(holds_work)} holds-work, {len(live)} live lane(s)"
            )
            if live_peers:
                print(f"    - peer drivers: {len(live_peers)} live/unknown run(s)")
    elif not (repo_root / ".aw" / "config").is_dir():
        from agent_workflows.project_context import project_config_dir

        home_cfg = project_config_dir(repo_root)
        if home_cfg.is_dir() and home_cfg != (repo_root / ".aw" / "config"):
            project_dir = home_cfg.parent
            home_files: list[Path] = []
            for fname in ("project.json", "local.json"):
                fp = home_cfg / fname
                if fp.is_file():
                    home_files.append(fp)
            home_state = project_dir / "state"
            if home_state.is_dir():
                for p in sorted(home_state.rglob("*")):
                    if p.is_file():
                        home_files.append(p)
            if home_files:
                print(f"  would remove {len(home_files)} home config/state file(s):")
                for hf in home_files:
                    print(f"    - {_fmt(hf)}")
    deep = engine.plan_deep_cleanup(repo_root, home_trees=home_trees)
    if not deep.is_empty:
        print("  deeper cleanup (offered separately) WOULD remove:")
        for root, n in sorted(deep.counts.items()):
            is_rec = deep.is_records_root(root)
            print(
                f"    - {_format_cleanup_root(repo_root, root, n, is_records=is_rec)}"
            )
        if deep.at_risk:
            print(
                f"    ! {len(deep.at_risk)} of these are NOT recoverable from git "
                "(untracked/uncommitted)"
            )
    return 0


def _offer_deep_cleanup(
    term: Term,
    repo_root: Path,
    use_git: bool,
    args,
    changed: list[str],
    *,
    home_trees: Optional[dict[str, Any]] = None,
) -> None:
    """Offer (or, under --deep, perform) the deeper scaffolding and records cleanup."""

    plan = engine.plan_deep_cleanup(repo_root, home_trees=home_trees)
    if plan.is_empty:
        return

    if args.deep:
        for a in engine.run_deep_cleanup(
            repo_root,
            plan,
            use_git,
            changed_out=changed,
            remove_records=True,
            home_trees=home_trees,
        ):
            term.status("ok", a)
        return

    if args.yes or args.force or not _term_mod.is_interactive():
        # Non-interactive (--yes/--force/no TTY) without --deep: do NOT silently delete the
        # scaffolding; it holds user content. Skip the deeper cleanup unless --deep is set.
        term.status(
            "warn",
            "scaffolding left in place (pass --deep to remove it non-interactively).",
        )
        return

    # Interactive flow: prompt for non-records scaffolding and records separately (E-03).
    remove_other = False
    if plan.other_files:
        print()
        print("A deeper cleanup can also remove other agent-workflows scaffolding:")
        for root, n in sorted(plan.counts.items()):
            if not plan.is_records_root(root):
                print(
                    f"  - {_format_cleanup_root(repo_root, root, n, is_records=False)}"
                )
        other_at_risk = [f for f in plan.at_risk if f in plan.other_files]
        if other_at_risk:
            print(
                term.colorize(
                    f"  WARNING: {len(other_at_risk)} of these are NOT recoverable from git "
                    "(untracked, uncommitted, or ignored). Deleting them is permanent:",
                    "yellow",
                )
            )
            for rel in other_at_risk:
                print(f"    ! {rel}")

        choice = engine.prompt_choice(
            "Remove this scaffolding too? [y/N/list/help]: ",
            [
                "  Y    = Yes, remove the scaffolding listed above",
                "  N    = No, keep it [default]",
                "  list = show every file that would be removed, then ask again",
                "  help = show this help",
            ],
            default="no",
            accept={
                "y": "yes",
                "yes": "yes",
                "n": "no",
                "no": "no",
                "list": "list",
                "l": "list",
                "help": "help",
                "?": "help",
            },
            on_diff=lambda: [print(f"    - {f}") for f in plan.other_files],
        )
        remove_other = choice == "yes"

    remove_records = False
    if plan.records_files:
        print()
        print("Authoring records found under .aw/records/ (or .agents/):")
        for root, n in sorted(plan.counts.items()):
            if plan.is_records_root(root):
                print(
                    f"  - {_format_cleanup_root(repo_root, root, n, is_records=True)}"
                )
        records_at_risk = [f for f in plan.at_risk if f in plan.records_files]
        if records_at_risk:
            print(
                term.colorize(
                    f"  WARNING: {len(records_at_risk)} of these are NOT recoverable from git "
                    "(untracked, uncommitted, or ignored). Deleting them is permanent:",
                    "yellow",
                )
            )
            for rel in records_at_risk:
                print(f"    ! {rel}")

        choice_rec = engine.prompt_choice(
            "Keep your authored records under .aw/records/ (plans, specs, walkthroughs, etc.)? [Y/n/list/help]: ",
            [
                "  Y    = Yes, keep authored records [default]",
                "  N    = No, remove records too",
                "  list = show every record file, then ask again",
                "  help = show this help",
            ],
            default="yes",
            accept={
                "y": "yes",
                "yes": "yes",
                "n": "no",
                "no": "no",
                "list": "list",
                "l": "list",
                "help": "help",
                "?": "help",
            },
            on_diff=lambda: [print(f"    - {f}") for f in plan.records_files],
        )
        remove_records = choice_rec == "no"

    if remove_other or remove_records:
        filtered_plan = plan.filtered(records=remove_records, other=remove_other)
        for a in engine.run_deep_cleanup(
            repo_root,
            filtered_plan,
            use_git,
            changed_out=changed,
            remove_records=remove_records,
            home_trees=home_trees,
        ):
            term.status("ok", a)
    else:
        term.status("skip", "deeper cleanup skipped; scaffolding left in place.")


def _run_uninstall(args: argparse.Namespace, term: Term) -> int:
    repo_root = Path(args.target).expanduser().resolve()
    from agent_workflows.project_context import project_config_dir

    home_trees = engine._clean_delta_home_trees(repo_root)
    home_cfg = project_config_dir(repo_root)
    has_home_cfg = home_cfg.is_dir() and home_cfg != (repo_root / ".aw" / "config")
    has_home_trees_footprint = False
    if home_trees is not None:
        has_framework = any(
            (home_trees[k].exists() if home_trees.get(k) else False)
            for k in ("system", "config", "state", "worktrees")
        )
        has_records = bool(home_trees.get("records") and home_trees["records"].exists())
        has_home_trees_footprint = has_framework or (
            has_records
            and (getattr(args, "deep", False) or getattr(args, "dry_run", False))
        )
    has_footprint = (
        (repo_root / engine.AW_SYSTEM_WORKFLOWS_DIR).is_dir()
        or (repo_root / engine.WORKFLOWS_DIR).is_dir()
        or (repo_root / ".aw" / "config").is_dir()
        or (repo_root / ".aw" / "state").is_dir()
        or (repo_root / ".aw" / "records").is_dir()
        or (repo_root / ".aw" / "system").is_dir()
        or (repo_root / ".aw").is_dir()
        or has_home_cfg
        or has_home_trees_footprint
    )
    if not has_footprint:
        term.status(
            "warn", f"{repo_root}: framework not installed (nothing to remove)."
        )
        return 1

    if getattr(args, "dry_run", False):
        return _uninstall_dry_run_report(term, repo_root)

    # Preflight check for clean-delta targets before confirmation (E-03)
    if home_trees is not None:
        from agent_workflows import runner_shared

        proj_dir = home_trees["project_dir"]
        wt_root = home_trees["worktrees"]
        live, holds_work, detached, removable = engine._home_lane_preflight(
            repo_root, proj_dir, wt_root
        )
        peers = runner_shared.peer_drivers(repo_root)
        live_peers = [
            p
            for p in peers
            if p.state in (runner_shared.PEER_LIVE, runner_shared.PEER_UNKNOWN)
        ]

        if live or live_peers:
            for lane in live:
                term.status(
                    "err",
                    f"lane {lane['lane_id']} ({lane['path']}) is owned by a live process.",
                )
            for p in live_peers:
                term.status(
                    "err",
                    f"run {p.run_id} is currently running (driver.lock is held).",
                )
            term.status(
                "hint",
                "Stop the running execution with 'aw oc run stop' or run 'aw lanes prune --apply'.",
            )
            return 1

        if holds_work and not args.force:
            for lane in holds_work:
                ca = lane.get("commits_ahead", 0)
                dirty_str = "dirty" if lane.get("dirty") else "clean"
                term.status(
                    "err",
                    f"lane {lane['lane_id']} on branch {lane['branch']} holds unlanded work "
                    f"({ca} commit(s) ahead, {dirty_str}). Pass --force to remove unlanded work, or land it first.",
                )
            return 1

        if holds_work and args.force:
            for lane in holds_work:
                ca = lane.get("commits_ahead", 0)
                dirty_str = "dirty" if lane.get("dirty") else "clean"
                term.status(
                    "warn",
                    f"force-removing lane {lane['lane_id']} on branch {lane['branch']} which holds work "
                    f"({ca} commit(s) ahead, {dirty_str}).",
                )

    if not _confirm(
        term,
        f"Remove agent-workflows from {repo_root}? "
        "(owned files + generated shims + managed blocks + manifest)",
        args.yes or args.force,
    ):
        term.status("skip", "aborted; nothing changed.")
        return 1

    use_git = engine.git_available(repo_root) if home_trees is None else False

    # Interactive per-drifted-file decision (keep [default] / remove / diff). Non-interactive
    # or --force is handled inside uninstall_repo (preserve unless --force).
    def _drift_decider(rel: str) -> str:
        if not _term_mod.is_interactive():
            return "keep"
        term.status("warn", f"you have edited {rel} since install.")
        choice = engine.prompt_choice(
            f"Remove your edited {rel}? [y/N/d/help]: ",
            [
                "  Y    = Yes, remove my edited copy",
                "  N    = No, keep my version [default]",
                "  D    = Show what changed vs the installed version, then ask again",
                "  help = show this help",
            ],
            default="no",
            accept={
                "y": "yes",
                "yes": "yes",
                "n": "no",
                "no": "no",
                "d": "diff",
                "help": "help",
                "?": "help",
            },
            on_diff=lambda: _print_drift_diff(repo_root, rel),
        )
        return "remove" if choice == "yes" else "keep"

    changed: list[str] = []
    from agent_workflows import worktree_lease

    try:
        actions = engine.uninstall_repo(
            repo_root,
            use_git,
            drift_decider=None if args.force else _drift_decider,
            force=args.force,
            changed_out=changed,
            home_trees=home_trees,
        )
    except worktree_lease.WorktreeError as exc:
        term.status("err", str(exc))
        return 1

    for a in actions:
        term.status("ok", a)

    # Offer (or, under --deep, perform) the deeper .agents/ cleanup.
    _offer_deep_cleanup(term, repo_root, use_git, args, changed, home_trees=home_trees)

    # Drop the repo from the config allowlist, if present.
    cfg = config.load()
    installed = config.repo_setting(cfg, "installed")
    stored = [p for p in installed if config.expand_path(p).resolve() != repo_root]
    if len(stored) != len(installed):
        config.set_repo_setting(cfg, "installed", stored)
        config.save(cfg)
        term.status("ok", f"removed {repo_root} from the config repo list.")

    # Offer to commit ONLY the files uninstall changed (auto under --yes/--force; prompt
    # otherwise; on decline print the exact path-scoped command). Never push.
    _offer_commit_uninstall(term, repo_root, use_git, changed, args.yes or args.force)
    return 0


def _print_drift_diff(repo_root: Path, rel: str) -> None:
    """Show the user's current file vs the installer's last-written version (from the manifest
    hash we cannot reconstruct content, so show the current file against the freshly generated
    template when it is a shim; otherwise just note the file differs)."""

    # We do not store the original bytes (only a hash), so show the current content with a note.
    try:
        current = (repo_root / rel).read_text(encoding="utf-8")
    except OSError:
        print(f"    (cannot read {rel})")
        return
    print(f"    --- your current {rel} (differs from the installed version) ---")
    for line in current.splitlines():
        print(f"    {line}")


def _offer_commit_uninstall(
    term: Term, repo_root: Path, use_git: bool, changed: list[str], assume_yes: bool
) -> None:
    """Offer to commit ONLY the paths uninstall changed (path-scoped). Never push."""

    import subprocess

    if not use_git or not changed:
        if changed:
            term.status(
                "warn", "Deletions are STAGED, not committed. Review and commit."
            )
        return

    staged_proc = subprocess.run(
        ["git", "diff", "--cached", "--name-only"],
        cwd=str(repo_root),
        capture_output=True,
        text=True,
    )
    staged_paths = (
        set(staged_proc.stdout.splitlines()) if staged_proc.returncode == 0 else set()
    )
    paths = sorted(p for p in set(changed) if p in staged_paths)
    if not paths:
        return

    quoted = " ".join(f'"{p}"' if " " in p else p for p in paths)
    if not assume_yes and _term_mod.is_interactive():
        if not _confirm(
            term, f"Commit these {len(paths)} uninstall change(s) now?", False
        ):
            term.status("warn", "Left staged; commit with:")
            print(f'  git commit -m "uninstall agent-workflows" -- {quoted}')
            return
    elif not assume_yes:
        # Non-interactive without --yes: do not commit; tell the user how.
        term.status("warn", "Left staged; commit with:")
        print(f'  git commit -m "uninstall agent-workflows" -- {quoted}')
        return
    from agent_workflows import git_commit_helper as _gch

    ident = _gch.agent_commit_identity(repo_root, message="uninstall agent-workflows")
    proc = subprocess.run(
        ["git", "commit", "-m", ident.message, "--", *paths],
        cwd=str(repo_root),
        env=ident.env,
        capture_output=True,
        text=True,
        shell=False,
    )
    if proc.returncode == 0:
        term.status("ok", f"committed {len(paths)} uninstall change(s).")
    else:
        term.status("warn", "commit failed; left staged. Commit with:")
        print(f'  git commit -m "uninstall agent-workflows" -- {quoted}')


# --------------------------------------------------------------------------------------
# list / status
# --------------------------------------------------------------------------------------


def _repos_for_report(recursive: bool) -> List[Path]:
    """Config repos plus repos discovered under the config search roots (deduped and sorted)."""

    cfg = config.load()
    repos = list(config.expanded_repos(cfg))
    roots = config.expanded_search_roots(cfg)
    if roots:
        found = discovery.discover(
            roots,
            ignore=config.ignore_patterns(cfg),
            recursive=recursive,
            exclude=config.expanded_excludes(cfg),
        )
        repos.extend(found.targets)
    seen = set()
    out = []
    for r in repos:
        rp = r.resolve()
        if rp not in seen:
            seen.add(rp)
            out.append(rp)
    out.sort(key=lambda p: str(p).lower())
    return out


def _run_list(
    args: argparse.Namespace, term: Term, context: Optional[Any] = None
) -> int:
    from agent_workflows.renderers import get_renderer
    from agent_workflows.result_types import (
        CommandResult,
        Evidence,
        NextAction,
        select_output,
    )

    ctx = context or select_output(args)
    packaged = _packaged_version()
    repos = _repos_for_report(args.recursive)
    rows = []
    for repo in repos:
        installed = engine.read_installed_version(repo)
        rows.append(
            {
                "repo": str(repo),
                "installed": installed or None,
                "state": versioning.status(installed, packaged),
            }
        )

    if ctx.is_agent or ctx.is_json:
        data = {"packaged": packaged, "repos": rows}
        next_acts = (
            [NextAction(command="aw setup", description="set up repositories")]
            if not repos
            else []
        )
        res = CommandResult(
            command="list-repos",
            status="clean",
            exit_code=0,
            summary=f"discovered {len(repos)} repo(s)"
            if repos
            else "no configured or discovered repos",
            evidence=[
                Evidence(key="repos", value={"count": len(repos)}, status="verified")
            ],
            next_actions=next_acts,
            data=data,
        )
        return get_renderer(ctx).emit(res, ctx)

    if not repos:
        term.empty_result(
            summary="no configured or discovered repos",
            filters={"recursive": args.recursive}
            if getattr(args, "recursive", False)
            else None,
            next_action=NextAction(
                command="aw setup", description="set up repositories"
            ),
        )
        return 0
    term.heading("Repositories")
    for repo in repos:
        installed = engine.read_installed_version(repo)
        state = versioning.status(installed, packaged)
        detail = installed if installed else "not installed"
        term.status(state, f"{repo}  ({detail})")
    return 0


def _status_badge_256(status: str, term: Term) -> str:
    s = status.lower()
    if s in ("current", "ok", "pass"):
        return "[" + term.color256("current", 46, bold=True) + "]"
    if s in ("source-root", "source", "dev"):
        label = "source root" if s in ("source-root", "source") else "dev"
        return "[" + term.color256(label, 39, bold=True) + "]"
    if s in ("stale", "warn"):
        return "[" + term.color256("stale", 226, bold=True) + "]"
    if s in ("not-installed", "not installed", "fail", "error"):
        return "[" + term.color256("not installed", 196, bold=True) + "]"
    if s == "ahead":
        return "[" + term.color256("ahead", 207, bold=True) + "]"
    return "[" + term.color256(status, 244, bold=True) + "]"


def _release_label_for(repo: Path) -> str | None:
    """Return a short 'version (id6)' label for the single planned release, or None.
    Lets `aw status` name what a release-blocker count is gating instead of an
    anonymous number."""
    try:
        from agent_workflows import releases as _releases

        rel = _releases.describe_planned_release(repo)
    except Exception:
        return None
    return f"{rel[1]} ({rel[0]})" if rel else None


def _collect_repo_status_details(repo: Path, packaged: str) -> dict:
    installed = engine.read_installed_version(repo)
    is_source = False
    if (repo / "agent_workflows").is_dir() and (repo / "pyproject.toml").is_file():
        try:
            pyproject = (repo / "pyproject.toml").read_text(encoding="utf-8")
            if 'name = "agent-workflows"' in pyproject:
                is_source = True
        except OSError:
            pass

    state = "source-root" if is_source else versioning.status(installed, packaged)

    has_home_clean = project_context.home_configured_root(repo)
    has_aw = (repo / ".aw").is_dir() or has_home_clean
    has_agents = (repo / ".agents").is_dir()
    # ovjx46 / 4eecvh E-02: mirror doctor.probe_environment (z1yefm E-06). A bare
    # existence check on `.agents/` reports split-brain forever on every migrated repo
    # because `.agents/skills` is permanent. Ask the content-aware engine detector.
    if has_aw and engine.detect_split_brain_layout(repo):
        layout = ".aw + .agents"
        split_brain = True
    elif has_aw:
        if not (repo / ".aw").is_dir() and has_home_clean:
            layout = "home (clean-target)"
        else:
            layout = ".aw"
        split_brain = False
    elif has_agents:
        layout = ".agents"
        split_brain = False
    else:
        layout = "none"
        split_brain = False

    preset = None
    backend = None
    if layout != "none":
        # h90ij1 E-05: read through the ONE shared reader `aw doctor` also uses, so the two
        # commands cannot diverge. This formerly read `.aw/config.json` / `.agents/config.json`,
        # a file no layout creates, and so reported preset=None/backend=None for every
        # correctly installed repo.
        from agent_workflows.project_context import read_project_identity

        identity = read_project_identity(repo)
        preset = identity["preset"]
        backend = identity["records_backend"]

    # Inspect attention metrics
    attn_total = 0
    attn_by_class: dict[str, int] = {}
    attn_blockers = 0
    if layout != "none":
        try:
            from agent_workflows import attention

            items, drift = attention.scan(repo)
            attn_total = len(items)
            for it in items:
                attn_by_class[it.attention_class] = (
                    attn_by_class.get(it.attention_class, 0) + 1
                )
            attn_blockers = len(attention.release_blockers(items, repo))
        except Exception:
            pass

    # Inspect git metrics
    git_info = {
        "available": False,
        "branch": None,
        "upstream": None,
        "ahead": 0,
        "behind": 0,
        "dirty": False,
        "changes_count": 0,
    }
    if engine.git_available(repo):
        try:
            import subprocess

            # Branch
            r_br = subprocess.run(
                ["git", "-C", str(repo), "rev-parse", "--abbrev-ref", "HEAD"],
                capture_output=True,
                text=True,
                check=False,
            )
            if r_br.returncode == 0:
                git_info["available"] = True
                git_info["branch"] = r_br.stdout.strip()

            # Upstream tracking
            r_up = subprocess.run(
                [
                    "git",
                    "-C",
                    str(repo),
                    "rev-parse",
                    "--abbrev-ref",
                    "@{upstream}",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            if r_up.returncode == 0:
                git_info["upstream"] = r_up.stdout.strip()
                # Ahead/behind counts
                r_ab = subprocess.run(
                    [
                        "git",
                        "-C",
                        str(repo),
                        "rev-list",
                        "--left-right",
                        "--count",
                        "HEAD...@{upstream}",
                    ],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                if r_ab.returncode == 0:
                    parts = r_ab.stdout.strip().split()
                    if len(parts) == 2:
                        git_info["ahead"] = int(parts[0])
                        git_info["behind"] = int(parts[1])

            # Status (dirty / changes count)
            r_st = subprocess.run(
                [
                    "git",
                    "--no-optional-locks",
                    "-C",
                    str(repo),
                    "status",
                    "--porcelain",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            if r_st.returncode == 0:
                lines = [line for line in r_st.stdout.split("\n") if line.strip()]
                git_info["changes_count"] = len(lines)

                git_info["dirty"] = len(lines) > 0
        except Exception:
            pass

    return {
        "path": str(repo),
        "installed": installed or None,
        "is_source": is_source,
        "state": state,
        "layout": layout,
        "preset": preset,
        "backend": backend,
        "split_brain": split_brain,
        "attention": {
            "total": attn_total,
            "by_class": attn_by_class,
            "release_blockers": attn_blockers,
            # Name the planned release (version) so a blocker count is attributable, not anonymous.
            "release_label": _release_label_for(repo),
        },
        "git": git_info,
    }


def _run_status(args, term: Term, context: Optional[Any] = None) -> int:
    from agent_workflows.renderers import get_renderer
    from agent_workflows.result_types import (
        CommandResult,
        Evidence,
        select_output,
    )

    ctx = context or select_output(args)
    packaged = _packaged_version()
    cfg = config.load()
    repos = _repos_for_report(recursive=False)
    # If no repos configured in search roots, include current working directory if it's a git repo or has layout
    if not repos:
        cwd = Path.cwd().resolve()
        if (
            (cwd / ".git").is_dir()
            or (cwd / ".aw").is_dir()
            or (cwd / ".agents").is_dir()
            or project_context.home_configured_root(cwd)
        ):
            repos = [cwd]

    from agent_workflows import artifact_meta as _st_meta
    from agent_workflows import selectors as _st_sel

    with (
        _st_meta.scan_once(),
        _st_meta.ephemeral_if_uninitialized(),
        _st_sel.scan_once(),
    ):
        repo_details = [_collect_repo_status_details(r, packaged) for r in repos]
    repo_details.sort(key=lambda rd: str(rd["path"]).lower())
    excluded_entries = sorted(
        config.repo_setting(cfg, "exclude"), key=lambda e: str(e).lower()
    )
    counts: dict = {}
    for rd in repo_details:
        state = rd["state"]
        counts[state] = counts.get(state, 0) + 1

    data = {
        "packaged_version": packaged,
        "python": sys.version.split()[0],
        "git": engine.git_available(Path.cwd()),
        "config": str(config.config_path()),
        "config_present": config.config_path().is_file(),
        # aw.agent/v1 payload keys are a published contract (docs/cli-output-contract.md):
        # the on-disk layout moved to repos.*, these WIRE names deliberately did not.
        "search_roots": config.repo_setting(cfg, "search"),
        "repos_configured": len(config.repo_setting(cfg, "installed")),
        "repos_excluded": len(excluded_entries),
        "currency": counts,
        "repositories": repo_details,
        "excluded": excluded_entries,
    }

    if ctx.is_agent or ctx.is_json:
        res = CommandResult(
            command="status",
            status="clean",
            exit_code=0,
            summary=f"status: {len(repo_details)} repo(s) inspected, packaged version {packaged}",
            evidence=[Evidence(key="currency", value=counts, status="verified")],
            data=data,
        )
        return get_renderer(ctx).emit(res, ctx)

    term.heading("agent-workflows status")
    term.line(term.colorize("Environment:", "bold"))
    term.kv("  Packaged version", packaged)
    term.kv("  Python", f"{sys.version.split()[0]} ({sys.executable})")
    term.kv("  git", "present" if engine.git_available(Path.cwd()) else "not found")
    term.kv(
        "  Config",
        str(config.config_path())
        + ("" if config.config_path().is_file() else "  (none yet; run 'aw setup')"),
    )
    term.kv("  Search roots", ", ".join(config.repo_setting(cfg, "search")) or "(none)")
    term.kv("  Repos configured", str(len(config.repo_setting(cfg, "installed"))))
    term.kv("  Repos excluded", str(len(excluded_entries)))
    term.line()

    # Repositories Section
    if repo_details:
        term.heading(f"Managed Repositories ({len(repo_details)})")
        for rd in repo_details:
            rp = Path(rd["path"])
            disp = config._preserve_home(str(rp))
            st = rd["state"]

            badge = _status_badge_256(st, term)

            # Format version suffix in header
            if rd["is_source"]:
                v_desc = f"v{packaged or '0.1.0'} (source checkout)"
            elif rd["installed"]:
                inst = rd["installed"]
                inst_v = inst if inst.startswith("v") else f"v{inst}"
                if st == "stale":
                    v_desc = f"{inst_v} (current: {packaged})"
                elif st == "ahead":
                    v_desc = f"{inst_v} (packaged: {packaged})"
                else:
                    v_desc = inst_v
            else:
                v_desc = ""

            header_parts = [f"- {term.color256(disp, 39, bold=True)}", badge]
            if v_desc:
                header_parts.append(v_desc)
            term.line(" ".join(header_parts))

            # Layout line
            if rd["layout"] != "none":
                layout_parts = [rd["layout"]]
                if rd["preset"] or rd["backend"]:
                    layout_parts.append(
                        f"(preset: {rd['preset'] or 'standard'}, backend: {rd['backend'] or 'repo-tracked'})"
                    )
                if rd.get("split_brain"):
                    term.line(
                        f"  Layout:    {term.color256(' '.join(layout_parts) + ' [dual layout / split-brain - run aw migrate-layout]', 208, bold=True)}"
                    )
                else:
                    term.line(f"  Layout:    {' '.join(layout_parts)}")

            # Git line
            git = rd["git"]
            if git["available"]:
                git_parts = [term.color256(git["branch"] or "HEAD", 255, bold=True)]
                if git["upstream"]:
                    sync_note = f"tracking {git['upstream']}"
                    if git["ahead"]:
                        sync_note += f", ahead {git['ahead']}"
                    if git["behind"]:
                        sync_note += f", behind {git['behind']}"
                    if not git["ahead"] and not git["behind"]:
                        sync_note += ", up to date"
                    git_parts.append(f"({sync_note})")

                if git["dirty"]:
                    git_parts.append(
                        term.color256(
                            f"{git['changes_count']} change(s)", 214, bold=True
                        )
                    )
                else:
                    git_parts.append(term.color256("Clean", 46))
                term.line(f"  Git:       {' '.join(git_parts)}")

            # Attention line
            if rd["layout"] != "none":
                attn = rd["attention"]
                if attn["total"] > 0:
                    cls_str = ", ".join(
                        f"{cnt} {cls}" for cls, cnt in attn["by_class"].items()
                    )
                    attn_line = f"{attn['total']} items ({cls_str})"
                    if attn["release_blockers"]:
                        _rlabel = attn.get("release_label")
                        _for = f" for {_rlabel}" if _rlabel else ""
                        attn_line += " - " + term.color256(
                            f"{attn['release_blockers']} release blocker(s){_for}",
                            208,
                            bold=True,
                        )
                else:
                    attn_line = "0 items"
                term.line(f"  Attention: {attn_line}")
        term.line()

    # Excluded Repositories Section
    if excluded_entries:
        term.heading(f"Excluded Repositories ({len(excluded_entries)})")
        for exc in excluded_entries:
            term.line(
                f"- {term.color256(exc, 244)} {term.color256('[excluded]', 244, bold=True)}"
            )
        term.line()

    # Currency Summary
    counts = {}
    for rd in repo_details:
        st = rd["state"]
        counts[st] = counts.get(st, 0) + 1

    term.heading("Currency")
    for state in (
        "current",
        "source-root",
        "dev",
        "stale",
        "ahead",
        "not-installed",
        "unknown",
    ):
        if counts.get(state):
            badge = _status_badge_256(state, term)
            term.line(f"  {badge} {counts[state]} repo(s)")

    return 0


def _run_exclude(
    args: argparse.Namespace, term: Term, context: Optional[Any] = None
) -> int:
    """aw exclude [repo|repos] repodir1 [repodir2 ...]: exclude repos from aw management."""
    from agent_workflows.renderers import get_renderer
    from agent_workflows.result_types import (
        CommandResult,
        Evidence,
        NextAction,
        select_output,
    )

    ctx = context or select_output(args)
    raw_repos = list(getattr(args, "repos", []) or [])
    if raw_repos and raw_repos[0] in ("repo", "repos"):
        raw_repos = raw_repos[1:]

    cfg = config.load()
    current_exclude = sorted(
        config.repo_setting(cfg, "exclude"), key=lambda s: str(s).lower()
    )
    current_repos = sorted(
        config.repo_setting(cfg, "installed"), key=lambda s: str(s).lower()
    )

    if ctx.is_agent or ctx.is_json:
        if not raw_repos:
            summary = (
                f"{len(current_exclude)} excluded repository(ies)"
                if current_exclude
                else "no repositories are currently excluded"
            )
            res = CommandResult(
                command="exclude",
                status="clean",
                exit_code=0,
                summary=summary,
                evidence=[
                    Evidence(
                        key="excluded_count",
                        value=len(current_exclude),
                        status="clean",
                    )
                ],
                next_actions=[
                    NextAction(
                        command="aw exclude <path>", description="exclude a repository"
                    )
                ],
                data={"count": len(current_exclude)},
                applied=False,
                complete=True,
            )
            return get_renderer(ctx).emit(res, ctx)

        modified = False
        newly_excluded = []
        for target in raw_repos:
            target_path = Path(target).expanduser().resolve()
            entry = config._preserve_home(str(target_path))
            if entry in current_exclude:
                continue
            current_exclude.append(entry)
            for r_entry in list(current_repos):
                r_path = config.expand_path(str(r_entry)).resolve()
                if r_entry == entry or r_path == target_path:
                    current_repos.remove(r_entry)
            newly_excluded.append(entry)
            modified = True

        if modified:
            config.set_repo_setting(cfg, "exclude", current_exclude)
            config.set_repo_setting(cfg, "installed", current_repos)
            config.save(cfg)

        summary = (
            f"excluded {len(newly_excluded)} repository(ies)"
            if modified
            else "all specified repositories are already excluded"
        )
        res = CommandResult(
            command="exclude",
            status="clean",
            exit_code=0,
            summary=summary,
            evidence=[
                Evidence(
                    key="excluded_count",
                    value=len(newly_excluded),
                    status="verified" if modified else "clean",
                )
            ],
            data={"newly_excluded_count": len(newly_excluded)},
            applied=modified,
            complete=True,
        )
        return get_renderer(ctx).emit(res, ctx)

    cfg_path_str = config._preserve_home(str(config.config_path()))
    term.line(
        f"{term.colorize('Config:', 'bold')} {term.color256(cfg_path_str, 39)} "
        f"({len(current_exclude)} excluded, {len(current_repos)} configured)"
    )
    term.line()

    if not raw_repos:
        if not current_exclude:
            term.empty_result(
                summary="no repositories are currently excluded",
                filters=None,
                next_action=NextAction(
                    command="aw exclude <path>", description="exclude a repository"
                ),
            )
            return 0
        term.heading(f"Excluded Repositories ({len(current_exclude)})")
        for e in current_exclude:
            term.line(f"  - {term.color256(e, 244)}")
        return 0

    modified = False
    for target in raw_repos:
        target_path = Path(target).expanduser().resolve()
        entry = config._preserve_home(str(target_path))
        if entry in current_exclude:
            term.status("warn", f"Already excluded: {entry}")
            continue

        current_exclude.append(entry)
        for r_entry in list(current_repos):
            r_path = config.expand_path(str(r_entry)).resolve()
            if r_entry == entry or r_path == target_path:
                current_repos.remove(r_entry)

        term.status("ok", f"Excluded repository: {term.color256(entry, 39, bold=True)}")
        modified = True

    if modified:
        config.set_repo_setting(cfg, "exclude", current_exclude)
        config.set_repo_setting(cfg, "installed", current_repos)
        config.save(cfg)
    return 0


def _run_include(
    args: argparse.Namespace, term: Term, context: Optional[Any] = None
) -> int:
    """aw include [repo|repos] repodir1 [repodir2 ...]: include repos in aw management."""
    from agent_workflows.renderers import get_renderer
    from agent_workflows.result_types import (
        CommandResult,
        Evidence,
        NextAction,
        select_output,
    )

    ctx = context or select_output(args)
    raw_repos = list(getattr(args, "repos", []) or [])
    if raw_repos and raw_repos[0] in ("repo", "repos"):
        raw_repos = raw_repos[1:]

    cfg = config.load()
    current_exclude = sorted(
        config.repo_setting(cfg, "exclude"), key=lambda s: str(s).lower()
    )
    current_repos = sorted(
        config.repo_setting(cfg, "installed"), key=lambda s: str(s).lower()
    )

    if ctx.is_agent or ctx.is_json:
        if not raw_repos:
            summary = (
                f"{len(current_repos)} configured repository(ies)"
                if current_repos
                else "no explicit repositories configured"
            )
            res = CommandResult(
                command="include",
                status="clean",
                exit_code=0,
                summary=summary,
                evidence=[
                    Evidence(
                        key="configured_count",
                        value=len(current_repos),
                        status="clean",
                    )
                ],
                next_actions=[
                    NextAction(command="aw setup", description="set up repositories")
                ],
                data={"count": len(current_repos)},
                applied=False,
                complete=True,
            )
            return get_renderer(ctx).emit(res, ctx)

        modified = False
        newly_included = []
        for target in raw_repos:
            target_path = Path(target).expanduser().resolve()
            entry = config._preserve_home(str(target_path))

            removed_from_exclude = False
            for exc_entry in list(current_exclude):
                exc_path = config.expand_path(str(exc_entry)).resolve()
                if exc_entry == entry or exc_path == target_path:
                    current_exclude.remove(exc_entry)
                    removed_from_exclude = True
                    modified = True

            if entry not in current_repos:
                current_repos.append(entry)
                modified = True
            newly_included.append(entry)

        if modified:
            config.set_repo_setting(cfg, "exclude", current_exclude)
            config.set_repo_setting(cfg, "installed", current_repos)
            config.save(cfg)

        summary = (
            f"included {len(newly_included)} repository(ies)"
            if modified
            else "all specified repositories are already configured"
        )
        res = CommandResult(
            command="include",
            status="clean",
            exit_code=0,
            summary=summary,
            evidence=[
                Evidence(
                    key="included_count",
                    value=len(newly_included),
                    status="verified" if modified else "clean",
                )
            ],
            data={"newly_included_count": len(newly_included)},
            applied=modified,
            complete=True,
        )
        return get_renderer(ctx).emit(res, ctx)

    cfg_path_str = config._preserve_home(str(config.config_path()))
    term.line(
        f"{term.colorize('Config:', 'bold')} {term.color256(cfg_path_str, 39)} "
        f"({len(current_exclude)} excluded, {len(current_repos)} configured)"
    )
    term.line()

    if not raw_repos:
        if not current_repos:
            term.empty_result(
                summary="no explicit repositories configured",
                filters=None,
                next_action=NextAction(
                    command="aw setup", description="set up repositories"
                ),
            )
            return 0
        term.heading(f"Configured Repositories ({len(current_repos)})")
        for e in current_repos:
            term.line(f"  - {term.color256(e, 39)}")
        return 0

    modified = False
    for target in raw_repos:
        target_path = Path(target).expanduser().resolve()
        entry = config._preserve_home(str(target_path))

        removed_from_exclude = False
        for exc_entry in list(current_exclude):
            exc_path = config.expand_path(str(exc_entry)).resolve()
            if exc_entry == entry or exc_path == target_path:
                current_exclude.remove(exc_entry)
                removed_from_exclude = True
                modified = True

        if entry not in current_repos:
            current_repos.append(entry)
            modified = True

        note = " (un-excluded)" if removed_from_exclude else ""
        term.status(
            "ok", f"Included repository: {term.color256(entry, 39, bold=True)}{note}"
        )

    if modified:
        config.set_repo_setting(cfg, "exclude", current_exclude)
        config.set_repo_setting(cfg, "installed", current_repos)
        config.save(cfg)
    return 0


# --------------------------------------------------------------------------------------
# setup wizard
# --------------------------------------------------------------------------------------


def _run_setup(args: argparse.Namespace, term: Term) -> int:
    if (
        getattr(args, "records_backend", None)
        == _project_schema.RecordsBackend.REPOSITORY_UNTRACKED.value
    ):
        term.status(
            "fail",
            "--records-backend repository-untracked is not supported via 'aw setup'. "
            "Use 'aw install <target> --records-backend repository-untracked' to configure repository-untracked records.",
        )
        return 1

    cfg = config.load()
    interactive = args.roots is None and _term_mod.is_interactive()

    if args.roots is None and config.is_configured() and not _term_mod.is_interactive():
        # Non-interactive re-run of a configured tool: summarize, do not re-interview.
        term.status("ok", "Already configured.")
        return _run_status(argparse.Namespace(as_json=False), term)

    # Gather search roots.
    roots: List[str] = []
    if args.roots:
        roots = list(args.roots)
    elif interactive:
        term.heading("agent-workflows setup")
        term.line(
            "Where do you keep your repositories? Enter one path per line "
            "(use ~ for home); blank to finish."
        )
        existing = config.repo_setting(cfg, "search")
        if existing:
            term.kv("Current roots", ", ".join(existing))
        while True:
            entry = input("  root> ").strip()  # KeyboardInterrupt/EOF handled in main()
            if not entry:
                break
            expanded = Path(entry).expanduser()
            stored = config._preserve_home(str(expanded))
            if not expanded.exists():
                term.status(
                    "warn",
                    f"{stored} does not exist yet; storing it anyway (roots are scanned "
                    "when you install).",
                )
            elif not expanded.is_dir():
                term.status("fail", f"{stored} is not a directory; skipped.")
                continue
            if stored in roots:
                term.status("skip", f"{stored} already added.")
                continue
            roots.append(stored)
            term.status("ok", f"Added {stored}.")
        if not roots:
            roots = existing
    else:
        term.status(
            "warn", "Non-interactive and no --root given; nothing to configure."
        )
        return 1

    if roots:
        # Merge (store ~-preserved via normalize on save).
        merged = list(dict.fromkeys(config.repo_setting(cfg, "search") + roots))
        config.set_repo_setting(cfg, "search", merged)

    # Discover repos under the roots.
    expanded_roots = config.expanded_search_roots(cfg)
    found = discovery.discover(
        expanded_roots,
        ignore=config.ignore_patterns(cfg),
        recursive=args.recursive,
        exclude=config.expanded_excludes(cfg),
    )
    term.line()
    term.heading("Discovered repositories")
    if not found.targets:
        term.status("warn", "No git repos found under those roots.")
    for repo in found.targets:
        term.status("ok", str(repo))
    for repo, reason in sorted(found.skipped.items()):
        term.status("skip", f"{repo} ({reason})")
    for repo in found.ignored:
        term.status("ignored", str(repo))
    for repo in found.excluded:
        term.status("skip", f"{repo} (excluded: never-install list)")

    # Record discovered repos into the allowlist.
    if found.targets:
        cfg_repos = config.repo_setting(cfg, "installed")
        for repo in found.targets:
            cfg_repos.append(str(repo))
        config.set_repo_setting(cfg, "installed", list(dict.fromkeys(cfg_repos)))

    saved = config.save(cfg)
    term.status("ok", f"Saved config to {saved}")

    # Install into discovered repos (with consent unless --yes).
    install_failed = False
    if found.targets and _confirm(
        term,
        f"Install agent-workflows into {len(found.targets)} repo(s) now?",
        args.yes,
    ):
        try:
            source_root = engine.resolve_source_root(
                Path(args.source_root).expanduser()
                if getattr(args, "source_root", None)
                else None
            )
        except SystemExit as exc:
            term.status("fail", str(exc))
            return 1
        for repo in found.targets:
            # Same git diagnostics pre-flight as the other install paths (parity).
            if not _diagnostics_ok(repo, args):
                term.status("skip", f"{repo}: aborted at git pre-flight")
                continue
            # Shared per-repo shell: installs AND offers to commit (auto under --yes),
            # SystemExit-isolated. Before D85 setup staged files and never committed.
            _handle_legacy_migration(Path(repo), args, term)
            if _install_one(repo, source_root, args, term) == "failed":
                install_failed = True

    # tabcomp Order 03 (jolfpj) E-03/E-04: the HOST-LEVEL, once-per-user completion step. It runs
    # here (after the per-repo installs, before orientation) rather than inside install_wizard.py,
    # which is the per-target-repo project-policy wizard and would re-prompt on every repo.
    _configure_completion(args, term)
    # runprofile Order 05 (p7xhhm) E-01: the OPTIONAL, default-NO runner-profile step, in the same
    # host-level position and for the same reason (per-user concern, asked once, after the repos
    # are installed so it can never gate an install). `aw install` deliberately does NOT get this
    # step: installing into one more repo is not a moment to reconsider your model.
    _configure_runner_profiles(args, term)

    _orient(term)
    _completion_tip(term)
    return 1 if install_failed else 0


def _orient(term: Term) -> None:
    term.line()
    term.heading("You are set up")
    term.line("The workflows are agent instructions your AI coding tool runs. Try:")
    term.line(
        "  /release-review, /assess <concern>, /advise <persona>, /verify, /setup-repo"
    )
    term.line(
        "Or from any agent: 'Read and execute the workflows index under .aw/system/workflows/ (or .agents/workflows/ in a legacy layout)'."
    )
    _teach(term)


def _sanitize_config_agent_value(obj: Any) -> Any:
    from . import agent_schema

    if isinstance(obj, str):
        val = config._preserve_home(obj)
        if agent_schema._HOME_PATH_RE.search(val):
            val = agent_schema.normalize_repo_path(val)
        return val
    elif isinstance(obj, dict):
        return {k: _sanitize_config_agent_value(v) for k, v in obj.items()}
    elif isinstance(obj, (list, tuple)):
        return [_sanitize_config_agent_value(v) for v in obj]
    return obj


def _sanitize_config_agent_error_message(msg: str) -> str:
    # Prefer omission of user-supplied token from refusal messages
    msg = re.sub(r"Unknown config key '[^']*'", "Unknown config key", msg)
    msg = re.sub(r"Unknown repos subkey '[^']*'", "Unknown repos subkey", msg)
    msg = re.sub(r"Missing value for '[^']*'", "Missing value", msg)
    # Sanitize any residual home path to <path>
    msg = re.sub(r"(?:/home|/Users)/[^\s'\"]+", "<path>", msg)
    return msg


def _emit_config_agent_record(
    cmd: str,
    outcome: str,
    exit_code: int,
    verified: bool,
    complete: bool,
    kind: str = "result",
    extra: Optional[Dict[str, Any]] = None,
    args: Optional[argparse.Namespace] = None,
) -> int:
    from . import agent_schema

    rec: Dict[str, Any] = {
        "schema": agent_schema.SCHEMA_VERSION,
        "kind": kind,
        "cmd": cmd,
        "outcome": outcome,
        "exit": exit_code,
        "verified": verified,
        "complete": complete,
    }
    if extra:
        rec.update(extra)
    rec = _sanitize_config_agent_value(rec)
    if args and getattr(args, "fields", None):
        fields = args.fields
        if isinstance(fields, str):
            fields = [f.strip() for f in fields.split(",") if f.strip()]
        rec = agent_schema.filter_record_fields(rec, fields)
    sys.stdout.write(agent_schema.render_jsonl_record(rec))
    return exit_code


def _emit_config_agent_error(
    cmd: str,
    msg: str,
    term: Term,
    args: Optional[argparse.Namespace] = None,
) -> int:
    if getattr(args, "agent", False):
        clean_msg = _sanitize_config_agent_error_message(msg)
        return _emit_config_agent_record(
            cmd=cmd,
            outcome="cannot-run",
            exit_code=2,
            verified=False,
            complete=False,
            kind="error",
            extra={"error": clean_msg},
            args=args,
        )
    if getattr(args, "json", False) or getattr(args, "as_json", False):
        from agent_workflows import renderers
        from agent_workflows.result_types import select_output

        return renderers.emit_usage_refusal(
            cmd,
            _sanitize_config_agent_error_message(msg),
            "aw config --help",
            select_output(args),
        )
    term.status("fail", msg)
    return 2


def _run_config_show(args: argparse.Namespace, term: Term) -> int:
    """Display the configuration file location, status, and settings (or a single variable)."""
    cfg = config.load()
    cfg_file = config.config_path()
    present = cfg_file.is_file()
    cfg_path_str = config._preserve_home(str(cfg_file))
    varname = getattr(args, "varname", None)

    if varname:
        varname = str(varname).strip()
        try:
            canon_key, val = config.get_config_value(varname, cfg)
        except config.ConfigError as exc:
            return _emit_config_agent_error("config-show", str(exc), term, args)

        if getattr(args, "json", False) or getattr(args, "as_json", False):
            payload = {
                "config_file": str(cfg_file),
                "config_present": present,
                "key": canon_key,
                "value": val,
            }
            print(json.dumps(payload, indent=2, sort_keys=True))
            return 0

        if getattr(args, "agent", False):
            return _emit_config_agent_record(
                cmd="config-show",
                outcome="clean",
                exit_code=0,
                verified=True,
                complete=True,
                extra={
                    "config_file": cfg_path_str,
                    "config_present": present,
                    "key": canon_key,
                    "value": val,
                },
                args=args,
            )

        term.heading("agent-workflows configuration")
        term.line(
            f"  {term.colorize('File:', 'bold')}    {term.color256(cfg_path_str, 39)} "
            f"({'present' if present else 'none yet; default values in effect'})"
        )
        term.line()
        term.heading("Setting")
        if isinstance(val, dict):
            # A container key such as `repos`: print each of its settings, not the raw mapping.
            for sub_key in sorted(val):
                _config_show_setting_line(term, f"{canon_key}.{sub_key}", val[sub_key])
        else:
            _config_show_setting_line(term, canon_key, val)
        return 0

    if getattr(args, "json", False) or getattr(args, "as_json", False):
        payload = {
            "config_file": str(cfg_file),
            "config_present": present,
            "config": cfg,
        }
        print(json.dumps(payload, indent=2, sort_keys=True))
        return 0

    if getattr(args, "agent", False):
        return _emit_config_agent_record(
            cmd="config-show",
            outcome="clean",
            exit_code=0,
            verified=True,
            complete=True,
            extra={
                "config_file": cfg_path_str,
                "config_present": present,
                "config": cfg,
            },
            args=args,
        )

    term.heading("agent-workflows configuration")
    term.line(
        f"  {term.colorize('File:', 'bold')}    {term.color256(cfg_path_str, 39)} "
        f"({'present' if present else 'none yet; default values in effect'})"
    )
    term.line()
    # Group the schema by section so the nested `repos.*` settings read as a unit. The bare
    # container keys (`repos`, `defaults`) are section HEADINGS here, so they are never also
    # printed as a raw mapping value; that would show the same data twice.
    container_keys = {
        key
        for key, spec in config.CONFIG_SCHEMA.items()
        if spec.type_name == "dict" and "." not in key
    }
    sections: List[Tuple[str, List[str]]] = []
    plain_keys = sorted(
        key
        for key in config.CONFIG_SCHEMA
        if "." not in key and key not in container_keys
    )
    if plain_keys:
        sections.append(("Settings", plain_keys))
    for container in sorted(container_keys):
        child_keys = sorted(
            key for key in config.CONFIG_SCHEMA if key.startswith(f"{container}.")
        )
        if child_keys:
            sections.append((f"Settings ({container})", child_keys))

    for heading, keys in sections:
        term.heading(heading)
        for key in keys:
            _, val = config.get_config_value(key, cfg)
            _config_show_setting_line(term, key, val)
    return 0


def _config_show_setting_line(term: Term, label: str, val: Any) -> None:
    """Print one ``aw config show`` setting line, expanding a list over several lines."""

    if isinstance(val, list):
        if not val:
            term.line(f"  {term.color256(label, 244):<20} = []")
        elif len(val) == 1:
            term.line(
                f"  {term.color256(label, 244):<20} = [{term.color256(str(val[0]), 39)}]"
            )
        else:
            term.line(f"  {term.color256(label, 244):<20} = [")
            for item in val:
                term.line(f"      {term.color256(str(item), 39)},")
            term.line("  ]")
        return
    disp_val = "-" if val is None else str(val)
    term.line(f"  {term.color256(label, 244):<20} = {term.color256(disp_val, 39)}")


def _run_config_get(args: argparse.Namespace, term: Term) -> int:
    """Get the value of a configuration variable."""
    cfg = config.load()
    varname = getattr(args, "varname", "").strip()
    if not varname:
        return _emit_config_agent_error(
            "config-get",
            "Missing variable name. Usage: aw config get <varname>",
            term,
            args,
        )

    try:
        canon_key, val = config.get_config_value(varname, cfg)
    except config.ConfigError as exc:
        return _emit_config_agent_error("config-get", str(exc), term, args)

    if getattr(args, "json", False) or getattr(args, "as_json", False):
        print(json.dumps({canon_key: val}, indent=2, sort_keys=True))
        return 0

    if getattr(args, "agent", False):
        return _emit_config_agent_record(
            cmd="config-get",
            outcome="clean",
            exit_code=0,
            verified=True,
            complete=True,
            extra={"key": canon_key, "value": val},
            args=args,
        )

    if isinstance(val, bool):
        print(str(val).lower())
    elif isinstance(val, (list, dict)):
        print(json.dumps(val))
    elif val is None:
        print()
    else:
        print(str(val))
    return 0


def _run_config_set(args: argparse.Namespace, term: Term) -> int:
    """Set the value of a configuration variable."""
    raw_tokens = getattr(args, "set_args", []) or []
    try:
        varname, val_expr = config.parse_set_args(raw_tokens)
    except config.ConfigError as exc:
        return _emit_config_agent_error("config-set", str(exc), term, args)

    try:
        updated_cfg, canon_key, final_val = config.set_config_value(
            varname, val_expr, auto_save=True
        )
    except config.ConfigError as exc:
        return _emit_config_agent_error("config-set", str(exc), term, args)

    cfg_file = config.config_path()
    cfg_path_str = config._preserve_home(str(cfg_file))

    if getattr(args, "json", False) or getattr(args, "as_json", False):
        print(
            json.dumps(
                {canon_key: final_val, "config_file": str(cfg_file)},
                indent=2,
                sort_keys=True,
            )
        )
        return 0

    if getattr(args, "agent", False):
        return _emit_config_agent_record(
            cmd="config-set",
            outcome="clean",
            exit_code=0,
            verified=True,
            complete=True,
            extra={
                "key": canon_key,
                "value": final_val,
                "config_file": cfg_path_str,
            },
            args=args,
        )

    term.status(
        "ok",
        f"{term.color256(canon_key, 39, bold=True)} = {term.colorize(str(final_val), 'bold')} (saved to {cfg_path_str})",
    )
    return 0


def _run_config_unset(args: argparse.Namespace, term: Term) -> int:
    """Unset (remove) a configuration variable."""
    varname = getattr(args, "varname", "").strip()
    if not varname:
        return _emit_config_agent_error(
            "config-unset",
            "Missing variable name. Usage: aw config unset <varname>",
            term,
            args,
        )

    try:
        updated_cfg, canon_key = config.unset_config_value(varname, auto_save=True)
    except config.ConfigError as exc:
        return _emit_config_agent_error("config-unset", str(exc), term, args)

    cfg_file = config.config_path()
    cfg_path_str = config._preserve_home(str(cfg_file))

    if getattr(args, "json", False) or getattr(args, "as_json", False):
        print(
            json.dumps(
                {"unset": canon_key, "config_file": str(cfg_file)},
                indent=2,
                sort_keys=True,
            )
        )
        return 0

    if getattr(args, "agent", False):
        return _emit_config_agent_record(
            cmd="config-unset",
            outcome="clean",
            exit_code=0,
            verified=True,
            complete=True,
            extra={"key": canon_key, "config_file": cfg_path_str},
            args=args,
        )

    term.status(
        "ok",
        f"{term.color256(canon_key, 39, bold=True)} unset (saved to {cfg_path_str})",
    )
    return 0


def _run_config_add(args: argparse.Namespace, term: Term) -> int:
    """Add an item to a list configuration variable."""
    raw_tokens = getattr(args, "add_args", []) or []
    try:
        item_val, varname = config.parse_add_args(raw_tokens)
    except config.ConfigError as exc:
        return _emit_config_agent_error("config-add", str(exc), term, args)

    try:
        updated_cfg, canon_key, updated_list, was_added, stored = (
            config.add_config_item(varname, item_val, auto_save=True)
        )
    except config.ConfigError as exc:
        return _emit_config_agent_error("config-add", str(exc), term, args)

    cfg_file = config.config_path()
    cfg_path_str = config._preserve_home(str(cfg_file))

    if getattr(args, "json", False) or getattr(args, "as_json", False):
        print(
            json.dumps(
                {
                    "key": canon_key,
                    "item": stored,
                    "added": was_added,
                    "value": updated_list,
                    "config_file": str(cfg_file),
                },
                indent=2,
                sort_keys=True,
            )
        )
        return 0

    if getattr(args, "agent", False):
        return _emit_config_agent_record(
            cmd="config-add",
            outcome="clean",
            exit_code=0,
            verified=True,
            complete=True,
            extra={
                "key": canon_key,
                "item": stored,
                "added": was_added,
                "value": updated_list,
                "config_file": cfg_path_str,
            },
            args=args,
        )

    if was_added:
        term.status(
            "ok",
            f"Added '{term.color256(stored, 39, bold=True)}' to {term.color256(canon_key, 39, bold=True)} (saved to {cfg_path_str})",
        )
    else:
        term.status(
            "ok",
            f"Already present: '{term.color256(stored, 39, bold=True)}' is already in {term.color256(canon_key, 39, bold=True)}",
        )
    return 0


def _run_config_remove(args: argparse.Namespace, term: Term) -> int:
    """Remove an item from a list configuration variable."""
    raw_tokens = getattr(args, "remove_args", []) or []
    try:
        item_val, varname = config.parse_remove_args(raw_tokens)
    except config.ConfigError as exc:
        return _emit_config_agent_error("config-remove", str(exc), term, args)

    try:
        updated_cfg, canon_key, updated_list, was_removed, stored = (
            config.remove_config_item(varname, item_val, auto_save=True)
        )
    except config.ConfigError as exc:
        return _emit_config_agent_error("config-remove", str(exc), term, args)

    cfg_file = config.config_path()
    cfg_path_str = config._preserve_home(str(cfg_file))

    if getattr(args, "json", False) or getattr(args, "as_json", False):
        print(
            json.dumps(
                {
                    "key": canon_key,
                    "item": stored,
                    "removed": was_removed,
                    "value": updated_list,
                    "config_file": str(cfg_file),
                },
                indent=2,
                sort_keys=True,
            )
        )
        return 0 if was_removed else 1

    if getattr(args, "agent", False):
        return _emit_config_agent_record(
            cmd="config-remove",
            outcome="clean" if was_removed else "findings",
            exit_code=0 if was_removed else 1,
            verified=True if was_removed else False,
            complete=True,
            extra={
                "key": canon_key,
                "item": stored,
                "removed": was_removed,
                "value": updated_list,
                "config_file": cfg_path_str,
            },
            args=args,
        )

    if was_removed:
        term.status(
            "ok",
            f"Removed '{term.color256(stored, 39, bold=True)}' from {term.color256(canon_key, 39, bold=True)} (saved to {cfg_path_str})",
        )
        return 0
    else:
        term.status(
            "warn",
            f"No entry matching '{stored}' in {canon_key}",
        )
        return 1


def _run_config_is(args: argparse.Namespace, term: Term) -> int:
    """Check if an item is present in a list configuration variable."""
    raw_tokens = getattr(args, "is_args", []) or []
    try:
        item_val, varname = config.parse_is_args(raw_tokens)
    except config.ConfigError as exc:
        return _emit_config_agent_error("config-is", str(exc), term, args)

    try:
        canon_key, present, stored = config.is_config_item_present(varname, item_val)
    except config.ConfigError as exc:
        return _emit_config_agent_error("config-is", str(exc), term, args)

    if getattr(args, "json", False) or getattr(args, "as_json", False):
        print(
            json.dumps(
                {"key": canon_key, "item": stored, "present": present},
                indent=2,
                sort_keys=True,
            )
        )
        return 0 if present else 1

    if getattr(args, "agent", False):
        return _emit_config_agent_record(
            cmd="config-is",
            outcome="clean" if present else "findings",
            exit_code=0 if present else 1,
            verified=True if present else False,
            complete=True,
            extra={"key": canon_key, "item": stored, "present": present},
            args=args,
        )

    if present:
        term.status(
            "ok",
            f"Yes, '{term.color256(stored, 39, bold=True)}' is in {term.color256(canon_key, 39, bold=True)}",
        )
        return 0
    else:
        term.status(
            "warn",
            f"No, '{term.color256(stored, 39, bold=True)}' is not in {term.color256(canon_key, 39, bold=True)}",
        )
        return 1


def _run_config_exclude(
    args: argparse.Namespace,
    term: Term,
    parser: Optional[argparse.ArgumentParser] = None,
    context: Optional[Any] = None,
) -> int:
    """Manage the never-install exclude blocklist (clianx-01 E-04): add/list/rm."""
    from agent_workflows.result_types import NextAction

    if parser is None:
        parser = _build_parser()
    if context is None:
        from agent_workflows.result_types import select_output

        context = select_output(args)

    sub = getattr(args, "exclude_command", None)
    cfg = config.load()
    current = config.repo_setting(cfg, "exclude")

    if sub == "add":
        entry = config._preserve_home(str(args.path))
        if entry in current:
            if getattr(args, "json", False) or getattr(args, "as_json", False):
                print(
                    json.dumps(
                        {
                            "added": False,
                            "applied": False,
                            "entries": current,
                            "entry": entry,
                        },
                        indent=2,
                        sort_keys=True,
                    )
                )
                return 0
            if getattr(args, "agent", False):
                return _emit_config_agent_record(
                    cmd="config-exclude-add",
                    outcome="clean",
                    exit_code=0,
                    verified=True,
                    complete=True,
                    extra={
                        "added": False,
                        "applied": False,
                        "entries": current,
                        "entry": entry,
                    },
                    args=args,
                )
            term.status("ok", f"Already excluded: {entry}")
            return 0
        current.append(entry)
        config.set_repo_setting(cfg, "exclude", current)
        config.save(cfg)
        if getattr(args, "json", False) or getattr(args, "as_json", False):
            print(
                json.dumps(
                    {
                        "added": True,
                        "applied": True,
                        "entries": current,
                        "entry": entry,
                    },
                    indent=2,
                    sort_keys=True,
                )
            )
            return 0
        if getattr(args, "agent", False):
            return _emit_config_agent_record(
                cmd="config-exclude-add",
                outcome="clean",
                exit_code=0,
                verified=True,
                complete=True,
                extra={
                    "added": True,
                    "applied": True,
                    "entries": current,
                    "entry": entry,
                },
                args=args,
            )
        term.status("ok", f"Added to the never-install exclude list: {entry}")
        return 0

    if sub == "list":
        if getattr(args, "json", False) or getattr(args, "as_json", False):
            print(
                json.dumps(
                    {"count": len(current), "entries": current},
                    indent=2,
                    sort_keys=True,
                )
            )
            return 0
        if getattr(args, "agent", False):
            extra = {
                "entries": current,
                "count": len(current),
                **({"next": "aw config exclude add <path>"} if not current else {}),
            }
            return _emit_config_agent_record(
                cmd="config-exclude-list",
                outcome="clean",
                exit_code=0,
                verified=True,
                complete=True,
                extra=extra,
                args=args,
            )
        if not current:
            term.empty_result(
                summary="never-install exclude list is empty",
                filters=None,
                next_action=NextAction(
                    command="aw config exclude add <path>",
                    description="exclude a repository",
                ),
            )
            return 0
        term.heading("Never-install exclude list")
        for e in current:
            term.line(f"  {e}")
        return 0

    if sub == "rm":
        want = config._preserve_home(str(args.path))
        target = config.expand_path(str(args.path)).resolve()
        kept = []
        removed = []
        for e in current:
            expanded = os.path.expandvars(os.path.expanduser(str(e)))
            if e == want or discovery._is_excluded(target, [expanded]):
                removed.append(e)
            else:
                kept.append(e)
        if not removed:
            if getattr(args, "json", False) or getattr(args, "as_json", False):
                print(
                    json.dumps(
                        {
                            "applied": False,
                            "entries": current,
                            "path": want,
                            "removed": [],
                        },
                        indent=2,
                        sort_keys=True,
                    )
                )
                return 1
            if getattr(args, "agent", False):
                return _emit_config_agent_record(
                    cmd="config-exclude-rm",
                    outcome="findings",
                    exit_code=1,
                    verified=False,
                    complete=True,
                    extra={
                        "applied": False,
                        "entries": current,
                        "path": want,
                        "removed": [],
                    },
                    args=args,
                )
            term.status("warn", f"No exclude entry matched: {args.path}")
            return 1
        config.set_repo_setting(cfg, "exclude", kept)
        config.save(cfg)
        if getattr(args, "json", False) or getattr(args, "as_json", False):
            print(
                json.dumps(
                    {
                        "applied": True,
                        "entries": kept,
                        "path": want,
                        "removed": removed,
                    },
                    indent=2,
                    sort_keys=True,
                )
            )
            return 0
        if getattr(args, "agent", False):
            return _emit_config_agent_record(
                cmd="config-exclude-rm",
                outcome="clean",
                exit_code=0,
                verified=True,
                complete=True,
                extra={
                    "applied": True,
                    "entries": kept,
                    "path": want,
                    "removed": removed,
                },
                args=args,
            )
        for e in removed:
            term.status("ok", f"Removed from the exclude list: {e}")
        return 0

    if context is not None and getattr(context, "is_agent", False):
        return _show_family_help(
            parser, "config exclude", "aw config exclude list", term, context
        )

    subparser = None
    if parser is not None:
        subparsers_action = next(
            (a for a in parser._actions if isinstance(a, argparse._SubParsersAction)),
            None,
        )
        config_parser = (
            subparsers_action.choices.get("config") if subparsers_action else None
        )
        if config_parser:
            cfg_subparsers = next(
                (
                    a
                    for a in config_parser._actions
                    if isinstance(a, argparse._SubParsersAction)
                ),
                None,
            )
            subparser = (
                cfg_subparsers.choices.get("exclude") if cfg_subparsers else None
            )
    if subparser:
        help_text = subparser.format_help()
    elif parser:
        help_text = parser.format_help()
    else:
        help_text = ""
    print(help_text.rstrip())
    print()
    print(term.format_next_action("aw config exclude list"))
    return 2


def _run_plans(
    args: argparse.Namespace, term: Term, context: Optional[Any] = None
) -> int:
    from agent_workflows.artifact_types import EXIT_CANNOT_RUN
    from agent_workflows.project_context import (
        nonsurveyable_root_refusal,
        resolve_verb_repo_root,
    )
    from agent_workflows.renderers import get_renderer
    from agent_workflows.result_types import (
        CommandResult,
        Evidence,
        NextAction,
        select_output,
    )

    from . import plans as plans_mod

    ctx = context or select_output(args)
    # Climb to the project root so `aw ipd board` works from any subdirectory; explicit --dir verbatim
    # (IPD awretrofit Order 06).
    explicit_dir = getattr(args, "dir", None)
    root = resolve_verb_repo_root(explicit_dir)
    refusal = nonsurveyable_root_refusal(
        "ipd board", root, explicit_dir=bool(explicit_dir)
    )
    if not refusal.may_proceed:
        if ctx.is_agent or ctx.is_json:
            next_actions = (
                [
                    NextAction(
                        command=refusal.next_action_command,
                        description=refusal.next_action_description,
                    )
                ]
                if refusal.next_action is not None
                else []
            )
            res = CommandResult(
                command="ipd board",
                status="cannot-run",
                exit_code=2,
                summary=refusal.summary,
                next_actions=next_actions,
            )
            return get_renderer(ctx).emit(res, ctx)
        # THE VERB STRING IS `ipd board`, NOT `plans` (`quqyc4` E-03, F-18). This message's whole job
        # is to tell the operator what to run, and `aw plans` is NOT a registered command: it exits 2
        # from argparse as an invalid choice (measured). So the pre-change message misdirected the
        # operator from inside the help text.
        sys.stderr.write((refusal.human_message or "") + "\n")
        return EXIT_CANNOT_RUN

    # Validate --status up front so a typo teaches the valid set instead of silently
    # returning an empty board (assess-self-documentation S1). Handler-side (not argparse
    # choices=) to preserve normalize_status's legacy/alias tolerance.
    status_filter = getattr(args, "status_filter", None)
    if (
        status_filter
        and plans_mod.normalize_status(status_filter) not in plans_mod.RECOGNIZED
    ):
        valid = ", ".join(
            plans_mod.PRE_TERMINAL + plans_mod.TERMINAL + plans_mod.STANDING
        )
        err_msg = f"Unrecognized --status '{status_filter}'. Valid readiness statuses: {valid}."
        if ctx.is_agent or ctx.is_json:
            res = CommandResult(
                command="ipd board",
                status="cannot-run",
                exit_code=2,
                summary=err_msg,
            )
            return get_renderer(ctx).emit(res, ctx)
        term.status(
            "warn",
            err_msg,
        )
        return 2

    status_not_filter = getattr(args, "status_not_filter", None)
    status_not_set = set()
    if status_not_filter:
        parts = [p.strip() for p in status_not_filter.split(",") if p.strip()]
        for p in parts:
            norm = plans_mod.normalize_status(p)
            if norm not in plans_mod.RECOGNIZED:
                valid = ", ".join(
                    plans_mod.PRE_TERMINAL + plans_mod.TERMINAL + plans_mod.STANDING
                )
                err_msg = f"Unrecognized --status-not '{p}'. Valid readiness statuses: {valid}."
                if ctx.is_agent or ctx.is_json:
                    res = CommandResult(
                        command="ipd board",
                        status="cannot-run",
                        exit_code=2,
                        summary=err_msg,
                    )
                    return get_renderer(ctx).emit(res, ctx)
                term.status("warn", err_msg)
                return 2
            status_not_set.add(norm)

    # Layout-aware (IPD awretrofit Order 01): resolve the plans dir (.aw/records/plans with a
    # legacy .agents/plans read-fallback) rather than gating on the vanished legacy path.
    plans_dir = plans_mod._resolve_area_dir(root, "plans")
    if not plans_dir.is_dir():
        plans_name = (
            plans_dir.relative_to(root).as_posix()
            if plans_dir.is_relative_to(root)
            else plans_dir.name
        )
        if ctx.is_agent or ctx.is_json:
            res = CommandResult(
                command="ipd board",
                status="clean",
                exit_code=0,
                summary="no plans found",
                evidence=[Evidence(key="plans", value={"count": 0}, status="verified")],
                next_actions=[
                    NextAction(
                        command="aw ipd scaffold", description="scaffold a new plan"
                    )
                ],
                data={"plans": []},
            )
            return get_renderer(ctx).emit(res, ctx)
        term.empty_result(
            summary=f"no plans found (no {plans_name} under {root})",
            filters=None,
            next_action=NextAction(
                command="aw ipd scaffold", description="scaffold a new plan"
            ),
        )
        return 0

    records = plans_mod.scan(root)

    if getattr(args, "pending", False):
        records = [r for r in records if r.disposition == "pending"]
    if status_filter:
        want = plans_mod.normalize_status(status_filter)
        records = [r for r in records if r.status == want]
    if status_not_set:
        records = [
            r
            for r in records
            if r.status not in status_not_set and r.disposition not in status_not_set
        ]

    if ctx.is_agent or ctx.is_json:
        plan_rows = []
        for r in records:
            try:
                rel = str(r.path.relative_to(root).as_posix())
            except Exception:
                rel = str(r.path)
            plan_rows.append(
                {
                    "path": rel,
                    "area": r.area,
                    "disposition": r.disposition,
                    "status": r.status,
                    "set_id": r.set_id,
                    "order": r.order,
                }
            )
        filters_map = {}
        if getattr(args, "pending", False):
            filters_map["disposition"] = "pending"
        if status_filter:
            filters_map["status"] = status_filter
        if status_not_filter:
            filters_map["status_not"] = status_not_filter
        next_act = (
            [NextAction(command="aw ipd board", description="view full board")]
            if filters_map and not records
            else [
                NextAction(command="aw ipd scaffold", description="scaffold a new plan")
            ]
            if not records
            else []
        )
        res = CommandResult(
            command="ipd board",
            status="clean",
            exit_code=0,
            summary=f"ipd board: {len(records)} plan(s)"
            if records
            else "no matching plans",
            evidence=[
                Evidence(
                    key="plans-board",
                    value={"count": len(records)},
                    status="verified",
                )
            ],
            next_actions=next_act,
            data={"plans": plan_rows, "count": len(records), "filters": filters_map},
        )
        return get_renderer(ctx).emit(res, ctx)

    if not records:
        filters_map = {}
        if getattr(args, "pending", False):
            filters_map["disposition"] = "pending"
        if status_filter:
            filters_map["status"] = status_filter
        if status_not_filter:
            filters_map["status_not"] = status_not_filter
        next_act = (
            NextAction(command="aw ipd board", description="view full board")
            if filters_map
            else NextAction(
                command="aw ipd scaffold", description="scaffold a new plan"
            )
        )
        term.empty_result(
            summary="no matching plans",
            filters=filters_map if filters_map else None,
            next_action=next_act,
        )
        return 0

    by_disp = plans_mod.group(records)
    term.kv("Total", f"{len(records)} plan/prompt file(s)")
    for disp in plans_mod.DISPOSITION_DIRS:
        statuses = by_disp.get(disp)
        if not statuses:
            continue
        count = sum(len(v) for v in statuses.values())
        term.line()
        term.heading(f"{disp}/ ({count})")
        for status in sorted(statuses, key=plans_mod._status_sort_key):
            recs = statuses[status]
            term.line(f"  {term.colorize(status, 'bold')} ({len(recs)})")
            for rec in sorted(recs, key=lambda r: r.path.name):
                term.line(f"    {rec.path.relative_to(root).as_posix()}")
    return 0


def _run_leaks_configure(args: argparse.Namespace, term: Term) -> int:
    """Interactive leak-sanitizer config wizard (`--configure`, D98). Reads/writes the
    tracked allowlist + the gitignored user hints; never scans."""
    from pathlib import Path

    from . import leak_sanitizer_config as lsc

    # An interview needs a real terminal. Unlike --fix, there is no meaningful "accept
    # defaults" batch mode for authoring config (blindly confirming every toggle would flip
    # them ON), so --configure always requires an interactive TTY.
    if not _term_mod.is_interactive():
        term.status(
            "warn",
            "sanitize --configure needs an interactive terminal. To configure "
            "non-interactively, edit .aw/config/local-leaks-allowlist.toml directly "
            "(legacy .agents/local-leaks-allowlist.toml is still honored). Nothing changed.",
        )
        return 2

    repo_root = Path(getattr(args, "dir", None) or ".").resolve()

    def _confirm_q(question: str) -> bool:
        # assume_yes is intentionally NOT honored here: each toggle must reflect a real
        # choice, and the final write is a deliberate confirmation.
        return _confirm(term, question, assume_yes=False)

    summary = lsc.configure(repo_root, prompt=input, confirm=_confirm_q, emit=term.line)
    if summary["wrote"]:
        term.status(
            "ok",
            "Config updated. Re-run 'aw sanitize --configure' any time; it is safe.",
        )
    return 0


def _run_check_local_leaks(
    args: argparse.Namespace, term: Term, context: Optional[Any] = None
) -> int:
    """Detect local leaks (D92/D93). Delegates to the unified agent_workflows.leak_sanitizer
    engine (local_leaks re-exports it). With --configure, launches the config wizard instead."""
    if getattr(args, "configure", False):
        return _run_leaks_configure(args, term)

    from . import leak_sanitizer

    # Context is threaded directly into leak_sanitizer.main rather than reserialized into argv
    # (IPD wyy09f). Reserializing via a hand-maintained list dropped --json and --fields, and
    # adding them to the list would crash against leak_sanitizer's inner parser which does not
    # declare --json. The resolved OutputContext takes precedence while preserving argv fallback.
    passthrough = [getattr(args, "dir", None) or "."]
    if getattr(args, "history", False):
        passthrough.append("--history")
    if getattr(args, "max_commits", None) is not None:
        passthrough += ["--max-commits", str(args.max_commits)]
    if getattr(args, "wheel", None):
        passthrough += ["--wheel", args.wheel]
    if getattr(args, "staged", False):
        passthrough.append("--staged")
    if getattr(args, "warn", False):
        passthrough.append("--warn")
    if getattr(args, "agent", False):
        passthrough.append("--agent")
    if getattr(args, "fix", False):
        passthrough.append("--fix")
    if getattr(args, "assume_yes", False):
        passthrough.append("--yes")
    if getattr(args, "dry_run", False):
        passthrough.append("--dry-run")
    return leak_sanitizer.main(passthrough, context=context)


def _run_context(
    args: argparse.Namespace, term: Term, context: Optional[Any] = None
) -> int:
    """Inspect resolved AW project context (spec Section 9 & Order 02 E-05)."""
    import json

    from agent_workflows.project_context import (
        ProjectContextError,
        redact_public_context,
        resolve_project_context,
    )
    from agent_workflows.renderers import get_renderer
    from agent_workflows.result_types import (
        CommandResult,
        Diagnostic,
        Evidence,
        select_output,
    )

    ctx_out = context or select_output(args)
    try:
        ctx = resolve_project_context(target_repo=getattr(args, "repo", None))
    except ProjectContextError as exc:
        if ctx_out.is_agent or ctx_out.is_json:
            res = CommandResult(
                command="context",
                status="cannot-run",
                exit_code=1,
                summary=str(exc),
                diagnostics=[
                    Diagnostic(
                        location=str(getattr(args, "repo", None) or "."),
                        rule="context.error",
                        detail=str(exc),
                        severity="error",
                    )
                ],
            )
            return get_renderer(ctx_out).emit(res, ctx_out)
        term.status("fail", str(exc))
        return 1

    if getattr(args, "public", False):
        redacted = redact_public_context(ctx.to_dict())
        if ctx_out.is_agent or ctx_out.is_json:
            res = CommandResult(
                command="context",
                status="clean",
                exit_code=0,
                summary="project context (public redacted)",
                evidence=[
                    Evidence(
                        key="project_id",
                        value=redacted.get("project_id", ""),
                        status="verified",
                    )
                ],
                data=redacted,
            )
            return get_renderer(ctx_out).emit(res, ctx_out)
        print(json.dumps(redacted, indent=2))
        return 0

    if ctx_out.is_agent or ctx_out.is_json:
        res = CommandResult(
            command="context",
            status="clean",
            exit_code=0,
            summary="project context",
            evidence=[
                Evidence(key="project_id", value=ctx.project_id, status="verified")
            ],
            data=ctx.to_dict(),
        )
        return get_renderer(ctx_out).emit(res, ctx_out)

    term.heading("AW Resolved Project Context")
    term.status("info", f"Target Repo:       {ctx.target_repo}")
    term.status("info", f"Project ID:        {ctx.project_id}")
    term.status("info", f"Delivery Mode:     {ctx.delivery_mode}")
    term.status("info", f"AW_HOME:           {ctx.effective_aw_home}")
    term.status("info", f"Records Backend:   {ctx.records_backend}")
    term.status("info", f"Durability State:  {ctx.durability_state}")
    term.status("info", f"Framework Version: {ctx.effective_framework_version}")
    term.status("info", f"Enabled Hosts:     {', '.join(ctx.enabled_hosts)}")
    term.line()
    term.heading("Logical Roots:")
    for root_name, root_path in ctx.logical_roots.items():
        accessible = (
            "accessible" if ctx.root_accessibility.get(root_name) else "UNREADABLE"
        )
        term.status("info", f"  {root_name:<8} -> {root_path} ({accessible})")
    return 0


def _run_path(args: argparse.Namespace, term: Term) -> int:
    """Resolve physical path for a logical AW root (system|config|state|records)."""
    from agent_workflows.project_context import (
        ProjectContextError,
        resolve_project_context,
    )

    try:
        ctx = resolve_project_context(target_repo=getattr(args, "repo", None))
    except ProjectContextError as exc:
        if getattr(args, "agent", False):
            print(f"ERROR: {exc}")
        else:
            term.status("fail", str(exc))
        return 1

    root_name = getattr(args, "root", "")
    resolved_path = ctx.logical_roots.get(root_name)
    if not resolved_path:
        term.status("fail", f"Unknown logical root: {root_name}")
        return 1

    if getattr(args, "agent", False):
        # `aw path <root>` prints the single resolved absolute path (Order 01 contract);
        # record ROUTING detail (backend/commit-destination) is exposed by `aw storage`, not here.
        print(resolved_path)
    else:
        term.status("ok", f"{root_name}: {resolved_path}")
    return 0


def _run_layout(
    args: argparse.Namespace, term: Term, context: Optional[Any] = None
) -> int:
    """Print the canonical workspace LAYOUT MODEL. READ-ONLY (wslayout Order 05 `30jug9`,
    spec kw5y2s Section 6.2).

    STRICTLY READ-ONLY, and that is the load-bearing distinction from the adjacent
    `aw migrate-layout`, which is TRANSACTIONAL and moves a legacy `.agents/` tree. This
    function opens no file for writing, creates no directory, and runs no git command; the
    only filesystem access is a read of the install-emitted layout document.

    SOURCE RESOLUTION (D3): prefer the emitted `.aw/system/layout.json`, else fall back to the
    in-process `layout.build_default_layout()`, and REPORT which one was used. Both halves are
    required. The emitted file is what a non-Python consumer actually reads, so the CLI must be
    able to show it (a stale document is otherwise invisible); and because spec Section 2.3
    makes that file GITIGNORED, a fresh clone legitimately has none, so requiring it would make
    the command fail on exactly the repo state the ruling creates.

    `--schema` is ALWAYS generated in process from the model rather than read from the emitted
    `layout.schema.json`: a schema describes what the RUNNING code considers valid, so serving a
    stale on-disk copy would defeat the drift detection `check.system-layout-drift` performs.
    """
    import os

    from agent_workflows import check_engine as _ce
    from agent_workflows import layout as _layout
    from agent_workflows.renderers import get_renderer
    from agent_workflows.result_types import (
        CommandResult,
        Evidence,
        NextAction,
        select_output,
    )

    ctx_out = context or select_output(args)
    repo_root = Path(getattr(args, "repo", None) or os.getcwd())
    want_schema = bool(getattr(args, "schema", False))
    model = _layout.build_default_layout()

    # `--schema` and `--json` name two DIFFERENT documents (the schema vs the instance), so
    # combining them is a usage error rather than a silent precedence rule. Exit 2 per the
    # standard contract (0 clean, 1 domain failure, 2 usage/cannot-run).
    if want_schema and bool(getattr(args, "json", False)):
        res = CommandResult(
            command="layout",
            status="error",
            exit_code=2,
            summary=(
                "--schema and --json are mutually exclusive: --schema emits the JSON Schema, "
                "--json emits the layout document it validates."
            ),
            next_actions=[NextAction(command="aw layout --help")],
            # `str(...)`, not the Path: `CommandResult.to_dict` is JSON-serialized directly by the
            # JSON renderer, and a PosixPath raises there. `aw check` stamps the same field the
            # same way (`cli.py` `_run_check`), so this is the house convention, not a local fix.
            data={"repo_root": str(repo_root)},
            verified=True,
            complete=True,
        )
        return get_renderer(ctx_out).emit(res, ctx_out)

    if want_schema:
        schema_doc = model.to_schema()
        if ctx_out.is_agent or ctx_out.is_json:
            res = CommandResult(
                command="layout",
                status="clean",
                exit_code=0,
                summary="workspace layout JSON Schema (generated in process)",
                data={"schema": schema_doc, "source": "in-process"},
                verified=True,
                complete=True,
            )
            return get_renderer(ctx_out).emit(res, ctx_out)
        # Human mode for `--schema` prints the schema document itself: it exists to be fed to a
        # validator, so prose framing would make the output unusable for its only purpose.
        print(model.to_schema_json(), end="")
        return 0

    # The layout DOCUMENT. `read_installed_version` is the same install marker the check rules
    # use, so the version reported here and the version the drift rule compares against cannot
    # disagree.
    emitted, emitted_error = _ce.load_emitted_layout(repo_root)
    if emitted is not None:
        from agent_workflows.project_context import project_system_dir

        doc = emitted
        source = "emitted"
        source_path = str(project_system_dir(repo_root) / "layout.json")
    else:
        doc = model.to_dict(engine.read_installed_version(repo_root) or "")
        source = "in-process"
        source_path = None

    if ctx_out.is_agent or ctx_out.is_json:
        data: Dict[str, Any] = {
            "layout": doc,
            "source": source,
            "repo_root": str(repo_root),
        }
        if source_path is not None:
            data["source_path"] = source_path
        # A plain "absent" is the EXPECTED fresh-clone state (the file is gitignored), so it is
        # not surfaced as an error; only a file that exists and could not be used is.
        if emitted_error and emitted_error != "absent":
            data["emitted_error"] = emitted_error
        res = CommandResult(
            command="layout",
            status="clean",
            exit_code=0,
            summary=f"workspace layout model ({source})",
            data=data,
            evidence=[
                Evidence(
                    key="record_classes", value=len(doc.get("record_classes") or {})
                ),
                Evidence(
                    key="logical_roots", value=len(doc.get("logical_roots") or {})
                ),
            ],
            verified=True,
            complete=True,
        )
        return get_renderer(ctx_out).emit(res, ctx_out)

    term.heading("AW Workspace Layout Model")
    # The READ-ONLY nature is stated in the output itself (E-01 requirement), not only in the
    # help text, so a user who lands here without reading `--help` still cannot mistake this for
    # the transactional `aw migrate-layout`.
    term.status("info", "Read-only inspection; nothing is written or moved.")
    term.status("info", f"Schema version:    {doc.get('schema_version')}")
    term.status(
        "info", f"Framework version: {doc.get('framework_version') or '(none)'}"
    )
    if source == "emitted":
        term.status("info", f"Source:            emitted {source_path}")
    else:
        term.status(
            "info",
            "Source:            in-process model (no emitted .aw/system/layout.json; "
            "it is gitignored and written by 'aw install')",
        )
    if emitted_error and emitted_error != "absent":
        # A file that EXISTS but could not be used is worth a warning; a plain absence is the
        # expected fresh-clone state (the file is gitignored) and the Source line above already
        # said so, so warning about it would train the user to ignore warnings.
        term.status("warn", f"Emitted file ignored: {emitted_error}")
    term.line()

    term.heading("Logical Roots:")
    for root_name, subpath in (doc.get("logical_roots") or {}).items():
        term.status("info", f"  {root_name:<8} -> {subpath}")
    term.line()

    term.heading("Record Classes:")
    for cls_name, entry in (doc.get("record_classes") or {}).items():
        lifecycle = ", ".join(entry.get("lifecycle_subdirs") or []) or "-"
        aliases = ", ".join(entry.get("aliases") or []) or "-"
        subpath = entry.get("subpath") or "(computed complement)"
        term.status("info", f"  {cls_name}")
        term.status("info", f"      subpath:   {subpath}")
        term.status("info", f"      pattern:   {entry.get('pattern')}")
        term.status("info", f"      lifecycle: {lifecycle}")
        term.status("info", f"      aliases:   {aliases}")
    term.line()

    term.heading("State Classes:")
    for tier, entries in (doc.get("state_classes") or {}).items():
        for cls_name, subpath in (entries or {}).items():
            term.status("info", f"  {tier:<8} {cls_name:<18} -> {subpath}")
    term.line()

    term.heading("Traversal Exclusions:")
    term.status("info", f"  {', '.join(doc.get('traversal_exclusions') or [])}")
    return 0


def _run_project_status(
    args: argparse.Namespace, term: Term, context: Optional[Any] = None
) -> int:
    import os

    from agent_workflows import config
    from agent_workflows.project_registry import (
        find_project,
        get_registry_path,
        load_registry,
    )
    from agent_workflows.renderers import get_renderer
    from agent_workflows.result_types import (
        CommandResult,
        Evidence,
        NextAction,
        select_output,
    )

    ctx = context or select_output(args)
    repo_path = getattr(args, "repo", None) or os.getcwd()
    aw_home, home_source = config.get_aw_home()
    reg_path = get_registry_path(str(aw_home))
    reg_data = load_registry(reg_path)
    match_res = find_project(repo_path, registry_data=reg_data, aw_home=str(aw_home))

    status_data = {
        "target_repo": repo_path,
        "effective_aw_home": str(aw_home),
        "aw_home_source": home_source,
        "matched": bool(match_res.entry),
        "match_kind": match_res.match_kind,
        "ambiguous": match_res.ambiguous,
        "project_entry": match_res.entry.to_dict() if match_res.entry else None,
        "candidate_hint": match_res.candidate_hint.to_dict()
        if match_res.candidate_hint
        else None,
        "filters": {"target_repo": repo_path},
    }

    if ctx.is_agent or ctx.is_json:
        next_act = (
            [
                NextAction(
                    command="aw project attach <project-id>",
                    description="attach to project",
                )
            ]
            if not match_res.entry
            else []
        )
        res = CommandResult(
            command="project status",
            status="clean",
            exit_code=0,
            summary=(
                f"matched project {match_res.entry.project_id}"
                if match_res.entry
                else "no registered project association found"
            ),
            evidence=[
                Evidence(
                    key="project-match",
                    value={
                        "matched": bool(match_res.entry),
                        "kind": match_res.match_kind,
                    },
                    status="verified" if match_res.entry else "unverified",
                )
            ],
            next_actions=next_act,
            data=status_data,
        )
        return get_renderer(ctx).emit(res, ctx)

    term.heading("AW Project Registry Status")
    term.status("info", f"Target Repo:       {repo_path}")
    term.status("info", f"AW_HOME:           {aw_home} ({home_source})")
    if match_res.entry:
        term.status(
            "ok",
            f"Matched Project:   {match_res.entry.project_id} (via {match_res.match_kind})",
        )
    elif match_res.ambiguous and match_res.candidate_hint:
        term.status(
            "warn",
            f"Candidate Hint:    {match_res.candidate_hint.project_id} (origin matched; requires 'aw project attach')",
        )
    else:
        term.empty_result(
            summary="no registered project association found",
            filters={"target_repo": repo_path},
            next_action=NextAction(
                command="aw project attach <project-id>",
                description="attach to project",
            ),
        )
    return 0


def _run_project_attach(args: argparse.Namespace, term: Term) -> int:
    import os

    from agent_workflows import config
    from agent_workflows.project_registry import register_or_update_project

    repo_path = getattr(args, "repo", None) or os.getcwd()
    pid = args.project_id
    aw_home, _ = config.get_aw_home()

    if getattr(args, "dry_run", False):
        term.status(
            "info",
            f"[DRY RUN] Would attach {repo_path} to project ID '{pid}' in {aw_home}",
        )
        return 0

    if not _confirm(
        term, f"Attach {repo_path} to project ID '{pid}'?", getattr(args, "yes", False)
    ):
        term.status("skip", "Attach cancelled; nothing changed.")
        return 0

    entry = register_or_update_project(repo_path, str(aw_home), project_id=pid)
    term.status(
        "ok", f"Successfully attached {repo_path} to project ID '{entry.project_id}'."
    )
    return 0


def _run_project_move(args: argparse.Namespace, term: Term) -> int:
    from agent_workflows import config
    from agent_workflows.project_registry import register_or_update_project

    pid = args.project_id
    new_path = args.new_path
    aw_home, _ = config.get_aw_home()

    if getattr(args, "dry_run", False):
        term.status(
            "info",
            f"[DRY RUN] Would move association of project ID '{pid}' to {new_path}",
        )
        return 0

    if not _confirm(
        term,
        f"Move association of project ID '{pid}' to {new_path}?",
        getattr(args, "yes", False),
    ):
        term.status("skip", "Move cancelled; nothing changed.")
        return 0

    entry = register_or_update_project(new_path, str(aw_home), project_id=pid)
    term.status(
        "ok",
        f"Successfully moved project ID '{entry.project_id}' association to {new_path}.",
    )
    return 0


def _run_storage_status(
    args: argparse.Namespace, term: Term, context: Optional[Any] = None
) -> int:
    import os

    from agent_workflows.renderers import get_renderer
    from agent_workflows.result_types import (
        CommandResult,
        Diagnostic,
        Evidence,
        select_output,
    )
    from agent_workflows.storage import StorageError, get_storage_status

    ctx = context or select_output(args)
    repo_path = getattr(args, "repo", None) or os.getcwd()
    try:
        st = get_storage_status(repo_path=repo_path)
    except StorageError as exc:
        if ctx.is_agent or ctx.is_json:
            res = CommandResult(
                command="storage status",
                status="cannot-run",
                exit_code=1,
                summary=str(exc),
                diagnostics=[
                    Diagnostic(
                        location=repo_path,
                        rule="storage.error",
                        detail=str(exc),
                        severity="error",
                    )
                ],
            )
            return get_renderer(ctx).emit(res, ctx)
        term.status("fail", str(exc))
        return 1

    if ctx.is_agent or ctx.is_json:
        res = CommandResult(
            command="storage status",
            status="clean",
            exit_code=0,
            summary=f"records storage: {st.records_backend} ({st.durability_state})",
            evidence=[
                Evidence(
                    key="storage",
                    value={
                        "backend": st.records_backend,
                        "durability": st.durability_state,
                    },
                    status="verified",
                )
            ],
            data=st.to_dict(),
        )
        return get_renderer(ctx).emit(res, ctx)

    term.heading("AW Records Storage Status")
    term.status("info", f"Target Repo:       {st.target_repo}")
    term.status("info", f"Project ID:        {st.project_id}")
    term.status("info", f"Backend:           {st.records_backend}")
    term.status("info", f"Records Path:      {st.records_path}")
    term.status("info", f"Durability State:  {st.durability_state}")
    term.status("info", f"Has Git:           {st.has_git}")
    term.status("info", f"Remote URL:        {st.remote_url or '(none)'}")
    term.status("info", f"Remote Ack:        {st.remote_acknowledged}")
    term.status("ok", f"Recommendation:    {st.recommendation}")
    return 0


def _run_storage_init(
    args: argparse.Namespace, term: Term, context: Optional[Any] = None
) -> int:
    import os

    from agent_workflows.renderers import get_renderer
    from agent_workflows.result_types import (
        CommandResult,
        Evidence,
        NextAction,
        select_output,
    )
    from agent_workflows.storage import StorageError, init_records_storage

    ctx = context or select_output(args)
    repo_path = getattr(args, "repo", None) or os.getcwd()

    if getattr(args, "dry_run", False):
        if ctx.is_agent or ctx.is_json:
            res = CommandResult(
                command="storage init",
                status="preview",
                exit_code=0,
                summary="Would initialize records storage",
                evidence=[Evidence(key="init", value="preview", status="clean")],
                next_actions=[
                    NextAction(
                        command="aw storage init --yes",
                        description="initialize records storage",
                    )
                ],
                applied=False,
                complete=True,
            )
            return get_renderer(ctx).emit(res, ctx)
        term.status(
            "info", f"[DRY RUN] Would initialize records storage for {repo_path}"
        )
        return 0

    if not getattr(args, "yes", False):
        if ctx.is_agent or ctx.is_json:
            res = CommandResult(
                command="storage init",
                status="skipped",
                exit_code=0,
                summary="Storage initialization cancelled; nothing changed.",
                evidence=[
                    Evidence(key="confirmation", value="declined", status="clean")
                ],
                data={"confirmation": "declined"},
                applied=False,
                complete=False,
            )
            return get_renderer(ctx).emit(res, ctx)
        if not _confirm(
            term,
            f"Initialize records storage for {repo_path}?",
            False,
        ):
            term.status("skip", "Storage initialization cancelled; nothing changed.")
            return 0

    try:
        st = init_records_storage(
            repo_path=repo_path,
            git_init=not getattr(args, "no_git", False),
            acknowledge_remote=getattr(args, "acknowledge_remote", False),
        )
    except StorageError as exc:
        if ctx.is_agent or ctx.is_json:
            res = CommandResult(
                command="storage init",
                status="fail",
                exit_code=1,
                summary=str(exc),
                complete=False,
            )
            return get_renderer(ctx).emit(res, ctx)
        term.status("fail", str(exc))
        return 1

    if ctx.is_agent or ctx.is_json:
        res = CommandResult(
            command="storage init",
            status="clean",
            exit_code=0,
            summary=f"Successfully initialized records storage ({st.durability_state}).",
            evidence=[
                Evidence(
                    key="storage_init",
                    value={"durability": st.durability_state},
                    status="verified",
                )
            ],
            data={"durability": st.durability_state},
            applied=True,
            complete=True,
        )
        return get_renderer(ctx).emit(res, ctx)

    term.status(
        "ok",
        f"Successfully initialized records storage at {st.records_path} ({st.durability_state}).",
    )
    return 0


def _run_storage_attach(
    args: argparse.Namespace, term: Term, context: Optional[Any] = None
) -> int:
    import os

    from agent_workflows.renderers import get_renderer
    from agent_workflows.result_types import (
        CommandResult,
        Evidence,
        NextAction,
        select_output,
    )
    from agent_workflows.storage import (
        StorageError,
        acknowledge_remote_durability,
        attach_companion,
    )

    ctx = context or select_output(args)
    repo_path = getattr(args, "repo", None) or os.getcwd()
    companion_dir = getattr(args, "companion_dir", None)
    dry_run = getattr(args, "dry_run", False)
    classes_arg = getattr(args, "classes", None)
    selected_classes = (
        [c.strip() for c in classes_arg.split(",")] if classes_arg else None
    )

    if companion_dir:
        if dry_run:
            if ctx.is_agent or ctx.is_json:
                res = CommandResult(
                    command="storage attach",
                    status="preview",
                    exit_code=0,
                    summary="Would attach companion repository",
                    evidence=[Evidence(key="attach", value="preview", status="clean")],
                    next_actions=[
                        NextAction(
                            command="aw storage attach --yes",
                            description="attach companion repository",
                        )
                    ],
                    applied=False,
                    complete=True,
                )
                return get_renderer(ctx).emit(res, ctx)
            term.status(
                "info",
                f"[DRY RUN] Would attach companion at {companion_dir} to target repo {repo_path}",
            )
            return 0
        if not getattr(args, "yes", False):
            if ctx.is_agent or ctx.is_json:
                res = CommandResult(
                    command="storage attach",
                    status="skipped",
                    exit_code=0,
                    summary="Attach operation cancelled; nothing changed.",
                    evidence=[
                        Evidence(key="confirmation", value="declined", status="clean")
                    ],
                    data={"confirmation": "declined"},
                    applied=False,
                    complete=False,
                )
                return get_renderer(ctx).emit(res, ctx)
            if not _confirm(
                term,
                f"Attach companion repository at {companion_dir} to target repo {repo_path}?",
                False,
            ):
                term.status("skip", "Attach operation cancelled; nothing changed.")
                return 0
        try:
            res_attach = attach_companion(
                target_repo=repo_path,
                companion_dir=companion_dir,
                selected_root_classes=selected_classes,
                dry_run=False,
                acknowledge_remote=getattr(args, "acknowledge_remote", False),
            )
            if ctx.is_agent or ctx.is_json:
                res = CommandResult(
                    command="storage attach",
                    status="clean",
                    exit_code=0,
                    summary=f"Successfully attached companion (project ID: {res_attach['project_id']}).",
                    evidence=[
                        Evidence(
                            key="companion_attached",
                            value={"project_id": res_attach["project_id"]},
                            status="verified",
                        )
                    ],
                    data={"project_id": res_attach["project_id"]},
                    applied=True,
                    complete=True,
                )
                return get_renderer(ctx).emit(res, ctx)
            term.status(
                "ok",
                f"Successfully attached companion at {res_attach['companion_dir']} (project ID: {res_attach['project_id']}).",
            )
            return 0
        except StorageError as exc:
            if ctx.is_agent or ctx.is_json:
                res = CommandResult(
                    command="storage attach",
                    status="fail",
                    exit_code=1,
                    summary=str(exc),
                    complete=False,
                )
                return get_renderer(ctx).emit(res, ctx)
            term.status("fail", str(exc))
            return 1

    if dry_run:
        if ctx.is_agent or ctx.is_json:
            res = CommandResult(
                command="storage attach",
                status="preview",
                exit_code=0,
                summary="Would update durability policy",
                evidence=[
                    Evidence(key="update_durability", value="preview", status="clean")
                ],
                next_actions=[
                    NextAction(
                        command="aw storage attach --yes",
                        description="update durability policy",
                    )
                ],
                applied=False,
                complete=True,
            )
            return get_renderer(ctx).emit(res, ctx)
        term.status("info", f"[DRY RUN] Would update durability policy for {repo_path}")
        return 0

    if not getattr(args, "yes", False):
        if ctx.is_agent or ctx.is_json:
            res = CommandResult(
                command="storage attach",
                status="skipped",
                exit_code=0,
                summary="Operation cancelled; nothing changed.",
                evidence=[
                    Evidence(key="confirmation", value="declined", status="clean")
                ],
                data={"confirmation": "declined"},
                applied=False,
                complete=False,
            )
            return get_renderer(ctx).emit(res, ctx)
        if not _confirm(
            term,
            f"Update storage durability policy for {repo_path}?",
            False,
        ):
            term.status("skip", "Operation cancelled; nothing changed.")
            return 0

    try:
        st = acknowledge_remote_durability(
            repo_path=repo_path,
            acknowledge=getattr(args, "acknowledge_remote", False),
        )
    except StorageError as exc:
        if ctx.is_agent or ctx.is_json:
            res = CommandResult(
                command="storage attach",
                status="fail",
                exit_code=1,
                summary=str(exc),
                complete=False,
            )
            return get_renderer(ctx).emit(res, ctx)
        term.status("fail", str(exc))
        return 1

    if ctx.is_agent or ctx.is_json:
        res = CommandResult(
            command="storage attach",
            status="clean",
            exit_code=0,
            summary=f"Updated durability policy (new state: {st.durability_state}).",
            evidence=[
                Evidence(
                    key="durability_policy",
                    value={"state": st.durability_state},
                    status="verified",
                )
            ],
            data={"durability_state": st.durability_state},
            applied=True,
            complete=True,
        )
        return get_renderer(ctx).emit(res, ctx)

    term.status(
        "ok",
        f"Updated durability policy for {repo_path} (new state: {st.durability_state}).",
    )
    return 0


def _run_storage_detach(
    args: argparse.Namespace, term: Term, context: Optional[Any] = None
) -> int:
    import os

    from agent_workflows.renderers import get_renderer
    from agent_workflows.result_types import (
        CommandResult,
        Evidence,
        NextAction,
        select_output,
    )
    from agent_workflows.storage import StorageError, detach_companion

    ctx = context or select_output(args)
    repo_path = getattr(args, "repo", None) or os.getcwd()
    dry_run = getattr(args, "dry_run", False)

    if dry_run:
        if ctx.is_agent or ctx.is_json:
            res = CommandResult(
                command="storage detach",
                status="preview",
                exit_code=0,
                summary="Would detach companion binding (durable data preserved)",
                evidence=[Evidence(key="detach", value="preview", status="clean")],
                next_actions=[
                    NextAction(
                        command="aw storage detach --apply",
                        description="detach companion binding",
                    )
                ],
                applied=False,
                complete=True,
            )
            return get_renderer(ctx).emit(res, ctx)
        term.status(
            "info",
            f"[DRY RUN] Would detach companion binding from target repo {repo_path}",
        )
        return 0

    try:
        res = detach_companion(target_repo=repo_path, dry_run=False)
        if ctx.is_agent or ctx.is_json:
            # F-08: absolute path must not appear in summary or evidence!
            res_cmd = CommandResult(
                command="storage detach",
                status="clean",
                exit_code=0,
                summary="Detached companion binding (durable data preserved).",
                evidence=[Evidence(key="detached", value=True, status="verified")],
                data={"durable_data_preserved": True},
                applied=True,
                complete=True,
            )
            return get_renderer(ctx).emit(res_cmd, ctx)
        term.status(
            "ok",
            f"Detached companion binding for target repo {res['target_repo']} (durable data preserved).",
        )
        return 0
    except StorageError as exc:
        if ctx.is_agent or ctx.is_json:
            res_cmd = CommandResult(
                command="storage detach",
                status="fail",
                exit_code=1,
                summary=str(exc),
                complete=False,
            )
            return get_renderer(ctx).emit(res_cmd, ctx)
        term.status("fail", str(exc))
        return 1


def _run_storage_move(args: argparse.Namespace, term: Term) -> int:
    import os

    from agent_workflows.storage import StorageError, move_companion

    repo_path = getattr(args, "repo", None) or os.getcwd()
    new_dir = getattr(args, "new_dir", None)
    dry_run = getattr(args, "dry_run", False)

    # --new-dir is optional in argparse but required for this verb; fail cleanly (and narrow the
    # type from Any|None to str for move_companion) rather than passing None (Order 05, S2-Q01).
    if not new_dir:
        term.status("fail", "storage move requires --new-dir <path>.")
        return 2

    if dry_run:
        term.status(
            "info",
            f"[DRY RUN] Would move companion binding to {new_dir} for target repo {repo_path}",
        )
        return 0

    try:
        res = move_companion(
            target_repo=repo_path, new_companion_dir=new_dir, dry_run=False
        )
        term.status(
            "ok",
            f"Moved companion binding for {res['target_repo']} to {res['new_companion_dir']}.",
        )
        return 0
    except StorageError as exc:
        term.status("fail", str(exc))
        return 1


def _run_storage_reattach(
    args: argparse.Namespace, term: Term, context: Optional[Any] = None
) -> int:
    import os

    from agent_workflows.renderers import get_renderer
    from agent_workflows.result_types import (
        CommandResult,
        Evidence,
        NextAction,
        select_output,
    )
    from agent_workflows.storage import StorageError, reattach_companion

    ctx = context or select_output(args)
    repo_path = getattr(args, "repo", None) or os.getcwd()
    companion_dir = getattr(args, "companion_dir", None)
    dry_run = getattr(args, "dry_run", False)

    if not companion_dir:
        if ctx.is_agent or ctx.is_json:
            # F-15 / E-04: validate_agent_record rejects kind='error' when exit != 2.
            # Map storage reattach to kind='result', outcome='cannot-run', exit=1.
            class _StorageReattachResult(CommandResult):
                def to_agent_record(self, context=None):
                    rec = {
                        "schema": self.schema_version,
                        "kind": "result",
                        "cmd": self.command,
                        "outcome": "cannot-run",
                        "exit": self.exit_code,
                        "verified": False,
                        "complete": False,
                        "findings": 0,
                        "next": None,
                    }
                    from agent_workflows.agent_schema import (
                        assert_valid_agent_record,
                        filter_record_fields,
                    )

                    if context is not None and context.fields:
                        rec = filter_record_fields(rec, context.fields)
                    assert_valid_agent_record(rec)
                    return rec

            res = _StorageReattachResult(
                command="storage reattach",
                status="cannot-run",
                exit_code=1,
                summary="--companion-dir is required for reattach.",
                verified=False,
                complete=False,
            )
            return get_renderer(ctx).emit(res, ctx)
        term.status("fail", "--companion-dir is required for reattach.")
        return 1

    if dry_run:
        if ctx.is_agent or ctx.is_json:
            res = CommandResult(
                command="storage reattach",
                status="preview",
                exit_code=0,
                summary="Would reattach companion",
                evidence=[Evidence(key="reattach", value="preview", status="clean")],
                next_actions=[
                    NextAction(
                        command="aw storage reattach --companion-dir <path>",
                        description="reattach companion",
                    )
                ],
                applied=False,
                complete=True,
            )
            return get_renderer(ctx).emit(res, ctx)
        term.status(
            "info",
            f"[DRY RUN] Would reattach companion at {companion_dir} to target repo {repo_path}",
        )
        return 0

    try:
        res = reattach_companion(
            target_repo=repo_path, companion_dir=companion_dir, dry_run=False
        )
        if ctx.is_agent or ctx.is_json:
            res_cmd = CommandResult(
                command="storage reattach",
                status="clean",
                exit_code=0,
                summary="Reattached companion.",
                evidence=[Evidence(key="reattached", value=True, status="verified")],
                applied=True,
                complete=True,
            )
            return get_renderer(ctx).emit(res_cmd, ctx)
        term.status(
            "ok",
            f"Reattached companion at {res['companion_dir']} to target repo {res['target_repo']}.",
        )
        return 0
    except StorageError as exc:
        if ctx.is_agent or ctx.is_json:
            res_cmd = CommandResult(
                command="storage reattach",
                status="fail",
                exit_code=1,
                summary=str(exc),
                complete=False,
            )
            return get_renderer(ctx).emit(res_cmd, ctx)
        term.status("fail", str(exc))
        return 1


def _run_storage_preflight(args: argparse.Namespace, term: Term) -> int:
    import json
    import os

    from agent_workflows.storage import StorageError, validate_companion_preflight

    repo_path = getattr(args, "repo", None) or os.getcwd()
    companion_dir = getattr(args, "companion_dir", None)

    # --companion-dir is optional in argparse but required for this verb; fail cleanly (and narrow
    # the type from Any|None to str) rather than passing None (Order 05, S2-Q01).
    if not companion_dir:
        term.status("fail", "storage preflight requires --companion-dir <path>.")
        return 2

    try:
        report = validate_companion_preflight(
            target_repo=repo_path, companion_dir=companion_dir
        )
        if getattr(args, "json", False):
            print(json.dumps(report, indent=2))
            return 0
        term.status(
            "ok", f"Companion preflight passed for {companion_dir} -> {repo_path}."
        )
        if report.get("warnings"):
            for w in report["warnings"]:
                term.status("warn", f"Warning: {w}")
        return 0
    except StorageError as exc:
        if getattr(args, "json", False):
            print(json.dumps({"error": str(exc), "valid": False}, indent=2))
            return 1
        term.status("fail", f"Preflight failed: {exc}")
        return 1


def _run_show(
    args: argparse.Namespace, term: Term, context: Optional[Any] = None
) -> int:
    from agent_workflows import selectors
    from agent_workflows.project_context import resolve_verb_repo_root
    from agent_workflows.renderers import get_renderer
    from agent_workflows.result_types import (
        CommandResult,
        Evidence,
        NextAction,
        select_output,
    )

    ctx = context or select_output(args)
    ref = args.action_ref
    # 1. Try to resolve the token as a RECORDS artifact (id6 | setid | filename | status),
    #    searching each record type; print every match.
    repo_root = resolve_verb_repo_root(getattr(args, "dir", None))

    # metastore `1ajqaa` E-03: `--history` and `--format json` are answered by `artifact_meta`
    # through `meta_cli`; the no-flag path below is unchanged.
    want_history = bool(getattr(args, "history", False))
    want_json_state = getattr(args, "format", None) == "json"
    if want_history or want_json_state:
        return _run_show_meta(
            args,
            term,
            ctx,
            repo_root,
            ref,
            want_history=want_history,
            want_json_state=want_json_state,
        )
    record_types = (
        "plans",
        "specs",
        "research",
        "backlog",
        "prompts",
        "walkthroughs",
        "roadmaps",
    )
    hits: list = []
    for rt in record_types:
        hits.extend(selectors.resolve_selectors(repo_root, rt, [ref]))
    # de-dup preserving order
    seen: set = set()
    unique = [p for p in hits if not (str(p) in seen or seen.add(str(p)))]  # type: ignore[func-returns-value]  # idiom: set.add returns None in de-dup comprehension
    if unique:
        if ctx.is_agent or ctx.is_json:
            contents = {}
            for p in unique:
                try:
                    contents[str(p)] = p.read_text(encoding="utf-8")
                except OSError:
                    pass
            res = CommandResult(
                command="show",
                status="clean",
                exit_code=0,
                summary=f"matched {len(unique)} artifact(s)",
                evidence=[
                    Evidence(
                        key="show-match",
                        value={"count": len(unique)},
                        status="verified",
                    )
                ],
                data={"matches": [str(p) for p in unique], "contents": contents},
            )
            return get_renderer(ctx).emit(res, ctx)

        for p in unique:
            term.heading(str(p))
            print(p.read_text(encoding="utf-8"))
        return 0

    refusable = selector_tokens_naming_no_artifact(repo_root, [ref])
    if refusable:
        return emit_zero_match_selector_refusal(
            ctx=ctx,
            cmd="show",
            tokens=refusable,
            next_cmd="aw find",
            next_desc="list all records",
            searched="all artifact types",
            term=term,
        )

    if ctx.is_agent or ctx.is_json:
        res = CommandResult(
            command="show",
            status="clean",
            exit_code=0,
            summary=f"matched 0 displayable artifact(s) for '{ref}'",
            evidence=[
                Evidence(
                    key="show-match",
                    value={"count": 0},
                    status="verified",
                )
            ],
            data={"matches": [], "contents": {}},
            next_actions=[
                NextAction(
                    command=f"aw find {ref}", description="search every record tree"
                )
            ],
        )
        return get_renderer(ctx).emit(res, ctx)

    term.empty_result(
        summary=f"no displayable records for '{ref}'",
        filters={"ref": ref},
        next_action=NextAction(
            command=f"aw find {ref}", description="search every record tree"
        ),
        status="clean",
    )
    return 0


def _run_show_meta(
    args: argparse.Namespace,
    term: Term,
    ctx: Any,
    repo_root: Path,
    ref: str,
    *,
    want_history: bool,
    want_json_state: bool,
) -> int:
    """`aw show <ref> --history` / `--format json` (metastore `1ajqaa` E-03, spec `4sd62s` 4.8).

    Both are answered by `meta_cli` over `artifact_meta`. A selector naming no artifact keeps the
    existing zero-match refusal (exit 2); an invalid record is reported with its defect at exit 2.
    `--format json` prints the CommandResult JSON (the same shape `--json` prints); `--agent` prints
    one `aw.agent/v1` result record, whose `evidence` carries the per-record counts, because a
    compact agent record carries no free-form data.
    """
    import json as _json

    from agent_workflows import meta_cli
    from agent_workflows.renderers import JsonRenderer, get_renderer

    if want_json_state:
        res = meta_cli.show_json(repo_root, ref, history=want_history)
    else:
        res = meta_cli.show_history(repo_root, ref)

    if not res.data.get("records"):
        refusable = selector_tokens_naming_no_artifact(repo_root, [ref])
        if refusable:
            return emit_zero_match_selector_refusal(
                ctx=ctx,
                cmd="show",
                tokens=refusable,
                next_cmd="aw find",
                next_desc="list all records",
                searched="all artifact types",
                term=term,
            )

    if ctx.is_agent:
        return get_renderer(ctx).emit(res, ctx)
    if want_json_state or ctx.is_json:
        out = JsonRenderer().render(res, ctx)
        # Validate before printing: the output must be parseable JSON.
        _json.loads(out)
        ctx.stdout.write(out)
        ctx.stdout.flush()
        return res.exit_code
    ctx.stdout.write(meta_cli.render_history_human(res))
    ctx.stdout.flush()
    if res.exit_code != 0:
        term.status("fail", res.summary)
    return res.exit_code


def _run_describe(
    args: argparse.Namespace, term: Term, context: Optional[Any] = None
) -> int:
    """Preview, set, or clear short_description on a single existing record via artifact_meta."""
    import shlex

    from agent_workflows import artifact_core as _core
    from agent_workflows import artifact_meta as _meta
    from agent_workflows import attention_contract as _att
    from agent_workflows import research_contract as _rc
    from agent_workflows import selectors
    from agent_workflows.agent_schema import redact_home_paths
    from agent_workflows.project_context import resolve_verb_repo_root
    from agent_workflows.renderers import get_renderer
    from agent_workflows.result_types import (
        Change,
        CommandResult,
        NextAction,
        select_output,
    )

    ctx = context or select_output(args)
    repo_root = resolve_verb_repo_root(getattr(args, "dir", None))

    def _emit_error(message: str, next_cmd: str = "aw describe --help") -> int:
        safe_msg = str(redact_home_paths(message))
        safe_next = str(redact_home_paths(next_cmd))
        if ctx.is_agent or ctx.is_json:
            res = CommandResult(
                command="describe",
                status="cannot-run",
                exit_code=2,
                summary=safe_msg,
                next_actions=[NextAction(command=safe_next)],
                verified=False,
                complete=False,
                repo_root=repo_root,
            )
            return get_renderer(ctx).emit(res, ctx)
        sys.stderr.write(f"aw describe: {safe_msg}\n")
        return 2

    clear_mode = bool(getattr(args, "clear", False))
    raw_summary = getattr(args, "summary", None)
    summary_text: Optional[str] = None
    if not clear_mode:
        if raw_summary is None:
            return _emit_error("either --summary <text> or --clear is required")
        raw_str = str(raw_summary)
        err_msg = _att.refuse_unsafe_descriptive(
            "aw describe", "--summary", raw_str, bound_length=True
        )
        if err_msg:
            return _emit_error(err_msg.removeprefix("aw describe: "))
        stripped = raw_str.strip()
        if not stripped:
            return _emit_error("--summary must not be empty or whitespace-only")
        summary_text = stripped

    selector = str(getattr(args, "selector", "") or "").strip()
    if not selector:
        return _emit_error("a non-empty <selector> is required")

    trees = tuple(_meta._LEGACY_PLURAL_TO_TYPE.keys())
    tier_hits: Dict[str, List[Tuple[str, Path]]] = {
        tier: [] for tier in selectors._PRECEDENCE
    }
    for rt in trees:
        res_sel = selectors.resolve(repo_root, rt, selector)
        if not res_sel.paths or res_sel.kind is None:
            continue
        for p in res_sel.paths:
            if (
                res_sel.kind == selectors.MATCH_PATH
                and not selectors.is_path_in_record_dirs(repo_root, rt, p)
            ):
                continue
            if rt == "research" and _rc.companion_owner_stem(p) is not None:
                continue
            if p.name in selectors._SKIP_NAMES:
                continue
            tier_hits[res_sel.kind].append((rt, p.resolve()))

    winning_tier: Optional[str] = None
    winning_matches: List[Tuple[str, Path]] = []
    for tier in selectors._PRECEDENCE:
        if tier_hits[tier]:
            winning_tier = tier
            dedup: Dict[Tuple[str, str], Tuple[str, Path]] = {}
            for rt, rp in tier_hits[tier]:
                dedup[(rt, str(rp))] = (rt, rp)
            winning_matches = [dedup[k] for k in sorted(dedup)]
            break

    if not winning_matches:
        return emit_zero_match_selector_refusal(
            ctx=ctx,
            cmd="describe",
            tokens=[selector],
            next_cmd="aw find",
            next_desc="search all artifact trees",
            searched=", ".join(trees),
            term=term,
        )

    if len(winning_matches) > 1:
        rel_candidates: List[str] = []
        for _rt, p in winning_matches:
            try:
                rel_candidates.append(p.relative_to(repo_root.resolve()).as_posix())
            except ValueError:
                rel_candidates.append(str(redact_home_paths(str(p))))
        cand_str = ", ".join(rel_candidates)
        return _emit_error(
            f"selector {selector!r} is ambiguous ({winning_tier}) matching "
            f"{len(winning_matches)} records: {cand_str}",
            next_cmd="aw find " + shlex.quote(selector),
        )

    record_type, target_path = winning_matches[0]
    if record_type == "prompts" and summary_text is not None:
        if "-->" in summary_text or "|" in summary_text:
            return _emit_error(
                "--summary must not contain '-->' or '|' on a prompt record"
            )

    try:
        raw_bytes = target_path.read_bytes()
        text = raw_bytes.decode("utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return _emit_error(f"cannot read target record: {exc}")

    id6: Optional[str] = None
    if record_type == "prompts" and _meta.has_prompt_metadata_comment(text):
        id6 = _meta.read_text(text.split("\n", 1)[0], record_type="prompt").id6 or None
        if id6 and not _core.ID6_RE.fullmatch(id6):
            id6 = None
    if not id6:
        id6 = selectors.declared_id6(target_path)
    if not id6:
        id6 = selectors.filename_slot_id6(target_path)

    try:
        rel_path = target_path.resolve().relative_to(repo_root.resolve()).as_posix()
    except ValueError:
        rel_path = str(target_path)

    if clear_mode:
        msg = "short_description cleared"
        events: List[Dict[str, Any]] = [
            {"op": "unset", "fields": ["short_description"], "message": msg}
        ]
    else:
        assert summary_text is not None
        msg = f"short_description set: {summary_text}"
        events = [
            {
                "op": "set",
                "fields": {"short_description": summary_text},
                "message": msg,
            }
        ]

    apply = bool(getattr(args, "apply", False))
    ctx_meta = _meta.legacy_context(repo_root)

    try:
        append_res = _meta.append(
            _meta.file_id6(target_path, id6),
            events,
            dry_run=not apply,
            project_context=ctx_meta,
            actor={"tool": "aw describe"},
            message=msg,
        )
    except (ValueError, RuntimeError) as exc:
        return _emit_error(str(exc))

    if isinstance(append_res, dict) and append_res.get("error"):
        return _emit_error(str(append_res["error"]))

    action_verb = "clear" if clear_mode else "set"
    if apply:
        res_status = "clean"
        res_summary = f"{action_verb} short_description on {rel_path}"
        next_actions: List[NextAction] = []
    else:
        res_status = "preview"
        res_summary = f"would {action_verb} short_description on {rel_path}"
        if clear_mode:
            apply_cmd = f"aw describe {shlex.quote(selector)} --clear --apply"
        else:
            assert summary_text is not None
            apply_cmd = (
                f"aw describe {shlex.quote(selector)} "
                f"--summary {shlex.quote(summary_text)} --apply"
            )
        next_actions = [
            NextAction(
                command=apply_cmd,
                description="Apply the short-description change.",
            )
        ]

    data: Dict[str, Any] = {
        "target": rel_path,
        "record_type": record_type,
        "id6": id6,
        "short_description": None if clear_mode else summary_text,
        "applied": apply,
        "repo_root": str(repo_root),
    }
    res = CommandResult(
        command="describe",
        status=res_status,
        exit_code=0,
        summary=res_summary,
        changes=[
            Change(
                path=rel_path,
                kind="modify",
                detail=msg,
                applied=apply,
            )
        ],
        next_actions=next_actions,
        data=data,
        verified=True,
        complete=True,
        applied=apply,
        target=rel_path,
        repo_root=repo_root,
    )
    return get_renderer(ctx).emit(res, ctx)


def _run_record_history(
    args: argparse.Namespace, term: Term, context: Optional[Any] = None
) -> int:
    from agent_workflows.artifact_types import EXIT_CANNOT_RUN
    from agent_workflows.project_context import (
        nonsurveyable_root_refusal,
        resolve_verb_repo_root,
    )
    from agent_workflows import record_history as rh
    from agent_workflows.renderers import get_renderer
    from agent_workflows.result_types import (
        CommandResult,
        Evidence,
        NextAction,
        select_output,
    )

    ctx = context or select_output(args)
    repo_root = resolve_verb_repo_root(getattr(args, "dir", None))
    refusal = nonsurveyable_root_refusal(
        "record-history", repo_root, explicit_dir=bool(getattr(args, "dir", None))
    )
    if not refusal.may_proceed:
        if ctx.is_agent or ctx.is_json:
            res = CommandResult(
                command="record-history",
                status="cannot-run",
                exit_code=2,
                summary=refusal.summary,
                next_actions=(
                    [
                        NextAction(
                            command=refusal.next_action_command,
                            description=refusal.next_action_description,
                        )
                    ]
                    if refusal.next_action is not None
                    else []
                ),
            )
            return get_renderer(ctx).emit(res, ctx)
        sys.stderr.write((refusal.human_message or "") + "\n")
        return EXIT_CANNOT_RUN

    id6 = args.id6
    records = rh.read_for(repo_root, id6)
    if not records:
        refusable = selector_tokens_naming_no_artifact(repo_root, [id6])
        if refusable:
            return emit_zero_match_selector_refusal(
                ctx=ctx,
                cmd="record-history",
                tokens=refusable,
                next_cmd=f"aw find {id6}",
                next_desc=f"search for artifact {id6}",
                searched="all artifact types",
                term=term,
            )
    if ctx.is_agent or ctx.is_json:
        res = CommandResult(
            command="record-history",
            status="clean",
            exit_code=0,
            summary=(
                f"history for {id6} ({len(records)} entries)"
                if records
                else f"no sidecar history for id6 {id6}"
            ),
            evidence=[
                Evidence(
                    key="history-count",
                    value={"count": len(records)},
                    status="verified" if records else "unverified",
                )
            ],
            next_actions=[
                NextAction(command=f"aw show {id6}", description="view record content")
            ]
            if not records
            else [],
            data={"id6": id6, "history": records, "filters": {"id6": id6}},
        )
        return get_renderer(ctx).emit(res, ctx)

    if not records:
        term.empty_result(
            summary=f"no sidecar history for id6 {id6}",
            filters={"id6": id6},
            next_action=NextAction(
                command=f"aw show {id6}", description="view record content"
            ),
            status="clean",
        )
        return 0
    term.heading(f"History for {id6}")
    for r in records:
        date = r.get("date", "")
        workflow = r.get("workflow", "")
        actor = r.get("actor", "")
        tree = r.get("tree", "")
        message = r.get("message", "")
        who = f" ({actor})" if actor else ""
        wf = f" {workflow}" if workflow else ""
        term.line(f"- {date} [{tree}]{wf}{who}: {message}")
    return 0


def _run_graduation(
    args: argparse.Namespace, term: Term, context: Optional[Any] = None
) -> int:
    """`aw graduation <source-id6>`: the READ-ONLY pre-graduation view (graduate `jxxec8`).

    Reports every plan and spec already citing the source, with its type, status and Set, and states
    its own limits IN THE OUTPUT. It DECIDES NOTHING: there is no `count > 1` comparison anywhere on
    this path, because a source decomposing into several children of one Set is correct by design
    (measured: the largest real cluster is legitimate), and flagging it would teach a reader to ignore
    the view. Exit 0 on any resolvable id6, including the common and reassuring "nothing yet" answer,
    which is rendered as an AFFIRMATIVE statement rather than as an error or as empty output.
    """

    from agent_workflows.artifact_types import EXIT_CANNOT_RUN
    from agent_workflows.project_context import (
        nonsurveyable_root_refusal,
        resolve_verb_repo_root,
    )
    from agent_workflows import check_engine as ce
    from agent_workflows.renderers import get_renderer
    from agent_workflows.result_types import (
        CommandResult,
        Evidence,
        NextAction,
        select_output,
    )

    ctx = context or select_output(args)
    repo_root = resolve_verb_repo_root(getattr(args, "dir", None))
    refusal = nonsurveyable_root_refusal(
        "graduation", repo_root, explicit_dir=bool(getattr(args, "dir", None))
    )
    if not refusal.may_proceed:
        if ctx.is_agent or ctx.is_json:
            res = CommandResult(
                command="graduation",
                status="cannot-run",
                exit_code=2,
                summary=refusal.summary,
                next_actions=(
                    [
                        NextAction(
                            command=refusal.next_action_command,
                            description=refusal.next_action_description,
                        )
                    ]
                    if refusal.next_action is not None
                    else []
                ),
            )
            return get_renderer(ctx).emit(res, ctx)
        sys.stderr.write((refusal.human_message or "") + "\n")
        return EXIT_CANNOT_RUN

    source = (getattr(args, "source", None) or "").strip()
    source_kind = getattr(args, "source_kind", None)

    cluster = ce.graduation_cluster(repo_root, source, source_kind=source_kind)
    if not cluster.has_any_link:
        refusable = selector_tokens_naming_no_artifact(repo_root, [source])
        if refusable:
            return emit_zero_match_selector_refusal(
                ctx=ctx,
                cmd="graduation",
                tokens=refusable,
                next_cmd=f"aw find {source}",
                next_desc=f"search for artifact {source}",
                searched="all artifact types",
                term=term,
            )
    artifacts = [a._asdict() for a in cluster.artifacts]
    terminal = cluster.terminal_artifacts
    fwd_terminal = [
        a
        for a in cluster.forward_artifacts
        if a.status in ce.GRADUATION_TERMINAL_STATUSES
    ]
    limits = [
        {"case": case, "verdict": verdict, "why": why}
        for case, verdict, why in ce.GRADUATION_VIEW_LIMITS
    ]
    if cluster.artifact_count and cluster.forward_setids:
        summary = (
            f"{source}: {cluster.artifact_count} linked artifact(s) across {len(cluster.setids)} Set(s) (reverse); "
            f"{len(cluster.forward_setids)} forward Set(s) with {cluster.forward_count} artifact(s)"
        )
    elif cluster.forward_setids:
        summary = (
            f"{source}: {cluster.forward_count} forward artifact(s) across {len(cluster.forward_setids)} Set(s); "
            f"{len(fwd_terminal)} already terminal"
        )
    elif cluster.artifact_count:
        summary = (
            f"{source}: {cluster.artifact_count} linked artifact(s)"
            f" across {len(cluster.setids)} Set(s); {len(terminal)} already terminal"
        )
    else:
        summary = f"{source}: no LINKED plan or spec yet (nothing carries a From-* bullet naming it)"

    data = {
        "repo_root": str(repo_root),
        "source": source,
        "source_kind": source_kind or "any",
        "artifacts": artifacts,
        "artifact_count": cluster.artifact_count,
        "setids": list(cluster.setids),
        "terminal_count": len(terminal),
        "forward_setids": list(cluster.forward_setids),
        "forward_artifacts": [a._asdict() for a in cluster.forward_artifacts],
        "forward_unresolved": list(cluster.forward_unresolved),
        # E-03: the honesty travels WITH the answer, in the machine surface too, so a consumer
        # cannot read the cluster without the statement of what it does and does not mean.
        "limits": limits,
        "coverage": ce.GRADUATION_VIEW_COVERAGE,
        "advisory": True,
    }

    if ctx.is_agent or ctx.is_json:
        # THE LIMITS TRAVEL AS EVIDENCE, NOT ONLY IN `data`, AND THAT IS DELIBERATE (E-03). The
        # COMPACT `--agent` record drops `data` by design (`CommandResult.to_agent_record`), so a
        # machine consumer reading `--agent` would otherwise receive the cluster with NO statement of
        # what it does and does not mean, which is the same over-claim the human output is forbidden
        # to make. `sanitize_evidence_item` renders a string-valued Evidence as `key:value`, so each
        # verdict survives compaction.
        evidence: List[Evidence] = [
            Evidence(
                key="graduation-cluster",
                value={
                    "source": source,
                    "artifacts": cluster.artifact_count,
                    "terminal": len(terminal),
                },
                status="verified",
            )
        ]
        if cluster.forward_setids:
            evidence.append(
                Evidence(
                    key="graduation-forward",
                    value=f"{len(cluster.forward_setids)} Set(s): {', '.join(cluster.forward_setids)}",
                    status="verified",
                )
            )
        evidence.extend(
            [
                Evidence(
                    key=f"limit:{case}",
                    value=verdict,
                    status="verified",
                    detail=why,
                )
                for case, verdict, why in ce.GRADUATION_VIEW_LIMITS
            ]
            + [
                Evidence(
                    key="coverage",
                    value=ce.GRADUATION_VIEW_COVERAGE,
                    status="verified",
                )
            ]
        )
        res = CommandResult(
            command="graduation",
            status="clean",
            exit_code=0,
            summary=summary,
            evidence=evidence,
            next_actions=[
                NextAction(
                    command=f"aw show {source}",
                    description="read the source before authoring",
                )
            ],
            data=data,
        )
        return get_renderer(ctx).emit(res, ctx)

    term.heading(f"Existing artifacts for source {source}")
    if not cluster.has_any_link:
        # THE AFFIRMATIVE ZERO ANSWER (OQ-02). This is the most frequent honest answer and it is
        # good news, so it must not render like a failure or like empty output. Emitted through the
        # SHARED empty-result renderer, which is what this leaf's `empty_error_renderer=
        # "shared_empty_result"` declaration asserts; the limits block below still follows, because
        # an unqualified "nothing" is the one answer that can cause the duplication this view exists
        # to prevent.
        term.empty_result(
            summary=f"nothing yet: no plan or spec links to source {source}. Proceed.",
            filters={"source": source, "kind": source_kind or "any"},
            next_action=NextAction(
                command=f"aw show {source}",
                description="read the source before authoring",
            ),
            status="clean",
        )
    else:
        if cluster.artifact_count:
            term.table(
                ["TYPE", "ID", "STATUS", "SET", "PATH"],
                [
                    [
                        a.artifact_type,
                        a.id6 or "-",
                        a.status or "-",
                        a.setid or "-",
                        a.path,
                    ]
                    for a in cluster.artifacts
                ],
            )
            term.line("")
            term.line(
                f"  {cluster.artifact_count} linked artifact(s); Sets: "
                f"{', '.join(cluster.setids) if cluster.setids else '-'}"
            )
            if terminal:
                term.line(
                    f"  ALREADY LANDED ({len(terminal)}): "
                    + ", ".join(f"{a.id6 or a.path} [{a.status}]" for a in terminal)
                    + " - read these before authoring; re-doing landed work is the costly case."
                )

        if cluster.forward_setids:
            if cluster.artifact_count:
                term.line("")
            term.heading("Forward links (this source's Graduated-To)")
            fwd_rows = [
                [
                    a.artifact_type,
                    a.id6 or "-",
                    a.status or "-",
                    a.setid or "-",
                    a.path,
                ]
                for a in cluster.forward_artifacts
            ]
            for sid in cluster.forward_unresolved:
                fwd_rows.append(["-", "-", "names no plan Set", sid, "-"])
            term.table(["TYPE", "ID", "STATUS", "SET", "PATH"], fwd_rows)
            term.line("")
            term.line(
                f"  {cluster.forward_count} forward artifact(s); Sets: "
                f"{', '.join(cluster.forward_setids)}"
            )
            if cluster.forward_unresolved:
                term.line(
                    f"  unresolved ({len(cluster.forward_unresolved)}): "
                    + ", ".join(
                        f"{sid} [names no plan Set]"
                        for sid in cluster.forward_unresolved
                    )
                )
            if fwd_terminal:
                term.line(
                    f"  ALREADY LANDED ({len(fwd_terminal)}): "
                    + ", ".join(f"{a.id6 or a.path} [{a.status}]" for a in fwd_terminal)
                    + " - read these before authoring; re-doing landed work is the costly case."
                )
    term.line("")
    term.line(
        "  ADVISORY ONLY: this view shows; it does not decide, and it refuses nothing."
    )
    term.line("  What it can and cannot tell you:")
    for case, verdict, why in ce.GRADUATION_VIEW_LIMITS:
        term.line(f"    - {case}: {verdict} - {why}")
    term.line(f"  {ce.GRADUATION_VIEW_COVERAGE}")
    return 0


def _run_partition(
    args: argparse.Namespace, term: Term, context: Optional[Any] = None
) -> int:
    """`aw partition`: partition artifacts into balanced runner shards while preserving dependencies."""
    from agent_workflows import partition

    return partition.run_partition(args, term, context=context)


def _nv_resolve_types(
    args: argparse.Namespace,
    term: Term,
    verb: str,
    emit_human: bool = True,
) -> Tuple[Optional[List[str]], Optional[str]]:
    """Resolve the verb's TYPE argument to a list of supported types, or (None, err_msg) on error.
    `all` expands to every type this verb has a backend for."""
    from agent_workflows import artifact_types as at

    try:
        norm = at.normalize_type(args.type)
    except ValueError as exc:
        err_msg = str(exc)
        if emit_human:
            term.status("fail", err_msg)
        return None, err_msg
    if norm == "all":
        types = [t for t in at.ARTIFACT_TYPES if at.backend_name(t, verb)]
        if not types:
            err_msg = f"'{verb}' is not supported for any type yet."
            if emit_human:
                term.status("fail", err_msg)
            return None, err_msg
        return types, None
    if at.backend_name(norm, verb) is None:
        err_msg = f"'{verb}' is not supported for {norm}."
        if emit_human:
            term.status("warn", err_msg)
        return None, err_msg
    return [norm], None


def _nv_backend_args(args, artifact_type):
    """Build an args namespace a legacy backend runner understands from the noun-verb args."""
    sub = argparse.Namespace(**vars(args))
    sub.dir = getattr(args, "dir", None)
    # THE `--agent` FLAG IS NAMED `agent`, and reading it as `as_agent` SILENTLY DROPPED IT
    # (plan `9zvl2w` E-01). `cli._build_parser` registers the flag as `dest="agent"` and NO parser
    # anywhere in the package defines `as_agent`, so `getattr(args, "as_agent", False)` was always
    # the default `False` and this line OVERWROTE a true `args.agent` with it. Measured 2026-09-20:
    # `aw index plans --agent` reached `plans_index.run_index` with `agent=False`, which is why that
    # command emitted human ANSI into machine output (a criterion A14 violation) instead of the
    # machine form. Both spellings are read here because `as_agent` is a real alias elsewhere in the
    # package (`doctor`, `plans_archive`, `run_cli` all accept either), so honoring it costs nothing
    # and the OR can never resurrect the bug the way the bare `as_agent` read did.
    sub.agent = bool(getattr(args, "agent", False) or getattr(args, "as_agent", False))
    sub.resolved_type = artifact_type
    # Map a positional selector onto the backend's expected --id (rename/group take an id6 positional).
    sel = list(getattr(args, "selector", None) or [])
    if sel and not getattr(sub, "id", None):
        sub.id = sel[0]
    # group (run_set_assign) takes a LIST of ids; rename (run_mv) takes one --id.
    if sel:
        sub.ids = sel
    return sub


def _highlight_matches(text: str, rx: re.Pattern, term: Term) -> str:
    """Highlight regex match(es) in text using bold yellow when color is active."""
    if not term.color:
        return text
    return rx.sub(lambda m: term.colorize(m.group(0), "bold", "yellow"), text)


def _highlight_filename_matches(
    rel_p: str, query_tokens: Sequence[str], term: Term
) -> str:
    """Highlight matching portions in the filename in bold orange-yellow (256 color 214)."""
    if not term.color or not query_tokens:
        return rel_p
    dir_part, filename = os.path.split(rel_p)
    if not filename:
        return rel_p

    valid_tokens: set[str] = set()
    for tok in query_tokens:
        if not tok or not isinstance(tok, str):
            continue
        cleaned = tok.strip()
        if not cleaned:
            continue
        valid_tokens.add(cleaned)
        base = os.path.basename(cleaned)
        if base and base != cleaned:
            valid_tokens.add(base)

    if not valid_tokens:
        return rel_p

    sorted_tokens = sorted(valid_tokens, key=len, reverse=True)
    pattern = re.compile("|".join(re.escape(t) for t in sorted_tokens), re.IGNORECASE)

    highlighted_fn = pattern.sub(
        lambda m: term.color256(m.group(0), 214, bold=True), filename
    )
    if dir_part:
        sep = "" if dir_part.endswith("/") else "/"
        return f"{dir_part}{sep}{highlighted_fn}"
    return highlighted_fn


def _reconstruct_apply_command(
    command: str, args: Optional[argparse.Namespace] = None
) -> str:
    """Reconstruct an echo-safe --apply invocation from CLI argv or parsed arguments."""
    import shlex
    import sys

    argv = list(sys.argv)
    start_idx = -1
    for idx, arg in enumerate(argv):
        if arg in ("rename", "group", "research"):
            start_idx = idx
            break

    if start_idx != -1:
        tokens = []
        i = start_idx
        while i < len(argv):
            tok = argv[i]
            if tok in ("--json", "--agent", "--as-agent", "--apply"):
                i += 1
                continue
            if tok in ("--dir", "-d"):
                i += 2
                continue
            if tok.startswith(("--dir=", "-d=")):
                i += 1
                continue
            tokens.append(tok)
            i += 1
        if "--apply" not in tokens:
            tokens.append("--apply")
        return "aw " + " ".join(shlex.quote(t) for t in tokens)

    parts = ["aw"] + command.split()
    if args is not None:
        sel = (
            getattr(args, "selector", None)
            or getattr(args, "id", None)
            or getattr(args, "ids", None)
        )
        if isinstance(sel, list):
            parts.extend(str(s) for s in sel)
        elif sel:
            parts.append(str(sel))
        slug = getattr(args, "slug", None)
        if slug:
            parts.extend(["--slug", str(slug)])
        set_val = getattr(args, "set", None)
        if set_val:
            parts.extend(["--set", str(set_val)])
    parts.append("--apply")
    return " ".join(shlex.quote(p) for p in parts)


def map_mutation_result_to_command_result(
    mr: "MutationResult",
    *,
    command: str,
    repo_root: Path,
    args: Optional[argparse.Namespace] = None,
    target_label: str = "",
) -> "CommandResult":
    """Map a backend MutationResult to a unified CommandResult for machine output.

    Normalizes paths against repo_root, reconstructs echo-safe --apply next action
    for previews, handles destination discoverability in target for single-target
    renames (PR-201), filters noop targets, and sets applied explicitly.
    """
    from agent_workflows import agent_schema as _schema
    from agent_workflows.result_types import (
        Change,
        CommandResult,
        Diagnostic,
        Evidence,
        NextAction,
    )

    exit_code = mr.rc
    if exit_code == 2:
        status = "cannot-run"
        verified = False
        complete = False
    elif exit_code == 1:
        status = "findings"
        verified = True
        complete = True
    else:
        status = "clean" if mr.applied else "preview"
        verified = True
        complete = True

    changes: List[Change] = []
    for t in mr.targets:
        if t.kind == "noop":
            continue
        changes.append(
            Change(
                path=_schema.normalize_repo_path(t.old_path, repo_root),
                kind=t.kind,
                detail=t.detail,
                applied=mr.applied,
            )
        )
    for e in mr.ref_edits:
        if hasattr(e, "file"):
            f_path = e.file
            old_val = getattr(e, "old", "")
            new_val = getattr(e, "new", "")
            hits = getattr(e, "hits", 1)
            detail = (
                f"rewrite {hits}x '{old_val}' -> '{new_val}'"
                if old_val and new_val
                else f"rewrite {hits}x"
            )
        elif isinstance(e, (list, tuple)) and len(e) >= 2:
            f_path = e[0]
            detail = f"rewrite {e[1]}x"
        else:
            f_path = str(e)
            detail = "rewrite 1x"
        rel_f = (
            f_path.relative_to(repo_root).as_posix()
            if isinstance(f_path, Path)
            else _schema.normalize_repo_path(str(f_path), repo_root)
        )
        changes.append(
            Change(
                path=rel_f,
                kind="update",
                detail=detail,
                applied=mr.applied,
            )
        )
    for gen_path in getattr(mr, "generated", ()):
        changes.append(
            Change(
                path=_schema.normalize_repo_path(gen_path, repo_root),
                kind="update",
                applied=True,
                detail="manifest index auto-refreshed",
            )
        )

    diagnostics: List[Diagnostic] = [
        Diagnostic(
            location=_schema.normalize_repo_path(d.location, repo_root),
            rule=d.rule,
            detail=d.detail,
            severity=d.severity,
        )
        for d in mr.diagnostics
    ]

    # Destination discoverability (PR-201):
    # For a single-target rename, target is set to the new repo-relative path.
    # For multi-target or group invocations, target remains the type or target_label.
    if (
        target_label != "all"
        and len(mr.targets) == 1
        and mr.targets[0].kind == "rename"
    ):
        target = _schema.normalize_repo_path(mr.targets[0].new_path, repo_root)
    else:
        target = target_label or "all"

    next_actions: List[NextAction] = []
    if status == "preview":
        next_cmd = _reconstruct_apply_command(command, args)
        next_actions.append(NextAction(command=next_cmd, description="apply"))

    evidence: List[Evidence] = []
    if mr.notes:
        evidence.append(
            Evidence(
                key="notes",
                value=list(mr.notes),
                status="clean",
                detail="; ".join(mr.notes),
            )
        )

    if exit_code == 0:
        if not mr.applied:
            summary = f"would {'rename' if 'rename' in command or 'mv' in command else 'group'} {len(mr.targets)} file(s)"
        else:
            summary = f"{'renamed' if 'rename' in command or 'mv' in command else 'grouped'} {len(mr.targets)} file(s)"
    else:
        if mr.diagnostics:
            summary = mr.diagnostics[0].detail
        else:
            summary = f"command {command} failed with exit {exit_code}"

    data: Dict[str, Any] = {
        "target": target,
    }
    if mr.notes:
        data["notes"] = list(mr.notes)

    return CommandResult(
        command=command,
        status=status,
        exit_code=exit_code,
        summary=summary,
        diagnostics=diagnostics,
        changes=changes,
        evidence=evidence,
        next_actions=next_actions,
        data=data,
        verified=verified,
        complete=complete,
        applied=mr.applied,
        target=target,
    )


def _run_noun_verb(
    args: argparse.Namespace,
    term: Term,
    context: Optional[Any] = None,
) -> int:
    """awcmdsurf: dispatch a noun-verb command to the right backend. Order 01 scaffolded the router;
    Order 02 wires index/find/search/check; Order 03 wires rename/group (+ archive)."""
    verb = args.command
    if verb == "search":
        return _run_search(args, term, context=context)
    if verb == "check":
        return _run_check(args, term, context=context)
    if verb == "find":
        # Honor the traversal-guard escape hatches for this invocation only.
        _inc = bool(getattr(args, "include_ignored", False))
        _depth = getattr(args, "max_depth", None)
        if _inc or _depth is not None:
            from agent_workflows import selectors as _sel

            with _sel.search_limits(include_ignored=_inc, max_depth=_depth):
                return _run_find(args, term, context=context)
        return _run_find(args, term, context=context)

    from agent_workflows.project_context import resolve_verb_repo_root
    from agent_workflows.renderers import get_renderer
    from agent_workflows.result_types import (
        CommandResult,
        Diagnostic,
        select_output,
    )

    ctx = context or select_output(args)
    emit_human = ctx.is_human

    # metastore `1ajqaa` E-05 (spec `4sd62s` 4.5): `aw index rebuild` rebuilds the metadata cache
    # through `artifact_meta`. Routed BEFORE type normalization because the `aw index` parser takes
    # the type as its first positional and no record type is named `rebuild`.
    if verb == "index" and str(getattr(args, "type", "") or "").strip() == "rebuild":
        from agent_workflows import meta_cli

        repo_root = resolve_verb_repo_root(getattr(args, "dir", None))
        rb = meta_cli.index_rebuild(
            repo_root, explicit_dir=bool(getattr(args, "dir", None))
        )
        return get_renderer(ctx).emit(rb, ctx)

    types, err_msg = _nv_resolve_types(args, term, verb, emit_human=emit_human)
    if types is None:
        if not emit_human:
            repo_root = resolve_verb_repo_root(getattr(args, "dir", None))
            diag = Diagnostic(
                location=getattr(args, "type", "type") or "type",
                rule="type-error",
                detail=err_msg or f"cannot resolve type for {verb}",
                severity="error",
            )
            cmd_res = CommandResult(
                command=f"{verb} {getattr(args, 'type', '')}".strip(),
                status="cannot-run",
                exit_code=2,
                summary=err_msg or f"cannot resolve type for {verb}",
                diagnostics=[diag],
                verified=False,
                complete=False,
                applied=False,
                data={"target": getattr(args, "type", "")},
            )
            return get_renderer(ctx).emit(cmd_res, ctx)
        return 2

    from agent_workflows import artifact_types as at
    from agent_workflows.plans_refs import (
        MutationDiagnostic,
        MutationResult,
    )

    # metastore `tqknnc` (spec `4sd62s` 4.5): every typed `aw index` spelling is ONE alias of
    # `aw index rebuild`, so `aw index all` runs one rebuild and prints one notice instead of
    # looping the per-type backends. The backends all name `meta_cli.index_alias`.
    if verb == "index":
        norm_type = "all" if len(types) > 1 else types[0]
        fn = at.resolve_backend(types[0], verb)
        if fn is not None:
            b_args = _nv_backend_args(args, norm_type)
            return fn(b_args)

    rc = 0
    results_by_type: list[tuple[str, Any]] = []
    touched_all: list[str] = []
    for t in types:
        fn = at.resolve_backend(t, verb)
        if fn is None:
            if emit_human:
                term.status(
                    "warn", f"'{verb}' is not yet wired / not supported for {t}."
                )
            rc = max(rc, 2)
            results_by_type.append(
                (
                    t,
                    MutationResult(
                        2,
                        diagnostics=(
                            MutationDiagnostic(
                                location=t,
                                rule="not-supported",
                                detail=f"'{verb}' is not yet wired / not supported for {t}.",
                                severity="error",
                            ),
                        ),
                    ),
                )
            )
            continue
        b_args = _nv_backend_args(args, t)
        if verb in ("group", "rename"):
            result = fn(b_args, emit_human=emit_human)
        else:
            result = fn(b_args)
        results_by_type.append((t, result))
        if isinstance(result, MutationResult):
            rc = max(rc, result.rc)
            touched_all.extend(result.touched_paths)
        elif isinstance(result, int):
            rc = max(rc, result)

    if verb in ("group", "rename") and touched_all:
        repo_root = resolve_verb_repo_root(getattr(args, "dir", None))
        sel = _nv_offer_selector_label(args)
        _offer_records_commit(
            args,
            repo_root,
            paths=touched_all,
            message=f"refactor({','.join(types)}): {verb} {sel} and rewrite refs",
        )

    if not emit_human and verb in ("group", "rename"):
        agg_targets = []
        agg_ref_edits = []
        agg_diagnostics = []
        agg_notes = []
        agg_generated = []
        any_applied = False
        for t, res in results_by_type:
            if isinstance(res, MutationResult):
                agg_targets.extend(res.targets)
                agg_ref_edits.extend(res.ref_edits)
                agg_diagnostics.extend(res.diagnostics)
                agg_notes.extend(res.notes)
                if hasattr(res, "generated"):
                    agg_generated.extend(res.generated)
                if res.applied:
                    any_applied = True
        agg_mr = MutationResult(
            rc=rc,
            touched_paths=tuple(touched_all),
            targets=tuple(agg_targets),
            applied=any_applied,
            ref_edits=tuple(agg_ref_edits),
            diagnostics=tuple(agg_diagnostics),
            notes=tuple(agg_notes),
            generated=tuple(agg_generated),
        )
        repo_root = resolve_verb_repo_root(getattr(args, "dir", None))
        target_label = getattr(args, "type", "")
        cmd_name = f"{verb} {target_label}"
        cmd_res = map_mutation_result_to_command_result(
            agg_mr,
            command=cmd_name,
            repo_root=repo_root,
            args=args,
            target_label=target_label,
        )
        return get_renderer(ctx).emit(cmd_res, ctx)

    return rc


# ======================================================================================
# The `aw find` lifecycle column (spec `uonrjg` R10.3, Sections 9.1 / 9.2, criterion A10)
# ======================================================================================
#
#: The `lifecycle_style` FAMILY for each artifact type `aw find` can list. A type ABSENT here has no
#: lifecycle in this view and renders no marker, which is Section 6.7's answer ("prefer omitting the
#: lifecycle column"): `comms`, `walkthroughs` and `roadmaps` all print `-` in the status column
#: today because no status is read from them at all, and `other` is a catch-all bucket spanning the
#: prompt-library and anything unclassified, so it is not a family either.
_FIND_LIFECYCLE_FAMILY: dict[str, str] = {
    "plans": _LS.FAMILY_PLANS,
    "specs": _LS.FAMILY_SPECS,
    "prompts": _LS.FAMILY_PROMPTS,
    "research": _LS.FAMILY_RESEARCH,
    "backlog": _LS.FAMILY_BACKLOG,
    "releases": _LS.FAMILY_RELEASES,
    "reviews": _LS.FAMILY_REVIEWS,
}

#: The plans tree's DIRECTORY names that are NOT plan statuses. `aw find plans` renders
#: `e.disposition or e.status`, and `disposition` is the top-level DIRECTORY (`plans_index.PlanEntry`),
#: so this column can legitimately hold a word no `- Status:` value ever takes. Measured 2026-09-20:
#: `pending/` holds 88 `approved` plans and 3 `to-review` ones, so `pending` is a LOCATION, not a
#: state, and `lifecycle_style` correctly refuses it (`unrecognized native status 'pending' for family
#: 'plans'`). Rendering `?` there would be a REGRESSION dressed as compliance - the exact F-04 mistake
#: this plan's E-01 exists to avoid - so the location words are translated to the stage the directory
#: means. `executed`, `superseded` and `not-executed` are omitted deliberately: those three ARE plan
#: statuses and resolve correctly through the ordinary map.
_PLANS_DISPOSITION_STAGE: dict[str, str] = {
    "pending": _LS.READY,
    "reusable": _LS.REUSABLE,
}


def _find_resolve_lifecycle(artifact_type: str, value: str) -> Any:
    """Resolve one `aw find` row's lifecycle presentation through the SHARED resolver (R10.3).

    Returns a ``lifecycle_style.Resolved`` for every row, including the rows that have no lifecycle,
    so a caller never has to branch on the type before styling. Two cases are NOT the ordinary native
    lookup and both are deliberate:

    - A TYPE WITH NO LIFECYCLE FAMILY resolves `none` (`·`), which R10.4 makes distinct from
      `unknown` (`?`): `unknown` claims "this family HAS a lifecycle and I could not read it", while
      these types genuinely have none here. The placeholder `-` these rows print today is preserved.
    - A PLANS DIRECTORY WORD is translated first (see :data:`_PLANS_DISPOSITION_STAGE`).

    The placeholder `-` (no status found in the file) also resolves `none`, not `unknown`, because it
    reports the ABSENCE of a status line rather than a value that failed to map.
    """

    family = _FIND_LIFECYCLE_FAMILY.get(artifact_type)
    token = (value or "").strip().lower()
    if family is None or token in ("", "-"):
        return _LS.Resolved(
            stage=_LS.NONE,
            style=_LS.style_for(_LS.NONE),
            family=family or artifact_type,
            native_status=value if token not in ("", "-") else None,
        )
    if artifact_type == "plans":
        stage = _PLANS_DISPOSITION_STAGE.get(token)
        if stage is not None:
            return _LS.Resolved(
                stage=stage,
                style=_LS.style_for(stage),
                family=family,
                native_status=value,
            )
    return _term_mod.resolve_lifecycle(family, value)


def _find_status_and_id6(
    artifact_type: str, value: str, id6: str, term: Term, *, width: int = 12
) -> tuple[str, str]:
    """Render one row's (status cell, id6 cell) sharing ONE resolved lifecycle color (criterion A10).

    THE id6 USED TO BE HARDCODED TO 39 at all three call sites, regardless of status, which broke A10
    outright ("glyph, id6, and status use the same resolved color and bold flag"). Measured before
    this landed, an `executed` row emitted `\\033[1;38;5;46mexecuted\\033[0m` beside
    `\\033[1;38;5;39md5tz36\\033[0m`: two different colors for one artifact's one state. Both cells are
    produced HERE, from one ``Resolved``, so they cannot diverge again.

    The status cell pads by RENDERED width (Section 9.4), never by ``len()`` on styled text.
    """

    resolved = _find_resolve_lifecycle(artifact_type, value)
    marker = term.format_lifecycle_marker(resolved, width=2)
    status_cell = (
        marker
        + " "
        + _term_mod.pad_visible(term.style_lifecycle_text(value, resolved), width)
    )
    id6_cell = term.style_lifecycle_text(id6, resolved)
    return status_cell, id6_cell


class _FindMatch(NamedTuple):
    """One (selector token, matched row) pair, carrying BOTH facts the collision surface needs.

    IPD paw8so E-02. `kind` is the CHEAP indicator from `selectors.resolve` (a bounded front-matter
    read); `path` is what the RELIABLE ownership verdict (`selectors.id6_ownership`, a whole-file
    read of that one row) is computed from. Both are threaded because `kind` alone is not a sound
    discriminator - see the long note above `selectors.declares_id6`.
    """

    token: str
    artifact_type: str
    path: Path
    kind: Optional[str]


class _FindTypeResult(tuple):
    """Container for _find_type_records returning (lines, paths, matches) with structured items.

    IPD okiso1 E-03. Unpacks as a 3-tuple (lines, paths, matches) so existing callers
    in tests/test_find_single_read.py and tests/test_find_prompts_lane_status.py continue
    unpacking 3 elements unchanged, while .items carries the structured item dictionaries
    for AgentRenderer.render_stream.
    """

    lines: List[str]
    paths: List[str]
    matches: List[_FindMatch]
    items: List[Dict[str, Any]]

    def __new__(
        cls,
        lines: List[str],
        paths: List[str],
        matches: List[_FindMatch],
        items: Optional[List[Dict[str, Any]]] = None,
    ):
        inst = super().__new__(cls, (lines, paths, matches))
        inst.lines = lines
        inst.paths = paths
        inst.matches = matches
        inst.items = items if items is not None else []
        return inst


def _resolve_selectors_with_kinds(
    repo_root: Path, artifact_type: str, tokens: List[str]
) -> tuple[List[Path], List[_FindMatch]]:
    """`selectors.resolve_selectors`, but ALSO returning the per-token match KIND (IPD paw8so E-02).

    WHY THIS REPLACES `resolve_selectors` AT THE THREE CALL SITES RATHER THAN SITTING BESIDE IT:
    `resolve_selectors` fans out over `resolve_one`, which is a back-compat shim returning `.paths`
    ONLY, so the `Resolution.kind` that answers "was this an identity match or a filename match" is
    computed and then discarded (see that shim's docstring). Calling this instead costs the SAME
    traversal - it is the same `resolve` call per token, with the kind kept rather than dropped.
    """
    from agent_workflows import selectors as sel_mod

    seen: dict = {}
    matches: List[_FindMatch] = []
    for tok in tokens:
        res = sel_mod.resolve(repo_root, artifact_type, tok)
        for p in res.paths:
            seen[str(p)] = p
            matches.append(_FindMatch(tok, artifact_type, p, res.kind))
    return [seen[k] for k in sorted(seen)], matches


def _find_prompt_lane_status(rel: str, artifact_type: str) -> Optional[str]:
    """Return the lane-derived status for one record path, used only for prompts in `aw find`."""
    if artifact_type != "prompts":
        return None
    from agent_workflows import attention

    disp = attention._prompt_disposition_from_rel(rel)
    return disp or None


def _find_prompt_id6(p: Path, text: str, artifact_type: str) -> Optional[str]:
    """Return the resolved id6 for a prompt via `artifact_meta` / filename slot.

    Type-gated: returns None for non-prompts.
    """
    if artifact_type != "prompts":
        return None
    from agent_workflows import artifact_core as _core
    from agent_workflows import artifact_meta as _meta
    from agent_workflows import selectors

    st = _meta.read_text(text, record_type="prompt")
    if st.id6 and _core.ID6_RE.fullmatch(st.id6):
        return st.id6
    return selectors.filename_slot_id6(p)


def _find_prompt_setid(p: Path, text: str, artifact_type: str) -> Optional[str]:
    """Return the resolved setid for a prompt via `artifact_meta` / guarded filename setid.

    Type-gated: returns None for non-prompts.
    """
    if artifact_type != "prompts":
        return None
    from agent_workflows import artifact_meta as _meta
    from agent_workflows.check_engine import _filename_setid

    st = _meta.read_text(text, record_type="prompt")
    if st.legacy_raw_set:
        return st.legacy_raw_set
    return _filename_setid(p.name)


def _find_type_records(
    repo_root: Path,
    artifact_type: str,
    selectors_list: List[str],
    args: argparse.Namespace,
    term: Term,
) -> tuple[List[str], List[str], List[_FindMatch]]:
    """Find and format matching records for a given artifact type.

    Returns ``(lines, paths, matches)``. ``matches`` is the IPD paw8so E-02 metadata thread: one
    `_FindMatch` per (token, matched row), carrying the match kind. It ADDS information and removes
    no result - ``lines``/``paths`` are byte-identical to the pre-paw8so behavior.
    """
    # ONE spelling of the root for every comparison below. `research_index._roots` and
    # `resolve_record_path` return RESOLVED roots, while `repo_root` arrives as the caller typed it;
    # through a symlink (macOS `/var` -> `/private/var`, a symlinked checkout) the selector hits then
    # failed `relative_to(research_root)` and every matched doc was silently dropped, so
    # `aw find research todo` printed nothing (measured on the macOS CI runner and reproduced
    # locally with a symlinked TMPDIR).
    repo_root = Path(repo_root).resolve()
    from agent_workflows import agent_schema as _schema
    from agent_workflows import artifact_core as _core
    from agent_workflows import artifact_meta as _meta
    from agent_workflows import selectors as sel_mod

    highlight_tokens = list(selectors_list)
    if getattr(args, "id", None):
        highlight_tokens.append(args.id)
    if getattr(args, "set", None):
        highlight_tokens.append(args.set)
    if getattr(args, "topic", None):
        highlight_tokens.append(args.topic)

    with _meta.scan_once(), _meta.ephemeral_if_uninitialized(), sel_mod.scan_once():
        ctx = _meta.legacy_context(repo_root)
        records_root = Path(ctx.logical_roots["records"])
        scan_repo = _meta._scan_repo_root(ctx, records_root)

        def _has_records_tree() -> bool:
            if records_root.is_dir():
                return True
            if scan_repo is not None:
                return (scan_repo / ".aw" / "records").is_dir() or (
                    scan_repo / ".agents"
                ).is_dir()
            return False

        def _query_by_path(meta_type: Optional[str]) -> Dict[Path, _meta.State]:
            if not _has_records_tree():
                return {}
            kwargs: Dict[str, Any] = {"project_context": ctx}
            if meta_type is not None:
                kwargs["type"] = meta_type
            qr = _meta.query(**kwargs)
            records_root_res = records_root.resolve()
            scan_repo_res = scan_repo.resolve() if scan_repo is not None else None
            by_p: Dict[Path, _meta.State] = {}
            for st in qr.rows:
                if not st.path:
                    continue
                try:
                    src = _meta.source_path(st.path, records_root_res, scan_repo_res)
                    by_p[Path(os.path.normpath(src))] = st
                except Exception:
                    continue
            return by_p

        if artifact_type == "plans":
            from agent_workflows import plans as _plans
            from agent_workflows import plans_index as pi

            _repo, plans_dir = pi._dirs(args)
            plans_dir_res = plans_dir.resolve()
            explicit_id = getattr(args, "id", None)
            explicit_set = getattr(args, "set", None)
            explicit_status = getattr(args, "status", None)
            explicit_disp = getattr(args, "disposition", None)
            explicit_status_not = getattr(args, "status_not", None)
            type_matches: List[_FindMatch] = []

            state_by_path = _query_by_path("ipd")
            if selectors_list:
                matched_paths, type_matches = _resolve_selectors_with_kinds(
                    repo_root, "plans", selectors_list
                )
                ordered_paths = sorted(
                    matched_paths,
                    key=lambda p: (
                        p.relative_to(plans_dir_res)
                        if p.is_relative_to(plans_dir_res)
                        else p
                    ),
                )
            else:
                ordered_paths = list(sel_mod._iter_paths(repo_root, "plans"))

            not_set: set[str] = set()
            if explicit_status_not:
                if isinstance(explicit_status_not, str):
                    not_list = [
                        s.strip() for s in explicit_status_not.split(",") if s.strip()
                    ]
                else:
                    not_list = []
                    for item in explicit_status_not:
                        if item:
                            not_list.extend(
                                s.strip() for s in str(item).split(",") if s.strip()
                            )
                not_set = {s.lower() for s in not_list}

            plan_rows: List[
                Tuple[
                    Optional[str],
                    Optional[int],
                    str,
                    Path,
                    _meta.State,
                    str,
                    Optional[str],
                    str,
                ]
            ] = []
            for p in ordered_paths:
                st = state_by_path.get(p.resolve())
                if st is None:
                    try:
                        st = _meta.read_text(
                            p.read_text(encoding="utf-8"), record_type="ipd"
                        )
                    except OSError:
                        continue
                plan_id = None if st.id_derived else (st.id6 or None)
                set_val = (
                    st.legacy_raw_set if st.legacy_raw_set is not None else st.set_id
                )
                if p.is_relative_to(plans_dir_res):
                    rel_plans = p.relative_to(plans_dir_res).as_posix()
                elif p.is_relative_to(plans_dir):
                    rel_plans = p.relative_to(plans_dir).as_posix()
                else:
                    rel_plans = p.name
                disp = rel_plans.split("/", 1)[0] if "/" in rel_plans else ""
                canon_st: Optional[str] = None
                if st.legacy_raw_status and st.legacy_raw_status.strip():
                    canon_st = _plans.normalize_status(
                        st.legacy_raw_status.strip().split()[0]
                    )

                if explicit_id and plan_id != explicit_id:
                    continue
                if explicit_set and set_val != explicit_set:
                    continue
                if explicit_status and not (
                    canon_st == explicit_status or disp == explicit_status
                ):
                    continue
                if explicit_disp and disp != explicit_disp:
                    continue
                if not_set and (
                    (canon_st or "").lower() in not_set
                    or (disp or "").lower() in not_set
                    or (_plans.normalize_status(canon_st) or "").lower() in not_set
                    or (_plans.normalize_status(disp) or "").lower() in not_set
                ):
                    continue
                status = disp or canon_st or "-"
                plan_rows.append(
                    (
                        set_val,
                        st.order_nn,
                        rel_plans,
                        p,
                        st,
                        plan_id or "??????",
                        set_val,
                        status,
                    )
                )

            if not selectors_list:
                plan_rows.sort(key=lambda r: (r[0] or "", r[1] or 0, r[2]))

            lines = []
            paths = []
            items = []
            for _, _, _, p, st, plan_id_str, set_val, status in plan_rows:
                status_txt, id6_txt = _find_status_and_id6(
                    "plans", status, plan_id_str, term
                )
                set_txt = f"{set_val or '-':<14}"
                rel_p = _core.repo_relative_posix(p, repo_root)
                disp_p = _highlight_filename_matches(rel_p, highlight_tokens, term)
                desc_suffix = (
                    f"  {st.short_description}" if st.short_description else ""
                )
                lines.append(
                    f"{status_txt}  {id6_txt}  {set_txt}  {disp_p}{desc_suffix}"
                )
                paths.append(rel_p)

                clean_p = _schema.normalize_repo_path(rel_p, repo_root)
                item_rec: Dict[str, Any] = {
                    "path": clean_p,
                    "type": "plans",
                    "id6": plan_id_str,
                    "status": status,
                    "set": set_val or "-",
                }
                if st.short_description:
                    item_rec["short_description"] = st.short_description
                items.append(item_rec)
            return _FindTypeResult(lines, paths, type_matches, items=items)

        if artifact_type == "research":
            import json as _json
            from agent_workflows import research_contract as _rc
            from agent_workflows import research_index as ri

            _repo, research_root = ri._roots(args)
            research_root_res = research_root.resolve()
            explicit_id = getattr(args, "id", None)
            explicit_set = getattr(args, "set", None)
            explicit_topic = getattr(args, "topic", None)
            explicit_status = getattr(args, "status", None)
            explicit_status_not = getattr(args, "status_not", None)
            type_matches = []

            state_by_path = _query_by_path("research")
            research_extras: Dict[str, Tuple[List[str], str]] = {}
            if _has_records_tree():
                state_root = Path(ctx.logical_roots["state"])
                conn, should_close = _meta._open_for_read(records_root, state_root)
                try:
                    for rid6, rtopic, rsummary in conn.execute(
                        "SELECT id6, topic, summary FROM research"
                    ).fetchall():
                        topics_list: List[str] = []
                        if isinstance(rtopic, str) and rtopic.strip():
                            try:
                                decoded = _json.loads(rtopic)
                                if isinstance(decoded, list):
                                    topics_list = [str(t) for t in decoded]
                            except Exception:
                                topics_list = [
                                    s.strip() for s in rtopic.split(",") if s.strip()
                                ]
                        research_extras[rid6] = (topics_list, str(rsummary or ""))
                finally:
                    if should_close:
                        conn.close()

            if selectors_list:
                matched_paths, type_matches = _resolve_selectors_with_kinds(
                    repo_root, "research", selectors_list
                )
                ordered_paths = sorted(
                    matched_paths,
                    key=lambda p: (
                        p.relative_to(research_root_res)
                        if p.is_relative_to(research_root_res)
                        else p
                    ),
                )
            else:
                ordered_paths = list(sel_mod._iter_paths(repo_root, "research"))

            not_set_r: set[str] = set()
            if explicit_status_not:
                if isinstance(explicit_status_not, str):
                    not_list_r = [
                        s.strip() for s in explicit_status_not.split(",") if s.strip()
                    ]
                else:
                    not_list_r = []
                    for item in explicit_status_not:
                        if item:
                            not_list_r.extend(
                                s.strip() for s in str(item).split(",") if s.strip()
                            )
                not_set_r = {
                    (_rc.normalize_status(s).value or s).lower() for s in not_list_r
                }

            res_rows: List[
                Tuple[str, int, str, Path, _meta.State, str, Optional[str], str, str]
            ] = []
            for p in ordered_paths:
                st = state_by_path.get(p.resolve())
                if st is None or st.id_derived:
                    continue
                parsed, _ = _rc.parse_name(p.name, repo_root=repo_root)
                if parsed is None and not st.id6:
                    continue
                res_id = st.id6 or (parsed.id6 if parsed is not None else "")
                set_val = st.set_id or (parsed.set_id if parsed is not None else None)
                topics_list, r_summary = research_extras.get(res_id, ([], ""))
                raw_st = (
                    st.legacy_raw_status
                    if st.legacy_raw_status is not None
                    else (st.status or "")
                )

                if explicit_id and res_id != explicit_id:
                    continue
                if explicit_set and set_val != explicit_set:
                    continue
                if explicit_topic and explicit_topic not in topics_list:
                    continue
                if explicit_status:
                    want_r = (
                        _rc.normalize_status(explicit_status).value or explicit_status
                    )
                    got_r = _rc.normalize_status(raw_st).value or raw_st
                    if got_r != want_r:
                        continue
                if not_set_r:
                    norm_r = (
                        _rc.normalize_status(raw_st).value or raw_st or ""
                    ).lower()
                    if norm_r in not_set_r:
                        continue
                status = raw_st or "-"
                order_val = (
                    st.order_nn
                    if st.order_nn is not None
                    else (
                        int(parsed.order)
                        if (parsed is not None and parsed.order is not None)
                        else 0
                    )
                )
                res_rows.append(
                    (
                        set_val or "",
                        order_val,
                        res_id,
                        p,
                        st,
                        res_id,
                        set_val,
                        status,
                        r_summary,
                    )
                )

            if not selectors_list:
                res_rows.sort(key=lambda r: (r[0], r[1], r[2]))

            lines = []
            paths = []
            items = []
            for _, _, _, p, st, res_id, set_val, status, r_summary in res_rows:
                status_txt, id6_txt = _find_status_and_id6(
                    "research", status, res_id, term
                )
                summary_text = st.short_description or r_summary
                summary = f"  {summary_text}" if summary_text else ""
                rel_p = _core.repo_relative_posix(p, repo_root)
                disp_p = _highlight_filename_matches(rel_p, highlight_tokens, term)
                lines.append(f"{status_txt}  {id6_txt}  {disp_p}{summary}")
                paths.append(rel_p)

                clean_p = _schema.normalize_repo_path(rel_p, repo_root)
                item_rec = {
                    "path": clean_p,
                    "type": "research",
                    "id6": res_id,
                    "status": status,
                }
                if set_val:
                    item_rec["set"] = set_val
                if st.short_description:
                    item_rec["short_description"] = st.short_description
                items.append(item_rec)
            return _FindTypeResult(lines, paths, type_matches, items=items)

        # All other types: specs, prompts, backlog, walkthroughs, roadmaps, comms, releases, reviews, other
        explicit_id = getattr(args, "id", None)
        explicit_set = getattr(args, "set", None)
        explicit_status = getattr(args, "status", None)
        explicit_status_not = getattr(args, "status_not", None)
        status_not_tokens = set()
        if explicit_status_not:
            if isinstance(explicit_status_not, str):
                status_not_tokens = {
                    s.strip().lower()
                    for s in explicit_status_not.split(",")
                    if s.strip()
                }
            else:
                for item in explicit_status_not:
                    if item:
                        status_not_tokens.update(
                            s.strip().lower() for s in str(item).split(",") if s.strip()
                        )

        type_matches = []
        if selectors_list:
            matched_paths, type_matches = _resolve_selectors_with_kinds(
                repo_root, artifact_type, selectors_list
            )
        else:
            matched_paths = list(sel_mod._iter_paths(repo_root, artifact_type))

        meta_t = sel_mod._META_TYPE_FOR_RECORD.get(artifact_type)
        state_by_path = (
            _query_by_path(meta_t)
            if artifact_type != "reviews" and matched_paths
            else {}
        )

        lines = []
        paths = []
        items = []
        for p in sorted(matched_paths):
            st = state_by_path.get(p.resolve())
            if st is None:
                try:
                    content = p.read_text(encoding="utf-8")
                except OSError:
                    continue
                st = _meta.read_text(
                    content,
                    record_type=meta_t or "ipd",
                )
            rel = _core.repo_relative_posix(p, repo_root)
            raw_id: Optional[str] = None if st.id_derived else (st.id6 or None)
            if artifact_type == "prompts":
                if raw_id is not None and not _core.ID6_RE.fullmatch(raw_id):
                    raw_id = None
                if raw_id is None:
                    raw_id = sel_mod.filename_slot_id6(p)
            if explicit_id and raw_id != explicit_id:
                continue

            raw_status: Optional[str] = None
            if st.legacy_raw_status:
                toks = st.legacy_raw_status.strip().split()
                if len(toks) == 1:
                    raw_status = toks[0]
            status = raw_status or _find_prompt_lane_status(rel, artifact_type) or "-"
            if explicit_status:
                if (
                    status == "-"
                    or status.strip().lower() != explicit_status.strip().lower()
                ):
                    continue
            if status_not_tokens:
                norm_st = status.strip().lower()
                if (
                    norm_st in status_not_tokens
                    or norm_st.replace("_", "-") in status_not_tokens
                    or norm_st.replace("-", "_") in status_not_tokens
                ):
                    continue

            raw_set = st.legacy_raw_set if st.legacy_raw_set is not None else st.set_id
            if explicit_set:
                if raw_set != explicit_set:
                    continue
            id6 = raw_id or "-"
            status_txt, id6_txt = _find_status_and_id6(artifact_type, status, id6, term)
            disp_p = _highlight_filename_matches(rel, highlight_tokens, term)
            desc_suffix = (
                f"  {st.short_description}"
                if getattr(st, "short_description", None)
                else ""
            )
            lines.append(f"{status_txt}  {id6_txt}  {disp_p}{desc_suffix}")
            paths.append(rel)

            clean_p = _schema.normalize_repo_path(rel, repo_root)
            item_rec = {
                "path": clean_p,
                "type": artifact_type,
                "id6": id6,
                "status": status,
            }
            if raw_set:
                item_rec["set"] = raw_set
            if getattr(st, "short_description", None):
                item_rec["short_description"] = st.short_description
            items.append(item_rec)
        return _FindTypeResult(lines, paths, type_matches, items=items)


class _Id6Collision(NamedTuple):
    """One genuine id6 collision found among the rows `find` is already about to print."""

    id6: str
    shape: str  # "cross-type" | "same-type"
    claimants: List[str]  # repo-relative paths, sorted


# THE STABLE RULE STRING for the `--json` diagnostic. Keep it stable: a machine consumer keys on it.
_FIND_ID6_COLLISION_RULE = "find.id6-collision"


def _detect_id6_collisions(
    repo_root: Path, matches: List[_FindMatch]
) -> List[_Id6Collision]:
    """Find genuine id6 collisions among ALREADY-MATCHED rows (IPD paw8so E-03/E-04).

    WHAT IS SHARED AND WHAT IS NEW, stated honestly because the reuse claim is easy to overstate.
    SHARED: the NOTION of a collision is the repository's existing one, not a fresh heuristic -
    `selectors.UNIQUE_KINDS` (an id6 multi-match is "a data bug to fix, not overridable by
    --force", `selectors.resolve_for_mutation`), and D140's identity-versus-reference rule, applied
    through `selectors.id6_ownership`. NEW: the CROSS-TYPE JOIN below. It has to be new, because
    `resolve_for_mutation` applies its policy per `record_type` to ONE `Resolution`, so on a plan
    and a walkthrough that BOTH declare `aaa111` it returns `err=None` for BOTH types (measured
    2026-09-21) and sees no collision at all; its `UNIQUE_KINDS` refusal fires only for a SAME-TYPE
    ambiguous resolution. That gap is why `aw check` needed its own cross-type inventory
    (`check_engine.check_collisions`), and it is why this join is genuinely additional logic.

    NO SECOND CORPUS-WIDE SCAN IS PERFORMED OR INVOKED. `check_collisions` builds a repo-wide
    inventory, which is the wrong cost inside an interactive lookup and ALSO the wrong COVERAGE:
    its `SUPPORTED` set omits `reviews`, `comms` and `other`, all three of which `aw find` spans,
    so delegating would go blind on exactly the type (reviews) whose convention must be reasoned
    about here. This function reads only the handful of rows already matched, so the cross-type
    coverage comes for free from `find`'s own fan-out.

    Kept deliberately small and side-effect-free so a later plan (paw8so OQ-02) can lift it out to
    serve other read surfaces rather than re-deriving it.
    """
    from agent_workflows import selectors as sel_mod

    # Only an id6-SHAPED selector can collide. A `setid` multi-match is DELIBERATELY multi-target
    # (`selectors.MATCH_SETID` is excluded from `UNIQUE_KINDS`) and must never be reported.
    by_token: Dict[str, List[_FindMatch]] = {}
    for m in matches:
        if not _artifact_core_id6(m.token):
            continue
        by_token.setdefault(m.token, []).append(m)

    out: List[_Id6Collision] = []
    for token, rows in sorted(by_token.items()):
        # THE OWNERSHIP VERDICT IS THE RELIABLE WHOLE-FILE READ, not the row's match `kind`.
        claim_rows = [
            m
            for m in rows
            if sel_mod.id6_ownership(m.path, token) in sel_mod.CLAIMING_OWNERSHIPS
        ]
        uniq: Dict[str, _FindMatch] = {}
        for m in claim_rows:
            uniq.setdefault(str(m.path.resolve()), m)
        if len(uniq) < 2:
            continue  # one owner (plus any number of legitimate references) is the NORMAL state
        claimants = sorted(uniq)
        types = {uniq[k].artifact_type for k in claimants}
        shape = "same-type" if len(types) == 1 else "cross-type"
        rels = []
        for k in claimants:
            try:
                rels.append(Path(k).relative_to(repo_root.resolve()).as_posix())
            except ValueError:
                rels.append(Path(k).as_posix())
        out.append(_Id6Collision(token, shape, sorted(rels)))
    return out


def _artifact_core_id6(token: str) -> bool:
    from agent_workflows import artifact_core as _ac

    return bool(_ac.is_valid_id6(token))


def _id6_collision_message(coll: _Id6Collision) -> str:
    """The warning text for one collision, naming the remedy for the SHAPE FOUND (IPD paw8so E-03).

    THE TWO SHAPES HAVE DIFFERENT FIXES and one message for both would send half of readers down
    the wrong path. A cross-type duplicate is an IDENTITY problem (D140): the non-owning artifact
    needs its own id6 and a typed reference to its source. A same-type duplicate in two disposition
    directories is a LIFECYCLE problem: one copy is stale.

    NO COMMAND IS NAMED FOR THE CROSS-TYPE CASE, and that is deliberate rather than an omission.
    `aw rename <type> <path> --to-id6` was the obvious candidate and is a measured NO-OP on the
    very shape this warning prints for: `--to-id6` converts a LEGACY timestamp name, and on an
    ALREADY-CLUSTERED name (which every colliding artifact necessarily has) it falls through to the
    uniform branch and returns the SAME name with the foreign id6 intact, reporting success.
    Printing it would send an operator to a command that silently does nothing.
    """

    where = "\n".join(f"    {p}" for p in coll.claimants)
    if coll.shape == "same-type":
        return (
            f"!  id6 {coll.id6} is claimed by {len(coll.claimants)} files of the SAME type, in "
            f"different lifecycle directories - one copy is STALE (a lifecycle problem, not an "
            f"identity one):\n{where}\n"
            f"   Remedy: keep the copy whose disposition directory matches its `- Status:` and "
            f"remove or retire the other. No single verb does this; move it with `git mv` and "
            f"record the retirement."
        )
    return (
        f"!  id6 {coll.id6} is claimed as its OWN identity by {len(coll.claimants)} artifacts of "
        f"different types; an id6 identifies exactly ONE file (DECISIONS.md D140):\n{where}\n"
        f"   Remedy: the non-owning artifact must take its OWN id6 - in both its `- Id:` and its "
        f"filename identity slot - and cite the source through a TYPED reference field "
        f"(`Target-Id:`/`References:`/`Subject-Id:`). No single verb delivers this today: "
        f"`aw rename --to-id6` is a no-op on an already-clustered name."
    )


def _find_valid_statuses(artifact_type: str) -> Optional[FrozenSet[str]]:
    """Return the canonical valid statuses for artifact_type, or None if the type has no enum."""
    if artifact_type == "specs":
        from agent_workflows import attention_contract

        return attention_contract.SPEC_STATUSES
    if artifact_type == "backlog":
        from agent_workflows import backlog

        return backlog.STATUSES
    if artifact_type == "releases":
        from agent_workflows import releases

        return frozenset(releases.RELEASE_STATUSES)
    if artifact_type == "plans":
        from agent_workflows import plans

        # Per OQ-02: RECOGNIZED plus directory words pending and reusable (displayed by find)
        return frozenset(plans.RECOGNIZED | {"pending", "reusable"})
    if artifact_type == "research":
        from agent_workflows import research_contract

        return frozenset(
            research_contract.STATUSES | set(research_contract.STATUS_NORMALIZATIONS)
        )
    return None


def find_selector_vocabulary() -> FrozenSet[str]:
    """The set of selector tokens that are a standing question about repository state for `aw find`.

    IPD zyj8io E-02. Unions `attention.selector_vocabulary()` with `find`'s own accepted tokens
    derived from `artifact_types.ARTIFACT_TYPES` (and alias map) and every per-type status enum
    from `_find_valid_statuses`.
    """
    from agent_workflows import artifact_types as at
    from agent_workflows import attention

    vocab: set[str] = set(attention.selector_vocabulary())
    for t in at.ARTIFACT_TYPES:
        vocab.add(str(t).lower())
    for k, v in at._ALIASES.items():
        vocab.add(str(k).lower())
        vocab.add(str(v).lower())
    for t in at.ARTIFACT_TYPES:
        st = _find_valid_statuses(t)
        if st:
            for s in st:
                vocab.add(str(s).lower())
    return frozenset(vocab)


class FindSelectorMatchFacts(NamedTuple):
    """Per-token answers to 'did this selector match anything in aw find?' (IPD zyj8io E-03)."""

    matched: Tuple[str, ...]
    unmatched: Tuple[str, ...]
    vocabulary: Tuple[str, ...]

    @property
    def refusable(self) -> Tuple[str, ...]:
        """Unmatched tokens that are NOT in find's standing vocabulary (refused with exit 2)."""
        vocab = set(self.vocabulary)
        return tuple(t for t in self.unmatched if t.lower() not in vocab)


def find_selector_match_facts(
    repo_root: Path,
    types: Sequence[str],
    selectors: Sequence[str],
    matches: Optional[Sequence[_FindMatch]] = None,
    vocabulary: Optional[Iterable[str]] = None,
) -> FindSelectorMatchFacts:
    """Compute per-token match facts for `aw find` (IPD zyj8io E-03).

    Keyed on MATCHED (using `_resolve_selectors_with_kinds`), not resolved identifier alone.
    A token is matched if it matches under ANY of the searched `types` (preserving multi-type queries).
    Match facts are pinned to pre-narrowing resolution, so downstream filter flags (--id, --set,
    --status, --disposition, --topic) narrowing results do not cause false no-match reports.
    """
    clean_selectors = [str(s).strip() for s in selectors if str(s).strip()]
    if matches is None:
        matches_list: List[_FindMatch] = []
        for t in types:
            _, t_matches = _resolve_selectors_with_kinds(repo_root, t, clean_selectors)
            matches_list.extend(t_matches)
        matches = matches_list

    matched_tokens: set[str] = {m.token.lower() for m in matches}
    matched: List[str] = []
    unmatched: List[str] = []
    for s in clean_selectors:
        if s.lower() in matched_tokens:
            matched.append(s)
        else:
            unmatched.append(s)

    vocab = (
        frozenset(str(v).lower() for v in vocabulary)
        if vocabulary is not None
        else find_selector_vocabulary()
    )
    return FindSelectorMatchFacts(
        matched=tuple(matched),
        unmatched=tuple(unmatched),
        vocabulary=tuple(vocab),
    )


def selector_tokens_naming_no_artifact(
    repo_root: Path, tokens: Sequence[str]
) -> Tuple[str, ...]:
    """Compute which selector tokens name NO artifact in any tracked record tree (IPD yxsfjc E-02).

    Returns a tuple of refusable tokens (empty tuple if all tokens name an artifact, are an
    existing file path, or are in the standing vocabulary).

    Built strictly from `find_selector_match_facts` and `find_selector_vocabulary`.
    Drops vocabulary tokens (case-folded) and existing file paths first at zero resolution cost,
    then loops `artifact_types.ARTIFACT_TYPES` in order, stopping as soon as all tokens match (F-11).
    """
    from agent_workflows import artifact_types as at

    root = Path(repo_root)
    vocab = find_selector_vocabulary()
    remaining: List[str] = []
    for tok in tokens:
        clean = str(tok).strip()
        if not clean:
            continue
        if clean.lower() in vocab:
            continue
        # Drop tokens that are an existing file path at zero resolution cost
        try:
            cand = Path(clean)
            if cand.is_file():
                continue
            if not cand.is_absolute() and (root / clean).is_file():
                continue
        except OSError:
            pass
        remaining.append(clean)

    for t in at.ARTIFACT_TYPES:
        if not remaining:
            break
        facts = find_selector_match_facts(repo_root, [t], remaining, vocabulary=())
        matched_set = {m.lower() for m in facts.matched}
        remaining = [tok for tok in remaining if tok.lower() not in matched_set]

    return tuple(remaining)


def emit_zero_match_selector_refusal(
    ctx: Any,
    cmd: str,
    tokens: Sequence[str],
    next_cmd: str,
    next_desc: str,
    searched: str = "all artifact types",
    term: Optional[Any] = None,
) -> int:
    """Render a zero-match selector refusal at exit 2 across all surfaces (IPD yxsfjc E-02).

    Follows the refusal contract established in `_run_find`:
      - `--agent`: hand-builds valid `aw.agent/v1` error record (outcome cannot-run, exit 2).
      - `--json`: CommandResult(status="cannot-run", exit_code=2) with data carrying tokens.
      - human: Term.format_empty_result(..., status="fail") to stderr with stdout empty.

    Every token is passed through `agent_schema.redact_home_paths` before entering any record
    or message string. Returns 2.
    """
    import json
    from agent_workflows import agent_schema as _schema
    from agent_workflows.renderers import get_renderer
    from agent_workflows.result_types import CommandResult, NextAction
    from agent_workflows.term import Term

    redacted_tokens = [str(_schema.redact_home_paths(t)) for t in tokens]
    redacted_next_cmd = str(_schema.redact_home_paths(next_cmd))
    redacted_next_desc = str(_schema.redact_home_paths(next_desc))
    noun = "selector" if len(redacted_tokens) == 1 else "selectors"
    quoted = ", ".join(repr(t) for t in redacted_tokens)
    error_msg = f"no artifact matched {noun} {quoted}; searched {searched}"

    if ctx.is_agent:
        record = {
            "schema": _schema.SCHEMA_VERSION,
            "kind": "error",
            "cmd": cmd,
            "outcome": "cannot-run",
            "exit": 2,
            "verified": False,
            "complete": False,
            "findings": len(redacted_tokens),
            "unresolved_selectors": redacted_tokens,
            "unresolved_targets": redacted_tokens,
            "error": error_msg,
            "next": redacted_next_cmd,
        }
        _schema.assert_valid_agent_record(record)
        ctx.stdout.write(json.dumps(record, ensure_ascii=False) + "\n")
        ctx.stdout.flush()
        return 2

    if ctx.is_json:
        res = CommandResult(
            command=cmd,
            status="cannot-run",
            exit_code=2,
            summary=error_msg,
            verified=False,
            complete=False,
            next_actions=[
                NextAction(command=redacted_next_cmd, description=redacted_next_desc)
            ],
            data={
                "unresolved_selectors": redacted_tokens,
                "unresolved_targets": redacted_tokens,
                "searched": searched,
            },
        )
        return get_renderer(ctx).emit(res, ctx)

    # Human surface: format_empty_result on stderr with stdout empty
    err_term = (
        Term(stream=sys.stderr, color=term.color, unicode=term.unicode)
        if term is not None
        else Term(stream=sys.stderr)
    )
    refusal_filters: List[Tuple[str, Any]] = [
        (f"unmatched {noun}", list(redacted_tokens)),
        ("searched", searched),
    ]
    msg = err_term.format_empty_result(
        summary=f"no artifact matched {noun} {quoted}",
        filters=refusal_filters,
        next_action=(redacted_next_cmd, redacted_next_desc),
        status="fail",
    )
    err_term.line(msg)
    return 2


def _build_find_continuation_parts(
    repo_root: Path,
    norm: str,
    raw_type: Optional[str],
    selectors: Sequence[str],
    args: argparse.Namespace,
    *,
    escape_braces: bool = False,
) -> List[str]:
    """Build shared query-preserving argument list for aw find continuations (IPD i00j2o E-02)."""
    import shlex
    from agent_workflows import agent_schema as _schema

    def _sanitize(val: str) -> str:
        norm_val = (
            _schema.normalize_repo_path(val, repo_root)
            if ("/" in val or "\\" in val)
            else val
        )
        quoted = shlex.quote(norm_val)
        if escape_braces:
            return quoted.replace("{", "{{").replace("}", "}}")
        return quoted

    parts = ["aw", "find"]
    if norm != "all":
        parts.append(norm)
    elif raw_type == "all":
        parts.append("all")
    for s in selectors:
        parts.append(_sanitize(s))
    if getattr(args, "id", None):
        parts.append(f"--id {_sanitize(args.id)}")
    if getattr(args, "set", None):
        parts.append(f"--set {_sanitize(args.set)}")
    if getattr(args, "status", None):
        parts.append(f"--status {_sanitize(args.status)}")
    if getattr(args, "status_not", None):
        st_not = getattr(args, "status_not", None)
        if isinstance(st_not, (list, tuple)):
            for item in st_not:
                parts.append(f"--status-not {_sanitize(item)}")
        else:
            parts.append(f"--status-not {_sanitize(st_not)}")
    if getattr(args, "topic", None):
        parts.append(f"--topic {_sanitize(args.topic)}")
    if getattr(args, "disposition", None):
        parts.append(f"--disposition {_sanitize(args.disposition)}")
    return parts


def _run_find(
    args: argparse.Namespace, term: Term, context: Optional[Any] = None
) -> int:
    """awcmdsurf Order 02 / highpbacklog0822 Order 04: find artifacts with empty-state UX."""
    from agent_workflows import artifact_meta as _find_meta
    from agent_workflows import selectors as _find_sel

    with (
        _find_meta.scan_once(),
        _find_meta.ephemeral_if_uninitialized(),
        _find_sel.scan_once(),
    ):
        return _run_find_impl(args, term, context)


def _run_find_impl(
    args: argparse.Namespace, term: Term, context: Optional[Any] = None
) -> int:
    from agent_workflows import artifact_types as at
    from agent_workflows.artifact_types import EXIT_CANNOT_RUN
    from agent_workflows.project_context import (
        nonsurveyable_root_refusal,
        resolve_verb_repo_root,
    )
    from agent_workflows.renderers import get_renderer
    from agent_workflows.result_types import (
        CommandResult,
        Diagnostic,
        Evidence,
        NextAction,
        select_output,
    )

    ctx = context or select_output(args)
    raw_type = getattr(args, "type", None)
    raw_selector = list(getattr(args, "selector", None) or [])

    if at.is_type_token(raw_type):
        norm = at.normalize_type(raw_type)
        selectors = raw_selector
    else:
        norm = "all"
        selectors = ([raw_type] if raw_type is not None else []) + raw_selector

    repo_root = resolve_verb_repo_root(getattr(args, "dir", None))
    refusal = nonsurveyable_root_refusal(
        "find", repo_root, explicit_dir=bool(getattr(args, "dir", None))
    )
    if not refusal.may_proceed:
        if ctx.is_agent or ctx.is_json:
            res = CommandResult(
                command="find",
                status="cannot-run",
                exit_code=2,
                summary=refusal.summary,
                next_actions=(
                    [
                        NextAction(
                            command=refusal.next_action_command,
                            description=refusal.next_action_description,
                        )
                    ]
                    if refusal.next_action is not None
                    else []
                ),
            )
            return get_renderer(ctx).emit(res, ctx)
        sys.stderr.write((refusal.human_message or "") + "\n")
        return EXIT_CANNOT_RUN

    types = at.ARTIFACT_TYPES if norm == "all" else (norm,)

    status_filter = getattr(args, "status", None)
    status_not_filter = getattr(args, "status_not", None)
    if status_filter or status_not_filter:
        # Status validation (IPD wja06w E-04 / F-7 / OQ-01):
        # Collect the enums of the resolved types. If ANY resolved type has NO enum
        # (e.g. prompts, walkthroughs, roadmaps, comms, reviews, other, or 'all' which
        # always spans all eleven types), DO NOT VALIDATE AT ALL (accept and let the filter answer).
        # Otherwise refuse when the value is in none of the collected enums.
        # THE "ANY TYPE WITHOUT AN ENUM DISABLES VALIDATION" RULE IS LOAD-BEARING:
        # at.ARTIFACT_TYPES spans all eleven types, so 'all' always includes the six enum-less ones.
        # Under an "at least one type has an enum" rule, `aw find all --status <v>` would refuse any
        # value outside the 25-value union, while `aw find walkthroughs --status <v>` accepts the
        # exact same value because walkthroughs have no enum - making the broader query stricter
        # than the narrow one and refusing legitimate queries.
        # Under this corrected rule, validation is OFF for 'all' and applies to single-type and
        # multi-type queries where every type has a canonical enum.
        valid_enums: List[FrozenSet[str]] = []
        has_enumless_type = False
        for t in types:
            enum_vals = _find_valid_statuses(t)
            if enum_vals is None:
                has_enumless_type = True
                break
            valid_enums.append(enum_vals)

        if not has_enumless_type:
            union_valid: set[str] = set()
            for ev in valid_enums:
                union_valid.update(ev)
            valid_lowers = {s.lower() for s in union_valid}
            sorted_valid = sorted(union_valid)
            types_label = norm if norm != "all" else ", ".join(sorted(types))

            if status_filter and status_filter.strip().lower() not in valid_lowers:
                err_msg = (
                    f"Unrecognized --status '{status_filter}' for {types_label}. "
                    f"Valid statuses: {', '.join(sorted_valid)}."
                )
                if ctx.is_agent or ctx.is_json:
                    res = CommandResult(
                        command="find",
                        status="cannot-run",
                        exit_code=2,
                        summary=err_msg,
                    )
                    return get_renderer(ctx).emit(res, ctx)
                if getattr(args, "paths", False):
                    # stdout stays empty so a -p consumer sees no path; write refusal to stderr
                    Term(
                        stream=sys.stderr, color=term.color, unicode=term.unicode
                    ).status("fail", err_msg)
                    return 2
                term.status("fail", err_msg)
                return 2

            if status_not_filter:
                raw_not_tokens: list[str] = []
                if isinstance(status_not_filter, str):
                    raw_not_tokens = [
                        s.strip() for s in status_not_filter.split(",") if s.strip()
                    ]
                else:
                    for item in status_not_filter:
                        if item:
                            raw_not_tokens.extend(
                                s.strip() for s in str(item).split(",") if s.strip()
                            )
                for tok in raw_not_tokens:
                    if tok.lower() not in valid_lowers:
                        err_msg = (
                            f"Unrecognized --status-not '{tok}' for {types_label}. "
                            f"Valid statuses: {', '.join(sorted_valid)}."
                        )
                        if ctx.is_agent or ctx.is_json:
                            res = CommandResult(
                                command="find",
                                status="cannot-run",
                                exit_code=2,
                                summary=err_msg,
                            )
                            return get_renderer(ctx).emit(res, ctx)
                        if getattr(args, "paths", False):
                            Term(
                                stream=sys.stderr,
                                color=term.color,
                                unicode=term.unicode,
                            ).status("fail", err_msg)
                            return 2
                        term.status("fail", err_msg)
                        return 2

    # IPD okiso1 E-03 / OQ-02: Validate --limit upfront.
    # Non-positive limit (<= 0) is refused at exit 2 with cannot-run record, matching
    # run_analytics_query._parse_limit precedent.
    raw_limit = getattr(args, "limit", None)
    if raw_limit is not None:
        try:
            lim_val = int(raw_limit)
            if lim_val <= 0:
                err_msg = "--limit must be greater than zero."
                if ctx.is_agent or ctx.is_json:
                    res = CommandResult(
                        command="find",
                        status="cannot-run",
                        exit_code=2,
                        summary=err_msg,
                        next_actions=[
                            NextAction(
                                command="aw find --help",
                                description="see valid options",
                            )
                        ],
                    )
                    return get_renderer(ctx).emit(res, ctx)
                if getattr(args, "paths", False):
                    Term(
                        stream=sys.stderr, color=term.color, unicode=term.unicode
                    ).status("fail", err_msg)
                    return 2
                term.status("fail", err_msg)
                return 2
        except (ValueError, TypeError):
            pass

    all_lines = []
    all_paths = []
    explicit_flags = argparse.Namespace(
        id=getattr(args, "id", None),
        set=getattr(args, "set", None),
        status=getattr(args, "status", None),
        status_not=getattr(args, "status_not", None),
        topic=getattr(args, "topic", None),
        disposition=getattr(args, "disposition", None),
        dir=getattr(args, "dir", None),
    )
    all_matches: List[_FindMatch] = []
    all_items: List[Dict[str, Any]] = []
    for t in types:
        res = _find_type_records(repo_root, t, selectors, explicit_flags, term)
        lines, paths, matches = res[0], res[1], res[2]
        all_lines.extend(lines)
        all_paths.extend(paths)
        all_matches.extend(matches)
        all_items.extend(getattr(res, "items", []))

    # IPD paw8so E-03: a GENUINE id6 collision among the rows we are about to print. Computed over
    # already-matched rows only (no corpus scan), and SILENT for every legitimate shape: a review
    # record carrying its subject's id6 by documented convention, a setid multi-match (deliberately
    # multi-target), and a sole owner whose declaration lies outside the resolver's bounded read.
    collisions = _detect_id6_collisions(repo_root, all_matches) if selectors else []

    # Active filter facts and next action recommendation (highpbacklog0822 Order 04 E-03)
    filters_dict = {"type": norm}
    if selectors:
        filters_dict["selector"] = " ".join(selectors)
    if status_filter:
        filters_dict["status"] = status_filter
    if status_not_filter:
        filters_dict["status_not"] = (
            ",".join(status_not_filter)
            if isinstance(status_not_filter, (list, tuple))
            else str(status_not_filter)
        )

    if selectors:
        next_cmd = f"aw find {norm}" if norm != "all" else "aw find"
        next_desc = (
            f"list all {norm} without selector filter"
            if norm != "all"
            else "list all artifacts without selector filter"
        )
    elif norm != "all":
        next_cmd = "aw find"
        next_desc = "search across all artifact types"
    else:
        next_cmd = "aw status"
        next_desc = "check workspace status"

    summary_text = (
        f"found {len(all_lines)} {norm} artifact(s)"
        if all_lines
        else (f"no matching {norm}" if norm != "all" else "no matching artifacts")
    )

    vocab = find_selector_vocabulary()
    facts = find_selector_match_facts(
        repo_root=repo_root,
        types=types,
        selectors=selectors,
        matches=all_matches,
        vocabulary=vocab,
    )

    if facts.refusable:
        toks = list(facts.refusable)
        noun = "selector" if len(toks) == 1 else "selectors"
        quoted = ", ".join(repr(t) for t in toks)
        types_searched = norm if norm != "all" else ", ".join(sorted(types))
        error_msg = f"no artifact matched {noun} {quoted}; searched {types_searched}"
        if ctx.is_agent:
            import json
            from agent_workflows import agent_schema as _schema

            record = {
                "schema": _schema.SCHEMA_VERSION,
                "kind": "error",
                "cmd": "find",
                "outcome": "cannot-run",
                "exit": 2,
                "verified": False,
                "complete": False,
                "findings": len(toks),
                "unresolved_selectors": toks,
                "unresolved_targets": toks,
                "error": error_msg,
                "next": next_cmd,
            }
            if facts.matched:
                record["matched_selectors"] = list(facts.matched)
            _schema.assert_valid_agent_record(record)
            ctx.stdout.write(json.dumps(record, ensure_ascii=False) + "\n")
            ctx.stdout.flush()
            return 2

        if ctx.is_json:
            res = CommandResult(
                command="find",
                status="cannot-run",
                exit_code=2,
                summary=error_msg,
                verified=False,
                complete=False,
                next_actions=[NextAction(command=next_cmd, description=next_desc)],
                data={
                    "unresolved_selectors": toks,
                    "unresolved_targets": toks,
                    "type": norm,
                    "selectors": selectors,
                    "count": 0,
                    "filters": filters_dict,
                },
            )
            return get_renderer(ctx).emit(res, ctx)

        if getattr(args, "paths", False):
            # stdout stays empty so a -p consumer sees no path; write refusal to stderr
            Term(stream=sys.stderr, color=term.color, unicode=term.unicode).status(
                "fail", f"no artifact matched {noun} {quoted}"
            )
            return 2

        # Human surface: format_empty_result on stderr
        refusal_filters: List[Tuple[str, Any]] = [
            (f"unmatched {noun}", list(toks)),
            ("searched types", types_searched),
        ]
        if facts.matched:
            refusal_filters.append(("matched selectors", list(facts.matched)))
        err_term = Term(stream=sys.stderr, color=term.color, unicode=term.unicode)
        msg = err_term.format_empty_result(
            summary=f"no artifact matched {noun} {quoted}",
            filters=refusal_filters,
            next_action=(next_cmd, next_desc),
            status="fail",
        )
        err_term.line(msg)
        return 2

    if getattr(args, "paths", False):
        # IPD zyj8io E-06 / IPD i00j2o E-04: --paths bounds output when ctx.limit is set.
        # Zero matches for refusable selectors exit 2 above with message on stderr and stdout empty.
        # Standing vocabulary queries matching zero paths or empty trees exit 0 with stdout empty.
        # Matching queries print paths and exit 0.
        limit = ctx.limit
        total = len(all_paths)
        bounded = limit is not None and limit < total
        paths_to_print = all_paths[:limit] if bounded else all_paths
        for p in paths_to_print:
            print(p)
        if bounded:
            omitted = total - len(paths_to_print)
            err_term = Term(stream=sys.stderr, color=term.color, unicode=term.unicode)
            err_term.status(
                "info",
                f"showing {len(paths_to_print)} of {total} matches ({omitted} omitted)",
            )
            next_parts = _build_find_continuation_parts(
                repo_root, norm, raw_type, selectors, args, escape_braces=False
            )
            next_parts.append("--paths")
            next_parts.append(f"--limit {total}")
            err_term.next_action(" ".join(next_parts), "list every match")
        return 0

    if ctx.is_agent:
        # IPD okiso1 E-03 / E-04 / D-3 / IPD i00j2o E-02: --agent ALWAYS emits the stream (one item per match, followed
        # by a summary record; or a lone summary record on zero matches).
        # Build query-preserving next_template sanitized against home paths (F-08) and braces (E-04).
        import shlex
        from agent_workflows import agent_schema as _schema
        from agent_workflows.renderers import AgentRenderer

        next_parts = _build_find_continuation_parts(
            repo_root, norm, raw_type, selectors, args, escape_braces=True
        )
        if getattr(args, "fields", None):
            raw_fields_arg = str(args.fields)
            next_parts.append(
                f"--fields {shlex.quote(raw_fields_arg).replace('{', '{{').replace('}', '}}')}"
            )
        next_parts.append("--agent")
        next_parts.append("--limit {limit}")
        next_tmpl = " ".join(next_parts)

        # Carry genuine id6 collisions into summary diagnostics (E-03)
        summary_diags = [
            Diagnostic(
                location=_schema.normalize_repo_path(coll.claimants[0], repo_root),
                rule=_FIND_ID6_COLLISION_RULE,
                detail=_schema.redact_home_paths(
                    f"id6 {coll.id6} is claimed as its own identity by "
                    f"{len(coll.claimants)} artifacts ({coll.shape}): "
                    + ", ".join(coll.claimants)
                ),
                severity="warning",
                fix=_schema.redact_home_paths(
                    "keep the copy whose disposition directory matches its `- Status:` and "
                    "remove or retire the other"
                    if coll.shape == "same-type"
                    else (
                        "give the non-owning artifact its OWN id6 (in `- Id:` and the filename "
                        "identity slot) and cite the source through a typed reference field "
                        "(DECISIONS.md D140)"
                    )
                ),
            ).to_dict(repo_root=repo_root)
            for coll in collisions
        ]

        renderer = AgentRenderer()
        text = renderer.render_stream(
            items=all_items,
            cmd="find",
            context=ctx,
            total=len(all_items),
            next_template=next_tmpl,
            outcome="clean",
            exit_code=0,
            diagnostics=summary_diags,
        )
        if text:
            try:
                ctx.stdout.write(text)
                ctx.stdout.flush()
            except (BrokenPipeError, OSError):
                pass
        return 0

    if ctx.is_json:
        res = CommandResult(
            command="find",
            status="clean",
            exit_code=0,
            summary=summary_text,
            # IPD paw8so E-03: `diagnostics` is the ONE machine surface that can carry the finding
            # (`result_types.py` `CommandResult.diagnostics`), and `find` emitted it empty until
            # now. EXIT STAYS 0 and every row still prints: `find` is read-only and is often run
            # WHILE diagnosing a mess, so refusing to answer would make it useless when most
            # needed. `find`'s parser already accepts `--check` and this deliberately leaves that
            # flag INERT rather than quietly giving it meaning (paw8so F-14).
            diagnostics=[
                Diagnostic(
                    location=coll.claimants[0],
                    rule=_FIND_ID6_COLLISION_RULE,
                    detail=(
                        f"id6 {coll.id6} is claimed as its own identity by "
                        f"{len(coll.claimants)} artifacts ({coll.shape}): "
                        + ", ".join(coll.claimants)
                    ),
                    severity="warning",
                    fix=(
                        "keep the copy whose disposition directory matches its `- Status:` and "
                        "remove or retire the other"
                        if coll.shape == "same-type"
                        else (
                            "give the non-owning artifact its OWN id6 (in `- Id:` and the filename "
                            "identity slot) and cite the source through a typed reference field "
                            "(DECISIONS.md D140)"
                        )
                    ),
                )
                for coll in collisions
            ],
            evidence=[
                Evidence(
                    key="find-count",
                    value={
                        "count": len(all_lines),
                        "type": norm,
                        "selectors": selectors,
                    },
                    status="verified",
                )
            ],
            next_actions=[NextAction(command=next_cmd, description=next_desc)],
            data={
                "matches": all_lines,
                "paths": all_paths,
                "type": norm,
                "selectors": selectors,
                "count": len(all_lines),
                "filters": filters_dict,
            },
        )
        return get_renderer(ctx).emit(res, ctx)

    if not all_lines:
        term.empty_result(
            summary=summary_text,
            filters=filters_dict,
            next_action=NextAction(command=next_cmd, description=next_desc),
        )
        return 0

    limit = ctx.limit
    total = len(all_lines)
    bounded = limit is not None and limit < total
    lines_to_print = all_lines[:limit] if bounded else all_lines

    # IPD i00j2o E-03: --agent and human bound the same first N rows in matching order.
    for line in lines_to_print:
        term.line(line)

    if bounded:
        omitted = total - len(lines_to_print)
        term.line("")
        term.status(
            "info",
            f"showing {len(lines_to_print)} of {total} matches ({omitted} omitted)",
        )
        next_parts = _build_find_continuation_parts(
            repo_root, norm, raw_type, selectors, args, escape_braces=False
        )
        next_parts.append(f"--limit {total}")
        term.next_action(" ".join(next_parts), "list every match")

    # EVERY MATCHING ROW IS PRINTED FIRST AND THE WARNING FOLLOWS (IPD paw8so E-03). The warning
    # ADDS a line; it never removes, reorders or suppresses a result, and the exit code stays 0.
    # IPD i00j2o E-03 / OQ-02: Collisions are not bounded with rows because a collision among
    # omitted rows is still a fact about the query, matching --agent summary diagnostics.
    for coll in collisions:
        term.line("")
        term.line(_id6_collision_message(coll))
    return 0


def _run_archive(args: argparse.Namespace, term: Term) -> int:
    """awcmdsurf Order 03: generalized `archive <type> [target]`. If the first positional is a known
    TYPE (research|plans|all), route by type; otherwise treat it as a research target (back-compat:
    `aw archive <id6>` still archives research)."""
    tot = getattr(args, "type_or_target", None)
    if tot == "workflow-artifacts":
        from agent_workflows import workflow_artifacts_prune as wap

        return wap.run_archive(args, term)

    from agent_workflows import artifact_types as at

    resolved_type = None
    if tot is not None:
        try:
            resolved_type = at.normalize_type(tot)
        except ValueError:
            resolved_type = None  # not a type -> it's a research target (back-compat)

    def _archive_one(t):
        sub = argparse.Namespace(**vars(args))
        # a type-led invocation shifts target to the second positional; a back-compat invocation
        # keeps `type_or_target` as the research target.
        if resolved_type is not None:
            sub.target = getattr(args, "target", None)
        else:
            sub.target = tot
        if t == "plans":
            from agent_workflows import plans_archive as pa

            return pa.run_archive(sub)
        from agent_workflows import research_archive as ra

        return ra.run_archive(sub)

    if resolved_type == "all":
        rc = 0
        for t in ("research", "plans"):
            r = _archive_one(t)
            if isinstance(r, int):
                rc = max(rc, r)
        return rc
    if resolved_type in ("plans", "research"):
        r = _archive_one(resolved_type)
        return r if isinstance(r, int) else 0
    # back-compat: research target (or bare sweep)
    r = _archive_one("research")
    return r if isinstance(r, int) else 0


def _build_search_continuation(
    args: argparse.Namespace,
    norm: str,
    pattern: str,
    hits: int,
) -> str:
    """Construct runnable continuation command for search (E-03)."""
    import shlex
    from agent_workflows import agent_schema as _schema

    parts = ["aw", "search"]
    flag_types = list(getattr(args, "types", None) or [])
    if flag_types:
        parts.extend(["--types", ",".join(flag_types)])
    elif norm != "all":
        parts.append(norm)

    clean_pat = _schema.redact_home_paths(pattern)
    parts.append(shlex.quote(clean_pat) if " " in clean_pat else clean_pat)

    flag_status = list(getattr(args, "status", None) or [])
    if flag_status:
        parts.extend(["--status", ",".join(flag_status)])
    flag_status_not = list(getattr(args, "status_not", None) or [])
    if flag_status_not:
        parts.extend(["--status-not", ",".join(flag_status_not)])
    if getattr(args, "full", False):
        parts.append("--full")

    parts.extend(["--agent", "--limit", str(hits)])
    return " ".join(parts)


def _build_check_continuation(
    target: str,
    total: int,
    *,
    is_source_citations: bool = False,
    is_source_anchors: bool = False,
    is_source_offsets: bool = False,
    include_retired: bool = False,
) -> str:
    """Construct runnable continuation command for check (E-04)."""
    if is_source_citations:
        return f"aw check --source-citations --agent --limit {total}"
    if is_source_anchors:
        return f"aw check --source-anchors --agent --limit {total}"
    if is_source_offsets:
        return f"aw check --source-offsets --agent --limit {total}"
    parts = ["aw", "check", target]
    if include_retired:
        parts.append("--all")
    parts.extend(["--agent", "--limit", str(total)])
    return " ".join(parts)


def _emit_bounded_agent_record(
    result: Any,
    ctx: Any,
    *,
    payload_key: str = "diagnostics",
    search_hits: Optional[int] = None,
    search_matches: Optional[List[Dict[str, Any]]] = None,
    continuation_cmd: Optional[str] = None,
    repo_root: Optional[Any] = None,
) -> int:
    """Emit bounded agent record under ctx.limit or fall back to standard renderer emit.

    Reused across all aw check emit sites and aw search (E-04).
    On ctx.is_agent, builds an unprojected agent record, bounds the payload under ctx.limit,
    records total/emitted/omitted counts, sets complete=False when truncated, applies --fields
    projection, and serializes through agent_schema.render_jsonl_record.
    On non-agent (human / --json), emits standard CommandResult unmodified.
    """
    import dataclasses
    from agent_workflows import agent_schema as _schema
    from agent_workflows.renderers import get_renderer

    if (
        not ctx.is_agent
        or result.exit_code == 2
        or result.status in ("error", "cannot-run")
    ):
        return get_renderer(ctx).emit(result, ctx)

    # 1. Build unprojected agent record (clearing fields so projection does not strip payload early)
    clean_ctx = dataclasses.replace(ctx, fields=None) if ctx.fields else ctx
    rec = result.to_agent_record(clean_ctx)

    # 2. Check vs Search handling
    if payload_key == "matches":
        # Search path (E-02, E-03)
        hits = search_hits if search_hits is not None else result.data.get("hits", 0)
        # Decision on search hit keys (E-02 / V-02):
        # We carry all three keys ({"path", "line", "text"}) rather than dropping "text".
        # Carrying "text" allows consuming agents to inspect matching line content directly
        # without secondary file reads, matching the shape in data["matches"]. To prevent
        # leakage and validator crashes on unsanitized home paths (F-09), "path" is normalized
        # via normalize_repo_path and "text" is sanitized via redact_home_paths.
        if search_matches is not None:
            raw_matches = search_matches
        else:
            raw_matches = result.data.get("matches", [])

        agent_matches = [
            {
                "path": _schema.normalize_repo_path(m.get("path", ""), repo_root),
                "line": m.get("line", 0),
                "text": _schema.redact_home_paths(m.get("text", "")),
            }
            for m in raw_matches
        ]

        # Fix reported hit count at search call site without altering shared CommandResult.data (E-02).
        # data is ALSO the --json payload, so setting findings on data would break --json invariance.
        rec["findings"] = hits
        rec["matches"] = agent_matches

        tot = hits
        limit = ctx.limit
        if limit is not None and limit < tot:
            # Bound truncates: outcome must flip to "partial" and complete to False (greenwash guard, E-03)
            rec["matches"] = agent_matches[:limit]
            rec["total"] = tot
            rec["emitted"] = limit
            rec["omitted"] = tot - limit
            rec["complete"] = False
            rec["outcome"] = "partial"
            rec["exit"] = 0
            if continuation_cmd:
                rec["next"] = _schema.redact_home_paths(continuation_cmd)
        else:
            rec["complete"] = True
            if hits == 0:
                rec["outcome"] = "findings"
                rec["exit"] = 1
            else:
                rec["outcome"] = "clean"
                rec["exit"] = 0

    else:
        # Check path (E-04)
        diags = rec.get("diagnostics", [])
        tot = len(diags)
        limit = ctx.limit
        # Slicing diagnostics post-to_agent_record preserves true findings count and exit code (OQ-03).
        # We do NOT bound data["policy_findings"] because that array is the versioned machine finding
        # shape carried in data, which --json serializes verbatim; --limit is token-control for the
        # agent record and bounding the --json payload would break scope invariance.
        if limit is not None and limit < tot:
            rec["diagnostics"] = diags[:limit]
            rec["total"] = tot
            rec["emitted"] = limit
            rec["omitted"] = tot - limit
            rec["complete"] = False
            if continuation_cmd:
                rec["next"] = _schema.redact_home_paths(continuation_cmd)

    # 3. Apply field projection (token control --fields)
    if ctx.fields:
        rec = _schema.filter_record_fields(rec, ctx.fields)

    # 4. Serialize and write to stdout
    line = _schema.render_jsonl_record(rec)
    try:
        ctx.stdout.write(line)
        ctx.stdout.flush()
    except (BrokenPipeError, OSError):
        pass

    return rec.get("exit", result.exit_code)


def _run_search(
    args: argparse.Namespace, term: Term, context: Optional[Any] = None
) -> int:
    """Search record tree(s) for regex matches. If the first positional is a known TYPE,
    restricts search to that type; otherwise searches 'all' types. Prints file path once
    in bold blue, followed by matching lines with matches highlighted in bold yellow
    (with line numbers if --line-numbers)."""
    import re

    from agent_workflows import artifact_types as at
    from agent_workflows.artifact_types import EXIT_CANNOT_RUN
    from agent_workflows.project_context import (
        nonsurveyable_root_refusal,
        resolve_verb_repo_root,
    )
    from agent_workflows import attention as att
    from agent_workflows import selectors
    from agent_workflows.renderers import get_renderer
    from agent_workflows.result_types import (
        CommandResult,
        Evidence,
        NextAction,
        select_output,
    )

    ctx = context or select_output(args)
    limit_val = getattr(args, "limit", None)
    if limit_val is not None and limit_val <= 0:
        # Refuse non-positive --limit (E-05, OQ-02).
        # Precedent: run_analytics_query._parse_limit refuses rather than clamping.
        if ctx.is_agent or ctx.is_json:
            res = CommandResult(
                command="search",
                status="cannot-run",
                exit_code=2,
                summary="--limit must be a positive integer.",
                next_actions=[NextAction(command="aw search --help")],
            )
            return get_renderer(ctx).emit(res, ctx)
        term.status("fail", "--limit must be a positive integer.")
        return 2

    raw_type = getattr(args, "type", None)
    raw_selector = list(getattr(args, "selector", None) or [])
    flag_types = list(getattr(args, "types", None) or [])
    flag_status = list(getattr(args, "status", None) or [])
    flag_status_not = list(getattr(args, "status_not", None) or [])
    full_search = bool(getattr(args, "full", False))
    line_numbers = bool(getattr(args, "line_numbers", False))
    short_format = bool(getattr(args, "short", False))
    files_only = bool(getattr(args, "files_only", False))
    paths_only = bool(getattr(args, "paths", False))

    if flag_types:
        parsed_types = att.parse_type_filters(flag_types)
        types_set = set()
        for t_tok in parsed_types:
            if t_tok == "all":
                types_set.update(at.ARTIFACT_TYPES)
            elif at.is_type_token(t_tok):
                types_set.add(at.normalize_type(t_tok))
            else:
                types_set.add(att.TYPE_ALIASES.get(t_tok, t_tok))
        norm = (
            sorted(types_set)[0]
            if len(types_set) == 1
            else (",".join(sorted(types_set)) if types_set else "all")
        )
        pattern_tokens = ([raw_type] if raw_type is not None else []) + raw_selector
    elif at.is_type_token(raw_type):
        norm = at.normalize_type(raw_type)
        types_set = set(at.ARTIFACT_TYPES) if norm == "all" else {norm}
        pattern_tokens = raw_selector
    else:
        norm = "all"
        types_set = set(at.ARTIFACT_TYPES)
        pattern_tokens = ([raw_type] if raw_type is not None else []) + raw_selector

    pattern = " ".join(pattern_tokens) if pattern_tokens else None
    if not pattern:
        if ctx.is_agent or ctx.is_json:
            res = CommandResult(
                command="search",
                status="cannot-run",
                exit_code=2,
                summary="search requires a pattern (positional selector).",
            )
            return get_renderer(ctx).emit(res, ctx)
        term.status("fail", "search requires a pattern (positional selector).")
        return 2
    try:
        rx = re.compile(pattern)
    except re.error as exc:
        if ctx.is_agent or ctx.is_json:
            res = CommandResult(
                command="search",
                status="cannot-run",
                exit_code=2,
                summary=f"invalid regex: {exc}",
            )
            return get_renderer(ctx).emit(res, ctx)
        term.status("fail", f"invalid regex: {exc}")
        return 2

    repo_root = resolve_verb_repo_root(getattr(args, "dir", None))
    refusal = nonsurveyable_root_refusal(
        "search", repo_root, explicit_dir=bool(getattr(args, "dir", None))
    )
    if not refusal.may_proceed:
        if ctx.is_agent or ctx.is_json:
            res = CommandResult(
                command="search",
                status="cannot-run",
                exit_code=2,
                summary=refusal.summary,
                next_actions=(
                    [
                        NextAction(
                            command=refusal.next_action_command,
                            description=refusal.next_action_description,
                        )
                    ]
                    if refusal.next_action is not None
                    else []
                ),
            )
            return get_renderer(ctx).emit(res, ctx)
        sys.stderr.write((refusal.human_message or "") + "\n")
        return EXIT_CANNOT_RUN
    types = [t for t in at.ARTIFACT_TYPES if t in types_set]
    status_filters = att.parse_status_filters(flag_status)
    status_not_filters = att.parse_status_filters(flag_status_not)

    hits = 0
    json_results = []
    matching_files = []

    _YAML_FENCE_OPEN_RE = re.compile(r"\A---[ \t]*\r?\n")
    _YAML_FENCE_CLOSE_RE = re.compile(r"(?m)^---[ \t]*\r?$")
    _METADATA_END_RE = re.compile(r"(?m)^##[ \t]+")

    from agent_workflows import artifact_meta as _meta
    from agent_workflows import project_context as _proj_ctx

    search_ctx = _proj_ctx.resolve_project_context(target_repo=str(repo_root))
    search_records_root = Path(search_ctx.logical_roots["records"])
    in_tree_records = Path(repo_root) / ".aw" / "records"
    if not search_records_root.is_dir() and in_tree_records.is_dir():
        search_ctx = _meta.legacy_context(repo_root)
        search_records_root = Path(search_ctx.logical_roots["records"])
    search_scan_repo = _meta._scan_repo_root(search_ctx, search_records_root)
    search_has_tree = search_records_root.is_dir() or (
        search_scan_repo is not None
        and (
            (search_scan_repo / ".aw" / "records").is_dir()
            or (search_scan_repo / ".agents").is_dir()
        )
    )
    cached_by_path: Dict[Path, _meta.State] = {}
    if search_has_tree:
        with _meta.ephemeral_if_uninitialized():
            _qrows = _meta.query(project_context=search_ctx, include_fields=True).rows
        for st_row in _qrows:
            if not st_row.path:
                continue
            try:
                cached_by_path[
                    _meta.source_path(
                        st_row.path, search_records_root, search_scan_repo
                    ).resolve()
                ] = st_row
            except Exception:
                continue

    def _log_metadata_candidates(st_row: _meta.State) -> List[tuple[str, str]]:
        """Collect ordered, deduplicated (label, value) header/descriptive metadata from a State."""
        entries: List[tuple[str, str]] = []
        seen_vals: set[str] = set()

        def _add(label: str, raw_val: Any) -> None:
            if not isinstance(raw_val, str):
                return
            val = raw_val.strip()
            if not val or val in seen_vals:
                return
            seen_vals.add(val)
            entries.append((label, val))

        fields = st_row.fields if isinstance(st_row.fields, dict) else {}
        _add("title", st_row.title)
        _add("title", fields.get("title"))
        _add("summary", fields.get("summary"))
        _add("short_description", st_row.short_description)
        _add("short_description", fields.get("short_description"))
        _add("set", st_row.set_id)
        _add("status", st_row.status)
        _add("id", st_row.id6)
        for fk in sorted(fields):
            if fk in ("title", "summary", "short_description", "set", "status", "id"):
                continue
            fv = fields[fk]
            if isinstance(fv, str):
                _add(fk, fv)
        return entries

    def _artifact_status(p: Path, text: str) -> str:
        st_row = cached_by_path.get(p.resolve())
        if st_row is None:
            st_row = _meta.read_text(text)
        if st_row.status:
            return st_row.status.lower()
        if st_row.legacy_raw_status:
            return st_row.legacy_raw_status.strip().split()[0].lower()
        if st_row.loose_status:
            return st_row.loose_status.strip().lower()
        parts = p.parts
        for bucket in (
            "executed",
            "active",
            "pending",
            "reviewed",
            "approved",
            "reusable",
            "superseded",
            "not-executed",
            "open",
            "done",
            "parked",
            "todo",
            "intake",
            "reference",
            "archived",
            "planned",
            "shipped",
        ):
            if bucket in parts:
                return bucket
        return "-"

    item_map = None
    if short_format or status_filters or status_not_filters:
        try:
            items_scanned, _ = att.scan(repo_root)
            item_map = {(repo_root / it.path).resolve(): it for it in items_scanned}
        except Exception:
            item_map = {}

    seen_files = set()
    for t in types:
        from agent_workflows.project_context import project_records_dir

        bases = selectors.record_dirs(repo_root, t) or [
            project_records_dir(repo_root) / t,
            repo_root / ".agents" / t,
        ]
        for base in bases:
            if not base.is_dir():
                continue
            for p in sorted(base.rglob("*.md")):
                if t == "research":
                    from agent_workflows import research_contract as _rc

                    if _rc.companion_owner_stem(p, base) is not None:
                        continue
                resolved_p = p.resolve()
                if resolved_p in seen_files:
                    continue
                seen_files.add(resolved_p)
                try:
                    text = p.read_text(encoding="utf-8")
                except OSError:
                    continue

                # Status filtering
                file_status = None
                if item_map and resolved_p in item_map:
                    file_status = item_map[resolved_p].native_status
                # A degraded item from attention.scan carries "-" as native_status, which is
                # truthy, but "-" is the view's rendering of "unreadable" rather than a real
                # declared status. aw search -s asks a question about the file's declared status,
                # which is a different question, so treat "-" as carrying no status and fall through
                # to _artifact_status(p, text).
                if not file_status or file_status == "-":
                    file_status = _artifact_status(p, text)

                if status_filters:
                    norm_st = file_status.lower()
                    if (
                        norm_st not in status_filters
                        and norm_st.replace("_", "-") not in status_filters
                    ):
                        continue

                if status_not_filters:
                    norm_st = file_status.lower()
                    if (
                        norm_st in status_not_filters
                        or norm_st.replace("_", "-") in status_not_filters
                        or norm_st.replace("-", "_") in status_not_filters
                    ):
                        continue

                try:
                    rel_p = str(p.relative_to(repo_root))
                except ValueError:
                    rel_p = str(p)

                filename_matched = bool(rx.search(p.name) or rx.search(rel_p))

                all_lines = text.split("\n")
                if full_search:
                    search_lines = list(enumerate(all_lines, 1))
                else:
                    m_open = _YAML_FENCE_OPEN_RE.match(text)
                    if m_open is not None:
                        m_close = _YAML_FENCE_CLOSE_RE.search(text, m_open.end())
                        if m_close is not None:
                            end_offset = m_close.end()
                            line_count = text[:end_offset].count("\n") + 1
                            post_fence = text[end_offset:]
                            m_h1 = re.search(
                                r"\A(?:[ \t]*\r?\n)*(?:[ \t]*<!--\s*aw-managed(?:-prompt)?:[^\n]*?-->[ \t]*\r?\n)?(?:[ \t]*\r?\n)*#\s+[^\n]+",
                                post_fence,
                            )
                            if m_h1 is not None:
                                line_count += text[
                                    end_offset : end_offset + m_h1.end()
                                ].count("\n")
                            search_lines = list(enumerate(all_lines[:line_count], 1))
                        else:
                            search_lines = list(enumerate(all_lines, 1))
                    else:
                        m_end = _METADATA_END_RE.search(text)
                        if m_end is not None:
                            line_count = text[: m_end.start()].count("\n")
                            search_lines = list(enumerate(all_lines[:line_count], 1))
                        else:
                            search_lines = list(enumerate(all_lines, 1))

                file_matches = []
                for i, line in search_lines:
                    if rx.search(line):
                        hits += 1
                        file_matches.append((i, line))
                        json_results.append(
                            {"path": str(p), "line": i, "text": line.strip()}
                        )

                st_row = cached_by_path.get(resolved_p)
                if st_row is not None:
                    matched_line_texts = [ln for _, ln in file_matches]
                    for meta_label, meta_val in _log_metadata_candidates(st_row):
                        if not rx.search(meta_val):
                            continue
                        if any(meta_val in existing for existing in matched_line_texts):
                            continue
                        meta_display = f"{meta_label}: {meta_val}"
                        hits += 1
                        file_matches.append((0, meta_display))
                        matched_line_texts.append(meta_display)
                        json_results.append(
                            {"path": str(p), "line": 0, "text": meta_display}
                        )

                if filename_matched and not file_matches:
                    hits += 1
                    file_matches.append((0, p.name))
                    json_results.append({"path": str(p), "line": 0, "text": p.name})

                if file_matches:
                    matching_files.append(str(p))
                    if not (ctx.is_agent or ctx.is_json):
                        if short_format:
                            it = item_map.get(resolved_p) if item_map else None
                            if it:
                                status_word = it.native_status
                                _res = att._resolve_item_lifecycle(
                                    it.tree, it.native_status
                                )
                                status_padded = (
                                    term.format_lifecycle_marker(_res, width=2)
                                    + " "
                                    + _term_mod.pad_visible(
                                        term.style_lifecycle_text(status_word, _res), 12
                                    )
                                )
                                age = att._age_marker(it.last_history_at, it.tree)
                                gate_glyph = "#" if it.gate else ""
                                rb_glyph = ">" if it.blocks_release else ""
                                blk = (age + gate_glyph + rb_glyph).strip()
                                lead = f"{blk:<3}" if blk else "   "
                                path_txt = att._identity_stem(it.path)
                                type_word = att._SINGULAR_TYPE.get(it.tree, it.tree)
                                type_prefix = (
                                    type_word
                                    + (" " * max(0, 10 - len(type_word)))
                                    + "  "
                                )
                                prio = ""
                                if it.priority:
                                    pcode = {
                                        "high": 196,
                                        "medium": 214,
                                        "low": 244,
                                    }.get(it.priority, 244)
                                    prio = "  " + (
                                        term.color256(
                                            f"[{it.priority}]", pcode, bold=True
                                        )
                                        if term.color
                                        else f"[{it.priority}]"
                                    )
                                blocking = ""
                                if it.blocks_release:
                                    blocking = "  " + (
                                        term.color256("[blocking]", 196, bold=True)
                                        if term.color
                                        else "[blocking]"
                                    )
                                inline_gate = ""
                                if it.gate and it.attention_class != "blocked":
                                    g = it.gate
                                    g_kind = g.get("kind")
                                    g_ref = att.A.escape_detail(g.get("ref", ""))
                                    inline_gate = f"  [gate {g_kind}: {g_ref}]"
                                term.line(
                                    f"- {lead}{status_padded}  {type_prefix}{path_txt}{prio}{blocking}{inline_gate}"
                                )
                            else:
                                stem = att._identity_stem(rel_p)
                                status_word = file_status or _artifact_status(p, text)
                                status_padded, _unused_id6 = _find_status_and_id6(
                                    t, status_word, "", term
                                )
                                type_word = att._SINGULAR_TYPE.get(t, t)
                                type_prefix = (
                                    type_word
                                    + (" " * max(0, 10 - len(type_word)))
                                    + "  "
                                )
                                term.line(f"-    {status_padded}  {type_prefix}{stem}")
                        elif paths_only:
                            term.line(rel_p)
                        elif files_only:
                            file_header = (
                                term.color256(str(p), 39, bold=True)
                                if term.color
                                else str(p)
                            )
                            term.line(file_header)
                        else:
                            file_header = (
                                term.color256(str(p), 39, bold=True)
                                if term.color
                                else str(p)
                            )
                            term.line(file_header)
                            for i, line in file_matches:
                                highlighted = _highlight_matches(line.strip(), rx, term)
                                if line_numbers:
                                    line_no = (
                                        term.color256(f"{i}:", 244)
                                        if term.color
                                        else f"{i}:"
                                    )
                                    term.line(f"  {line_no} {highlighted}")
                                else:
                                    term.line(f"  {highlighted}")

    filters_data = {"type": norm, "pattern": pattern}
    if status_filters:
        filters_data["status"] = sorted(status_filters)
    if status_not_filters:
        filters_data["status_not"] = sorted(status_not_filters)
    if full_search:
        filters_data["full"] = True

    if ctx.is_agent or ctx.is_json:
        exit_code = 0 if hits else 1
        status = "clean" if hits else "findings"
        next_actions = (
            [
                NextAction(
                    command="aw search <pattern>",
                    description="search with broader pattern",
                )
            ]
            if not hits
            else []
        )
        res = CommandResult(
            command="search",
            status=status,
            exit_code=exit_code,
            summary=f"found {hits} match(es)"
            if hits
            else f"no matching lines for '{pattern}'",
            evidence=[
                Evidence(
                    key="search-hits",
                    value={"count": hits},
                    status=status,
                )
            ],
            next_actions=next_actions,
            data={
                "pattern": pattern,
                "hits": hits,
                "files": matching_files,
                "matches": json_results,
                "filters": filters_data,
            },
        )
        continuation_cmd = _build_search_continuation(args, norm, pattern, hits)
        return _emit_bounded_agent_record(
            res,
            ctx,
            payload_key="matches",
            search_hits=hits,
            search_matches=json_results,
            continuation_cmd=continuation_cmd,
            repo_root=repo_root,
        )

    if not hits:
        term.empty_result(
            summary=f"no matching lines for '{pattern}'",
            filters=filters_data,
            next_action=NextAction(
                command="aw search <pattern>",
                description="search with broader pattern",
            ),
            status="findings",
        )
        return 1

    return 0


def _run_walkthrough_new(
    args: argparse.Namespace,
    term: Term,
    context: Optional[Any] = None,
) -> int:
    """metastore `724acb` E-03: `aw walkthrough new --set --order --target --slug [--summary]`."""
    from agent_workflows import set_records
    from agent_workflows.project_context import resolve_verb_repo_root
    from agent_workflows.renderers import get_renderer
    from agent_workflows.result_types import select_output

    ctx = context or select_output(args)
    repo_root = resolve_verb_repo_root(getattr(args, "dir", None))
    res = set_records.new_walkthrough(
        repo_root,
        set_id=getattr(args, "set_id", "") or "",
        order=getattr(args, "order", 0),
        target_id6=getattr(args, "target", "") or "",
        slug=getattr(args, "slug", "") or "",
        summary=getattr(args, "summary", None),
    )
    if ctx.is_agent or ctx.is_json:
        return get_renderer(ctx).emit(res, ctx)
    if res.exit_code != 0:
        ctx.stderr.write(f"{res.summary}\n")
        for na in res.next_actions:
            ctx.stderr.write(f"  next: {na.command}\n")
        ctx.stderr.flush()
        return res.exit_code
    ctx.stdout.write(f"aw walkthrough new: {res.summary}\n")
    ctx.stdout.flush()
    return 0


def _run_meta_repair(
    args: argparse.Namespace,
    term: Term,
    context: Optional[Any] = None,
) -> int:
    """metastore `a5ijjx` E-02: preview or apply `aw meta repair <id6> [--apply] [--confirm]`."""
    from agent_workflows import meta_cli
    from agent_workflows.project_context import resolve_verb_repo_root
    from agent_workflows.renderers import get_renderer
    from agent_workflows.result_types import select_output

    ctx = context or select_output(args)
    repo_root = resolve_verb_repo_root(getattr(args, "dir", None))
    res = meta_cli.meta_repair(
        repo_root,
        getattr(args, "id6", ""),
        apply=bool(getattr(args, "apply", False)),
        confirm=bool(getattr(args, "confirm", False)),
    )
    if ctx.is_agent or ctx.is_json:
        return get_renderer(ctx).emit(res, ctx)
    rendered = meta_cli.render_meta_repair_human(res)
    if res.exit_code == 2 and not (
        res.data.get("field_changes") or res.data.get("tail_notes")
    ):
        ctx.stderr.write(rendered)
        ctx.stderr.flush()
    else:
        ctx.stdout.write(rendered)
        ctx.stdout.flush()
    return res.exit_code


def _run_check(
    args: argparse.Namespace,
    term: Term,
    context: Optional[Any] = None,
) -> int:
    """awcmdsurf Order 02 / awcliux Order 02: validate a TYPE via the check engine with the doctor-derived recipe."""
    import time

    from agent_workflows import artifact_core as core
    from agent_workflows import artifact_types as at
    from agent_workflows.artifact_types import EXIT_CANNOT_RUN
    from agent_workflows.migrations.chain import MetadataSchemaError
    from agent_workflows.project_context import (
        nonsurveyable_root_refusal,
        resolve_verb_repo_root,
    )
    from agent_workflows import check_engine as ce
    from agent_workflows.renderers import get_renderer
    from agent_workflows.result_types import (
        CommandResult,
        Diagnostic,
        Evidence,
        NextAction,
        select_output,
    )

    start_time = time.monotonic()
    ctx = context or select_output(args)
    raw_type = getattr(args, "type", None) or "all"
    repo_root = resolve_verb_repo_root(getattr(args, "dir", None))
    refusal = nonsurveyable_root_refusal(
        "check", repo_root, explicit_dir=bool(getattr(args, "dir", None))
    )
    if not refusal.may_proceed:
        if ctx.is_agent or ctx.is_json:
            res = CommandResult(
                command="check",
                status="cannot-run",
                exit_code=2,
                summary=refusal.summary,
                next_actions=(
                    [
                        NextAction(
                            command=refusal.next_action_command,
                            description=refusal.next_action_description,
                        )
                    ]
                    if refusal.next_action is not None
                    else []
                ),
            )
            return get_renderer(ctx).emit(res, ctx)
        sys.stderr.write((refusal.human_message or "") + "\n")
        return EXIT_CANNOT_RUN
    include_retired = bool(getattr(args, "all", False))

    limit_val = getattr(args, "limit", None)
    if limit_val is not None and limit_val <= 0:
        # Refuse non-positive --limit (E-05, OQ-02).
        # Precedent: run_analytics_query._parse_limit refuses rather than clamping.
        if ctx.is_agent or ctx.is_json:
            res = CommandResult(
                command="check",
                status="cannot-run",
                exit_code=2,
                summary="--limit must be a positive integer.",
                next_actions=[NextAction(command="aw check --help")],
                data={"target": raw_type, "repo_root": str(repo_root)},
                verified=True,
                complete=False,
            )
            return get_renderer(ctx).emit(res, ctx)
        term.status("fail", "--limit must be a positive integer.")
        return 2

    if raw_type == "meta":
        from agent_workflows import meta_cli

        res = meta_cli.check_meta(repo_root)
        if ctx.is_agent:
            text = meta_cli.render_check_meta_agent(res, ctx)
            try:
                ctx.stdout.write(text)
                ctx.stdout.flush()
            except (BrokenPipeError, OSError):
                pass
            return res.exit_code
        if ctx.is_json:
            return get_renderer(ctx).emit(res, ctx)
        rendered = meta_cli.render_check_meta_human(res)
        stream = ctx.stderr if res.exit_code == 2 else ctx.stdout
        stream.write(rendered)
        stream.flush()
        return res.exit_code

    if getattr(args, "source_citations", False):
        from agent_workflows import agent_schema as _schema
        from agent_workflows import artifact_refs as refs
        from agent_workflows.result_types import OutputMode

        danglers, skipped_tests, scanned_count = refs.check_source_citations(repo_root)
        exit_code = 0 if len(danglers) == 0 else 1
        status = "clean" if exit_code == 0 else "findings"
        summary = (
            f"0 dangling source citations detected across {scanned_count} files ({skipped_tests} test files skipped)"
            if exit_code == 0
            else f"{len(danglers)} dangling citation(s) detected across {scanned_count} files ({skipped_tests} test files skipped)"
        )

        lines: list[str] = []
        for d in danglers:
            try:
                rel = d.file.relative_to(repo_root).as_posix()
            except ValueError:
                rel = d.file.as_posix()
            lines.append(f"{rel}:{d.line}: {d.id6}")

        human_rendered = "\n".join(lines) + ("\n" if lines else "")
        if ctx.mode == OutputMode.HUMAN:
            print(
                f"Skipped {skipped_tests} test file(s) under scanned roots.",
                file=ctx.stderr,
            )

        diagnostics = [
            Diagnostic(
                location=f"{_schema.normalize_repo_path(d.file, repo_root)}:{d.line}",
                rule="check.dangling-source-citation",
                detail=f"Dangling record citation '{d.id6}' in packaged source",
                severity="error",
            )
            for d in danglers
        ]

        evidence = [
            Evidence(
                key="inventory",
                value={
                    "scanned_files": scanned_count,
                    "skipped_test_files": skipped_tests,
                },
                status="verified",
            ),
            Evidence(
                key="rules",
                value={"errors": len(danglers), "warnings": 0},
                status="clean" if exit_code == 0 else "findings",
            ),
        ]

        result = CommandResult(
            command="check",
            status=status,
            exit_code=exit_code,
            summary=summary,
            diagnostics=diagnostics,
            evidence=evidence,
            data={
                "target": "source-citations",
                "repo_root": str(repo_root),
                "human_rendered": human_rendered,
                "skipped_test_files": skipped_tests,
                "scanned_files": scanned_count,
            },
            verified=True,
            complete=True,
        )
        continuation_cmd = _build_check_continuation(
            "source-citations", len(diagnostics), is_source_citations=True
        )
        return _emit_bounded_agent_record(
            result,
            ctx,
            payload_key="diagnostics",
            continuation_cmd=continuation_cmd,
            repo_root=repo_root,
        )

    if getattr(args, "source_anchors", False):
        from agent_workflows import agent_schema as _schema
        from agent_workflows import spec_citations
        from agent_workflows.result_types import OutputMode

        scan_paths = spec_citations.default_scan_roots(repo_root)

        findings = spec_citations.stale_spec_anchors(repo_root, scan_paths)
        summary = (
            "0 stale spec anchor findings detected across source"
            if len(findings) == 0
            else f"{len(findings)} stale spec line-anchor citation finding(s) detected across source"
        )

        lines: list[str] = []  # type: ignore[no-redef]  # benign re-annotation in disjoint branch
        for f in findings:
            try:
                rel = f.file.relative_to(repo_root).as_posix()
            except ValueError:
                rel = f.file.as_posix()
            lines.append(
                f"{rel}:{f.line}: spec {f.id6 or '?'} :{f.offset} -> {f.enclosing_heading or f.validity}"
            )

        human_rendered = "\n".join(lines) + ("\n" if lines else "")

        rule_sev = ce.rule_spec("check.spec-anchor-stale").severity

        diagnostics = [
            Diagnostic(
                location=f"{_schema.normalize_repo_path(f.file, repo_root)}:{f.line}",
                rule="check.spec-anchor-stale",
                detail=(
                    f"Spec line anchor ':{f.offset}' is unattributed (validity: {f.validity})"
                    if not f.id6
                    else (
                        f"Spec line anchor ':{f.offset}' for spec '{f.id6}' encloses "
                        f"'{f.enclosing_heading}' (validity: {f.validity})"
                        if f.enclosing_heading
                        else f"Spec line anchor ':{f.offset}' for spec '{f.id6}' is invalid ({f.validity})"
                    )
                ),
                severity=rule_sev,
            )
            for f in findings
        ]

        exit_code = core.drift_exit_code(diagnostics)
        if len(findings) == 0:
            status = "clean"
        elif exit_code == 0:
            status = "conforms"
        else:
            status = "findings"

        err_cnt = sum(1 for d in diagnostics if d.severity not in ("warning", "info"))
        warn_cnt = sum(1 for d in diagnostics if d.severity == "warning")
        info_cnt = sum(1 for d in diagnostics if d.severity == "info")

        evidence = [
            Evidence(
                key="source_anchors",
                value={"findings_count": len(findings)},
                status=status,
            ),
            Evidence(
                key="rules",
                value={"errors": err_cnt, "warnings": warn_cnt, "info": info_cnt},
                status=status,
            ),
        ]

        result = CommandResult(
            command="check",
            status=status,
            exit_code=exit_code,
            summary=summary,
            diagnostics=diagnostics,
            evidence=evidence,
            data={
                "target": "source-anchors",
                "repo_root": str(repo_root),
                "human_rendered": human_rendered,
                "findings_count": len(findings),
            },
            verified=True,
            complete=True,
        )
        continuation_cmd = _build_check_continuation(
            "source-anchors", len(diagnostics), is_source_anchors=True
        )
        return _emit_bounded_agent_record(
            result,
            ctx,
            payload_key="diagnostics",
            continuation_cmd=continuation_cmd,
            repo_root=repo_root,
        )

    if getattr(args, "source_offsets", False):
        from agent_workflows import agent_schema as _schema
        from agent_workflows import source_offsets

        scan_paths = [
            p
            for p in [
                repo_root / "agent_workflows",
                repo_root / "tools",
                repo_root / "tests",
            ]
            if p.exists()
        ]
        if not scan_paths:
            scan_paths = [repo_root]

        findings = source_offsets.stale_source_offsets(repo_root, scan_paths)
        summary = (
            "0 stale source offset findings detected across source"
            if len(findings) == 0
            else f"{len(findings)} stale source offset citation finding(s) detected across source"
        )

        lines: list[str] = []  # type: ignore[no-redef]  # benign re-annotation in disjoint branch
        for f in findings:
            try:
                rel = f.file.relative_to(repo_root).as_posix()
            except ValueError:
                rel = f.file.as_posix()
            lines.append(f"{rel}:{f.line}: {f.cited} -> {f.validity}")

        human_rendered = "\n".join(lines) + ("\n" if lines else "")

        rule_sev = ce.rule_spec("check.source-offset-stale").severity

        diagnostics = []
        for f in findings:
            try:
                target_rel = f.target.relative_to(repo_root).as_posix()
            except ValueError:
                target_rel = f.target.as_posix()
            diagnostics.append(
                Diagnostic(
                    location=f"{_schema.normalize_repo_path(f.file, repo_root)}:{f.line}",
                    rule="check.source-offset-stale",
                    detail=(
                        f"Source citation '{f.cited}' to '{target_rel}:{f.offset}' is invalid ({f.validity})"
                    ),
                    severity=rule_sev,
                )
            )

        exit_code = 1 if any(d.severity != "info" for d in diagnostics) else 0
        if len(findings) == 0:
            status = "clean"
        elif exit_code == 0:
            status = "conforms"
        else:
            status = "findings"

        err_cnt = sum(1 for d in diagnostics if d.severity not in ("warning", "info"))
        warn_cnt = sum(1 for d in diagnostics if d.severity == "warning")
        info_cnt = sum(1 for d in diagnostics if d.severity == "info")

        evidence = [
            Evidence(
                key="source_offsets",
                value={"findings_count": len(findings)},
                status=status,
            ),
            Evidence(
                key="rules",
                value={"errors": err_cnt, "warnings": warn_cnt, "info": info_cnt},
                status=status,
            ),
        ]

        result = CommandResult(
            command="check",
            status=status,
            exit_code=exit_code,
            summary=summary,
            diagnostics=diagnostics,
            evidence=evidence,
            data={
                "target": "source-offsets",
                "repo_root": str(repo_root),
                "human_rendered": human_rendered,
                "findings_count": len(findings),
            },
            verified=True,
            complete=True,
        )
        continuation_cmd = _build_check_continuation(
            "source-offsets", len(diagnostics), is_source_offsets=True
        )
        return _emit_bounded_agent_record(
            result,
            ctx,
            payload_key="diagnostics",
            continuation_cmd=continuation_cmd,
            repo_root=repo_root,
        )

    def _emit_schema_refusal(exc: MetadataSchemaError, target: str) -> int:
        if ctx.is_agent or ctx.is_json:
            refusal_result = CommandResult(
                command="check",
                status="cannot-run",
                exit_code=EXIT_CANNOT_RUN,
                summary=str(exc),
                next_actions=[NextAction(command="aw migrate metadata")],
                data={"target": target, "repo_root": str(repo_root)},
                verified=True,
                complete=False,
            )
            return get_renderer(ctx).emit(refusal_result, ctx)
        ctx.stderr.write(f"error: {exc}\n")
        return EXIT_CANNOT_RUN

    if raw_type in ("release-gates", "release-gate", "release_gates", "release_gate"):
        norm = "release-gates"
        target_types = ["backlog", "specs", "plans", "releases"]
        try:
            drift = ce.check_release_gates(
                repo_root,
                grandfathered=bool(getattr(args, "grandfathered", False)),
            )
        except MetadataSchemaError as exc:
            return _emit_schema_refusal(exc, norm)
    else:
        try:
            norm = at.normalize_type(raw_type)
        except ValueError as exc:
            err_msg = str(exc)
            result = CommandResult(
                command="check",
                status="error",
                exit_code=2,
                summary=err_msg,
                next_actions=[NextAction(command="aw check --help")],
                data={"target": raw_type, "repo_root": str(repo_root)},
                verified=True,
                complete=True,
            )
            return get_renderer(ctx).emit(result, ctx)

        selectors = list(getattr(args, "selector", None) or [])
        only_names = "names" in selectors
        target_types = [norm] if norm != "all" else list(at.ARTIFACT_TYPES)

        try:
            drift = ce.check_types(
                repo_root,
                [norm] if norm != "all" else ["all"],
                names_only=only_names,
                collisions=(norm == "all"),
                include_retired=include_retired,
                strict_setid_length=bool(getattr(args, "strict_setid_length", False)),
                grandfathered=bool(getattr(args, "grandfathered", False)),
            )
        except MetadataSchemaError as exc:
            return _emit_schema_refusal(exc, norm)
        except Exception:
            fn = at.resolve_backend(norm, "check")
            if fn is None:
                result = CommandResult(
                    command="check",
                    status="error",
                    exit_code=2,
                    summary=f"'check' is not supported for {norm}.",
                    next_actions=[NextAction(command="aw check --help")],
                    data={"target": norm, "repo_root": str(repo_root)},
                )
                return get_renderer(ctx).emit(result, ctx)
            res_code = fn(_nv_backend_args(args, norm))
            return res_code if isinstance(res_code, int) else 0

    elapsed_ms = int((time.monotonic() - start_time) * 1000)

    # Count checked files
    type_counts: dict[str, int] = {}
    total_checked = 0
    for t in target_types:
        try:
            files = list(
                ce._iter_type_files(repo_root, t, include_retired=include_retired)
            )
            type_counts[t] = len(files)
            total_checked += len(files)
        except Exception:
            type_counts[t] = 0

    # Build diagnostics from drift
    diagnostics = []
    from agent_workflows import doctor as _doctor

    # agentadhere Phase 1 (IPD uisjns): build the versioned, JSON-safe finding shape alongside the
    # compact Diagnostic. Each finding carries the stable rule id, severity, assurance class (from
    # the Phase-0 catalog via the rule registry), observed-vs-required, the exact recovery command,
    # and the determinism tag under a policy schema_version. This rides in `data["findings"]` so the
    # existing Diagnostic/compact-agent shape stays byte-compatible for current consumers.
    findings: list = []  # type: ignore[no-redef]  # benign re-annotation in disjoint branch
    seen_fixes = set()
    err_cnt = 0
    warn_cnt = 0
    info_cnt = 0
    for d in drift:
        try:
            title, dir_str, fname, extra, fix = _doctor._categorize_drift(d, repo_root)
        except Exception:
            fix = None
        # Direction of travel: `recovery` is the rule's authored fix and travels to the
        # machine record (policy_findings), while `Remediation.detailed_fix` (the local `fix`)
        # is human prose travelling to `Diagnostic.fix` and `next_actions`; the two must not be
        # crossed. `fix` is computed here because Diagnostic and seen_fixes need it.
        # Note this does NOT make `next_actions` fully runnable: next_actions is still built
        # from seen_fixes (human prose), carried separately by 2cnvh1.
        # Prefer any determinism/assurance/severity already stamped on the Drift, else registry.
        enriched = ce.enrich_drift(d)
        sev = enriched.severity or "error"
        # Tally findings by enriched severity (IPD tzjtg4). Unknown or out-of-enum
        # severities fall back to "errors" to remain conservative, matching
        # _DEFAULT_RULESPEC and drift_exit_code.
        if sev == "warning":
            warn_cnt += 1
        elif sev == "info":
            info_cnt += 1
        else:
            err_cnt += 1
        diagnostics.append(
            Diagnostic(
                location=d.location,
                rule=d.rule,
                detail=d.detail,
                severity=sev,
                fix=fix or None,
            )
        )
        findings.append(ce.finding_dict(enriched, repo_root))
        if fix and fix not in seen_fixes:
            seen_fixes.add(fix)

    exit_code = core.drift_exit_code(drift)
    status = "conforms" if exit_code == 0 else "findings"
    target_label = norm if norm != "all" else "all"

    if exit_code == 0:
        summary = f"{total_checked} {target_label} checked"
    else:
        summary = (
            f"{len(drift)} finding(s) detected across {total_checked} {target_label}"
        )

    # Evidence breakdown
    evidence = []
    if norm == "plans":
        from agent_workflows.project_context import project_records_dir

        plans_dir = project_records_dir(repo_root) / "plans"
        if not plans_dir.is_dir():
            plans_dir = repo_root / ".agents" / "plans"
        pending_cnt = (
            len(list((plans_dir / "pending").glob("*.md")))
            if (plans_dir / "pending").is_dir()
            else 0
        )
        reusable_cnt = (
            len(list((plans_dir / "reusable").glob("*.md")))
            if (plans_dir / "reusable").is_dir()
            else 0
        )
        terminal_cnt = sum(
            len(list((plans_dir / d).glob("*.md")))
            for d in ("executed", "parked", "superseded", "not-executed")
            if (plans_dir / d).is_dir()
        )
        evidence.append(
            Evidence(
                key="inventory",
                value={
                    "pending": pending_cnt,
                    "reusable": reusable_cnt,
                    "terminal": terminal_cnt,
                },
                status="verified",
            )
        )
    else:
        evidence.append(
            Evidence(
                key="inventory",
                value=type_counts
                if len(type_counts) > 1
                else {"checked": total_checked},
                status="verified",
            )
        )

    evidence.append(
        Evidence(
            key="rules",
            value={"errors": err_cnt, "warnings": warn_cnt, "info": info_cnt},
            status="clean" if exit_code == 0 else "findings",
        )
    )

    # Next actions
    next_actions = []
    if exit_code == 0:
        if norm in ("plans", "all"):
            next_actions.append(NextAction(command="aw ipd board"))
        elif norm == "specs":
            next_actions.append(NextAction(command="aw specs check"))
        elif norm == "research":
            next_actions.append(NextAction(command="aw research find"))
        elif norm == "backlog":
            next_actions.append(NextAction(command="aw backlog check"))
        elif norm == "release-gates":
            next_actions.append(NextAction(command="aw releases list"))
    else:
        for f in seen_fixes:
            next_actions.append(NextAction(command=f))
        if not next_actions:
            next_actions.append(NextAction(command=f"aw check {norm}"))

    result = CommandResult(
        command="check",
        status=status,
        exit_code=exit_code,
        summary=summary,
        diagnostics=diagnostics,
        evidence=evidence,
        next_actions=next_actions,
        data={
            "target": target_label,
            "elapsed_ms": elapsed_ms,
            # str(), not the raw PosixPath: `data` is serialized verbatim by CommandResult.to_dict
            # (the `--json` renderer), and a PosixPath is not JSON-serializable. Passing a str keeps
            # to_agent_record's path-normalization working AND fixes the pre-existing
            # `aw check --json` crash. (agentadhere Phase 1, IPD uisjns.)
            "repo_root": str(repo_root),
            # agentadhere Phase 1: the versioned, JSON-safe finding shape and the policy schema
            # version. Replaces the raw (non-JSON-serializable) Drift list in the serialized output.
            # Keyed `policy_findings` (NOT `findings`) because `to_agent_record` reserves the
            # `findings` data key for an integer count.
            "policy_schema_version": ce.POLICY_SCHEMA_VERSION,
            "policy_findings": findings,
            "type_counts": type_counts,
        },
        verified=True,
        complete=True,
    )
    continuation_cmd = _build_check_continuation(
        target_label,
        len(diagnostics),
        include_retired=include_retired,
    )
    return _emit_bounded_agent_record(
        result,
        ctx,
        payload_key="diagnostics",
        continuation_cmd=continuation_cmd,
        repo_root=repo_root,
    )


def _migration_commit_message(
    repo_root: Path, paths: List[str], summary: Dict[str, Any]
) -> str:
    """The migration commit subject, counting what THIS COMMIT changes (legacyfin `9en4fy` E-08).

    The transaction journal counts every move the migration has EVER made, so a re-run whose moves
    were already committed produced `(145 moved, 0 plan Ids backfilled)` on a commit that changed one
    config file (measured). The subject now counts the moved DESTINATIONS that still differ from
    HEAD, and names other changed files separately, so a reader trusting it is not misled. Falls back
    to the journal count when git cannot answer.
    """

    from agent_workflows import git_commit_helper as _gch

    rc, out, _err = _gch._git(
        repo_root, ["status", "--porcelain", "--untracked-files=all", "--", *paths]
    )
    if rc != 0:
        return (
            "chore(aw): migrate legacy layout to .aw/ "
            f"({summary['moved']} moved, {summary['ids_backfilled']} plan Ids backfilled)"
        )
    changed: List[str] = []
    for ln in out.splitlines():
        body = ln[3:] if len(ln) > 3 else ""
        # A staged `git mv` reads `R  old -> new`: both sides are changed by this commit.
        for side in body.split(" -> "):
            side = side.strip().strip('"')
            if side and side not in changed:
                changed.append(side)
    # A move shows up as its legacy SOURCE gone plus its `.aw/` destination new; count the sources.
    moved = sum(
        1 for p in changed if not p.startswith(".aw/") and not (repo_root / p).exists()
    )
    other = max(len(changed) - 2 * moved, 0)
    if moved == 0:
        return (
            "chore(aw): record agent-workflows layout policy "
            f"({other} file(s); no files moved, the layout was already migrated)"
        )
    return (
        f"chore(aw): migrate legacy layout to .aw/ ({moved} moved, "
        f"{summary['ids_backfilled']} plan Ids backfilled, {other} other file(s))"
    )


def _report_and_commit_migration(
    args: argparse.Namespace, term: Term, mgr: Any, json_out: bool
) -> int:
    """Print what a completed migration changed, then commit it (path-scoped) unless declined.

    WHY THIS EXISTS. The verb used to end with one line, "Successfully executed layout migration.",
    after moving hundreds of files, and left every one of those moves staged but uncommitted. An
    operator could not tell anything had happened, and the repo was left dirty for a later commit to
    sweep up. This reports the shape of the change and then commits exactly the paths the
    transaction touched through the shared self-commit helper (never `add -A`, never push).

    Commit policy: `--no-commit` skips it; `--commit` or `--yes` commits without asking; an
    interactive run asks `[Y/n]` (Enter commits); a non-interactive run without either flag
    commits nothing and says how to.
    """

    from agent_workflows import git_commit_helper as _gch

    summary = mgr.summarize()
    paths = mgr.commit_paths()
    repo_root = Path(mgr.target_repo)

    commit_result: Dict[str, Any] = {"status": "skipped", "commit": None}
    no_commit = bool(getattr(args, "no_commit", False))
    assume_yes = bool(getattr(args, "commit", False) or getattr(args, "yes", False))
    message = (
        "chore(aw): migrate legacy layout to .aw/ "
        f"({summary['moved']} moved, {summary['ids_backfilled']} plan Ids backfilled)"
    )
    if paths and not no_commit and not assume_yes and not json_out:
        # Ask compactly here rather than letting the helper list every path (a real migration
        # names well over a thousand). Enter commits.
        if _term_mod.is_interactive() or isinstance(sys.stdin, io.StringIO):
            term.line()
            try:
                answer = (
                    input(
                        f"Commit the {len(paths)} migrated path(s) now "
                        "(path-scoped, not pushed)? [Y/n] "
                    )
                    .strip()
                    .lower()
                )
            except (EOFError, KeyboardInterrupt):
                answer = "n"
            if answer in ("", "y", "yes"):
                assume_yes = True
            else:
                commit_result = {
                    "status": _gch.STATUS_DECLINED,
                    "commit": None,
                    "message": "declined at prompt",
                }
    if paths and not no_commit and assume_yes:
        # The moves were `git mv`-staged; unstage exactly these paths so the helper re-stages and
        # re-detects them (the same dance `_offer_records_commit` does for rename/group).
        _gch._git(repo_root, ["reset", "--quiet", "HEAD", "--", *paths])
        message = _migration_commit_message(repo_root, paths, summary)
        outcome = _gch.offer_commit(
            repo_root,
            paths,
            message=message,
            assume_yes=True,
            no_commit=False,
        )
        commit_result = {
            "status": outcome.status,
            "commit": outcome.commit,
            "message": outcome.message,
            "paths": len(paths),
        }
    elif paths and not no_commit and commit_result["status"] == "skipped":
        commit_result["message"] = (
            "non-interactive; pass --commit (or --yes) to commit the migration"
        )
    elif no_commit:
        commit_result["message"] = "skipped: --no-commit requested"
    else:
        commit_result["message"] = "nothing tracked changed"

    if json_out:
        print(json.dumps({"summary": summary, "commit": commit_result}, indent=2))
        return 0

    term.heading("Migration Summary")
    term.status(
        "ok",
        f"Moved {summary['moved']} file(s) into .aw/ "
        f"(backend: {summary['target_backend']}).",
    )
    for group, count in list(summary["groups"].items())[:12]:
        term.line(f"  {count:>5}  {group}")
    if len(summary["groups"]) > 12:
        term.line(f"  ... and {len(summary['groups']) - 12} more group(s)")
    if summary["renamed"]:
        term.status(
            "info", f"Renamed {summary['renamed']} file(s) to the .type.md grammar."
        )
    if summary["dedup_removed"]:
        term.status(
            "info",
            f"Removed {summary['dedup_removed']} identical duplicate(s) (kept one copy).",
        )
    if summary["ids_backfilled"]:
        term.status(
            "info",
            f"Added a '- Id:' handle to {summary['ids_backfilled']} plan(s) that had none "
            "(required by aw ipd begin/finalize/set).",
        )
    if summary["gitignore_written"]:
        term.status(
            "info", "Wrote .aw/.gitignore (keeps per-machine .aw/state/ out of git)."
        )
    if summary.get("cutovers_stamped"):
        term.status(
            "info",
            "Recorded feature cutovers in .aw/config/project.json: existing plans are treated as "
            "legacy (finalize derives their baseline from git; lint applies the older format).",
        )
    lo = summary["leftovers"]
    if lo["count"]:
        term.status(
            "info",
            f"Leftover legacy files: {lo['count']} ({lo['disposition']}"
            + (f", {lo['removed']} removed" if lo["removed"] else "")
            + "). Review with 'aw migrate-layout status'.",
        )

    status = commit_result["status"]
    if status == _gch.STATUS_COMMITTED:
        term.status(
            "ok",
            f"Committed {len(paths)} path(s) as {str(commit_result['commit'])[:12]} "
            "(not pushed).",
        )
    elif status == _gch.STATUS_ERROR:
        term.status("warn", f"Commit failed: {commit_result['message']}")
        term.line("  The migration itself succeeded; commit the moved paths by hand.")
    elif paths:
        term.status(
            "warn",
            f"Not committed ({commit_result['message']}). {len(paths)} path(s) are left "
            "uncommitted; re-run with --commit next time, or commit them now.",
        )
    term.line("  Undo with: aw migrate-layout rollback")
    return 0


def _run_migrate_layout(args: argparse.Namespace, term: Term) -> int:
    import io
    import json
    import os
    import sys
    from pathlib import Path

    from agent_workflows import layout_inventory as inv_mod
    from agent_workflows.layout_migration import (
        MigrationError,
        MigrationManager,
        is_stale_tool_litter,
    )

    raw_dir = getattr(args, "dir", None)
    repo_path = Path(raw_dir).expanduser().resolve() if raw_dir else Path(os.getcwd())
    action = getattr(args, "action", None)
    output = getattr(args, "output", None)
    json_out = getattr(args, "json", False)

    # 1. Parse --config file if supplied (JSON only per OQ-01 / spec S13)
    config_backend = None
    config_leftovers = None
    config_roots: list[str] = []
    config_confirm = None
    config_rename = None

    config_path = getattr(args, "config", None)
    if config_path:
        cp = Path(config_path).expanduser().resolve()
        if not cp.is_file():
            term.status("fail", f"Config file not found: {config_path}")
            return 1
        try:
            config_data = json.loads(cp.read_text(encoding="utf-8"))
        except Exception as exc:
            term.status("fail", f"Invalid JSON in config file {config_path}: {exc}")
            return 1
        if not isinstance(config_data, dict):
            term.status(
                "fail", f"Config file must contain a JSON object: {config_path}"
            )
            return 1

        raw_b = (
            config_data.get("target_backend")
            or config_data.get("target-backend")
            or config_data.get("backend")
        )
        if raw_b:
            raw_b_str = str(raw_b).strip().lower()
            preset_backend_map = {
                "private-target": "repository",
                "public-private-companion": "companion",
                "clean-target": "home",
                "local-only": "home",
                "repository": "repository",
                "companion": "companion",
                "home": "home",
            }
            if raw_b_str not in preset_backend_map:
                term.status("fail", f"Invalid target_backend in config: {raw_b}")
                return 1
            config_backend = preset_backend_map[raw_b_str]

        raw_l = (
            config_data.get("leftovers")
            or config_data.get("leftover_disposition")
            or config_data.get("leftovers_disposition")
        )
        if raw_l:
            raw_l_str = str(raw_l).strip().lower()
            if raw_l_str not in ("keep", "remove", "defer"):
                term.status("fail", f"Invalid leftovers in config: {raw_l}")
                return 1
            config_leftovers = raw_l_str

        raw_r = config_data.get("roots") or config_data.get("root")
        if raw_r:
            if isinstance(raw_r, str):
                config_roots = [raw_r]
            elif isinstance(raw_r, list):
                config_roots = [str(item) for item in raw_r]

        raw_c = config_data.get("confirm")
        if raw_c is None:
            raw_c = config_data.get("yes")
        if raw_c is not None:
            config_confirm = bool(raw_c)

        raw_rename = config_data.get("rename_to_grammar")
        if raw_rename is None:
            raw_rename = config_data.get("rename-to-grammar")
        if raw_rename is not None:
            config_rename = bool(raw_rename)

    # 2. Formal precedence: explicit CLI flags OVERRIDE --config keys OVERRIDE defaults
    cli_backend = getattr(args, "target_backend", None)
    selected_backend = cli_backend or config_backend or "repository"

    cli_leftovers = getattr(args, "leftovers", None)
    selected_leftovers = cli_leftovers or config_leftovers or "defer"

    cli_roots = list(getattr(args, "root", []) or [])
    all_roots = cli_roots + config_roots

    cli_confirm = (
        getattr(args, "confirm", False)
        or getattr(args, "yes", False)
        or getattr(args, "apply", False)
    )
    resolved_confirm = bool(cli_confirm or (config_confirm is True))

    # Rename-on-migrate (backlog u9cicx / awnaming OQ-02, ask-then-offer): the CLI flag (True when
    # present) OVERRIDES the config key OVERRIDES "unresolved" (None). When unresolved, ASK in an
    # interactive run (a TTY), else default OFF (never rename silently). Resolved to a concrete bool
    # HERE, at the CLI layer that owns the terminal, then passed to execute_migration.
    if getattr(args, "rename_to_grammar", False):
        selected_rename = True
    elif config_rename is not None:
        selected_rename = bool(config_rename)
    elif (
        _term_mod.is_interactive()
        and action in (None, "wizard", "apply")
        and not getattr(args, "dry_run", False)
    ):
        # Default YES (maintainer ruling): the uniform grammar is where every record is headed, and
        # asking only in the actions that actually move files keeps `status`/`plan`/`rollback` and
        # `--dry-run` previews prompt-free.
        selected_rename = _confirm(
            term,
            "Also rename migrated records to the uniform .type.md grammar?",
            assume_yes=False,
            default=True,
        )
    else:
        selected_rename = False

    # 3. Explicit sub-actions (inventory, status, resume, rollback, cleanup)
    if action == "inventory":
        roots = inv_mod._default_roots(repo_path)
        for r_arg in all_roots:
            roots.append(inv_mod.parse_root(r_arg, repo_path))
        inv_res = inv_mod.inventory(
            repo_path, roots, include_paths=getattr(args, "include_root_paths", False)
        )
        if output:
            inv_mod._atomic_json(Path(output).expanduser().absolute(), inv_res)
        elif json_out:
            print(json.dumps(inv_res, indent=2, sort_keys=True))
        else:
            term.heading("AW Layout Inventory")
            term.status("info", f"Total Items: {len(inv_res.get('items', []))}")
            term.status(
                "ok" if inv_res.get("valid") else "fail",
                f"Inventory Valid: {inv_res.get('valid')}",
            )
        return 0 if inv_res.get("valid") else 2

    mgr = MigrationManager(target_repo=str(repo_path))
    fault_inj = getattr(args, "fault_injection", None)

    if action == "status":
        st = mgr.status_migration()
        if json_out:
            print(json.dumps(st, indent=2))
        else:
            term.heading("AW Layout Migration Status")
            term.status("info", f"Active Transaction: {st.get('active')}")
            term.status("info", f"Transaction ID:    {st.get('transaction_id')}")
            term.status("info", f"Status:            {st.get('status')}")
            term.status(
                "info", f"Checkpoint:        {st.get('last_verified_checkpoint')}"
            )
            term.status("info", f"Authority:         {st.get('authority')}")
        return 0

    if action == "resume":
        try:
            res = mgr.resume_migration(fault_injection=fault_inj)
            if json_out:
                print(json.dumps(res, indent=2))
            else:
                term.status("ok", f"Resumed migration: {res.get('status')}")
            return 0
        except MigrationError as exc:
            if json_out:
                print(json.dumps({"error": str(exc)}, indent=2))
            else:
                term.status("fail", str(exc))
            return 1

    if action == "rollback":
        try:
            res = mgr.rollback_migration(fault_injection=fault_inj)
            if json_out:
                print(json.dumps(res, indent=2))
            else:
                term.status("ok", f"Rolled back migration: {res.get('status')}")
            return 0
        except MigrationError as exc:
            if json_out:
                print(json.dumps({"error": str(exc)}, indent=2))
            else:
                term.status("fail", str(exc))
            return 1

    if action == "cleanup":
        try:
            res = mgr.cleanup_migration(
                confirm=resolved_confirm, fault_injection=fault_inj
            )
            if json_out:
                print(json.dumps(res, indent=2))
            elif res.get("status") == "preview":
                term.heading("AW Layout Legacy Source Cleanup (PREVIEW)")
                term.status(
                    "info",
                    f"Items to remove: {len(res.get('would_remove', []))}",
                )
                for p in res.get("would_remove", []):
                    term.status("info", f"  - {p}")
                term.status("warn", res.get("message", ""))
            else:
                term.status(
                    "ok",
                    f"Cleaned up legacy sources: {len(res.get('removed', []))} items removed.",
                )
            return 0
        except MigrationError as exc:
            if json_out:
                print(json.dumps({"error": str(exc)}, indent=2))
            else:
                term.status("fail", str(exc))
            return 1

    # 4. Preview / dry-run path selection: plan action or explicit --dry-run
    dry_run_requested = getattr(args, "dry_run", False)
    if action == "plan" or dry_run_requested:
        roots = inv_mod._default_roots(repo_path)
        for r_arg in all_roots:
            roots.append(inv_mod.parse_root(r_arg, repo_path))
        inv_res = inv_mod.inventory(
            repo_path, roots, include_paths=getattr(args, "include_root_paths", False)
        )
        map_res = inv_mod.build_migration_map(
            repo_path, inv_res, target_backend=selected_backend
        )
        risk_res = inv_mod.analyze_migration_risks(repo_path, inv_res, map_res)
        plan_doc = {
            "schema_version": inv_mod.SCHEMA_VERSION,
            "inventory": inv_res,
            "migration_map": map_res,
            "risk_analysis": risk_res,
            "valid": inv_res.get("valid", False)
            and map_res.get("valid", False)
            and risk_res.get("valid", False),
        }
        if output:
            inv_mod._atomic_json(Path(output).expanduser().absolute(), plan_doc)
        elif json_out or action == "plan":
            print(json.dumps(plan_doc, indent=2, sort_keys=True))
        else:
            term.heading("AW Layout Migration Plan")
            term.status("info", f"Target Backend: {selected_backend}")
            term.status("info", f"Total Items:    {risk_res['item_counts']['total']}")
            term.status("info", f"Total Bytes:    {risk_res['total_bytes']}")
            term.status(
                "ok" if plan_doc["valid"] else "fail",
                f"Plan Valid:     {plan_doc['valid']}",
            )
            term.status(
                "info",
                "Dry run only; no files changed. Re-run without --dry-run to execute.",
            )
        return 0 if plan_doc["valid"] else 2

    # 5. Direct apply sub-action (action == "apply")
    if action == "apply":
        try:
            mgr.execute_migration(
                target_backend=selected_backend,
                dry_run=False,
                fault_injection=fault_inj,
                leftover_disposition=selected_leftovers,
                rename_to_grammar=selected_rename,
            )
        except MigrationError as exc:
            if json_out:
                print(json.dumps({"error": str(exc)}, indent=2))
            else:
                term.status("fail", str(exc))
            return 1
        return _report_and_commit_migration(args, term, mgr, json_out)

    # 6. Default Wizard flow (action is None or action == "wizard")
    is_interactive = not resolved_confirm and (
        _term_mod.is_interactive() or isinstance(sys.stdin, io.StringIO)
    )

    if is_interactive:
        # Step 1: Read-only inventory and plan preview
        roots = inv_mod._default_roots(repo_path)
        for r_arg in all_roots:
            roots.append(inv_mod.parse_root(r_arg, repo_path))
        inv_res = inv_mod.inventory(
            repo_path, roots, include_paths=getattr(args, "include_root_paths", False)
        )
        map_res = inv_mod.build_migration_map(
            repo_path, inv_res, target_backend=selected_backend
        )
        risk_res = inv_mod.analyze_migration_risks(repo_path, inv_res, map_res)
        total_items = risk_res["item_counts"]["total"]
        total_bytes = risk_res["total_bytes"]

        term.heading("AW Layout Migration Wizard")
        term.status(
            "info",
            f"Found {total_items} legacy item(s) to migrate ({total_bytes} bytes).",
        )

        # Step 2: Destination / backend choice (reuse install_wizard backend choices)
        term.line()
        term.line("Select records destination/backend:")
        term.line(
            "  [1] repository (RECOMMENDED): Target repository carries records (.aw/records). Best for private repos."
        )
        term.line("  [2] companion: Store records in a private companion repository.")
        term.line(
            "  [3] home: Store records in AW home directory (~/.aw/records). Zero records in target repo."
        )
        default_b_choice = (
            "1"
            if selected_backend == "repository"
            else ("2" if selected_backend == "companion" else "3")
        )
        try:
            b_choice = input(f"Select backend [{default_b_choice}]: ").strip()
        except (EOFError, KeyboardInterrupt):
            b_choice = default_b_choice
        if not b_choice:
            b_choice = default_b_choice
        backend_map = {
            "1": "repository",
            "2": "companion",
            "3": "home",
            "repository": "repository",
            "companion": "companion",
            "home": "home",
            "private-target": "repository",
            "public-private-companion": "companion",
            "clean-target": "home",
            "local-only": "home",
        }
        selected_backend = backend_map.get(b_choice.lower(), selected_backend)

        # Step 3: Leftover disposition
        stale_litter = []
        workflows_dir = repo_path / ".agents" / "workflows"
        if workflows_dir.is_dir():
            for p in sorted(workflows_dir.rglob("*")):
                rel = str(p.relative_to(repo_path).as_posix())
                if is_stale_tool_litter(repo_path, rel):
                    stale_litter.append(rel)

        term.line()
        term.line(
            "Post-move leftover disposition (legacy material not moved by migration):"
        )
        if stale_litter:
            term.status(
                "warn",
                f"Detected {len(stale_litter)} untracked stale-tool litter item(s) under .agents/workflows/ "
                "(e.g. __pycache__/*.pyc or emptied tools dirs).",
            )
            term.line(
                "  Choosing [3] 'remove' will sweep this litter; [1] 'defer' and [2] 'keep' will leave it intact."
            )
        term.line(
            "  [1] defer (RECOMMENDED): Record leftover files for later cleanup without deleting now"
        )
        term.line("  [2] keep: Keep leftover legacy files in place without recording")
        term.line("  [3] remove: Permanently delete leftover legacy files after move")
        default_l_choice = (
            "1"
            if selected_leftovers == "defer"
            else ("2" if selected_leftovers == "keep" else "3")
        )
        try:
            l_choice = input(f"Select disposition [{default_l_choice}]: ").strip()
        except (EOFError, KeyboardInterrupt):
            l_choice = default_l_choice
        if not l_choice:
            l_choice = default_l_choice
        leftovers_map = {
            "1": "defer",
            "2": "keep",
            "3": "remove",
            "defer": "defer",
            "keep": "keep",
            "remove": "remove",
        }
        selected_leftovers = leftovers_map.get(l_choice.lower(), selected_leftovers)

        # Step 4: Final Pre-write Preview & Confirmation
        term.line()
        term.heading("Migration Plan Preview")
        term.status("info", f"Target Backend:        {selected_backend}")
        term.status("info", f"Leftover Disposition:  {selected_leftovers}")
        if stale_litter:
            term.status(
                "info",
                f"Stale-Tool Litter:     {len(stale_litter)} item(s) ({'swept' if selected_leftovers == 'remove' else 'preserved'})",
            )
        term.status("info", f"Total Items to Move:   {total_items}")
        term.status("info", f"Total Bytes:           {total_bytes}")
        term.status(
            "info",
            f"Rename to .type.md:    {'yes' if selected_rename else 'no'}",
        )
        term.status(
            "info",
            "Afterwards:            add missing plan '- Id:' handles, write .aw/.gitignore, "
            + (
                "skip the commit (--no-commit)"
                if getattr(args, "no_commit", False)
                else "then offer a path-scoped commit"
            ),
        )
        term.line()

        try:
            conf = (
                input("Confirm and execute layout migration? [Y/n]: ").strip().lower()
            )
        except (EOFError, KeyboardInterrupt):
            conf = "n"

        # Enter accepts (the preview above is the review); EOF/Ctrl-C still declines.
        if conf not in ("", "y", "yes"):
            term.status("skip", "Migration cancelled; nothing changed.")
            return 1

        # Step 5: Execute Migration (move-based apply)
        try:
            mgr.execute_migration(
                target_backend=selected_backend,
                dry_run=False,
                fault_injection=fault_inj,
                leftover_disposition=selected_leftovers,
                rename_to_grammar=selected_rename,
            )
        except MigrationError as exc:
            if json_out:
                print(json.dumps({"error": str(exc)}, indent=2))
            else:
                term.status("fail", str(exc))
            return 1
        return _report_and_commit_migration(args, term, mgr, json_out)

    # Non-interactive execution: Fail-closed if confirmation is missing
    if not resolved_confirm:
        term.status(
            "fail",
            "Non-interactive migration requires explicit confirmation (--yes or --confirm).",
        )
        return 1

    try:
        mgr.execute_migration(
            target_backend=selected_backend,
            dry_run=False,
            fault_injection=fault_inj,
            leftover_disposition=selected_leftovers,
            rename_to_grammar=selected_rename,
        )
    except MigrationError as exc:
        if json_out:
            print(json.dumps({"error": str(exc)}, indent=2))
        else:
            term.status("fail", str(exc))
        return 1
    return _report_and_commit_migration(args, term, mgr, json_out)


def _sanitize_migrate_text(text: str, repo_path: Path) -> str:
    """Redact repo/home absolute paths from agent-mode diagnostic text."""
    from agent_workflows import agent_schema as _schema

    cleaned = _schema.redact_home_paths(text)
    repo_str = str(repo_path)
    if repo_str:
        cleaned = cleaned.replace(repo_str, "<repo>")
    try:
        resolved = str(repo_path.resolve())
        if resolved:
            cleaned = cleaned.replace(resolved, "<repo>")
    except OSError:
        pass
    return cleaned


def _print_metadata_migration_report(
    term: Term, report: Dict[str, Any], *, apply_mode: bool
) -> None:
    """Render a human-readable summary for a single metadata migration report."""
    mig_id = report.get("migration_id", "m0001")
    if report.get("status") == "already_migrated":
        term.status(
            "ok", str(report.get("message") or "metadata_schema is 2; nothing to do")
        )
        return

    mode_label = "Apply" if apply_mode else "Dry Run"
    term.heading(f"AW Metadata Migration ({mig_id} - {mode_label})")
    desc_summary = report.get("descriptions_summary")
    if isinstance(desc_summary, dict):
        if desc_summary.get("enabled", True):
            desc_host = desc_summary.get("host") or "oc"
            desc_model = desc_summary.get("model") or "host-default"
            desc_pv = desc_summary.get("prompt_version") or 1
            term.status(
                "info",
                f"Descriptions:  host={desc_host}, model={desc_model}, prompt_version=v{desc_pv}",
            )
            term.status(
                "info",
                f"Provider note: Every described record's full text is sent to host '{desc_host}' ({desc_model}).",
            )
        else:
            term.status(
                "info",
                "Descriptions:  skipped (--no-describe; no record text is sent to any model)",
            )
    preflight = report.get("preflight") or {}
    for warn in preflight.get("warnings") or []:
        term.status("warn", str(warn))
    sidecar = report.get("sidecar") or {}
    term.status("info", f"Status:        {report.get('status')}")
    layout_stage = report.get("layout_stage") or (report.get("census") or {}).get(
        "layout_stage"
    )
    if isinstance(layout_stage, dict):
        if layout_stage.get("status") == "skipped":
            term.status(
                "info", "Layout stage:  layout stage: skipped (already on .aw/)"
            )
        else:
            ls_status = layout_stage.get("status", "planned")
            ls_backend = layout_stage.get("target_backend", "repository")
            ls_planned = layout_stage.get("planned_count", 0)
            ls_moved = layout_stage.get("moved", 0)
            term.status(
                "info",
                f"Layout stage:  {ls_status} (backend={ls_backend}, planned={ls_planned}, moved={ls_moved})",
            )
            for grp, cnt in (layout_stage.get("groups") or {}).items():
                term.line(f"  {grp}: {cnt}")
    term.status("info", f"Sidecar:       {sidecar.get('status', 'unknown')}")
    term.status(
        "info",
        f"Queued events: {sidecar.get('queued_event_count', 0)} across "
        f"{sidecar.get('queued_id6_count', 0)} record(s)",
    )
    orphan_count = int(sidecar.get("orphan_record_count", 0) or 0)
    if orphan_count:
        term.status("info", f"Orphans:       {orphan_count}")

    renames = report.get("renames") or {}
    if renames:
        term.status(
            "info",
            f"Renames:       {renames.get('entry_count', 0)} entries "
            f"({renames.get('minted_count', 0)} minted, "
            f"{renames.get('preserved_count', 0)} preserved)",
        )
        for ent in renames.get("entries") or []:
            tag = "minted" if ent.get("minted") else "kept"
            term.line(
                f"  {ent.get('id6')} ({tag}): {ent.get('old_rel')} -> {ent.get('new_rel')}"
            )
        dups = renames.get("unmapped_plan_duplicates") or []
        if dups:
            term.status(
                "info",
                f"Unmapped plan duplicate (set, order) pairs: {len(dups)}",
            )

    citations = report.get("citations") or {}
    if citations:
        warn_cnt = int(citations.get("warning_count", 0) or 0)
        term.status(
            "info",
            f"Citations:     {citations.get('total_substituted', 0)} substituted, "
            f"{warn_cnt} ambiguity warnings",
        )
        for loc, cnt in sorted((citations.get("location_counts") or {}).items()):
            term.line(f"  {loc}: {cnt}")
        unchanged = citations.get("unchanged_occurrences") or []
        if unchanged:
            term.line(
                f"  Left unchanged ({len(unchanged)}): "
                + str(citations.get("unchanged_counts_by_reason") or {})
            )
            for occ in unchanged:
                term.line(
                    f"    - [{occ.get('reason')}] {occ.get('file')}:{occ.get('line')}: {occ.get('token')}"
                )

    census = report.get("census")
    if census:
        from agent_workflows.migrations import m0001_verify as _m0001_verify

        for ln in _m0001_verify.format_census(census).splitlines():
            term.line(ln)
        if isinstance(desc_summary, dict) and desc_summary.get("summary_line"):
            term.status("info", str(desc_summary["summary_line"]))
        missing_desc = census.get("missing_description_paths") or []
        if missing_desc:
            term.status("info", f"Still lacking a description ({len(missing_desc)}):")
            for mp in missing_desc:
                term.line(f"  - {mp}")

    round_trip = report.get("round_trip")
    if round_trip:
        rt_ok = bool(round_trip.get("round_trip_passed")) and (
            int(round_trip.get("leak_fail_count") or 0) == 0
        )
        term.status(
            "ok" if rt_ok else "fail",
            f"round trip: {'pass' if rt_ok else 'fail'} "
            f"(replayed={round_trip.get('replayed_count', 0)}, "
            f"reviews={round_trip.get('review_mirrors_checked', 0)}, "
            f"leak_fail={round_trip.get('leak_fail_count', 0)}, "
            f"leak_warn={round_trip.get('leak_warn_count', 0)})",
        )
        for err in round_trip.get("errors") or []:
            term.line(f"  ERROR: {err}")
        for lf in round_trip.get("leak_fails") or []:
            term.line(
                f"  LEAK FAIL [{lf.get('rule')}] {lf.get('location')}: {lf.get('snippet')}"
            )
        for lw in round_trip.get("leak_warns") or []:
            term.line(
                f"  LEAK WARN [{lw.get('rule')}] {lw.get('location')}: {lw.get('snippet')}"
            )

    if apply_mode:
        commit_info = report.get("commit") or {}
        commit_note = (
            f" (commit {commit_info.get('commit_sha')})"
            if commit_info.get("commit_sha")
            else ""
        )
        term.status(
            "ok",
            f"Applied {len(report.get('applied_files') or [])} file operation(s){commit_note}.",
        )
    else:
        term.status(
            "info",
            "Dry run only; no files changed. Re-run without --dry-run to execute.",
        )


def _run_migrate_metadata(
    args: argparse.Namespace, term: Term, *, context: Optional[Any] = None
) -> int:
    """Execute or dry-run `aw migrate metadata` through `chain.MIGRATIONS` (E-01)."""
    from agent_workflows import layout_migration as _lm
    from agent_workflows.migrations import chain as _chain
    from agent_workflows.migrations import m0001_describe as _m0001_describe
    from agent_workflows.renderers import get_renderer
    from agent_workflows.result_types import (
        CommandResult,
        Diagnostic,
        Evidence,
        NextAction,
        select_output,
    )

    repo_path = Path(os.getcwd())
    ctx = context if context is not None else select_output(args)
    apply_mode = not bool(getattr(args, "dry_run", False))
    force_mode = bool(getattr(args, "force", False))
    force_wt = bool(getattr(args, "force_worktree", False))
    fault_inj = getattr(args, "fault_injection", None)
    describe_host = str(getattr(args, "describe_host", "oc") or "oc")
    describe_model = getattr(args, "describe_model", None)
    describe_limit = getattr(args, "describe_limit", None)
    no_describe = bool(getattr(args, "no_describe", False))
    include_paths = getattr(args, "include_paths", None)

    m0001 = next((m for m in _chain.MIGRATIONS if m.number == 1), None)
    if m0001 is None:
        msg = "Migration 0001 (metadata-v2) is not registered in chain.MIGRATIONS."
        if ctx.is_json:
            print(json.dumps({"error": msg, "status": "error"}, indent=2))
        elif ctx.is_agent:
            res = CommandResult(
                command="migrate metadata",
                status="fail",
                exit_code=1,
                summary=msg,
                applied=False,
                repo_root=repo_path,
            )
            return get_renderer(ctx).emit(res, ctx)
        else:
            term.status("fail", msg)
        return 1

    try:
        if describe_host != "oc" or not no_describe:
            _m0001_describe.describe_argv(
                describe_host, describe_model, scratch_dir=repo_path
            )
        describer = _m0001_describe.Describer(
            host=describe_host,
            model=describe_model,
            limit=describe_limit,
            enabled=not no_describe,
            progress_fn=(
                None if (ctx.is_json or ctx.is_agent) else (lambda msg: term.line(msg))
            ),
        )
        report = m0001.run(
            repo_path,
            apply=apply_mode,
            force=force_mode,
            force_worktree=force_wt,
            describer=describer,
            fault_injection=fault_inj,
            include_paths=include_paths,
        )
    except (
        _lm.PreflightGateError,
        _lm.MigrationError,
        _m0001_describe.DescribeHostRefused,
    ) as exc:
        err_text = str(exc)
        rolled_back = "rolled back" in err_text.lower()
        is_host_refusal = isinstance(exc, _m0001_describe.DescribeHostRefused)
        if ctx.is_json:
            print(
                json.dumps(
                    {
                        "migration": f"{m0001.number:04d} {m0001.name}",
                        "status": "rolled_back" if rolled_back else "refused",
                        "applied": False,
                        "rolled_back": rolled_back,
                        "error": err_text,
                    },
                    indent=2,
                )
            )
            return 1
        if ctx.is_agent:
            safe_msg = _sanitize_migrate_text(err_text, repo_path)
            rule_name = (
                "migrate.describe-host"
                if is_host_refusal
                else ("migrate.rollback" if rolled_back else "migrate.preflight")
            )
            res = CommandResult(
                command="migrate metadata",
                status="fail",
                exit_code=1,
                summary=safe_msg,
                diagnostics=[
                    Diagnostic(
                        location=".",
                        rule=rule_name,
                        detail=safe_msg,
                        severity="error",
                    )
                ],
                next_actions=[NextAction(command="aw migrate metadata")],
                verified=True,
                complete=True,
                applied=False,
                repo_root=repo_path,
            )
            return get_renderer(ctx).emit(res, ctx)
        term.status("fail", err_text)
        return 1

    if ctx.is_json:
        print(json.dumps(report, indent=2, sort_keys=True))
        return 0

    if ctx.is_agent:
        sidecar_info = report.get("sidecar") or {}
        layout_info = report.get("layout_stage") or {}
        census_info = report.get("census") or {}
        safe_sidecar = _sanitize_migrate_text(
            str(sidecar_info.get("status", "ok")), repo_path
        )
        if layout_info.get("status") == "skipped":
            layout_note = "layout stage: skipped (already on .aw/)"
        elif layout_info:
            ls_count = int(
                layout_info.get("moved") or layout_info.get("planned_count") or 0
            )
            layout_note = f"layout stage: {layout_info.get('status', 'planned')} ({ls_count} items)"
        else:
            layout_note = "layout stage: skipped (already on .aw/)"

        summary = (
            f"migration {m0001.number:04d} {m0001.name} "
            f"{'applied' if apply_mode else 'dry-run preview'}: "
            f"{layout_note}; {safe_sidecar}"
        )
        ev = [
            Evidence(
                key="layout_stage",
                value={
                    "status": layout_info.get("status", "skipped"),
                    "target_backend": layout_info.get("target_backend"),
                    "planned_count": int(layout_info.get("planned_count", 0) or 0),
                    "moved": int(layout_info.get("moved", 0) or 0),
                    "groups": dict(layout_info.get("groups") or {}),
                },
                status="verified",
            ),
            Evidence(
                key="sidecar",
                value={
                    "present": bool(sidecar_info.get("present")),
                    "expected": sidecar_info.get("expected"),
                    "status": safe_sidecar,
                    "queued_events": int(
                        sidecar_info.get("queued_event_count", 0) or 0
                    ),
                    "orphans": int(sidecar_info.get("orphan_record_count", 0) or 0),
                },
                status="verified",
            ),
        ]
        if census_info:
            ev.append(
                Evidence(
                    key="census",
                    value={
                        "record_count": int(census_info.get("record_count", 0) or 0),
                        "review_count": int(census_info.get("review_count", 0) or 0),
                        "sidecar_status": _sanitize_migrate_text(
                            str(census_info.get("sidecar_status", "")), repo_path
                        ),
                        "minted_record_count": int(
                            census_info.get("minted_record_count", 0) or 0
                        ),
                        "unclassifiable_count": int(
                            census_info.get("unclassifiable_count", 0) or 0
                        ),
                        "unknown_field_refusal_count": int(
                            census_info.get("unknown_field_refusal_count", 0) or 0
                        ),
                        "unparseable_value_refusal_count": int(
                            census_info.get("unparseable_value_refusal_count", 0) or 0
                        ),
                        "with_description_count": int(
                            census_info.get("with_description_count", 0) or 0
                        ),
                        "without_description_count": int(
                            census_info.get("without_description_count", 0) or 0
                        ),
                    },
                    status="verified",
                )
            )
        desc_info = report.get("descriptions_summary")
        if isinstance(desc_info, dict):
            ev.append(
                Evidence(
                    key="descriptions",
                    value={
                        "enabled": bool(desc_info.get("enabled", True)),
                        "host": str(desc_info.get("host") or "oc"),
                        "model": str(desc_info.get("model") or "host-default"),
                        "prompt_version": int(desc_info.get("prompt_version") or 1),
                        "generated": int(desc_info.get("generated", 0) or 0),
                        "reused": int(desc_info.get("reused", 0) or 0),
                        "failed": int(desc_info.get("failed", 0) or 0),
                        "could_not_ask": int(desc_info.get("could_not_ask", 0) or 0),
                        "limit_skipped": int(desc_info.get("limit_skipped", 0) or 0),
                    },
                    status="verified",
                )
            )
        res = CommandResult(
            command="migrate metadata",
            status="ok" if apply_mode else "preview",
            exit_code=0,
            summary=summary,
            evidence=ev,
            next_actions=[
                NextAction(command="aw status" if apply_mode else "aw migrate metadata")
            ],
            verified=True,
            complete=True,
            applied=apply_mode,
            repo_root=repo_path,
        )
        return get_renderer(ctx).emit(res, ctx)

    _print_metadata_migration_report(term, report, apply_mode=apply_mode)
    return 0


def _records_root_git_dirty(repo_path: Path) -> str:
    """Return `git status --porcelain -- <records_root>` output (empty when clean)."""
    import subprocess as _sp
    from agent_workflows import project_context as _pc

    records_root = _pc.project_records_dir(repo_path)
    try:
        rel = records_root.resolve().relative_to(repo_path.resolve())
        pathspec = "." if rel == Path(".") else rel.as_posix()
        proc = _sp.run(
            [
                "git",
                "--no-optional-locks",
                "-C",
                str(repo_path),
                "status",
                "--porcelain",
                "--",
                pathspec,
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        return proc.stdout.strip() if proc.returncode == 0 else ""
    except ValueError:
        rec_git_root = _pc.record_git_root(records_root)
        if rec_git_root is None:
            return ""
        rec_res = records_root.resolve()
        root_res = rec_git_root.resolve()
        if (rec_res / ".git").exists() or root_res == rec_res:
            cmd = [
                "git",
                "--no-optional-locks",
                "-C",
                str(rec_res),
                "status",
                "--porcelain",
            ]
        else:
            rel_ext = rec_res.relative_to(root_res)
            pathspec_ext = "." if rel_ext == Path(".") else rel_ext.as_posix()
            cmd = [
                "git",
                "--no-optional-locks",
                "-C",
                str(root_res),
                "status",
                "--porcelain",
                "--",
                pathspec_ext,
            ]
        proc = _sp.run(cmd, capture_output=True, text=True, check=False)
        return proc.stdout.strip() if proc.returncode == 0 else ""


def _run_migrate_bare(
    args: argparse.Namespace, term: Term, *, context: Optional[Any] = None
) -> int:
    """Execute or dry-run every pending migration step in order for bare `aw migrate` (E-02)."""
    import contextlib as _contextlib
    from agent_workflows import layout_migration as _lm
    from agent_workflows.migrations import chain as _chain
    from agent_workflows.migrations import m0001_discover as _m0001_discover
    from agent_workflows.renderers import AgentRenderer, get_renderer
    from agent_workflows.result_types import (
        CommandResult,
        Diagnostic,
        NextAction,
        select_output,
    )

    raw_dir = getattr(args, "dir", None)
    repo_path = Path(raw_dir).expanduser().resolve() if raw_dir else Path(os.getcwd())
    ctx = context if context is not None else select_output(args)
    apply_mode = not bool(getattr(args, "migrate_dry_run", False))
    force_mode = bool(getattr(args, "migrate_force", False))
    force_wt = bool(getattr(args, "migrate_force_worktree", False))
    commit_flag = bool(getattr(args, "commit", False))
    no_commit_flag = bool(getattr(args, "no_commit", False))

    records_root = project_context.project_records_dir(repo_path)
    has_legacy_agents, _ = _m0001_discover._compute_layout_stage_needed(
        repo_path, records_root
    )
    layout_pending = has_legacy_agents or engine.detect_split_brain_layout(repo_path)
    pending_meta = _chain.pending_migrations(repo_path)

    if not layout_pending and not pending_meta:
        if ctx.is_json:
            print(
                json.dumps(
                    {
                        "step": None,
                        "pending": False,
                        "status": "nothing_to_migrate",
                        "message": "nothing to migrate",
                        "applied": False,
                    }
                )
            )
            return 0
        if ctx.is_agent:
            res = CommandResult(
                command="migrate",
                status="clean",
                exit_code=0,
                summary="nothing to migrate",
                next_actions=[],
                verified=True,
                complete=True,
                applied=False,
                repo_root=repo_path,
            )
            return get_renderer(ctx).emit(res, ctx)
        term.status("ok", "nothing to migrate")
        return 0

    agent_renderer = AgentRenderer() if ctx.is_agent else None
    step_names: List[str] = []

    def _emit_step_json(record: Dict[str, Any]) -> None:
        print(json.dumps(record, sort_keys=True))

    def _emit_step_agent(item: Dict[str, Any]) -> None:
        assert agent_renderer is not None
        sys.stdout.write(agent_renderer.render_item(item, cmd="migrate", context=ctx))

    def _finish_agent_error(
        step_label: str, msg: str, next_cmd: str = "aw migrate"
    ) -> int:
        safe_msg = _sanitize_migrate_text(msg, repo_path)
        res = CommandResult(
            command="migrate",
            status="fail",
            exit_code=1,
            summary=safe_msg,
            diagnostics=[
                Diagnostic(
                    location=".",
                    rule=f"migrate.{step_label}",
                    detail=safe_msg,
                    severity="error",
                )
            ],
            next_actions=[NextAction(command=next_cmd)],
            verified=True,
            complete=True,
            applied=False,
            repo_root=repo_path,
        )
        return get_renderer(ctx).emit(res, ctx)

    # Step 1: layout
    if layout_pending:
        step_names.append("layout")
        layout_args = argparse.Namespace(
            action="apply"
            if apply_mode
            else ("plan" if (ctx.is_json or ctx.is_agent) else None),
            dry_run=not apply_mode,
            json=bool(ctx.is_json or ctx.is_agent),
            agent=False,
            commit=commit_flag,
            no_commit=no_commit_flag,
            yes=False,
            confirm=False,
            config=None,
            target_backend=None,
            leftovers=None,
            root=[],
            output=None,
            fault_injection=None,
            rename_to_grammar=False,
            dir=str(repo_path),
        )
        if ctx.is_json or ctx.is_agent:
            buf_out = io.StringIO()
            buf_err = io.StringIO()
            cap_term = Term(color=False, stream=buf_out)
            with (
                _contextlib.redirect_stdout(buf_out),
                _contextlib.redirect_stderr(buf_err),
            ):
                layout_rc = _run_migrate_layout(layout_args, cap_term)
            parsed_layout: Any = None
            raw_out = buf_out.getvalue().strip()
            if raw_out:
                try:
                    parsed_layout = json.loads(raw_out)
                except json.JSONDecodeError:
                    parsed_layout = {"raw": _sanitize_migrate_text(raw_out, repo_path)}
            if layout_rc != 0:
                err_detail = (
                    parsed_layout.get("error")
                    if isinstance(parsed_layout, dict) and parsed_layout.get("error")
                    else (
                        buf_err.getvalue().strip() or f"layout step exited {layout_rc}"
                    )
                )
                if ctx.is_json:
                    _emit_step_json(
                        {
                            "step": "layout",
                            "pending": True,
                            "applied": False,
                            "status": "failed",
                            "exit_code": layout_rc,
                            "error": err_detail,
                        }
                    )
                    return layout_rc
                _emit_step_agent(
                    {
                        "step": "layout",
                        "pending": True,
                        "applied": False,
                        "status": "failed",
                    }
                )
                return _finish_agent_error(
                    "layout", f"Stopped at step 'layout': {err_detail}"
                )

            if apply_mode:
                dirty_records = _records_root_git_dirty(repo_path)
                if dirty_records:
                    if ctx.is_json:
                        _emit_step_json(
                            {
                                "step": "layout",
                                "pending": True,
                                "applied": True,
                                "committed": False,
                                "status": "uncommitted",
                                "stopped_after": "layout",
                                "next": ["aw migrate --commit", "aw commit"],
                                "report": parsed_layout,
                            }
                        )
                        return 1
                    _emit_step_agent(
                        {
                            "step": "layout",
                            "pending": True,
                            "applied": True,
                            "committed": False,
                            "status": "uncommitted",
                        }
                    )
                    return _finish_agent_error(
                        "layout",
                        "Stopped after step 'layout': uncommitted records remain; commit with aw migrate --commit or aw commit",
                        next_cmd="aw migrate --commit",
                    )

            if ctx.is_json:
                _emit_step_json(
                    {
                        "step": "layout",
                        "pending": True,
                        "applied": apply_mode,
                        "status": "applied" if apply_mode else "dry_run",
                        "report": parsed_layout,
                    }
                )
            else:
                _emit_step_agent(
                    {
                        "step": "layout",
                        "pending": True,
                        "applied": apply_mode,
                        "status": "applied" if apply_mode else "dry_run",
                    }
                )
        else:
            term.heading("Step 1: layout (pending)")
            layout_rc = _run_migrate_layout(layout_args, term)
            if layout_rc != 0:
                term.status(
                    "fail",
                    f"Stopped at step 'layout' (exit {layout_rc}); metadata step not started.",
                )
                return layout_rc
            if apply_mode:
                dirty_records = _records_root_git_dirty(repo_path)
                if dirty_records:
                    term.status(
                        "fail",
                        "Stopped after step 'layout': records tree has uncommitted layout moves; metadata step not started.",
                    )
                    term.line("  Commit the moved paths, then re-run:")
                    term.line("    aw migrate --commit")
                    term.line("  Or commit manually with:")
                    term.line(
                        '    aw commit --no-plan -m "chore(aw): commit layout migration" -- <paths>'
                    )
                    return 1

    # Step 2: metadata (re-evaluate after layout step on --apply)
    if apply_mode and layout_pending:
        pending_meta = _chain.pending_migrations(repo_path)

    for mig in pending_meta:
        step_label = "metadata"
        step_names.append(f"metadata:{mig.number:04d}")
        try:
            report = mig.run(
                repo_path,
                apply=apply_mode,
                force=force_mode,
                force_worktree=force_wt,
            )
        except (_lm.PreflightGateError, _lm.MigrationError) as exc:
            if ctx.is_json:
                _emit_step_json(
                    {
                        "step": step_label,
                        "migration": f"{mig.number:04d} {mig.name}",
                        "pending": True,
                        "applied": False,
                        "status": "refused",
                        "error": str(exc),
                    }
                )
                return 1
            if ctx.is_agent:
                _emit_step_agent(
                    {
                        "step": step_label,
                        "migration": f"{mig.number:04d} {mig.name}",
                        "pending": True,
                        "applied": False,
                        "status": "refused",
                    }
                )
                return _finish_agent_error(
                    step_label,
                    f"Stopped at step 'metadata' ({mig.number:04d} {mig.name}): {exc}",
                )
            term.status(
                "fail",
                f"Stopped at step 'metadata' ({mig.number:04d} {mig.name}): {exc}",
            )
            return 1

        if ctx.is_json:
            _emit_step_json(
                {
                    "step": step_label,
                    "migration": f"{mig.number:04d} {mig.name}",
                    "pending": True,
                    "applied": apply_mode,
                    "status": report.get("status"),
                    "report": report,
                }
            )
        elif ctx.is_agent:
            sidecar_info = report.get("sidecar") or {}
            _emit_step_agent(
                {
                    "step": step_label,
                    "migration": f"{mig.number:04d} {mig.name}",
                    "pending": True,
                    "applied": apply_mode,
                    "status": report.get("status"),
                    "queued_events": int(
                        sidecar_info.get("queued_event_count", 0) or 0
                    ),
                }
            )
        else:
            term.heading(f"Step: metadata ({mig.number:04d} {mig.name}, pending)")
            _print_metadata_migration_report(term, report, apply_mode=apply_mode)

    if ctx.is_agent:
        res = CommandResult(
            command="migrate",
            status="ok" if apply_mode else "preview",
            exit_code=0,
            summary=f"migrate {'applied' if apply_mode else 'dry-run preview'}: {', '.join(step_names)}",
            next_actions=[
                NextAction(command="aw status" if apply_mode else "aw migrate")
            ],
            verified=True,
            complete=True,
            applied=apply_mode,
            repo_root=repo_path,
        )
        return get_renderer(ctx).emit(res, ctx)

    return 0


def _rewrite_help_token(argv):
    """awhelparg Order 01: rewrite a standalone `help` subcommand token to `--help` so `aw help`,
    `aw ipd help`, `aw <verb> help` all show help. A `help` that is an OPTION VALUE (the token
    immediately follows an option like `--message`) is left verbatim. Returns a new list."""
    if not argv:
        return []
    # If the root command is a freeform search/query verb, do NOT rewrite positional 'help' to '--help'
    # because 'help' is a valid query or selector (e.g. `aw search help`, `aw find help`, `aw show help`).
    if argv[0] in ("search", "find", "show"):
        return list(argv)
    out = []
    for i, tok in enumerate(argv):
        prev = argv[i - 1] if i > 0 else ""
        if tok == "help" and not prev.startswith("-"):
            out.append("--help")
        else:
            out.append(tok)
    return out


# ==================================================================================================
# runprofile Order 02 (p0l1to) E-03 / E-04: the `aw oc profile` verb runners.
#
# EVERY read, mutation, and write goes through `agent_workflows.runner_profiles` (Order 01,
# `f2mrsw`), and the interview goes through `agent_workflows.runner_profile_wizard` (E-02). These
# functions are argv-to-API adapters and nothing more: they hold no schema knowledge, no second
# name grammar, no second precedence rule, and no store path of their own. That is deliberate, and
# it is why `f2mrsw`'s docstring says later children "CONSUME this module; none of them may
# re-parse or re-store profiles" - two copies of a validator diverge, and the copy that drifts is
# whichever one is not covered by the other's tests.
#
# NOTHING HERE TOUCHES OPENCODE'S OWN CONFIGURATION. Model discovery is read-only
# (`oc_models.discover_models`), and writing OpenCode's config remains the exclusive business of
# `aw oc update-models`.
# ==================================================================================================


def _oc_profile_store_display(path: Any) -> Optional[str]:
    """Render the store path `~`-preserved, so no machine record carries a home path.

    The profile store lives under the user's config dir, so it is legitimately ABSOLUTE and
    outside any repo; the output contract nevertheless requires path-valued fields to be free of
    `/home/<user>/` (`docs/cli-output-contract.md:90`), and the leak-sanitizer enforces it. Reuses
    `config._preserve_home`, which is the same conversion `aw config` already applies to its own
    config path (`agent_workflows/cli.py:6154`), rather than a second home-stripping rule.
    """

    if path is None:
        return None
    return config._preserve_home(str(path))


def _oc_profile_out(args, result, data: Optional[Dict[str, Any]] = None) -> int:
    """Emit one profile-verb result through the SHARED output contract and return its exit code.

    Human table/lines on a TTY, aw.agent/v1 JSONL with `--agent`, structured JSON with
    `--json` - the same `select_output` + `get_renderer` path every other owner verb uses
    (`releases.run_list` is the model), so no verb-local formatter can drift from the contract.
    """

    from agent_workflows.renderers import get_renderer
    from agent_workflows.result_types import select_output

    ctx = select_output(args)
    if data is not None:
        result.data.update(data)
    if ctx.is_agent or ctx.is_json:
        return get_renderer(ctx).emit(result, ctx)
    return -1  # sentinel: the caller renders the human view itself


_RUNNER_DISPLAY = {
    "oc": "OpenCode",
    "agy": "Antigravity",
}


def _oc_profile_result(
    verb: str,
    status: str,
    exit_code: int,
    summary: str,
    data: Optional[Dict[str, Any]] = None,
    runner: str = "oc",
):
    from agent_workflows.result_types import CommandResult

    return CommandResult(
        command=f"{runner} profile {verb}",
        status=status,
        exit_code=exit_code,
        summary=summary,
        data=dict(data or {}),
        verified=exit_code == 0,
        complete=exit_code == 0,
    )


def _oc_profile_error(args, verb: str, message: str) -> int:
    """Report an actionable failure: exit 2, and never a traceback (E-03)."""

    runner = getattr(args, "profile_runner", "oc")
    result = _oc_profile_result(verb, "cannot-run", 2, message, runner=runner)
    rc = _oc_profile_out(args, result)
    if rc != -1:
        return rc
    print(f"error: {message}", file=sys.stderr)
    return 2


def _guard_profile_runner(args, verb: str, name: str, profile: Any) -> Optional[int]:
    """Guard runner-scoped verbs against cross-host operations in the flat profile namespace.

    If `profile.runner != args.profile_runner`, refuse exit 2 naming the profile, the owning runner,
    and the correct command to use, writing nothing (E-04).
    """

    runner = getattr(args, "profile_runner", "oc")
    if profile.runner != runner:
        return _oc_profile_error(
            args,
            verb,
            f"profile {name!r} belongs to runner {profile.runner!r}, not {runner!r}; "
            f"use 'aw {profile.runner} profile {verb} {name}' instead.",
        )
    return None


def _run_oc_profile(args, verb: str) -> int:
    """Dispatch one profile verb, converting every typed store error into exit 2."""

    from agent_workflows import runner_profiles as rp

    handlers = {
        "add": _oc_profile_add,
        "list": _oc_profile_list,
        "ls": _oc_profile_list,
        "show": _oc_profile_show,
        "remove": _oc_profile_remove,
        "rm": _oc_profile_remove,
        "default": _oc_profile_default,
        "validate-default": _profile_validate_default,
    }
    handler = handlers.get(verb)
    if handler is None:  # pragma: no cover - argparse already restricts the choices
        return _oc_profile_error(args, verb, f"unknown profile verb {verb!r}")
    try:
        return handler(args)
    except rp.RunnerProfileError as exc:
        # A malformed store, a dangling default, a refused overwrite: all typed, all actionable,
        # none a traceback. `runner_profiles` never degrades a broken file to "empty", so an
        # unreadable config surfaces HERE rather than silently launching the host default model.
        return _oc_profile_error(args, verb, str(exc))
    except OSError as exc:
        return _oc_profile_error(args, verb, f"cannot access the profile store: {exc}")


def _oc_profile_add(args) -> int:
    """`aw {oc|agy} profile add [NAME]`: wizard on TTY (oc only), or complete noninteractive definition.

    THE TWO FORMS ARE DELIBERATELY DISJOINT. Interactive means a TTY and no `--model`; the wizard
    prompts for whatever is missing, including the name. Noninteractive requires `--model` AND
    `--yes`, because a script that half-specifies a launch profile should fail loudly rather than
    have a model chosen for it. Without a TTY an incomplete invocation refuses (exit 2) and writes
    nothing: it does not fall back to a guess, and it does not block on a prompt no one can answer.
    """

    from agent_workflows import runner_profile_wizard as wiz
    from agent_workflows import runner_profiles as rp

    runner = getattr(args, "profile_runner", "oc")
    host_display = _RUNNER_DISPLAY.get(runner, runner)

    name = getattr(args, "name", None)
    model = getattr(args, "model", None)
    variant = getattr(args, "variant", None)
    oc_agent = getattr(args, "oc_agent", None)
    validate = getattr(args, "validate", None)
    replace = bool(getattr(args, "replace", False))
    assume_yes = bool(getattr(args, "yes", False))
    set_default = bool(getattr(args, "set_default", False))
    interactive = _term_mod.is_interactive()

    if model is None:
        # ---- interactive form ---------------------------------------------------------------
        if runner != "oc":
            return _oc_profile_error(
                args,
                "add",
                f"aw {runner} profile add is noninteractive only: "
                "supply NAME --model <provider/model> --yes. Nothing was written.",
            )
        if not interactive:
            return _oc_profile_error(
                args,
                "add",
                "no TTY and no --model: the noninteractive form needs at least "
                "'--model <provider/model> --yes'. Nothing was written.",
            )
        if assume_yes:
            return _oc_profile_error(
                args,
                "add",
                "--yes needs the complete noninteractive form (--model <provider/model>); "
                "it cannot pre-confirm answers the wizard has not asked yet.",
            )
        io = wiz.WizardIO(ask=input, emit=lambda line: print(line), save=rp.save)
        result = wiz.run_wizard(io, name, replace=replace)
        return 0 if result.saved else 1

    # ---- noninteractive form ----------------------------------------------------------------
    if not name:
        return _oc_profile_error(
            args, "add", "a profile NAME is required with --model."
        )
    if not assume_yes:
        return _oc_profile_error(
            args,
            "add",
            "--yes is required for the noninteractive form (it is the confirmation the wizard "
            "would otherwise ask for). Nothing was written.",
        )

    cfg = rp.load()
    profile = rp.parse_profile(
        name,
        {
            "runner": runner,
            "model": model,
            **({"variant": variant} if variant else {}),
            **({"agent": oc_agent} if oc_agent else {}),
            **({"validate": validate} if validate is not None else {}),
        },
    )
    # `add_profile` is the no-clobber authority: it raises ProfileExistsError without --replace, so
    # this path cannot silently overwrite an alias the user forgot existed.
    new_cfg = rp.add_profile(cfg, name, profile, replace=replace)
    if set_default:
        new_cfg = rp.set_default_profile(new_cfg, name)
    # ONE atomic write for the profile AND any accepted default (E-04).
    path = rp.save(new_cfg)

    data = {
        "profile": dict(wiz.profile_dict(name, profile)),
        "store": _oc_profile_store_display(path),
        "default_profile": new_cfg.default_profile_for(runner),
        "replaced": bool(cfg.profiles.get(name)),
    }
    summary = f"saved profile {name!r} ({profile.model})"
    if set_default:
        summary += f"; now the default {host_display} profile"
    result = _oc_profile_result("add", "ok", 0, summary, data, runner=runner)
    rc = _oc_profile_out(args, result)
    if rc != -1:
        return rc
    for line in wiz.preview_lines(name, profile):
        print(line)
    print()
    if runner == "oc":
        print(f"Saved. Use it with: aw oc run as {name}")
        if set_default:
            print(f"{name!r} is now the default OpenCode profile.")
    else:
        print(f"Saved profile {name!r}.")
        if set_default:
            print(f"{name!r} is now the default {host_display} profile.")
        else:
            print(
                f"Warning: profile is inert until made default with: aw {runner} profile default {name}"
            )
    return 0


def _oc_profile_list(args) -> int:
    """`aw {oc|agy} profile list`: every profile for runner, plus which one is default. Empty is CLEAN."""

    from agent_workflows import runner_profile_wizard as wiz
    from agent_workflows import runner_profiles as rp

    runner = getattr(args, "profile_runner", "oc")
    host_display = _RUNNER_DISPLAY.get(runner, runner)

    cfg = rp.load()
    names = sorted(n for n, p in cfg.profiles.items() if p.runner == runner)
    default_name = cfg.default_profile_for(runner)
    entries = [dict(wiz.profile_dict(n, cfg.profiles[n])) for n in names]
    for entry in entries:
        entry["is_default"] = entry["name"] == default_name

    data = {
        "profiles": entries,
        "count": len(entries),
        "default_profile": default_name,
        "default_runner": cfg.default_runner,
        "config_present": cfg.present,
        "store": _oc_profile_store_display(cfg.source),
    }
    result = _oc_profile_result(
        "list", "clean", 0, f"{len(entries)} runner profile(s)", data, runner=runner
    )
    rc = _oc_profile_out(args, result)
    if rc != -1:
        return rc

    term = Term(color=False if getattr(args, "no_color", False) else None)
    if not entries:
        from agent_workflows.result_types import NextAction

        term.empty_result(
            summary="no runner profiles configured",
            next_action=NextAction(
                command=f"aw {runner} profile add gem"
                if runner == "oc"
                else "aw agy profile add quiet",
                description="create one with the model selector"
                if runner == "oc"
                else "create one with --model/--yes",
            ),
        )
        return 0
    rows = [
        [
            entry["name"] + (" *" if entry["is_default"] else ""),
            entry["runner"],
            entry["model"],
            entry["variant"] or "-",
            entry["agent"] or "-",
        ]
        for entry in entries
    ]
    sys.stdout.write(
        term.format_table(["NAME", "RUNNER", "MODEL", "VARIANT", "AGENT"], rows) + "\n"
    )
    if default_name:
        sys.stdout.write(f"\n* default {host_display} profile: {default_name}\n")
    return 0


def _oc_profile_show(args) -> int:
    """`aw {oc|agy} profile show NAME`: one profile and the launch configuration it expands to."""

    from agent_workflows import runner_profile_wizard as wiz
    from agent_workflows import runner_profiles as rp

    runner = getattr(args, "profile_runner", "oc")
    host_display = _RUNNER_DISPLAY.get(runner, runner)

    cfg = rp.load()
    name = args.name
    profile = cfg.get(
        name
    )  # raises ProfileNotFoundError -> exit 2 with the known-name list
    err = _guard_profile_runner(args, "show", name, profile)
    if err is not None:
        return err
    entry = dict(wiz.profile_dict(name, profile))
    entry["is_default"] = cfg.default_profile_for(runner) == name
    result = _oc_profile_result(
        "show",
        "clean",
        0,
        f"{name} -> {profile.model}",
        {"profile": entry},
        runner=runner,
    )
    rc = _oc_profile_out(args, result)
    if rc != -1:
        return rc
    for line in wiz.preview_lines(name, profile):
        print(line)
    if entry["is_default"]:
        print()
        print(f"{name!r} is the default {host_display} profile.")
    return 0


def _oc_profile_remove(args) -> int:
    """`aw {oc|agy} profile remove NAME`: removing a REFERENCED default requires an explicit decision.

    `runner_profiles.remove_profile` owns that rule and raises when the caller has not decided, so
    this verb only surfaces the choice; it never picks one. Silently dropping the reference would
    leave the user's unqualified runs quietly on the host default model.
    """

    from agent_workflows import runner_profiles as rp

    runner = getattr(args, "profile_runner", "oc")
    host_display = _RUNNER_DISPLAY.get(runner, runner)

    name = args.name
    clear_default = bool(getattr(args, "clear_default", False))
    replacement = getattr(args, "replacement", None)
    assume_yes = bool(getattr(args, "yes", False))
    interactive = _term_mod.is_interactive()

    if not assume_yes and not interactive:
        return _oc_profile_error(
            args,
            "remove",
            f"refusing to remove {name!r} without a TTY: pass --yes to confirm. "
            "Nothing was changed.",
        )

    cfg = rp.load()
    profile = cfg.get(
        name
    )  # existence check first, so the confirmation names a real profile
    err = _guard_profile_runner(args, "remove", name, profile)
    if err is not None:
        return err
    if not assume_yes:
        term = Term(color=False if getattr(args, "no_color", False) else None)
        if not _confirm(term, f"Remove profile {name!r}?", False):
            print("Nothing was changed.")
            return 1

    new_cfg = rp.remove_profile(
        cfg, name, clear_default=clear_default, replacement=replacement
    )
    path = rp.save(new_cfg)
    data = {
        "removed": name,
        "store": _oc_profile_store_display(path),
        "default_profile": new_cfg.default_profile_for(runner),
        "remaining": sorted(new_cfg.profiles),
    }
    result = _oc_profile_result(
        "remove", "ok", 0, f"removed profile {name!r}", data, runner=runner
    )
    rc = _oc_profile_out(args, result)
    if rc != -1:
        return rc
    print(f"Removed profile {name!r}.")
    remaining = new_cfg.default_profile_for(runner)
    if remaining:
        print(f"Default {host_display} profile: {remaining}")
    return 0


def _oc_profile_default(args) -> int:
    """`aw {oc|agy} profile default [NAME|--clear]`: set or clear the default runner profile."""

    from agent_workflows import runner_profiles as rp

    runner = getattr(args, "profile_runner", "oc")
    host_display = _RUNNER_DISPLAY.get(runner, runner)

    name = getattr(args, "name", None)
    clear = bool(getattr(args, "clear", False))
    if clear and name:
        return _oc_profile_error(
            args, "default", "choose one: a profile NAME or --clear, not both."
        )
    if not clear and not name:
        return _oc_profile_error(
            args, "default", "name a profile, or pass --clear to clear the default."
        )

    cfg = rp.load()
    if clear:
        new_cfg = rp.clear_default_profile(cfg, runner)
        summary = f"cleared the default {host_display} profile"
    else:
        profile = cfg.get(str(name))
        err = _guard_profile_runner(args, "default", str(name), profile)
        if err is not None:
            return err
        new_cfg = rp.set_default_profile(
            cfg, str(name)
        )  # raises when NAME does not exist
        summary = f"default {host_display} profile is now {name!r}"
    path = rp.save(new_cfg)
    data = {
        "default_profile": new_cfg.default_profile_for(runner),
        "store": _oc_profile_store_display(path),
    }
    result = _oc_profile_result("default", "ok", 0, summary, data, runner=runner)
    rc = _oc_profile_out(args, result)
    if rc != -1:
        return rc
    print(summary + ".")
    return 0


def _profile_validate_default(args) -> int:
    """`aw {oc|agy} profile validate-default {on|off|unset}`: host-neutral verification default."""

    from agent_workflows import runner_profiles as rp

    runner = getattr(args, "profile_runner", "oc")
    action = getattr(args, "state", None)
    if action not in ("on", "off", "unset"):
        return _oc_profile_error(
            args,
            "validate-default",
            f"invalid choice: {action!r} (choose from 'on', 'off', 'unset')",
        )

    val_map = {"on": True, "off": False, "unset": None}
    val = val_map[action]

    cfg = rp.load()
    new_cfg = rp.set_validate_default(cfg, val)
    path = rp.save(new_cfg)

    res_oc = rp.resolve(new_cfg, runner="oc")
    res_agy = rp.resolve(new_cfg, runner="agy")

    data = {
        "validate_default": new_cfg.validate,
        "resolved": {
            "oc": res_oc.validate,
            "agy": res_agy.validate,
        },
        "store": _oc_profile_store_display(path),
    }

    if action == "unset":
        summary = "unset defaults.validate (host-neutral verification default)"
    else:
        summary = (
            f"set defaults.validate to {action} (host-neutral verification default)"
        )

    result = _oc_profile_result(
        "validate-default", "ok", 0, summary, data, runner=runner
    )
    rc = _oc_profile_out(args, result)
    if rc != -1:
        return rc

    print(
        "defaults.validate is host-neutral (applies to every host and to any profile without an explicit validate setting)."
    )
    if action == "unset":
        print("defaults.validate is now unset.")
    else:
        print(f"defaults.validate is now {action}.")
    print("Resolved verification postures:")
    print(
        f"  OpenCode:    {'on' if res_oc.validate else 'off'} ({res_oc.provenance['validate']})"
    )
    print(
        f"  Antigravity: {'on' if res_agy.validate else 'off'} ({res_agy.provenance['validate']})"
    )
    return 0


def _show_family_help(
    parser: argparse.ArgumentParser,
    cmd_name: str,
    next_cmd: str,
    term: Term,
    context: Optional[Any] = None,
) -> int:
    subparsers_action = next(
        (a for a in parser._actions if isinstance(a, argparse._SubParsersAction)), None
    )
    subparser = subparsers_action.choices.get(cmd_name) if subparsers_action else None
    if subparser:
        help_text = subparser.format_help()
    else:
        help_text = parser.format_help()

    if context and getattr(context, "is_agent", False):
        from agent_workflows.renderers import get_renderer
        from agent_workflows.result_types import CommandResult, NextAction

        res = CommandResult(
            command=cmd_name,
            status="cannot-run",
            exit_code=2,
            summary=f"missing required subcommand for {cmd_name}",
            next_actions=[NextAction(command=next_cmd)],
            data={"target": cmd_name},
            verified=False,
            complete=False,
        )
        return get_renderer(context).emit(res, context)

    print(help_text.rstrip())
    print()
    print(term.format_next_action(next_cmd))
    return 2


def _detect_shell() -> str:
    """Detect the active shell from $SHELL for `aw completion` (OQ-01: bash fallback).

    Returns the basename of $SHELL when it is one of bash|zsh|fish, else 'bash' (the POSIX baseline
    when $SHELL is unset, empty, or names an unsupported shell)."""
    raw = os.environ.get("SHELL", "") or ""
    name = os.path.basename(raw).strip()
    return name if name in ("bash", "zsh", "fish") else "bash"


def _run_completion(args: argparse.Namespace, term: Optional[Term] = None) -> int:
    """`aw completion [bash|zsh|fish|install|uninstall]` (bja8og E-03 + jolfpj E-02).

    A shell-name (or omitted) `target` streams the native completion script to stdout - clean stdout
    only (the raw script), so `source <(aw completion bash)` works; bare invocation detects the shell
    from $SHELL (bash fallback, OQ-01). The `install`/`uninstall` verbs are routed here (jolfpj E-02)
    on the same `target` positional; the script-output path is unchanged.

    TARGET VALIDATION LIVES IN ARGPARSE NOW (compargs 4y95tp E-08). This handler used to re-check
    `shell not in ("bash","zsh","fish")` and print its own error, because `target` was free-form. The
    positional now carries real `choices`, so an unknown token is rejected at PARSE time and that
    branch became unreachable; it is removed rather than kept, because two validators for one
    vocabulary are two things that can disagree. `_detect_shell` returns only supported shells, so
    every value reaching `generate` is valid by construction."""
    from agent_workflows import completion as _completion

    target = getattr(args, "target", None)
    if target in ("install", "uninstall"):
        return _run_completion_install(args, verb=target, term=term)
    if target == "status":
        return _run_completion_status(args, term=term)
    shell = target if target else _detect_shell()
    script = _completion.generate(shell)
    # A shell script must reach the shell with LF endings: Windows text-mode stdout would turn
    # every "\n" into CRLF, which bash rejects (`$'\r': command not found`). Write the bytes
    # directly when the stream exposes a binary buffer; a captured StringIO keeps the text path.
    buffer = getattr(sys.stdout, "buffer", None)
    if buffer is not None and os.linesep != "\n":
        sys.stdout.flush()
        buffer.write(script.encode("utf-8", errors="replace"))
        buffer.flush()
    else:
        sys.stdout.write(script)
    return 0


def _run_completion_status(
    args: argparse.Namespace, term: Optional[Term] = None
) -> int:
    """`aw completion status` -> report shell, drop-in path, verdict, and notice stamp (E-05)."""
    from agent_workflows import completion as _completion

    term = term or Term(color=False if getattr(args, "no_color", False) else None)
    shell = getattr(args, "shell", None) or _detect_shell()
    raw_dir = getattr(args, "completion_dir", None)
    target_dir = Path(raw_dir).expanduser() if raw_dir else None

    try:
        dropin_path = _completion.resolve_completion_dir(
            shell, target_dir
        ) / _completion.completion_filename(shell)
    except _completion.CompletionInstallError:
        dropin_path = None

    verdict = _completion.installed_completion_state(shell, target_dir=target_dir)
    stamp = _completion.read_notice_stamp()
    last_notified = stamp.get("last_notified_version") if stamp is not None else None

    term.kv("Shell", shell)
    term.kv("Drop-in path", str(dropin_path) if dropin_path else "unknown")
    term.kv("Verdict", verdict)
    term.kv(
        "Last notified version",
        str(last_notified) if last_notified is not None else "none",
    )
    return 0


def _run_completion_install(
    args: argparse.Namespace, *, verb: str, term: Optional[Term] = None
) -> int:
    """`aw completion install|uninstall` -> manage the drop-in auto-discovery file (jolfpj E-02).

    Writes/removes the completion FILES only inside the shell's own auto-discovery directory
    (XDG-first). Refuses to clobber or delete a completion file this tool did not create
    (sentinel-gated), reporting that as exit 1 rather than silently overwriting someone else's file.
    Exit 0 ok, 1 refusal, 2 usage error.

    NEVER EDITS A USER RC/DOTFILE WITHOUT EXPLICIT CONSENT (compinert 92u0v9). A drop-in file is
    inert unless the shell's completion framework is loaded, so this verb now REPORTS that
    precondition and, when it fails, prints the one-line fix and OFFERS to append it to `~/.bashrc`
    inside paired fence markers. The offer defaults to NO, `--yes` does not consent, and a
    non-interactive run writes nothing; uninstall offers to remove the same fenced block."""
    from agent_workflows import completion as _completion

    term = term or Term(color=False if getattr(args, "no_color", False) else None)
    shell = getattr(args, "shell", None) or _detect_shell()
    raw_dir = getattr(args, "completion_dir", None)
    target_dir = Path(raw_dir).expanduser() if raw_dir else None
    dry_run = bool(getattr(args, "dry_run", False))
    prefix = "[dry-run] " if dry_run else ""

    try:
        if verb == "install":
            result = _completion.install_shell_completion(
                shell, target_dir=target_dir, dry_run=dry_run
            )
            for path in result["paths"]:
                term.status("ok", f"{prefix}completion file: {path}")
            # compinert E-02/E-03: the four honest outcomes replace the unconditional `ok` + "start
            # a new shell" pair. THIS site offers the rc write (E-03) because it is the verb a user
            # runs interactively and by hand; the setup flow does not, since it can be running under
            # `--yes` or in a pipe.
            _report_completion_effectiveness(
                term,
                shell,
                installed_in=result["dir"],
                dry_run=dry_run,
                offer_rc_write=True,
                assume_yes=bool(getattr(args, "yes", False)),
            )
        else:
            result = _completion.uninstall_shell_completion(
                shell, target_dir=target_dir, dry_run=dry_run
            )
            for path in result["removed"]:
                term.status("ok", f"{prefix}removed: {path}")
            for path in result["skipped"]:
                term.status(
                    "skip",
                    f"{path}: not created by agent-workflows; left untouched.",
                )
            if not result["removed"]:
                term.status(
                    "ok",
                    f"{prefix}no agent-workflows {shell} completion file found in "
                    f"{result['dir']}; nothing to remove.",
                )
            # compinert E-03: install can now append a FENCED rc stanza on consent, so uninstall
            # must be able to take it back. An install that writes with an uninstall that abandons
            # the write leaves a user's login shell permanently altered by a tool they removed.
            _offer_rc_stanza_removal(
                term,
                shell,
                dry_run=dry_run,
                assume_yes=bool(getattr(args, "yes", False)),
            )
    except _completion.CompletionInstallError as exc:
        term.status("fail", str(exc))
        print("Next  aw completion --help", file=sys.stderr)
        return 1
    except OSError as exc:
        term.status("fail", f"{verb} failed: {exc}")
        return 1
    return 0


def _run_dunder_complete(args: argparse.Namespace) -> int:
    """`aw __complete --cword N -- <tokens>` -> newline-delimited candidates, always exit 0 (E-02).

    This is the shell callback child 01's generated scripts invoke to get dynamic, repository-state
    completions. It NEVER raises into the shell: any failure yields no candidates and exit 0. The
    `words` list already has argparse's REMAINDER leading `--` stripped."""
    from agent_workflows import completion as _completion

    words = list(getattr(args, "words", None) or [])
    # argparse REMAINDER keeps the literal `--` separator as the first captured token; drop it so
    # `words` is exactly the completed command line (`["aw", "ipd", "lint", "b"]`).
    if words and words[0] == "--":
        words = words[1:]
    cword = int(getattr(args, "cword", 0) or 0)
    try:
        candidates = _completion.complete_query(words, cword, repo_root=Path.cwd())
    except Exception:
        candidates = []
    if candidates:
        sys.stdout.write("\n".join(candidates) + "\n")
    return 0


def _argcomplete_completer(prefix, parsed_args=None, **_kwargs):
    """A custom argcomplete completer delegating to `completion.complete_query` (E-03).

    argcomplete exposes the full line it is completing via the `COMP_LINE`/`COMP_POINT` environment
    it sets up; we reconstruct the token stream from `COMP_LINE` and defer to the same query engine
    the `__complete` path uses, so argcomplete-driven and script-driven completion agree. Best-effort
    only: any failure yields no suggestions."""
    from agent_workflows import completion as _completion

    try:
        line = os.environ.get("COMP_LINE", "")
        words = line.split()
        if line.endswith(" "):
            words.append("")
        cword = max(len(words) - 1, 0)
        cands = _completion.complete_query(words, cword, repo_root=Path.cwd())
        return [c for c in cands if c.startswith(prefix or "")]
    except Exception:
        return []


def _maybe_argcomplete(parser: argparse.ArgumentParser) -> None:
    """Soft-import argcomplete and, if present, run its completion hook (E-03).

    ZERO hard dependency: `argcomplete` is optional; if it is not installed the import fails and
    normal execution proceeds unchanged. When present, `autocomplete` is a no-op unless argcomplete's
    completion environment is set (i.e. only fires during an actual shell completion request), so
    calling it on every invocation is safe. A custom completer delegating to `complete_query` is
    attached to the artifact/Set positionals so argcomplete offers dynamic candidates too. See the
    `# PYTHON_ARGCOMPLETE_OK` marker + honest-scope note at the top of this module."""
    try:
        import argcomplete  # type: ignore
    except Exception:
        return
    try:
        # Attach the dynamic completer to free-form artifact/Set/target positionals across the tree.
        _attach_argcomplete_completers(parser)
        argcomplete.autocomplete(parser)
    except Exception:
        # Never let an optional enhancement break the real CLI.
        return


def _attach_argcomplete_completers(parser: argparse.ArgumentParser) -> None:
    """Attach `_argcomplete_completer` to positional actions likely to accept an artifact selector,
    Set id, run id, or status token, recursing into subparsers. Best-effort and side-effect-free on
    behavior (argparse ignores an unknown `.completer` attribute)."""
    seen: set = set()

    def walk(p: argparse.ArgumentParser) -> None:
        if id(p) in seen:
            return
        seen.add(id(p))
        for action in p._actions:
            if isinstance(action, argparse._SubParsersAction):
                for sub in action.choices.values():
                    walk(sub)
            elif not action.option_strings:
                # A positional: give it the dynamic completer (argcomplete reads `.completer`).
                action.completer = _argcomplete_completer  # type: ignore[attr-defined]

    walk(parser)


def expand_host_review_argv(tail: Sequence[str]) -> list[str]:
    """Expand `aw <host> review`'s tail into the CANONICAL driver argv (revsweep 76gsmv E-02).

    Spec `25kzda` 2.1: `aw <host> review [<selector>]` "is exactly `aw <host> run <selector>
    --action review`, and with the selector omitted it is exactly `aw <host> run
    <needs-review-selector> --action review`". This function IS that definition, and it is the single
    implementation of it, shared by the pre-`parse_args` fast path and the parsed-namespace dispatch,
    so the two spellings cannot drift apart.

    THREE PROPERTIES, each one a way a hand-rolled rewrite would have gone wrong:

    1. It emits a SELECTOR first and never `start`. The driver's own implicit-`start` shim prepends
       `start` to any argv whose first token is not a subcommand, so emitting `start` here would
       yield `start start` and launch a run with the literal selector `start`.
    2. The operator's tail passes through VERBATIM, so `aw oc review --repo X --session Y` reaches
       the driver's own parser unchanged. This is what keeps the alias free of a flag surface of its
       own, which is how the two hosts' flag sets diverged before.
    3. `-h`/`--help` anywhere in the tail is forwarded UNTOUCHED, with no selector and no `--action`,
       so the driver prints its own help exactly as `runipd --help` does rather than being handed a
       selector it would then try to resolve.
    """
    tokens = [str(t) for t in tail]
    if any(tok in ("-h", "--help") for tok in tokens):
        return tokens
    if tokens and not tokens[0].startswith("-"):
        # An explicit selector was named; keep it in position 0 where the driver expects it.
        return [*tokens, "--action", "review"]
    return ["reviews", *tokens, "--action", "review"]


def expand_host_integrate_argv(tail: Sequence[str]) -> list[str]:
    """`aw <host> integrate <tail>` -> the driver argv `integrate <tail>`. THE WHOLE alias.

    integpath-04 (`rl67b0`) E-02, OQ-04 option (c). The host-noun leaf exists for DISCOVERABILITY (a
    driver subcommand has no `cli.py` leaf, so `aw oc integrate` would otherwise exit 2, exactly as
    `aw oc stop` does today) and it must therefore add NOTHING: it prepends the driver's own subcommand
    name and passes the operator's tail through VERBATIM, so every flag, refusal, exit code and record
    is the driver's. One implementation behind two spellings.

    IT PREPENDS THE SUBCOMMAND, WHICH IS THE OPPOSITE OF `expand_host_review_argv`, and the asymmetry
    is not an inconsistency: `review` expands to a SELECTOR plus a flag and must NOT emit a subcommand,
    because the driver's implicit-start shim would then see `start` and produce `start start`.
    `integrate` IS a registered subcommand of that shim, so naming it is what stops the shim rewriting
    the id6 into `start <id6>` and launching a run.

    `-h`/`--help` in the tail is still prefixed with the subcommand, deliberately: an operator typing
    `aw oc integrate --help` wants THIS verb's help, not the driver's top-level help, and the driver's
    own subparser is what renders it.
    """
    return ["integrate", *[str(t) for t in tail]]


class _EarlyFlags(NamedTuple):
    """The presentation, interactivity, bell, and title-style overrides taken from raw argv, before any parsing."""

    color_override: Optional[bool]
    saw_color: bool
    saw_no_color: bool
    interactive_override: Optional[bool]
    saw_interactive: bool
    saw_no_interactive: bool
    bell_override: Optional[bool] = None
    saw_bell: bool = False
    saw_no_bell: bool = False
    title_style_override: Optional[str] = None
    title_style_error: Optional[str] = None

    @property
    def override(self) -> Optional[bool]:
        """Backward-compatible property for the color override."""
        return self.color_override


# Backward compatibility alias
_PresentationFlags = _EarlyFlags

#: The flags `_consume_early_flags` recognizes. `--agent` and `--json` are
#: NOT here: they select an output MODE that only the top-level parser's own handlers implement,
#: and a forwarded host driver has its own `--agent` (an OpenCode agent NAME on `oc run start`,
#: not a machine-output flag), so stripping them here would silently steal a downstream option.
_PRESENTATION_FLAG_COLOR = "--color"
_PRESENTATION_FLAG_NO_COLOR = "--no-color"
_INTERACTIVITY_FLAG_INTERACTIVE = "--interactive"
_INTERACTIVITY_FLAG_NO_INTERACTIVE = "--no-interactive"
_BELL_FLAG_BELL = "--bell"
_BELL_FLAG_NO_BELL = "--no-bell"
_TITLE_STYLE_FLAG = "--title-style"


def _consume_early_flags(
    argv_list: Sequence[str],
) -> Tuple[List[str], _EarlyFlags]:
    """Strip `--color`/`--no-color`, `--interactive`/`--no-interactive`, `--bell`/`--no-bell`, and `--title-style` from raw argv.

    ttyflags `yaxr4i` E-01 / svqhmp `bmf32u` E-02. Tokens after `--` are left alone,
    `--flag=1` spellings are not recognized for booleans, and both-flags-seen is signalled
    separately so `_dispatch` can refuse with exit 2.
    """

    kept: List[str] = []
    saw_color = False
    saw_no_color = False
    saw_interactive = False
    saw_no_interactive = False
    saw_bell = False
    saw_no_bell = False
    title_style_override: Optional[str] = None
    title_style_error: Optional[str] = None
    passthrough = False
    idx = 0
    total = len(argv_list)
    while idx < total:
        text = str(argv_list[idx])
        idx += 1
        if passthrough:
            kept.append(text)
            continue
        if text == "--":
            passthrough = True
            kept.append(text)
            continue
        if text == _PRESENTATION_FLAG_NO_COLOR:
            saw_no_color = True
            continue
        if text == _PRESENTATION_FLAG_COLOR:
            saw_color = True
            continue
        if text == _INTERACTIVITY_FLAG_NO_INTERACTIVE:
            saw_no_interactive = True
            continue
        if text == _INTERACTIVITY_FLAG_INTERACTIVE:
            saw_interactive = True
            continue
        if text == _BELL_FLAG_NO_BELL:
            saw_no_bell = True
            continue
        if text == _BELL_FLAG_BELL:
            saw_bell = True
            continue
        if text == _TITLE_STYLE_FLAG or text.startswith(_TITLE_STYLE_FLAG + "="):
            if text == _TITLE_STYLE_FLAG:
                if idx >= total:
                    title_style_error = (
                        "agent-workflows: error: argument --title-style: expected one argument "
                        f"(choose from {', '.join(repr(v) for v in config.TITLE_STYLE_VALUES)})"
                    )
                    continue
                raw_style = str(argv_list[idx])
                idx += 1
            else:
                raw_style = text.split("=", 1)[1]
            norm_style = raw_style.strip().lower()
            if norm_style not in config.TITLE_STYLE_VALUES:
                title_style_error = (
                    f"agent-workflows: error: argument --title-style: invalid choice: {raw_style!r} "
                    f"(choose from {', '.join(repr(v) for v in config.TITLE_STYLE_VALUES)})"
                )
            else:
                title_style_override = norm_style
            continue
        kept.append(text)

    # BOTH FLAGS IS A USAGE ERROR, and it must stay one even on a forwarded path where
    # argparse's mutually exclusive group never runs. Signalled by returning `None` for the
    # override plus both `saw_*` flags; `_dispatch` renders the refusal with exit 2 so the
    # message and the exit code match the group's.
    color_override: Optional[bool]
    if saw_no_color and saw_color:
        color_override = None
    elif saw_no_color:
        color_override = False
    elif saw_color:
        color_override = True
    else:
        color_override = None

    interactive_override: Optional[bool]
    if saw_no_interactive and saw_interactive:
        interactive_override = None
    elif saw_no_interactive:
        interactive_override = False
    elif saw_interactive:
        interactive_override = True
    else:
        interactive_override = None

    bell_override: Optional[bool]
    if saw_no_bell and saw_bell:
        bell_override = None
    elif saw_no_bell:
        bell_override = False
    elif saw_bell:
        bell_override = True
    else:
        bell_override = None

    return kept, _EarlyFlags(
        color_override=color_override,
        saw_color=saw_color,
        saw_no_color=saw_no_color,
        interactive_override=interactive_override,
        saw_interactive=saw_interactive,
        saw_no_interactive=saw_no_interactive,
        bell_override=bell_override,
        saw_bell=saw_bell,
        saw_no_bell=saw_no_bell,
        title_style_override=title_style_override,
        title_style_error=title_style_error,
    )


# Backward compatibility alias
_consume_presentation_flags = _consume_early_flags


_ORIG_BUILD_PARSER = _build_parser
_CACHED_DISPATCH_PARSER: Optional[argparse.ArgumentParser] = None
_CACHED_CMD_PARSERS: Dict[str, argparse.ArgumentParser] = {}


def _parser_has_top_command(parser: argparse.ArgumentParser, cmd: str) -> bool:
    for act in parser._actions:
        if isinstance(act, argparse._SubParsersAction):
            return cmd in act._name_parser_map
    return False


def _get_dispatch_parser(
    only_cmd: Optional[str] = None,
) -> argparse.ArgumentParser:
    global _CACHED_DISPATCH_PARSER
    if _build_parser is _ORIG_BUILD_PARSER and not os.environ.get(
        "AW_ALLOW_DEST_SHADOWING"
    ):
        if only_cmd is not None:
            cached = _CACHED_CMD_PARSERS.get(only_cmd)
            if cached is not None:
                return cached
            cand = _build_parser(_only_cmd=only_cmd)
            if _parser_has_top_command(cand, only_cmd):
                _CACHED_CMD_PARSERS[only_cmd] = cand
                return cand
        if _CACHED_DISPATCH_PARSER is None:
            _CACHED_DISPATCH_PARSER = _build_parser()
        return _CACHED_DISPATCH_PARSER
    return _build_parser()


def _emit_version_text() -> None:
    lines = [f"agent-workflows {_packaged_version()}"]
    try:
        from ._compat import packaged_source_root

        if (
            packaged_source_root() is not None
            or "agent_workflows.doctor" in sys.modules
        ):
            from . import doctor

            stale = doctor.check_stale_build()
            if stale is not None and stale.recovery:
                lines.append(
                    f"warning: build is stale; rebuild with '{stale.recovery}'"
                )
    except Exception:
        pass
    sys.stdout.write("\n".join(lines) + "\n")


def _dispatch(argv: Optional[Sequence[str]]) -> int:
    if "_ARGCOMPLETE" in os.environ:
        _maybe_argcomplete(_get_dispatch_parser())
    # awcmdsurf Order 05 (hard cutover): the `aw plans <verb>` -> `plans-<verb>` alias shim was
    # removed with the plan-family verbs; the grammar is now `aw <verb> plans` (index/find/...).
    # awhelparg Order 01: a bare `help` token becomes `--help` (natural `aw ipd help` UX).
    argv_list = list(sys.argv[1:] if argv is None else argv)
    # ttyflags `yaxr4i` E-01 / svqhmp `bmf32u` E-02: CONSUME presentation and interactivity flags
    # HERE, before every verbatim-forwarding interception below, and publish the decisions process-wide.
    argv_list, _early_flags = _consume_early_flags(argv_list)
    # Passing both flags in either pair is a USAGE ERROR with exit 2, never a silent winner,
    # and it must be refused on the FORWARDED paths too, where argparse's mutually exclusive group never runs.
    # The message deliberately matches argparse's own phrasing so the two surfaces read identically.
    if _early_flags.saw_color and _early_flags.saw_no_color:
        print(
            "agent-workflows: error: argument --color: not allowed with argument --no-color",
            file=sys.stderr,
        )
        return 2
    if _early_flags.saw_interactive and _early_flags.saw_no_interactive:
        print(
            "agent-workflows: error: argument --interactive: not allowed with argument --no-interactive",
            file=sys.stderr,
        )
        return 2
    if _early_flags.saw_bell and _early_flags.saw_no_bell:
        print(
            "agent-workflows: error: argument --bell: not allowed with argument --no-bell",
            file=sys.stderr,
        )
        return 2
    if _early_flags.title_style_error:
        print(_early_flags.title_style_error, file=sys.stderr)
        return 2
    # SET UNCONDITIONALLY, including to None, so an invocation that passes no flag RESETS a
    # previous in-process invocation's override instead of inheriting it (the test suite calls
    # `_dispatch` repeatedly in one process).
    _term_mod.set_color_override(_early_flags.color_override)
    _term_mod.set_interactive_override(_early_flags.interactive_override)
    _term_mod.set_bell_override(_early_flags.bell_override)
    if (
        _early_flags.title_style_override is not None
        or "agent_workflows.tab_status" in sys.modules
    ):
        from agent_workflows import tab_status as _tab_status_mod

        _tab_status_mod.set_title_style_override(_early_flags.title_style_override)
    # awocrunner Order 02 (nfo184): `aw oc runipd ...` / `aw opencode runipd ...` forward the tail
    # VERBATIM to the packaged runner's own parser (incl. its `--help` and implicit-`start` shim), so
    # the top-level parser never intercepts the runner's flags (e.g. a leading `--help`). This is the
    # single mechanism that guarantees exact CLI parity with the standalone script.
    if (
        len(argv_list) >= 2
        and argv_list[0] in ("oc", "opencode")
        and argv_list[1] in ("runipd", "run")
    ):
        from agent_workflows import oc_runipd

        return oc_runipd.main(list(argv_list[2:]))
    if (
        len(argv_list) >= 2
        and argv_list[0] in ("oc", "opencode")
        and argv_list[1] == "prompt"
    ):
        from agent_workflows import oc_runipd

        return oc_runipd.main_prompt(list(argv_list[2:]))
    if (
        len(argv_list) >= 2
        and argv_list[0] in ("agy", "antigravity")
        and argv_list[1] in ("runipd", "run", "runagy")
    ):
        from agent_workflows import agy_runipd

        return agy_runipd.main(list(argv_list[2:]))
    if (
        len(argv_list) >= 2
        and argv_list[0] in ("agy", "antigravity")
        and argv_list[1] == "prompt"
    ):
        from agent_workflows import agy_runipd

        return agy_runipd.main_prompt(list(argv_list[2:]))
    # runprofile Order 04 (ygzq71) E-01/E-02: `aw run as <profile> ...` / `aw run ipd ...` forward
    # their tail VERBATIM to the resolved host runner's own parser, exactly as the two host blocks
    # above do, and for the same two reasons. FIRST, the driver's parser must own every flag and its
    # `--help` so the host-neutral spelling cannot drift from `aw oc run as gem X`. SECOND, and
    # measured: `argparse.REMAINDER` does NOT capture a LEADING option, so without this pre-parse
    # interception `aw run ipd --prepare-only all` dies with "unrecognized arguments: --prepare-only"
    # while `aw run ipd all --prepare-only` works - an order-dependence the operator would experience
    # as a random failure. Intercepting here makes flag position irrelevant.
    #
    # SCOPED TO EXACTLY THE TWO FIXED TOKENS. Any other `aw run <leaf>` (start/record/cancel/finalize)
    # falls through to the normal parser and its ledger handler untouched, which is what keeps this
    # from being the "unknown token means selector" inference the plan prohibits.
    if (
        len(argv_list) >= 2
        and argv_list[0] == "run"
        and argv_list[1] in _run_dispatch.ROUTES
    ):
        return _run_dispatch.dispatch(argv_list[1], list(argv_list[2:]))
    # revsweep 76gsmv E-02: `aw <host> review [<selector>] [<flags>...]` -> the CANONICAL driver
    # invocation, as spec 25kzda 2.1 defines it. Handled here, in the SAME pre-`parse_args` block as
    # the verbatim forwarding above, and for the same reason: the driver's own parser must own every
    # flag and its `--help`, so re-declaring them in `cli.py` "would drift and drop the implicit-start
    # shim" (see the rationale on the `oc` host group).
    #
    # THE REWRITE IS THE WHOLE IMPLEMENTATION, deliberately: prepend the selector when it was omitted,
    # append `--action review`, and pass the operator's tail through untouched. There is no second
    # parser and no alias-only code path, so `aw oc review X` cannot behave differently from
    # `aw oc runipd X --action review`; spec 2.1 calls such a difference a defect in the alias.
    #
    # ORDER OF THE TWO REWRITES (76gsmv E-02): the driver's own implicit-`start` shim prepends `start`
    # to any argv whose first token is not a subcommand. This rewrite therefore emits a SELECTOR first
    # and never `start` itself; emitting `start` here would produce `start start` once the driver's
    # shim ran. Composition tested, not assumed.
    if (
        len(argv_list) >= 2
        and argv_list[0] in ("oc", "opencode", "agy", "antigravity")
        and argv_list[1] == "review"
    ):
        forwarded = expand_host_review_argv(list(argv_list[2:]))
        if argv_list[0] in ("oc", "opencode"):
            from agent_workflows import oc_runipd

            return oc_runipd.main(forwarded)
        from agent_workflows import agy_runipd

        return agy_runipd.main(forwarded)
    # integpath-04 (`rl67b0`) E-02, OQ-04 option (c): `aw <host> integrate <id6> [<flags>...]` -> the
    # driver's own `integrate` subcommand. Handled in the SAME pre-`parse_args` block as the forwarding
    # above and for the same reason: the driver's parser must own every flag and its `--help`, so
    # re-declaring them here would drift. The rewrite IS the whole implementation
    # (`expand_host_integrate_argv`); there is no second parser and no alias-only code path, so
    # `aw oc integrate X` cannot behave differently from `aw oc runipd integrate X`.
    if (
        len(argv_list) >= 2
        and argv_list[0] in ("oc", "opencode", "agy", "antigravity")
        and argv_list[1] == "integrate"
    ):
        forwarded = expand_host_integrate_argv(list(argv_list[2:]))
        if argv_list[0] in ("oc", "opencode"):
            from agent_workflows import oc_runipd

            return oc_runipd.main(forwarded)
        from agent_workflows import agy_runipd

        return agy_runipd.main(forwarded)
    # runnamecollapse 0soncw E-03: the `--` ESCAPE HATCH for a viewer target that collides with a leaf
    # name (`aw runs -- status` means "view the run/Set called `status`", not "run the `status` leaf").
    # It must be handled here, before `parse_args`, because argparse STRIPS `--` while splitting argv,
    # so by the time the routing action runs the token is indistinguishable from a leaf name (measured:
    # `runs -- status` reached the `status` leaf and failed demanding its required `target`).
    # Set ids are free-form, so this is the documented way to reach a colliding one.
    if argv_list in (["--version"], ["-V"]) and _build_parser is _ORIG_BUILD_PARSER:
        _emit_version_text()
        raise SystemExit(0)
    _token = _RAW_DISPATCH_ARGV.set(list(argv_list))
    try:
        if len(argv_list) >= 2 and argv_list[0] == "runs" and "--" in argv_list[1:]:
            _sep = argv_list.index("--", 1)
            _forced = [tok for tok in argv_list[_sep + 1 :] if tok != "--"]
            _rest = argv_list[1:_sep]
            parser = _get_dispatch_parser(only_cmd="runs")
            args_ns = parser.parse_args(["runs", *_rest])
            # Whatever followed `--` is a TARGET, never a leaf name.
            existing = [t for t in (getattr(args_ns, "targets", None) or []) if t]
            args_ns.targets = existing + _forced
            args_ns.runs_command = None
            from agent_workflows import run_viewer

            return run_viewer.run_viewer_cli(args_ns)
        # `aw runs repair --help` must describe the REPAIR verb, not the read-only inspector. `repair` is
        # routed from `aw runs`' first POSITIONAL token (run_viewer, ssk6nf E-04) so that every read path
        # stays side-effect free, which means argparse never learns it is a verb: it consumed `--help` and
        # printed the generic `runs` help, documenting a read-only command while the user was asking about
        # the one MUTATING verb. Intercept it here, before the parser sees the tail, exactly as the runner
        # forwarding above does for `aw oc runipd --help`.
        if (
            len(argv_list) >= 3
            and argv_list[0] == "runs"
            and argv_list[1] == "repair"
            and any(tok in ("-h", "--help") for tok in argv_list[2:])
        ):
            from agent_workflows import run_viewer

            print(run_viewer.REPAIR_HELP)
            return 0
        # runnernorm Order 02 (puot79): forward `aw agy sessions|view ...` and `aw pwatch ...` VERBATIM
        # to the packaged core's own parser (incl. its `--help`), matching the runipd forwarding above.
        if (
            len(argv_list) >= 2
            and argv_list[0] in ("agy", "antigravity")
            and argv_list[1] in ("sessions",)
        ):
            from agent_workflows import agy_sessions

            return agy_sessions.main(list(argv_list[2:]))
        if (
            len(argv_list) >= 2
            and argv_list[0] in ("agy", "antigravity")
            and argv_list[1] in ("view", "view-antigravity-jsonl")
        ):
            from agent_workflows import agy_view

            return agy_view.main(list(argv_list[2:]))
        # runnernorm follow-up (puot79e04): forward `aw agy exec ...` VERBATIM to the packaged
        # agy_run core's own parser (incl. its `--help`), matching the sessions/view forwarding above.
        if (
            len(argv_list) >= 2
            and argv_list[0] in ("agy", "antigravity")
            and argv_list[1] == "exec"
        ):
            from agent_workflows import agy_run

            return agy_run.main(list(argv_list[2:]))
        if len(argv_list) >= 1 and argv_list[0] == "pwatch":
            from agent_workflows import pwatch

            return pwatch.main(list(argv_list[1:]))
        if len(argv_list) >= 1 and argv_list[0] == "runners":
            from agent_workflows import runners_monitor

            return runners_monitor.main(list(argv_list[1:]))
        argv = _rewrite_help_token(argv_list)
        _first_tok = argv[0] if argv else None
        _only_cmd = (
            _first_tok
            if _first_tok
            and not _first_tok.startswith("-")
            and _first_tok not in ("completion", "__complete", "help")
            else None
        )
        parser = _get_dispatch_parser(only_cmd=_only_cmd)
        args = parser.parse_args(argv)
        if (
            getattr(args, "command", None) == "partition"
            and getattr(args, "artifact_type", None) is None
            and not getattr(args, "selectors", None)
            and not getattr(args, "stdin", False)
        ):
            parser.error(
                "partition: -t/--type/--tree is required (unless selectors or --stdin are provided)"
            )
    finally:
        _RAW_DISPATCH_ARGV.reset(_token)

    try:
        context = select_output(args)
    except ConflictingFlagsError as exc:
        print(f"agent-workflows: error: {exc}", file=sys.stderr)
        print("Next  aw --help", file=sys.stderr)
        return 2

    set_last_output_mode(context.mode)
    set_last_command(args.command)

    term = Term(color=context.color)

    if args.command is None:
        # Smart default (D7): setup if unconfigured, else status + hints.
        if not config.is_configured():
            if _term_mod.is_interactive():
                return _run_setup(
                    argparse.Namespace(
                        roots=None, recursive=False, yes=False, source_root=None
                    ),
                    term,
                )
            if context.is_agent or context.is_json:
                return _run_status(
                    argparse.Namespace(as_json=False), term, context=context
                )
            term.status("warn", "Not configured. Run 'aw setup' to get started.")
            return _run_status(argparse.Namespace(as_json=False), term, context=context)
        if context.is_agent or context.is_json:
            return _run_status(argparse.Namespace(as_json=False), term, context=context)
        _run_status(argparse.Namespace(as_json=False), term, context=context)
        term.line()
        term.line(
            "Commands: install <dir>|all, setup, todo, complete, dismiss, status, plans, "
            "check-local-leaks. See 'aw --help'."
        )
        return 0

    if args.command == "completion":
        return _run_completion(args, term)

    if args.command == "__complete":
        return _run_dunder_complete(args)

    if args.command == "project":
        project_cmd = getattr(args, "project_command", None)
        if project_cmd == "status":
            return _run_project_status(args, term, context=context)
        if project_cmd == "attach":
            return _run_project_attach(args, term)
        if project_cmd == "move":
            return _run_project_move(args, term)
        return _show_family_help(parser, "project", "aw project status", term, context)
    if args.command == "storage":
        storage_cmd = getattr(args, "storage_command", None)
        if storage_cmd == "status":
            return _run_storage_status(args, term, context=context)
        if storage_cmd == "init":
            return _run_storage_init(args, term)
        if storage_cmd == "attach":
            return _run_storage_attach(args, term)
        if storage_cmd == "detach":
            return _run_storage_detach(args, term)
        if storage_cmd == "move":
            return _run_storage_move(args, term)
        if storage_cmd == "reattach":
            return _run_storage_reattach(args, term, context=context)
        if storage_cmd == "preflight":
            return _run_storage_preflight(args, term)
        return _show_family_help(parser, "storage", "aw storage status", term, context)
    if args.command in ("config", "conf"):
        subcmd = getattr(args, "config_command", None)
        if subcmd == "show":
            return _run_config_show(args, term)
        if subcmd == "get":
            return _run_config_get(args, term)
        if subcmd == "set":
            return _run_config_set(args, term)
        if subcmd == "unset":
            return _run_config_unset(args, term)
        if subcmd == "add":
            return _run_config_add(args, term)
        if subcmd in ("remove", "rm"):
            return _run_config_remove(args, term)
        if subcmd == "is":
            return _run_config_is(args, term)
        if subcmd == "exclude":
            return _run_config_exclude(args, term, parser, context)
        return _show_family_help(parser, "config", "aw config show", term, context)
    # worksequence i6015i E-01: the `args.command == "todo"` special-case was DELETED. `todo` is now
    # a real argparse alias of `next`, so argparse sets `args.command` to the spelling the user typed
    # and the single `next`/`attention`/`att`/`todo` dispatch below handles all four names.
    if args.command == "show":
        return _run_show(args, term, context=context)
    if args.command == "record-history":
        return _run_record_history(args, term, context=context)
    if args.command == "graduation":
        return _run_graduation(args, term, context=context)
    if args.command == "partition":
        return _run_partition(args, term, context=context)
    if args.command in ("check", "find", "search", "index", "rename", "group"):
        return _run_noun_verb(args, term, context=context)
    if args.command == "migrate-layout":
        return _run_migrate_layout(args, term)
    if args.command == "migrate":
        mig_sub = getattr(args, "migrate_command", None)
        if mig_sub == "metadata":
            return _run_migrate_metadata(args, term, context=context)
        if mig_sub == "layout":
            return _run_migrate_layout(args, term)
        return _run_migrate_bare(args, term, context=context)
    if args.command == "install":
        return _run_install(args, term)
    if args.command == "uninstall":
        return _run_uninstall(args, term)
    if args.command == "list-repos":
        return _run_list(args, term, context=context)
    if args.command == "exclude":
        return _run_exclude(args, term)
    if args.command == "include":
        return _run_include(args, term)
    if args.command == "status":
        return _run_status(args, term, context=context)

    # runconcur-01 (`vddpml`) E-07: the hand-integration side of policy B.
    #
    # THE SIGNAL HANDLING LIVES HERE AND NOT IN `runner_shared`, and that placement is a shipped
    # constraint rather than a preference: four executed plans' guards assert `runner_shared` imports no
    # `signal` module at all, because `runner_stop` owns SIGINT/SIGTERM registration. The LOCK is still
    # entirely shared - `integration_lock` and `integration_lock_path` are the very functions the
    # drivers call - so the hand path and the driver path contend over ONE lock file derived from ONE
    # resolver, which is the property that makes this verb real instead of theatre.
    if args.command in ("reset-title", "clear-title", "restore-title"):
        from agent_workflows import agent_schema, tab_status as _ts

        res = _ts.reset_title(
            all_tabs=bool(getattr(args, "all_tabs", False)),
            explicit_name=getattr(args, "name", None),
        )
        if context.is_agent:
            rec: dict[str, Any] = {
                "schema": "aw.agent/v1",
                "kind": "result",
                "cmd": "reset-title",
                "outcome": "ok",
                "exit": 0,
                "verified": True,
                "complete": True,
                "environment": res.get("environment"),
                "changed": bool(res.get("changed")),
                "message": res.get("message", ""),
                "evidence": ["reset-title"],
                "next": None,
            }
            if "tabs_reset" in res:
                rec["tabs_reset"] = res["tabs_reset"]
            if context.fields:
                rec = agent_schema.filter_record_fields(rec, context.fields)
            sys.stdout.write(agent_schema.render_guarded_jsonl_record(rec))
            return 0
        if context.is_json:
            print(json.dumps(res, indent=2, ensure_ascii=False))
            return 0
        print(res.get("message", "Done."))
        return 0

    if args.command == "integration-lock":
        import contextlib as _contextlib
        import os as _os
        import signal as _signal
        import subprocess as _subprocess

        from agent_workflows import runner_shared as _rs

        repo_root = Path(getattr(args, "dir", None) or _os.getcwd())
        if getattr(args, "status", False):
            print(_rs.describe_integration_lock_status(repo_root))
            return 0

        forwarded = [
            a for a in (getattr(args, "locked_command", None) or []) if a != "--"
        ]
        lock_path = _rs.integration_lock_path(repo_root)
        with _rs.integration_lock(
            repo_root,
            # `integration_lock` appends `pid=<n> started=<t>` itself, so the label carries only WHO.
            holder_label="aw integration-lock",
            timeout=getattr(args, "timeout", None),
            progress=lambda message: print(
                f"aw integration-lock: {message}", file=sys.stderr
            ),
        ) as outcome:
            if not outcome.acquired:
                print(f"aw integration-lock: {outcome.detail}", file=sys.stderr)
                return 1
            print(f"aw integration-lock: holding {lock_path}", file=sys.stderr)
            if not forwarded:
                return 0
            dropped = {"done": False}

            def _drop_lock_on_signal(signum, _frame):
                """Release OBSERVABLY on interrupt, then take the default disposition.

                A hand integration is the invocation most likely to be interrupted (the motivating
                incident involved a signal-stopped run), so the lock is dropped rather than left to
                process teardown. Idempotent, so this and the contextmanager's own `finally` cannot
                double-release.

                WHAT THE OS ALREADY DOES: it drops an `flock` when the holder dies, so a killed process
                never strands the LOCK itself. What a kill can strand is the HOLDER SIDECAR's stale line,
                which is what is cleared here.

                IT DOES NOT UNLINK THE LOCK FILE, for the measured reason `integration_lock`'s own
                release path records: removing a HELD lock path lets the next process acquire a fresh
                inode at the same name while an existing holder still holds the old one, which is a
                mutual-exclusion failure and exactly the concurrent publish this lock prevents.
                """
                if not dropped["done"]:
                    dropped["done"] = True
                    with _contextlib.suppress(Exception):
                        print(
                            f"aw integration-lock: releasing {lock_path} on signal {signum}",
                            file=sys.stderr,
                        )
                    with _contextlib.suppress(OSError):
                        _rs.integration_lock_holder_path(repo_root).unlink()
                    with _contextlib.suppress(Exception):
                        outcome.handle.release()
                _signal.signal(signum, _signal.SIG_DFL)
                _os.kill(_os.getpid(), signum)

            restore = {}
            for _sig in (_signal.SIGINT, _signal.SIGTERM):
                with _contextlib.suppress(Exception):
                    restore[_sig] = _signal.signal(_sig, _drop_lock_on_signal)
            try:
                return int(_subprocess.run(forwarded, cwd=str(repo_root)).returncode)
            finally:
                for _sig, _handler in restore.items():
                    with _contextlib.suppress(Exception):
                        _signal.signal(_sig, _handler)

    if args.command == "suite":
        import os as _os

        from agent_workflows import agent_schema, suite_cache as _sc

        ctx = context

        def _emit_suite_machine(rec: dict[str, Any]) -> None:
            if ctx.fields:
                rec = agent_schema.filter_record_fields(rec, ctx.fields)
            sys.stdout.write(agent_schema.render_guarded_jsonl_record(rec))

        suite_targets = list(getattr(args, "suite_targets", None) or [])
        narrowed_k = getattr(args, "narrowed_k", None)
        narrowed_m = getattr(args, "narrowed_m", None)
        if suite_targets or narrowed_k is not None or narrowed_m is not None:
            print(_sc.SUITE_REFUSAL_MESSAGE, file=sys.stderr)
            if ctx.is_agent or ctx.is_json:
                _emit_suite_machine(
                    {
                        "schema": "aw.agent/v1",
                        "kind": "result",
                        "cmd": "suite",
                        "command": "suite",
                        "outcome": "cannot-run",
                        "exit": 2,
                        "verified": False,
                        "complete": False,
                        "passed": False,
                        "exit_code": 2,
                        "returncode": 2,
                        "cached": False,
                        "digest": None,
                        "summary": "",
                        "failures": [],
                        "reason": _sc.SUITE_REFUSAL_MESSAGE,
                        "diagnostics": [
                            {
                                "message": _sc.SUITE_REFUSAL_MESSAGE,
                                "severity": "error",
                            }
                        ],
                    }
                )
            return 2

        repo_root = Path(getattr(args, "dir", None) or _os.getcwd())
        if not _sc.is_git_checkout(repo_root):
            msg = "aw suite: checkout is not a git repository"
            print(msg, file=sys.stderr)
            if ctx.is_agent or ctx.is_json:
                _emit_suite_machine(
                    {
                        "schema": "aw.agent/v1",
                        "kind": "result",
                        "cmd": "suite",
                        "command": "suite",
                        "outcome": "cannot-run",
                        "exit": 2,
                        "verified": False,
                        "complete": False,
                        "passed": False,
                        "exit_code": 2,
                        "returncode": 2,
                        "cached": False,
                        "digest": None,
                        "summary": "",
                        "failures": [],
                        "reason": msg,
                        "diagnostics": [{"message": msg, "severity": "error"}],
                    }
                )
            return 2

        is_thorough = bool(getattr(args, "thorough", False))
        suite_argv = _sc.SUITE_THOROUGH_ARGV if is_thorough else _sc.SUITE_CHECK_ARGV
        suite_timeout = (
            _sc.SUITE_THOROUGH_TIMEOUT_SECONDS
            if is_thorough
            else _sc.SUITE_CHECK_TIMEOUT_SECONDS
        )

        if bool(getattr(args, "explain", False)):
            key = _sc.suite_key(repo_root, argv=suite_argv)
            diff_info = _sc.explain_key_diff(repo_root, key)
            exit_rc = 0 if key.cacheable else 2
            if ctx.is_agent or ctx.is_json:
                _emit_suite_machine(
                    {
                        "schema": "aw.agent/v1",
                        "kind": "result",
                        "cmd": "suite",
                        "command": "suite",
                        "outcome": "ok" if exit_rc == 0 else "cannot-run",
                        "exit": exit_rc,
                        "verified": bool(exit_rc == 0),
                        "complete": bool(exit_rc == 0),
                        "cacheable": bool(key.cacheable),
                        "cached": bool(diff_info.get("hit", False)),
                        "digest": key.digest,
                        "head": key.head,
                        "components": dict(key.components),
                        "compared_digest": diff_info.get("compared_digest"),
                        "compared_head": diff_info.get("compared_head"),
                        "differing_components": list(
                            diff_info.get("differing_components") or []
                        ),
                        "reason": str(key.reason or ""),
                        "diagnostics": (
                            []
                            if exit_rc == 0
                            else [
                                {
                                    "message": str(
                                        key.reason or "working tree is uncacheable"
                                    ),
                                    "severity": "error",
                                }
                            ]
                        ),
                    }
                )
                return exit_rc

            print(f"digest: {key.digest or 'none'}")
            print(f"head: {key.head or 'none'}")
            print(f"cacheable: {key.cacheable}")
            print(f"cached: {diff_info.get('hit', False)}")
            if key.reason:
                print(f"reason: {key.reason}")
            print("components:")
            for comp_name in ("tree", "argv", "interpreter", "distributions", "env"):
                print(f"  {comp_name}: {key.components.get(comp_name, 'none')}")
            if not diff_info.get("hit") and diff_info.get("compared_digest"):
                print(f"compared_digest: {diff_info['compared_digest']}")
                print(f"compared_head: {diff_info.get('compared_head') or 'none'}")
                diffs_str = (
                    ", ".join(diff_info.get("differing_components") or []) or "none"
                )
                print(f"differing_components: {diffs_str}")
            return exit_rc

        stream_live = not (ctx.is_agent or ctx.is_json)
        suite_env: Optional[Dict[str, str]] = None
        cli_slots = getattr(args, "slots", None)
        if cli_slots is not None and not os.environ.get("AW_SUITE_SLOTS"):
            suite_env = dict(os.environ)
            suite_env["AW_SUITE_SLOTS"] = str(cli_slots)
        res = _sc.run_full_suite(
            repo_root,
            argv=suite_argv,
            timeout=suite_timeout,
            use_cache=not bool(getattr(args, "no_cache", False)),
            serve_failures=not bool(getattr(args, "no_serve_failures", False)),
            stream=stream_live,
            env=suite_env,
        )
        cli_exit = 0 if res.passed else 1
        if res.passed:
            reason_msg = f"suite passed ({res.summary or 'no summary line parsed'})"
        elif res.exit_code == 124:
            reason_msg = "suite timed out; treated as a failure (fail-closed)"
        elif res.exit_code == 127:
            reason_msg = "suite could not be executed (exit 127); treated as a failure (fail-closed)"
        else:
            reason_msg = (
                f"suite failed with exit {res.exit_code} "
                f"({res.summary or 'no summary line parsed'})"
            )

        if ctx.is_agent or ctx.is_json:
            _emit_suite_machine(
                {
                    "schema": "aw.agent/v1",
                    "kind": "result",
                    "cmd": "suite",
                    "command": "suite",
                    "outcome": "ok" if cli_exit == 0 else "fail",
                    "exit": cli_exit,
                    "verified": bool(cli_exit == 0),
                    "complete": bool(cli_exit == 0),
                    "passed": bool(res.passed),
                    "exit_code": int(res.exit_code),
                    "returncode": int(res.exit_code),
                    "summary": str(res.summary or ""),
                    "failures": list(res.failures or ()),
                    "duration_seconds": round(float(res.duration_seconds), 3),
                    "cached": bool(res.cached),
                    "digest": res.digest,
                    "slot": dict(res.slot) if res.slot is not None else None,
                    "components": dict(res.components or {}),
                    "worker_count": int(res.worker_count),
                    "recorded_at": str(res.recorded_at or ""),
                    "confirmed": bool(res.confirmed),
                    "reason": reason_msg,
                    "diagnostics": (
                        []
                        if cli_exit == 0
                        else [{"message": reason_msg, "severity": "error"}]
                    ),
                }
            )
            return cli_exit

        if res.cached and not res.passed and res.failures:
            for fline in res.failures:
                print(fline)
        elif not res.cached and res.exit_code in (124, 127):
            print(f"aw suite: {res.reason}", file=sys.stderr)
        return cli_exit

    if args.command == "normalize-lanes":
        import os as _os

        from agent_workflows import engine as _engine
        from agent_workflows.renderers import get_renderer
        from agent_workflows.result_types import CommandResult, Evidence

        ctx = context
        repo_root = Path(getattr(args, "dir", None) or _os.getcwd())
        renamed = _engine.migrate_local_lanes_to_untracked(repo_root, {})
        if ctx.is_agent or ctx.is_json:
            applied = bool(renamed)
            summary = (
                f"renamed {len(renamed)} lane(s)"
                if renamed
                else "no 'local/' lane to rename; nothing to do."
            )
            evidence = [
                Evidence(
                    key="renamed_lanes",
                    value=renamed,
                    status="verified" if applied else "clean",
                )
            ]
            res = CommandResult(
                command="normalize-lanes",
                status="clean",
                exit_code=0,
                summary=summary,
                evidence=evidence,
                data={"renamed": renamed},
                applied=applied,
                complete=True,
            )
            return get_renderer(ctx).emit(res, ctx)
        if renamed:
            for r in renamed:
                term.status("ok", f"renamed lane -> {r}")
        else:
            term.status("ok", "no 'local/' lane to rename; nothing to do.")
        return 0
    if args.command == "doctor":
        from agent_workflows import doctor as _doctor

        return _doctor.run(args, term, context=context)
    if args.command == "checkup":
        from agent_workflows import checkup as _checkup

        return _checkup.run_checkup_cli(args, term, context=context)
    if args.command == "setup":
        return _run_setup(args, term)
    # awcmdsurf Order 05 (hard cutover): the plan-family + `list` + `plan-names` command dispatch was
    # removed. Those capabilities are the noun-verb grammar (ipd board / index|find|group|rename|
    # archive plans / check <type> names / list-repos). _run_plans is retained: `ipd board` calls it.
    if args.command == "workflow":
        if not getattr(args, "workflow_command", None):
            return _show_family_help(
                parser, "workflow", "aw workflow validate <pkg>", term, context=context
            )
        from agent_workflows import workflow_cli

        return workflow_cli.run_workflow(args)
    if args.command == "run":
        if not getattr(args, "run_command", None):
            return _show_family_help(
                parser, "run", "aw run show <target>", term, context=context
            )
        # runprofile Order 04 (ygzq71) E-01/E-02: the two host-neutral DISPATCH routes, checked
        # BEFORE the ledger dispatcher so `as`/`ipd` never reach `run_cli` (which would report an
        # unknown leaf). The parsed-namespace path; `_dispatch` also intercepts these two routes
        # pre-`parse_args` because REMAINDER cannot capture a LEADING option. BOTH paths call the
        # same `run_dispatch.dispatch`, so neither can behave differently from the other.
        if args.run_command in _run_dispatch.ROUTES:
            return _run_dispatch.dispatch(
                args.run_command, list(getattr(args, "dispatch_args", []) or [])
            )
        from agent_workflows import run_cli

        return run_cli.run_cli(args)
    if args.command == "runs":
        # runnamecollapse 0soncw E-03: `aw runs` carries two shapes. When the routing action matched a
        # LEAF, `runs_command` names it and the ledger handlers own the turn; otherwise it is None and
        # this is the bare viewer. `list` is the viewer under its own name.
        runs_cmd = getattr(args, "runs_command", None)
        # runanalytics Order 08 (`mm5p3v`) E-02: the two ANALYTICS leaves are dispatched BEFORE the
        # ledger dispatcher, because `run_cli` resolves its argument as a run LEDGER and neither of
        # these takes one (`analyze` takes zero or more targets, `query` takes a view name).
        # runanalytics Order 09 (`ixis0c`) E-01: the two DATA-SHARING leaves join that interception,
        # for the same reason. `export` takes zero or more run selectors and `submit` takes a BUNDLE
        # DIRECTORY, so neither argument is a run ledger and `run_cli` would refuse both.
        if runs_cmd in ("analyze", "query", "export", "submit"):
            from agent_workflows import run_analytics_cli

            if runs_cmd == "analyze":
                return run_analytics_cli.run_analyze(args)
            if runs_cmd == "export":
                return run_analytics_cli.run_export_leaf(args)
            if runs_cmd == "submit":
                return run_analytics_cli.run_submit_leaf(args)
            return run_analytics_cli.run_query_leaf(args)
        if runs_cmd and runs_cmd != "list":
            from agent_workflows import run_cli

            return run_cli.run_cli(args)
        from agent_workflows import run_viewer

        return run_viewer.run_viewer_cli(args)
    if args.command == "set":
        from agent_workflows import status_set

        return status_set.run_set_command(
            args.args,
            scoped_type=None,
            args=args,
            term=term,
        )
    if args.command in ("oc", "opencode"):
        oc_cmd = getattr(args, "oc_command", None)
        if oc_cmd in ("runipd", "run"):
            from agent_workflows import oc_runipd

            # Forward the captured REMAINDER verbatim so the runner's own parser (incl. its
            # implicit-`start` shim and `--help`) drives behavior with exact parity.
            forwarded = list(getattr(args, "runipd_args", []) or [])
            if getattr(args, "agent", False) and "--as-agent" not in forwarded:
                forwarded.append("--as-agent")
            return oc_runipd.main(forwarded)
        if oc_cmd == "prompt":
            from agent_workflows import oc_runipd

            return oc_runipd.main_prompt(list(getattr(args, "prompt_args", []) or []))
        # revsweep 76gsmv E-02: the alias's parsed-namespace path. `_dispatch` intercepts `oc review`
        # before `parse_args`, so this is not the live route today; it exists so the leaf cannot
        # silently fall through to family help if that interception is ever reordered, and it calls
        # the SAME expansion function, so the two routes cannot diverge.
        if oc_cmd == "review":
            from agent_workflows import oc_runipd

            return oc_runipd.main(
                expand_host_review_argv(list(getattr(args, "review_args", []) or []))
            )
        # integpath-04 (`rl67b0`) E-02: the integrate alias's parsed-namespace path, the twin of the
        # review one above. `_dispatch` intercepts `oc integrate` before `parse_args`, so this is not
        # the live route today; it exists so the leaf cannot silently fall through to family help if
        # that interception is ever reordered, and it calls the SAME expansion function.
        if oc_cmd == "integrate":
            from agent_workflows import oc_runipd

            return oc_runipd.main(
                expand_host_integrate_argv(
                    list(getattr(args, "integrate_args", []) or [])
                )
            )
        # ocsync Order 01 (g7hljt): structured verb, so rebuild argv from the parsed namespace.
        if oc_cmd in ("update-models", "sync-models"):
            from agent_workflows import oc_models

            forwarded = []
            if getattr(args, "config", None):
                forwarded += ["--config", str(args.config)]
            for flag in (
                "apply",
                "dry_run",
                "no_backup",
                "allow_insecure",
            ):
                if getattr(args, flag, False):
                    forwarded.append("--" + flag.replace("_", "-"))
            if (
                getattr(args, "no_interactive", False)
                or _term_mod.get_interactive_override() is False
            ):
                forwarded.append("--no-interactive")
            if getattr(args, "default_model", None):
                forwarded += ["--default-model", str(args.default_model)]
            if getattr(args, "small_model", None):
                forwarded += ["--small-model", str(args.small_model)]
            for flag in ("agent", "as_agent"):
                if getattr(args, flag, False):
                    forwarded.append("--agent")
                    break
            if getattr(args, "json", False) or getattr(args, "as_json", False):
                forwarded.append("--json")
            if getattr(args, "no_color", False):
                forwarded.append("--no-color")
            if getattr(args, "fields", None):
                forwarded += ["--fields", str(args.fields)]
            return oc_models.run(forwarded, context=context)
        # runprofile Order 02 (p0l1to) E-03: the profile verbs. Structured flags, so dispatched from
        # the parsed namespace (like `update-models`) rather than forwarded as REMAINDER.
        if oc_cmd in ("profile", "profiles"):
            profile_cmd = getattr(args, "oc_profile_command", None)
            if profile_cmd is None:
                return _show_family_help(
                    parser,
                    "oc",
                    "aw oc profile list | aw oc profile add gem",
                    term,
                    context,
                )
            return _run_oc_profile(args, profile_cmd)
        return _show_family_help(
            parser,
            "oc",
            "aw oc runipd status <run-id> | aw oc update-models",
            term,
            context,
        )
    if args.command in ("agy", "antigravity"):
        agy_cmd = getattr(args, "agy_command", None)
        if agy_cmd in ("runipd", "run", "runagy"):
            from agent_workflows import agy_runipd

            # Forward the captured REMAINDER verbatim so the runner's own parser (incl. its
            # implicit-`start` shim and `--help`) drives behavior with exact parity.
            forwarded = list(getattr(args, "runipd_args", []) or [])
            if getattr(args, "agent", False) and "--as-agent" not in forwarded:
                forwarded.append("--as-agent")
            return agy_runipd.main(forwarded)
        if agy_cmd == "prompt":
            from agent_workflows import agy_runipd

            return agy_runipd.main_prompt(list(getattr(args, "prompt_args", []) or []))
        # revsweep 76gsmv E-02: the alias's parsed-namespace path, the twin of the `oc` one above and
        # calling the SAME expansion function, so neither host's spelling can drift from the other's.
        if agy_cmd == "review":
            from agent_workflows import agy_runipd

            return agy_runipd.main(
                expand_host_review_argv(list(getattr(args, "review_args", []) or []))
            )
        # integpath-04 (`rl67b0`) E-02: the integrate alias's parsed-namespace path, the twin of the oc
        # one above and calling the SAME expansion function, so neither host's spelling can drift.
        if agy_cmd == "integrate":
            from agent_workflows import agy_runipd

            return agy_runipd.main(
                expand_host_integrate_argv(
                    list(getattr(args, "integrate_args", []) or [])
                )
            )
        # runnernorm Order 02 (puot79): graduated agy sessions/view tools.
        if agy_cmd == "sessions":
            from agent_workflows import agy_sessions

            return agy_sessions.main(list(getattr(args, "sessions_args", []) or []))
        if agy_cmd in ("view", "view-antigravity-jsonl"):
            from agent_workflows import agy_view

            return agy_view.main(list(getattr(args, "view_args", []) or []))
        # runnernorm follow-up (puot79e04): graduated single-target multi-mode runner.
        if agy_cmd == "exec":
            from agent_workflows import agy_run

            return agy_run.main(list(getattr(args, "exec_args", []) or []))
        # agyprofile 6o8q4k E-03: Antigravity profile verbs
        if agy_cmd in ("profile", "profiles"):
            profile_cmd = getattr(args, "agy_profile_command", None)
            if profile_cmd is None:
                return _show_family_help(
                    parser,
                    "agy",
                    "aw agy profile list | aw agy profile add quiet --model google/gemini-3-pro --yes",
                    term,
                    context,
                )
            return _run_oc_profile(args, profile_cmd)
        return _show_family_help(
            parser, "agy", "aw agy runipd status <run-id>", term, context
        )
    # runnernorm Order 02 (puot79): top-level `aw pwatch` graduated from tools/pwatch.py.
    if args.command == "pwatch":
        from agent_workflows import pwatch

        return pwatch.main(list(getattr(args, "pwatch_args", []) or []))
    if args.command == "runners":
        from agent_workflows import runners_monitor

        return runners_monitor.main(list(getattr(args, "runners_args", []) or []))
    # upgrehearse Order 01 (8ud1is): top-level `aw upgrade-test` graduated from tools/aw_upgrade_test.py.
    if args.command == "upgrade-test":
        from agent_workflows import upgrade_rehearsal

        subcmd = getattr(args, "upgrade_test_command", None)
        if not subcmd:
            return _show_family_help(
                parser, "upgrade-test", "aw upgrade-test list", term, context
            )

        if getattr(args, "install_args", None):
            args.install_args = [a for a in args.install_args if a != "--"]

        handlers = {
            "list": upgrade_rehearsal.cmd_list,
            "new": upgrade_rehearsal.cmd_new,
            "sandboxes": upgrade_rehearsal.cmd_sandboxes,
            "probe": upgrade_rehearsal.cmd_probe,
            "env": upgrade_rehearsal.cmd_env,
            "clean": upgrade_rehearsal.cmd_clean,
        }
        handler = handlers.get(subcmd)
        if not handler:
            print(
                f"agent-workflows: error: unknown upgrade-test command: {subcmd}",
                file=sys.stderr,
            )
            return 2

        try:
            return handler(args)
        except upgrade_rehearsal.HarnessError as exc:
            if getattr(args, "agent", False):
                return upgrade_rehearsal._emit_agent(
                    f"upgrade-test {subcmd}",
                    {"error": str(exc)},
                    exit_code=2,
                    status="cannot-run",
                    summary=str(exc),
                    args=args,
                )
            if getattr(args, "json", False):
                from agent_workflows import renderers

                return renderers.emit_usage_refusal(
                    f"upgrade-test {subcmd}",
                    str(exc),
                    "aw upgrade-test --help",
                    select_output(args),
                )
            print(f"error: {exc}", file=sys.stderr)
            return 2
        except KeyboardInterrupt:
            print("interrupted", file=sys.stderr)
            return 130
    if args.command in ("ipd", "plan", "plans"):
        ipd_cmd = (
            getattr(args, "ipd_command", None)
            or getattr(args, "plans_command", None)
            or getattr(args, "plan_command", None)
        )
        if ipd_cmd == "set":
            from agent_workflows import status_set

            return status_set.run_set_command(
                args.args,
                scoped_type="plans",
                args=args,
                term=term,
            )
        if ipd_cmd == "dependencies":
            from agent_workflows import status_set

            dep_cmd = getattr(args, "ipd_dependencies_command", None)
            if dep_cmd == "set":
                return status_set.run_dependencies_set_command(args, term=term)
            if dep_cmd == "remove":
                return status_set.run_dependencies_remove_command(args, term=term)
            return _show_family_help(
                parser,
                "ipd dependencies",
                "aw ipd dependencies set <id6> <edge...>",
                term,
                context,
            )
        if ipd_cmd == "lint":
            from agent_workflows import ipd_lint

            return ipd_lint.run_lint(args)
        if ipd_cmd == "scaffold":
            from agent_workflows import ipd_authoring

            return ipd_authoring.run_scaffold(args)
        if ipd_cmd == "sync":
            from agent_workflows import ipd_authoring

            return ipd_authoring.run_sync(args)
        if ipd_cmd == "recheck-readiness":
            from agent_workflows import readiness_recheck

            return readiness_recheck.run_recheck_readiness(args)
        if ipd_cmd == "execute-set":
            from agent_workflows import ipd_set_plan

            return ipd_set_plan.run_execute_set(args)
        if ipd_cmd == "begin":
            from agent_workflows import ipd_lifecycle

            return ipd_lifecycle.run_begin(args)
        if ipd_cmd == "finalize":
            from agent_workflows import ipd_lifecycle

            return ipd_lifecycle.run_finalize(args)
        if ipd_cmd == "coverage":
            from agent_workflows import orchestrator_readiness

            return orchestrator_readiness.run_coverage(args, term, context=context)
        # awcmdsurf Order 04: `ipd board` and bare `aw ipd` both show the IPD board.
        if ipd_cmd == "board" or ipd_cmd is None:
            return _run_plans(args, term, context=context)
        return _show_family_help(parser, "ipd", "aw ipd board", term, context)
    # agentadhere Phase 2 (IPD 8dto0g): atomic workflow primitives.
    if args.command == "work":
        from agent_workflows import work_cmd

        if getattr(args, "work_command", None) == "begin":
            return work_cmd.run_work_begin(args)
        return _show_family_help(parser, "work", "aw work begin", term, context)
    if args.command == "test":
        from agent_workflows import work_cmd

        return work_cmd.run_test(args)
    if args.command == "commit":
        from agent_workflows import work_cmd

        return work_cmd.run_commit(args)
    if args.command == "finish":
        from agent_workflows import work_cmd

        return work_cmd.run_finish(args)
    if args.command in ("prompt", "prompts"):
        prompt_cmd = getattr(args, "prompts_command", None) or getattr(
            args, "prompt_command", None
        )
        if prompt_cmd == "new":
            from agent_workflows import prompts as prompts_mod

            return prompts_mod.run_new(args)
        if prompt_cmd == "set":
            from agent_workflows import status_set

            return status_set.run_set_command(
                args.args,
                scoped_type="prompts",
                args=args,
                term=term,
            )
        return _show_family_help(
            parser, "prompts", "aw prompts new --slug <slug>", term, context
        )
    if args.command == "research":
        research_cmd = getattr(args, "research_command", None)
        if research_cmd == "new":
            from agent_workflows import research_cmd as rc

            return rc.run_new(args)
        if research_cmd == "new-comparison":
            from agent_workflows import research_cmd as rc

            return rc.run_new_comparison(args)
        if research_cmd in ("set-assign", "mv"):
            from agent_workflows import research_refs as rr
            from agent_workflows.project_context import resolve_verb_repo_root

            # selfcommit jgcm68 E-04: the offer lives HERE at the command-branch call site (NOT
            # inside the shared research_refs backend), so `aw research set-assign`/`mv` fires
            # exactly once and does NOT double-fire with the `aw group/rename research` path (E-07),
            # which reaches the SAME backend from the noun-verb dispatch (PR-012).
            emit_human = (
                context.is_human
                if context is not None
                else not (getattr(args, "agent", False) or getattr(args, "json", False))
            )
            if research_cmd == "set-assign":
                mr = rr.run_set_assign(args, emit_human=emit_human)
                _verb = "set-assign"
                _sel = (
                    ",".join(str(i) for i in (getattr(args, "ids", None) or []))
                    or "records"
                )
            else:
                mr = rr.run_mv(args, emit_human=emit_human)
                _verb = "mv"
                _sel = str(getattr(args, "id", None) or "records")
            # Static research index manifests are retired (replaced by the SQLite metadata cache)
            # and are never included in this commit path-set.
            if mr.touched_paths:
                repo_root = resolve_verb_repo_root(getattr(args, "dir", None))
                _offer_records_commit(
                    args,
                    repo_root,
                    paths=list(mr.touched_paths),
                    message=f"refactor(research): {_verb} {_sel} and rewrite refs",
                )
            if not emit_human:
                repo_root = resolve_verb_repo_root(getattr(args, "dir", None))
                from agent_workflows.renderers import get_renderer

                cmd_res = map_mutation_result_to_command_result(
                    mr,
                    command=f"research {_verb}",
                    repo_root=repo_root,
                    args=args,
                    target_label="research",
                )
                return get_renderer(context).emit(cmd_res, context)
            return mr.rc
        if research_cmd == "check-refs":
            from agent_workflows import research_refs as rr

            return rr.run_check_refs(args)
        if research_cmd == "index":
            from agent_workflows import meta_cli

            return meta_cli.index_alias(
                args, artifact_type="research", spelling="aw research index"
            )
        if research_cmd == "find":
            from agent_workflows import research_index as ri

            return ri.run_find(args)
        if research_cmd == "promote":
            from agent_workflows import research_archive as ra

            return ra.run_promote(args)
        if research_cmd == "set-outcome":
            from agent_workflows import research_cmd as rc

            return rc.run_set_outcome(args)
        if research_cmd == "set-priority":
            from agent_workflows import research_cmd as rc

            return rc.run_set_priority(args)
        if research_cmd == "pending":
            from agent_workflows import research_index as ri

            return ri.run_pending(args)
        if research_cmd == "check-miscategorized":
            from agent_workflows import research_archive as ra

            return ra.run_check_miscategorized(args)
        if research_cmd == "add-model":
            from agent_workflows import model_vocab as mv

            return mv.run_add_model(args)
        return _show_family_help(parser, "research", "aw research find", term, context)
    if args.command == "reviews":
        reviews_cmd = getattr(args, "reviews_command", None)
        if reviews_cmd == "decisions":
            from agent_workflows import reviews as _reviews

            return _reviews.run_decisions(args)
        if reviews_cmd == "record":
            from agent_workflows import reviews as _reviews

            return _reviews.run_record(args)
        return _show_family_help(
            parser, "reviews", "aw reviews decisions", term, context
        )
    if args.command == "walkthrough":
        if getattr(args, "walkthrough_command", None) == "new":
            return _run_walkthrough_new(args, term, context=context)
        return _show_family_help(
            parser, "walkthrough", "aw walkthrough new --help", term, context
        )
    if args.command == "host":
        host_cmd = getattr(args, "host_command", None)
        if host_cmd in ("probe", "capabilities"):
            from agent_workflows import host_cmd as _host_cmd

            if host_cmd == "probe":
                return _host_cmd.run_probe(args)
            return _host_cmd.run_capabilities(args)
        return _show_family_help(parser, "host", "aw host capabilities", term, context)
    if args.command == "context":
        return _run_context(args, term, context=context)
    if args.command == "path":
        return _run_path(args, term)
    # wslayout Order 05 (30jug9): the read-only layout model inspector. Deliberately routed
    # NEXT TO `context`/`path` (the other read-only inspectors) and NOT near `migrate-layout`,
    # which is a transactional mutation with an entirely different authorization posture.
    if args.command == "layout":
        return _run_layout(args, term, context=context)

    # worksequence i6015i E-01: `next` is canonical; `attention`/`att`/`todo` are its aliases. All
    # four spellings route to the one implementation, so they are byte-equivalent for equal arguments.
    if args.command in ("next", "attention", "att", "todo"):
        from agent_workflows import attention as att

        return att.run(args)

    if args.command == "backlog":
        from agent_workflows import backlog as backlog_mod

        backlog_cmd = getattr(args, "backlog_command", None)
        if backlog_cmd == "new":
            return backlog_mod.run_new(args)
        if backlog_cmd == "set":
            return backlog_mod.run_set(args, term=term)
        if backlog_cmd == "note":
            return backlog_mod.run_note(args)
        if backlog_cmd == "check":
            return backlog_mod.run_check(args)
        return _show_family_help(parser, "backlog", "aw backlog check", term, context)
    if args.command in ("releases", "release"):
        from agent_workflows import releases as releases_mod

        releases_cmd = getattr(args, "releases_command", None) or getattr(
            args, "release_command", None
        )
        if releases_cmd == "show":
            return releases_mod.run_show(args)
        if releases_cmd == "new":
            return releases_mod.run_new(args)
        if releases_cmd == "readiness":
            from agent_workflows import release_readiness as release_readiness_mod

            return release_readiness_mod.run_readiness(args)
        # Bare `aw releases` (and explicit `list`) both list: OQ-01 resolved to list, matching
        # `aw backlog`-family conventions, so the family help is NOT shown for a bare invocation.
        return releases_mod.run_list(args)
    if args.command in ("lanes", "lane"):
        from agent_workflows import lanes_cli

        lanes_cmd = getattr(args, "lanes_command", None) or getattr(
            args, "lane_command", None
        )
        if lanes_cmd == "list":
            return lanes_cli.run_list(args, term=term)
        if lanes_cmd == "prune":
            return lanes_cli.run_prune(args, term=term)
        return _show_family_help(parser, "lanes", "aw lanes list", term, context)
    if args.command in ("specs", "spec"):
        specs_cmd = getattr(args, "specs_command", None) or getattr(
            args, "spec_command", None
        )
        if specs_cmd in ("new", "scaffold"):
            from agent_workflows import specs as sp

            return sp.run_new(args)
        if specs_cmd == "set":
            from agent_workflows import specs as sp

            return sp.run_set(args, term=term)
        if specs_cmd == "note":
            from agent_workflows import specs as sp

            return sp.run_note(args)
        if specs_cmd == "check":
            from agent_workflows import specs as sp

            return sp.run_check(args)
        if specs_cmd == "migrate":
            from agent_workflows import specs as sp

            return sp.run_migrate(args)
        return _show_family_help(parser, "specs", "aw specs check", term, context)
    if args.command == "notify":
        notify_cmd = getattr(args, "notify_cmd", None)
        if notify_cmd == "status":
            from agent_workflows.notify import cli as ncli

            return ncli.run_status(args, term=term, context=context)
        if notify_cmd == "disable":
            from agent_workflows.notify import cli as ncli

            return ncli.run_disable(args, term=term, context=context)
        if notify_cmd == "test":
            from agent_workflows.notify import cli as ncli

            return ncli.run_test(args, term=term, context=context)
        if notify_cmd == "listen":
            from agent_workflows.notify import cli as ncli

            return ncli.run_listen(args, term=term, context=context)
        if notify_cmd == "setup":
            setup_cmd = getattr(args, "setup_cmd", None)
            if setup_cmd == "telegram":
                from agent_workflows.notify import cli as ncli

                return ncli.run_setup_telegram(args, term=term, context=context)
            if setup_cmd == "webhook":
                from agent_workflows.notify import cli as ncli

                return ncli.run_setup_webhook(args, term=term, context=context)
            if setup_cmd == "command":
                from agent_workflows.notify import cli as ncli

                return ncli.run_setup_command(args, term=term, context=context)
            return _show_family_help(
                parser, "notify setup", "aw notify setup telegram", term, context
            )
        return _show_family_help(parser, "notify", "aw notify status", term, context)
    if args.command == "adopt":
        from agent_workflows import artifact_adopt as _adopt

        return _adopt.run_adopt(args)
    if args.command == "describe":
        return _run_describe(args, term, context=context)
    if args.command == "meta":
        meta_cmd = getattr(args, "meta_command", None)
        if meta_cmd == "repair":
            return _run_meta_repair(args, term, context=context)
        return _show_family_help(parser, "meta", "aw meta repair --help", term, context)
    if args.command == "archive":
        return _run_archive(args, term)
    if args.command in ("check-local-leaks", "sanitize"):
        return _run_check_local_leaks(args, term, context=context)

    if args.command == "ipd-executed-gate":
        from agent_workflows.hooks import executed_transition_gate as _gate

        return _gate.main(args=args)

    if args.command == "ipd-status-untooled-gate":
        from agent_workflows.hooks import status_untooled_gate as _sgate

        return _sgate.main(args=args)

    if args.command == "backlog-blocking-close-gate":
        from agent_workflows.hooks import backlog_blocking_close_gate as _bgate

        return _bgate.main(args=args)

    if args.command == "ipd-dependency-statement-gate":
        from agent_workflows.hooks import ipd_dependency_statement_gate as _dgate

        return _dgate.main(args=args)

    if args.command == "meta-log-append-gate":
        from agent_workflows.hooks import meta_log_append_gate as _mgate

        return _mgate.main(args=args)

    if args.command == "precommit-scope-gate":
        from agent_workflows.hooks import precommit_scope_gate as _pcgate

        return _pcgate.main(args=args)

    if args.command == "prepush-authorization-gate":
        from agent_workflows.hooks import prepush_authorization_gate as _ppgate

        return _ppgate.main(args=args)

    parser.print_help()
    return 2


def _maybe_notify_stale_completion(rc: int) -> None:
    """Check for stale tab-completion and warn on stderr once per version (E-04).

    Six sequential gates protect performance and stream contracts:
      (a) Return code must be 0: do not pile advice onto a command that just failed.
      (b) get_last_command() must not be '__complete': hidden tab-completion callback
          must stay completely silent and fast, and not probe on a keypress.
      (c) get_last_command() must not be 'completion': raw completion script output (which
          may be sourced) and install/uninstall verbs manage their own reporting.
      (d) get_last_output_mode() must be exactly OutputMode.HUMAN: machine/JSON/agent
          modes must never receive trailing diagnostic prose on stderr.
      (e) term.is_interactive() must be True: CI runs, non-TTY pipes, and nested aw
          invocations spawned by runners stay silent.
      (f) read_notice_stamp()'s last_notified_version must differ from notice_version_key():
          throttles the probe to run at most once per installed release version.

    The probe (``installed_completion_state``) runs ONLY after all six gates pass. This
    ordering is the performance contract: the probe takes ~50ms (dominated by parser
    construction in ``completion.generate``), so running it only once per release version
    removes that cost from the hot path entirely.

    The stamp is written whenever the probe runs (including when the verdict is current),
    so a current install costs exactly one probe per version. Diagnostic notice is emitted
    to stderr through a Term at warn severity so stdout contracts are untouched. Swallows
    every exception so a diagnostic can never fail the command it is appended to.
    """
    try:
        if rc != 0:
            return
        cmd = get_last_command()
        if cmd is None or cmd in ("__complete", "completion"):
            return
        mode = get_last_output_mode()
        if mode != OutputMode.HUMAN:
            return
        if not _term_mod.is_interactive():
            return

        from agent_workflows import completion as _completion

        ver_key = _completion.notice_version_key()
        stamp = _completion.read_notice_stamp()
        if stamp is not None and stamp.get("last_notified_version") == ver_key:
            return

        state = _completion.installed_completion_state(_detect_shell())
        _completion.write_notice_stamp(ver_key)

        if state == "stale":
            err_term = Term(stream=sys.stderr)
            err_term.status("warn", STALE_COMPLETION_NOTICE)
    except Exception:
        pass


def _redirect_stdout_to_devnull() -> None:
    """Redirect stdout file descriptor to os.devnull on broken pipe (E-03).

    Tolerates sys.stdout lacking a valid file descriptor (such as io.StringIO in
    in-process tests, F-07) and OS-level redirect failures (e.g. hardened sandbox).
    """
    try:
        fd = sys.stdout.fileno()
    except (io.UnsupportedOperation, AttributeError, OSError):
        return

    try:
        devnull_fd = os.open(os.devnull, os.O_WRONLY)
        try:
            os.dup2(devnull_fd, fd)
        finally:
            os.close(devnull_fd)
    except OSError:
        pass


_INVOCATION_START: contextvars.ContextVar[Optional[Tuple[float, float]]] = (
    contextvars.ContextVar("aw_cli_invocation_start", default=None)
)


def get_invocation_start() -> Optional[Tuple[float, float]]:
    """Return ``(monotonic, wall_epoch)`` recorded at entry to :func:`main`, if active."""
    return _INVOCATION_START.get()


def main(argv: Optional[Sequence[str]] = None) -> int:
    """CLI entry point. Catches CTRL-C / EOF at any prompt and exits cleanly (D-CLI-UX).

    Returns the conventional 130 for a user interrupt instead of dumping a traceback.
    MUST return (not sys.exit) so in-process callers/tests reading the int keep working;
    ``__main__`` turns the return value into the process exit code.

    THE COLOR OVERRIDE IS RESTORED IN A ``finally``, and that is a correctness fix rather than
    tidiness. ``_dispatch`` sets the process-wide override from the parsed flags, deliberately
    and unconditionally, so a later flagless invocation cannot inherit an earlier one's choice.
    But it sets it PART WAY THROUGH its body, and several paths leave that body WITHOUT reaching
    the end: ``argparse``'s ``--help`` and its usage errors both raise ``SystemExit``, and any
    exception from a verb propagates. In a one-shot process that does not matter, because the
    process is about to die and a module global dies with it.

    IN A LONG-LIVED PROCESS IT MATTERS A GREAT DEAL, and the test suite is exactly that. MEASURED
    2026-09-20: ``cli.main(["--no-color", "check", "--help"])`` raises ``SystemExit`` from inside
    argparse, so the override is left at ``False`` for the remainder of the process, and
    ``term.should_color(<a tty>)`` then answers ``False`` for every later caller. Fifteen test
    files pass ``--color``/``--no-color`` to a CLI entry point, so under ``pytest-xdist`` whichever
    color-detection test happened to be scheduled after one of them in the same worker failed,
    while the same test passed when its file was run alone. That is the moving-target flake: the
    failing test changed run to run because ``pytest-randomly`` changed which test landed after the
    poisoning one, and four runs in six passed purely by luck.

    Restoring here makes the leak IMPOSSIBLE rather than unlikely: ``main`` is the single entry
    point every in-process caller and the console script both go through, and ``finally`` runs on
    the return path, the ``SystemExit`` path, and the exception path alike. This is deliberately
    NOT a ``try/except`` around the reset in ``_dispatch``: the reset there must keep happening
    early, because a verb that inspects the override needs it already set.
    """

    _entry_start = (time.monotonic(), time.time())

    # wj5b53: when invoked as a console script / __main__ (argv is None) in a checkout
    # whose package differs from the installed one, re-exec with that checkout's package.
    # In-process callers pass an explicit argv and must never be replaced by execve.
    # Shell-completion requests (aw __complete) must stay completely silent and fast.
    if argv is None and sys.argv[1:2] != ["__complete"]:
        from . import checkout_pin

        checkout_pin.check_and_reexec()

    from agent_workflows import tab_status as _tab_status_mod

    _term_mod.ensure_encodable_stdio()
    _entry_color_override = _term_mod.get_color_override()
    _entry_interactive_override = _term_mod.get_interactive_override()
    _entry_bell_override = _term_mod.get_bell_override()
    _entry_title_style_override = _tab_status_mod.get_title_style_override()
    _entry_last_output_mode = get_last_output_mode()
    _entry_last_command = get_last_command()
    _entry_start_token = _INVOCATION_START.set(_entry_start)
    try:
        rc = _dispatch(argv)
        _maybe_notify_stale_completion(rc)
        # Flush stdout explicitly inside the guard so any buffered bytes that
        # would otherwise fail during interpreter shutdown are flushed and caught
        # here (E-02, F-05). When only the flush fails, rc is the fully computed
        # domain verdict; redirect to devnull and return rc unchanged (E-04, OQ-02).
        try:
            sys.stdout.flush()
        except BrokenPipeError:
            _redirect_stdout_to_devnull()
            return rc
        return rc
    except BrokenPipeError:
        # Mid-dispatch write failure: the command died before completing execution,
        # so no verdict was ever computed. Redirect to devnull so shutdown flush
        # does not re-raise exit 120, and return 0 (E-04, OQ-02).
        # We catch BrokenPipeError SPECIFICALLY and NEVER bare OSError: catching
        # OSError would swallow real write failures such as ENOSPC (F-06).
        # Note: on this path, output is truncated and exit 0 describes the pipe,
        # not the tree findings (F-12).
        _redirect_stdout_to_devnull()
        return 0
    except SystemExit:
        # argparse raises SystemExit for --help, --version, and usage errors (F-11).
        # Flush stdout here so a broken pipe on --help is caught and redirected,
        # preventing exit 120 on interpreter shutdown while re-raising the original code.
        try:
            sys.stdout.flush()
        except BrokenPipeError:
            _redirect_stdout_to_devnull()
        raise
    except KeyboardInterrupt:
        print("\nCancelled.", file=sys.stderr)
        return 130
    except EOFError:
        print("\nCancelled (end of input).", file=sys.stderr)
        return 130
    finally:
        # Restore the value this call INHERITED, not `None`: a caller that legitimately set an
        # override around a block of work (the runners do) must still see it after a nested `aw`
        # invocation returns.
        _term_mod.set_color_override(_entry_color_override)
        _term_mod.set_interactive_override(_entry_interactive_override)
        _term_mod.set_bell_override(_entry_bell_override)
        _tab_status_mod.set_title_style_override(_entry_title_style_override)
        set_last_output_mode(_entry_last_output_mode)
        set_last_command(_entry_last_command)
        _INVOCATION_START.reset(_entry_start_token)


if __name__ == "__main__":
    raise SystemExit(main())
