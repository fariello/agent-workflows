---
id: 37mag-nev47
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/37mag-nev47.jsonl; use `aw show 37mag-nev47`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Print confirmation on metadata-only aw group plans apply

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Implement graduated backlog item `87riq-keb46` (`priority: low`, `work_kind: bug`, `blocks_release: next`) so that applying a metadata-only plan regroup without `--rename` (`aw group plans <id6> --set <set-id> --apply`) prints a confirmation line in human output mode instead of exiting `0` silently:

1. Emit `set Set=<kebab-set> Order=<NN> on <repo-relative-posix-path>` on standard output (stdout) in `agent_workflows/plans_refs.py::apply_renames` when `apply=True`, `emit_human=True`, and `p.old_path == p.new_path`.
2. Preserve existing behavior on every other path: file-rename confirmation (`renamed <src_rel> -> <dst_rel>`), dry-run preview output, `--json` and `--agent` machine output (`emit_human=False`), refusal exit codes, and `MutationResult` fields.
3. Update the two existing exact-output test expectations that pinned the empty string (`""`), and add fast in-process behavioral tests in `tests/test_plans_group_confirmation.py`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Print human-mode confirmation for metadata-only apply in `agent_workflows/plans_refs.py`

- [ ] E-01 Capture a pre-edit check baseline, then update `agent_workflows/plans_refs.py::apply_renames` to print a confirmation line in human mode when applying a metadata-only update (`p.old_path == p.new_path`):
  1. Before editing any tracked file, create `.aw/state/37mag-nev47` and capture the unmodified `aw check` baseline (`.aw/state/` is gitignored, so this file is never committed):
     - `aw check all --agent > .aw/state/37mag-nev47/check-before.jsonl` (record exit code and `{location, rule}` diagnostics so `E-04` can prove zero new diagnostics are introduced).
  2. In `agent_workflows/plans_refs.py::apply_renames`, compute `set_k = _core.kebab(set_id)` once before the apply preparation loop and pass `set_k` to `_set_value(set_k, descriptive)`.
  3. Include `order_val` in each `prepared` tuple (`List[Tuple[RenamePlan, str, List[dict], int]]`) so the apply loop uses the exact resolved integer written to `_set_order_events(set_val, order_val)`.
  4. In the apply loop's `else:` branch (where `p.old_path == p.new_path`), print the repo-relative Portable Operating System Interface (POSIX) path confirmation line when `emit_human` is true:
     ```python
     else:
         old_rel = _rel(p.old_path)
         if emit_human:
             print(f"set Set={set_k} Order={order_val:02d} on {old_rel}")
         touched.append(old_rel)
         targets_applied.append(
             MutationTarget(
                 old_path=old_rel,
                 new_path=old_rel,
                 id6=p.id6,
                 kind="update",
                 detail=f"Set: {set_k}",
             )
         )
     ```
  5. Leave the `p.old_path != p.new_path` branch (`renamed {src_rel} -> {dst_rel}`), the dry-run preview branch (`if not apply:`), the `emit_human=False` machine-output path, and all returned `MutationResult` fields unchanged.
  - Depends on: none
  - Expected outcome: `.aw/state/37mag-nev47/check-before.jsonl` exists, and `agent_workflows/plans_refs.py::apply_renames` prints `set Set=<set_k> Order=<NN> on <old_rel>` in human mode for each applied plan whose path does not change, while keeping rename output, preview output, and machine output unchanged.
  - Execution state: pending

### Task group 2: Update the two existing exact-stdout pins in `tests/test_mutation_result_facts.py` and `tests/test_rename_group_machine_output.py`

- [ ] E-02 Update the `# 3. group plans apply` human-stdout assertions in `tests/test_mutation_result_facts.py` and `tests/test_rename_group_machine_output.py` from the old empty-string pin to the new confirmation line:
  1. In `tests/test_mutation_result_facts.py::test_human_stdout_byte_identical`, update `expected3` (under `# 3. group plans apply`) from `""` to:
     `"set Set=newgrp Order=01 on .aw/records/plans/pending/20261001-45rag-fuf93-01-abc123-renamed-demo.ipd.md\n"`
  2. In `tests/test_rename_group_machine_output.py::test_human_stdout_byte_identical`, update `expected3` (under `# 3. group plans apply`) from `""` to:
     `"set Set=newgrp Order=01 on .aw/records/plans/20261001-45rag-fuf93-01-abc123-renamed-demo.ipd.md\n"`
  3. Leave all other cases (`# 1`, `# 2`, `# 4`, `# 5`, and `# 6`) in both functions unchanged.
  4. Run `python3 -m pytest -o addopts="" -n 0 -v tests/test_mutation_result_facts.py tests/test_rename_group_machine_output.py` and confirm every test passes with `0 unlisted slow tests`.
  - Depends on: E-01
  - Expected outcome: Both `test_human_stdout_byte_identical` tests assert the new confirmation line for `# 3. group plans apply`, and all tests in both files pass.
  - Execution state: pending

