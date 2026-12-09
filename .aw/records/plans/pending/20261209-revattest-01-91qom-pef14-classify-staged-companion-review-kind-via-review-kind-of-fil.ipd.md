---
id: 91qom-pef14
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/91qom-pef14.jsonl; use `aw show 91qom-pef14`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Classify staged companion review kind via review_kind_of_file

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Fix `agent_workflows/runner_shared.py::_review_attestation_missing_in_tree` so companion-records fallback scanning classifies staged review files using `agent_workflows/artifact_meta.py::review_kind_of_file(rev_p.name)` instead of calling `artifact_meta.read_text(..., record_type="review")` and reading a nonexistent `State.review_kind` attribute. This Implementation Plan Document (IPD) implements graduated backlog item `29bir-vir73` so an uncommitted refinement review file staged under `source/.aw/records/reviews/` in companion-records mode never satisfies the gate review attestation check.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Classify staged companion review kind via `artifact_meta.review_kind_of_file`

- [x] E-01 In `agent_workflows/runner_shared.py::_review_attestation_missing_in_tree`, replace the `try ... except Exception` block that calls `_meta.read_text(rev_p.read_text(encoding="utf-8"), record_type="review")` and inspects `getattr(r_state, "review_kind", None) or "gate"` with `r_kind = _meta.review_kind_of_file(rev_p.name)` followed by `if r_kind == "gate": return None`. Keep the existing delegation to `review_findings.review_attestation_missing(source, id6, subject_type)`, the companion-records context guard, the `lane_reviews.glob("*.review.md")` scan, and the `doc.subject_id`, `doc.subject_type`, and `not doc.diagnostics` conformance checks unchanged.
  - Depends on: none
  - Expected outcome: In `agent_workflows/runner_shared.py::_review_attestation_missing_in_tree`, a conforming staged review file under `source/.aw/records/reviews/` in companion-records mode satisfies attestation only when `artifact_meta.review_kind_of_file(rev_p.name)` returns `"gate"`. A staged refinement review file (whose filename contains `"spec-refinement"` or `"refinement"`) evaluates to `"refinement"` and does not clear `missing`, so `_review_attestation_missing_in_tree` returns the refusal reason from `review_findings.review_attestation_missing`. Both `python3 -m ruff check --select F agent_workflows/runner_shared.py` and `python3 -m mypy agent_workflows/runner_shared.py` exit `0`.
  - Execution state: performed

### Task group 2: Add behavioral regression tests for staged companion review kinds

- [x] E-02 Create `tests/test_companion_review_attestation_kind.py` marked with `pytestmark = pytest.mark.core`. Add behavioral regression tests (with zero source-inspection assertions) covering five companion-records scenarios: (a) a lane worktree with a staged companion baseline (`lane_containment.stage_companion_lane_artifact`) whose only staged review file for a specification is a conforming refinement review (`spec-refinement` slug) returns a non-`None` refusal from `runner_shared._review_attestation_missing_in_tree` and yields disposition `"fail-gate"` (`disp, _ = runner_shared.reconcile_disposition(...)`) with `runner_shared.SPEC_REVIEW_REFUSAL_CODE` on `item["refusal"]`; (b) a lane worktree without a staged companion baseline file whose only staged review file under `source/.aw/records/reviews/` is a conforming refinement review (`refinement` slug) directly exercises the companion fallback loop and returns a non-`None` refusal from `runner_shared._review_attestation_missing_in_tree`; (c) a lane worktree for an IPD staged as `reviewed` with `readiness` whose only staged review file is a conforming refinement review returns a non-`None` refusal from `runner_shared._review_attestation_missing_in_tree` and yields disposition `"fail-gate"` with `runner_shared.IPD_REVIEW_ATTESTATION_REFUSAL_CODE` on `item["refusal"]`; (d) adding a conforming staged gate review alongside the staged refinement review causes `runner_shared._review_attestation_missing_in_tree` to return `None` and `runner_shared.reconcile_disposition` (called with a fresh `item` dict or cleared `item["refusal"]`) to yield disposition `"reviewed"` with no refusal; and (e) a conforming staged gate review inside a lane worktree lacking a baseline file whose ancestor directory path contains `"refinement"` returns `None` from `runner_shared._review_attestation_missing_in_tree`, proving classification uses `rev_p.name` rather than the full path.
  - Depends on: E-01
  - Expected outcome: Every test in `tests/test_companion_review_attestation_kind.py` passes via `python3 -m pytest tests/test_companion_review_attestation_kind.py` without source inspection, and `python3 -m ruff check --select F tests/test_companion_review_attestation_kind.py` exits `0`.
  - Execution state: performed

