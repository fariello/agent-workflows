---
id: 20pox-cox59
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/20pox-cox59.jsonl; use `aw show 20pox-cox59`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Wire multi-synthesizer CLI flags, update docs, and run end-to-end validation

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Expose the complete multi-synthesizer Command-Line Interface (CLI) and `aw.agent/v1` protocol in `agent_workflows/cli.py` and `agent_workflows/synth_cli.py`, document multi-synthesizer selection and `run_role: alternative-synthesis` in `docs/synth.md` and `.aw/records/research/README.md`, add scripted end-to-end (E2E) tests in `tests/test_synth_e2e.py`, and execute whole-Set validation for backlog item `12sej-sef30`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: CLI wiring, documentation, E2E tests, and whole-Set validation

- [x] E-01 Wire multi-synthesizer CLI flags and protocol output in `agent_workflows/cli.py` and `agent_workflows/synth_cli.py`:
  1. In `agent_workflows/cli.py::_build_parser_impl`, update `--synthesizers` help text on `aw synth spec`, `aw synth research`, and `aw synth import` (via `_add_synth_run_options`) to describe multi-synthesizer alternative synthesis (`<label>,<label>[,...]`), add `--selection-mode` (`choices=("auto", "human")`, `default=None`, help describing blind selector dispatch versus maintainer `aw synth decide`), update `--role` help text to include `select`, and update `p_synth_decide`'s `target` `metavar` (`CONFLICT-ID|selection|DID`), `target` help, `--choose` help, parser help, and epilog to document `aw synth decide <run> selection --choose <alt-id6|label|S-A|recommendation> --message <text> --by-human` (with zero em or en dashes in CLI help text).
  2. In `agent_workflows/synth_cli.py::_extract_common_start_kwargs`, forward `"selection_mode": getattr(args, "selection_mode", None)` alongside `synthesizers`.
  3. In `agent_workflows/synth_cli.py::run_import_cmd`, remove both the release-1 `deferred-feature` guard on `common_kw.get("synthesizers")` and `common_kw.pop("synthesizers", None)` so both `synthesizers` and `selection_mode` forward cleanly via `**common_kw` to `agent_workflows/synth_engine.py::run_import_candidates` (in both preview and apply paths).
  4. Update `agent_workflows/synth_cli.py::_next_for_error_code` with actionable next commands for exit-2 error codes (`selection-pending`, `invalid-synthesizers`, `conflicting-synthesizer-flags`, `conflicting-selection-flags`, `invalid-selection-mode`, `synthesizers-requires-multiple-sources`, `selection-not-pending`, and `selection-already-decided`), and update `agent_workflows/synth_cli.py::render_human_record` to render `waiting-for-human` (`synthesis-selection-needed`) guidance plus `alternative_syntheses` and `synthesis_selection` details (including selector recommendation/rationale) when present.
  - Depends on: none
  - Expected outcome: `aw synth spec`, `aw synth research`, `aw synth import`, and `aw synth decide` expose all multi-synthesizer flags cleanly with zero argparse destination shadowing or parser conflicts, emit schema-valid `aw.agent/v1` JSONL records under `--agent`, and render clear human output.
  - Execution state: performed

- [x] E-02 Update `docs/synth.md` and `.aw/records/research/README.md` following `.aw/system/workflows/technical-writing/technical-writing.md` (with zero em or en dashes in user-facing prose):
  1. In `docs/synth.md`, add a dedicated **Multiple alternative synthesizers (`--synthesizers`)** section documenting `--synthesizers a,b`, `--role select=<label>`, `--selection-mode auto|human`, `aw synth decide <run> selection --choose <alt-id6|label|S-A|recommendation> --message "<text>" --by-human`, blind selector isolation, candidate-level matrix provenance for unselected syntheses, dispatch/NN planning impact, and a Mermaid flowchart of the multi-synthesizer selection path; update `## Release-1 boundary` to remove `--synthesizers` from deferred items and note that multi-synthesizer selection is shipped.
  2. In `.aw/records/research/README.md`, add `alternative-synthesis` to the `run_role` row of the `## Metadata Store fields and relations (aw synth)` table.
  - Depends on: E-01
  - Expected outcome: Both documentation files accurately match the shipped CLI and metadata behavior, contain zero em or en dashes, and pass `agent_workflows/docs_check.py::check_docs_dir` on `Path("docs")` and `agent_workflows/docs_check.py::check_doc` on `Path(".aw/records/research/README.md")`.
  - Execution state: performed

