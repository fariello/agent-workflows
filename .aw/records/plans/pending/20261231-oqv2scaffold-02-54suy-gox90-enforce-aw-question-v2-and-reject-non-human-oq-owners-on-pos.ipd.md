---
id: 54suy-gox90
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/54suy-gox90.jsonl; use `aw show 54suy-gox90`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Enforce aw.question/v2 and reject non-human OQ owners on post-cutover plans

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Register the `open_questions_v2` feature cutover in `agent_workflows/config.py::KNOWN_FEATURE_CUTOVERS` (and stamp it in `.aw/config/project.json`), define one shared non-human Open Question (OQ) owner and post-cutover predicate in `agent_workflows/open_questions.py`, and enforce structured `aw.question/v2` open questions (`IPD-Q503`) in both `agent_workflows/ipd_lint.py` and `agent_workflows/status_set.py` so post-cutover plans refuse legacy Markdown `### OQ-*` blocks and non-human (`Owner: executor` / `Owner: agent`) items while grandfathering pre-cutover plans and unstamped repositories.

```mermaid
flowchart TD
    Plan["Non-terminal plan in lint_file or status_set"] --> Cutover{"open_questions_v2 cutover stamped and plan date >= cutover?"}
    Cutover -- "No (pre-cutover or unstamped)" --> LegacyOK["Keep legacy checks only (IPD-Q501)"]
    Cutover -- "Yes (post-cutover)" --> CheckEntry{"Any entry has format != v2 or non-human owner?"}
    CheckEntry -- "Yes" --> Refuse["Emit IPD-Q503 pointing to aw oq add <id6> --from-json <FILE|->"]
    CheckEntry -- "No" --> V2OK["Pass IPD-Q503 gate (continue standard lint or transition checks)"]
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Register cutover and shared post-cutover / non-human owner predicates

- [x] E-01 Register `"open_questions_v2": "2026-12-31"` in `agent_workflows/config.py::KNOWN_FEATURE_CUTOVERS` (following the `retired_plan_gate` introduction-date convention so `sync_cutovers_on_install` stamps the per-repository boundary dynamically) and stamp `"open_questions_v2": "2026-12-31"` under `cutovers` in `.aw/config/project.json`.
  - Depends on: none
  - Expected outcome: `agent_workflows/config.py::KNOWN_FEATURE_CUTOVERS["open_questions_v2"] == "2026-12-31"`, `config.sync_cutovers_on_install` stamps `cutovers.open_questions_v2` in repositories missing the key without altering existing boundaries, and `.aw/config/project.json` carries `"open_questions_v2": "2026-12-31"`.
  - Action receipt: commit:47c108c19bedf9b57164be8ca867868f24dba11f, agent_workflows/config.py, .aw/config/project.json
  - Execution state: performed

- [x] E-02 Add `NON_HUMAN_OQ_OWNERS` (`frozenset({"executor", "agent", "worker", "runner", "bot", "automation"})`), `is_non_human_oq_owner(owner: Optional[str]) -> bool`, and `plan_requires_v2_open_questions(repo_root: Optional[Union[str, Path]], plan_date: Optional[str]) -> bool` to `agent_workflows/open_questions.py` (exporting all three in `__all__`). `is_non_human_oq_owner` must match exact case-insensitive tokens and leading/slash-separated tokens (catching `executor`, `agent`, `worker`, `runner`, `executor (agent)`, `agent/executor`) while returning `False` for human/role owners (`human`, `maintainer`, `user`, `plan author`, `ops team`, `test author`, `none`, or empty). `plan_requires_v2_open_questions` must call `config.resolve_cutover_date(repo_root, "open_questions_v2", compact=True)`, normalize `plan_date` to compact 8-digit `YYYYMMDD` (accepting both `YYYY-MM-DD` and `YYYYMMDD`, stripping `-` and verifying 8 ASCII digits), return `False` when `repo_root` is `None`, when `plan_date` is `None` or unparseable, when no cutover date is resolved (fail-open for unstamped repositories), or when the normalized `plan_date` is strictly earlier than the compact cutover, and return `True` when both are valid and `normalized_plan_date >= cutover`.
  - Depends on: E-01
  - Expected outcome: `agent_workflows/open_questions.py` exposes `NON_HUMAN_OQ_OWNERS`, `is_non_human_oq_owner`, and `plan_requires_v2_open_questions` as the single shared authority consumed by `ipd_lint.py`, `status_set.py`, and (in child `22ses-kos92`) `runner_shared.py`.
  - Action receipt: commit:47c108c19bedf9b57164be8ca867868f24dba11f, agent_workflows/open_questions.py
  - Execution state: performed

### Task group 2: Enforce `IPD-Q503` in `ipd_lint.py` and `status_set.py`

- [x] E-03 Add `C_OQ_V2_REQUIRED = "IPD-Q503"` to `agent_workflows/ipd_lint.py`, extend `check_open_questions_list(open_questions, *, enforce_v2: bool = False, plan_id: Optional[str] = None)`, `check_open_questions(doc, *, enforce_v2: bool = False, plan_id: Optional[str] = None)`, and `lint_text(..., enforce_v2: bool = False)` (passing `plan_id=getattr(state, "id6", None) or doc.meta_fields.get(S.META_ID)` to `check_open_questions` so post-metadata-cutover plans emit their real `<id6>` in remediation text) so that when `enforce_v2=True`: (1) every open-question entry with `format != "v2"` (legacy Markdown `### OQ-*` block) emits an `IPD-Q503` error pointing to `aw oq add <plan_id_or_id6> --from-json <FILE|->`, and (2) every open-question entry (legacy or `v2`) whose `Owner` satisfies `open_questions.is_non_human_oq_owner` emits an `IPD-Q503` error explaining that open questions belong to human decision-makers rather than `executor`/`agent` implementation notes. Wire `enforce_v2` in `_lint_file_impl` only for non-legacy, non-terminal plans (`not legacy and not _is_terminal_dir(_dir_of(path))`) using `open_questions.plan_requires_v2_open_questions(oq_repo_root, plan_date)` where `plan_date` uses `doc.meta_fields.get("Date") or _resolve_state_date(tracked_state, path=path)`. Also update `check_disguised_open_questions`'s `IPD-Q502` remediation text to direct authors to `aw oq add <id6> --from-json <FILE|->` (`blocking: true`) while preserving existing `IPD-Q502` detection semantics and backward compatibility for `specs._check_spec_v2_open_questions`.
  - Depends on: E-02
  - Expected outcome: `aw ipd lint` refuses legacy Markdown `### OQ-*` blocks and `Owner: executor` / `Owner: agent` items with `IPD-Q503` on post-cutover non-terminal plans, accepts valid human-owned `aw.question/v2` open questions, grandfathers pre-cutover plans and unstamped repositories, and keeps `specs._check_spec_v2_open_questions` and pure `lint_text` callers backward-compatible.
  - Action receipt: commit:47c108c19bedf9b57164be8ca867868f24dba11f, agent_workflows/ipd_lint.py
  - Execution state: performed

