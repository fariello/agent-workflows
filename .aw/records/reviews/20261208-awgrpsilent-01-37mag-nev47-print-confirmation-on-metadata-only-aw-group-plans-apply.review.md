---
subject: 37mag-nev47
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/37mag-nev47.jsonl; use `aw show 37mag-nev47`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 37mag-nev47

## Subject-Path

.aw/records/plans/pending/20261208-awgrpsilent-01-37mag-nev47-print-confirmation-on-metadata-only-aw-group-plans-apply.ipd.md

## Round 1

Pre-execution plan review conducted 2026-12-09 at `standard` tier against the current repository state. Structural preflight `aw ipd lint --phase author --agent` passed (exit 0, `outcome: clean`, 0 findings). All cited code, tests, documentation, and records (`agent_workflows/plans_refs.py`, `agent_workflows/cli.py`, `agent_workflows/result_types.py`, `agent_workflows/renderers.py`, `agent_workflows/agent_schema.py`, `agent_workflows/artifact_rename.py`, `agent_workflows/research_refs.py`, `tests/test_mutation_result_facts.py`, `tests/test_rename_group_machine_output.py`, `tests/test_plans_group_order_preservation.py`, `docs/cli-human-guide.md`, `docs/cli-agent-protocol.md`, and backlog `87riq-keb46`) were verified directly from repository files. Four findings (`PR-001`..`PR-004`) were identified, all with `Low` overall Remediation Risk, and fixed in place. Zero open blocking questions remain.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Goal` | Described backlog item `87riq-keb46` as "open" ("Graduate open backlog item `87riq-keb46`") | States "Implement graduated backlog item `87riq-keb46`" | Check R1 factual accuracy and Check P (`PR-003`) |
| `E-03` item 6 | Required asserting top-level `applied is True` on `--json` output | Specifies `payload["changes"][0]["kind"] == "update"` and `payload["changes"][0]["applied"] is True` on `--json` per `CommandResult.to_dict()`, and `rec["applied"] is True` and `rec["outcome"] == "clean"` on `--agent` per `CommandResult.to_agent_record()` | Check R1 & R2 test feasibility (`PR-002`) |
| `V-03`, `V-04` | Demanded `rg -n "inspect\.|getsource|ast\." tests/test_plans_group_confirmation.py` evidence in `V-03` while the command lives in `E-04` item 4 | Moved the `rg` evidence demand from `V-03` into `V-04` to match `E-04` item 4 | Check R2 E/V bijection alignment (`PR-004`) |
| `## Approval and execution gate` (`POST-GATE LIFECYCLE MOVE`) | Unconditionally instructed running `aw ipd finalize 37mag-nev47 ... --apply` | States unconditional finalize obligation with conditional runner (`aw oc run`/`aw agy run` self-finalizes; leave in `pending/`) vs. standalone (`aw ipd begin` + `aw ipd finalize`) ownership and forbids hand-`git mv` | Check R2 and S7 execution-contract gate requirement (`PR-001`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

- Checked: `.aw/records/meta/37mag-nev47.jsonl` (`plan_role: child`, `order: 1`, `set: awgrpsilent`, `from_backlog: 87riq-keb46`, `blocks_release: next`, `item_dependencies: none`, `work_kind: bug`, `priority: low`, 4 `scope_paths`), plan file (4 `E-*` items across 4 task groups, 4 `V-*` items, 1 resolved non-blocking open question `OQ-01`).

1. Yes - modifies human-mode CLI stdout for `aw group plans --apply` (without `--rename`) and same-path `aw rename plans --apply` in `agent_workflows/plans_refs.py::apply_renames`, updating two human-stdout contract tests (`tests/test_mutation_result_facts.py` and `tests/test_rename_group_machine_output.py`).
2. No - modifies human-mode print output in `agent_workflows/plans_refs.py` and three test files; does not modify private-data, commit, worktree-isolation, merge, or sandbox guards.
3. No - bounded 4-item plan touching 1 production function (`agent_workflows/plans_refs.py::apply_renames`) and 3 test files.
4. Yes - `scope_paths` in `.aw/records/meta/37mag-nev47.jsonl` lists all 4 modified files.
5. Yes - omitting the `emit_human` guard would corrupt `--json` and `--agent` machine output across callers of `aw group plans` and `aw rename plans`, and printing an unnormalized path would violate the no-absolute-path-leaks contract.

