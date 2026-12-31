---
subject: 15jat-tos96
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/15jat-tos96.jsonl; use aw show 15jat-tos96; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: IPD 15jat-tos96

## Round 1

Reviewed `.aw/records/plans/pending/20261231-awgitignore-02-15jat-tos96-re-ignore-python-bytecode-under-aw-system-in-aw-gitignore.ipd.md` in an isolated non-interactive review-sweep lane. The target plan was at `to-review`, committed and unchanged on entry, so the pre-review snapshot commit was skipped. Structural preflight `aw ipd lint --phase author --agent` returned `clean` (exit 0), and `aw check citations` reported 0 unresolved citations across 50 checked. Three findings (`PR-001` `MEDIUM`, `PR-002` `LOW`, `PR-003` `LOW`, all `Overall:Low` Remediation Risk) were identified and fixed in place, leaving zero open questions and zero unfixed findings (verdict: `APPROVE WITH REVISIONS APPLIED`, readiness: `go-pending-approval`, review depth: `standard`).

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal` | Referred to `check.scope-drift` warnings without defining the rule on first use | Explained `check.scope-drift` on first use as out-of-scope file warnings (`check.scope-drift`) | Satisfied Technical Writing Standard Requirement 1 (`PR-003`) |
| `E-03` item 1 | Listed `!/system/**`, `system/layout.json`, and `system/layout.schema.json` in the pre-existing `.aw/.gitignore` fixture body | Added `records/*/untracked/` and `setup-repo-needed.md` to the fixture body so `AwGitignoreLaneTests` runs its non-clobbering survivor check | Aligned fixture with `tests/test_installer.py::AwGitignoreLaneTests.LANES` (`PR-003`) |
| `E-04` item 1 | Specified writing root `.gitignore` with `__pycache__/` and `*.pyc` without mentioning the fixture defaults | Specified preserving `.aw/state/` and `.aw/worktrees/` from `tests/support.py::scope_drift_repo` alongside `__pycache__/` and `*.pyc` | Matched `tests/test_check_scope_drift.py::TestCheckScopeDrift._scope_drift_repo_with_pycache_ignore` (`PR-003`) |
| `## Proposed changes (ordered, validatable)` Mermaid `flowchart TD` | Routed `CheckPyc -- "Yes"` (including from `InsertUnignore`) to `"Idempotent no-op (return False)"` and depicted all non-bytecode `.aw/system/` paths as trackable | Relabeled `CheckPyc -- "Yes"` as `"No bytecode rules added (return False if no other rules changed)"` and included `system/layout.*` in the ignored branch of `GitEval` | Aligned diagram with normative text and `agent_workflows/engine.py::_ensure_aw_gitignore` per Technical Writing Standard Requirement 12(d) (`PR-002`) |
| `V-01`, `V-02` | Required bare `git diff .aw/.gitignore` and `git diff agent_workflows/engine.py` output even though `E-04` step 2 commits all four scope paths before post-execution validation | Required `git show HEAD -- <file>` (or `git diff <file>` before committing) and split long clauses into shorter sentences | Ensured diff evidence is reproducible on the committed HEAD during separate-pass validation (`PR-001`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step T

1. No: the plan does not change a specification, CLI option, output format, configuration key, or public Python API; it adds two subtree-scoped Python bytecode ignore rules to `.aw/.gitignore` and its installer generator.
2. No: declared `scope_paths` contain none of the seven guarded privacy/commit/isolation/sandbox modules, though `.aw/.gitignore` and `agent_workflows/engine.py::_ensure_aw_gitignore` also maintain the leak-containment ignore rules in `.aw/.gitignore`.
3. No: 4 `E-*` items across 4 task groups touching 4 files (`.aw/.gitignore`, `agent_workflows/engine.py`, `tests/test_installer.py`, `tests/test_check_scope_drift.py`).
4. Yes: `scope_paths` explicitly lists all 4 modified files (`.aw/.gitignore`, `agent_workflows/engine.py`, `tests/test_installer.py`, `tests/test_check_scope_drift.py`).
5. Yes: a mistake in `.aw/.gitignore` pattern ordering or `agent_workflows/engine.py::_ensure_aw_gitignore` backfill logic could silently hide tracked `.aw/system/` files or regress `!/system/**` protection and leak-containment rules in every installed repository.

AW-TIER: standard

### Step R1

- Checked: `aw check citations` on the plan (0 unresolved across 50 checked), backlog item `83qiv-hup47`, `.aw/.gitignore`, root `.gitignore`, `agent_workflows/engine.py::_AW_GITIGNORE_TEMPLATE`, `agent_workflows/engine.py::_ensure_aw_gitignore`, `agent_workflows/engine.py::create_setup_artifacts`, `tests/test_installer.py::AwGitignoreLaneTests`, `tests/test_installer.py::AwGitignoreSystemUnignoreTests`, `tests/test_check_scope_drift.py::TestCheckScopeDrift`, `tests/support.py::scope_drift_repo`, `agent_workflows/check_engine.py::check_scope_drift`, `agent_workflows/cli.py::main`, `.aw/system/workflows/assess/tools/scan_secrets.py`, `.aw/system/workflows/setup-repo/tools/normalize_plan_names.py`, and `.aw/system/workflows/plan-review/steps/_findings.md`.
- Verified empirically on this checkout that `git check-ignore -v` currently maps `.aw/system/workflows/assess/tools/__pycache__/scan_secrets.cpython-314.pyc` and `.aw/system/workflows/assess/tools/scan_secrets.pyc` to `.aw/.gitignore:35:!/system/**`, and verified in an isolated temporary Git repository that placing `system/**/__pycache__/` and `system/**/*.pyc` after `!/system/**` and `system/layout.schema.json` re-ignores nested and top-level bytecode paths while preserving `!/system/**` for `_findings.md` and `system/layout.json` ignoring.

### Step R2

- Checked: 1:1 `E-01`..`E-04` to `V-01`..`V-04` bijection, declared `scope_paths` (4 files), `item_dependencies` (`none`), execution contract in `## Approval and execution gate` (all 5 elements present with compliant scope-fence wording and conditional `AW_EXECUTION_ROLE=worker` finalize ownership), runtime-demonstration reachability (`git check-ignore`, `pytest`, `mypy`, `aw check --agent`, `aw attention --check`, `aw sanitize --agent --verbose` all reachable and verified), and absence of disguised prose preconditions (`IPD-Q502`).
- Raised and fixed `PR-001` (`V-01`/`V-02` bare `git diff` commands after `E-04` commits) and `PR-003` (fixture precision in `E-03`/`E-04`).

### Step R3

- Checked: full security and privacy rubric against `.aw/.gitignore`, `agent_workflows/engine.py::_AW_GITIGNORE_TEMPLATE`, `agent_workflows/engine.py::_ensure_aw_gitignore`, and proposed tests.
- No identity, authorization, credential, outbound-call, or leak-containment regressions: all D92 leak-containment rules (`/inbox/*`, `/state/`, `/config/local.json`, `/workflow-artifacts/`, `/worktrees/`, `records/*/untracked/`, `records/runs/`) remain intact, backfill regexes escape constant patterns with `re.escape`, and tests invoke `git` via list arguments without shell interpolation.

### Step R4

- Checked: correctness and idempotence of `_ensure_aw_gitignore` across fresh install, post-`!/system/**` backfill, and pre-`!/system/**` backfill states (including `companion` backend interactions); anti-regression against `tests/test_fresh_target_install_regression.py` and `tests/test_placement_switch_companion_execute.py`; behavioral test coverage without code-pinning; right-sizing (4 focused single-file E-items, no split warranted); and `## Spec / documentation sync` truthfulness across `docs/` and `.aw/records/specs/`.
- Verified no spec or user documentation enumerates a closed list of `.aw/system/` ignore rules that becomes stale.

### Step S5

- Checked: `## Open questions` (`No open questions.`), all 3 findings (`PR-001`..`PR-003`), and the askme three-way sort.
- All 3 findings had `Overall:Low` Remediation Risk and were fixed in place from authoritative repository evidence; zero unfixed findings remain and zero human decisions are required.

### Step S6

- Checked: Pass 1 edits did not add or remove any `E-*`/`V-*` items, did not change `scope_paths` or `item_dependencies`, and introduced no new questions or ambiguities. No Pass 2 re-review is required.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | MEDIUM | IN-SCOPE | R2 (Executability / Concrete Evidence) | `.aw/records/plans/pending/20261231-awgitignore-02-15jat-tos96-re-ignore-python-bytecode-under-aw-system-in-aw-gitignore.ipd.md` (`V-01`, `V-02`, `E-04` step 2) | `V-01` and `V-02` required pasting bare `git diff .aw/.gitignore` and `git diff agent_workflows/engine.py` output, which returns empty output after `E-04` step 2 commits all four scope paths before the separate validation pass. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `V-01` and `V-02` to require `git show HEAD -- .aw/.gitignore` and `git show HEAD -- agent_workflows/engine.py` (or `git diff <file>` before committing) so diff evidence is always reproducible on the committed HEAD. Recommendation strength: strong. |
| PR-002 | LOW | IN-SCOPE | Check P (Technical Writing Requirement 12(d) — Diagram Parity) | `.aw/records/plans/pending/20261231-awgitignore-02-15jat-tos96-re-ignore-python-bytecode-under-aw-system-in-aw-gitignore.ipd.md` (`## Proposed changes (ordered, validatable)` Mermaid `flowchart TD`); `agent_workflows/engine.py::_ensure_aw_gitignore` | The Mermaid flowchart routed `CheckPyc -- "Yes"` (including after `InsertUnignore`) into `"Idempotent no-op (return False)"` even when earlier rules were written, and omitted `system/layout.json` and `system/layout.schema.json` from the ignored branch of `GitEval`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Relabeled the `CheckPyc -- "Yes"` node to `"No bytecode rules added (return False if no other rules changed)"` and updated the `GitEval` decision to include `system/layout.*` alongside `system/**/__pycache__/` and `system/**/*.pyc`. Recommendation strength: strong. |
| PR-003 | LOW | IN-SCOPE | Check P / R2 (Writing Clarity & Fixture Precision) | `.aw/records/plans/pending/20261231-awgitignore-02-15jat-tos96-re-ignore-python-bytecode-under-aw-system-in-aw-gitignore.ipd.md` (`## Goal`, `E-03` item 1, `E-04` item 1); `tests/test_installer.py::AwGitignoreLaneTests`; `tests/support.py::scope_drift_repo` | `## Goal` named `check.scope-drift` without explaining it on first use; `E-03` item 1 omitted `records/*/untracked/` and `setup-repo-needed.md` from the pre-existing `.aw/.gitignore` fixture body used by `AwGitignoreLaneTests`'s survivor check; and `E-04` item 1 did not note preserving `.aw/state/` and `.aw/worktrees/` from `scope_drift_repo` in root `.gitignore`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Defined `check.scope-drift` on first use in `## Goal`, included `records/*/untracked/` and `setup-repo-needed.md` in `E-03` item 1's fixture body, and noted preserving `.aw/state/` and `.aw/worktrees/` in `E-04` item 1's root `.gitignore`. Recommendation strength: medium. |
