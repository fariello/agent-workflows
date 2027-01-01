---
subject: 99caw-gin82
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/99caw-gin82.jsonl; use aw show 99caw-gin82; agents read .aw/AGENT_QUICKSTART.md -->

# Review of plan startup, finalization, questions, evidence and synchronization

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| Goal and diagrams | Five function names and an unconditional restore. | Describe the user outcomes, shared checks and recovery branches. | Distinguish confirmed failure from a committed update. |
| Actions and validation | Several happy paths and one failed append. | Separate control cases, refusals, actual outputs and persistent effects. | Prove which check changed the result. |
| Findings and gate | Five abbreviated file references and an incomplete scope rule. | Use full anchors and explain finalization and scope reconciliation. | Make evidence and ownership verifiable. |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|

No unresolved wording questions remain.

### Step P

- Checked: The goal, diagrams, five action and validation pairs, defect table, scope, specification references and execution rules. Preserved identifiers, pending states and the original release obligation.

### Step T

- Checked: The proposed behavior, five declared files, three groups and five actions.
1. Yes. The changes affect which starts, completions, questions and receipts the commands accept.
2. Yes. The completion check assigns Git changes to the correct plan.
3. Yes. Four production modules cover independent operations and failure modes.
4. Yes. The original scope names four modules and a proposed regression file. It declares no specification changes.
5. Yes. A mistaken restore can lose changes and a broad exemption can hide missing work or unsafe evidence.

AW-TIER: complex

### Step R1

- Checked: The tracked plan, metadata, coordinator, four implementation modules, shared checks and six existing test modules. Author lint returned zero findings. The initial citation check could not resolve five of 25 references. Each symbol exists under the package directory. The new test file is an intended deliverable.

### Step R2

- Checked: Each action has one matching validation item. The plan declares no prerequisites. The reusable check follows lint and precedes prerequisite satisfaction. The legacy completion case needs empty scope in the receipt. The status commands share the question checker. The two receipt scans precede command extraction. A new action makes synchronization update the highest assigned number. Assigning an ID alone does not exercise that update.

### Step R3

- Checked: Trust boundaries for dependency errors, cross-plan commits, embedded paths and recovery writes. Keep verification of declared files and commit ancestry. Parse evidence as data. Check actual file operands even when a pattern is allowed. Preserve concurrent edits and the authoritative log. No credentials, external services, new permissions or user interface controls are needed.

### Step R4

- Checked: The default severity in `agent_workflows/artifact_core.py::Drift` (1708), the blocked dependency in `agent_workflows/check_engine.py::_evaluate_ipd_dependencies_impl` (11747), the foreign commit refusal in `tests/test_run_commit_contents.py::TestRunCommitContents.test_05_foreign_only_trailered_commits_fail_closed` (296), and the precedence test in `tests/test_open_questions_gates.py::test_resolved_v2_supersedes_legacy_blocking_block` (982). The evidence check at `agent_workflows/ipd_schema.py::execution_receipt_error` (2846) needs safe input and a concrete reference. The log commits at replacement. A later repair warning preserves that commit. Reuse the existing atomic writer and test observable outputs, failure, retry and compatibility. No migration, new syntax or specification change is needed. Passing the count check leaves independent delivery and verification concerns in E-01 and E-05.

### Step R5

- Checked: Quality assurance needs distinct positive and negative controls. Regression testers need real history and a failed real append after a successful preview. Interface users need actionable errors. Architects need one question checker and one recovery path. Implementers need reachable fixtures. Script authors need stable exit codes. New users need the correction command. Release owners need evidence for each defect before the next release.

### Step R6

