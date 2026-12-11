---
id: 90bof-xow27
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/90bof-xow27.jsonl; use `aw show 90bof-xow27`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Register Pipeline metadata, quickpipe excluded_paths config, admission evaluator, and lint rules

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Implement the Part 1 schema, configuration, pure admission evaluator, and non-blocking lint fallback rules for approved specification `96kuv-bif43`. Register `Pipeline` in `agent_workflows/ipd_schema.py`, add the `quickpipe.excluded_paths` reader in `agent_workflows/config.py` (seeded in `.aw/config/project.json`), create a single pure admission evaluator in `agent_workflows/quick_pipeline.py`, wire `IPD-M114` fallback advisories into `agent_workflows/ipd_lint.py`, and cover every rule with behavioral unit tests.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Schema, config, admission evaluator, and lint rules

- [ ] E-01 Register the `Pipeline` metadata field in `agent_workflows/ipd_schema.py` (`96kuv-bif43 R-06`).
  1. Define `META_PIPELINE = "Pipeline"`, `PIPELINE_STANDARD = "standard"`, `PIPELINE_QUICK = "quick"`, and `PIPELINE_VALUES: FrozenSet[str] = frozenset((PIPELINE_STANDARD, PIPELINE_QUICK))` in `agent_workflows/ipd_schema.py`, matching the existing `pipeline` entry in `agent_workflows/artifact_meta.py::REGISTRY`.
  2. Add `META_PIPELINE` to `ipd_schema.META_RECOGNIZED` (optional, not in `META_REQUIRED` or `META_REQUIRED_LOG`, so existing plans without `Pipeline` read as `standard`).
  3. Extend `ipd_schema.validate_metadata` so an absent `Pipeline` is silent, while any present value whose stripped string is outside `PIPELINE_VALUES` appends `MetaError(META_PIPELINE, ...)` (which `ipd_lint.check_metadata` emits as an `IPD-M104` error, never silently defaulting to `standard`).
  - Depends on: none
  - Expected outcome: `ipd_schema.META_RECOGNIZED` includes `"Pipeline"`, absent values default to `"standard"`, and out-of-vocabulary values fail `validate_metadata` with `IPD-M104` (`96kuv-bif43 R-06`).
  - Execution state: pending

- [ ] E-02 Add the `quickpipe.excluded_paths` configuration reader in `agent_workflows/config.py` and seed this repository's `.aw/config/project.json` (`96kuv-bif43 R-03`).
  1. Define `QUICKPIPE_CONFIG_KEY = "quickpipe"` and `quickpipe_excluded_paths(repo_root) -> Tuple[str, ...]` in `agent_workflows/config.py` reading the unregistered top-level `quickpipe.excluded_paths` list from `.aw/config/project.json` (package default: empty tuple `()`). Keep `CONFIG_SCHEMA` unchanged so `project_schema.parse_portable_policy` round-trips the key in `unknown_fields`.
  2. Normalize each configured entry to a repo-relative POSIX path (stripping leading `./` and converting `\\` to `/`), preserving a trailing `/` on directory-prefix entries, and ignoring missing files or missing keys without raising.
  3. Seed `.aw/config/project.json` in this repository with `"quickpipe": {"excluded_paths": [...]}` containing the seven guarded modules listed in Section 3.2 rule 5 of spec `96kuv-bif43`: `agent_workflows/leak_sanitizer.py`, `agent_workflows/local_leaks.py`, `agent_workflows/git_commit_helper.py`, `agent_workflows/commit_lock.py`, `agent_workflows/lane_containment.py`, `agent_workflows/egress_policy.py`, and `agent_workflows/host_sandbox_profile.py`.
  - Depends on: E-01
  - Expected outcome: `config.quickpipe_excluded_paths` returns `()` when unconfigured, returns normalized exact and directory-prefix entries when configured, and `.aw/config/project.json` seeds the seven guarded modules while round-tripping through `project_schema` (`96kuv-bif43 R-03`).
  - Execution state: pending

