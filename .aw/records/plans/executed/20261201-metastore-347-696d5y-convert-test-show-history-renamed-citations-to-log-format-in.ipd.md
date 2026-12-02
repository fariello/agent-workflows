# IPD: Convert test_show_history_renamed_citations to log format in cutover code patch

- Date: 2026-12-01
- Kind: child
- Concern: Rehearsal plan `5qyba0` (`run-20261201T214211Z-960006`) observed 10 of 15 tests failing in `tests/test_show_history_renamed_citations.py` on the patched schema-2 clone during both the bare core gate and `make test-all` with `ValueError`/exit 2 (`invalid record hx0001: orphan: no metadata log meta/hx0001.jsonl`, backlog `g3ovsb`). Plan `i7wzcf` added `tests/test_show_history_renamed_citations.py` to `main` after plan `x1mmdp` completed test conversions in `.aw/system/cutover/metastore-code.cutover.patch`, so the test module is absent from the code patch. Its `_write_citer` helper writes a schema-1 bullet-block plan via `RecordBuilder().plan(..., text_only=True)` without a companion `.aw/records/meta/hx0001.jsonl` log, and `test_unmigrated_legacy_repo_history_renders_verbatim` expects schema-1 legacy bullet reading on a repository with no `meta/` directory.
- Scope: Inside an isolated `HEAD`-based scratch worktree (`.aw/state/696d5y/scratch`) with `.aw/system/cutover/metastore-docs.cutover.patch` and `.aw/system/cutover/metastore-code.cutover.patch` applied, convert `tests/test_show_history_renamed_citations.py` to schema-2 log format using `_write_log_artifact` with a `checkpoint` event (seq 0) plus imported `op: "legacy"` history events (matching `agent_workflows/migrations/m0001_convert.py::build_record_log` and `tests/test_show_history.py`), and update the storage, JSON, agent, and no-rename assertions accordingly. Format and lint the edited module under pre-commit-cache `ruff 0.4.4`, verify all collected tests in `tests/test_show_history_renamed_citations.py` pass inside scratch, regenerate `.aw/system/cutover/metastore-code.cutover.patch` cleanly against `$BASE` (confirming only `tests/test_show_history_renamed_citations.py` changes in the patch diff), remove the scratch worktree, and verify cutover patch guards and bare core `pytest` on `main`. Make no live edits to `tests/test_show_history_renamed_citations.py` on `main`.
- Scope-Paths: .aw/records/plans/pending/20261201-metastore-347-696d5y-convert-test-show-history-renamed-citations-to-log-format-in.ipd.md, .aw/system/cutover/metastore-code.cutover.patch
- Item-Dependencies: executed:9ho69g
- Status: executed
- Review-Depth: standard
- Readiness: go-pending-approval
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

- 2026-12-02 executed (aw agy run model=Gemini-4-Neon-High): aw agy run self-finalize: 696d5y verified (set metastore, attempt 1).
- 2026-12-02 approved (aw set): status set to approved
- 2026-12-02 reviewed (aw set): /plan-review: APPROVE WITH REVISIONS APPLIED; PR-001, PR-002, PR-003
- 2026-12-02 /plan-review (antigravity/gemini): APPROVE WITH REVISIONS APPLIED; PR-001, PR-002, PR-003 FIXED
- 2026-12-02 to-review (aw set): Authored review-ready metastore cutover rehearsal prerequisite plan from 5qyba0 run-20261201T214211Z-960006 findings
- 2026-12-02 draft (antigravity/gemini): created.

## Goal

Bring every test in `tests/test_show_history_renamed_citations.py` (15 collected at authoring) to pass on the post-cutover schema-2 tree inside `.aw/system/cutover/metastore-code.cutover.patch` while keeping `main` untouched and `ruff 0.4.4` clean.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: prepare scratch worktree and convert `tests/test_show_history_renamed_citations.py`

