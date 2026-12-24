---
id: 83pem-tug85
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/83pem-tug85.jsonl; use `aw show 83pem-tug85`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add aw docs cleanup engine and guided setup-repo docs workflow

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Implement Requirements 1 (setup-repo conformance check), 2, and 3 and Acceptance Criteria 2, 3, and 4 of backlog item `39voj-gaj99` after prerequisite child plan `95yaz-jec51` merges. This plan adds a deterministic, idempotent cleanup engine in `agent_workflows/doc_cleanup.py` and exposes it through the `aw docs cleanup` command-line interface (CLI) in `agent_workflows/cli.py` and `agent_workflows/command_surface.py`. It also extends `.aw/system/workflows/setup-repo/setup-repo.md` and `.aw/system/workflows/setup-repo/README.md` with installed documentation parity checks and the guided `/aw-setup-repo docs` cleanup workflow, adds core-tier behavioral tests in `tests/test_doc_cleanup.py`, and verifies the complete Set on combined HEAD.

### Guided documentation cleanup flow

```mermaid
flowchart TD
    A["Run aw doctor --json and aw docs cleanup --json (preview)"] --> B{"Drift found?"}
    B -->|No| C["Zero changes; repo matches baseline"]
    B -->|Stock outdated| D["Direct maintainer to run aw install (backup-first upgrade)"]
    B -->|Customized drift| E{"Target files tracked and clean in git?"}
    E -->|No| F["Fail closed; refuse overwrite until files are tracked and clean"]
    E -->|Yes| G["Confirm via /aw-askme and run aw docs cleanup --apply --yes for mechanical fixes"]
    G --> H{"Ambiguous links or custom-mixed sections remaining?"}
    H -->|Yes| I["Ask maintainer one decision at a time via /aw-askme; preserve custom notes"]
    H -->|No| J["Re-run aw doctor --json and confirm 0 doctor.dangling-doc-reference findings"]
    I --> J
    J --> K["Present git diff for maintainer review (never auto-commit or push)"]
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Deterministic doc-cleanup engine and CLI command surface

- [x] E-01 Implement the deterministic, idempotent documentation cleanup engine in `agent_workflows/doc_cleanup.py`.
  - Depends on: none
  - Expected outcome: Create `agent_workflows/doc_cleanup.py` consuming `agent_workflows/engine.py::iter_scaffold_readme_specs` (proposed) and `agent_workflows/doctor.py::probe_installed_doc_parity` (proposed) from prerequisite `95yaz-jec51` alongside `agent_workflows/doctor.py::probe_installed_doc_references` (single source of truth; zero duplicated hash tables). Define typed dataclasses (`MechanicalChange`, `AmbiguousItem`, `FileCleanupPlan`, `DocCleanupReport`) using portable repo-relative or records-relative POSIX paths (never raw absolute host paths) and functions `plan_doc_cleanup(repo_root: Path, *, source_root: Optional[Path] = None) -> DocCleanupReport` (strictly read-only preview) and `apply_doc_cleanup(repo_root: Path, *, source_root: Optional[Path] = None) -> DocCleanupReport` (guarded apply). Implement four contracts:
    (a) **Stock-outdated separation**: unmodified retired stock READMEs (`classification == "known-stale"`) are listed in `stock_outdated` with recommended action `aw install` and are not silently overwritten by `doc_cleanup`.
    (b) **Safe mechanical edits on `user-owned` drifted files**: resolve `.aw/records/` paths through `agent_workflows/project_context.py::resolve_project_context` and `agent_workflows/project_context.py::project_records_dir` while keeping `.aw/inbox/README.md` under `repo_root` (matching `95yaz-jec51`). Outside fenced code blocks (reusing `agent_workflows/doctor.py::_fence_step`), rewrite unambiguous legacy inline-code path spans (`.agents/workflows/...` to `.aw/system/workflows/...`, `.agents/plans/...` to `.aw/records/plans/...`, `.agents/docs/research/...` to `.aw/records/research/...`, `.agents/docs/specs/...` to `.aw/records/specs/...`, `.agents/docs/walkthroughs/...` to `.aw/records/walkthroughs/...`, `.agents/docs/prompts/...` and `.aw/records/docs/prompts/...` to `.aw/records/prompt-library/...`, `.agents/prompts/...` to `.aw/records/prompts/...`, `.agents/comms/...` to `.aw/records/comms/...`, `.agents/inbox/...` to `.aw/inbox/...`, other `.aw/records/docs/<tree>/...` to `.aw/records/<tree>/...`, and `.agents/README.md` to `.aw/records/README.md`) only when the mapped destination exists in the repository; never rewrite live `.agents/skills/` paths or fenced blocks. Reconcile standalone retired stock boilerplate blocks (skipping any stripped line already present verbatim in `spec.expected_bytes` and matching only affirmative/un-negated legacy claims matching `95yaz-jec51`'s `probe_installed_doc_parity` rules: retired `INDEX.md`/`INDEX.json`/`STATUS.md` notices, retired `.aw/records/docs/` directory listings, legacy `YYYYMMDD-HHMM-NN-` naming boilerplate, or `## Workflow history` boilerplate carrying no custom user prose) against the canonical current template text decoded from `spec.expected_bytes` (so inline-generated `comms/README.md` with `template_name == ""` works without opening a file under `.aw/system/workflows/templates/`). Preserve every custom heading, paragraph, bullet, and repository-specific project note verbatim, and leave healthy customized copies of current templates untouched.
    (c) **Ambiguous items preserved untouched**: record any dangling link with no unique live target and any customized section mixing stale boilerplate with repository-specific prose as an `AmbiguousItem` (`path`, `line`, `kind`, `excerpt`, `reason`, `template_reference` using `spec.template_name` or `"inline:comms/README.md"` for inline specs) without altering that text.
    (d) **Git-tracked diff review safety and idempotency**: before writing any file, `apply_doc_cleanup` resolves each scheduled target file's owning git repository root (supporting `repo_root` and companion git repositories) via `agent_workflows/engine.py::git_available` and checks `git --no-optional-locks status --porcelain -- <target_rel_paths>` inside that owning git root. If any scheduled target lies outside a git work tree, is untracked (`??`), or has uncommitted modifications (any non-empty porcelain status line), fail closed without modifying any file and report the blocking reason and portable relative `dirty_paths`. When all targets are tracked and clean, write only mechanically updated files, leave edits in the working tree for `git diff` review (never commit or push), re-run `agent_workflows/doctor.py::probe_installed_doc_references` to record `dangling_before` and `dangling_after`, and produce zero file changes on a second invocation (idempotent).
  - Execution state: performed