- [ ] E-03 Create the pure, stdlib-cheap admission evaluator in `agent_workflows/quick_pipeline.py` as the single authority for all mechanical admission rules (`96kuv-bif43 R-03`, `96kuv-bif43 R-04`, `96kuv-bif43 R-05`, `96kuv-bif43 R-07`, `96kuv-bif43 R-12`).
  1. Define structured result types (`AdmissionViolation(rule, message, path)` and `AdmissionResult(admitted, violations)`) and constants (`QUICK_MAX_E_ITEMS = 2`, `QUICK_MAX_TASK_GROUPS = 1`, `QUICK_MAX_SCOPE_PATHS = 3`, glob/pathspec metacharacters `*`, `?`, `[`, leading `:`).
  2. Implement `evaluate_creation_admission(scope_paths, excluded_paths) -> AdmissionResult` checking every creation-time rule from Section 3.2 of spec `96kuv-bif43`: rule 6 (non-empty, not a `TODO` placeholder, not `grandfathered`), rule 8 (at most 3 distinct entries, every entry a literal path with no `*`, `?`, `[`, or leading `:`), rule 4 (no entry ending in `.spec.md`), and rule 5 (no entry matching any normalized `excluded_paths` entry by exact POSIX path or `/`-terminated directory prefix). Return every violation naming both the rule and the offending path.
  3. Implement `evaluate_plan_admission(plan_text, *, state=None, excluded_paths=()) -> AdmissionResult` evaluating all eight mechanical rules from Section 3.2 of spec `96kuv-bif43` against the plan's current text and metadata state: rule 1 (`plan_role != "orchestrator"`), rule 2 (`not plan_readiness.has_unresolved_blocking_question(plan_text)`), rule 3 (`attended != "required"`), rule 4 (no `.spec.md`), rule 5 (`excluded_paths`), rule 6 (explicit non-`TODO`, non-`grandfathered` `scope_paths`), rule 7 (`<= 2` `E-*` leaves and `<= 1` task-group H3), and rule 8 (`<= 3` distinct literal `scope_paths` entries).
  4. Keep `agent_workflows/quick_pipeline.py` read-only and free of runner imports: it must never alter `review_depth` or write `approved` (`96kuv-bif43 R-04`, `96kuv-bif43 R-07`).
  - Depends on: E-01, E-02
  - Expected outcome: One pure module evaluates both creation-time and current-text mechanical admission rules for quick plans without mutating plan state, review tier, or approval status (`96kuv-bif43 R-03`, `96kuv-bif43 R-04`, `96kuv-bif43 R-05`, `96kuv-bif43 R-07`, `96kuv-bif43 R-12`).
  - Execution state: pending

- [ ] E-04 Wire `Pipeline` field mapping and post-creation quick-pipeline fallback advisories into `agent_workflows/ipd_lint.py` (`96kuv-bif43 R-03`, `96kuv-bif43 R-05`, `96kuv-bif43 R-06`).
  1. Add `("pipeline", S.META_PIPELINE)` to `ipd_lint._STATE_FIELD_TO_META` so post-cutover JSONL metadata flows into `doc.meta_fields` and `ipd_schema.validate_metadata` (ensuring any out-of-vocabulary `pipeline` value raises `IPD-M104`).
  2. Define `C_QUICK_PIPELINE_FALLBACK = "IPD-M114"` (the next free `IPD-M1xx` code) and include it in `ipd_lint._ALWAYS_VISIBLE_ADVISORY_CODES` so default human `aw ipd lint` output prints the warning without needing `--detail`.
  3. Add `check_quick_pipeline_fallback(doc, text, *, state=None, excluded_paths=()) -> List[Diagnostic]` in `agent_workflows/ipd_lint.py`. When `doc.meta_fields.get(S.META_PIPELINE) == S.PIPELINE_QUICK`, call `quick_pipeline.evaluate_plan_admission` (loading `config.quickpipe_excluded_paths(repo_root)` in `lint_file` when a repo root is known) and emit one `IPD-M114` diagnostic per violated rule naming the rule and stating that the plan will take the standard pipeline.
  4. Append `IPD-M114` diagnostics strictly to `LintResult.advisories` (never to `diagnostics`), so a post-creation admission violation never turns disposition into `error` and leaves the plan eligible for the standard pipeline (`96kuv-bif43 R-05`, `96kuv-bif43 R-06`).
  - Depends on: E-01, E-02, E-03
  - Expected outcome: Invalid `Pipeline` values fail lint with `IPD-M104` error; valid `Pipeline: quick` plans edited to violate any Section 3.2 rule emit a visible `IPD-M114` advisory warning naming the rule and standard-path fallback while keeping disposition `conforming` (`96kuv-bif43 R-03`, `96kuv-bif43 R-05`, `96kuv-bif43 R-06`).
  - Execution state: pending