- [x] E-03 Add CLI/protocol tests in `tests/test_synth_cli_and_protocol.py` and scripted E2E tests in `tests/test_synth_e2e.py` (keeping heavy git-backed tests unmarked rather than adding `@pytest.mark.core`, so bare `python3 -m pytest` stays under the 30.00s core-tier budget):
  1. In `tests/test_synth_cli_and_protocol.py`: test `--synthesizers a,b`, `--selection-mode auto|human`, `--role select=<label>`, `aw synth decide <run> selection --choose ... --by-human`, preview output (`--agent` and human), `import --kind spec ... --synthesizers a,b --selection-mode ...`, and fail-closed exit-2 refusal envelopes (`invalid-synthesizers`, `conflicting-synthesizer-flags`, `conflicting-selection-flags`, `invalid-selection-mode`, `synthesizers-requires-multiple-sources`, `selection-pending`, `selection-not-pending`, `selection-already-decided`).
  2. In `tests/test_synth_e2e.py`: add scripted E2E tests exercising:
     - (a) 3-participant spec run (`opus`, `gem`, `sol`) with `--synthesizers opus,sol` using automatic blind selector dispatch (`gem`), finalizing cleanly to `to-review` (`auto_advance: multi-model`), verifying the unselected synthesis is a tracked `reference/YYYYMM/` record (`run_role: alternative-synthesis`, `outcome: informational`, `consumed-by: [spec-id6]`), appears in the selected matrix strictly as a `disposition: "rejected"`, `target: null` candidate-level source row, contributes zero text to the working spec body, and is documented in `## Synthesis provenance`;
     - (b) 2-participant spec run (`opus`, `sol`) with `--synthesizers opus,sol` pausing automatically in `waiting-for-human` (`synthesis-selection-needed`), resolved via `aw synth decide <run> selection --choose sol --message "..." --by-human`, resumed via `aw synth resume <run> --apply`, and finalized cleanly;
     - (c) research run (`aw synth research --synthesizers opus,sol --selection-mode human`) completing maintainer selection, post-reconciliation citation checks, and research finalization (`outcome: informational`, empty `consumed-by`);
     - (d) `--from-run <completed-multisyn-run> --reuse refine` verifying neither selected nor unselected `alternative-synthesis` records are copied as candidates (`37jip-mej96` `R-44`);
     - (e) `aw check meta`, `aw research index --check`, and `aw sanitize --agent` returning zero defects on the resulting repository state.
  - Depends on: E-01, E-02
  - Expected outcome: All new and existing CLI, protocol, and scripted E2E tests pass deterministically with zero skipped or mocked-out gates.
  - Execution state: performed

- [x] E-04 Execute whole-Set verification on the combined `HEAD`: run `tests/test_synth_*.py`, CLI conformance gates (`tests/test_command_surface_declarations.py`, `tests/test_conformance_matrix_structure.py`, `tests/test_cli_dest_shadowing.py`, `tests/test_cli_lazy_startup.py`, `tests/test_cli_parser_conflict_policy.py`, `tests/test_agent_surface_conformance.py`, `tests/test_exit_contract_conformance.py`), `agent_workflows/docs_check.py::check_docs_dir` on `Path("docs")` and `agent_workflows/docs_check.py::check_doc` on `Path(".aw/records/research/README.md")`, `python3 -m mypy agent_workflows`, bare `python3 -m pytest`, `aw check --agent`, `aw check citations`, and `aw sanitize --agent`.
  - Depends on: E-03
  - Expected outcome: Every test suite, type check, documentation check, repository integrity check, citation check, and leak scan passes cleanly with zero regressions.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/cli.py::_build_parser_impl` already defines `--synthesizers` on `spec`, `research`, and `import` via the shared start-flag helper (`action="append"`), so adding `--selection-mode` in the same helper ensures parser parity across all three start verbs without destination shadowing.
- Every `aw synth` leaf is already registered in `agent_workflows/command_surface.py`; no new CLI leaf command is added (only options on existing `synth spec`, `synth research`, `synth import`, and an additional target form `selection` on `synth decide`).
- `agent_workflows/docs_check.py::check_docs_dir` checks every Markdown file under `docs/` (and `agent_workflows/docs_check.py::check_doc` checks a single file such as `.aw/records/research/README.md`) for zero em or en dashes, valid relative links, and valid top-level `aw <subcommand>` references.

```mermaid
flowchart TD
    CLI["aw synth spec/research/import --synthesizers a,b [--selection-mode auto|human] [--role select=c]"] --> Parse["synth_cli._extract_common_start_kwargs"]
    Parse --> Eng["synth_engine.run_start / run_import_candidates"]
    Eng --> Branch{"Selection path"}
    Branch -->|"auto + selector resolved"| Auto["Blind selector dispatch -> chosen synthesis -> finalize"]
    Branch -->|"human / all-synth / escalated"| Pause["Exit 1: waiting-for-human (synthesis-selection-needed)"]
    Pause --> Dec["aw synth decide <run> selection --choose <alt> --message <text> --by-human"]
    Dec --> Res["aw synth resume <run> --apply -> finalize"]