### Task group 3: Add fast in-process behavioral tests in `tests/test_plans_group_confirmation.py`

- [ ] E-03 Create `tests/test_plans_group_confirmation.py` marked `pytestmark = pytest.mark.core` with fast, in-process behavioral tests invoking `agent_workflows.cli.main` (capturing stdout and standard error (stderr) with `contextlib.redirect_stdout` and `contextlib.redirect_stderr` against temporary git repositories seeded with `tests.record_builder.RecordBuilder`, with zero `inspect`, `ast`, or source-regex checks against production code):
  1. **Single-plan metadata-only regroup in human mode**: run `aw group plans <id6> --set newset --apply --no-commit --dir <repo>` on a child plan at Order `1` and assert exit code `0`, exact stdout `"set Set=newset Order=01 on .aw/records/plans/pending/<filename>\n"`, `str(repo)` absent from stdout (no absolute path leak), metadata updated (`set == "newset"`, `order == 1`), and original filename unchanged on disk.
  2. **Multi-plan metadata-only regroup (preserved order and explicit `--order`)**:
     - Regroup two child plans (Orders `1` and `3`) without `--rename` and without `--order`; assert exit code `0` and two confirmation lines preserving `Order=01` and `Order=03`.
     - Regroup two child plans without `--rename` and with `--order 5`; assert exit code `0` and two confirmation lines showing `Order=05` and `Order=06` in target order.
  3. **Set ID normalization and order formatting**:
     - Regroup a child plan with `--set My_New_Set --apply --no-commit` and assert stdout prints `Set=my-new-set`.
     - Regroup an orchestrator plan (`plan_role="orchestrator"`, `order=0`) without `--rename` and assert stdout prints `Order=00`.
     - Regroup a child plan with `--order 105 --apply --no-commit` and assert stdout prints `Order=105`.
  4. **`--rename` control (path changes)**: run `aw group plans <id6> --set renameset --rename --apply --no-commit --dir <repo>` and assert exit code `0`, stdout contains `renamed <src_rel> -> <dst_rel>\n`, and stdout contains no `set Set=` line.
  5. **Same-path `aw rename plans` metadata-only apply**: run `aw rename plans <id6> --apply --no-commit --dir <repo>` on a clustered plan whose computed target filename equals its existing filename and assert exit code `0` and stdout `"set Set=<set> Order=<NN> on <rel_path>\n"`.
  6. **Machine modes (`--json` and `--agent`) stay uncontaminated**:
     - Run `aw group plans <id6> --set machjson --apply --no-commit --json --dir <repo>`; assert exit code `0`, `payload = json.loads(out)` succeeds with `payload["schema"] == "aw.agent/v1"`, `payload["status"] == "clean"`, `len(payload["changes"]) >= 1`, `payload["changes"][0]["kind"] == "update"`, and `payload["changes"][0]["applied"] is True`, and `"set Set="` is absent from stdout.
     - Run `aw group plans <id6> --set machagent --apply --no-commit --agent --dir <repo>`; assert exit code `0`, stdout is one non-blank JavaScript Object Notation Lines (JSONL) record `rec` passing `agent_workflows.agent_schema.assert_valid_agent_record(rec)` with `rec["applied"] is True` and `rec["outcome"] == "clean"`, and `"set Set="` is absent from stdout.
  7. **Refusal path prints no confirmation**: run `aw group plans <child-id6> --set badset --order 0 --apply --no-commit --dir <repo>` without `--allow-invalid-order`; assert exit code `2` and `"set Set="` is absent from stdout and stderr.
  8. Run `python3 -m pytest -o addopts="" -n 0 -v --durations=0 tests/test_plans_group_confirmation.py` and confirm every test passes, `0 unlisted slow tests`, and all tests combined run in under 2.0 seconds.
  - Depends on: E-01
  - Expected outcome: All tests in `tests/test_plans_group_confirmation.py` pass in-process with `0 unlisted slow tests` and total duration under 2.0 seconds.
  - Execution state: pending