- [ ] E-05 Add behavioral unit tests in `tests/test_quick_pipeline_admission.py`, run full verification checks, and commit path-scoped with `aw commit 90bof-xow27 -- <paths>` (`96kuv-bif43 R-01`, `96kuv-bif43 R-10`).
  1. Write behavioral tests in `tests/test_quick_pipeline_admission.py` covering: `Pipeline` acceptance (`standard`, `quick`, absent) and `IPD-M104` refusal for invalid values; `config.quickpipe_excluded_paths` default `()`, configured exact and `/`-terminated prefix normalization, and `project_schema` round-trip; `quick_pipeline.evaluate_creation_admission` and `evaluate_plan_admission` across all eight mechanical rules (orchestrator kind, open `Blocking: yes` question, `Attended: required`, `.spec.md`, exact and directory-prefix `excluded_paths`, missing/`TODO`/`grandfathered` scope, 3 `E-*` items, 2 task groups, 4 scope paths, and `*`/`?`/`[`/leading `:` globs); and `aw ipd lint` returning exit 0 with `IPD-M114` advisory (and zero lint error) for post-creation violations while keeping the plan eligible for standard progression (`E-*`/`V-*`, history, and review gates preserved).
  2. Run `python3 -m pytest tests/test_quick_pipeline_admission.py`, `python3 -m mypy agent_workflows/ipd_schema.py agent_workflows/config.py agent_workflows/quick_pipeline.py agent_workflows/ipd_lint.py`, bare `python3 -m pytest`, `aw attention --check`, and `aw sanitize --agent`.
  3. Verify this plan executes only after approval (`Status: approved` or `auto-approved`) and commit only declared `Scope-Paths` (plus this plan) via `aw commit 90bof-xow27 -- <paths>`.
  - Depends on: E-04
  - Expected outcome: All targeted tests, mypy, bare pytest, `aw attention --check`, and `aw sanitize --agent` pass, and a clean path-scoped commit lands (`96kuv-bif43 R-01`, `96kuv-bif43 R-10`).
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/artifact_meta.py::REGISTRY` already registers `"pipeline": FieldDef("pipeline", "closed enum", "generic", frozenset(("standard", "quick")))` for `"ipd"`, while `agent_workflows/ipd_schema.py::META_RECOGNIZED` and `agent_workflows/ipd_lint.py::_STATE_FIELD_TO_META` do not yet include `Pipeline`.
- `agent_workflows/config.py::release_gate_work_kinds` and `config.read_review_findings_gate` demonstrate the unregistered top-level `.aw/config/project.json` reader pattern; `agent_workflows/project_schema.py::parse_portable_policy` preserves unregistered keys in `unknown_fields` without changing `CONFIG_SCHEMA`.
- `agent_workflows/ipd_lint.py::_ALWAYS_VISIBLE_ADVISORY_CODES` controls which advisory codes print in default human output without flipping `LintResult.disposition` to `error`. The highest metadata code currently assigned in `agent_workflows/ipd_lint.py` is `IPD-M113` (`C_READINESS_REQUIRED`), making `IPD-M114` the next free code.
- `agent_workflows/plan_readiness.py::has_unresolved_blocking_question` is the single shared predicate for open blocking questions.
- Tests must assert observable runtime behavior (exit codes, diagnostics, return values) and never inspect source text with `inspect`, `ast`, or regex (`GEMINI.md` Rule 6).

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `agent_workflows/artifact_meta.py::REGISTRY` (`ipd.pipeline`) vs `agent_workflows/ipd_schema.py::META_RECOGNIZED` | `artifact_meta` already declares `pipeline` in `frozenset(("standard", "quick"))`, but `ipd_schema.META_RECOGNIZED`, `ipd_schema.validate_metadata`, and `ipd_lint._STATE_FIELD_TO_META` do not yet recognize or validate `Pipeline`. |
| F-02 | `agent_workflows/ipd_lint.py::C_READINESS_REQUIRED` and `ipd_lint._ALWAYS_VISIBLE_ADVISORY_CODES` | `IPD-M114` is the next unused metadata code; placing post-creation quick-pipeline violations in `LintResult.advisories` and `_ALWAYS_VISIBLE_ADVISORY_CODES` surfaces a visible warning without failing any lint gate. |
| F-03 | `.aw/config/project.json` and `agent_workflows/config.py::RELEASE_GATE_WORK_KINDS_KEY` | `.aw/config/project.json` currently has no `quickpipe` key; adding `"quickpipe": {"excluded_paths": [...]}` follows the established unregistered-key pattern preserved by `project_schema`. |

## Proposed changes (ordered, validatable)

1. `E-01`: Register `META_PIPELINE` and `PIPELINE_VALUES` in `agent_workflows/ipd_schema.py` and validate present values in `validate_metadata`.
2. `E-02`: Add `quickpipe_excluded_paths` in `agent_workflows/config.py` and seed `.aw/config/project.json` with the seven guarded modules.
3. `E-03`: Create `agent_workflows/quick_pipeline.py` with `evaluate_creation_admission` and `evaluate_plan_admission`.
4. `E-04`: Map `("pipeline", S.META_PIPELINE)` and emit non-blocking `IPD-M114` advisories in `agent_workflows/ipd_lint.py`.
5. `E-05`: Add `tests/test_quick_pipeline_admission.py`, run pytest, mypy, `aw attention --check`, and `aw sanitize --agent`, and commit path-scoped.

```mermaid
flowchart TD
    Plan["Plan text and metadata state"] --> PVal{"Pipeline value present and outside standard or quick?"}
    PVal -->|Yes| Err["IPD-M104 lint error (disposition: error)"]
    PVal -->|No| IsQ{"Pipeline equals quick?"}
    IsQ -->|No| Std["Standard pipeline (no quick check)"]
    IsQ -->|Yes| Adm{"All Section 3.2 mechanical rules pass?"}
    Adm -->|Yes| OK["Conforming quick candidate"]
    Adm -->|No| Adv["IPD-M114 advisory warning (disposition stays conforming; standard pipeline fallback)"]
