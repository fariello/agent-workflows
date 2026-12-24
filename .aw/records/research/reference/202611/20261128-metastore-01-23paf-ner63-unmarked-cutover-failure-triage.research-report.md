---
id: 23paf-ner63
status: reference
---
<!-- aw-managed: metadata lives in .aw/records/meta/23paf-ner63.jsonl; use `aw show 23paf-ner63`; agents read .aw/AGENT_QUICKSTART.md -->
# Unmarked Cutover Failure-Class Triage and Follow-On Batch Manifest

> Write and proofread this report per `.aw/system/workflows/technical-writing/technical-writing.md`, including requirement 12 (diagrams).

## Summary

Module-by-module failure-class triage and batch manifest for unmarked make test-all failures on the post-96rag-wec18 switched tree

## Executive summary

This report records the complete failure-class triage of the unmarked test tier (`python3 -m pytest -m 'not core and not slow and not livecorpus' --tb=line`) on the post-`96rag-wec18` switched tree (`HEAD` `d5b5a0514`, docs-patch base tree `ed36b0d218604e2c09c57bae5f2382b03c6e53f4`, plus `.aw/system/cutover/metastore-code.cutover.patch`). Bare `python3 -m pytest --tb=line` passed with 0 failures (`2993 passed, 1 skipped, 11 warnings`). Across all 803 `tests/test_*.py` modules partitioned into 23 disjoint alphabetical chunks, the unmarked tier recorded `7219 passed, 1369 failed, 5 skipped` plus 1 infinite-recursion hang (`tests/test_review_rereview.py::TestReviewRereviewRunner::test_ac14_resume_inside_pass2`, timed out at 600 seconds), totaling **1,370 failing test nodes across 233 distinct modules**.

Every failing node is assigned to one of three mutually exclusive classes:

| Class | Definition | Failing nodes | Distinct modules | Disposition |
|---|---|---:|---:|---|
| (a) Live-repo refusal | Reads this repository's unmigrated schema-1 records (`REPO_ROOT` `MetadataSchemaError` or pending migration refusal on `REPO_ROOT`); allowed pre-cutover for `70pav-qiq66` F-03 | 9 | 8 (4 pure, 4 mixed with (b)) | Recorded for `70pav-qiq66` F-03; no conversion needed |
| (b) Mechanical test conversion | Writes `text_only=True` or literal legacy bullets/YAML to disk, tampers with mirror bytes instead of logs, collides on existing paths, or asserts pre-cutover inline bullets (plus 1 ambient `AW_INVOCATION_START_WALL` runner-env leak in `test_runner_resume_clears_stop.py`) | 1,342 | 225 (218 pure, 4 mixed with (a), 3 mixed with (c)) | Assigned to 10 bounded follow-on batches U01 through U10 (Orders 331 through 340) |
| (c) Verified production or cutover bug | Reproduces against minimal log-format fixtures or direct cutover parity checks | 19 | 7 (4 pure, 3 mixed with (b)) | Filed as 7 high-priority backlog items (`63did-nij88`, `58dex-gem28`, `61gof-wow91`, `49fun-kap86`, `98vub-ris91`, `59pey-fax52`, `51zuh-qip85`) plus pre-existing `57nor-yoh78`; assigned to Orders 329 (`80vax-jod12`) and 330 (`55div-hav77`) ahead of U01 through U10 |
| **Total** | **100% of failing unmarked nodes** | **1,370** | **233** | **All 12 follow-on plans wired ahead of `70pav-qiq66`** |

## Follow-on execution flow

```mermaid
flowchart TD
    G["328 99yem-pej42: Unmarked triage and plan authoring"] --> H1["329 80vax-jod12 (H1): Fix status_set, artifact_meta, runner_shared, check_engine (63did-nij88, 58dex-gem28, 61gof-wow91, 49fun-kap86, 57nor-yoh78)"]
    H1 --> H2["330 55div-hav77 (H2): Fix cli._run_check JSON Path, inbox README docs-patch sync, IPD templates (98vub-ris91, 59pey-fax52, 51zuh-qip85)"]
    H2 --> U01["331 48coz-jup57 (U01): 16 mods / 134 nodes"]
    U01 --> U02["332 63jiq-tiq16 (U02): 20 mods / 136 nodes"]
    U02 --> U03["333 44xiw-noh13 (U03): 25 mods / 110 nodes"]
    U03 --> U04["334 30dop-wot90 (U04): 23 mods / 145 nodes"]
    U04 --> U05["335 46zek-tiz93 (U05): 25 mods / 146 nodes"]
    U05 --> U06["336 53kub-wov61 (U06): 19 mods / 140 nodes"]
    U06 --> U07["337 74hep-xuw70 (U07): 25 mods / 127 nodes"]
    U07 --> U08["338 10hod-wij11 (U08): 25 mods / 154 nodes"]
    U08 --> U09["339 15xim-gim51 (U09): 22 mods / 141 nodes"]
    U09 --> U10["340 61ruf-bax31 (U10): 25 mods / 109 nodes"]
    U10 --> X["257 70pav-qiq66: Final exact-spelling, review-pilot, full refusal table F-03, code patch packaging"]
```

## Section 1: Class (a) live-repository schema-1 refusals (9 nodes across 8 modules)

These 9 unmarked test nodes read this repository's unmigrated schema-1 records (`REPO_ROOT`) and fail solely because the repository has not yet run `aw migrate metadata` (allowed pre-cutover refusal class for `70pav-qiq66` F-03):

| Module | Node ID | Live-repo refusal evidence |
|---|---|---|
| `tests/test_agent_record_guard.py` | `tests/test_agent_record_guard.py::HonestyBoundSubprocessTests::test_attention_json_with_home_path_refuses` | Runs `aw attention ~/nonexistent --json` in live `REPO_ROOT`; returns schema-1 `attention.scan_error` (`Repository metadata schema is 1`). |
| `tests/test_agent_surface_conformance.py` | `tests/test_agent_surface_conformance.py::test_mutation_exemption_registry_contract` | Runs `aw find backlog 45rag-fuf93` in live `REPO_ROOT`; raises `MetadataSchemaError`. |
| `tests/test_attention.py` | `tests/test_attention.py::NameGrammarAgreesWithTheNamingAuthorityTests::test_name_grammar_agrees_with_naming_authority` | Calls `attention.scan(REPO_ROOT)`; raises `MetadataSchemaError`. |
| `tests/test_attention_blind_spot.py` | `tests/test_attention_blind_spot.py::AttentionExemptionsAndNonRegressionsTests::test_live_repository_no_tree_drift` | Scans live `REPO_ROOT`; raises `MetadataSchemaError`. |
| `tests/test_family_root_agent_conformance.py` | `tests/test_family_root_agent_conformance.py::test_family_root_agent_conformance[migrate]` | Runs `aw migrate --agent` in live `REPO_ROOT`; exits 1 with `pending: true, status: refused` for `0001 metadata-v2` (exits 0 on main and after migration). |
| `tests/test_orchestrator_retirement.py` | `tests/test_orchestrator_retirement.py::MembershipReadsThePlansTree::test_membership_resolution_edge_cases_and_repo_corpus` | Calls `runner_shared.read_set_membership(REPO_ROOT, setid)`; raises `MetadataSchemaError`. |
| `tests/test_orchestrator_retirement.py` | `tests/test_orchestrator_retirement.py::TypedRefusalReasons::test_allowlist_and_outcome_distinctness_invariants` | Calls `runner_shared.read_set_membership(REPO_ROOT, 'lanectn')`; fails on unmigrated live `REPO_ROOT`. |
| `tests/test_research_unsafe_field.py` | `tests/test_research_unsafe_field.py::TestResearchUnsafeField::test_non_regression_live_research_tree_clean` | Scans live `REPO_ROOT` research tree; raises `MetadataSchemaError`. |
| `tests/test_term.py` | `tests/test_term.py::ColorDepthEndToEndLadderTests::test_end_to_end_ladder_observable_ansi_rendering` | Runs `aw find backlog --color` in live `REPO_ROOT`; exits 1 with `MetadataSchemaError`. |

## Section 2: Class (c) verified production and cutover defects (7 new backlogs + 1 pre-existing)

Every suspected class-(c) defect was reproduced against a minimal log-format probe or direct parity check in `.aw/state/99yem-pej42/scratch` before filing its backlog item. Orders 329 (`80vax-jod12`) and 330 (`55div-hav77`) own all fixes ahead of the mechanical test-conversion batches.

