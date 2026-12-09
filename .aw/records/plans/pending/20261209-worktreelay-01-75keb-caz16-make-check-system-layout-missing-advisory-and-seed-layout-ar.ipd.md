---
id: 75keb-caz16
status: reviewed
---
<!-- aw-managed: metadata lives in .aw/records/meta/75keb-caz16.jsonl; use `aw show 75keb-caz16`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Make check.system-layout-missing advisory and seed layout artifacts in worktrees

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Eliminate false exit-code-1 failures of `aw check all` and `aw doctor` in fresh clones and isolated git worktrees. Downgrade `check.system-layout-missing` from `warning` to `info` in `agent_workflows/check_engine.py`, keep `check.system-layout-drift` at `warning` so stale or invalid emitted files still fail closed, and seed version-matching gitignored layout artifacts into allocated worktrees in `agent_workflows/worktree_lease.py`. This Implementation Plan Document (IPD) implements graduated backlog item `19kat-quh92` (observed during isolated worktree execution of IPD `52kup-rir39`).

Terms used in this plan:

- **Emitted layout artifacts**: the install-time generated files `.aw/system/layout.json` and `.aw/system/layout.schema.json` written by `agent_workflows/engine.py::emit_layout_artifacts` and ignored by `.aw/.gitignore`.
- **Fresh clone**: a new `git clone` of a repository that tracks `.aw/system/VERSION` in git and has not yet run `aw install` locally, so `.aw/system/VERSION` exists on disk while the gitignored emitted layout artifacts are absent.
- **Isolated git worktree** (lane): a linked git worktree created by `agent_workflows/worktree_lease.py::allocate_worktree` or manual `git worktree add`, which checks out tracked `.aw/system/VERSION` without gitignored emitted layout artifacts.
- **Advisory severity (`info`)**: the sole check severity exempt from `agent_workflows/artifact_core.py::drift_exit_code`, which returns exit code `0` when all findings are `info` and returns exit code `1` for every other severity (`warning`, `error`, or empty).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each `E-*` item is one focused step (one concern, about one file) and each `V-*` item names the concrete evidence for its matching `E-*` item. Accepted execution states: `blocked`, `failed`, `pending`, `performed`; the pre-transition gate requires `performed`.

### Task group 1: Check-engine severity alignment and worktree layout seeding

- [ ] E-01 Downgrade `check.system-layout-missing` from `warning` to `info` in `agent_workflows/check_engine.py::RULE_REGISTRY`, keep `check.system-layout-drift` at `warning`, and update the explanatory comments and docstring on `RULE_REGISTRY` and `check_system_layout`.
  - Depends on: none
  - Expected outcome: `RULE_REGISTRY["check.system-layout-missing"]` has severity `info` (`ASSURANCE_REPOSITORY`, `DET_DETERMINISTIC`, invariant `""`), `RULE_REGISTRY["check.system-layout-drift"]` keeps severity `warning`, `check_system_layout` stays silent when `.aw/system/VERSION` is absent, and `artifact_core.drift_exit_code` returns `0` for `check.system-layout-missing` while returning `1` for `check.system-layout-drift`.
  - Execution state: pending

- [ ] E-02 Add a Python standard-library-only helper `_seed_worktree_layout_artifacts` in `agent_workflows/worktree_lease.py` and call it alongside `_seed_worktree_index_db` on both the adoption path and creation path of `allocate_worktree`.
  - Depends on: none
  - Expected outcome: When `repo_root` holds `.aw/system/layout.json` whose `framework_version` matches `wt_path/.aw/system/VERSION`, `allocate_worktree` copies gitignored `.aw/system/layout.json` and `.aw/system/layout.schema.json` into `wt_path` atomically (mode `0o644`), leaves `git status --porcelain` clean, skips seeding on version mismatch or unignored repositories, never raises, and imports no first-party `agent_workflows` modules at module level.
  - Execution state: pending

### Task group 2: Specification sync, behavioral regression tests, and changelog

