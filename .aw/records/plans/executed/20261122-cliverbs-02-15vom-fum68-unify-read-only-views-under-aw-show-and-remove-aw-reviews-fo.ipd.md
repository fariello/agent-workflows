---
id: 15vom-fum68
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/15vom-fum68.jsonl; use `aw show 15vom-fum68`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Unify read-only views under aw show and remove aw reviews for 2.0.0

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

Consolidate read-only inspection views under `aw show` (`stale-reviews`, `review-decisions`, `graduation`, `board`, `history`, `runs`, plus the `aw show artifact <selector>` escape hatch), route `aw show history <id6>` to durable tracked metadata history (`_run_show_meta`), and retire `aw reviews decisions` while keeping top-level `aw reviews` solely for `aw reviews record` per spec `12com-duv52` R-09 through R-11 (follow-up backlog `28jiz-mif11`, whose `45mih-hop53` gate has now executed, separately tracks relocating `aw reviews record` and removing `aw reviews` before 2.0.0).

## Scope

IN:
1. Replace the single-positional `p_show` parser in `agent_workflows/cli.py` with a hybrid subparser router (`_ShowViewOrArtifactSubParsersAction` + `_ShowArgumentParser`, modeled on `_ViewerOrLeafSubParsersAction` and `_RunsArgumentParser`) dispatching the seven reserved leaves (`stale-reviews`, `review-decisions`, `graduation`, `board`, `history`, `runs`, `artifact`) while preserving bare `aw show <id6|setid|status>` fallback and normalized selector flags (`13nor-yaz62`, transitive via `45qob-cuk24`).
2. Wire normalized selector filtering into `show stale-reviews` (building on `34pis-dup46`), `show review-decisions` (`agent_workflows/reviews.py::run_decisions`), and `show graduation` (`agent_workflows/cli.py::_run_graduation`).
3. Route `show history <id6>` to durable tracked workflow and metadata history (`agent_workflows/cli.py::_run_show_meta`, matching `aw show <id6> --history`) while leaving `aw record-history <id6>` intact for the machine-local gitignored sidecar, and keep `_runs_viewer_flags` isolated on `show runs` to avoid flag collisions.
4. Remove `aw reviews decisions` from `agent_workflows/cli.py` while keeping top-level `aw reviews` solely for `aw reviews record` (`76wad-sax64` / implemented spec `45xew-rij49`) until backlog `28jiz-mif11`.
5. Synchronize `agent_workflows/check_engine.py`, `agent_workflows/command_surface.py`, `tests/conformance_matrix.py`, `tests/test_usage_refusal_agent_record.py`, `tests/test_read_verb_zero_match_refusal.py`, `tests/test_review_decisions.py`, `tests/test_cli_show.py`, `docs/cli-output-contract.md`, `docs/artifact-lifecycles.md`, `.aw/records/reviews/README.md`, `.aw/system/workflows/plan-review/steps/s5-questions.md`, `.aw/system/workflows/plan-review-long/03-resolve-and-finalize.md`, and `CHANGELOG.md`, and add behavioral tests in `tests/test_show_views.py`.

OUT:
- Verb-first operational commands and shell completion updates (`28fod-toq58`).
- Relocating `aw reviews record` and removing top-level `aw reviews` (`28jiz-mif11`).

## Goal

Make `aw show` the single home for read-only inspection views (`stale-reviews`, `review-decisions`, `graduation`, `board`, `history`, `runs`, plus `artifact <selector>` as the reserved-name collision escape hatch and bare `<id6|setid|status>` lookups) and retire `aw reviews decisions` cleanly while keeping `aw reviews record` (`76wad-sax64` / implemented spec `45xew-rij49`) intact until follow-up backlog `28jiz-mif11` and leaving `aw record-history <id6>` intact for the machine-local sidecar.

