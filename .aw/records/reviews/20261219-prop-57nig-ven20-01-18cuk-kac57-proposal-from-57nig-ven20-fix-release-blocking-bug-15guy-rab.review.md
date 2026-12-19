---
subject: 18cuk-kac57
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/18cuk-kac57.jsonl; use `aw show 18cuk-kac57`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 18cuk-kac57

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal` | One long sentence using `::Class::method`, naming `57nig-ven20 (testeff2-04)` without explaining it and omitting backlog bug `15guy-rab31` | Short complete sentences using `path::Class.method`, naming release-blocking backlog bug `15guy-rab31`, and explaining `57nig-ven20` as Order 04 in Set `testeff2` | Technical writing Req 2, Section 11.1 citations, and provenance (`PR-002`, `PR-005`) |
| `E-01`, `V-01`, `## Proposed changes` | Used pytest node-ID `::Class::method` for Python code citations | Uses `path::Class.method` for Python code citations | Code citation convention (`PR-005`) |
| `E-02` | Expected outcome omitted bare `python3 -m pytest` check demanded by `V-02` | Expected outcome requires both explicit `tests/test_packaging_distribution.py` (0 failures, 0 errors, parity test not skipped) and bare `python3 -m pytest` (0 failures) | Align `E-02` outcome with `V-02` (`PR-004`) |
| `## Project conventions discovered (Step 0)` | Stated `tests/test_packaging_distribution.py` carries `@pytest.mark.slow` | States that bare `python3 -m pytest` selects only `@pytest.mark.core` (`conftest.py::pytest_collection_modifyitems`), that `tests/test_packaging_distribution.py` carries neither `core` nor `slow`, and cites `agent_workflows/model_compare.py::main` | False repository claim (`PR-001`) |
| `## Findings` F-01 | Cited `fc49bd523` as `main` without relationship to reviewed `HEAD`, omitted `15guy-rab31` | Clarifies `fc49bd523` as authoring base ancestor of reviewed `HEAD` `1fc7fb32e`, cites `15guy-rab31`, and adds static verification anchors | Factual accuracy and provenance (`PR-002`, `PR-005`) |
| `## Deferred / out of scope (with reason)` | Listed `tests/test_ipd_scope_cli.py` with prose-only reference to `83xaf-kiw37` (no typed `- Carrier:` subfield) | Adds typed `- Carrier: 83xaf-kiw37` for the `tests/test_ipd_scope_cli.py` failures and notes stale three-script prose comments with `- Carrier-Declined:` | Satisfies `check.ipd-uncarried-obligation` at `review-finalize` and makes scope boundary explicit (`PR-005`, `PR-006`) |
| `## Scope check`, `V-02` | Permitted only `tests/test_packaging_distribution.py` and the plan file in commit stat; used test method name as bare pass bar without non-skip guard | Requires pinned `[console_scripts]` parity behavior with test name as a re-derived pointer and non-skipped `PASSED`; also permits implicitly allowed `.aw/records/meta/18cuk-kac57.jsonl` | R2 re-derivation convention and implicit lifecycle allowance (`PR-004`) |
| `## Spec / documentation sync` | Named `tools/README.md` without heading anchor | Cites `tools/README.md#aw-model-compare (side-by-side model comparison harness)` | Section 11.1 Markdown anchor (`PR-005`) |
| `## Approval and execution gate` | Omitted resolved-open-questions precondition and honesty rule; phrased `aw ipd finalize` vs. runner lane ambiguously | Adds resolved-open-questions precondition, hard-MUST paste-actual-runner-output honesty rule, `--scope-reason` wording, and explicit conditional runner vs. hand-run `aw ipd finalize` ownership forbidding raw `git mv` | Required execution contract (`PR-003`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguity remains. `IPD-M109` info advisory notes that runner-minted setid `prop-57nig-ven20` is 16 characters (<= 14 preferred, <= 24 accepted). | None | None | strong |

### Step T

1. No. The plan updates one expected dictionary entry in `tests/test_packaging_distribution.py` to match the already-shipped `[project.scripts]` table in `pyproject.toml`. It changes no spec, CLI option, output format, file format, or configuration key.
2. No. It touches none of the guarded modules (`leak_sanitizer.py`, `local_leaks.py`, `git_commit_helper.py`, `commit_lock.py`, `lane_containment.py`, `egress_policy.py`, `host_sandbox_profile.py`).
3. No. Two execution items in two task groups touching one work file.
4. Yes. `scope_paths` is `["tests/test_packaging_distribution.py"]` (inspected via `aw show 18cuk-kac57` and `.aw/records/meta/18cuk-kac57.jsonl`).
5. No. A wrong dictionary entry fails the packaging test immediately and visibly, and the one-line edit is trivially reversible via `git revert`.
- Selected tier: `standard` (matching the plan's size assessment and its release-blocking bug scope under `15guy-rab31`).

AW-TIER: standard

### Step R1

- Checked: `tests/test_packaging_distribution.py` (module docstring lines 9-13, `WheelPackagingDistributionTests.test_wheel_registers_three_console_scripts` lines 235-259 listing four expected scripts without `aw-model-compare`, no `@pytest.mark.slow` and no `@pytest.mark.core`), `pyproject.toml` (`[project.scripts]` lines 141-147 declaring five scripts including `aw-model-compare = "agent_workflows.model_compare:main"`), `agent_workflows/model_compare.py::main` (line 2627), commit `b0b65d470` (added `aw-model-compare` to `pyproject.toml` and `tools/README.md`), commit `fc49bd523` (ancestor of `HEAD` `1fc7fb32e`, only plan-drafting commits since), `conftest.py::pytest_collection_modifyitems` (core-tier filter applies only to bare invocations), `python3 -m pytest --collect-only tests/test_packaging_distribution.py` (11 tests collected without `-m ""`), `tools/README.md` (line 542 `## aw-model-compare (side-by-side model comparison harness)`), `tests/test_packaging.py` (no console-scripts assertions), `agent_workflows/ipd_lifecycle.py::_is_implicitly_allowed` (plan file and own metadata log are implicitly in scope), backlog `15guy-rab31` (`open`, `work_kind: bug`, `priority: high`, `blocks_release: next`), plan `57nig-ven20` (`approved`, Order 04 in Set `testeff2`), plan `83xaf-kiw37` (`reviewed`, backlog `82tad-xar27`, owns the `tests/test_ipd_scope_cli.py` failures), and `.aw/records/meta/18cuk-kac57.jsonl`.
- Found false `@pytest.mark.slow` claim in `## Project conventions discovered (Step 0)` (`PR-001`), missing `from_backlog` / `blocks_release` / `work_kind` provenance in `.aw/records/meta/18cuk-kac57.jsonl` (`PR-002`), and stale/non-canonical citations (`PR-005`). All resolved in place.

### Step R2

- Checked: E/V bijection (`E-01` to `V-01`, `E-02` to `V-02`), `scope_paths`, `item_dependencies: none`, every `V-*` evidence demand, `## Approval and execution gate`, `## Open questions`, and deterministic lint checkpoints.
- Bijection holds. `item_dependencies: none` is accurate: `18cuk-kac57` has no prerequisite plans, and `83xaf-kiw37` touches only `tests/test_ipd_scope_cli.py`.
- `## Approval and execution gate` lacked the resolved-open-questions precondition, the hard-MUST honesty rule, and explicit conditional runner vs. hand-run `aw ipd finalize` ownership (`PR-003`). Fixed in place.
- `V-02` used the test function name as a bare pass bar without non-skip wording and omitted implicitly allowed `.aw/records/meta/18cuk-kac57.jsonl` from commit-stat validation, while `E-02` Expected outcome omitted bare `python3 -m pytest` (`PR-004`). Fixed in place.
- No disguised human preconditions (`IPD-Q502`).
- Lint: `aw ipd lint --phase author --agent` before edits returned `outcome: clean`, exit 0, 0 errors, 0 warnings, 1 `IPD-M109` info advisory. Initial `--phase review-finalize --agent` flagged `check.ipd-uncarried-obligation` on `## Deferred / out of scope (with reason)` because the deferred `tests/test_ipd_scope_cli.py` row lacked a typed `- Carrier:` subfield (`PR-006`). After adding typed `- Carrier: 83xaf-kiw37` and `- Carrier-Declined:`, `aw ipd lint --phase review-finalize --agent` returned `outcome: clean`, exit 0, 0 errors, 0 warnings, 1 `IPD-M109` info advisory.

### Step R3

- Checked (full form): the plan edits one dictionary entry in a local packaging test that builds a wheel into a temporary directory. No identity, authorization, secret, trust-boundary input, outbound network call, privilege boundary, or sensitive data path is involved. Commits use path-scoped `aw commit` in an isolated worktree with no push. No finding.

### Step R4

- Checked: correctness (`expected` matches all five entries in `pyproject.toml` `[project.scripts]`, and `agent_workflows/model_compare.py::main` exists), anti-regression (exact `dict` equality against wheel `entry_points.txt` `[console_scripts]` stays intact and no assertion is weakened), tests (explicit packaging suite with non-skip parity check plus bare core suite), KISS (minimal one-line dictionary update; no production code change; no unnecessary diagram per technical-writing Req 12(c)), right-sizing (`E-01` is one focused concern in one file; `E-02` is validation and commit), and spec/documentation sync (`tools/README.md` already documents `aw-model-compare`).
- Release-gate preservation (I-07): `18cuk-kac57` fixes open release-blocking bug `15guy-rab31` (`blocks_release: next`, `work_kind: bug`) but lacked `from_backlog`, `blocks_release`, and `work_kind: bug` in its metadata log (`PR-002`). Fixed on `18cuk-kac57` via `aw ipd set to-review`.

### Step S5

- Checked: `## Open questions` (none), findings raised in Round 1, and whether any decision requires human input.
- All six findings (`PR-001` through `PR-006`) have Low remediation risk across all axes and were fixed in place. Zero findings remain `OPEN` or `DEFERRED`, so no blocking escalation is required.
- Two reversible scope-boundary judgement calls (`D-1`, `D-2`) were resolved from repository evidence and recorded in `### Decisions`. Neither is irreversible; no human question is needed, and the outcome file records `"questions": []`.

### Step S6

- Checked: whether review edits added or removed `E-*` or `V-*` items, changed `scope_paths` or `item_dependencies`, or introduced new questions or structural ambiguities. None of those occurred. One review pass is sufficient.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | MEDIUM | IN-SCOPE | Factual accuracy (R1) | `.aw/records/plans/pending/20261219-prop-57nig-ven20-01-18cuk-kac57-proposal-from-57nig-ven20-fix-release-blocking-bug-15guy-rab.ipd.md:33`; `tests/test_packaging_distribution.py:12`; `conftest.py::pytest_collection_modifyitems` | Plan stated that `tests/test_packaging_distribution.py` carries `@pytest.mark.slow`. The file is deliberately not marked `slow` (docstring line 12); bare `python3 -m pytest` deselects it because `conftest.py::pytest_collection_modifyitems` selects only `@pytest.mark.core` on bare runs, and explicit-path runs collect all 11 tests even without `-m ""`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced the convention bullet in `## Project conventions discovered (Step 0)` with the verified core-tier filter and marker facts. |
| PR-002 | HIGH | UNDER-SCOPE | Release-gate and backlog provenance (R2/R4, I-07) | `.aw/records/meta/18cuk-kac57.jsonl:1`; `.aw/records/meta/15guy-rab31.jsonl:1`; plan `## Agent Proposal from 57nig-ven20` | Plan fixes open release-blocking backlog bug `15guy-rab31` (`work_kind: bug`, `blocks_release: next`) but carried `work_kind: followup`, no `from_backlog`, and no `blocks_release`, disconnecting it from release-gate preservation (I-07) and carrier lookup (`check_engine.find_from_backlog_plans`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Linked `from_backlog: 15guy-rab31`, `blocks_release: next`, and `work_kind: bug` on `18cuk-kac57` via `aw ipd set to-review`, and cited `15guy-rab31` in `## Goal` and `## Findings` (leaving `15guy-rab31` untouched outside review scope; `D-2`). |
| PR-003 | MEDIUM | UNDER-SCOPE | Execution contract (R2/S7) | `.aw/records/plans/pending/20261219-prop-57nig-ven20-01-18cuk-kac57-proposal-from-57nig-ven20-fix-release-blocking-bug-15guy-rab.ipd.md` `## Approval and execution gate` | Gate omitted the resolved-open-questions precondition and the hard-MUST paste-actual-runner-output honesty rule, and phrased lifecycle finalization ambiguously instead of distinguishing managed runner lane ownership (stop after commit) from hand-run `aw ipd finalize` (forbidding raw `git mv`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Approval and execution gate` with resolved-open-questions precondition, honesty rule, `--scope-reason` wording, and conditional runner vs. hand-run `aw ipd finalize` ownership forbidding raw `git mv`. |
| PR-004 | MEDIUM | IN-SCOPE | Validation evidence (R2 re-derivation and implicit scope) | `.aw/records/plans/pending/20261219-prop-57nig-ven20-01-18cuk-kac57-proposal-from-57nig-ven20-fix-release-blocking-bug-15guy-rab.ipd.md` `E-02`, `V-02`; `agent_workflows/ipd_lifecycle.py::_is_implicitly_allowed` | `V-02` used the test function name as a bare pass bar without requiring re-derivation or guarding against `SkipTest`, required `git show --stat HEAD` to omit the implicitly allowed `.aw/records/meta/18cuk-kac57.jsonl`, and `E-02` Expected outcome omitted bare `python3 -m pytest`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `V-02` to require the pinned `[console_scripts]` parity behavior with the test name as a re-derived pointer and non-skipped `PASSED`, allowed `.aw/records/meta/18cuk-kac57.jsonl` in commit stats, and aligned `E-02` Expected outcome with `V-02`. |
| PR-005 | LOW | IN-SCOPE | Citations and reference clarity (P/R1) | `.aw/records/plans/pending/20261219-prop-57nig-ven20-01-18cuk-kac57-proposal-from-57nig-ven20-fix-release-blocking-bug-15guy-rab.ipd.md` `## Goal`, `E-01`, `## Findings`, `## Proposed changes`, `## Spec / documentation sync`, `V-01` | Python code citations used pytest node-ID `::Class::method` instead of `path::Class.method`; `F-01` cited `fc49bd523` as `main` without noting its relationship to reviewed `HEAD` `1fc7fb32e`; `## Goal` omitted context for `57nig-ven20` and `15guy-rab31`; stale three-script prose comments were undocumented in `## Deferred / out of scope`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Normalized Python citations to `path::Class.method`, clarified `fc49bd523` as authoring base ancestor of `1fc7fb32e`, explained `57nig-ven20` and `15guy-rab31`, cited `tools/README.md` heading anchor, and documented deferred stale prose comments (`D-1`). |
| PR-006 | HIGH | UNDER-SCOPE | Durable carrier obligation (R2, `check.ipd-uncarried-obligation`) | `.aw/records/plans/pending/20261219-prop-57nig-ven20-01-18cuk-kac57-proposal-from-57nig-ven20-fix-release-blocking-bug-15guy-rab.ipd.md` `## Deferred / out of scope (with reason)`; `agent_workflows/ipd_schema.py::CARRIER_FIELDS` | Deferred row for `tests/test_ipd_scope_cli.py` failures named `83xaf-kiw37` only in prose without a typed `- Carrier:` subfield, causing `aw ipd lint --phase review-finalize` to fail closed with `check.ipd-uncarried-obligation` (exit 1). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added typed `- Carrier: 83xaf-kiw37` to deferred row 1 and `- Carrier-Declined:` to deferred row 2; `aw ipd lint --phase review-finalize --agent` now passes with exit 0. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | Should `E-01` rename `test_wheel_registers_three_console_scripts` or update the stale three-script prose comments in `tests/test_packaging_distribution.py` (docstring item 5) and `pyproject.toml` (above `[project.scripts]`), as backlog `15guy-rab31` mentions as optional? | Keep `E-01` scoped strictly to updating `expected` in `test_wheel_registers_three_console_scripts`; keep the method name unchanged and defer stale prose comments out of scope. | Rename the test method and update the docstring and `pyproject.toml` comment (widening `scope_paths` to `pyproject.toml`). | Plan `E-01` intentionally preserves the method name for existing references; keeping `scope_paths` to `tests/test_packaging_distribution.py` avoids unnecessary churn to unblock `57nig-ven20`. | yes |
| D-2 | Should this review also transition open backlog item `15guy-rab31` to `graduated` when linking `18cuk-kac57` to it? | No. Link `from_backlog: 15guy-rab31`, `blocks_release: next`, and `work_kind: bug` on `18cuk-kac57` only; leave `15guy-rab31` untouched. | Transition `15guy-rab31` to `graduated` during plan review. | Plan-review scope ledger (`plan-review.md` Step 0.1, `steps/_kernel.md`) restricts edits to eligible plans and their own metadata/review records; `15guy-rab31` is not a candidate. | yes |
