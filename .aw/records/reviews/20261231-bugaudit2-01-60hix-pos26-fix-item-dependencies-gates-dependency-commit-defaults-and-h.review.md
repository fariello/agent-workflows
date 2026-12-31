---
subject: 60hix-pos26
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/60hix-pos26.jsonl; use aw show 60hix-pos26; agents read .aw/AGENT_QUICKSTART.md -->

# Review of dependency checks, commit behavior and the planning shortcut

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| Goal and diagrams | One route appeared to handle every command. | Record changes and runner dispatch follow separate paths. | Host planning does not call the status setter. |
| Actions and verification | One result covered several unrelated operations. | Each obligation names its observable outcome and controls. | Keep each requirement traceable through the split. |
| Findings, scope and gate | Short paths, an informal handoff and limited scope guidance. | Full anchors, explicit ownership and reconciliation instructions. | Prevent mistaken edits and missing evidence. |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|

No unresolved wording questions remain.

### Step P

- Checked: The goal, all five action and validation pairs, diagrams, seven original findings and completion rules against the technical writing standard. The checklist identifiers, headings and pending states are unchanged.

### Step T

- Checked: The plan metadata, four groups, five actions and six declared files.
1. Yes. Public commands change when they refuse requests and when they commit.
2. Yes. Commit consent and the choice of a worktree's metadata log affect which records Git saves.
3. Yes. The plan joins dependency evaluation, record mutation and host dispatch.
4. Yes. It lists four implementation modules and two test files. It declares no specification edits.
5. Yes. An invalid prerequisite, a partial edit or an unintended commit can affect later runs.

AW-TIER: complex

### Step R1

- Checked: The author lint returned exit 0 with one followability advisory (IPD-Z603). The initial citation check reported ten missing file references among 35 citations. All ten symbols exist in the package. Checked the six named test files, metadata readers, graph evaluator, command parsers, and runner and federation specifications. The tracked plan and coordinator supply the defect assignments. The local assessment scratch report was unnecessary for checking the code.

### Step R2

- Checked: All five action and validation pairs, the six paths and the absence of prerequisites. E-01 supplies the proposed state. E-02 extends the second readiness check. E-03 exercises set and remove in temporary Git repositories. E-04 separates captured arguments from the actual parser. E-05 supplies tests for each obligation. The fixture at `tests/test_ipd_dep_unresolved_gates.py::_write_plan` normally supplies a dependency value, so the missing-field example must omit the key.

### Step R3

- Checked: Commit consent, paths in separate records trees, staged files from other work, read-only peer resolution, and action conflicts before host launch. The revised checks require unchanged records on validation errors and exclude unrelated paths from commits. The work needs no credentials, network access, new privileges or record migration.

### Step R4

- Checked: Canonical writes at `agent_workflows/status_set.py::_prepare_status_change`, explicit severity precedence in `agent_workflows/check_engine.py::enrich_drift`, and declaration fallback in `agent_workflows/ipd_lint.py::_format_state_meta_value`. A warning can affect the general check exit code while allowing a status change. The dependency setter must preserve deliberate forward references. Deleting a broken edge must remain possible. The original validation step did not distinguish those cases. The size lint does not assess whether the actions belong together.

### Step R5

- Checked: Quality assurance needs negative and positive cases for each gate. Regression testing needs isolated Git history and real argument parsing. Interface users need clear refusals and current help. The architect needs a single graph evaluator. The implementer needs the exact proposed state. Script authors need stable exit codes and commit defaults. New users need an actionable remedy. Release owners need all seven defects covered before the release gate clears.

### Step R6

