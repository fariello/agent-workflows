"""Command surface declaration, leaf inventory, and standalone script classification.

awcliux Order 04 (`93bek-pum61`) E-03 / V-03.

Declares the exhaustive inventory of all CLI parser leaves, command classes,
human presentation recipes, agent record kinds, mutation authorization gates,
legacy format flags, and exit contracts across the agent-workflows (`aw`) CLI surface.

Consumable by the Order 05 (`34peb-gej78`) conformance test harness to fail CI on any
undeclared or untested leaf.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field
from typing import Dict, Optional, Set, Tuple


@dataclass(frozen=True)
class CommandDeclaration:
    """Normative contract declaration for a single CLI command or parser leaf."""

    command: str  # Canonical command string (e.g. "status", "backlog set", "ipd lint")
    command_class: (
        str  # "read", "check", "mutation", "preview", "family", "bare", "alias"
    )
    human_recipe: str  # "status", "check", "preview", "table", "board", "list", "text", "help", "detail"
    agent_record_kind: str  # "result", "summary", "item", "error", "raw_path"
    mutation_gate: (
        str  # "none", "dry_run_default", "confirmation", "auth_floor", "policy"
    )
    empty_error_renderer: (
        str  # "shared_empty_result", "renderer_boundary", "delegated"
    ) = "renderer_boundary"
    legacy_flags: Tuple[str, ...] = field(default_factory=tuple)
    # exit_contract enumerates integers the command's own normal return path produces,
    # and deliberately EXCLUDES signal-derived exit codes.
    # "Signal-derived" is defined by CAUSE (any code produced because execution was
    # interrupted: SIGINT, SIGTERM, KeyboardInterrupt, or EOFError at a prompt), regardless
    # of whether returned by cli.main or from an in-verb handler (e.g. upgrade-test's
    # KeyboardInterrupt arm in cli._dispatch, or run_evidence.AGGREGATE_INTERRUPTED mapping
    # to 130). Three measured facts force this exclusion:
    # 1. cli.main's except KeyboardInterrupt arm returns 130 and every declared leaf reaches
    #    cli.main via pyproject.toml [project.scripts], so enumerating 130 would add the same
    #    code to essentially every declaration and carry no discriminative information.
    #    Additionally, the interrupt path emits no aw.agent/v1 record (agent_schema.validate_agent_record
    #    caps exit at (0, 1, 2)), so Section 4's exit-parity rule has nothing to pair 130 with.
    # 2. 143 is not a returned code on an ordinary verb at all: SIGTERM leaves the process
    #    WIFSIGNALED (Popen.returncode == -15) and the 143 an operator observes is the shell's
    #    128 + 15 representation of an unhandled signal. 143 becomes a returned code only where
    #    a verb explicitly converts the signal first, as render_stream.install_exit_signal_handler
    #    does for the driver verbs.
    # 3. aw pwatch installs its own handlers and returns 0 on SIGINT and 143 on SIGTERM,
    #    proving signal-derived codes are not even constant across the surface.
    # Imperative for future editors: do NOT add 130 or 143 to any command's exit_contract.
    # A verb whose signal behavior is unusual (such as pwatch) documents that behavior at the
    # verb itself, never by widening its exit_contract declaration.
    exit_contract: Tuple[int, ...] = (0, 1, 2)
    migrated: bool = True
    in_boundary: bool = True
    canonical_command: Optional[str] = None  # If an alias, the canonical target command


@dataclass(frozen=True)
class StandaloneScriptDeclaration:
    """Classification for non-CLI standalone installer scripts in the repository."""

    name: str
    in_boundary: bool
    classification: str  # "in_boundary" | "out_of_boundary"
    rationale: str


# --------------------------------------------------------------------------------------------------
# Standalone Scripts Classification (Order 04 Scope Check & E-03)
# --------------------------------------------------------------------------------------------------

STANDALONE_SCRIPTS: Tuple[StandaloneScriptDeclaration, ...] = (
    StandaloneScriptDeclaration(
        name="install-workflows.py",
        in_boundary=False,
        classification="out_of_boundary",
        rationale=(
            "Deprecated root-level Python wrapper shim delegating to engine.main() "
            "for legacy compatibility. Canonical entrypoint is 'aw install'."
        ),
    ),
    StandaloneScriptDeclaration(
        name="install-workflows.sh",
        in_boundary=False,
        classification="out_of_boundary",
        rationale=(
            "Deprecated root-level Shell wrapper shim delegating to install-workflows.py. "
            "Canonical entrypoint is 'aw install'."
        ),
    ),
)


# --------------------------------------------------------------------------------------------------
# Comprehensive Command Surface Inventory (164 declarations across 155 parser leaves, 0 undeclared)
# --------------------------------------------------------------------------------------------------

COMMAND_INVENTORY: Tuple[CommandDeclaration, ...] = (
    # --- Bare Root & Aliases ---
    CommandDeclaration(
        command="aw",
        command_class="bare",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--no-color",),
        exit_contract=(0, 2),
    ),
    # worksequence 80bup-tip78 E-01: `next` is now the CANONICAL cross-tree view (declared below with
    # command_class="read"); `attention`, `att` and `todo` are its aliases. All four share ONE parser,
    # so `--format`/`--check`/`--long`/`--details` reach every spelling. `todo` was previously a
    # SEPARATE parser accepting only `--all` (its `--format json` failed outright), which is why its
    # legacy_flags now match the shared set rather than the narrower one it used to have.
    CommandDeclaration(
        command="attention",
        command_class="alias",
        human_recipe="board",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="delegated",
        legacy_flags=(
            "--format",
            "--check",
            "--agent",
            "--all",
            "--long",
            "--kind",
            "--not-kind",
        ),
        canonical_command="next",
    ),
    CommandDeclaration(
        command="att",
        command_class="alias",
        human_recipe="board",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="delegated",
        legacy_flags=("--agent", "--format"),
        canonical_command="next",
    ),
    CommandDeclaration(
        command="todo",
        command_class="alias",
        human_recipe="board",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="delegated",
        legacy_flags=("--agent", "--format", "--check", "--all"),
        canonical_command="next",
    ),
    CommandDeclaration(
        command="sanitize",
        command_class="alias",
        human_recipe="check",
        agent_record_kind="result",
        mutation_gate="confirmation",
        empty_error_renderer="delegated",
        legacy_flags=("--agent", "--fix", "--yes", "--dry-run"),
        canonical_command="check-local-leaks",
    ),
    # --- Status / Context / Discovery / Inspection Reads ---
    CommandDeclaration(
        command="status",
        command_class="read",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--json", "--agent"),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="list-repos",
        command_class="read",
        human_recipe="list",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="shared_empty_result",
        legacy_flags=("--json", "--agent"),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="context",
        command_class="read",
        human_recipe="detail",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--json", "--agent", "--public"),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="path",
        command_class="read",
        human_recipe="text",
        agent_record_kind="raw_path",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--agent",),
        exit_contract=(0, 1, 2),
    ),
    # wslayout Order 05 (97hag-wup16), spec 69pev-qin86 Section 6.2. `command_class="read"` and
    # `mutation_gate="none"` are the machine-readable statement that this verb is READ-ONLY,
    # which is what keeps it classified apart from the adjacent transactional `migrate-layout`
    # (declared with a mutation gate). The exit contract omits 1: there is no DOMAIN failure
    # mode here, because a missing emitted layout document is not an error for this command
    # (it falls back to the in-process model, spec Section 2.3); reporting that absence is
    # `aw check`'s job via `check.system-layout-missing`, not this inspector's.
    CommandDeclaration(
        command="layout",
        command_class="read",
        human_recipe="detail",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--json", "--agent", "--schema"),
        exit_contract=(0, 2),
    ),
    # --- Show Family (cliverbs Order 02 `15vom-fum68`, spec `12com-duv52` R-09 / R-10) ---
    # Hybrid subparser family following the `runs` / `runs list` convention: `discover_parser_leaves`
    # skips parent parsers carrying `_SubParsersAction`, so the bare `show` family root is omitted
    # and its seven subcommand leaves are declared here; `show artifact` carries bare `aw show`'s
    # artifact-lookup contract.
    CommandDeclaration(
        command="show stale-reviews",
        command_class="read",
        human_recipe="list",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--diff", "--dir", "--format", "--agent", "--json"),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="show review-decisions",
        command_class="read",
        human_recipe="table",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--irreversible", "--dir", "--agent", "--json"),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="show graduation",
        command_class="read",
        human_recipe="list",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="shared_empty_result",
        legacy_flags=("--kind", "--dir", "--agent", "--json"),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="show board",
        command_class="read",
        human_recipe="board",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="shared_empty_result",
        legacy_flags=("--status", "--dir", "--agent", "--json"),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="show history",
        command_class="read",
        human_recipe="detail",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--dir", "--format", "--agent", "--json"),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="show runs",
        command_class="read",
        human_recipe="table",
        agent_record_kind="summary",
        mutation_gate="none",
        empty_error_renderer="shared_empty_result",
        legacy_flags=(
            "--dir",
            "--repo",
            "--last",
            "--active",
            "--failed",
            "--set",
            "--ipd",
            "--status",
            "--since",
            "--detail",
            "--short",
            "--summary-only",
            "--latest-only",
            "--issues",
            "--all-classes",
            "--agent",
            "--json",
        ),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="show artifact",
        command_class="read",
        human_recipe="detail",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="shared_empty_result",
        # Carries bare `aw show <selector>`'s artifact-lookup contract (metastore `90pak-fox29`
        # `--history` / `--format json`, runindex `57faf-dun31` `--with-runs`, and zero-match exit 2).
        legacy_flags=(
            "--json",
            "--agent",
            "--dir",
            "--history",
            "--format",
            "--with-runs",
        ),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="record-history",
        command_class="read",
        human_recipe="list",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="shared_empty_result",
        exit_contract=(0, 1, 2),
    ),
    # graduate Order 01 (`99sur-pad41`): the read-only pre-graduation view. A READ leaf and a selector-
    # driven listing, so it declares `shared_empty_result` alongside `find`/`search`/`ipd board`: an
    # EMPTY answer ("nothing links to this source yet") is the normal, reassuring outcome rather than
    # an error, which is why the exit contract omits 1 - the view reports and never finds a defect.
    CommandDeclaration(
        command="graduation",
        command_class="read",
        human_recipe="list",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="shared_empty_result",
        legacy_flags=("--kind", "--agent", "--json"),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="partition",
        command_class="read",
        human_recipe="list",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="shared_empty_result",
        legacy_flags=(
            "--shards",
            "--status",
            "--priority",
            "--max",
            "--run",
            "--as",
            "--model",
            "--variant",
            "--review-effort",
            "--stdin",
            "--agent",
            "--json",
        ),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="doctor",
        command_class="check",
        human_recipe="check",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--agent", "--include-untracked", "--include-executed", "--all"),
        exit_contract=(0, 1, 2),
    ),
    # runconcur-01 (`10yan-tas65`) E-07: the repository integration lock, reachable by a human or a
    # non-runner agent. Declared a MUTATION rather than a read: with a wrapped command it runs that
    # command (typically a `git merge` onto main), so classing it read-only would be false even though
    # the lock itself writes only a holder line. `--status` is the read-only half and acquires nothing.
    # `exit_contract` includes 1 for the bounded-wait expiry, which merges nothing.
    CommandDeclaration(
        command="integration-lock",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="reset-title",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--all", "--name", "--json", "--agent"),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="clear-title",
        command_class="alias",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="delegated",
        legacy_flags=("--all", "--name", "--json", "--agent"),
        canonical_command="reset-title",
    ),
    CommandDeclaration(
        command="restore-title",
        command_class="alias",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="delegated",
        legacy_flags=("--all", "--name", "--json", "--agent"),
        canonical_command="reset-title",
    ),
    # suiteeff Order 02 (`31pef-puk64`) E-05: full-suite runner with a tree-keyed result cache.
    CommandDeclaration(
        command="suite",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(),
        exit_contract=(0, 1, 2),
    ),
    # worksequence 80bup-tip78 E-01/E-04: the canonical cross-tree view. Renamed from `attention` (kept as
    # an alias above, together with `att` and `todo`) and given `--order-by`, which is what makes the
    # name `next` true rather than aspirational.
    CommandDeclaration(
        command="next",
        command_class="read",
        human_recipe="board",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="shared_empty_result",
        legacy_flags=(
            "--format",
            "--check",
            "--agent",
            "--all",
            "--long",
            "--order-by",
            "--stale-review",
            "--kind",
            "--not-kind",
        ),
        exit_contract=(0, 1, 2),
    ),
    # --- Project Family ---
    CommandDeclaration(
        command="project status",
        command_class="read",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="shared_empty_result",
        legacy_flags=("--json", "--agent"),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="project list",
        command_class="read",
        human_recipe="table",
        agent_record_kind="summary",
        mutation_gate="none",
        empty_error_renderer="shared_empty_result",
        legacy_flags=("--json", "--agent"),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="project peers",
        command_class="read",
        human_recipe="table",
        agent_record_kind="summary",
        mutation_gate="none",
        empty_error_renderer="shared_empty_result",
        legacy_flags=("--json", "--agent"),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="project attach",
        command_class="mutation",
        human_recipe="preview",
        agent_record_kind="result",
        mutation_gate="confirmation",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--yes", "--dry-run"),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="project move",
        command_class="mutation",
        human_recipe="preview",
        agent_record_kind="result",
        mutation_gate="confirmation",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--yes", "--dry-run"),
        exit_contract=(0, 2),
    ),
    # --- Storage Family ---
    CommandDeclaration(
        command="storage status",
        command_class="read",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--json", "--agent"),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="storage preflight",
        command_class="check",
        human_recipe="check",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--json",),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="storage init",
        command_class="mutation",
        human_recipe="preview",
        agent_record_kind="result",
        mutation_gate="confirmation",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--no-git", "--acknowledge-remote", "--yes", "--dry-run"),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="storage attach",
        command_class="mutation",
        human_recipe="preview",
        agent_record_kind="result",
        mutation_gate="confirmation",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(
            "--companion-dir",
            "--classes",
            "--acknowledge-remote",
            "--yes",
            "--dry-run",
        ),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="storage detach",
        command_class="mutation",
        human_recipe="preview",
        agent_record_kind="result",
        mutation_gate="dry_run_default",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--dry-run",),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="storage move",
        command_class="mutation",
        human_recipe="preview",
        agent_record_kind="result",
        mutation_gate="dry_run_default",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--new-dir", "--dry-run"),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="storage reattach",
        command_class="mutation",
        human_recipe="preview",
        agent_record_kind="result",
        mutation_gate="dry_run_default",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--companion-dir", "--dry-run"),
        exit_contract=(0, 1, 2),
    ),
    # --- Config & Repos Management ---
    CommandDeclaration(
        command="config exclude add",
        command_class="mutation",
        human_recipe="text",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="config exclude list",
        command_class="read",
        human_recipe="list",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="shared_empty_result",
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="config exclude rm",
        command_class="mutation",
        human_recipe="text",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="exclude",
        command_class="mutation",
        human_recipe="list",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="include",
        command_class="mutation",
        human_recipe="list",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        exit_contract=(0, 2),
    ),
    # --- Noun-Verb Grammar Operations ---
    CommandDeclaration(
        command="check",
        # metastore `77zot-vet48` (spec `45xew-rij49` 4.6): `aw check meta` is a reserved positional value of
        # this leaf (exit 0 clean, 1 findings, 2 cannot-run), so it shares this declaration.
        # revsteps2 `79rov-coh11` (spec `34var-nim29` 11.2 / MD-10): `aw check citations [PATH...]` is a
        # reserved advisory positional value of this leaf (info severity `check.citation-unresolved`,
        # exit 0 on clean or citation findings, exit 2 only on non-surveyable root or unreadable path).
        command_class="check",
        human_recipe="check",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--json", "--agent"),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="checkup",
        command_class="check",
        human_recipe="check",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--agent",),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="find",
        command_class="read",
        human_recipe="table",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="shared_empty_result",
        legacy_flags=(
            "--json",
            "--agent",
            "--with-runs",
            "--changed-path",
            "--item-decision",
            "--verifier-verdict",
        ),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="search",
        command_class="read",
        human_recipe="list",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="shared_empty_result",
        legacy_flags=(
            "--json",
            "--agent",
            "--line-numbers",
            "--files-with-matches",
            "--files-only",
            "--files",
            "--filenames",
            "--short",
            "-l",
            "-n",
            "-s",
        ),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="index",
        # metastore `90pak-fox29`: `aw index rebuild` is a positional value of this leaf (exit 0 ok, 1
        # invalid records found, 2 cannot-run), so it shares this declaration. metastore `37koj-qic33`:
        # the typed values (`plans`, `research`, `prompts`, `all`) are aliases of `rebuild` served by
        # `meta_cli.index_alias`; `--check` on them exits 0 clean or 1 on a content drift finding.
        command_class="read",
        human_recipe="list",
        agent_record_kind="result",
        mutation_gate="dry_run_default",
        empty_error_renderer="shared_empty_result",
        legacy_flags=("--json", "--agent", "--check", "--limit"),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="rename",
        command_class="mutation",
        human_recipe="preview",
        agent_record_kind="result",
        mutation_gate="dry_run_default",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(
            "--slug",
            "--set",
            "--order",
            "--new-date",
            "--apply",
            "--no-refs",
            "--allow-invalid-order",
            "--json",
            "--agent",
        ),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="group",
        command_class="mutation",
        human_recipe="preview",
        agent_record_kind="result",
        mutation_gate="dry_run_default",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(
            "--set",
            "--order",
            "--new-date",
            "--rename",
            "--apply",
            "--no-refs",
            "--allow-invalid-order",
            "--json",
            "--agent",
        ),
        exit_contract=(0, 2),
    ),
    # awinbox Order 01 (61soy-seh38): `aw adopt` files ONE raw `.aw/inbox/` drop into a typed records
    # tree. Declared as a `mutation` with `dry_run_default`, modeled on `research new` / `archive`:
    # the preview/`--apply` pair IS its suggest-then-confirm gate, so there is no separate prompt.
    CommandDeclaration(
        command="adopt",
        command_class="mutation",
        human_recipe="preview",
        agent_record_kind="result",
        mutation_gate="dry_run_default",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(
            "--type",
            "--kind",
            "--slug",
            "--set",
            "--model",
            "--summary",
            "--topic",
            "--date",
            "--order",
            "--concerns",
            "--targets",
            "--author",
            "--status",
            "--actor",
            "--allow-leaks",
            "--yes",
            "--retype",
            "--apply",
            "--overwrite",
        ),
        exit_contract=(0, 2),
    ),
    # metastore 20jez-pep11 (spec 45xew-rij49 4.2 SHORT DESCRIPTION, OQ-30): set or clear short_description
    # on a single existing record across the 7 artifact_meta record trees, including terminal records.
    # Exit 2: Invalid selector, zero or multiple selector matches, or unsafe/invalid --summary value.
    CommandDeclaration(
        command="describe",
        command_class="mutation",
        human_recipe="preview",
        agent_record_kind="result",
        mutation_gate="dry_run_default",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--summary", "--clear", "--apply", "--dir", "--json", "--agent"),
        exit_contract=(0, 2),
    ),
    # metastore `77zot-vet48` (spec `45xew-rij49` 4.3, 4.7, 4.8): preview and apply mirror, move, journal,
    # and confirmed diverged-tail repairs over `artifact_meta.repair`.
    CommandDeclaration(
        command="meta repair",
        command_class="mutation",
        human_recipe="preview",
        agent_record_kind="result",
        mutation_gate="dry_run_default",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--apply", "--confirm", "--dir", "--json", "--agent"),
        exit_contract=(0, 2),
    ),
    # metastore `76wad-sax64` (spec `45xew-rij49` 4.1a, 4.2, 4.6): the two DORMANT log-only writers. Each
    # writes immediately (one appended review event; one walkthrough plus its log), like
    # `backlog note`, so `mutation_gate="none"`. Each refuses with exit 2, writing nothing, while
    # `metadata_schema` is below 2 and on any refused payload; there is no finding, hence no exit 1.
    CommandDeclaration(
        command="meta log-review",
        command_class="mutation",
        human_recipe="text",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(
            "--round",
            "--kind",
            "--verdict",
            "--readiness",
            "--review-depth",
            "--reviewer",
            "--review-ref",
            "--findings-summary",
            "--dir",
            "--json",
            "--agent",
        ),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="walkthrough new",
        command_class="mutation",
        human_recipe="text",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(
            "--set",
            "--order",
            "--target",
            "--slug",
            "--summary",
            "--dir",
            "--json",
            "--agent",
        ),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="archive",
        command_class="mutation",
        human_recipe="preview",
        agent_record_kind="result",
        mutation_gate="dry_run_default",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--keep", "--apply", "--keep-last", "--force"),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="set",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="auth_floor",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(
            "--policy-allow",
            "--policy-deny",
            "--message",
            "--by-human",
            "--accept-stale",
            "--actor",
            "--scope-reason",
            "--scope-ack",
            "--gate-kind",
            "--gate-ref",
            "--gate-summary",
            "--blocks-release",
            "--evidence",
            "--history-date",
            "--main-checkout",
            "--local-inputs",
            "--no-auto-close",
            "--dry-run",
            "--json",
            "--agent",
        ),
        exit_contract=(0, 1, 2),
    ),
    # cliverbs Order 03 (`28fod-toq58` E-03): top-level verb-first runner commands (`review`/`rev`,
    # `exec`, `plan`/`grad`/`graduate`) and `approve`. The three runner verbs are thin forwarded
    # `add_help=False` + `argparse.REMAINDER` leaves matching `run as` and `run ipd`; `approve`
    # mirrors `set`'s mutation gate and exit contract (0, 1, 2).
    CommandDeclaration(
        command="review",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="exec",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="plan",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="validate",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="approve",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="auth_floor",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(
            "--policy-allow",
            "--policy-deny",
            "--by-human",
            "--message",
            "--accept-stale",
            "--allow-open-questions",
            "--allow-unreviewed",
            "--skip-refused",
            "--dry-run",
            "--yes",
            "--dir",
            "--commit",
            "--no-commit",
            "--json",
            "--agent",
        ),
        exit_contract=(0, 1, 2),
    ),
    # --- Lifecycle, Setup & Migration Mutations ---
    CommandDeclaration(
        command="install",
        command_class="mutation",
        human_recipe="preview",
        agent_record_kind="result",
        mutation_gate="confirmation",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(
            "--dry-run",
            "--no-backup",
            "--no-prune",
            "-y",
            "--yes",
            "--preset",
            "--delivery-mode",
            "--records-backend",
            "--companion-dir",
            "--to-aw",
            "--keep-legacy",
            # migleftover Order 01 (26fit-coj80) E-02: the install-time leftover disposition, which
            # makes a cleanup reachable from `--to-aw` instead of being hardcoded to `defer`.
            "--leftovers",
            # installmore Order 02 (50siz-wuf70) E-02: target bin directory override for `aw install more`.
            "--bin-dir",
        ),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="setup",
        command_class="mutation",
        human_recipe="preview",
        agent_record_kind="result",
        mutation_gate="confirmation",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(
            "--root",
            "--recursive",
            "-y",
            "--yes",
            "--preset",
            "--delivery-mode",
            "--records-backend",
            "--companion-dir",
            "--to-aw",
            "--keep-legacy",
        ),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="uninstall",
        command_class="mutation",
        human_recipe="preview",
        agent_record_kind="result",
        mutation_gate="confirmation",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("-y", "--yes", "--dry-run", "--deep", "--force"),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="normalize-lanes",
        command_class="mutation",
        human_recipe="text",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--dir",),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="migrate-layout",
        command_class="mutation",
        human_recipe="preview",
        agent_record_kind="result",
        mutation_gate="confirmation",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(
            "--config",
            "--target-backend",
            "--root",
            "--output",
            "--dry-run",
            "--apply",
            "--confirm",
            "--fault-injection",
            "--leftovers",
            "--rename-to-grammar",
            "--json",
            "-y",
            "--yes",
        ),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="migrate",
        command_class="mutation",
        human_recipe="preview",
        agent_record_kind="result",
        mutation_gate="confirmation",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(
            "--apply",
            "--force",
            "--force-worktree",
            "--commit",
            "--no-commit",
            "--agent",
            "--json",
        ),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="migrate metadata",
        command_class="mutation",
        human_recipe="preview",
        agent_record_kind="result",
        mutation_gate="confirmation",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(
            "--apply",
            "--force",
            "--force-worktree",
            "--agent",
            "--json",
        ),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="migrate layout",
        command_class="mutation",
        human_recipe="preview",
        agent_record_kind="result",
        mutation_gate="confirmation",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(
            "--config",
            "--target-backend",
            "--root",
            "--output",
            "--dry-run",
            "--apply",
            "--confirm",
            "--fault-injection",
            "--leftovers",
            "--rename-to-grammar",
            "--json",
            "-y",
            "--yes",
        ),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="migrate artifact-ids",
        command_class="mutation",
        human_recipe="preview",
        agent_record_kind="result",
        mutation_gate="confirmation",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(
            "--preview",
            "--dry-run",
            "--apply",
            "--pause",
            "--preview-token",
            "--commit",
            "--no-commit",
            "--agent",
            "--json",
        ),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="migrate questions",
        command_class="mutation",
        human_recipe="preview",
        agent_record_kind="result",
        mutation_gate="confirmation",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(
            "--preview",
            "--dry-run",
            "--apply",
            "--preview-token",
            "--include-terminal",
            "--commit",
            "--no-commit",
            "--agent",
            "--json",
        ),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="check-local-leaks",
        command_class="check",
        human_recipe="check",
        agent_record_kind="result",
        mutation_gate="confirmation",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(
            "--history",
            "--max-commits",
            "--wheel",
            "--warn",
            "--staged",
            "--agent",
            "--fix",
            "--yes",
            "--dry-run",
            "--configure",
        ),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        # ipdgates Order 58nug-wut16: local pre-commit gate on raw plan->executed commits. A check-class,
        # read-only gate (reads the staged diff + .aw/state/; makes no changes). Exit 0 ok/no-op,
        # 1 refused. Invoked by the repo:local pre-commit hook, not typically by a human.
        command="ipd-executed-gate",
        command_class="check",
        human_recipe="check",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--agent", "--json"),
        # Exit 2 added by IPD 24wuq-kok31: argparse usage-error floor (not a domain outcome).
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        # proclint 14mem-zos95: local pre-commit gate on raw (untooled) INTERMEDIATE plan status changes.
        # The sibling of ipd-executed-gate; a check-class, read-only gate (reads the staged diff;
        # makes no changes). Exit 0 ok/no-op, 1 refused. Invoked by the repo:local pre-commit hook.
        command="ipd-status-untooled-gate",
        command_class="check",
        human_recipe="check",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--agent", "--json"),
        # Exit 2 added by IPD 24wuq-kok31: argparse usage-error floor (not a domain outcome).
        exit_contract=(0, 1, 2),
    ),
    # --- IPD / Plans Family ---
    CommandDeclaration(
        command="ipd board",
        command_class="read",
        human_recipe="board",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="shared_empty_result",
        legacy_flags=("--status", "--agent"),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="ipd lint",
        command_class="check",
        human_recipe="check",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--phase", "--all", "--legacy", "--agent"),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        # execset Order 23rak-dif40: compile an approved IPD Set into a plan-only execution manifest.
        # Read/check-class: it never launches a worker or mutates a tracked file; it compiles the
        # Set graph and inspects it. Exit 0 ok / 1 invalid Set (SetPlanError) / 2 cannot-run
        # (missing set-id or --plan-only). --agent emits byte-stable JSON.
        command="ipd execute-set",
        command_class="check",
        human_recipe="check",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--plan-only", "--resume", "--dir", "--agent"),
        exit_contract=(0, 1, 2, 3),
    ),
    CommandDeclaration(
        command="ipd scaffold",
        command_class="mutation",
        human_recipe="preview",
        agent_record_kind="result",
        mutation_gate="dry_run_default",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(
            "--plan-role",
            "--kind",
            "--title",
            "--path",
            "--set",
            "--order",
            "--legacy-name",
            "--author",
            "--summary",
            "--attended",
            "--main-checkout",
            "--local-inputs",
            "--scope-paths",
            "--scope",
            "--blocks-release",
            "--quick",
            "--apply",
            "--overwrite",
        ),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        # quickpipe Order 02 (39zuj-qah75): `aw ipd quick` shares `ipd scaffold`'s implementation
        # (spec 96kuv-bif43 Section 7.1). Exit 0 clean/preview, 1 overwrite refusal, 2 usage or
        # quick-pipeline admission refusal.
        command="ipd quick",
        command_class="mutation",
        human_recipe="preview",
        agent_record_kind="result",
        mutation_gate="dry_run_default",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(
            "--title",
            "--set",
            "--order",
            "--author",
            "--priority",
            "--work-kind",
            "--scope",
            "--scope-paths",
            "--blocks-release",
            "--summary",
            "--path",
            "--legacy-name",
            "--apply",
            "--overwrite",
        ),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="ipd sync",
        command_class="mutation",
        human_recipe="preview",
        agent_record_kind="result",
        mutation_gate="dry_run_default",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--apply",),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        # rdyrecheck Order 01 (39vic-bis53): re-evaluate a stale `- Readiness: no-go`. A MUTATION-class verb
        # (it rewrites an attestation field and appends a history record) gated dry-run-by-default,
        # like `ipd scaffold`/`ipd sync`, because the preview is what lets a human read the computed
        # per-condition reasons before anything is written. Its write target is pinned to
        # `go-pending-approval`, which still requires human approval, so this verb can never clear a
        # plan to execute. Exit 0 swept (a REFUSAL is a correct outcome, not an error) / 2 cannot-run
        # (including an unresolvable or non-plan selector).
        command="ipd recheck-readiness",
        command_class="mutation",
        human_recipe="preview",
        agent_record_kind="result",
        mutation_gate="dry_run_default",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--apply", "--stale-findings", "--actor", "--dir"),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        # ipdgates Order 44xay-vis40: fail-closed execution-start receipt. A check-class gate: it
        # runs pre-execution lint and writes only a LOCAL, gitignored receipt (mutates no tracked
        # file), so it carries no tracked-tree mutation gate. Exit 0 ok / 1 findings / 2 cannot-run.
        command="ipd begin",
        command_class="check",
        human_recipe="check",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--actor", "--dir", "--agent", "--json"),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        # ipdgates Order 93quh-zoq35: atomic terminal transaction. A mutation-class verb (moves the plan,
        # refreshes the owned index, creates a path-scoped lifecycle commit) gated dry-run-by-default
        # (--apply performs it). Exit 0 ok / 1 refusal (gate/scope) / 2 cannot-run.
        command="ipd finalize",
        command_class="mutation",
        human_recipe="preview",
        agent_record_kind="result",
        mutation_gate="dry_run_default",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(
            "--policy-allow",
            "--policy-deny",
            "--actor",
            "--message",
            "--apply",
            "--scope-reason",
            "--scope-ack",
            "--dir",
            "--no-auto-close",
            "--verifier-verdict",
            "--decided-by",
            "--decision",
            "--agent",
            "--json",
        ),
        exit_contract=(0, 1, 2),
    ),
    # gradcover Order 03 (24fod-sut42 E-03, spec 76hik-sih74 2.5d): check orchestrator review readiness.
    CommandDeclaration(
        command="ipd coverage",
        command_class="check",
        human_recipe="check",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--host", "--model", "--no-commit", "--agent", "--json"),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="ipd set",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="auth_floor",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(
            "--policy-allow",
            "--policy-deny",
            "--message",
            "--by-human",
            "--accept-stale",
            "--actor",
            "--scope-reason",
            "--scope-ack",
            "--main-checkout",
            "--local-inputs",
            "--no-auto-close",
            "--dry-run",
            "--json",
            "--agent",
        ),
        exit_contract=(0, 1, 2),
    ),
    # --- Workflow Family ---
    CommandDeclaration(
        command="workflow validate",
        command_class="check",
        human_recipe="check",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--agent", "--json"),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="workflow compile",
        command_class="mutation",
        human_recipe="preview",
        agent_record_kind="result",
        mutation_gate="dry_run_default",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--apply", "--agent", "--json"),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="workflow check-generated",
        command_class="check",
        human_recipe="check",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--agent", "--json"),
        exit_contract=(0, 1, 2),
    ),
    # --- Run Family ---
    # runnamecollapse 74koy-sar61 E-06: the surface is split by DIRECTION, so the declarations follow the
    # leaves. `aw run` WRITES (start/record/cancel/finalize); `aw runs` READS (the nine viewers plus
    # the bare viewer table). `aw runs` itself was previously UNDECLARED while all twelve `run *`
    # leaves were declared - i.e. the invested surface was the undeclared one - which is fixed here.
    # NOTE on the BARE `aw runs` (which renders the viewer table): it is deliberately NOT declared.
    # `COMMAND_INVENTORY` declares LEAVES, and `discover_parser_leaves` only reports parsers with no
    # subparsers, so a family ROOT is never a leaf. Declaring a family root would appear in the
    # harness's declared_absent census, though the restored gate
    # (`test_command_surface_declarations.test_zero_unreachable_command_declarations`) is BEHAVIORAL
    # and would not flag it because family roots resolve through the dispatch table. However,
    # declaring a root violates the convention: the other bare-invokable family roots (`aw ipd`
    # renders the board, `aw specs`, `aw backlog`, `aw prompts`, `aw research`, `aw config`) are
    # neither declared nor leaves (only `upgrade-test` was declared, an inconsistency owned by
    # open backlog item 69xes-kep69). The bare viewer's contract is carried by `runs list`, its
    # identical alias, which IS a leaf.
    CommandDeclaration(
        # The viewer table under its own name; identical to bare `aw runs` (same renderer, same
        # shared flag parent). The cross-noun duplicate `aw run list` was DELETED (E-04).
        command="runs list",
        command_class="read",
        human_recipe="table",
        agent_record_kind="summary",
        mutation_gate="none",
        empty_error_renderer="shared_empty_result",
        legacy_flags=(
            "--dir",
            "--repo",
            "--last",
            "--active",
            "--failed",
            "--set",
            "--ipd",
            "--status",
            "--since",
            "--detail",
            "--short",
            "--summary-only",
            "--latest-only",
            "--issues",
            "--all-classes",
            "--agent",
            "--json",
        ),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="runs show",
        command_class="read",
        human_recipe="detail",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--agent", "--json"),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="runs evidence",
        command_class="read",
        human_recipe="detail",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--agent", "--json"),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="runs verify-ledger",
        command_class="check",
        human_recipe="check",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--agent", "--json"),
        exit_contract=(0, 1, 2),
    ),
    # runanalytics Order 08 (`34mub-hud84`) E-01: the two ANALYTICS leaves under `aw runs`.
    #
    # WHY THESE TWO DECLARATIONS EXIST AT ALL, since a parser edit looks sufficient and is not:
    # `find_undeclared_leaves` is asserted EMPTY by
    # `tests/test_command_surface_declarations.py::test_zero_undeclared_parser_leaves`, and
    # `tests/conformance_matrix.required_scenarios` derives each leaf's REQUIRED scenario set from
    # the `command_class` declared here. So registering a subparser without a declaration fails a
    # named fail-closed CI job, and declaring the wrong class demands the wrong coverage.
    #
    # `analyze` IS A `mutation` AND THAT IS NOT COSMETIC. `aw runs` is documented as "the READING
    # half of the run surface", read-only except `repair`. `analyze` updates the analytics cache and
    # publishes a report bundle, so it is the SECOND exception; declaring it `read` would be a false
    # entry in the normative inventory AND would demand `domain_failure` instead of the
    # `success_preview` a mutation owes. `_RUNS_DESCRIPTION` is corrected to match (E-02).
    #
    # `mutation_gate="none"` is deliberate and is the honest value: the four-value vocabulary is
    # none/dry_run_default/confirmation/auth_floor, and `analyze` needs no gate because it writes
    # ONLY inside the reserved, gitignored `analytics/` namespace that Order 01 owns and Order 02
    # documents as DISPOSABLE derived state. It never touches a source run directory, never commits,
    # and never leaves that namespace (`publish_bundle` REFUSES a target outside it).
    #
    # THE EXIT CONTRACT IS RECONCILED WITH THE AGENT SCHEMA, not chosen freely. Eight declarations in
    # this inventory use a code above 2, but `agent_schema.validate_agent_record` requires a
    # result/summary/error record's `exit` to be in (0, 1, 2). Both leaves emit agent records, so
    # both contracts are capped at (0, 1, 2) and no code above 2 is reachable on either path.
    CommandDeclaration(
        command="runs analyze",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--agent", "--json"),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="runs query",
        command_class="read",
        human_recipe="detail",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--agent", "--json"),
        exit_contract=(0, 1, 2),
    ),
    # runanalytics Order 09 (`75yig-dek22`) E-01: the two DATA-SHARING leaves under `aw runs`.
    #
    # THESE ARE THE THIRD AND FOURTH MUTATING VERBS ON A NOUN DOCUMENTED AS THE READING HALF, and
    # both `cli._DESCRIPTIONS["runs"]` and `cli._RUNS_DESCRIPTION` now name all four by name rather
    # than counting to a number that keeps going stale (`repair`, `analyze`, `export`, `submit`).
    #
    # THE GATES ARE DIFFERENT FROM EACH OTHER AND NEITHER IS `none`, which is the whole point of
    # declaring them. The field is a machine-readable statement of HOW a verb is authorized, so a
    # wrong value is a false entry in the normative inventory, not a cosmetic one. Re-measured across
    # all 135 declarations: `none` 96, `dry_run_default` 22, `confirmation` 10, `auth_floor` 7 (the
    # plan's review-time figures were 91/21/10/7 over 129 declarations).
    #
    #   `runs export`  -> `dry_run_default`. It PREVIEWS by default and writes a bundle only under
    #                     `--apply`, which is exactly what the 22 existing `dry_run_default` verbs
    #                     mean. A `raw` export additionally needs the attestation, but the default
    #                     posture of the verb is "show me what would leave".
    #   `runs submit`  -> `auth_floor`. It is authorized by an explicit `--by-human` attestation
    #                     naming the tier AND the destination, which is the mechanism every existing
    #                     `auth_floor` verb uses (`status_set` refuses a transition needing the
    #                     attestation when the flag is absent). `confirmation` would assert a TTY
    #                     prompt that implemented spec `20260815-51guk-gox88-01` deliberately RETIRED, and
    #                     that this plan's stop conditions forbid reintroducing.
    #
    # BOTH ARE `mutation`, INCLUDING `submit`, EVEN THOUGH SUBMISSION IS UNAVAILABLE TODAY. No
    # endpoint, operator, retention policy, deletion method or contact is approved anywhere in this
    # repository, so `submit` returns an actionable `unavailable` and transmits nothing. Declaring it
    # `read` on that basis would be wrong twice over: it writes a local receipt on every path, and the
    # class drives which conformance scenarios are REQUIRED (`mutation` owes `success_preview`).
    #
    # THE EXIT CONTRACT IS CAPPED AT (0, 1, 2) for the same reason Order 08's pair is:
    # `agent_schema.validate_agent_record` requires a result/summary/error record's `exit` to be in
    # (0, 1, 2), and both leaves emit agent records on every path. `submit`'s refusals (including the
    # expected `unavailable`) are exit 1; a usage error or cannot-run is 2.
    CommandDeclaration(
        command="runs export",
        command_class="mutation",
        human_recipe="preview",
        agent_record_kind="result",
        mutation_gate="dry_run_default",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--agent", "--json"),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="runs submit",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="auth_floor",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--agent", "--json"),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="runs answer",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--answer", "--choice", "--group", "--agent", "--json"),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="runs watch",
        command_class="read",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(
            "--dir",
            "--repo",
            "--latest",
            "--tail",
            "--from-start",
            "--once",
            "--follow",
            "--no-statusbar",
            "--interval",
            "--agent",
            "--json",
            "--fields",
            "--verbose",
        ),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="runs import-turns",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--dir", "--repo", "--dry-run", "--agent", "--json"),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="runs turns",
        command_class="read",
        human_recipe="detail",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(
            "--id6",
            "--ipd",
            "--role",
            "--item-kind",
            "--currency",
            "--dir",
            "--repo",
            "--agent",
            "--json",
        ),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="run init",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--workflow", "--run-id", "--agent", "--json"),
        exit_contract=(0, 2, 6),
    ),
    CommandDeclaration(
        command="run start",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--workflow", "--actor", "--step", "--agent", "--json"),
        exit_contract=(0, 2, 3, 5, 6),
    ),
    # `command_class="read"`: `runs next` reconstructs state and reports runnable steps without
    # writing to the ledger or disk, matching `RUNS_VIEWER_LEAF_NAMES` and `run_cli` docstring.
    #
    # `exit_contract=(0, 2, 3, 5, 7)`:
    # - 0: `EXIT_OK` from `_run_next`'s terminal-run arm (`if terminal: return EXIT_OK`) and from
    #   its runnable-steps arm (`return EXIT_OK if runnable_ids else EXIT_BLOCKED`).
    # - 2: `EXIT_INVALID_INVOCATION` from `_resolve_or_error`'s `_emit_no_target` and
    #   `_emit_ledger_not_found` arms, from `_build_engine`'s empty-ledger and catch-all read-failure
    #   arms, and from argparse's own usage error on invalid flags.
    # - 3: `EXIT_BLOCKED` from `_run_next`'s final `return EXIT_OK if runnable_ids else EXIT_BLOCKED`,
    #   reached by a non-terminal run with no runnable steps.
    # - 5: `EXIT_CORRUPTED_LEDGER` from `_build_engine`'s `LedgerCorruption` arm and from `_run_next`'s
    #   own `except store.LedgerCorruption` arm.
    # - 7: `EXIT_NOT_A_LEDGER` from `_build_engine`'s `NotALedgerError` arm via `_emit_not_a_ledger`.
    #
    # Two negatives are deliberate:
    # (a) Exit 3 is reachable on both `runs next` and `runs resume`, by different mechanisms:
    # `next`'s 3 comes from its `runnable_ids` check (`return EXIT_OK if runnable_ids else EXIT_BLOCKED`),
    # while `resume`'s 3 comes from `UnknownOutcomeError` when an interrupted step is detected.
    # (b) 1 IS ABSENT DELIBERATELY: `_run_next` never returns `EXIT_INCOMPLETE`, and adding it would
    # oblige a `domain_failure` conformance scenario in `tests/conformance_matrix.required_scenarios`,
    # which keys precisely on `1 in decl.exit_contract` for a `read` class, for an outcome this verb
    # does not produce. This obligation is enforced by `tests/test_conformance_matrix_structure.py`,
    # and 1 is omitted on correctness grounds rather than because nothing would catch it. The contract
    # is not capped at (0, 1, 2) because only exit-0/1 answers and exit-1 and exit-2 refusals are
    # records while codes 3 to 7 stay bare.
    CommandDeclaration(
        command="runs next",
        command_class="read",
        human_recipe="list",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--workflow", "--agent", "--json"),
        exit_contract=(0, 2, 3, 5, 7),
    ),
    CommandDeclaration(
        command="run record",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(
            "--workflow",
            "--actor",
            "--step",
            "--state",
            "--agent",
            "--json",
        ),
        exit_contract=(0, 2, 3, 5, 6),
    ),
    # `command_class="read"`: `runs resume` reconstructs state and reports resumable steps without
    # writing to the ledger or disk, matching `runs next` and `RUNS_VIEWER_LEAF_NAMES`.
    #
    # `exit_contract=(0, 2, 3, 5, 7)`:
    # - 0: successful report of resumable steps or pending state.
    # - 2: ledger file not found, empty ledger, missing/invalid workflow, or argparse usage error.
    # - 3: `EXIT_BLOCKED` from `_run_resume`'s `except run_recovery.UnknownOutcomeError` arm, restored
    #   by plan `96kos-caf52` via durable `step_started` records.
    # - 5: `EXIT_CORRUPTED_LEDGER` from `LedgerCorruption` (e.g. broken hash chain or unparseable JSON).
    # - 7: `EXIT_NOT_A_LEDGER` from `NotALedgerError` (e.g. non-ledger JSONL missing envelope fields).
    #
    # Two negatives are deliberate:
    # (a) Exit 3 is RESTORED AS REACHABLE by plan `96kos-caf52`: `_run_resume` returns `EXIT_BLOCKED` from
    # its `except run_recovery.UnknownOutcomeError` arm when `run_recovery.detect_unknown_outcomes`
    # detects an interrupted step (`run_state.STATE_RUNNING` with `last_attempt_state is None`).
    # Plan `96kos-caf52` made this state durable across processes by appending a `step_started` record
    # at start, which `reconstruct_state` replays order-aware to reconstruct `running`/`None`.
    # (b) Exit 1 is ABSENT DELIBERATELY: `_run_resume` never returns `EXIT_INCOMPLETE`, and adding it
    # would oblige a `domain_failure` conformance scenario (`tests/conformance_matrix.py`) for an
    # outcome the verb does not produce (same reasoning as `show review-decisions`). The contract is not
    # capped at (0, 1, 2) because only exit-0/1 answers and exit-1 and exit-2 refusals are records
    # while codes 3 to 7 stay bare.
    CommandDeclaration(
        command="runs resume",
        command_class="read",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--workflow", "--agent", "--json"),
        exit_contract=(0, 2, 3, 5, 7),
    ),
    CommandDeclaration(
        command="run cancel",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--workflow", "--actor", "--reason", "--agent", "--json"),
        # Exit 2 added by IPD 24wuq-kok31: argparse usage-error floor, not a run-execution vocabulary outcome.
        exit_contract=(0, 2, 5, 6),
    ),
    # `command_class="read"`: `runs status` reconstructs state and displays run progress without
    # writing to the ledger or disk, matching `RUNS_VIEWER_LEAF_NAMES`.
    #
    # `exit_contract=(0, 1, 2, 3, 5, 7)`:
    # - 0: `EXIT_OK` from `_run_status` when run is terminal and state is `run_state.STATE_COMPLETE`.
    # - 1: `EXIT_INCOMPLETE` from `_run_status`'s tail for any non-terminal run (e.g. `STATE_PENDING`),
    #   representing ordinary work-in-progress status rather than an error.
    # - 2: `EXIT_INVALID_INVOCATION` from `_resolve_or_error`'s `_emit_no_target` and
    #   `_emit_ledger_not_found` arms, from `_build_engine`'s empty-ledger and catch-all read-failure
    #   arms, and from argparse's own usage error on invalid flags.
    # - 3: `EXIT_BLOCKED` from `_run_status` when run is terminal and state is `run_state.STATE_CANCELLED`.
    # - 5: `EXIT_CORRUPTED_LEDGER` from `_build_engine`'s `LedgerCorruption` arm and from `_run_status`'s
    #   own `except store.LedgerCorruption` arm.
    # - 7: `EXIT_NOT_A_LEDGER` from `_build_engine`'s `NotALedgerError` arm via `_emit_not_a_ledger`.
    #
    # Sibling asymmetry with `runs next`:
    # `status` KEEPS 1 while `next` omits it, and the two declarations therefore have different
    # `required_scenarios` under `tests/conformance_matrix.required_scenarios`: `status` obliges a
    # `domain_failure` row while `next` does not. This asymmetry is genuine and reflects the verbs'
    # real behavior (`_run_status` returns `EXIT_INCOMPLETE` on work-in-progress, whereas `_run_next`
    # returns `EXIT_OK` if runnable steps remain or `EXIT_BLOCKED` if none are runnable). It must
    # not be "tidied" into symmetry. Because `status` already declared 1 prior to plan `66muq-siz62`,
    # widening with 2 and 7 changes no required conformance scenario.
    CommandDeclaration(
        command="runs status",
        command_class="read",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--workflow", "--agent", "--json"),
        exit_contract=(0, 1, 2, 3, 5, 7),
    ),
    # runprofile Order 04 (95fox-tew89) E-01: the two HOST-NEUTRAL DISPATCH routes on the writing noun.
    # `aw run as <profile> ...` and `aw run ipd ...` forward argv verbatim to the resolved host
    # runner's own parser (`add_help=False` + `argparse.REMAINDER`, the same mechanism `oc runipd`
    # uses), so the driver owns help, output, and exit codes. Declared as MUTATIONS for the same
    # reason `oc runipd` is: a run writes commits, durable run state, and lifecycle transitions.
    # `legacy_flags=()` is the truth, not an omission - these routes declare no flags of their own.
    CommandDeclaration(
        command="run as",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="run ipd",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="run finalize",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="auth_floor",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--workflow", "--actor", "--agent", "--json"),
        # Exit 2 added by IPD 24wuq-kok31: argparse usage-error floor, not a run-execution vocabulary outcome.
        exit_contract=(0, 1, 2, 4, 6),
    ),
    CommandDeclaration(
        command="run verify",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(
            "--workflow",
            "--actor",
            "--requirement",
            "--result",
            "--agent",
            "--json",
        ),
        exit_contract=(0, 2, 3, 5, 6),
    ),
    CommandDeclaration(
        # execset Order 05 (71dud-pis80): read-only inspection of a Set run's durable decisions
        # projection under .aw/workflow-artifacts/<workflow>/<run-id>/. Exit 0 found / 1 none / 2 missing.
        command="runs decisions",
        command_class="read",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--workflow", "--agent", "--json"),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        # execset Order 05 (71dud-pis80): read-only inspection of a Set run's unresolved-questions
        # projection. Exit 0 open / 1 none / 2 missing.
        command="runs questions",
        command_class="read",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--workflow", "--agent", "--json"),
        exit_contract=(0, 1, 2),
    ),
    # --- Research Family ---
    CommandDeclaration(
        command="research new",
        command_class="mutation",
        human_recipe="preview",
        agent_record_kind="result",
        mutation_gate="dry_run_default",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(
            "--research-kind",
            "--kind",
            "--slug",
            "--summary",
            "--set",
            "--model",
            "--topic",
            "--date",
            "--apply",
            "--overwrite",
        ),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="research new-comparison",
        command_class="mutation",
        human_recipe="preview",
        agent_record_kind="result",
        mutation_gate="dry_run_default",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(
            "--set",
            "--slug",
            "--models",
            "--summary",
            "--topic",
            "--date",
            "--apply",
            "--overwrite",
        ),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="research set-assign",
        command_class="mutation",
        human_recipe="preview",
        agent_record_kind="result",
        mutation_gate="dry_run_default",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--set", "--order", "--date", "--apply"),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="research mv",
        command_class="mutation",
        human_recipe="preview",
        agent_record_kind="result",
        mutation_gate="dry_run_default",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--slug", "--research-kind", "--kind", "--model", "--apply"),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="research check-refs",
        command_class="check",
        human_recipe="check",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--agent",),
        exit_contract=(0, 1, 2),
    ),
    # metastore `37koj-qic33` (spec `45xew-rij49` 4.5): `aw research index` is an alias of `aw index rebuild`
    # served by `meta_cli.index_alias`, which also serves the typed `aw index <type>` spellings
    # (those are positional values of the `index` leaf above, so they share its declaration).
    CommandDeclaration(
        command="research index",
        command_class="alias",
        human_recipe="list",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="delegated",
        legacy_flags=("--check", "--limit", "--agent"),
        exit_contract=(0, 1, 2),
        canonical_command="index rebuild",
    ),
    CommandDeclaration(
        command="research find",
        command_class="read",
        human_recipe="table",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="shared_empty_result",
        legacy_flags=("--id", "--set", "--topic", "--status"),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="research promote",
        command_class="mutation",
        human_recipe="preview",
        agent_record_kind="result",
        mutation_gate="dry_run_default",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--to", "--apply"),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="research check-miscategorized",
        command_class="check",
        human_recipe="check",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="research add-model",
        command_class="mutation",
        human_recipe="preview",
        agent_record_kind="result",
        mutation_gate="dry_run_default",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--normalize-from", "--apply"),
        exit_contract=(0, 2),
    ),
    # --- Host Family (hostcap-01 `39bij-ram60` E-06) ---
    #
    # Read-only inspection over the PROBED host capability contract in `host_sandbox_profile`.
    # Both leaves are reads: `mutation_gate="none"` because the namespace writes nothing at
    # all and there is no `--apply`. (`host probe` does EXECUTE probes, one of which builds
    # and removes a temporary jail, so it is repository-read-only rather than
    # side-effect-free; the gate classifies REPOSITORY mutation, which is none.)
    #
    # `exit_contract=(0, 2)` deliberately EXCLUDES 1: a capability the host does not support
    # is a legitimate ANSWER, not a finding against the command, and the refusal of an action
    # that needs it is reported by `preflight_host_capabilities` at the point of use. Claiming
    # exit 1 would also oblige a `domain_failure` conformance scenario these printers cannot
    # produce.
    CommandDeclaration(
        command="host probe",
        command_class="read",
        human_recipe="detail",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--agent", "--json"),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="host capabilities",
        command_class="read",
        human_recipe="detail",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--agent", "--json"),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="host qualify",
        command_class="check",
        human_recipe="detail",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--agent", "--json"),
        exit_contract=(0, 1, 2),
    ),
    # --- Backlog Family ---
    CommandDeclaration(
        command="backlog new",
        command_class="mutation",
        human_recipe="preview",
        agent_record_kind="result",
        mutation_gate="dry_run_default",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(
            "--summary",
            "--set",
            "--status",
            "--priority",
            # wkindname Order 01 (76ben-hen46) E-05: `--work-kind` is the preferred spelling and `--kind`
            # is the retained alias, so BOTH are declared here to keep the declared flag set matching
            # the parser's accepted set on the one backlog command where the flag is declared.
            "--work-kind",
            "--kind",
            "--slug",
            "--gate-kind",
            "--gate-ref",
            "--blocks-release",
            "--message",
            "--body",
            "--apply",
        ),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="backlog set",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="auth_floor",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(
            "--policy-allow",
            "--policy-deny",
            "--status",
            "--message",
            "--gate-kind",
            "--gate-ref",
            "--blocks-release",
            "--gate-dir",
            "--lane-carrier-ref",
            "--lane-carrier-path",
            "--evidence",
            # bklgkind 90var-rek28 E-05 / gatebypass 17qar-gop87 E-06: `--evidence` declared alongside the two
            # CLASSIFICATION setters. This entry is now MORE complete but still NOT complete: `--yes`
            # and `--commit/--no-commit` are accepted by the parser and remain undeclared here, left
            # alone deliberately because they are outside this plan's fence. The existing agreement
            # test is one-directional (it checks declared-minus-accepted, so an accepted-but-
            # undeclared flag passes today).
            "--work-kind",
            "--priority",
            "--dry-run",
            "--json",
            "--agent",
        ),
        exit_contract=(0, 1, 2),
    ),
    # plan `36hub-bih34` E-05: the backlog ANNOTATION verb, declared with the same shape as its `specs note`
    # precedent (mutation, `human_recipe="text"`, no mutation gate: a note writes one history record,
    # changes no status and moves no file, so there is nothing for a gate to protect).
    CommandDeclaration(
        command="backlog note",
        command_class="mutation",
        human_recipe="text",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--message", "--date"),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="backlog check",
        command_class="check",
        human_recipe="check",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--agent",),
        exit_contract=(0, 1, 2),
    ),
    # --- Specs Family & Spec Aliases ---
    CommandDeclaration(
        command="specs new",
        command_class="mutation",
        human_recipe="preview",
        agent_record_kind="result",
        mutation_gate="dry_run_default",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(
            "--title",
            "--slug",
            "--summary",
            "--date",
            "--apply",
        ),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="specs set",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="auth_floor",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(
            "--policy-allow",
            "--policy-deny",
            "--status",
            "--message",
            "--gate-kind",
            "--gate-ref",
            "--gate-summary",
            "--blocks-release",
            "--evidence",
            "--by-human",
            "--history-date",
            "--dry-run",
            "--json",
            "--agent",
        ),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="specs note",
        command_class="mutation",
        human_recipe="text",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--message", "--date"),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="specs check",
        command_class="check",
        human_recipe="check",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--agent",),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="specs migrate",
        command_class="mutation",
        human_recipe="text",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(
            "--status",
            "--canonical",
            "--gate-kind",
            "--gate-ref",
            "--gate-summary",
            "--date",
        ),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="spec set",
        command_class="alias",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="auth_floor",
        empty_error_renderer="delegated",
        canonical_command="specs set",
    ),
    CommandDeclaration(
        command="spec note",
        command_class="alias",
        human_recipe="text",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="delegated",
        canonical_command="specs note",
    ),
    CommandDeclaration(
        command="spec check",
        command_class="alias",
        human_recipe="check",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="delegated",
        canonical_command="specs check",
    ),
    CommandDeclaration(
        command="spec migrate",
        command_class="alias",
        human_recipe="text",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="delegated",
        canonical_command="specs migrate",
    ),
    # --- Prompts Family ---
    CommandDeclaration(
        command="prompts new",
        command_class="mutation",
        human_recipe="preview",
        agent_record_kind="result",
        mutation_gate="dry_run_default",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(
            "--slug",
            # promptid6 76pux-ber13 E-01: the set slot of the clustered name. Declared, not merely
            # accepted, so the declaration does not drift from the parser.
            "--set",
            "--prompt-kind",
            "--kind",
            "--status",
            "--author",
            "--targets",
            "--concerns",
            "--summary",
            "--date",
            "--time",
            "--apply",
        ),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="prompts set",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="auth_floor",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(
            "--policy-allow",
            "--policy-deny",
            "--message",
            "--by-human",
            "--dry-run",
            "--dir",
            "-y",
            "--yes",
            "--commit",
            "--no-commit",
            "--json",
            "--agent",
        ),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="prompts run",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(
            "--file",
            "--text",
            "--dir",
            "--host",
            "--as",
            "--model",
            "--variant",
            "--effort",
            "--isolate-worktree",
            "--add-dir",
            "--sandbox",
            "--audit",
            "--verify-only",
            "--session",
            "--continue",
            "--timeout",
            "--stall-timeout",
            "--quiet",
            "--raw",
            "--mark-executed",
            "--allow-terminal",
            "--message",
            "--dry-run",
            "--json",
            "--agent",
        ),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="drain",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(
            "--slice",
            "--agent-tag",
            "--resume-log",
            "--include-prompts",
            "--no-include-prompts",
            "--include-research",
            "--research-roster",
            "--research-with",
            "--research-synthesizer",
            "--allow-approve",
            "--allow-push",
            "--dir",
            "--host",
            "--as",
            "--model",
            "--variant",
            "--effort",
            "--isolate-worktree",
            "--add-dir",
            "--sandbox",
            "--session",
            "--continue",
            "--timeout",
            "--stall-timeout",
            "--quiet",
            "--raw",
            "--print-prompt",
            "--dry-run",
            "--json",
            "--agent",
        ),
        exit_contract=(0, 1, 2),
    ),
    # ----------------------------------------------------------------------------------------------
    # Leaves that shipped WITHOUT a declaration (backfilled).
    #
    # `find_undeclared_leaves` is the gate that is supposed to make an undeclared leaf impossible,
    # but it was comparing ALIAS spellings against canonical declarations, so its output was dominated
    # by ~33 alias false positives and the genuinely-undeclared leaves below hid in the noise. With
    # `discover_parser_leaves` now canonicalizing aliases, these are what remain, and each one is a
    # real command a user can invoke today with no declared output contract.
    #
    # Classification follows the shipped behavior, not aspiration: `command_class` from what the verb
    # DOES, `exit_contract` from what it can return, and `empty_error_renderer` per the rule in
    # `test_empty_error_renderer_classification_consistency` (only the listed query verbs use
    # `shared_empty_result`; everything else uses `renderer_boundary`).
    # --- config family (the `conf` spellings are aliases of these) ---
    CommandDeclaration(
        command="config show",
        command_class="read",
        human_recipe="detail",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--json", "--agent"),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="config get",
        command_class="read",
        human_recipe="detail",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--json", "--agent"),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="config is",
        command_class="read",
        human_recipe="detail",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--json", "--agent"),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="config set",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--json", "--agent"),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="config unset",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--json", "--agent"),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="config add",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--json", "--agent"),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        # `config rm` is an alias of this leaf.
        command="config remove",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--json", "--agent"),
        exit_contract=(0, 1, 2),
    ),
    # --- releases family (the `release` spellings are aliases of these) ---
    CommandDeclaration(
        command="releases list",
        command_class="read",
        human_recipe="list",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--json", "--agent"),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="releases show",
        command_class="read",
        human_recipe="detail",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--json", "--agent"),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="releases new",
        command_class="mutation",
        human_recipe="preview",
        agent_record_kind="result",
        mutation_gate="dry_run_default",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--json", "--agent", "--apply"),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="releases readiness",
        command_class="check",
        human_recipe="check",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--json", "--agent"),
        exit_contract=(0, 1, 2),
    ),
    # --- research verbs missing from the inventory ---
    CommandDeclaration(
        command="research pending",
        command_class="read",
        human_recipe="list",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--json", "--agent"),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="research set-outcome",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--json", "--agent"),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="research set-priority",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--json", "--agent"),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="research run",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(
            "--file",
            "--text",
            "--with",
            "--synthesizer",
            "--roster",
            "--concurrency",
            "--set",
            "--slug",
            "--topic",
            "--summary",
            "--require-web",
            "--no-web",
            "--no-synthesize",
            "--allow-partial",
            "--sandbox",
            "--add-dir",
            "--timeout",
            "--stall-timeout",
            "--commit",
            "--dry-run",
            "--dir",
            "--json",
            "--agent",
        ),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="research roster list",
        command_class="read",
        human_recipe="list",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--json", "--agent"),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="research roster set",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--with", "--synthesizer", "--concurrency", "--json", "--agent"),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="research roster rm",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--json", "--agent"),
        exit_contract=(0, 2),
    ),
    # --- ipd dependency setter ---
    CommandDeclaration(
        command="ipd dependencies set",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--json", "--agent"),
        exit_contract=(0, 1, 2),
    ),
    # depverb 89duq-jac70 E-03: the removal half of the same verb family. Declared with the SAME contract
    # as its `set` sibling because it is the same class of act (a path-scoped front-matter mutation
    # through the one shared writer), and the leaf must carry a declaration or
    # `find_undeclared_leaves` fails CI.
    CommandDeclaration(
        command="ipd dependencies remove",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--json", "--agent"),
        exit_contract=(0, 1, 2),
    ),
    # --- ipd scope_paths setters ---
    CommandDeclaration(
        command="ipd scope set",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--json", "--agent"),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="ipd scope add",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--json", "--agent"),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="ipd scope remove",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--json", "--agent"),
        exit_contract=(0, 1, 2),
    ),
    # --- host runner groups (the `opencode`/`antigravity` spellings are aliases) ---
    # These forward argv verbatim to the packaged drivers (`add_help=False` +
    # `argparse.REMAINDER`), so the driver's own parser owns help and exit codes. Declared as
    # mutations because a run writes commits, run state, and lifecycle transitions.
    #
    # runexitvocab 22gog-zav72 E-02: `exit_contract=(0, 1, 2, 3)`.
    # Exit 3 is reachable at the process exit: `oc_runipd.main` returns `run_queue(...)` unclamped on
    # both start and resume paths, which returns `runner_shared.run_exit_code(...)`, which delegates
    # to `run_evidence.aggregate_run_exit(...)`. When an item requires human approval, the aggregate
    # yields classification `run_evidence.AGGREGATE_NEEDS_INPUT`, which maps to exit 3.
    # The `needs_input` flag the gate clause reads is set at two production sites:
    # (1) the queue-build append in `runner_shared` via `item_needs_approval`, and
    # (2) the spec-artifact branch that sets it when a spec turn ends `reviewed`.
    # Exit 3 is required by spec `76hik-sih74` 5.6 row 3 ("Human input or explicit acknowledgement is
    # required") and spec `21bis-mex58` R7.3 (a parked run must exit with a distinct, non-failure status).
    #
    # Measured reachability limits:
    # `4` is not returned by the drivers at all, because a corrupt run state exits `2` per
    # spec `76hik-sih74` Section 5.6 (maintainer ruling 2026-10-15). Signal-derived codes
    # `130`/`143` arrive from a DIFFERENT `return` in `main` (the uncooperative-interrupt arm)
    # rather than through the aggregate return; per OQ-03, whether signal codes belong in
    # `exit_contract` is left deferred without declaring them here.
    CommandDeclaration(
        command="oc runipd",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(),
        exit_contract=(0, 1, 2, 3),
    ),
    # revsweep 91kat-jer88 E-05: `aw <host> review` is declared as an `alias`, not a `mutation`, because
    # that is what it IS: spec 76hik-sih74 2.1 defines it as exactly `run <selector> --action review`, and
    # `cli.expand_host_review_argv` implements it as a pure argv rewrite with no behavior of its own.
    # The class is load-bearing rather than cosmetic: `empty_error_renderer="delegated"` is REQUIRED
    # for an alias (test_empty_error_renderer_classification_consistency) and is also the truth here,
    # since the driver's own parser owns every message and exit code.
    #
    # TWO NEW LEAVES, NOT FOUR. `discover_parser_leaves` walks `sa.choices` but SKIPS a name that is
    # an argparse alias of an already-seen subparser (identity test), so the `opencode`/`antigravity`
    # host spellings do not surface as separate leaves; measured before and after, the undeclared set
    # was exactly {`oc review`, `agy review`}. The plan's F-12 predicted four based on an older
    # `discover_parser_leaves` that did not de-duplicate aliases; that function has since changed and
    # the count was re-measured rather than trusted.
    CommandDeclaration(
        command="oc prompt",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(),
        # Spec 76hik-sih74 Section 1.3: 0 for --help only, 10 for unverified
        # transport completion (EXIT_PROMPT_TRANSPORT_OK), 1 for host failure,
        # 2 for usage or driver error.
        exit_contract=(0, 1, 2, 10),
    ),
    CommandDeclaration(
        command="oc review",
        command_class="alias",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="delegated",
        legacy_flags=(),
        exit_contract=(0, 1, 2),
        canonical_command="oc runipd",
    ),
    CommandDeclaration(
        command="agy review",
        command_class="alias",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="delegated",
        legacy_flags=(),
        exit_contract=(0, 1, 2),
        canonical_command="agy runipd",
    ),
    CommandDeclaration(
        command="kiro review",
        command_class="alias",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="delegated",
        legacy_flags=(),
        exit_contract=(0, 1, 2),
        canonical_command="kiro runipd",
    ),
    CommandDeclaration(
        command="codex review",
        command_class="alias",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="delegated",
        legacy_flags=(),
        exit_contract=(0, 1, 2),
        canonical_command="codex runipd",
    ),
    CommandDeclaration(
        command="oc plan",
        command_class="alias",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="delegated",
        legacy_flags=(),
        exit_contract=(0, 1, 2),
        canonical_command="oc runipd",
    ),
    CommandDeclaration(
        command="agy plan",
        command_class="alias",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="delegated",
        legacy_flags=(),
        exit_contract=(0, 1, 2),
        canonical_command="agy runipd",
    ),
    CommandDeclaration(
        command="kiro plan",
        command_class="alias",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="delegated",
        legacy_flags=(),
        exit_contract=(0, 1, 2),
        canonical_command="kiro runipd",
    ),
    CommandDeclaration(
        command="codex plan",
        command_class="alias",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="delegated",
        legacy_flags=(),
        exit_contract=(0, 1, 2),
        canonical_command="codex runipd",
    ),
    # integpath-04 (`44wux-qiz50`) E-02, OQ-04 option (c): `aw <host> integrate <id6>` is declared as an
    # `alias` rather than a `mutation`, following the `<host> review` rows above and NOT the
    # `<host> runipd` row, because that is what it IS: `cli.expand_host_integrate_argv` implements it as
    # a pure argv rewrite onto the driver's own `integrate` subcommand, with no flag surface, no message
    # and no exit code of its own.
    #
    # THE CLASS IS LOAD-BEARING, NOT COSMETIC, in two measurable ways. FIRST,
    # `empty_error_renderer="delegated"` is REQUIRED of an alias
    # (`test_empty_error_renderer_classification_consistency`) and is also simply true here, since the
    # driver's parser owns every message. SECOND, a `mutation` row demands the extra `success_preview`
    # conformance scenario an `alias` row does not, so declaring a pure delegation as a mutation would
    # assert a contract of its own for a command whose whole contract is the driver's.
    #
    # DELIBERATELY NOT IN AN ALIAS_SAFE DICT (a live-equivalence capability of the deleted
    # conformance harness, not the restored declaration guard): that live equivalence gate
    # drove READ-ONLY leaves, and this verb merges to main. The thin-alias proof is the rewrite
    # function plus the diff, not that gate.
    CommandDeclaration(
        command="oc integrate",
        command_class="alias",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="delegated",
        legacy_flags=(),
        exit_contract=(0, 1, 2),
        canonical_command="oc runipd",
    ),
    CommandDeclaration(
        command="agy integrate",
        command_class="alias",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="delegated",
        legacy_flags=(),
        exit_contract=(0, 1, 2),
        canonical_command="agy runipd",
    ),
    CommandDeclaration(
        command="kiro integrate",
        command_class="alias",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="delegated",
        legacy_flags=(),
        exit_contract=(0, 1, 2),
        canonical_command="kiro runipd",
    ),
    CommandDeclaration(
        command="codex integrate",
        command_class="alias",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="delegated",
        legacy_flags=(),
        exit_contract=(0, 1, 2),
        canonical_command="codex runipd",
    ),
    CommandDeclaration(
        command="oc update-models",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--json", "--agent"),
        exit_contract=(0, 1, 2),
    ),
    # cmdsurf 63zoq-vek90 E-01: the two read leaves under `aw oc profile`.
    CommandDeclaration(
        command="oc profile list",
        command_class="read",
        human_recipe="table",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="shared_empty_result",
        legacy_flags=("--agent", "--json"),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="oc profile show",
        command_class="read",
        human_recipe="detail",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--agent", "--json"),
        exit_contract=(0, 2),
    ),
    # cmdsurf 63zoq-vek90 E-02: the three mutation leaves under `aw oc profile`.
    CommandDeclaration(
        command="oc profile add",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="confirmation",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(
            "--model",
            "--variant",
            "--oc-agent",
            "--replace",
            "--yes",
            "--set-default",
            "--agent",
            "--json",
        ),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="oc profile remove",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="confirmation",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(
            "--clear-default",
            "--replacement",
            "--yes",
            "--agent",
            "--json",
        ),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="oc profile default",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--clear", "--agent", "--json"),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="oc profile validate-default",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--agent", "--json"),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="agy profile list",
        command_class="read",
        human_recipe="table",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="shared_empty_result",
        legacy_flags=("--agent", "--json"),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="agy profile show",
        command_class="read",
        human_recipe="detail",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--agent", "--json"),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="agy profile add",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="confirmation",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(
            "--model",
            "--validate",
            "--no-validate",
            "--replace",
            "--yes",
            "--set-default",
            "--agent",
            "--json",
        ),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="agy profile remove",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="confirmation",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(
            "--clear-default",
            "--replacement",
            "--yes",
            "--agent",
            "--json",
        ),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="agy profile default",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--clear", "--agent", "--json"),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="agy profile validate-default",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--agent", "--json"),
        exit_contract=(0, 2),
    ),
    # kirorunner Order 04 (36gad-muc32, spec 72zaw-gop28 R-07): `aw kiro profile` leaves.
    CommandDeclaration(
        command="kiro profile list",
        command_class="read",
        human_recipe="table",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="shared_empty_result",
        legacy_flags=("--agent", "--json"),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="kiro profile show",
        command_class="read",
        human_recipe="detail",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--agent", "--json"),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="kiro profile add",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="confirmation",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(
            "--model",
            "--effort",
            "--kiro-agent",
            "--validate",
            "--no-validate",
            "--replace",
            "--yes",
            "--set-default",
            "--agent",
            "--json",
        ),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="kiro profile remove",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="confirmation",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(
            "--clear-default",
            "--replacement",
            "--yes",
            "--agent",
            "--json",
        ),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="kiro profile default",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--clear", "--agent", "--json"),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="kiro profile validate-default",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--agent", "--json"),
        exit_contract=(0, 2),
    ),
    # codexrunner Order 04 (42kuw-rib95): `aw codex profile` leaves.
    CommandDeclaration(
        command="codex profile list",
        command_class="read",
        human_recipe="table",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="shared_empty_result",
        legacy_flags=("--agent", "--json"),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="codex profile show",
        command_class="read",
        human_recipe="detail",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--agent", "--json"),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="codex profile add",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="confirmation",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(
            "--model",
            "--effort",
            "--validate",
            "--no-validate",
            "--replace",
            "--yes",
            "--set-default",
            "--agent",
            "--json",
        ),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="codex profile remove",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="confirmation",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(
            "--clear-default",
            "--replacement",
            "--yes",
            "--agent",
            "--json",
        ),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="codex profile default",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--clear", "--agent", "--json"),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="codex profile validate-default",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--agent", "--json"),
        exit_contract=(0, 2),
    ),
    # cliverbs Order 01 (38xan-quv61) E-03: host-neutral top-level `aw profile` leaves.
    CommandDeclaration(
        command="profile list",
        command_class="read",
        human_recipe="table",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="shared_empty_result",
        legacy_flags=("--agent", "--json"),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="profile show",
        command_class="read",
        human_recipe="detail",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--agent", "--json"),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="profile add",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="confirmation",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(
            "--host",
            "--model",
            "--variant",
            "--oc-agent",
            "--validate",
            "--no-validate",
            "--replace",
            "--yes",
            "--set-default",
            "--agent",
            "--json",
        ),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="profile remove",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="confirmation",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(
            "--clear-default",
            "--replacement",
            "--yes",
            "--agent",
            "--json",
        ),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="profile default",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--clear", "--host", "--agent", "--json"),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="profile default-runner",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--clear", "--agent", "--json"),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="profile set-state",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--agent", "--json"),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="profile clear-state",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--agent", "--json"),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="profile set-role",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--agent", "--json"),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="profile clear-role",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--agent", "--json"),
        exit_contract=(0, 2),
    ),
    # runexitvocab 22gog-zav72 E-02: `exit_contract=(0, 1, 2, 3)`. Shares the identical driver structure,
    # `run_queue` -> `runner_shared.run_exit_code` -> `run_evidence.aggregate_run_exit` call chain,
    # and `run_evidence.AGGREGATE_NEEDS_INPUT` exit 3 reachability as `oc runipd` (see comments above).
    CommandDeclaration(
        command="agy runipd",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(),
        exit_contract=(0, 1, 2, 3),
    ),
    CommandDeclaration(
        command="agy prompt",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(),
        # Spec 76hik-sih74 Section 1.3: 0 for --help only, 10 for unverified
        # transport completion (EXIT_PROMPT_TRANSPORT_OK), 1 for host failure,
        # 2 for usage or driver error.
        exit_contract=(0, 1, 2, 10),
    ),
    CommandDeclaration(
        command="kiro runipd",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(),
        exit_contract=(0, 1, 2, 3),
    ),
    CommandDeclaration(
        command="kiro prompt",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(),
        # Spec 76hik-sih74 Section 1.3: 0 for --help only, 10 for unverified
        # transport completion (EXIT_PROMPT_TRANSPORT_OK), 1 for host failure,
        # 2 for usage or driver error.
        exit_contract=(0, 1, 2, 10),
    ),
    CommandDeclaration(
        command="codex runipd",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(),
        exit_contract=(0, 1, 2, 3),
    ),
    CommandDeclaration(
        command="codex prompt",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(),
        # Spec 76hik-sih74 Section 1.3: 0 for --help only, 10 for unverified
        # transport completion (EXIT_PROMPT_TRANSPORT_OK), 1 for host failure,
        # 2 for usage or driver error.
        exit_contract=(0, 1, 2, 10),
    ),
    CommandDeclaration(
        command="agy sessions",
        command_class="read",
        human_recipe="list",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="agy clean-sessions",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="confirmation",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="agy view",
        command_class="read",
        human_recipe="detail",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(),
        exit_contract=(0, 1, 2),
    ),
    # --- work / commit lifecycle helpers ---
    CommandDeclaration(
        command="work begin",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--dir",),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="commit",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--message", "--no-commit"),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="finish",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--dir",),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="test",
        command_class="read",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="pwatch",
        command_class="read",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="runners",
        command_class="read",
        human_recipe="table",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(),
        exit_contract=(0, 1, 2),
    ),
    # upgrehearse Order 01 (22suz-xoz33): top-level `aw upgrade-test` graduated from tools/aw_upgrade_test.py.
    # NOTE on the BARE `aw upgrade-test` (64moy-tob30 / 69xes-kep69): it is deliberately NOT declared.
    # `COMMAND_INVENTORY` declares LEAVES, and `discover_parser_leaves` only reports parsers with no
    # subparsers, so a family ROOT is never a leaf. The bare root is bare-invokable and emits a schema-valid
    # `cannot-run` record through `_show_family_help` on the agent path, while its contract is carried by its
    # six leaves (`list`, `new`, `sandboxes`, `probe`, `env`, `clean`) which are all declared below,
    # mirroring how the bare `aw runs`, `aw ipd`, `aw specs`, and `aw backlog` are handled.
    CommandDeclaration(
        command="upgrade-test list",
        command_class="read",
        human_recipe="table",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="shared_empty_result",
        legacy_flags=("--installed-only", "--size", "--agent", "--json"),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="upgrade-test new",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(
            "--dest",
            "--sibling",
            "--strategy",
            "--no-run",
            "--rerun",
            "--verbose",
            "--yes",
            "--warn-bytes",
            "--agent",
            "--json",
        ),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="upgrade-test sandboxes",
        command_class="read",
        human_recipe="list",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="shared_empty_result",
        legacy_flags=("--root", "--agent", "--json"),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="upgrade-test probe",
        command_class="read",
        human_recipe="detail",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--agent", "--json"),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="upgrade-test env",
        command_class="read",
        human_recipe="detail",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--agent", "--json"),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="upgrade-test clean",
        command_class="mutation",
        human_recipe="preview",
        agent_record_kind="result",
        mutation_gate="dry_run_default",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--all", "--root", "--yes", "--agent", "--json"),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="completion",
        command_class="read",
        human_recipe="detail",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--shell",),
        exit_contract=(0, 1, 2),
    ),
    # --- pre-commit / pre-push gate entrypoints ---
    # Invoked by git hooks rather than typed by a human, but they ARE parser leaves with real exit
    # contracts (that is the whole point of a gate), so they carry declarations like anything else.
    CommandDeclaration(
        command="precommit-scope-gate",
        command_class="check",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--json",),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="prepush-authorization-gate",
        command_class="check",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--json",),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="backlog-blocking-close-gate",
        command_class="check",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--json",),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="ipd-dependency-statement-gate",
        command_class="check",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--agent", "--json"),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="meta-log-append-gate",
        command_class="check",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--agent", "--json"),
        exit_contract=(0, 1, 2),
    ),
    # --- shell-completion internal ---
    # `argparse.SUPPRESS`ed and machine-only (the shell calls it), but still a leaf.
    CommandDeclaration(
        command="__complete",
        command_class="read",
        human_recipe="detail",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(),
    ),
    # lanegc Order 01 (26qih-quy95) E-03, E-04, E-05: worker and review sweep lane inspection and pruning.
    CommandDeclaration(
        command="lanes list",
        command_class="read",
        human_recipe="table",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="shared_empty_result",
        legacy_flags=(),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="lanes prune",
        command_class="mutation",
        human_recipe="table",
        agent_record_kind="result",
        mutation_gate="dry_run_default",
        empty_error_renderer="shared_empty_result",
        legacy_flags=(),
        exit_contract=(0, 1, 2),
    ),
    # aw notify command family (Order 11 34cun-fux65)
    CommandDeclaration(
        command="notify status",
        command_class="read",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="notify setup telegram",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--full",),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="notify setup webhook",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--url", "--url-stdin", "--format", "--full"),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="notify setup command",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--full",),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="notify disable",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="notify test",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="notify listen",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(),
        exit_contract=(0, 1, 2),
    ),
    # --- Structured Open Questions (runneroq 15dat-bor18 / spec 95cah-bic45 R-06) ---
    CommandDeclaration(
        command="oq add",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="confirmation",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(
            "--from-json",
            "--qid",
            "--yes",
            "--commit",
            "--no-commit",
            "--dir",
            "--json",
            "--agent",
        ),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="oq revise",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="confirmation",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(
            "--from-json",
            "--blocking-change-reason",
            "--yes",
            "--commit",
            "--no-commit",
            "--dir",
            "--json",
            "--agent",
        ),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="oq list",
        command_class="read",
        human_recipe="table",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="shared_empty_result",
        legacy_flags=(
            "--set",
            "--id",
            "--status",
            "--blocking",
            "--format",
            "--dir",
            "--json",
            "--agent",
        ),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="oq show",
        command_class="read",
        human_recipe="detail",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="shared_empty_result",
        legacy_flags=("--all", "--dir", "--json", "--agent"),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="oq resolve",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="confirmation",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(
            "--answer",
            "--reason",
            "--by",
            "--source",
            "--yes",
            "--commit",
            "--no-commit",
            "--dir",
            "--json",
            "--agent",
        ),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="oq defer",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="confirmation",
        empty_error_renderer="renderer_boundary",
        legacy_flags=(
            "--trigger",
            "--carrier",
            "--carrier-evidence",
            "--carrier-declined",
            "--yes",
            "--commit",
            "--no-commit",
            "--dir",
            "--json",
            "--agent",
        ),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="oq check",
        command_class="check",
        human_recipe="check",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--dir", "--json", "--agent"),
        exit_contract=(0, 1, 2),
    ),
    # --- Synth Family (awsynth Order 12 `12boz-zix68`, spec `37jip-mej96` R-100..R-104) ---
    CommandDeclaration(
        command="synth spec",
        command_class="mutation",
        human_recipe="preview",
        agent_record_kind="result",
        mutation_gate="dry_run_default",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--apply", "--json", "--agent"),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="synth research",
        command_class="mutation",
        human_recipe="preview",
        agent_record_kind="result",
        mutation_gate="dry_run_default",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--apply", "--json", "--agent"),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="synth import",
        command_class="mutation",
        human_recipe="preview",
        agent_record_kind="result",
        mutation_gate="dry_run_default",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--apply", "--json", "--agent"),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="synth status",
        command_class="read",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--plan", "--explicit", "--export-config", "--json", "--agent"),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="synth list",
        command_class="read",
        human_recipe="list",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--active", "--set", "--json", "--agent"),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="synth findings",
        command_class="read",
        human_recipe="list",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--open", "--doc", "--severity", "--json", "--agent"),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="synth resume",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="dry_run_default",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--apply", "--json", "--agent"),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="synth accept",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="auth_floor",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--by-human", "--edit", "--json", "--agent"),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="synth reject",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="dry_run_default",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--reason", "--apply", "--json", "--agent"),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="synth decide",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="auth_floor",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--by-human", "--apply", "--json", "--agent"),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="synth cancel",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="dry_run_default",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--reason", "--apply", "--json", "--agent"),
        exit_contract=(0, 2),
    ),
    CommandDeclaration(
        command="synth finalize",
        command_class="mutation",
        human_recipe="status",
        agent_record_kind="result",
        mutation_gate="dry_run_default",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--apply", "--keep-draft", "--commit", "--json", "--agent"),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="synth config show",
        command_class="read",
        human_recipe="detail",
        agent_record_kind="result",
        mutation_gate="none",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--roster", "--json", "--agent"),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="synth config init",
        command_class="mutation",
        human_recipe="preview",
        agent_record_kind="result",
        mutation_gate="dry_run_default",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--apply", "--json", "--agent"),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="synth config set",
        command_class="mutation",
        human_recipe="preview",
        agent_record_kind="result",
        mutation_gate="dry_run_default",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--apply", "--json", "--agent"),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="synth config unset",
        command_class="mutation",
        human_recipe="preview",
        agent_record_kind="result",
        mutation_gate="dry_run_default",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--apply", "--json", "--agent"),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="synth config roster set",
        command_class="mutation",
        human_recipe="preview",
        agent_record_kind="result",
        mutation_gate="dry_run_default",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--default", "--apply", "--json", "--agent"),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="synth config roster rm",
        command_class="mutation",
        human_recipe="preview",
        agent_record_kind="result",
        mutation_gate="dry_run_default",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--apply", "--json", "--agent"),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="synth prune",
        command_class="mutation",
        human_recipe="preview",
        agent_record_kind="result",
        mutation_gate="dry_run_default",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--older-than", "--apply", "--json", "--agent"),
        exit_contract=(0, 1, 2),
    ),
    CommandDeclaration(
        command="docs cleanup",
        command_class="mutation",
        human_recipe="preview",
        agent_record_kind="result",
        mutation_gate="dry_run_default",
        empty_error_renderer="renderer_boundary",
        legacy_flags=("--json",),
        exit_contract=(0, 1, 2),
    ),
)

_DECLARATION_INDEX: Dict[str, CommandDeclaration] = {
    decl.command: decl for decl in COMMAND_INVENTORY
}


# --------------------------------------------------------------------------------------------------
# Query and Discovery API (Consumable by Order 05 Conformance Harness)
# --------------------------------------------------------------------------------------------------


def get_all_declarations() -> Tuple[CommandDeclaration, ...]:
    """Return all declared command leaves."""
    return COMMAND_INVENTORY


def get_declaration(command_name: str) -> Optional[CommandDeclaration]:
    """Lookup a command declaration by its command path string."""
    return _DECLARATION_INDEX.get(command_name.strip())


def get_declared_leaves() -> Set[str]:
    """Return the set of all declared command leaf strings (excluding bare 'aw')."""
    return {decl.command for decl in COMMAND_INVENTORY if decl.command != "aw"}


def get_standalone_scripts() -> Tuple[StandaloneScriptDeclaration, ...]:
    """Return all standalone installer script classifications."""
    return STANDALONE_SCRIPTS


def discover_parser_leaves(
    parser: argparse.ArgumentParser, prefix: str = ""
) -> Set[str]:
    """Recursively extract all CANONICAL leaf command paths from an argparse parser tree.

    ALIASES ARE EXCLUDED, and that is the whole subtlety here. ``add_parser("config",
    aliases=["conf"])`` registers the SAME parser object under both keys in ``sa.choices``, so a
    naive walk of ``choices`` reports ``conf get`` and ``config get`` as two distinct leaves. Since
    ``COMMAND_INVENTORY`` declares each command ONCE under its canonical name, every alias then
    surfaced as an "undeclared leaf": measured at 63 of them (`conf *`, `opencode *`,
    `antigravity *`, `release *`, `spec *`, ...), which is what turned
    ``test_zero_undeclared_parser_leaves`` and ``test_no_undeclared_parser_leaves`` red.

    Declaring the aliases would have been the wrong fix twice over: it would double the inventory,
    and it contradicts the design the surrounding tests already encode. ``AliasEquivalenceTests``
    owns alias behavior, and ``test_every_declared_leaf_gets_a_full_scenario_row_set`` says in its
    own comment that "alias leaves ... are not live matrix rows; aliases are gated by
    AliasEquivalenceTests". So aliases must not appear here in the first place.

    The canonical name is the FIRST key in ``sa.choices`` that maps to a given subparser object,
    because ``add_parser`` inserts the real name before its aliases; identity (``is``) is the test,
    not name comparison, so this holds for any alias spelling.
    """
    leaves: Set[str] = set()
    subparsers_actions = [
        a for a in parser._actions if isinstance(a, argparse._SubParsersAction)
    ]
    if not subparsers_actions:
        leaf = prefix.strip()
        if leaf:
            leaves.add(leaf)
        return leaves

    for sa in subparsers_actions:
        seen_subparsers: list[tuple[str, argparse.ArgumentParser]] = []
        for choice_name, subparser in sa.choices.items():
            # Skip a name that is an ALIAS of an already-seen subparser (same object).
            if any(subparser is prior for _, prior in seen_subparsers):
                continue
            seen_subparsers.append((choice_name, subparser))
            full_name = f"{prefix} {choice_name}".strip()
            leaves.update(discover_parser_leaves(subparser, full_name))
    return leaves


def discover_parser_roots(
    parser: argparse.ArgumentParser, prefix: str = ""
) -> Set[str]:
    """Recursively extract all CANONICAL root command paths from an argparse parser tree.

    A parser root is any parser node that HAS at least one ``argparse._SubParsersAction``,
    excluding the top-level parser itself (empty prefix).

    This is the inversion of ``discover_parser_leaves``: the two sets partition the non-empty
    nodes of the canonical parser tree and are disjoint by construction.

    ALIASES ARE EXCLUDED using the same first-key-by-identity rule as
    ``discover_parser_leaves``: only the first choice mapping to a given subparser object
    is traversed or reported.
    """
    roots: Set[str] = set()
    subparsers_actions = [
        a for a in parser._actions if isinstance(a, argparse._SubParsersAction)
    ]
    if not subparsers_actions:
        return roots

    name = prefix.strip()
    if name:
        roots.add(name)

    for sa in subparsers_actions:
        seen_subparsers: list[tuple[str, argparse.ArgumentParser]] = []
        for choice_name, subparser in sa.choices.items():
            if any(subparser is prior for _, prior in seen_subparsers):
                continue
            seen_subparsers.append((choice_name, subparser))
            full_name = f"{prefix} {choice_name}".strip()
            roots.update(discover_parser_roots(subparser, full_name))
    return roots


def find_undeclared_leaves(parser: argparse.ArgumentParser) -> Set[str]:
    """Return any parser leaves that lack a contract declaration in COMMAND_INVENTORY."""
    parser_leaves = discover_parser_leaves(parser)
    declared = get_declared_leaves()
    return parser_leaves - declared