- Checked: E-01 combines two independent gate changes. E-05 joins five unrelated test setups. Each defect can be implemented and validated separately.
- Split-Recommended: yes
- Proposed-Set: ipdguard26
- Orchestrator-Scope: Map all five defects and the original execution and validation pairs to the children. Preserve the next-release gate and confirm combined verification through the final child. Retarget the audit coordinator and the dependency plan's reference to the reusable start fix.
- Child-Plans:
  - 01. Fix reusable start severity handling (BUG-02, first part of E-01 and V-01). Test refusals before receipt creation, warnings, source stability and prerequisite satisfaction.
  - 02. After 01, fix commit ownership only for empty receipt scope (BUG-09, rest of E-01 and V-01). Test foreign, shared, unknown and declared paths and ancestry with real Git history.
  - 03. After 02, retain legacy question evidence and check it in the shared lint consumer (BUG-10, E-02 and V-02). Declare both modules. Verify both status spellings, date boundaries and resolution precedence.
  - 04. After 03, distinguish command patterns and labels from unsafe paths in both receipt scans (BUG-11, E-03 and V-03). Test token extraction and evidence safety.
  - 05. After 04, recover failed number updates in both synchronization branches (BUG-12, E-04 and V-04). Test retry, concurrent edits and post-commit warnings. Run the combined targeted, core and type checks for E-05 and V-05.

Recovery case is **split**. This is a strong recommendation. Each child owns its part of E-05 and V-05 in the proposed regression file. Serialize those edits and preserve the absence of external prerequisites. Require fresh review and human approval. The runner handles replacement and retirement separately.

### Step R7

- Checked: The audit coordinator `84hic-huh62` expects execution of this plan in its dependency, child table, completion row, E-02 and V-02. The dependency plan `60hix-pos26` names this plan for BUG-02. At replacement, verify these references against the new coordinator and responsible child, including any successor to the dependency plan. A retired plan cannot fulfill an execution requirement. The metadata child `21vay-mef19` owns separate lock work. No sibling owns the shared lint consumer. This review changes no sibling.

### Step S5

- Checked: No outstanding questions or human choices. The existing contracts settle the compatibility and failure cases. The split follows the review procedure. No finding is deferred or open.

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | Which paths can be excluded? | Exclude foreign-only files for empty receipt scope. | Exclude them for every plan. | `tests/test_run_commit_contents.py::TestRunCommitContents.test_05_foreign_only_trailered_commits_fail_closed` (296) requires refusal for a declared file. | yes |
| D-2 | How should a duplicate question be checked? | Preserve structured resolution and pass legacy evidence to the shared format check. | Return two active questions or replace the structured owner. | `agent_workflows/ipd_lint.py::check_open_questions_list` (1585) owns enforcement. `agent_workflows/open_questions.py::unified_open_questions` (1138) owns precedence. | yes |
| D-3 | Which command text can be exempt? | Recognize only clear labels, literal text and the pattern operand. | Ignore the entire command. | The requested positive examples and `agent_workflows/ipd_schema.py::parse_action_receipt_tokens` (2738) require real file operands to stay checked. | yes |
| D-4 | When should recovery restore the plan? | Restore only after confirmed failure with no newer edit. | Always rewrite the original text. | `agent_workflows/artifact_meta.py::append` (13073, 13202) distinguishes failure from a committed change with a warning. | yes |
| D-5 | How should delivery be organized? | Split the five fixes and keep tests with each. | Keep the aggregate test action. | `.aw/system/workflows/plan-review/steps/r6-decomposition.md#Check R6: Decomposition and Splitting` and the two independently verifiable parts of E-01. | yes |

### Step S6

- Checked: No change to action or validation IDs, declared scope or dependencies. The additional consumer belongs in the replacement plan. Rechecked the revised checklist and scope boundaries.

### Pass 1

