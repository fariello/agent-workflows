---
subject: 75buc-tex18
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/75buc-tex18.jsonl; use `aw show 75buc-tex18`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 75buc-tex18

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal`, `## Detailed Implementation Checklist`, `E-04`, `## Required tests / validation`, `## Approval and execution gate` | Cited `86xok-kab66` as `open` at `.aw/records/backlog/open/...`, left `IPD` unexpanded on first use, and used capitalized `Scope-Paths` | Updated `86xok-kab66` to `graduated` at `.aw/records/backlog/graduated/...`, expanded `Implementation Plan Document (IPD)`, and standardized on `scope_paths` | Citation accuracy and technical writing reqs 1, 4 (`PR-002`) |
| `E-04`, `## Required tests / validation`, `V-02`, `V-03` | Ran `tests/test_install_report_truth.py` and `tests/test_cli.py` without `-m ""` (deselecting both `slow` files under `pyproject.toml` `addopts`), and ran `V-03` with `-o addopts=""` (disabling xdist parallelism) | Added `-m ""` to targeted pytest commands covering `tests/test_install_report_truth.py` and `tests/test_cli.py`, and replaced `-o addopts=""` in `V-03` with `-v` so xdist remains active | Ensure slow suites actually execute and comply with `GEMINI.md` Rule 5 (`PR-001`) |
| `E-01` item 3, `E-03` | Appended `stale_rel` to `removed` without deduplication guard; omitted `AW_HOME` isolation and in-process / 30-second core-budget note in `E-03` | Added `stale_rel not in removed` guard in `E-01` item 3 and added `AW_HOME` isolation and in-process / core-budget discipline in `E-03` | Guard against duplicate path entries and protect core test-budget isolation (`PR-003`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguities remain. | None | None | very strong |

### Step T

1. Public interface, spec, contract, or workflow instructions: **Yes** - extends `agent_workflows/engine.py::migrate_local_lanes_to_untracked` and `create_setup_artifacts` with keyword-only parameters (`removed`, `dry_run`, `pruned`), adds a `--no-prune` summary section in `print_summary`, and adds tracked per-lane `.gitignore` deletions to the installer sync commit.
2. Private data, commits, worktree isolation, merges to main, or sandbox guards: **Yes** - stages `git rm --cached` deletions inside `agent_workflows/engine.py` and passes them into `prompt_and_run_commit`'s path-scoped `git commit --only` flow.
3. Large or cross-cutting scope: **No** - four focused E-items across two declared `scope_paths` (`Size assessment: standard`).
4. Declared `scope_paths`: **Yes** - `agent_workflows/engine.py` and `tests/test_install_gitignore_deletions.py`.
5. Risk of data loss, breaking existing behavior, or hard-to-undo errors: **Yes** - an error in `migrate_local_lanes_to_untracked` or `git rm --cached` staging could unlink or unstage unintended files, mutate disk under `dry_run=True`, or break `normalize-lanes` / external-records isolation.

Assigned tier: `standard`.

### Step R1

- Checked: backlog `86xok-kab66` (`.aw/records/backlog/graduated/20261211-installgit-01-86xok-kab66-install-unstaged-gitignore-deletes.backlog.md`), `agent_workflows/engine.py` (`git_is_tracked`, `_flush_deferred_git_adds`, `git_run`, `prompt_and_run_commit`, `format_output_item`, `print_summary`, `create_setup_artifacts`, `_lane_bases`, `migrate_local_lanes_to_untracked`, `_install_into_repo_impl`, `run`), `agent_workflows/cli.py` (`_install_one_impl`, `normalize-lanes`), `pyproject.toml` (`[tool.pytest.ini_options]`), `tests/test_engine_restored_behavior.py`, `tests/test_install_report_truth.py`, and markers across all targeted test modules.
- Verified `tests/test_install_report_truth.py:29` and `tests/test_cli.py` carry `pytestmark = pytest.mark.slow`, which `pyproject.toml:227` (`-m 'not slow and not livecorpus'`) deselects unless `-m ""` is passed (`PR-001`).
- Verified `86xok-kab66` is in `.aw/records/backlog/graduated/` (not `open/`) (`PR-002`).
- Verified `git_is_tracked` uses `git ls-files --error-unmatch` (reads the index after `stale.unlink()`), `git_run` flushes `_DEFERRED_GIT_ADDS` before running `git rm --cached --quiet --ignore-unmatch`, `prompt_and_run_commit` parses `[git rm]` / `[rm]` entries from `pruned` and checks `git status --porcelain -- .aw/.gitignore`, and `cli.py::_install_one_impl` plus `engine.py::run` both forward `result["pruned"]` to `print_summary` and `prompt_and_run_commit`.

### Step R2

- Checked: `aw ipd lint --phase author --agent` (exit 0, 0 findings), `aw ipd lint --phase review-finalize --agent` after revisions (exit 0, 0 findings), E/V 1:1 bijection (`E-01`..`E-04` to `V-01`..`V-04`), `scope_paths` parity (`agent_workflows/engine.py` and `tests/test_install_gitignore_deletions.py`), `item_dependencies: none`, runtime-demonstration reachability of `V-01` and `V-02`, Mermaid flowchart parity with text, execution contract (all 5 clauses including conditional managed-runner vs standalone finalize ownership), and zero disguised human preconditions (`IPD-Q502`).
- Fixed `V-02` / `## Required tests / validation` missing `-m ""` and `V-03` `-o addopts=""` (`PR-001`).

### Step R3

- Checked: `agent_workflows/engine.py::migrate_local_lanes_to_untracked`, `create_setup_artifacts`, `prompt_and_run_commit`, `git_run`.
- Deletion containment: deletion stays strictly restricted to `base / ".gitignore"` where `in_repo` is `True` and `rel.startswith(".aw/records/")`; external companion and `AW_HOME` records trees (`in_repo is False`) and legacy `.agents/` trees are untouched.
- Commit isolation: `git rm --cached --quiet --ignore-unmatch -- <stale_rel>` stages only the explicitly unlinked per-lane `.gitignore` path after flushing `_DEFERRED_GIT_ADDS`, and `prompt_and_run_commit` commits strictly path-scoped via `git commit --only -- <paths>` so unrelated staged changes are never swept in.
- Dry-run safety: `dry_run=True` skips all renames, unlinks, and `.gitignore` writes.
- Test isolation: added `AW_HOME` isolation alongside `HOME` in `E-03` (`PR-003`).

### Step R4

- Checked: Engineering rubric A (idempotency on rerun, dry-run read-only safety, tracked vs untracked handling), C (reuses `pruned`, `format_output_item`, `print_summary`, and `prompt_and_run_commit` with zero new result-dictionary keys), D (preserves two-arg positional call and `list[str]` return value of `migrate_local_lanes_to_untracked` for `normalize-lanes` and existing tests; preserves `prune_stale` and `clean_delta` behavior), E (behavioral regression tests across all acceptance criteria of `86xok-kab66`), F (KISS, no em/en dashes, no P16 code-pinning), right-sizing (4 focused E-items, 2 files), and spec/doc sync truthfulness.
- Fixed targeted test runner flags (`PR-001`) and added `removed` deduplication + core-budget guidance (`PR-003`).

### Step S5

- Checked: `## Open questions` in `75buc-tex18`, backlog `86xok-kab66`, and findings `PR-001`..`PR-003`.
- Zero open questions remain; zero findings left `OPEN` or `DEFERRED`.

### Step S6

- Checked: Verified revised plan against `PR-001`..`PR-003`; no `E-*` or `V-*` items were added/removed, `scope_paths` and `item_dependencies` did not change, `aw ipd lint --phase review-finalize --agent` exits 0 with 0 findings, and zero new ambiguities were introduced. No re-review loop required.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | R2 / R4 (Validation commands and pytest policy) | `pyproject.toml:227` (`addopts`); `tests/test_install_report_truth.py:29` (`pytestmark = pytest.mark.slow`); `tests/test_cli.py` (`pytestmark = pytest.mark.slow`); `GEMINI.md` Rule 5; plan `## Required tests / validation` item 1, `V-02`, and `V-03` | `## Required tests / validation` item 1 and `V-02` omit `-m ""`, so `pyproject.toml` `addopts` (`-m 'not slow and not livecorpus'`) deselects 100% of `tests/test_install_report_truth.py` and `tests/test_cli.py`; `V-03` passes `-o addopts=""`, disabling xdist parallelism in violation of `GEMINI.md` Rule 5. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `-m ""` to targeted pytest commands in `E-04`, `## Required tests / validation` item 1, and `V-02` so slow suites execute, and replaced `-o addopts=""` in `V-03` with `python3 -m pytest -v tests/test_install_gitignore_deletions.py` preserving xdist. Recommendation strength: very strong. |
| PR-002 | MEDIUM | IN-SCOPE | R1 / P (Citation accuracy and technical writing) | `.aw/records/backlog/graduated/20261211-installgit-01-86xok-kab66-install-unstaged-gitignore-deletes.backlog.md:1-4`; plan `## Goal`, `E-04`, `## Required tests / validation`, `## Approval and execution gate` | `## Goal` cited stale `open/` path and `open` status for graduated backlog `86xok-kab66`, left `IPD` unexpanded on first use, and used legacy capitalized `Scope-Paths` instead of `scope_paths`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `86xok-kab66` to `graduated` at `.aw/records/backlog/graduated/...`, expanded `Implementation Plan Document (IPD)` in `## Goal`, and standardized on `scope_paths`. Recommendation strength: strong. |
| PR-003 | LOW | IN-SCOPE | R3 / R4 (Test isolation, core budget, and deduplication) | `pyproject.toml:204,209` (30s core budget); `agent_workflows/engine.py::_lane_bases:9174-9194`; plan `E-01` item 3 and `E-03` | `E-03` marked the new test file `core` without explicitly requiring `AW_HOME` isolation and in-process `cli.main(...)` calls to stay within the 30-second core budget; `E-01` item 3 appended to `removed` without a duplicate guard. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `AW_HOME` isolation and in-process / 30-second core-budget requirement to `E-03`, and added `stale_rel not in removed` guard to `E-01` item 3. Recommendation strength: strong. |

### Verdict

- Verdict: `APPROVE WITH REVISIONS APPLIED`
- Readiness: `go-pending-approval`
- Review depth: `standard`