### Task group 3: Run static checks, test suites, and repository integrity gates

- [x] E-03 Run the static checks (`ruff` and `mypy`), the targeted review-attestation and companion-runner pytest suites, the full bare `python3 -m pytest` suite (corroborating with `aw suite` if the core-tier wall-time budget triggers under host load), and the repository integrity gates (`aw check meta`, `aw check plans`, `aw check release-gates`, and `aw sanitize --agent`) specified in `## Required tests / validation`.
  - Depends on: E-01, E-02
  - Expected outcome: `ruff`, `mypy`, the targeted pytest suites, bare `python3 -m pytest` (or `aw suite` corroboration with zero test failures), `aw check meta`, `aw check plans`, `aw check release-gates`, and `aw sanitize --agent` all exit `0` with zero failures.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/artifact_meta.py::SUPPORTED_TYPES` defines eight canonical record types: `ipd`, `spec`, `backlog`, `research`, `release`, `prompt`, `walkthrough`, and `roadmap`. Reviews are not in `SUPPORTED_TYPES` or `_LEGACY_PLURAL_TO_TYPE`, so `agent_workflows/artifact_meta.py::read_text(..., record_type="review")` always raises `ValueError`.
- `agent_workflows/artifact_meta.py::State` has no `review_kind` attribute. Review kind for `.review.md` files is derived from the filename or records-relative path via `agent_workflows/artifact_meta.py::review_kind_of_file(path)`, which returns `"refinement"` when `"spec-refinement"` is in `Path(p).name` or `"refinement"` is in `p`, and `"gate"` otherwise.
- `agent_workflows/review_findings.py::_cached_subject_review_files` and `agent_workflows/review_findings.py::_attestation_review_kinds` both classify uncached review files with `artifact_meta.review_kind_of_file(p.name)` (or `rel or Path(p).name` when `rel` is relative to `records_root`). Passing `rev_p.name` avoids false `"refinement"` classification when an ancestor directory path (such as a pytest `tmp_path` named after a test function) contains the substring `"refinement"`.
- `agent_workflows/runner_shared.py::reconcile_disposition` invokes `agent_workflows/runner_shared.py::_review_attestation_missing_in_tree` in four branches: specification reviews (`subject_type="spec"`), split-superseded IPD reviews, IPD re-reviews, and first-time IPD reviews (`subject_type="ipd"`).
- `tests/test_companion_runner_integration.py` provides reusable companion-mode helpers (`_provision_companion_repos`, `_add_lane_worktree`, `_patched_env`, `_transition_staged_record`, `_write_sample_plan`) that `tests/test_review_orch_readiness_companion.py` already imports to keep focused companion regression tests isolated from the 2,895-line integration file.
- Run the full repository test suite with bare `python3 -m pytest` (never pass `-n0`, an extra `-q`, or `-p no:randomly`). Tests must assert observable behavior and outcomes, never source text (`inspect`, `ast`, regex, or line counts).
- Cite code by repository-relative path and symbol name (`path::Symbol`) without standalone line numbers (`IPD-C801`).

## Findings

| Finding | Location | Evidence | Impact |
| --- | --- | --- | --- |
| `_review_attestation_missing_in_tree` passes unsupported `record_type="review"` to `artifact_meta.read_text` inside a broad `except Exception: r_kind = "gate"` fallback. | `agent_workflows/runner_shared.py::_review_attestation_missing_in_tree`, `agent_workflows/artifact_meta.py::read_text`, `agent_workflows/artifact_meta.py::SUPPORTED_TYPES` | Verified at HEAD: `artifact_meta.read_text("---\nid: abc123\n---\n", record_type="review")` raises `ValueError: invalid record_type 'review'`, so the `except Exception` branch executes on every conforming staged `.review.md` file and sets `r_kind = "gate"`. | Every conforming staged review file in companion-records mode is treated as a gate review, even when it is a refinement review. |
| `artifact_meta.State` has no `review_kind` attribute, so `getattr(r_state, "review_kind", None) or "gate"` also always resolves to `"gate"`. | `agent_workflows/runner_shared.py::_review_attestation_missing_in_tree`, `agent_workflows/artifact_meta.py::State` | Verified at HEAD: `hasattr(artifact_meta.State(id6="abc123", type="ipd"), "review_kind")` is `False`. | Even if `read_text` accepted `"review"`, `r_kind` would still fall back to `"gate"` for every file. |
| In companion-records mode, a staged refinement review overrides `review_findings.review_attestation_missing`'s refusal and passes attestation. | `agent_workflows/runner_shared.py::_review_attestation_missing_in_tree`, `agent_workflows/review_findings.py::review_attestation_missing` | Reproduced at HEAD with a companion-mode lane worktree and a staged `20261209-specflow-01-rf0901-spec-refinement.review.md` file for spec `spc901`: `review_findings.review_attestation_missing(wt, "spc901", "spec")` returns `"every review record naming spc901 is a REFINEMENT review..."`, while `runner_shared._review_attestation_missing_in_tree(target, wt, "spc901", "spec")` returns `None`. | A specification or IPD review turn in companion-records mode that produces only a refinement review record passes `reconcile_disposition` attestation and can be scored `reviewed`. |
| No other call site in the repository passes `record_type="review"` or reads `getattr(..., "review_kind", ...)`. | `agent_workflows/` | Repository-wide search across `agent_workflows/` and `tests/` found `agent_workflows/runner_shared.py::_review_attestation_missing_in_tree` as the sole occurrence of both defects. | The production fix is bounded to `agent_workflows/runner_shared.py::_review_attestation_missing_in_tree`. |

## Proposed changes (ordered, validatable)

### 1. Replace broken `read_text` / `State.review_kind` lookup with `artifact_meta.review_kind_of_file(rev_p.name)` (`E-01`)

In `agent_workflows/runner_shared.py::_review_attestation_missing_in_tree`, inside the `if (doc.subject_id or "").strip() == id6 and (doc.subject_type or "").strip().lower() == want_type and not doc.diagnostics:` block, replace:

```python
                try:
                    r_state = _meta.read_text(
                        rev_p.read_text(encoding="utf-8"),
                        record_type="review",
                    )
                    r_kind = (
                        (getattr(r_state, "review_kind", None) or "gate")
                        .strip()
                        .lower()
                    )
                except Exception:
                    r_kind = "gate"
                if r_kind == "gate":
                    return None