- [x] E-02 Wire the `aw docs` CLI family root and `aw docs cleanup` leaf in `agent_workflows/cli.py`, `agent_workflows/command_surface.py`, and `tests/conformance_matrix.py`.
  - Depends on: E-01
  - Expected outcome: Register the `docs` parser family and `docs cleanup` leaf subcommand in `agent_workflows/cli.py` with `_DESCRIPTIONS` entries for `"docs"` and `"docs cleanup"`, supporting `--dir`, `--apply` (default is read-only preview), `--yes` (required when `--apply` runs under `--agent` or `--json`; missing `--yes` refuses at exit `2` with no files modified), `--agent`, `--json`, `--verbose`, and `--no-color`. Route bare `aw docs` through `agent_workflows/cli.py::_show_family_help` (pointing `next_cmd` to `"aw docs cleanup"`) so bare `aw docs --agent` emits a schema-valid `aw.agent/v1` `cannot-run` error record at exit `2` (satisfying `tests/test_family_root_agent_conformance.py`). Have `aw docs cleanup` emit a typed `CommandResult` through `agent_workflows/renderers.py::get_renderer` with human, `--json`, and `--agent` fact parity and zero raw absolute host/project paths in stdout (satisfying `tests/test_agent_surface_conformance.py` F-08): when previewing (`--apply` absent), emit `applied=False` and include `"--apply"` in `next` (satisfying Section 11.3 in `tests/test_agent_surface_conformance.py`); when applying, emit `complete=True` on completion; exit `0` when clean or applied with zero unresolved errors/ambiguous items, exit `1` when preview reports drift or apply refuses dirty/untracked files or ambiguous items remain, and exit `2` on usage or confirmation refusal. Declare only the leaf `docs cleanup` (`command_class="mutation"`, `human_recipe="preview"`, `agent_record_kind="result"`, `mutation_gate="dry_run_default"`, `legacy_flags=("--json",)`, `exit_contract=(0, 1, 2)`) in `agent_workflows/command_surface.py::COMMAND_INVENTORY` (never declare family roots in `COMMAND_INVENTORY`, which declares leaves only and is gated by `tests/test_conformance_matrix_structure.py` and `tests/test_command_surface_declarations.py`). Add `docs cleanup` to `tests/conformance_matrix.py::RUNNABLE_ARGV` if required so every CLI conformance test passes without exemptions. Use zero em or en dashes in CLI help or output text.
  - Execution state: performed

