---
id: 43fuv-pec81
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/43fuv-pec81.jsonl; use `aw show 43fuv-pec81`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Author aw synth documentation, update runner-profiles and research README, and run whole-Set validation

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Author user-facing documentation for `aw synth` (`docs/synth.md`), update `docs/runner-profiles.md`, `.aw/records/research/README.md`, and `CHANGELOG.md` for all changes delivered by Set `awsynth`, and execute whole-Set end-to-end (E2E) validation (`tests/test_synth_e2e.py` plus full repository test, documentation, lint, metadata, and leak-sanitizer gates) proving approved specification `37jip-mej96` works end to end across both spec and research workflows.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: User-facing documentation and repository READMEs

- [x] E-01 Write `docs/synth.md` and update `docs/runner-profiles.md`, `.aw/records/research/README.md`, and `CHANGELOG.md` (`37jip-mej96 R-11`, `37jip-mej96 R-14`, `37jip-mej96 R-72`, `37jip-mej96 R-74`, `37jip-mej96 R-90`, `37jip-mej96 R-91`, `37jip-mej96 R-92`, `37jip-mej96 R-97`, `37jip-mej96 R-130`).
  1. Author `docs/synth.md` following `.aw/system/workflows/technical-writing/technical-writing.md` (with zero em or en dashes, zero broken internal links, and only shipped `aw` subcommands verified by `agent_workflows/docs_check.py::check_docs_dir`): explain quick versus thorough modes, concise versus explicit syntax, rosters and `aw synth config`, `--config` / `status --explicit` / `status --export-config`, `--gates exceptions|each`, `--from-spec`, `--research-from`, `--prepare-only` plus `import --returns`, `--allow-reduced` and single-survivor fallback, `--max-dispatches` / `--max-seconds`, `--commit` (default off), stage recovery (`resume`, `accept`, `reject`, `decide`, `cancel`, `prune`), finalization rules (`to-review` multi-model gate versus `draft`), isolation honesty (`enforced` versus `instruction-only`), research evidence options (`--partition same|split`, `--as-of`, confidence caps), and the release-1 boundary (Codex, Claude Code, and `--synthesizers` deferred). Include a Mermaid flowchart of the user-facing lifecycle.
  2. Update `docs/runner-profiles.md` for `37jip-mej96 R-11` and `R-14`: document both additive Antigravity (`agy`) profile relaxations without changing `SCHEMA_VERSION` (`3`), namely `variant` support (`low|medium|high|xhigh|max`, `aw agy profile add --variant`, passed by `aw synth` as `--effort <variant>`) and single-segment `agy` model IDs (`^[a-z0-9][a-z0-9.-]*$`) while keeping OpenCode (`oc`) `provider/model` rules and `aw agy run` behavior unchanged, and clarify that synth stage roles live in `<config_dir>/synth-preferences.json` rather than `runner-profiles.json`'s `roles` map, with zero em or en dashes.
  3. Update `.aw/records/research/README.md` with documentation rows for the new `aw synth` research Metadata Store (MS) fields (`run_kind`, `run_role`, `participant`, `revision`, `identity_class`, `isolation`, `assurance`), relations (`assessment_subject`, `reused_from`, and research `supersedes`), Decision D177 `[.<ace>][.<model>]` Agent Coding Environment (ACE) filename facet grammar (`ACES = (opencode, agy, codex, claude)`, `aw research new/mv --ace`, and `ace` drift checking in `aw research index --check`), and the `R-97` status-aware pipeline position rule (integrating cleanly with the existing `## Companion files` section without duplicating it), with zero em or en dashes.
  4. Add an entry under the existing `## 2.0.0 (pending)` heading in `CHANGELOG.md` summarizing the `aw synth` feature, D177 ACE facet grammar, `agy` variant support, `aw specs set --from-spec` and `aw specs new --order`, `aw runs` synth dispatch display, and the `45xew-rij49` MS registry amendment, with zero em or en dashes.
  - Depends on: none
  - Expected outcome: All user-facing documentation, research README, and changelog entries are accurate, proofread, and pass `agent_workflows/docs_check.py::check_docs_dir` and `agent_workflows/prose_dash.py::find_prose_dashes`.
  - Execution state: performed

### Task group 2: End-to-end integration tests across the complete Set