```mermaid
flowchart LR
    SHOW["aw show <arg> ..."] --> ROUTE{"_ShowViewOrArtifactSubParsersAction: first token is a registered view leaf?"}
    ROUTE -->|stale-reviews| V1["subparser: stale-reviews (--diff + selectors, include_types=False)"]
    ROUTE -->|review-decisions| V2["subparser: review-decisions ([selector] --irreversible + selectors)"]
    ROUTE -->|graduation| V3["subparser: graduation (<source> --kind [dest=source_kind] + selectors)"]
    ROUTE -->|board| V4["subparser: board (selectors, include_types=False -> _run_plans)"]
    ROUTE -->|history| V5["subparser: history (<id6> [--format] -> _run_show_meta durable history)"]
    ROUTE -->|runs| V6["subparser: runs ([targets...] + _runs_viewer_flags -> run_viewer)"]
    ROUTE -->|artifact| V7["subparser: artifact (<selector> --history --format + selectors)"]
    ROUTE -->|Other token| FALL["sibling fallback parser: bare <id6|setid|status> (--history --format + selectors)"]
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

Common rules for every E-item in this plan:
- Register artifact selector flags only through `agent_workflows/selectors.py::add_selector_args` and parse them only through `agent_workflows/selectors.py::parse_selector_namespace` (`97dup-pot89` / `13nor-yaz62`). Map any `ValueError` from selector parsing to exit code 2 naming the offending token (`12com-duv52` R-03).
- Do not register `_runs_viewer_flags` (`-s`/`--short`, `-S`/`--summary-only`, `--status`, `--set`) on the same parser as `selectors.add_selector_args` (which owns `-s`/`--status`, `-S`/`--not-status`, `--set`); keep `_runs_viewer_flags` isolated on the `show runs` subparser.
- Write behavioral tests only (drive `cli.main(...)` or real handler entry points against temporary repositories; never inspect production source via `inspect`, `ast`, regex, or substring checks per `GUIDING_PRINCIPLES.md` P16). Mark all new test classes `@pytest.mark.core`.
- Do not write em or en dashes in user-facing prose (`docs/`, `CHANGELOG.md`).

### Task group 1: Hybrid `aw show` subparser router and reserved views

- [x] E-01 Replace the single-positional `p_show` parser in `agent_workflows/cli.py::p_show` and `agent_workflows/cli.py::_run_show` with a hybrid subparser router modeled on `agent_workflows/cli.py::_ViewerOrLeafSubParsersAction` and `agent_workflows/cli.py::_RunsArgumentParser` (introducing `_ShowViewOrArtifactSubParsersAction` and `_ShowArgumentParser`) to satisfy `12com-duv52` R-09 and `12com-duv52` R-10:
  1. Register seven real subparsers on `p_show`:
     - `stale-reviews`: `--diff`, `--dir`, `add_selector_args(..., include_types=False)`.
     - `review-decisions`: optional `selector`, `--irreversible`, `--dir`, `add_selector_args`.
     - `graduation`: required `source`, `--kind` with `dest="source_kind"` and `choices=("backlog", "spec")` (matching `p_graduation` so `_run_graduation` reads `args.source_kind`), `--dir`, `add_selector_args`.
     - `board`: `--dir`, `add_selector_args(..., include_types=False)`.
     - `history`: required `id6`, `--dir`, `--format` with `choices=("text", "json")` and `default=None`.
     - `runs`: `parents=[common, _runs_viewer_flags]`, optional `targets` `nargs="*"`, no `add_selector_args`.
     - `artifact`: required `action_ref`, `--dir`, `--history`, `--format` (`text|json`, `default=None`), `add_selector_args`.
  2. Attach a sibling fallback artifact-lookup parser to `_ShowViewOrArtifactSubParsersAction` carrying required `action_ref`, `--dir`, `--history`, `--format` (`text|json`, `default=None`), and `add_selector_args` (from `13nor-yaz62` E-03). Also register `--dir`, `--history`, `--format`, and `add_selector_args` on `p_show` itself (matching `agent_workflows/cli.py::p_runs`'s parent-plus-sibling pattern) so option-before-positional invocations (`aw show --history <id6>`, `aw show -s approved <setid>`) parse cleanly without colliding with `show runs` (which inherits only `[common, _runs_viewer_flags]`). Ensure bare `aw show` with no view or selector (including `aw show --agent` and `aw show --json`) exits 2 with `aw.agent/v1` cannot-run output (handling the empty-positional case explicitly in `_run_show` or via required routing, since an optional `_SubParsersAction.__call__` is skipped on empty argv).
  3. Dispatch `show artifact <selector>` to the same artifact lookup path as bare `aw show <selector>`, bypassing reserved view names (`12com-duv52` R-10).
  4. Dispatch `show board` to `agent_workflows/cli.py::_run_plans`, `show runs` to `agent_workflows/run_viewer.py::run_viewer_cli`, `show history <id6>` to `agent_workflows/cli.py::_run_show_meta(..., want_history=True, want_json_state=(getattr(args, "format", None) == "json"))` (rendering the exact durable git-tracked workflow and metadata history as `aw show <id6> --history`, while leaving `aw record-history <id6>` / `_run_record_history` intact for the machine-local gitignored sidecar per `OQ-02`), and `show graduation` to `agent_workflows/cli.py::_run_graduation` (when `selectors.parse_selector_namespace(args)` is non-empty, filter both `cluster.artifacts` and `cluster.forward_artifacts` by path via `selectors.filter_records(selectors.selector_records(repo_root, ...), spec, repo_root=repo_root)` and recompute `setids`, `artifact_count`, `forward_count`, and `terminal_count` from the filtered lists).
  5. Keep `--diff` strictly on `show stale-reviews` so passing `--diff` to bare `aw show <id6>` or any other `show` view exits 2 (preserving `34pis-dup46` E-03). Also reject parent-level `--history` on `show stale-reviews` (preserving `34pis-dup46` E-03) and reject parent-level `--history`, `--format`, or artifact selector flags placed before `runs` (`aw show -s approved runs`) with exit 2.
  - Depends on: none
  - Expected outcome: Every reserved view (`aw show stale-reviews`, `aw show review-decisions`, `aw show graduation <id6>`, `aw show board`, `aw show history <id6>`, `aw show runs`) plus `aw show artifact <selector>` and bare `aw show <id6>` (with flags before or after the selector) parse cleanly with native per-view `--help`, isolated flags (no `-s`/`-S` collision on `runs`), consistent `--json`/`--agent` output, durable history parity between `aw show history <id6>` and `aw show <id6> --history`, and exit 2 on invalid selector expressions, incompatible flags, bare `aw show`, or missing required view arguments.
  - Execution state: performed

- [x] E-02 Wire normalized selector filtering into `show stale-reviews` and `show review-decisions` (`12com-duv52` R-09), and migrate `agent_workflows/reviews.py` and `agent_workflows/check_engine.py` from `aw reviews decisions` to `aw show review-decisions` (`12com-duv52` R-11):
  1. In `agent_workflows/cli.py` (the `stale-reviews` handler added by `34pis-dup46` E-03), parse selector flags with `selectors.parse_selector_namespace(args, include_types=False)` and, when non-empty, narrow the merged self-stale and basis-stale plan rows with `selectors.filter_records(selectors.selector_records(repo_root, plan_paths), spec, repo_root=repo_root)` while keeping `review_basis.stale_bases(repo_root, prune=False)` strictly read-only.
  2. In `agent_workflows/reviews.py::run_decisions`, parse normalized selector flags with `selectors.parse_selector_namespace(args)` and, when non-empty, narrow review records by resolving each review's subject artifact (`r.subject_id`) and filtering via `selectors.filter_records`; update `CommandResult.command` / `cmd` from `"reviews decisions"` to `"show review-decisions"`, update `next_cmd` and `NextAction.command` (`"aw show review-decisions"`, `"aw show review-decisions --irreversible"`), and update the human empty-state prefix (`"aw show review-decisions: ..."`). Leave `agent_workflows/reviews.py::run_record` (`aw reviews record`) untouched.
  3. In `agent_workflows/check_engine.py` (`check.review-decision-unescalated` docstring at `evaluate_review_decision_escalation`), update `aw reviews decisions` references to `aw show review-decisions`.
  - Depends on: E-01
  - Expected outcome: `aw show stale-reviews` and `aw show review-decisions` honor normalized selector flags (`-p`, `-P`, `--sid`, `--nsid`, `-d`, `--mtime`, `--ctime`, etc.) and exit 2 on bad expressions; `reviews.run_decisions` emits `cmd="show review-decisions"` and `aw show review-decisions` recovery hints; zero `aw reviews decisions` references remain in `agent_workflows/reviews.py` and `agent_workflows/check_engine.py`, while `reviews.run_record` remains intact.
  - Execution state: performed

### Task group 2: Retire `aw reviews decisions` (keeping `aw reviews record`) and maintain command-surface parity

- [x] E-03 Remove `aw reviews decisions` while keeping top-level `aw reviews` solely for `aw reviews record` (`OQ-01` resolved 2026-11-27, `12com-duv52` R-11), and synchronize `agent_workflows/command_surface.py`, `tests/conformance_matrix.py`, and `tests/test_usage_refusal_agent_record.py` so the core merge gate stays green in Order 02:
  1. In `agent_workflows/cli.py`, remove `p_reviews_decisions`, its dispatch branch (`reviews_cmd == "decisions"`), and the `"reviews decisions"` entry in `agent_workflows/cli.py::_DESCRIPTIONS`. Keep top-level `p_reviews` and `p_reviews_record` (`76wad-sax64` / implemented spec `45xew-rij49`) intact until follow-up backlog `28jiz-mif11`, updating `p_reviews` help, epilog, `_DESCRIPTIONS["reviews"]`, `_DESCRIPTIONS["show"]`, and fallback `_show_family_help` hint (`"aw reviews record --help"`) so zero `aw reviews decisions` strings remain and users seeking decision auditing are pointed to `aw show review-decisions`.
  2. In `agent_workflows/command_surface.py`, follow the `runs` / `runs list` hybrid-parser convention (`agent_workflows/command_surface.py::COMMAND_INVENTORY` `"runs list"` comment): remove the bare `"show"` family-root `CommandDeclaration` (since `discover_parser_leaves` skips parent parsers with `_SubParsersAction`), add `CommandDeclaration` entries for all seven `show` subcommand leaves (`show stale-reviews`, `show review-decisions`, `show graduation`, `show board`, `show history`, `show runs` with `agent_record_kind="summary"` and `exit_contract=(0, 1, 2)` mirroring `runs list`, and `show artifact` carrying bare `show`'s artifact-lookup contract and `exit_contract=(0, 2)`), remove the retired `reviews decisions` declaration (and update the comment citing `reviews decisions`), and keep the `reviews record` declaration untouched.
  3. In `tests/conformance_matrix.py::RUNNABLE_ARGV`, replace `"reviews decisions": ["35fub-nar59"]` with `"show review-decisions": ["35fub-nar59"]`, replace `"show": ["35fub-nar59"]` with `"show artifact": ["35fub-nar59"]`, and add safe read-only entries for required-positional `show` subcommands (`"show graduation": ["76hik-sih74"]`, `"show history": ["35fub-nar59"]`).
  4. In `tests/test_usage_refusal_agent_record.py::test_exclusion_set_size_and_members`, update the documented `REQUIRED_LEAVES` count assertion by the net `+2` delta from this plan (`-1` bare `show` becoming a parent parser, `+3` required-argument leaves `show graduation`, `show history`, and `show artifact`, preserving `reviews record`, relative to whatever count prerequisites leave in place).
  - Depends on: E-01, E-02
  - Expected outcome: `aw reviews decisions` exits 2 as unrecognized while `aw reviews record` remains intact and passes its tests; `tests/test_command_surface_declarations.py` reports zero undeclared leaves and zero unreachable declarations; `tests/test_agent_surface_conformance.py`, `tests/test_usage_refusal_agent_record.py`, `tests/test_group_verb_policy.py`, and `tests/test_reviews_record_walkthrough_new.py` pass with zero errors.
  - Execution state: performed

### Task group 3: Documentation sync, behavioral tests, and validation

- [x] E-04 Synchronize documentation, workflow instructions, and `CHANGELOG.md` (`12com-duv52` R-09 through R-11):
  1. Update `docs/cli-output-contract.md` (Section 11.1 and Section 16), `docs/artifact-lifecycles.md` (Section 7), `.aw/records/reviews/README.md`, `.aw/system/workflows/plan-review/steps/s5-questions.md`, and `.aw/system/workflows/plan-review-long/03-resolve-and-finalize.md` to replace `aw reviews decisions` with `aw show review-decisions` and document all seven reserved `aw show` views (`stale-reviews`, `review-decisions`, `graduation`, `board`, `history` matching `aw show <id6> --history` durable history while `aw record-history` stays for the local sidecar, `runs`, `artifact`) plus bare `aw show <selector>`.
  2. Add user-facing `- Added:` and `- Changed:` entries under `## 2.0.0 (pending)` in `CHANGELOG.md` describing the unified `aw show` views and the retirement of `aw reviews decisions` in favor of `aw show review-decisions` (noting `aw reviews record` stays until follow-up backlog `28jiz-mif11`), using zero em or en dashes across `docs/` and `CHANGELOG.md`.
  - Depends on: E-03
  - Expected outcome: Zero stale `aw reviews decisions` references remain across `docs/`, `.aw/records/reviews/README.md`, and `.aw/system/workflows/`; `CHANGELOG.md` and `docs/` accurately document the consolidated `aw show` views with zero em or en dashes in user-facing prose.
  - Execution state: performed

