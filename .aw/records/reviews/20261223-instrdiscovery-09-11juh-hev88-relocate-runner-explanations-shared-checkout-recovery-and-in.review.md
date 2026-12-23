---
subject: 11juh-hev88
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/11juh-hev88.jsonl; use `aw show 11juh-hev88`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 11juh-hev88

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal` and Mermaid diagram | Omitted `tests/test_orchestrator_retirement.py` from synced test list and diagram node D | Added `tests/test_orchestrator_retirement.py` and aligned diagram node D with updated coverage, retirement, and W4/W5 walk-test suites | Matches normative text (`technical-writing.md` requirement 12(d)-(e); `PR-002`, `PR-004`) |
| `E-01` (1)-(3) | Single 80-to-100-word run-on steps; omitted exact terminal-child retirement phrases (`WHAT THE RUNNER DOES FOR YOU`, `WHAT RETIREMENT DELIBERATELY REFUSES`, `executed`/`superseded`/`not-executed`), `aw integration-lock --status`, and target-neutral / zero-dash constraints | Split into concise bullets; preserved exact terminal-child retirement and coverage-gate clauses in `exec-set.md`, complete raw-commit recovery and lock protocol in `ipd-lifecycle.md`, and zero AW-only tokens / zero em-en dashes | Prevents breaking `test_orchestrator_retirement.py` and `test_agents_block_target_neutral.py` (`PR-002`, `PR-003`, `PR-004`) |
| `E-02` (1)-(3) | Single 125-word run-on step; omitted `legacy` layout byte verification | Split into (a)/(b) bullets; noted identical 10,288 baseline bytes across `aw` and `legacy` layouts and required >= 8,500-byte reduction in both layouts | Clarifies both-layout measurement and improves readability (`PR-003`, `PR-004`) |
| `E-03` (1)-(4) and `V-01`..`V-03` | Omitted `tests/test_orchestrator_retirement.py`, `tests/test_agents_block_target_neutral.py`, `tests/test_records_readme_pointers.py`, `aw doctor --json`, `legacy` byte counts in `V-02`, behavioral-test rule, and `0 unlisted slow tests` | Added `tests/test_orchestrator_retirement.py` update (relocating remaining runner-subsection assertions to installed `exec-set/exec-set.md`), added all affected test suites, `aw doctor --json`, `legacy` bytes in `V-02`, behavioral-only test conformance, and `0 unlisted slow tests` | Closes blocking test regression and verification gaps (`PR-002`, `PR-003`) |
| `## Findings` (`F-01`..`F-03`) and `## Project conventions discovered (Step 0)` | `F-02` omitted method name; omitted `F-03` for `test_orchestrator_retirement.py` and `DECISIONS.md` D138 / `GUIDING_PRINCIPLES.md` anchors | Normalized `F-02` to `Class.method`, added `F-03` for `RetirementDocumentationMatchesCodeTests`, verified `aw` and `legacy` byte counts in `F-01`, and added `DECISIONS.md` D138 and `GUIDING_PRINCIPLES.md#16. Test outcomes and behavior, never code structure or text` citations | Documents all regression guards and exact anchors (`PR-002`, `PR-004`) |
| `## Approval and execution gate` | Omitted open-questions status, scope fence, pasted-output honesty rule, and never-push rule; unconditionally instructed executor to run `aw ipd finalize 11juh-hev88` | Added complete five-element execution contract listing all eight `scope_paths` (including `tests/test_orchestrator_retirement.py`), 2026-09-01 justification wording, hard-MUST pasted-output rule, path-scoped `aw commit`/never-push, and conditional runner/executor `aw ipd finalize` ownership | Conforms gate to `.aw/records/plans/README.md` and `steps/s7-finalize.md` (`PR-001`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step T

- Checked: `aw show 11juh-hev88 --format json`, `.aw/records/plans/pending/20261221-instrdiscovery-09-11juh-hev88-relocate-runner-explanations-shared-checkout-recovery-and-in.ipd.md` (3 `E-*` items, 3 task groups, 8 `scope_paths` after adding `tests/test_orchestrator_retirement.py`, no `.spec.md` edits), and Set `instrdiscovery` siblings (`86jey-zop17`, `44zaw-pav94`, `97zud-mew53`).

1. Yes: modifies `agent_workflows/engine.py::agents_pointer_prose`, regenerates `AGENTS.md` and `.aw/system/managed-sections.json`, and updates `.aw/system/workflows/exec-set/exec-set.md` and `.aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md` shipped to every target repository and relied upon by Orders 10-12.
2. No: does not modify any guarded security, commit, worktree-isolation, or sandbox module.
3. No: bounded to 3 `E-*` items across 3 task groups and 8 cohesive `scope_paths` covering one rule family.
4. Yes: `scope_paths` explicitly lists `agent_workflows/engine.py`, `AGENTS.md`, `.aw/system/managed-sections.json`, `.aw/system/workflows/exec-set/exec-set.md`, `.aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md`, `tests/test_authoring_coverage_guidance.py`, `tests/test_orchestrator_retirement.py`, and `tests/test_walktest_offline.py`.
5. Yes: removing shared-checkout protections, `aw commit` / `aw integration-lock` rules, or terminal-child retirement guidance without preserving them cleanly would weaken concurrency safety or break existing contract tests (`test_authoring_coverage_guidance.py` and `test_orchestrator_retirement.py`).

Assigned tier: `standard`.

### Step R1

- Checked: `aw check citations .aw/records/plans/pending/20261221-instrdiscovery-09-11juh-hev88-relocate-runner-explanations-shared-checkout-recovery-and-in.ipd.md` (0 unresolved across 26 checked pre-edit; re-checked post-edit), `agent_workflows/engine.py::agents_pointer_prose` (measured 10,288 bytes across the three subsections in both `aw` and `legacy` layouts: 5,936 + 1,878 + 2,474), `.aw/system/workflows/exec-set/exec-set.md`, `.aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md`, `tests/test_authoring_coverage_guidance.py::AgentsPointerProseGuidanceTests.test_agents_pointer_prose_contains_coverage_guidance`, `tests/test_orchestrator_retirement.py::RetirementDocumentationMatchesCodeTests`, `tests/test_agents_block_target_neutral.py`, `tests/test_records_readme_pointers.py`, `DECISIONS.md` D138, `GUIDING_PRINCIPLES.md`, and Set `instrdiscovery` siblings (`57wej-riz80`, `86jey-zop17`, `44zaw-pav94`, `97zud-mew53`).
- Caught missing `tests/test_orchestrator_retirement.py` update and `scope_paths` entry (`PR-002`).

### Step R2

- Checked: `E-01`..`E-03` to `V-01`..`V-03` 1:1 bijection, `scope_paths` (8 files, within `IPD-Z603` 8-path guidance; serialized after `86jey-zop17` and before `44zaw-pav94`), `item_dependencies: executed:86jey-zop17`, `from_backlog: 40web-nos22`, `blocks_release: next`, `priority: high`, `work_kind: bug`, `aw ipd lint --phase author --agent` (clean, exit 0, 0 findings), `IPD-Q502` (no disguised human preconditions; no `attended: required` needed), durable carrier in `## Deferred / out of scope (with reason)` (`44zaw-pav94` resolves to pending plan), and `## Approval and execution gate` execution contract.
- Repaired missing execution-contract items and unconditional `aw ipd finalize` (`PR-001`), missing `tests/test_orchestrator_retirement.py` scope and test relocation (`PR-002`), and verification suite / both-layout coverage (`PR-003`).

### Step R3

- Checked: full security and privacy rubric over relocated shared-checkout isolation (`aw commit`, preserving unrelated edits, stopping on concurrent edits to the same file) and `aw integration-lock` manual-merge safety, plus target-neutrality (zero AW-only tokens leaked into `exec-set.md` or `ipd-lifecycle.md`).
- Confirmed every concurrency, commit, and integration-lock protection remains immediately visible in `AGENTS.md` and complete at its shipped destination (`PR-003`).

### Step R4

- Checked: correctness and data integrity (exact terminal-child retirement wording per spec `95mon-hep29` R-2/R-11 preserved in `exec-set.md`, zero em/en dashes, `python3 -m tools.regen_agents_block --check` lockstep regeneration), architecture and KISS (reusing existing shipped workflows, zero new files or dependencies per `DECISIONS.md` D138), anti-regression and domain invariants (completing migration of `test_authoring_coverage_guidance.py` and `test_orchestrator_retirement.py` begun by Order 08 `86jey-zop17`), testing and verification (behavioral `@pytest.mark.core` assertions `< 2.0 s` with `0 unlisted slow tests`, plus `test_agents_block_target_neutral.py`, `test_records_readme_pointers.py`, and `aw doctor --json`), right-sizing (3 focused E-items, 8 cohesive scope paths), Mermaid diagram alignment (`technical-writing.md` requirement 12), cross-plan consistency across Set `instrdiscovery`, and `## Spec / documentation sync` (accurate and verified).

### Step S5

- Checked: `## Open questions` (none pre-existing), `IPD-Q502` disguised preconditions (none), gating findings (`PR-001`..`PR-004` all have Low remediation risk and are `FIXED` in place; zero unfixed `HIGH` or `BLOCKER` findings remain), and one reversible evidence-based scope/test decision (`D-1`) recorded below.

### Pass 2

- Re-checked after `aw ipd scope add 11juh-hev88 tests/test_orchestrator_retirement.py` (`scope_paths` updated from 7 to 8 entries per `steps/s6-rereview.md`): verified `R1` citations (`aw check citations` 0 unresolved across plan and review record), `R2` executability (`aw ipd lint --phase review-finalize` clean, 8 `scope_paths` match the execution gate fence verbatim, clean sequencing between `86jey-zop17` and `44zaw-pav94`), `R4` regression coverage, and `S5` open questions (none). No new findings introduced; no further pass needed (`AW-REVIEW: DONE`).

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | R2 / S7 execution contract | `.aw/records/plans/pending/20261221-instrdiscovery-09-11juh-hev88-relocate-runner-explanations-shared-checkout-recovery-and-in.ipd.md#Approval and execution gate` | Gate omitted four mandatory execution-contract items (open-questions status, scope fence with justification-at-finalize wording, pasted-output honesty rule, and isolated-worktree path-scoped commit/never-push) and unconditionally directed the executor to run `aw ipd finalize 11juh-hev88` instead of specifying conditional runner/executor ownership. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added the complete five-element execution contract to `## Approval and execution gate` listing all eight `scope_paths`, 2026-09-01 justification wording, hard-MUST pasted-output rule, path-scoped `aw commit`/never-push, and conditional runner/executor `aw ipd finalize` ownership (recommendation strength: very strong). |
| PR-002 | HIGH | UNDER-SCOPE | R1 / R2 / R4 missing `test_orchestrator_retirement.py` update and `scope_paths` entry | `tests/test_orchestrator_retirement.py::RetirementDocumentationMatchesCodeTests.test_agents_pointer_prose_documents_terminal_child_retirement_for_both_layouts`; `tests/test_orchestrator_retirement.py::RetirementDocumentationMatchesCodeTests.test_fresh_install_writes_terminal_child_retirement_guidance`; `.aw/records/plans/pending/20261221-instrdiscovery-09-11juh-hev88-relocate-runner-explanations-shared-checkout-recovery-and-in.ipd.md` `E-01`, `E-03` | `RetirementDocumentationMatchesCodeTests` pins `"WHAT THE RUNNER DOES FOR YOU"`, `"WHAT RETIREMENT DELIBERATELY REFUSES"`, and three terminal-child retirement phrases inside `The runners own ordering, isolation, and orchestrators`, so relocating that subsection to `exec-set.md` without updating `tests/test_orchestrator_retirement.py` would fail bare `pytest`; the file was absent from `scope_paths`, `E-03`, and `V-03`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `tests/test_orchestrator_retirement.py` via `aw ipd scope add`, required preserving exact terminal-child retirement wording in `exec-set.md` (`E-01`), added step `E-03` (2) updating the remaining runner-subsection assertions to verify installed `exec-set/exec-set.md`, updated `F-03`, `Required tests`, `V-03`, and the gate fence, and re-verified in Pass 2 (recommendation strength: very strong). |
| PR-003 | MEDIUM | IN-SCOPE | R1 / R2 / R4 verification, `legacy` bytes, and target-neutrality | `.aw/records/plans/pending/20261221-instrdiscovery-09-11juh-hev88-relocate-runner-explanations-shared-checkout-recovery-and-in.ipd.md` `E-01`, `E-02`, `E-03`, `V-01`..`V-03` | `E-01` and `V-01` did not enforce target-neutrality and zero em/en dashes on `exec-set.md` and `ipd-lifecycle.md`; `V-02` omitted `legacy`-layout byte counts (10,288 baseline bytes in both layouts); `E-03` and `V-03` omitted `tests/test_agents_block_target_neutral.py`, `tests/test_records_readme_pointers.py`, `aw doctor --json` (`doctor.dangling-doc-reference`), and `0 unlisted slow tests` (`< 2.0 s`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added target-neutral / zero-dash checks in `E-01` and `V-01`, added `legacy`-layout byte checks in `E-02` and `V-02`, and added `test_agents_block_target_neutral.py`, `test_records_readme_pointers.py`, `aw doctor --json`, behavioral-only test conformance, and `0 unlisted slow tests` in `E-03` and `V-03` (recommendation strength: strong). |
| PR-004 | LOW | IN-SCOPE | Check P technical writing and citations | `.aw/records/plans/pending/20261221-instrdiscovery-09-11juh-hev88-relocate-runner-explanations-shared-checkout-recovery-and-in.ipd.md` `## Goal`, `E-01`, `E-02`, `F-02`, `## Project conventions discovered (Step 0)` | `E-01` and `E-02` contained 80-to-125-word run-on steps; `## Goal` diagram omitted `tests/test_orchestrator_retirement.py`; `F-02` omitted method name on `AgentsPointerProseGuidanceTests`; `Project conventions` omitted `DECISIONS.md` D138 and `GUIDING_PRINCIPLES.md#16. Test outcomes and behavior, never code structure or text`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Broke run-on steps into concise bullets, aligned diagram node D, normalized `F-02` to `Class.method`, expanded W4/W5 descriptions in `E-03`, and added `DECISIONS.md` D138 and `GUIDING_PRINCIPLES.md#16. Test outcomes and behavior, never code structure or text` anchors (recommendation strength: strong). |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | Should `11juh-hev88` expand `scope_paths` to update `tests/test_orchestrator_retirement.py` for the relocated runner-subsection assertions? | Yes: add `tests/test_orchestrator_retirement.py` to `scope_paths` (8 paths total) and move the two runner-subsection retirement assertions (`WHAT THE RUNNER DOES FOR YOU`, `WHAT RETIREMENT DELIBERATELY REFUSES`) to verify installed `exec-set/exec-set.md` across both layouts while asserting `agents_pointer_prose` routes there cleanly. | Leave `test_orchestrator_retirement.py` untouched (fails bare `pytest` immediately when `E-02` shortens `agents_pointer_prose`) or keep the full 5.9 KiB runner subsection in `AGENTS.md` (violates the 8 KiB target). | `tests/test_orchestrator_retirement.py::RetirementDocumentationMatchesCodeTests`, `86jey-zop17` `D-1`, `.aw/records/backlog/graduated/20261213-instrdiscovery-01-40web-nos22-prevent-aw-instructions-from-crowding-out-project.backlog.md#R6. Keep every implementation plan small` | yes |