Tier: `standard`.

### Step R1

- Checked: `agent_workflows/plans_refs.py` (`apply_renames` L510-753, `run_set_assign` L788-900, `run_mv` L903-1080), `agent_workflows/cli.py` (`map_mutation_result_to_command_result` L18956-19114, `_run_noun_verb` L19117-19450), `agent_workflows/result_types.py` (`Change.to_dict` L264, `CommandResult.to_dict` L337-354, `CommandResult.to_agent_record` L356-420), `agent_workflows/renderers.py` (`JsonRenderer` L370-377), `agent_workflows/agent_schema.py` (`assert_valid_agent_record`), `agent_workflows/artifact_rename.py` (`run_group_generic`), `agent_workflows/research_refs.py` (`_apply_renames`), `tests/test_mutation_result_facts.py` (`test_human_stdout_byte_identical` L363-509), `tests/test_rename_group_machine_output.py` (`test_human_stdout_byte_identical` L727-821, `test_no_absolute_path_leaks` L829-853), `tests/test_plans_group_order_preservation.py`, `docs/cli-human-guide.md`, `docs/cli-agent-protocol.md`, and backlog `87riq-keb46` (`status: graduated`). Verified `E-02` item 1 (`.aw/records/plans/pending/...`) and item 2 (`.aw/records/plans/...`) both match their respective test files. Fixed the impossible top-level `--json` `applied` assertion in `E-03` item 6 (`PR-002`) and `87riq-keb46` graduated status wording (`PR-003`).

### Step R2

- Checked: E/V bijection (`E-01`..`E-04` map 1:1 to `V-01`..`V-04`, aligned `rg` evidence demand into `V-04` under `PR-004`), `scope_paths` (all 4 declared paths match planned changes), `item_dependencies: none`, concrete behavioral evidence and runtime-demonstration reachability in every `V-*` item, no hardcoded counts of live record trees, valid `Carrier-Declined` justifications in `## Deferred / out of scope`, execution contract in `## Approval and execution gate` (fixed unconditional `aw ipd finalize` wording under `PR-001`), and `aw ipd lint --phase author --agent` / `aw ipd lint --phase review-finalize --agent` (both clean, exit 0). Not an orchestrator (`plan_role: child`), so `IPD-S407`/`IPD-S408` do not apply.

### Step R3

- Checked: Confirmation output uses `_rel(p.old_path)` (`_core.repo_relative_posix(path, repo_root)`), preventing absolute/home path leaks (guarded by `E-03` item 1); output is strictly gated on `if emit_human:`, preventing stdout contamination of `--json` and `--agent` machine streams (`E-03` item 6); baseline file writes only to gitignored `.aw/state/37mag-nev47/`; no subprocesses, secrets, outbound calls, or privilege bypasses introduced.

### Step R4

- Checked: Minimal, cohesive change in `agent_workflows/plans_refs.py::apply_renames` reusing `_core.kebab(set_id)`, `_rel`, and `order_val` from `prepared` so the printed confirmation always matches the exact `Set` and `Order` written to `_set_order_events`; mirrors existing dry-run preview phrasing (`Set=<set_k> Order=<NN>`) and leaves the rename branch (`renamed <src_rel> -> <dst_rel>`), preview branch, and `MutationResult` unchanged; fast in-process P16 behavioral coverage in `E-03` covers single, batch, normalization, order formatting (`00`/`01`/`105`), `--rename` control, same-path `aw rename plans`, `--json`/`--agent`, and refusal silence; right-sizing (4 cohesive E-items across 4 declared paths; no split needed); truthful `## Spec / documentation sync` (`docs/cli-human-guide.md` and `docs/cli-agent-protocol.md` unaffected); both Mermaid diagrams (`erDiagram` and `flowchart TD`) match the normative text.

### Step S5