- [x] E-05 Update existing review-decision and show tests, add comprehensive behavioral tests in `tests/test_show_views.py` (`12com-duv52` AC-05), and run full validation:
  1. Update `tests/test_review_decisions.py` (`payload["cmd"] == "show review-decisions"`, `"aw show review-decisions:"` empty prefix, plus a behavioral test confirming `aw reviews decisions` exits 2 while `aw reviews record` remains registered), `tests/test_read_verb_zero_match_refusal.py` (migrate all `["reviews", "decisions", ...]` invocations to `["show", "review-decisions", ...]`), and `tests/test_cli_show.py` (update `command_surface.get_declaration("show")` to `command_surface.get_declaration("show artifact")` per `E-03 (2)` while confirming all bare `aw show` behavior stays green).
  2. Create `tests/test_show_views.py` with `@pytest.mark.core` behavioral tests driving `cli.main(...)` on temporary repositories covering:
     - (a) `aw show stale-reviews` with `--diff` and normalized selector flags (`-p`, `--sid`), plus `--diff` refusal on non-`stale-reviews` selectors and `--history` refusal on `stale-reviews`;
     - (b) `aw show review-decisions` with `--irreversible`, optional selector, normalized selector flags, and `--json`/`--agent`;
     - (c) `aw show graduation <id6>` with `--kind backlog|spec` (proving `dest="source_kind"` works), normalized selector flags narrowing reverse and forward cluster artifacts, and missing-source exit 2;
     - (d) `aw show board` with normalized selector flags matching `aw ipd board`;
     - (e) `aw show history <id6>` (including `--format json` and `--agent`) proving identical durable history output to `aw show <id6> --history` while `aw record-history <id6>` remains intact for the local sidecar, plus missing-id6 exit 2;
     - (f) `aw show runs` with `_runs_viewer_flags` (`-s`, `-S`, `--failed`, `--last`) verifying zero conflict with `aw show` artifact selector flags, plus exit-2 refusal when artifact selector flags precede `runs`;
     - (g) `aw show artifact <reserved-name>` resolving a record whose Set ID or filename fragment equals a reserved view name (`board`, `review-decisions`, `runs`), plus option-before-positional bare `aw show --history <id6>` and `aw show -s approved <setid>`;
     - (h) bare `aw show`, `aw show --agent`, and `aw show --json` exiting 2 with `aw.agent/v1` cannot-run output, and invalid selector expressions exiting 2 naming the offending token.
  3. Run every command in `## Required tests / validation` after the final edit and paste the actual runner output into `V-01..V-05`.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: All targeted suites, bare `python3 -m pytest`, `mypy`, `aw attention --check`, and `aw sanitize --agent` pass with exit 0 and zero regressions.
  - Execution state: performed

