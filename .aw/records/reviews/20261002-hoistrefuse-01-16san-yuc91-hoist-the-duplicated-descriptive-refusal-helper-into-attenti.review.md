---
subject: 16san-yuc91
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/16san-yuc91.jsonl; use aw show 16san-yuc91; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: plan 16san-yuc91

## Round 1

Reviewed at HEAD `99d432546` in an isolated review lane. The plan was committed and byte-identical to the lane
input, so no pre-review snapshot was needed. `aw ipd lint --phase author --agent` was clean before semantic
review, and `--phase review-finalize` was clean after revision.

Re-verified (gitignored probe, no production edit):
- `def _refuse_unsafe_descriptive` at `agent_workflows/backlog.py:772`, `agent_workflows/specs.py:35` and
  `agent_workflows/status_set.py:1878` (which delegates to backlog via a function-local import). There is also a
  function-local `from agent_workflows.specs import _refuse_unsafe_descriptive` at `agent_workflows/releases.py:1367`,
  with two calls passing `""`.
- Cross product of the 8 real verbs, 2 modes and 12 values (the plan's 9 plus `"a\x85b"`, `"\ta"`, `"a\u2028b"`):
  the three helpers diverged 14 times, every divergence at `verb=""`.
- `attention_contract` imports only `re`, `typing` and `lifecycle_dirs` (`agent_workflows/attention_contract.py:42-45`).
  `releases.py:22` already imports it as `A`.
- `python3 -m pytest -o addopts="" tests/test_backlog_descriptive_safety.py tests/test_specs_releases_descriptive_safety.py tests/test_status_set_descriptive_safety.py`
  -> `53 passed`.
- `aw releases new --dir <scratch> --version $'a\nstatus: shipped' --summary x` -> `aw releases new: --version must not contain embedded newlines`.
- Carriers resolve: `69tiw-paf53` (open backlog), `70muw-kiw26` (pending plan), `14sam-yet97` (graduated).

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|----|----------|-------|------|----------|---------|------------------|----------|------------|
| PR-001 | HIGH | IN-SCOPE | E. Testing (proof of preservation) | E-03 to E-05 alias every route to one function; E-06/V-03..V-05 compared routes "against the E-01 baseline" while E-01 only asserts live-route agreement | After the hoist, all four routes call the same function, so comparing one route to another is tautological. The only real pre-hoist record was transient pasted output, so the tests themselves could not detect a body changed during the move. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-01 now freezes the baseline as an 18-row literal suffix table in the test file, captured from the unmodified `specs` copy. Every later assertion and V-item compares against that table, never route against route. |
| PR-002 | MEDIUM | IN-SCOPE | E. Test lifecycle | E-01 "pinning that `backlog` emits the leading `': '`" | E-01's empty-verb assertion describes pre-hoist state. Kept in the committed file, it fails after E-03 by design, which would leave the new test file red. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | It now lives in its own named test that E-06 replaces with the post-hoist unprefixed pin. Its pre-hoist pass is pasted in V-01 as the record. |
| PR-003 | LOW | IN-SCOPE | G. Doc sync carried in an E-item | `specs.py:30` banner "ported from backlog 68gev-woh89"; plan's Spec/documentation sync | The Spec/documentation sync section required updating the banner at E-04, but E-04 never said to. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added to E-04. |
| PR-004 | LOW | IN-SCOPE | G. Live-artifact criterion | V-06 (b) | The full-suite check had no baseline to compare against, and the tree may not be all-green. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Failing node ids are now compared against a bare run made before any edit. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|----|----------|--------|-------------------------|-------|------------|
| D-1 | How should the pre-hoist behavior be frozen so post-hoist tests are not tautological? | A literal `(bound_length, value) -> suffix` table, with each verb applied as a prefix | A full 8x2x9 literal table (exact but bulky); a pickled snapshot file (adds an undeclared fixture path) | Probe shows the message depends on the verb only through its prefix (0 nonempty-verb divergences); the plan's Scope-Paths allow only the one test file | yes |

## Round 2

Reviewed at HEAD `fe2ee961c` in an isolated review lane; plan committed and byte-identical to the lane input
(sealed manifest sha matches), so no pre-review snapshot. `aw ipd lint --phase author --agent` clean before
semantic review; `--phase review-finalize` clean after revision.

Re-verified:
- Five definitions of `_refuse_unsafe_descriptive`: `backlog.py:784`, `specs.py:35`, `status_set.py:2182`
  (delegates to backlog), and NEW `research_cmd.py:163` (from executed plan `70muw-kiw26`), which probes
  `getattr(attention_contract, "refuse_unsafe_descriptive", None)` and falls back to `backlog`.
  `releases.py:1370` still does the function-local `from agent_workflows.specs import`.
- Probe over 11 verbs (incl. the three `aw research *` verbs and `""`) x 2 modes x 12 values across the four live
  routes: `nonempty 0 empty 14`. The plan's no-message-change premise holds for the research route too.
- `python3 -m pytest -o addopts="" -q` over the backlog, specs/releases, status_set, research and bidi safety
  files -> `96 passed in 9.81s`.
- Scratch `aw releases new --version $'a\nstatus: shipped' --summary x` -> `aw releases new: --version must not
  contain embedded newlines`, rc=2.
- `attention_contract` imports only `re`, `typing`, `lifecycle_dirs`; Section 8.8 region `is_safe_descriptive`
  / `validate_gate_ref` precede the workflow-history banner, as E-02 says.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|----|----------|-------|------|----------|---------|------------------|----------|------------|
| PR-005 | MEDIUM | UNDER-SCOPE | C. Architecture / G. Executability | `agent_workflows/research_cmd.py:163` `_refuse_unsafe_descriptive` docstring "Delegates to attention_contract.refuse_unsafe_descriptive if present (IPD 16san-yuc91)"; plan Deferred bullet "Pending plan `70muw-kiw26`" | `70muw-kiw26` has executed and shipped a fifth route that E-02 silently switches onto the shared body, leaving a dead `backlog` fallback and import edge. The plan still treated `70muw-kiw26` as pending, omitted `research_cmd.py` from Scope-Paths, and its baseline and five-route assertions did not cover the research verbs, so a regression on that route would pass every V-item. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added E-07/V-07 (reduce the shim to a plain delegation, fix docstring, keep the name pinned by `tests/test_research_descriptive_safety.py:63`); added `research_cmd.py` to Scope-Paths; E-01 verb set extended and made re-derivable via `rg`; E-06 now covers five routes; Deferred bullet rewritten; F-12 added. |
| PR-006 | LOW | IN-SCOPE | G. Live-artifact criterion | Plan Required tests and V-06(c) "baseline of `53 passed`" | The bar was an authoring-time test count over three files, while two further shipped files (`tests/test_research_descriptive_safety.py`, `tests/test_bidi_control_rejection.py:161` driving `specs._refuse_unsafe_descriptive`) also pin behavior this plan touches. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Required tests and V-06(c) now run five files, compare against a pre-edit run at execution HEAD, and require those files unmodified; F-10 notes the review-time `96 passed` as context only. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|----|----------|--------|-------------------------|-------|------------|
| D-1 | Should the research route be handled in this plan or left to a follow-up? | In this plan (E-07) | Leave as follow-up carrier (rejected: E-02 already changes that route's behavior source, so validation must cover it, and the fallback becomes dead code introduced by this plan's change) | `agent_workflows/research_cmd.py:178` `getattr(_A, "refuse_unsafe_descriptive", None)`; probe `nonempty 0 empty 14` | yes |
