---
subject: 41cas-tex81
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/41cas-tex81.jsonl; use `aw show 41cas-tex81`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 41cas-tex81

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal` | No mention of backlog `41yat-gen18` | States that `41yat-gen18` owns a similar case for `80dew-xag29`, that this plan coordinates through the shared prompt rule, and that it does not close that item | Operator instruction to coordinate with `41yat-gen18` (`PR-001`) |
| `E-01`, `V-01`, `V-05`, `## Required tests / validation` | "bare `python3 -m pytest`" with "do not set `AW_CORE_BUDGET_ENFORCE`" | Records the inherited variable value and runs `env -u AW_CORE_BUDGET_ENFORCE python3 -m pytest` | An inherited `AW_CORE_BUDGET_ENFORCE=0` would silently disable the budget the bare run exists to enforce (`PR-002`) |
| `E-02` | Verbatim output; no statement of whether `39zuj-qah75` `V-04` was met | Path redaction allowed and stated; requires a met or unmet statement for each `V-04` requirement; adds F-09 and the `41yat-gen18` citation | Prevent a second false "pass" in the corrective record; leak safety (`PR-003`, `PR-007`) |
| `E-03`, `V-03` | Conditional filing; "open or blocked"; no carrier for other new causes | Notes that `93xif-jut10` already exists; live statuses include `graduated`; every other named cause needs a live carrier | `93xif-jut10` exists (open, `bug`, `blocks_release: next`); AGENTS.md live-bug gating rule (`PR-004`) |
| `E-04` point (c), diagram | `failed` = contradicts; `blocked` = could not be obtained, example other-lane findings | `failed` = contradicts with no outside cause shown; `blocked` = not obtainable or a named outside condition prevents it; ASCII requirement added | The example obtained a real exit 1, so it matched both definitions as written (`PR-005`) |
| `E-05`, `V-05` | Constant-containment asserts only; one sensitivity removal | Adds literal anchors per point; two sensitivity removals (execute and audit call sites) | An emptied constant would pass containment asserts (`PR-006`) |
| `V-05` | Budget-only non-zero exit "accepted" | Budget-only non-zero exit is `blocked`, naming `corebudget` | The plan's own rule forbids `pass` without the required result (`PR-008`) |
| `## Approval and execution gate` | No statement of the expected stop | States that a budget overrun leaves `V-05` blocked and the plan unfinalized, and forbids weakening `V-05` | Make the honest consequence visible (`PR-008`) |
| `E-06`, `V-06` | No guard on causal claims | The CHANGELOG entry must not claim the old wording caused any past pass | Cause not established (F-06) (`PR-009`) |
| `## Project conventions discovered` | Budget exceptions: load average or `AW_CORE_BUDGET_ENFORCE=0` | Adds the fewer-than-12-CPUs exception and that exceptions warn without changing the exit code | Accuracy against `conftest.py::pytest_sessionfinish` (`PR-010`) |
| `## Findings` F-08, new F-09 | F-08 said the commands differ only in budget and workers | F-08 adds cache and confirm re-run; F-09 records the `80dew-xag29` case | Accuracy against `suite_cache.run_full_suite`; coordination (`PR-001`, `PR-010`) |
| `## Deferred / out of scope` | No `80dew-xag29` row | Adds a row carried by `41yat-gen18` | Carrier for the related case (`PR-001`) |
| `OQ-01` | `Owner: none` | `Owner: plan author` | A resolved question names who decided it (S5 rule 5) (`PR-011`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguity remains. The two `IPD-C802` advisories are in the scaffold's standard validation-rule paragraph, not authored prose. | None | None | strong |

### Step T

1. Yes. It changes the instruction text of the runner execute, verifier and audit prompts, which every runner turn and spec `88xer-zeq68` R-14 rely on. It amends no spec.
2. No. It touches none of the guarded modules; it changes prompt text in `agent_workflows/runner_shared.py` and adds a test.
3. No. Six E-items in two task groups; two code files plus records and the CHANGELOG.
4. Yes. `scope_paths` lists `agent_workflows/runner_shared.py`, `tests/test_prompt_required_evidence.py`, `CHANGELOG.md`, the findings record glob, the open-backlog glob, and `.aw/records/meta/*.jsonl` (`aw show 41cas-tex81`).
5. Medium. A prompt change alters agent behavior on every runner turn and can stop plans before finalization; it is one `git revert` away. A wrong findings record would repeat the original false pass.
- Selected tier: `standard` (matches the plan's own size assessment).

AW-TIER: standard

### Step R1

- Checked: `agent_workflows/runner_shared.py::build_prompt` (sentence "run the FULL suite with `aw suite` ... paste its output." present), `runner_shared.build_verifier_prompt` and `runner_shared._build_audit_prompt` (requirement 2 text "Check if the recorded observed evidence matches real code and passing tests." present in both; audit delegation via `audit=True`), `runner_shared.FIX_IT_RULE_TEXT`, `runner_shared.ADVERTISED_VERDICTS` / `VERDICT_CORRECTION_REQUIRED`, host bindings `OC_HOST_LABELS`, `AGY_HOST_LABELS`, `KIRO_HOST_LABELS`, `CODEX_HOST_LABELS` and the per-host wrappers in `agent_workflows/runners/{oc,agy,kiro,codex}.py`; `agent_workflows/suite_cache.py::build_suite_child_env` (`base.setdefault(AW_CORE_BUDGET_ENFORCE_ENV, "0")`), `suite_cache.SUITE_CHECK_ARGV`, `suite_cache.run_full_suite` (cache and confirming re-run); `conftest.py::pytest_sessionfinish` (budget 30 s; exceptions `AW_CORE_BUDGET_ENFORCE=0`, fewer than 12 CPUs, load above CPU count) and `conftest.py::pytest_collection_modifyitems`; `tests/test_suite_cache.py::test_rendered_prompts_contain_aw_suite`; `tests/test_agy_runipd_audit.py` R-14 block comparison (markers "2. **Evidence Table (E-* and V-*)**:" and "\n\n5. **Write "); `tests/test_driver_prompt_ascii.py::test_driver_prompts_are_pure_ascii`; `tests/test_production_prompt_writing_standard.py` (`pytestmark = pytest.mark.core`); spec `41tav-mey84` (implemented) definitions of `pass`, `blocked`, `failed` (lines 288-290); spec `88xer-zeq68` R-14 (line 140); `ipd_lint.check_checkpoint` pre-transition branch; `agent_workflows/verifier_corroboration.py` docstring ("MUST NOT refuse"); `runner_shared` "post-merge suite run is deliberately not a second gate"; executed plan `39zuj-qah75` V-04 (Required evidence and Observed evidence, lines 251-300); executed plan `80dew-xag29` V-04; backlogs `66ben-dap73` (graduated, `bug`, `next`), `93xif-jut10` (open, `bug`, `next`), `41yat-gen18` (open, `bug`, `next`), `46yuz-xit14` (done); plans `71dum-mag86` and `85suh-gof99` (approved, Set `corebudget`); release `60zop-sep21` (planned); `git merge-base --is-ancestor 871eb02db HEAD` (exit 0) and `871eb02db` subject "integrate(aw oc run): merge verified lane 39zuj-qah75 to main"; commit `5da3453b2` exists and contains `871eb02db`; `aw research new` dry run (writes `.findings.md` with a new id6, matching the scope glob); `GUIDING_PRINCIPLES.md` sections 11, 15, 16.
- F-01 to F-05 cite run-directory files under the gitignored primary-checkout run directory. This lane cannot read them. The F-01 numbers match the executed plan's recorded V-04 evidence; F-02 to F-05 match code facts I could check (prompt text, the "not a second gate" reason string, corroboration never refusing). They remain authoring-time observations that the reviewer could not independently re-read.
- Every code citation resolves. The budget exception list in the conventions section was incomplete (`PR-010`).

### Step R2

- Checked: E/V bijection (E-01..E-06 to V-01..V-06), `scope_paths`, `item_dependencies: none`, every `V-*` evidence demand, the gate, and `## Open questions`.
- Bijection holds. `item_dependencies: none` is correct: no pending plan is a prerequisite.
- No V-item demands a runtime demonstration of the runner; V-04 and V-05 render prompts by calling `runner_shared.build_prompt` and `runner_shared.build_verifier_prompt` directly, which is reachable.
- V-05 treated a budget-only non-zero exit as acceptable, which contradicts the plan's own rule (`PR-008`).
- E-03's conditional filing logic would file a duplicate if the grep were scoped wrong; `93xif-jut10` already exists (`PR-004`).
- No disguised human precondition (`IPD-Q502`). The gate states conditional runner or executor ownership of `aw ipd begin` and `aw ipd finalize`, path-scoped `aw commit`, never push, and the honesty rule. It contains no "STOP" over scope questions.
- Lint: `aw ipd lint --phase author --agent` before edits and `aw ipd lint --phase review-finalize --agent` after edits both returned `outcome: clean`, exit 0, 0 errors, 0 warnings, 3 info advisories (`IPD-Z603` followability: six E-items; two `IPD-C802` in the scaffold's standard paragraph).

### Step R3

- Checked (full form): the plan changes prompt text and adds a test. No identity, authorization, secret, or outbound call is involved. One privacy risk: E-02 copies command output verbatim into a tracked record, and output can contain absolute local paths. E-02 now allows path redaction, and V-06 already runs `aw sanitize --agent` on the final tree (`PR-007`). The prompt text adds no path or identifier.

### Step R4

- Checked: correctness of the failed/blocked split against spec `41tav-mey84`; anti-regression for R-14 and for the existing `aw suite` and narrowed-test guidance (both kept and tested); test sensitivity; KISS (two constants, three render sites; no new mechanism); right-sizing (each E-item is one concern; E-04 touches one file at three call sites, which is one focused pass); spec sync; release gate inheritance (`blocks_release: next`, `from_backlog: 66ben-dap73`, `work_kind: bug`).
- Cause discipline: the Goal, F-06 and the CHANGELOG instruction now all say that the cause of the incorrect pass is not established. E-04 is framed as a strengthening, not a proven fix (`PR-009`).
- Validation not waived: every V-item still requires its command output. Review edits tightened V-01, V-03, V-05 and V-06 and removed one acceptance path (V-05 budget-only exit) that would have been a waiver.
- Spec sync: no spec text changes. Spec `88xer-zeq68` R-14 is preserved. Spec `41tav-mey84` already defines the rule the prompt now states. The CHANGELOG entry is the only documentation change; `docs/cli-human-guide.md` describes `aw suite` behavior, which does not change.

### Step S5

- Checked: `OQ-01` and the questions raised by findings.
- `OQ-01` is resolved and non-blocking; owner corrected to `plan author` (`PR-011`).
- Every finding is `FIXED`. No escalation is needed. No question needs a human decision; nothing is recorded in the outcome `questions[]`.

### Step S6

- Checked: whether review edits added or removed `E-*` or `V-*` items or changed `scope_paths` or `item_dependencies`. They did not. Edits changed wording and evidence demands inside existing items and added Findings row F-09 and one Deferred row. A second read of the edited plan found no stale wording (searched for "bare `python3 -m pytest`", "accepted only", "could not be obtained", "open or blocked"). One pass is sufficient.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | MEDIUM | UNDER-SCOPE | Coordination | `.aw/records/backlog/open/20261212-docproof-01-41yat-gen18-doc-plan-attention-evidence.backlog.md` "Coordinate with backlog `66ben-dap73`"; executed `80dew-xag29` V-04 `Result: pass` with repository-wide exit 1 | The plan never mentioned `41yat-gen18`, which owns the same pattern for `80dew-xag29` and asks for coordination. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Goal, F-09, E-02 section (4), V-02 and a Deferred row carried by `41yat-gen18` now record the relationship. This plan does not close `41yat-gen18`. |
| PR-002 | HIGH | IN-SCOPE | Evidence validity | `agent_workflows/suite_cache.py::build_suite_child_env` "base.setdefault(AW_CORE_BUDGET_ENFORCE_ENV, \"0\")"; `conftest.py::pytest_sessionfinish` `enforce = os.environ.get("AW_CORE_BUDGET_ENFORCE") != "0"` | "Do not set `AW_CORE_BUDGET_ENFORCE`" does not stop an inherited `=0` (for example from a parent `aw suite` or runner environment), which would silently reproduce the `aw suite` behavior the plan exists to avoid. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-01, V-01, V-05 now record the inherited value and run `env -u AW_CORE_BUDGET_ENFORCE python3 -m pytest`. |
| PR-003 | MEDIUM | IN-SCOPE | Honest records | Plan E-02 sections (1)-(2) (old text); backlog `66ben-dap73` "report any remaining failures rather than calling them passed" | The findings record had no requirement to say whether the re-measurement met `39zuj-qah75` V-04's demands, so it could be read as closing the gap when it did not. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-02 and V-02 require an explicit met or unmet statement per requirement. |
| PR-004 | MEDIUM | IN-SCOPE | Executability, release gates | `.aw/records/backlog/open/20261213-ctrlc-flake-01-93xif-jut10-ctrlc-injection-intermittent-failure.backlog.md`; AGENTS.md "Every live bug gates the next release" | `93xif-jut10` already exists, which E-03 did not say. "Open or blocked" omitted `graduated`. A new failure that E-01 observes had no carrier obligation. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-03 names `93xif-jut10`, uses the live-status set, and requires a gated carrier for every other named cause; V-03 checks each. |
| PR-005 | MEDIUM | IN-SCOPE | Rule clarity | Plan E-04 point (c) (old text "(it could not be obtained, for example because other lanes' findings make `aw attention --check` exit 1)"); spec `41tav-mey84` lines 289-290 | The example obtained a real exit 1, so it fit both `failed` and `blocked` as written. An executor could not tell which to use. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | `blocked` now covers a named outside condition; `failed` covers a contradiction with no outside cause shown. Diagram updated. |
| PR-006 | MEDIUM | IN-SCOPE | Test sensitivity (P16) | Plan E-05 (old text "by importing the two E-04 constants"); `GUIDING_PRINCIPLES.md` section 16 "A test is only valid if breaking the underlying behavior makes the test fail" | Containment of an imported constant passes when the constant is emptied or reworded to drop a point. One removal site did not prove the audit rendering is covered. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-05 adds short literal anchors per point and two removal demonstrations; V-05 demands both. |
| PR-007 | LOW | IN-SCOPE | Privacy | Plan E-02 "verbatim"; AGENTS.md leak-sanitizer paragraph | Verbatim pytest output can carry absolute local paths into a tracked record. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-02 allows and requires stating path redaction; V-06 still runs `aw sanitize --agent`. |
| PR-008 | HIGH | IN-SCOPE | Self-consistency, no waivers | Plan V-05 (old text "a non-zero exit with no failed test is accepted only when its core wall-time budget banner is pasted"); plan E-04 point (c) "never `Result: pass`, even when the cause is outside this plan" | V-05 let a non-zero bare run pass, the exact pattern this plan forbids and the operator said not to waive. | C:Low; U:Low; S:Low; F:Medium; Overall:Medium | FIXED | A budget-only non-zero exit now makes V-05 `blocked`, naming `corebudget`. The gate states the expected stop. Functional cost: the plan may not finalize until `corebudget` closes the overrun. |
| PR-009 | LOW | IN-SCOPE | Honest documentation | Plan F-06 "The cause of their decisions is unknown"; plan E-06 (old text) | The CHANGELOG instruction did not forbid a causal claim about the old prompt wording. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-06 and V-06 forbid stating a cause. |
| PR-010 | LOW | IN-SCOPE | References | `conftest.py::pytest_sessionfinish` "fewer than 12 CPUs"; `suite_cache.run_full_suite` "after one confirming re-run of failing node ids" | The conventions section omitted the fewer-than-12-CPUs exception; F-08 omitted that `aw suite` caches and re-runs failures. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Both statements corrected. |
| PR-011 | LOW | IN-SCOPE | Open-question ownership (S5 rule 5) | Plan `OQ-01` (old text `- Owner: none`) | A resolved question did not name who resolved it. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Owner is `plan author`. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | Should this plan also record new evidence for `80dew-xag29` and close `41yat-gen18`? | No. Record the relationship and keep `41yat-gen18` open as the carrier. | Add an E-item that re-measures `80dew-xag29` and closes `41yat-gen18`. | `scope_paths` and `from_backlog: 66ben-dap73` cover only `39zuj-qah75`; operator instruction says coordinate, not absorb; `41yat-gen18` keeps `blocks_release: next`. | yes |
| D-2 | When the bare run exits non-zero only because of the budget, is V-05 `pass` or `blocked`? | `blocked`, naming `corebudget`. | Keep the original acceptance path (a pass with the banner pasted). | Plan E-04 point (c); spec `41tav-mey84` line 288 `pass` definition; operator instruction "do not waive any validation checks". | yes |
| D-3 | How does a classification of other-lane attention findings fall between `failed` and `blocked`? | `blocked`, with the outside condition named. | `failed` for every non-matching result. | Spec `41tav-mey84` line 289 (`blocked`: cannot currently be completed, reason recorded); plan `OQ-01` already chose `blocked`. | yes |