- Checked: Separate failure modes, shared files, and the ability to verify and deliver the host shortcut independently of plan mutations.
- Split-Recommended: yes
- Proposed-Set: depguard26
- Orchestrator-Scope: Account for all seven defects, map E-01 through E-05 and the BUG-02 handoff in the split coverage table, retain the next-release gate, and verify the combined tests and type checks through the children.
- Child-Plans:
  - 01. Fix stored and proposed status checks, including severity, cutover and graph tests (BUG-01 and BUG-03, E-01 and V-01). Own the evaluator and transition logic.
  - 02. After 01, align both readers and the orchestrator's proposed state with the setter. Test declaration fallback, valid clears and independent refusals (BUG-06, E-02 and V-02).
  - 03. After 02, validate the complete dependency batch before writing. Cover drafts, retired plans, cycles, forward references and peer rules. Update set help (BUG-04, first part of E-03 and V-03).
  - 04. After 03, separate log selection and commit consent into distinct actions and tests. Cover staged companion records, set and remove defaults, explicit scoped commits, and dependency commit help (BUG-05 and BUG-07, remainder of E-03 and V-03).
  - 05. After 04, fix planning arguments for all host aliases. Test forwarding and parser behavior, and update host help (BUG-08, E-04 and V-04). Run the combined checks to cover E-05 and V-05 across the integrated changes.

Recovery case is **split**. This recommendation is strong. A single approval would bind independent host dispatch to record integrity changes. Each child must own its portion of E-05 and V-05. Preserve the original declaration of no external prerequisites and declare the new ordering for shared edits. Require fresh reviews and human approval. This review creates no replacement or retirement.

### Step R7

- Checked: The coordinating plan for the bug audit, `84hic-huh62`, assigns these seven fixes to this child and expects its execution. The seven sibling scopes are disjoint from this one. The lifecycle child `99caw-gin82` owns the separate start check (BUG-02). Keep the original release gate and coordinator intact during review. At replacement, verify the coordinator's dependency, child table, completion row and validation against the successor. A superseded child cannot satisfy a demand for its execution.

### Step S5

- Checked: There were no existing open questions, hidden approvals or missing human inputs. The split follows the review rules and requires no human choice at this stage. No finding is open or deferred.

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | Should an older pending draft advance without a declaration after the repository sets a cutover? | Require a declaration at advancement. | Exempt every older draft at every phase. | Approved runner specification `76hik-sih74`, sections 2.10 and 2.11. | yes |
| D-2 | Can the setter accept an unavailable declared peer automatically? | Require an explicit exception on writes and preserve the warning for readiness. | Treat writes and readiness identically. | Federation specification `13yeb-tub67`, section 5. | yes |
| D-3 | Does machine confirmation request a commit? | Preserve confirmation only. | Treat every yes as consent to commit. | `.aw/records/plans/README.md#Transitioning status and updating fields` and `agent_workflows/status_set.py::_offer_self_commit` (4100). | yes |
| D-4 | Should this change also modify the review shortcut? | Keep it unchanged. | Modify both shortcuts together. | Bug audit coordinator `84hic-huh62`, child 01, and `agent_workflows/cli.py::expand_host_review_argv` (32230). | yes |
| D-5 | Should this child stay intact? | Recommend separate plans. | Keep one approval for all changes. | `.aw/system/workflows/plan-review/steps/r6-decomposition.md#Check R6: Decomposition and Splitting` and review specification `34var-nim29`, section 10. | yes |

### Step S6

- Checked: No action or validation IDs, scope paths or dependencies changed. Rechecked the revised behavior and split boundaries below.

### Pass 1