| Defect | Backlog ID | Owning Plan | Production Symbol(s) | Verified Minimal Reproduction |
|---|---|---|---|---|
| C1 | `63did-nij88` | `80vax-jod12` (Order 329) | `agent_workflows/status_set.py::_prepare_status_change`, `agent_workflows/artifact_meta.py::replay` | Same-status `aw ipd set approved sm0001 --priority high` on an approved log-format plan without `approval` raises `ValueError: set of approval outside transition to approved append`; backward `aw ipd set draft p00003 --message demoting` from `to-review` raises `ValueError: refuse unset of 'readiness' outside backward transition append` because `backward_to_draft_or_review` omits `to-review`. |
| C2 | `58dex-gem28` | `80vax-jod12` (Order 329) | `agent_workflows/runner_shared.py::run_review_sequence` | On valid 6-char log-format plan `rp0002`, an exception from `review_rereview.run_rereview_loop` during pass-2 recovery recurses indefinitely (`infinite recursion stopped at call 4`) because clearing `attempt['rereview']` on the new recovery attempt leaves the prior attempt's `rereview` intact in `item['attempts']`. Caused `test_review_rereview.py::test_ac14_resume_inside_pass2` to hang >600s. |
| C3 | `61gof-wow91` | `80vax-jod12` (Order 329) | `agent_workflows/check_engine.py::check_staged_illegal_backlog_transition` | Staging an illegal `done -> blocked` transition in `meta/item13.jsonl` (alone or with `.backlog.md`) returns `[]`: `git diff --cached` omits `.aw/records/meta`, and `_record_at` silently drops `artifact_meta.read_at(':0:')` results whose `kind == 'corrupt'` (`illegal-transition: ...`). |
| C4 | `49fun-kap86` | `80vax-jod12` (Order 329) | `agent_workflows/check_engine.py::_item_graduated_date`, `_spec_implementing_date` | Creating a graduated backlog item directly (`aw backlog new --status graduated --apply` or `RecordBuilder(repo).backlog(status='graduated')`) on a schema-2 repo with `cutover_dates.graduation_ready = '2026-10-06'` returns `_item_graduated_date=None` and `check_graduation_incomplete=[]` because `op == 'create'` status dates are ignored. |
| Pre-existing | `57nor-yoh78` | `80vax-jod12` (Order 329) | `agent_workflows/runner_shared.py::spec_edit_record`, `spec_edit_summary` | Filed during Order 325 (`70fod-bef11`): both functions call `declared_spec_paths(plan_path.read_text())` without `artifact_meta.State`, returning empty declared spec lists on post-cutover plans. |
| C5 | `98vub-ris91` | `55div-hav77` (Order 330) | `agent_workflows/cli.py::_run_check` | Running `cli.main(['check', 'all', '--json', '--dir', str(repo)])` on a schema-1 repo raises `TypeError: Object of type PosixPath is not JSON serializable` because the `except Exception:` fallback swallows `MetadataSchemaError` and stores raw `Path` `repo_root` in `CommandResult.data`. |
| C6 | `59pey-fax52` | `55div-hav77` (Order 330) | `.aw/inbox/README.md`, `.aw/system/workflows/templates/aw-inbox-README.md` (`.aw/system/cutover/metastore-docs.cutover.patch`) | `.aw/system/cutover/metastore-docs.cutover.patch` updates `.aw/system/workflows/templates/aw-inbox-README.md` (which `agent_workflows/engine.py::collect_scaffold_members` copies into installed repos) to post-cutover `id:`, `status:`, and metadata-log wording, but omits `.aw/inbox/README.md`; `tests/test_install_inbox_lane.py::test_fresh_install_inbox_lane` fails byte parity against `REPO_ROOT/.aw/inbox/README.md`. |
| C7 | `51zuh-qip85` | `55div-hav77` (Order 330) | `agent_workflows/ipd_authoring.py::build_skeleton`, `.aw/system/workflows/assess/templates/ipd.md`, `orchestrator-ipd.md` | `.aw/system/cutover/metastore-docs.cutover.patch` prepends YAML frontmatter (`---`) and a `> Manage plan metadata...` callout to both templates while `build_skeleton` emits body-only markdown starting with `# IPD:`, breaking all 4 tests in `tests/test_ipd_templates.py`. |

## Section 3: Follow-on execution chain (Orders 329 through 340)

All 12 follow-on child plans are authored at `- Status: to-review`, chained serially after `99yem-pej42` and ahead of `70pav-qiq66` (`Order 257`), and registered in orchestrator `49hok-bak49`:

| Order | Plan ID | Code | Scope | Modules | Failing nodes covered | Depends on |
|---:|---|---|---|---:|---:|---|
| 329 | `80vax-jod12` | H1 | Production log-format fixes (`63did-nij88`, `58dex-gem28`, `61gof-wow91`, `49fun-kap86`, `57nor-yoh78`) | 4 prod modules | 11 class-(c) nodes | `executed:99yem-pej42` |
| 330 | `55div-hav77` | H2 | CLI JSON check fallback, `.aw/inbox/README.md` docs-patch sync, IPD templates parity (`98vub-ris91`, `59pey-fax52`, `51zuh-qip85`) | 3 prod/doc areas | 8 class-(c) nodes | `executed:80vax-jod12` |
| 331 | `48coz-jup57` | U01 | Mechanical unmarked conversion: `tests/test_action_table_runner_parity.py` through `tests/test_backlog_already_complete.py` | 16 | 134 class-(b) | `executed:55div-hav77` |
| 332 | `63jiq-tiq16` | U02 | Mechanical unmarked conversion: `tests/test_backlog_close_evidence_plan_disposition.py` through `tests/test_check_engine_metadata_region.py` | 20 | 136 class-(b) | `executed:48coz-jup57` |
| 333 | `44xiw-noh13` | U03 | Mechanical unmarked conversion: `tests/test_check_engine_plan_date_filename.py` through `tests/test_explicit_dir_non_project.py` | 25 | 110 class-(b) | `executed:63jiq-tiq16` |
| 334 | `30dop-wot90` | U04 | Mechanical unmarked conversion: `tests/test_explicit_dir_subdir_resolution.py` through `tests/test_history_consumers_shared_reader.py` | 23 | 145 class-(b) | `executed:44xiw-noh13` |
| 335 | `46zek-tiz93` | U05 | Mechanical unmarked conversion: `tests/test_history_date_clock.py` through `tests/test_limit_reach_check_search.py` | 25 | 146 class-(b) | `executed:30dop-wot90` |
| 336 | `53kub-wov61` | U06 | Mechanical unmarked conversion: `tests/test_loaded_code.py` through `tests/test_orchestrator_shape_gate.py` | 19 | 140 class-(b) | `executed:46zek-tiz93` |
| 337 | `74hep-xuw70` | U07 | Mechanical unmarked conversion: `tests/test_orchestrator_status_gate.py` through `tests/test_readiness_absence_invariant.py` | 25 | 127 class-(b) | `executed:53kub-wov61` |
| 338 | `10hod-wij11` | U08 | Mechanical unmarked conversion: `tests/test_receipt_lane_record.py` through `tests/test_run_proposal_channel.py` | 25 | 154 class-(b) | `executed:74hep-xuw70` |
| 339 | `15xim-gim51` | U09 | Mechanical unmarked conversion: `tests/test_runner_active_conflict.py` through `tests/test_spec_production.py` | 22 | 141 class-(b) | `executed:10hod-wij11` |
| 340 | `61ruf-bax31` | U10 | Mechanical unmarked conversion: `tests/test_spec_review_attestation.py` through `tests/test_work_gate_severity.py` | 25 | 109 class-(b) | `executed:15xim-gim51` |

Notes on specific modules inside batches U01 through U10:

- `tests/test_plan_priority_required.py` (14 unmarked failures, Batch U07 `74hep-xuw70`): includes the 4 `24soc-jax42` F-29 exact-spelling rows referenced by `70pav-qiq66` E-03. Batch U07 converts the module under the shared conversion rules and cites spec `45xew-rij49` Sections 4.1 through 4.3 for any retired inline-bullet pins; `70pav-qiq66` E-03 then verifies every row passes.
- `tests/test_runner_resume_clears_stop.py` (3 failures in runner lane, Batch U09 `15xim-gim51`): fails solely because the outer driver exports `AW_INVOCATION_START_WALL` predating the test's 60-second backdated stop file (passes `13 passed in 3.16s` under clean env on both `main` and scratch). Batch U09 strips `AW_INVOCATION_START_WALL` inside `env_manual` so the test is hermetic inside managed runner lanes.
- `tests/test_subtest_row_verdicts.py` (5 failures, Batch U10 `61ruf-bax31`): drives `tests/test_executed_transition_gate_e2e.py`, which Batch U03 (`44xiw-noh13`) converts first; Batch U10 verifies all 5 subtest verdict tests pass after U03.

## Section 4: Complete 233-module triage table