- [x] E-01 Create a detached scratch worktree at `.aw/state/696d5y/scratch` following the `2k5t16` scratch procedure: run `git worktree add --detach .aw/state/696d5y/scratch HEAD`, apply `.aw/system/cutover/metastore-docs.cutover.patch` via `git apply --index`, record `BASE=$(git write-tree)`, and apply `.aw/system/cutover/metastore-code.cutover.patch` via `git apply --index`. Confirm `tests/test_show_history_renamed_citations.py` reproduces the baseline `orphan: no metadata log meta/hx0001.jsonl` failures on the switched scratch tree before editing (10 of 15 failing at authoring).
  - Depends on: none
  - Expected outcome: Scratch worktree holds `HEAD` plus docs patch (`BASE`) plus code patch cleanly, and running `python3 -m pytest -o addopts="" -m "" tests/test_show_history_renamed_citations.py` inside scratch reproduces the baseline `orphan: no metadata log meta/hx0001.jsonl` failures.
  - Execution state: performed

- [x] E-02 Edit `tests/test_show_history_renamed_citations.py` strictly inside `.aw/state/696d5y/scratch` so every collected test exercises the schema-2 log format faithfully without weakening any specification `4sd62s` AC-41 case-4 assertion:
  1. Update `tests/test_show_history_renamed_citations.py::_write_citer` (`_write_citer(repo: Path, lines: List[str]) -> Path`) to write a schema-2 log artifact via `_write_log_artifact`: a `seq=0` `"checkpoint"` event at `path=f"plans/pending/{CITER_NAME}"` with `fields={"id": CITER_ID, "type": "ipd", "status": "approved", "set": "hxset", "order": 1, "title": "Legacy plan"}`, followed by `seq=1..N` `"legacy"` events (`op="legacy"`, `source="history"`, `position=i-1`, `ordering_confidence="unknown"`, `line=raw_line`, matching `agent_workflows/migrations/m0001_convert.py::build_record_log`), and return `_records(repo) / "plans" / "pending" / CITER_NAME`. Keep `append` and `at` consistent with `agent_workflows/artifact_meta.py::replay`: either keep `_ev(i, "legacy", ...)`'s default `append=seq`, or pass both `append=0` and the checkpoint's shared `at` timestamp (passing `append=0` with distinct per-seq `at` values raises `append-mismatch`). Remove the unused `RecordBuilder` import if no longer referenced.
  2. Update `tests/test_show_history_renamed_citations.py::test_stored_history_keeps_raw_legacy_filenames` to verify both the Markdown file bytes and `.aw/records/meta/{CITER_ID}.jsonl` bytes remain unchanged after `_run(repo, [CITER_ID, "--history"])`, and assert `[r.get("line") for r in rows if r.get("op") == "legacy"] == CITER_LINES`.
  3. Update `tests/test_show_history_renamed_citations.py::test_json_outputs_keep_raw_message_and_schema` and `tests/test_show_history_renamed_citations.py::test_show_history_data_carries_no_rename_map` to assert `[e["message"] for e in rec["history"] if e.get("op") == "legacy"] == CITER_LINES` (accounting for the `seq=0` checkpoint event) while still asserting `SPEC_NEW not in out and PLAN_NEW not in out`.
  4. Update `tests/test_show_history_renamed_citations.py::test_agent_output_is_unchanged_by_rename_display` to assert `f"{CITER_ID}-events:4"` (1 `checkpoint` plus 3 `legacy` events) and `SPEC_NEW not in out and PLAN_NEW not in out`.
  5. Keep `tests/test_show_history_renamed_citations.py::test_map_on_unmigrated_legacy_repo_is_empty_and_creates_no_cache` and `tests/test_show_history_renamed_citations.py::test_unmigrated_legacy_repo_history_renders_verbatim` exercising a schema-2 repository with imported legacy history events and zero rename events (confirming `agent_workflows/meta_cli.py::_historical_filename_map` returns `{}` without creating `.aw/state/index.db`, and `aw show --history` renders every `CITER_LINES` entry verbatim; update their docstrings/names only if needed while keeping every test scenario covered).
  - Depends on: E-01
  - Expected outcome: Every collected test in `tests/test_show_history_renamed_citations.py` verifies AC-41 case 4 on schema-2 log fixtures, preserving every display-replacement, control-character neutralization, raw-storage, JSON, agent, non-renamed/lookalike/ambiguous, and no-rename verbatim assertion.
  - Execution state: performed

### Task group 2: verify under `ruff 0.4.4`, regenerate code patch, and run final validation