## Project conventions discovered (Step 0)

- **Metastore landing (`76wad-sax64` / `45mih-hop53` / implemented spec `45xew-rij49`) and `OQ-01` resolution**: Approved metastore plan `76wad-sax64` (`feb476c6e`, 2026-11-23) shipped `aw reviews record` (`agent_workflows/cli.py::p_reviews_record`, `agent_workflows/reviews.py::run_record`, `agent_workflows/command_surface.py` `command="reviews record"`, `tests/test_reviews_record_walkthrough_new.py`), and the `m0001` metadata-v2 cutover (`45mih-hop53`, commit `5079765c0`, 2026-12-03) has now executed. On 2026-11-27, the maintainer resolved `OQ-01` (Option 1): keep top-level `aw reviews` solely for `aw reviews record` in `15vom-fum68`, remove only `aw reviews decisions`, rename the `aw show` view to `aw show review-decisions`, and track relocating `aw reviews record` and removing `aw reviews` before 2.0.0 in dedicated follow-up backlog `28jiz-mif11`.
- **Two history engines and `OQ-02` resolution**: `agent_workflows/cli.py::_run_show_meta` (`aw show <id6> --history`, shipped by `90pak-fox29` E-03 / implemented spec `45xew-rij49` 4.8) renders durable git-tracked workflow/metadata history, whereas `agent_workflows/cli.py::_run_record_history` (`aw record-history <id6>`) renders the machine-local gitignored activity sidecar. On 2026-11-27, the maintainer resolved `OQ-02` (Option 1): route `aw show history <id6>` to `_run_show_meta` (matching `aw show <id6> --history`) and leave `aw record-history <id6>` intact for the local sidecar.
- **Canonical hybrid subparser pattern**: `agent_workflows/cli.py::_ViewerOrLeafSubParsersAction` and `agent_workflows/cli.py::_RunsArgumentParser` implement the repository's standard mechanism for a command carrying both real named subcommand leaves (discoverable by `agent_workflows/command_surface.py::discover_parser_leaves` and shell completion, with isolated per-leaf flags) and a bare fallback positional parser. Both `p_runs` and `_p_runs_viewer` register the bare-mode flags so options work before or after positionals; `COMMAND_INVENTORY` omits the bare `runs` family root and declares only its subcommand leaves (`runs list` carries the bare contract; `agent_workflows/command_surface.py::COMMAND_INVENTORY`).
- **Flag collision and `dest` constraints**: `agent_workflows/cli.py::_runs_viewer_flags` owns `-s`/`--short`, `-S`/`--summary-only`, `--status`, and `--set`, which collide with `selectors.add_selector_args` (`-s`/`--status`, `-S`/`--not-status`, `--set`). Spec `12com-duv52` R-05 explicitly exempts `aw runs` from selector short-flag normalization. Isolating `_runs_viewer_flags` on `show runs` prevents an `argparse.ArgumentError` crash. Separately, `agent_workflows/cli.py::p_graduation`'s `--kind` registers `dest="source_kind"`, which `agent_workflows/cli.py::_run_graduation` reads.
- **Prerequisite wiring**: `13nor-yaz62` E-03 (transitive prerequisite via `45qob-cuk24`) wires `selectors.add_selector_args` into `p_show` and `p_ipd_board` (`include_types=False`) and adds `selectors.selector_records` (`13nor-yaz62` E-05). `34pis-dup46` E-03 (direct prerequisite) adds `--diff` and the core `stale-reviews` renderer (without selector filtering, deferred to `46pir-taf44`/`cliverbs`).
- **Command-surface and refusal tests**: `tests/test_command_surface_declarations.py` asserts zero undeclared parser leaves and zero unreachable `COMMAND_INVENTORY` declarations; `tests/test_agent_surface_conformance.py` sweeps all declared `read` `result` leaves using `tests/conformance_matrix.py::RUNNABLE_ARGV`; `tests/test_cli_show.py` calls `command_surface.get_declaration("show")`; `tests/test_usage_refusal_agent_record.py` pins `REQUIRED_LEAVES` count (currently 72; converting `p_show` to a hybrid parent yields a net `+2` delta: `-1` bare `show`, `+3` `show graduation`/`show history`/`show artifact`); `tests/test_read_verb_zero_match_refusal.py` invokes `["reviews", "decisions", ...]` across multiple tests.
- **Additional `aw reviews decisions` references discovered**: `.aw/records/reviews/README.md`, `.aw/system/workflows/plan-review/steps/s5-questions.md`, `.aw/system/workflows/plan-review-long/03-resolve-and-finalize.md`, and `agent_workflows/cli.py::_DESCRIPTIONS` (`"reviews"` and `"reviews decisions"`).
- **Testing convention**: Run `python3 -m pytest` bare (never `-n0`, extra `-q`, or `-p no:randomly`); write behavioral tests only (no source inspection per `GUIDING_PRINCIPLES.md` P16).