```

## Deferred / out of scope (with reason)

- Adding the `aw ipd quick` CLI verb, `aw ipd scaffold --quick` alias, and `backlog.decide_gate_default` creation wiring: assigned to sibling child `39zuj-qah75` (Order 02).
  - Carrier: 39zuj-qah75
- Adding the plan-side `check.live-plan-bug-ungated` release-gate check and syncing Part 1 documentation: assigned to sibling child `29mem-vag24` (Order 03).
  - Carrier: 29mem-vag24
- Mechanical `--by-human` enforcement on `aw ipd set approved` (spec `96kuv-bif43` OQ-03): assigned to sibling child `69xaf-fov13` (Order 04).
  - Carrier: 69xaf-fov13
- Part 2 runner auto-approval integration and end-to-end simulation tests: assigned to sibling children `21wid-qam78` (Order 05) and `47rut-naz27` (Order 06).
  - Carrier: 21wid-qam78, 47rut-naz27

## Scope check

- Over-scope: none. Every file in `Scope-Paths` directly implements the `Pipeline` schema, `quickpipe.excluded_paths` config, pure admission evaluator, `IPD-M114` lint advisory, or their unit tests.
- Under-scope: none. All eight Section 3.2 mechanical admission rules, `Pipeline` metadata validation, and `IPD-M114` fallback warning behavior are included here before Order 02 builds `aw ipd quick` on top of them.

## Required tests / validation

- `python3 -m pytest tests/test_quick_pipeline_admission.py` (`V-01`, `V-02`, `V-03`, `V-04`, `V-05`).
- `python3 -m mypy agent_workflows/ipd_schema.py agent_workflows/config.py agent_workflows/quick_pipeline.py agent_workflows/ipd_lint.py`, bare `python3 -m pytest`, `aw attention --check`, and `aw sanitize --agent` (`V-05`).

## Spec / documentation sync

- Updates code docstrings in `agent_workflows/ipd_schema.py`, `agent_workflows/config.py`, `agent_workflows/quick_pipeline.py`, and `agent_workflows/ipd_lint.py`.
- Amendments to `.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md`, `.aw/records/plans/README.md`, and `docs/artifact-lifecycles.md` are owned by sibling child `29mem-vag24` (Order 03) once all Part 1 code lands.

## Open questions

No open questions. Specification `96kuv-bif43` resolved `OQ-01` and `OQ-02` at approval on 2026-10-25 (`Pipeline: quick` explicit field; `quickpipe.excluded_paths` seeded with the seven modules in Section 3.2 rule 5). Unresolved spec questions `OQ-03` and `OQ-05` are isolated on sibling children `69xaf-fov13` (Order 04) and `21wid-qam78` (Order 05) and do not affect Part 1.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste pytest output from `python3 -m pytest -k pipeline_metadata tests/test_quick_pipeline_admission.py` confirming `ipd_schema.META_RECOGNIZED` includes `"Pipeline"`, absent `Pipeline` produces no error, `"standard"` and `"quick"` pass, and an invalid value produces `IPD-M104` via `ipd_schema.validate_metadata` (`96kuv-bif43 AC-03`). Code path: `agent_workflows/ipd_schema.py::validate_metadata` (updated by E-01).
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste pytest output from `python3 -m pytest -k excluded_paths tests/test_quick_pipeline_admission.py` confirming `config.quickpipe_excluded_paths` returns `()` when absent, normalizes exact and `/`-terminated prefix paths, reads the seven seeded paths from `.aw/config/project.json`, and round-trips cleanly through `project_schema.parse_portable_policy`. Code path: `agent_workflows/config.py::quickpipe_excluded_paths` (added by E-02).
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste pytest output from `python3 -m pytest -k admission tests/test_quick_pipeline_admission.py` showing 0 failures across all eight Section 3.2 mechanical rules (orchestrator kind, open `Blocking: yes` question, `Attended: required`, `.spec.md`, exact and directory-prefix `excluded_paths`, empty/`TODO`/`grandfathered` scope, `>2` `E-*` items, `>1` task groups, `>3` scope paths, and glob/pathspec metacharacters) and confirming zero runner imports in a subprocess importing `agent_workflows.quick_pipeline`. Code path: `agent_workflows/quick_pipeline.py::evaluate_creation_admission` and `evaluate_plan_admission` (added by E-03).
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste pytest output from `python3 -m pytest -k lint_fallback tests/test_quick_pipeline_admission.py` showing 0 failures and capturing `aw ipd lint` exit code 0 with `IPD-M114` advisory (naming the violated rule and standard-path fallback, with zero lint error) for each post-creation violation (3 `E-*` items, 2 task groups, `Kind: orchestrator`, `Attended: required`, open `Blocking: yes` question) plus exit 1 (`IPD-M104`) for an invalid `Pipeline` value (`96kuv-bif43 AC-03`). Code path: `agent_workflows/ipd_lint.py::check_quick_pipeline_fallback` (added by E-04).
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: paste outputs and exit codes from `python3 -m pytest -v tests/test_quick_pipeline_admission.py` (0 failures; `96kuv-bif43 AC-03`), `python3 -m mypy agent_workflows/ipd_schema.py agent_workflows/config.py agent_workflows/quick_pipeline.py agent_workflows/ipd_lint.py` (exit 0), bare `python3 -m pytest` (0 failures), `aw attention --check` (exit 0), `aw sanitize --agent` (clean), and `git show --stat HEAD` confirming only declared `Scope-Paths` (plus this plan) were committed via `aw commit 90bof-xow27 -- <paths>`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) or authorized automated clear (`Status: auto-approved`). Before beginning work, run `aw ipd begin 90bof-xow27 --actor <agent/model>` to freeze scope and base HEAD. Scope fence (declared `scope_paths` in `.aw/records/meta/90bof-xow27.jsonl`, inspected with `aw show 90bof-xow27`): `agent_workflows/ipd_schema.py`, `agent_workflows/config.py`, `agent_workflows/quick_pipeline.py`, `agent_workflows/ipd_lint.py`, `.aw/config/project.json`, `tests/test_quick_pipeline_admission.py` (plus this plan); justify any required edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`. Honesty rule: paste actual command output for every verification claimed in `V-01` through `V-05`; never claim tests pass without running them. Commit only scoped changes with `aw commit 90bof-xow27 -- <paths>`; never push. Finalize only through `aw ipd finalize 90bof-xow27 --actor <agent/model> --message "<summary>" --apply` after every `E-*` is `performed` and every `V-*` is `pass` (never use a raw `git mv` to `executed/`).