### Task group 4: Run repository validation gates and commit

- [ ] E-04 Run all required validation gates after the final edit and commit only the declared `scope_paths` files:
  1. Run `python3 -m pytest -o addopts="" -n 0 -v --durations=0 tests/test_plans_group_confirmation.py tests/test_plans_group_order_preservation.py tests/test_mutation_result_facts.py tests/test_rename_group_machine_output.py`.
  2. Run bare `python3 -m pytest` (core suite; do not pass `-n0`, extra `-q`, or `-p no:randomly`).
  3. Run `make typecheck`.
  4. Confirm `rg -n "inspect\.|getsource|ast\." tests/test_plans_group_confirmation.py` produces no output (zero code-pinning checks).
  5. Run `aw check all --agent > .aw/state/37mag-nev47/check-after.jsonl` and compare `{location, rule}` diagnostics against `.aw/state/37mag-nev47/check-before.jsonl` to confirm zero added diagnostics.
  6. Run `aw sanitize --agent` and confirm zero local-leak findings.
  7. Commit only the four declared `scope_paths` files through `aw commit 37mag-nev47 -- agent_workflows/plans_refs.py tests/test_plans_group_confirmation.py tests/test_mutation_result_facts.py tests/test_rename_group_machine_output.py`.
  - Depends on: E-02, E-03
  - Expected outcome: Targeted tests, the core pytest suite, `make typecheck`, the code-pinning check, `aw check all --agent` (zero added diagnostics), and `aw sanitize --agent` all pass, and only the four declared `scope_paths` files are committed.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/artifact_types.py::ARTIFACT_TYPES` routes `aw group plans` to `agent_workflows/plans_refs.py::run_set_assign` and `aw rename plans` to `agent_workflows/plans_refs.py::run_mv`. Both entry points call `agent_workflows/plans_refs.py::apply_renames`.
- `agent_workflows/cli.py::_run_noun_verb` computes `emit_human = ctx.is_human` (`True` in human mode, `False` under `--json` or `--agent`) and passes `emit_human=emit_human` to the backend. In human mode, `_run_noun_verb` emits nothing of its own after the backend returns (except the optional self-commit offer when `--commit` or interactive prompting applies), so the backend owns human confirmation output.
- In `agent_workflows/plans_refs.py::apply_renames`, every applied human-mode line uses `_rel(path)` (`_core.repo_relative_posix(path, repo_root)`) rather than an absolute path: `renamed {src_rel} -> {dst_rel}` and `rewrote {e.hits}x [{e.kind}] in {rel_f}`.
- Sibling group backends already confirm metadata-only updates in human mode: `agent_workflows/artifact_rename.py::run_group_generic` prints `set Set: {set_k} in {log_touched[-1]}` (log-format) or `set metadata Set: {set_k} in {dst_rel}` (legacy), and `agent_workflows/research_refs.py::_apply_renames` prints `set metadata {'/'.join(updates.keys())} in {dst_rel}`.
- Fast behavioral tests in `tests/` carry `pytestmark = pytest.mark.core`, invoke `cli.main` in-process with `contextlib.redirect_stdout` and `contextlib.redirect_stderr`, and must stay under the 2.0-second per-test threshold enforced by `conftest.py` (`tests/slow_allowlist.txt`).
- Cite code by repository-relative `path::Symbol` identifiers or quoted content strings rather than bare line numbers (advisory `IPD-C801`).

## Findings

| Id | Source inspected | Finding |
|---|---|---|
| F-01 | `agent_workflows/plans_refs.py::apply_renames` | When `apply=False`, the `p.old_path == p.new_path` branch prints `--- would set Set={_core.kebab(set_id)} Order={shown:02d} on {p.old_path.name} ---`. When `apply=True`, the `p.old_path != p.new_path` branch prints `renamed {src_rel} -> {dst_rel}`, but the `else:` branch (`p.old_path == p.new_path`) executes no `print(...)` call at all. As a result, `aw group plans <id6> --set X --apply` (without `--rename`) exits `0` with empty stdout in human mode. |
| F-02 | `agent_workflows/artifact_rename.py::run_group_generic` and `agent_workflows/research_refs.py::_apply_renames` | Both sibling group backends already print a confirmation line on metadata-only apply in human mode (`set Set: ...` / `set metadata ...`). Only the plans backend (`agent_workflows/plans_refs.py::apply_renames`) is silent. |
| F-03 | `tests/test_mutation_result_facts.py::test_human_stdout_byte_identical` and `tests/test_rename_group_machine_output.py::test_human_stdout_byte_identical` | Both tests execute `# 3. group plans apply` (`group plans abc123 --set newgrp --apply --no-commit`) and pin `expected3 = ""`. Updating `plans_refs.py::apply_renames` requires updating `expected3` in both tests to the new confirmation line (with `.aw/records/plans/pending/...` in `test_mutation_result_facts.py` and `.aw/records/plans/...` in `test_rename_group_machine_output.py`). |
| F-04 | `python3 -m pytest -o addopts="" -n 0 -v tests/test_plans_group_order_preservation.py tests/test_mutation_result_facts.py tests/test_rename_group_machine_output.py` and `make typecheck` | Baseline passes before any edit: `30 passed in 13.92s` with `0 unlisted slow tests`, and `make typecheck` reports `Success: no issues found in 238 source files`. |