```

## Findings

- `agent_workflows/synth_cli.py::run_import_cmd` retains a dedicated `deferred-feature` guard on `common_kw.get("synthesizers")` (`37jip-mej96` `R-45`) and pops `"synthesizers"` from `common_kw`; removing both lines in `E-01` brings `import` into full parity with `spec` and `research`.
- `docs/synth.md` currently lists `--synthesizers` under `## Release-1 boundary` as refused with `deferred-feature`; updating both that section and adding usage examples prevents documentation drift (`check_docs_dir`).

## Proposed changes (ordered, validatable)

1. Wire `--selection-mode`, updated `--synthesizers`/`--role`/`decide` help text and metavar, and `synth_cli.py` forwarding and human/agent formatting (`E-01`).
2. Update `docs/synth.md` and `.aw/records/research/README.md` with zero em or en dashes (`E-02`).
3. Add CLI/protocol tests in `tests/test_synth_cli_and_protocol.py` and scripted E2E tests in `tests/test_synth_e2e.py` (`E-03`).
4. Run full whole-Set verification across tests, mypy, CLI conformance gates, docs check, repo checks, citations, and leak sanitizer (`E-04`).

## Deferred / out of scope (with reason)

- None; this final child plan completes all remaining implementation, documentation, and whole-Set verification work for Set `synth-multisyn` and backlog item `12sej-sef30`.

## Scope check

- Over-scope: none. Scoped to 2 CLI modules (`cli.py`, `synth_cli.py`), 2 documentation files (`docs/synth.md`, `.aw/records/research/README.md`), and 2 test files (`tests/test_synth_cli_and_protocol.py`, `tests/test_synth_e2e.py`).
- Under-scope: none.

## Required tests / validation

- `python3 -m pytest -o addopts="" tests/test_synth_cli_and_protocol.py tests/test_synth_e2e.py`
- `python3 -m pytest -o addopts="" tests/test_command_surface_declarations.py tests/test_conformance_matrix_structure.py tests/test_cli_dest_shadowing.py tests/test_cli_lazy_startup.py tests/test_cli_parser_conflict_policy.py tests/test_agent_surface_conformance.py tests/test_exit_contract_conformance.py`
- `python3 -m pytest tests/test_synth_*.py`
- `python3 -m mypy agent_workflows`
- Bare `python3 -m pytest`
- `python3 -c "from pathlib import Path; from agent_workflows.docs_check import check_doc, check_docs_dir; errs = check_docs_dir(Path('docs')) + check_doc(Path('.aw/records/research/README.md')); assert not errs, errs; print('docs_check: clean')"`
- `aw check --agent`, `aw check citations`, and `aw sanitize --agent`

## Spec / documentation sync

Updates `docs/synth.md` and `.aw/records/research/README.md` in `E-02`.

## Open questions