- [x] E-04 Wire the shared post-cutover open-question enforcement check into `agent_workflows/status_set.py::validate_transition_allowed` for plans transitioning to `to-review`, `reviewed`, `approved`, or `auto-approved` (when `cur_plan_status != norm_status`): resolve `eff_root = repo_root if repo_root is not None else _repo_root_of(rec.path)` and `rec_path = rec.path if rec.path.is_absolute() else (eff_root / rec.path)`, evaluate `open_questions.plan_requires_v2_open_questions(eff_root, plan_date)` using `ipd_lint._resolve_state_date(_plan_state_for_gate, path=rec_path)`, resolve unified open questions via `open_questions.unified_open_questions`, and if `ipd_lint.check_open_questions_list(unified, enforce_v2=True, plan_id=target_id)` returns any `IPD-Q503` diagnostic, refuse the transition before writing by returning `(False, reason)` containing each diagnostic message and the `aw oq add <id6> --from-json <FILE|->` remediation (never calling `print()` directly inside `validate_transition_allowed`, so `--json` and `--agent` callers stay clean).
  - Depends on: E-03
  - Expected outcome: Both `aw ipd set to-review <id6>` and `aw set plans to-review <id6>` (plus `reviewed`, `approved`, `auto-approved`) fail closed with exit 1 and `IPD-Q503` guidance when a post-cutover plan contains a legacy Markdown `### OQ-*` block or a non-human (`executor`/`agent`) owner, while allowing pre-cutover plans and valid `aw.question/v2` plans to transition cleanly.
  - Action receipt: commit:47c108c19bedf9b57164be8ca867868f24dba11f, agent_workflows/status_set.py
  - Execution state: performed

### Task group 3: Behavioral regression tests