## Proposed changes (ordered, validatable)

The entity-relationship diagram below shows the production component and test modules touched or verified by this plan:

```mermaid
erDiagram
    CLI_NOUN_VERB ||--o{ PLANS_REFS_APPLY_RENAMES : "passes emit_human flag"
    PLANS_REFS_APPLY_RENAMES ||--o{ TEST_PLANS_GROUP_CONFIRMATION : "verified for human, machine, batch, and refusal cases"
    PLANS_REFS_APPLY_RENAMES ||--o{ TEST_MUTATION_RESULT_FACTS : "updates expected3 human stdout pin"
    PLANS_REFS_APPLY_RENAMES ||--o{ TEST_RENAME_GROUP_MACHINE_OUTPUT : "updates expected3 human stdout pin"
```

The flowchart below shows the execution order (`E-01` through `E-04`) and the updated output branches inside `agent_workflows/plans_refs.py::apply_renames`:

```mermaid
flowchart TD
    E01["E-01: Capture check baseline and add confirmation print in plans_refs.py"] --> E02["E-02: Update expected3 pins in two existing test files"]
    E01 --> E03["E-03: Add fast behavioral tests in test_plans_group_confirmation.py"]
    E02 --> E04["E-04: Run validation gates and commit scope_paths"]
    E03 --> E04

    START["apply_renames target (p, meta_id6, events, order_val)"] --> APPLY{"apply is True?"}
    APPLY -->|No| PREVIEW{"emit_human is True?"}
    PREVIEW -->|Yes| PREV_OUT["Print existing --- would set / would rename --- preview"]
    PREV_OUT --> RET_PREV["Return MutationResult(applied=False)"]
    PREVIEW -->|No| RET_PREV
    APPLY -->|Yes| MOVED{"p.old_path != p.new_path?"}
    MOVED -->|Yes| EH_REN{"emit_human is True?"}
    EH_REN -->|Yes| OUT_REN["Print renamed src_rel -> dst_rel"]
    OUT_REN --> RET_APP["Return MutationResult(applied=True)"]
    EH_REN -->|No| RET_APP
    MOVED -->|No| EH_META{"emit_human is True?"}
    EH_META -->|Yes| OUT_META["Print set Set=set_k Order=order_val:02d on old_rel"]
    OUT_META --> RET_APP
    EH_META -->|No| RET_APP
```

1. **Emit confirmation on metadata-only apply (`E-01`)**: Capture the pre-edit `aw check all --agent` baseline under `.aw/state/37mag-nev47/`, compute `set_k = _core.kebab(set_id)` once, carry `order_val` in `prepared`, and print `set Set={set_k} Order={order_val:02d} on {old_rel}` inside the `else:` (`p.old_path == p.new_path`) branch of `agent_workflows/plans_refs.py::apply_renames` when `emit_human` is true.
2. **Update existing exact-stdout pins (`E-02`)**: Update `expected3` in `tests/test_mutation_result_facts.py::test_human_stdout_byte_identical` and `tests/test_rename_group_machine_output.py::test_human_stdout_byte_identical` from `""` to the new confirmation line.
3. **Add behavioral confirmation tests (`E-03`)**: Add fast in-process core tests in `tests/test_plans_group_confirmation.py` covering single-plan regroup, multi-plan regroup (preserved and explicit `--order`), Set ID normalization and order formatting (`00`, `01`, `105`), `--rename` control, same-path `aw rename plans`, `--json`/`--agent` purity, no absolute path leaks, and refusal silence.
4. **Validate and commit (`E-04`)**: Run targeted tests, bare `python3 -m pytest`, `make typecheck`, code-pinning scan, `aw check all --agent` delta check, and `aw sanitize --agent`, then commit only the four declared `scope_paths` files via `aw commit 37mag-nev47 -- <paths>`.