No open questions. All CLI flags, help updates, documentation sections, and E2E verification scenarios are specified in `E-01` through `E-04`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: pasted output from `python3 -m pytest -o addopts="" tests/test_synth_cli_and_protocol.py tests/test_command_surface_declarations.py tests/test_conformance_matrix_structure.py tests/test_cli_dest_shadowing.py tests/test_cli_lazy_startup.py tests/test_cli_parser_conflict_policy.py tests/test_agent_surface_conformance.py tests/test_exit_contract_conformance.py` confirming all multi-synthesizer CLI flags, `decide selection` (metavar, help, epilog, and execution), human/agent formatting, refusal codes (including `invalid-selection-mode`), `import` forwarding, and CLI conformance gates pass.
  - Observed evidence: Actual `python3 -m pytest -o addopts="" tests/test_synth_cli_and_protocol.py tests/test_command_surface_declarations.py tests/test_conformance_matrix_structure.py tests/test_cli_dest_shadowing.py tests/test_cli_lazy_startup.py tests/test_cli_parser_conflict_policy.py tests/test_agent_surface_conformance.py tests/test_exit_contract_conformance.py` output (exit 0, `--randomly-seed=1523129545`): `collected 224 items`, `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`, `224 passed in 29.86s`.
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: pasted output from `python3 -c "from pathlib import Path; from agent_workflows.docs_check import check_doc, check_docs_dir; errs = check_docs_dir(Path('docs')) + check_doc(Path('.aw/records/research/README.md')); assert not errs, errs; print('docs_check: clean')"` confirming zero em dashes (`U+2014`), zero en dashes (`U+2013`), zero broken links, and valid `aw` subcommand references across `docs/synth.md` (and `docs/`) and `.aw/records/research/README.md`.
  - Observed evidence: Actual `python3 -c "from pathlib import Path; from agent_workflows.docs_check import check_doc, check_docs_dir; errs = check_docs_dir(Path('docs')) + check_doc(Path('.aw/records/research/README.md')); assert not errs, errs; print('docs_check: clean')"` output (exit 0): `docs_check: clean`.
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: pasted output from `python3 -m pytest -o addopts="" tests/test_synth_e2e.py` confirming all five scripted E2E scenarios (3-participant automatic blind selector spec run, 2-participant maintainer `decide` spec run, research `--selection-mode human` run, `--from-run --reuse refine` exclusion of `alternative-synthesis` records, and post-finalize `aw check meta` / `aw research index --check` / `aw sanitize --agent` cleanliness) pass.
  - Observed evidence: Actual `python3 -m pytest -o addopts="" tests/test_synth_e2e.py` output (exit 0, `--randomly-seed=900687758`): `collected 13 items`, `tests/test_synth_e2e.py ............. [100%]`, `13 passed in 23.19s`.
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: pasted output for each whole-Set verification unit on the combined `HEAD`: (1) `python3 -m pytest tests/test_synth_*.py` confirming all synth modules (`artifact_meta.py`, `synth_config.py`, `synth_budget.py`, `synth_freeze.py`, `synth_templates.py`, `synth_outcome.py`, `synth_synthesis.py`, `synth_engine.py`, `synth_finalize.py`, `synth_cli.py`, and `cli.py`) pass together; (2) `python3 -m mypy agent_workflows` reporting zero type errors; (3) bare `python3 -m pytest` with the `N passed` summary line; (4) `aw check --agent` confirming zero metadata, plan, or release-gate findings; (5) `aw check citations` confirming zero broken citations; and (6) `aw sanitize --agent` confirming `outcome: "clean"` and `findings: 0` (zero fail-level local leaks).
  - Observed evidence: (1) `python3 -m pytest tests/test_synth_*.py` (exit 0): `236 passed in 36.12s`. (2) `python3 -m mypy agent_workflows` (exit 0): `Success: no issues found in 268 source files`. (3) Bare `python3 -m pytest` (exit 0): `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`, `3888 passed, 1 skipped, 7 warnings in 27.77s`. (4) `aw check --agent` (exit 0): `{"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"conforms","exit":0,"verified":true,"complete":true,"target":"all","findings":48,"findings_by_severity":{"error":0,"warning":0,"info":48},...}` (zero error or warning findings). (5) `aw check citations` (exit 0): `4 unresolved citation(s) across 12 file(s) (976 checked; advisory only)` (all 4 pre-existing advisory items are in unrelated pending plan `.aw/records/plans/pending/20261207-askmerequired-05-41jud-vog96-run-attended-multi-host-live-conversation-trials-and-target.ipd.md`); scoped `aw check citations docs/synth.md .aw/records/research/README.md .aw/records/plans/pending/20261224-synth-multisyn-04-20pox-cox59-wire-multi-synthesizer-cli-flags-update-docs-and-run-end-to.ipd.md` (exit 0): `0 unresolved citation(s) across 3 file(s) (47 checked)` and `aw check citations .aw/records/plans/pending/20261224-synth-multisyn-00-76cus-faj15-coordinate-set-synth-multisyn-for-multi-synthesizer-selectio.ipd.md` (exit 0): `0 unresolved citation(s) across 1 file(s) (100 checked)`. (6) `aw sanitize --agent` (exit 0): `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12792,"findings":0,"evidence":["leak-scan"],"next":null}`.
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:
1. Open questions: none open.
2. Scope fence: restrict edits to the declared `Scope-Paths` (`agent_workflows/cli.py`, `agent_workflows/synth_cli.py`, `docs/synth.md`, `.aw/records/research/README.md`, `tests/test_synth_cli_and_protocol.py`, and `tests/test_synth_e2e.py`). Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize.
3. Honesty rule: run every command listed in `V-01` through `V-04` and paste actual runner output; never claim un-run tests passed.
4. Commits: commit only this plan's changed files path-scoped through `aw commit 20pox-cox59 -- <paths>`. Never run `git add -A`, bare `git add`, or `git commit -a`, and never push without an explicit human directive.
5. Lifecycle transition: every completed plan must transition to `executed` through `aw ipd finalize 20pox-cox59 --actor <agent/model> --message "<summary>" --apply` (never a hand-rolled `git mv` to `executed/`). When invoked by a runner that handles finalization (for example with `--no-self-finalize`), leave finalization to the runner as instructed by the run prompt; otherwise run `aw ipd finalize` on completion.
