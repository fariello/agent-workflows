---
id: 95yaz-jec51
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/95yaz-jec51.jsonl; use `aw show 95yaz-jec51`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Classify installed doc parity drift in engine and aw doctor

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Implement Requirement 1 and Acceptance Criterion 1 (and preserve the non-destructive `aw install` guarantee in Requirement 3) of backlog item `39voj-gaj99`. This plan extracts one authoritative scaffold README retired-hash specification helper in `agent_workflows/engine.py`, registers advisory parity rules in `agent_workflows/check_engine.py`, extends `agent_workflows/doctor.py` to distinguish unmodified retired stock READMEs (upgradable via `aw install`) from customized or legacy-diverged READMEs that carry stale links, legacy `.agents/` references, or outdated stock boilerplate, and adds core-tier behavioral tests in `tests/test_doctor_doc_parity.py`.

### Installed doc parity classification flow

```mermaid
flowchart TD
    A["Scan installed READMEs via probe_installed_doc_parity"] --> B{"Compare hash against current template and retired stock hashes"}
    B -->|Matches current template| C["Classification: current (no drift)"]
    B -->|Matches retired stock hash| D["Classification: known-stale -> emit doctor.doc-stock-outdated (info), recommend aw install"]
    B -->|Unrecognized hash| E["Classification: user-owned -> inspect dangling links, legacy .agents/ paths, and boilerplate signals"]
    E --> F{"Any drift signal found?"}
    F -->|No| G["Healthy customized doc (no drift)"]
    F -->|Yes| H["Emit doctor.doc-customized-drift (info) alongside doctor.dangling-doc-reference; point to /aw-setup-repo docs and aw docs cleanup"]
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Single-source scaffold README specs and parity rule registry

- [x] E-01 Extract a single-source read-only scaffold README specification helper in `agent_workflows/engine.py`.
  - Depends on: none
  - Expected outcome: Add a frozen dataclass `ScaffoldReadmeSpec` (fields `rel_path: str`, `template_name: str`, `expected_bytes: bytes`, `retired_hashes: frozenset[str]`) and read-only helpers `scaffold_readme_retired_hashes(layout: str) -> dict[str, frozenset[str]]` and `iter_scaffold_readme_specs(repo_root: Path, source_root: Optional[Path] = None, target_layout: Optional[str] = None) -> list[ScaffoldReadmeSpec]` to `agent_workflows/engine.py`. Include every scaffolded records/inbox README produced by `agent_workflows/engine.py::collect_scaffold_members` (`plans` root and all `PLAN_LIFECYCLE_SUBDIRS` buckets including `executed`, `docs` trees including `agents-docs-README.md` in `legacy` layout, `prompts` root and all `PROMPT_LIFECYCLE_SUBDIRS` buckets, `comms/README.md`, and `.aw/inbox/README.md` in `aw` layout), setting `template_name` to the template filename under `templates/` or `""` for inline-generated templates (`comms/README.md`, whose rendered bytes live in `expected_bytes`) and `retired_hashes=frozenset()` when a README has no retired hashes (such as `plans/executed/README.md` and `.aw/inbox/README.md`). Consolidate the retired-hash dictionaries currently built inline in `agent_workflows/engine.py::ensure_plans_readmes`, `agent_workflows/engine.py::ensure_docs_readmes`, `agent_workflows/engine.py::ensure_prompts_readmes`, and `agent_workflows/engine.py::create_setup_artifacts` (`agent_workflows/engine.py::RETIRED_RECORDS_ROOT_README_HASHES`, `agent_workflows/engine.py::RETIRED_AW_RECORDS_ROOT_README_HASHES`, `agent_workflows/engine.py::RETIRED_RESEARCH_README_HASHES`, `agent_workflows/engine.py::RETIRED_SPECS_README_HASHES`, `agent_workflows/engine.py::RETIRED_COMMS_README_HASHES`, and `agent_workflows/engine.py::RETIRED_SCAFFOLD_README_HASHES`) so those four functions, `agent_workflows/doctor.py`, and sibling child plan `83pem-tug85` consume one shared mapping. Preserve exact `aw install` behavior: unmodified retired stock READMEs continue to upgrade with backup, and `user-owned` files remain strictly preserved without overwrite.
  - Execution state: performed

- [x] E-02 Register advisory doc-parity rule specs in `agent_workflows/check_engine.py::RULE_REGISTRY`.
  - Depends on: none
  - Expected outcome: Add `doctor.doc-stock-outdated` and `doctor.doc-customized-drift` to `agent_workflows/check_engine.py::RULE_REGISTRY` with `RuleSpec("info", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "")`, matching the advisory `info` severity of `doctor.dangling-doc-reference` so parity advisories never break exit-code neutrality on existing repositories.
  - Execution state: performed

### Task group 2: Doctor parity probe, report output, remediation, and tests

- [x] E-03 Add `InstalledDocParityEntry` and `probe_installed_doc_parity` to `agent_workflows/doctor.py` and wire parity reporting and remediation into `DoctorReport`, `inspect_repo`, `render_human_report`, and `build_remediation`.
  - Depends on: E-01, E-02
  - Expected outcome: In `agent_workflows/doctor.py`:
    (a) Keep `agent_workflows/doctor.py::probe_installed_doc_references` untouched in signature and return contract (returning only `doctor.dangling-doc-reference` `core.Drift` items) so every existing caller and test keeps working unchanged.
    (b) Add dataclass `InstalledDocParityEntry` (`path: str`, `classification: str` in `{"current", "known-stale", "user-owned"}`, `template_name: str`, `dangling_references: List[str]`, `legacy_agents_references: List[str]`, `boilerplate_signals: List[str]`, `recommended_action: str` in `{"none", "aw install", "doc-cleanup"}`) with `.to_dict()`, and read-only function `probe_installed_doc_parity(repo_root: Path, *, source_root: Optional[Path] = None) -> Tuple[List[InstalledDocParityEntry], List[core.Drift]]`.
    (c) For each installed README on disk matching `iter_scaffold_readme_specs` (resolving `.aw/records/` paths via `agent_workflows/project_context.py::resolve_project_context` and `agent_workflows/project_context.py::project_records_dir`, matching `agent_workflows/doctor.py::probe_installed_doc_references`, while keeping `.aw/inbox/README.md` under `repo_root`): classify via `agent_workflows/engine.py::classify_records_root_readme`. When `"current"`, emit zero drift (`recommended_action="none"`). When `"known-stale"`, emit `doctor.doc-stock-outdated` (`severity="info"`, `recommended_action="aw install"`). When `"user-owned"`, collect `dangling_references` via `agent_workflows/doctor.py::_extract_dangling_references`, `legacy_agents_references` via `agent_workflows/doctor.py::extract_inline_code_spans` (tokens starting with `.agents/` inside an `.aw/` layout repository, excluding live `.agents/skills` and `.agents/skills/`), and `boilerplate_signals` outside fenced code blocks (reusing `agent_workflows/doctor.py::_fence_step`). To prevent false positives on healthy customized copies of current templates (which themselves mention retired `INDEX.json`/`INDEX.md`, `## Workflow history`, and legacy `YYYYMMDD-HHMM-NN-` grandfathering), skip any stripped line that already appears verbatim in `spec.expected_bytes` and match only affirmative/un-negated legacy claims: (1) generated index references (`INDEX.md`, `INDEX.json`, `STATUS.md`) not negated by retirement wording (`no command writes`, `retired`, `gone`, `removed`, `not written`, `deleted`); (2) retired `.aw/records/docs/` prefix; (3) legacy `YYYYMMDD-HHMM-NN-` naming template cited without `YYYYMMDD-<setid>-NN-<id6>-<slug>` and not framed as a legacy/pre-cutover/grandfathered exception (`legacy`, `pre-cutover`, `grandfathered`, `still read`, `converted`); and (4) `## Workflow history` boilerplate not negated by retirement wording (`no ## Workflow history`, ``no `## Workflow history` ``, `removed`, `retired`, `replaced`). Emit `doctor.doc-customized-drift` (`severity="info"`, `recommended_action="doc-cleanup"`) only when at least one signal is non-empty; a healthy `user-owned` README with zero signals emits zero drift and `recommended_action="none"`.
    (d) Add `doc_parity: List[InstalledDocParityEntry]` to `agent_workflows/doctor.py::DoctorReport` and serialize `"doc_parity"` in `agent_workflows/doctor.py::DoctorReport.to_dict`. Call `probe_installed_doc_parity` in `agent_workflows/doctor.py::collect_doctor_report` (appending its `info` drifts to `all_drift` with de-duplication, keeping exit code `0` for info-only findings). Add `Evidence(key="doc_parity", ...)` in `agent_workflows/doctor.py::inspect_repo` summarizing counts by classification and drifted files. Render a concise `Installed Documentation Parity` block in `agent_workflows/doctor.py::render_human_report` only when at least one entry has `recommended_action != "none"`.
    (e) In `agent_workflows/doctor.py::build_remediation`, handle `doctor.doc-stock-outdated` (`command=None`, `summary_fix` and `detailed_fix` directing the operator to `aw install`), handle `doctor.doc-customized-drift` (`command=None`, `summary_fix` and `detailed_fix` directing the operator to `/aw-setup-repo docs` or `aw docs cleanup`), and enrich the `doctor.dangling-doc-reference` branch via a lightweight single-path lookup: only when `loc` matches an existing on-disk scaffold README in `iter_scaffold_readme_specs`, note `aw install` for `known-stale` files and `/aw-setup-repo docs` (or `aw docs cleanup`) for `user-owned` files; for `AGENTS.md`, missing/synthetic test locations (such as `loc/registered_info`), or `current` files, fall back cleanly without raising to generic guidance (or `aw install` for `AGENTS.md`) while preserving `command=None` and zero em or en dashes.
  - Execution state: performed