- [ ] E-03 Amend Sections 2.3 and 6.2 of specification `69pev-qin86` (`.aw/records/specs/implemented/20260901-unifiedws-01-69pev-qin86-unified-workspace-hierarchy-spec-and-install-time-layout-emi.spec.md`) to record the split severity contract (`check.system-layout-missing` at `info` for fresh clones and worktrees; `check.system-layout-drift` at `warning` for stale or invalid emitted files) and append a history note via `aw specs note 69pev-qin86 --message "..."`.
  - Depends on: E-01
  - Expected outcome: Specification `69pev-qin86` Sections 2.3 and 6.2 match the shipped severity contract without altering the gitignored-artifact rule, and `.aw/records/meta/69pev-qin86.jsonl` records the amendment note with status remaining `implemented`.
  - Execution state: pending

- [ ] E-04 Update `tests/test_cli_layout.py` and `tests/test_worktree_lease.py` with behavioral regression tests covering rule severities, fresh `git clone`, manual `git worktree add`, `allocate_worktree` seeding (create, adopt, version-mismatch skip, and unignored-repo skip), the stale-document drift backstop, and `aw doctor` parity. Run the targeted test suites, bare `python3 -m pytest`, `python3 -m mypy agent_workflows`, `aw check all --agent`, and `aw sanitize --agent`.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: The new fresh-clone and `git worktree add` tests fail against the pre-fix base commit and pass after `E-01` and `E-02`. `tests/test_worktree_lease_stdlib_only.py`, bare `python3 -m pytest`, and `python3 -m mypy agent_workflows` exit `0`. Live `aw check all --agent` emits zero `warning` findings for `check.system-layout-missing`, and `aw sanitize --agent` reports clean (`findings: 0`).
  - Execution state: pending

