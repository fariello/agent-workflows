---
subject: 60tay-niz17
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/60tay-niz17.jsonl; use `aw show 60tay-niz17`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 60tay-niz17

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `E-01` intro | "a standard-library-only module" | Imports only the standard library and named first-party modules; must not import `review_split` or `runner_shared` | The module calls `ipd_lint`, `check_engine`, `ipd_schema`, `ipd_set_plan`, so the old phrase was false; avoids an import cycle (`PR-010`) |
| `E-01.2` | `Obligation(key, kind, text, carrier)` | Adds `carrier_declined`, `carrier_evidence`; defines `text` | Needed by the corrected deferred rule (`PR-002`) |
| `E-01.3` | All `exec_leaves` | Only `kind == "E"` leaves | `ipd_lint.parse` also keeps malformed `other` leaves (`PR-011`) |
| `E-01.5` | `carrier_index` keyword; deferred rule accepted any HANDOFF-resolving carrier for a question; only `Carrier` considered | Keyword removed; `deferred` must keep the original's own disposition (same carrier id6 set, or `-` for a declined/evidence-only row); re-homing refused | Unspecified parameter (`PR-007`); HANDOFF clause let an agent re-home a question; declined-only rows (52 of 133 measured) would always refuse (`PR-002`) |
| `E-02.1` | Per-child test without detail | Per-child signature sets; non-`listed` child fails; check stays before Step A; `_edge_signature` normalizes plural `target_type` | Exact comparison would falsely refuse a structured `plans` edge against parsed `ipd` (`PR-004`) |
| `E-02.2` | `unified_open_questions(root, None, original_text)` | Adds `original_id6` keyword and `artifact_id=original_id6`; map check only with one orchestrator; docstring check 7; unchanged when `original_text` is `None` | `v2` questions would be missed (`PR-001`) |
| `E-02.3` | "replace step 3" | Step 3 rewritten only when dependencies exist; the `## Split coverage` step is unconditional with renumbering; do-not-modify-original wording | Step 3 exists only when the original has dependencies (`PR-003`) |
| `E-03.1` to `E-03.3` | Plan-bytes comparison only; mapping in failure event with no wiring | Ordering after existing refusals; missing-original case; metadata-log byte comparison; `_record_split_failure` `coverage_mapping` keyword; JSON list form | `PR-005`, `PR-008` |
| `E-04.1` to `E-04.3` | No declined-only or `v2` cases; fixture default unspecified | Adds declined-only and `v2` cases; `_build_valid_split_set` default covering row; `validate_split_set` `original_text` cases; metadata-log scripted test | `PR-001`, `PR-002`, `PR-005`, `PR-006` |
| `V-01` to `V-04` | Matched old E text | Demand evidence for every added case; V-04 adds three existing tests that the fixture change can break | E/V parity (`PR-006`) |
| `## Findings` | F-01 to F-04 | F-03 widened to the metadata log; F-05 (`v2` id resolution) and F-06 (deferred-row measurement) added | Evidence for `PR-001`, `PR-002`, `PR-005` |
| `## Proposed changes`, diagram | Plan-bytes only | Plan and metadata log; `original_id6` | Consistency with E-02, E-03 |
| `## Spec / documentation sync` | No note on declined-only rows | Tells `40bas-ted77` its "carrier it already had" wording must cover declined/evidence-only rows | Keeps the sibling spec amendment accurate (`PR-002`) |
| `## Approval and execution gate` | No never-push, honesty, or worker/standalone finalize wording | Full execution contract added | S7 gate contract (`PR-009`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguity remains. The two `IPD-C802` advisories are in the scaffold's standard validation-rule paragraph. | None | None | strong |

### Step T

1. Yes. It adds keywords to `review_split.validate_split_set`, a field to `SplitSetValidation`, a new `## Split coverage` orchestrator section, and new run-event fields that sibling `80wip-kot49` and spec `34var-nim29` (via `40bas-ted77`) rely on.
2. No. It touches none of the guarded modules; `runner_shared._run_post_review_split` is split-step logic, not commit, merge, or sandbox code.
3. No. Five E-items in three task groups across one new module, two existing modules, and two test files.
4. Yes. `scope_paths` lists `agent_workflows/split_coverage.py`, `agent_workflows/review_split.py`, `agent_workflows/runner_shared.py`, `tests/test_split_coverage.py`, `tests/test_review_split.py` (`aw show 60tay-niz17`).
5. Yes. A wrong check either retires an original whose work was dropped (lost obligations, hard to notice) or refuses every real split. Both are reversible by revert, but the first loses work silently.
- Selected tier: `standard` (matches the plan's own size assessment).

AW-TIER: standard

### Step R1

- Checked: `review_split.validate_split_set` signature and docstring checks 1 to 6; `review_split.SplitSetValidation` fields (no `coverage_mapping`); `review_split.apply_split_graph_and_retire` "if sig not in child_edge_sigs and sig[3] not in child_target_ids:", its "original prerequisite(s) not carried onto any new child plan: " prefix, and the `cdecl == "listed"` filter; `review_split._edge_signature` (only caller is `apply_split_graph_and_retire`); Step A "Copy provenance/release gates" and Step D retirement labels; `review_split.rollback_split_artifacts`; `review_split.render_split_authoring_prompt` (step 3 emitted only when `original_dependencies` is not none); `runner_shared._run_post_review_split` (`orig_plan_bytes`, `orig_meta_bytes`, `_record_split_failure` signature and `review-split-failed` event keys, `split_rc != 0` and "created no new plan files" refusals, the single `validate_split_set` call site, `review-split-completed` event); `runner_shared.parse_declared_child_orders`, `runner_shared.orchestrator_probe_excerpt`, `runner_shared.append_jsonl` (JSON serialization); `check_engine._deferred_section_obligations` ("deferred row N" locators), `check_engine._question_obligations` (`open`/`deferred` only), `check_engine.CarrierObligation`, `check_engine.evaluate_carrier_obligation` (HANDOFF/SATISFIED/DECLINED); `ipd_schema.parse_carrier_ids`; `ipd_set_plan._split_table_row`; `ipd_lint.parse` `exec_leaves` (keeps `other` leaves) and `ipd_lint.Leaf.kind`; `open_questions.unified_open_questions` and `open_questions._resolve_artifact_id_for_oq`; `open_questions._v2_record_to_gate_dict` (`Carrier`, `Carrier-Declined`, `Carrier-Evidence` keys); `artifact_meta.parse_item_dependencies_field` (`executed:preq01` parses to `target_type: ipd`; a structured `plans` edge stays `plans`) and `artifact_meta._LEGACY_PLURAL_TO_TYPE`; `tests/test_review_split.py` `pytestmark = pytest.mark.core`, `_conforming_child_body`, `_conforming_orch_body`, `_build_valid_split_set`, `_run_scripted_review` with `split_handler`, and tests `test_validate_split_set_matrix`, `test_apply_split_graph_transfer_dependencies_and_carrier_closability`, `test_apply_split_rollback_on_missing_original_prerequisite`, `test_scripted_host_r6_nogo_triggers_split_allowlists_paths_and_does_not_enqueue`, `test_scripted_host_refuses_split_for_pre_approved_plan_after_demotion`, `test_scripted_host_refuses_split_for_split_born_plan`; `tests/test_multi_from_backlog_cli_and_runner.py`, `tests/test_review_sequence_runner.py`, `tests/test_review_rereview.py` exist; spec `34var-nim29` Section 10; backlog `27nik-res48` Outcome and Acceptance; siblings `37juk-joh93`, `80wip-kot49`, `40bas-ted77`; plan `54rus-hug83` E-item 2 (Step D policy gate).
- Reproduced F-04: adding a `## Split coverage` H2 before `## Deferred / out of scope (with reason)` to `_conforming_orch_body` output adds no `ipd_lint.lint_text` diagnostic and leaves `parse_declared_child_orders` unchanged; `orchestrator_probe_excerpt` does not include it.
- Measured F-06: across 52 pending plans, 133 deferred rows; 81 name a `Carrier`, 52 carry only `Carrier-Declined`.
- Wrong or incomplete references fixed: `PR-001`, `PR-003`, `PR-007`, `PR-010`, `PR-011`.

### Step R2

- Checked: E/V bijection (E-01..E-05 to V-01..V-05), `item_dependencies: none` (correct: no pending prerequisite), `scope_paths` against every file named in E-items, each V-item's evidence demand, the gate, and `## Open questions`.
- The bijection holds. V-03 names its code path (`runner_shared.run_review_sequence` to `_run_post_review_split`, with the tests' `split_handler`).
- The fixture change was underspecified: once E-03 passes `original_text`, the existing valid-split scripted test needs a covering map from `_build_valid_split_set` (`PR-006`).
- The prerequisite rule for a child with `item_dependencies: none` and the comparison of plural versus registry `target_type` were unspecified for an exact check (`PR-004`).
- The gate lacked never-push, the honesty rule, and worker/standalone finalize ownership (`PR-009`). No "STOP" over scope questions. No disguised human precondition (`IPD-Q502`).
- Lint: `aw ipd lint --phase author --agent` before edits and `--phase review-finalize --agent` after edits both returned `outcome: clean`, exit 0, 0 errors, 0 warnings, 2 info `IPD-C802` in the scaffold paragraph.

### Step R3

- Checked (full form): the authoring turn is an agent whose output is untrusted input to the transaction. The plan already refuses a changed original plan file; the authoring agent could equally shrink the inventory by resolving a `v2` question in the original's metadata log, which was not compared (`PR-005`, fixed). The `deferred` rule let an agent re-home a live question to any resolving carrier, a scope reduction without a human (`PR-002`, fixed). The check fails closed on a missing map, a missing original file, and malformed rows. No secrets, identities, or outbound calls are involved; event payloads carry ids and E ids only.

### Step R4

- Checked: correctness against backlog `27nik-res48` Acceptance (omitted obligation refused; weaker same-target edge and multi-child edge tests; design states how each child keeps the condition, via OQ-01); anti-regression (existing callers and the matrix test pass no `original_text`, so behavior is unchanged; fixture default keeps the scripted happy path); KISS (one module, one validation hook, no new mechanism); right-sizing (five E-items, five scope paths); spec sync (amendment carried by `40bas-ted77`, now told about declined-only rows); release gate inheritance (`from_backlog: 27nik-res48`, `blocks_release: next`, `work_kind: bug`).
- Coordination with `54rus-hug83`: its policy gate sits immediately before Step D retirement; this plan's prerequisite check stays before Step A. Different blocks of `apply_split_graph_and_retire`, consistent with the plan's Scope check.
- Coordination with `80wip-kot49`: it reads `val.orchestrator_path`, `val.child_paths`, `val.coverage_mapping` after `val.valid` and does not change the `validate_split_set` call; the new `original_id6` keyword is set by this plan's E-03 and does not conflict. Orchestrator `37juk-joh93` ownership statement remains accurate.
- Validation not waived: every V-item still demands pasted output; review edits only added demands.

### Step S5

- Checked: OQ-01 and OQ-02 (both resolved, non-blocking, owner `plan author`) and the questions raised by findings.
- The deferred-row disposition question raised by `PR-002` is answered from repository evidence: OQ-02 already says an original deferral may keep "its existing carrier", and backlog `27nik-res48` requires preserving the original when coverage cannot be established. Keeping a declined row's own disposition is that rule applied to the 52-of-133 case; re-homing is refused. No human decision is needed and none is recorded in the outcome `questions[]`.
- Every finding is `FIXED`; no escalation is needed.

### Step S6

- Checked: whether review edits added or removed `E-*` or `V-*` items or changed `scope_paths` or `item_dependencies`. They did not. Edits changed wording and evidence demands inside existing items, added Findings F-05 and F-06, and extended the gate. A second read searched for stale wording ("carrier_index", "standard-library-only", "replace step 3", "Original plan bytes unchanged", "two new scripted-host tests") and found none. One pass is sufficient.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | Obligation inventory | `open_questions.unified_open_questions(repo_root, artifact_path, text, *, artifact_id=None, ...)`; `open_questions._resolve_artifact_id_for_oq` | E-02.2 passed no path and no `artifact_id`, so metadata-log (`v2`) questions could be silently omitted from the inventory, and `validate_split_set` had no original id6 input. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-02.2 adds `original_id6` and passes `artifact_id=original_id6`; E-03.2 passes it; F-05 and a `v2` test case added. |
| PR-002 | HIGH | IN-SCOPE | Map rule correctness | `check_engine._deferred_section_obligations` measured 52 of 133 pending deferred rows with only `Carrier-Declined`; `check_engine.evaluate_carrier_obligation` HANDOFF path | The `deferred` rule required a named carrier (refusing every split of a plan with a declined row) and let a question be re-homed to any resolving carrier (a scope change without a human). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-01.2/E-01.5 keep the original row's own disposition (same carrier set, or `-`), refuse re-homing and carrier-less rows; F-06, tests, and a spec-sync note to `40bas-ted77` added. |
| PR-003 | MEDIUM | IN-SCOPE | Executability | `review_split.render_split_authoring_prompt` emits step 3 only when `original_dependencies` is not none | "Replace step 3" would drop the `## Split coverage` instruction for an original with no dependencies, or misnumber steps. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-02.3 rewrites step 3 conditionally, adds the coverage step unconditionally with renumbering; V-02 checks both cases. |
| PR-004 | MEDIUM | IN-SCOPE | Prerequisite check | `review_split.apply_split_graph_and_retire` `cdecl == "listed"` filter; `artifact_meta.parse_item_dependencies_field` (`executed:preq01` gives `ipd`, structured edge keeps `plans`) | The per-child rule did not say how a non-`listed` child is treated, and exact `_edge_signature` equality would falsely refuse a structured `plans` edge against an equivalent `ipd` edge. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-02.1 specifies per-child sets, non-`listed` fails, plural type normalization via `artifact_meta._LEGACY_PLURAL_TO_TYPE`, and placement before Step A. |
| PR-005 | MEDIUM | IN-SCOPE | Tamper resistance | `runner_shared._run_post_review_split` `orig_meta_bytes`; `open_questions` `v2` questions live in `.aw/records/meta/<id6>.jsonl` | Only the plan file was compared after authoring; resolving a `v2` question in the original's log would shrink the inventory undetected. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-03.1 compares the metadata log too; E-04.3 and V-03 add a scripted test. |
| PR-006 | MEDIUM | IN-SCOPE | Anti-regression | `tests/test_review_split.py::test_scripted_host_r6_nogo_triggers_split_allowlists_paths_and_does_not_enqueue` uses `_build_valid_split_set` defaults | Once the runner passes `original_text`, the existing happy-path split test fails unless the fixture default carries a covering row; this was not stated. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-04.2 sets the default covering row and adds `original_text` validation cases; V-04 lists the affected existing tests. |
| PR-007 | LOW | IN-SCOPE | Interface clarity | Plan E-01.5 (old text `*, carrier_index=None`) | The `carrier_index` parameter had no stated purpose. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Removed; the corrected rule needs no carrier resolution. |
| PR-008 | LOW | IN-SCOPE | Evidence wiring | `runner_shared._run_post_review_split::_record_split_failure` signature (no mapping parameter) | E-03.3 required `coverage_mapping` in the failure event without saying how it reaches `_record_split_failure`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-03.3 adds the keyword, the call sites, and JSON list form. |
| PR-009 | LOW | IN-SCOPE | Execution contract | `steps/s7-finalize.md` gate requirements | The gate lacked never-push, the honesty rule wording, and worker versus standalone finalize ownership. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Gate paragraph extended. |
| PR-010 | LOW | IN-SCOPE | Accuracy | Plan E-01 (old text "standard-library-only") | The module imports first-party modules, so the phrase was false; an import of `review_split` would cycle. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-01 states the allowed imports and forbids importing `review_split` or `runner_shared`. |
| PR-011 | LOW | IN-SCOPE | Inventory precision | `ipd_lint.parse` `_flush_leaf` routes by section, keeping `other` leaves in `exec_leaves` | Malformed leaves would be inventoried or accepted as replacement items. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-01.3 and E-01.5 use only `kind == "E"` leaves. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | How may a split map an original deferred row that carried only `Carrier-Declined` or `Carrier-Evidence`? | `deferred` with Carrier `-`, keeping the original disposition. | Require a named carrier (refuses most real splits); accept any resolving carrier (allows re-homing). | OQ-02 "keep its existing carrier"; backlog `27nik-res48` Outcome; F-06 measurement. | yes |
| D-2 | Should the authoring agent's edits to the original's metadata log refuse the split? | Yes, by byte comparison with the existing `orig_meta_bytes` snapshot. | Compare only the plan file. | `v2` questions live in the log; same reasoning as F-03. | yes |