- [x] E-05 Add behavioral tests in `tests/test_open_questions_v2_enforcement.py` verifying: (1) `config.KNOWN_FEATURE_CUTOVERS["open_questions_v2"]` registration and `sync_cutovers_on_install` stamping, (2) `is_non_human_oq_owner` acceptance of human/role owners (`human`, `maintainer`, `plan author`, `test author`, `none`, empty) and rejection of `executor`, `agent`, `worker`, `runner`, `agent/executor`, (3) pre-cutover plans and unstamped repositories remain grandfathered in `aw ipd lint` and `aw ipd set to-review`, (4) post-cutover plans carrying legacy Markdown `### OQ-*` blocks fail both `aw ipd lint` and `aw ipd set to-review` with `IPD-Q503` pointing to `aw oq add <id6> --from-json <FILE|->`, (5) post-cutover plans carrying `Owner: executor` or `Owner: agent` (on either legacy or `v2` questions) fail `aw ipd lint` and `aw ipd set to-review` with `IPD-Q503`, (6) post-cutover plans carrying a valid human-owned `aw oq add` (`aw.question/v2`) question pass `IPD-Q503` checks, and (7) `aw specs check` continues passing via `specs._check_spec_v2_open_questions`.
  - Depends on: E-03, E-04
  - Expected outcome: `tests/test_open_questions_v2_enforcement.py` passes alongside existing lint, status-set, and open-question gate test suites.
  - Action receipt: commit:47c108c19bedf9b57164be8ca867868f24dba11f, tests/test_open_questions_v2_enforcement.py, tests/test_status_set.py
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/config.py::KNOWN_FEATURE_CUTOVERS` holds feature introduction dates (never enforcement boundaries); `sync_cutovers_on_install` stamps per-repository dates into `.aw/config/project.json`. Unstamped repositories return `None` from `resolve_cutover_date`, matching `retired_plan_gate` in `agent_workflows/check_engine.py`.
- Post-metadata-cutover plans carry no `- Date:` body bullet; `agent_workflows/ipd_lint.py::_resolve_state_date` already resolves a plan's logical date from `state.created_day`, `state.fields["date"]`, `state.filename_date`, filename `YYYYMMDD` prefix, or `state.created_at`.
- `IPD-Q503` is the next unused diagnostic code in the `IPD-Q5xx` family (`IPD-Q501` = `C_OQ`, `IPD-Q502` = `C_DISGUISED_OQ`). Using a dedicated code instead of reusing `IPD-Q501` ensures `agent_workflows/review_sequence.py` (which exempts `IPD-Q501` when a reviewer adds a legitimate blocking question) and `agent_workflows/orchestrator_readiness.py` never mistake a legacy v1 format violation for a valid human question.
- `agent_workflows/specs.py::_check_spec_v2_open_questions` calls `ipd_lint.check_open_questions_list(v2_oqs)` with one positional argument; adding keyword-only optional parameters (`enforce_v2: bool = False`, `plan_id: Optional[str] = None`) preserves full backward compatibility.
- Both `aw ipd set` and `aw set` route through `agent_workflows/status_set.py::validate_transition_allowed`, so enforcing `IPD-Q503` there covers every setter spelling with one code path.

## Findings

| ID | Severity | Area | Evidence | Impact |
|---|---|---|---|---|
| F-01 | High | `agent_workflows/ipd_lint.py::check_open_questions_list` | Evaluates only `Blocking`, `Status`, `Owner` non-empty, and rationale presence; never checks `format == "v2"` or rejects `Owner: executor` / `Owner: agent`. | Post-cutover plans with hand-written legacy Markdown `### OQ-*` blocks or agent/executor notes lint `conforming` and bypass `validate_question_v2`. |
| F-02 | High | `agent_workflows/status_set.py::validate_transition_allowed` | Validates `Scope-Paths` and `Item-Dependencies` on `to-review`+ transitions, but never rejects legacy Markdown `### OQ-*` blocks or non-human owners. | Authors advance plans carrying unvalidated v1 Markdown questions into `to-review`, where runner preflight later halts the human. |
| F-03 | Medium | `agent_workflows/config.py::KNOWN_FEATURE_CUTOVERS` | No `open_questions_v2` cutover key exists. | Without a registered cutover key, enforcement cannot cleanly distinguish historical pre-cutover plans from newly authored post-cutover plans. |

## Proposed changes (ordered, validatable)