- [ ] E-05 Add one `- Fixed:` entry under `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` summarizing the `check.system-layout-missing` severity fix and `worktree_lease.allocate_worktree` layout artifact seeding, using plain hyphens and no em or en dashes.
  - Depends on: E-01, E-02
  - Expected outcome: `CHANGELOG.md` contains one concise `- Fixed:` bullet under `## 2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` with no em or en dashes and no unrelated edits.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/artifact_core.py::drift_exit_code` exempts only `info` severity: `error`, `warning`, and empty severity all return exit code `1`. Both `aw check all` (`agent_workflows/check_engine.py::check_types`) and `aw doctor` (`agent_workflows/doctor.py::inspect_repo`) compute their exit code through `drift_exit_code`.
- `.aw/system/VERSION` is tracked in git (`git ls-files .aw/system/VERSION`), whereas `.aw/system/layout.json` and `.aw/system/layout.schema.json` are gitignored in `.aw/.gitignore` per specification `69pev-qin86` Section 2.3.
- `.aw/.gitignore` records the established repository precedent for gitignored generated artifacts: when `INDEX.json` and `INDEX.md` were untracked, missing generated files in fresh clones were reported at `info` severity (`check.stale-index-missing`) so fresh clones still exit `0`.
- `agent_workflows/worktree_lease.py` is tested to remain standard-library-only at module level (`tests/test_worktree_lease_stdlib_only.py`). Its helper `agent_workflows/worktree_lease.py::_seed_worktree_index_db` establishes the repository pattern for seeding gitignored files from the primary checkout into allocated and adopted worktrees, guarded by `git check-ignore -q` so synthetic repositories without `.aw/.gitignore` never receive untracked files.
- `agent_workflows/engine.py::install_into_repo` (via `agent_workflows/engine.py::emit_layout_artifacts`) is the sole emission site for `.aw/system/layout.json` and `.aw/system/layout.schema.json` per specification `69pev-qin86` Section 6.1. Seeding copies existing files from `repo_root` rather than invoking emission logic.
- `tests/test_check_finding_path_relativity.py::test_uninstalled_layout_recovery_no_leak` plants `.aw/system/VERSION` without `layout.json` and asserts that `aw check all --json` emits `check.system-layout-missing` in `data.policy_findings` without leaking absolute paths. Because `agent_workflows/cli.py` populates `data["policy_findings"]` with findings of all severities (including `info`), downgrading `check.system-layout-missing` to `info` preserves that test without modification.
- `tests/test_run_preflight.py::TestRunPreflightCategoryC` already removes `.aw/system/layout.json` and treats `check.system-layout-missing` as a non-gating finding.
- Implemented specifications are amended in place with a companion `aw specs note <id6> --message "..."` log entry while keeping `status: implemented` (precedent: commit `b25352a9f` amending specification `22moq-row81`).
- Tests must verify observable behavior and outcomes only; do not write code-pinning tests using `inspect`, `ast`, regex, or source-text inspection.

## Findings

| ID | Location | Defect | Impact |
| --- | --- | --- | --- |
| F-01 | `agent_workflows/check_engine.py::RULE_REGISTRY` (`check.system-layout-missing`) and `agent_workflows/check_engine.py::check_system_layout` | Registers `check.system-layout-missing` at `warning` severity under the mistaken comment premise that gating on `.aw/system/VERSION` keeps fresh clones silent. Because `.aw/system/VERSION` is tracked in git while `.aw/system/layout.json` and `.aw/system/layout.schema.json` are gitignored in `.aw/.gitignore`, every fresh clone and every isolated git worktree has `.aw/system/VERSION` without `.aw/system/layout.json`. | `aw check all` and `aw doctor` exit `1` with `0` errors and `1` warning in every fresh clone and isolated git worktree where `aw install` has not run (reproduced live in this worktree: `errors 0, warnings 1, info 50`, exit `1`). |
| F-02 | `agent_workflows/worktree_lease.py::allocate_worktree` | Seeds `.aw/state/index.db` via `_seed_worktree_index_db` on worktree creation and adoption, but does not seed gitignored `.aw/system/layout.json` or `.aw/system/layout.schema.json` even when the primary checkout has matching emitted layout artifacts. | Isolated runner lanes cut from an installed primary checkout lack `.aw/system/layout.json`, causing `aw layout` to fall back to the in-process model and `aw check all` / `aw doctor` to emit `check.system-layout-missing` unnecessarily. |
| F-03 | `.aw/records/specs/implemented/20260901-unifiedws-01-69pev-qin86-unified-workspace-hierarchy-spec-and-install-time-layout-emi.spec.md` Sections 2.3 and 6.2 | Section 2.3 describes the presence/drift check as one undifferentiated loud-failure backstop for both absent and stale emitted files, without distinguishing advisory absence in fresh clones and worktrees from loud drift on stale or invalid emitted files. | Leaves specification prose conflicting with fresh-clone and worktree `aw check all` exit-0 behavior unless updated alongside the code fix. |

### Layout check and worktree seeding flow after fix

```mermaid
flowchart TD
    A["allocate_worktree (create or adopt lane)"] --> B{"repo_root/.aw/system/layout.json exists and matches wt_path/.aw/system/VERSION?"}
    B -->|No| C["Skip layout seeding"]
    B -->|Yes| D{"git check-ignore -q passes in wt_path for each artifact?"}
    D -->|No| C
    D -->|Yes| E["Atomically copy layout.json and layout.schema.json (0o644) into wt_path"]

    F["check_system_layout(repo_root)"] --> G{".aw/system/VERSION present?"}
    G -->|No| H["Return [] -> drift_exit_code 0"]
    G -->|Yes| I{".aw/system/layout.json present?"}
    I -->|No| J["Emit check.system-layout-missing [info] -> drift_exit_code 0"]
    I -->|Yes| K{"Valid JSON, required keys, schema_version, and matching framework_version?"}
    K -->|No| L["Emit check.system-layout-drift [warning] -> drift_exit_code 1"]
    K -->|Yes| M{".aw/system/layout.schema.json present?"}
    M -->|No| J
    M -->|Yes| H