Checked compatibility controls, the two command spellings, both receipt checks, the required metadata target and the split mapping. No new question or structural ambiguity remains. The independent fixes still require replacement plans.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | HIGH | IN-SCOPE | Decomposition | `.aw/records/plans/pending/20261231-bugaudit2-02-99caw-gin82-fix-lifecycle-finalize-begin-oq-v2-bypass-receipt-regex-and.ipd.md` "Separate the two lifecycle fixes in the replacement plans." (50), E-05 (81) | E-01 combines reusable starts and one-off completion. E-05 combines five independent test setups. | C:Medium, U:Low, S:Low, F:Medium, Overall:Medium | REPLAN | Strong recommendation. Split into the five plans in Step R6 with tests for each fix. |
| PR-002 | MEDIUM | UNDER-SCOPE | Start checks | `agent_workflows/ipd_lifecycle.py::begin` (2689, 2712, 2758) | A generic failed start can pass the proposed test without reaching the reusable severity check. | C:Low, U:Low, S:Low, F:Low, Overall:Low | FIXED | E-01 and V-01 require valid initial lint, the precise finding, no receipt and separate satisfaction controls. |
| PR-003 | HIGH | IN-SCOPE | Commit ownership | `agent_workflows/ipd_lifecycle.py::_finalize_precheck_impl` (5364, 5370) | Unconditional subtraction can hide work missing from a plan with declared paths. | C:Medium, U:Low, S:Medium, F:Medium, Overall:Medium | FIXED | E-01 and V-01 restrict the exclusion to empty scope and retain declared and shared path checks. |
| PR-004 | HIGH | UNDER-SCOPE | Question enforcement | `agent_workflows/open_questions.py::unified_open_questions` (1024, 1138), `agent_workflows/status_set.py::validate_transition_allowed` (2031), `agent_workflows/ipd_lint.py::check_open_questions_list` (1585) | The merger lacks the enforcement flag. Returning both questions can reopen a resolved decision. | C:Medium, U:Low, S:Low, F:Medium, Overall:Medium | FIXED | E-02 and V-02 separate legacy diagnostics from effective status and assign the shared checker to the successor. |
| PR-005 | HIGH | IN-SCOPE | Receipt safety | `agent_workflows/ipd_schema.py::parse_action_receipt_tokens` (2738, 2747, 2764) | A second scan still rejects the examples. Masking a complete command would hide unsafe file arguments. | C:Medium, U:Low, S:Medium, F:Medium, Overall:Medium | FIXED | E-03 and V-03 require both scans to distinguish the pattern from file operands and preserve concrete tokens. |
| PR-006 | HIGH | IN-SCOPE | Recovery | `agent_workflows/ipd_authoring.py::run_sync` (1749, 1858), `agent_workflows/artifact_core.py::atomic_write` (871), `agent_workflows/artifact_meta.py::append` (13073, 13202) | Restoring normalized text can lose bytes, overwrite a newer edit or contradict a committed log. | C:Medium, U:Low, S:Low, F:Medium, Overall:Medium | FIXED | E-04 and V-04 require verbatim recovery, commit checks, conflict handling and retry evidence. |
| PR-007 | HIGH | UNDER-SCOPE | Failure tests | `agent_workflows/ipd_authoring.py::run_sync` (1689, 1706, 1753, 1862), `agent_workflows/artifact_meta.py::file_id6` (12871) | An ID-only update can skip the append. A failed preview never reaches recovery. | C:Medium, U:Low, S:Low, F:Medium, Overall:Medium | FIXED | V-04 requires a new action, a usable log and successful preview before both failure modes in both branches. E-05 includes regression controls. |
| PR-008 | MEDIUM | UNDER-SCOPE | Traceability | `.aw/records/plans/README.md#Execution contract in every plan's gate` (523), `.aw/records/plans/pending/20261231-bugaudit2-02-99caw-gin82-fix-lifecycle-finalize-begin-oq-v2-bypass-receipt-regex-and.ipd.md#Findings` (93) | Five source references failed resolution. The gate omitted question resolution and scope reconciliation. | C:Low, U:Low, S:Low, F:Low, Overall:Low | FIXED | Restored file anchors, diagrams, explicit gate conditions and the scope reconciliation steps. |

### Step S7

- Checked: All five defects retain execution and validation obligations. Seven findings were fixed in the plan. PR-001 requires a split. The gate verdict is **REJECT - NEEDS REPLAN** with **NO-GO** readiness. This review grants no approval and records no implementation or test execution.


## Round 2

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| Goal, Checklist, and Gate | Declared the plan rejected and deferred all five fixes and the `ipd_lint.py` scope entry to five future replacement plans. | Restored the direct execution contract, declared `agent_workflows/ipd_lint.py` in `scope_paths`, and reorganized into six focused `E-01`..`E-06` / `V-01`..`V-06` pairs. | Make `99caw-gin82` directly executable with one clear concern per action. |
| Flowchart and E-05/V-05 | Described saving original text without specifying raw byte reads for CRLF and trailing spaces. | Explicitly requires `path.read_bytes()` decoded without newline translation, byte-level intervening-edit comparison, and `atomic_write(..., verbatim=True)` restoration. | Prevent silent CRLF corruption during rollback. |
| E-01, E-03, E-04, and Scope check | Omitted `rule_spec` fallback in `begin`, `mypy` caller compatibility and multi-block shadowing in `BUG-10`, concrete drive-relative boundary in `BUG-11`, and sibling `21vay-mef19` overlap in `ipd_lifecycle.py`. | Specified each boundary explicitly and documented the disjoint `ipd_lifecycle.py` overlap with `21vay-mef19`. | Eliminate implementation ambiguity and cross-plan surprise. |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|

