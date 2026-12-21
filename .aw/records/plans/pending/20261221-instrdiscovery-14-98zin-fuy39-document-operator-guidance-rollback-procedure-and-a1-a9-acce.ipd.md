---
id: 98zin-fuy39
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/98zin-fuy39.jsonl; use `aw show 98zin-fuy39`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Document operator guidance, rollback procedure, and A1-A9 acceptance evidence

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Update the repository's existing operator documentation (`docs/troubleshooting.md`, `docs/benchmark.md`, `docs/recovery.md`, `docs/README.md`) with clear, em-dash-free guidance on instruction-truncation diagnosis, baseline reproduction, remedies, limitations, rerunning offline and live walk tests, and rolling back pointer prose while keeping diagnostics and tests; then run full combined-HEAD validation and publish the reconciled A1-A9 acceptance evidence table in `tests/fixtures/instrdiscovery/acceptance_record.md` (backlog `40web-nos22` A1 through A9).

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

- [ ] E-01 Update `docs/troubleshooting.md`, `docs/benchmark.md`, `docs/recovery.md`, and `docs/README.md` with operator guidance for instruction truncation, walk-test reproduction, and rollback (backlog `40web-nos22` A9).
  1. In `docs/troubleshooting.md`, add a section on diagnosing instruction truncation with `aw doctor` (`doctor.instruction-truncation-risk` and `doctor.instruction-file-unreadable`): explain verified versus estimated versus disabled versus unknown host-limit states, how to reproduce the 32,768-byte cutoff using `agent_workflows/walktest_baseline.py`, how to distinguish AW-managed overage from project-owned overage, specific remedies (upgrading the managed block via `aw install`, relocating task-specific local instructions, or raising a known host setting such as `project_doc_max_bytes`), and known limitations (prefix byte caps differ by host; unknown host caps are never invented).
  2. In `docs/benchmark.md`, add a section explaining the repeatable walk test (`agent_workflows/walktest_fixtures.py`, `walktest_scorer.py`, `walktest_live.py`): how to run the fast offline walk-test suite (`python3 -m pytest -o addopts="" tests/test_walktest_offline.py`), how to run opt-in paired live trials against the frozen baseline snapshot, what each of the six measures grades, and why missing telemetry or unavailable host cells are never reported as zero usage or passes.
  3. In `docs/recovery.md`, add a rollback procedure for pointer prose regressions: how to restore prior generator guidance for a rule through `agent_workflows/engine.py::agents_pointer_prose` and `python3 -m tools.regen_agents_block` while preserving user-owned prose outside `aw:block` and keeping `aw doctor` truncation diagnostics and walk-test regression tests intact.
  4. Update `docs/README.md` summaries where needed so all new sections are discoverable. Proofread every edited doc against `.aw/system/workflows/technical-writing/technical-writing.md`, confirm zero em or en dashes in user-facing prose, and run `agent_workflows/docs_check.py::check_docs_dir(Path("docs"))` to verify zero broken links, unknown commands, or dash findings.
  - Depends on: none
  - Expected outcome: All four operator docs are updated, accurate, em-dash-free, and pass `docs_check.check_docs_dir(Path("docs"))` with zero findings.
  - Execution state: pending

### Task group 2: Run combined-HEAD validation and publish the A1-A9 acceptance record

- [ ] E-02 Run full combined-HEAD validation across all Set `instrdiscovery` changes and produce `tests/fixtures/instrdiscovery/acceptance_record.md` reconciling every A1-A9 row (backlog `40web-nos22` A1-A9).
  1. On the combined revision containing all upstream children (`80hup-nib34`, `57wej-riz80`, `86qob-rep95`, `99qoz-soc17`, `12ced-top60`, `25ceq-cav71`, `28nah-roh83`, `86jey-zop17`, `11juh-hev88`, `44zaw-pav94`, `96goy-cit76`, `60rub-foq30`, `33qap-xaz73`) plus E-01, run the complete repository-prescribed validation suite:
     - `python3 -m mypy agent_workflows`
     - bare `python3 -m pytest`
     - `python3 -m pytest -o addopts="" tests/test_instrdiscovery_baseline.py tests/test_instrdiscovery_rule_inventory.py tests/test_walktest_offline.py tests/test_walktest_live_harness.py tests/test_instruction_budget.py tests/test_doctor_instruction_budget.py tests/test_instrdiscovery_install_upgrade.py tests/test_instrdiscovery_packaging_layouts.py -v`
     - `make test-all` (or `python3 -m pytest -m ""`) to include `@pytest.mark.slow` packaging and installer tests
     - `aw check`
     - `aw doctor --json`
     - `aw sanitize --agent`
     - `python3 -c "from pathlib import Path; from agent_workflows import docs_check as c; f = c.check_docs_dir(Path('docs')); print(f); assert not f"`
  2. Write `tests/fixtures/instrdiscovery/acceptance_record.md` per `.aw/system/workflows/technical-writing/technical-writing.md`, containing a concise nine-row table mapping `A1` through `A9` to actual measured results, exact commands run, retained evidence file paths, and explicit explanations for any exception, overage, or skipped/unavailable host coverage cell. Answer the backlog's central closeout question directly from measured results and observed limitations.
  3. Run `aw sanitize --agent` again after writing `tests/fixtures/instrdiscovery/acceptance_record.md` to confirm zero local-path or machine-identifier leaks.
  - Depends on: E-01
  - Expected outcome: Combined-HEAD validation passes with zero regressions, `tests/fixtures/instrdiscovery/acceptance_record.md` reconciles every row A1 through A9 with concrete evidence and visible limitations, and `aw sanitize --agent` exits 0.
  - Execution state: pending