Rechecked references, validation reachability, commit isolation, help and split coverage against the revised checklist. The changed wording introduces no new decision. The split remains required.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | HIGH | IN-SCOPE | Decomposition | `.aw/records/plans/pending/20261231-bugaudit2-01-60hix-pos26-fix-item-dependencies-gates-dependency-commit-defaults-and-h.ipd.md` "Keep these obligations separate in the replacement plans." (line 67, E-03), E-04 and E-05 | A single action combines graph validation, commit consent and log selection. The host shortcut can ship independently. One test step spans all four concerns. | C:Medium, U:Low, S:Low, F:Medium, Overall:Medium | REPLAN | Strong recommendation. Split the work as specified in Step R6 and carry the tests with each fix. |
| PR-002 | HIGH | UNDER-SCOPE | Status changes | `agent_workflows/status_set.py::validate_transition_allowed` (1909, 1927), `agent_workflows/check_engine.py::_evaluate_ipd_dependencies_impl` (11384, 11568, 11815) | Checking a raw override can validate different edges from those saved. Older pending plans can advance without a declaration. A cycle can be reported at a different plan. | C:Medium, U:Low, S:Low, F:Medium, Overall:Medium | FIXED | E-01 and V-01 require the proposed canonical state, effective severity, error details and dated boundary cases. |
| PR-003 | HIGH | UNDER-SCOPE | Readiness | `agent_workflows/status_set.py::run_set_command` (5999), `agent_workflows/orchestrator_readiness.py::review_readiness` (541, 922) | The second readiness check reads stored dependencies even when the user resolves them inline. The original tests covered only an empty list. | C:Medium, U:Low, S:Low, F:Medium, Overall:Medium | FIXED | E-02 and V-02 carry the proposed declaration into the check and cover absent, null and structured values. |
| PR-004 | HIGH | UNDER-SCOPE | Batch integrity | `agent_workflows/status_set.py::run_dependencies_set_command` (7478, 7562) | Per-plan validation inside the write loop can leave earlier changes behind. Applying all transition errors to writes would also remove valid exceptions. | C:Medium, U:Low, S:Low, F:Medium, Overall:Medium | FIXED | E-03 and V-03 require validation of the entire batch, a late failure test and narrowly scoped exceptions for forward references. |
| PR-005 | HIGH | IN-SCOPE | Commit consent | `agent_workflows/status_set.py::_offer_self_commit` (4100), `tests/test_ipd_dep_unresolved_gates.py::test_ipd_dependencies_set_multi_select_batched_commit_and_no_commit` (415, 447) | The plan treats every confirmation as commit consent and leaves two known flagless commit assertions optional. | C:Low, U:Low, S:Low, F:Low, Overall:Low | FIXED | E-03 and E-05 separate human and machine confirmation, preserve explicit batch commits and test default writes without commits. |
| PR-006 | HIGH | IN-SCOPE | Record isolation | `agent_workflows/status_set.py::_log_path_for_record` (951), `agent_workflows/status_set.py::_is_log_format_record` (969) | Correcting only the returned path still allows the initial format check to miss a staged log. | C:Low, U:Low, S:Low, F:Low, Overall:Low | FIXED | E-03 uses one record context for both operations. V-03 covers staged-only and competing logs. |
| PR-007 | HIGH | IN-SCOPE | Host arguments | `agent_workflows/cli.py::expand_host_plan_argv` (32247), `agent_workflows/runners/oc.py::build_parser` (4798, 4885) | Appending the action after the option terminator makes it positional. The proposed message flag cannot prove successful runner parsing. | C:Medium, U:Low, S:Low, F:Medium, Overall:Medium | FIXED | E-04 and V-04 distinguish forwarding from parsing and check duplicate conflicts, literal arguments, real help and refusal before dispatch. |
| PR-008 | MEDIUM | UNDER-SCOPE | Verification and documentation | `agent_workflows/cli.py::_build_parser_impl` (3547, 3578, 8577), `CONTRIBUTING.md#Static type checking` | Help omitted exceptions and the action conflict. The type-check command omitted both modified tests despite claiming all files. | C:Low, U:Low, S:Low, F:Low, Overall:Low | FIXED | Require help updates and behavioral evidence. Name both tests in the type check and preserve the combined validation. |
| PR-009 | MEDIUM | UNDER-SCOPE | Traceability | `.aw/records/plans/README.md#Execution contract in every plan's gate`, `agent_workflows/status_set.py::validate_transition_allowed` (2001) | Ten citations lacked directory names. The plan omitted two-way scope reconciliation and left the lifecycle handoff in prose. | C:Low, U:Low, S:Low, F:Low, Overall:Low | FIXED | Repaired anchors and diagrams, named the existing carrier and restored the execution contract. |

### Step S7

- Checked: All seven original defects remain assigned. Eight findings were corrected in the plan. PR-001 requires replacement plans. The gate verdict is **REJECT - NEEDS REPLAN** with **NO-GO** readiness. No execution, approval or implementation tests were part of this review.
