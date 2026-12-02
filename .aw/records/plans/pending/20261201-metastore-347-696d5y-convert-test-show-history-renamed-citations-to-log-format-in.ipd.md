# IPD: Convert test_show_history_renamed_citations to log format in cutover code patch

- Date: 2026-12-01
- Kind: child
- Concern: Rehearsal plan `5qyba0` (`run-20261201T214211Z-960006`) observed 10 of 15 tests failing in `tests/test_show_history_renamed_citations.py` on the patched schema-2 clone during both the bare core gate and `make test-all` with `ValueError`/exit 2 (`invalid record hx0001: orphan: no metadata log meta/hx0001.jsonl`, backlog `g3ovsb`). Plan `i7wzcf` added `tests/test_show_history_renamed_citations.py` to `main` after plan `x1mmdp` completed test conversions in `.aw/system/cutover/metastore-code.cutover.patch`, so the test module is absent from the code patch. Its `_write_citer` helper writes a schema-1 bullet-block plan via `RecordBuilder().plan(..., text_only=True)` without a companion `.aw/records/meta/hx0001.jsonl` log, and `test_unmigrated_legacy_repo_history_renders_verbatim` expects schema-1 legacy bullet reading on a repository with no `meta/` directory.
- Scope: Inside an isolated `HEAD`-based scratch worktree (`.aw/state/696d5y/scratch`) with `.aw/system/cutover/metastore-docs.cutover.patch` and `.aw/system/cutover/metastore-code.cutover.patch` applied, convert `tests/test_show_history_renamed_citations.py` to schema-2 log format using `_write_log_artifact` with `checkpoint` (seq 0) plus imported `op: "legacy"` history events (matching `agent_workflows/migrations/m0001_convert.py::build_record_log` and `tests/test_show_history.py`), update the storage/JSON/agent/no-rename assertions accordingly, format and lint the edited module under `ruff 0.4.4`, verify all 15 tests pass inside scratch, regenerate `.aw/system/cutover/metastore-code.cutover.patch` cleanly against `$BASE`, remove the scratch worktree, and verify cutover patch guards and bare core pytest on `main`. Make no live edits to `tests/test_show_history_renamed_citations.py` on `main`.
- Scope-Paths: .aw/records/plans/pending/20261201-metastore-347-696d5y-convert-test-show-history-renamed-citations-to-log-format-in.ipd.md, .aw/system/cutover/metastore-code.cutover.patch
- Item-Dependencies: executed:9ho69g
- Status: to-review
- Review-Depth: standard
- Short-Description: Convert tests/test_show_history_renamed_citations.py to log format in metastore-code.cutover.patch under ruff 0.4.4
- Work-Kind: bug
- Priority: high
- From-Spec: 4sd62s
- From-Backlog: g3ovsb
- Blocks-Release: next
- Set: metastore
- Order: 347
- Highest E allocated: 04
- Author: antigravity/gemini
- Id: 696d5y

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history

- 2026-12-02 to-review (aw set): Authored review-ready metastore cutover rehearsal prerequisite plan from 5qyba0 run-20261201T214211Z-960006 findings
- 2026-12-02 draft (antigravity/gemini): created.

## Goal

Bring all 15 tests in `tests/test_show_history_renamed_citations.py` to pass on the post-cutover schema-2 tree inside `.aw/system/cutover/metastore-code.cutover.patch` while keeping `main` untouched and `ruff 0.4.4` clean.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: prepare scratch worktree and convert `tests/test_show_history_renamed_citations.py`

- [ ] E-01 Create a detached scratch worktree at `.aw/state/696d5y/scratch` following the `2k5t16` scratch procedure: run `git worktree add --detach .aw/state/696d5y/scratch HEAD`, apply `.aw/system/cutover/metastore-docs.cutover.patch` via `git apply --index`, record `BASE=$(git write-tree)`, and apply `.aw/system/cutover/metastore-code.cutover.patch` via `git apply --index`. Confirm `tests/test_show_history_renamed_citations.py` reproduces the 10 failures on the switched scratch tree before editing.
  - Depends on: none
  - Expected outcome: Scratch worktree holds `HEAD` + docs patch (`BASE`) + code patch cleanly, and running `python3 -m pytest -o addopts="" tests/test_show_history_renamed_citations.py` inside scratch reproduces the baseline 10 failures (5 passed, 10 failed).
  - Execution state: pending

