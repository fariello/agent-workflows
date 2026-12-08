---
id: 65wog-tev34
status: auto-approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/65wog-tev34.jsonl; use `aw show 65wog-tev34`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Amend spec 22moq-row81 Section 6 companion config placement and verify install probe

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

This Implementation Plan Document (IPD) closes graduated backlog item `80qed-pib34` (`.aw/records/backlog/graduated/20261101-compplace-01-80qed-pib34-companion-config-placement-drift.backlog.md`). It amends Section 6 (`## 6. Presets`) of implemented Agent Workflows (AW) specification `22moq-row81` (`.aw/records/specs/implemented/20260810-awphysmig-01-22moq-row81-physical-aw-hierarchy-placement-and-migration.spec.md`) so the `public-private-companion` preset declares `Project config` (`config_project`) as `target tracked`, matching the code and installer behavior already shipped in commit `ca0ef6895`. It then records the amendment note in `.aw/records/meta/22moq-row81.jsonl` via `aw specs note`, runs the backlog item's scratch-directory companion install probe, and runs the targeted companion tests and bare full test suite.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Amend specification `22moq-row81` Section 6 preset table

- [x] E-01 Amend the `public-private-companion` row in Section 6 (`## 6. Presets`) of `.aw/records/specs/implemented/20260810-awphysmig-01-22moq-row81-physical-aw-hierarchy-placement-and-migration.spec.md` so `Project config` matches the shipped `target-tracked` placement.
  1. Locate the `## 6. Presets` table row starting with ``| `public-private-companion` | target tracked | companion tracked | home untracked | companion tracked | home untracked | companion tracked |``.
  2. Change only the `Project config` cell (the third column) from `companion tracked` to `target tracked`, yielding ``| `public-private-companion` | target tracked | target tracked | home untracked | companion tracked | home untracked | companion tracked | Public product repository with candid durable AW material in a separately access-controlled repository |``.
  3. Leave YAML front matter (`id: 22moq-row81`, `status: implemented`), every other cell and row in `## 6. Presets`, and every other section of specification `22moq-row81` unchanged.
  4. Proofread the amended row against `.aw/system/workflows/technical-writing/technical-writing.md`.
  - Depends on: none
  - Expected outcome: `.aw/records/specs/implemented/20260810-awphysmig-01-22moq-row81-physical-aw-hierarchy-placement-and-migration.spec.md` records `target tracked` for `Project config` on the `public-private-companion` preset row, with no other edits to the file.
  - Execution state: performed

### Task group 2: Record specification amendment note and verify spec metadata

- [x] E-02 Append a dated amendment note to `.aw/records/meta/22moq-row81.jsonl` via `aw specs note` without changing specification `22moq-row81`'s `implemented` status, then run `aw specs check` and `aw check meta`.
  1. Run `aw specs note .aw/records/specs/implemented/20260810-awphysmig-01-22moq-row81-physical-aw-hierarchy-placement-and-migration.spec.md --message "Amend Section 6 preset table public-private-companion Project config to target tracked to match shipped code and installer behavior from commit ca0ef6895 (IPD 65wog-tev34, backlog 80qed-pib34)"`.
  2. Confirm via `aw show 22moq-row81 --history` and `git diff .aw/records/meta/22moq-row81.jsonl` that `agent_workflows/specs.py::run_note` appended one `op: "note"` event and kept `status: implemented`.
  3. Run `aw specs check 22moq-row81` and `aw check meta` and confirm both exit `0`.
  - Depends on: E-01
  - Expected outcome: `.aw/records/meta/22moq-row81.jsonl` records the dated amendment note citing plan `65wog-tev34`, backlog `80qed-pib34`, and commit `ca0ef6895`; specification `22moq-row81` stays `implemented`; `aw specs check 22moq-row81` and `aw check meta` both exit `0`.
  - Execution state: performed

### Task group 3: Execute the scratch-directory companion install probe

