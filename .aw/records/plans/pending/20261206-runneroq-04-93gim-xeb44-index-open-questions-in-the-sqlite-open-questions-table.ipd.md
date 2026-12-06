---
id: 93gim-xeb44
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/93gim-xeb44.jsonl; use `aw show 93gim-xeb44`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Index open questions in the SQLite open_questions table

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Add a rebuildable `open_questions` table to the local metadata cache `.aw/state/index.db` (spec `95cah-bic45` R-04). The cache is a gitignored SQLite file that `agent_workflows/artifact_meta.py` keeps in sync with the tracked records, re-reading only files whose `(mtime_ns, size)` changed. After this child, one query answers "which questions are open or blocking, in which artifact or Set" for both structured `v2` questions (from metadata logs, child `95dor-gud91`) and legacy Markdown `## Open questions` entries, without scanning Markdown. `body_metrics` counts and `aw attention` agree with the table.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Table and legacy parser

- [ ] E-01 Add the `open_questions` table and its three indexes to the cache schema in `agent_workflows/artifact_meta.py`, register it in `artifact_meta.CACHE_TABLES_4_5A`, and bump `artifact_meta.LOADER_VERSION` from `"log_v3"` to `"log_v4"` (`95cah-bic45` R-04).
  - Depends on: none
  - Expected outcome:
    - The `CREATE TABLE IF NOT EXISTS open_questions` statement has exactly the 15 columns and the `PRIMARY KEY (artifact_id, qid)` listed in spec `95cah-bic45` R-04. Indexes exist on `(status, blocking)`, `(set_id, status)`, and `(artifact_id)`.
    - `CACHE_TABLES_4_5A` has 31 entries. `tests/test_artifact_meta_body_cache.py` is updated from 30 to 31, and `tests/test_artifact_meta_read.py` from `"log_v3"` to `"log_v4"`.
    - Opening an existing cache built under `"log_v3"` rebuilds it, through the existing `compute_schema_hash` path.
  - Execution state: pending
- [ ] E-02 Add `open_questions.parse_legacy_open_questions(text)` to `agent_workflows/open_questions.py`, returning one compact record per legacy Markdown `### <qid>:` heading inside `## Open questions` (`95cah-bic45` R-04).
  - Depends on: E-01
  - Expected outcome:
    - Each record holds `qid`, `blocking` (from `- Blocking:`; a missing value reads as `true`, matching `plan_readiness._open_question_blocks`), `status` (`open`, `resolved`, or `deferred`, using the same resolved-word rules as `attention.count_question_stats`), `owner`, and `summary` (the heading text after the `qid`, collapsed to one line and cut to 160 characters).
    - The function works for plan, spec, and backlog bodies. Summed over its output, the open count equals `attention.count_question_stats(text)[0]` and the resolved count equals `[1]` on every plan, spec, and backlog record in this repository, which the V-item checks with a script over the live tree.
  - Execution state: pending

### Task group 2: Incremental sync and counts

- [ ] E-03 Populate `open_questions` incrementally inside `artifact_meta._load_sources` (`95cah-bic45` R-04).
  - Depends on: E-02
  - Expected outcome:
    - When a log (`role == "log"`) is replayed, its `State.open_questions` entries (child `95dor-gud91`) replace that artifact's `format = 'v2'` rows. `summary` is the first 160 characters of the active payload's `subject_and_purpose` on one line, `source_path` is the log's repo-relative POSIX path, and `source_seq` is the entry's `active_seq`. The same step runs `UPDATE open_questions SET artifact_status = ?, set_id = ? WHERE artifact_id = ?` so `legacy` rows of that artifact follow a status transition without reading its `.md` file.
    - When an artifact `.md` file is projected through `artifact_meta._project_artifact_body`, the `legacy` rows for that artifact are replaced from `parse_legacy_open_questions(text_s)` using the text already decoded, so no extra file is opened. A legacy row is not written when a `v2` row with the same `(artifact_id, qid)` exists.
    - A removed source (`role == "removed"`) deletes its rows.
    - Unchanged files cause no reads: the table is written only on the paths that already run for changed files.
  - Execution state: pending