## Findings

- `aw reviews` hosts `aw reviews record` (`76wad-sax64` / implemented spec `45xew-rij49`); per maintainer resolution of `OQ-01`, `15vom-fum68` removes only `aw reviews decisions` in favor of `aw show review-decisions`, preserving `aw reviews record` until follow-up backlog `28jiz-mif11`.
- Per maintainer resolution of `OQ-02`, `aw show history <id6>` delegates to durable git-tracked metadata history (`_run_show_meta`, matching `aw show <id6> --history`), leaving `aw record-history <id6>` intact for the machine-local sidecar.
- Single-positional `p_show` cannot parse multi-token views or isolate `_runs_viewer_flags` from `selectors.add_selector_args`; the repository's `_ViewerOrLeafSubParsersAction` pattern solves both while giving native `--help` and `command_surface` discovery (with bare-mode flags on both `p_show` and its fallback parser, explicit bare-`aw show` exit-2 refusal, and bare `"show"` replaced by the seven `show <leaf>` declarations in `COMMAND_INVENTORY`).
- `stale-reviews`, `review-decisions`, and `graduation` (both `artifacts` and `forward_artifacts`) require explicit `selectors.filter_records` wiring to satisfy `12com-duv52` R-09, and `show graduation --kind` requires `dest="source_kind"` to reach `_run_graduation`.
- Leaving `command_surface.py` cleanup to Order 03 (`28fod-toq58`) would break Order 02's merge gate (`test_command_surface_declarations.py`, `test_agent_surface_conformance.py`, `test_usage_refusal_agent_record.py`, `test_cli_show.py`, `test_read_verb_zero_match_refusal.py`).

## Proposed changes (ordered, validatable)

The entity-relationship diagram below shows the modules, parser declarations, documentation, and test surfaces changed by this plan:

```mermaid
erDiagram
    CLI_SHOW_ROUTER ||--o{ SHOW_VIEW_LEAVES : "routes 7 reserved leaves + bare fallback"
    CLI_SHOW_ROUTER ||--o{ REVIEWS_MODULE : "delegates show review-decisions to run_decisions"
    CLI_SHOW_ROUTER ||--o{ CHECK_ENGINE : "delegates graduation and syncs escalation docs"
    CLI_SHOW_ROUTER ||--o{ COMMAND_SURFACE : "declares 7 show leaves and retires reviews decisions"
    SHOW_TESTS ||--o{ CLI_SHOW_ROUTER : "verifies views, selectors, escape hatch, and refusals"
    DOCS_AND_WORKFLOWS ||--o{ CLI_SHOW_ROUTER : "documents aw show views and aw show review-decisions"
```

1. Build the hybrid `aw show` subparser router (`_ShowViewOrArtifactSubParsersAction` + `_ShowArgumentParser`) with all seven reserved view leaves (`stale-reviews`, `review-decisions`, `graduation` with `dest="source_kind"`, `board`, `history`, `runs`, `artifact`), parent-plus-sibling fallback artifact parser, and explicit bare-`aw show` exit-2 refusal in `agent_workflows/cli.py` (`E-01`).
2. Wire normalized selector filtering into `show stale-reviews` and `show review-decisions`, and migrate `agent_workflows/reviews.py::run_decisions` and `agent_workflows/check_engine.py` hints/commands to `aw show review-decisions` (`E-02`).
3. Remove `aw reviews decisions` (updating `cli.py::_DESCRIPTIONS` and keeping `aw reviews record` intact) and synchronize `agent_workflows/command_surface.py` (replacing bare `show` with the seven `show <leaf>` declarations), `tests/conformance_matrix.py`, and `tests/test_usage_refusal_agent_record.py` (`E-03`).
4. Update `docs/cli-output-contract.md`, `docs/artifact-lifecycles.md`, `.aw/records/reviews/README.md`, both plan-review workflow docs, and `CHANGELOG.md` (`E-04`).
5. Update `tests/test_review_decisions.py`, `tests/test_read_verb_zero_match_refusal.py`, and `tests/test_cli_show.py`, add `tests/test_show_views.py`, and run full validation (`E-05`).

## Deferred / out of scope (with reason)