## Deferred / out of scope (with reason)

- Changing human-mode output in `agent_workflows/artifact_rename.py::run_group_generic` or `agent_workflows/research_refs.py::_apply_renames`:
  - Carrier-Declined: Deliberate scope boundary; both sibling backends already print confirmation lines on metadata-only apply (Finding `F-02`), and backlog `87riq-keb46` is scoped specifically to the silent-success bug in `aw group plans`.
- Adding a second confirmation line when `--rename` changes the file path (`p.old_path != p.new_path`):
  - Carrier-Declined: Deliberate scope boundary; `renamed <src_rel> -> <dst_rel>` already confirms the applied Set and Order encoded in the clustered filename, and existing human-stdout contract tests in `tests/test_mutation_result_facts.py` and `tests/test_rename_group_machine_output.py` (`expected2`) assert the single `renamed ...` line.
- Changing `MutationResult` fields, `--json` payload schema, or `--agent` JSONL record schema:
  - Carrier-Declined: Deliberate scope boundary; machine modes already return `MutationTarget(..., kind="update", detail="Set: <set_k>")` and `status="clean"` / `applied=true`, so only human stdout is missing confirmation.

## Scope check

- Over-scope: none. Only `agent_workflows/plans_refs.py` and three test files (`tests/test_plans_group_confirmation.py`, `tests/test_mutation_result_facts.py`, `tests/test_rename_group_machine_output.py`) are declared in `scope_paths` and modified.
- Under-scope: none. Covers the missing human-mode confirmation in `agent_workflows/plans_refs.py::apply_renames`, both existing tests that pinned the empty stdout bug (`F-03`), comprehensive fast behavioral coverage for all human, machine, batch, rename-control, and refusal paths, and all repository validation gates.

## Required tests / validation

- Targeted test suite (all new in-process tests in `tests/test_plans_group_confirmation.py` combined under 2.0 seconds in `--durations=0`, `0 unlisted slow tests`):
  `python3 -m pytest -o addopts="" -n 0 -v --durations=0 tests/test_plans_group_confirmation.py tests/test_plans_group_order_preservation.py tests/test_mutation_result_facts.py tests/test_rename_group_machine_output.py`
- Repository gates:
  - `python3 -m pytest` (bare core suite)
  - `make typecheck`
  - `rg -n "inspect\.|getsource|ast\." tests/test_plans_group_confirmation.py` (empty output)
  - `aw check all --agent` (zero added `{location, rule}` diagnostics versus `.aw/state/37mag-nev47/check-before.jsonl`)
  - `aw sanitize --agent`

## Spec / documentation sync

N/A with reason: internal defect fix in `agent_workflows/plans_refs.py::apply_renames` that restores human-mode confirmation matching the existing dry-run preview phrasing (`Set=<set> Order=<NN>`) and repo-relative path convention (`renamed <src_rel> -> <dst_rel>`) without changing Command-Line Interface (CLI) flags, exit codes, machine output schemas, or documented `docs/cli-human-guide.md` and `docs/cli-agent-protocol.md` examples.

## Open questions