- [ ] E-04 Make `body_metrics.oqs` and `body_metrics.rqs` equal the `open_questions` counts per artifact, and update the uncached fallback in `attention._enrich_body_metrics` to count the same way (`95cah-bic45` R-04).
  - Depends on: E-03
  - Expected outcome:
    - After the rows for an artifact change, `artifact_meta` sets that artifact's `body_metrics.oqs` to its count of `status = 'open'` rows and `rqs` to its count of `status = 'resolved'` rows (`v2` and `legacy` together, with no double count).
    - The `attention._enrich_body_metrics` cache-miss path adds `v2` counts read through a new `artifact_meta.open_question_counts(id6s, project_context=...)` helper, so `aw attention` gives the same numbers with and without a warm cache.
    - `artifact_meta.open_question_rows(*, status=None, blocking=None, set_id=None, artifact_id=None, fmt=None, project_context=None)` returns rows as dicts for children `15dat-bor18` (`aw oq list`) and `38mas-yip75` (runner preflight).
  - Execution state: pending
- [ ] E-05 Add behavioral tests in `tests/test_open_questions_index.py` and update `tests/test_artifact_meta_body_cache.py`, `tests/test_artifact_meta_read.py`, and `tests/test_attention.py` (`95cah-bic45` R-04).
  - Depends on: E-04
  - Expected outcome:
    - On a temporary repository with a plan, a spec, and a backlog item carrying legacy questions, plus a plan with `v2` questions (written through `open_questions.add_question`) and one `v2` question that shares a `qid` with a legacy entry, tests assert the exact `open_questions` rows, the three indexes (`PRAGMA index_list`), the `v2`-over-`legacy` rule, `artifact_status` refresh on both row formats after `aw ipd set`, and parity between `body_metrics`, `aw attention --format json`, and the table.
    - A warm-sync test runs the sync twice on an unchanged tree and counts file opens and directory reads during the second run (by wrapping `builtins.open`, `os.scandir`, and `os.stat`); it asserts that the second run opens no metadata log or `.md` file and adds no `stat()` or `readdir()` call compared with a run on the same tree before this child (the baseline count is measured in the test with `open_questions` projection disabled through a module flag the test patches).
  - Execution state: pending

## Project conventions discovered (Step 0)

- `artifact_meta.LOADER_VERSION` is `"log_v3"`. `artifact_meta.CACHE_TABLES_4_5A` lists 30 tables, and `tests/test_artifact_meta_body_cache.py` asserts `len == 30`. `tests/test_artifact_meta_read.py` asserts `LOADER_VERSION == "log_v3"`.
- `artifact_meta._load_sources` is the single loader entry point. It reads each changed source once into `pre_reads`, replays logs with `artifact_meta.replay`, and calls `artifact_meta._project_artifact_body` with already-decoded Markdown text. Its docstring states "zero extra file opens".
- `artifact_meta._project_artifact_body` computes `oqs, rqs = attention.count_question_stats(text_s)` and writes `body_metrics`.
- `attention._enrich_body_metrics` reads `artifact_meta.body_metrics_batch` and, on a cache miss, reads the file and calls `count_question_stats` itself.
- `plan_readiness._open_question_blocks` treats a missing `Blocking:` value as blocking.
- Cite code by SYMBOL (`module.function`) or by a quoted content string, with a line number only appended to one of those and never alone: an offset expires before this plan executes (advisory `IPD-C801`).

## Findings

| # | Finding | Consequence for this plan |
|---|---|---|
| F-1 | The loader already reads each changed file exactly once. | Both row formats are projected from data the loader already holds, so the table adds no file reads. |
| F-2 | A status transition changes only the log, not the `.md` file. | The log projection must update `artifact_status` for `legacy` rows with an `UPDATE` keyed on `artifact_id`. |
| F-3 | Two code paths compute question counts (cached and lazy). | Both must count `v2` plus `legacy`, or `aw attention` output would depend on cache warmth. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    LOG["changed meta/<id>.jsonl"] --> RP["artifact_meta.replay -> State.open_questions"]
    MD["changed artifact .md"] --> PB["artifact_meta._project_artifact_body"]
    PB --> PL["open_questions.parse_legacy_open_questions"]
    RP --> V2ROWS["open_questions rows format=v2"]
    RP --> ST["UPDATE artifact_status for all rows of artifact"]
    PL --> LROWS["open_questions rows format=legacy (skipped when v2 has same qid)"]
    V2ROWS --> BM["body_metrics.oqs / rqs recount"]
    LROWS --> BM
    BM --> ATT["aw attention"]
    V2ROWS --> API["artifact_meta.open_question_rows (aw oq list, preflight)"]
    LROWS --> API