- [ ] E-02 Edit `tests/test_show_history_renamed_citations.py` strictly inside `.aw/state/696d5y/scratch` so all 15 tests exercise the schema-2 log format faithfully without weakening any AC-41 case-4 assertion:
  1. Update `_write_citer(repo: Path, lines: List[str]) -> Path` to write a schema-2 log artifact via `_write_log_artifact`: a `seq=0` `"checkpoint"` event at `path=f"plans/pending/{CITER_NAME}"` with `fields={"id": CITER_ID, "type": "ipd", "status": "approved", "set": "hxset", "order": 1, "title": "Legacy plan"}`, followed by `seq=1..N` `"legacy"` events (`op="legacy"`, `source="history"`, `position=i-1`, `ordering_confidence="unknown"`, `line=raw_line`, matching `agent_workflows/migrations/m0001_convert.py::build_record_log`). Remove the unused `RecordBuilder` import if no longer referenced.
  2. Update `test_stored_history_keeps_raw_legacy_filenames` to verify both the Markdown file bytes and `.aw/records/meta/{CITER_ID}.jsonl` bytes remain unchanged after `_run(repo, [CITER_ID, "--history"])`, and assert `[r.get("line") for r in rows if r.get("op") == "legacy"] == CITER_LINES`.
  3. Update `test_json_outputs_keep_raw_message_and_schema` and `test_show_history_data_carries_no_rename_map` to assert `[e["message"] for e in rec["history"] if e.get("op") == "legacy"] == CITER_LINES` (accounting for the `seq=0` checkpoint event) while still asserting `SPEC_NEW not in out and PLAN_NEW not in out`.
  4. Update `test_agent_output_is_unchanged_by_rename_display` to assert `f"{CITER_ID}-events:4"` (1 `checkpoint` + 3 `legacy` events) and `SPEC_NEW not in out and PLAN_NEW not in out`.
  5. Keep `test_map_on_unmigrated_legacy_repo_is_empty_and_creates_no_cache` and `test_unmigrated_legacy_repo_history_renders_verbatim` exercising a schema-2 repository with imported legacy history events and zero rename events (confirming `_historical_filename_map` returns `{}` without creating `.aw/state/index.db`, and `aw show --history` renders every `CITER_LINES` entry verbatim; update their docstrings/names only if needed while keeping all 15 test cases covered).
  - Depends on: E-01
  - Expected outcome: All 15 tests in `tests/test_show_history_renamed_citations.py` verify AC-41 case 4 on schema-2 log fixtures, preserving every display-replacement, raw-storage, JSON, agent, non-renamed/lookalike/ambiguous, and no-rename verbatim assertion.
  - Execution state: pending

### Task group 2: verify under `ruff 0.4.4`, regenerate code patch, and run final validation

- [ ] E-03 Inside `.aw/state/696d5y/scratch`, format and lint `tests/test_show_history_renamed_citations.py` using **`ruff 0.4.4`** (matching `.pre-commit-config.yaml` `rev: v0.4.4`, NOT venv `ruff 0.16.3`), verifying `ruff check`, `ruff check --select F811 --target-version py312`, `ruff format --check`, EOF newline, and trailing-whitespace all pass with 0 findings. Run `python3 -m pytest -o addopts="" -v tests/test_show_history_renamed_citations.py` inside scratch (15 passed, 0 failed). Stage all scratch changes (`git -C .aw/state/696d5y/scratch add -A`), regenerate `.aw/system/cutover/metastore-code.cutover.patch` via `git -C .aw/state/696d5y/scratch diff --cached --binary "$BASE" > .aw/system/cutover/metastore-code.cutover.patch`, and remove the scratch worktree via `git worktree remove --force .aw/state/696d5y/scratch`.
  - Depends on: E-02
  - Expected outcome: All 15 tests in `tests/test_show_history_renamed_citations.py` pass on the switched tree, `ruff 0.4.4` reports 0 lint/format issues, `.aw/system/cutover/metastore-code.cutover.patch` is regenerated cleanly against `$BASE`, and `.aw/state/696d5y/scratch` is removed.
  - Execution state: pending