No unresolved wording questions remain.

### Step P

- Checked: The goal, both Mermaid diagrams, all six `E-*`/`V-*` pairs, conventions, findings table, scope check, validation commands, spec sync, and execution contract against `.aw/system/workflows/technical-writing/technical-writing.md` (including requirement 12) and zero em/en dashes.

### Step T

- Checked: Plan metadata via `aw show 99caw-gin82` (6 work `Scope-Paths` after declaring `agent_workflows/ipd_lint.py`, 0 `.spec.md` paths, `item_dependencies: none`, `blocks_release: next`) and the revised 3 task groups / 6 `E-*` items.
1. Yes. Public CLI checks (`aw ipd begin`, `aw ipd finalize`, `aw ipd lint`, `aw ipd set`, `aw ipd sync`) change refusal conditions and recovery behavior.
2. Yes. `agent_workflows/ipd_lifecycle.py::_finalize_precheck_impl` governs Git commit ownership at finalization (`RUN-COMMIT-CONTENTS`).
3. Yes. Five independent lifecycle, question, receipt, and sync bug fixes span five source modules and one new regression test file, warranting formal `R6` grouping evaluation.
4. Yes. `scope_paths` explicitly declares all six modified paths: `agent_workflows/ipd_lifecycle.py`, `agent_workflows/open_questions.py`, `agent_workflows/ipd_lint.py`, `agent_workflows/ipd_schema.py`, `agent_workflows/ipd_authoring.py`, and `tests/test_ipd_lifecycle_bugs_bugaudit2.py`.
5. Yes. A mistaken rollback can corrupt line endings or overwrite concurrent edits, and an overly broad commit or receipt exemption can weaken safety gates.

AW-TIER: complex

### Step R1

- Checked: Author lint (`aw ipd lint --phase author --agent`) returned exit 0 with 0 findings. Verified all citations in the revised plan via `aw check citations`. Directly inspected `agent_workflows/ipd_lifecycle.py` (`begin`, `_finalize_precheck_impl`, `TrailerAttribution`, `_trailer_owned_committed_paths`), `agent_workflows/open_questions.py` (`_v2_record_to_gate_dict`, `unified_open_questions` and all 18 call sites), `agent_workflows/ipd_lint.py` (`check_open_questions_list`), `agent_workflows/ipd_schema.py` (`parse_action_receipt_tokens`, `execution_receipt_error`), `agent_workflows/ipd_authoring.py` (`_atomic_write`, `run_sync`), `agent_workflows/artifact_core.py` (`atomic_write`), `agent_workflows/artifact_meta.py` (`append`), `tests/test_run_commit_contents.py`, `tests/test_open_questions_gates.py`, `tests/test_ipd_exec_evidence_checks.py`, and Set `bugaudit2` sibling scopes (`84hic-huh62`, `60hix-pos26`, `21vay-mef19`). Verified directly in Python that `Path.read_text(encoding="utf-8")` converts `\r\n` to `\n` before `atomic_write(..., verbatim=True)`, whereas `Path.read_bytes().decode("utf-8")` preserves CRLF byte-for-byte.

### Step R2

- Checked: All six `E-01`..`E-06` and `V-01`..`V-06` pairs, 1:1 bijection, `aw ipd sync --apply` (`highest_e_allocated` advanced to `06`), `aw ipd lint --phase review-finalize --agent`, updated `scope_paths` (including `agent_workflows/ipd_lint.py`), `item_dependencies: none`, no disguised human preconditions, no hardcoded live-corpus counts, and runtime reachability of every `V-*` demand.

### Step R3

- Checked: Fail-closed dependency error handling on reusable starts (`BUG-02`), fail-closed `RUN-COMMIT-CONTENTS` preservation for declared `scope_paths` (`BUG-09`), strict `IPD-Q503` enforcement for shadowed legacy Markdown blocks (`BUG-10`), non-executing receipt parsing preserving all POSIX/Windows/UNC/traversal/control-char rejections (`BUG-11`), and concurrent-edit-safe verbatim rollback in `run_sync` (`BUG-12`). No credentials, network calls, new privileges, or data migrations apply.