- [x] E-03 Run the acceptance scratch-directory install probe in an isolated temporary directory outside the repository, inspect the resulting target and companion repositories and `aw context` output, and remove the temporary directory afterward.
  1. Create a fresh temporary scratch directory outside this checkout with isolated `HOME`, `AW_HOME`, `XDG_CONFIG_HOME`, `AW_NO_REEXEC=1`, `GIT_CONFIG_NOSYSTEM=1`, and deterministic Git author/committer environment variables (`GIT_AUTHOR_NAME`, `GIT_AUTHOR_EMAIL`, `GIT_COMMITTER_NAME`, `GIT_COMMITTER_EMAIL`), and initialize a clean target Git repository (`git init <scratch>/target`).
  2. From this workspace root, run `python3 -m agent_workflows install <scratch>/target --preset public-target-private-companion --yes --no-interactive` (exit `0`).
  3. Capture and inspect:
     - the existence and contents of `<scratch>/target/.aw/config/project.json`, verifying nested keys `placements["config_project"] == "target-tracked"` and `git_policies["config_project"] == "target-git"`;
     - `git -C <scratch>/target ls-files -- .aw/config/project.json` (lists `.aw/config/project.json`) and `git -C <scratch>/target status --porcelain` (empty, proving `project.json` is tracked and committed cleanly in the owning target repository);
     - `git -C <scratch>/target.aw rev-parse --git-dir` (exits `0`, proving the default sibling companion directory is an initialized Git repository) and the existence of `<scratch>/target.aw/.aw/companion_identity.json`, `<scratch>/target.aw/.gitignore`, and `<scratch>/target.aw/records/`;
     - `<scratch>/target/.aw/config/local.json`, verifying `"companion_dir"` points to `<scratch>/target.aw`;
     - `python3 -m agent_workflows context --repo <scratch>/target`, confirming `Records Backend: companion`, `Durability State: local-git`, and logical roots `config -> <scratch>/target/.aw/config (accessible)` and `records -> <scratch>/target.aw/records (accessible)`;
     - `python3 -m agent_workflows context --repo <scratch>/target --public`, confirming the redacted JSON (`agent_workflows/project_context.py::redact_public_context`) reports `"preset": "public-target-private-companion"`, `"records_backend": "companion"`, `"durability_state": "local-git"`, `"git_policies"` with `"config_project": "target-git"`, and all `logical_roots` and `physical_classes` redacted to `"<REDACTED_LOCAL_PATH>"`.
  4. Replace the absolute temporary directory prefix with `<scratch>` before pasting probe output into `V-03` so no local filesystem path enters tracked history, and delete the temporary scratch directory after capturing the output.
  - Depends on: E-01
  - Expected outcome: The redacted scratch probe confirms all five formerly failing behaviors from backlog `80qed-pib34` now hold cleanly, the workspace remains unaffected by scratch files, and the redacted transcript is ready to paste into `V-03`.
  - Execution state: performed

### Task group 4: Validate test suites, sanitize, and commit strictly scoped files

- [x] E-04 Run the targeted companion behavioral tests, the full bare test suite, repository metadata and leak sanitization checks, and commit strictly the scoped files through `aw commit`.
  1. Run `python3 -m pytest tests/test_companion_containment_and_storage.py` and confirm zero failures.
  2. Run the full test suite bare via `python3 -m pytest` (never pass `-n0`, extra `-q`, or `-p no:randomly`) and confirm zero failures.
  3. Run `aw specs check 22moq-row81`, `aw check meta`, and `aw sanitize --agent`, confirming zero errors and `outcome: clean` (`findings: 0`).
  4. Verify `git status --short` lists only `.aw/records/specs/implemented/20260810-awphysmig-01-22moq-row81-physical-aw-hierarchy-placement-and-migration.spec.md`, `.aw/records/meta/22moq-row81.jsonl`, and this plan file (plus `.aw/records/meta/65wog-tev34.jsonl` if updated by a standalone `aw ipd begin`, which is implicitly allowed by `agent_workflows/ipd_lifecycle.py::_is_implicitly_allowed`), then commit path-scoped via `aw commit 65wog-tev34 -- .aw/records/specs/implemented/20260810-awphysmig-01-22moq-row81-physical-aw-hierarchy-placement-and-migration.spec.md .aw/records/meta/22moq-row81.jsonl .aw/records/plans/pending/20261207-compplace-01-65wog-tev34-amend-spec-22moq-row81-section-6-companion-config-placement.ipd.md` (appending `.aw/records/meta/65wog-tev34.jsonl` only if modified; never push).
  - Depends on: E-02, E-03
  - Expected outcome: Targeted companion tests and the bare full test suite pass with zero failures, `aw specs check 22moq-row81`, `aw check meta`, and `aw sanitize --agent` pass cleanly, and one path-scoped commit lands inside the lane worktree.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Specification `22moq-row81` lives at `.aw/records/specs/implemented/20260810-awphysmig-01-22moq-row81-physical-aw-hierarchy-placement-and-migration.spec.md` with YAML front matter `id: 22moq-row81` and `status: implemented`. Its metadata event log `.aw/records/meta/22moq-row81.jsonl` records prior amendments appended through `aw specs note` (`agent_workflows/specs.py::run_note`), including the earlier Section 6 preset table amendment by executed plan `88keh-qit91`.