- [x] E-03 Inside `.aw/state/696d5y/scratch`, format and lint `tests/test_show_history_renamed_citations.py` using pre-commit-cache **`ruff 0.4.4`** (matching `.pre-commit-config.yaml` `rev: v0.4.4`, not venv `ruff 0.16.3`), verifying `ruff check`, `ruff check --select F811 --target-version py312`, `ruff format --check`, end-of-file (EOF) newline, and trailing-whitespace all pass with 0 findings. Run `python3 -m pytest -o addopts="" -m "" -v tests/test_show_history_renamed_citations.py` inside scratch (all collected tests pass, 0 failed). Stage all scratch changes (`git -C .aw/state/696d5y/scratch add -A`), regenerate `.aw/system/cutover/metastore-code.cutover.patch` via `git -C .aw/state/696d5y/scratch diff --cached --binary "$BASE" > .aw/system/cutover/metastore-code.cutover.patch`, verify `git diff -- .aw/system/cutover/metastore-code.cutover.patch` confirms only the `tests/test_show_history_renamed_citations.py` hunk was added (no unintended changes to other files in the code patch), and remove the scratch worktree via `git worktree remove --force .aw/state/696d5y/scratch`.
  - Depends on: E-02
  - Expected outcome: All collected tests in `tests/test_show_history_renamed_citations.py` pass with 0 failures on the switched tree, pre-commit-cache `ruff 0.4.4` reports 0 lint/format issues, `.aw/system/cutover/metastore-code.cutover.patch` is regenerated cleanly against `$BASE` with only the `tests/test_show_history_renamed_citations.py` hunk added, and `.aw/state/696d5y/scratch` is removed.
  - Execution state: performed

