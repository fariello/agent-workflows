---
subject: 90for-xub20
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/90for-xub20.jsonl; use aw show 90for-xub20; agents read .aw/AGENT_QUICKSTART.md -->

# Plan review of session cleanup, workspace filtering, sandbox access, relay shutdown and history scanning

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| Goal and diagrams | Listed five modules and disconnected repairs. | Describe the user outcomes, the cleanup branches and the sandbox components. | Make the decision to remove files visible. |
| Actions and checks | Allowed alternatives that gave different protection. | Specify per-batch evidence, final checks, path direction and two separate relay and history tests. | Remove ambiguity about which results count. |
| Findings and scope | Five file references failed and the deferred mount work lacked an owner. | Use package paths and link to the audit coordinator. | Keep evidence and follow-up traceable. |
| Validation and gate | Required aggregate success and abbreviated completion instructions. | Require observable controls, actual results and separate approval for replacement plans. | Prevent a partial fix from passing as complete. |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|

### Step P

- Checked: All sections, diagrams and terminology against the technical writing standard. Preserved the five defect assignments, five paired actions and checks, the deferred mount work, pending states and blank evidence. No editorial questions remain.

### Step T

- Checked: The original checklist, safety implications and six paths in `aw show 90for-xub20`.
1. Yes. Cleanup results, workspace selection and launch errors affect callers. Command syntax and output fields stay stable.
2. Yes. The code deletes private session files, enforces sandbox boundaries, forwards data and scans history.
3. Yes. Three task groups cover five unrelated modules and separate regression cases.
4. Yes. The original six paths covered code and new tests. The revised scope adds guidance for a newly refused launch.
5. Yes. Incorrect pruning can destroy files. A mistaken grant can expose the control directory.

AW-TIER: complex

### Step R1

- Checked: All cited source modules, related tests, metadata, the audit coordinator and the guide. Author lint was clean. Five of 26 citation checks failed because filenames omitted the package. All five defects have identifiable code paths. The combined regression module is proposed.

### Step R2

- Checked: Each execution item has a separate validation item. The new module will exercise the actual cleanup entry point, session reader, sandbox builder and launcher, socket relay and history scanner. Existing checks cover cleanup exclusions, sandbox partitions, broker decisions and scanner modes. No implementation prerequisite or source specification is declared. The new guidance has a scope entry.

### Step R3

- Checked: Batch membership, database and lock status, private metadata, canonical paths, implicit grants, permission precedence, broker policy and synthetic test data. The launch check must occur before either backend can prepare a worker. A refusal must identify the conflicting classes without printing credentials. Preserve default-deny network decisions. Masking inside a mount remains separate.

### Step R4

- Checked: Retry safety, partial failures, path normalization, launcher compatibility, bounded relay waits and writes, byte decoding, stable counts and Git errors. No schema, migration, credential, new service or user interface is required. Check live disk state immediately before removal. This narrows the race window without promising atomic deletion across processes.

Apply guiding principles 1 to 3 through direct fixes and the operator recovery guide, 4 and 5 through durable review and validation evidence, and 6 to 8 through existing helpers and isolated fixtures. Separate concerns for principle 9. Protect data and preserve retries for 10. Use behavioral controls for 11 and 16, clear decisions and wording for 12 and 13, unchanged severity reporting for 14 and conservative failure behavior for 15.

### Step R5

- Checked: Quality and test reviewers need negative and positive controls. New users need accurate previews and a safe response to launch refusal. Power users need stable counts and filtering. Architecture and engineering checks cover shared validation, socket ownership and cleanup order. The release owner needs evidence for all five defects. No graphical interaction changes.

### Step R6

- Checked: E-01 is a single cleanup safety decision. E-02 is a session filter. E-03 combines permission validation and guidance. E-04 combines two independent implementations and test environments. E-05 requires separate verification across all five surfaces. The five-item count hides that work.
- Split-Recommended: yes
- Proposed-Set: guardtools
- Orchestrator-Scope: Track the five bug fixes, the next-release gate, evidence for the audit coordinator and the existing BUG-39 handoff. Keep all implementation, guidance and combined tests in children.
- Child-Plans:
  - 01 Own E-01 for BUG-37. Separate preview and apply, keep batch results and verify database, lock, metadata, partial failure and retry behavior.
  - 02 Own E-02 for BUG-41. Test component-based workspace matches, missing history, path errors and unfiltered listings.
  - 03 Own E-03 for BUG-38. Validate protected paths in both launchers and direct plans. Test conflicting and permitted layouts. Document recovery and retain the BUG-39 carrier.
  - 04 Fix BUG-40. Give the relay one socket owner. Verify traffic, closure from either side, idle expiry, error cleanup and backpressure.
  - 05 Complete E-04 after 04. Fix BUG-42. Verify invalid patch bytes, findings, counts, limits and failures. Confirm the independent relay checks from 04.
  - 06 Own E-05 after 01 through 05. Complete the shared regression module and verify all repairs with the targeted suites, type checks and core suite.