### OQ-01: What exact confirmation line format should `plans_refs.apply_renames` print on metadata-only apply?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: RESOLVED from repository conventions in `agent_workflows/plans_refs.py::apply_renames` and `tests/test_rename_group_machine_output.py::test_no_absolute_path_leaks`. Print `set Set={set_k} Order={order_val:02d} on {old_rel}` only in the `p.old_path == p.new_path` branch when `emit_human` is true. This format mirrors the existing dry-run preview line (`--- would set Set={_core.kebab(set_id)} Order={shown:02d} on {p.old_path.name} ---`), uses the repo-relative POSIX path `old_rel` just like `renamed {src_rel} -> {dst_rel}` and `rewrote {e.hits}x [{e.kind}] in {rel_f}` in the same function (preventing absolute path leaks), shows both the normalized `Set` and resolved `Order` actually written, and avoids duplicating output on the rename branch (`p.old_path != p.new_path`) where `expected2` pins the single `renamed ...` line.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste `ls -l .aw/state/37mag-nev47/check-before.jsonl` and `git diff -- agent_workflows/plans_refs.py` showing `set_k = _core.kebab(set_id)`, `order_val` carried in `prepared`, and `if emit_human: print(f"set Set={set_k} Order={order_val:02d} on {old_rel}")` in the `p.old_path == p.new_path` branch of `apply_renames`, with all other branches unchanged.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: paste `git diff -- tests/test_mutation_result_facts.py tests/test_rename_group_machine_output.py` showing only `expected3` updated in each `test_human_stdout_byte_identical`, plus the full `python3 -m pytest -o addopts="" -n 0 -v tests/test_mutation_result_facts.py tests/test_rename_group_machine_output.py` output showing every test `PASSED` and `0 unlisted slow tests`.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: paste `git status --short -- tests/test_plans_group_confirmation.py` and the full `python3 -m pytest -o addopts="" -n 0 -v --durations=0 tests/test_plans_group_confirmation.py` output showing every test `PASSED` (all seven behavioral areas exercised through `agent_workflows/cli.py::main` -> `agent_workflows/plans_refs.py::apply_renames`), total duration under 2.0 seconds, and `0 unlisted slow tests`.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: paste the actual summary output and exit codes from `python3 -m pytest -o addopts="" -n 0 -v --durations=0 tests/test_plans_group_confirmation.py tests/test_plans_group_order_preservation.py tests/test_mutation_result_facts.py tests/test_rename_group_machine_output.py`, bare `python3 -m pytest`, `make typecheck`, `rg -n "inspect\.|getsource|ast\." tests/test_plans_group_confirmation.py` (returning no matches), `aw check all --agent` (with the diff of added `{location, rule}` diagnostics versus `.aw/state/37mag-nev47/check-before.jsonl`, which must be empty), and `aw sanitize --agent`, plus `git show --stat` of the `aw commit 37mag-nev47` commit(s) confirming only `agent_workflows/plans_refs.py`, `tests/test_plans_group_confirmation.py`, `tests/test_mutation_result_facts.py`, and `tests/test_rename_group_machine_output.py` changed.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved` in `.aw/records/meta/37mag-nev47.jsonl`, inspected with `aw show 37mag-nev47`, or an authorized automated gate) with `item_dependencies: none` confirmed. All open questions are resolved (`OQ-01`).

SCOPE FENCE. `.aw/records/meta/37mag-nev47.jsonl` (`scope_paths`, inspected with `aw show 37mag-nev47`) declares `agent_workflows/plans_refs.py`, `tests/test_plans_group_confirmation.py`, `tests/test_mutation_result_facts.py`, and `tests/test_rename_group_machine_output.py`. Do not expand scope casually; if execution genuinely requires editing a file outside the fence, make the edit and justify it in two-way scope reconciliation at finalize (`--scope-reason`), and acknowledge any declared-but-unmodified path with `--scope-ack`. Stop and report only on a genuinely unsafe condition such as an unresolvable concurrent-edit conflict or missing prerequisite symbols in `agent_workflows/plans_refs.py` (`apply_renames`, `run_set_assign`, `run_mv`, `_set_order_events`).

HONESTY. Every `V-*` evidence block must paste the actual observed output from commands run after the final edit; never claim success you did not run.

COMMIT. Commit only files changed for this plan through `aw commit 37mag-nev47 -- <paths>`; verify `git diff --cached --name-only` contains only your paths; never use `git add -A`, a bare `git add`, or `git commit -a`; never push without an explicit human request or directive.

POST-GATE LIFECYCLE MOVE. Never hand-`git mv` this plan to `.aw/records/plans/executed/`. When executing under `aw oc run` or `aw agy run`, the runner owns the begin receipt and self-finalizes; leave the plan in `.aw/records/plans/pending/`. In a standalone session, start with `aw ipd begin 37mag-nev47 --actor <agent/model>` and, after every `E-*` item is `performed`, every `V-*` item is `pass` with pasted observed evidence, and `aw ipd lint --phase pre-transition 37mag-nev47` reports conforming, run `aw ipd finalize 37mag-nev47 --actor <agent/model> --message "<summary>" --apply` so the plan transitions to `executed` with verified scope reconciliation and a path-scoped lifecycle commit.
