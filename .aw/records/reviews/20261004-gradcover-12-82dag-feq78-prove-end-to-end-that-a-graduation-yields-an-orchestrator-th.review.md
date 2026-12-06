---
subject: 82dag-feq78
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/82dag-feq78.jsonl; use aw show 82dag-feq78; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: plan 82dag-feq78

## Round 1

Reviewed in lane `review-sweep-run-20261006T040814Z-944` at HEAD `1e0b4ab01`. The plan was committed and byte-identical
to the sealed lane input (rev-13); no snapshot needed. `- Kind: child`. `aw ipd lint --phase author` clean before;
`review-finalize` clean after (two `IPD-Z602` info advisories only).

Re-measured: `runner_shared.probe_orchestrator` / `ask_orchestrator_probe` / `enforce_orchestrator_probe_gate` seams;
`initialize_run_core`'s gate call (no `asker`); `runner_shared.initial_queue_status` (`reviewed` frozen without approval);
`run_selection_policy.runner_action` refinements (ii)/(iii); `dispatch_orchestrator_item` signature; `run_viewer.render_step_details`;
`lane_containment.LANE_PRESERVED_EVENT`; `tests/test_backlog_production.py` `_patch_host_agent`, `_make_test_repo`;
`tests/test_spec_production.py` `test_quarantine_lane_preserved_on_failure`; `pyproject.toml` markers and `conftest.py` guards;
and the contracts of `66zag-kat16`, `24fod-sut42`, `58qop-muj91`, `38tuz-foh82`, `38zij-cin49`, `11wiv-nen26`, `27kob-kox26`, `61faj-cof29` as currently written.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|----|----------|-------|------|----------|---------|------------------|----------|------------|
| PR-001 | BLOCKER | IN-SCOPE | E reachability | `runner_shared.initial_queue_status` ("A plan with status 'reviewed' waiting for human approval is frozen 'reviewed'") | Run C ran an orchestrate pass over a `reviewed` orchestrator, which is frozen `reviewed` and never dispatched; the demanded retirement was unreachable. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Run C approves the orchestrator with `aw ipd set approved --by-human` first and asserts the action is `orchestrate`. |
| PR-002 | HIGH | IN-SCOPE | G right-sizing | E-01 action text (three runs, three surfaces) | E-01 bundled graduation, review and orchestrate runs, each with its own assertions and evidence. | Overall:Low | FIXED | Split into E-01 (Run A), E-06 (Run B), E-07 (Run C) via `aw ipd sync`; V-06/V-07 added. |
| PR-003 | HIGH | IN-SCOPE | E seams | `initialize_run_core` calls `enforce_orchestrator_probe_gate` without `asker`; `probe_orchestrator` resolves `ask_orchestrator_probe` at call time; `38zij-cin49` E-04 | No mechanism stated for injecting the probe into full runs, and no answer format, so a scripted "contains executions" would be classified `unknown` by `66zag-kat16`'s strict parser. | Overall:Low | FIXED | Patch `runner_shared.ask_orchestrator_probe`; double answers in the sentinel plus `QUOTE:` format decided from the excerpt; docstring states it proves plumbing, not model judgement. |
| PR-004 | HIGH | IN-SCOPE | E fidelity | all existing graduation tests pass `--no-isolate-worktree`; `test_quarantine_lane_preserved_on_failure` | Lane preservation (E-02) and "backlog item graduated on main" need isolation; following the existing pattern would make them vacuous. | Overall:Low | FIXED | Isolation kept on; main-tree vs lane assertions stated. |
| PR-005 | HIGH | IN-SCOPE | E correctness | `11wiv-nen26` E-02 ("re-asks because the edited orchestrator's coverage fingerprint changed"); `58qop-muj91` E-02; `11wiv-nen26` E-03 | Probe counts: E-02's unchanged correction reuses the recorded `fail` (1 call, unstated); Run B counted only "run start" though Order 07's post-review re-check also runs. | Overall:Low | FIXED | E-02 asserts 1 call; Run B asserts 0 over the whole run; Run C 0 at start and retirement. |
| PR-006 | HIGH | IN-SCOPE | E correctness | `38tuz-foh82` E-01; `24fod-sut42` E-06; `38zij-cin49` E-01; `58qop-muj91` E-02 | E-05 demanded "the same finding code" on five surfaces, but production and retirement wrap findings in their own codes (`BACKLOG-GRADUATE-SET`, `finalize-refused`): unsatisfiable as written. Surface (5) also had no stated seam. | Overall:Low | FIXED | Same inner code on setter/lint/check, same quote and subject on all five, surface codes on (4)/(5); (5) via `DispatchRunCase`/`make_run` with Order 04's `asker`. |
| PR-007 | MEDIUM | IN-SCOPE | E observability | `11wiv-nen26` E-03 records the code only via `record_refusal` | "`IPD-REVIEW-ORCHESTRATOR-READY` passed" is not an observable event. | Overall:Low | FIXED | Observed as no such refusal plus `reviewed` status. |
| PR-008 | MEDIUM | IN-SCOPE | G sequencing | E-01..E-05 exercise `11wiv-nen26`, `27kob-kox26`, `38tuz-foh82`, `38zij-cin49`, `24fod-sut42`, `66zag-kat16` | Those were reached only transitively through `61faj-cof29`/`81qib-foj41`. | Overall:Low | FIXED | All declared in `- Item-Dependencies:`; gate names the omitted ones and why. |
| PR-009 | MEDIUM | IN-SCOPE | G conventions | `_make_test_repo` (no install); `pyproject.toml` `slow` marker; `conftest.py` 60 s/240 s guards; `_HOSTS` loop | `--records-backend repository` named for a harness that runs no install; OQ-01 cited a nonexistent "slow threshold"; only one host covered. | Overall:Low | FIXED | Convention corrected; OQ-01 sets 30 s per test; both hosts in every runner scenario. |
| PR-010 | MEDIUM | UNDER-SCOPE | G checklist / contract | V-01..V-05; gate | V-items lacked per-host, per-run concrete evidence (mutation detail, structure grep command, baseline timing); gate lacked scope fence, honesty rule and resolved-OQ statement. | Overall:Low | FIXED | V-items rewritten with concrete pasted evidence; gate contract completed; "do not weaken an assertion" rule added. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|----|----------|--------|-------------------------|-------|------------|
| D-1 | How does Run C reach `orchestrate`? | Approve the orchestrator with `--by-human` in the fixture | `--full-auto` (adds an auto-approve dependency on `- Readiness:`, which the test would have to forge) | `runner_shared.initial_queue_status`; AGENTS.md attestation rule | yes |
| D-2 | What does five-surface parity compare? | Inner code on three surfaces, quote and subject on five | demand one outer code (unsatisfiable) | child contracts cited in PR-006 | yes |
| D-3 | Slow threshold for OQ-01 | 30 s wall per test, mark the test not the file | mark the whole file; no threshold | no repo threshold exists; `conftest.py` guards | yes |
| D-4 | How is the probe injected into full runs? | Patch `runner_shared.ask_orchestrator_probe` | add an `asker` parameter to `initialize_run` (production change, out of scope) | `38zij-cin49` E-04 precedent; `tests/test_orchestrator_shape_gate.py` | yes |
