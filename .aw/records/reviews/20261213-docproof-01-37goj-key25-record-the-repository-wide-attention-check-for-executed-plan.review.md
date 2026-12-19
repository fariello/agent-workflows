---
subject: 37goj-key25
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/37goj-key25.jsonl; use `aw show 37goj-key25`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 37goj-key25

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `E-02`, `## Findings` F-09, `## Deferred / out of scope`, `V-02` | Described backlog `98reg-neb32` as `open` without citing reviewed plan `70xoh-mug42` | Notes `98reg-neb32` was open at authoring and is now `graduated` to reviewed plan `70xoh-mug42` (Set `idproof`), and cites `70xoh-mug42` alongside `98reg-neb32` | Accurate live status and cross-plan coordination (`PR-001`) |
| `E-04`, `V-04` | `E-04` depended only on `E-02` and omitted `aw sanitize --agent` and `aw commit`; `V-04` omitted post-commit `git show --stat HEAD` | `E-04` depends on `E-02, E-03`, runs `aw sanitize --agent`, and commits via `aw commit 37goj-key25 -- <paths>`; `V-04` checks 0 failures/0 errors and `git show --stat HEAD` | Complete checklist and commit evidence (`PR-003`, `PR-005`) |
| `## Required tests / validation`, `V-02` | Checked only `git diff --stat <E-01 HEAD>..HEAD` on `80dew-xag29` and filtered `aw research check-refs --agent` by path without noting JSON worktree-prefix shape | Adds `git status --short` alongside `git diff --stat` (so uncommitted edits cannot escape) and specifies filtering the JSON `diagnostics` list by the new record's filename (count `0`) | Uncommitted-edit blind spot and worktree-prefixed `check-refs` JSON format (`PR-002`) |
| `## Approval and execution gate` | Stated `41yat-gen18` stays `open`; omitted isolated-worktree rule, `aw ipd lint --phase pre-transition` check, raw `git mv` ban, and implicit `.aw/records/meta/37goj-key25.jsonl` | Corrects `41yat-gen18` to `graduated`; adds isolated worktree, hard-MUST honesty wording, `aw ipd lint --phase pre-transition`, raw `git mv` ban, and implicit metadata-log allowance | Accurate backlog status and complete execution contract (`PR-001`, `PR-004`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguity remains. The two `IPD-C802` em-dash advisories are in the scaffold's standard validation-rule paragraph, not authored prose. | None | None | strong |

### Step T

1. No. The plan records attention-check evidence in a new research findings document, cites or files carriers for failing attention findings, and verifies that prerequisite plan `41cas-tex81`'s prompt rule covers the `80dew-xag29` case. It changes no code, spec, CLI option, or workflow.
2. No. `scope_paths` covers only record globs under `.aw/records/research/`, `.aw/records/backlog/open/`, and `.aw/records/meta/`.
3. No. Four execution items in two task groups operating on records only.
4. Yes. `scope_paths` is `[".aw/records/research/*-docproof-*-doc-plan-attention-evidence.findings.md", ".aw/records/backlog/open/*.backlog.md", ".aw/records/meta/*.jsonl"]` (`.aw/records/meta/37goj-key25.jsonl`).
5. Moderate. This plan carries `blocks_release: next` for backlog bug `41yat-gen18`, so a false-pass verification or an accidental mutation of executed plan `80dew-xag29` or another plan's lane would compromise audit provenance or release gating.
- Selected tier: `standard` (matches `- Size assessment: standard` and release-blocking audit scope).

AW-TIER: standard

### Step R1

- Checked: backlog `41yat-gen18` (`graduated`, `graduated_to: docproof`, `blocks_release: next`), executed plan `80dew-xag29` (`executed`, `V-04` lines 135-138, `.aw/records/meta/80dew-xag29.jsonl` seq 10-12 recording `run-20261213T033531Z-1179233` and `scope_result: within`), commits `c34035abb` and `bcbeca989` (both ancestors of `HEAD`), plan `41cas-tex81` (`reviewed`, `E-04`/`E-05` explicitly cover other lanes' `aw attention --check` exit 1 and add `tests/test_prompt_required_evidence.py`), backlog `66ben-dap73` (`graduated`), backlog `98reg-neb32` (`graduated` to reviewed plan `70xoh-mug42` in Set `idproof`), executed plan `79soz-mad25`, pending plan `85suh-gof99` (`approved`), executed plan `39zuj-qah75`, spec `41tav-mey84` (`implemented`), `agent_workflows/artifact_core.py::drift_exit_code`, `agent_workflows/attention.py::lane_drift_severity`, `agent_workflows/ipd_lint.py::check_checkpoint`, `agent_workflows/runner_shared.py` (`has_verifier_test_evidence`, `integration_is_earned`, `SuiteCheckResult`, `build_prompt`, `build_verifier_prompt`, `OC_HOST_LABELS`), `agent_workflows/verifier_corroboration.py` (observational by recorded design), `tests/test_suite_cache.py::test_rendered_prompts_contain_aw_suite`, `aw research new` dry run (writes `.aw/records/research/20261219-docproof-01-<id6>-doc-plan-attention-evidence.findings.md`, verified matching `scope_paths` via `ipd_lifecycle._scope_match`), `aw research check-refs --agent` (single JSON object with 383 pre-existing diagnostics and worktree-prefixed locations), `aw backlog new --help`, `aw backlog check --agent` (clean, exit 0), and `aw attention --check 80dew-xag29` (exit 0).
- Found stale status descriptions for `41yat-gen18` and `98reg-neb32` (`PR-001`) and worktree-prefixed JSON structure of `aw research check-refs --agent` (`PR-002`). Fixed in place.

### Step R2

- Checked: E/V bijection (`E-01`..`E-04` to `V-01`..`V-04`), `scope_paths` (verified glob match against `aw research new` dry-run path), `item_dependencies: executed:41cas-tex81`, every `V-*` evidence demand, `## Deferred / out of scope` typed carriers (`41cas-tex81`, `85suh-gof99`, `98reg-neb32`, and three `Carrier-Declined` rows), `## Approval and execution gate`, `## Open questions`, and deterministic lint checkpoints.
- Bijection holds and `aw ipd lint --phase author --agent` and `--phase review-finalize --agent` both returned `outcome: clean`, exit 0, 0 errors, 0 warnings, 2 scaffold `IPD-C802` info advisories.
- Found uncommitted-edit blind spot in `V-02` (`PR-002`), missing `E-04` commit/sanitize step and `V-04` commit-stat evidence (`PR-003`), missing `E-03` dependency on `E-04` (`PR-005`), and minor execution-contract omissions in `## Approval and execution gate` (`PR-004`). All fixed in place.
- No disguised human preconditions (`IPD-Q502`).

### Step R3

- Checked (full form): the plan creates a findings record (and optionally a backlog item), redacts any absolute local paths to repo-relative or `<repo>`, runs `aw sanitize --agent` (`check-local-leaks`) before committing, forbids editing executed history (`80dew-xag29`) or disturbing other lanes, and commits path-scoped via `aw commit` with no push. No security or privacy finding.

### Step R4

- Checked: correctness (`41cas-tex81` E-04/E-05 match every check in `E-04`; `aw research new`, `aw backlog new`, `aw attention --check`, `aw backlog check`, and `aw research check-refs --agent` all verified), anti-regression (immutability of `80dew-xag29` enforced by both `git status --short` and `git diff --stat`; fail-closed `E-04`/`V-04` keeps `41yat-gen18` open if `41cas-tex81` misses coverage), testing (`tests/test_prompt_required_evidence.py` and `tests/test_suite_cache.py`), KISS (no duplicate code change; relies on `executed:41cas-tex81`), right-sizing (4 focused E-items in 2 task groups), and spec/doc sync (`41tav-mey84` unchanged).

### Step S5

- Checked: `OQ-01` and `OQ-02` (both `Blocking: no`, `Status: resolved`, `Owner: plan author`) and all five Round 1 findings (`PR-001`..`PR-005`).
- All five findings had Low remediation risk and were fixed in place. Zero findings remain `OPEN` or `DEFERRED`, and zero blocking questions remain.
- One reversible judgement call (`D-1`: confirm no duplicate code change is needed beyond `executed:41cas-tex81`) is recorded in `### Decisions`. No human decision is needed; the outcome file records `"questions": []`.

### Step S6

- Checked: whether review edits added or removed `E-*` or `V-*` items, changed `scope_paths` or `item_dependencies`, or introduced new questions or structural ambiguities. None of those occurred. One review pass is sufficient.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | MEDIUM | IN-SCOPE | Reference accuracy (R1) | `.aw/records/plans/pending/20261213-docproof-01-37goj-key25-record-the-repository-wide-attention-check-for-executed-plan.ipd.md` `## Findings` F-09, `## Deferred / out of scope`, `## Approval and execution gate`; `.aw/records/meta/41yat-gen18.jsonl:2`; `aw show 98reg-neb32 --history` | Gate stated backlog `41yat-gen18` stays `open`, but it is `graduated` (`graduated_to: docproof`). F-09 and `## Deferred / out of scope` listed `98reg-neb32` as `open`, but it is now `graduated` to reviewed plan `70xoh-mug42` (Set `idproof`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated gate to `graduated`; updated F-09, `## Deferred / out of scope`, `E-02`, and `V-02` to record `98reg-neb32` as graduated to `70xoh-mug42` and cite `70xoh-mug42`. |
| PR-002 | MEDIUM | IN-SCOPE | Validation evidence accuracy (R1/R2) | `.aw/records/plans/pending/20261213-docproof-01-37goj-key25-record-the-repository-wide-attention-check-for-executed-plan.ipd.md` `V-02`, `## Required tests / validation`; live `aw research check-refs --agent` output | `V-02`'s `git diff --stat <E-01 HEAD>..HEAD` on `80dew-xag29` misses uncommitted working-tree edits, and `aw research check-refs --agent` outputs one JSON object with 383 pre-existing diagnostics whose worktree locations are prefixed `.aw/worktrees/<lane>/`, making naive path filtering fragile. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `git status --short` alongside `git diff --stat` in `V-02` and specified filtering the JSON `diagnostics` list by the new record's filename (count `0`) in `V-02` and `## Required tests / validation`. |
| PR-003 | MEDIUM | UNDER-SCOPE | Checklist and commit evidence (R2) | `.aw/records/plans/pending/20261213-docproof-01-37goj-key25-record-the-repository-wide-attention-check-for-executed-plan.ipd.md` `E-04`, `V-04` | None of `E-01`..`E-04` instructed running `aw sanitize --agent` or committing via `aw commit 37goj-key25 -- <paths>`, and `V-04` did not verify the final commit with `git show --stat HEAD`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `aw sanitize --agent` and path-scoped `aw commit 37goj-key25 -- <paths>` to `E-04`, and added `git show --stat HEAD` (permitting `.aw/records/meta/37goj-key25.jsonl`) and 0-errors check to `V-04`. |
| PR-004 | LOW | IN-SCOPE | Execution contract (R2/S7) | `.aw/records/plans/pending/20261213-docproof-01-37goj-key25-record-the-repository-wide-attention-check-for-executed-plan.ipd.md` `## Approval and execution gate`; `.aw/system/workflows/plan-review/steps/s7-finalize.md` | Gate omitted the isolated-worktree requirement, `aw ipd lint --phase pre-transition` check, raw `git mv` ban, hard-MUST honesty phrasing, and implicit `.aw/records/meta/37goj-key25.jsonl` allowance. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added those clauses to `## Approval and execution gate`. |
| PR-005 | LOW | IN-SCOPE | Step dependency ordering (R2) | `.aw/records/plans/pending/20261213-docproof-01-37goj-key25-record-the-repository-wide-attention-check-for-executed-plan.ipd.md` `E-04` | `E-04` declared `Depends on: E-02`, omitting `E-03` even though `E-03` also edits the findings record and may file backlog items before `E-04` runs `aw sanitize --agent` and commits. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-04` to `Depends on: E-02, E-03`. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | Should `37goj-key25` add a code change of its own rather than depending on `executed:41cas-tex81` and confirming coverage in `E-04`? | No. Keep `item_dependencies: executed:41cas-tex81` and fail-closed verification in `E-04`/`V-04`. | Duplicate `41cas-tex81`'s prompt change here, or add a deterministic nonzero-exit refusal gate. | `41cas-tex81` E-04/E-05 already add the prompt rule naming other lanes' `aw attention --check` exit 1 plus `tests/test_prompt_required_evidence.py`; `agent_workflows/verifier_corroboration.py` is observational by recorded design (`GUIDING_PRINCIPLES.md` P15); `E-04`/`V-04` fails closed if coverage is missing. | yes |