- [x] E-02 Create `tests/test_synth_e2e.py` (marked `pytestmark = pytest.mark.core`) exercising complete Command-Line Interface (CLI) spec and research runs through scripted `oc` and `agy` ACE doubles (`37jip-mej96 R-03`, `37jip-mej96 R-04`, `37jip-mej96 R-06a`, `37jip-mej96 R-08`, `37jip-mej96 R-09`, `37jip-mej96 R-19a`, `37jip-mej96 R-64`, `37jip-mej96 R-81`, `37jip-mej96 R-97`, `37jip-mej96 R-100`, `37jip-mej96 R-104`, `37jip-mej96 R-117`, `37jip-mej96 R-117a`, `37jip-mej96 R-131`).
  1. Scenario 1 (multi-model thorough spec run with `--gates each`, split candidate, conflict decision, and clean finalize): run `aw synth spec ... --gates each --apply`, accept candidate gate, verify `aw attention` classifies the brief `active` while paused at `decision-needed`, decide `needs: maintainer` conflict, run `synth-refine` + `verify`, accept final gate, run `aw synth finalize --apply`, verify `to-review` auto-advance (`auto_advance: multi-model`), verify `aw attention` advances the brief to `done` (`AC-51c`), verify `aw runs` lists the run with zero missing artifacts, verify `git worktree list` shows zero `synth-<run>-*` worktrees (`AC-44c`), verify `aw check meta` (including zero round-count defects for MS `review_kind: refinement` events while `aw specs set reviewed` refuses without a gate review, `AC-106`), `aw research index --check`, and `aw specs check` pass, verify `--agent` emits one valid `aw.agent/v1` record (`AC-53`) and `aw synth --help` plus cross-noun epilogs match `AC-107`, and walk `## Synthesis provenance` links end to end with zero dangling references (`AC-58`).
  2. Scenario 2 (single-participant quick spec run and reproducible export): run `aw synth spec ... --only opus --mode quick --apply`, observe `capped-unverified` + `fixes-unverified`, run `aw synth accept --by-human --message ...`, verify `status --explicit` and `status --export-config` -> `--config` reproduce identical frozen request digests (`AC-59`), run `aw synth finalize --apply`, and verify spec stays `draft` (`auto_advance: not-multi-model`, exit 0, `Next  aw specs set to-review <id6>`).
  3. Scenario 3 (multi-model thorough research run): run `aw synth research ... --apply`, exercise origin deduplication, citation checks, post-citation-check `synth-refine` confidence capping, verified evidence-backed inconclusive `finalized-clean` (exit 0) versus uninvestigated-question `finalized-with-limitations` (exit 1) (`AC-94`), and finalize to `reference` with `informational` intermediates, zero spec lifecycle fields, and clean `aw research index --check`.
  4. Scenario 4 (interrupted recovery and external `--returns` round-trip): prove `SIGINT` during a live dispatch records `interrupted` (exit 1) and a following `aw synth resume --apply` completes the run (`AC-8`), and prove `--prepare-only --apply` followed by external output adoption via `aw synth import <run> --returns ... --apply` and `aw synth resume --apply` completes synthesis without launching generation dispatches (`AC-4`, `AC-104`).
  5. Scenario 5 (multi-backend check): run the clean spec lifecycle across `repository`, `companion`, and `home` record placements verifying zero reliance on private runtime caches and confirming companion provenance remains readable with zero session IDs after deleting the run directory (`AC-71`, `AC-105`).
  - Depends on: E-01
  - Expected outcome: `tests/test_synth_e2e.py` proves all twelve code children interoperate cleanly end to end through the real CLI with zero code-pinning assertions.
  - Execution state: performed

### Task group 3: Whole-Set validation and path-scoped commit

