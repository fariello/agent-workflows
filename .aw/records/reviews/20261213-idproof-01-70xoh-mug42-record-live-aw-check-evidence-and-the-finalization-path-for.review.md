---
subject: 70xoh-mug42
subject_type: ipd
ref: .aw/records/reviews/20261213-idproof-01-70xoh-mug42-record-live-aw-check-evidence-and-the-finalization-path-for.review.md
---
<!-- aw-managed: review metadata lives in .aw/records/meta/70xoh-mug42.jsonl; use `aw show 70xoh-mug42`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 70xoh-mug42

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal` | "the instruction gap ... is already carried by plan `41cas-tex81` (E-04)" | States the gap (F-04), that this plan waits for `41cas-tex81` and confirms coverage (E-06, OQ-02), and that no cause or shared cause is claimed | `41cas-tex81` is `reviewed`, not executed; operator instruction not to assume a common cause (`PR-001`) |
| `E-01`, `V-01` | Copy every `[ERROR]` and `[WARNING]` line | Copy every `Issue:` block labeled `[ERROR]` or `[WARN ]`, with location and `Fix:` lines; V-01 checks the block count against the totals | The human renderer prints `[WARN ]`; `[WARNING]` matches nothing (`PR-002`) |
| `E-02`, `V-02`, F-05 | `check.system-layout-missing` treated as an `info` artifact | Notes it was `warning` at `5b94ea3a4` and asks for the warning total with the artifact removed | Commit `c98158733` changed its severity on 2026-12-09 (`PR-004`) |
| `E-03` section (4), F-06 | "The commit that cleared `check.graduated-to-dangling` was not identified" | Names `ee74541e2` for `check.graduated-to-dangling` and `check.gate-ref-discharged`, from review measurements of parent and child | Review measurement (`PR-003`) |
| `E-03` section (7), section (8) | Cites `41cas-tex81` and `41yat-gen18` | Also cites `37goj-key25`, with no shared-cause claim; adds a `## Prompt rule coverage` heading for E-06 | Operator named `37goj-key25` (`PR-008`); E-06 output needs a home (`PR-001`) |
| `E-04` | No rule for a `check.scope-drift` finding on a plan that is mid-execution | That plan is its own carrier | The live measurement now has two such findings (`PR-007`) |
| New `E-06`, `V-06`, Task group 3 | Not present | Confirms, after `41cas-tex81` executes, that its shipped rule covers this `aw check` case; files a `bug` carrier if not | `PR-001` |
| F-06 | Live measurement at `8357e9ac1`: 1 error | Adds review measurement at `a02f737f6`: 2 `check.scope-drift` errors (`85suh-gof99`, `73gon-zom99`), and that the live result changes | `PR-007` |
| F-08 | Gap "carried by" `41cas-tex81` E-04 | Adds that `41cas-tex81` is not executed, its test file does not exist yet, and its worked example is `aw attention --check`; E-06 confirms coverage | `PR-001` |
| `## Proposed changes`, diagram, `## Deferred` | Five steps; diagram shows the `41cas-tex81` rule as if in force | Adds step 6; diagram edge reads "once executed (E-06 confirms)"; deferred row says this plan waits and confirms | `PR-001` |
| `## Scope check` | Over-scope "none" with no note on the `meta/*.jsonl` glob | States the glob is wider than needed and that finalize still reports every changed path | Accuracy |
| `## Required tests / validation` | Repository-wide `aw research check-refs` | Filtered to the new record; adds the V-06 commands | `PR-005` |
| `V-03` | `aw research check-refs` "showing no dangling citation"; diff check only | Filter by the record filename with expected count `0`; add `git status --short` on the executed plan paths | Repository-wide command exits 1 with 383 dangling citations before this plan (`PR-005`); uncommitted edits escape a commit diff (`PR-010`) |
| `V-05` | "the last two rows" of the history | Rows from the last pre-E-05 event (event 6 at review) to the end, exactly one new note | `PR-006` |
| New `OQ-02` | Not present | Resolved: wait for `executed:41cas-tex81` | `PR-001` |
| `## Approval and execution gate` | "Item-Dependencies: none ... does not wait for either"; honesty rule through `V-05` | Waits for `41cas-tex81`; coordinates with `41yat-gen18` and `37goj-key25` by citation; honesty rule through `V-06`; E-06 carriers in the scope fence | `PR-001`, `PR-009` |
| `## Project conventions discovered` | Severity list only | Adds the historical `check.system-layout-missing` severity and the `[ERROR]`/`[WARN ]`/`[INFO ]` labels (`term.Term.severity_label`) | `PR-002`, `PR-004` |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguity remains. The two `IPD-C802` advisories are in the scaffold's standard validation-rule paragraph, not in authored prose. | None | None | strong |

