---
subject: 25rok-hej41
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/25rok-hej41.jsonl; use `aw show 25rok-hej41`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 25rok-hej41

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal` (L12) | Called backlog item `63baw-sof73` "open", used bare `precommit_scope_gate`, and combined final clause into a 48-word sentence | Updated to "graduated backlog item `63baw-sof73`" with its graduated path, qualified `agent_workflows/hooks/precommit_scope_gate.py::check`, and split the final sentence | Stale pre-graduation status, full `path::Symbol` citation, and technical-writing requirement 2 (`PR-002`, `PR-003`) |
| `E-03` item 1 (L49), `F-02` (L80), `V-03` (L155) | Used bare `precommit_scope_gate.check` and said "modify `src/demo.py` in `lane`" | Qualified `agent_workflows/hooks/precommit_scope_gate.py::check` and updated `E-03` item 1 to "create `src/demo.py` in `lane` (creating `src/` as needed)" | `tests/support.py::scope_drift_repo` does not pre-create `src/demo.py`; `precommit_scope_gate` lives under `agent_workflows/hooks/` (`PR-003`) |
| `## Scope check` (L120) | Stated finalize records justified out-of-scope paths in `## Workflow history` | Updated to the plan's metadata log `.aw/records/meta/<id6>.jsonl` (inspected via `aw show <id6> --history`) | Accurate post-metadata-v2 (`metadata_schema: 2`) finalize behavior (`PR-002`) |
| `## Approval and execution gate` (L168) | Omitted resolved open questions, scope fence, honesty rule, and never-push rule; unconditionally instructed `aw ipd begin` and `aw ipd finalize` | Added full house execution contract with resolved open questions, declared `scope_paths` fence (`--scope-reason`/`--scope-ack`), honesty rule, path-scoped `aw commit 25rok-hej41` / never-push rule, and conditional managed-runner vs. standalone `aw ipd begin`/`aw ipd finalize` ownership (forbidding raw `git mv`) | Required plan execution contract per `plan-review/steps/r2-executability.md` and `s7-finalize.md` (`PR-001`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguities remain. | None | None | very strong |

### Step T

1. Does the plan change a spec, a public interface (CLI option, output format, file format, configuration key), or another contract that other code or other plans rely on? **Yes** - changes `agent_workflows/check_engine.py::check_scope_drift` filtering and recovery text (consumed by `aw check`, `agent_workflows/hooks/precommit_scope_gate.py::check`, and `aw commit` advisories) and introduces `agent_workflows/ipd_lifecycle.py::scope_reasons_from_receipt` (fixing `read_scope_reasons`'s `None`-to-`"None"` coercion).
2. Does the plan touch code that guards private data, commits, worktree isolation, merges to main, or the sandbox? **Yes** - modifies commit-time scope-drift checking (`agent_workflows/check_engine.py::check_scope_drift`) and begin-receipt justification parsing (`agent_workflows/ipd_lifecycle.py`).
3. Is the plan large or cross-cutting? **No** - focused single-plan Set (`fixscopedrift`) with 4 `E-*` items across 4 declared `scope_paths`.
4. Does the plan list the files it changes (`scope_paths`, inspected with `aw show 25rok-hej41`)? **Yes** - `.aw/records/meta/25rok-hej41.jsonl` declares all 4 files (`agent_workflows/ipd_lifecycle.py`, `agent_workflows/check_engine.py`, `tests/test_check_scope_drift.py`, `CHANGELOG.md`).
5. Could a mistake in this change lose data, break existing behavior that other code depends on, or be hard to undo? **Yes** - an overly permissive justification matcher (glob/prefix matching or failing open on malformed receipt payloads) would silently weaken scope-drift enforcement across `aw check` and `precommit_scope_gate`.
- Selected tier: `standard`

AW-TIER: standard

### Step R1

- Checked: `.aw/records/plans/pending/20261210-fixscopedrift-01-25rok-hej41-honor-recorded-receipt-scope-justifications-in-check-engine.ipd.md`, `.aw/records/meta/25rok-hej41.jsonl`, `.aw/records/backlog/graduated/20261210-check-engine-01-63baw-sof73-check-engine-check-scope-drift-reports-error-even.backlog.md`, `agent_workflows/ipd_lifecycle.py` (`RECEIPT_SCHEMA_VERSION`, `record_scope_reasons`, `read_scope_reasons`, `_normalize_reconcile_rel_path`, `finalize`), `agent_workflows/check_engine.py` (`RULES["check.scope-drift"]`, `_receipt_is_live`, `check_scope_drift`), `agent_workflows/hooks/precommit_scope_gate.py` (`check`), `agent_workflows/work_cmd.py` (`run_commit`), `tests/support.py` (`scope_drift_repo`, `declare_execution_role`), `tests/test_check_scope_drift.py`, `tests/test_commit_scope_reason.py`, `tests/test_ipd_lifecycle_cli.py`, `tests/test_precommit_scope_gate_severity.py`, `tests/test_scope_exceeded.py`, `tests/test_work_gate_severity.py`, `CHANGELOG.md`, `pyproject.toml`, commit `fd983f722`, and executed plan `97kaw-naw76`.
- Verified `Mapping` is already imported in `agent_workflows/ipd_lifecycle.py:48`, no existing test pins `check_scope_drift`'s real `recovery` string, and `cli.main(["check", "plans", "--dir", str(root), "--agent"])` exits `0` cleanly on `tests/support.py::scope_drift_repo(..., scope_paths="src/demo.py", write_receipt=True)`.
- Found `PR-002` (stale "open" status for graduated backlog `63baw-sof73`; stale `## Workflow history` reference in `## Scope check`) and `PR-003` (bare `precommit_scope_gate` path and `src/demo.py` creation in `E-03` item 1); fixed in place.

### Step R2

- Checked: `aw ipd lint --phase author --agent` (clean, exit 0), `E-01`..`E-04`, `V-01`..`V-04`, `scope_paths` (4 files), `item_dependencies: none`, `## Required tests / validation`, `## Spec / documentation sync`, and `## Approval and execution gate`.
- Verified 1:1 `E-*`/`V-*` bijection (`4/4`), concrete non-tautological pasted evidence in every `V-*`, runtime reachability for every `V-*`, and baseline satisfiability of `E-03` item 1 (`aw check plans --agent` exits `0` on `scope_drift_repo`).
- Found `PR-001` (HIGH): `## Approval and execution gate` omitted resolved open questions, declared scope fence (`--scope-reason`/`--scope-ack`), honesty rule, never-push/no-bulk-staging rules, and conditional managed-runner vs. standalone `aw ipd begin`/`aw ipd finalize` ownership. Fixed in place.

### Step R3

- Checked (full form, `standard` tier):
  - Fail-closed receipt validation: `scope_reasons_from_receipt` rejects non-mapping receipts/maps, rejects non-`str` keys or values (`None`, booleans, numbers, lists, dicts), strips/rejects empty normalized keys and whitespace-only values, and returns `{}` on invalid inputs.
  - Exact-path enforcement: `check_scope_drift` matches `_normalize_reconcile_rel_path(c) in recorded_reasons` strictly by exact repo-relative path (no glob or directory-prefix widening), preserving `RULES["check.scope-drift"]` at `"error"` severity so unjustified out-of-scope edits continue to fail closed.
  - Permanent audit preservation: `ipd_lifecycle.finalize` and `finalize_precheck` remain unchanged, continuing to record permanent scope-exceeded attestation in the plan's metadata log.
  - Scope containment: `E-03` tests run in isolated temporary directories without touching live `.aw/records/`; `## Approval and execution gate` enforces path-scoped `aw commit 25rok-hej41 -- <paths>` and never-push.

### Step R4

- Checked: single-source-of-truth design (`scope_reasons_from_receipt` shared between `read_scope_reasons` and `check_scope_drift`, reusing existing `_normalize_reconcile_rel_path`, avoiding duplicate disk reads and forked parsing), anti-regression across all `read_scope_reasons` callers (`ipd_lifecycle.py:6956`, `runner_shared.py:48270,48418`) and `test_work_gate_severity.py`, `GUIDING_PRINCIPLES.md` P16 behavioral testing (zero source-inspection tests), right-sizing (`4` E-items, `4` `scope_paths`, `standard` tier), `technical-writing.md` compliance including Mermaid flowchart consistency, and `## Spec / documentation sync` (`CHANGELOG.md` entry with no em/en dashes, `docs/cli-output-contract.md` N/A verified).
- Verified `PR-003` (`E-03` item 1 creating `src/demo.py` since `scope_drift_repo` does not pre-create it) and fixed in place.

### Step S5

- Checked: `## Open questions` (`none`), `## Deferred / out of scope` (`none`), disguised prose preconditions (`IPD-Q502`, none found), and all three findings (`PR-001`..`PR-003`).
- All three findings had `Overall:Low` remediation risk and were fixed in place. Zero open questions remain; wrote `{"questions": []}` to `.aw/state/lane-submissions/run-20261210T212413Z-64832/04-25rok-hej41/attempt-1/outcomes/04-25rok-hej41.json`.

### Pass 2

- Re-read `.aw/records/plans/pending/20261210-fixscopedrift-01-25rok-hej41-honor-recorded-receipt-scope-justifications-in-check-engine.ipd.md` in full after all edits.
- Verified `PR-001`..`PR-003` are applied cleanly across `## Goal`, `E-03` item 1, `F-02`, `## Scope check`, `V-03`, and `## Approval and execution gate`; verified no structural metadata, H2 heading order, or `E-*`/`V-*` IDs changed; verified the Mermaid flowchart matches `E-01`..`E-02`; and verified `aw ipd lint --phase review-finalize --agent` passes clean (`exit: 0`, `findings: 0`).

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | R2 / Execution contract in `## Approval and execution gate` | `.aw/records/plans/pending/20261210-fixscopedrift-01-25rok-hej41-honor-recorded-receipt-scope-justifications-in-check-engine.ipd.md:163-168`; `.aw/system/workflows/plan-review/steps/r2-executability.md:59-62`; `.aw/system/workflows/plan-review/steps/s7-finalize.md:31-46` | `## Approval and execution gate` omitted resolved open questions, declared `scope_paths` fence with `--scope-reason`/`--scope-ack`, hard-MUST honesty rule, and never-push/no-bulk-staging rules, and unconditionally instructed `aw ipd begin` and `aw ipd finalize` without conditional managed-runner vs. standalone ownership or raw `git mv` prohibition. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Rewrote `## Approval and execution gate` to carry all required execution-contract elements, including conditional managed-runner vs. standalone `aw ipd begin`/`aw ipd finalize` ownership and forbidding raw `git mv`. Recommendation strength: very strong. |
| PR-002 | MEDIUM | IN-SCOPE | R1 / Check P / Stale backlog status and metadata-v2 history reference | `.aw/records/plans/pending/20261210-fixscopedrift-01-25rok-hej41-honor-recorded-receipt-scope-justifications-in-check-engine.ipd.md:12,120`; `.aw/records/backlog/graduated/20261210-check-engine-01-63baw-sof73-check-engine-check-scope-drift-reports-error-even.backlog.md:1-3`; `agent_workflows/ipd_lifecycle.py:5596` | `## Goal` called backlog `63baw-sof73` "open" although it is already `graduated`, and `## Scope check` stated finalize records justified paths in legacy `## Workflow history` instead of the metadata-v2 log `.aw/records/meta/<id6>.jsonl`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Goal` to "graduated backlog item `63baw-sof73`" with its graduated path and updated `## Scope check` to cite `.aw/records/meta/<id6>.jsonl` (inspected via `aw show <id6> --history`). Recommendation strength: very strong. |
| PR-003 | LOW | IN-SCOPE | R1 / R4 / Test fixture precision and full symbol citations | `.aw/records/plans/pending/20261210-fixscopedrift-01-25rok-hej41-honor-recorded-receipt-scope-justifications-in-check-engine.ipd.md:12,49,80,155`; `tests/support.py:850-978` (`scope_drift_repo`); `agent_workflows/hooks/precommit_scope_gate.py:31` (`check`) | `E-03` item 1 instructed "modify `src/demo.py` in `lane`" although `support.scope_drift_repo` does not pre-create `src/demo.py` on disk; `precommit_scope_gate` lacked its `agent_workflows/hooks/precommit_scope_gate.py::check` path citation; and `## Goal`'s closing sentence was 48 words. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-03` item 1 to "create `src/demo.py` in `lane` (creating `src/` as needed)", qualified `agent_workflows/hooks/precommit_scope_gate.py::check` across `## Goal`, `E-03`, `F-02`, and `V-03`, and split `## Goal`'s closing sentence. Recommendation strength: strong. |

### Verdict

- Verdict: `APPROVE WITH REVISIONS APPLIED`
- Readiness: `go-pending-approval`
- Review depth: `standard`