- [x] E-04 Add core-marked behavioral tests in `tests/test_doctor_doc_parity.py` and run targeted and full validation gates.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: `tests/test_doctor_doc_parity.py` carries `pytestmark = pytest.mark.core` and exercises real git-initialized `aw`-installed repository fixtures for five behaviors:
    (a) fresh `aw install` reports all `doc_parity` entries as `"current"` with zero `doctor.doc-stock-outdated`, zero `doctor.doc-customized-drift`, and zero `doctor.dangling-doc-reference` findings;
    (b) an unmodified retired stock README (using a real retired template hash from `agent_workflows/engine.py::RETIRED_SCAFFOLD_README_HASHES` and `agent_workflows/engine.py::RETIRED_RESEARCH_README_HASHES`) is classified `"known-stale"` with `doctor.doc-stock-outdated` (`severity="info"`, remediation pointing to `aw install`) and exit code `0`, and re-running `aw install` upgrades it cleanly to `"current"`;
    (c) a customized `.aw/records/*/README.md` containing stale `.agents/` links, dangling references, outdated boilerplate (`INDEX.md` / `YYYYMMDD-HHMM-NN-`), and repository-specific project notes is classified `"user-owned"` with `doctor.doc-customized-drift` (`severity="info"`, remediation pointing to `/aw-setup-repo docs` and `aw docs cleanup`) and `doctor.dangling-doc-reference` in `aw doctor --json` and `aw doctor --agent --verbose`, exit code `0` (plus a contrastive `core.drift_exit_code` check confirming `0` at `info` vs `1` when swapped to `warning`), and re-running `aw install` preserves the customized file byte-for-byte;
    (d) appending custom project notes (plus a valid `.agents/skills/` reference) to every scaffold README produced by a fresh `aw install` (specifically including `plans/README.md`, `research/README.md`, `specs/README.md`, `prompts/README.md`, and `prompts/pending/README.md`) reports `"user-owned"` with `recommended_action="none"` and emits zero `boilerplate_signals`, zero `doctor.doc-customized-drift`, and zero `doctor.dangling-doc-reference` findings, and `build_remediation` handles `AGENTS.md` and nonexistent synthetic paths on `doctor.dangling-doc-reference` without error or misdirected cleanup advice;
    (e) `tests/test_doctor_doc_parity.py`, `tests/test_doctor.py`, `tests/test_doctor_diagnostic_severity.py`, `tests/test_retired_scaffold_readme_hashes.py`, bare `python3 -m pytest`, `python3 -m mypy agent_workflows`, and `aw check --agent` all pass with zero failures.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/engine.py::classify_records_root_readme` already defines the three-valued classification (`"current"`, `"known-stale"`, `"user-owned"`) backed by `agent_workflows/manifest.py::hash_content`, with closed retired hash sets (`RETIRED_RECORDS_ROOT_README_HASHES`, `RETIRED_AW_RECORDS_ROOT_README_HASHES`, `RETIRED_RESEARCH_README_HASHES`, `RETIRED_SPECS_README_HASHES`, `RETIRED_COMMS_README_HASHES`, and `RETIRED_SCAFFOLD_README_HASHES`). Today those per-path mappings are assembled inline inside `ensure_plans_readmes`, `ensure_docs_readmes`, `ensure_prompts_readmes`, and `create_setup_artifacts`.
- `tests/test_doctor.py::DoctorTests` (`test_double_backtick_with_inner_backticks_preserves_following_doc_references` and `test_gitignored_runtime_paths_not_flagged_in_clean_worktree`) writes custom `.aw/records/README.md` content and asserts directly on `agent_workflows/doctor.py::probe_installed_doc_references`. Keeping `probe_installed_doc_references` unchanged and implementing parity classification in a separate `probe_installed_doc_parity` helper preserves full backward compatibility.
- `tests/test_doctor_diagnostic_severity.py` and `tests/test_fresh_target_install_regression.py` require `info`-severity doc diagnostics to keep `core.drift_exit_code` at `0` (`status: "clean"` when only info drifts exist) and require fresh installs to emit zero doc findings.
- `tests/test_doctor.py::DoctorTests` (`test_remediation_family_guard` and `test_resolve_next_actions_advisory_rules_return_no_action`) governs `build_remediation`: setting `command=None` on advisory `info` doc-parity rules keeps `resolve_next_actions` priority chains unchanged while placing clear operator guidance in `summary_fix`, `detailed_fix`, and `diagnostics[*].fix`.
- `.agents/skills/` is the live skills directory in both `.aw/` and legacy layouts (`agent_workflows/doctor.py::probe_environment` comments); `.agents/skills` references must never be flagged as legacy `.agents/` drift.
- User-facing CLI prose in `agent_workflows/doctor.py` must contain zero em or en dashes (`AGENTS.md` execution contract).

## Findings

| ID | Location | Defect | Fix |
| --- | --- | --- | --- |
| F-01 | `agent_workflows/engine.py::ensure_plans_readmes`, `ensure_docs_readmes`, `ensure_prompts_readmes`, `create_setup_artifacts` | Retired-hash path maps are constructed inline per ensurer, so `doctor.py` cannot classify installed scaffold READMEs without duplicating hash tables. | Extract `ScaffoldReadmeSpec`, `scaffold_readme_retired_hashes`, and `iter_scaffold_readme_specs` in `agent_workflows/engine.py` and reuse them across all ensurers and `doctor.py` (`E-01`). |
| F-02 | `agent_workflows/check_engine.py::RULE_REGISTRY` | No registered rule specs exist to separate stock-outdated READMEs from customized drifted READMEs. | Register `doctor.doc-stock-outdated` and `doctor.doc-customized-drift` at `info` severity (`E-02`). |
| F-03 | `agent_workflows/doctor.py::probe_installed_doc_references`, `collect_doctor_report`, `build_remediation` | `aw doctor` reports raw dangling tokens without distinguishing unmodified retired stock READMEs (upgradable via `aw install`) from customized or legacy-diverged READMEs needing guided cleanup. | Add `InstalledDocParityEntry` and `probe_installed_doc_parity`, serialize `doc_parity` in `DoctorReport` and `inspect_repo`, render human summary when drift exists, and tailor `build_remediation` guidance (`E-03`). |

## Proposed changes (ordered, validatable)

1. **`agent_workflows/engine.py` (`E-01`)**: Add `ScaffoldReadmeSpec`, `scaffold_readme_retired_hashes`, and `iter_scaffold_readme_specs`, and refactor `ensure_plans_readmes`, `ensure_docs_readmes`, `ensure_prompts_readmes`, and `create_setup_artifacts` to consume that single mapping with identical non-destructive behavior on `user-owned` files.
2. **`agent_workflows/check_engine.py` (`E-02`)**: Register `doctor.doc-stock-outdated` and `doctor.doc-customized-drift` in `RULE_REGISTRY` at `info` severity.
3. **`agent_workflows/doctor.py` (`E-03`)**: Add `InstalledDocParityEntry` and `probe_installed_doc_parity`, wire `doc_parity` into `DoctorReport`, `collect_doctor_report`, `inspect_repo`, and `render_human_report`, and update `build_remediation` for `doctor.doc-stock-outdated`, `doctor.doc-customized-drift`, and `doctor.dangling-doc-reference`.
4. **`tests/test_doctor_doc_parity.py` (`E-04`)**: Add core-marked behavioral tests covering fresh installs, retired stock READMEs, customized drifted READMEs, healthy customized READMEs, and non-destructive `aw install`, then run targeted and repository-wide validation gates.

## Deferred / out of scope (with reason)

- Deterministic cleanup engine (`agent_workflows/doc_cleanup.py`), `aw docs cleanup` CLI surface, and `/aw-setup-repo docs` workflow updates in `.aw/system/workflows/setup-repo/setup-repo.md`: owned by sibling child plan `83pem-tug85` (Order 02).
  - Carrier: 83pem-tug85

## Scope check

- Over-scope: none. Every declared file (`agent_workflows/engine.py`, `agent_workflows/check_engine.py`, `agent_workflows/doctor.py`, and `tests/test_doctor_doc_parity.py`) maps directly to Requirement 1, Requirement 3 (non-destructive `aw install`), and Acceptance Criterion 1 of backlog item `39voj-gaj99`.
- Under-scope: none. Remaining cleanup workflow, CLI, and idempotency work is owned by sibling child plan `83pem-tug85`.

## Required tests / validation

Run and paste actual command output for:
1. `python3 -m pytest -o addopts="" tests/test_doctor_doc_parity.py tests/test_doctor.py tests/test_doctor_diagnostic_severity.py tests/test_retired_scaffold_readme_hashes.py`
2. Bare `python3 -m pytest`
3. `python3 -m mypy agent_workflows`
4. `aw check --agent`

## Spec / documentation sync

No user-facing documentation or specification edits in this child plan; `.aw/system/workflows/setup-repo/setup-repo.md` and `.aw/system/workflows/setup-repo/README.md` are updated by sibling child plan `83pem-tug85` once the `aw doctor` parity contract lands.

## Open questions

No open questions. Backlog item `39voj-gaj99` Requirement 1 and Acceptance Criterion 1 specify the parity classification distinction and non-destructive installer guarantee without unresolved decisions.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_retired_scaffold_readme_hashes.py tests/test_doctor_doc_parity.py` output confirming `iter_scaffold_readme_specs` and `scaffold_readme_retired_hashes` in `agent_workflows/engine.py` classify current, known-stale, and user-owned READMEs accurately and `aw install` upgrades known-stale READMEs while preserving customized user-owned READMEs untouched.
  - Observed evidence: Ran `python3 -m pytest -o addopts="" tests/test_retired_scaffold_readme_hashes.py tests/test_doctor_doc_parity.py` -> exit 0: `tests/test_retired_scaffold_readme_hashes.py ......... [ 64%]`, `tests/test_doctor_doc_parity.py ..... [100%]`, `0 unlisted slow tests`, `14 passed in 5.40s`. Confirms `ScaffoldReadmeSpec`, `scaffold_readme_retired_hashes`, and `iter_scaffold_readme_specs` cover all aw/legacy scaffold READMEs (including inline `comms/README.md` with `template_name=""`, `plans/executed/README.md`, and `.aw/inbox/README.md`), upgrade known-stale READMEs via `aw install`, and preserve customized user-owned READMEs byte-for-byte.
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Pasted test output from `tests/test_doctor_doc_parity.py` and `tests/test_doctor_diagnostic_severity.py` confirming both limbs of the advisory proof: (1) `agent_workflows/check_engine.py::rule_spec` returns `severity == "info"` for both `doctor.doc-stock-outdated` and `doctor.doc-customized-drift`, and (2) `agent_workflows/artifact_core.py::drift_exit_code` returns `0` on those real `info` findings and `1` on the same findings with severity swapped to `"warning"`.
  - Observed evidence: Ran `python3 -m pytest -o addopts="" tests/test_doctor_doc_parity.py tests/test_doctor_diagnostic_severity.py` -> exit 0: `tests/test_doctor_diagnostic_severity.py ... [ 37%]`, `tests/test_doctor_doc_parity.py ..... [100%]`, `0 unlisted slow tests`, `8 passed in 4.86s`. Verified `check_engine.rule_spec("doctor.doc-stock-outdated").severity == "info"`, `check_engine.rule_spec("doctor.doc-customized-drift").severity == "info"`, and contrastive `core.drift_exit_code` returning `0` on real `info` findings vs `1` on warning-swapped copies.
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_doctor_doc_parity.py tests/test_doctor.py tests/test_doctor_diagnostic_severity.py` output confirming `aw doctor --json`, `aw doctor --agent --verbose`, and human output classify retired stock READMEs versus customized drifted READMEs cleanly, emit zero parity drift on fresh installs and healthy customized READMEs, keep `probe_installed_doc_references` backward-compatible, preserve exit code `0` for info-only findings, and contain zero em or en dashes in remediation prose.
  - Observed evidence: Ran `python3 -m pytest -o addopts="" tests/test_doctor_doc_parity.py tests/test_doctor.py tests/test_doctor_diagnostic_severity.py` -> exit 0: `tests/test_doctor_diagnostic_severity.py ... [  4%]`, `tests/test_doctor.py 54 passed`, `tests/test_doctor_doc_parity.py ..... [100%]`, `0 unlisted slow tests`, `62 passed in 8.64s`. Verified `aw doctor --json`, `aw doctor --agent --verbose`, and `render_human_report` parity classification, zero false positives on fresh installs and healthy customized copies (including `.agents/skills/` references and fenced/negated legacy mentions), backward-compatible `probe_installed_doc_references`, exit code `0` on info-only findings, `build_remediation` fallbacks on `AGENTS.md` and synthetic paths, and zero em or en dashes.
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Pasted zero-failure outputs from (a) `python3 -m pytest -o addopts="" tests/test_doctor_doc_parity.py tests/test_doctor.py tests/test_doctor_diagnostic_severity.py tests/test_retired_scaffold_readme_hashes.py`, (b) bare `python3 -m pytest`, (c) `python3 -m mypy agent_workflows`, and (d) `aw check --agent`.
  - Observed evidence: All four gates exited 0 with zero failures: (a) `python3 -m pytest -o addopts="" tests/test_doctor_doc_parity.py tests/test_doctor.py tests/test_doctor_diagnostic_severity.py tests/test_retired_scaffold_readme_hashes.py` -> `71 passed in 8.96s` (`0 unlisted slow tests`); (b) bare `python3 -m pytest` -> `3877 passed, 1 skipped, 7 warnings in 26.59s` (`0 unlisted slow tests`, within 30.00s core budget); (c) `python3 -m mypy agent_workflows` -> `Success: no issues found in 267 source files`; (d) `aw check --agent` -> `{"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"conforms","exit":0,"verified":true,"complete":true,"target":"all","findings":48,"findings_by_severity":{"error":0,"warning":0,"info":48},...}`.
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 95yaz-jec51 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: this plan covers `agent_workflows/engine.py`, `agent_workflows/check_engine.py`, `agent_workflows/doctor.py`, and `tests/test_doctor_doc_parity.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it with `--scope-reason` at finalize; acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: paste actual runner output when reporting tests or validation passed; never claim un-run checks passed.
4. Commit and push: commit only path-scoped changes through `aw commit 95yaz-jec51 -- <paths>`; never run `git add -A`, bare `git add`, or `git commit -a`; never push without explicit human instruction.
5. Lifecycle transition on completion: finalize once every `E-*` is `performed` and every `V-*` is `pass` with pasted evidence. When running under a runner (`AW_EXECUTION_ROLE=worker` or `--no-self-finalize`), the runner owns finalization and the worker must not call `aw ipd finalize`; in a standalone session outside a runner, run `aw ipd finalize 95yaz-jec51 --actor <agent/model> --message "<summary>" --apply` to pass pre/post-transition gates, reconcile scope, update metadata logs, move this plan to `executed/`, and make the path-scoped lifecycle commit (never hand-run `git mv` to `executed/`).
