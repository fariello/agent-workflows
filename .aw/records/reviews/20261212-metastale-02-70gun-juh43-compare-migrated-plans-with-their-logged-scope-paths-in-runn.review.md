---
subject: 70gun-juh43
subject_type: ipd
ref: .aw/records/reviews/20261212-metastale-02-70gun-juh43-compare-migrated-plans-with-their-logged-scope-paths-in-runn.review.md
---
<!-- aw-managed: review metadata lives in .aw/records/meta/70gun-juh43.jsonl; use `aw show 70gun-juh43`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 70gun-juh43

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `E-01` item 3, `V-01` | Left `reviewed_state` reset on decode/replay exception implicit and did not guard `fields` being `None` or `cand_id6 is None` in the `read_text` fallback | Initialized `reviewed_state` and `reviewed_scope_paths` to `None`, reset both on decode/replay exception, and routed all missing-log-blob cases through a `try...except` guarded `(read_text(...).fields or {}).get("scope_paths")` | Guarantees fail-safe `None` on corrupt log blobs and prevents `AttributeError` (`PR-001`) |
| `E-03` item 5, `V-03` | Instructed using `plan_readiness.ReviewBaseline(...)` in `tests/test_ctrlc_prompt_injection.py` ("Change nothing else") without importing `plan_readiness` | Added explicit `from agent_workflows import plan_readiness` import instruction alongside the mock update | Prevents `NameError` in `test_ctrlc_prompt_injection.py` (`PR-002`) |
| `E-04`, `V-03`, `V-04` | Omitted legacy fixture bullets (`Kind`, `Item-Dependencies`, `Short-Description`), covered only `"clear"` (not `"targeted-rereview"` after edit) in test 6, and omitted temporary worktree cleanup in `V-04` | Listed complete legacy fixture bullets, extended test 6 to assert both `"clear"` and post-edit `"targeted-rereview"` through `run_nogo_answer_clearing`, and required `git worktree remove --force` cleanup in `V-04` | Aligns test 6 with `E-03` expected outcome and prevents dangling worktrees (`PR-003`) |
| `## Scope`, `## Goal`, `## Project conventions discovered`, `## Deferred / out of scope`, `## Validation and cross-check`, `## Approval and execution gate` | Two `IPD-C802` em dashes on line 171, short module citations, and stale `to-review` label for sibling `99dob-kab27` | Replaced em dashes with parentheses, normalized citations to Section 11.1 `path::Symbol`, and noted `99dob-kab27` is `reviewed` (not yet `executed`) | Eliminates `IPD-C802` advisories and keeps citations and sibling state current (`PR-004`) |

#### Issues

(none)

### Step T