### Step R4

- Checked: Shared empty-severity resolution via `agent_workflows/check_engine.py::rule_spec` matching `60hix-pos26`, empty-scope guard preserving `tests/test_run_commit_contents.py::TestRunCommitContents.test_05_foreign_only_trailered_commits_fail_closed`, pre-cutover precedence preserving `tests/test_open_questions_gates.py::test_resolved_v2_supersedes_legacy_blocking_block`, `mypy` type safety across all 18 callers of `unified_open_questions`, concrete regex boundaries distinguishing `E:01`/`cmd:echo a:b`/`cmd:grep -E /foo/bar` from drive-relative file operands (`C:foo.txt`, `C:foo/bar`), and byte-exact CRLF recovery in both locked and unlocked branches of `run_sync`.

### Step R5

- Checked: Evaluated through all eight personas (QA/QC, testing/regression, UI/UX, architect, software engineer, power user, novice, stakeholder) per `.aw/system/workflows/release-review/00-run-protocol.md#Review mindset: the eight reviewer personas`. Each defect carries negative and positive controls, error diagnostics remain actionable, existing contracts (`76hik-sih74`, `95cah-bic45`, `41tav-mey84`, `45xew-rij49`) stay intact, and release-blocker coverage for `BUG-02` and `BUG-09` through `BUG-12` is complete.

### Step R6

- Checked: Compared (A) keeping Round 1's 5-item bundled checklist and split-required prose, (B) reorganizing `E-*` items inside `99caw-gin82` and adding `agent_workflows/ipd_lint.py` to `scope_paths` (bounded in-place repair), and (C) dividing into Round 1's 5-child + 1-orchestrator replacement Set (`ipdguard26`), applying `.aw/system/workflows/plan-review/steps/r6-decomposition.md#Shared grouping rule`.
- Split-Recommended: no
- Counts after bounded in-place repair: 6 `E-*` items and 6 work `Scope-Paths` (below the 8-item / 13-path formal comparison threshold and below the 8 work-path sizing target).
- Each of the five defects is a small, surgical ~5-to-45-line fix (~120 lines of production code total). Unbundling `E-01` into `E-01` (`BUG-02`) and `E-02` (`BUG-09`) and pairing behavioral tests with every defect gives a modest executor one focused concern per step with no surviving material execution defect.
- Nonblocking optional preference: because the five defects are functionally independent across five source modules, dividing them into separate child IPDs would allow independent delivery and rollback per defect, at the cost of five serialized review/approval/merge cycles (all touching `tests/test_ipd_lifecycle_bugs_bugaudit2.py`), a new orchestrator, and retargeting `84hic-huh62` and `60hix-pos26`'s carrier link `99caw-gin82`. Keeping `99caw-gin82` as one 6-item / 6-path IPD remains sound, low-risk, and aligned with Set `bugaudit2` Order 02.

### Step R7

- Checked: Orchestrator `84hic-huh62` assigns `BUG-02` and `BUG-09` through `BUG-12` to `99caw-gin82` (Order 02) with `item_dependencies: none` and `blocks_release: next`. Sibling `60hix-pos26` (Order 01) carries `- Carrier: 99caw-gin82` for `BUG-02`, and both plans now share identical empty-severity resolution via `agent_workflows/check_engine.py::rule_spec`. Sibling `21vay-mef19` (Order 04) also declares `agent_workflows/ipd_lifecycle.py` for finalize-lock functions (`acquire_finalize_lock`/`release_finalize_lock`), which are disjoint from `begin` and `_finalize_precheck_impl`; `## Scope check` now documents this explicitly. No sibling declares `agent_workflows/ipd_lint.py`.

### Step S5