```

with:

```python
                r_kind = _meta.review_kind_of_file(rev_p.name)
                if r_kind == "gate":
                    return None
```

Key invariants preserved:

1. Passing `rev_p.name` (the file basename, not the full path `rev_p`) matches `agent_workflows/review_findings.py::_cached_subject_review_files` and `agent_workflows/review_findings.py::_attestation_review_kinds`, and prevents an ancestor directory name containing `"refinement"` from misclassifying a gate review file.
2. `artifact_meta.review_kind_of_file` performs pure string and `Path` inspection with no file I/O and returns either `"refinement"` or `"gate"`, so no `try ... except Exception` block or redundant `rev_p.read_text(...)` call is needed.
3. If no conforming staged file has `r_kind == "gate"`, the loop finishes and `_review_attestation_missing_in_tree` returns the refusal reason `missing` produced by `review_findings.review_attestation_missing(source, id6, subject_type)`.

```mermaid
flowchart TD
    A["Call review_findings.review_attestation_missing(source, id6, subject_type)"] --> B{"Is missing None?"}
    B -->|Yes| C["Return None (attested)"]
    B -->|No| D{"Companion-records context and source/.aw/records/reviews exists?"}
    D -->|No| E["Return missing (refused)"]
    D -->|Yes| F{"More *.review.md files in source/.aw/records/reviews?"}
    F -->|No| E
    F -->|Yes| G["Parse rev_p via review_findings.parse_review_file"]
    G --> H{"Matches id6, subject_type, and has no diagnostics?"}
    H -->|No| F
    H -->|Yes| I["Classify r_kind = artifact_meta.review_kind_of_file(rev_p.name)"]
    I --> J{"Is r_kind == gate?"}
    J -->|Yes| C
    J -->|No| F