1. Yes. The plan amends spec `34var-nim29` Section 9.4 item 2, adds public `ReviewBaseline` and `last_plan_review_baseline_detail` to `agent_workflows/plan_readiness.py::__all__`, and extends `agent_workflows/review_rereview.py::evaluate_nogo_clearing`.
2. No. The plan modifies the Section 9.4 no-go clearing decision path (`plan_readiness.py`, `review_rereview.py`, `runner_shared.py`); it does not touch leak sanitization, commit locks, worktree isolation, merge gates, or sandbox policy.
3. No. Five focused E-items in two task groups across three tightly coupled functions in one call chain (`last_plan_review_baseline_detail` -> `evaluate_nogo_clearing` -> `run_nogo_answer_clearing`), 8 `scope_paths`.
4. Yes. `scope_paths` lists all 8 paths (`agent_workflows/plan_readiness.py`, `agent_workflows/review_rereview.py`, `agent_workflows/runner_shared.py`, `tests/test_migrated_nogo_clearing.py`, `tests/test_ctrlc_prompt_injection.py`, `.aw/records/specs/implementing/20261017-revsteps-01-34var-nim29-plan-review-redesign.spec.md`, `.aw/records/meta/34var-nim29.jsonl`, `CHANGELOG.md`) in `.aw/records/meta/70gun-juh43.jsonl`.
5. Yes. A bug in `evaluate_nogo_clearing` or `last_plan_review_baseline_detail` could falsely clear a `no-go` plan whose contract changed, bypassing a required targeted re-review.
- Selected tier: `standard` (matches the plan's `Size assessment: standard`).

AW-TIER: standard

### Step R1

- Checked: `agent_workflows/plan_readiness.py` (`last_plan_review_baseline:3190-3340`, `_coerce_scope_paths_list:3172`, `review_contract_diff:1848`, `review_staleness_from_texts:1941`), `agent_workflows/review_rereview.py::evaluate_nogo_clearing:94-150`, `agent_workflows/runner_shared.py::run_nogo_answer_clearing:43157-43540`, `agent_workflows/ipd_lifecycle.py::frozen_region_digest:1220`, `agent_workflows/artifact_meta.py::read_text:6838`, `tools/migrations/m0001_metadata_v2.py::run:2551`, `tests/test_ctrlc_prompt_injection.py:1540-1620`, `tests/test_review_rereview.py:1250-1419`, `tests/test_review_sequence_runner.py:2458,2498`, `tests/test_m0001_roundtrip.py:30,51,66`, `.aw/records/specs/implementing/20261017-revsteps-01-34var-nim29-plan-review-redesign.spec.md:480-513`, `.aw/records/meta/34var-nim29.jsonl`, `.aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md:889,1818`, `.aw/records/backlog/graduated/20261212-metastale-01-35reg-roq41-migrated-nogo-clearing.backlog.md`, sibling plan `99dob-kab27`, and `CHANGELOG.md`.
- Verified `run_nogo_answer_clearing` is the sole production caller of both `last_plan_review_baseline` and `evaluate_nogo_clearing`, and calls `evaluate_nogo_clearing` exactly three times (`runner_shared.py:43318,43331,43408`). Verified `tests/test_ctrlc_prompt_injection.py` does not currently import `plan_readiness` (`PR-002`).

### Step R2

- Checked: E/V bijection (`E-01`..`E-05` mapped 1:1 to `V-01`..`V-05`), `scope_paths` coverage (all 8 paths match the edits, including `.aw/records/meta/34var-nim29.jsonl` for `aw specs note`), `item_dependencies: executed:99dob-kab27` (cleanly sequences behind `99dob-kab27` E-01), concrete non-tautological evidence and runtime-demonstration reachability in `V-01`..`V-05`, absence of hardcoded test/corpus counts, absence of disguised human preconditions (`IPD-Q502`), and complete R2/S7 execution contract in `## Approval and execution gate`.
- Structural preflight (`aw ipd lint --phase author --agent`) returned exit 0 (`outcome: clean`, 2 info `IPD-C802` advisories on line 171, fixed by `PR-004`).

### Step R3

- Checked (full form): fail-safe clearing boundary, git subprocess safety, and approval-gate isolation.
- Verified that `last_plan_review_baseline_detail` keeps argv-only `git log ... -- *query_paths` and `_batch_read_git_blobs`, resets both `state` and `scope_paths` to `None` on decode/replay errors (`PR-001`), and never weakens `evaluate_nogo_clearing`'s fail-safe fallback to `targeted-rereview` or `readiness_recheck.apply_recheck_with_stale_findings`'s `go-pending-approval` ceiling.

### Step R4

- Checked: correctness and data integrity (A), architecture and operability (C), anti-regression and domain invariants (D), testing and verification (E), KISS/principles/UX (F), right-sizing and conceptual density, and spec/documentation sync.
- Found and fixed:
  - `PR-001`: explicit `None` initialization, decode/replay exception reset for both `state` and `scope_paths`, and guarded `(read_text(...).fields or {}).get("scope_paths")` fallback in `E-01` item 3.
  - `PR-002`: explicit `from agent_workflows import plan_readiness` import instruction for `tests/test_ctrlc_prompt_injection.py` in `E-03` item 5.
  - `PR-003`: complete legacy fixture fields, post-edit `"targeted-rereview"` sub-case in `E-04` test 6 (matching `E-03` expected outcome), and `git worktree remove --force` cleanup in `V-04`.
  - `PR-004`: removed `IPD-C802` em dashes, normalized citations to Section 11.1 `path::Symbol`, and updated sibling `99dob-kab27` status note.
- Right-sizing check: 5 focused E-items in 2 task groups, 8 `scope_paths`; cohesive single bug fix cleanly sequenced behind `99dob-kab27`.
- Spec/documentation sync: verified `34var-nim29` Section 9.4 item 2 (L490-492) needs the exact amendment in `E-05` plus `aw specs note` into `.aw/records/meta/34var-nim29.jsonl`, `45xew-rij49` Section 4.3/5.2 already permits `artifact_meta.read_text`, and `CHANGELOG.md` receives one `- Fixed:` bullet with no em/en dashes.

### Step S5

- Checked: zero pre-existing open questions; zero disguised prose preconditions (`IPD-Q502`); zero findings left `OPEN` or `DEFERRED` (all `PR-001`..`PR-004` are `FIXED` with Low Remediation Risk); all self-resolved clarifications are `Reversible: yes` and recorded in `### Decisions`.

### Step S6

- Checked: no `E-*` or `V-*` items were added or removed, and `scope_paths` and `item_dependencies` did not change. Swept the entire revised plan (`Scope`, `Goal`, `E-01`..`E-05`, `Project conventions discovered`, `Findings`, `Proposed changes`, `Deferred / out of scope`, `Required tests / validation`, `V-01`..`V-05`, and `Approval and execution gate`) for consistency with every fix; zero stale references remain. One pass is sufficient.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | MEDIUM | IN-SCOPE | R4 Correctness & Error Handling | Plan `E-01` item 3; `agent_workflows/plan_readiness.py::last_plan_review_baseline:3299-3321` | `E-01` item 3 did not require resetting both `reviewed_state` and `reviewed_scope_paths` to `None` when log decoding/replay raises, nor guarding `(read_text(...).fields or {}).get("scope_paths")` and the `cand_id6 is None` fallback branch. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01` item 3 and `V-01` to initialize both to `None`, reset both on decode/replay exception, and route all missing-log-blob cases through a `try...except` guarded `.get("scope_paths")` read. Recommendation strength: strong. |
| PR-002 | MEDIUM | IN-SCOPE | R4 Correctness / Test Update | Plan `E-03` item 5; `tests/test_ctrlc_prompt_injection.py:1587` | `E-03` item 5 instructed using `plan_readiness.ReviewBaseline(...)` in `test_nogo_answer_clearing_injection_resumes_and_evaluates` ("Change nothing else in that test"), but `tests/test_ctrlc_prompt_injection.py` does not import `plan_readiness`, so following it literally raises `NameError`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added explicit `from agent_workflows import plan_readiness` import instruction to `E-03` item 5 and `V-03`. Recommendation strength: very strong. |
| PR-003 | MEDIUM | IN-SCOPE | R4 Testing & Verification | Plan `E-03` expected outcome, `E-04`, `V-03`, `V-04` | `E-04` omitted legacy fixture fields (`Kind: child`, `Item-Dependencies: none`, `Short-Description:`), test 6 exercised only the `"clear"` path (leaving `E-03`'s post-edit `"targeted-rereview"` runner outcome unverified through `run_nogo_answer_clearing`), and `V-04` omitted removing the temporary base-commit worktree. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added the missing legacy fixture fields, added the post-edit `"targeted-rereview"` sub-case to `E-04` test 6 and `V-03`, and added `git worktree remove --force` cleanup to `V-04`. Recommendation strength: strong. |
| PR-004 | LOW | IN-SCOPE | Check P / R1 / R2 Polish | Plan `## Scope`, `## Goal`, `## Project conventions discovered`, `## Validation and cross-check:171`, `## Approval and execution gate` | Two `IPD-C802` em dashes in the validation reachability boilerplate, short module references instead of Section 11.1 `path::Symbol` anchors, and stale `to-review` wording for sibling `99dob-kab27`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced the two em dashes with parentheses, normalized citations to `path::Symbol`, and updated the sibling `99dob-kab27` status note to `reviewed` (not yet `executed`). Recommendation strength: strong. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | Should `E-04` test 6 verify both the unchanged `"clear"` path and the post-edit `"targeted-rereview"` path through `run_nogo_answer_clearing`? | Verify both paths in test 6 (mocking `runner_shared.run_review_sequence` for the edited sub-case). | Leave the edited `"targeted-rereview"` assertion only in test 3 (`evaluate_nogo_clearing`). | `E-03` expected outcome explicitly states both outcomes through `run_nogo_answer_clearing`, and mocking `run_review_sequence` avoids spawning a real review turn while proving the full clearing call chain. | yes |
| D-2 | How should `last_plan_review_baseline_detail` handle a corrupt log blob at `baseline_sha`? | Reset both `reviewed_state` and `reviewed_scope_paths` to `None` inside `except Exception:`. | Fall back to `read_text` when log replay fails, or leave `reviewed_state` partially populated. | Matches `agent_workflows/plan_readiness.py::last_plan_review_baseline:3320` fail-safe posture on a corrupt metadata-v2 log blob (where the `.ipd.md` has no inline `Scope-Paths` anyway). | yes |