- Checked: Pre-existing open question `OQ-01` is non-blocking (`Blocking: no`), `Status: resolved`, `Owner: plan author`, and grounded in repository conventions (`plans_refs.py::apply_renames` and `test_rename_group_machine_output.py::test_no_absolute_path_leaks`). All four findings (`PR-001`..`PR-004`) have `Low` overall Remediation Risk and were fixed in place. Zero open or deferred findings remain, zero irreversible autonomous decisions were made, and zero human decisions are required.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | HIGH | IN-SCOPE | R2 Executability and S7 Execution Contract | `.aw/records/plans/pending/20261208-awgrpsilent-01-37mag-nev47-print-confirmation-on-metadata-only-aw-group-plans-apply.ipd.md:232` (`POST-GATE LIFECYCLE MOVE`), `.aw/system/workflows/plan-review/steps/r2-executability.md:59-62`, `.aw/system/workflows/plan-review/steps/s7-finalize.md:31-36` | `## Approval and execution gate` (`POST-GATE LIFECYCLE MOVE`) unconditionally instructed running `aw ipd finalize 37mag-nev47 --actor <agent/model> --message "<summary>" --apply` without distinguishing runner-driven execution (`aw oc run` / `aw agy run`, where the runner owns the begin receipt and self-finalizes and the plan stays in `pending/`) from standalone execution (`aw ipd begin` + `aw ipd finalize`, never hand-`git mv`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Rewrote `POST-GATE LIFECYCLE MOVE` in `## Approval and execution gate` to state the unconditional finalize obligation with conditional runner vs. standalone executor ownership and the explicit prohibition against hand-`git mv` to `.aw/records/plans/executed/` (recommendation strength: very strong). |
| PR-002 | HIGH | IN-SCOPE | R1 References and R2 Test Feasibility | `agent_workflows/result_types.py:337-354` (`CommandResult.to_dict`), `agent_workflows/result_types.py:410-413` (`CommandResult.to_agent_record`), `agent_workflows/cli.py:18997-19114` (`map_mutation_result_to_command_result`), plan `E-03` item 6 (`L78-79`) | `E-03` item 6 bullet 1 required asserting top-level `applied is True` on the `--json` payload. Verified directly: `CommandResult.to_dict()` (emitted by `--json`) has no top-level `"applied"` key and does not include `"applied"` in `"data"`; `"applied": True` lives on each `Change` dict in `payload["changes"]`, whereas top-level `"applied": True` is emitted on `--agent` via `CommandResult.to_agent_record()`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-03` item 6 to assert `payload["changes"][0]["kind"] == "update"` and `payload["changes"][0]["applied"] is True` on `--json`, and `rec["applied"] is True` and `rec["outcome"] == "clean"` alongside `assert_valid_agent_record(rec)` on `--agent` (recommendation strength: very strong). |
| PR-003 | LOW | IN-SCOPE | R1 Factual Accuracy and Check P Technical Writing | `.aw/records/backlog/graduated/20261123-awgrpsilent-01-87riq-keb46-group-plans-silent-success.backlog.md:3`, `.aw/records/meta/87riq-keb46.jsonl:3`, plan `## Goal` (`L12`) | `## Goal` referred to backlog item `87riq-keb46` as "open" ("Graduate open backlog item `87riq-keb46`"), whereas `87riq-keb46` is already at `status: graduated` in `.aw/records/backlog/graduated/`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Goal` to say "Implement graduated backlog item `87riq-keb46`" (recommendation strength: very strong). |
| PR-004 | LOW | IN-SCOPE | R2 E/V Bijection Alignment | `.aw/records/plans/pending/20261208-awgrpsilent-01-37mag-nev47-print-confirmation-on-metadata-only-aw-group-plans-apply.ipd.md:92,211,215` (`E-04` item 4, `V-03`, `V-04`), `.aw/system/workflows/plan-review/steps/r2-executability.md:4` | `E-04` item 4 runs `rg -n "inspect\.|getsource|ast\." tests/test_plans_group_confirmation.py`, but its evidence was demanded in `V-03` instead of `V-04`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Moved the `rg` evidence demand from `V-03` into `V-04` to match `E-04` item 4 cleanly (recommendation strength: strong). |
