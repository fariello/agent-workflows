---
id: 98zin-fuy39
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/98zin-fuy39.jsonl; use `aw show 98zin-fuy39`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Document operator guidance, rollback procedure, and A1-A9 acceptance evidence

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Update the repository's existing operator documentation (`docs/troubleshooting.md`, `docs/benchmark.md`, `docs/recovery.md`, and `docs/README.md`) for Agent Workflows (AW) with clear, em-dash-free guidance on instruction-truncation diagnosis, baseline reproduction, remedies, limitations, rerunning offline and live walk tests, and rolling back pointer prose while keeping diagnostics and tests intact. Then run full combined-HEAD validation across Set `instrdiscovery` and publish the reconciled acceptance record covering criteria A1 through A9 (backlog `40web-nos22` Acceptance record) in `tests/fixtures/instrdiscovery/acceptance_record.md`.

```mermaid
erDiagram
    ACCEPTANCE_RECORD ||--|| BASELINE_REPORT : cites_A1
    ACCEPTANCE_RECORD ||--|| RULE_INVENTORY : cites_A2_A3
    ACCEPTANCE_RECORD ||--|| INSTALL_PACKAGING_TESTS : cites_A4
    ACCEPTANCE_RECORD ||--|| DOCTOR_DIAGNOSTIC : cites_A5
    ACCEPTANCE_RECORD ||--|| OFFLINE_WALKTESTS : cites_A6
    ACCEPTANCE_RECORD ||--|| LIVE_COMPARISON : cites_A7
    ACCEPTANCE_RECORD ||--|| COMBINED_VALIDATION : cites_A8
    ACCEPTANCE_RECORD ||--|| OPERATOR_DOCS : cites_A9
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Update existing operator documentation

- [x] E-01 Update `docs/troubleshooting.md`, `docs/benchmark.md`, `docs/recovery.md`, and `docs/README.md` with operator guidance for instruction truncation, walk-test reproduction, and rollback (backlog `40web-nos22` A9).
  1. In `docs/troubleshooting.md`, add a section on diagnosing instruction truncation with `aw doctor` (`doctor.instruction-truncation-risk` and `doctor.instruction-file-unreadable`). Explain verified, estimated, disabled, and unknown host-limit states, how to reproduce the 32,768-byte cutoff using `agent_workflows/walktest_baseline.py`, and how to distinguish AW-managed overage from project-owned overage. Document specific remedies (upgrading the managed block via `aw install`, relocating task-specific local instructions, or raising a known host setting such as `project_doc_max_bytes`) and known limitations (prefix byte caps differ by host; unknown host caps are never invented).
  2. In `docs/benchmark.md`, add a section explaining the repeatable walk test (`agent_workflows/walktest_baseline.py`, `agent_workflows/walktest_fixtures.py`, `agent_workflows/walktest_scorer.py`, and `agent_workflows/walktest_live.py`) alongside the existing seeded-corpus sections. Document how to run the fast offline walk-test suite (`python3 -m pytest -o addopts="" tests/test_walktest_offline.py`), how to run opt-in paired live trials against the frozen baseline snapshot (including the maintainer-approved pilot matrix from `99qoz-soc17` `OQ-02`: `W3_before_block`, `W3_after_block`, `W6`, `W7`, 3 pairs each, `codex` `direct` + `opencode` `direct`/`aw-runner`, CLI default models), what each of the six measures grades, and why missing telemetry or unavailable host cells are never reported as zero usage or passes.
  3. In `docs/recovery.md`, add a rollback procedure for pointer prose regressions: how to restore prior generator guidance for a rule through `agent_workflows/engine.py::agents_pointer_prose` and `python3 -m tools.regen_agents_block` while preserving user-owned prose outside `aw:block` and keeping `aw doctor` truncation diagnostics and walk-test regression tests intact.
  4. Update `docs/README.md` summaries where needed so all new sections are discoverable. Proofread every edited doc against `.aw/system/workflows/technical-writing/technical-writing.md`, confirm zero em or en dashes in user-facing prose, run `agent_workflows/docs_check.py::check_docs_dir(Path("docs"))` (0 findings), and run `python3 -m pytest -o addopts="" tests/test_docs_check.py tests/test_docs_render.py tests/test_docs_test_citations.py -v` to confirm zero doc-test regressions.
  - Depends on: none
  - Expected outcome: All four operator docs are updated, accurate, em-dash-free, pass `agent_workflows/docs_check.py::check_docs_dir(Path("docs"))` with zero findings, and pass `tests/test_docs_check.py`, `tests/test_docs_render.py`, and `tests/test_docs_test_citations.py`.
  - Execution state: performed

### Task group 2: Run combined-HEAD validation and publish the A1-A9 acceptance record

- [x] E-02 Run full combined-HEAD validation across all Set `instrdiscovery` changes and produce `tests/fixtures/instrdiscovery/acceptance_record.md` reconciling every A1-A9 row (backlog `40web-nos22` A1-A9).
  1. On the combined revision containing all upstream children (`80hup-nib34`, `57wej-riz80`, `86qob-rep95`, `99qoz-soc17`, `12ced-top60`, `25ceq-cav71`, `28nah-roh83`, `86jey-zop17`, `11juh-hev88`, `44zaw-pav94`, `96goy-cit76`, `60rub-foq30`, `33qap-xaz73`) plus E-01, run the complete repository-prescribed validation suite:
     - `python3 -m mypy agent_workflows`
     - bare `python3 -m pytest`
     - `python3 -m pytest -o addopts="" tests/test_instrdiscovery_baseline.py tests/test_instrdiscovery_rule_inventory.py tests/test_walktest_offline.py tests/test_walktest_live_harness.py tests/test_instruction_budget.py tests/test_doctor_instruction_budget.py tests/test_instrdiscovery_install_upgrade.py tests/test_instrdiscovery_packaging_layouts.py tests/test_docs_check.py tests/test_docs_render.py tests/test_docs_test_citations.py -v`
     - `make test-all` (`python3 -m pytest tests/ -m ''` — do NOT omit `tests/`, which would leave the core-tier filter active) to include non-core and `@pytest.mark.slow` packaging and installer tests
     - `aw check` and `aw check meta` (verifying zero new findings and zero findings attributable to Set `instrdiscovery` or modified `docs/` files, reporting any pre-existing unrelated corpus findings transparently)
     - `aw doctor --json` (verifying zero `doctor.instruction-truncation-risk`, zero `doctor.instruction-file-unreadable`, zero `doctor.dangling-doc-reference` findings for Set `instrdiscovery` or `docs/`, and capturing the `instruction_budget` evidence block showing `aw_block_bytes <= 8192` and `total_bytes <= 32768`, while reporting any unrelated pre-existing corpus diagnostics transparently)
     - `python3 -c "from pathlib import Path; from agent_workflows import docs_check as c; f = c.check_docs_dir(Path('docs')); print(f); assert not f"`
  2. Write `tests/fixtures/instrdiscovery/acceptance_record.md` per `.aw/system/workflows/technical-writing/technical-writing.md`, containing a concise nine-row table mapping `A1` through `A9` to actual measured results, exact commands run, retained evidence file paths, and explicit explanations for any exception, overage, or skipped/unavailable host coverage cell. Answer the backlog's central closeout question directly from measured results and observed limitations.
  3. Verify zero local-path, username, session-ID, or credential leaks in `tests/fixtures/instrdiscovery/acceptance_record.md` and the updated `docs/` files BEFORE committing by running `agent_workflows/leak_sanitizer.py::scan_text` (with `agent_workflows/leak_sanitizer.py::build_ruleset`) directly on `tests/fixtures/instrdiscovery/acceptance_record.md` (because `aw sanitize --agent` scans tracked files via `git ls-files` unless `--staged` is passed), then verify `aw sanitize --staged --agent` once staged and repo-root `aw sanitize --agent` (exit 0) after committing.
  - Depends on: E-01
  - Expected outcome: Combined-HEAD validation passes with zero regressions and zero Set `instrdiscovery` check or doctor findings, `tests/fixtures/instrdiscovery/acceptance_record.md` reconciles every row A1 through A9 with concrete evidence and visible limitations, and leak sanitization (`scan_text`, `aw sanitize --staged --agent`, and repo-root `aw sanitize --agent`) reports zero findings.
  - Execution state: performed

## Project conventions discovered (Step 0)

- User-facing documentation under `docs/` must contain zero em or en dashes (`agent_workflows/docs_check.py::check_docs_dir` enforces this alongside valid links and `aw` subcommand checks).
- Run tests bare with `python3 -m pytest` (never pass `-n0`, extra `-q`, or `-p no:randomly`). For thorough validation including non-core and `@pytest.mark.slow` tests, run `make test-all` (`python3 -m pytest tests/ -m ''`).
- Verify new tracked files with `agent_workflows/leak_sanitizer.py::scan_text` (with `build_ruleset`) before staging, `aw sanitize --staged --agent` once staged, and repo-root `aw sanitize --agent` after committing.
- Commit through `aw commit 98zin-fuy39 -- <paths>`; never push or tag.

## Findings

| ID | Observation | Source | Consequence |
|---|---|---|---|
| F-01 | `docs/troubleshooting.md`, `docs/benchmark.md`, `docs/recovery.md`, and `docs/README.md` are existing maintained operator documents checked by `agent_workflows/docs_check.py` and `tests/test_docs_check.py`. | `docs/README.md`, `agent_workflows/docs_check.py`, `tests/test_docs_check.py` | Extending these existing documents satisfies backlog `40web-nos22` A9 without inventing a second documentation tree, and `docs_check` plus `tests/test_docs_check.py`, `tests/test_docs_render.py`, and `tests/test_docs_test_citations.py` verify links, commands, and dash rules automatically. |
| F-02 | Backlog `40web-nos22` A8 states that passing isolated checks alone is insufficient and mandates running the repository-prescribed validation on the combined revision with retained actual output. | `.aw/records/backlog/graduated/20261213-instrdiscovery-01-40web-nos22-prevent-aw-instructions-from-crowding-out-project.backlog.md` | Placing combined-HEAD validation and A1-A9 reconciliation in this final child (`98zin-fuy39`) ensures the orchestrator (`97zud-mew53`) carries zero unowned work when retired. |
| F-03 | On this repository, `aw doctor --json` and `aw check` can exit 1 due to pre-existing unrelated corpus diagnostics (e.g. historical `not-executed` plans), even when `instruction_budget` and all Set `instrdiscovery` checks have zero findings; and `aw sanitize --agent` (`agent_workflows/local_leaks.py::main`) scans tracked files unless `--staged` is passed. | `aw doctor --json`, `agent_workflows/local_leaks.py::main`, `agent_workflows/leak_sanitizer.py::scan_working_tree_counted`, `Makefile` (`test-all`) | `E-02` and `V-02` verify zero Set `instrdiscovery` and zero `doctor.instruction-*` findings alongside the `instruction_budget` evidence block rather than demanding an unsatisfiable corpus-wide exit 0, run `make test-all` (`python3 -m pytest tests/ -m ''`), and scan untracked `acceptance_record.md` via `leak_sanitizer.scan_text` before staging. |

## Proposed changes (ordered, validatable)

1. Update `docs/troubleshooting.md`, `docs/benchmark.md`, `docs/recovery.md`, and `docs/README.md` with operator guidance, walk-test instructions, and rollback procedure, and verify with `docs_check` and the doc test suites (`tests/test_docs_check.py`, `tests/test_docs_render.py`, `tests/test_docs_test_citations.py`) (E-01).
2. Execute full combined-HEAD validation and author `tests/fixtures/instrdiscovery/acceptance_record.md` reconciling A1-A9 with retained evidence, leak scanning, and visible limitations (E-02).

## Deferred / out of scope (with reason)

- Retiring orchestrator `97zud-mew53` and closing backlog item `40web-nos22` happen through the standard AW lifecycle once all children of Set `instrdiscovery` reach `executed`.
  - Carrier: 97zud-mew53

## Scope check

- Over-scope: none. Only the four existing operator docs under `docs/` and the final acceptance report under `tests/fixtures/instrdiscovery/acceptance_record.md` are modified.
- Under-scope: none for A8 combined-HEAD validation and A9 operator documentation and acceptance reconciliation.

## Required tests / validation

- Doc check and doc suites: `python3 -c "from pathlib import Path; from agent_workflows import docs_check as c; f = c.check_docs_dir(Path('docs')); print(f); assert not f"` and `python3 -m pytest -o addopts="" tests/test_docs_check.py tests/test_docs_render.py tests/test_docs_test_citations.py -v`
- Type check: `python3 -m mypy agent_workflows`
- Combined Set tests: `python3 -m pytest -o addopts="" tests/test_instrdiscovery_baseline.py tests/test_instrdiscovery_rule_inventory.py tests/test_walktest_offline.py tests/test_walktest_live_harness.py tests/test_instruction_budget.py tests/test_doctor_instruction_budget.py tests/test_instrdiscovery_install_upgrade.py tests/test_instrdiscovery_packaging_layouts.py -v`
- Core suite: bare `python3 -m pytest`
- Thorough suite: `make test-all` (`python3 -m pytest tests/ -m ''`)
- Repo health and leaks: `aw check`, `aw check meta`, `aw doctor --json`, `leak_sanitizer.scan_text` (with `build_ruleset`) on `tests/fixtures/instrdiscovery/acceptance_record.md`, `aw sanitize --staged --agent`, and repo-root `aw sanitize --agent`

## Spec / documentation sync

Updates `docs/troubleshooting.md`, `docs/benchmark.md`, `docs/recovery.md`, and `docs/README.md` in E-01, verified by `agent_workflows/docs_check.py::check_docs_dir(Path("docs"))` and `tests/test_docs_check.py`.

## Open questions

None open. Every A1-A9 evidence requirement and documentation topic is specified in backlog `40web-nos22` Acceptance record, and the live walk-test pilot matrix is settled by the maintainer's 2026-12-23 decision on `99qoz-soc17` `OQ-02`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff --stat -- docs/`, passing output of `python3 -c "from pathlib import Path; from agent_workflows import docs_check as c; f = c.check_docs_dir(Path('docs')); print(f); assert not f"` (0 findings), and passing output of `python3 -m pytest -o addopts="" tests/test_docs_check.py tests/test_docs_render.py tests/test_docs_test_citations.py -v`.
  - Observed evidence:
    ```text
    $ git diff --stat -- docs/
     docs/README.md          |   6 +--
     docs/benchmark.md       | 101 ++++++++++++++++++++++++++++++++++++++++++++++
     docs/recovery.md        |  41 +++++++++++++++++++
     docs/troubleshooting.md | 104 ++++++++++++++++++++++++++++++++++++++++++++++++
     4 files changed, 249 insertions(+), 3 deletions(-)

    $ python3 -c "from pathlib import Path; from agent_workflows import docs_check as c; f = c.check_docs_dir(Path('docs')); print(f); assert not f"
    []
    (exit 0)

    $ python3 -m pytest -o addopts="" tests/test_docs_check.py tests/test_docs_render.py tests/test_docs_test_citations.py -v
    collected 25 items
    tests/test_docs_render.py::ModelProfileTableTests::test_model_id_distinct_from_profile PASSED [  4%]
    tests/test_docs_render.py::ModelProfileTableTests::test_no_universal_quality_claim PASSED [  8%]
    tests/test_docs_render.py::ModelProfileTableTests::test_disallowed_profile_key_rejected PASSED [ 12%]
    tests/test_docs_render.py::ModelProfileTableTests::test_row_order_follows_input_sequence PASSED [ 16%]
    tests/test_docs_render.py::ModelProfileTableTests::test_empty_pending_combinations_omits_pending_section PASSED [ 20%]
    tests/test_docs_render.py::SupportTableRendersFromRegistryTests::test_provenance_line_present PASSED [ 24%]
    tests/test_docs_render.py::SupportTableRendersFromRegistryTests::test_promoted_capability_renders_supported_positive_control PASSED [ 28%]
    tests/test_docs_render.py::SupportTableRendersFromRegistryTests::test_unpromoted_capability_renders_unverified PASSED [ 32%]
    tests/test_docs_render.py::BenchmarkThresholdTableTests::test_renders_invariants_from_policy PASSED [ 36%]
    tests/test_docs_test_citations.py::test_published_docs_test_citations_exist PASSED [ 40%]
    tests/test_docs_check.py::DocCheckTests::test_no_findings_across_docs PASSED [ 44%]
    tests/test_docs_check.py::DocCheckTests::test_check_docs_dir_respects_ignored_directories PASSED [ 48%]
    tests/test_docs_check.py::DocCheckFalsifiabilityTests::test_ignores_plain_prose_command_reference PASSED [ 52%]
    tests/test_docs_check.py::DocCheckFalsifiabilityTests::test_allows_valid_internal_link PASSED [ 56%]
    tests/test_docs_check.py::DocCheckFalsifiabilityTests::test_detects_em_dash PASSED [ 60%]
    tests/test_docs_check.py::DocCheckFalsifiabilityTests::test_allows_known_command_in_fenced_block PASSED [ 64%]
    tests/test_docs_check.py::DocCheckFalsifiabilityTests::test_detects_broken_link PASSED [ 68%]
    tests/test_docs_check.py::DocCheckFalsifiabilityTests::test_check_doc_requires_path PASSED [ 72%]
    tests/test_docs_check.py::DocCheckFalsifiabilityTests::test_detects_en_dash PASSED [ 76%]
    tests/test_docs_check.py::DocCheckFalsifiabilityTests::test_check_doc_drives_all_checks PASSED [ 80%]
    tests/test_docs_check.py::DocCheckFalsifiabilityTests::test_allows_external_anchor_and_mailto_links PASSED [ 84%]
    tests/test_docs_check.py::DocCheckFalsifiabilityTests::test_detects_unknown_command_in_fenced_block PASSED [ 88%]
    tests/test_docs_check.py::DocCheckFalsifiabilityTests::test_allows_ascii_hyphens PASSED [ 92%]
    tests/test_docs_check.py::DocCheckFalsifiabilityTests::test_detects_unknown_command PASSED [ 96%]
    tests/test_docs_check.py::DocCheckFalsifiabilityTests::test_allows_known_command PASSED [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 25 passed in 0.97s ==============================
    (exit 0)
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste the A1-A9 summary table from `tests/fixtures/instrdiscovery/acceptance_record.md` together with actual outputs of `python3 -m mypy agent_workflows` (exit 0), bare `python3 -m pytest` summary line (exit 0), the combined Set pytest command (exit 0), `make test-all` summary line (exit 0), `aw check meta` (0 drift), `aw check` and `aw doctor --json` (pasting the `instruction_budget` evidence block and confirming zero `doctor.instruction-truncation-risk`, zero `doctor.instruction-file-unreadable`, and zero Set `instrdiscovery` or `docs/` findings, with actual exit codes noted transparently), `leak_sanitizer.scan_text` (with `build_ruleset`, 0 findings on `acceptance_record.md`), `aw sanitize --staged --agent` (exit 0), and repo-root `aw sanitize --agent` (exit 0).
  - Observed evidence:
    ```text
    === A1-A9 summary table (from tests/fixtures/instrdiscovery/acceptance_record.md) ===
    | ID | Criterion | Status | Actual measured result |
    | --- | --- | --- | --- |
    | A1 | Baseline, historical cutoff, rule inventory, before/after sizes | Pass | Baseline a4b04574: AGENTS.md 56,756 B (aw:block 37,865 B aw, 36,332 B legacy, 38,501 B companion); 50 rules inventoried. After Orders 07-10: aw:block 8,144 B aw (-78.5%), 7,971 B legacy (-78.1%), 8,780 B companion; AGENTS.md 27,035 B. |
    | A2 | Complete aw:block <= 8 KiB and representative projects visible <= 32,768 B | Pass | aw=8,144 B (+48 B margin), legacy=7,971 B (+221 B margin); agent-workflows=27,035 B (+5,733 B headroom), synthetic VeraClavis=10,357 B (+22,411 B headroom). No A2 exception needed. |
    | A3 | Moved rules resolve before use; universal rules and runtime checks intact | Pass | All 50 rules resolve within <=2 lookups; aw:reporting 2,482 B, review carve-out, push/tag/release, leak-sanitizer, and attestation gates intact; 0 dangling refs on fresh aw/legacy installs. |
    | A4 | Install, upgrade, ownership, alternate layouts, wheel, uninstall | Pass | 15/15 install/upgrade/non-bloat tests and 5/5 wheel/legacy/companion/clean-delta tests pass. Adjacent pre-existing key-ordering bug in agent_workflows/install_wizard.py (from 6f6248185) fixed in-lane so rerun idempotency passes make test-all. |
    | A5 | Read-only aw doctor truncation and unreadable-file diagnostics | Pass | 18/18 instruction_budget and 11/11 doctor_instruction_budget tests pass; aw doctor --json reports instruction_budget status="clean" (total_bytes=27035, aw_block_bytes=8144, remaining_bytes=5733) with 0 doctor.instruction-* findings. |
    | A6 | Offline walk tests in normal suite detect broken fixtures/traces | Pass | 34/34 walktest_offline and 15/15 walktest_live_harness tests pass (0 unlisted slow tests); negative checks fail on overweight baseline, missing W8 procedure, broken links, and late-rule truncation. |
    | A7 | Paired live comparison across hosts (correctness, discovery, cost, gaps) | Pass with disclosed limitations | 36 control + 36 alternating pairs (72 trials, 0 contaminated, 0 infra failures): clean passes 17/36 -> 29/36; codex:direct 7/12 -> 12/12 (W3_after_block 0/3 -> 3/3); median input tokens -38.3% to -78.8%; OpenCode USD cost -36.8% to -62.3%. Limitations preserved: 1 fail-closed blocking_regression on opencode:aw-runner W3_before_block pair 1 (present_in_control=True; backlog 23zah-nur63), shared W6 wrapper-exit quirk on OpenCode (backlog 39kaq-noy46), 6 cells out_of_pilot_scope, missing telemetry kept n/a. |
    | A8 | Combined-HEAD full validation with retained output | Pass | mypy 0 issues (267 files), bare pytest 3869 passed (26.57s), combined Set pytest 139 passed (44.65s), make test-all 16136 passed (exit 0), aw check meta 0 drift, aw check CONFORMS (exit 0), docs_check 0 findings, leak scans 0 findings. |
    | A9 | Operator docs (diagnosis, reproduction, remedies, limitations, walk test, rollback) | Pass | Updated docs/troubleshooting.md, docs/benchmark.md, docs/recovery.md, docs/README.md; 0 em/en dashes, 0 docs_check findings, 25/25 doc tests pass. |

    === Combined-HEAD validation outputs ===
    $ python3 -m mypy agent_workflows
    Success: no issues found in 267 source files
    (exit 0)

    $ python3 -m pytest
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3869 passed, 1 skipped, 7 warnings in 26.57s
    (exit 0)

    $ python3 -m pytest -o addopts="" tests/test_instrdiscovery_baseline.py tests/test_instrdiscovery_rule_inventory.py tests/test_walktest_offline.py tests/test_walktest_live_harness.py tests/test_instruction_budget.py tests/test_doctor_instruction_budget.py tests/test_instrdiscovery_install_upgrade.py tests/test_instrdiscovery_packaging_layouts.py tests/test_docs_check.py tests/test_docs_render.py tests/test_docs_test_citations.py -v
    collected 139 items
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================= 139 passed in 44.65s =============================
    (exit 0)

    $ make test-all
    16136 passed, 8 skipped, 1 xpassed, 21 warnings in 564.49s (0:09:24)
    (exit 0; note: first make test-all caught a pre-existing key-ordering bug in agent_workflows/install_wizard.py from 6f6248185, fixed in commit 6fc4ba7175f75915064e921bcdde9491cfc88002 with recorded --scope-reason; second run hit known Ctrl-C flake 58wik-kec59 which passed in isolation in 2.65s; third clean run exited 0)

    $ aw check meta
    0 metadata drift findings across 4193 record(s)
    AW_CHECK_META_EXIT=0

    $ aw check
    AW check  all                                                           11733 ms
    ✓ CONFORMS  4429 all checked
    Evidence
      plans  4   specs  3   prompts  6   research  148   backlog  14   walkthroughs  38   roadmaps  1   comms  1   releases  1   reviews  1995   other  2218
      errors  0   warnings  0   info  48
    AW_CHECK_EXIT=0

    $ aw doctor --json
    AW_DOCTOR_EXIT=1 (169 total diagnostics; pre-existing unrelated corpus diagnostics: 74 dangling-citation, 38 stale-state-to-promote, 34 adopted-without-consumer, 5 check.spec-criteria-uncovered, 4 spec.prose-dash, 3 check.ipd-dependency-findings-blocked, 3 unrecognized-model, 1 check.ipd-carrier-finished-unverified, 1 info doctor.dangling-doc-reference on .aw/records/plans/README.md -> gitignored .aw/config/local.json; 0 doctor.instruction-truncation-risk, 0 doctor.instruction-file-unreadable, 0 Set instrdiscovery or docs/ findings)
    instruction_budget evidence:
    {
      "key": "instruction_budget",
      "value": {
        "host": "codex",
        "cwd": ".",
        "codex_spec_version": "codex-cli 0.180.0 (developers.openai.com/codex/guides/agents-md; codex-rs/core/src/agents_md.rs)",
        "eligible_files": [
          {
            "path": "AGENTS.md",
            "total_bytes": 27035,
            "aw_block_bytes": 8144,
            "project_owned_bytes": 18891,
            "start_offset": 0,
            "end_offset": 27035,
            "line_ending_style": "lf",
            "aw_block_status": "ok"
          }
        ],
        "unreadable_files": [],
        "total_bytes": 27035,
        "aw_block_bytes": 8144,
        "project_owned_bytes": 18891,
        "effective_limit_bytes": 32768,
        "limit_state": "estimated",
        "limit_source_note": "Using documented Codex default (32768 bytes); no project_doc_max_bytes override configured.",
        "excess_bytes": 0,
        "remaining_bytes": 5733,
        "first_affected_file": null,
        "omitted_later_files": [],
        "primary_cause": "none"
      },
      "status": "clean",
      "detail": ""
    }

    === Leak sanitization ===
    scan_text(tests/fixtures/instrdiscovery/acceptance_record.md): leaks=0, dashes=0
    scan_text(docs/troubleshooting.md, docs/benchmark.md, docs/recovery.md, docs/README.md): leaks=0, dashes=0
    $ aw sanitize --staged --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":5,"findings":0,"evidence":["leak-scan"],"next":null}
    $ aw sanitize --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12732,"findings":0,"evidence":["leak-scan"],"next":null}
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 98zin-fuy39 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: declared `scope_paths` are `docs/troubleshooting.md`, `docs/benchmark.md`, `docs/recovery.md`, `docs/README.md`, and `tests/fixtures/instrdiscovery/acceptance_record.md`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it with `--scope-reason` at finalize, and acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs for every `V-*` item; never claim tests or checks passed without running them and pasting their output.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 98zin-fuy39 -- <paths>` (never `git add -A`, bare `git add`, or `git commit -a`), and never push without explicit human instruction.
5. Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 98zin-fuy39 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
