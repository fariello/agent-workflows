---
subject: 91haj-qaq98
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/91haj-qaq98.jsonl; use `aw show 91haj-qaq98`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 91haj-qaq98

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal`, `E-01`, `## Project conventions discovered`, `## Findings` F-01, `## Proposed changes`, `V-01` | Claimed `versioning.cache_scope()` had zero callers in `agent_workflows/engine.py` and instructed wrapping `run`, `_install_into_repo_impl`, and `uninstall_repo` in `with versioning.cache_scope():` | Corrected to reflect that `install_into_repo` already enters `_VERSIONING.cache_scope()` and `uninstall_repo` never calls `read_version`; narrowed `E-01` to wrap `agent_workflows/engine.py::run` with `_VERSIONING.cache_scope()` (covering `install_into_repo` + `print_summary`, `--diff`, and multi-repo batches) without touching `uninstall_repo` or `_install_into_repo_impl` | Corrects verified factual error and eliminates unnecessary overlap with pending bug plan `63kez-min57` (`PR-001`) |
| `E-02` items 1 and 3, `## Findings` F-02, `## Proposed changes` item 2, `V-02` | Specified sorting collected files in `directory_content_digest` by flat `rel_posix` string to match `sorted(root_path.rglob("*"))` | Changed sort key to relative path-parts tuple (`(*dir_parts, fname)`) matching `Path.__lt__` tuple order and required shared-prefix `a.md` / `a/b.md` / `a-b/c.md` parity cases | Flat string sorting orders `'-'` and `'.'` before `'/'` and diverges from `sorted(root_path.rglob("*"))` (`PR-002`) |
| `E-01`..`E-03`, `## Required tests / validation`, `V-01`, `V-02` | Used collected test counts (`after >= before`) in `V-02` and omitted existing `tests/test_versioning.py` from `V-01`/`E-03` | Replaced `V-02` collected-count bar with same-host pre-edit vs post-edit 0-failure pass outputs, wall-clock reduction, and `git diff` confirming zero deleted tests/rows/assertions and zero code-pinning checks; added `tests/test_versioning.py` to `V-01`/`E-03` | Conforms to `.aw/system/workflows/plan-review/steps/r2-executability.md` re-derivation convention and runs existing versioning tests (`PR-003`) |
| `## Proposed changes (ordered, validatable)` | Linear 3-node task-list Mermaid diagram (`E1 -> E2 -> E3`) | Replaced with a branching Mermaid `flowchart TD` showing the runtime `_VERSIONING.cache_scope()` flow across `engine.run` (`--diff` vs `install_into_repo` + `print_summary`) and scope exit | Conforms to `.aw/system/workflows/technical-writing/technical-writing.md` Requirement 12(b), (d), and (e) (`PR-004`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step T

- Checked: `aw show 91haj-qaq98`, `.aw/records/meta/91haj-qaq98.jsonl`, `.aw/records/plans/pending/20261226-testeff5-04-91haj-qaq98-wire-versioning-cache-scope-in-engine-speed-up-directory-dig.ipd.md`, pending plan `63kez-min57`, and Set `testeff5` orchestrator `56mew-few55` (3 `E-*` items across 3 task groups, 3 `scope_paths`: `agent_workflows/engine.py`, `tests/repo_template.py`, `tests/test_installer.py`; child plan Order 04 of Set `testeff5`, `from_backlog: 36vip-buv51`, `item_dependencies: none`, no `.spec.md` edits).

1. No: wires an existing context manager into `agent_workflows/engine.py::run` and optimizes test helpers without changing CLI options, specifications, output formats, or configuration keys.
2. No: touches none of the seven guarded modules in `.aw/config/project.json` `quickpipe.excluded_paths`.
3. No: three concise execution items across three directly coupled files.
4. Yes: `scope_paths` explicitly declares all three modified files (`agent_workflows/engine.py`, `tests/repo_template.py`, `tests/test_installer.py`).
5. Yes (bounded): stale version caching across calls outside `cache_scope()` or digest-order divergence in `directory_content_digest` could mask stale-version or template-mutation defects (prevented by `PR-001`, `PR-002`, and the behavioral + mutation-probe checks).

AW-TIER: standard

### Step R1

- Checked: `aw check citations .aw/records/plans/pending/20261226-testeff5-04-91haj-qaq98-wire-versioning-cache-scope-in-engine-speed-up-directory-dig.ipd.md` (0 unresolved across 68 checked pre-edit; re-verified post-edit), `agent_workflows/versioning.py::cache_scope`, `agent_workflows/versioning.py::resolve_version`, `agent_workflows/engine.py::read_version`, `agent_workflows/engine.py::install_into_repo`, `agent_workflows/engine.py::_install_into_repo_impl`, `agent_workflows/engine.py::uninstall_repo`, `agent_workflows/engine.py::run`, `agent_workflows/engine.py::print_summary`, `tests/repo_template.py::directory_content_digest`, `tests/test_installer.py` (`InstallPreservationTests`, `UntrackedGitignoreInstallTests`, `InstallerEndToEndTests`, `OverwritePromptTests`, `TargetLayoutResolutionTests`), `tests/test_versioning.py`, pending plan `63kez-min57`, backlog `36vip-buv51`, orchestrator `56mew-few55`, and carrier `38wat-yib42`.
- Verified `agent_workflows/engine.py::install_into_repo` (lines 9599-9601) already wraps `_install_into_repo_impl` in `_VERSIONING.cache_scope()`, `agent_workflows/engine.py::run` does not enter `_VERSIONING.cache_scope()` (leaving `print_summary` and `--diff` outside the scope), `agent_workflows/engine.py::uninstall_repo` has zero `read_version` calls, `tests/test_versioning.py` exists, and both `V-03` mutation probes (`engine.py::install_into_repo --op return-none`, `versioning.py::resolve_version --op return-none`) target real functions exercised by `tests/test_installer.py`.

### Step R2

- Checked: `aw ipd lint --phase author --agent` (exit 0, clean) and `aw ipd lint --phase review-finalize --agent` (re-verified post-edit), E/V bijection (`E-01`..`E-03` to `V-01`..`V-03`), `scope_paths` (3 files, disjoint from sibling Set `testeff5` plans Orders 01-03 and 05-07, and non-overlapping at function level with pending bug plan `63kez-min57`), `item_dependencies: none`, execution contract in `## Approval and execution gate` (resolved open questions, non-stopping scope fence, honesty rule, path-scoped commit and never-push, conditional runner vs standalone finalize ownership), `## Deferred / out of scope` carriers (`63kez-min57`, `38wat-yib42`), and absence of disguised human preconditions (`IPD-Q502`).
- Replaced `V-02` collected-count bar with behavioral diff + same-host timing evidence and added `tests/test_versioning.py` (`PR-003`).

### Step R3

- Checked: Security and privacy across all three declared files. No secrets, outbound calls, privileged bypasses, or guarded modules are modified. Verified `versioning.cache_scope()` is `contextvars`-isolated and resets unconditionally on scope exit, and `directory_content_digest` skips symlinks (`followlinks=False` and `os.path.islink`) identically to `p.is_file() and not p.is_symlink()`.

### Step R4

- Checked: Correctness and data integrity, architecture and operability, anti-regression and domain invariants, testing and verification, KISS and right-sizing (3 focused E-items across 3 files; no split needed), and `## Spec / documentation sync` (confirmed `N/A` truthful).
- Fixed two technical defects: accurate `agent_workflows/engine.py::run` cache-scope wiring avoiding `uninstall_repo` (`PR-001`) and exact `Path` tuple sort parity in `directory_content_digest` (`PR-002`).

### Step S5

- Checked: `## Open questions`, `## Goal`, `E-01`..`E-03`, and `## Approval and execution gate` for open questions, disguised prose preconditions (`IPD-Q502`), unfixed `HIGH`/`BLOCKER` findings, or irreversible reviewer decisions. Confirmed zero open questions, zero disguised preconditions, and all four findings (`PR-001`..`PR-004`) resolved and `FIXED` in place with Low Remediation Risk.

### Step S6

- Checked: No `E-*` or `V-*` items were added or removed, `scope_paths` and `item_dependencies` did not change, all four findings were swept across every section (`## Goal`, `E-01`..`E-03`, `## Project conventions discovered`, `## Findings`, `## Proposed changes`, `## Required tests / validation`, `V-01`..`V-02`), and post-edit `aw ipd lint --phase review-finalize --agent` and `aw check citations` confirm zero structural or citation issues.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | R1 References / R4 Correctness | `agent_workflows/engine.py::install_into_repo:9599-9601`; `agent_workflows/engine.py::run:10012-10214`; `agent_workflows/engine.py::uninstall_repo:6708-7176`; `agent_workflows/engine.py::print_summary:5995` | The plan claimed `versioning.cache_scope()` had zero callers in `agent_workflows/engine.py` and instructed wrapping `run`, `_install_into_repo_impl`, and `uninstall_repo` in `with versioning.cache_scope():`. In reality, `install_into_repo` already wraps `_install_into_repo_impl` in `with _VERSIONING.cache_scope():` (bound as `_VERSIONING`), `uninstall_repo` never calls `read_version` (and is owned by pending plan `63kez-min57`), and the uncached gap is `agent_workflows/engine.py::run` (covering `install_into_repo` + `print_summary`, `--diff`, and multi-repo batches). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Goal`, `E-01`, `## Project conventions discovered`, `## Findings` F-01, `## Proposed changes` item 1, and `V-01` to enter `_VERSIONING.cache_scope()` in `agent_workflows/engine.py::run` (when `_VERSIONING is not None`), leaving `_install_into_repo_impl`, `uninstall_repo`, `plan_uninstall`, and `_system_member_destination` untouched. |
| PR-002 | HIGH | IN-SCOPE | R4 Correctness | `tests/repo_template.py::directory_content_digest:415-429`; plan `E-02` items 1 and 3 | `E-02` item 1 instructed sorting collected files by flat string `rel_posix` to preserve parity with `sorted(root_path.rglob("*"))`. Because `Path.__lt__` sorts by path-component tuples while flat strings order `'-'` (45) and `'.'` (46) before `'/'` (47), flat string sorting produces a different SHA-256 digest on trees with sibling shared-prefix file and directory names (`a.md` vs `a/b.md` vs `a-b/c.md`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02` items 1 and 3, `## Proposed changes` item 2, and `V-02` to sort collected entries by relative path-parts tuple (`(*dir_parts, fname)`) before hashing `rel_posix.encode("utf-8")` and file bytes, and required shared-prefix `a.md` / `a/b.md` / `a-b/c.md` parity test cases. |
| PR-003 | MEDIUM | IN-SCOPE | R2 Executability (Re-derivation convention) / R4 Testing | `.aw/system/workflows/plan-review/steps/r2-executability.md:60`; `tests/test_versioning.py`; plan `E-01`..`E-03`, `V-01`, `V-02` | `V-02` used collected test counts (`after >= before`) as a validation bar, and `V-01`/`E-03`/`## Required tests / validation` omitted the existing `tests/test_versioning.py` suite. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Rewrote `V-02` (and aligned `E-01`, `E-02`, and `## Required tests / validation`) to demand same-host pre-edit vs post-edit 0-failure pass outputs, measurable wall-clock reduction, and `git diff` confirming zero deleted tests/rows/assertions and zero code-pinning checks; added `tests/test_versioning.py` to `E-01`, `E-03`, `## Required tests / validation`, and `V-01`. |
| PR-004 | LOW | IN-SCOPE | P Proofreading (Technical Writing Reqs 2, 12) | `.aw/system/workflows/technical-writing/technical-writing.md:29-54`; plan `E-01`..`E-03`, `## Proposed changes (ordered, validatable)` | The `## Proposed changes` Mermaid diagram showed a linear 3-node task list (`E1 -> E2 -> E3`) with no branches, and `E-01`/`E-02` packed multiple clauses into long sentences. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Split dense steps into concise active-voice sentences and replaced the linear task-list diagram with a branching Mermaid `flowchart TD` depicting `_VERSIONING.cache_scope()` across `engine.run`. |