### Task group 2: Guided `/aw-setup-repo docs` workflow and end-to-end verification

- [x] E-03 Extend `.aw/system/workflows/setup-repo/setup-repo.md` and `.aw/system/workflows/setup-repo/README.md` with installed documentation parity checks and guided cleanup.
  - Depends on: E-02
  - Expected outcome: Update `.aw/system/workflows/setup-repo/setup-repo.md`:
    (a) Document targeted mode `/aw-setup-repo docs` (accepting `docs` via `$ARGUMENTS` already forwarded by `.opencode/commands/aw-setup-repo.md` and `.claude/commands/aw-setup-repo.md`) so operators pointed here by `aw doctor` can jump straight to installed doc parity discovery and Step 1c cleanup without walking unrelated setup steps. State explicitly that targeted `/aw-setup-repo docs` does NOT remove `.aw/setup-repo-needed.md` (which clears only after a full setup-repo pass).
    (b) Extend `## Step 0: Discover the repo` to run `aw doctor --json` and `aw docs cleanup --json` and classify installed documentation parity as `conformant`, `outdated` (unmodified retired stock READMEs upgradable via `aw install`), or `partial` (customized READMEs with stale links or legacy boilerplate).
    (c) Add `### 1c. Installed documentation parity cleanup` specifying the exact guided workflow: separate `known-stale` files (direct to `aw install`) from customized drifted files; verify a tracked, clean git working tree for target files before editing; preview mechanical edits via `aw docs cleanup --json` and ask the maintainer via `../askme/askme.md` before running `aw docs cleanup --apply --yes`; inspect every reported `ambiguous` link or custom-mixed section against the live repository and current templates and ask the maintainer one decision at a time via `../askme/askme.md` before editing while preserving all repository-specific project notes; verify `aw doctor --json` reports zero `doctor.dangling-doc-reference` findings after cleanup; and leave edits in the working tree to present `git diff` for maintainer review (stage only if the maintainer asks; never auto-commit unless asked; never push).
    Update `.aw/system/workflows/setup-repo/README.md` to summarize installed documentation parity cleanup and `/aw-setup-repo docs`. Proofread both files per `.aw/system/workflows/technical-writing/technical-writing.md` with zero em or en dashes.
  - Execution state: performed