```

1. Add the table, indexes, and loader version bump (E-01).
2. Add the legacy parser (E-02).
3. Project both formats during sync (E-03).
4. Make the counts agree and add the query helpers (E-04).
5. Add the tests (E-05).

## Deferred / out of scope (with reason)

- `aw oq list` output formatting is owned by child `15dat-bor18`.
  - Carrier: 15dat-bor18
- Moving readiness and lint gates onto the table is owned by child `20zur-yer96`.
  - Carrier: 20zur-yer96

## Scope check

- Over-scope: none.
- Under-scope: none. Every column, index, sync rule, and the count parity of spec `95cah-bic45` R-04 are covered.

## Required tests / validation

- `python3 -m pytest -o addopts="" -q tests/test_open_questions_index.py tests/test_artifact_meta_body_cache.py tests/test_artifact_meta_read.py tests/test_attention.py`
- `python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/open_questions.py agent_workflows/attention.py`
- `aw index rebuild` then `aw attention --format json` (exit 0)
- `python3 -m pytest` (core tier)

## Spec / documentation sync

N/A. This child implements spec `95cah-bic45` R-04 as written.

## Open questions

### OQ-01: Which LOADER_VERSION value does this child use?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: `"log_v4"`, the next value after `"log_v3"`. `tests/test_artifact_meta_body_cache.py` asserts the `log_v<N>` shape and `N >= 2`, so the next integer keeps that contract. If another plan bumps the version first, use the next free integer. RESOLVED 2026-12-06 by evidence: `artifact_meta.LOADER_VERSION` and `tests/test_artifact_meta_body_cache.py`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)—as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction—name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Covers `95cah-bic45` AC-03 (table, indexes, rebuild). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_open_questions_index.py tests/test_artifact_meta_body_cache.py tests/test_artifact_meta_read.py` output showing passing tests that the table has the 15 spec columns and primary key, that `PRAGMA index_list(open_questions)` names the three indexes, that `len(CACHE_TABLES_4_5A) == 31`, and that a cache built under `"log_v3"` is rebuilt on open.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Covers `95cah-bic45` AC-03 (legacy rows across plans, specs, and backlog items). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_open_questions_index.py` output showing `parse_legacy_open_questions` tests for a plan, a spec, and a backlog body, including a missing `Blocking:` read as blocking. Also paste the output of a one-off script, run from the repository root, that calls `parse_legacy_open_questions` and `attention.count_question_stats` on every `.md` file under `.aw/records/plans`, `.aw/records/specs`, and `.aw/records/backlog` and prints the number of files checked and the number of mismatches; the mismatch count must be 0.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Covers `95cah-bic45` AC-03 (v2 and legacy rows, status refresh, warm sync). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_open_questions_index.py` output showing passing tests that a mixed repository yields the exact expected rows for both formats; that a `v2` question with the same `qid` as a legacy entry leaves one `v2` row; that after a plan transition both its `v2` and `legacy` rows carry the new `artifact_status`; that removing a record deletes its rows; and that the warm-sync probe reports zero log or `.md` opens and zero added `stat()`/`readdir()` calls on the second sync.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Covers `95cah-bic45` AC-03 (parity with `body_metrics` and `aw attention`). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_open_questions_index.py tests/test_attention.py` output showing that `body_metrics.oqs`/`rqs` equal the table counts per artifact, that `aw attention --format json` reports the same counts with a warm cache and after the cache file is deleted, and that `open_question_rows` filters by status, blocking, set, artifact, and format.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: Covers `95cah-bic45` AC-03 (whole child). Paste the actual output of the Required tests pytest command with its `N passed` line, naming the passing tests for each unit: the table schema (E-01), `parse_legacy_open_questions` (E-02), `_load_sources` projection of both formats (E-03), `body_metrics` and `aw attention` parity plus `open_question_rows` (E-04). Paste `python3 -m mypy` on `artifact_meta.py`, `open_questions.py`, and `attention.py` exiting 0, `aw index rebuild` followed by `aw attention --format json` exiting 0 on this repository, and the core-tier `python3 -m pytest` summary line.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval and after child `95dor-gud91` reaches `executed` (`item_dependencies: executed:95dor-gud91`). Scope fence (declared in `.aw/records/meta/93gim-xeb44.jsonl`): `agent_workflows/artifact_meta.py`, `agent_workflows/open_questions.py`, `agent_workflows/attention.py`, `tests/test_open_questions_index.py`, `tests/test_artifact_meta_body_cache.py`, `tests/test_artifact_meta_read.py`, `tests/test_attention.py`; justify any edit outside these paths with `--scope-reason` at finalize. Hard-MUST honesty rule: paste the actual command output for every test and type-check claimed in the `V-*` items; never claim success you did not run. Commit only scoped changes with `aw commit 93gim-xeb44 -- <paths>`. Do not push. Under a managed runner lane, leave lifecycle finalization to the runner after recording evidence and committing; outside a managed runner lane, finalize only through `aw ipd finalize 93gim-xeb44 --actor <agent/model> --message <summary> --apply` after every validation item passes.