Recovery case **split**. The recommendation is strong. Assign original actions once to children 01, 02, 03, 05 and 06 respectively. Make each child verify its own change and sequence contributions to the shared test file. The split step owns replacement, transfer and retirement. Review each replacement and obtain human approval before execution.

### Step R7

- Checked: The audit coordinator `84hic-huh62` assigns BUG-37, BUG-38 and BUG-40 through BUG-42 to child 07. It already records BUG-39 as deferred. Keep that follow-up live. On replacement, reconcile the coordinator's seventh tracking row, coverage, dependency and completion evidence with the new orchestrator. The other audit children supply no prerequisite. Their declared work does not require the added security guide path. There is no source backlog or source specification to transfer.

### Step S5

- Checked: The repository settles the technical choices. No human decision or live interaction is needed for this review. Approval to execute remains separate.

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | What makes a matched session eligible for pruning? | Require batch success and confirmed absence, then recheck activity. | Use the count, a successful exit alone or a missing database alone. | `agent_workflows/agy_clean_sessions.py::_run_agy_clean_chunks` (544) continues after errors. `agent_workflows/agy_clean_sessions.py::find_orphaned_brain_dirs` (467) can subtract predicted deletions. | yes |
| D-2 | Which path direction is forbidden? | Refuse a grant at or above a protected path. | Reject all nesting or silently remove conflicts. | `tests/test_host_sandbox_profile.py::SandboxPlanTests` (426) requires the lane and Git directory under the main worktree. `agent_workflows/runners/oc.py::_apply_execution_profile` (2521) supplies both. | yes |
| D-3 | How should the relay stop? | One readiness loop with bounded writes and deadlines. | Set both timeouts once and retain two blocking pumps. | `agent_workflows/egress_policy.py::_relay_sockets` (318, 332, 350) can wait inside a socket operation after the peer signals closure. | yes |
| D-4 | Where should the separate masking work remain visible? | Name the pending audit coordinator as carrier. | Duplicate the work in this child. | Coordinator `84hic-huh62` records the same deferral. `.aw/records/plans/README.md#Durable carrier vocabulary for obligations` (311) allows a pending plan. | yes |
| D-5 | How should the work be divided? | Give each repair its own child and retain combined checks. | Keep unrelated fixes in one action. | `.aw/system/workflows/plan-review/steps/r4-engineering.md#Executability: Right-sizing and conceptual density` requires decomposition for independent test surfaces. | yes |

### Step S6

- Checked: The added documentation path required a second pass. No action IDs or prerequisite plans changed.

### Pass 2

Rechecked the seven paths, wording, data protections, launcher order, runner arguments, tests, coverage, decomposition, lifecycle and questions. Confirmed that default import roots enter the access list and that the existing valid layout has the reverse containment direction. Included the implicit Bubblewrap device mount and the exact-match fallback on a history path error. No further change to scope or dependencies is needed.

AW-REVIEW: DONE

### Step S7

