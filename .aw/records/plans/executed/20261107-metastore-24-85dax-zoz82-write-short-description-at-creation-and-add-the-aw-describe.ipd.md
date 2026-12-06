---
id: 85dax-zoz82
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/85dax-zoz82.jsonl; use `aw show 85dax-zoz82`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Write short_description at creation and add the aw describe setter

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

Spec `45xew-rij49` 4.2 SHORT DESCRIPTION and AC-36 case 1 require every creating command to accept `--summary` and write it as `short_description`, and require a setter for an existing record. Measured: `aw ipd scaffold --help` and `aw prompts new --help` show no `--summary`, and no `aw describe` verb exists (`rg -n "\"describe\"" agent_workflows/cli.py agent_workflows/command_surface.py`: no match). This is a part of `22mik-mep48`, split 2026-11-07.

## Scope

FINISHING PART of the short-description work (`22mik-mep48` E-03 and E-04). Round-3 split 2026-11-09 per research `22weq-nix66`: `--summary` at creation now lives in `43mik-bep28` (Order 124, backlog, specs, releases), `47vex-vut46` (125, research, adopt) and `74nuq-siq95` (126, plan scaffold, prompts, `ipd_schema.META_RECOGNIZED`), and `aw describe` in `20jez-pep11` (136). This plan keeps the AC-36 case 1 cross-check (E-03): all seven creating commands and the setter, once, in one run. EXCLUDES: the `CHANGELOG.md` line (`22mik-mep48` E-14).

## Goal

After its four parts run, every creating command writes a short description at creation and `aw describe` sets or clears it; this plan proves the whole of AC-36 case 1 in one run.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: each E-item must address one concern and be executable in one focused pass; split when an E-item names multiple distinct deliverables or independent test-surfaces. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

No move item and no code edit: this plan has one read-only cross-check item (E-03), so the pin-first rule of the parent `22mik-mep48` does not apply here; the four parts (`43mik-bep28`, `47vex-vut46`, `74nuq-siq95`, `20jez-pep11`) carry their own pin-first steps and write every test this plan reads.

### Task group 1: AC-36 case 1 cross-check

- [x] E-03 Cross-check AC-36 case 1 across all four parts: run `python3 -m pytest -o addopts="" -v tests/test_writers_create_summary.py` once and build a table in Findings (F-05) with one row per creating command (`aw backlog new`, `aw specs new`, `aw releases new`, `aw research new`, `aw adopt`, `aw ipd scaffold`, `aw prompts new`) and one row for `aw describe`, each naming its stored-value test and its refusal tests by id. The refusal tests differ for `aw specs new` by design (`43mik-bep28` E-02): a 301-character `--summary` succeeds and stores no `short_description`, and the refusals are the 4301-character, newline and control-character values; every other creating command refuses a 301-character, newline and control-character value. A command with no stored-value test is a defect of the part that owns it (`43mik-bep28`, `47vex-vut46`, `74nuq-siq95`, `20jez-pep11`): stop and report it rather than editing here.
  - Depends on: none
  - Expected outcome: F-05 has eight rows, each naming PASSED test ids; no row is empty.
  - Execution state: performed

Add further leaves as `- [ ] E-NEW <action>` and run `aw ipd sync` to assign ids.

## Project conventions discovered (Step 0)

