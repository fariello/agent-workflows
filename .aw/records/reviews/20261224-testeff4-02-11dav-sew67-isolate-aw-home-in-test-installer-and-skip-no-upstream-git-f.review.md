---
subject: 11dav-sew67
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/11dav-sew67.jsonl; use `aw show 11dav-sew67`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 11dav-sew67

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `E-02(1)` | Isolated `AW_HOME` and `XDG_CONFIG_HOME` without isolating `AW_CONFIG_DIR`, did not require a dedicated leaf directory (sibling to test repos) for `project_registry.py` path-security checks, and referred to `setUp`/`addCleanup` across ~25 classes | Added `AW_CONFIG_DIR` isolation (precedence over `XDG_CONFIG_HOME`), required dedicated sibling leaf subdirectories under `tempfile.gettempdir()` (never `tempfile.gettempdir()` itself or an ancestor of test repos), noted activation before template cache creation, specified `.clear()` / `.cache_clear()`, and specified `setUpModule`/`tearDownModule` for stdlib `unittest` runs | Prevents `AW_CONFIG_DIR` host leakage, `project_registry` ancestor-containment security refusals, and pre-isolation template cache pollution (`PR-001`, `PR-003`) |
| `Scope check` | Cited `engine.py::run_git_diagnostics` without `agent_workflows/` prefix | Updated citation to `agent_workflows/engine.py::run_git_diagnostics` | Fixes unresolved citation reported by `aw check citations` (`PR-002`) |
| `E-03`, `Required tests / validation`, `V-03` | Omitted bare `python3 -m pytest` core merge gate | Added bare `python3 -m pytest` (with pasted `N passed` summary line) to `E-03`, `Required tests / validation`, and `V-03` | Ensures core merge gate verification before finalize (`PR-003`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step T

- Checked: `aw show 11dav-sew67 --format json`, `.aw/records/meta/11dav-sew67.jsonl`, `.aw/records/plans/pending/20261224-testeff4-02-11dav-sew67-isolate-aw-home-in-test-installer-and-skip-no-upstream-git-f.ipd.md`, backlog `93tuh-kah85`, and Set `testeff4` orchestrator `98dur-rev21` (3 `E-*` items, 3 task groups, 2 `scope_paths`: `agent_workflows/engine.py`, `tests/test_installer.py`; `from_backlog: 93tuh-kah85`, no `.spec.md` edits).

1. Yes: modifies `agent_workflows/engine.py::run_git_diagnostics`, which runs during every `aw install` invocation.
2. No: touches none of the seven guarded modules in `.aw/config/project.json` `quickpipe.excluded_paths`.
3. No: three small, focused execution items across one production function and one test file.
4. Yes: both target files are explicitly declared in `scope_paths`.
5. Yes (bounded): reordering `git rev-parse --abbrev-ref @{u}` ahead of `git fetch --quiet` in `engine.run_git_diagnostics` could break behind-remote detection if implemented incorrectly, and misconfiguring `AW_HOME` isolation in `tests/test_installer.py` could trigger `project_registry` path-security refusals or leave ambient `AW_CONFIG_DIR` unisolated.

AW-TIER: standard

### Step R1

- Checked: `aw check citations .aw/records/plans/pending/20261224-testeff4-02-11dav-sew67-isolate-aw-home-in-test-installer-and-skip-no-upstream-git-f.ipd.md` (caught 1 unresolved citation `engine.py::run_git_diagnostics`, fixed in `PR-002`), backlog `93tuh-kah85`, orchestrator `98dur-rev21`, `agent_workflows/engine.py` (`run_git_diagnostics`, `classify_git_state`, `install_into_repo`, `run`), `agent_workflows/config.py` (`config_dir`, `AW_CONFIG_DIR` precedence), `agent_workflows/project_context.py` (`_RESOLVE_CTX_CACHE`, `_resolve_stored_physical_classes_cached`, `AW_HOME`/`AW_CONFIG_DIR`/`XDG_CONFIG_HOME`), `agent_workflows/project_registry.py` (path-security containment rules), `tests/test_installer.py` (template caches, `AW_HOME`/`XDG_CONFIG_HOME` overrides, cited test classes/methods), and `tests/test_cli.py` (verified no test mocks `subprocess.run` order inside `run_git_diagnostics`).
- Confirmed both mutation probe targets (`engine.py::install_into_repo --op return-none` and `engine.py::classify_git_state --op return-none`) exist and are exercised by `tests/test_installer.py` (via `install_into_repo`, `engine.run` -> `run_git_diagnostics` -> `classify_git_state`, and the new `E-01(4)` test).

### Step R2

- Checked: `aw ipd lint --phase author --agent` (clean, 0 findings), post-edit `aw ipd lint --phase review-finalize --agent` and `aw check citations`, 1:1 `E-*`/`V-*` bijection (`E-01`/`V-01` through `E-03`/`V-03`), `scope_paths`, `item_dependencies: none`, `## Deferred / out of scope (with reason)` carrier (`- Carrier: 22gij-qiv38`, live pending sibling), `## Approval and execution gate` (all five execution-contract clauses present, including conditional runner/executor `aw ipd finalize` ownership), and runtime-demonstration reachability.
- Found and fixed `PR-003` (added bare `python3 -m pytest` core merge gate to `E-03`, `Required tests / validation`, and `V-03`, and ensured isolation activates before template cache construction).

### Step R3

- Checked: Security and privacy posture against `steps/r3-security.md` (full form).
- Fixing the ambient `AW_HOME` and `AW_CONFIG_DIR` leak directly improves host isolation by stopping test runs from writing throwaway entries into the operator's host registry; requiring a dedicated sibling leaf directory satisfies `agent_workflows/project_registry.py`'s ancestor/child containment security check; `run_git_diagnostics` preserves `shell=False` and the 3.0s fetch timeout. Zero security or privacy regressions.

### Step R4

- Checked: `AW_CONFIG_DIR` precedence and `project_registry` ancestor-containment constraints (`PR-001`), citation accuracy (`PR-002`), pre-cache isolation ordering and core merge gate (`PR-003`), behavioral-only testing (`GEMINI.md` Rule 6), right-sizing (3 focused E-items across 2 scope paths), and `## Spec / documentation sync` (`N/A`, verified accurate).

### Step S5

- Checked: `## Open questions`, `## Deferred / out of scope (with reason)`, and `## Approval and execution gate`.
- Zero open questions, zero disguised human preconditions (`IPD-Q502`), zero irreversible reviewer decisions, and all three findings (`PR-001` through `PR-003`) carry `Overall: Low` remediation risk and were fixed in place.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | R4-A / Correctness and Isolation (`AW_CONFIG_DIR` Precedence and `project_registry` Containment) | `agent_workflows/config.py:5,1416-1424` (`AW_CONFIG_DIR` precedence); `agent_workflows/project_context.py:365,2119-2122`; `agent_workflows/project_registry.py:11-12,173-190` (ancestor/child containment); `.aw/records/plans/pending/20261224-testeff4-02-11dav-sew67-isolate-aw-home-in-test-installer-and-skip-no-upstream-git-f.ipd.md:33` (`E-02`) | `E-02(1)` isolated `AW_HOME` and `XDG_CONFIG_HOME` without isolating `AW_CONFIG_DIR` (which beats `XDG_CONFIG_HOME` when set by a host or runner sandbox), did not specify a dedicated sibling leaf directory under `tempfile.gettempdir()` (needed to avoid `project_registry` ancestor-containment `Security error` refusals), and called for `setUp`/`addCleanup` rather than `setUpModule`/`tearDownModule` across ~25 `TestCase` classes. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02(1)` to isolate `AW_HOME`, `AW_CONFIG_DIR`, and `XDG_CONFIG_HOME` into dedicated sibling leaf subdirectories under `tempfile.gettempdir()` (restoring all three on teardown), clear `_RESOLVE_CTX_CACHE.clear()` and `_resolve_stored_physical_classes_cached.cache_clear()`, and use `setUpModule`/`tearDownModule` alongside the pytest autouse fixture (recommendation strength: very strong). |
| PR-002 | MEDIUM | IN-SCOPE | R1 / Citation (`aw check citations`) | `.aw/records/plans/pending/20261224-testeff4-02-11dav-sew67-isolate-aw-home-in-test-installer-and-skip-no-upstream-git-f.ipd.md:81` (`engine.py::run_git_diagnostics`); `agent_workflows/engine.py:4365` (`run_git_diagnostics`) | `## Scope check` cited `engine.py::run_git_diagnostics` without the `agent_workflows/` path prefix (`aw check citations` reported `[file-missing]`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated the citation to `agent_workflows/engine.py::run_git_diagnostics` (recommendation strength: very strong). |
| PR-003 | LOW | IN-SCOPE | R2 / Verification (Pre-Cache Isolation Ordering and Core Merge Gate) | `.aw/records/plans/pending/20261224-testeff4-02-11dav-sew67-isolate-aw-home-in-test-installer-and-skip-no-upstream-git-f.ipd.md:39-44, 108-115` (`E-03`, `V-03`); `tests/test_installer.py:82-120` (`_get_installed_engine_template`); `AGENTS.md` | `E-03` and `V-03` omitted bare `python3 -m pytest` (core merge gate), and `E-02(1)` did not state that isolation must activate before `_get_installed_engine_template` / `_get_installed_gitignore_template` runs its first install. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added bare `python3 -m pytest` (`N passed` summary line) to `E-03`, `Required tests / validation`, and `V-03`, and stated pre-template-cache isolation ordering in `E-02(1)` (recommendation strength: strong). |
