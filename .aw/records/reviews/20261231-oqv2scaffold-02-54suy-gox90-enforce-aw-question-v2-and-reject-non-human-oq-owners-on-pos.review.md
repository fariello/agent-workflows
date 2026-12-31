---
subject: 54suy-gox90
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/54suy-gox90.jsonl; use aw show 54suy-gox90; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: IPD 54suy-gox90

## Round 1

Reviewed `.aw/records/plans/pending/20261231-oqv2scaffold-02-54suy-gox90-enforce-aw-question-v2-and-reject-non-human-oq-owners-on-pos.ipd.md` in an isolated non-interactive review-sweep lane. The target plan was at `to-review`, committed and unchanged on entry, so the pre-review snapshot commit was skipped. Structural preflight `aw ipd lint --phase author --agent` returned `clean` (exit 0), and `aw check citations` reported 0 unresolved citations across 34 checked. Four findings (`PR-001` `BLOCKER`, `PR-002` `HIGH`, `PR-003` `MEDIUM`, `PR-004` `LOW`, all `Overall:Low` Remediation Risk) were identified and fixed in place, leaving zero open questions and zero unfixed findings (verdict: `APPROVE WITH REVISIONS APPLIED`, readiness: `go-pending-approval`, review depth: `standard`).

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal` Mermaid `flowchart TD` | Labeled the passing branch `"Continue standard IPD-Q501 checks on v2 entries"` | Relabeled as `"Pass IPD-Q503 gate (continue standard lint or transition checks)"` | Aligned diagram with both `lint_file` and `status_set` in the normative text per Technical Writing Standard Requirement 12(d) (`PR-004`) |
| `E-02`, `V-02` | Compared raw `plan_date` against `config.resolve_cutover_date(..., compact=True)` without normalizing hyphenated `YYYY-MM-DD` to compact `YYYYMMDD` or specifying `None`/unparseable handling | Required normalizing `plan_date` to compact 8-digit `YYYYMMDD` (accepting `YYYY-MM-DD` and `YYYYMMDD`) before comparing against `cutover`, returning `False` on `None`/unparseable dates, and testing both formats in `V-02` | Prevented lexicographical `'-' < '1'` mismatch that would silently disable enforcement on `"2026-12-31"` plans (`PR-001`) |
| `E-03`, `V-01` | Omitted how `check_open_questions` receives `plan_id` on post-metadata-cutover plans, omitted explicit `not legacy and not _is_terminal_dir(_dir_of(path))` guard in `_lint_file_impl`, and demanded bare `git diff .aw/config/project.json` in `V-01` | Passed `plan_id=getattr(state, "id6", None) or doc.meta_fields.get(S.META_ID)` to `check_open_questions`, gated `_lint_file_impl` on `not legacy and not _is_terminal_dir(_dir_of(path))`, and updated `V-01` to use `git show HEAD -- .aw/config/project.json` (or `git diff` before committing) | Ensured real `<id6>` remediation text, protected terminal plans, and made post-commit diff evidence reproducible (`PR-003`) |
| `E-04` | Instructed `status_set.validate_transition_allowed` to refuse by `"printing each diagnostic and remediation"` without specifying `eff_root`/`rec_path` fallback | Required returning `(False, reason)` containing each `IPD-Q503` diagnostic and remediation (never calling `print()` directly inside `validate_transition_allowed`), resolving `eff_root` via `_repo_root_of(rec.path)` when `repo_root is None` | Preserved `--json` and `--agent` stdout integrity and optional `repo_root` caller compatibility (`PR-002`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step T

1. Yes: registers a new feature cutover key (`open_questions_v2`) in `agent_workflows/config.py::KNOWN_FEATURE_CUTOVERS` and `.aw/config/project.json`, adds shared public predicates to `agent_workflows/open_questions.py` (consumed by sibling `22ses-kos92`), introduces diagnostic code `IPD-Q503` in `agent_workflows/ipd_lint.py`, and adds a transition-refusal gate in `agent_workflows/status_set.py::validate_transition_allowed`.
2. No: declared `scope_paths` contain none of the seven guarded privacy, commit, worktree-isolation, or sandbox modules.
3. No: 5 `E-*` items across 3 task groups touching 6 declared files.
4. Yes: `scope_paths` explicitly lists all 6 modified files.
5. Yes: a date-format comparison bug in `plan_requires_v2_open_questions` silently disables enforcement on every `2026-12-31` plan, direct `print()` inside `validate_transition_allowed` corrupts `--json`/`--agent` output, and breaking `specs._check_spec_v2_open_questions` breaks `aw specs check`.

AW-TIER: standard

### Step R1

- Checked: `aw check citations` on the plan (0 unresolved across 34 checked), backlog item `28wet-toy35`, Set `oqv2scaffold` orchestrator `27xiw-poc23`, `agent_workflows/config.py` (`KNOWN_FEATURE_CUTOVERS`, `resolve_cutover_date`), `agent_workflows/open_questions.py` (`unified_open_questions`, `_v2_record_to_gate_dict`), `agent_workflows/ipd_lint.py` (`C_OQ`, `C_DISGUISED_OQ`, `check_open_questions_list`, `check_open_questions`, `check_disguised_open_questions`, `_normalize_date_candidate`, `_date_from_filename`, `_resolve_state_date`, `lint_text`, `_lint_file_impl`), `agent_workflows/ipd_schema.py::open_question_error`, `agent_workflows/question_schema.py` (`owner` handling), `agent_workflows/status_set.py::validate_transition_allowed`, `agent_workflows/specs.py::_check_spec_v2_open_questions`, and `tests/test_disguised_oq_and_attended_scaffold.py`.
- Verified empirically across all `20261231-*.ipd.md` pending plans in this checkout that zero carry legacy Markdown open-question blocks, so stamping `"open_questions_v2": "2026-12-31"` keeps `aw check plans` clean.

### Step R2

- Checked: 1:1 `E-01`..`E-05` to `V-01`..`V-05` bijection, declared `scope_paths` (6 files), `item_dependencies` (`executed:86zaq-fez18`), execution contract in `## Approval and execution gate` (all 5 elements present and compliant), durable carriers in `## Deferred / out of scope (with reason)` (one `Carrier-Declined` preserving `aw migrate questions` under spec `95cah-bic45` R-07 and one live sibling `Carrier: 22ses-kos92`), runtime-demonstration reachability, and absence of disguised prose preconditions (`IPD-Q502`).
- Raised and fixed `PR-003` (`V-01` post-commit diff command, `plan_id` forwarding in `check_open_questions`, and explicit terminal/legacy guard in `_lint_file_impl`).

