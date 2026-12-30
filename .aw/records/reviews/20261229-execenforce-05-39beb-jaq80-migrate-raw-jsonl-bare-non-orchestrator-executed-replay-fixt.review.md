---
subject: 39beb-jaq80
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/39beb-jaq80.jsonl; use aw show 39beb-jaq80; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: IPD 39beb-jaq80

## Round 1

Reviewed `.aw/records/plans/pending/20261229-execenforce-05-39beb-jaq80-migrate-raw-jsonl-bare-non-orchestrator-executed-replay-fixt.ipd.md` in an isolated non-interactive review-sweep lane. The target plan was at `to-review`, committed and unchanged on entry, so the pre-review snapshot commit was skipped. Structural preflight `aw ipd lint --phase author --agent` returned `clean` (exit 0), and `aw check citations` reported 0 unresolved citations across 40 checks. Four findings (`PR-001` `HIGH`, `PR-002` `MEDIUM`, `PR-003` `MEDIUM`, `PR-004` `LOW`, all `Overall:Low` Remediation Risk) were identified and fixed in place, leaving zero open questions and zero unfixed findings (verdict: `APPROVE WITH REVISIONS APPLIED`, readiness: `go-pending-approval`, review depth: `standard`).

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal` | Single 65-word sentence calling all six modules raw-JSONL replay fixtures and naming `87mof-biw64`, `34yef-mak44`, and `43qug-wox10` without brief role descriptions | Split into two short complete sentences describing execution-record specification `34yef-mak44`, Order 07 child `87mof-biw64`, and backlog item `43qug-wox10`, and distinguishing the five raw-JSONL replay modules from the in-memory `_PlanFixture` helpers in `tests/test_ipd_lint.py` | Technical writing Requirements 1, 2, `PR-002`, and `PR-004` |
| `E-01`, `## Findings`, `## Proposed changes` item 1 | Covered only `test_freshness_disposition_mv` and `test_read_at_rename_case` | Added `tests/test_artifact_meta_cache.py::_create_sample_record` (exercised with `status="executed"` by `test_freshness_dangling_target_appearing`, adding `q2.incomplete == []`) and `tests/test_artifact_meta_read.py::_create_plan_log` | Prevent missed bare `transition -> executed` fixture failure under `87mof-biw64` (`PR-001`) |
| `E-02`, `## Findings`, `## Proposed changes` item 2 | Omitted `test_replay_refusal_illegal_transition` and compressed multiple actions into one sentence | Split into short complete sentences and explicitly noted that `test_replay_refusal_illegal_transition` (`draft -> executed`) stays unchanged | Technical writing Requirements 2, 5, and `PR-004` |
| `E-03`, `## Project conventions discovered (Step 0)`, `## Findings`, `## Proposed changes` item 3 | Hedged with "check whether `_executed_child_fixture`, `_plan`, and `_executed_with` pass events through `RecordBuilder` / `artifact_meta.replay` vs in-memory `_PlanFixture` dicts" | Replaced hedging with verified static facts and exact edits for `_executed_child_fixture` and `PostTransitionExecutedHistoryTests._executed_with` (leaving `ReadinessRequiredTests.CASES` unchanged), using fully qualified `ArtifactMetaHistoryMigrationTests.*` citations in `tests/test_history_order.py` | Eliminated executor-time guesswork and matched repository reality (`PR-002`) |
| `## Proposed changes` Mermaid flowchart | Named only `test_schema2_check_lifecycle_transitions_replay_rejected_illegal_transition` on the illegal-transition branch and omitted the in-memory `_PlanFixture` branch | Added `test_replay_refusal_illegal_transition` to the illegal-transition branch and added the in-memory `_PlanFixture` branch (`_executed_child_fixture`, `_executed_with`) | Technical writing Requirement 12(d)-(e) diagram consistency (`PR-004`) |
| `## Open questions` | Cited bare `34piy-cog36` | Clarified as `superseded plan 34piy-cog36` | Technical writing Requirement 1 and reference clarity (`PR-004`) |
| `V-01`, `V-02`, `V-03` | Required only `pytest` output showing `0 failures` (which already passes on an unedited tree before `87mof-biw64` lands) | Added pasted `git diff` confirmation of every targeted fixture/helper migration alongside pasted `pytest` runner outputs | Prevent vacuous validation pass on an unedited tree (`PR-003`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step T

1. No: modifies only test-fixture files across 6 test modules (no specification, public CLI, file format, configuration key, or production contract changes).
2. No: touches zero files under `agent_workflows/`; edits only `tests/*.py`.
3. No: 3 `E-*` items, 1 task group, 6 test modules across 4 test areas (`artifact_meta`, federation, history order, and `ipd_lint`).
4. Yes: `scope_paths` explicitly declares all 6 test modules in `.aw/records/meta/39beb-jaq80.jsonl` (inspected via `aw show 39beb-jaq80`), and static inspection audited every `"to": "executed"` and `status="executed"` occurrence across all 6 files.
5. No: test-fixture-only changes that cannot lose data, are trivially reversible, and are verified immediately by `git diff`, targeted `pytest`, and bare `python3 -m pytest`. Rated `standard` to run full reference, executability, security, and engineering-rubric checks across the 4 test subsystems (matching the plan's `- Size assessment: standard`).

AW-TIER: standard

### Step R1

- Checked: `aw check citations` on `39beb-jaq80` (0 unresolved across 40 citations pre-edit), `.aw/records/meta/39beb-jaq80.jsonl` (`from_spec: 34yef-mak44`, `from_backlog: 43qug-wox10`, `item_dependencies: executed:40tan-yut50` verified `executed`), spec `34yef-mak44`, orchestrator `16fik-sev49`, downstream child `87mof-biw64`, `agent_workflows/artifact_meta.py` (`OP_PAYLOAD_SCHEMAS["finalize"]`, `_validate_finalize_event`, `_validate_finalize_append_group`, `replay`), `agent_workflows/ipd_lifecycle.py::_plan_status_event_groups_from_history`, `agent_workflows/ipd_lint.py::_newest_executed_history`, `tests/record_builder.py`, and all `"to": "executed"` / `status="executed"` occurrences across all 6 declared test modules.
- Discovered missed active bare non-orchestrator fixture `tests/test_artifact_meta_cache.py::_create_sample_record:105-162` called with `"executed"` at `test_freshness_dangling_target_appearing:397`, plus latent matching `ladder` loop in `tests/test_artifact_meta_read.py::_create_plan_log:25-83` (`PR-001`).
- Verified `tests/test_ipd_lint.py` contains zero log-backed/replayed bare `transition -> executed` fixtures; `_executed_child_fixture:437-471`, `ReadinessRequiredTests._plan:1138-1159`, and `PostTransitionExecutedHistoryTests._executed_with:1658-1678` build in-memory `_PlanFixture` dicts passed via `_history_loader`, while `SharedLifecycleRenderingTests._render:3674-3720` writes `status="executed"` in `op: create` without emitting `history_events` (`PR-002`).
- Verified all other sites in `tests/test_artifact_meta_replay.py` (`test_replay_refusal_illegal_transition:151-158`, `test_replay_terminal_reopen_transition:168-226`, `test_owned_fields_coverage_and_scope:403-432`), `tests/test_federation_core.py` (`test_ref_reader_working_tree_isolation_meta_replay_and_utf8_framing:977-1146`), and `tests/test_history_order.py` (`full_events:1091-1100`, `test_schema2_check_lifecycle_transitions_unauthorized_terminal:1202-1262`, `test_schema2_check_lifecycle_transitions_replay_rejected_illegal_transition:1264-1346`, `test_schema2_single_owner_authority_and_inline_history_ignored:1420-1494`).

### Step R2

- Checked: E/V 1:1 bijection (`E-01..E-03` <-> `V-01..V-03`), `scope_paths` (6 files), `item_dependencies` (`executed:40tan-yut50`, already `executed`), qualified post-cutover spec citations (`34yef-mak44 R-01`, `34yef-mak44 R-10`, `34yef-mak44 AC-01`, `34yef-mak44 AC-08`), execution contract in `## Approval and execution gate` (all 5 elements conformant including 2026-09-01 scope-fence wording and conditional `AW_EXECUTION_ROLE=worker` finalize rule), and `IPD-Q502` (no disguised human preconditions).
- Found and fixed weak `V-01`..`V-03` evidence bars (`PR-003`): because strict `34yef-mak44 R-01` replay refusal is not enabled until downstream child `87mof-biw64`, demanding only `pytest` output with `0 failures` would pass on an unedited tree. Strengthened `V-01`..`V-03` to require pasted `git diff` confirming each targeted migration alongside pasted `pytest` outputs.

### Step R3

- Checked: security and privacy rubric (R3 full form) against `34yef-mak44 R-12` (`agent_workflows/artifact_meta.py::_validate_finalize_event`).
- Confirmed all added `op: finalize` test fixtures use empty repo-relative path lists (`changed_paths: []`, `out_of_scope_paths: []`, `widened_paths: []`), empty `items: []` (zero prose), and synthetic non-sensitive actor/timestamp values; no secrets, absolute paths, trust-boundary regressions, or privileged bypasses are introduced.

### Step R4

- Checked: engineering rubric (A correctness/ordering, C architecture/reuse, D anti-regression/invariants, E testing/verification, F KISS/principles, right-sizing/conceptual density, and `## Spec / documentation sync`).
- Confirmed `agent_workflows/artifact_meta.py::replay` contiguous-`append` invariants (`seq` consecutive starting at `append`, identical `at` and `actor`) and `reopen_ev` shift (`seq: 5, append: 5`) are satisfied; `agent_workflows/ipd_lifecycle.py::_plan_status_event_groups_from_history` and `agent_workflows/ipd_lint.py::_newest_executed_history` both skip `op: finalize` cleanly without regressing unauthorized-terminal or terminal-attribution checks.
- Confirmed right-sizing: 3 `E-*` items in 1 task group covering 6 test files (1 to 2 small dict edits per file), well within `IPD-Z603` guidance and aligned with Set `execenforce`'s approved 7-child split.
- Confirmed `## Spec / documentation sync` is truthful: test-fixture migration only; docs (`34yef-mak44 R-11`, `34yef-mak44 AC-10`) are owned by pending Set `execrecord` child `87fux-now67` (`reviewed`, `go-pending-approval`).

### Step S5

- Checked: `## Open questions`, `## Approval and execution gate`, `## Deferred / out of scope (with reason)`, and all four findings (`PR-001`..`PR-004`).
- Confirmed zero open questions, zero disguised human preconditions (`IPD-Q502`), both deferred rows carry valid live pending carrier `87mof-biw64`, and all four findings are `FIXED` in place. Recorded one reversible decision (`D-1`) for aligning `tests/test_ipd_lint.py` in-memory `_PlanFixture` helpers with `op: finalize` rather than leaving the declared file unmodified under `--scope-ack`.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | UNDER-SCOPE | R1/References & R4/Correctness | `tests/test_artifact_meta_cache.py::_create_sample_record:105-162`, `tests/test_artifact_meta_cache.py::test_freshness_dangling_target_appearing:397`, `tests/test_artifact_meta_read.py::_create_plan_log:25-83` | `E-01` covered only `test_freshness_disposition_mv` and `test_read_at_rename_case`, missing `_create_sample_record` (which emits a bare non-orchestrator `transition -> executed` at `seq: 5, append: 5` and is called with `"executed"` by `test_freshness_dangling_target_appearing:397`, which will fail replay under `87mof-biw64`) and the matching latent `ladder` loop in `_create_plan_log`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01`, `## Findings`, `## Proposed changes`, and `V-01` to migrate `_create_sample_record` (adding `q2.incomplete == []` in `test_freshness_dangling_target_appearing`) and `_create_plan_log` to emit a same-`append` `op: finalize` event when `target == "executed"`. Recommendation strength: very strong. |
| PR-002 | MEDIUM | IN-SCOPE | R1/References & R2/Executability | `tests/test_ipd_lint.py::_PlanFixture:270-330`, `tests/test_ipd_lint.py::_executed_child_fixture:437-471`, `tests/test_ipd_lint.py::ReadinessRequiredTests._plan:1138-1159`, `tests/test_ipd_lint.py::PostTransitionExecutedHistoryTests._executed_with:1658-1678`, `tests/test_ipd_lint.py::SharedLifecycleRenderingTests._render:3674-3720` | `E-03` and `## Project conventions discovered (Step 0)` left an unresolved executor-time investigation ("check whether `_executed_child_fixture`, `_plan`, and `_executed_with` pass events through `RecordBuilder` / `artifact_meta.replay` vs in-memory `_PlanFixture` dicts"). Static inspection proved `tests/test_ipd_lint.py` has zero log-backed/replayed bare `transition -> executed` fixtures. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced the hedged prose in `## Goal`, `E-03`, `## Project conventions discovered (Step 0)`, `## Findings`, and `## Proposed changes` with the verified repository facts and explicit instructions to append a companion `op: finalize` dict in `_executed_child_fixture` and `PostTransitionExecutedHistoryTests._executed_with` (leaving `ReadinessRequiredTests.CASES` unchanged). Recommendation strength: strong. |
| PR-003 | MEDIUM | IN-SCOPE | R2/Executability & R4/Testing | `.aw/records/plans/pending/20261229-execenforce-05-39beb-jaq80-migrate-raw-jsonl-bare-non-orchestrator-executed-replay-fixt.ipd.md` `V-01`, `V-02`, `V-03` | `V-01`, `V-02`, and `V-03` demanded only pasted `pytest` output showing `0 failures`, which already passes on an unedited tree before Order 07 (`87mof-biw64`) enables strict `34yef-mak44 R-01` refusal, so the verification bar could not distinguish migrated fixtures from an unedited tree. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Strengthened `V-01`, `V-02`, and `V-03` to require pasted `git diff` confirming each targeted `op: finalize` migration alongside pasted `pytest` outputs showing `0 failures`. Recommendation strength: very strong. |
| PR-004 | LOW | IN-SCOPE | P/Proofread | `.aw/records/plans/pending/20261229-execenforce-05-39beb-jaq80-migrate-raw-jsonl-bare-non-orchestrator-executed-replay-fixt.ipd.md` `## Goal`, `E-01`..`E-03`, `## Proposed changes` diagram, `## Open questions` | `## Goal` and `E-01`..`E-03` contained long run-on sentences and bare artifact IDs (`34piy-cog36`, `87mof-biw64`, `43qug-wox10`) without brief first-mention descriptions, `E-02` omitted `test_replay_refusal_illegal_transition`, and the Mermaid flowchart omitted both `test_replay_refusal_illegal_transition` and the in-memory `_PlanFixture` branch (Technical writing Requirements 1, 2, 12(d)-(e)). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Split long sentences, added brief first-mention descriptions, documented `test_replay_refusal_illegal_transition` as unchanged in `E-02` and `## Findings`, and updated the Mermaid diagram to match the text. Recommendation strength: medium. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | Since `tests/test_ipd_lint.py` has zero log-backed/replayed bare `transition -> executed` fixtures, should `39beb-jaq80` append companion `op: finalize` dicts to the in-memory `_PlanFixture` helpers (`_executed_child_fixture`, `PostTransitionExecutedHistoryTests._executed_with`) or leave `tests/test_ipd_lint.py` unmodified and acknowledge it via `--scope-ack`? | Append companion `op: finalize` dicts in `_executed_child_fixture` and `PostTransitionExecutedHistoryTests._executed_with` so `ipd_lint` `post-transition` checks exercise the real post-`34yef-mak44` event sequence and keep all 6 declared `scope_paths` active. | Leave `tests/test_ipd_lint.py` unmodified and require `--scope-ack`, or drop `tests/test_ipd_lint.py` from `scope_paths` (which would drift from orchestrator `16fik-sev49` `E-05`). | `agent_workflows/ipd_lint.py::_newest_executed_history:2647-2663`; `.aw/records/plans/pending/20261229-execenforce-00-16fik-sev49-coordinate-set-execenforce-enforce-34yef-mak44-r-01-r-09-and.ipd.md` `E-05` | yes |