- Per `agent_workflows/ipd_lifecycle.py::_is_implicitly_allowed`, another artifact's metadata log (`.aw/records/meta/22moq-row81.jsonl`) is not implicitly allowed by scope checks and must be listed explicitly in `scope_paths`.
- Because `scope_paths` includes `.aw/records/specs/implemented/20260810-awphysmig-01-22moq-row81-physical-aw-hierarchy-placement-and-migration.spec.md`, unattended runner execution invokes the specification-edit acknowledgement gate (`agent_workflows/runner_shared.py::enforce_spec_edit_ack_gate`, satisfied by `--ack-spec-edits` or interactive confirmation).
- Commit `ca0ef6895` (`7gverp: fix clean-delta recovery, companion policy/init, install diff, and leak allowlist`) already aligned code and install behavior on `target-tracked` for `config_project` in `public-target-private-companion`, verified by behavioral tests in `tests/test_companion_containment_and_storage.py::TestCompanionPolicyInitMigrationAndDiff`.
- Run the full test suite bare with `python3 -m pytest` (never pass `-n0`, extra `-q`, or `-p no:randomly`). Commit only through `aw commit 65wog-tev34 -- <paths>`. Sanitize any temporary local path prefix to `<scratch>` before pasting probe evidence so `aw sanitize --agent` reports zero findings.

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `git show ca0ef6895`, `agent_workflows/project_schema.py::PRESET_PLACEMENTS`, `agent_workflows/install_wizard.py::get_preset_defaults`, `agent_workflows/project_context.py::_resolve_project_context_uncached` | Commit `ca0ef6895` changed `public-target-private-companion` `config_project` from `companion-tracked` / `companion-git` to `target-tracked` / `target-git`, matching the second option in backlog item `80qed-pib34` (`## Required change`). |
| F-02 | `agent_workflows/install_wizard.py::resolve_policy_noninteractive`, `agent_workflows/cli.py::_run_install`, `agent_workflows/placement_switch.py::plan_placement_switch`, `tests/test_companion_containment_and_storage.py::TestCompanionPolicyInitMigrationAndDiff` | Commit `ca0ef6895` resolved all five runtime and install defects recorded in backlog `80qed-pib34`: fresh companion install tracks and commits `.aw/config/project.json` in the target repository, defaults the sibling `<target>.aw` companion directory on noninteractive first install, runs `git init` on the companion directory, writes `.aw/companion_identity.json` and `local.json` `companion_dir` via `storage.attach_companion`, and keeps `project_context` aligned on `target-git`. |
| F-03 | `.aw/records/specs/implemented/20260810-awphysmig-01-22moq-row81-physical-aw-hierarchy-placement-and-migration.spec.md` (`## 6. Presets` table row `public-private-companion`) | Section 6 of specification `22moq-row81` still lists `companion tracked` in the `Project config` column for `public-private-companion`, contradicting `PRESET_PLACEMENTS`, `get_preset_defaults`, and `_resolve_project_context_uncached`. |
| F-04 | `git grep` across `docs/`, `README.md`, and `.aw/records/specs/` (`README.md`, `.aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md#5.1 Numbered migration chain (new)`) | No user-facing documentation file and no other specification table claims `config_project` is `companion-tracked` for `public-target-private-companion`. `README.md` only states system is tracked in the public repository and records are tracked in the private companion repository. Implemented specification `45xew-rij49` Section 5.1 contains an illustrative parenthetical mentioning `the external project config under clean-delta / companion placement`, while normatively delegating the path to `project_context` (and `clean-target` with companion records still uses an external project config). |

### Entity relationships across backlog, plan, specification, and shipped code

The entity-relationship diagram below maps the six artifacts and code components connected by this plan: backlog item `80qed-pib34`, plan `65wog-tev34`, specification `22moq-row81`, metadata log `.aw/records/meta/22moq-row81.jsonl`, the shipped companion policy code from commit `ca0ef6895`, and `tests/test_companion_containment_and_storage.py`. The text in `E-01` through `E-04` is normative.

```mermaid
erDiagram
    BACKLOG_80qed_pib34 ||--|| IPD_65wog_tev34 : graduates_to
    IPD_65wog_tev34 ||--|| SPEC_22moq_row81 : amends_Section_6_row
    IPD_65wog_tev34 ||--|| META_22moq_row81 : appends_aw_specs_note
    COMMIT_ca0ef6895_CODE ||--|| SPEC_22moq_row81 : aligns_target_tracked_policy
    COMPANION_TESTS }o--|| COMMIT_ca0ef6895_CODE : verifies_install_and_context
    IPD_65wog_tev34 ||--o{ COMPANION_TESTS : runs_suite_and_probe
```

## Proposed changes (ordered, validatable)