- Relocating/renaming `aw reviews record` (for example to `aw meta log-review` or `aw meta record-review`) and removing top-level `aw reviews` completely before 2.0.0: tracked separately in follow-up backlog item `28jiz-mif11` (blocking release `60zop-sep21`; its `45mih-hop53` gate has now executed).
  - Carrier: 28jiz-mif11
- Top-level verb-first operational commands (`aw rev`/`review`, `aw exec`, `aw plan`/`grad`/`graduate`, `aw approve`) and shell completion updates: owned by Order 03 (`28fod-toq58`). Note: `15vom-fum68` E-03 owns `command_surface.py` parity for `show` and `reviews` so Order 02 passes the merge gate independently; `28fod-toq58` E-03 keeps completion updates and verb-first command declarations.
  - Carrier: 28fod-toq58
- Replacing or deprecating `aw graduation`, `aw ipd board`, `aw record-history`, or `aw runs` top-level commands: explicitly out of scope per spec `12com-duv52` (retained as stable lower-level interfaces while `aw show` provides unified read-only access).
  - Carrier-Declined: explicitly out of scope per spec 12com-duv52 (existing top-level read commands remain supported aliases)

## Scope check

- Over-scope: none; touches only the `aw show` hybrid view router, `aw reviews decisions` retirement (preserving `aw reviews record`), command-surface/conformance parity, docs/workflows/changelog sync, and behavioral tests.
- Under-scope: corrected at review (`PR-003..PR-006`) by adding `command_surface.py`, `conformance_matrix.py`, `test_usage_refusal_agent_record.py`, `test_read_verb_zero_match_refusal.py`, `test_cli_show.py`, `.aw/records/reviews/README.md`, both plan-review workflow files, and `CHANGELOG.md` to `scope_paths` in `.aw/records/meta/15vom-fum68.jsonl`. The plan carries 16 work `scope_paths` (past the 8-path `IPD-Z603` guidance) across 5 focused E-items; every extra path is a mandatory test, command-surface mirror, or doc reference required to keep Order 02's merge gate green.

## Required tests / validation

- Targeted behavioral and parity suites: `python3 -m pytest tests/test_review_decisions.py tests/test_show_views.py tests/test_cli_show.py tests/test_read_verb_zero_match_refusal.py tests/test_review_staleness_advisory.py tests/test_command_surface_declarations.py tests/test_agent_surface_conformance.py tests/test_usage_refusal_agent_record.py tests/test_group_verb_policy.py tests/test_reviews_record_walkthrough_new.py`
- Core tier merge gate (bare): `python3 -m pytest`
- Type check: `python3 -m mypy agent_workflows/cli.py agent_workflows/reviews.py agent_workflows/check_engine.py agent_workflows/command_surface.py`
- Records and hygiene: `aw attention --check && aw sanitize --agent`

## Spec / documentation sync

- Updates `docs/cli-output-contract.md`, `docs/artifact-lifecycles.md`, `.aw/records/reviews/README.md`, `.aw/system/workflows/plan-review/steps/s5-questions.md`, `.aw/system/workflows/plan-review-long/03-resolve-and-finalize.md`, and `CHANGELOG.md` (`E-04`).
- Draft spec `12com-duv52` (R-09, R-11, AC-05), sibling `28fod-toq58` (Order 03), and orchestrator `17vin-nan46` (Order 00) were already updated on `main` (commit `4a626eb41`) to match the resolved `OQ-01` and `OQ-02` decisions (`aw show review-decisions`, preserving `aw reviews record` until `28jiz-mif11`, and `aw show history` using `_run_show_meta`); no spec edit is needed in this plan.

## Open questions

### OQ-01: Should top-level `aw reviews` stay solely for `aw reviews record` (removing only `aw reviews decisions`), or should `aw reviews record` be relocated so `aw reviews` can be removed completely?

- Blocking: yes
- Status: resolved
- Owner: maintainer
- Finding: PR-001
- Context: On 2026-11-22 (`73zeb-gar31` OQ-05), the maintainer approved removing top-level `aw reviews` outright on the factual premise that `aw reviews` held only one subcommand (`decisions`) with 13 references across 6 files. Three hours after `15vom-fum68` was committed (`f5a2c87e6`), metastore plan `76wad-sax64` executed (`feb476c6e`, 2026-11-23) and shipped `aw reviews record` under spec `45xew-rij49` Sections 4.1a and 4.2 as the canonical metadata-log writer for review rounds, wired into `cli.py`, `reviews.py`, `command_surface.py`, `tests/test_reviews_record_walkthrough_new.py`, and `tests/test_usage_refusal_agent_record.py` (and `45mih-hop53` subsequently completed the metadata-v2 cutover on 2026-12-03). Removing `aw reviews` outright without relocating `aw reviews record` conflicts with implemented spec `45xew-rij49`.
- Options:
  1. Keep top-level `aw reviews` solely for `aw reviews record`, remove only `aw reviews decisions` (moving decisions to `aw show review-decisions`), and amend `12com-duv52` R-11 to reflect that `aw reviews record` stays.
  2. Move `aw reviews record` to a new command (for example `aw review record` or `aw meta record-review`), remove top-level `aw reviews` completely, and coordinate an amendment to spec `45xew-rij49`.
  3. Keep both `aw reviews decisions` and `aw reviews record` intact, adding `aw show review-decisions` now and deferring removal.
- Recommendation: Option 1 (keep `aw reviews` solely for `aw reviews record`, remove only `aw reviews decisions`, and amend `12com-duv52` R-11). Preserves implemented spec `45xew-rij49` and executed plan `76wad-sax64` with zero cross-initiative churn while moving all read-only inspection to `aw show`. Recommendation strength: strong.
- Resolution or deferral rationale: RESOLVED 2026-11-27 by the user via terminal channel: Option 1 - keep `aw reviews` solely for `aw reviews record` until after the `metastore` cutover (`45mih-hop53`) lands, remove only `aw reviews decisions`, and rename the new `aw show` view from `aw show decisions` to `aw show review-decisions` (matching `aw show stale-reviews`) so it is clear what decisions are being shown; relocating/renaming `aw reviews record` and removing top-level `aw reviews` before 2.0.0 is tracked in follow-up backlog item `28jiz-mif11` (blocking release `60zop-sep21`), and `12com-duv52`, `28fod-toq58`, and `17vin-nan46` are already updated in commit `4a626eb41`.