1. Register `"open_questions_v2": "2026-12-31"` in `agent_workflows/config.py::KNOWN_FEATURE_CUTOVERS` and stamp `"open_questions_v2": "2026-12-31"` into `.aw/config/project.json`.
2. Add `NON_HUMAN_OQ_OWNERS`, `is_non_human_oq_owner`, and `plan_requires_v2_open_questions` to `agent_workflows/open_questions.py`.
3. Add `C_OQ_V2_REQUIRED = "IPD-Q503"` and post-cutover `enforce_v2` validation to `agent_workflows/ipd_lint.py::check_open_questions_list`, `check_open_questions`, `lint_text`, and `_lint_file_impl`; update `check_disguised_open_questions`'s `IPD-Q502` guidance string to reference `aw oq add <id6> --from-json <FILE|->`.
4. Enforce the same `IPD-Q503` predicate in `agent_workflows/status_set.py::validate_transition_allowed` for plan transitions into `to-review`, `reviewed`, `approved`, and `auto-approved`.
5. Add comprehensive behavioral tests in `tests/test_open_questions_v2_enforcement.py`.

## Deferred / out of scope (with reason)

- Rejecting `owner: executor` inside `agent_workflows/question_schema.py::validate_question_v2` unconditionally, which could break `aw migrate questions` importing historical pre-cutover legacy Markdown OQs verbatim (spec `95cah-bic45` R-07).
  - Carrier-Declined: `aw migrate questions` must preserve historical `owner` values verbatim under spec `95cah-bic45` R-07; enforcing non-human owner rejection on post-cutover plans in `ipd_lint.py`, `status_set.py`, and preflight filtering in `22ses-kos92` closes the defect without breaking historical migration.
- Runner preflight filtering and refusal of post-cutover v1 Markdown questions (owned by sibling plan `22ses-kos92`).
  - Carrier: 22ses-kos92

## Scope check

- Over-scope: none. Only the cutover registry, project config, shared open-question predicates, linter, status transition gate, and dedicated tests are touched.
- Under-scope: none. Both `aw ipd lint` and `aw ipd set` / `aw set` share the single `IPD-Q503` check and `open_questions_v2` cutover boundary.

## Required tests / validation

- Run targeted suites: `python3 -m pytest tests/test_open_questions_v2_enforcement.py tests/test_open_questions_gates.py tests/test_ipd_lint.py tests/test_status_set.py tests/test_disguised_oq_and_attended_scaffold.py`.
- Verify existing pending plans in this repository remain conforming: `aw check plans` and `aw check meta`.
- Run the core test suite bare: `python3 -m pytest`.

## Spec / documentation sync

- No `.spec.md` changes are needed; `95cah-bic45` already specifies `aw.question/v2` and `aw oq add`. Authoring documentation surfaces are updated by sibling plan `79mab-keg49`.

## Open questions