- The `artifact_meta` interface names come from Order 02 (`96jav-hug94`) and are used exactly: `artifact_meta.read(id6) -> State`, `history`, `query`, `resolve`, `read_at`, `append(id6, events, *, expect_seq)`, `create(...)`, `validate_new_events(type, events, *, records_root, migration_import=False)`, `repair`. Order 02's `append`/`create` are log-format and "switched on at the cutover"; Order 21 (`91hud-fer47`) adds the phase-B branch (`write_legacy`) that Order 13 removes.
- Atomic replacement is `artifact_core.atomic_write(path, text, *, prefix)`; the lock is `platform_lock.held`; UTC history days come from `artifact_core.utc_history_date` (spec `98nux-gon70` 4.4).
- Today's history-insertion rules differ (F-04): `status_set._prepend_workflow_history_entry` and `backlog.run_note` insert DIRECTLY under the heading; `specs._append_history` normalizes to exactly one blank line then the record; `plan_readiness._prepend_history_entry` keeps an existing blank line and inserts after it; `coverage_record.write` inserts directly under the heading.
- The newest-history reader is `attention_contract.newest_history_record` over `attention_contract.history_block`, which drops blank lines; so the blank-line difference changes no reader result.
- Descriptive refusals: `attention_contract.refuse_unsafe_descriptive` with `MAX_DESCRIPTIVE_LEN` 300 and `MAX_PROSE_DESCRIPTIVE_LEN` 4300; `specs._refuse_unsafe_descriptive(..., prose=True)` is the spec `--summary` path.
- Recognized plan bullets are `ipd_schema.META_RECOGNIZED`; an unrecognized bullet is lint error `IPD-M103` (`ipd_lint.C_META_UNKNOWN`). Backlog keeps unknown bullets in order (`backlog._render_item`, rendrop 96yiw-non64).
- The prompt mirror is the single `aw-prompt` comment (`prompts.render_metadata_comment`, `inject_metadata_id6`, `update_metadata_status`); nothing visible may precede the prompt body (spec `20260808-24koj-nax18-01-24koj-nax18-prompt-purity-lint` R1/P4).
- Finalize scope evidence is `evidence["scope_reconciliation"]` with `reasons` and `widened_paths` (`ipd_lifecycle._finalize_transaction`, `runner_shared.compute_scope_reconciliation`).
- Rollup retirement is `ipd_lifecycle.retire_orchestrator` -> `_finalize_transaction` with `evidence["transition"] == "orchestrator-rollup"`.
- The rename ledger is `record_history.record_rename`, written by `artifact_rename` and `plans_refs`; the sidecar is gitignored (`.aw/.gitignore` `records/history.jsonl`).
- Core tier: `pyproject.toml` marker `core`; modules set `pytestmark = pytest.mark.core`.
- Cite code by SYMBOL (`module.function`) or by a quoted content string, never by a line number alone (advisory `IPD-C801`).

## Findings

| Id | Evidence (measured 2026-11-07 at `ac76110f4`) | Finding |
|---|---|---|
| F-01 | `rg -n "\"--summary\"" agent_workflows/cli.py`: research new, research comparison, backlog new, specs new, releases new and adopt carry it; scaffold and prompts new do not | Two new options, five existing ones rewired. |
| F-02 | `rg -n "Short-Description" agent_workflows/ipd_schema.py`: no match; `agent_workflows/artifact_meta.py` already maps `Short-Description` to `short_description` | `ipd_schema.py` must be edited; `22mik-mep48` did not declare it in `- Scope-Paths:`, so `74nuq-siq95` declares it. |
| F-03 | Historical (pre-split; E-01 now lives in `43mik-bep28`, `47vex-vut46` and `74nuq-siq95`). Hidden units of E-01: 2 new CLI options, 7 command modules, `ipd_schema.META_RECOGNIZED`, `command_surface`, the legacy rendering in three forms (bullet, prompt comment key, research YAML key), 11 new test cases: about 24 units | At the limit, kept whole because the seven commands share one test module and one acceptance case (AC-36 case 1). |
| F-04 | Historical (pre-split; E-02 now lives in `20jez-pep11`). Hidden units of E-02: one new verb, `cli`, `command_surface`, `docs/cli-output-contract.md`, five transcript cases: about 9 units | Within the limit. |
| F-05 | Measured 2026-11-17 at `a70462ba4` via `python3 -m pytest -o addopts="" -v tests/test_writers_create_summary.py`: `82 passed in 27.42s`; all eight rows populated below | The AC-36 case 1 cross-check passes across all seven creating commands and `aw describe`. |

### F-05: AC-36 case 1 cross-check (`tests/test_writers_create_summary.py`, 82 passed)