- [x] E-04 In the executing checkout, confirm `git status --short` shows only `- Scope-Paths:` modified (no live edit to `tests/test_show_history_renamed_citations.py`), and run `python3 -m pytest tests/test_show_history_renamed_citations.py tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py` followed by the bare core test suite (`python3 -m pytest`).
  - Depends on: E-03
  - Expected outcome: All collected tests in live `tests/test_show_history_renamed_citations.py`, both cutover patch guard suites, and the bare core test suite exit 0 with 0 failures.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/migrations/m0001_convert.py::build_record_log` emits migrated legacy history lines as `"op": "legacy"`, `"source": "history"`, `"position": pos`, `"ordering_confidence": "unknown"`, `"line": raw_line` events in `.aw/records/meta/<id6>.jsonl`.
- `agent_workflows/artifact_meta.py::replay` requires every contiguous `append` run to have `append == first_seq` and identical `at` and `actor` across all events in that run.
- `agent_workflows/meta_cli.py::normalize_event` maps `"line"` onto `ev["message"]` when `"op": "legacy"`, and `agent_workflows/meta_cli.py::_fmt_event_row` (called by `agent_workflows/meta_cli.py::render_history_human`) renders `" legacy "` in the human table, so `_detail_lines(out)` in `tests/test_show_history_renamed_citations.py` continues to match all 3 legacy rows unchanged.
- `agent_workflows/meta_cli.py::_historical_filename_map` runs under `agent_workflows/artifact_meta.py::ephemeral_if_uninitialized`, so a schema-2 repo without `.aw/state/index.db` and with no rename events still returns `{}` and creates no `.aw/state/index.db`.
- `.pre-commit-config.yaml` pins `ruff-pre-commit` at `rev: v0.4.4` (cached under the local pre-commit cache, distinct from venv `ruff 0.16.3` on `PATH`); formatting the scratch edit with pre-commit-cache `ruff 0.4.4` prevents hook-induced rewrites during `cxxmyv`.

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `5qyba0` rehearsal run `run-20261201T214211Z-960006` (`02-5qyba0.json`, backlog `g3ovsb`) | `tests/test_show_history_renamed_citations.py` is absent from `.aw/system/cutover/metastore-code.cutover.patch`; 10 of 15 tests fail on the switched schema-2 tree because `_write_citer` writes a schema-1 bullet fixture (`text_only=True`) with no `meta/hx0001.jsonl` log. |

## Proposed changes (ordered, validatable)

1. E-01: Build `.aw/state/696d5y/scratch` on `HEAD` plus docs patch (`BASE`) plus code patch and confirm the baseline `orphan: no metadata log meta/hx0001.jsonl` failures.
2. E-02: Convert `_write_citer` and the affected assertions in `tests/test_show_history_renamed_citations.py` inside scratch to schema-2 log format with imported `op: "legacy"` events.
3. E-03: Pass pre-commit-cache `ruff 0.4.4` check/format and all collected tests in `tests/test_show_history_renamed_citations.py` inside scratch, regenerate `.aw/system/cutover/metastore-code.cutover.patch` against `$BASE` with only the target test hunk added, and remove scratch.
4. E-04: Verify live `tests/test_show_history_renamed_citations.py`, both cutover patch guard suites, and bare core `pytest` on `main`.

## Deferred / out of scope (with reason)

- Updating retired `INDEX.md` allowlist fixture in `tests/test_agents_block_target_neutral.py` inside `.aw/system/cutover/metastore-code.cutover.patch` (Order 348, `4xjdl3`, backlog `owalp5`).
  - Carrier: 4xjdl3
- Full clone cutover rehearsal verifying all hooks and both test tiers (Order 260, `5qyba0`).
  - Carrier: 5qyba0

## Scope check

- Over-scope: none. Edits only `.aw/system/cutover/metastore-code.cutover.patch` (adding the schema-2 conversion hunk for `tests/test_show_history_renamed_citations.py`) and this plan.
- Under-scope: none. Covers every AC-41 case-4 behavior in `tests/test_show_history_renamed_citations.py`, `replay()` `append`/`at` validity, pre-commit-cache `ruff 0.4.4` hygiene, patch-diff scoping, and both live and switched-tree validation.

## Required tests / validation

- Inside `.aw/state/696d5y/scratch` (E-03): pre-commit-cache `ruff 0.4.4` (`check`, `check --select F811 --target-version py312`, `format --check`) and `python3 -m pytest -o addopts="" -m "" -v tests/test_show_history_renamed_citations.py` (all collected tests pass, 0 failed)
- On `main` (E-04): `python3 -m pytest tests/test_show_history_renamed_citations.py tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py` and bare `python3 -m pytest`

## Spec / documentation sync

- N/A: Test-only cutover patch conversion enforcing existing specification `4sd62s` AC-41 case 4 on schema-2 repositories.

## Open questions

None open.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste the recorded `BASE` tree id and the baseline scratch-tree `python3 -m pytest -o addopts="" -m "" tests/test_show_history_renamed_citations.py` summary reproducing the `orphan: no metadata log meta/hx0001.jsonl` failures before edits (10 of 15 failing at authoring).
  - Observed evidence:
    ```text
    BASE=54fca5c3481df643da01e4b76571244fd43963c8
    ============================= test session starts ==============================
    platform linux -- Python 3.14.6, pytest-8.2.2, pluggy-1.6.0
    Using --randomly-seed=2878968201
    configfile: pyproject.toml
    plugins: anyio-4.14.1, randomly-4.1.0, cov-7.1.0, xdist-3.8.0
    collected 15 items

    tests/test_show_history_renamed_citations.py F.FF..FF.FFFF.F             [100%]
    ...
    E       AssertionError: == plans/pending/20261106-hxset-01-hx0001-legacy-plan.ipd.md (hx0001, status -)
    E            invalid record: invalid record hx0001: orphan: no metadata log meta/hx0001.jsonl
    E         FAIL     1 invalid record(s) for 'hx0001'; fix the metadata, then rerun (no stale state is shown)
    ...
    E       ValueError: invalid record hx0001: orphan: no metadata log meta/hx0001.jsonl
    =========================== short test summary info ============================
    FAILED tests/test_show_history_renamed_citations.py::test_cli_history_displays_current_filenames_for_renamed_citations
    FAILED tests/test_show_history_renamed_citations.py::test_json_outputs_keep_raw_message_and_schema[argv1]
    FAILED tests/test_show_history_renamed_citations.py::test_show_history_data_carries_no_rename_map
    FAILED tests/test_show_history_renamed_citations.py::test_json_outputs_keep_raw_message_and_schema[argv0]
    FAILED tests/test_show_history_renamed_citations.py::test_display_replacement_is_neutralized
    FAILED tests/test_show_history_renamed_citations.py::test_render_history_human_of_show_history_displays_current_filenames
    FAILED tests/test_show_history_renamed_citations.py::test_unmigrated_legacy_repo_history_renders_verbatim
    FAILED tests/test_show_history_renamed_citations.py::test_agent_output_is_unchanged_by_rename_display
    FAILED tests/test_show_history_renamed_citations.py::test_stored_history_keeps_raw_legacy_filenames
    FAILED tests/test_show_history_renamed_citations.py::test_non_renamed_moves_lookalikes_and_ambiguous_basenames_stay_verbatim
    ========================= 10 failed, 5 passed in 1.02s =========================
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `git -C .aw/state/696d5y/scratch diff -- tests/test_show_history_renamed_citations.py` (or the matching hunk from `.aw/system/cutover/metastore-code.cutover.patch`) showing `_write_citer` writing `checkpoint` plus `op: "legacy"` log events with valid `append`/`at` alignment and returning the plan path, plus the updated storage, JSON, agent, and no-rename assertions.
  - Observed evidence:
    ```diff
    diff --git a/tests/test_show_history_renamed_citations.py b/tests/test_show_history_renamed_citations.py
    index 1d5440cba..6606ba77a 100644
    --- a/tests/test_show_history_renamed_citations.py
    +++ b/tests/test_show_history_renamed_citations.py
    @@ -25,7 +25,6 @@ from unittest.mock import patch
     import pytest

     from agent_workflows import artifact_meta, cli, meta_cli
    -from tests.record_builder import RecordBuilder

     pytestmark = pytest.mark.core

    @@ -210,21 +209,39 @@ def _write_ambiguous_specs(repo: Path) -> None:


     def _write_citer(repo: Path, lines: List[str]) -> Path:
    -    p = _records(repo) / "plans" / "pending" / CITER_NAME
    -    p.write_text(
    -        RecordBuilder().plan(
    -            id6=CITER_ID,
    -            title="Legacy plan",
    -            status="approved",
    -            set="hxset",
    -            order=1,
    -            history=lines,
    -            body="## Goal\n\nBody.\n",
    -            text_only=True,
    -        ),
    -        encoding="utf-8",
    -    )
    -    return p
    +    at = "2026-11-09T12:00:00Z"
    +    events: List[Dict[str, Any]] = [
    +        _ev(
    +            0,
    +            "checkpoint",
    +            append=0,
    +            at=at,
    +            path=f"plans/pending/{CITER_NAME}",
    +            fields={
    +                "id": CITER_ID,
    +                "type": "ipd",
    +                "status": "approved",
    +                "set": "hxset",
    +                "order": 1,
    +                "title": "Legacy plan",
    +            },
    +        )
    +    ]
    +    for pos, raw_line in enumerate(lines):
    +        events.append(
    +            _ev(
    +                pos + 1,
    +                "legacy",
    +                append=0,
    +                at=at,
    +                source="history",
    +                position=pos,
    +                ordering_confidence="unknown",
    +                line=raw_line,
    +            )
    +        )
    +    _write_log_artifact(repo, CITER_ID, events, "approved")
    +    return _records(repo) / "plans" / "pending" / CITER_NAME


     CITE_BASENAME = f"- 2026-11-03 approved (aw set): supersedes {SPEC_OLD} per review"
    @@ -309,11 +326,15 @@ def test_display_replacement_is_neutralized(tmp_path: Path) -> None:
     def test_stored_history_keeps_raw_legacy_filenames(tmp_path: Path) -> None:
         repo = _renamed_repo(tmp_path)
         citer = _records(repo) / "plans" / "pending" / CITER_NAME
    -    before = citer.read_bytes()
    -    _run(repo, [CITER_ID, "--history"])
    -    assert citer.read_bytes() == before
    +    log = _records(repo) / "meta" / f"{CITER_ID}.jsonl"
    +    before_md = citer.read_bytes()
    +    before_log = log.read_bytes()
    +    rc, out, _ = _run(repo, [CITER_ID, "--history"])
    +    assert rc == 0, out
    +    assert citer.read_bytes() == before_md
    +    assert log.read_bytes() == before_log
         rows = artifact_meta.history(CITER_ID, project_context=meta_cli.meta_context(repo))
    -    lines = [r.get("line") for r in rows]
    +    lines = [r.get("line") for r in rows if r.get("op") == "legacy"]
         assert lines == CITER_LINES


    @@ -333,7 +354,9 @@ def test_json_outputs_keep_raw_message_and_schema(
         doc = json.loads(out)
         assert set(doc["data"]) == {"selector", "records"}
         [rec] = doc["data"]["records"]
    -    assert [e["message"] for e in rec["history"]] == CITER_LINES
    +    assert [
    +        e["message"] for e in rec["history"] if e.get("op") == "legacy"
    +    ] == CITER_LINES
         assert SPEC_NEW not in out and PLAN_NEW not in out


    @@ -343,14 +366,18 @@ def test_show_history_data_carries_no_rename_map(tmp_path: Path) -> None:
         assert set(res.data) == {"selector", "records"}
         serialized = json.dumps(res.to_dict())
         assert SPEC_NEW not in serialized and PLAN_NEW not in serialized
    -    assert [e["message"] for e in res.data["records"][0]["history"]] == CITER_LINES
    +    assert [
    +        e["message"]
    +        for e in res.data["records"][0]["history"]
    +        if e.get("op") == "legacy"
    +    ] == CITER_LINES


     def test_agent_output_is_unchanged_by_rename_display(tmp_path: Path) -> None:
         repo = _renamed_repo(tmp_path)
         rc, out, _ = _run(repo, [CITER_ID, "--history", "--agent"])
         assert rc == 0
    -    assert f"{CITER_ID}-events:3" in out
    +    assert f"{CITER_ID}-events:4" in out
         assert SPEC_NEW not in out and PLAN_NEW not in out


    @@ -432,7 +459,7 @@ def test_old_basename_still_current_for_another_artifact_is_not_mapped(


     # ---------------------------------------------------------------------------------------------
    -# (d) uninitialized, empty and unmigrated repositories
    +# (d) uninitialized, empty, and no-rename repositories
     # ---------------------------------------------------------------------------------------------


    @@ -445,6 +472,7 @@ def test_map_on_empty_repo_is_empty_and_creates_no_cache(tmp_path: Path) -> None
     def test_map_on_unmigrated_legacy_repo_is_empty_and_creates_no_cache(
         tmp_path: Path,
     ) -> None:
    +    """Repository with imported legacy history events and zero rename events returns {}."""
         repo = _repo(tmp_path)
         _write_citer(repo, CITER_LINES)
         assert meta_cli._historical_filename_map(meta_cli.meta_context(repo)) == {}
    @@ -452,6 +480,7 @@ def test_map_on_unmigrated_legacy_repo_is_empty_and_creates_no_cache(


     def test_unmigrated_legacy_repo_history_renders_verbatim(tmp_path: Path) -> None:
    +    """Imported legacy history renders verbatim when no rename events exist."""
         repo = _repo(tmp_path)
         _write_citer(repo, CITER_LINES)
         rc, out, _ = _run(repo, [CITER_ID, "--history"])
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste pre-commit-cache `ruff --version` (`0.4.4`), `ruff check`, `ruff check --select F811 --target-version py312`, `ruff format --check` outputs (all exit 0), scratch-tree `python3 -m pytest -o addopts="" -m "" -v tests/test_show_history_renamed_citations.py` output showing all collected tests passing with 0 failures (covering display replacement, control-character neutralization, raw-storage preservation, JSON/agent raw output, non-renamed/lookalike/ambiguous verbatim handling, and no-rename verbatim rendering), `git diff --stat -- .aw/system/cutover/metastore-code.cutover.patch` confirming only the `tests/test_show_history_renamed_citations.py` hunk was added, and `git worktree list` confirming `.aw/state/696d5y/scratch` was removed.
  - Observed evidence:
    ```text
    ruff 0.4.4
    All checks passed!
    All checks passed!
    1 file already formatted
    EOF newline and trailing-whitespace checks passed

    ============================= test session starts ==============================
    platform linux -- Python 3.14.6, pytest-8.2.2, pluggy-1.6.0
    Using --randomly-seed=2681721579
    configfile: pyproject.toml
    plugins: anyio-4.14.1, randomly-4.1.0, cov-7.1.0, xdist-3.8.0
    collected 15 items

    tests/test_show_history_renamed_citations.py::test_unmigrated_legacy_repo_history_renders_verbatim PASSED [  6%]
    tests/test_show_history_renamed_citations.py::test_display_replacement_is_neutralized PASSED [ 13%]
    tests/test_show_history_renamed_citations.py::test_non_renamed_moves_lookalikes_and_ambiguous_basenames_stay_verbatim PASSED [ 20%]
    tests/test_show_history_renamed_citations.py::test_renamed_artifact_own_history_still_renders PASSED [ 26%]
    tests/test_show_history_renamed_citations.py::test_render_history_human_of_show_history_displays_current_filenames PASSED [ 33%]
    tests/test_show_history_renamed_citations.py::test_map_skips_disposition_moves_and_ambiguous_basenames PASSED [ 40%]
    tests/test_show_history_renamed_citations.py::test_old_basename_still_current_for_another_artifact_is_not_mapped PASSED [ 46%]
    tests/test_show_history_renamed_citations.py::test_map_on_unmigrated_legacy_repo_is_empty_and_creates_no_cache PASSED [ 53%]
    tests/test_show_history_renamed_citations.py::test_show_history_data_carries_no_rename_map PASSED [ 60%]
    tests/test_show_history_renamed_citations.py::test_agent_output_is_unchanged_by_rename_display PASSED [ 66%]
    tests/test_show_history_renamed_citations.py::test_json_outputs_keep_raw_message_and_schema[argv1] PASSED [ 73%]
    tests/test_show_history_renamed_citations.py::test_stored_history_keeps_raw_legacy_filenames PASSED [ 80%]
    tests/test_show_history_renamed_citations.py::test_cli_history_displays_current_filenames_for_renamed_citations PASSED [ 86%]
    tests/test_show_history_renamed_citations.py::test_json_outputs_keep_raw_message_and_schema[argv0] PASSED [ 93%]
    tests/test_show_history_renamed_citations.py::test_map_on_empty_repo_is_empty_and_creates_no_cache PASSED [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 15 passed in 0.70s ==============================

     .aw/system/cutover/metastore-code.cutover.patch | 144 ++++++++++++++++++++++++
     1 file changed, 144 insertions(+)
    +diff --git a/tests/test_show_history_renamed_citations.py b/tests/test_show_history_renamed_citations.py

    git worktree list: only primary checkout [main] (690dea171) and lane [aw/lane/696d5y] (690dea171) remain; .aw/state/696d5y/scratch removed.
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste `git status --short` confirming only `- Scope-Paths:` changed, `python3 -m pytest tests/test_show_history_renamed_citations.py tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py` output (all collected tests passing, 0 failed), and bare `python3 -m pytest` (or `aw suite`) summary output (0 failed).
  - Observed evidence:
    ```text
    # git status --short (before plan evidence update):
     M .aw/system/cutover/metastore-code.cutover.patch

    # Targeted live + cutover patch guard tests:
    python3 -m pytest tests/test_show_history_renamed_citations.py tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py
    .....................                                                    [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    21 passed in 2.45s

    # Full core suite (aw suite):
    3032 passed, 1 skipped, 11 warnings in 71.84s (0:01:11)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) and after `executed:9ho69g` is satisfied; open questions: none open. Scope fence: `- Scope-Paths:` declares only this plan and `.aw/system/cutover/metastore-code.cutover.patch`; justify any necessary out-of-scope edit with `--scope-reason` and any declared-but-unmodified path with `--scope-ack` at finalize. Perform all edits to `tests/test_show_history_renamed_citations.py` strictly inside `.aw/state/696d5y/scratch`, never modifying `tests/test_show_history_renamed_citations.py` or `.aw/system/cutover/metastore-docs.cutover.patch` in the executing checkout. Never weaken an existing AC-41 case-4 assertion. Honesty rule: paste the ACTUAL runner output of every command named in V-01 through V-04. Commits: commit only through `aw commit 696d5y -- <paths>`; never push. Lifecycle transition: in a managed runner lane, stop after committing the updated plan and let the runner run `aw ipd finalize`; in a hand-run session, run `aw ipd finalize` after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`.
