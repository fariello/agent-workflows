---
subject: 78wah-suc91
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/78wah-suc91.jsonl; use aw show 78wah-suc91; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: plan 78wah-suc91

## Round 1

Reviewed in lane `review-sweep-run-20261006T040814Z-944` at HEAD `07d8024a6`. The plan was committed and byte-identical
to the sealed lane input (rev-10); no snapshot needed. `- Kind: child`. `aw ipd lint --phase author` clean before;
`review-finalize` clean after.

Re-measured: the pending orchestrator population via `ipd_lint.parse` (17, including this Set's `27zuw-hot45`); each Set via
`runner_shared.read_set_membership`, `find_unauthored_child_rows` and `ipd_lint.orchestrator_row_conformance`; every
source backlog item's status and gate; `attention_contract.BACKLOG_TRANSITIONS` and `SPEC_TRANSITIONS`; `24fod-sut42` E-03
(`aw ipd coverage` commits by default, `--no-commit` only), E-04/E-06 (`IPD-S408`, `check.orchestrator-not-review-ready`);
`66zag-kat16` E-07 (could-not-ask writes nothing, dirty plan skipped); `38tuz-foh82` E-05 (backward edges, `--message`, Readiness strip,
`APPROVAL WITHDRAWN`); 10sob-wiq40 2.5d condition 2 text.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|----|----------|-------|------|----------|---------|------------------|----------|------------|
| PR-001 | HIGH | IN-SCOPE | G executability | `24fod-sut42` E-03 and round-2 PR-009 (`--commit` replaced by default-commit plus `--no-commit`) | E-01 passes `--commit`, which `aw ipd coverage` will not accept; the sweep's first command would fail. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Command corrected; `--no-commit` forbidden here. |
| PR-002 | HIGH | IN-SCOPE | A correctness | `66zag-kat16` E-07 (could-not-ask/unknown write nothing; dirty plan skipped); `10sob-wiq40` 2.5d UNAVAILABILITY | A host outage or unusable answer reads as "not ready" under the plan's binary rule and would demote approved Sets for no reason. | Overall:Low | FIXED | Three-way result; unmeasured is retried once and never demoted. |
| PR-003 | HIGH | IN-SCOPE | A correctness | `read_set_membership('denypush')` includes `31key-dip44` (`not-executed/`), not in `34fak-xiv71`'s table; `set_retirement_terminal_statuses` | "Every child that is not `executed`" includes terminal `not-executed`/`superseded` children, which the setter refuses and which are not unfinished work; a finding about a non-table child would withdraw an approval on a reason 2.5d does not give. | Overall:Low | FIXED | Only `pending/` children are set; a finding naming a non-table or terminal child stops for the maintainer. |
| PR-004 | MEDIUM | UNDER-SCOPE | C operability | three approved orchestrators may be queued by an active run | Demoting a plan held by a live run strands its lane. | Overall:Low | FIXED | `aw runs --active --agent` check before each Set; held Sets skipped and reported. |
| PR-005 | MEDIUM | IN-SCOPE | G execution contract | `aw backlog set open` moves the file between `backlog/graduated/` and `backlog/open/`; AGENTS.md commit rules | Commit discipline unspecified: setter `--no-commit`/`--yes`, both paths of a move, per-Set commits, staged-set verification. | Overall:Low | FIXED | Stated in E-02/E-03; V-02 and Required tests show renames and terminal dirs untouched. |
| PR-006 | MEDIUM | IN-SCOPE | F stakeholder | `96xiw-dek38` 4 executed + 1 approved; `34fak-xiv71`; `40nob-xor54` | Partly executed Sets lose remaining approvals; the report named only orchestrators and could not be disputed without verbatim quotes. | Overall:Low | FIXED | Report lists every withdrawn approval (orchestrator and child), the executed/demoted split, and verbatim quotes. |
| PR-007 | LOW | IN-SCOPE | evidence | population 17 (incl. `27zuw-hot45`); `40nob-xor54` also from `76hik-sih74`; `24mob-sas93` is `to-review` | F-01/F-03 stale; spec-rollback legality asserted as unknown though measurable. | Overall:Low | FIXED | Re-measured facts appended as context; `SPEC_TRANSITIONS['implementing']` contains `approved`. |
| PR-008 | LOW | IN-SCOPE | G execution contract | gate section; Scope sentence | Gate lacked dependency stop, scope fence, paste-actual-output, finalize form; Scope had a garbled sentence and Proposed change 2 said `to-review`/`reviewed` only. | Overall:Low | FIXED | Rewritten. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|----|----------|--------|-------------------------|-------|------------|
| D-1 | Is a could-not-ask / unusable probe answer a demotion trigger? | No; unmeasured, retried once, reported | treat as fail (demotes on outages) | `10sob-wiq40` 2.5d UNAVAILABILITY; `66zag-kat16` E-07 | yes |
| D-2 | What happens to terminal-directory Set members? | Never set; a finding naming one, or a non-table child, stops for the maintainer | demote them (setter refuses; withdraws approvals on a non-contract reason) | 2.5d condition 2 judges table children; `31key-dip44` measurement | yes |
| D-3 | Demote a Set held by an active run? | Skip and report | demote anyway | AGENTS.md runner contract; lane stranding | yes |