## Project conventions discovered (Step 0)

- User-facing documentation under `docs/` must contain zero em or en dashes (`docs_check.check_docs_dir` enforces this alongside valid links and `aw` subcommand checks).
- Run tests bare with `python3 -m pytest` (never pass `-n0`, extra `-q`, or `-p no:randomly`). For thorough validation including `@pytest.mark.slow` tests, run `make test-all`.
- Commit through `aw commit 98zin-fuy39 -- <paths>`; never push or tag.

## Findings

| ID | Observation | Source | Consequence |
|---|---|---|---|
| F-01 | `docs/troubleshooting.md`, `docs/benchmark.md`, `docs/recovery.md`, and `docs/README.md` are existing maintained operator documents checked by `agent_workflows/docs_check.py`. | `docs/README.md`, `agent_workflows/docs_check.py` | Extending these existing documents satisfies backlog `40web-nos22` A9 without inventing a second documentation tree, and `docs_check` verifies links, commands, and dash rules automatically. |
| F-02 | Backlog `40web-nos22` A8 states that passing isolated checks alone is insufficient and mandates running the repository-prescribed validation on the combined revision with retained actual output. | `.aw/records/backlog/open/20261213-instrdiscovery-01-40web-nos22-prevent-aw-instructions-from-crowding-out-project.backlog.md` | Placing combined-HEAD validation and A1-A9 reconciliation in this final child (`98zin-fuy39`) ensures the orchestrator (`97zud-mew53`) carries zero unowned work when retired. |

## Proposed changes (ordered, validatable)

1. Update `docs/troubleshooting.md`, `docs/benchmark.md`, `docs/recovery.md`, and `docs/README.md` with operator guidance, walk-test instructions, and rollback procedure, and verify with `docs_check` (E-01).
2. Execute full combined-HEAD validation and author `tests/fixtures/instrdiscovery/acceptance_record.md` reconciling A1-A9 with retained evidence and visible limitations (E-02).

## Deferred / out of scope (with reason)

- Retiring orchestrator `97zud-mew53` and closing backlog item `40web-nos22` happen through the standard AW lifecycle once all children of Set `instrdiscovery` reach `executed`.
  - Carrier: 97zud-mew53

## Scope check

- Over-scope: none. Only the four existing operator docs under `docs/` and the final acceptance report under `tests/fixtures/instrdiscovery/acceptance_record.md` are modified.
- Under-scope: none for A8 combined-HEAD validation and A9 operator documentation and acceptance reconciliation.

## Required tests / validation

- Doc check: `python3 -c "from pathlib import Path; from agent_workflows import docs_check as c; f = c.check_docs_dir(Path('docs')); print(f); assert not f"`
- Type check: `python3 -m mypy agent_workflows`
- Combined Set tests: `python3 -m pytest -o addopts="" tests/test_instrdiscovery_baseline.py tests/test_instrdiscovery_rule_inventory.py tests/test_walktest_offline.py tests/test_walktest_live_harness.py tests/test_instruction_budget.py tests/test_doctor_instruction_budget.py tests/test_instrdiscovery_install_upgrade.py tests/test_instrdiscovery_packaging_layouts.py -v`
- Core suite: bare `python3 -m pytest`
- Thorough suite: `make test-all`
- Repo health & leaks: `aw check`, `aw doctor --json`, and `aw sanitize --agent`

## Spec / documentation sync

Updates `docs/troubleshooting.md`, `docs/benchmark.md`, `docs/recovery.md`, and `docs/README.md` in E-01, verified by `docs_check.check_docs_dir(Path("docs"))`.

## Open questions

None open. Every A1-A9 evidence requirement and documentation topic is specified in backlog `40web-nos22` Acceptance record.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste `git diff --stat -- docs/` and passing output of `python3 -c "from pathlib import Path; from agent_workflows import docs_check as c; f = c.check_docs_dir(Path('docs')); print(f); assert not f"` confirming zero doc-check findings (links, commands, em/en dashes).
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste the A1-A9 summary table from `tests/fixtures/instrdiscovery/acceptance_record.md` together with actual passing outputs of `python3 -m mypy agent_workflows`, bare `python3 -m pytest` summary line, `make test-all` summary line, `aw check` (exit 0), `aw doctor --json` (exit 0), and `aw sanitize --agent` (exit 0).
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

This plan must be reviewed and approved before execution. After all `E-*` items are `performed` and all `V-*` items are `pass` with pasted evidence, commit through `aw commit 98zin-fuy39 -- <paths>` and finalize via `aw ipd finalize 98zin-fuy39`.