| Command | Part | Stored-value / core behavior test ids (PASSED) | Refusal / boundary test ids (PASSED) |
|---|---|---|---|
| `aw backlog new` | `43mik-bep28` E-01 | `test_backlog_new_stores_short_description`, `test_backlog_new_check_all_agent_zero_diagnostics` | `test_backlog_new_refuses_301_char_summary`, `test_backlog_new_refuses_embedded_newline_summary`, `test_backlog_new_refuses_control_char_summary` |
| `aw specs new` | `43mik-bep28` E-02 | `test_specs_new_stores_short_description`, `test_specs_new_omitted_summary_omits_short_description`, `test_specs_new_301_char_summary_omits_short_description`, `test_specs_new_400_char_summary_omits_short_description`, `test_specs_new_check_all_agent_clean_for_short_description` | `test_specs_new_refuses_4301_char_summary`, `test_specs_new_refuses_embedded_newline_summary`, `test_specs_new_refuses_control_char_summary` |
| `aw releases new` | `43mik-bep28` E-03 | `test_releases_new_stores_short_description_and_preview_parity`, `test_releases_new_check_all_agent_clean_for_short_description` | `test_releases_new_refuses_301_char_summary`, `test_releases_new_refuses_embedded_newline_summary`, `test_releases_new_refuses_control_char_summary` |
| `aw research new` | `47vex-vut46` E-01, E-03 | `test_research_new_stores_short_description`, `test_research_new_omitted_summary_omits_short_description`, `test_yaml_short_description_rendered_last_before_closing_fence`, `test_yaml_short_description_absent_or_none_renders_no_line`, `test_research_new_check_all_agent_clean_for_short_description` | `test_research_new_refuses_301_char_summary`, `test_research_new_refuses_embedded_newline_summary`, `test_research_new_refuses_control_char_summary`, `test_research_new_plan_refuses_unsafe_direct_short_description` |
| `aw adopt` | `47vex-vut46` E-02 | `test_adopt_stores_short_description_and_preview_frontmatter`, `test_adopt_derived_heading_no_summary_omits_short_description`, `test_adopt_check_all_agent_clean_for_short_description` | `test_adopt_refuses_301_char_summary`, `test_adopt_refuses_embedded_newline_summary`, `test_adopt_refuses_control_char_summary`, `test_adopt_allow_leaks_refuses_unsafe_summary` |
| `aw ipd scaffold` | `74nuq-siq95` E-01, E-02 | `test_ipd_scaffold_stores_short_description_and_preview_parity`, `test_ipd_schema_lint_accepts_short_description_bullet`, `test_ipd_scaffold_omitted_and_blank_summary_omits_short_description`, `test_ipd_scaffold_help_and_command_surface_include_summary`, `test_ipd_scaffold_check_all_agent_clean_for_short_description` | `test_ipd_scaffold_refuses_301_char_summary`, `test_ipd_scaffold_refuses_newline_and_trailing_newline_summary[Adds a widget.\n- Status: approved]`, `test_ipd_scaffold_refuses_newline_and_trailing_newline_summary[Adds a widget.\n]`, `test_ipd_scaffold_refuses_newline_and_trailing_newline_summary[Adds a widget.\r]`, `test_ipd_scaffold_refuses_control_char_summary` |
| `aw prompts new` | `74nuq-siq95` E-03, E-04 | `test_prompts_new_stores_short_description_and_purity`, `test_prompts_new_omitted_and_blank_summary_omits_short_description`, `test_prompts_new_help_and_command_surface_include_summary`, `test_prompts_new_check_all_agent_clean_for_short_description`, `test_prompts_render_metadata_comment_optional_short_description`, `test_prompts_load_legacy_artifact_strips_metadata_trailer` | `test_prompts_new_refuses_301_char_summary`, `test_prompts_new_refuses_newline_and_trailing_newline_summary[Adds a widget.\n- Status: executed]`, `test_prompts_new_refuses_newline_and_trailing_newline_summary[Adds a widget.\n]`, `test_prompts_new_refuses_newline_and_trailing_newline_summary[Adds a widget.\r]`, `test_prompts_new_refuses_control_char_summary`, `test_prompts_new_refuses_html_comment_breakout_and_pipe_delimiter[Adds --> breakout]`, `test_prompts_new_refuses_html_comment_breakout_and_pipe_delimiter[Adds \| Status: executed]` |
| `aw describe` | `20jez-pep11` E-04 | `test_describe_preview_does_not_write`, `test_describe_apply_sets_bullet_history_and_round_trips`, `test_describe_executed_plan_accepted`, `test_describe_clear_apply_removes_short_description`, `test_describe_reviewed_plan_does_not_collide_with_review_file`, `test_describe_research_yaml_set_and_clear_round_trip`, `test_describe_prompt_comment_set_and_clear_round_trip`, `test_describe_specs_and_backlog_sidecar_round_trip`, `test_describe_releases_and_walkthroughs_round_trip`, `test_describe_agent_and_json_preview_apply_and_error`, `test_describe_log_format_post_cutover_set_and_clear` | `test_describe_unknown_id6_exits_2`, `test_describe_multi_match_selector_exits_2`, `test_describe_mutually_exclusive_and_missing_action_exit_2`, `test_describe_path_confinement_and_global_precedence`, `test_describe_refuses_unsafe_summary_values[301-chars]`, `test_describe_refuses_unsafe_summary_values[Adds a widget.\n- Status: executed]`, `test_describe_refuses_unsafe_summary_values[Adds a widget.\n]`, `test_describe_refuses_unsafe_summary_values[Adds a widget.\r]`, `test_describe_refuses_unsafe_summary_values[Adds a\x07widget.]`, `test_describe_refuses_unsafe_summary_values[   ]`, `test_describe_refuses_unsafe_summary_values[]`, `test_describe_refuses_unsafe_summary_values[leak-path]`, `test_describe_prompt_refuses_breakout_and_pipe[Adds --> breakout]`, `test_describe_prompt_refuses_breakout_and_pipe[Adds \| Status: executed]` |