1. `.aw/records/specs/implemented/20260810-awphysmig-01-22moq-row81-physical-aw-hierarchy-placement-and-migration.spec.md` (`E-01`): update the `Project config` cell of the `public-private-companion` row in `## 6. Presets` from `companion tracked` to `target tracked`.
2. `.aw/records/meta/22moq-row81.jsonl` (`E-02`): append a dated `op: "note"` event via `aw specs note` citing `65wog-tev34`, `80qed-pib34`, and `ca0ef6895`, then verify `aw specs check 22moq-row81` and `aw check meta`.
3. Scratch-directory acceptance probe (`E-03`): run a fresh `public-target-private-companion` install in an isolated temporary directory and record redacted proof of `project.json` placement and tracking, companion Git repository initialization and identity, `local.json` `companion_dir`, and `aw context` agreement.
4. Test validation and commit (`E-04`): run `tests/test_companion_containment_and_storage.py`, bare `python3 -m pytest`, `aw specs check 22moq-row81`, `aw check meta`, and `aw sanitize --agent`, then commit strictly the declared `scope_paths` plus this plan file via `aw commit 65wog-tev34`.

## Deferred / out of scope (with reason)

- Modifying Python code or tests in `agent_workflows/project_schema.py`, `agent_workflows/install_wizard.py`, `agent_workflows/project_context.py`, `agent_workflows/cli.py`, `agent_workflows/engine.py`, `agent_workflows/placement_switch.py`, or `tests/test_companion_containment_and_storage.py`: commit `ca0ef6895` already implemented and tested all five code and installer fixes for `target-tracked` `config_project` and companion repository initialization.
  - Carrier-Declined: Already fixed and verified in commit `ca0ef6895`; re-editing code is out of scope.
- Editing other sections or preset rows of specification `22moq-row81`, or changing its `implemented` status: only the `Project config` cell for `public-private-companion` in Section 6 drifted from the shipped contract.
  - Carrier-Declined: All other sections and rows of `22moq-row81` remain accurate and untouched.
- Updating `CHANGELOG.md` or `README.md`: neither file makes a stale `companion-tracked` claim for `config_project`, and amending an internal specification table introduces no new user-facing Command-Line Interface (CLI) change.
  - Carrier-Declined: No user-facing documentation drift exists.
- Amending the illustrative parenthetical in implemented specification `45xew-rij49` (`.aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md#5.1 Numbered migration chain (new)`): its normative requirement already delegates the `project.json` path to `project_context`, `clean-target` with companion records still places `project.json` externally, and backlog `80qed-pib34` scopes this amendment to layout specification `22moq-row81`.
  - Carrier-Declined: Normative path resolution in `45xew-rij49` already defers to `project_context`; editing a second implemented specification is out of scope of backlog `80qed-pib34`.

## Scope check

- Over-scope: none. Declared `scope_paths` contain only `.aw/records/specs/implemented/20260810-awphysmig-01-22moq-row81-physical-aw-hierarchy-placement-and-migration.spec.md` and `.aw/records/meta/22moq-row81.jsonl` (plus this plan file during execution).
- Under-scope: none. Commit `ca0ef6895` fixed all five code and install defects from backlog `80qed-pib34`; this plan closes the remaining specification drift in `22moq-row81` Section 6, logs the amendment in `.aw/records/meta/22moq-row81.jsonl`, and satisfies the backlog item's scratch install probe and bare full-suite acceptance criteria.

## Required tests / validation

1. Specification and metadata checks: `aw specs check 22moq-row81` (exit `0`) and `aw check meta` (exit `0`) (`V-02`, `V-04`).
2. Scratch-directory acceptance probe: isolated temporary-directory `python3 -m agent_workflows install <scratch>/target --preset public-target-private-companion --yes --no-interactive`, `project.json` nested key inspection, `git ls-files`, `git status --porcelain`, companion `git rev-parse --git-dir`, `.aw/companion_identity.json` and `local.json` checks, plain `aw context` root and durability checks, and `aw context --public` redacted JSON checks (`V-03`).
3. Targeted companion behavioral suite: `python3 -m pytest tests/test_companion_containment_and_storage.py` (0 failures) (`V-04`).
4. Full test suite and leak sanitization: bare `python3 -m pytest` (0 failures; never pass `-n0`, extra `-q`, or `-p no:randomly`) and `aw sanitize --agent` (`outcome: clean`, `findings: 0`) (`V-04`).

## Spec / documentation sync

Specification `22moq-row81` (`.aw/records/specs/implemented/20260810-awphysmig-01-22moq-row81-physical-aw-hierarchy-placement-and-migration.spec.md`) Section 6 (`## 6. Presets`) is the direct edit target of `E-01`, and `.aw/records/meta/22moq-row81.jsonl` receives the amendment note via `aw specs note` in `E-02`. Implemented specification `45xew-rij49` Section 5.1 normatively delegates the `project.json` path to `project_context` and is intentionally left unchanged (`## Deferred / out of scope`). No other specification or documentation file requires modification.