### Step R3

- Checked: full security and privacy rubric against `config.py`, `open_questions.py`, `ipd_lint.py`, and `status_set.py`.
- No identity, authorization, credential, sandbox, or leak-containment regressions; fail-open handling for unstamped repositories matches `retired_plan_gate` and prevents retroactive breakage on unconfigured target repos.

### Step R4

- Checked: date normalization between `_resolve_state_date` (`YYYY-MM-DD`) and `config.resolve_cutover_date(..., compact=True)` (`YYYYMMDD`); return-tuple contract of `status_set.validate_transition_allowed` vs stdout JSON integrity; backward compatibility of `specs._check_spec_v2_open_questions` and `tests/test_disguised_oq_and_attended_scaffold.py`; right-sizing (5 focused E-items across 3 task groups, no split warranted); and `## Spec / documentation sync` truthfulness.
- Raised and fixed `PR-001` (`BLOCKER`: hyphenated vs compact date comparison bug), `PR-002` (`HIGH`: returning `(False, reason)` instead of printing inside `validate_transition_allowed`), and `PR-004` (Mermaid diagram alignment).

### Step S5

- Checked: `## Open questions` (`No open questions.`), all 4 findings (`PR-001`..`PR-004`), and the askme three-way sort.
- All 4 findings had `Overall:Low` Remediation Risk and were fixed in place from authoritative repository evidence; zero unfixed findings remain and zero human decisions are required.

### Step S6