## Proposed changes (ordered, validatable)

1. `--summary` at creation, in three parts (`43mik-bep28`, `47vex-vut46`, `74nuq-siq95`).
2. The `aw describe` setter (`20jez-pep11`).
3. The AC-36 case 1 cross-check (E-03).

## Deferred / out of scope (with reason)

- E-01 backlog, specs and releases subset (`aw backlog new`, `aw specs new` with the over-300 rule, `aw releases new`) and the creation of `tests/test_writers_create_summary.py`: Moved to 43mik-bep28 (round-3 split 2026-11-09 per research 22weq-nix66 guidance)
  - Carrier: 43mik-bep28
  - Carrier-Evidence: .aw/records/plans/executed/20261109-metastore-124-43mik-bep28-write-short-description-at-creation-for-backlog-specs-and-re.ipd.md
- E-01 research and adopt subset (`aw research new` with the `short-description:` YAML key, `aw adopt`): Moved to 47vex-vut46 (round-3 split 2026-11-09 per research 22weq-nix66 guidance)
  - Carrier: 47vex-vut46
  - Carrier-Evidence: .aw/records/plans/executed/20261109-metastore-125-47vex-vut46-write-short-description-at-creation-for-research-and-adopt.ipd.md
- E-01 scaffold and prompts subset (the two new `--summary` options in `cli` and `command_surface`, the `Short-Description` entry in `ipd_schema.META_RECOGNIZED`, the prompt comment key): Moved to 74nuq-siq95 (round-3 split 2026-11-09 per research 22weq-nix66 guidance)
  - Carrier: 74nuq-siq95
  - Carrier-Evidence: .aw/records/plans/executed/20261109-metastore-126-74nuq-siq95-add-summary-to-aw-ipd-scaffold-and-aw-prompts-new.ipd.md