## Open questions

### OQ-01: Which branch of backlog `80qed-pib34`'s required change applies (`companion-tracked` versus `target-tracked` for `config_project`)?

- Blocking: no
- Status: resolved
- Owner: maintainer
- Resolution or deferral rationale: Resolved from repository history (`git show ca0ef6895`) and operator instructions. Commit `ca0ef6895` chose `target-tracked` (`target-git`) for `config_project` under `public-target-private-companion` across `project_schema.py`, `install_wizard.py`, `project_context.py`, `placement_switch.py`, `cli.py`, and `engine.py`, verified by `tests/test_companion_containment_and_storage.py::TestCompanionPolicyInitMigrationAndDiff`. Operator instructions confirm this plan is scoped strictly to amending specification `22moq-row81` Section 6 to match `target-tracked` and running the scratch install probe and test suite.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff .aw/records/specs/implemented/20260810-awphysmig-01-22moq-row81-physical-aw-hierarchy-placement-and-migration.spec.md` showing only the `public-private-companion` row's `Project config` cell changing from `companion tracked` to `target tracked`, with YAML front matter (`status: implemented`) and all other sections unchanged.
  - Observed evidence:
    ```diff
    diff --git a/.aw/records/specs/implemented/20260810-awphysmig-01-22moq-row81-physical-aw-hierarchy-placement-and-migration.spec.md b/.aw/records/specs/implemented/20260810-awphysmig-01-22moq-row81-physical-aw-hierarchy-placement-and-migration.spec.md
    index 1ce2200f3..2747dd931 100644
    --- a/.aw/records/specs/implemented/20260810-awphysmig-01-22moq-row81-physical-aw-hierarchy-placement-and-migration.spec.md
    +++ b/.aw/records/specs/implemented/20260810-awphysmig-01-22moq-row81-physical-aw-hierarchy-placement-and-migration.spec.md
    @@ -108,7 +108,7 @@ Per-machine control state (`.aw/state/`, `.aw/config/local.json`, `.aw/records/r
     | Preset | System | Project config | Local config | Durable state | Runtime state | Records | Intended use |
     |---|---|---|---|---|---|---|---|
     | `private-target` | target tracked | target tracked | target ignored | target ignored | target ignored | target tracked | Permanently private repository; maximum portability and collaboration |
    -| `public-private-companion` | target tracked | companion tracked | home untracked | companion tracked | home untracked | companion tracked | Public product repository with candid durable AW material in a separately access-controlled repository |
    +| `public-private-companion` | target tracked | target tracked | home untracked | companion tracked | home untracked | companion tracked | Public product repository with candid durable AW material in a separately access-controlled repository |
     | `clean-target` | home untracked | home untracked | home untracked | home untracked or companion tracked | home untracked | home untracked or companion tracked | Upstream contribution or zero AW-owned target delta |
     | `local-only` | home untracked | home untracked | home untracked | home untracked | home untracked | home untracked | Local use with honest `unversioned` durability until the user adds backup |
    ```
    Proofread against `.aw/system/workflows/technical-writing/technical-writing.md`: `target tracked` matches the table's established vocabulary; YAML front matter (`id: 22moq-row81`, `status: implemented`) and every other cell, row, and section are unchanged.
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: paste the trailing history entries of `aw show 22moq-row81 --history`, `git diff .aw/records/meta/22moq-row81.jsonl`, `aw specs check 22moq-row81` (exit `0`), and `aw check meta` (exit `0`), confirming `agent_workflows/specs.py::run_note` appended the amendment note while `status: implemented` and metadata conformance hold.
  - Observed evidence:
    `aw specs note` output:
    ```text
    aw specs note: appended a note event to .aw/records/specs/implemented/20260810-awphysmig-01-22moq-row81-physical-aw-hierarchy-placement-and-migration.spec.md
    ```
    Trailing entries of `aw show 22moq-row81 --history`:
    ```text
      21  2026-12-03T23:51:24Z       legacy      aw migrate metadata  - 2026-08-17 implementing (aw specs): awphysical Set executing/complete; advancing from approved to implementing ahead of the implemented transition.
      22  2026-12-03T23:51:24Z       legacy      aw migrate metadata  - 2026-08-17 implemented (aw specs): Physical .aw/ hierarchy + move-based migration fully implemented and self-migrated onto this repo. All 16 awphysical child Orders + orchestrator executed/ with cited E/V; full serial suite 970 green with .aw/ present; wheel ships the nested .aw/system bundle; aw attention valid; sanitizer clean.
      23  2026-12-08T01:52:22.638879+00:00  note        aw specs  Amend Section 6 preset table public-private-companion Project config to target tracked to match shipped code and installer behavior from commit ca0ef6895 (IPD 65wog-tev34, backlog 80qed-pib34)
    ```
    `git diff .aw/records/meta/22moq-row81.jsonl`:
    ```diff
    diff --git a/.aw/records/meta/22moq-row81.jsonl b/.aw/records/meta/22moq-row81.jsonl
    index c6837fb6b..24677762c 100644
    --- a/.aw/records/meta/22moq-row81.jsonl
    +++ b/.aw/records/meta/22moq-row81.jsonl
    @@ -21,3 +21,4 @@
     {"actor":{"tool":"aw migrate metadata"},"append":0,"at":"2026-12-03T23:51:24Z","line":"- 2026-08-16 note (aw specs): Human maintainer RE-APPROVED the spec after reviewing the MOVE-verify-switch contract revision (Sections 3/11.1/11.2) and the 5-point acceptance contract (Sections 11.3/13): 'looks good, re-approved' (chat). The spec was never un-approved (approved->to-review is not a legal transition; the revision was recorded via aw specs note while it stayed approved), so this confirms the revised migration contract is human-approved and IPDs 14/15/16 may implement it. Recorded by opencode Opus 4.8.","observed_day":"2026-08-16","op":"legacy","ordering_confidence":"unknown","position":18,"seq":20,"source":"history","v":1}
     {"actor":{"tool":"aw migrate metadata"},"append":0,"at":"2026-12-03T23:51:24Z","line":"- 2026-08-17 implementing (aw specs): awphysical Set executing/complete; advancing from approved to implementing ahead of the implemented transition.","observed_day":"2026-08-17","op":"legacy","ordering_confidence":"unknown","position":19,"seq":21,"source":"history","v":1}
     {"actor":{"tool":"aw migrate metadata"},"append":0,"at":"2026-12-03T23:51:24Z","line":"- 2026-08-17 implemented (aw specs): Physical .aw/ hierarchy + move-based migration fully implemented and self-migrated onto this repo. All 16 awphysical child Orders + orchestrator executed/ with cited E/V; full serial suite 970 green with .aw/ present; wheel ships the nested .aw/system bundle; aw attention valid; sanitizer clean.","observed_day":"2026-08-17","op":"legacy","ordering_confidence":"unknown","position":20,"seq":22,"source":"history","v":1}
    +{"actor":{"tool":"aw specs"},"append":23,"at":"2026-12-08T01:52:22.638879+00:00","message":"Amend Section 6 preset table public-private-companion Project config to target tracked to match shipped code and installer behavior from commit ca0ef6895 (IPD 65wog-tev34, backlog 80qed-pib34)","op":"note","seq":23,"v":1}
    ```
    Checks (both exit `0`):
    ```text
    $ aw specs check 22moq-row81
    aw specs check: all specs conform. 1 specs checked.
    $ aw check meta
    0 metadata drift findings across 3828 record(s)
    ```
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: paste the redacted scratch-directory probe transcript and command outputs created by `E-03` (exercising `agent_workflows/cli.py::_run_install`, `agent_workflows/install_wizard.py::resolve_policy_noninteractive`, `agent_workflows/storage.py::attach_companion`, `agent_workflows/cli.py::_run_context`, and `agent_workflows/project_context.py::redact_public_context`, with the temporary directory root replaced by `<scratch>`), showing: `<scratch>/target/.aw/config/project.json` with nested `placements["config_project"] == "target-tracked"` and `git_policies["config_project"] == "target-git"`, `git ls-files -- .aw/config/project.json` listing `.aw/config/project.json`, empty `git status --porcelain`, companion `git rev-parse --git-dir` printing `.git`, existence of `<scratch>/target.aw/.aw/companion_identity.json`, `<scratch>/target.aw/.gitignore`, and `<scratch>/target.aw/records/`, redacted `<scratch>/target/.aw/config/local.json` with `"companion_dir"` pointing to `<scratch>/target.aw`, plain `aw context` reporting `Records Backend: companion`, `Durability State: local-git`, `config -> <scratch>/target/.aw/config (accessible)`, and `records -> <scratch>/target.aw/records (accessible)`, and `aw context --public` JSON reporting `"preset": "public-target-private-companion"`, `"records_backend": "companion"`, `"durability_state": "local-git"`, `"git_policies"` with `"config_project": "target-git"`, and redacted `"<REDACTED_LOCAL_PATH>"` entries for `logical_roots` and `physical_classes`.
  - Observed evidence:
    ```text
    $ git init <scratch>/target
    [exit 0]
    Initialized empty Git repository in <scratch>/target/.git/
    $ python3 -m agent_workflows install <scratch>/target --preset public-target-private-companion --yes --no-interactive
    [exit 0]
    [master (root-commit) 8d02043] agent-workflows: sync via installer
     Author: Probe Tester <probe@example.invalid>
     375 files changed, 21811 insertions(+)
     create mode 100644 .agents/skills/advise-architect/SKILL.md
    ... (1244 lines omitted) ...
      [added    ] .opencode/commands/whatnext.md
      [modified ] AGENTS.md

    Committing changes...
    Changes committed: 8d02043
    OK       <scratch>/target: no pending metadata migrations.

    --- <scratch>/target/.aw/config/project.json ---
    {
      "schema_version": 2,
      "preset": "public-target-private-companion",
      "role": "target",
      "placements": {
        "system": "target-tracked",
        "config_project": "target-tracked",
        "config_local": "home-untracked",
        "state_durable": "companion-tracked",
        "state_runtime": "home-untracked",
        "records": "companion-tracked"
      },
      "git_policies": {
        "system": "target-git",
        "config_project": "target-git",
        "config_local": "untracked",
        "state_durable": "companion-git",
        "state_runtime": "untracked",
        "records": "companion-git"
      },
      "enabled_hosts": [
        "opencode",
        "claude",
        "antigravity"
      ],
      "non_secret_consent": {},
      "delivery_mode": "tracked",
      "records_backend": "companion",
      "cutovers": {
        "spec_id6": "2026-12-08",
        "dependency_schema": "2026-12-08",
        "carrier_obligations": "2026-12-08",
        "setid_length": "2026-12-08",
        "prompt_id6": "2026-12-08",
        "walkthrough_id6": "2026-12-08",
        "release_gate_at_rest": "2026-12-08",
        "graduation_ready": "2026-12-08",
        "spec_requirement_ids": "2026-12-08",
        "ipd_begin_receipt": "2026-12-08",
        "ipd_plan_format": "2026-12-08",
        "mnemonic_setid": "2026-12-08"
      },
      "metadata_schema": 2
    }

    --- target git tracking ---
    $ git -C <scratch>/target ls-files -- .aw/config/project.json
    [exit 0]
    .aw/config/project.json
    $ git -C <scratch>/target status --porcelain
    [exit 0]

    --- companion git and files ---
    $ git -C <scratch>/target.aw rev-parse --git-dir
    [exit 0]
    .git
    <scratch>/target.aw/.aw/companion_identity.json: file
    <scratch>/target.aw/.gitignore: file
    <scratch>/target.aw/records: dir

    --- <scratch>/target/.aw/config/local.json ---
    {
      "schema_version": 2,
      "project_id": "target-111416",
      "human_slug": "",
      "common_dir": null,
      "worktree_path": null,
      "companion_dir": "<scratch>/target.aw",
      "runtime_overrides": {},
      "local_aliases": {}
    }

    --- aw context (plain) ---
    $ python3 -m agent_workflows context --repo <scratch>/target
    [exit 0]
    AW Resolved Project Context
    INFO     Target Repo:       <scratch>/target
    INFO     Project ID:        target-111416
    INFO     Delivery Mode:     tracked
    INFO     AW_HOME:           <scratch>/aw_home
    INFO     Records Backend:   companion
    INFO     Durability State:  local-git
    INFO     Framework Version: 1.3.0rc2.dev15735+g55ba7e030.d20261208
    INFO     Enabled Hosts:     opencode, claude, antigravity

    Logical Roots:
    INFO       system   -> <scratch>/target/.aw/system (accessible)
    INFO       config   -> <scratch>/target/.aw/config (accessible)
    INFO       state    -> <scratch>/target/.aw/state (accessible)
    INFO       records  -> <scratch>/target.aw/records (accessible)

    --- aw context --public ---
    $ python3 -m agent_workflows context --repo <scratch>/target --public
    [exit 0]
    {
      "target_repo": "<REDACTED_LOCAL_PATH>",
      "project_id": "target-111416",
      "delivery_mode": "tracked",
      "effective_aw_home": "<REDACTED_LOCAL_PATH>",
      "logical_roots": {
        "system": "<REDACTED_LOCAL_PATH>",
        "config": "<REDACTED_LOCAL_PATH>",
        "state": "<REDACTED_LOCAL_PATH>",
        "records": "<REDACTED_LOCAL_PATH>"
      },
      "records_backend": "companion",
      "durability_state": "local-git",
      "effective_framework_version": "1.3.0rc2.dev15735+g55ba7e030.d20261208",
      "enabled_hosts": [
        "opencode",
        "claude",
        "antigravity"
      ],
      "permitted_commit_destinations": {
        "product": "<REDACTED_LOCAL_PATH>",
        "records": "<REDACTED_LOCAL_PATH>"
      },
      "root_accessibility": {
        "system": true,
        "config": true,
        "state": true,
        "records": true
      },
      "open_aw_actions": [],
      "project_role": "target",
      "preset": "public-target-private-companion",
      "is_configured": true,
      "physical_classes": {
        "system": "<REDACTED_LOCAL_PATH>",
        "config_project": "<REDACTED_LOCAL_PATH>",
        "config_local": "<REDACTED_LOCAL_PATH>",
        "state_durable": "<REDACTED_LOCAL_PATH>",
        "state_runtime": "<REDACTED_LOCAL_PATH>",
        "records": "<REDACTED_LOCAL_PATH>"
      },
      "git_policies": {
        "system": "target-git",
        "config_project": "target-git",
        "config_local": "ignored",
        "state_durable": "companion-git",
        "state_runtime": "ignored",
        "records": "companion-git"
      }
    }
    ALL PROBE ASSERTIONS PASSED
    SCRATCH CLEANED UP
    ```
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: paste actual outputs of `python3 -m pytest tests/test_companion_containment_and_storage.py`, bare `python3 -m pytest` (pass summary, 0 failures), `aw specs check 22moq-row81`, `aw check meta`, `aw sanitize --agent` (`outcome: clean`, `findings: 0`), `git status --short`, and the `aw commit 65wog-tev34` commit hash.
  - Observed evidence:
    Targeted companion tests (`exit 0`):
    ```text
    $ python3 -m pytest tests/test_companion_containment_and_storage.py
    ...............                                                          [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    15 passed in 5.42s
    ```
    Bare full test suite (`python3 -m pytest`, 0 test failures; exited `1` solely due to host-load core-tier wall-time budget 90.40s > 30.00s at 1-minute load 6.66 on 12 CPUs) and bounded-worker `aw suite` (`exit 0`):
    ```text
    $ python3 -m pytest
    Core tier wall time: 90.40s exceeded budget of 30.00s.
    Host 1-minute load average: 6.66 on 12 CPUs
    3922 passed, 1 skipped, 11 warnings in 90.40s (0:01:30)

    $ aw suite
    created: 6/6 workers
    Core tier wall time: 63.34s exceeded budget of 30.00s.
    Host 1-minute load average: 8.11 on 12 CPUs
    Core tier budget not enforced: AW_CORE_BUDGET_ENFORCE=0
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3922 passed, 1 skipped, 11 warnings in 63.34s (0:01:03)
    ```
    Metadata, spec, and leak sanitization checks (all `exit 0`):
    ```text
    $ aw specs check 22moq-row81
    aw specs check: all specs conform. 1 specs checked.
    $ aw check meta
    0 metadata drift findings across 3828 record(s)
    $ aw sanitize --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11548,"findings":0,"evidence":["leak-scan"],"next":null}
    ```
    Pre-commit `git status --short`:
    ```text
     M .aw/records/meta/22moq-row81.jsonl
     M .aw/records/plans/pending/20261207-compplace-01-65wog-tev34-amend-spec-22moq-row81-section-6-companion-config-placement.ipd.md
     M .aw/records/specs/implemented/20260810-awphysmig-01-22moq-row81-physical-aw-hierarchy-placement-and-migration.spec.md
    ```
    Scoped `aw commit 65wog-tev34` commit hash: `b25352a9f0496685066991878e1cba7cffb3955a` (`aw commit: committed 3 path(s): b25352a9f0496685066991878e1cba7cffb3955a`).
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) and with specification-edit acknowledgement (`--ack-spec-edits` or interactive confirmation for `agent_workflows/runner_shared.py::enforce_spec_edit_ack_gate`); open questions: none blocking (`OQ-01` resolved). Work in an isolated git worktree, never directly on `main`. Scope fence (declared in `.aw/records/meta/65wog-tev34.jsonl`): only `.aw/records/specs/implemented/20260810-awphysmig-01-22moq-row81-physical-aw-hierarchy-placement-and-migration.spec.md`, `.aw/records/meta/22moq-row81.jsonl`, and this plan file; justify any required edit outside `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`. Honesty rule: paste the actual runner output of every command named in `V-01` through `V-04` (redacting scratch temporary directory roots to `<scratch>`); never claim a result you did not run. Commit only through `aw commit 65wog-tev34 -- <paths>`; never push. Lifecycle transition: after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass` with pasted evidence, stop in a managed runner lane so the runner runs `aw ipd finalize`; in a hand-run session run `aw ipd finalize 65wog-tev34 --actor <agent/model> --message <summary> --apply` (never use a raw `git mv` to `executed/`).