```

## Proposed changes (ordered, validatable)

1. **`agent_workflows/check_engine.py` (E-01)**:
   - In `RULE_REGISTRY`, change `"check.system-layout-missing"` from `RuleSpec("warning", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "")` to `RuleSpec("info", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "")`.
   - Keep `"check.system-layout-drift"` at `RuleSpec("warning", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "")`.
   - Rewrite the comment block above `"check.system-layout-missing"` in `RULE_REGISTRY` and the docstring of `check_system_layout` to document the real behavior accurately:
     - Gating on `.aw/system/VERSION` silences repositories where `agent-workflows` was never installed or that use the legacy `.agents/` layout.
     - Because `.aw/system/VERSION` is tracked in git while `.aw/system/layout.json` and `.aw/system/layout.schema.json` are gitignored in `.aw/.gitignore`, fresh clones and isolated git worktrees carry `.aw/system/VERSION` without the emitted layout files.
     - Registering `check.system-layout-missing` at `info` (the only severity exempt from `artifact_core.drift_exit_code`) surfaces the recovery guidance (`run 'aw install' to regenerate the emitted layout document`) without causing `aw check all` or `aw doctor` to exit `1` on fresh clones and worktrees, following the `check.stale-index-missing` precedent.
     - Keeping `check.system-layout-drift` at `warning` preserves the failing exit-1 gate whenever an emitted `.aw/system/layout.json` exists and is unreadable, invalid JSON, missing required schema keys, wrong `schema_version`, or stale relative to `.aw/system/VERSION`.

2. **`agent_workflows/worktree_lease.py` (E-02)**:
   - Add a private Python standard-library-only helper `_seed_worktree_layout_artifacts(repo_root: Path, wt_path: Path) -> List[str]` immediately below `_seed_worktree_index_db`:
     - Read `wt_version_path = Path(wt_path) / ".aw" / "system" / "VERSION"`. If the file does not exist or its stripped content is empty, return `[]`.
     - Read `src_json = Path(repo_root) / ".aw" / "system" / "layout.json"`. If the file does not exist, return `[]`.
     - Parse `src_json` with `json.loads`. If parsing fails, the value is not a `dict`, or `str(doc.get("framework_version") or "").strip() != wt_version`, return `[]`. This guard prevents seeding a stale or corrupt primary-checkout `layout.json` into a worktree cut from a different `base_commit`, which would otherwise trigger `check.system-layout-drift` (warning, exit `1`).
     - Iterate over `((".aw/system/layout.json", Path(repo_root) / ".aw" / "system" / "layout.json"), (".aw/system/layout.schema.json", Path(repo_root) / ".aw" / "system" / "layout.schema.json"))`:
       - Skip if `not src_path.is_file()` or `(Path(wt_path) / rel_path).exists()`.
       - Run `_git(wt_path, ["check-ignore", "-q", rel_path])`; skip if `rc != 0`.
       - Ensure `dst.parent.mkdir(parents=True, exist_ok=True)`. Write `src_path.read_bytes()` to a temporary file `dst.parent / f".{dst.name}.seed.{os.getpid()}.tmp"`, set mode `0o644` with `os.chmod`, and atomically rename via `os.replace`. On any `OSError`, remove the temporary file if present and continue without raising.
       - Append `rel_path` to the returned `seeded` list.
     - Wrap top-level filesystem operations in defensive error handling so `_seed_worktree_layout_artifacts` never raises and never blocks `allocate_worktree`.
   - Call `_seed_worktree_layout_artifacts(repo_root, existing.worktree_path)` directly after `_seed_worktree_index_db(repo_root, existing.worktree_path)` in the `LANE_EMPTY` adoption branch of `allocate_worktree`, and call `_seed_worktree_layout_artifacts(repo_root, wt_path)` directly after `_seed_worktree_index_db(repo_root, wt_path)` in the creation branch of `allocate_worktree`.
   - Do not add any first-party module import to `agent_workflows/worktree_lease.py`.

3. **Specification `69pev-qin86` (`.aw/records/specs/implemented/20260901-unifiedws-01-69pev-qin86-unified-workspace-hierarchy-spec-and-install-time-layout-emi.spec.md` and `.aw/records/meta/69pev-qin86.jsonl`) (E-03)**:
   - Update Section 2.3's consequence paragraph and Section 6.2's `aw check` / `aw doctor` bullet to state explicitly that:
     - `check.system-layout-missing` is registered at `info` (advisory) severity so fresh clones and isolated git worktrees where `.aw/system/VERSION` is tracked and `.aw/system/layout.json` is gitignored still surface recovery guidance while exiting `0`.
     - `check.system-layout-drift` remains `warning` severity (exiting `1`) as the failing backstop whenever an emitted `.aw/system/layout.json` exists and is stale, unparseable, or schema-invalid.
     - `engine.install_into_repo()` remains the sole emission site (Section 6.1); worktree allocation may copy matching already-emitted gitignored files from the primary checkout.
   - Run `aw specs note 69pev-qin86 --message "Amend Sections 2.3 and 6.2 to split check.system-layout-missing (info, non-failing on fresh clones and worktrees) from check.system-layout-drift (warning, failing on stale or invalid emitted files) (IPD 75keb-caz16, backlog 19kat-quh92)"` so the amendment is recorded in `.aw/records/meta/69pev-qin86.jsonl` while status stays `implemented`.

4. **`tests/test_cli_layout.py` and `tests/test_worktree_lease.py` (E-04)**:
   - In `tests/test_cli_layout.py::SystemLayoutRuleRegistrationTests`:
     - Update the registration test to assert `check.system-layout-missing` has severity `info` (`ASSURANCE_REPOSITORY`, `DET_DETERMINISTIC`) and `check.system-layout-drift` has severity `warning` (`ASSURANCE_REPOSITORY`, `DET_DETERMINISTIC`).
     - Update the exit-code test to assert `artifact_core.drift_exit_code([missing_drift]) == 0` and `artifact_core.drift_exit_code([drift_finding]) == 1`.
   - In `tests/test_cli_layout.py::SystemLayoutRuleStateTests`:
     - Update `test_an_installed_workspace_missing_the_document_reports_missing` to assert `drift[0].severity == "info"` while preserving the rule name, location, and `"aw install"` recovery assertions.
     - Update `test_a_missing_schema_sibling_reports_missing` to also assert `drift[0].severity == "info"`.
     - Add behavioral fresh-clone and linked-worktree regression tests:
       1. `test_fresh_git_clone_of_installed_repo_exits_zero_with_info_missing`: install `agent-workflows` into a temporary git repository and commit all tracked files so `.aw/system/VERSION` is tracked and `.aw/system/layout.json` is gitignored. Run `git clone` into a second temporary directory. Assert that `.aw/system/VERSION` exists and `.aw/system/layout.json` does not exist in the clone. Verify that `check_system_layout(clone)` emits `check.system-layout-missing` with `.severity == "info"`, `aw check all --dir <clone> --agent` exits `0` with `check.system-layout-missing` in `diagnostics` (`{"location", "rule"}`) and `findings_by_severity["warning"] == 0` / `findings_by_severity["info"] >= 1`, and `doctor.inspect_repo(clone)` exits `0` with `status == "clean"` and a `check.system-layout-missing` diagnostic at `.severity == "info"`.
       2. `test_manual_git_worktree_add_exits_zero_with_info_missing`: from the same committed installed git repository, create a linked worktree via `git worktree add -b wt-probe <wt_path> HEAD`. Assert that `.aw/system/VERSION` exists and `.aw/system/layout.json` does not exist in `<wt_path>`. Verify that `aw check all --dir <wt_path> --agent` exits `0` with `check.system-layout-missing` in `diagnostics` and `findings_by_severity["warning"] == 0` / `findings_by_severity["info"] >= 1`, and `doctor.inspect_repo(<wt_path>)` exits `0` with `status == "clean"` and a `check.system-layout-missing` diagnostic at `.severity == "info"`.
       3. `test_stale_emitted_layout_in_clone_or_worktree_still_exits_one`: write a version-mismatched `.aw/system/layout.json` into the clone or worktree and verify `aw check all --dir <path> --agent` exits `1` with `check.system-layout-drift` in `diagnostics` and `findings_by_severity["warning"] >= 1`, and `doctor.inspect_repo(<path>)` exits `1` with a `check.system-layout-drift` diagnostic at `.severity == "warning"`.
   - In `tests/test_worktree_lease.py`:
     - Add a `WorktreeLeaseLayoutSeedingTests(unittest.TestCase)` class testing `worktree_lease.allocate_worktree`:
       1. `test_allocate_worktree_seeds_matching_gitignored_layout_artifacts_on_create_and_adopt`: create a git repository with `.aw/.gitignore` ignoring `system/layout.json` and `system/layout.schema.json`, tracked `.aw/system/VERSION` (`"2.0.0\n"`), and gitignored schema-valid `.aw/system/layout.json` and `.aw/system/layout.schema.json` serialized via `layout.build_default_layout().to_json("2.0.0")` and `.to_schema_json()`. Call `allocate_worktree(repo, "lane-seed-create")`. Assert that both files exist in `handle.path`, `git status --porcelain` is empty, and `check_engine.check_system_layout(handle.path)` returns `[]`. Remove `.aw/system/layout.json` inside the empty lane worktree, call `allocate_worktree(repo, "lane-seed-create", allow_adopt=True)` (verifying `disposition == DISPOSITION_ADOPTED`), and assert that `.aw/system/layout.json` is re-seeded cleanly with `check_system_layout(handle.path) == []`.
       2. `test_allocate_worktree_skips_seeding_when_primary_layout_version_mismatches_base`: commit `.aw/system/VERSION` (`"1.0.0\n"`), capture `v1_sha`, then commit `.aw/system/VERSION` (`"2.0.0\n"`) and write primary `.aw/system/layout.json` via `layout.build_default_layout().to_json("2.0.0")`. Call `allocate_worktree(repo, "lane-old-base", base_commit=v1_sha)`. Assert that `.aw/system/layout.json` is not copied into `handle.path` and `check_engine.check_system_layout(handle.path)` emits `check.system-layout-missing` (`info`), never `check.system-layout-drift` (`warning`).
       3. `test_allocate_worktree_skips_seeding_when_layout_paths_not_gitignored`: in a git repository with tracked `.aw/system/VERSION` and primary `.aw/system/layout.json` (serialized for the same version) but without `.aw/.gitignore` rules ignoring `system/layout.json`, call `allocate_worktree(repo, "lane-no-ignore")`. Assert that `.aw/system/layout.json` is not copied into `handle.path` and `git status --porcelain` is empty.

5. **`CHANGELOG.md` (E-05)**:
   - Add one `- Fixed:` bullet under `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state`. State that `check.system-layout-missing` now uses `info` severity so `aw check all` and `aw doctor` exit `0` in fresh clones and isolated git worktrees where `.aw/system/VERSION` is tracked and `.aw/system/layout.json` is gitignored, while `check.system-layout-drift` remains `warning` and exits `1` on stale or invalid emitted files. Also state that `worktree_lease.allocate_worktree` seeds matching gitignored `.aw/system/layout.json` and `.aw/system/layout.schema.json` from the primary checkout when present. Use plain hyphens only (no em or en dashes).

## Deferred / out of scope (with reason)

- Changing `agent_workflows/artifact_core.py::drift_exit_code` or redefining what `warning` severity means across the check engine: `warning` exit-code semantics are a repository-wide contract previously analyzed in completed backlog item `10jag-qey94` and affect nineteen other registered `warning` rules outside this bug.
  - Carrier-Evidence: .aw/records/backlog/done/20260921-warnadvisory-01-10jag-qey94-warning-severity-is-not-advisory.backlog.md
- Tracking `.aw/system/layout.json` or `.aw/system/layout.schema.json` in git: specification `69pev-qin86` Section 2.3 records the maintainer's decision to keep generated layout files gitignored in `.aw/.gitignore` to prevent merge conflicts and generated-file diff churn.
  - Carrier-Declined: deliberate non-goal; specification `69pev-qin86` Section 2.3 explicitly forbids committing generated layout artifacts.
- Calling `agent_workflows/engine.py::emit_layout_artifacts` from `worktree_lease.allocate_worktree` or `aw check`: specification `69pev-qin86` Section 6.1 designates `engine.install_into_repo` as the sole emission site, `aw check` must stay read-only, and `worktree_lease` must remain standard-library-only at module level.
  - Carrier-Declined: deliberate non-goal; read-only check semantics, sole emission site, and standard-library-only `worktree_lease` constraints preclude invoking the installer from checks or worktree allocation.

## Scope check

- Over-scope: none. Every declared file directly fixes or validates backlog item `19kat-quh92`: `agent_workflows/check_engine.py` fixes fresh clones and all worktrees, `agent_workflows/worktree_lease.py` eliminates even advisory `info` noise in runner worktrees cut from an installed primary checkout, specification `69pev-qin86` and its metadata log stay consistent with the shipped rule severity, `tests/test_cli_layout.py` and `tests/test_worktree_lease.py` pin the behavior, and `CHANGELOG.md` records the user-facing fix.
- Under-scope: none. Both environments reported in `19kat-quh92` (fresh clones and isolated git worktrees) are fixed and tested end-to-end with real `git clone`, `git worktree add`, and `worktree_lease.allocate_worktree`, across both `aw check all` and `aw doctor`, while preserving `check.system-layout-drift` as a failing exit-1 gate.

## Required tests / validation

1. Targeted regression tests:
   - `python3 -m pytest -o addopts="" -v tests/test_cli_layout.py tests/test_worktree_lease.py tests/test_worktree_lease_stdlib_only.py`
   - `python3 -m pytest -o addopts="" -v tests/test_doctor.py tests/test_check_finding_path_relativity.py tests/test_system_root_accessor.py tests/test_renderer_boundary.py tests/test_run_preflight.py`
2. Pre-fix falsification check: run the new fresh-clone and `git worktree add` tests in `tests/test_cli_layout.py` against the pre-fix `agent_workflows/check_engine.py` (either in a temporary detached scratch worktree removed immediately afterward when `.git` is writable, or inside the lane before applying `E-01` when a hardened sandbox makes the shared git common dir read-only) and confirm they fail with exit `1` / `warning` before `E-01`.
3. Live check verification in the executing isolated worktree: run `aw check all --agent` and confirm zero `warning` findings for `check.system-layout-missing` (and confirm the rule appears at `info` when `.aw/system/layout.json` is absent, or is absent when seeded).
4. Bare full test suite: `python3 -m pytest` (no `-n0`, no extra `-q`, no `-p no:randomly`).
5. Static type checking: `python3 -m mypy agent_workflows`.
6. Local-leak scan: `aw sanitize --agent`.

## Spec / documentation sync

- `.aw/records/specs/implemented/20260901-unifiedws-01-69pev-qin86-unified-workspace-hierarchy-spec-and-install-time-layout-emi.spec.md` and `.aw/records/meta/69pev-qin86.jsonl` (E-03): amend Sections 2.3 and 6.2 to document the split severity (`check.system-layout-missing` at `info`, `check.system-layout-drift` at `warning`) and record the note via `aw specs note 69pev-qin86`.
- `CHANGELOG.md` (E-05): add one `- Fixed:` entry under `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state`.

## Open questions

None.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: `blocked`, `failed`, `pass`, `pending`; the pre-transition gate requires `pass`. Runtime-demonstration reachability rule: each `V-*` item below cites either a diff check, a direct command-line interface (CLI) or Python invocation, or a test result produced by the matching `E-*` item.

- [ ] V-01 validates E-01
  - Required evidence: paste `git diff agent_workflows/check_engine.py` showing `RULE_REGISTRY["check.system-layout-missing"]` changed to `info`, `RULE_REGISTRY["check.system-layout-drift"]` unchanged at `warning`, and updated explanatory comments/docstring, plus passing `pytest` output pinning the contrastive registry/exit-code contract (`check.system-layout-missing` at `info` -> `drift_exit_code == 0`, `check.system-layout-drift` at `warning` -> `drift_exit_code == 1`) and the fresh-clone, linked-worktree, missing-schema, and stale-drift workspace states (for example `tests/test_cli_layout.py::SystemLayoutRuleRegistrationTests` and `tests/test_cli_layout.py::SystemLayoutRuleStateTests`).
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste `git diff agent_workflows/worktree_lease.py` showing `_seed_worktree_layout_artifacts` (with `VERSION` match, `git check-ignore`, atomic `os.replace`, mode `0o644`, and non-raising behavior) wired into both adoption and creation branches of `allocate_worktree`, plus passing `pytest` output pinning create/adopt layout seeding, version-mismatch skip, unignored-repo skip, clean `git status`, and stdlib-only module imports (for example `tests/test_worktree_lease.py::WorktreeLeaseLayoutSeedingTests` and `tests/test_worktree_lease_stdlib_only.py`).
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `git diff .aw/records/specs/implemented/20260901-unifiedws-01-69pev-qin86-unified-workspace-hierarchy-spec-and-install-time-layout-emi.spec.md`, the `aw specs note 69pev-qin86` command output, and the tail of `aw show 69pev-qin86 --history` showing the recorded amendment note with `status: implemented` preserved.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste exact commands, outputs, and exit codes for (a) `python3 -m pytest -o addopts="" -v tests/test_cli_layout.py tests/test_worktree_lease.py tests/test_worktree_lease_stdlib_only.py` (exit `0`), (b) `python3 -m pytest -o addopts="" -v tests/test_doctor.py tests/test_check_finding_path_relativity.py tests/test_system_root_accessor.py tests/test_renderer_boundary.py tests/test_run_preflight.py` (exit `0`), (c) the pre-fix falsification run showing the new fresh-clone and `git worktree add` tests in `tests/test_cli_layout.py` fail before `E-01` (including scratch worktree removal exit `0` if a detached scratch worktree was used), (d) live `aw check all --agent` in the executing worktree showing zero `warning` findings for `check.system-layout-missing`, (e) bare `python3 -m pytest` (exit `0`), (f) `python3 -m mypy agent_workflows` (exit `0`), and (g) `aw sanitize --agent` (exit `0`, `findings: 0`).
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: paste `git diff CHANGELOG.md` showing one added `- Fixed:` bullet under `## 2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` with no em or en dashes and no unrelated edits.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`status: approved` in `aw show 75keb-caz16`, for example `aw ipd set approved 75keb-caz16 --by-human --message "..."`), under the repository execution contract:

