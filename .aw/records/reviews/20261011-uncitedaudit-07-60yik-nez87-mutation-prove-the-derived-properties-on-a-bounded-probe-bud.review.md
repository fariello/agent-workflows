---
subject: 60yik-nez87
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/60yik-nez87.jsonl; use aw show 60yik-nez87; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: plan 60yik-nez87

## Round 1

Reviewed in an isolated review lane at HEAD `4dc9b2f82`. The plan was committed and byte-identical to the lane
input, so no pre-review snapshot was needed. `aw ipd lint --phase author --agent`: `clean` before review;
`--phase review-finalize`: `clean` after revision. Not an orchestrator (`- Kind: child`), so S407/S408 do not apply.
Interfaces were taken from the reviewed text of `57wap-yaz80` (Order 03) and `41zas-yop31` (Order 06, reviewed earlier in this
sweep); `tools/mutation_probe.py` does not exist at this HEAD yet.

Demonstration (temp dir under `/tmp/opencode`, removed): `python3 -m pytest -o addopts= -q -p no:randomly
--continue-on-collection-errors --junitxml <x> <real nodeid> tests/test_lost_guard_census.py::Nope::test_x`
gave `no tests ran in 0.09s`, exit 4, and a valid junit file with `tests="0"`. The same happened with the missing
nodeid alone.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|----|----------|-------|------|----------|---------|------------------|----------|------------|
| PR-001 | HIGH | UNDER-SCOPE | A correctness (false `unguarded`) | Review demo (F-03); `57wap-yaz80` E-01 `error` only when baseline "could not produce junit XML"; `41zas-yop31` E-04 nodeids from an earlier HEAD | A narrowed selection with one stale nodeid runs zero tests and writes valid empty junit, so the probe reports `survived`, and with a killing control the property is filed as `unguarded`, a false gap. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-02 step 1 runs a collect-only preflight (exit 0, count equals nodeids), drops missing ids and falls back to the full selection. V-02 demands the preflight line for the `unguarded` row. |
| PR-002 | MEDIUM | IN-SCOPE | A verdict mapping | `57wap-yaz80` E-01 Verdicts "Consumers" bullet; Scope original | `timeout` and `error`, plus survivor `invalid` and control `killed-by-import`, had no mapping. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Scope maps every probe verdict to one of the four final verdicts. |
| PR-003 | MEDIUM | IN-SCOPE | A same-tree integrity | `57wap-yaz80` E-01 Worktree (tests committed `HEAD`) | Nothing stopped a commit mid-batch, which would silently change the tree under later probes. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-01 forbids commits until E-03; E-02 step 4 checks each JSON's `head` and `checkout_status_changed`. |
| PR-004 | MEDIUM | IN-SCOPE | C operability (index) | `.aw/.gitignore:50-51`; `72qij-max83` F-07 | E-03/V-03 committed the gitignored index and demanded `--check` conform. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Doc-only commit; `aw research find --id` plus no `--check` line naming the doc. |
| PR-005 | LOW | UNDER-SCOPE | G evidence | V-02 original | V-02 sampled two JSONs but did not reconcile all rows with their JSON or the mapping; totals ignored `budget exhausted`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | V-02 adds a whole-table `python3 -c` check; E-03/V-03 totals include `budget exhausted`. |
| PR-006 | LOW | IN-SCOPE | Gate / OQ owner | Gate original; OQ-01 `Owner: none` | Gate lacked the paste-actual-output rule, fence wording and prerequisite; OQ owner `none`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Gate itemized; owner `plan author`. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|----|----------|--------|-------------------------|-------|------------|
| D-1 | How to stop an empty selection reading as `survived`? | Collect-only preflight in this plan's E-02. | Change `57wap-yaz80` to treat zero executed tests as `error`, which is the better long-term fix but belongs to that reviewed plan; noted here as a recommendation for its executor or a follow-up. | F-03 demo. | yes |
| D-2 | Survivor selection when every nodeid is gone? | Full default selection. | Mark `unprovable`, rejected because the full selection still answers the question at higher cost. | `41zas-yop31` E-03 fallback rule. | yes |

No decision is `Reversible: no`. No finding was left `OPEN` or `DEFERRED`.
