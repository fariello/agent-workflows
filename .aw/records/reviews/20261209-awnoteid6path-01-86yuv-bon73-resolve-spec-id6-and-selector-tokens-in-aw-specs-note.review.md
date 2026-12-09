---
subject: 86yuv-bon73
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/86yuv-bon73.jsonl; use `aw show 86yuv-bon73`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 86yuv-bon73

## Subject-Path

.aw/records/plans/pending/20261209-awnoteid6path-01-86yuv-bon73-resolve-spec-id6-and-selector-tokens-in-aw-specs-note.ipd.md

## Round 1

Pre-execution plan review conducted 2026-12-09 at `standard` tier against the current repository state. Structural preflight `aw ipd lint --phase author --agent` passed (exit 0, `outcome: clean`, 0 findings). All cited source modules, CLI parser declarations, documentation files, specifications, backlog items, and regression test files were verified directly from repository files. Four findings (`PR-001` through `PR-004`, two `MEDIUM` and two `LOW`, all `Low` Remediation Risk) were identified and fixed in place, and every affected section (`## Goal`, `E-01`, `E-03`, `## Findings`, `## Proposed changes`, Mermaid flowchart, and `V-01`) was reconciled. Post-revision `aw ipd lint --phase review-finalize --agent` passed cleanly (exit 0, 0 findings). Zero open blocking questions remain.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Goal`, `E-01`, `E-03`, `## Proposed changes` item 3.1 | Called graduated backlog item `98kuc-mah15` "open" and referred to `12com-duv52` only as a "10-character id6" | States "graduated backlog item `98kuc-mah15`" and distinguishes canonical `id10` (`12com-duv52`), compact hyphen-less `id10` (`12COMDUV52`), and legacy 6-character `id6` (`sp3001`) | Check P factual accuracy and consistent terminology (`PR-001`) |
| `## Findings` row 4 | Cited `tests/test_artifact_id_lifecycle_readers.py::test_run_note_appends_to_companion_log_for_both_formats` without its enclosing class | Cites `tests/test_artifact_id_lifecycle_readers.py::TestSpecsReaders.test_run_note_appends_to_companion_log_for_both_formats` | Check P Section 11.1 citation form (`PR-001`) |
| `E-01`, `## Proposed changes` item 1.1 & flowchart node `B`, `V-01` | Stripped selector with `.strip()`, stripping `\n`/`\r`, and summarized `path`/`selector` fallback differently in `E-01` vs. `## Proposed changes` | Trims only ASCII spaces and horizontal tabs (`strip(" \t")`), refuses empty/whitespace-only or `\n`/`\r`-bearing selectors at exit `2`, and aligns `E-01`, `## Proposed changes`, flowchart node `B`, and `V-01` | Preserve `artifact_core.normalize_artifact_id_lookup` and `selectors.resolve` space/tab-only contract (`PR-002`) |
| `E-01`, `## Proposed changes` item 1.4 & flowchart node `M`, `V-01` | Omitted the `id6` validity assignment before `_meta.file_id6(path, id6)` and left `_meta.file_id6` outside `try/except ValueError` | Restores `id6` assignment and wraps `_meta.file_id6(path, id6)` in `try/except ValueError` returning exit `2`, reconciled across `E-01`, `## Proposed changes`, flowchart node `M`, and `V-01` | Honor `exit_contract=(0, 2)` on ID-less direct paths and synchronize Mermaid diagram with normative text (`PR-003`) |
| `E-03` scenarios (a), (b), (f) and `## Proposed changes` items 3.1, 3.2, 3.6 | Omitted compact hyphen-less `id10`, bare stem, newline-bearing selector, and ID-less direct path test cases | Covers compact hyphen-less `id10` (`12COMDUV52`), bare stem, newline-bearing selector (`"12com-duv52\n"`), and ID-less direct path exit-`2` refusal | Match advertised selector contract and exit-`2` guards (`PR-004`, `PR-002`, `PR-003`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

- Checked: `.aw/records/meta/86yuv-bon73.jsonl` (`plan_role: child`, `order: 1`, `set: awnoteid6path`, `from_backlog: 98kuc-mah15`, `blocks_release: next`, `item_dependencies: none`, `work_kind: bug`, 5 `scope_paths`), plan file (4 `E-*` items across 4 task groups, 4 `V-*` items, 2 resolved non-blocking open questions).

1. Yes - adds `--dir` to `aw specs note` / `aw spec note`, routes public CLI selector resolution through `selectors.resolve`, updates CLI `--help`/epilog, and updates `.aw/records/specs/README.md` and `docs/artifact-lifecycles.md`.
2. No - touches `agent_workflows/specs.py::run_note`, `agent_workflows/cli.py`, two documentation files, and `tests/test_specs_verbs.py`; does not touch leak sanitization, commit locking, git commit helpers, worktree isolation, egress policy, or sandbox profiles.
3. No - focused 4-item bug-fix plan across 4 task groups and 5 closely related files.
4. Yes - `scope_paths` in `.aw/records/meta/86yuv-bon73.jsonl` explicitly lists `agent_workflows/specs.py`, `agent_workflows/cli.py`, `.aw/records/specs/README.md`, `docs/artifact-lifecycles.md`, and `tests/test_specs_verbs.py`.
5. Yes - mistakes in selector resolution, owner-root metadata routing, or message/selector validation could write notes to the wrong spec's metadata log or break existing direct-path, `AW_HOME`, and companion-repo callers.

Tier: `standard`.

### Step R1

- Checked: `agent_workflows/specs.py` (`run_note`, `run_set`, `run_check`, `_refuse_unsafe_descriptive`, `_repo_root_of`), `agent_workflows/selectors.py` (`resolve`, `resolve_path_selector`, `_compute_record_dirs`, `_state_id_for_resolve`, `_state_set_for_resolve`, `_state_matches_status`, `MATCH_*` constants), `agent_workflows/backlog.py` (`run_note`), `agent_workflows/status_set.py` (`match_selector`, `same_status_message_is_duplicate`), `agent_workflows/artifact_core.py` (`normalize_artifact_id_lookup`), `agent_workflows/artifact_meta.py` (`legacy_context`, `file_id6`, `read_text`, `history`, `append`), `agent_workflows/project_context.py` (`resolve_verb_repo_root`), `agent_workflows/cli.py` (`_build_parser_impl`, `p_specs`, `p_specs_note`, `p_backlog_note`, `sanitize`), `agent_workflows/command_surface.py` (`specs note`, `spec note`, `backlog note`), `.aw/records/specs/README.md`, `docs/artifact-lifecycles.md`, backlog `.aw/records/backlog/graduated/20261204-awnoteid6path-01-98kuc-mah15-specs-note-resolve-id6-selector.backlog.md`, implemented specs `73wub-pof77` and `12com-duv52`, and all ten test files named in `## Required tests / validation` (`tests/test_specs_verbs.py`, `tests/test_record_owner_root.py`, `tests/test_companion_record_owner_root.py`, `tests/test_specs_releases_descriptive_safety.py`, `tests/test_history_write_order.py`, `tests/test_artifact_id_lifecycle_readers.py`, `tests/test_history_block_bounding.py`, `tests/test_specs_date_containment.py`, `tests/test_history_provenance.py`, `tests/test_conformance_matrix_structure.py`). Found two stale/imprecise citations recorded under `PR-001` (`98kuc-mah15` status "open" instead of "graduated", and missing class qualifier `TestSpecsReaders` on `test_run_note_appends_to_companion_log_for_both_formats`); all other symbols, behaviors, and file paths resolved accurately.

### Step R2

- Checked: E/V 1:1 bijection (`E-01`..`E-04` to `V-01`..`V-04`), `scope_paths` completeness (`agent_workflows/specs.py`, `agent_workflows/cli.py`, `.aw/records/specs/README.md`, `docs/artifact-lifecycles.md`, `tests/test_specs_verbs.py`), `item_dependencies: none`, concrete non-tautological evidence in every `V-*`, zero hardcoded live-artifact counts or frozen collected test counts, reachability of every demanded command and behavioral assertion (including `aw specs note --help`, `aw specs --help`, legacy `.agents/docs/specs/` resolution via `selectors._compute_record_dirs`, and `RecordBuilder.spec` setid/status metadata), absence of disguised human preconditions (`IPD-Q502`), and complete execution contract in `## Approval and execution gate` (resolved open questions, declaration-only scope fence without a "stop and report" out-of-scope clause, pasted-output honesty rule, path-scoped `aw commit` without push, and conditional runner/standalone lifecycle finalization). Reconciled `V-01` with `E-01` updates (`PR-002`, `PR-003`).

### Step R3

- Checked: trust-boundary validation on selector (`args.path`/`args.selector`) and `--message`, descriptive-safety checks (`_refuse_unsafe_descriptive` on raw unstripped `--message` before `.strip()` so newline/control-char injections are never masked), `selectors.resolve_path_selector` traversal and symlink-containment checks (`..` rejected, `is_relative_to` enforced on relative and records-relative paths), non-climbing `--dir` resolution via `project_context.resolve_verb_repo_root`, and fail-closed exit-`2` refusal without file or metadata-log mutation on empty/whitespace, newline-bearing, rejected-kind, unmatched, ambiguous, or ID-less inputs. Found selector `.strip()` silently stripping `\n`/`\r` (`PR-002`) and fixed it in place. No secrets, privilege escalations, or new egress paths are introduced.

### Step R4

- Checked: correctness and atomicity (`artifact_meta.append` single-event log append, `same_status_message_is_duplicate` idempotency, `_repo_root_of(path)` owner-root preservation for `AW_HOME`, companion repos, and direct temp-dir paths); architecture and reuse (single canonical `selectors.resolve` and `project_context.resolve_verb_repo_root` matching `backlog.py::run_note`, zero new dependencies, `command_surface.py` verified unchanged); anti-regression against all existing `specs note` tests (`test_record_owner_root.py`, `test_companion_record_owner_root.py`, `test_specs_releases_descriptive_safety.py`, `test_history_write_order.py`, `test_artifact_id_lifecycle_readers.py`, `test_specs_date_containment.py`, `test_history_block_bounding.py`, `test_history_provenance.py`, `test_conformance_matrix_structure.py`); behavioral test design per `GUIDING_PRINCIPLES.md` P16 (zero source-inspection assertions, bare `python3 -m pytest` invocation); right-sizing (4 focused single-concern E-items); and `## Spec / documentation sync` accuracy (specs `73wub-pof77` and `12com-duv52` verified to require no amendment; `.aw/records/specs/README.md` and `docs/artifact-lifecycles.md` updated in `E-02`). Found unguarded `_meta.file_id6` `ValueError` (`PR-003`) and missing compact `id10` / bare-stem test cases (`PR-004`); both fixed in place.

### Step S5

- Checked: `OQ-01` and `OQ-02` are both `- Blocking: no`, `- Status: resolved`, `- Owner: plan author`, reversible (`yes`), and backed by verified repository evidence (backlog `98kuc-mah15`, `agent_workflows/backlog.py::run_note`, `agent_workflows/status_set.py::match_selector`, `agent_workflows/cli.py` sibling `--dir` flags, and `agent_workflows/command_surface.py`). All four findings (`PR-001` through `PR-004`) have `Low` overall Remediation Risk and were fixed in place. Zero open or deferred findings remain, zero irreversible autonomous decisions were made, and zero human decisions are required.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | LOW | IN-SCOPE | Check P / R1 Factual Accuracy & Citations | `.aw/records/backlog/graduated/20261204-awnoteid6path-01-98kuc-mah15-specs-note-resolve-id6-selector.backlog.md:3`, `tests/test_artifact_id_lifecycle_readers.py:182,287`, plan `## Goal` (`L12`), `## Findings` row 4 (`L64`) | `## Goal` called graduated backlog item `98kuc-mah15` "open", `E-01`/`E-03` referred to canonical `id10` (`12com-duv52`) only as "10-character id6", and `## Findings` row 4 omitted the enclosing class `TestSpecsReaders` on `test_run_note_appends_to_companion_log_for_both_formats`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Goal` to "graduated backlog item `98kuc-mah15`", aligned `id10` vs. legacy 6-character `id6` wording across `## Goal`, `E-01`, `E-03`, and `## Proposed changes`, and qualified `TestSpecsReaders.test_run_note_appends_to_companion_log_for_both_formats` (recommendation strength: strong). |
| PR-002 | MEDIUM | IN-SCOPE | Check R3 / R4 Input Validation & Contract Parity | `agent_workflows/artifact_core.py::normalize_artifact_id_lookup:114-125`, `agent_workflows/selectors.py::resolve:1287`, `agent_workflows/status_set.py::match_selector:691-692`, plan `E-01` (`L20`), `## Proposed changes` item 1.1 (`L74-78`) | `## Proposed changes` item 1.1 trimmed the selector with `str(raw_target).strip()`, stripping `\n`/`\r` and non-ASCII whitespace before `selectors.resolve` and bypassing the space/tab-only trim contract (`strip(" \t")`) and newline refusal; `E-01` also summarized `path`/`selector` fallback differently from item 1.1. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01`, `## Proposed changes` item 1.1, flowchart node `B`, `E-03` scenario (f), `## Proposed changes` item 3.6, and `V-01` to trim only ASCII spaces and tabs (`strip(" \t")`), refuse empty/whitespace-only and `\n`/`\r`-bearing selectors at exit `2`, and align the fallback prose (recommendation strength: strong). |
| PR-003 | MEDIUM | IN-SCOPE | Check R4 Correctness & Fail-Closed Exit Contract | `agent_workflows/specs.py::run_note:1502-1505`, `agent_workflows/artifact_meta.py::file_id6:9784-9805`, `agent_workflows/command_surface.py:2045-2053`, plan `## Proposed changes` item 1.4 (`L97`), flowchart node `M` (`L113`) | `## Proposed changes` item 1.4 omitted the `id6` validity assignment before `_meta.file_id6(path, id6)` and left `_meta.file_id6` outside `try/except ValueError`, so an ID-less or unmigrated direct path matched by `MATCH_PATH` would raise an uncaught `ValueError` traceback instead of honoring `exit_contract=(0, 2)`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01`, `## Proposed changes` item 1.4, flowchart node `M`, `E-03` scenario (f), `## Proposed changes` item 3.6, and `V-01` to retain the `id6` validity guard and catch `ValueError` from `_meta.file_id6` with a stderr diagnostic and exit `2` (recommendation strength: strong). |
| PR-004 | LOW | UNDER-SCOPE | Check R4 Testing Coverage | `tests/test_specs_verbs.py::CheckSelectorResolutionTests.test_valid_spec_resolved_by_id10_compact_and_legacy_id6:770-781`, plan `E-01` (`L22`), `E-02` (`L27`), `E-03` (`L34`), `## Proposed changes` items 3.1-3.2 (`L137-142`) | `E-01` and `E-02` advertise bare stems and `selectors.resolve` accepts compact hyphen-less `id10` (`12COMDUV52`), but `E-03` scenarios (a) and (b) tested neither compact hyphen-less `id10` nor bare-stem selectors. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added compact hyphen-less `id10` (`12COMDUV52`) to `E-03` scenario (a) and bare filename stem to `E-03` scenario (b), plus matching updates in `## Proposed changes` items 3.1 and 3.2 (recommendation strength: strong). |

### Verdict

- Verdict: `APPROVE WITH REVISIONS APPLIED`
- Readiness: `GO - PENDING HUMAN APPROVAL`
- Review depth: `standard`
- Open questions: all resolved (2 resolved, 0 open, 0 blocking)
- Required next step: human approval (`aw ipd set approved 86yuv-bon73 --by-human`)
