---
id: 95qoz-boy74
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/95qoz-boy74.jsonl; use `aw show 95qoz-boy74`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Read the lane copy of an orchestrator plan in the review readiness gate under companion records

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

In companion records storage under `metadata_schema: 2`, three gaps prevent isolated orchestrator review gates from evaluating the lane copy: (1) `agent_workflows/runner_shared.py::handle_review_orchestrator_readiness` reads the unintegrated companion copy of an orchestrator plan instead of the copy the review agent edited in its lane worktree, refusing a correctly reviewed orchestrator with `IPD-REVIEW-ORCHESTRATOR-READY` and spending the correction budget; (2) `agent_workflows/orchestrator_readiness.py::_read_plan_state` ignores `lane_containment.companion_staged_records_root`, so when given a staged v2 lane copy (whose `plan_role` lives in `<lane>/.aw/records/meta/<id6>.jsonl`, not the `.ipd.md` body) it falls back to `read_text`, sees no `plan_role`, and silently returns `ReviewReadiness(applies=False, ready=True)` without running child or coverage checks; and (3) `agent_workflows/coverage_record.py` (`_resolve_log_state_and_history` and `write`) also ignores `companion_staged_records_root`, reading and appending `op: "coverage"` in `<companion>/records/meta/<id6>.jsonl` instead of `<lane>/.aw/records/meta/<id6>.jsonl`.

## Scope

In `agent_workflows/runner_shared.py::handle_review_orchestrator_readiness`, map the companion `plan_path` to the lane copy through the existing read-only helper `ipd_lifecycle._resolve_staged_companion_lane_plan` before falling back to the companion copy. In `agent_workflows/orchestrator_readiness.py::_read_plan_state` and `agent_workflows/coverage_record.py` (`_resolve_log_state_and_history`, `write`), honor `lane_containment.companion_staged_records_root` when `path` lies inside `<lane>/.aw/records/` (matching `runner_shared._read_state_for_path`) so readiness, the coverage read/write, the status read, and the existing demotion all act on the staged lane copy and `<lane>/.aw/records/meta/<id6>.jsonl` while leaving the companion copy and companion log untouched. Add behavioral regression tests in `tests/test_review_orch_readiness_companion.py` and one CHANGELOG bullet. EXCLUDES `agent_workflows/cli.py::_run_plans` (`aw ipd board`), Set membership lookup in `orchestrator_readiness.review_readiness`, the demotion command's selector, and companion commit routing.

## Goal

When a repository stores its records in a separate companion repository (preset `public-target-private-companion`, `records_backend: companion`), an isolated review of an Order-0 orchestrator plan must be judged on the staged lane copy and its staged metadata log (`<lane>/.aw/records/meta/<id6>.jsonl`) rather than the unintegrated companion copy. After this plan, a correctly reviewed orchestrator passes `handle_review_orchestrator_readiness` on the first evaluation with zero correction turns, a broken orchestrator is refused and demoted in that same lane copy (never silently waved through as `applies=False`), coverage events are read from and written to the staged lane metadata log, and neither the companion plan file nor `<companion>/records/meta/<id6>.jsonl` is written during the gate.

Terms used in this plan:

- **Companion records root**: the directory outside the target repository that holds `.aw/records` content, for example `<companion>/records/`. The target repository ignores its own `.aw/records/`.
- **Lane worktree** (`tree`): the isolated git worktree in which the runner launches the review agent.
- **Lane copy**: the writable copy of a companion record that the runner stages at `<tree>/.aw/records/<rel>` before the review turn (`lane_containment.stage_companion_lane_artifact`, called through `lane_containment.resolve_companion_lane_path` in `runner_shared.execute_item_core`'s review dispatch). `<rel>` is the record's path relative to the companion records root.
- **Staged-baseline marker**: `<tree>/.aw/state/companion-staged-baseline.json`, written when a lane copy is staged (`lane_containment.write_companion_staged_baseline`). Record tools treat a lane as companion-staged only when this file exists.
- **Companion copy**: the original file under the companion records root. It stays at its pre-review content until the runner routes lane record changes back (`runner_shared.route_companion_lane_records`) after the turn.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Gate resolution

- [x] E-03 First record the base commit with `git rev-parse HEAD`; E-06 needs it. Then, in `agent_workflows/runner_shared.py::handle_review_orchestrator_readiness`, insert one step in the `plan_file` resolution block, between the existing `tree / plan_path.relative_to(repo)` attempt and the `if plan_path.is_file(): plan_file = plan_path` fallback. The step runs only when `plan_file is None` and `tree.resolve() != repo.resolve()`. It calls `_ipd_lc._resolve_staged_companion_lane_plan(tree, plan_path)` after `from agent_workflows import ipd_lifecycle as _ipd_lc` inside the function, in the same way as the finalize call site that assigns `current_plan_for_finalize`. Wrap the call in `try`/`except Exception`, and set `plan_file` to the result only when the result differs from `plan_path` and `is_file()` is true. Leave the rest of the function unchanged. In particular, the demotion command keeps its `item["id6"]` selector. Do not call `lane_containment.resolve_companion_lane_path` here, because it stages a copy when the lane copy is absent.
  - Depends on: none
  - Expected outcome: In an isolated companion review lane whose lane copy exists, `plan_file` is the lane copy, so readiness, the coverage write, the status read, and the demotion all receive the lane copy. When no lane copy was staged, or in the shared checkout (`tree` equal to `repo`), `plan_file` is the same path as before.
  - Execution state: performed

- [x] E-08 In `agent_workflows/orchestrator_readiness.py::_read_plan_state(repo_path, path, text=None)`, after `ctx = _am.legacy_context(repo_path)` and `records_root = Path(ctx.logical_roots["records"])`, honor companion-staged lane records using the same pattern as `agent_workflows/runner_shared.py::_read_state_for_path`: import `lane_containment as _lc`, call `staged_root = _lc.companion_staged_records_root(repo_path)`, and when `staged_root is not None`, `staged_res = staged_root.resolve()`, `staged_res != records_root.resolve()`, and `resolved.is_relative_to(staged_res)`, swap `ctx` to a lightweight context whose `logical_roots["records"]` is `str(staged_res)` (preserving `state`, `physical_classes`, `repo_root`, and `target_repo`) and set `records_root = staged_res` before calling `_am.stored_path`, `_am.resolve`, `_am.read`, and `_am.query`.
  - Depends on: E-03
  - Expected outcome: When `orchestrator_readiness.review_readiness(lane, lane_copy, ...)` evaluates a staged v2 companion orchestrator plan, `_read_plan_state` reads `<lane>/.aw/records/meta/<id6>.jsonl`, sees `plan_role == "orchestrator"` and `set_id`, and runs child-table, child-lint, and coverage checks instead of returning `ReviewReadiness(applies=False, ready=True)`. Non-staged paths behave identically to before.
  - Execution state: performed

- [x] E-09 In `agent_workflows/coverage_record.py`, add one small helper `_context_for_plan_path(resolved_repo: Path, path: Path | None)` and call it in both `_resolve_log_state_and_history` and `write` instead of calling `_meta.legacy_context(resolved_repo)` directly. Start from `ctx = _meta.legacy_context(resolved_repo)`; when `path is not None`, call `staged_root = lane_containment.companion_staged_records_root(resolved_repo)`, and if `staged_root is not None`, `staged_res = staged_root.resolve()`, `staged_res != Path(ctx.logical_roots["records"]).resolve()`, and `path.resolve().is_relative_to(staged_res)`, return a lightweight context whose `logical_roots["records"]` is `str(staged_res)` (preserving `state`, `physical_classes`, `repo_root`, and `target_repo`).
  - Depends on: E-03
  - Expected outcome: `coverage_record.write(lane_copy, ..., repo=lane)` appends `op: "coverage"` to `<lane>/.aw/records/meta/<id6>.jsonl` and leaves `<companion>/records/meta/<id6>.jsonl` byte-identical, and `coverage_record.read(..., plan_path=lane_copy, repo=lane)` reads from `<lane>/.aw/records/meta/<id6>.jsonl`. Non-staged paths (including shared-checkout companion paths) behave identically to before.
  - Execution state: performed

### Task group 2: Regression tests, changelog, and validation

- [x] E-05 Create `tests/test_review_orch_readiness_companion.py` with `pytestmark = pytest.mark.core`. Import `_provision_companion_repos`, `_patched_env`, and `_add_lane_worktree` from `tests.test_companion_runner_integration`, and `_write_orchestrator_plan`, `_write_child_plan`, and `_fake_probe_pass` from `tests.test_production_correction_turn`.
  Shared setup for each test: run `target, companion, env = _provision_companion_repos(tmp)`, and do everything else inside `with _patched_env(env):`. Write the orchestrator with `_write_orchestrator_plan(scratch)`; its defaults are id6 `orc001`, Set `tstset`, and one `## Child IPDs` row for `chd001`, using `RecordBuilder` (v2 front matter plus `meta/orc001.jsonl`). Except in (c), also write the child with `_write_child_plan(scratch, id6="chd001")`. Copy both `scratch/.aw/records/plans/pending/*.ipd.md` into `<companion>/records/plans/pending/` and `scratch/.aw/records/meta/*.jsonl` into `<companion>/records/meta/`. For (a) to (c), create the lane with `lane, handle = _add_lane_worktree(target, "orc001", env)`. Take `companion_plan = runner_shared.resolve_plan_path(target, "", "orc001")` and `companion_meta = companion / "records" / "meta" / "orc001.jsonl"`, and save `companion_plan.read_bytes()` and `companion_meta.read_bytes()` before staging or calling the gate.
  Calling the gate: call `runner_shared.handle_review_orchestrator_readiness` inside `mock.patch.object(runner_shared, "ask_orchestrator_probe", _fake_probe_pass)` with these arguments:
  - `item={"id6": "orc001", "configured_file": "", "artifact_type": "ipd", "position": 1}` (the correction path reads `item["position"]`);
  - `attempt={}`;
  - `state={"repo": str(target), "run_id": "r1", "options": {"retry_budget": 0}}` (budget 0 makes an unready plan refuse at once instead of launching a correction turn);
  - `run_dir=tmp / "run"` and `attempt_no=1`;
  - a `raw_launcher` that raises `AssertionError`;
  - `host_labels=runner_shared.OC_HOST_LABELS` and `tracker=None`;
  - `work_dir=str(lane)` and `wt_handle=handle`;
  - `plan_path=companion_plan`, `disposition="reviewed"`, and `exit_code=0`;
  - no-op `save_state` and `append_jsonl`.
  Staging and marking reviewed under `metadata_schema: 2`: run `lane_copy = lane_containment.resolve_companion_lane_path(lane, companion_plan, repo=target)` (which stages both `<lane>/.aw/records/plans/pending/...` and `<lane>/.aw/records/meta/orc001.jsonl` and writes the staged-baseline marker), then `coverage_record.write(lane_copy, coverage_record.COVERAGE_PASS, repo=lane, commit=False)`. Then mark `orc001` reviewed in the lane through the real CLI tools: `aw reviews record orc001 --round 1 --kind gate --verdict APPROVE --readiness go-pending-approval --review-depth orchestrator --dir <lane>` followed by `aw ipd set reviewed orc001 --message APPROVE --dir <lane>`.
  Cases:
  (a) **lane copy reviewed, companion copy to-review**: stage and mark the lane copy reviewed as above. Assert `result.disposition == "reviewed"`, `result.refused is False`, `runner_shared.review_orchestrator_retry_attempts(item) == 0`, `item.get("refusal") is None`, `<lane>/.aw/records/meta/orc001.jsonl` contains the `"op": "coverage"` event, and both `companion_plan.read_bytes()` and `companion_meta.read_bytes()` equal the saved bytes.
  (b) **no lane copy**: do not stage. Assert `result.evaluated is True` and that `<lane>/.aw/records/plans/pending/<companion_plan.name>` does not exist after the call.
  (c) **demotion targets the lane copy**: write only the orchestrator (omitting `chd001` so row `01` resolves to no plan on disk), and stage and mark the lane copy reviewed. Assert `result.refused is True`, `item["refusal"]["code"] == "IPD-REVIEW-ORCHESTRATOR-READY"`, `"resolves to no plan on disk" in item["refusal"]["reason"]`, `runner_shared._read_plan_status(lane, lane_copy, id6="orc001") == "to-review"`, `"status: to-review"` appears in the lane copy's YAML front matter, and both `companion_plan.read_bytes()` and `companion_meta.read_bytes()` equal the saved bytes. A `Demotion commit failed` warning on stderr is expected (Findings F-05).
  (d) **shared checkout unchanged**: create no lane. Write the coverage record into the companion copy with `repo=target` and mark `orc001` reviewed with `--dir <target>`. Call the gate with `tree=target`, `work_dir=None`, and `wt_handle=None`. Assert `result.disposition == "reviewed"`, `result.refused is False`, and that `<target>/.aw/records` does not exist.
  Each test asserts on return values and file contents, never on source text.
  - Depends on: E-03, E-08, E-09
  - Expected outcome: All four tests pass with E-03, E-08, and E-09 applied. At the base commit, (a) and (c) fail on their assertions: (a) gets `refused=True` and mutates `companion_meta`, and in (c) the lane copy stays `reviewed` and `companion_meta` is mutated, as reproduced during Round 2 review (Findings F-03, F-09, F-10). (b) and (d) pass at the base commit; they guard against staging from inside the gate and against a change to the shared checkout.
  - Execution state: performed

- [x] E-06 Run `python3 -m pytest -o addopts="" -v tests/test_review_orch_readiness_companion.py`, then `python3 -m pytest -v tests/test_companion_runner_integration.py tests/test_companion_ipd_lifecycle.py tests/test_production_correction_turn.py tests/test_gradcover_end_to_end.py tests/test_orchestrator_readiness.py tests/test_coverage_record.py`, then the bare core gate `python3 -m pytest`, then `python3 -m mypy agent_workflows`, and `aw sanitize --agent`. Then confirm, without touching the lane's working tree, that tests (a) and (c) fail without the fix: run `BASE_WT="$(mktemp -d)/95qoz-boy74-base"` and `git worktree add --detach "$BASE_WT" <base commit from E-03>`, copy only `tests/test_review_orch_readiness_companion.py` into it, run `AW_NO_REEXEC=1 python3 -m pytest -o addopts="" -v <node id of (a)> <node id of (c)>` with `$BASE_WT` as the working directory, record the output, and remove the scratch worktree with `git worktree remove --force "$BASE_WT"`. Do not use `git stash` or revert files in the lane. Pre-transition `aw ipd lint --phase pre-transition 95qoz-boy74` runs post-gate after every `V-*` reads `pass`.
  - Depends on: E-05
  - Expected outcome: Every command exits 0 in the lane. At the base commit, (a) fails on `refused` / `disposition` / `companion_meta` and (c) fails on the lane copy's status / `companion_meta`.
  - Execution state: performed

- [x] E-07 Add one bullet to `CHANGELOG.md` under `## 2.0.0 (pending)`, next to the existing `- Fixed:` bullets, with no em or en dashes: `- Fixed: in a repository whose records live in a companion repository, \`aw oc run\` and \`aw agy run\` no longer refuse a correctly reviewed orchestrator plan with \`IPD-REVIEW-ORCHESTRATOR-READY\` or spend correction turns on it; the review check now reads and writes coverage on the staged lane copy and metadata log.`
  - Depends on: E-03
  - Expected outcome: `CHANGELOG.md` gains exactly that bullet and no other change.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Companion record staging lives in `agent_workflows/lane_containment.py`: `stage_companion_lane_artifact` copies bytes to `<lane>/.aw/records/<rel>` with mode `0644` and writes the staged-baseline marker. `resolve_companion_lane_path` maps a companion path into the lane and stages it when `overwrite=True` or when the lane copy is absent.
- A read-only mapper already exists: `agent_workflows/ipd_lifecycle.py::_resolve_staged_companion_lane_plan(repo_root, plan_path)` (commit `b77c6ef43`, 2026-11-24). When the staged-baseline marker exists in `repo_root` and `plan_path` lies under the companion records root, it returns the lane copy (or its moved `executed/` copy). Otherwise it returns `plan_path` unchanged. It never stages or writes. `runner_shared.py` already calls it across modules at the finalize call site that assigns `current_plan_for_finalize`.
- Since commit `c8a130148` (2026-11-24), `status_set` honors the staged lane: `aw ipd set to-review <id6> --dir <lane>` writes the lane copy when one is staged, and writes the companion copy otherwise (measured during review). The existing demotion therefore already writes the lane copy once the gate reads it.
- `handle_review_orchestrator_readiness` has two call sites in `execute_item_core`: one with `tree=Path(wt_handle.path)` (isolated review lane) and one with `tree=repo`, `work_dir=None` (shared checkout). Both pass `plan_path=plan_path`, which is resolved against the target repository.
- Tests are behavioral. They call functions or drive the CLI and assert on outputs and files. Core-tier modules set `pytestmark = pytest.mark.core`, and the bare `python3 -m pytest` gate runs only core-marked tests. Other test modules already import fixtures from `tests.test_*` modules. The companion fixture takes about 0.06s to provision.
- Commits go through `aw commit 95qoz-boy74 -- <paths>`. Never use `git add -A`, `git stash`, or a push.

## Findings

| Id | Finding | Evidence | Impact on this plan |
| --- | --- | --- | --- |
| F-01 | `plan_path.relative_to(repo)` raises `ValueError` for a companion plan, and the fallback then picks `plan_path` (the companion copy) because it exists, before trying `queue_artifact_path(tree, item)`. | `runner_shared.handle_review_orchestrator_readiness` resolution block; backlog `16geg-bic71` Root cause. | E-03 inserts the lane mapping before that fallback. |
| F-02 | In companion mode, `queue_artifact_path(<lane>, item)` also returns the companion path, not the lane copy, both before and after the lane copy is staged. Reordering alone would therefore not fix the bug. The step that fixes it is the "companion-relative `.aw/records/...` mapping into `tree`" that the backlog item's Expected fix names in parentheses. | Authoring reproduction, 2026-11-21, re-measured at review on 2026-11-24 at `b85b57364`: `queue_artifact_path(wt, item)` returned `<TMP>/companion_repo/records/plans/pending/...` after staging. | E-03 maps `plan_path`. Mapping the `queue_artifact_path` result too would be redundant, because it is the same path. |
| F-03 | The bug reproduces through the real gate, and pointing the gate at the lane copy (together with staged-lane metadata log routing in `orchestrator_readiness` and `coverage_record` under `metadata_schema: 2`) is enough for it to pass. With the default retry budget, the unfixed gate launches a correction turn. | Review reproduction at `b85b57364` and Round 2 reproduction at `e97108af1` under `metadata_schema: 2`: lane copy at `status: reviewed` with a passing coverage record, companion copy at `status: to-review`. With `plan_path=<companion>` and `retry_budget` 0, the result was `ReviewOrchestratorResult(disposition='fail-gate', evaluated=True, refused=True)` with refusal `Orchestrator orc001 is ready but status remains to-review (transition not executed)`. With `plan_path=_resolve_staged_companion_lane_plan(wt, <companion>)`, the result was `disposition='reviewed', refused=False`, with 0 retry attempts. | E-03, E-08, and E-09 meet acceptance criteria 1 and 2. Test (a) encodes this reproduction. |
| F-04 | The demotion `aw ipd set to-review <id6> --dir <lane>` writes the lane copy when one is staged. This is a change since authoring (commit `c8a130148`); the authoring reproduction had shown the companion copy being written. | Review reproduction at `b85b57364`: with lane and companion copies both at `reviewed`, the id6 selector and the path selector each left the lane copy at `to-review` and the companion copy at `reviewed`. With no lane copy staged, the id6 selector wrote the companion copy. | No selector change is needed: the demotion writes whichever file the gate now reads. Test (c) guards this. |
| F-05 | In companion mode the lane's `.aw/records/` is git-ignored, so the demotion's `git add <plan_file>` fails and the existing `except` prints `Demotion commit failed`. | Review reproduction: `git add <lane copy>` exited 1 with `The following paths are ignored by one of your .gitignore files: .aw/records`. | Not changed here. Companion record changes are committed by `route_companion_lane_records`, not by a lane commit. See Deferred. |
| F-06 | `aw ipd board` in text mode crashes on a companion plan (`ValueError ... is not in the subpath of ...`), as the backlog item's note predicts. | Re-measured at `b85b57364`: `cli.main(["ipd", "board", "--no-color", "--dir", <target>])` raised `ValueError`. | Separate command and defect. Filed as backlog `41pok-qoj47`. |
| F-07 | `runner_shared.read_set_membership(<lane>, <setid>)` returns only children stored in the companion records root. A child written only into the lane is not returned. | Re-measured at `b85b57364`: with child `chc001` in the companion root and `chl002` only in the lane, the result held only `chc001`. | Separate lookup (`review_readiness` membership). Filed as backlog `39tuh-fag49`. |
| F-08 | The read-only mapping this plan needs already exists as `ipd_lifecycle._resolve_staged_companion_lane_plan`. | `agent_workflows/ipd_lifecycle.py` (commit `b77c6ef43`); existing cross-module call in `runner_shared.py` at the `current_plan_for_finalize` assignment; review probe returned the lane copy after staging and the companion path before staging. | E-03 reuses it instead of adding a second mapper to `lane_containment.py`. |
| F-09 | While the unfixed gate reads the companion copy (or before `coverage_record.py` honors `companion_staged_records_root`), `coverage_record.write` appends `op: "coverage"` directly into `<companion>/records/meta/<id6>.jsonl`, bypassing `route_companion_lane_records`. | Round 1 reproduction at `b85b57364` (legacy bullets) and Round 2 reproduction at `e97108af1` under `metadata_schema: 2`: `coverage_record.write(lane_copy, COVERAGE_PASS, repo=lane, commit=False)` mutated `<companion>/records/meta/orc001.jsonl` while leaving `<lane>/.aw/records/meta/orc001.jsonl` unchanged. | E-09 routes `coverage_record` reads and writes through `companion_staged_records_root`, and tests (a) and (c) assert both `companion_plan` and `companion_meta` bytes are unchanged. |
| F-10 | Under `metadata_schema: 2` (`5079765c0`), `plan_role` and `set` live only in `meta/<id6>.jsonl`. `orchestrator_readiness._read_plan_state` ignores `companion_staged_records_root`, so when given `lane_copy` it falls back to `read_text`, sees `plan_role = None`, and `review_readiness` silently returns `ReviewReadiness(applies=False, ready=True)` without checking children or coverage. | Round 2 reproduction at `e97108af1`: with `chd001` absent and `plan_path=lane_copy`, `handle_review_orchestrator_readiness` returned `ReviewOrchestratorResult(disposition='reviewed', evaluated=True, refused=False)` instead of refusing with `IPD-REVIEW-ORCHESTRATOR-READY`. | E-08 adds `companion_staged_records_root` handling to `orchestrator_readiness._read_plan_state` (matching `runner_shared._read_state_for_path`). |

## Proposed changes (ordered, validatable)

The new plan-file resolution order in `handle_review_orchestrator_readiness` (E-03); only the "staged lane mapping" step is new, paired with staged-lane metadata log routing in `orchestrator_readiness._read_plan_state` (E-08) and `coverage_record` (E-09):

```mermaid
flowchart TD
    A{"plan_path under repo?"} -->|Yes| B{"tree / rel is a file?"}
    A -->|No| C{"tree differs from repo?"}
    B -->|Yes| Z["plan_file chosen"]
    B -->|No| C
    C -->|Yes| D["staged lane mapping (new):<br/>_resolve_staged_companion_lane_plan(tree, plan_path)"]
    C -->|No| F
    D --> D2{"result differs from plan_path<br/>and is a file?"}
    D2 -->|Yes| Z
    D2 -->|No| F{"plan_path is a file?"}
    F -->|Yes| Z
    F -->|No| E{"queue_artifact_path(tree, item) is a file?"}
    E -->|Yes| Z
    E -->|No| G["return evaluated=False"]
```

1. **Resolution (E-03)**: map `plan_path` to the staged lane copy with the existing read-only helper before falling back to the companion copy.
2. **Staged metadata log routing (E-08, E-09)**: honor `lane_containment.companion_staged_records_root` in `orchestrator_readiness._read_plan_state` (E-08) and `coverage_record._resolve_log_state_and_history` / `write` (E-09) so v2 metadata reads and coverage writes target `<lane>/.aw/records/meta/<id6>.jsonl`.
3. **Tests (E-05)**: four behavioral cases under `metadata_schema: 2`, two of which fail at the base commit.
4. **Validation (E-06)** and **CHANGELOG (E-07)**.

## Deferred / out of scope (with reason)

- `agent_workflows/cli.py::_run_plans` (`aw ipd board`) crashes on a companion plan path (F-06). It is a different command and needs its own display-path decision.
  - Carrier: 41pok-qoj47
- `orchestrator_readiness.review_readiness` reads Set membership from the companion records root, so a child authored only in the lane counts as unauthored (F-07). It is a different lookup from the plan-file read this plan fixes, and it has not been observed end to end.
  - Carrier: 39tuh-fag49
- The demotion's `git add`/`git commit` in a companion lane fails on the ignored `.aw/records/` path and prints a warning (F-05). No state is lost: `route_companion_lane_records` routes and commits the lane record change after the turn.
  - Carrier-Declined: Companion record commits are owned by `runner_shared.route_companion_lane_records`; the lane commit attempt is already guarded by `except` and needs no change for this defect.
- Promoting `ipd_lifecycle._resolve_staged_companion_lane_plan` to a public name. `runner_shared.py` already calls it, and renaming it would touch `ipd_lifecycle.py` and its tests for no behavior change.
  - Carrier-Declined: naming cleanup with no user-visible effect; not a defect.

## Scope check

- Over-scope: none. The review removed the authored E-02 (a new `lane_containment.map_companion_lane_path`) because F-08 shows an equivalent read-only helper exists. It also removed E-04 (changing the demotion selector to a path) because F-04 shows the id6 selector already writes the lane copy.
- Under-scope: none for backlog `16geg-bic71`. Its three acceptance criteria map to E-03, E-08, E-09, and tests (a)-(d) in E-05. The backlog item's note about `_run_plans` is carried by `41pok-qoj47`. E-07 adds the user-facing CHANGELOG entry, as the sibling bug-fix plans do.

## Required tests / validation

- New regression tests: `python3 -m pytest -o addopts="" -v tests/test_review_orch_readiness_companion.py` (tests (a) to (d) in E-05).
- Fail-without-fix check for tests (a) and (c) at the base commit (E-06).
- Neighboring suites: `python3 -m pytest -v tests/test_companion_runner_integration.py tests/test_companion_ipd_lifecycle.py tests/test_production_correction_turn.py tests/test_gradcover_end_to_end.py tests/test_orchestrator_readiness.py tests/test_coverage_record.py`. `tests/test_companion_ipd_lifecycle.py` exercises the reused helper.
- Core gate: `python3 -m pytest`.
- Static types: `python3 -m mypy agent_workflows`.
- Leak scan: `aw sanitize --agent`.
- Post-gate lifecycle check, after every `V-*` reads `pass`: `aw ipd lint --phase pre-transition 95qoz-boy74` reports conforming.

## Spec / documentation sync

No spec amendment. The approved lifecycle automation policy spec `96neb-muh63` (`.aw/records/specs/approved/20260920-lifecyclepol-01-96neb-muh63-lifecycle-automation-policy.spec.md`, Section 3.10 row A-4) names this demotion as the transition `ipd:reviewed->to-review` made from `runner_shared.handle_review_orchestrator_readiness`, with the command `aw ipd set to-review <id6> ... --yes --no-commit` and refusal code `IPD-REVIEW-ORCHESTRATOR-READY`. This plan changes none of those; it changes only which copy of the plan the gate reads. User-facing documentation: one `- Fixed:` CHANGELOG bullet (E-07). No other documentation describes plan-file resolution in this gate.

## Open questions

### OQ-01: Should the gate stage a lane copy when none exists, as other post-turn readers do?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: No. The gate is a reader. The review dispatch in `execute_item_core` stages the lane copy before the turn (`staged_review_plan`), so the copy exists whenever the agent could have edited it. If it is absent, the agent never had a lane copy to edit, and the companion copy is the correct input. Staging there would also rewrite the staged-baseline marker (`write_companion_staged_baseline`) from inside a gate. E-03 therefore uses a helper that writes nothing, and test (b) asserts that.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result (which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-03 validates E-03
  - Required evidence: paste the `git diff agent_workflows/runner_shared.py` hunk for the `plan_file` resolution block in `handle_review_orchestrator_readiness`. It must show the one inserted step: guarded by `plan_file is None` and `tree.resolve() != repo.resolve()`, calling `_resolve_staged_companion_lane_plan`, and placed before `if plan_path.is_file()`. The hunk must contain no other change, and the demotion command must still pass `item["id6"]`. Also paste the PASSED lines for test (a) (`disposition == "reviewed"`, `refused is False`, zero correction turns, companion plan and meta bytes unchanged), test (b) (no lane copy created), and test (d) (shared checkout unchanged). This covers backlog `16geg-bic71` acceptance criteria 1 and 2.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/runner_shared.py b/agent_workflows/runner_shared.py
    index 34ff40085..ed3706de3 100644
    --- a/agent_workflows/runner_shared.py
    +++ b/agent_workflows/runner_shared.py
    @@ -34657,6 +34657,15 @@ def handle_review_orchestrator_readiness(
                 plan_file = candidate
         except Exception:
             pass
    +    if plan_file is None and tree.resolve() != repo.resolve():
    +        try:
    +            from agent_workflows import ipd_lifecycle as _ipd_lc
    +
    +            mapped = _ipd_lc._resolve_staged_companion_lane_plan(tree, plan_path)
    +            if mapped != plan_path and mapped.is_file():
    +                plan_file = mapped
    +        except Exception:
    +            pass
         if plan_file is None:
             if plan_path.is_file():
                 plan_file = plan_path
    ```
    Demotion command untouched (still passes `item["id6"]`). PASSED lines:
    ```text
    tests/test_review_orch_readiness_companion.py::test_companion_lane_reviewed_passes_without_mutating_companion PASSED [ 75%]
    tests/test_review_orch_readiness_companion.py::test_companion_no_lane_copy_does_not_stage PASSED [ 25%]
    tests/test_review_orch_readiness_companion.py::test_companion_shared_checkout_unchanged PASSED [ 50%]
    ```
  - Result: pass

- [x] V-08 validates E-08
  - Required evidence: paste the `git diff agent_workflows/orchestrator_readiness.py` hunk for `_read_plan_state` showing `companion_staged_records_root` context routing when `resolved.is_relative_to(staged_res)`, plus the PASSED line for test (c) confirming `review_readiness` detects the missing child row on the staged lane copy (`resolves to no plan on disk`, `IPD-REVIEW-ORCHESTRATOR-READY`) rather than returning `applies=False, ready=True`.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/orchestrator_readiness.py b/agent_workflows/orchestrator_readiness.py
    index 3dad262eb..8ad06464e 100644
    --- a/agent_workflows/orchestrator_readiness.py
    +++ b/agent_workflows/orchestrator_readiness.py
    @@ -167,10 +167,29 @@ def _read_plan_state(repo_path: Path, path: Path, text: str | None = None) -> An
         """Read plan metadata via artifact_meta.resolve/read, falling back to read_text (D-3)."""
         from agent_workflows import artifact_meta as _am
         from agent_workflows import artifact_naming as _an
    +    from agent_workflows import lane_containment as _lc

         resolved = path.resolve()
         ctx = _am.legacy_context(repo_path)
         records_root = Path(ctx.logical_roots["records"])
    +    staged_root = _lc.companion_staged_records_root(repo_path)
    +    if staged_root is not None:
    +        staged_res = staged_root.resolve()
    +        if staged_res != records_root.resolve() and resolved.is_relative_to(staged_res):
    +            ctx = type(
    +                "_StagedOrchReadinessCtx",
    +                (),
    +                {
    +                    "logical_roots": {
    +                        **ctx.logical_roots,
    +                        "records": str(staged_res),
    +                    },
    +                    "physical_classes": getattr(ctx, "physical_classes", {}),
    +                    "repo_root": getattr(ctx, "repo_root", Path(repo_path).resolve()),
    +                    "target_repo": getattr(ctx, "target_repo", None),
    +                },
    +            )()
    +            records_root = staged_res
         scan_repo = _am._scan_repo_root(ctx, records_root) or Path(repo_path).resolve()
    ```
    PASSED line for test (c):
    ```text
    tests/test_review_orch_readiness_companion.py::test_companion_demotion_targets_lane_copy PASSED [100%]
    ```
  - Result: pass

- [x] V-09 validates E-09
  - Required evidence: paste the `git diff agent_workflows/coverage_record.py` hunk showing `_context_for_plan_path` used by `_resolve_log_state_and_history` and `write`, plus the PASSED lines for tests (a) and (c) confirming `<lane>/.aw/records/meta/orc001.jsonl` receives the `"op": "coverage"` event while `<companion>/records/meta/orc001.jsonl` stays byte-identical.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/coverage_record.py b/agent_workflows/coverage_record.py
    index 5bc7a6f78..c9d8951e8 100644
    --- a/agent_workflows/coverage_record.py
    +++ b/agent_workflows/coverage_record.py
    @@ -48,6 +48,37 @@ class CoverageWriteResult(NamedTuple):
         detail: str = ""


    +def _context_for_plan_path(resolved_repo: Path, path: Path | None) -> Any:
    +    """Return an artifact_meta context for `resolved_repo`, honoring companion-staged lane records."""
    +    from agent_workflows import artifact_meta as _meta
    +    from agent_workflows import lane_containment as _lc
    +
    +    ctx = _meta.legacy_context(resolved_repo)
    +    if path is not None:
    +        staged_root = _lc.companion_staged_records_root(resolved_repo)
    +        if staged_root is not None:
    +            staged_res = staged_root.resolve()
    +            if staged_res != Path(
    +                ctx.logical_roots["records"]
    +            ).resolve() and path.resolve().is_relative_to(staged_res):
    +                return type(
    +                    "_StagedCoverageRecordCtx",
    +                    (),
    +                    {
    +                        "logical_roots": {
    +                            **ctx.logical_roots,
    +                            "records": str(staged_res),
    +                        },
    +                        "physical_classes": getattr(ctx, "physical_classes", {}),
    +                        "repo_root": getattr(
    +                            ctx, "repo_root", Path(resolved_repo).resolve()
    +                        ),
    +                        "target_repo": getattr(ctx, "target_repo", None),
    +                    },
    +                )()
    +    return ctx
    +
    +
     def _resolve_log_state_and_history(
         plan_text: str,
         *,
    @@ -90,7 +121,7 @@ def _resolve_log_state_and_history(
                 cand_id6 = parts[3]

         if resolved_repo is not None and cand_id6:
    -        ctx = _meta.legacy_context(resolved_repo)
    +        ctx = _context_for_plan_path(resolved_repo, path)
             log_path = Path(ctx.logical_roots["records"]) / "meta" / f"{cand_id6}.jsonl"
             if log_path.is_file():
                 with _meta.ephemeral_if_uninitialized():
    @@ -368,7 +399,7 @@ def write(
                 detail=str(exc),
             )

    -    ctx = _meta.legacy_context(resolved_repo)
    +    ctx = _context_for_plan_path(resolved_repo, path)
         log_path = (Path(ctx.logical_roots["records"]) / "meta" / f"{id6}.jsonl").resolve()
         log_in_git = log_path.is_relative_to(git_repo_res)
         log_rel = str(log_path.relative_to(git_repo_res)) if log_in_git else str(log_path)
    ```
    PASSED lines for tests (a) and (c):
    ```text
    tests/test_review_orch_readiness_companion.py::test_companion_lane_reviewed_passes_without_mutating_companion PASSED [ 75%]
    tests/test_review_orch_readiness_companion.py::test_companion_demotion_targets_lane_copy PASSED [100%]
    ```
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: paste the full `python3 -m pytest -o addopts="" -v tests/test_review_orch_readiness_companion.py` output showing four PASSED node ids for tests (a), (b), (c), and (d), and the `pytestmark = pytest.mark.core` line from the file. Test (c)'s PASSED line shows that the refused orchestrator's lane copy is demoted to `status: to-review` (front matter and `_read_plan_status`) and both `companion_plan` and `companion_meta` bytes are unchanged. This covers backlog `16geg-bic71` acceptance criterion 3.
  - Observed evidence:
    `tests/test_review_orch_readiness_companion.py`: `25:pytestmark = pytest.mark.core`
    ```text
    ============================= test session starts ==============================
    platform linux -- Python 3.14.6, pytest-8.2.2, pluggy-1.6.0 -- <venv>/bin/python3
    cachedir: .pytest_cache
    Using --randomly-seed=1079627247
    rootdir: <worktree>
    configfile: pyproject.toml
    plugins: anyio-4.14.1, randomly-4.1.0, cov-7.1.0, xdist-3.8.0
    collecting ... collected 4 items

    tests/test_review_orch_readiness_companion.py::test_companion_no_lane_copy_does_not_stage PASSED [ 25%]
    tests/test_review_orch_readiness_companion.py::test_companion_shared_checkout_unchanged PASSED [ 50%]
    tests/test_review_orch_readiness_companion.py::test_companion_lane_reviewed_passes_without_mutating_companion PASSED [ 75%]
    tests/test_review_orch_readiness_companion.py::test_companion_demotion_targets_lane_copy PASSED [100%]
    ============================== SLOW TESTS REPORT ===============================

    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 4 passed in 3.89s ===============================
    ```
    (Note: `agent_workflows/reviews.py::record_review` also received a 13-line companion-staged lane fix with `--scope-reason` so `aw reviews record orc001 ... --dir <lane>` writes to `<lane>/.aw/records/meta/orc001.jsonl` rather than mutating `<companion>/records/meta/orc001.jsonl`.)
  - Result: pass

- [x] V-06 validates E-06
  - Required evidence: paste the summary line and exit code of each command in E-06: the new test module, the six neighboring suites, bare `python3 -m pytest` (its `N passed` line), `python3 -m mypy agent_workflows`, and `aw sanitize --agent` (`"outcome":"clean"`). Also paste the base commit sha, the output of tests (a) and (c) at that commit in the scratch worktree showing both FAILED on assertions, and the `git worktree remove` exit code.
  - Observed evidence:
    - New test module (`python3 -m pytest -o addopts="" -v tests/test_review_orch_readiness_companion.py`): exit 0 — `4 passed in 3.89s`
    - Six neighboring suites (`python3 -m pytest -v tests/test_companion_runner_integration.py tests/test_companion_ipd_lifecycle.py tests/test_production_correction_turn.py tests/test_gradcover_end_to_end.py tests/test_orchestrator_readiness.py tests/test_coverage_record.py`): exit 0 — `61 passed in 29.47s`
    - Reviews test suites (`python3 -m pytest -o addopts="" -v tests/test_reviews*.py`): exit 0 — `32 passed in 2.43s`
    - Bare core gate (`python3 -m pytest`): exit 0 — `3233 passed, 1 skipped, 11 warnings in 141.68s (0:02:21)`
    - Static types (`python3 -m mypy agent_workflows`): exit 0 — `Success: no issues found in 236 source files`
    - Leak scan (`aw sanitize --agent`): exit 0 — `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11301,"findings":0,"evidence":["leak-scan"],"next":null}`
    - Base commit check (`8cbbdabecc2311310038865e5a4271a23346823b`, scratch worktree `git worktree add --detach`):
      ```text
      tests/test_review_orch_readiness_companion.py::test_companion_demotion_targets_lane_copy FAILED [ 50%]
      tests/test_review_orch_readiness_companion.py::test_companion_lane_reviewed_passes_without_mutating_companion FAILED [100%]
      E           AssertionError: assert 'reviewed' == 'to-review'
      E           AssertionError: assert 'fail-gate' == 'reviewed'
      ============================== 2 failed in 2.78s ===============================
      BASE_PYTEST_EXIT=1
      WORKTREE_REMOVE_EXIT=0
      ```
  - Result: pass

- [x] V-07 validates E-07
  - Required evidence: paste `git diff CHANGELOG.md` showing exactly one added `- Fixed:` line under `## 2.0.0 (pending)` and no other change.
  - Observed evidence:
    ```diff
    diff --git a/CHANGELOG.md b/CHANGELOG.md
    index 4f7e2f936..01f193606 100644
    --- a/CHANGELOG.md
    +++ b/CHANGELOG.md
    @@ -24,6 +24,7 @@ now under way. The direction of the 2.x line (in progress, not all shipped in th

     Major storage-layout boundary. The logical model (D126-D129) was superseded by the PHYSICAL `.aw/` hierarchy specified in `20260810-awphysmig-01-22moq-row81-physical-aw-hierarchy-placement-and-migration.spec.md` (D130, D134-D137), which the framework now implements and has migrated its own repository onto:

    +- Fixed: in a repository whose records live in a companion repository, `aw oc run` and `aw agy run` no longer refuse a correctly reviewed orchestrator plan with `IPD-REVIEW-ORCHESTRATOR-READY` or spend correction turns on it; the review check now reads and writes coverage on the staged lane copy and metadata log.
     - Fixed: in a repository whose records live in a companion repository, `aw check` no longer reports valid `.aw/records/` Scope-Paths entries as moved, and it never suggests an absolute path on this machine as the replacement.
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`status: approved` in `aw show 95qoz-boy74`, e.g. `aw ipd set approved 95qoz-boy74 --by-human --message ...`) and after all blocking open questions are resolved, under the repository execution contract:
- Isolation and ordering: execute in an isolated worktree via `aw work begin 95qoz-boy74` (or under `aw oc run` / `aw agy run`), then perform E-03, E-08, E-09, E-05, E-06, and E-07 in dependency order.
- Scope fence: modify only `scope_paths` files (recorded in `.aw/records/meta/95qoz-boy74.jsonl`, inspected with `aw show 95qoz-boy74`) unless an additional edit is genuinely required; justify any out-of-scope edit with `--scope-reason` and any unmodified declared path with `--scope-ack` (do not stop over scope variance; stop only on an unresolvable concurrent-edit conflict or missing prerequisite symbols).
- Shared-checkout safety: uncommitted changes and untracked files you did not create are not yours; never revert, stage, commit, discard, or clean up another party's work.
- Commits and pushing: commit only files you changed through `aw commit 95qoz-boy74 -- <paths>` (never `git add -A`, bare `git add`, `git commit -a`, or `git stash`; never push or tag without an explicit human directive).
- Verification honesty (hard MUST): paste the actual runner output for every `V-*` item; write no code-pinning tests (`inspect`/`ast`/source-reading assertions).
- Lifecycle transition: never hand-`git mv` this plan to `.aw/records/plans/executed/`. When executing under `aw oc run` or `aw agy run`, the runner owns the begin receipt and self-finalizes; leave the plan in `.aw/records/plans/pending/`. In a standalone session, start with `aw ipd begin 95qoz-boy74 --actor <agent/model>` and transition to `.aw/records/plans/executed/` after the evidence commit only via `aw ipd finalize 95qoz-boy74 --actor <agent/model> --message "<summary>" --apply` once every `E-*` reads `performed`, every `V-*` reads `pass`, and `aw ipd lint --phase pre-transition 95qoz-boy74` reports conforming. Inherits `blocks_release: next` and `from_backlog: 16geg-bic71` (in `.aw/records/meta/95qoz-boy74.jsonl`, inspected with `aw show 95qoz-boy74`) from backlog item `16geg-bic71`.