- E-02 (`aw describe` with `docs/cli-output-contract.md`): Moved to 20jez-pep11 (round-3 split 2026-11-09 per research 22weq-nix66 guidance)
  - Carrier: 20jez-pep11
  - Carrier-Evidence: .aw/records/plans/executed/20261109-metastore-136-20jez-pep11-add-the-aw-describe-short-description-setter.ipd.md
- The final merge-independence test, the AC-21 obligations test, the raw-write audit (F-09), the `docs/cli-output-contract.md` reconciliation of the `--summary` options and the `CHANGELOG.md` line, and the full-suite gates of the writer move.
  - Carrier: 22mik-mep48
- The walkthrough-creating command `aw walkthrough new` (named in `22mik-mep48` Deferred), which lands with the documents that describe it.
  - Carrier: 85jeh-ziv46

## Scope check

- Over-scope: none.
- Under-scope: none. Every command of the original E-01 and the whole of E-02 lives in exactly one of the four parts. Plan size after the split: 1 E-item, no code path.

## Required tests / validation

No new module and no code edit; `tests/test_writers_create_summary.py` is created by `43mik-bep28` and extended by `47vex-vut46`, `74nuq-siq95` and `20jez-pep11`. Contributes to `45xew-rij49` AC-36 case 1 (`45mih-hop53` re-demonstrates the full criterion).

## Spec / documentation sync

None here. `20jez-pep11` adds the `aw describe` leaf to `docs/cli-output-contract.md`; `22mik-mep48` E-14 reconciles it with the two `--summary` options and adds the `CHANGELOG.md` line. No spec change: the parts implement `45xew-rij49` 4.2 SHORT DESCRIPTION as written.

## Open questions

### OQ-02: How does `short_description` appear on disk in phase B?