- Checked: Zero pre-existing open questions, zero disguised prose preconditions (`IPD-Q502`), zero unfixed findings at or above the gate threshold, and zero irreversible autonomous decisions (`Reversible: no`). All four self-resolved design clarifications are recorded in `### Decisions` below.

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | How should `agent_workflows/ipd_lifecycle.py::begin` resolve empty `Drift.severity`? | Resolve empty severity via `agent_workflows/check_engine.py::rule_spec`, treating unknown/empty as `"error"` and allowing only `"warning"` and `"info"`. | Reject every empty severity unconditionally without checking `rule_spec`. | `.aw/records/plans/pending/20261231-bugaudit2-00-84hic-huh62-coordinate-set-bugaudit2-fix-46-verified-bugs-from-20261231.ipd.md` (`### Checks across replacements`) and `agent_workflows/check_engine.py::rule_spec`. | yes |
| D-2 | How should `agent_workflows/ipd_authoring.py::run_sync` preserve exact original bytes including CRLF on rollback? | Read `path.read_bytes()`, decode with `.decode("utf-8")` (no universal newline translation), compare `path.read_bytes()` against recorded post-write bytes before rollback, and restore with `agent_workflows/artifact_core.py::atomic_write(..., verbatim=True)`. | Read with `path.read_text(encoding="utf-8")`. | Verified directly against `agent_workflows/artifact_core.py::atomic_write` (`read_text` destroys `\r\n`; `read_bytes().decode("utf-8")` + `verbatim=True` preserves exact bytes). | yes |
| D-3 | How should `agent_workflows/ipd_schema.py::parse_action_receipt_tokens` separate `E:01` and `cmd:echo a:b` from drive-relative Windows paths (`C:foo.txt`, `C:foo/bar`)? | Unconditionally reject `[A-Za-z]:[\\/]`; outside `cmd:` exempt uppercase `E:`/`V:` action/validation labels while rejecting drive-relative path tokens with separators or extensions; inside `cmd:` exempt `echo`/`printf` literal arguments and search command pattern operands while checking file operands. | Relax Windows drive checks to `[A-Za-z]:[\\/]` only (dropping drive-relative checks). | `agent_workflows/ipd_schema.py::parse_action_receipt_tokens` and `tests/test_ipd_exec_evidence_checks.py`. | yes |
| D-4 | Should `99caw-gin82` be rejected for a 5-child replacement Set (`ipdguard26`) or repaired in place as one 6-item IPD? | Repair in place into six focused `E-*`/`V-*` pairs and declare `agent_workflows/ipd_lint.py` in `scope_paths` (`Split-Recommended: no`). | Maintain Round 1's `REJECT - NEEDS REPLAN` split into five serialized child plans plus a new orchestrator. | `.aw/system/workflows/plan-review/steps/r6-decomposition.md#Shared grouping rule` (6 E-items and 6 work scope paths with ~120 lines total prod diff and no surviving material execution defect). | yes |

### Step S6

- Checked: `E-06` was allocated via `aw ipd sync --apply`, `V-01`..`V-06` were reconciled, and `agent_workflows/ipd_lint.py` was added to `scope_paths`, triggering Pass 1 re-review per `.aw/system/workflows/plan-review/steps/s6-rereview.md`. `item_dependencies` did not change.

### Pass 1