| # | Module | Total | (a) | (b) | (c) | Class | Dominant error signature | Assigned batch / backlog |
|---:|---|---:|---:|---:|---:|---|---|---|
| 1 | `tests/test_action_table_runner_parity.py` | 4 | 0 | 4 | 0 | (b) | `unittest: AssertionError: DriverError not raised` | U01 `48coz-jup57` |
| 2 | `tests/test_agent_commit_identity.py` | 2 | 0 | 2 | 0 | (b) | `tests/test_agent_commit_identity.py:261: assert 2 == 0` | U01 `48coz-jup57` |
| 3 | `tests/test_agent_record_guard.py` | 1 | 1 | 0 | 0 | (a) | `unittest: AssertionError: None != 2` | `70pav-qiq66` F-03 (live-repo) |
| 4 | `tests/test_agent_surface_conformance.py` | 1 | 1 | 0 | 0 | (a) | `tests/test_agent_surface_conformance.py:213: AssertionError: Exemption for 'rename' cites '45rag-fuf93' which fa...` | `70pav-qiq66` F-03 (live-repo) |
| 5 | `tests/test_agy_runipd_cli.py` | 12 | 0 | 12 | 0 | (b) | `unittest: AssertionError: True is not false` | U01 `48coz-jup57` |
| 6 | `tests/test_agy_skip_permissions_default.py` | 2 | 0 | 2 | 0 | (b) | `agent_workflows/runner_shared.py:18689: agent_workflows.runner_shared.DriverError: No IPD plan found with i...` | U01 `48coz-jup57` |
| 7 | `tests/test_artifact_adopt.py` | 1 | 0 | 1 | 0 | (b) | `unittest: AssertionError: Lists differ: [FrontmatterError(field='created', message[646 chars]y'")] != []` | U01 `48coz-jup57` |
| 8 | `tests/test_artifact_group.py` | 7 | 0 | 7 | 0 | (b) | `unittest: AssertionError: 2 != 0` | U01 `48coz-jup57` |
| 9 | `tests/test_artifact_refs_rewrite.py` | 12 | 0 | 12 | 0 | (b) | `unittest: AssertionError: 2 != 0 : group failed with rc=2:` | U01 `48coz-jup57` |
| 10 | `tests/test_artifact_rename.py` | 1 | 0 | 1 | 0 | (b) | `tests/record_builder.py:1903: AssertionError: <tmp>: missing companion metadata log bk1234.jsonl while chec...` | U01 `48coz-jup57` |
| 11 | `tests/test_attempt_lane_facts.py` | 3 | 0 | 3 | 0 | (b) | `unittest: AssertionError: 'fail-begin' != 'executed'` | U01 `48coz-jup57` |
| 12 | `tests/test_attempt_model_identity.py` | 1 | 0 | 1 | 0 | (b) | `unittest: AssertionError: 'fail-begin' != 'fail-gate'` | U01 `48coz-jup57` |
| 13 | `tests/test_attention.py` | 49 | 1 | 48 | 0 | (a)+(b) | `unittest: AssertionError: 2 != 0` | U01 `48coz-jup57`; `70pav-qiq66` F-03 (live-repo nodes) |
| 14 | `tests/test_attention_blind_spot.py` | 6 | 1 | 5 | 0 | (a)+(b) | `agent_workflows/migrations/chain.py:332: agent_workflows.migrations.chain.MetadataSchemaError: Repository m...` | U01 `48coz-jup57`; `70pav-qiq66` F-03 (live-repo nodes) |
| 15 | `tests/test_attention_degraded_item.py` | 12 | 0 | 12 | 0 | (b) | `unittest: AssertionError: 2 != 1` | U01 `48coz-jup57` |
| 16 | `tests/test_attention_excluded_tree_selector.py` | 8 | 0 | 8 | 0 | (b) | `unittest: AssertionError: 2 != 0` | U01 `48coz-jup57` |
| 17 | `tests/test_attention_output_safety.py` | 3 | 0 | 3 | 0 | (b) | `unittest: AssertionError: 2 != 0` | U01 `48coz-jup57` |
| 18 | `tests/test_backlog_already_complete.py` | 13 | 0 | 13 | 0 | (b) | `agent_workflows/runner_shared.py:25995: agent_workflows.runner_shared.DriverError: [RUN-STRUCTURE-PREFLIGHT...` | U01 `48coz-jup57` |
| 19 | `tests/test_backlog_close_evidence_plan_disposition.py` | 25 | 0 | 25 | 0 | (b) | `agent_workflows/artifact_meta.py:6689: ValueError: artifact bk0001 has no metadata log (meta/bk0001.jsonl);...` | U02 `63jiq-tiq16` |
| 20 | `tests/test_backlog_close_host_label.py` | 3 | 0 | 3 | 0 | (b) | `tests/test_backlog_close_host_label.py:149: AssertionError: Close was not earned or failed: {'item': 'tst00...` | U02 `63jiq-tiq16` |
| 21 | `tests/test_backlog_descriptive_safety.py` | 1 | 0 | 1 | 0 | (b) | `unittest: AssertionError: None != 'legit'` | U02 `63jiq-tiq16` |
| 22 | `tests/test_backlog_duplicate_guard.py` | 1 | 0 | 1 | 0 | (b) | `unittest: AssertionError: '24sus-sad50' not found in {'94zoh-raj19', '83net-waz52', '93nam-yec71'}` | U02 `63jiq-tiq16` |
| 23 | `tests/test_backlog_gate_follows_status.py` | 18 | 0 | 18 | 0 | (b) | `agent_workflows/artifact_meta.py:6689: ValueError: artifact bk0007 has no metadata log (meta/bk0007.jsonl);...` | U02 `63jiq-tiq16` |
| 24 | `tests/test_backlog_history_dedup_parity.py` | 6 | 0 | 6 | 0 | (b) | `agent_workflows/artifact_meta.py:6689: ValueError: artifact bk0001 has no metadata log (meta/bk0001.jsonl);...` | U02 `63jiq-tiq16` |
| 25 | `tests/test_backlog_history_empty_rule.py` | 5 | 0 | 5 | 0 | (b) | `tests/test_backlog_history_empty_rule.py:49: AssertionError: assert ['backlog.history-empty'] == []` | U02 `63jiq-tiq16` |
| 26 | `tests/test_backlog_metadata_duplicate_and_gate_summary.py` | 5 | 0 | 5 | 0 | (b) | `unittest: AssertionError: 0 != 1` | U02 `63jiq-tiq16` |
| 27 | `tests/test_backlog_new_gate_vocabulary.py` | 3 | 0 | 3 | 0 | (b) | `agent_workflows/migrations/chain.py:332: agent_workflows.migrations.chain.MetadataSchemaError: Repository m...` | U02 `63jiq-tiq16` |
| 28 | `tests/test_backlog_positional_close_gate.py` | 23 | 0 | 23 | 0 | (b) | `unittest: AssertionError: 0 != 1` | U02 `63jiq-tiq16` |
| 29 | `tests/test_backlog_production.py` | 15 | 0 | 15 | 0 | (b) | `unittest: AssertionError: 'fail-gate' != 'executed'` | U02 `63jiq-tiq16` |
| 30 | `tests/test_backlog_set_adapter.py` | 6 | 0 | 6 | 0 | (b) | `agent_workflows/artifact_meta.py:6689: ValueError: artifact gt0001 has no metadata log (meta/gt0001.jsonl);...` | U02 `63jiq-tiq16` |
| 31 | `tests/test_backlog_transition_authority.py` | 8 | 0 | 8 | 0 | (b) | `agent_workflows/artifact_meta.py:6689: ValueError: artifact bk0001 has no metadata log (meta/bk0001.jsonl);...` | U02 `63jiq-tiq16` |
| 32 | `tests/test_backlog_transition_gate.py` | 5 | 0 | 5 | 0 | (b) | `agent_workflows/artifact_meta.py:6689: ValueError: artifact bk0001 has no metadata log (meta/bk0001.jsonl);...` | U02 `63jiq-tiq16` |
| 33 | `tests/test_budget_only_combined_red_e2e.py` | 3 | 0 | 3 | 0 | (b) | `unittest: AssertionError: 'fail-begin' != 'merge-retry'` | U02 `63jiq-tiq16` |
| 34 | `tests/test_carrier_finished_verification.py` | 3 | 0 | 3 | 0 | (b) | `unittest: AssertionError: 0 != 1` | U02 `63jiq-tiq16` |
| 35 | `tests/test_carrier_reverse_lookup.py` | 2 | 0 | 2 | 0 | (b) | `unittest: AssertionError: 1 != 0` | U02 `63jiq-tiq16` |
| 36 | `tests/test_carrier_ungated_rule.py` | 2 | 0 | 2 | 0 | (b) | `unittest: AssertionError: Lists differ: [Drift(location='<tmp> chars]fo')] != []` | U02 `63jiq-tiq16` |
| 37 | `tests/test_check_ci_local_parity.py` | 1 | 0 | 1 | 0 | (b) | `tests/test_check_ci_local_parity.py:172: AssertionError: Expected exit code 1, got 0` | U02 `63jiq-tiq16` |
| 38 | `tests/test_check_engine_metadata_region.py` | 1 | 0 | 1 | 0 | (b) | `tests/test_check_engine_metadata_region.py:100: AssertionError: assert None == 'real01'` | U02 `63jiq-tiq16` |
| 39 | `tests/test_check_engine_plan_date_filename.py` | 4 | 0 | 4 | 0 | (b) | `unittest: AssertionError: 0 != 1 : Expected check.plan-date-filename-mismatch for <tmp> got: []` | U03 `44xiw-noh13` |
| 40 | `tests/test_check_engine_release_gate.py` | 33 | 0 | 33 | 0 | (b) | `unittest: AssertionError: 'check.blocks-release-dangling' not found in []` | U03 `44xiw-noh13` |
| 41 | `tests/test_check_engine_status_meta.py` | 1 | 0 | 1 | 0 | (b) | `unittest: AssertionError: None != 'approved'` | U03 `44xiw-noh13` |
| 42 | `tests/test_check_finding_path_relativity.py` | 3 | 0 | 3 | 0 | (b) | `<python>:363: json.decoder.JSONDecodeError: Expecting value: line 1 column 1 (char 0)` | U03 `44xiw-noh13` |
| 43 | `tests/test_check_recovery_fidelity.py` | 2 | 0 | 2 | 0 | (b) | `unittest: AssertionError: 0 != 1` | U03 `44xiw-noh13` |
| 44 | `tests/test_check_severity_tally.py` | 3 | 0 | 0 | 3 | (c) | `<python>:182: TypeError: Object of type PosixPath is not JSON serializable` | `55div-hav77` (`98vub-ris91`) |
| 45 | `tests/test_cli_find.py` | 2 | 0 | 2 | 0 | (b) | `agent_workflows/migrations/chain.py:332: agent_workflows.migrations.chain.MetadataSchemaError: Repository m...` | U03 `44xiw-noh13` |
| 46 | `tests/test_cli_show.py` | 2 | 0 | 2 | 0 | (b) | `unittest: AssertionError: 2 != 0` | U03 `44xiw-noh13` |
| 47 | `tests/test_commit_scope_reason.py` | 2 | 0 | 2 | 0 | (b) | `unittest: AssertionError: 'out-of-scope agent_workflows/render.py: needed for specialized rendering output'...` | U03 `44xiw-noh13` |
| 48 | `tests/test_companion_doctor_and_carriers.py` | 1 | 0 | 1 | 0 | (b) | `agent_workflows/migrations/chain.py:332: agent_workflows.migrations.chain.MetadataSchemaError: Repository m...` | U03 `44xiw-noh13` |
| 49 | `tests/test_companion_ipd_lifecycle.py` | 7 | 0 | 7 | 0 | (b) | `tests/test_companion_ipd_lifecycle.py:713: AssertionError: error: --path must be under the records root (<t...` | U03 `44xiw-noh13` |
| 50 | `tests/test_companion_runner_integration.py` | 7 | 0 | 7 | 0 | (b) | `unittest: AssertionError: False is not true : plan '.aw/records/plans/pending/20261121-cmpset-01-car001-tar...` | U03 `44xiw-noh13` |
| 51 | `tests/test_completion.py` | 2 | 0 | 2 | 0 | (b) | `unittest: AssertionError: Lists differ: ["  a plan id6 in a plan target slot (toke[1418 chars]d6s"] != []` | U03 `44xiw-noh13` |
| 52 | `tests/test_coverage_not_written.py` | 4 | 0 | 4 | 0 | (b) | `unittest: AssertionError: '- Coverage: pass' not found in '---\nid: orc001\nstatus: to-review\n---\n<!-- aw...` | U03 `44xiw-noh13` |
| 53 | `tests/test_coverage_record.py` | 6 | 0 | 6 | 0 | (b) | `unittest: AssertionError: 2 != 0 : plan <tmp> has no valid 6-char '- Id:' handle; cannot bind a receipt. Ad...` | U03 `44xiw-noh13` |
| 54 | `tests/test_ctrlc_worktree_cleanup_ux.py` | 1 | 0 | 1 | 0 | (b) | `unittest: AssertionError: '42sam-nux14' != 'Currently interrupted worktree'` | U03 `44xiw-noh13` |
| 55 | `tests/test_date_reader_clock_parity.py` | 2 | 0 | 2 | 0 | (b) | `tests/test_date_reader_clock_parity.py:48: RuntimeError: Child process failed under TZ=XXX-24 (exit 1):` | U03 `44xiw-noh13` |
| 56 | `tests/test_decision_ref_resolution.py` | 3 | 0 | 3 | 0 | (b) | `unittest: AssertionError: 0 != 1` | U03 `44xiw-noh13` |
| 57 | `tests/test_descriptive_length_classes.py` | 2 | 0 | 2 | 0 | (b) | `unittest: AssertionError: 2 != 1` | U03 `44xiw-noh13` |
| 58 | `tests/test_doctor.py` | 1 | 0 | 1 | 0 | (b) | `unittest: AssertionError: Lists differ: [Drift(location='<artifacts>', rule='docto[453 chars]='')] != []` | U03 `44xiw-noh13` |
| 59 | `tests/test_drift_detail_escaping.py` | 13 | 0 | 13 | 0 | (b) | `unittest: AssertionError: 'incomplete metadata record b10001' != "backlog status 'we\\\\ird'"` | U03 `44xiw-noh13` |
| 60 | `tests/test_drift_rule_registration.py` | 1 | 0 | 1 | 0 | (b) | `agent_workflows/migrations/chain.py:332: agent_workflows.migrations.chain.MetadataSchemaError: Repository m...` | U03 `44xiw-noh13` |
| 61 | `tests/test_empty_result_convention_doc.py` | 3 | 0 | 3 | 0 | (b) | `unittest: AssertionError: 'findings' != 'clean'` | U03 `44xiw-noh13` |
| 62 | `tests/test_executed_transition_gate.py` | 2 | 0 | 2 | 0 | (b) | `agent_workflows/migrations/chain.py:332: agent_workflows.migrations.chain.MetadataSchemaError: Repository m...` | U03 `44xiw-noh13` |
| 63 | `tests/test_executed_transition_gate_e2e.py` | 5 | 0 | 5 | 0 | (b) | `agent_workflows/artifact_meta.py:6899: FileExistsError: refusing to overwrite existing path: <tmp>` | U03 `44xiw-noh13` |
| 64 | `tests/test_explicit_dir_non_project.py` | 1 | 0 | 1 | 0 | (b) | `unittest: AssertionError: 1 != 0` | U03 `44xiw-noh13` |
| 65 | `tests/test_explicit_dir_subdir_resolution.py` | 1 | 0 | 1 | 0 | (b) | `unittest: AssertionError: 1 != 0` | U04 `30dop-wot90` |
| 66 | `tests/test_family_root_agent_conformance.py` | 1 | 1 | 0 | 0 | (a) | `tests/test_family_root_agent_conformance.py:189: AssertionError: Non-zero exit record for 'migrate' must ha...` | `70pav-qiq66` F-03 (live-repo) |
| 67 | `tests/test_finalize_disregarded_record.py` | 3 | 0 | 3 | 0 | (b) | `unittest: AssertionError: 'other.py' not found in "---\nid: abc123\nstatus: executed\n---\n<!-- aw-managed:...` | U04 `30dop-wot90` |
| 68 | `tests/test_finalize_empty_declared_scope.py` | 3 | 0 | 3 | 0 | (b) | `unittest: AssertionError: 'no declared Scope-Paths were modified' not found in "---\nid: abc123\nstatus: ex...` | U04 `30dop-wot90` |
| 69 | `tests/test_finalize_refusal_findings.py` | 2 | 0 | 2 | 0 | (b) | `unittest: AssertionError: "Set 'set002': selector 'set002' resolved[131 chars]Set)" != 'retirement transiti...` | U04 `30dop-wot90` |
| 70 | `tests/test_finalize_sendback.py` | 9 | 0 | 9 | 0 | (b) | `agent_workflows/migrations/chain.py:332: agent_workflows.migrations.chain.MetadataSchemaError: Repository m...` | U04 `30dop-wot90` |
| 71 | `tests/test_find_agent_stream.py` | 2 | 0 | 2 | 0 | (b) | `unittest: AssertionError: '.aw/records/plans/executed/20260927-setbeta-01-pln003-plan-[152 chars]md\n' != '...` | U04 `30dop-wot90` |
| 72 | `tests/test_find_filters.py` | 19 | 0 | 19 | 0 | (b) | `agent_workflows/migrations/chain.py:332: agent_workflows.migrations.chain.MetadataSchemaError: Repository m...` | U04 `30dop-wot90` |
| 73 | `tests/test_find_human_limit.py` | 5 | 0 | 5 | 0 | (b) | `unittest: AssertionError: Lists differ: ['✓  executed      pln003  -               [182 chars].md'] != ['◕ ...` | U04 `30dop-wot90` |
| 74 | `tests/test_find_prompts_lane_status.py` | 8 | 0 | 8 | 0 | (b) | `agent_workflows/migrations/chain.py:332: agent_workflows.migrations.chain.MetadataSchemaError: Repository m...` | U04 `30dop-wot90` |
| 75 | `tests/test_find_single_read.py` | 6 | 0 | 6 | 0 | (b) | `agent_workflows/migrations/chain.py:332: agent_workflows.migrations.chain.MetadataSchemaError: Repository m...` | U04 `30dop-wot90` |
| 76 | `tests/test_fix_it_global_caps.py` | 6 | 0 | 6 | 0 | (b) | `unittest: AssertionError: 'fail-begin' != 'fail-merge'` | U04 `30dop-wot90` |
| 77 | `tests/test_fixfirst_end_to_end.py` | 1 | 0 | 1 | 0 | (b) | `agent_workflows/migrations/chain.py:332: agent_workflows.migrations.chain.MetadataSchemaError: Repository m...` | U04 `30dop-wot90` |
| 78 | `tests/test_freeze_time_refusal.py` | 9 | 0 | 9 | 0 | (b) | `unittest: AssertionError: 'ipd \x1b[1;33mclr001\x1b[0m' not found in "No IPD plan found with id6 'clr001' u...` | U04 `30dop-wot90` |
| 79 | `tests/test_gate_drop_audit.py` | 8 | 0 | 8 | 0 | (b) | `unittest: AssertionError: 0 != 1` | U04 `30dop-wot90` |
| 80 | `tests/test_gate_pair_validation_parity.py` | 11 | 0 | 11 | 0 | (b) | `agent_workflows/artifact_meta.py:6689: ValueError: artifact sp0020 has no metadata log (meta/sp0020.jsonl);...` | U04 `30dop-wot90` |
| 81 | `tests/test_gate_ref_resolution.py` | 5 | 0 | 5 | 0 | (b) | `unittest: AssertionError: 0 != 1` | U04 `30dop-wot90` |
| 82 | `tests/test_generic_color_depth.py` | 1 | 0 | 1 | 0 | (b) | `unittest: AssertionError: 1 != 0 : Command ['index', 'plans', '--color'] failed at pin none: stderr=`aw ind...` | U04 `30dop-wot90` |
| 83 | `tests/test_graduated_closable_warning.py` | 4 | 0 | 4 | 0 | (b) | `unittest: AssertionError: 0 != 1` | U04 `30dop-wot90` |
| 84 | `tests/test_graduation_forward_links.py` | 7 | 0 | 7 | 0 | (b) | `unittest: AssertionError: Tuples differ: () != ('fwdset',)` | U04 `30dop-wot90` |
| 85 | `tests/test_group_verb_policy.py` | 29 | 0 | 29 | 0 | (b) | `tests/test_group_verb_policy.py:511: AssertionError: Command failed: error: artifact abc123 has no metadata...` | U04 `30dop-wot90` |
| 86 | `tests/test_handoff_ready_gate.py` | 4 | 0 | 1 | 3 | (b)+(c) | `unittest: AssertionError: False is not true : Expected bkpost reported in []` | `80vax-jod12` (`49fun-kap86`); U04 `30dop-wot90` |
| 87 | `tests/test_history_block_bounding.py` | 3 | 0 | 3 | 0 | (b) | `agent_workflows/artifact_meta.py:6689: ValueError: artifact bk0001 has no metadata log (meta/bk0001.jsonl);...` | U04 `30dop-wot90` |
| 88 | `tests/test_history_consumers_shared_reader.py` | 2 | 0 | 2 | 0 | (b) | `unittest: AssertionError: None != 'negative'` | U04 `30dop-wot90` |
| 89 | `tests/test_history_date_clock.py` | 5 | 0 | 5 | 0 | (b) | `unittest: AssertionError: [] is not true : No created line found in:` | U05 `46zek-tiz93` |
| 90 | `tests/test_history_date_clock_parity.py` | 3 | 0 | 3 | 0 | (b) | `unittest: AssertionError: 1 != 0` | U05 `46zek-tiz93` |
| 91 | `tests/test_history_date_clock_residual.py` | 2 | 0 | 2 | 0 | (b) | `tests/test_history_date_clock_residual.py:148: AssertionError: Coverage-Checked line not found in:` | U05 `46zek-tiz93` |
| 92 | `tests/test_history_date_clock_sidecar.py` | 1 | 0 | 1 | 0 | (b) | `unittest: AssertionError: 1 != 0 : aw backlog set failed: stderr=Traceback (most recent call last):` | U05 `46zek-tiz93` |
| 93 | `tests/test_history_label_parity.py` | 5 | 0 | 5 | 0 | (b) | `unittest: AssertionError: 1 != 0` | U05 `46zek-tiz93` |
| 94 | `tests/test_history_order.py` | 2 | 0 | 2 | 0 | (b) | `unittest: AssertionError: Items in the second set but not the first:` | U05 `46zek-tiz93` |
| 95 | `tests/test_history_provenance.py` | 3 | 0 | 3 | 0 | (b) | `unittest: AssertionError: 0 != 3` | U05 `46zek-tiz93` |
| 96 | `tests/test_history_write_order.py` | 8 | 0 | 8 | 0 | (b) | `agent_workflows/artifact_meta.py:6689: ValueError: artifact bk0002 has no metadata log (meta/bk0002.jsonl);...` | U05 `46zek-tiz93` |
| 97 | `tests/test_hook_and_suite_fix_it.py` | 6 | 0 | 6 | 0 | (b) | `unittest: AssertionError: 'fail-begin' != 'queued'` | U05 `46zek-tiz93` |
| 98 | `tests/test_hostcapgate_descriptor_freeze.py` | 1 | 0 | 1 | 0 | (b) | `agent_workflows/runner_shared.py:17655: agent_workflows.runner_shared.DriverError: No manifest entry found ...` | U05 `46zek-tiz93` |
| 99 | `tests/test_hostdedup_third_host.py` | 2 | 0 | 2 | 0 | (b) | `agent_workflows/runner_shared.py:18689: agent_workflows.runner_shared.DriverError: No IPD plan found with i...` | U05 `46zek-tiz93` |
| 100 | `tests/test_identity_rename_hint.py` | 4 | 0 | 4 | 0 | (b) | `agent_workflows/migrations/chain.py:332: agent_workflows.migrations.chain.MetadataSchemaError: Repository m...` | U05 `46zek-tiz93` |
| 101 | `tests/test_implementing_spec_replan.py` | 1 | 0 | 1 | 0 | (b) | `unittest: AssertionError: 'note (aw specs): stage planned by run run-oc-succ:' not found in '---\nid: spc00...` | U05 `46zek-tiz93` |
| 102 | `tests/test_index_check_agent_records.py` | 13 | 0 | 13 | 0 | (b) | `unittest: AssertionError: 1 != 0` | U05 `46zek-tiz93` |
| 103 | `tests/test_index_write_agent_records.py` | 5 | 0 | 5 | 0 | (b) | `unittest: AssertionError: 1 != 0 :` | U05 `46zek-tiz93` |
| 104 | `tests/test_install_inbox_lane.py` | 1 | 0 | 0 | 1 | (c) | `tests/test_install_inbox_lane.py:40: assert b"# The inbox...d commands.\n" == b"# The inbox...d commands.\n"` | `55div-hav77` (`59pey-fax52`) |
| 105 | `tests/test_installer_scaffold_preview_parity.py` | 1 | 0 | 1 | 0 | (b) | `tests/test_installer_scaffold_preview_parity.py:259: AssertionError: assert '.aw/config/project.json' not i...` | U05 `46zek-tiz93` |
| 106 | `tests/test_ipd_authoring.py` | 19 | 0 | 19 | 0 | (b) | `unittest: AssertionError: 2 != 0 : error: --path must be under the records root (.aw/records); got <tmp>` | U05 `46zek-tiz93` |
| 107 | `tests/test_ipd_lifecycle_backward_edges.py` | 3 | 0 | 3 | 0 | (b) | `agent_workflows/artifact_meta.py:6689: ValueError: artifact wk0001 has no metadata log (meta/wk0001.jsonl);...` | U05 `46zek-tiz93` |
| 108 | `tests/test_ipd_set_plan.py` | 18 | 0 | 18 | 0 | (b) | `agent_workflows/ipd_set_plan.py:536: agent_workflows.ipd_set_plan.SetPlanError: no plans found for Set 's'` | U05 `46zek-tiz93` |
| 109 | `tests/test_ipd_templates.py` | 4 | 0 | 0 | 4 | (c) | `unittest: AssertionError: 'error' != 'conforming'` | `55div-hav77` (`51zuh-qip85`) |
| 110 | `tests/test_ipdrunner_runagy_shim.py` | 1 | 0 | 1 | 0 | (b) | `unittest: AssertionError: None != 2` | U05 `46zek-tiz93` |
| 111 | `tests/test_layout_inventory.py` | 1 | 0 | 1 | 0 | (b) | `agent_workflows/migrations/chain.py:332: agent_workflows.migrations.chain.MetadataSchemaError: Repository m...` | U05 `46zek-tiz93` |
| 112 | `tests/test_legacy_finalize.py` | 15 | 0 | 15 | 0 | (b) | `agent_workflows/migrations/chain.py:332: agent_workflows.migrations.chain.MetadataSchemaError: Repository m...` | U05 `46zek-tiz93` |
| 113 | `tests/test_lifecycle_gate_coverage.py` | 3 | 0 | 3 | 0 | (b) | `unittest: AssertionError: 0 != 1` | U05 `46zek-tiz93` |
| 114 | `tests/test_lifecycle_holder_gate.py` | 12 | 0 | 12 | 0 | (b) | `unittest: AssertionError: 2 != 0 : Expected 0 with matching run-id. Output:` | U05 `46zek-tiz93` |
| 115 | `tests/test_limit_reach_check_search.py` | 12 | 0 | 12 | 0 | (b) | `unittest: AssertionError: 0 != 5` | U05 `46zek-tiz93` |
| 116 | `tests/test_loaded_code.py` | 1 | 0 | 1 | 0 | (b) | `agent_workflows/runner_shared.py:17655: agent_workflows.runner_shared.DriverError: No manifest entry found ...` | U06 `53kub-wov61` |
| 117 | `tests/test_merge_conflict_sendback.py` | 5 | 0 | 5 | 0 | (b) | `unittest: AssertionError: 'fail-begin' != 'executed'` | U06 `53kub-wov61` |
| 118 | `tests/test_merge_gate_spec_anchors.py` | 6 | 0 | 6 | 0 | (b) | `unittest: AssertionError: 0 != 1 : Expected exactly 1 fix-it turn` | U06 `53kub-wov61` |
| 119 | `tests/test_model_vocab.py` | 2 | 0 | 2 | 0 | (b) | `agent_workflows/migrations/chain.py:332: agent_workflows.migrations.chain.MetadataSchemaError: Repository m...` | U06 `53kub-wov61` |
| 120 | `tests/test_mutation_result_facts.py` | 7 | 0 | 7 | 0 | (b) | `tests/test_mutation_result_facts.py:130: AssertionError: assert 2 == 0` | U06 `53kub-wov61` |
| 121 | `tests/test_nv_backend_args_climb.py` | 4 | 0 | 4 | 0 | (b) | `<python>:578: subprocess.CalledProcessError: Command '['<python>', '-m', 'agent_workflows', 'index', 'plans...` | U06 `53kub-wov61` |
| 122 | `tests/test_oc_runipd.py` | 45 | 0 | 45 | 0 | (b) | `tests/record_builder.py:1903: AssertionError: <tmp>: missing companion metadata log appr01.jsonl while chec...` | U06 `53kub-wov61` |
| 123 | `tests/test_orchestrator_child_retired.py` | 2 | 0 | 2 | 0 | (b) | `unittest: AssertionError: 'child chd001 retired not-executed' not found in '---\nid: orc001\nstatus: to-rev...` | U06 `53kub-wov61` |
| 124 | `tests/test_orchestrator_kind_derivation.py` | 4 | 0 | 4 | 0 | (b) | `tests/test_orchestrator_kind_derivation.py:239: KeyError: 'orcrec'` | U06 `53kub-wov61` |
| 125 | `tests/test_orchestrator_not_approved_reason.py` | 7 | 0 | 7 | 0 | (b) | `unittest: AssertionError: 'no-orchestrator' != 'children-not-approved'` | U06 `53kub-wov61` |
| 126 | `tests/test_orchestrator_probe_quotes.py` | 4 | 0 | 4 | 0 | (b) | `unittest: AssertionError: 'init' != 'coverage(oc): record the coverage answer for fix001'` | U06 `53kub-wov61` |
| 127 | `tests/test_orchestrator_probe_scope.py` | 1 | 0 | 1 | 0 | (b) | `agent_workflows/migrations/chain.py:332: agent_workflows.migrations.chain.MetadataSchemaError: Repository m...` | U06 `53kub-wov61` |
| 128 | `tests/test_orchestrator_readiness.py` | 3 | 0 | 3 | 0 | (b) | `unittest: AssertionError: '- Coverage: pass' not found in '---\nid: orc001\nstatus: to-review\n---\n<!-- aw...` | U06 `53kub-wov61` |
| 129 | `tests/test_orchestrator_refusal_reason_translation.py` | 2 | 0 | 2 | 0 | (b) | `unittest: AssertionError: 'no-orchestrator' != 'no-children'` | U06 `53kub-wov61` |
| 130 | `tests/test_orchestrator_retire_closes_backlog.py` | 2 | 0 | 2 | 0 | (b) | `unittest: AssertionError: 'terminate' != 'retire'` | U06 `53kub-wov61` |
| 131 | `tests/test_orchestrator_retirement.py` | 36 | 2 | 34 | 0 | (a)+(b) | `unittest: AssertionError: 'no-orchestrator' != 'children-not-in-this-run'` | U06 `53kub-wov61`; `70pav-qiq66` F-03 (live-repo nodes) |
| 132 | `tests/test_orchestrator_row_grammar_source.py` | 3 | 0 | 3 | 0 | (b) | `tests/test_orchestrator_row_grammar_source.py:44: AssertionError: assert 0 == 1` | U06 `53kub-wov61` |
| 133 | `tests/test_orchestrator_shape_composed.py` | 3 | 0 | 3 | 0 | (b) | `unittest: AssertionError: True is not false : Expected 5e4sb6_E01 to be non-conforming` | U06 `53kub-wov61` |
| 134 | `tests/test_orchestrator_shape_gate.py` | 5 | 0 | 5 | 0 | (b) | `unittest: AssertionError: 'IPD-S407' not found in "No IPD plan found with id6 'bad001' under .aw/records/pl...` | U06 `53kub-wov61` |
| 135 | `tests/test_orchestrator_status_gate.py` | 7 | 0 | 7 | 0 | (b) | `unittest: AssertionError: 1 != 0` | U07 `74hep-xuw70` |
| 136 | `tests/test_partition_set_cohesion.py` | 3 | 0 | 3 | 0 | (b) | `tests/test_partition_set_cohesion.py:636: AssertionError: assert 'bkl001' in ''` | U07 `74hep-xuw70` |
| 137 | `tests/test_plan_priority_required.py` | 14 | 0 | 14 | 0 | (b) | `unittest: AssertionError: 1 != 0 : FAIL     Validation error on 20260924-testset-01-tst001-test.ipd.md: ref...` | U07 `74hep-xuw70` |
| 138 | `tests/test_plan_readiness_recheck.py` | 8 | 0 | 8 | 0 | (b) | `unittest: AssertionError: 0 != 1 : []` | U07 `74hep-xuw70` |
| 139 | `tests/test_plan_transition_gate.py` | 5 | 0 | 3 | 2 | (b)+(c) | `agent_workflows/artifact_meta.py:1673: ValueError: refuse unset of 'readiness' outside backward transition ...` | `80vax-jod12` (`63did-nij88`); U07 `74hep-xuw70` |
| 140 | `tests/test_plans_archive.py` | 2 | 0 | 2 | 0 | (b) | `unittest: AssertionError: True is not false` | U07 `74hep-xuw70` |
| 141 | `tests/test_plans_archive_selectors.py` | 1 | 0 | 1 | 0 | (b) | `tests/test_plans_archive_selectors.py:164: assert 2 == 0` | U07 `74hep-xuw70` |
| 142 | `tests/test_plans_group_order_preservation.py` | 2 | 0 | 2 | 0 | (b) | `tests/test_plans_group_order_preservation.py:191: AssertionError: ---` | U07 `74hep-xuw70` |
| 143 | `tests/test_plans_order_grammar.py` | 2 | 0 | 2 | 0 | (b) | `tests/test_plans_order_grammar.py:479: AssertionError: assert 0 == 2` | U07 `74hep-xuw70` |
| 144 | `tests/test_plans_rename_selectors.py` | 7 | 0 | 7 | 0 | (b) | `tests/test_plans_rename_selectors.py:198: AssertionError: Expected rc=0, got rc=2. Output:` | U07 `74hep-xuw70` |
| 145 | `tests/test_production_baseline_same_commit.py` | 3 | 0 | 3 | 0 | (b) | `agent_workflows/runner_shared.py:25995: agent_workflows.runner_shared.DriverError: [RUN-STRUCTURE-PREFLIGHT...` | U07 `74hep-xuw70` |
| 146 | `tests/test_production_checks_trace.py` | 15 | 0 | 15 | 0 | (b) | `agent_workflows/migrations/chain.py:332: agent_workflows.migrations.chain.MetadataSchemaError: Repository m...` | U07 `74hep-xuw70` |
| 147 | `tests/test_production_correction_turn.py` | 6 | 0 | 6 | 0 | (b) | `unittest: AssertionError: 'fail-gate' != 'executed'` | U07 `74hep-xuw70` |
| 148 | `tests/test_production_fix_it.py` | 9 | 0 | 9 | 0 | (b) | `unittest: AssertionError: 'fail-gate' != 'executed'` | U07 `74hep-xuw70` |
| 149 | `tests/test_production_resume_handoff.py` | 8 | 0 | 8 | 0 | (b) | `unittest: AssertionError: 'BACKLOG-GRADUATE-COUNT' != 'BACKLOG-GRADUATE-SET'` | U07 `74hep-xuw70` |
| 150 | `tests/test_production_set_check.py` | 14 | 0 | 14 | 0 | (b) | `unittest: AssertionError: 'BACKLOG-GRADUATE-COUNT' != 'BACKLOG-GRADUATE-SET'` | U07 `74hep-xuw70` |
| 151 | `tests/test_prompts_attention.py` | 1 | 0 | 1 | 0 | (b) | `agent_workflows/migrations/chain.py:332: agent_workflows.migrations.chain.MetadataSchemaError: Repository m...` | U07 `74hep-xuw70` |
| 152 | `tests/test_prompts_index.py` | 6 | 0 | 6 | 0 | (b) | `agent_workflows/migrations/chain.py:332: agent_workflows.migrations.chain.MetadataSchemaError: Repository m...` | U07 `74hep-xuw70` |
| 153 | `tests/test_prompts_new.py` | 1 | 0 | 1 | 0 | (b) | `unittest: AssertionError: False is not true : <!-- aw-managed-prompt: id: 3i3jk6 \| status: pending . Pipel...` | U07 `74hep-xuw70` |
| 154 | `tests/test_question_drain.py` | 2 | 0 | 2 | 0 | (b) | `agent_workflows/runner_shared.py:17655: agent_workflows.runner_shared.DriverError: No manifest entry found ...` | U07 `74hep-xuw70` |
| 155 | `tests/test_question_parking.py` | 2 | 0 | 2 | 0 | (b) | `tests/record_builder.py:1903: AssertionError: <tmp>: missing companion metadata log rv0002.jsonl while chec...` | U07 `74hep-xuw70` |
| 156 | `tests/test_question_preflight.py` | 3 | 0 | 3 | 0 | (b) | `agent_workflows/runner_shared.py:17655: agent_workflows.runner_shared.DriverError: No manifest entry found ...` | U07 `74hep-xuw70` |
| 157 | `tests/test_question_visibility.py` | 3 | 0 | 3 | 0 | (b) | `unittest: AssertionError: 1 != 0` | U07 `74hep-xuw70` |
| 158 | `tests/test_read_verb_zero_match_refusal.py` | 1 | 0 | 1 | 0 | (b) | `unittest: AssertionError: 'p10001' not found in "Existing artifacts for source b10001\n✓ CLEAN  nothing yet...` | U07 `74hep-xuw70` |
| 159 | `tests/test_readiness_absence_invariant.py` | 4 | 0 | 4 | 0 | (b) | `tests/test_readiness_absence_invariant.py:240: AssertionError: assert False is True` | U07 `74hep-xuw70` |
| 160 | `tests/test_receipt_lane_record.py` | 1 | 0 | 1 | 0 | (b) | `unittest: AssertionError: False is not true` | U08 `10hod-wij11` |
| 161 | `tests/test_records_root_accessor.py` | 3 | 0 | 3 | 0 | (b) | `tests/test_records_root_accessor.py:604: AssertionError: attention failed: {` | U08 `10hod-wij11` |
| 162 | `tests/test_release_gate_one_way_mismatch.py` | 1 | 0 | 1 | 0 | (b) | `unittest: AssertionError: 0 != 1` | U08 `10hod-wij11` |
| 163 | `tests/test_release_sentinel_succession.py` | 7 | 0 | 7 | 0 | (b) | `unittest: AssertionError: 0 == 0` | U08 `10hod-wij11` |
| 164 | `tests/test_releases.py` | 7 | 0 | 7 | 0 | (b) | `unittest: AssertionError: [] is not true` | U08 `10hod-wij11` |
| 165 | `tests/test_releases_cli.py` | 9 | 0 | 9 | 0 | (b) | `unittest: AssertionError: '2.0.0' not found in ['aaaaaa', 'next']` | U08 `10hod-wij11` |
| 166 | `tests/test_rename_group_machine_output.py` | 6 | 0 | 6 | 0 | (b) | `<python>:578: subprocess.CalledProcessError: Command '['<python>', '-m', 'agent_workflows.cli', 'rename', '...` | U08 `10hod-wij11` |
| 167 | `tests/test_rename_receipt_guard.py` | 7 | 0 | 7 | 0 | (b) | `unittest: AssertionError: 2 != 0 : error: artifact s11111 has no metadata log (meta/s11111.jsonl); run `aw ...` | U08 `10hod-wij11` |
| 168 | `tests/test_research_archive.py` | 18 | 0 | 18 | 0 | (b) | `agent_workflows/migrations/chain.py:332: agent_workflows.migrations.chain.MetadataSchemaError: Repository m...` | U08 `10hod-wij11` |
| 169 | `tests/test_research_cmd_create.py` | 9 | 0 | 9 | 0 | (b) | `unittest: AssertionError: Lists differ: [FrontmatterError(field='created', message[723 chars]y'")] != []` | U08 `10hod-wij11` |
| 170 | `tests/test_research_date_containment.py` | 2 | 0 | 2 | 0 | (b) | `agent_workflows/migrations/chain.py:332: agent_workflows.migrations.chain.MetadataSchemaError: Repository m...` | U08 `10hod-wij11` |
| 171 | `tests/test_research_index_name_fm_mismatch.py` | 4 | 0 | 4 | 0 | (b) | `unittest: AssertionError: 0 == 0` | U08 `10hod-wij11` |
| 172 | `tests/test_research_rename_frontmatter.py` | 15 | 0 | 15 | 0 | (b) | `tests/test_research_rename_frontmatter.py:321: AssertionError: rename research failed: error: invalid recor...` | U08 `10hod-wij11` |
| 173 | `tests/test_research_set_assign_date_containment.py` | 3 | 0 | 3 | 0 | (b) | `agent_workflows/migrations/chain.py:332: agent_workflows.migrations.chain.MetadataSchemaError: Repository m...` | U08 `10hod-wij11` |
| 174 | `tests/test_research_unsafe_field.py` | 9 | 1 | 8 | 0 | (a)+(b) | `agent_workflows/migrations/chain.py:332: agent_workflows.migrations.chain.MetadataSchemaError: Repository m...` | U08 `10hod-wij11`; `70pav-qiq66` F-03 (live-repo nodes) |
| 175 | `tests/test_resolver_bypass_sites_climb.py` | 5 | 0 | 5 | 0 | (b) | `unittest: AssertionError: '1 linked artifact(s)' not found in "Existing artifacts for source b00001\n✓ CLEA...` | U08 `10hod-wij11` |
| 176 | `tests/test_review_failure_reason.py` | 1 | 0 | 1 | 0 | (b) | `unittest: AssertionError: 'review orchestrator readiness failed; lane preserved for inspection' != 'review ...` | U08 `10hod-wij11` |
| 177 | `tests/test_review_findings_gate.py` | 1 | 0 | 1 | 0 | (b) | `unittest: AssertionError: Lists differ: ["  the retired plan-scoped field:\n    - [414 chars]ort"] != []` | U08 `10hod-wij11` |
| 178 | `tests/test_review_record_classifier.py` | 7 | 0 | 7 | 0 | (b) | `unittest: AssertionError: Lists differ: ["  a3ugp1_incident_askme_cleared_with_old[532 chars]=0)"] != []` | U08 `10hod-wij11` |
| 179 | `tests/test_review_rereview.py` | 7 | 0 | 6 | 1 | (b)+(c) | `agent_workflows/artifact_meta.py:5264: ValueError: invalid record ac3001: orphan: no metadata log meta/ac30...` | `80vax-jod12` (`58dex-gem28`); U08 `10hod-wij11` |
| 180 | `tests/test_review_sequence_runner.py` | 8 | 0 | 8 | 0 | (b) | `agent_workflows/artifact_meta.py:5264: ValueError: invalid record cpx001: orphan: no metadata log meta/cpx0...` | U08 `10hod-wij11` |
| 181 | `tests/test_review_staleness_advisory.py` | 3 | 0 | 3 | 0 | (b) | `unittest: AssertionError: 1 != 0 : attention json failed:` | U08 `10hod-wij11` |
| 182 | `tests/test_review_sweep_lane_refusal_isolation.py` | 2 | 0 | 2 | 0 | (b) | `tests/test_review_sweep_lane_refusal_isolation.py:261: AssertionError: [aw-integration-cause=artifact-confo...` | U08 `10hod-wij11` |
| 183 | `tests/test_review_unreviewed_deps.py` | 6 | 0 | 6 | 0 | (b) | `tests/test_review_unreviewed_deps.py:140: AssertionError: assert [] == ['aaa001']` | U08 `10hod-wij11` |
| 184 | `tests/test_run_proposal_channel.py` | 15 | 0 | 15 | 0 | (b) | `tests/test_run_proposal_channel.py:2291: AssertionError: external proposal filing raised MetadataSchemaErro...` | U08 `10hod-wij11` |
| 185 | `tests/test_runner_active_conflict.py` | 1 | 0 | 1 | 0 | (b) | `agent_workflows/runner_shared.py:17655: agent_workflows.runner_shared.DriverError: No manifest entry found ...` | U09 `15xim-gim51` |
| 186 | `tests/test_runner_backlog_close_behavior.py` | 17 | 0 | 17 | 0 | (b) | `unittest: AssertionError: 'cccccc' unexpectedly found in '.aw/records/backlog/open/20260830-demo-01-cccccc-...` | U09 `15xim-gim51` |
| 187 | `tests/test_runner_fallback_bindings.py` | 2 | 0 | 2 | 0 | (b) | `tests/test_runner_fallback_bindings.py:335: AssertionError: Expected 1 set_plan_approved call, got 0` | U09 `15xim-gim51` |
| 188 | `tests/test_runner_fullauto_and_sweep_fixes.py` | 2 | 0 | 2 | 0 | (b) | `unittest: AssertionError: False is not true : expected clean review to integrate, got: fail-merge / [aw-int...` | U09 `15xim-gim51` |
| 189 | `tests/test_runner_resume_clears_stop.py` | 3 | 0 | 3 | 0 | (b) | `unittest: AssertionError: 1 is not None` | U09 `15xim-gim51` |
| 190 | `tests/test_runner_startup_timings.py` | 2 | 0 | 2 | 0 | (b) | `unittest: AssertionError: 2 != 0 : [agy] preparing queue...` | U09 `15xim-gim51` |
| 191 | `tests/test_scaffold_history_clock.py` | 8 | 0 | 8 | 0 | (b) | `unittest: AssertionError: '' != '2026-11-29'` | U09 `15xim-gim51` |
| 192 | `tests/test_scope_drift_lane_resolution.py` | 3 | 0 | 3 | 0 | (b) | `unittest: AssertionError: 0 != 1` | U09 `15xim-gim51` |
| 193 | `tests/test_scope_exceeded.py` | 2 | 0 | 2 | 0 | (b) | `unittest: AssertionError: '- Scope-Exceeded: extra.py (needed for feature extension)\n' not found in "---\n...` | U09 `15xim-gim51` |
| 194 | `tests/test_scope_path_target_stale.py` | 20 | 0 | 20 | 0 | (b) | `agent_workflows/artifact_meta.py:6899: FileExistsError: refusing to overwrite existing path: <tmp>` | U09 `15xim-gim51` |
| 195 | `tests/test_scope_paths_status_agnostic.py` | 4 | 0 | 4 | 0 | (b) | `unittest: AssertionError: 0 != 1` | U09 `15xim-gim51` |
| 196 | `tests/test_selector_echo_sanitization.py` | 7 | 0 | 7 | 0 | (b) | `unittest: AssertionError: False is not true` | U09 `15xim-gim51` |
| 197 | `tests/test_selector_precedence_outcomes.py` | 1 | 0 | 1 | 0 | (b) | `unittest: AssertionError: 'substring' != 'setid'` | U09 `15xim-gim51` |
| 198 | `tests/test_selector_scan_once.py` | 1 | 0 | 1 | 0 | (b) | `unittest: AssertionError: 'substring' != 'setid'` | U09 `15xim-gim51` |
| 199 | `tests/test_set_dispatch_dedup.py` | 10 | 0 | 10 | 0 | (b) | `unittest: AssertionError: 1 != 0` | U09 `15xim-gim51` |
| 200 | `tests/test_set_dispatch_parity.py` | 35 | 0 | 35 | 0 | (b) | `agent_workflows/artifact_meta.py:6689: ValueError: artifact bk0001 has no metadata log (meta/bk0001.jsonl);...` | U09 `15xim-gim51` |
| 201 | `tests/test_set_refuses_review_record.py` | 1 | 0 | 1 | 0 | (b) | `agent_workflows/artifact_meta.py:6689: ValueError: artifact zz12cd has no metadata log (meta/zz12cd.jsonl);...` | U09 `15xim-gim51` |
| 202 | `tests/test_severity_truth_surfaces.py` | 1 | 0 | 1 | 0 | (b) | `tests/test_severity_truth_surfaces.py:176: AssertionError: Expected exit code 0, got 1:` | U09 `15xim-gim51` |
| 203 | `tests/test_shared_flag_honored.py` | 1 | 0 | 1 | 0 | (b) | `tests/test_shared_flag_honored.py:456: assert 2 in (0, 1)` | U09 `15xim-gim51` |
| 204 | `tests/test_spec_citation_anchors.py` | 7 | 0 | 7 | 0 | (b) | `tests/test_spec_citation_anchors.py:143: AssertionError: assert '' == '### 2.1 Execution Grammar'` | U09 `15xim-gim51` |
| 205 | `tests/test_spec_edit_ack_gate.py` | 6 | 0 | 6 | 0 | (b) | `unittest: AssertionError: 'spec' not found in "no ipd plan found with id6 'tst001' under .aw/records/plans/."` | U09 `15xim-gim51` |
| 206 | `tests/test_spec_production.py` | 7 | 0 | 7 | 0 | (b) | `unittest: AssertionError: '- Status: approved' not found in '---\nid: spc104\nstatus: approved\n---\n<!-- a...` | U09 `15xim-gim51` |
| 207 | `tests/test_spec_review_attestation.py` | 3 | 0 | 3 | 0 | (b) | `unittest: AssertionError: Lists differ: ['  ->reviewed with a conforming record:\n[1640 chars]ing'] != []` | U10 `61ruf-bax31` |
| 208 | `tests/test_spec_review_dispatch.py` | 2 | 0 | 2 | 0 | (b) | `agent_workflows/runner_shared.py:18537: agent_workflows.runner_shared.EmptyStatusSelection: No items in 'to...` | U10 `61ruf-bax31` |
| 209 | `tests/test_specs_date_containment.py` | 2 | 0 | 2 | 0 | (b) | `unittest: AssertionError: '---\nid: 8rt43x\nstatus: draft\n---\n<!--[451 chars]t.\n' != '# Spec: Conforming...` | U10 `61ruf-bax31` |
| 210 | `tests/test_specs_evidence_gate_parity.py` | 5 | 0 | 5 | 0 | (b) | `agent_workflows/artifact_meta.py:6689: ValueError: artifact bk0001 has no metadata log (meta/bk0001.jsonl);...` | U10 `61ruf-bax31` |
| 211 | `tests/test_specs_from_backlog.py` | 8 | 0 | 8 | 0 | (b) | `agent_workflows/artifact_meta.py:6689: ValueError: artifact sp0007 has no metadata log (meta/sp0007.jsonl);...` | U10 `61ruf-bax31` |
| 212 | `tests/test_specs_recursive_read.py` | 1 | 0 | 1 | 0 | (b) | `unittest: AssertionError: 1 != 0` | U10 `61ruf-bax31` |
| 213 | `tests/test_specs_releases_descriptive_safety.py` | 2 | 0 | 2 | 0 | (b) | `tests/test_specs_releases_descriptive_safety.py:421: AttributeError: module 'agent_workflows.specs' has no ...` | U10 `61ruf-bax31` |
| 214 | `tests/test_specs_releases_unsafe_field.py` | 10 | 0 | 10 | 0 | (b) | `unittest: AssertionError: Lists differ: [Drift(location='tests/spec.md', rule='att[155 chars]='')] != []` | U10 `61ruf-bax31` |
| 215 | `tests/test_specs_set_adapter.py` | 6 | 0 | 6 | 0 | (b) | `agent_workflows/migrations/chain.py:332: agent_workflows.migrations.chain.MetadataSchemaError: Repository m...` | U10 `61ruf-bax31` |
| 216 | `tests/test_specs_set_gate_parity.py` | 2 | 0 | 2 | 0 | (b) | `agent_workflows/artifact_meta.py:6689: ValueError: artifact sp0003 has no metadata log (meta/sp0003.jsonl);...` | U10 `61ruf-bax31` |
| 217 | `tests/test_specs_status_dirs.py` | 4 | 0 | 4 | 0 | (b) | `agent_workflows/artifact_meta.py:6689: ValueError: artifact aa1111 has no metadata log (meta/aa1111.jsonl);...` | U10 `61ruf-bax31` |
| 218 | `tests/test_specs_verbs.py` | 15 | 0 | 15 | 0 | (b) | `unittest: AssertionError: Lists differ: [Drift(location='s.md', rule='attention.hi[146 chars]='')] != []` | U10 `61ruf-bax31` |
| 219 | `tests/test_staged_illegal_backlog_transition_gate.py` | 5 | 0 | 0 | 5 | (c) | `unittest: AssertionError: 0 != 1` | `80vax-jod12` (`61gof-wow91`) |
| 220 | `tests/test_startup_preflight_perf_behavior.py` | 3 | 0 | 3 | 0 | (b) | `unittest: AssertionError: Lists differ: [] != ['aaa111']` | U10 `61ruf-bax31` |
| 221 | `tests/test_status_set_descriptive_safety.py` | 5 | 0 | 5 | 0 | (b) | `unittest: AssertionError: False is not true` | U10 `61ruf-bax31` |
| 222 | `tests/test_status_set_metadata_region.py` | 2 | 0 | 2 | 0 | (b) | `tests/test_status_set_metadata_region.py:104: AssertionError: assert None == 'bulletset'` | U10 `61ruf-bax31` |
| 223 | `tests/test_status_set_partial_batch.py` | 14 | 0 | 14 | 0 | (b) | `unittest: AssertionError: 'not ready for review' not found in 'Traceback (most recent call last):\n  File "...` | U10 `61ruf-bax31` |
| 224 | `tests/test_subtest_row_verdicts.py` | 5 | 0 | 5 | 0 | (b) | `unittest: AssertionError: 'FAIL' != 'PASS'` | U10 `61ruf-bax31` |
| 225 | `tests/test_suite_baseline_mode_gate.py` | 2 | 0 | 2 | 0 | (b) | `unittest: AssertionError: 'fail-begin' != 'executed'` | U10 `61ruf-bax31` |
| 226 | `tests/test_support_section.py` | 1 | 0 | 1 | 0 | (b) | `agent_workflows/migrations/chain.py:332: agent_workflows.migrations.chain.MetadataSchemaError: Repository m...` | U10 `61ruf-bax31` |
| 227 | `tests/test_term.py` | 1 | 1 | 0 | 0 | (a) | `<python>:578: subprocess.CalledProcessError: Command '['<python>', '-m', 'agent_workflows', 'find', 'backlo...` | `70pav-qiq66` F-03 (live-repo) |
| 228 | `tests/test_typed_queue_entries.py` | 1 | 0 | 1 | 0 | (b) | `unittest: AssertionError: 'outside the plans trees' not found in '[RUN-STRUCTURE-PREFLIGHT] ipd pln002 (doc...` | U10 `61ruf-bax31` |
| 229 | `tests/test_unmeasured_refusal_console.py` | 2 | 0 | 2 | 0 | (b) | `tests/test_unmeasured_refusal_console.py:190: KeyError: 'integration_ladder'` | U10 `61ruf-bax31` |
| 230 | `tests/test_usage_refusal_agent_record.py` | 1 | 0 | 1 | 0 | (b) | `agent_workflows/migrations/chain.py:332: agent_workflows.migrations.chain.MetadataSchemaError: Repository m...` | U10 `61ruf-bax31` |
| 231 | `tests/test_validator_nonsurveyable_dir.py` | 3 | 0 | 3 | 0 | (b) | `unittest: AssertionError: 1 != 0` | U10 `61ruf-bax31` |
| 232 | `tests/test_verification_sendback.py` | 8 | 0 | 8 | 0 | (b) | `unittest: AssertionError: 'fail-begin' != 'queued'` | U10 `61ruf-bax31` |
| 233 | `tests/test_work_gate_severity.py` | 2 | 0 | 2 | 0 | (b) | `unittest: AssertionError: Lists differ: [Drift(location='<tmp> chars]ng')] != []` | U10 `61ruf-bax31` |

## Section 5: Disjoint 23-chunk unmarked measurement ledger

All 803 `tests/test_*.py` modules were partitioned into 23 disjoint sorted alphabetical chunks (35 modules per chunk for chunks 01 through 22, 33 modules for chunk 23; 0 omissions, 0 overlaps). Chunk 17 timed out at 600s on `tests/test_review_rereview.py::TestReviewRereviewRunner::test_ac14_resume_inside_pass2` and was isolated into disjoint sub-chunks 17a through 17i.

| Chunk | Summary line |
|---|---|
| 01 | `30 failed, 465 passed in 21.10s` |
| 02 | `95 failed, 264 passed in 19.86s` |
| 03 | `140 failed, 174 passed in 22.62s` |
| 04 | `57 failed, 269 passed in 30.54s` |
| 05 | `21 failed, 389 passed, 3 warnings in 25.76s` |
| 06 | `18 failed, 128 passed in 13.18s` |
| 07 | `79 failed, 340 passed, 1 skipped in 16.81s` |
| 08 | `94 failed, 302 passed in 36.02s` |
| 09 | `63 failed, 240 passed, 2 skipped in 22.95s` |
| 10 | `47 failed, 304 passed in 36.82s` |
| 11 | `44 failed, 369 passed in 28.50s` |
| 12 | `20 failed, 93 passed in 12.16s` |
| 13 | `131 failed, 433 passed in 34.25s` |
| 14 | `82 failed, 235 passed, 1 skipped in 28.10s` |
| 15 | `37 failed, 230 passed, 3 warnings in 26.92s` |
| 16 | `28 failed, 352 passed in 29.13s` |
| 17a (mods 1-5) | `13 failed, 21 passed in 5.17s` |
| 17b (mods 6-10) | `27 failed, 54 passed in 5.00s` |
| 17c (mods 11-15) | `2 failed, 65 passed in 6.35s` |
| 17d (mods 16-20) | `22 failed, 23 passed in 8.76s` |
| 17e (mods 21-25) | `14 failed, 26 passed in 5.34s` |
| 17f (mods 26-30) | `2 failed, 38 passed in 6.44s` |
| 17g (mods 31-35 excl. test_review_rereview.py) | `15 failed, 14 passed in 4.12s` |
| 17h (test_review_rereview.py excl. hanging ac14) | `6 failed, 1 passed, 5 deselected in 2.83s` |
| 17i (test_review_rereview.py::test_ac14_resume_inside_pass2) | `1 hung (>600s; infinite recursion in runner_shared.run_review_sequence, backlog 58dex-gem28)` |
| 18 | `11 failed, 490 passed in 21.99s` |
| 19 | `37 failed, 458 passed in 23.08s` |
| 20 | `51 failed, 227 passed in 22.54s` |
| 21 | `136 failed, 480 passed in 41.78s` |
| 22 | `30 failed, 279 passed in 32.84s` |
| 23 | `17 failed, 456 passed, 1 skipped in 18.30s` |