- Checked: Eight findings have bounded corrections. The remaining finding requires a split. No open or deferred review finding needs escalation. The original BUG-39 deferral retains its owner. All implementation work remains pending.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | BLOCKER | IN-SCOPE | Cleanup safety | `agent_workflows/agy_clean_sessions.py::run_from_args` (912, 932), `agent_workflows/agy_clean_sessions.py::_prune_brain_dirs` (582) | Either proposed signal alone can authorize deleting a failed session's files or pruning while a database remains. | C:Medium, U:Low, S:Medium, F:Medium, Overall:Medium | FIXED | Require successful batch membership for matched IDs and recheck disk and lock status. Cover partial failures, metadata, actual removals, previews and retries. |
| PR-002 | BLOCKER | IN-SCOPE | Sandbox access | `agent_workflows/host_sandbox_profile.py::build_sandbox_plan` (2084), `agent_workflows/host_sandbox_profile.py::enter_sandbox` (2142, 2172) | An undefined exception permits silent conflict removal. Builder-only checks miss direct plans and device grants. | C:Medium, U:Medium, S:Medium, F:Medium, Overall:Medium | FIXED | Preserve all protected inputs. Validate canonical grants before either launcher. Check valid nested lanes and document refusal and recovery. |
| PR-003 | HIGH | IN-SCOPE | Relay shutdown | `agent_workflows/egress_policy.py::_relay_sockets` (318, 332, 350) | A fixed timeout alone cannot wake a blocked peer. A close-only test can pass without forwarding data. | C:Medium, U:Low, S:Low, F:Medium, Overall:Medium | FIXED | Bound reads and writes. Verify traffic, both closure directions, idle expiry, errors and backpressure. |
| PR-004 | HIGH | UNDER-SCOPE | History scan | `agent_workflows/leak_sanitizer.py::scan_history_counted` (904, 910) | A crash-only test can pass if the scanner skips a matching line or loses commit attribution. | C:Low, U:Low, S:Low, F:Low, Overall:Low | FIXED | Require a synthetic match beside an invalid byte, correct commit and path, counts, filters and Git error propagation. |
| PR-005 | MEDIUM | UNDER-SCOPE | Workspace filter | `agent_workflows/agy_sessions.py::get_sessions` (192) | The sibling example leaves absent and unresolved workspaces and unfiltered output unchecked. | C:Low, U:Low, S:Low, F:Low, Overall:Low | FIXED | Test exact result sets with resolved, missing and unfiltered inputs. Preserve the error fallback. |
| PR-006 | MEDIUM | UNDER-SCOPE | Deferred work | `.aw/records/plans/pending/20261231-bugaudit2-07-90for-xub20-fix-destructive-agy-cleanup-landlock-ancestor-overlap-relay.ipd.md#Deferred / out of scope (with reason)` (117) | The existing Bubblewrap deferral lacked a durable carrier. | C:Low, U:Low, S:Low, F:Low, Overall:Low | FIXED | Link the pending audit coordinator and retain refusal until masking is proven. |
| PR-007 | LOW | IN-SCOPE | Traceability | `.aw/records/plans/pending/20261231-bugaudit2-07-90for-xub20-fix-destructive-agy-cleanup-landlock-ancestor-overlap-relay.ipd.md#Findings` (97) | All five source references in the findings table omitted the package directory. | C:Low, U:Low, S:Low, F:Low, Overall:Low | FIXED | Use repository-relative symbol anchors. |
| PR-008 | MEDIUM | UNDER-SCOPE | Verification and gate | `.aw/records/plans/README.md#Execution contract in every plan's gate` (523), `.aw/records/plans/pending/20261231-bugaudit2-07-90for-xub20-fix-destructive-agy-cleanup-landlock-ancestor-overlap-relay.ipd.md#Required tests / validation` (125) | Aggregate output omitted existing suites, core checks and explicit scope reconciliation. | C:Low, U:Low, S:Low, F:Low, Overall:Low | FIXED | Require behavioral results, type and core checks, actual output, approval and scoped finalization. |
| PR-009 | HIGH | IN-SCOPE | Decomposition | `.aw/records/plans/pending/20261231-bugaudit2-07-90for-xub20-fix-destructive-agy-cleanup-landlock-ancestor-overlap-relay.ipd.md#Detailed Implementation Checklist (TODO)` (77, 85) | The relay and history scanner require independent repairs. One regression action combines five test surfaces. | C:Medium, U:Low, S:Low, F:Medium, Overall:Medium | REPLAN | Strong recommendation to split into the six children in Step R6. Preserve the next-release gate. |