- **Isolation and ordering**: execute in an isolated git worktree (`aw work begin 75keb-caz16` or under `aw oc run`, `aw agy run`, or `aw codex run`), then perform `E-01` through `E-05` in dependency order.
- **Scope fence**: modify only the declared `scope_paths` recorded in `.aw/records/meta/75keb-caz16.jsonl` (`agent_workflows/check_engine.py`, `agent_workflows/worktree_lease.py`, `tests/test_cli_layout.py`, `tests/test_worktree_lease.py`, `.aw/records/specs/**/20260901-unifiedws-01-69pev-qin86-unified-workspace-hierarchy-spec-and-install-time-layout-emi.spec.md`, `.aw/records/meta/69pev-qin86.jsonl`, and `CHANGELOG.md`) unless an additional edit is genuinely required; justify any out-of-scope edit with `--scope-reason` and any unmodified declared path with `--scope-ack`.
- **Shared-checkout safety**: uncommitted changes and untracked files you did not create are not yours; never revert, stage, commit, discard, or clean up another party's work.
- **Commits and pushing**: commit only files you changed through `aw commit 75keb-caz16 -- <paths>`. Never use `git add -A`, bare `git add`, `git commit -a`, or `git stash`, and never push or tag without explicit human authorization.
- **Verification honesty**: paste real command outputs and exit codes for every `V-*` item, and write no code-pinning tests (`inspect`, `ast`, regex, or source-reading assertions).
- **Lifecycle transition**: never hand-`git mv` this plan to `.aw/records/plans/executed/`. When executing under a runner (`aw oc run`, `aw agy run`, or `aw codex run`), the runner owns the begin receipt and self-finalizes; leave the plan in `.aw/records/plans/pending/`. In a standalone session, begin with `aw ipd begin 75keb-caz16 --actor <agent/model>` and finalize only via `aw ipd finalize 75keb-caz16 --actor <agent/model> --message "<summary>" --apply` after every `E-*` reads `performed`, every `V-*` reads `pass`, and `aw ipd lint --phase pre-transition .aw/records/plans/pending/20261209-worktreelay-01-75keb-caz16-make-check-system-layout-missing-advisory-and-seed-layout-ar.ipd.md` reports conforming. Inherits `blocks_release: next` and `from_backlog: 19kat-quh92` from backlog item `19kat-quh92`.