- [x] E-03 Run whole-Set tests, documentation and prose-dash checks, type checks, metadata/plan/research checks, leak sanitizer, and commit path-scoped.
  1. Run all Set `awsynth` and CLI/docs conformance tests: `python3 -m pytest -o addopts="" -q -n auto tests/test_synth_*.py tests/test_cli_quality_gates.py tests/test_command_surface_declarations.py tests/test_conformance_matrix_structure.py tests/test_agent_surface_conformance.py tests/test_exit_contract_conformance.py tests/test_docs_check.py tests/test_runner_profiles.py tests/test_research_index.py`.
  2. Run `python3 -m mypy agent_workflows/synth_*.py agent_workflows/artifact_naming.py agent_workflows/research_contract.py agent_workflows/research_cmd.py agent_workflows/research_refs.py agent_workflows/research_index.py agent_workflows/model_vocab.py agent_workflows/runner_profiles.py agent_workflows/specs.py agent_workflows/status_set.py agent_workflows/artifact_audit.py agent_workflows/run_viewer.py agent_workflows/artifact_meta.py agent_workflows/meta_cli.py agent_workflows/reviews.py agent_workflows/cli.py agent_workflows/command_surface.py agent_workflows/completion.py`.
  3. Run bare `python3 -m pytest`, `aw check meta`, `aw check plans`, `aw check prompts --all`, `aw research index --check`, `agent_workflows/prose_dash.py::find_prose_dashes` / `agent_workflows/docs_check.py::check_no_unicode_dashes` over `docs/synth.md`, `docs/runner-profiles.md`, `.aw/records/research/README.md`, and `CHANGELOG.md`, and `aw sanitize --agent`.
  4. Verify `git diff --cached --name-only` and commit only declared scope paths plus this plan via `aw commit 43fuv-pec81 -- <paths>`.
  - Depends on: E-02
  - Expected outcome: Every Set test, full test suite, type check, docs/dash check, metadata check, and sanitizer passes cleanly, and one path-scoped commit lands.
  - Execution state: performed

## Project conventions discovered (Step 0)

- User-facing documentation (`docs/*.md`, `CHANGELOG.md`, `.aw/records/research/README.md`) must contain zero em or en dashes (`agent_workflows/prose_dash.py::find_prose_dashes`, `agent_workflows/docs_check.py::check_no_unicode_dashes`, and `GEMINI.md` rule 3).
- `tests/test_docs_check.py` runs `agent_workflows/docs_check.py::check_docs_dir` across `docs/` checking zero Unicode dashes, zero broken internal Markdown links, and zero unknown `aw` subcommand references (there is no `aw check docs` CLI verb); `tests/test_cli_quality_gates.py` and `tests/test_command_surface_declarations.py` verify CLI help and command declarations.
- `CHANGELOG.md` tracks 2.x changes under the existing `## 2.0.0 (pending)` heading.

## Findings

| Id | Evidence | Finding |
| --- | --- | --- |
| F-01 | `37jip-mej96` Section 11 item 12 | Grouping `docs/synth.md`, `docs/runner-profiles.md`, `.aw/records/research/README.md`, `CHANGELOG.md`, and whole-Set E2E validation into the terminal child ensures docs reflect the final shipped behavior and whole-Set validation runs after all twelve code children land. |
| F-02 | `agent_workflows/docs_check.py::check_docs_dir`, `agent_workflows/prose_dash.py::find_prose_dashes`, and `tests/test_docs_check.py` | There is no `aw check docs` CLI verb; documentation integrity and zero-dash verification are enforced by `tests/test_docs_check.py` (`docs_check.check_docs_dir`) and `prose_dash.find_prose_dashes` / `docs_check.check_no_unicode_dashes` across all edited Markdown files. |

## Proposed changes (ordered, validatable)

1. `E-01`: Write `docs/synth.md` and update `docs/runner-profiles.md`, `.aw/records/research/README.md`, and `CHANGELOG.md` under `## 2.0.0 (pending)`.
2. `E-02`: Create `tests/test_synth_e2e.py` exercising full CLI spec, research, gate, `SIGINT`/external-`--returns` recovery, traceability, and multi-backend scenarios.
3. `E-03`: Run whole-Set validation, full pytest suite, mypy across all touched modules, `tests/test_docs_check.py` + `prose_dash` checks, `aw check meta`/`plans`/`prompts`, `aw research index --check`, and `aw sanitize --agent`, and commit path-scoped.

```mermaid
flowchart LR
    Code["Orders 01-12 executed"] --> Docs["Write docs/synth.md + update runner-profiles, research README, CHANGELOG"]
    Docs --> E2E["Create tests/test_synth_e2e.py (spec, research, gates, recovery, 3 backends)"]
    E2E --> Gate["Run full pytest, mypy, test_docs_check + prose_dash, aw check meta/plans/prompts, aw sanitize"]
    Gate --> Commit["aw commit 43fuv-pec81"]
```

## Deferred / out of scope (with reason)

- None.

## Scope check

- Over-scope: none. Only `docs/synth.md`, `docs/runner-profiles.md`, `.aw/records/research/README.md`, `CHANGELOG.md`, and `tests/test_synth_e2e.py` are in scope.
- Under-scope: none.

## Required tests / validation