- [x] E-04 Add core-marked behavioral tests in `tests/test_doc_cleanup.py`.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: Create `tests/test_doc_cleanup.py` with `pytestmark = pytest.mark.core` testing real git-initialized `aw`-installed repository fixtures end-to-end:
    (a) Fixture containing customized `.aw/records/*/README.md` files with stale `.agents/` links (including `.agents/docs/prompts/` and `.aw/records/docs/prompts/` mapping to `.aw/records/prompt-library/`), retired stock boilerplate (`INDEX.md` / `.aw/records/docs/` / `YYYYMMDD-HHMM-NN-`), and repository-specific project notes: `aw doctor --json` classifies the drift (`doctor.doc-customized-drift` and `doctor.dangling-doc-reference`) and points to cleanup; `aw docs cleanup --json` previews planned edits without modifying disk;
    (b) Running `aw docs cleanup --apply --yes --json` updates stale links and retired boilerplate while preserving repository-specific notes verbatim, leaves edits in `git diff` without committing, and leaves `aw doctor --json` with zero `doctor.dangling-doc-reference` findings;
    (c) Running `aw docs cleanup --apply --yes --json` a second time makes zero file changes (`changed_files == []`) and preserves file bytes identically (idempotent);
    (d) Ambiguous broken links (pointing to nonexistent paths with no live target) and custom-mixed paragraphs are emitted in `ambiguous_items` and left untouched on disk; healthy customized copies of current templates (including `plans/README.md`, `research/README.md`, and inline-generated `comms/README.md`) produce zero mechanical changes and zero ambiguous items;
    (e) Unmodified retired stock READMEs are classified as `stock_outdated` pointing to `aw install`, and `aw install` leaves customized READMEs untouched;
    (f) Safety gates: `aw docs cleanup --apply --yes` refuses (exit `1`, zero files modified) when a target file has uncommitted local edits or is untracked/non-git, and `aw docs cleanup --apply --agent` without `--yes` refuses at exit `2` without modifying files.
  - Execution state: performed

- [x] E-05 Discharge prerequisite carrier and run full combined-HEAD verification for Set `doccleanup`.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: Replace `- Carrier: 95yaz-jec51` below with `- Carrier-Evidence:` pointing to the executed path of `95yaz-jec51` once `95yaz-jec51` is in `executed/`, and run with zero failures on combined HEAD:
    (a) `python3 -m pytest -o addopts="" tests/test_doctor_doc_parity.py tests/test_doc_cleanup.py tests/test_command_surface_declarations.py tests/test_conformance_matrix_structure.py tests/test_family_root_agent_conformance.py tests/test_agent_surface_conformance.py`;
    (b) bare `python3 -m pytest`;
    (c) `python3 -m mypy agent_workflows`;
    (d) `aw check --agent`;
    (e) `aw check citations`.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Every CLI parser leaf in `agent_workflows/cli.py` must be declared in `agent_workflows/command_surface.py::COMMAND_INVENTORY` (which holds leaves only; 0 `command_class="family"` entries), while every bare family root (`aw docs`) routes through `agent_workflows/cli.py::_show_family_help` and passes `tests/test_family_root_agent_conformance.py`. Together with `_DESCRIPTIONS` entries, `tests/test_command_surface_declarations.py`, `tests/test_conformance_matrix_structure.py`, and `tests/test_agent_surface_conformance.py` gate the surface.