## Round 2

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| Goal, Proposed changes, Approval and execution gate | Carried Round 1's "Do not execute this combined plan / Split the work before execution" directives. | Make the 6-item, 7-path plan directly executable after human approval (`aw ipd set approved 90for-xub20 --by-human`) with path-scoped commits (`aw commit 90for-xub20 -- <paths>`). | Unbundling `E-04` into `E-04` and `E-05` makes bounded in-place repair sufficient under R6. |
| E-01 | Did not explicitly state running `_run_agy_clean_chunks` before post-clean `find_orphaned_brain_dirs`, fail-closed `OSError` inspection of `conversations/`, or guarding `removed`/`reclaimed` on actual removal. | State post-clean `find_orphaned_brain_dirs`, fail-closed `OSError` handling in `find_orphaned_brain_dirs` and `_prune_brain_dirs`, and incrementing `removed`/`reclaimed` only on actual directory removal. | Prevent over-counting vanished dirs and silent failure on unreadable `conversations/`. |
| E-03 | Stated "Remove the precedence rules that hide exact conflicts" without distinguishing `inaccessible` stripping from `readonly`-vs-`writable` deduplication, and did not name `enter_sandbox` for implicit `/dev`. | Keep `readonly` deduplication against `writable`, remove `inaccessible` stripping, validate canonical grants in `SandboxPlan.validate`, and check implicit Bubblewrap `/dev` in `enter_sandbox` before launcher creation. | Prevent false conflicts when a writable lane also appears in read-only roots while catching every `inaccessible` overlap. |
| E-04, E-05, E-06 and V-04, V-05, V-06 | Bundled `BUG-40` (egress relay) and `BUG-42` (history UTF-8 decode) inside one E-04/V-04 pair. | Split into `E-04`/`V-04` (`BUG-40` `_relay_sockets`), `E-05`/`V-05` (`BUG-42` `scan_history_counted`), and `E-06`/`V-06` (regression tests + combined checks). | Give each of the five bugs its own dedicated action and validation item. |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|

### Step P

- Checked: Full plan body, Mermaid diagrams, citations, and all six `E-*`/`V-*` pairs against `.aw/system/workflows/technical-writing/technical-writing.md` (including requirement 12). Preserved front matter, H2 order, pending states, blank receipts/evidence, and the `BUG-39` deferred carrier. No unresolved editorial ambiguity remains.

### Step T

- Checked: Plan body, `aw show 90for-xub20 --history`, and declared `scope_paths` (7 work paths).
1. Yes. Changes `aw agy clean-sessions` pruning semantics, `agy_sessions` workspace filtering, hardened sandbox refusal behavior, and `docs/security.md#Limitations`.
2. Yes. Touches `agent_workflows/host_sandbox_profile.py`, `agent_workflows/egress_policy.py`, and `agent_workflows/leak_sanitizer.py`, plus session deletion in `agent_workflows/agy_clean_sessions.py`.
3. Yes. Five modules across three task groups, though two fixes are 2-5 lines each and total work paths stay at 7.
4. Yes. `scope_paths` declares all 7 work paths (`agent_workflows/agy_clean_sessions.py`, `agent_workflows/agy_sessions.py`, `agent_workflows/host_sandbox_profile.py`, `agent_workflows/egress_policy.py`, `agent_workflows/leak_sanitizer.py`, `docs/security.md`, `tests/test_sandbox_and_utility_bugs_bugaudit2.py`).
5. Yes. A mistake could delete active session files, expose protected directories under Landlock/Bubblewrap, hang relay cleanup, or miss secret leaks in Git history.

AW-TIER: complex

### Step R1

- Checked: Ran `aw check citations` (0 unresolved) and statically verified every cited symbol and caller: `agent_workflows/agy_clean_sessions.py::_run_agy_clean_chunks` (L544, sole caller at L932), `_prune_brain_dirs` (L576), `find_orphaned_brain_dirs` (L443), `run_from_args` (L783); `agent_workflows/agy_sessions.py::get_sessions` (L77, filter at L192); `agent_workflows/host_sandbox_profile.py::_default_toolchain_roots` (L1936), `SandboxPlan` (L1981), `SandboxPlan.validate` (L2002), `build_sandbox_plan` (L2028), `_readonly_rule_paths` (L2107), `enter_sandbox` (L2119); `agent_workflows/egress_policy.py::_relay_sockets` (L309, sole caller at L593); `agent_workflows/leak_sanitizer.py::scan_history_counted` (L893); `docs/security.md#Limitations` (L78); and `tests/test_host_sandbox_profile.py::SandboxPlanTests` (L425). Found bounded precision gaps recorded as PR-201..PR-203.

### Step R2

- Checked: E/V 1:1 bijection (`E-01`..`E-06` to `V-01`..`V-06`), `highest_e_allocated` synced via `aw ipd sync`, `scope_paths` (7 work paths), `item_dependencies` (`none`), `blocks_release: next`, durable carrier `Carrier: 84hic-huh62` on deferred `BUG-39`, execution contract in gate, runtime-demonstration reachability, and `aw ipd lint --phase review-finalize --agent` (exit 0, conforming, 0 errors, 0 warnings, 1 info advisory `IPD-Z603` at 6 E-items).