### OQ-02: Which history source should `aw show history <id6>` display: durable artifact workflow/metadata history (`aw show <id6> --history`) or the machine-local gitignored activity sidecar (`aw record-history <id6>`)?

- Blocking: yes
- Status: resolved
- Owner: maintainer
- Finding: PR-002
- Context: Two distinct history commands exist today: (a) `aw show <id6> --history` (`agent_workflows/cli.py::_run_show_meta`, shipped by `90pak-fox29` E-03 / implemented spec `45xew-rij49` Section 4.8), which prints durable tracked workflow history (`.aw/records/meta/<id6>.jsonl`, with legacy inline fallback); and (b) `aw record-history <id6>` (`agent_workflows/cli.py::_run_record_history`), which prints the machine-local gitignored sidecar activity log (does not survive a clone). Neither `73zeb-gar31` OQ-02 nor `12com-duv52` R-09 states which one `aw show history <id6>` delegates to. Routing `aw show history <id6>` to the local sidecar would make `aw show history <id6>` and `aw show <id6> --history` return completely different data.
- Options:
  1. Delegate `aw show history <id6>` to durable metadata history (`_run_show_meta(..., want_history=True)`, identical to `aw show <id6> --history`), leaving `aw record-history <id6>` for the machine-local sidecar.
  2. Delegate `aw show history <id6>` to the machine-local sidecar (`_run_record_history`, identical to `aw record-history <id6>`), keeping durable history on `aw show <id6> --history`.
  3. Delegate `aw show history <id6>` to durable metadata history by default and add a `--sidecar` flag to view the machine-local sidecar.