- Checked: Pass 1 edits did not add or remove any `E-*`/`V-*` items, did not change `scope_paths` or `item_dependencies`, and introduced no new questions or ambiguities. No Pass 2 re-review is required.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | BLOCKER | IN-SCOPE | R1 / R4 (Correctness / Cutover Date Comparison) | `.aw/records/plans/pending/20261231-oqv2scaffold-02-54suy-gox90-enforce-aw-question-v2-and-reject-non-human-oq-owners-on-pos.ipd.md` (`E-02`, `E-03`, `E-04`); `agent_workflows/ipd_lint.py::_resolve_state_date`; `agent_workflows/config.py::resolve_cutover_date` | `E-02` compares `plan_date` against `config.resolve_cutover_date(..., compact=True)` (`"20261231"`), while `E-03`/`E-04` pass `plan_date` from `_resolve_state_date` (`"2026-12-31"`). Raw string comparison `"2026-12-31" >= "20261231"` is `False` (`'-' < '1'`), silently disabling enforcement on every `2026-12-31` plan, and `None`/unparseable handling was unspecified. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02` and `V-02` to normalize `plan_date` to compact 8-digit `YYYYMMDD` (accepting both `YYYY-MM-DD` and `YYYYMMDD`), return `False` on `None`/unparseable inputs, and test both formats and `None`. Recommendation strength: very strong. |
| PR-002 | HIGH | IN-SCOPE | R1 / R4 (Architecture / Status-Set Return Contract) | `.aw/records/plans/pending/20261231-oqv2scaffold-02-54suy-gox90-enforce-aw-question-v2-and-reject-non-human-oq-owners-on-pos.ipd.md` (`E-04`); `agent_workflows/status_set.py::validate_transition_allowed` | `E-04` instructed `validate_transition_allowed` to refuse by printing each diagnostic, whereas `validate_transition_allowed` must return `(False, reason)` without printing directly so `--json` and `--agent` stdout is not corrupted; it also omitted the `eff_root`/`rec_path` fallback for optional `repo_root=None`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-04` to resolve `eff_root` via `_repo_root_of(rec.path)` when `repo_root is None` and return `(False, reason)` containing each `IPD-Q503` diagnostic and `aw oq add <id6> --from-json <FILE|->` remediation without calling `print()`. Recommendation strength: very strong. |
| PR-003 | MEDIUM | IN-SCOPE | R2 (Executability / `plan_id` Plumbing, Terminal Guard, Post-Commit Diff) | `.aw/records/plans/pending/20261231-oqv2scaffold-02-54suy-gox90-enforce-aw-question-v2-and-reject-non-human-oq-owners-on-pos.ipd.md` (`E-03`, `V-01`); `agent_workflows/ipd_lint.py::check_open_questions`; `agent_workflows/ipd_lint.py::_lint_file_impl` | `E-03` did not specify passing `plan_id` from `state.id6` into `check_open_questions` (needed on post-metadata-cutover plans whose body lacks `- Id:`), did not state the `not legacy and not _is_terminal_dir(_dir_of(path))` guard explicitly, and `V-01` required bare `git diff .aw/config/project.json` (empty after commit). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-03` to pass `plan_id=getattr(state, "id6", None) or doc.meta_fields.get(S.META_ID)` and guard `_lint_file_impl` on `not legacy and not _is_terminal_dir(_dir_of(path))`; updated `V-01` to use `git show HEAD -- .aw/config/project.json` (or `git diff` pre-commit). Recommendation strength: strong. |
| PR-004 | LOW | IN-SCOPE | Check P (Technical Writing Requirement 12(d) — Diagram Parity) | `.aw/records/plans/pending/20261231-oqv2scaffold-02-54suy-gox90-enforce-aw-question-v2-and-reject-non-human-oq-owners-on-pos.ipd.md` (`## Goal` Mermaid `flowchart TD`) | The `V2OK` node described only `IPD-Q501` checks even though the flowchart entry node covers both `lint_file` and `status_set`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Relabeled `V2OK` to `"Pass IPD-Q503 gate (continue standard lint or transition checks)"`. Recommendation strength: medium. |