No open questions.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition; as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste Python output verifying `agent_workflows/config.py::KNOWN_FEATURE_CUTOVERS["open_questions_v2"] == "2026-12-31"` and `config.resolve_cutover_date(".", "open_questions_v2", compact=True) == "20261231"`, plus `git show HEAD -- .aw/config/project.json` (or `git diff .aw/config/project.json` before committing).
  - Observed evidence: Python invocation exited 0 and printed `KNOWN_FEATURE_CUTOVERS[open_questions_v2]: 2026-12-31` and `resolve_cutover_date: 20261231`; `git show HEAD -- .aw/config/project.json` on commit `47c108c19bedf9b57164be8ca867868f24dba11f` showed `+"open_questions_v2": "2026-12-31"` under `cutovers`.
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: Paste pytest output from `tests/test_open_questions_v2_enforcement.py` verifying `open_questions.is_non_human_oq_owner` returns `True` for `executor`, `agent`, `worker`, `runner`, `bot`, `automation`, and `agent/executor` and `False` for `human`, `maintainer`, `plan author`, `test author`, `none`, and empty strings, plus `plan_requires_v2_open_questions` behavior for pre-cutover, post-cutover (testing both hyphenated `"2026-12-31"` and compact `"20261231"` `plan_date` inputs), `None`/unparseable dates, and unstamped repositories.
  - Observed evidence: `python3 -m pytest -o addopts="" -v tests/test_open_questions_v2_enforcement.py -k "is_non_human_oq_owner or plan_requires_v2_open_questions or cutover_registration"` exited 0 (`27 passed, 9 deselected in 0.33s`), passing all positive/negative `is_non_human_oq_owner` cases (`executor`, `Executor`, `agent`, `AGENT`, `worker`, `runner`, `bot`, `automation`, `executor (agent)`, `agent/executor`, `executor / worker`, backticked `executor`; `human`, `maintainer`, `user`, `plan author`, `ops team`, `test author`, `agent-workflows maintainer`, `human (not agent)`, `none`, `None`, empty, whitespace) and `test_plan_requires_v2_open_questions_cutover_boundaries` (pre-cutover, post-cutover hyphenated `"2026-12-31"` and compact `"20261231"`, `None`/unparseable dates, and unstamped repositories).
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: Paste actual output from `tests/test_open_questions_v2_enforcement.py`, `tests/test_ipd_lint.py`, and `tests/test_disguised_oq_and_attended_scaffold.py` showing `IPD-Q503` fires on post-cutover legacy Markdown `### OQ-*` blocks and non-human owners in `aw ipd lint`, passes on valid `aw.question/v2` human-owned questions and pre-cutover plans, and keeps `aw specs check` passing.
  - Observed evidence: `python3 -m pytest tests/test_open_questions_v2_enforcement.py tests/test_ipd_lint.py tests/test_disguised_oq_and_attended_scaffold.py` exited 0 (`133 passed in 3.15s`; 10 deselected by marker filter), verifying `IPD-Q503` refusal on post-cutover legacy Markdown `### OQ-*` blocks and non-human owners, pass on valid human-owned `aw.question/v2` questions, newly scaffolded plans, pre-cutover plans, terminal plans, and unstamped repos, plus `IPD-Q502` remediation pointing to `aw oq add <id6> --from-json <FILE|->` (`blocking: true`); `aw specs check --no-color` exited 0 (`aw specs check: 56 specs checked.`).
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: Paste actual output from `tests/test_open_questions_v2_enforcement.py` and `tests/test_status_set.py` demonstrating that `aw ipd set to-review` and `aw set plans to-review` exit non-zero with `IPD-Q503` and `aw oq add <id6> --from-json <FILE|->` remediation on post-cutover plans carrying legacy Markdown OQs or `Owner: executor`/`Owner: agent`, while transitioning valid `v2` and pre-cutover plans cleanly.
  - Observed evidence: `python3 -m pytest tests/test_open_questions_v2_enforcement.py tests/test_status_set.py` exited 0 (`158 passed in 4.71s`), verifying both `aw ipd set to-review` and `aw set plans to-review` (plus `reviewed`, `approved`, `auto-approved` transitions and `--json` output cleanliness) refuse post-cutover plans carrying legacy Markdown `### OQ-*` blocks or non-human owners with exit 1, `IPD-Q503`, and `aw oq add <id6> --from-json <FILE|->` without mutating status, while transitioning valid `v2`, newly scaffolded, pre-cutover, and unstamped-repo plans cleanly.
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: Paste actual runner output of `python3 -m pytest tests/test_open_questions_v2_enforcement.py tests/test_open_questions_gates.py tests/test_ipd_lint.py tests/test_status_set.py tests/test_disguised_oq_and_attended_scaffold.py`, bare `python3 -m pytest`, `aw check plans`, and `aw check meta` showing all pass.
  - Observed evidence: Targeted suite `python3 -m pytest tests/test_open_questions_v2_enforcement.py tests/test_open_questions_gates.py tests/test_ipd_lint.py tests/test_status_set.py tests/test_disguised_oq_and_attended_scaffold.py` exited 0 (`270 passed in 5.61s`, 10 deselected by marker filter); bare `python3 -m pytest` exited 0 (`4072 passed, 1 skipped, 7 warnings in 28.98s`, 0 unlisted slow tests); `aw check plans --no-color` exited 0 (`CONFORMS 4 plans checked`, `errors 0 warnings 0 info 6`); `aw check meta --no-color` exited 0 (`0 metadata drift findings across 4312 record(s)`).
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract (do not execute before explicit human approval):

1. **Open questions:** No open questions remain.
2. **Scope fence:** Declared `scope_paths` are `agent_workflows/config.py`, `.aw/config/project.json`, `agent_workflows/open_questions.py`, `agent_workflows/ipd_lint.py`, `agent_workflows/status_set.py`, and `tests/test_open_questions_v2_enforcement.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize.
3. **Honesty rule:** Paste actual runner output for every test and command reported in `Observed evidence`; never claim un-run tests passed.
4. **Path-scoped commits:** Commit only this plan's changed files via `aw commit 54suy-gox90 -- <paths>`. Never run `git add -A`, bare `git add`, or `git commit -a`, and never push without an explicit human request or directive.
5. **Lifecycle transition:** In a managed lane (`AW_EXECUTION_ROLE=worker`), report results and let the runner finalize. Outside a managed lane, run `aw ipd finalize 54suy-gox90 --actor <agent/model> --message "<summary>" --apply` after all validation passes; never hand-move this file with `git mv`.