- Recommendation: Option 1 (delegate `aw show history <id6>` to durable metadata history so `aw show history <id6>` and `aw show <id6> --history` always agree, leaving `aw record-history <id6>` for the local sidecar). Recommendation strength: strong.
- Resolution or deferral rationale: RESOLVED 2026-11-27 by the user via terminal channel: Option 1 - route `aw show history <id6>` to the durable git-tracked workflow and metadata history renderer matching `aw show <id6> --history` (`_run_show_meta`), while leaving `aw record-history <id6>` intact for the machine-local gitignored sidecar; `12com-duv52` and `17vin-nan46` are already updated in commit `4a626eb41`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Pasted pytest output from `tests/test_show_views.py` and `tests/test_cli_show.py` exercising `agent_workflows/cli.py::_ShowViewOrArtifactSubParsersAction` and `_run_show` proving `aw show stale-reviews`, `aw show review-decisions`, `aw show graduation <id6>` (including `--kind` and selector filtering over reverse and forward artifacts), `aw show board`, `aw show history <id6>` (matching `aw show <id6> --history` durable tracked history, including `--format json` and `--agent`, while `aw record-history <id6>` stays intact), `aw show runs` (with `-s`/`-S`/`--failed`/`--last`), `aw show artifact <reserved-name>`, and bare `aw show <id6>` (flags before and after the selector) all exit 0 with expected output (`12com-duv52` AC-05), while bare `aw show` / `aw show --agent`, `aw show <id6> --diff`, `aw show stale-reviews --history`, selector flags before `runs`, missing required view arguments, and bad selector expressions exit 2.
  - Observed evidence: Ran `python3 -m pytest tests/test_review_decisions.py tests/test_show_views.py tests/test_cli_show.py tests/test_read_verb_zero_match_refusal.py tests/test_review_staleness_advisory.py tests/test_command_surface_declarations.py tests/test_agent_surface_conformance.py tests/test_usage_refusal_agent_record.py tests/test_group_verb_policy.py tests/test_reviews_record_walkthrough_new.py` -> `450 passed in 11.04s` (0 unlisted slow tests), including all 8 behavioral test methods in `tests/test_show_views.py` (`TestShowStaleReviewsView`, `TestShowReviewDecisionsView`, `TestShowGraduationView`, `TestShowBoardHistoryRunsArtifactAndFallbacks`) and all tests in `tests/test_cli_show.py`, plus `tests/test_show_history.py`, `tests/test_cli_dest_shadowing.py`, `tests/test_cli_dest_shadow_refusal.py`, `tests/test_completion.py`, and `tests/test_options_anywhere.py` (`58 passed in 3.03s`).
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Pasted pytest output from `tests/test_show_views.py` and `tests/test_review_decisions.py` exercising `agent_workflows/reviews.py::run_decisions` and the `stale-reviews` handler proving normalized selector flags (`-p`, `--sid`, `-d`, etc.) filter both views, `reviews.run_decisions` emits `cmd="show review-decisions"` and `aw show review-decisions` hints, `reviews.run_record` is untouched, and a fresh repo grep (`grep -rn "aw reviews decisions" agent_workflows/`) returns zero matches (`12com-duv52` R-09, `12com-duv52` R-11).
  - Observed evidence: `tests/test_show_views.py` (`TestShowStaleReviewsView::test_stale_reviews_diff_selectors_and_flag_refusals`, `TestShowReviewDecisionsView::test_review_decisions_selectors_irreversible_json_and_agent`) and `tests/test_review_decisions.py` (`cmd == "show review-decisions"`, `"aw show review-decisions:"` empty prefix) all passed inside `450 passed in 11.04s`. Fresh grep `grep -rn "aw reviews decisions" agent_workflows/` returned zero matches (`GREP_AGENT_WORKFLOWS=0`).
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Pasted pytest output proving `aw reviews decisions` exits 2 while `aw reviews record` stays intact and passes `tests/test_reviews_record_walkthrough_new.py`, plus passing runner output from `tests/test_command_surface_declarations.py`, `tests/test_agent_surface_conformance.py`, `tests/test_usage_refusal_agent_record.py`, and `tests/test_group_verb_policy.py` (`12com-duv52` AC-05).
  - Observed evidence: `tests/test_review_decisions.py::ReviewsDecisionsVerbTests::test_retired_reviews_decisions_exits_2_while_reviews_record_stays_registered`, `tests/test_reviews_record_walkthrough_new.py`, `tests/test_command_surface_declarations.py` (0 undeclared leaves, 0 unreachable declarations), `tests/test_conformance_matrix_structure.py`, `tests/test_agent_surface_conformance.py`, `tests/test_usage_refusal_agent_record.py` (`len(REQUIRED_LEAVES) == 78`), and `tests/test_group_verb_policy.py` all passed inside `450 passed in 11.04s` (and `389 passed in 13.91s` on the conformance/surface sweep).
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Pasted git diff excerpt for `docs/cli-output-contract.md`, `docs/artifact-lifecycles.md`, `.aw/records/reviews/README.md`, `.aw/system/workflows/plan-review/steps/s5-questions.md`, `.aw/system/workflows/plan-review-long/03-resolve-and-finalize.md`, and `CHANGELOG.md` (confirming `aw show review-decisions` and `aw show history` documentation and zero em or en dashes in user-facing prose), plus a fresh repo grep (`grep -rn "aw reviews decisions" docs/ .aw/records/reviews/README.md .aw/system/workflows/`) returning zero matches.
  - Observed evidence: `git diff -- docs/cli-output-contract.md docs/artifact-lifecycles.md .aw/records/reviews/README.md .aw/system/workflows/plan-review/steps/s5-questions.md .aw/system/workflows/plan-review-long/03-resolve-and-finalize.md CHANGELOG.md` confirmed all six files updated to document the 7 unified `aw show` views (`stale-reviews`, `review-decisions`, `graduation`, `board`, `history` matching durable `aw show <id6> --history`, `runs`, `artifact`), retire `aw reviews decisions` references, and preserve `aw reviews record` until `28jiz-mif11`. Automated dash check over `docs/cli-output-contract.md`, `docs/artifact-lifecycles.md`, and `CHANGELOG.md`: `added_lines=37 dash_violations=0`. Fresh grep `grep -rn "aw reviews decisions" docs/ .aw/records/reviews/README.md .aw/system/workflows/` returned zero matches (`GREP_DOCS_WORKFLOWS=0`).
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: Pasted runner output after the final edit from the targeted pytest command in `## Required tests / validation`, bare `python3 -m pytest`, `python3 -m mypy agent_workflows/cli.py agent_workflows/reviews.py agent_workflows/check_engine.py agent_workflows/command_surface.py`, `aw attention --check`, and `aw sanitize --agent`, all passing with exit 0 (`12com-duv52` AC-05).
  - Observed evidence: Targeted 10-file pytest suite: `450 passed in 11.04s` (exit 0). Full core tier suite (`aw suite`): `3360 passed, 1 skipped, 11 warnings in 71.22s (0:01:11)` (exit 0). `python3 -m mypy agent_workflows/cli.py agent_workflows/reviews.py agent_workflows/check_engine.py agent_workflows/command_surface.py`: `Success: no issues found in 4 source files` (exit 0). `aw attention --check`: `aw attention --check: the view is valid. 3734 items checked, 0 violations.` (exit 0). `aw sanitize --agent`: `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11326,"findings":0,"evidence":["leak-scan"],"next":null}` (exit 0).
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required. The plan holds 5 focused E-items across 3 task groups and 16 work `scope_paths` (above the 8-path `IPD-Z603` advisory guidance, well below the 18-item/5-group hard limit). Every extra `scope_paths` entry is a direct command-surface declaration, conformance matrix entry, behavioral test mirror, or doc reference required to keep Order 02's merge gate green as a single atomic CLI transition.

Execute only after human approval (`status: approved` in `.aw/records/meta/15vom-fum68.jsonl`, recorded via `aw set approved 15vom-fum68 --by-human` and inspected with `aw show 15vom-fum68`). Prerequisites `executed:45qob-cuk24` (bringing transitive `13nor-yaz62` and `97dup-pot89`) and `executed:34pis-dup46` must have landed on disk; if `selectors.add_selector_args`, `selectors.selector_records`, or `34pis-dup46`'s `stale-reviews` handler are absent at execution time, STOP and report.

Resolved questions: `OQ-01` and `OQ-02` were resolved by the maintainer on 2026-11-27 (none open).

Scope fence: `.aw/records/meta/15vom-fum68.jsonl` (`scope_paths`, inspected with `aw show 15vom-fum68`) declares this plan's expected change set. If an out-of-scope edit proves necessary, make it and justify it at finalize with `--scope-reason <path>`; acknowledge any declared path left unmodified with `--scope-ack <path>`.

Honesty rule: paste the ACTUAL runner output of every required validation command after your final edit; never claim test, typecheck, or check results you did not run.

Commits and lifecycle: commit only the paths you changed for this plan using `aw commit 15vom-fum68 -- <paths>`; never `git add -A`, bare `git add`, or `git commit -a`, and never push. Never hand-roll a `git mv` of this plan into `.aw/records/plans/executed/`. Lifecycle transition is mandatory on completion with conditional ownership: when running inside a managed runner lane (`AW_EXECUTION_ROLE=worker`), leave `aw ipd finalize` to the runner after verification and integration; when executing standalone outside a managed lane, finalize with `aw ipd finalize 15vom-fum68 --actor <agent/model> --message "<summary>" --apply` so the tool moves the plan to `executed/` and refreshes the plans index cleanly.