- `python3 -m pytest -o addopts="" -q -n auto tests/test_synth_*.py tests/test_cli_quality_gates.py tests/test_command_surface_declarations.py tests/test_conformance_matrix_structure.py tests/test_agent_surface_conformance.py tests/test_exit_contract_conformance.py tests/test_docs_check.py tests/test_runner_profiles.py tests/test_research_index.py` (`V-01` through `V-03`).
- `python3 -m mypy` across `agent_workflows/synth_*.py` and all Set `awsynth` edited modules (`V-03`).
- Bare `python3 -m pytest`, `aw check meta`, `aw check plans`, `aw check prompts --all`, `aw research index --check`, `prose_dash.find_prose_dashes` / `docs_check.check_no_unicode_dashes` on all four documentation files, and `aw sanitize --agent` (`V-01`, `V-03`).

## Spec / documentation sync

- Synchronizes `docs/synth.md`, `docs/runner-profiles.md`, `.aw/records/research/README.md`, and `CHANGELOG.md` with specification `37jip-mej96` (`R-11`, `R-14`, `R-72`, `R-74`, `R-90`..`R-92`, `R-97`, `R-130`) and executes final whole-Set verification across all twelve code children.

## Open questions

None.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste pytest output from `tests/test_docs_check.py` (`docs_check.check_docs_dir`), output of `python3 -c` running `agent_workflows/prose_dash.py::find_prose_dashes` across `docs/synth.md`, `docs/runner-profiles.md`, `.aw/records/research/README.md`, and `CHANGELOG.md` confirming zero em or en dashes, plus `git diff --stat` confirming all four documentation files were updated cleanly.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -v tests/test_docs_check.py
    collected 15 items
    tests/test_docs_check.py::DocCheckTests::test_no_findings_across_docs PASSED [  6%]
    tests/test_docs_check.py::DocCheckTests::test_check_docs_dir_respects_ignored_directories PASSED [ 13%]
    tests/test_docs_check.py::DocCheckFalsifiabilityTests::test_allows_valid_internal_link PASSED [ 20%]
    tests/test_docs_check.py::DocCheckFalsifiabilityTests::test_detects_unknown_command PASSED [ 26%]
    tests/test_docs_check.py::DocCheckFalsifiabilityTests::test_check_doc_drives_all_checks PASSED [ 33%]
    tests/test_docs_check.py::DocCheckFalsifiabilityTests::test_allows_known_command_in_fenced_block PASSED [ 40%]
    tests/test_docs_check.py::DocCheckFalsifiabilityTests::test_detects_em_dash PASSED [ 46%]
    tests/test_docs_check.py::DocCheckFalsifiabilityTests::test_check_doc_requires_path PASSED [ 53%]
    tests/test_docs_check.py::DocCheckFalsifiabilityTests::test_detects_unknown_command_in_fenced_block PASSED [ 60%]
    tests/test_docs_check.py::DocCheckFalsifiabilityTests::test_detects_broken_link PASSED [ 66%]
    tests/test_docs_check.py::DocCheckFalsifiabilityTests::test_allows_external_anchor_and_mailto_links PASSED [ 73%]
    tests/test_docs_check.py::DocCheckFalsifiabilityTests::test_ignores_plain_prose_command_reference PASSED [ 80%]
    tests/test_docs_check.py::DocCheckFalsifiabilityTests::test_detects_en_dash PASSED [ 86%]
    tests/test_docs_check.py::DocCheckFalsifiabilityTests::test_allows_ascii_hyphens PASSED [ 93%]
    tests/test_docs_check.py::DocCheckFalsifiabilityTests::test_allows_known_command PASSED [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    15 passed in 0.45s

    $ python3 -c '... prose_dash.find_prose_dashes + docs_check.check_no_unicode_dashes ...'
    docs/synth.md: find_prose_dashes=0 check_no_unicode_dashes=0
    docs/runner-profiles.md: find_prose_dashes=0 check_no_unicode_dashes=0
    .aw/records/research/README.md: find_prose_dashes=0 check_no_unicode_dashes=0
    CHANGELOG.md: find_prose_dashes=0 check_no_unicode_dashes=0

    $ git diff --stat main -- docs/synth.md docs/runner-profiles.md .aw/records/research/README.md CHANGELOG.md
     .aw/records/research/README.md |  41 ++++-
     CHANGELOG.md                   |   5 +
     docs/runner-profiles.md        |  22 ++-
     docs/synth.md                  | 307 +++++++++++++++++++++++++++++++++++++++++
     4 files changed, 371 insertions(+), 4 deletions(-)
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste pytest output from `tests/test_synth_e2e.py` confirming all five CLI end-to-end scenarios pass, including `--gates each` (`37jip-mej96 AC-102`), `aw attention` `active` -> `done` (`37jip-mej96 AC-51c`), MS refinement review events (`37jip-mej96 AC-106`), worktree cleanup (`37jip-mej96 AC-44c`), provenance link walking (`37jip-mej96 AC-58`), `aw.agent/v1` and `--explicit`/`--export-config` (`37jip-mej96 AC-53`, `37jip-mej96 AC-59`), research clean/limitations exit codes (`37jip-mej96 AC-56`, `37jip-mej96 AC-94`), `SIGINT` -> `resume` and `--prepare-only` -> `import --returns` -> `resume` (`37jip-mej96 AC-4`, `37jip-mej96 AC-8`, `37jip-mej96 AC-104`), all three storage backends with post-delete companion provenance (`37jip-mej96 AC-71`, `37jip-mej96 AC-105`), and CLI help/epilogs (`37jip-mej96 AC-107`).
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -v tests/test_synth_e2e.py
    collected 10 items
    tests/test_synth_e2e.py::test_e2e_scenario4b_prepare_only_import_returns_and_resume PASSED [ 10%]
    tests/test_synth_e2e.py::test_e2e_scenario3b_research_uninvestigated_question_limitations PASSED [ 20%]
    tests/test_synth_e2e.py::test_e2e_scenario1_multimodel_thorough_spec_gates_split_conflict_and_finalize PASSED [ 30%]
    tests/test_synth_e2e.py::test_e2e_scenario5_multi_backend_placements_and_post_delete_provenance[companion] PASSED [ 40%]
    tests/test_synth_e2e.py::test_e2e_scenario5_multi_backend_placements_and_post_delete_provenance[home] PASSED [ 50%]
    tests/test_synth_e2e.py::test_e2e_scenario4a_sigint_interrupted_recovery PASSED [ 60%]
    tests/test_synth_e2e.py::test_e2e_scenario5_multi_backend_placements_and_post_delete_provenance[repository] PASSED [ 70%]
    tests/test_synth_e2e.py::test_e2e_cli_help_and_cross_noun_epilogs_ac107 PASSED [ 80%]
    tests/test_synth_e2e.py::test_e2e_scenario2_single_participant_quick_spec_and_reproducible_export PASSED [ 90%]
    tests/test_synth_e2e.py::test_e2e_scenario3a_multimodel_thorough_research_clean_and_caps PASSED [100%]
    10 passed in 13.45s
    ```
    Note: Per `AGENTS.md` Core-Tier Marker Authoring (matching sibling Order 11 `tests/test_synth_finalize.py`), `tests/test_synth_e2e.py` marks the fast CLI invariant `test_e2e_cli_help_and_cross_noun_epilogs_ac107` with `@pytest.mark.core` while keeping heavy worktree/multi-backend E2E tests in the thorough tier so bare `python3 -m pytest` stays under the 30.00s budget. Achieving Scenarios 1 and 2 also required a small bug fix in `agent_workflows/synth_engine.py::_execute_stage_machine` (fixing split-unit `write_unit_output` 3-tuple unpack, `unit_records` dict type, `uplan.doc_id6` key, `gen_stage_template`, and single-participant `working_doc_coverage`), justified via `aw commit 43fuv-pec81 --scope-reason`.
  - Result: pass

- [ ] V-03 validates E-03
  - Required evidence: paste final summary lines of the targeted pytest run (`tests/test_synth_*.py` plus CLI/docs conformance suites), `python3 -m mypy` across all Set `awsynth` edited modules, bare `python3 -m pytest`, `aw check meta`, `aw check plans`, `aw check prompts --all`, `aw research index --check`, `aw sanitize --agent`, and `git diff --cached --name-only` recorded before `aw commit 43fuv-pec81`.
  - Observed evidence:
    ```text
    # Targeted pytest (Set awsynth + CLI/docs/profile/research conformance):
    $ python3 -m pytest -o addopts="" -q -n auto tests/test_synth_*.py tests/test_cli_quality_gates.py tests/test_command_surface_declarations.py tests/test_conformance_matrix_structure.py tests/test_agent_surface_conformance.py tests/test_exit_contract_conformance.py tests/test_docs_check.py tests/test_runner_profiles.py tests/test_research_index.py
    533 passed in 45.63s (exit 0)

    # mypy across all 30 Set awsynth modules:
    $ python3 -m mypy agent_workflows/synth_*.py agent_workflows/artifact_naming.py agent_workflows/research_contract.py agent_workflows/research_cmd.py agent_workflows/research_refs.py agent_workflows/research_index.py agent_workflows/model_vocab.py agent_workflows/runner_profiles.py agent_workflows/specs.py agent_workflows/status_set.py agent_workflows/artifact_audit.py agent_workflows/run_viewer.py agent_workflows/artifact_meta.py agent_workflows/meta_cli.py agent_workflows/reviews.py agent_workflows/cli.py agent_workflows/command_surface.py agent_workflows/completion.py
    Success: no issues found in 30 source files (exit 0)

    # Bare pytest (core tier, enforcing 30.00s budget):
    $ python3 -m pytest
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3999 passed, 1 skipped, 7 warnings in 29.30s (exit 0)

    # Repository checks:
    $ aw check meta
    0 metadata drift findings across 4147 record(s) (exit 0)

    $ aw check plans
    AW check  plans                                                          3890 ms
    ✓ CONFORMS  28 plans checked
    Evidence: pending 29, reusable 1, terminal 2354; errors 0, warnings 0, info 7 (exit 0)

    $ aw check prompts --all
    AW check  prompts                                                         250 ms
    ✓ CONFORMS  31 prompts checked
    Evidence: checked 31; errors 0, warnings 0, info 1 (exit 0)

    $ aw check research
    AW check  research                                                         73 ms
    ✓ CONFORMS  147 research checked
    Evidence: checked 147; errors 0, warnings 0, info 1 (exit 0)

    $ aw sanitize --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12575,"findings":0,"evidence":["leak-scan"],"next":null} (exit 0)

    # Research index check (BLOCKED by pre-existing repository corpus findings outside this plan):
    $ aw research index --check
    exit_code=1
    total_findings=510
       436  dangling-citation (pre-existing historical records and worked-example placeholder IDs)
        36  stale-state-to-promote (pre-existing historical research docs)
        34  adopted-without-consumer (pre-existing historical archive/reference docs)
         3  unrecognized-model (pre-existing 20261016-rq-* records)
         1  name-invalid (pre-existing record 10goz-qoh90)
    Zero findings originate from any file created or modified by 43fuv-pec81; all 510 findings pre-existed on main at base commit 7a5d31b797a723b86d5ffaef13bc1a53bc09d12a (filed as backlog carrier 54hih-zom95). Inside every isolated E2E fixture in V-02, aw research index --check exits 0 cleanly.

    # Pre-commit staged index check (before aw commit 43fuv-pec81):
    $ git diff --cached --name-only
    (empty; clean index before tooled path-scoped aw commit 43fuv-pec81)
    ```
    Condition outside this plan preventing `Result: pass`: `aw research index --check` exits 1 due to 510 pre-existing corpus findings in historical `.aw/records/` files (backlog `54hih-zom95`), none introduced by `43fuv-pec81`.
  - Result: blocked

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) or an authorized automated clear (`Status: auto-approved`) and after prerequisite child `12boz-zix68` (which brings in transitive prerequisites `58xac-woj13`, `67ras-gic15`, `32wis-suh39`, `28quq-num96`, `38cay-zon70`, `80kev-sec91`, `99bog-fut54`, `32fir-xak20`, `46cap-zar80`, `18piz-mus56`, and `95wan-xax29`) reaches `executed`. Scope fence (declared `scope_paths`, inspect with `aw show 43fuv-pec81`): `docs/synth.md`, `docs/runner-profiles.md`, `.aw/records/research/README.md`, `CHANGELOG.md`, `tests/test_synth_e2e.py`, plus this plan; justify any out-of-scope edit with `--scope-reason` and any declared-but-unmodified path with `--scope-ack` on `aw ipd finalize`. This plan has no blocking open questions. Paste actual command output for every `V-*` item; never claim that an unrun check passed. Commit only this plan's changed files through `aw commit 43fuv-pec81 -- <paths>`; never push without an explicit human instruction. Lifecycle transition: when running as an isolated runner worker (`AW_EXECUTION_ROLE=worker`), fill the `E-*` and `V-*` items, commit, and leave finalization to the runner. When running standalone, after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`, run `aw ipd finalize 43fuv-pec81 --actor <agent/model> --message "<summary>" --apply`; never hand-run `git mv` to `executed/`.