- Adding a new first-party module (`agent_workflows/doc_cleanup.py`) requires core-tier behavioral coverage (`pytestmark = pytest.mark.core` in `tests/test_doc_cleanup.py`) so bare `python3 -m pytest` exercises the module under `tests/test_core_module_coverage.py`.
- Prerequisite child plan `95yaz-jec51` defines `ScaffoldReadmeSpec` (with `template_name=""` for inline-generated `comms/README.md` and canonical bytes in `expected_bytes`) and `probe_installed_doc_parity` (skipping lines already present in `expected_bytes` and negated/retirement wording in current templates).
- Existing host command shims `.opencode/commands/aw-setup-repo.md` and `.claude/commands/aw-setup-repo.md` already forward `$ARGUMENTS` to `.aw/system/workflows/setup-repo/setup-repo.md`, so supporting `/aw-setup-repo docs` requires no changes to `.aw/system/workflows/index.md`, shims, skills, or `.aw/system/managed-sections.json`.
- `.aw/system/workflows/setup-repo/setup-repo.md` mandates following `../askme/askme.md` before each change, staying idempotent, and never auto-committing or pushing; its Finish section removes `.aw/setup-repo-needed.md` only after a full setup pass (never on targeted `/aw-setup-repo docs`).
- User-facing prose in `.aw/system/workflows/setup-repo/setup-repo.md`, `.aw/system/workflows/setup-repo/README.md`, `agent_workflows/doc_cleanup.py`, and `agent_workflows/cli.py` must contain zero em or en dashes (`AGENTS.md` execution contract).
- Before executing `E-01`..`E-05`, child plan `95yaz-jec51` must already be `executed` (enforced via `Item-Dependencies: executed:95yaz-jec51`).

## Findings

| ID | Location | Defect | Fix |
| --- | --- | --- | --- |
| F-01 | `agent_workflows/` | No deterministic cleanup module exists to perform safe, idempotent, git-guarded mechanical link and boilerplate reconciliation on customized installed READMEs while surfacing ambiguous sections. | Implement `agent_workflows/doc_cleanup.py` consuming `engine.py` and `doctor.py` parity specs (`E-01`). |
| F-02 | `agent_workflows/cli.py`, `agent_workflows/command_surface.py` | No `aw docs cleanup` CLI entrypoint exists to preview or apply mechanical documentation cleanup across consumer repositories regardless of Python venv isolation. | Register `docs` family root (via `_show_family_help`) and `docs cleanup` leaf in `cli.py`, declare `docs cleanup` in `command_surface.py`, and wire conformance matrix coverage (`E-02`). |
| F-03 | `.aw/system/workflows/setup-repo/setup-repo.md`, `.aw/system/workflows/setup-repo/README.md` | `/aw-setup-repo` does not inspect installed README parity drift or guide maintainers through cleanup and `/aw-askme` resolution of ambiguous customized sections. | Extend Step 0, add targeted `/aw-setup-repo docs` mode (preserving `.aw/setup-repo-needed.md`) and Step 1c cleanup workflow, and update `setup-repo/README.md` (`E-03`). |

## Proposed changes (ordered, validatable)

1. **`agent_workflows/doc_cleanup.py` (`E-01`)**: Create the deterministic cleanup engine (`plan_doc_cleanup`, `apply_doc_cleanup`, and typed report dataclasses) consuming `spec.expected_bytes` and `probe_installed_doc_parity`, separating `stock_outdated`, safe mechanical updates, and `ambiguous_items`, guarded by owning-repo git-tracked cleanliness and post-apply `doctor.probe_installed_doc_references` verification.
2. **`agent_workflows/cli.py`, `agent_workflows/command_surface.py`, and `tests/conformance_matrix.py` (`E-02`)**: Wire `aw docs` (via `_show_family_help`) and `aw docs cleanup` with `_DESCRIPTIONS`, preview-by-default semantics (Section 11.3 `applied=False` + `--apply` in `next`), `--apply` + `--yes` confirmation under `--agent`/`--json`, schema-valid `aw.agent/v1` output with zero absolute host paths, and leaf declaration in `COMMAND_INVENTORY`.
3. **`.aw/system/workflows/setup-repo/setup-repo.md` and `.aw/system/workflows/setup-repo/README.md` (`E-03`)**: Add Step 0 doc-parity discovery, targeted `/aw-setup-repo docs` mode (preserving `.aw/setup-repo-needed.md`), and Step 1c guided cleanup with `/aw-askme` prompts and `aw doctor --json` zero-dangling verification.
4. **`tests/test_doc_cleanup.py` (`E-04`)**: Add core-marked behavioral tests exercising preview, apply, custom-note preservation, healthy customized copies (including `comms/README.md`), zero dangling references post-cleanup, idempotent re-run, ambiguous-item preservation, non-destructive `aw install`, and dirty/untracked/confirmation refusals.
5. **Combined-HEAD verification (`E-05`)**: Discharge `- Carrier: 95yaz-jec51` to `- Carrier-Evidence:` and execute targeted, conformance, core pytest, mypy, `aw check --agent`, and `aw check citations` gates.