### Step T

1. No. It amends no spec text and changes no public interface. E-05 appends a note event to the metadata log of spec `76yeh-wib20`; the `.spec.md` file and status do not change.
2. No. It changes no code. It writes records only.
3. No. Six E-items in three task groups, all record work; no code module changes.
4. Yes. `scope_paths` lists the `idproof` findings record glob, `.aw/records/backlog/open/*.backlog.md`, and `.aw/records/meta/*.jsonl` (`aw show 70xoh-mug42`).
5. Medium. A wrong record would repeat the original false pass and could let release-gating backlog `98reg-neb32` close before the gap is addressed. Records are easy to correct, but a closed release gate is easy to miss.
- Selected tier: `standard` (matches the plan's own size assessment).

AW-TIER: standard

### Step R1

- Checked: `artifact_core.drift_exit_code` (docstring "only error/warning-class findings drive the nonzero exit"); `check_engine.rule_spec` severities at HEAD (`check.scope-drift` error, `check.name-nonconformant` error, `check.graduated-to-dangling` error, `check.gate-ref-discharged` warning, `check.system-layout-missing` info, and the five info rules F-06 names) and at `5b94ea3a4` (`check.system-layout-missing` was `"warning"`); `check_engine.check_scope_drift`, `check_engine.check_names`, `ipd_lifecycle.receipt_dir` (docstring "<checkout>/.aw/state/ipd-lifecycle/"), `ipd_lifecycle.finalize_precheck`, `ipd_lint.check_checkpoint`, `runner_shared.integration_is_earned`, `runner_shared.build_verifier_prompt` (requirement text "Check if the recorded observed evidence matches real code and passing tests."), `specs.run_note` (appends a `note` op through `_meta.append`, no status change), `term.Term.severity_label`; commits `a7e7192b7`, `5b94ea3a4`, `277e247b5`, `ee74541e2`, `8357e9ac1`, `c98158733` (all ancestors of HEAD); executed plan `79soz-mad25` V-04 text; the `79soz-mad25` metadata self-finalize message; spec `76yeh-wib20` AC-6 row and history; backlog `98reg-neb32`, `41yat-gen18`, `66ben-dap73`; plans `41cas-tex81`, `37goj-key25`, `85suh-gof99`, `73gon-zom99`; CLI flags of `aw research new`, `aw specs note`, `aw backlog new`, `aw research check-refs`, `aw ipd dependencies set`.
- Every code and commit citation resolves. F-01 matches the executed plan text exactly ("zero findings introduced by this plan").
- F-02 to F-04 cite gitignored run-directory files in the primary checkout. This lane cannot read them, so the reviewer could not independently re-verify them. The `79soz-mad25` metadata log confirms the self-finalize message quoted in F-04, and the verifier prompt text in F-04 matches `runner_shared.build_verifier_prompt`.
- F-05 reproduced exactly: review re-ran the E-02 method at `5b94ea3a4` and got exit 1, `{"error":10,"warning":2,"info":44}`, with the same rule counts and the same 4, 6, and 1 locations. One of the two warnings is the reproduction's own `check.system-layout-missing` artifact, which was `warning` at that revision (`PR-004`).
- F-06 understated what can be identified. Review measured parents and children: `ee74541e2^` `{"error":10,"warning":2,"info":44}` and `ee74541e2` `{"error":4,"warning":1,"info":44}`; `277e247b5^` 4 `check.name-nonconformant` and `277e247b5` none (`PR-003`).
- The E-01 human-output instruction named a label that the renderer never prints (`PR-002`).
- Live `aw check --agent` at `a02f737f6`: exit 1, `{"error":2,"warning":0,"info":51}`, `check.scope-drift` on `85suh-gof99` and `73gon-zom99` (`PR-007`).

### Step R2

- Checked: E/V bijection (now E-01..E-06 to V-01..V-06), `scope_paths`, `item_dependencies`, every `V-*` evidence demand, the gate, `## Open questions`, and the backlog close rule for `98reg-neb32`.
- `item_dependencies: none` was wrong for this plan (`PR-001`). `98reg-neb32` says "Preserve the next-release gate until the gap is addressed." This plan is its only `From-Backlog` carrier, so the handoff rule would let it close `done` once this plan executes, while `41cas-tex81` (the plan that adds the prompt rule) is still `reviewed`. Set to `executed:41cas-tex81` with `aw ipd dependencies set` (metadata commit `578ba8c21`).
- V-03's `aw research check-refs` demand could not be met as written: the repository-wide command already exits 1 with 383 dangling citations (`PR-005`).
- V-05 "last two rows" would show the old drain note plus the new note; the intent is one new note after event 6 (`PR-006`).
- Runtime-demonstration reachability: V-06 renders prompts by calling `runner_shared.build_prompt` and `runner_shared.build_verifier_prompt` directly, and runs a test file that `41cas-tex81` E-05 creates; both are reachable once the dependency edge holds. No other V-item demands a runtime demonstration.
- No disguised human precondition (`IPD-Q502`). The gate has conditional runner or executor ownership of `aw ipd begin` and `aw ipd finalize`, path-scoped `aw commit`, never push, the honesty rule, and a scope fence with no STOP directive.
- Lint: `aw ipd lint --phase author --agent` before edits and `aw ipd lint --phase review-finalize --agent` after edits both returned `outcome: clean`, exit 0, 0 errors, 0 warnings. After edits there are 3 info advisories: `IPD-Z603` (six E-items, guidance five; see D-2) and two `IPD-C802` in the scaffold paragraph.

### Step R3

- Checked (full form): the plan changes no code and handles no identity, authorization, secret, or outbound call. Privacy: E-01 to E-03 copy command output into a tracked record. E-03 requires path redaction and V-03 requires `aw sanitize --agent` with `"outcome":"clean"` on the final tree. E-02 runs Python from a historical revision of this repository in a scratch directory outside the tracked tree, which runs only this repository's own code and is deleted afterwards. No finding.

### Step R4

- Checked: correctness against the backlog acceptance criteria; separation of causes; preservation of executed evidence; release-gate handling; KISS and right-sizing; spec sync.
- Backlog criteria: measure `aw check` and record output and exit (E-01, E-02); identify findings and carriers (E-03, E-04); investigate finalization (F-01 to F-04, F-08, E-03 section 5); repair only an established defect with behavioral tests (none established; no code change); coordinate with `41cas-tex81` and `41yat-gen18` (E-03 section 7, E-06); preserve the next-release gate (`blocks_release: next`, now with the dependency edge); no claim that spec `76yeh-wib20` is complete (E-05 note only).
- Separate causes: the plan states "cause unknown" for the agents' decisions and does not tie this case to `39zuj-qah75` or `80dew-xag29`. Review edits keep that: OQ-02 adopts the dependency edge on this backlog's own close-rule evidence, and E-06 judges coverage of this specific `aw check` case rather than assuming the `aw attention --check` example covers it.
- Executed evidence: no step edits `79soz-mad25` or its metadata log; V-03 now also checks the working tree (`PR-010`).
- Validation not waived: every V-item still requires command output. Review edits tightened V-01, V-02, V-03, and V-05 and added V-06; none relaxed an acceptance condition.
- Spec sync: no spec text changes; the note is a metadata event appended through `aw specs note`.

### Step S5

- Checked: `OQ-01` and the questions raised by findings.
- `OQ-01` (no carriers for info findings) is resolved and non-blocking, and its basis (`artifact_core.drift_exit_code`) is correct.
- New `OQ-02` (wait for `41cas-tex81`) is resolved from repository evidence, recorded as D-1.
- Every finding is `FIXED`. No question needs a human decision; the outcome `questions[]` is empty.

### Step S6

- Checked: review edits added `E-06` and `V-06` (assigned with `aw ipd sync`) and changed `item_dependencies` from `none` to `executed:41cas-tex81`, so a second pass was required. The second pass re-read the edited plan for stale wording (searched for "seven", "Item-Dependencies: none", "depends on no pending plan", "[WARNING]", "through `V-05`", and "not identified"), checked that E-06's carrier is inside the declared backlog and metadata globs, checked the diagram and deferred row against the dependency, and re-ran `aw ipd lint --phase review-finalize`. It found no new issue.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | UNDER-SCOPE | Release gate, coordination | `.aw/records/meta/70xoh-mug42.jsonl` `"item_dependencies":"none"`; backlog `98reg-neb32` "Preserve the next-release gate until the gap is addressed"; `41cas-tex81` `status: reviewed`; `tests/test_prompt_required_evidence.py` absent | With no dependency, `98reg-neb32` could close `done` through the handoff rule before the `41cas-tex81` prompt rule ships, and nothing confirmed that rule covers this `aw check` case (its example is `aw attention --check`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Item-Dependencies `executed:41cas-tex81`; new E-06/V-06 confirm coverage and file a `bug` carrier if uncovered; OQ-02, Goal, F-08, diagram, deferred row, and gate updated. |
| PR-002 | MEDIUM | IN-SCOPE | Executability | `agent_workflows/term.py` `Term.severity_label` "'warn' / 'warning' -> '[WARN ]'"; plan E-01 (old text "every `[ERROR]` and `[WARNING]` line") | The human renderer never prints `[WARNING]`, so an executor following E-01 would capture no warning lines. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-01 and V-01 name `[ERROR]` and `[WARN ]` `Issue:` blocks and check the count against the totals. |
| PR-003 | MEDIUM | IN-SCOPE | Investigation accuracy | Review measurements: `ee74541e2^` `{"error":10,"warning":2,"info":44}`, `ee74541e2` `{"error":4,"warning":1,"info":44}`; `277e247b5^` 4 `check.name-nonconformant`, `277e247b5` none | F-06 said the commit that cleared `check.graduated-to-dangling` was not identified; it is `ee74541e2`, which also cleared `check.gate-ref-discharged`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | F-06 and E-03 section (4) name `ee74541e2`. |
| PR-004 | LOW | IN-SCOPE | Measurement accuracy | `git show 5b94ea3a4:agent_workflows/check_engine.py` `"check.system-layout-missing": RuleSpec("warning", ...)`; commit `c98158733` | At `5b94ea3a4` the reproduction artifact was `warning` severity, so one of the reproduction's two warnings is the artifact. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-02, V-02, F-05, and the conventions section state this and ask for the warning total without the artifact. |
| PR-005 | MEDIUM | IN-SCOPE | Evidence feasibility | `aw research check-refs` at review: "detected 383 dangling citation(s) across 3907 files", exit 1; `research_refs.run_check_refs` `exit_code = 1 if danglers else 0` | V-03 asked for check-refs output "showing no dangling citation", which the repository-wide command cannot show. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | V-03 filters by the new record's filename with expected count `0` and says the exit code alone is not the evidence. |
| PR-006 | LOW | IN-SCOPE | Evidence precision | `aw show 76yeh-wib20 --history` row 6 (2026-12-11 drain note); plan V-05 (old text "the last two rows") | "Last two rows" includes the old note and does not prove exactly one new note. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | V-05 pastes rows from event 6 to the end and requires exactly one new note. |
| PR-007 | LOW | IN-SCOPE | Carrier routing | Review `aw check --agent` at `a02f737f6`: `check.scope-drift` on `85suh-gof99` and `73gon-zom99`; `check_engine.check_scope_drift` reads live receipts | The live result already differs from F-06, and E-04 did not say who carries a scope-drift finding on a plan that is mid-execution. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | F-06 records the review measurement and that the result changes; E-04 names the executing plan as its own carrier. |
| PR-008 | LOW | IN-SCOPE | Coordination | Plan `37goj-key25` (`From-Backlog: 41yat-gen18`); operator instruction naming `37goj-key25` | E-03 cited `41yat-gen18` but not its plan `37goj-key25`, which investigates the separate case. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-03 section (7) and V-03 cite `37goj-key25`, with no shared-cause claim. |
| PR-009 | LOW | IN-SCOPE | Execution contract | Plan gate (old text "Item-Dependencies: none ... does not wait for either"; "`V-01` through `V-05`") | The gate contradicted the new dependency and did not cover V-06. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Gate states the wait, the coordination by citation, the honesty rule through V-06, and E-06 carriers in the scope fence. |
| PR-010 | LOW | IN-SCOPE | Preserve executed evidence | Plan V-03 (old text: `git diff --stat <E-01 HEAD>..HEAD -- .aw/records/plans/executed/ ...` only) | A commit-range diff does not show an uncommitted edit to the executed plan or its metadata log. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | V-03 adds `git status --short` on the same paths. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | Should this plan wait for `41cas-tex81` to be executed? | Yes: Item-Dependencies `executed:41cas-tex81`, plus E-06 coverage confirmation. | Keep `none` and coordinate by citation only. | Backlog `98reg-neb32` "Preserve the next-release gate until the gap is addressed"; this plan is the item's only `From-Backlog` carrier; `41cas-tex81` is `reviewed`, not executed. Adopted on this backlog's own evidence, not because `37goj-key25` did the same. | yes |
| D-2 | Should E-06 be split into a separate child plan, given the `IPD-Z603` guidance of five E-items? | No. Keep six E-items in this plan. | Split E-06 into a new `idproof` child plan. | E-06 is one record-only step that writes into this plan's findings record; a split would add a second `From-Backlog` carrier and Set wiring for one step. `IPD-Z603` is advisory. | yes |
| D-3 | Must the review measurement at `a02f737f6` replace the authoring measurement in F-06? | No. Keep both and state that the live result changes. | Replace F-06 with the review numbers. | F-06 and the review numbers are not V-item evidence; E-01 re-measures at execution. Keeping both shows why. | yes |