### Step R3

- Checked: Fail-closed `conversations/` inspection and pre-delete lock recheck in `agy_clean_sessions.py`, canonical path-component containment (`Path.is_relative_to`) in `agy_sessions.py`, fail-closed canonical ancestor/equality refusal across `writable`, `readonly`, `device_roots`, and Bubblewrap's implicit `/dev` in `host_sandbox_profile.py` (with `docs/security.md#Limitations` recovery guidance without weakening isolation), default-deny egress broker preservation in `egress_policy.py`, and fail-closed `check=True` + UTF-8 replacement decoding in `leak_sanitizer.py`.

### Step R4

- Checked: Atomicity/ordering of cleanup vs. orphan pruning, exact `removed`/`reclaimed` accounting, `readonly`-vs-`writable` deduplication vs. `inaccessible` conflict preservation, single-owner `selectors.DefaultSelector` relay with bounded buffers and backpressure, `scan_history_counted` byte decoding, and `docs/security.md#Limitations` sync. Right-sizing check: after unbundling `E-04` into `E-04` (`BUG-40`) and `E-05` (`BUG-42`), the plan has **6 E-items and 7 work paths** (at the 6-item scrutiny mark, below the 8-item / 9-path thresholds), with two 2-to-5-line fixes and zero cross-plan file overlap.

### Step R5

- Checked: Evaluated through all eight personas (QA/QC, Testing and regression, UI/UX, Architect, Software engineer, Power user, Novice, Stakeholder). Each of the five bugs now has its own `E-*`/`V-*` pair with explicit negative and positive behavioral controls; operator recovery for sandbox grant refusal is documented in `docs/security.md#Limitations`; release stakeholder retains `blocks_release: next` and `BUG-39` visibility.

### Step R6