## Deferred / out of scope (with reason)

- Single-source scaffold README retired-hash helper in `agent_workflows/engine.py`, `check_engine.py` rule registrations, and `aw doctor` parity drift probe: performed by prerequisite sibling child plan `95yaz-jec51`.
  - Carrier-Evidence: .aw/records/plans/executed/20261224-doccleanup-01-95yaz-jec51-classify-installed-doc-parity-drift-in-engine-and-aw-doctor.ipd.md
- Adding a separate standalone `/aw-cleanup-docs` workflow entry to `.aw/system/workflows/index.md` and host command shims: backlog item `39voj-gaj99` Requirement 2 explicitly authorizes an opt-in mode of `/aw-setup-repo`, and `/aw-setup-repo docs` already forwards arguments through existing shims without adding command/skill bloat.
  - Carrier-Declined: backlog 39voj-gaj99 Requirement 2 delegates the surface choice and authorizes an opt-in mode of /aw-setup-repo.

## Scope check

- Over-scope: none. Every declared file maps directly to Requirements 1, 2, and 3 and Acceptance Criteria 2, 3, and 4 of backlog item `39voj-gaj99`.
- Under-scope: none. Together with prerequisite sibling `95yaz-jec51`, every requirement and acceptance criterion of `39voj-gaj99` is covered.

## Required tests / validation

Run and paste actual command output on combined HEAD for:
1. `python3 -m pytest -o addopts="" tests/test_doctor_doc_parity.py tests/test_doc_cleanup.py tests/test_command_surface_declarations.py tests/test_conformance_matrix_structure.py tests/test_family_root_agent_conformance.py tests/test_agent_surface_conformance.py`
2. Bare `python3 -m pytest`
3. `python3 -m mypy agent_workflows`
4. `aw check --agent`
5. `aw check citations`

## Spec / documentation sync

- Updates `.aw/system/workflows/setup-repo/setup-repo.md` and `.aw/system/workflows/setup-repo/README.md` (`E-03`).
- `.aw/system/workflows/index.md` and host shims (`.opencode/commands/aw-setup-repo.md`, `.claude/commands/aw-setup-repo.md`, `.agents/skills/setup-repo/SKILL.md`) require no edit because `setup-repo` already accepts arbitrary arguments via `$ARGUMENTS`.

## Open questions