- Blocking: no
- Status: resolved
- Owner: none
- Resolution or deferral rationale: As a `- Short-Description:` bullet (a `Short-Description:` key inside a prompt's comment; a `short-description:` YAML key in research front matter), registered as a recognized field in `ipd_schema.META_RECOGNIZED` and proven unflagged for the other types by `aw check all --agent` (`47vex-vut46` E-01 and E-02; `74nuq-siq95` E-01 for `IPD-M103` on plans). Evidence: phase B has one on-disk format (C10a), the legacy loader reads bullets (96jav-hug94 E-11) so the value survives a cache rebuild, and an unregistered bullet is lint error `IPD-M103` on plans. The alternative (no on-disk form until the cutover) would make AC-36 case 1 untestable through `read()` after a cache deletion. The migration (71xug-hej68) maps the bullet to `short_description` with `description_source` absent (written by a command, not generated), and the census lists it. Recommendation strength: strong.
- Note: carried unchanged from `22mik-mep48` with its id, so the item text that cites it still resolves.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)—as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction—name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-03 validates E-03
  - Required evidence: paste the `python3 -m pytest -o addopts="" -v tests/test_writers_create_summary.py` output and the filled F-05 table: for each of the seven creating commands, its stored-value test id and its 301-character, newline and control-character refusal test ids, each PASSED (for `aw specs new`, instead its 301-character accepted-without-`short_description` test id and its 4301-character, newline and control-character refusal test ids, per `43mik-bep28` E-02); for `aw describe`, its preview, apply, executed-plan, clear and unknown-id6 test ids, each PASSED.
  - Observed evidence:
    All eight rows in Findings F-05 (`aw backlog new`, `aw specs new`, `aw releases new`, `aw research new`, `aw adopt`, `aw ipd scaffold`, `aw prompts new`, and `aw describe`) name PASSED test ids covering every required stored-value, refusal, preview, apply, executed-plan, clear, and unknown-id6 case (`82 passed in 27.42s`). Full runner output from `python3 -m pytest -o addopts="" -v tests/test_writers_create_summary.py`:

    ```text
    ============================= test session starts ==============================
    platform linux -- Python 3.14.6, pytest-8.2.2, pluggy-1.6.0 -- <venv>/bin/python3
    cachedir: .pytest_cache
    Using --randomly-seed=2970424009
    rootdir: <worktree>
    configfile: pyproject.toml
    plugins: anyio-4.14.1, randomly-4.1.0, cov-7.1.0, xdist-3.8.0
    collected 82 items

    tests/test_writers_create_summary.py::test_describe_log_format_post_cutover_set_and_clear PASSED [  1%]
    tests/test_writers_create_summary.py::test_describe_refuses_unsafe_summary_values[301-chars] PASSED [  2%]
    tests/test_writers_create_summary.py::test_ipd_schema_lint_accepts_short_description_bullet PASSED [  3%]
    tests/test_writers_create_summary.py::test_prompts_new_refuses_newline_and_trailing_newline_summary[Adds a widget.\r] PASSED [  4%]
    tests/test_writers_create_summary.py::test_adopt_refuses_301_char_summary PASSED [  6%]
    tests/test_writers_create_summary.py::test_yaml_short_description_rendered_last_before_closing_fence PASSED [  7%]
    tests/test_writers_create_summary.py::test_describe_multi_match_selector_exits_2 PASSED [  8%]
    tests/test_writers_create_summary.py::test_prompts_new_refuses_html_comment_breakout_and_pipe_delimiter[Adds | Status: executed] PASSED [  9%]
    tests/test_writers_create_summary.py::test_prompts_new_omitted_and_blank_summary_omits_short_description PASSED [ 10%]
    tests/test_writers_create_summary.py::test_adopt_refuses_embedded_newline_summary PASSED [ 12%]
    tests/test_writers_create_summary.py::test_adopt_allow_leaks_refuses_unsafe_summary PASSED [ 13%]
    tests/test_writers_create_summary.py::test_describe_executed_plan_accepted PASSED [ 14%]
    tests/test_writers_create_summary.py::test_ipd_scaffold_check_all_agent_clean_for_short_description PASSED [ 15%]
    tests/test_writers_create_summary.py::test_describe_refuses_unsafe_summary_values[Adds a\x07widget.] PASSED [ 17%]
    tests/test_writers_create_summary.py::test_specs_new_301_char_summary_omits_short_description PASSED [ 18%]
    tests/test_writers_create_summary.py::test_describe_apply_sets_bullet_history_and_round_trips PASSED [ 19%]
    tests/test_writers_create_summary.py::test_describe_refuses_unsafe_summary_values[Adds a widget.\n- Status: executed] PASSED [ 20%]
    tests/test_writers_create_summary.py::test_specs_new_refuses_4301_char_summary PASSED [ 21%]
    tests/test_writers_create_summary.py::test_adopt_refuses_control_char_summary PASSED [ 23%]
    tests/test_writers_create_summary.py::test_describe_unknown_id6_exits_2 PASSED [ 24%]
    tests/test_writers_create_summary.py::test_describe_preview_does_not_write PASSED [ 25%]
    tests/test_writers_create_summary.py::test_prompts_load_legacy_artifact_strips_metadata_trailer PASSED [ 26%]
    tests/test_writers_create_summary.py::test_describe_releases_and_walkthroughs_round_trip PASSED [ 28%]
    tests/test_writers_create_summary.py::test_adopt_check_all_agent_clean_for_short_description PASSED [ 29%]
    tests/test_writers_create_summary.py::test_prompts_render_metadata_comment_optional_short_description PASSED [ 30%]
    tests/test_writers_create_summary.py::test_ipd_scaffold_help_and_command_surface_include_summary PASSED [ 31%]
    tests/test_writers_create_summary.py::test_prompts_new_stores_short_description_and_purity PASSED [ 32%]
    tests/test_writers_create_summary.py::test_research_new_omitted_summary_omits_short_description PASSED [ 34%]
    tests/test_writers_create_summary.py::test_releases_new_refuses_control_char_summary PASSED [ 35%]
    tests/test_writers_create_summary.py::test_prompts_new_refuses_301_char_summary PASSED [ 36%]
    tests/test_writers_create_summary.py::test_prompts_new_help_and_command_surface_include_summary PASSED [ 37%]
    tests/test_writers_create_summary.py::test_ipd_scaffold_refuses_301_char_summary PASSED [ 39%]
    tests/test_writers_create_summary.py::test_describe_specs_and_backlog_sidecar_round_trip PASSED [ 40%]
    tests/test_writers_create_summary.py::test_ipd_scaffold_omitted_and_blank_summary_omits_short_description PASSED [ 41%]
    tests/test_writers_create_summary.py::test_prompts_new_refuses_html_comment_breakout_and_pipe_delimiter[Adds --> breakout] PASSED [ 42%]
    tests/test_writers_create_summary.py::test_describe_prompt_refuses_breakout_and_pipe[Adds | Status: executed] PASSED [ 43%]
    tests/test_writers_create_summary.py::test_research_new_plan_refuses_unsafe_direct_short_description PASSED [ 45%]
    tests/test_writers_create_summary.py::test_describe_agent_and_json_preview_apply_and_error PASSED [ 46%]
    tests/test_writers_create_summary.py::test_ipd_scaffold_refuses_control_char_summary PASSED [ 47%]
    tests/test_writers_create_summary.py::test_ipd_scaffold_refuses_newline_and_trailing_newline_summary[Adds a widget.\n] PASSED [ 48%]
    tests/test_writers_create_summary.py::test_specs_new_refuses_embedded_newline_summary PASSED [ 50%]
    tests/test_writers_create_summary.py::test_specs_new_refuses_control_char_summary PASSED [ 51%]
    tests/test_writers_create_summary.py::test_releases_new_stores_short_description_and_preview_parity PASSED [ 52%]
    tests/test_writers_create_summary.py::test_specs_new_400_char_summary_omits_short_description PASSED [ 53%]
    tests/test_writers_create_summary.py::test_describe_refuses_unsafe_summary_values[Adds a widget.\n] PASSED [ 54%]
    tests/test_writers_create_summary.py::test_backlog_new_check_all_agent_zero_diagnostics PASSED [ 56%]
    tests/test_writers_create_summary.py::test_describe_path_confinement_and_global_precedence PASSED [ 57%]
    tests/test_writers_create_summary.py::test_prompts_new_refuses_control_char_summary PASSED [ 58%]
    tests/test_writers_create_summary.py::test_describe_prompt_refuses_breakout_and_pipe[Adds --> breakout] PASSED [ 59%]
    tests/test_writers_create_summary.py::test_describe_prompt_comment_set_and_clear_round_trip PASSED [ 60%]
    tests/test_writers_create_summary.py::test_specs_new_stores_short_description PASSED [ 62%]
    tests/test_writers_create_summary.py::test_adopt_derived_heading_no_summary_omits_short_description PASSED [ 63%]
    tests/test_writers_create_summary.py::test_ipd_scaffold_refuses_newline_and_trailing_newline_summary[Adds a widget.\r] PASSED [ 64%]
    tests/test_writers_create_summary.py::test_yaml_short_description_absent_or_none_renders_no_line PASSED [ 65%]
    tests/test_writers_create_summary.py::test_describe_refuses_unsafe_summary_values[] PASSED [ 67%]
    tests/test_writers_create_summary.py::test_prompts_new_refuses_newline_and_trailing_newline_summary[Adds a widget.\n- Status: executed] PASSED [ 68%]
    tests/test_writers_create_summary.py::test_describe_refuses_unsafe_summary_values[Adds a widget.\r] PASSED [ 69%]
    tests/test_writers_create_summary.py::test_research_new_refuses_embedded_newline_summary PASSED [ 70%]
    tests/test_writers_create_summary.py::test_specs_new_check_all_agent_clean_for_short_description PASSED [ 71%]
    tests/test_writers_create_summary.py::test_ipd_scaffold_stores_short_description_and_preview_parity PASSED [ 73%]
    tests/test_writers_create_summary.py::test_specs_new_omitted_summary_omits_short_description PASSED [ 74%]
    tests/test_writers_create_summary.py::test_backlog_new_refuses_control_char_summary PASSED [ 75%]
    tests/test_writers_create_summary.py::test_describe_refuses_unsafe_summary_values[   ] PASSED [ 76%]
    tests/test_writers_create_summary.py::test_releases_new_refuses_301_char_summary PASSED [ 78%]
    tests/test_writers_create_summary.py::test_describe_mutually_exclusive_and_missing_action_exit_2 PASSED [ 79%]
    tests/test_writers_create_summary.py::test_describe_reviewed_plan_does_not_collide_with_review_file PASSED [ 80%]
    tests/test_writers_create_summary.py::test_backlog_new_refuses_embedded_newline_summary PASSED [ 81%]
    tests/test_writers_create_summary.py::test_research_new_refuses_control_char_summary PASSED [ 82%]
    tests/test_writers_create_summary.py::test_backlog_new_refuses_301_char_summary PASSED [ 84%]
    tests/test_writers_create_summary.py::test_research_new_stores_short_description PASSED [ 85%]
    tests/test_writers_create_summary.py::test_describe_refuses_unsafe_summary_values[leak-path] PASSED [ 86%]
    tests/test_writers_create_summary.py::test_describe_research_yaml_set_and_clear_round_trip PASSED [ 87%]
    tests/test_writers_create_summary.py::test_ipd_scaffold_refuses_newline_and_trailing_newline_summary[Adds a widget.\n- Status: approved] PASSED [ 89%]
    tests/test_writers_create_summary.py::test_prompts_new_check_all_agent_clean_for_short_description PASSED [ 90%]
    tests/test_writers_create_summary.py::test_adopt_stores_short_description_and_preview_frontmatter PASSED [ 91%]
    tests/test_writers_create_summary.py::test_research_new_refuses_301_char_summary PASSED [ 92%]
    tests/test_writers_create_summary.py::test_backlog_new_stores_short_description PASSED [ 93%]
    tests/test_writers_create_summary.py::test_releases_new_refuses_embedded_newline_summary PASSED [ 95%]
    tests/test_writers_create_summary.py::test_research_new_check_all_agent_clean_for_short_description PASSED [ 96%]
    tests/test_writers_create_summary.py::test_releases_new_check_all_agent_clean_for_short_description PASSED [ 97%]
    tests/test_writers_create_summary.py::test_prompts_new_refuses_newline_and_trailing_newline_summary[Adds a widget.\n] PASSED [ 98%]
    tests/test_writers_create_summary.py::test_describe_clear_apply_removes_short_description PASSED [100%]
    ============================== SLOW TESTS REPORT ===============================

    WARNING: 1 test(s) exceeded 2s and are not listed in tests/slow_allowlist.txt:
        2.57s  tests/test_writers_create_summary.py::test_describe_log_format_post_cutover_set_and_clear
    ============================= 82 passed in 27.42s ==============================
    ```
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) and after every plan in `- Item-Dependencies:` is executed.

Scope fence: the paths in `- Scope-Paths:` are a declaration; a needed file outside the fence is edited and then justified at finalize (`--scope-reason`), and a declared path left unmodified is acknowledged (`--scope-ack`).

Honesty rule: run the named modules and the bare core gate `python3 -m pytest`, and paste the ACTUAL summary lines; never claim a result you did not run.

Commits: commit only through `aw commit 85dax-zoz82 -- <paths>`; never `git add -A`, a bare `git add` or `git commit -a`; never push.

Lifecycle transition: the plan moves to `.aw/records/plans/executed/` only through `aw ipd finalize`, never a hand `git mv`, and only after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass` with pasted evidence. When `aw oc run` or `aw agy run` executes the plan, the runner performs the finalize; a hand executor runs `aw ipd finalize 85dax-zoz82` itself.