- Checked: Compared (A) keeping the submitted 5-item plan (bundled `BUG-40` and `BUG-42` inside `E-04` and carried Round 1's "Do not execute" text), (B) unbundling `E-04` in place into **6 focused `E-*` items across 7 work paths** (`E-01` BUG-37, `E-02` BUG-41 [5 lines], `E-03` BUG-38 + doc, `E-04` BUG-40, `E-05` BUG-42 [2 lines], `E-06` regression tests + combined validation), (C1) Round 1's 6-child split `guardtools` (over-fragmented into 7 plans including standalone plans for a 5-line fix, a 2-line fix, and a test-only child), and (C2) an optional 2-child split (`agy` session tools vs. sandbox/egress/leak security utilities).
- Split-Recommended: no
- Bounded in-place repair (Option B: 6 focused E-items across 7 work paths, zero cross-plan file overlap, exit-0 lint with info-only `IPD-Z603` advisory) keeps the plan sound, clear, and executable by a modest executor without inventing a multi-plan split.
- Nonblocking preference note: if a maintainer prefers separating session utilities (`BUG-37`, `BUG-41`) from security/network utilities (`BUG-38`, `BUG-40`, `BUG-42`), a 2-child split would isolate `host_sandbox_profile.py`/`egress_policy.py` review from `agy` cleanup at the cost of one extra orchestrator and review cycle; Option B remains fully sound and executable as written.

### Step R7

- Checked: Cross-checked audit coordinator `84hic-huh62` (Order 00, `reviewed`, assigns `BUG-37`, `BUG-38`, `BUG-40`..`BUG-42` to `90for-xub20` in `E-07`/`V-07`). Zero declared file overlap with any sibling child plan in `bugaudit2`. Noted that `90for-xub20` names `Carrier: 84hic-huh62` for deferred `BUG-39` while `84hic-huh62` currently names `Carrier: 90for-xub20`; this passes `90for-xub20`'s finalize gate while `84hic-huh62` remains pending, and as `84hic-huh62` already records, a dedicated live backlog item must be filed for `BUG-39` before `84hic-huh62` retires.

### Step S5

- Checked: No open human decisions, no disguised prose preconditions (`IPD-Q502`), and no `attended: required` live interaction needed. All three findings (PR-201..PR-203) were fixed in place. Recorded one reversible evidence-based decision (`D-1`).

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | Should `90for-xub20` be repaired in place or split into child plans? | Unbundle `E-04` in place into 6 focused E-items (`E-01`..`E-06`) across 7 work paths and clear for human approval (`Split-Recommended: no`). | Keep Round 1's 6-child split `guardtools` (separate plans for 2-line and 5-line fixes plus test-only child); split into 2 children. | `.aw/system/workflows/plan-review/steps/r6-decomposition.md#Shared grouping rule` ("Keep a sound plan executable when bounded in-place edits suffice, including splitting or merging `E-*` items"). | yes |

### Step S6

- Checked: Adding `E-06`/`V-06` and updating Goal/Gate triggered a second pass per `steps/s6-rereview.md`.

### Pass 2

Rechecked all six `E-*`/`V-*` items, `highest_e_allocated` (`06` via `aw ipd sync`), citations, technical writing standard compliance, security invariants, execution contract, and `aw ipd lint --phase review-finalize --agent`. Confirmed zero stale Round-1 "Do not execute / split" directives remain and no new finding, scope change, or open question arose.

AW-REVIEW: DONE

### Step S7

- Checked: PR-201, PR-202, and PR-203 are all `FIXED` in place; zero `OPEN`, `DEFERRED`, or `REPLAN` findings remain. Verified `aw ipd lint --phase review-finalize --agent` (exit 0, 0 errors, 0 warnings, 1 info advisory `IPD-Z603`) and `aw check citations` (0 unresolved) pass cleanly before recording the Round 2 gate review event (`APPROVE WITH REVISIONS APPLIED`, `go-pending-approval`, `complex`) and transitioning status to `reviewed`.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-201 | HIGH | IN-SCOPE | R4/R6 Right-sizing and stale rejection directives | `.aw/records/plans/pending/20261231-bugaudit2-07-90for-xub20-fix-destructive-agy-cleanup-landlock-ancestor-overlap-relay.ipd.md#Detailed Implementation Checklist (TODO)` (77, 85) | `E-04` bundled unrelated `BUG-40` (`egress_policy.py`) and `BUG-42` (`leak_sanitizer.py`), and Goal/Gate carried Round 1's "Do not execute / split" text for an over-fragmented 6-child split (`guardtools`) despite the plan fitting cleanly in 6 focused E-items and 7 work paths. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Split `E-04`/`V-04` in place into `E-04`/`V-04` (`BUG-40`), `E-05`/`V-05` (`BUG-42`), and `E-06`/`V-06` (regression tests + combined checks), synced `highest_e_allocated` to `06`, and restored an executable Gate contract awaiting human approval (`Split-Recommended: no`). |
| PR-202 | MEDIUM | UNDER-SCOPE | Cleanup accounting and fail-closed DB inspection | `agent_workflows/agy_clean_sessions.py::_prune_brain_dirs` (590-593), `agent_workflows/agy_clean_sessions.py::find_orphaned_brain_dirs` (462-467), `agent_workflows/agy_clean_sessions.py::run_from_args` (912-941) | `_prune_brain_dirs` currently increments `removed`/`reclaimed` even when `item.path.is_dir()` is false, and `find_orphaned_brain_dirs` lacked explicit `OSError` fail-closed handling when scanning `conversations/`. | C:Low; U:Low; S:Low; F:Medium; Overall:Medium | FIXED | Updated E-01 to require post-clean `find_orphaned_brain_dirs` ordering, fail-closed `OSError` handling in both `find_orphaned_brain_dirs` and `_prune_brain_dirs`, and incrementing `removed`/`reclaimed` only on actual removal. |
| PR-203 | MEDIUM | IN-SCOPE | Sandbox readonly deduplication vs inaccessible conflict preservation | `agent_workflows/host_sandbox_profile.py::build_sandbox_plan` (2084-2091), `agent_workflows/host_sandbox_profile.py::enter_sandbox` (2142-2174) | E-03's "Remove the precedence rules that hide exact conflicts" was ambiguous about `readonly`-vs-`writable` deduplication and did not name `enter_sandbox` as the location checking Bubblewrap's implicit `/dev` mount. | C:Low; U:Low; S:Medium; F:Low; Overall:Medium | FIXED | Clarified E-03 to keep `readonly`-vs-`writable` deduplication while removing `inaccessible` stripping, validating canonical grants in `SandboxPlan.validate`, and checking Bubblewrap's implicit `/dev` mount in `enter_sandbox` before launcher creation. |