No open questions. Backlog item `39voj-gaj99` specifies all cleanup, safety, idempotency, and verification requirements and delegates the workflow surface choice cleanly to `/aw-setup-repo docs` backed by `aw docs cleanup`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_doc_cleanup.py` output confirming `plan_doc_cleanup` and `apply_doc_cleanup` in `agent_workflows/doc_cleanup.py` separate `stock_outdated`, safe mechanical updates, and `ambiguous_items`, preserve repository-specific project notes verbatim, leave ambiguous items untouched, refuse dirty target files, produce zero changes on a second run, and report `dangling_after == 0` after cleaning mechanical drift.
  - Observed evidence: Ran `python3 -m pytest -o addopts="" tests/test_doc_cleanup.py` -> exit 0: `tests/test_doc_cleanup.py .... [100%]`, `0 unlisted slow tests`, `4 passed in 3.47s`. Verified `plan_doc_cleanup` and `apply_doc_cleanup` in `agent_workflows/doc_cleanup.py` separate `stock_outdated` (pointing to `aw install`), safe mechanical legacy-link rewrites and standalone boilerplate reconciliation, and `ambiguous_items`, preserve custom project notes, `.agents/skills/`, and fenced blocks verbatim, refuse dirty/untracked/non-git targets with zero writes, report `dangling_after == 0` after cleaning mechanical drift, and produce `changed_files == []` with identical bytes on a second run.
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_command_surface_declarations.py tests/test_conformance_matrix_structure.py tests/test_family_root_agent_conformance.py tests/test_agent_surface_conformance.py tests/test_doc_cleanup.py` output confirming `aw docs` and `aw docs cleanup` pass all command-surface, family-root, and agent-schema conformance gates, preview by default, enforce `--yes` under `--agent`/`--json` when `--apply` is passed, and contain zero em or en dashes in CLI text.
  - Observed evidence: Ran `python3 -m pytest -o addopts="" tests/test_command_surface_declarations.py tests/test_conformance_matrix_structure.py tests/test_family_root_agent_conformance.py tests/test_agent_surface_conformance.py tests/test_doc_cleanup.py` -> exit 0: `207 passed, 1 skipped in 35.04s`, `0 unlisted slow tests`. Also ran `tests/test_shared_flag_honored.py tests/test_fields_flag_reach.py -k "docs"` (2 passed in 2.13s) and `tests/test_cli_dest_shadowing.py` (3 passed). Verified bare `aw docs --agent` emits schema-valid `cannot-run` at exit 2 pointing to `aw docs cleanup`, `docs cleanup` previews with `applied=False` and `--apply` in `next`, refuses `--apply` without `--yes` under `--agent`/`--json` at exit 2, passes leaf-only `COMMAND_INVENTORY` without exemptions, and emits zero em/en dashes or raw host paths.
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Pasted diff of `.aw/system/workflows/setup-repo/setup-repo.md` and `.aw/system/workflows/setup-repo/README.md` confirming Step 0 parity discovery, targeted `/aw-setup-repo docs` mode, Step 1c guided cleanup with `aw install` vs `aw docs cleanup` separation, `/aw-askme` resolution for ambiguous sections, git-tracked diff review, and `aw doctor --json` zero-dangling verification, with zero em or en dashes.
  - Observed evidence: Inspected `git diff --stat -- .aw/system/workflows/setup-repo/setup-repo.md .aw/system/workflows/setup-repo/README.md`: `2 files changed, 98 insertions(+), 6 deletions(-)` with `em_dashes_in_diff: 0 en_dashes_in_diff: 0`. Verified `.aw/system/workflows/setup-repo/setup-repo.md` adds `Targeted mode (/aw-setup-repo docs)` preserving `.aw/setup-repo-needed.md` (and clarifies Finish reminder clearing), Step 0 item 6 (`aw doctor --json` + `aw docs cleanup --json` classifying `conformant`/`outdated`/`partial`), and `### 1c. Installed documentation parity cleanup` (flowchart + 5-step procedure separating `known-stale`/`aw install` from customized drift, git clean check, `../askme/askme.md` confirmation before `aw docs cleanup --apply --yes`, one-at-a-time `/aw-askme` resolution for `ambiguous_items` preserving custom notes, `aw doctor --json` zero-dangling check, and `git diff` review without auto-commit/push); `.aw/system/workflows/setup-repo/README.md` summarizes installed doc parity cleanup and `/aw-setup-repo docs`.
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_doc_cleanup.py` output confirming all six test groups in `E-04` pass (parity detection + preview, mechanical cleanup preserving custom notes and reaching zero `doctor.dangling-doc-reference` findings, idempotent second run, ambiguous preservation, stock-outdated + non-destructive `aw install`, and dirty-file/confirmation refusals).
  - Observed evidence: Ran `python3 -m pytest -o addopts="" tests/test_doc_cleanup.py` -> exit 0: `tests/test_doc_cleanup.py .... [100%]`, `0 unlisted slow tests`, `4 passed in 3.47s` covering `test_mechanical_preview_apply_zero_dangling_and_idempotent_rerun` (groups a/b/c), `test_ambiguous_items_preserved_and_healthy_customized_templates_untouched` (group d, including inline `comms/README.md`), `test_stock_outdated_separation_and_non_destructive_aw_install` (group e), and `test_safety_gates_dirty_untracked_non_git_and_machine_confirmation` (group f).
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: Pasted zero-failure outputs on combined HEAD from (a) `python3 -m pytest -o addopts="" tests/test_doctor_doc_parity.py tests/test_doc_cleanup.py tests/test_command_surface_declarations.py tests/test_conformance_matrix_structure.py tests/test_family_root_agent_conformance.py tests/test_agent_surface_conformance.py`, (b) bare `python3 -m pytest`, (c) `python3 -m mypy agent_workflows`, (d) `aw check --agent`, and (e) `aw check citations`, plus confirmation that `- Carrier: 95yaz-jec51` was discharged to `- Carrier-Evidence:`.
  - Observed evidence: Discharged `- Carrier: 95yaz-jec51` to `- Carrier-Evidence: .aw/records/plans/executed/20261224-doccleanup-01-95yaz-jec51-classify-installed-doc-parity-drift-in-engine-and-aw-doctor.ipd.md` and ran all five combined-HEAD gates at exit 0: (a) `python3 -m pytest -o addopts="" tests/test_doctor_doc_parity.py tests/test_doc_cleanup.py tests/test_command_surface_declarations.py tests/test_conformance_matrix_structure.py tests/test_family_root_agent_conformance.py tests/test_agent_surface_conformance.py` -> `212 passed, 1 skipped in 38.19s` (`0 unlisted slow tests`); (b) bare `python3 -m pytest` -> `3888 passed, 1 skipped, 7 warnings in 28.43s` (`0 unlisted slow tests`, within 30.00s core budget); (c) `python3 -m mypy agent_workflows` -> `Success: no issues found in 268 source files`; (d) `aw check --agent` -> `{"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"conforms","exit":0,"verified":true,"complete":true,"target":"all","findings":48,"findings_by_severity":{"error":0,"warning":0,"info":48},...}`; (e) `aw check citations` -> exit 0 (`4 unresolved citation(s) across 15 file(s) (1148 checked; advisory only)`, 0 in `83pem-tug85` or modified files). Also ran `aw sanitize --agent` -> `outcome: "clean"`, `checked: 12790`, `findings: 0`.
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 83pem-tug85 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: this plan covers `agent_workflows/doc_cleanup.py`, `agent_workflows/cli.py`, `agent_workflows/command_surface.py`, `.aw/system/workflows/setup-repo/setup-repo.md`, `.aw/system/workflows/setup-repo/README.md`, `tests/conformance_matrix.py`, and `tests/test_doc_cleanup.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it with `--scope-reason` at finalize; acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: paste actual runner output when reporting tests or validation passed; never claim un-run checks passed.
4. Commit and push: commit only path-scoped changes through `aw commit 83pem-tug85 -- <paths>`; never run `git add -A`, bare `git add`, or `git commit -a`; never push without explicit human instruction.
5. Lifecycle transition on completion: discharge `- Carrier: 95yaz-jec51` to `- Carrier-Evidence:` once `95yaz-jec51` is in `executed/`, then finalize once every `E-*` is `performed` and every `V-*` is `pass` with pasted evidence. When running under a runner (`AW_EXECUTION_ROLE=worker` or `--no-self-finalize`), the runner owns finalization and the worker must not call `aw ipd finalize`; in a standalone session outside a runner, run `aw ipd finalize 83pem-tug85 --actor <agent/model> --message "<summary>" --apply` to pass pre/post-transition gates, reconcile scope, update metadata logs, move this plan to `executed/`, and make the path-scoped lifecycle commit (never hand-run `git mv` to `executed/`).