- [ ] E-04 In the executing checkout, confirm `git status --short` shows only `- Scope-Paths:` modified (no live edit to `tests/test_show_history_renamed_citations.py`), and run `python3 -m pytest tests/test_show_history_renamed_citations.py tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py` followed by the bare core test suite (`python3 -m pytest`).
  - Depends on: E-03
  - Expected outcome: Live `tests/test_show_history_renamed_citations.py` (15 passed), both cutover patch guard suites, and the bare core test suite all exit 0 with 0 failures.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/migrations/m0001_convert.py::build_record_log` emits migrated legacy history lines as `"op": "legacy"`, `"source": "history"`, `"position": pos`, `"ordering_confidence": "unknown"`, `"line": raw_line` events in `.aw/records/meta/<id6>.jsonl`.
- `agent_workflows/meta_cli.py::_format_event` maps `"line"` onto `ev["message"]` when `"op": "legacy"`, so `meta_cli.render_history_human` renders `" legacy "` in the human table and `_detail_lines(out)` in `tests/test_show_history_renamed_citations.py` continues to match all 3 legacy rows unchanged.
- `agent_workflows/meta_cli.py::_historical_filename_map` runs under `artifact_meta.ephemeral_if_uninitialized()`, so a schema-2 repo without `.aw/state/index.db` and with no rename events still returns `{}` and creates no `.aw/state/index.db`.
- `.pre-commit-config.yaml` pins `ruff-pre-commit` at `rev: v0.4.4`; formatting the scratch edit with `ruff 0.4.4` prevents hook-induced rewrites during `cxxmyv`.

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `5qyba0` rehearsal run `run-20261201T214211Z-960006` (`02-5qyba0.json`, backlog `g3ovsb`) | `tests/test_show_history_renamed_citations.py` is absent from `.aw/system/cutover/metastore-code.cutover.patch`; 10 of 15 tests fail on the switched schema-2 tree because `_write_citer` writes a schema-1 bullet fixture (`text_only=True`) with no `meta/hx0001.jsonl` log. |

## Proposed changes (ordered, validatable)

1. E-01: Build `.aw/state/696d5y/scratch` on `HEAD` + docs patch (`BASE`) + code patch and confirm the 10 baseline failures.
2. E-02: Convert `_write_citer` and the affected assertions in `tests/test_show_history_renamed_citations.py` inside scratch to schema-2 log format with imported `op: "legacy"` events.
3. E-03: Pass `ruff 0.4.4` check/format and 15/15 pytest in scratch, regenerate `.aw/system/cutover/metastore-code.cutover.patch` against `$BASE`, and remove scratch.
4. E-04: Verify live `tests/test_show_history_renamed_citations.py`, both cutover patch guard suites, and bare core pytest on `main`.

## Deferred / out of scope (with reason)

- Updating retired `INDEX.md` allowlist fixture in `tests/test_agents_block_target_neutral.py` inside `.aw/system/cutover/metastore-code.cutover.patch` (Order 348, `4xjdl3`, backlog `owalp5`).
  - Carrier: 4xjdl3
- Full clone cutover rehearsal verifying all hooks and both test tiers (Order 260, `5qyba0`).
  - Carrier: 5qyba0

## Scope check

- Over-scope: none. Edits only `.aw/system/cutover/metastore-code.cutover.patch` (adding the schema-2 conversion hunk for `tests/test_show_history_renamed_citations.py`) and this plan.
- Under-scope: none. Covers all 15 tests in `tests/test_show_history_renamed_citations.py`, `ruff 0.4.4` hygiene, and both live and switched-tree validation.

## Required tests / validation

- Inside `.aw/state/696d5y/scratch` (E-03): `ruff 0.4.4` `check`, `check --select F811 --target-version py312`, `format --check`, and `python3 -m pytest -o addopts="" -v tests/test_show_history_renamed_citations.py` (15 passed, 0 failed)
- On `main` (E-04): `python3 -m pytest tests/test_show_history_renamed_citations.py tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py` and bare `python3 -m pytest`

## Spec / documentation sync

- N/A: Test-only cutover patch conversion enforcing existing spec `4sd62s` AC-41 case 4 on schema-2 repositories.

## Open questions

None open.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste the recorded `BASE` tree id and the baseline scratch-tree `python3 -m pytest -o addopts="" tests/test_show_history_renamed_citations.py` summary reproducing the 10 failures before edits.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste `git -C .aw/state/696d5y/scratch diff -- tests/test_show_history_renamed_citations.py` (or the matching hunk from `.aw/system/cutover/metastore-code.cutover.patch`) showing `_write_citer` writing `checkpoint` + `op: "legacy"` log events and the updated storage/JSON/agent/no-rename assertions.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `ruff --version` (`0.4.4`), `ruff check`, `ruff check --select F811 --target-version py312`, `ruff format --check` outputs (all exit 0), scratch-tree `python3 -m pytest -o addopts="" -v tests/test_show_history_renamed_citations.py` output (`15 passed`), `git diff --stat -- .aw/system/cutover/metastore-code.cutover.patch`, and `git worktree list` confirming `.aw/state/696d5y/scratch` was removed.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste `git status --short` confirming only `- Scope-Paths:` changed, `python3 -m pytest tests/test_show_history_renamed_citations.py tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py` output (0 failed), and bare `python3 -m pytest` (or `aw suite`) summary output (0 failed).
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) and after `executed:9ho69g` is satisfied; open questions: none open. Scope fence: `- Scope-Paths:` declares only this plan and `.aw/system/cutover/metastore-code.cutover.patch`. Perform all edits to `tests/test_show_history_renamed_citations.py` strictly inside `.aw/state/696d5y/scratch`, never modifying `tests/test_show_history_renamed_citations.py` or `.aw/system/cutover/metastore-docs.cutover.patch` in the executing checkout. Never weaken an existing AC-41 case-4 assertion. Honesty rule: paste the ACTUAL runner output of every command named in V-01 through V-04. Commits: commit only through `aw commit 696d5y -- <paths>`; never push. Lifecycle transition: in a managed runner lane, stop after committing the updated plan and let the runner run `aw ipd finalize`; in a hand-run session, run `aw ipd finalize` after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`.