```

### 2. Add focused behavioral regression tests in `tests/test_companion_review_attestation_kind.py` (`E-02`)

Create `tests/test_companion_review_attestation_kind.py` (`pytestmark = pytest.mark.core`), reusing `_provision_companion_repos`, `_add_lane_worktree`, `_patched_env`, `_transition_staged_record`, and `_write_sample_plan` from `tests/test_companion_runner_integration.py` together with `tests.record_builder.RecordBuilder`, `agent_workflows.lane_containment`, `agent_workflows.review_findings`, and `agent_workflows.runner_shared`:

1. **Staged refinement review only for a specification with a staged companion baseline**:
   - Provision a companion repository pair, create a `to-review` specification, add a lane worktree, stage the specification via `lane_containment.stage_companion_lane_artifact`, transition the staged specification to `reviewed` via `_transition_staged_record(..., readiness=None)`, and write a conforming refinement review (`slug="spec-refinement"`, `verdict="REVIEWED - MATERIAL CHANGES APPLIED"`) under `wt / ".aw" / "records" / "reviews"`.
   - Assert `runner_shared._review_attestation_missing_in_tree(target, wt, spec_id, "spec")` returns a non-`None` string naming `REFINEMENT` (not `None`).
   - Assert `disp, _ = runner_shared.reconcile_disposition(target, item, run_dir, exit_code=0, plan_repo=wt)` yields `disp == "fail-gate"` and records `item["refusal"]["code"] == runner_shared.SPEC_REVIEW_REFUSAL_CODE`.
2. **Staged refinement review only without a companion staged baseline file**:
   - Provision a companion repository pair and add a lane worktree without calling `stage_companion_lane_artifact` (so `.aw/state/companion-staged-baseline.json` is absent and `review_findings.review_attestation_missing(wt, spec_id, "spec")` returns `"no review record names ..."`).
   - Write a conforming refinement review (`slug="refinement"`) directly under `wt / ".aw" / "records" / "reviews"`.
   - Assert `runner_shared._review_attestation_missing_in_tree(target, wt, spec_id, "spec")` returns a non-`None` refusal string rather than `None`.
3. **Staged refinement review only for an IPD**:
   - Provision a companion repository pair, create a `to-review` IPD, add a lane worktree, stage the IPD via `lane_containment.stage_companion_lane_artifact`, transition the staged IPD to `reviewed` with `readiness="go-pending-approval"`, create positive turn evidence (outcome file and modified staged plan), and write only a conforming refinement review (`subject_type="ipd"`, `slug="spec-refinement"`) under `wt / ".aw" / "records" / "reviews"`.
   - Assert `runner_shared._review_attestation_missing_in_tree(target, wt, plan_id, "ipd")` returns a non-`None` refusal string and `disp, _ = runner_shared.reconcile_disposition(target, item, run_dir, exit_code=0, plan_repo=wt)` yields `disp == "fail-gate"` with `item["refusal"]["code"] == runner_shared.IPD_REVIEW_ATTESTATION_REFUSAL_CODE`.
4. **Staged gate review alongside a staged refinement review**:
   - In the staged specification and IPD cases above, add a conforming staged gate review file (for example `slug="gate-review"`, `verdict="APPROVE"`) under `wt / ".aw" / "records" / "reviews"`.
   - Assert `runner_shared._review_attestation_missing_in_tree` returns `None` and `disp, _ = runner_shared.reconcile_disposition(...)` (with a fresh `item` dict or `item.pop("refusal", None)` so a prior refusal is not carried over) yields `disp == "reviewed"` and `item.get("refusal") is None`.
5. **Staged gate review under an ancestor path containing `"refinement"` (fallback branch)**:
   - Provision a companion repository pair under a directory named `tmp_path / "refinement-parent-dir"`, add a lane worktree without a staged companion baseline file (forcing the companion fallback branch to decide attestation), and write a conforming gate review file (`slug="gate-check"`) under `wt / ".aw" / "records" / "reviews"`.
   - Assert `runner_shared._review_attestation_missing_in_tree(target, wt, spec_id, "spec")` returns `None`, confirming `rev_p.name` (and not the full path `rev_p`) is passed to `artifact_meta.review_kind_of_file`.

### 3. Verification pass (`E-03`)

Run `ruff`, `mypy`, the targeted pytest suites, bare `python3 -m pytest` (with `aw suite` corroboration if the core-tier wall-time budget triggers under host load), `aw check meta`, `aw check plans`, `aw check release-gates`, and `aw sanitize --agent`.

## Deferred / out of scope (with reason)

- None.

## Scope check

- Over-scope: none. Both declared paths in `scope_paths` (`agent_workflows/runner_shared.py`, `tests/test_companion_review_attestation_kind.py`) are directly required to fix `_review_attestation_missing_in_tree`'s review-kind classification and verify staged refinement and gate review handling in companion-records mode.
- Under-scope: none. Repository-wide search confirmed `agent_workflows/runner_shared.py::_review_attestation_missing_in_tree` is the only call site passing `record_type="review"` to `artifact_meta.read_text` or reading `State.review_kind`, and `agent_workflows/review_findings.py::_cached_subject_review_files` and `_attestation_review_kinds` already use `artifact_meta.review_kind_of_file`.

## Required tests / validation

- Lint check on modified Python files: `python3 -m ruff check --select F agent_workflows/runner_shared.py tests/test_companion_review_attestation_kind.py` (expect exit `0`, `All checks passed!`).
- Static type check on modified source module: `python3 -m mypy agent_workflows/runner_shared.py` (expect exit `0`).
- Targeted behavioral test suites: `python3 -m pytest tests/test_companion_review_attestation_kind.py tests/test_companion_runner_integration.py tests/test_first_review_reconcile_gate.py tests/test_spec_review_gate_kind.py tests/test_spec_review_attestation.py tests/test_review_orch_readiness_companion.py` (expect exit `0`).
- Full repository test suite (bare invocation): `python3 -m pytest` (expect exit `0`; if exit `1` occurs solely from `conftest.py`'s core-tier wall-time budget under host load, corroborate with `aw suite` exit `0` and paste both summaries).
- Metadata, plans, release-gate, and leak checks: `aw check meta` (expect exit `0`), `aw check plans` (expect exit `0`), `aw check release-gates` (expect exit `0`), and `aw sanitize --agent` (expect exit `0`, `findings: 0`).

## Spec / documentation sync

- N/A. Spec `45xew-rij49` Section 4.4 (`SR-601`) already requires that only a gate review attests `reviewed` and that a refinement review never does. This plan aligns `agent_workflows/runner_shared.py::_review_attestation_missing_in_tree` with that existing specification and with `agent_workflows/review_findings.py::_attestation_review_kinds`.

## Open questions

### OQ-01: Should `_review_attestation_missing_in_tree` pass `rev_p.name` rather than the full path `rev_p` to `artifact_meta.review_kind_of_file`?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Yes. `artifact_meta.review_kind_of_file(path)` checks `"spec-refinement" in Path(p).name or "refinement" in p`. Because `lane_reviews.glob("*.review.md")` enumerates files directly under `source/.aw/records/reviews/`, passing `rev_p.name` matches backlog item `29bir-vir73`, matches `review_findings.py::_cached_subject_review_files` and `_attestation_review_kinds`, and avoids misclassifying a gate review file whose absolute ancestor directory path happens to contain `"refinement"`. Recommendation strength: very strong.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff agent_workflows/runner_shared.py` showing the `try ... except Exception` block with `_meta.read_text(..., record_type="review")` and `getattr(r_state, "review_kind", None)` replaced by `r_kind = _meta.review_kind_of_file(rev_p.name)` and `if r_kind == "gate": return None`, together with passing outputs (exit `0`) of `python3 -m ruff check --select F agent_workflows/runner_shared.py` and `python3 -m mypy agent_workflows/runner_shared.py`.
  - Observed evidence:
    Commit `39eff913f8546e286c2751f2f1067b9f9ea02ec1` replaced the broken `read_text`/`State.review_kind` block in `agent_workflows/runner_shared.py::_review_attestation_missing_in_tree`.

    `git diff 908cf189765f80f4a45a9586f1087291e5b37d22..HEAD -- agent_workflows/runner_shared.py`:
    ```diff
    diff --git a/agent_workflows/runner_shared.py b/agent_workflows/runner_shared.py
    index 1e6b809a0..227b761ad 100644
    --- a/agent_workflows/runner_shared.py
    +++ b/agent_workflows/runner_shared.py
    @@ -51584,18 +51584,7 @@ def _review_attestation_missing_in_tree(
                     and (doc.subject_type or "").strip().lower() == want_type
                     and not doc.diagnostics
                 ):
    -                try:
    -                    r_state = _meta.read_text(
    -                        rev_p.read_text(encoding="utf-8"),
    -                        record_type="review",
    -                    )
    -                    r_kind = (
    -                        (getattr(r_state, "review_kind", None) or "gate")
    -                        .strip()
    -                        .lower()
    -                    )
    -                except Exception:
    -                    r_kind = "gate"
    +                r_kind = _meta.review_kind_of_file(rev_p.name)
                     if r_kind == "gate":
                         return None
         return missing
    ```

    `python3 -m ruff check --select F agent_workflows/runner_shared.py` (exit 0):
    ```text
    All checks passed!
    ```

    `python3 -m mypy agent_workflows/runner_shared.py` (exit 0):
    ```text
    Success: no issues found in 1 source file
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `git diff --stat tests/test_companion_review_attestation_kind.py`, list the test functions covering scenarios (a) through (e) (specification refinement only with baseline, specification refinement only without baseline, IPD refinement only, refinement plus gate review, and gate review under an ancestor path containing `"refinement"`), and paste passing outputs (exit `0`) of `python3 -m pytest tests/test_companion_review_attestation_kind.py` and `python3 -m ruff check --select F tests/test_companion_review_attestation_kind.py`.
  - Observed evidence:
    `git diff --stat 908cf189765f80f4a45a9586f1087291e5b37d22..HEAD -- tests/test_companion_review_attestation_kind.py`:
    ```text
     tests/test_companion_review_attestation_kind.py | 363 ++++++++++++++++++++++++
     1 file changed, 363 insertions(+)
    ```

    Test functions covering scenarios (a) through (e) in `tests/test_companion_review_attestation_kind.py` (marked with `pytestmark = pytest.mark.core`, zero source-inspection assertions):
    - (a) `test_spec_staged_refinement_review_with_baseline_fails_attestation`
    - (b) `test_spec_staged_refinement_review_without_baseline_fails_attestation`
    - (c) `test_ipd_staged_refinement_review_fails_attestation`
    - (d) `test_spec_staged_gate_review_alongside_refinement_passes_attestation` and `test_ipd_staged_gate_review_alongside_refinement_passes_attestation`
    - (e) `test_gate_review_under_refinement_ancestor_path_passes_attestation`

    `python3 -m pytest tests/test_companion_review_attestation_kind.py` (exit 0):
    ```text
    ......                                                                   [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    6 passed in 2.54s
    ```

    `python3 -m ruff check --select F tests/test_companion_review_attestation_kind.py` (exit 0):
    ```text
    All checks passed!
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste the exit code and summary output of every verification command from `## Required tests / validation`: (1) `python3 -m ruff check --select F agent_workflows/runner_shared.py tests/test_companion_review_attestation_kind.py`; (2) `python3 -m mypy agent_workflows/runner_shared.py`; (3) the targeted pytest run across all six test files; (4) bare `python3 -m pytest` (plus `aw suite` if the core-tier wall-time budget triggers under host load); and (5) `aw check meta`, `aw check plans`, `aw check release-gates`, and `aw sanitize --agent`.
  - Observed evidence:
    1. `python3 -m ruff check --select F agent_workflows/runner_shared.py tests/test_companion_review_attestation_kind.py` (exit 0):
       ```text
       All checks passed!
       ```
    2. `python3 -m mypy agent_workflows/runner_shared.py` (exit 0):
       ```text
       Success: no issues found in 1 source file
       ```
    3. `python3 -m pytest tests/test_companion_review_attestation_kind.py tests/test_companion_runner_integration.py tests/test_first_review_reconcile_gate.py tests/test_spec_review_gate_kind.py tests/test_spec_review_attestation.py tests/test_review_orch_readiness_companion.py` (exit 0):
       ```text
       ......................................................................   [100%]
       ============================== SLOW TESTS REPORT ===============================
       0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
       70 passed in 6.56s
       ```
    4. Bare `python3 -m pytest` (exit 1 solely due to `conftest.py` 30.00s core-tier wall-time budget under host load average 6.21 on 12 CPUs; zero test failures):
       ```text
       Core tier wall time: 88.04s exceeded budget of 30.00s.
       Host 1-minute load average: 6.21 on 12 CPUs
       ============================== SLOW TESTS REPORT ===============================
       0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
       4327 passed, 1 skipped, 11 warnings in 88.04s (0:01:28)
       ```
       Corroborated with `aw suite` (exit 0):
       ```text
       Core tier wall time: 67.74s exceeded budget of 30.00s.
       Host 1-minute load average: 7.93 on 12 CPUs
       Core tier budget not enforced: AW_CORE_BUDGET_ENFORCE=0
       ============================== SLOW TESTS REPORT ===============================
       0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
       4327 passed, 1 skipped, 11 warnings in 67.74s (0:01:07)
       ```
    5. Repository integrity gates:
       - `aw check meta` (exit 0): `0 metadata drift findings across 3909 record(s)`
       - `aw check plans` (exit 0): `CONFORMS  9 plans checked` (`errors 0 warnings 0 info 9`)
       - `aw check release-gates` (exit 0): `CONFORMS  76 release-gates checked` (`errors 0 warnings 0 info 0`)
       - `aw sanitize --agent` (exit 0): `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11809,"findings":0,"evidence":["leak-scan"],"next":null}`
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved`). EXECUTION CONTRACT:
1. Open questions: `OQ-01` is resolved and non-blocking; no open questions remain.
2. Scope fence: restrict edits to the declared `scope_paths` (`agent_workflows/runner_shared.py`, `tests/test_companion_review_attestation_kind.py`). Do not expand scope casually; if execution genuinely requires editing a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize.
3. Honesty rule: every `E-*` and `V-*` item must be performed and validated with pasted command output before finalization. Never claim a test or static check passed without running it on the final code and pasting its output.
4. Commit discipline: commit all changes inside an isolated worktree using `aw commit 91qom-pef14 -- <paths>`. Never use `git add -A`, bare `git add`, `git commit -a`, or raw `git commit`, and never push without an explicit human request.
5. Lifecycle transition: never perform a manual `git mv` to `.aw/records/plans/executed/`. Under runner-driven execution (`aw oc run` or `aw agy run`), the runner owns the begin receipt and finalization, so leave the plan in `.aw/records/plans/pending/` after recording all `E-*` and `V-*` evidence. Under standalone execution, run `aw ipd begin 91qom-pef14 --actor <agent/model>` before editing, then run `aw ipd lint --phase pre-transition` followed by `aw ipd finalize 91qom-pef14 --actor <agent/model> --message "<summary>" --apply` on completion.