Re-checked all six `E-*`/`V-*` pairs, 1:1 bijection, updated `scope_paths`, `aw ipd lint --phase review-finalize --agent`, `aw check citations`, both `## Goal` diagrams, cross-item consistency, and the execution contract in `## Approval and execution gate`. No new findings, ambiguities, or open questions remain.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-201 | HIGH | IN-SCOPE | Decomposition, scope fence, and execution gate | `.aw/records/plans/pending/20261231-bugaudit2-02-99caw-gin82-fix-lifecycle-finalize-begin-oq-v2-bypass-receipt-regex-and.ipd.md` `## Goal`, `E-01`, `E-02`, `E-05`, and `## Approval and execution gate`; `.aw/records/meta/99caw-gin82.jsonl` | Round 1 left the plan body declaring itself rejected, left `E-01` bundling two independent lifecycle fixes (`BUG-02`, `BUG-09`) and `E-05` bundling all tests, and omitted `agent_workflows/ipd_lint.py` from `scope_paths`. Under `.aw/system/workflows/plan-review/steps/r6-decomposition.md#Shared grouping rule`, 6 focused `E-*` items and 6 work `Scope-Paths` are directly executable with no surviving material defect. | C:Low, U:Low, S:Low, F:Low, Overall:Low | FIXED | Declared `agent_workflows/ipd_lint.py` in `scope_paths`, reorganized into `E-01`..`E-06` and `V-01`..`V-06` via `aw ipd sync --apply`, paired tests with each defect, removed stale split-required prose, and restored the direct execution contract (`Split-Recommended: no`). |
| PR-202 | HIGH | UNDER-SCOPE | Correctness | `agent_workflows/ipd_authoring.py::run_sync`, `agent_workflows/artifact_core.py::atomic_write` | `run_sync` reads files via `path.read_text(encoding="utf-8")`, which strips `\r\n` via universal newlines before `atomic_write(..., verbatim=True)` can restore them; also the locked branch lacked the shared apply-and-recover error handler. | C:Low, U:Low, S:Low, F:Medium, Overall:Medium | FIXED | Updated `E-05`/`V-05` and the flowchart to read raw bytes (`path.read_bytes().decode("utf-8")`), compare raw post-write bytes for intervening-edit detection, share one apply-and-recover helper across both branches, and test a CRLF + trailing-spaces fixture. |
| PR-203 | MEDIUM | UNDER-SCOPE | Cross-plan consistency | `agent_workflows/ipd_lifecycle.py::begin`, `agent_workflows/check_engine.py::rule_spec` | `E-01` checked raw `d.severity` without falling back through `agent_workflows/check_engine.py::rule_spec`, risking divergence from `60hix-pos26` on un-enriched warning/info rules. | C:Low, U:Low, S:Low, F:Low, Overall:Low | FIXED | Aligned `E-01`/`V-01` with `60hix-pos26` to resolve empty severity through `agent_workflows/check_engine.py::rule_spec` and allow only `"warning"` and `"info"`. |
| PR-204 | MEDIUM | UNDER-SCOPE | Type safety and completeness | `agent_workflows/open_questions.py::unified_open_questions`, `agent_workflows/ipd_lint.py::check_open_questions_list` | `unified_open_questions` is annotated `List[Dict[str, str]]` across 18 callers, and `E-02` did not address multiple shadowed legacy Markdown blocks sharing one `qid`. | C:Low, U:Low, S:Low, F:Low, Overall:Low | FIXED | Updated `E-03`/`V-03` to retain evidence of all shadowed legacy blocks for a `qid` while preserving `mypy` type compatibility across existing callers. |
| PR-205 | MEDIUM | IN-SCOPE | Specification precision | `agent_workflows/ipd_schema.py::parse_action_receipt_tokens`, `tests/test_ipd_exec_evidence_checks.py` | `E-03` did not specify the exact rule distinguishing `E:01` and `cmd:echo a:b` from drive-relative Windows file operands (`C:foo.txt`, `C:foo/bar`). | C:Low, U:Low, S:Low, F:Medium, Overall:Medium | FIXED | Stated the exact boundary in `E-04`/`V-04` for `[A-Za-z]:[\\/]`, `E:`/`V:` labels, `echo`/`printf` literal arguments, search-command pattern operands, and drive-relative file operands. |
| PR-206 | LOW | IN-SCOPE | Cross-plan accuracy | `.aw/records/plans/pending/20261231-bugaudit2-02-99caw-gin82-fix-lifecycle-finalize-begin-oq-v2-bypass-receipt-regex-and.ipd.md` `## Scope check`, `.aw/records/meta/21vay-mef19.jsonl` | `## Scope check` did not note the disjoint `agent_workflows/ipd_lifecycle.py` overlap with sibling `21vay-mef19` (Order 04). | C:Low, U:Low, S:Low, F:Low, Overall:Low | FIXED | Documented the disjoint `agent_workflows/ipd_lifecycle.py` overlap with `21vay-mef19` and the `agent_workflows/ipd_lint.py` scope entry in `## Scope check`. |

### Step S7

- Checked: All six Round 2 findings (`PR-201` through `PR-206`) are `FIXED` in place. Zero open questions remain. `aw ipd lint --phase review-finalize --agent` returns `conforming` (exit 0), and `aw check citations` returns 0 unresolved citations across the plan and Round 2 of the review record (1 historical Round 1 quote at line 110 reflects the pre-revision text). Gate verdict is **APPROVE WITH REVISIONS APPLIED** with readiness **GO - PENDING HUMAN APPROVAL** (`go-pending-approval`, `review_depth: complex`, `Split-Recommended: no`).
