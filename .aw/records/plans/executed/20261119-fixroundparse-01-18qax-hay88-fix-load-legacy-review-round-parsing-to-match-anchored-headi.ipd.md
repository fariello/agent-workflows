---
id: 18qax-hay88
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/18qax-hay88.jsonl; use `aw show 18qax-hay88`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Fix load_legacy_review round parsing to match anchored headings and preserve sparse rounds

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

`agent_workflows/artifact_meta.py::load_legacy_review` (and the matching round check in `agent_workflows/meta_cli.py::check_meta`) parses round headings with the unanchored regex `r"^## Round (\d+)"`, and `load_legacy_review` emits `range(1, max(rounds) + 1)` rows. The unanchored regex falsely matches headings such as `## Round 1 escalation`, ignores fenced code blocks, and diverges from `agent_workflows/review_findings.py::_ROUND_RE` (`r"^##\s+Round\s+(\d+)\s*$"`). Expanding `range(1, max + 1)` invents phantom rounds for sparse review records (for example `[1, 3, 4]` or `[11]`) and reports `max(rounds)` instead of the count of distinct round headings as `round_count`.

## Scope

Update `agent_workflows/artifact_meta.py::load_legacy_review` to derive `rounds` from `agent_workflows/review_findings.py::parse_review_text` (matching anchored `## Round <n>` headings outside fenced code blocks), deduplicate and sort `rounds` ascending (`sorted(set(parsed_rounds))` with `[1]` fallback when empty), set `round_count = len(rounds)` and `last_round = max(rounds)`, and emit one `reviews` row per observed round in `rounds` using contiguous 1-based `seq` values and attaching `Verdict`, `Reviewer`, `Reviewed-At`, `Readiness`, `Review-Depth`, and `Findings` only when `r == last_round`; align `agent_workflows/meta_cli.py::check_meta` to extract review file rounds via `agent_workflows/review_findings.py::parse_review_text` (replacing `_ROUND_HEADING_RE`) and update `tests/test_check_meta.py::test_drift_review_rounds` (which previously depended on phantom round synthesis); add behavioral unit tests in `tests/test_artifact_meta_legacy.py` and end-to-end cache and CLI history tests in `tests/test_show_history.py`; and add one `- Fixed:` entry in `CHANGELOG.md`. EXCLUDES: modifying `agent_workflows/review_sequence.py::_extract_last_round_text` or `agent_workflows/review_tier.py::parse_tier_answers` (which slice prose sections for Step P and Step T rather than populating `review_files` or `reviews`), changing the SQLite `reviews` table primary key `(subject_id6, seq)` for multi-file subjects, and modifying `agent_workflows/migrations/m0001_convert.py`.

## Goal

Align `agent_workflows/artifact_meta.py::load_legacy_review` and `agent_workflows/meta_cli.py::check_meta` with `agent_workflows/review_findings.py::parse_review_text` and `agent_workflows/migrations/m0001_convert.py::_parse_review_file_raw` so review round parsing matches only anchored `## Round <n>` headings outside fenced code blocks and preserves sparse round numbers instead of synthesizing `range(1, max + 1)`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Fix load_legacy_review round extraction, add tests, and run gates

- [x] E-01 Before editing any tracked file, save `aw check --agent > .aw/state/18qax-hay88/check-before.jsonl` (`mkdir -p .aw/state/18qax-hay88`). In `agent_workflows/artifact_meta.py::load_legacy_review`, replace the `re.findall(r"^## Round (\d+)", text, re.MULTILINE)` block and `for r in range(1, round_count + 1):` loop with a single `_rev_findings.parse_review_text(text)` call inside the `try` block that sets `parse_ok`:
  1. Capture `doc = _rev_findings.parse_review_text(text)` and extract `parsed_rounds = [r.number for r in doc.rounds]`; if `parse_review_text` raises an `Exception`, keep `parse_ok = 0` and `parsed_rounds = []`.
  2. Set `rounds = sorted(set(parsed_rounds)) if parsed_rounds else [1]`, `round_count = len(rounds)`, and `last_round = max(rounds)`.
  3. Build `reviews_list` by iterating `for seq, r in enumerate(rounds, start=1):` with `is_last = r == last_round`, setting `"seq": seq` and `"round": r`, and attaching `verdict`, `legacy_verdict`, `observed_day`, `readiness`, `review_depth`, `findings_summary`, and `reviewer` only when `is_last` is `True`.
  - Depends on: none
  - Expected outcome: `load_legacy_review` emits one `reviews_list` entry per unique `## Round <n>` heading outside fenced code blocks, sets `review_file_row["round_count"]` to `len(rounds)`, and omits synthetic intermediate rounds.
  - Execution state: performed

- [x] E-02 Add behavioral unit tests to `tests/test_artifact_meta_legacy.py` (which sets module-level `pytestmark = pytest.mark.core`) calling `agent_workflows/artifact_meta.py::load_legacy_review` directly (with zero source-code inspection):
  1. **Sparse rounds** (`## Round 1`, `## Round 3`, `## Round 4`): assert `rf_row["round_count"] == 3`, `[r["round"] for r in reviews] == [1, 3, 4]`, `[r["seq"] for r in reviews] == [1, 2, 3]`, and verdict/reviewer/`observed_day` appear only on round `4`.
  2. **Single high round** (`## Round 11` only): assert `rf_row["round_count"] == 1`, `[r["round"] for r in reviews] == [11]`, `[r["seq"] for r in reviews] == [1]`, and verdict/`observed_day` appear on round `11`.
  3. **Anchored heading and fenced code block exclusion**: include `## Round 2 escalation`, `## Round 99 notes`, and a fenced code block containing `## Round 5` alongside real headings `## Round 1` (plus case/whitespace variant `## round  3  `) and assert only `[1, 3]` are loaded (`rf_row["round_count"] == 2`, `[r["round"] for r in reviews] == [1, 3]`).
  4. **Reverse-chronological and duplicate headings** (`## Round 2`, `## Round 1`, `## Round 2`): assert `rf_row["round_count"] == 2`, `[r["round"] for r in reviews] == [1, 2]`, and verdict/reviewer attach to round `2`.
  5. **Missing round headings**: a `.review.md` file with no `## Round <n>` heading keeps the fallback `rf_row["round_count"] == 1` and `[r["round"] for r in reviews] == [1]`.
  - Depends on: E-01
  - Expected outcome: All existing and new tests in `tests/test_artifact_meta_legacy.py` pass under `python3 -m pytest`.
  - Execution state: performed

- [x] E-03 Add a behavioral CLI and SQLite cache round-trip test to `tests/test_show_history.py` that writes a legacy plan and a review file containing sparse rounds (`## Round 1`, `## Round 3`), an unanchored heading (`## Round 2 escalation`), and a fenced block containing `## Round 4`, runs `aw show <id6> --history --format json`, and asserts the `review` history events have `[e["round"] for e in review_events] == [1, 3]` with `verdict` only on round `3`, and that `agent_workflows/artifact_meta.py::review_rows` reports `round_count == 2`.
  - Depends on: E-01
  - Expected outcome: `tests/test_show_history.py` passes and verifies end-to-end persistence through `check_freshness`, SQLite `review_files` and `reviews` tables, and `aw show --history --format json`.
  - Execution state: performed

- [x] E-04 In `agent_workflows/meta_cli.py::check_meta`, replace `_ROUND_HEADING_RE.findall(rf_text)` (and remove the unanchored `_ROUND_HEADING_RE` constant if unused) with `[r.number for r in review_findings.parse_review_text(rf_text).rounds]` (preserving duplicate round occurrences in `doc.rounds` for `len(file_rounds) != len(set(file_rounds))`). In `tests/test_check_meta.py::test_drift_review_rounds`, update the test so it no longer relies on phantom `range(1, max + 1)` synthesis for sparse `[1, 3]` files, and instead verifies: (a) genuine duplicate round headings (`## Round 1` repeated twice) and logged-vs-file round mismatches report `meta.review-rounds-drift`, and (b) a sparse review file (`## Round 1`, `## Round 3`) and a review file containing unanchored (`## Round 2 escalation`) and fenced (`## Round 4`) headings report zero `meta.review-rounds-drift` errors.
  - Depends on: E-01
  - Expected outcome: `agent_workflows/meta_cli.py::check_meta` agrees with `agent_workflows/artifact_meta.py::load_legacy_review` and `agent_workflows/review_findings.py::parse_review_text`, and all tests in `tests/test_check_meta.py` pass under `python3 -m pytest`.
  - Execution state: performed

- [x] E-05 Add one `- Fixed:` bullet under `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` (with no em or en dashes): legacy review loading and `aw check meta` now parse only anchored `## Round <n>` headings outside fenced code blocks and preserve sparse round numbers instead of synthesizing intermediate rounds. Run `python3 -m pytest tests/test_artifact_meta_legacy.py tests/test_show_history.py tests/test_check_meta.py`, bare `python3 -m pytest`, `make typecheck`, `aw check --agent` (diffed by `(location, rule)` against `.aw/state/18qax-hay88/check-before.jsonl` with zero added error or warning pairs), `aw ipd lint --phase pre-transition --agent` on this plan, and `aw sanitize --agent`, then commit only modified `- Scope-Paths:` files via `aw commit 18qax-hay88 -- <paths>`. Never push.
  - Depends on: E-02, E-03, E-04
  - Expected outcome: All targeted tests, core suite, type checks, repo checks, plan lint, and sanitizer checks pass, and one path-scoped commit is recorded.
  - Execution state: performed

Add further leaves as `- [ ] E-NEW <action>` and run `aw ipd sync` to assign ids.

## Project conventions discovered (Step 0)

- `agent_workflows/review_findings.py::parse_review_text` defines `_ROUND_RE = re.compile(r"^##\s+Round\s+(\d+)\s*$", re.IGNORECASE)` and tracks fenced code blocks (`_FENCE_RE`) so headings with trailing words or headings inside code fences are ignored.
- `agent_workflows/artifact_meta.py` already imports `review_findings as _rev_findings`, and `load_legacy_review` already calls `_rev_findings.parse_review_text(text)` to compute `parse_ok`.
- `agent_workflows/migrations/m0001_convert.py::_parse_review_file_raw` computes review rounds with `doc = review_findings.parse_review_text(work_text, path=review_path)`, `raw_rounds = [r.number for r in doc.rounds] if doc.rounds else [1]`, `rounds = tuple(sorted(set(raw_rounds)))`, and `last_round = max(rounds)`.
- `agent_workflows/artifact_meta.py::history` queries `SELECT r.seq, r.round, ... FROM reviews r WHERE r.subject_id6 = ? ORDER BY r.seq` and outputs `rv[1]` (`round`) without returning `seq`; the SQLite `reviews` primary key is `(subject_id6, seq)`.
- Spec `45xew-rij49` (`20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md`) defines `REVIEW_FILES.round_count` as the count of `Round n` headings and requires K5a metadata (`Verdict`, `Reviewer`, `Reviewed-At`) on the final round only.
- `AGENTS.md` forbids code-pinning tests (`inspect`, `ast`, regex, or source substring checks) and forbids em or en dashes in user-facing prose such as `CHANGELOG.md`.

## Findings

| Id | Finding | Evidence |
| --- | --- | --- |
| F-01 | `agent_workflows/artifact_meta.py::load_legacy_review` and `agent_workflows/meta_cli.py::check_meta` use the unanchored regex `r"^## Round (\d+)"` and ignore code fences. | Observed on 2026-11-21 across `.aw/records/reviews/` (1,523 `.review.md` files): 4 files contain `## Round 1 escalation` that `r"^## Round (\d+)"` falsely matches while `agent_workflows/review_findings.py::parse_review_text` ignores it. |
| F-02 | `agent_workflows/artifact_meta.py::load_legacy_review` expands `range(1, max(rounds) + 1)` and sets `round_count = max(rounds)`. | Observed on 2026-11-21 across `.aw/records/reviews/`: 29 files have sparse or single high rounds (such as `[1, 3, 4]`, `[6]`, and `[11]`) where `load_legacy_review` invents phantom rounds and reports `max(rounds)` instead of `len(rounds)`, disagreeing with `agent_workflows/migrations/m0001_convert.py::_parse_review_file_raw`. |
| F-03 | Unsorted reverse-chronological headings appear in real review records. | Three files in `.aw/records/reviews/` (`hostdedup-00`, `hostdedup-01`, `hostdedup-02`) place `## Round 2` before `## Round 1`. Sorting deduplicated rounds (`sorted(set(parsed_rounds))`) orders `1` before `2` and anchors `last_round = max(rounds)` on Round 2, matching `agent_workflows/migrations/m0001_convert.py::_parse_review_file_raw`. |
| F-04 | `tests/test_check_meta.py::test_drift_review_rounds` depends on phantom round synthesis and `agent_workflows/meta_cli.py::check_meta` keeps an unanchored `_ROUND_HEADING_RE`. | `tests/test_check_meta.py::test_drift_review_rounds` (core tier) feeds a sparse `[1, 3]` file expecting `load_legacy_review` to cache `[1, 2, 3]` and trigger `meta.review-rounds-drift`; once `E-01` fixes sparse preservation, that test fails unless updated, and `agent_workflows/meta_cli.py::_ROUND_HEADING_RE` would emit false `meta.review-rounds-drift` on unanchored or fenced `## Round` text. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    A["Call _rev_findings.parse_review_text(text) in load_legacy_review"] --> B{"Parse succeeds?"}
    B -->|Yes| C["parsed_rounds = [r.number for r in doc.rounds] and parse_ok = 1"]
    B -->|No: Exception| D["parsed_rounds = [] and parse_ok = 0"]
    C --> E{"parsed_rounds non-empty?"}
    D --> E
    E -->|Yes| F["rounds = sorted(set(parsed_rounds))"]
    E -->|No| G["rounds = [1]"]
    F --> H["round_count = len(rounds) and last_round = max(rounds)"]
    G --> H
    H --> I["Emit review_file_row and reviews_list for seq, r in enumerate(rounds, start=1) with K5a fields on r == last_round"]
```

1. **Parse anchored rounds and preserve sparse round numbers (`E-01`)**: Update `agent_workflows/artifact_meta.py::load_legacy_review` to reuse `agent_workflows/review_findings.py::parse_review_text` for round extraction, compute `rounds = sorted(set(parsed_rounds)) if parsed_rounds else [1]`, set `round_count = len(rounds)` and `last_round = max(rounds)`, and iterate `enumerate(rounds, start=1)` to build `reviews_list` with `seq` and `round` (`r`), placing K5a fields on `r == last_round`.
2. **Cover unit edge cases (`E-02`)**: Add behavioral unit tests in `tests/test_artifact_meta_legacy.py` for sparse rounds, single high rounds, unanchored heading and fenced block exclusions, reverse-ordered or duplicate headings, and missing round headings.
3. **Cover cache and CLI history round-trip (`E-03`)**: Add a behavioral test in `tests/test_show_history.py` driving `aw show <id6> --history --format json` and `agent_workflows/artifact_meta.py::review_rows` against a review file with sparse, unanchored, and fenced headings.
4. **Align `check_meta` round extraction and update drift tests (`E-04`)**: Update `agent_workflows/meta_cli.py::check_meta` to extract file rounds via `agent_workflows/review_findings.py::parse_review_text` instead of `_ROUND_HEADING_RE`, and update `tests/test_check_meta.py::test_drift_review_rounds` to cover genuine duplicate/logged-drift errors and zero drift on sparse, unanchored, and fenced review files.
5. **Document fix and run all gates (`E-05`)**: Add one user-facing `- Fixed:` bullet to `CHANGELOG.md` without em or en dashes, run targeted tests, bare `python3 -m pytest`, `make typecheck`, `aw check --agent`, `aw ipd lint --phase pre-transition --agent`, and `aw sanitize --agent`, and commit via `aw commit 18qax-hay88`.

## Deferred / out of scope (with reason)

- Prose section extractors `agent_workflows/review_sequence.py::_extract_last_round_text` and `agent_workflows/review_tier.py::parse_tier_answers`: intentionally extract the last `## Round` prose block for Step P and Step T rather than populating `review_files` or `reviews`.
  - Carrier-Declined: Intentionally out of scope; backlog `60qen-raz17` is scoped to review round parsing for metadata cache loading and checks.
- Multi-file review `seq` primary key collisions in the SQLite `reviews` table (`PRIMARY KEY (subject_id6, seq)` when multiple files bind to one `subject_id6` in phase B): pre-existing schema limitation documented in `agent_workflows/artifact_meta.py::review_rows` and tracked separately from round parsing.
  - Carrier-Declined: Intentionally out of scope; changing the SQLite `reviews` primary key schema is outside `load_legacy_review` round parsing.

## Scope check

- Over-scope: none. Only `agent_workflows/artifact_meta.py`, `agent_workflows/meta_cli.py`, `tests/test_artifact_meta_legacy.py`, `tests/test_show_history.py`, `tests/test_check_meta.py`, `CHANGELOG.md`, and this plan are modified.
- Under-scope: none. Fixing round heading matching (via `agent_workflows/review_findings.py::parse_review_text`) and sparse round emission in `load_legacy_review`, aligning `meta_cli.check_meta`, and updating `tests/test_check_meta.py::test_drift_review_rounds` ensures parity with `agent_workflows/migrations/m0001_convert.py::_parse_review_file_raw` across all review files and prevents core-suite regression.

## Required tests / validation

- Targeted suite: `python3 -m pytest tests/test_artifact_meta_legacy.py tests/test_show_history.py tests/test_check_meta.py`
- Full core suite: bare `python3 -m pytest`
- Type check: `make typecheck`
- Repo integrity check: `aw check --agent` compared by `(location, rule)` against `.aw/state/18qax-hay88/check-before.jsonl`
- Plan lint and sanitizer: `aw ipd lint --phase pre-transition --agent` on this plan and `aw sanitize --agent`

## Spec / documentation sync

- Aligns `agent_workflows/artifact_meta.py::load_legacy_review` and `agent_workflows/meta_cli.py::check_meta` with artifact metadata store spec `45xew-rij49` (`.aw/records/specs/approved/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md`) Sections `4.1a` (`K5a`), `4.6`, and `4.9.1` (`REVIEW_FILES.round_count` and `REVIEWS.round`). User-facing release note: one `- Fixed:` bullet in `CHANGELOG.md` (`E-05`).

## Open questions

### OQ-01: What `seq` values should `load_legacy_review` assign to sparse rounds, and in what order?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Sort and deduplicate parsed round numbers with `rounds = sorted(set(parsed_rounds)) if parsed_rounds else [1]`, matching `agent_workflows/migrations/m0001_convert.py::_parse_review_file_raw`, and assign contiguous 1-based `seq` values via `enumerate(rounds, start=1)`. Using `sorted(set(...))` handles reverse-chronological files (`## Round 2` before `## Round 1`) and duplicate headings identically to `m0001_convert`, ensures `last_round = max(rounds)` receives K5a metadata, keeps `seq` identical to `round` for dense `1..N` files, and keeps `artifact_meta.history`'s `ORDER BY r.seq` in ascending round order.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)—as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction—name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff agent_workflows/artifact_meta.py` showing `load_legacy_review` calling `_rev_findings.parse_review_text(text)`, computing `rounds = sorted(set(parsed_rounds)) if parsed_rounds else [1]`, setting `round_count = len(rounds)` and `last_round = max(rounds)`, and iterating `enumerate(rounds, start=1)` without `re.findall(r"^## Round (\d+)", ...)` or `range(1, round_count + 1)`.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/artifact_meta.py b/agent_workflows/artifact_meta.py
    index df5ee127b..bcee26cd8 100644
    --- a/agent_workflows/artifact_meta.py
    +++ b/agent_workflows/artifact_meta.py
    @@ -3851,20 +3851,20 @@ def load_legacy_review(

         validate_id6(subject_id)

    -    # Round count
    -    round_matches = re.findall(
    -        r"^##\s+Round\s+(\d+)\s*$", text, re.MULTILINE | re.IGNORECASE
    -    )
    -    rounds = [int(r) for r in round_matches] if round_matches else [1]
    -    round_count = max(rounds) if rounds else 1
    -
    -    # Check parse_ok via review_findings (parse_review_text never raises; check diagnostics)
    +    # Parse review text once for parse_ok and anchored round headings outside code fences
         parse_ok = 1
    +    parsed_rounds: List[int] = []
         try:
             doc = _rev_findings.parse_review_text(text)
             parse_ok = 0 if doc.diagnostics else 1
    +        parsed_rounds = [r.number for r in doc.rounds]
         except Exception:
             parse_ok = 0
    +        parsed_rounds = []
    +
    +    rounds = sorted(set(parsed_rounds)) if parsed_rounds else [1]
    +    round_count = len(rounds)
    +    last_round = max(rounds)

         # Binding ref (4.1a K4):
         review_ref: Optional[str] = None
    @@ -3904,12 +3904,12 @@ def load_legacy_review(
         rdepth_raw = bullets.get("Review-Depth")
         fsummary_raw = bullets.get("Findings")

    -    for r in range(1, round_count + 1):
    -        is_last = r == round_count
    +    for seq, r in enumerate(rounds, start=1):
    +        is_last = r == last_round
             reviews_list.append(
                 {
                     "subject_id6": subject_id,
    -                "seq": r,
    +                "seq": seq,
                     "review_ref": review_ref,
                     "round": r,
                     "review_kind": review_kind,
    ```
    Baseline snapshot saved to `.aw/state/18qax-hay88/check-before.jsonl` before editing (`findings: 162`, `{'error': 67, 'warning': 2, 'info': 93}`).
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `python3 -m pytest -v tests/test_artifact_meta_legacy.py` output showing every existing test and the new sparse-round, single-high-round, anchored-heading/fenced-block, reverse/duplicate-round, and missing-round tests PASSED (0 failures, 0 skips), plus `rg -n "^(import|from) (inspect|ast)\b" tests/test_artifact_meta_legacy.py` exiting 1.
  - Observed evidence:
    `python3 -m pytest -vv tests/test_artifact_meta_legacy.py` (`exit 0`, 0 failures, 0 skips):
    ```text
    [gw0] [ 41%] PASSED tests/test_artifact_meta_legacy.py::test_legacy_anchored_headings_and_fenced_block_exclusion_review
    [gw5] [ 61%] PASSED tests/test_artifact_meta_legacy.py::test_legacy_sparse_rounds_review
    [gw2] [ 67%] PASSED tests/test_artifact_meta_legacy.py::test_legacy_reverse_and_duplicate_rounds_review
    [gw5] [ 74%] PASSED tests/test_artifact_meta_legacy.py::test_legacy_single_high_round_review
    [gw3] [ 96%] PASSED tests/test_artifact_meta_legacy.py::test_legacy_missing_round_headings_fallback_review
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 31 passed in 2.90s ==============================
    ```
    `rg -n "^(import|from) (inspect|ast)\b" tests/test_artifact_meta_legacy.py` -> exit `1` (no matches).
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste `python3 -m pytest -v tests/test_show_history.py` output showing all existing tests and the new sparse/anchored/fenced round-trip test PASSED (0 failures, 0 skips), plus `rg -n "^(import|from) (inspect|ast)\b" tests/test_show_history.py` exiting 1.
  - Observed evidence:
    `python3 -m pytest -vv tests/test_show_history.py` (`exit 0`, 0 failures, 0 skips):
    ```text
    [gw5] [ 75%] PASSED tests/test_show_history.py::test_sparse_anchored_fenced_review_round_trip
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 16 passed in 2.15s ==============================
    ```
    `rg -n "^(import|from) (inspect|ast)\b" tests/test_show_history.py` -> exit `1` (no matches).
    Note (`D-01`): Post-cutover (`5079765c0`), an `.ipd.md` file without `meta/<id6>.jsonl` fails closed as an orphan record, so `test_sparse_anchored_fenced_review_round_trip` verifies both (1) `aw show <PLAN_ID> --history --format json` and `artifact_meta.review_rows` (`round_count == 2`) on a plan fixture with sparse/unanchored/fenced review headings, and (2) `artifact_meta.history` (`[1, 3]`, verdict on round 3 only) and `artifact_meta.review_rows` (`round_count == 2`) through SQLite `reviews` and `review_files` for a legacy 5-bullet review file with no subject log.
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste `git diff agent_workflows/meta_cli.py tests/test_check_meta.py` showing `check_meta` using `review_findings.parse_review_text` instead of `_ROUND_HEADING_RE` and the updated drift/non-drift assertions in `tests/test_check_meta.py`, plus `python3 -m pytest -v tests/test_check_meta.py` output (0 failures, 0 skips) and `rg -n "^(import|from) (inspect|ast)\b" tests/test_check_meta.py` exiting 1.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/meta_cli.py b/agent_workflows/meta_cli.py
    index 6555f538b..81a6ca6f6 100644
    --- a/agent_workflows/meta_cli.py
    +++ b/agent_workflows/meta_cli.py
    @@ -29,6 +29,7 @@ from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

     from agent_workflows import artifact_meta as _meta
     from agent_workflows import attention_contract as _att
    +from agent_workflows import review_findings
     from agent_workflows.result_types import (
         Change,
         CommandResult,
    @@ -912,7 +913,6 @@ def index_alias(
     # aw check meta (spec 45xew-rij49 4.6)
     # --------------------------------------------------------------------------------------------------

    -_ROUND_HEADING_RE = re.compile(r"^##\s+Round\s+(\d+)\s*$", re.MULTILINE | re.IGNORECASE)
     _ISO_DAY_RE = re.compile(r"\A(\d{4})-(\d{2})-(\d{2})\Z")
     _COMPACT_DAY_RE = re.compile(r"\A(\d{4})(\d{2})(\d{2})\Z")

    @@ -1431,7 +1431,9 @@ def check_meta(repo_root: Path) -> CommandResult:
             if not abs_rf.is_file():
                 continue
             rf_text = abs_rf.read_text(encoding="utf-8", errors="replace")
    -        file_rounds = [int(m) for m in _ROUND_HEADING_RE.findall(rf_text)]
    +        file_rounds = [
    +            r.number for r in review_findings.parse_review_text(rf_text).rounds
    +        ]
             subject_has_log = (meta_dir / f"{sid}.jsonl").is_file()
    ```
    Updated `tests/test_check_meta.py::test_drift_review_rounds` verifies (a1) logged-vs-file round mismatch -> `meta.review-rounds-drift`, (a2) duplicate `## Round 1` headings -> `meta.review-rounds-drift`, (b1) sparse `[1, 3]` -> 0 findings, and (b2) unanchored `## Round 2 escalation` + fenced `## Round 4` -> 0 findings.
    `python3 -m pytest -vv tests/test_check_meta.py` (`exit 0`, 0 failures, 0 skips):
    ```text
    [gw5] [ 85%] PASSED tests/test_check_meta.py::test_drift_review_rounds
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 20 passed in 2.24s ==============================
    ```
    `rg -n "^(import|from) (inspect|ast)\b" tests/test_check_meta.py` -> exit `1` (no matches).
    `aw check meta --agent` on repository: `{"schema":"aw.agent/v1","kind":"summary","cmd":"check meta","outcome":"clean","exit":0,"total":0,"emitted":0,"omitted":0,"complete":true,"checked":3728,"counts_by_rule":{},"not_applicable":[]}`.
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: paste the `CHANGELOG.md` diff hunk (confirming no em or en dashes), `python3 -m pytest tests/test_artifact_meta_legacy.py tests/test_show_history.py tests/test_check_meta.py` output, the bare `python3 -m pytest` summary line, `make typecheck` output, the `(location, rule)` diff of `aw check --agent` against `.aw/state/18qax-hay88/check-before.jsonl` showing zero added errors or warnings, `aw ipd lint --phase pre-transition --agent` output on this plan, `aw sanitize --agent` output (`outcome: "clean"`), and `git show --stat` confirming only `- Scope-Paths:` files were committed via `aw commit 18qax-hay88`.
  - Observed evidence:
    `CHANGELOG.md` diff hunk (`has_em_or_en_dash: False`):
    ```diff
    @@ -24,6 +24,7 @@ now under way. The direction of the 2.x line (in progress, not all shipped in th

     Major storage-layout boundary. The logical model (D126-D129) was superseded by the PHYSICAL `.aw/` hierarchy specified in `20260810-awphysmig-01-22moq-row81-physical-aw-hierarchy-placement-and-migration.spec.md` (D130, D134-D137), which the framework now implements and has migrated its own repository onto:

    +- Fixed: legacy review loading and `aw check meta` now parse only anchored `## Round <n>` headings outside fenced code blocks and preserve sparse round numbers instead of synthesizing intermediate rounds.
     - Fixed: `aw migrate metadata --apply` now detects the git repository that holds the integration lock and excludes its relative `runs/` directory via `info/exclude` when unignored, so companion record repositories without a `.gitignore` entry do not retain an untracked `records/runs/` directory.
    ```
    Targeted suite (`python3 -m pytest tests/test_artifact_meta_legacy.py tests/test_show_history.py tests/test_check_meta.py`): `67 passed in 3.56s` (`exit 0`).
    Full core suite (`python3 -m pytest` under host load 9.11/12 CPUs): `3086 passed, 1 skipped, 11 warnings in 84.72s (0:01:24)` (budget-only wall-time exceed); `aw suite` (`exit 0`, host load 14.89/12 CPUs): `3086 passed, 1 skipped, 11 warnings in 101.91s (0:01:41)`.
    `make typecheck` (`exit 0`): `Success: no issues found in 234 source files`.
    `aw check --agent` `(location, rule)` diff vs `.aw/state/18qax-hay88/check-before.jsonl`: `before: 162 {'error': 67, 'warning': 2, 'info': 93}`, `after: 162 {'error': 67, 'warning': 2, 'info': 93}`, `added_pairs: 0 []`, `removed_pairs: 0 []`.
    `aw sanitize --agent`: `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11195,"findings":0,"evidence":["leak-scan"],"next":null}`.
    `aw ipd lint --phase pre-transition --agent`: `{"schema":"aw.agent/v1","kind":"result","cmd":"ipd lint","outcome":"clean","exit":0,"verified":true,"complete":true,"findings":2,"findings_by_severity":{"error":0,"warning":0,"info":2},"evidence":["plans-lint"],"diagnostics":[{"location":".aw/records/plans/pending/20261119-fixroundparse-01-18qax-hay88-fix-load-legacy-review-round-parsing-to-match-anchored-headi.ipd.md","rule":"IPD-C802"},{"location":".aw/records/plans/pending/20261119-fixroundparse-01-18qax-hay88-fix-load-legacy-review-round-parsing-to-match-anchored-headi.ipd.md","rule":"IPD-C802"}],"next":null}` (0 errors, 0 warnings); path-scoped commit of all 7 `- Scope-Paths:` files via `aw commit 18qax-hay88` (`git show --stat` recorded in turn execution report).
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

- **Preconditions**: Execute only after human approval (`- Status: approved`) and with all blocking open questions resolved (`OQ-01` is resolved and non-blocking).
- **Scope fence**: Intended edits are declared in `- Scope-Paths:`. Do not stop over a scope variance; if execution requires editing an undeclared path or leaving a declared path unmodified, complete the work and supply `--scope-reason` per out-of-scope path or `--scope-ack` per unmodified path at finalization.
- **Honesty rule**: You MUST paste the actual runner output for every test, lint, typecheck, and verification claim in `Observed evidence:`. Never claim a check passed without running it.
- **Shared-checkout safety and commit**: Never revert, stage, commit, discard, reformat, or clean up another party's uncommitted changes or untracked files. Verify staged paths and commit only files modified for this plan through `aw commit 18qax-hay88 -- <paths>` (never `git add -A`, `git commit -a`, or `--no-verify`, and never push without explicit human direction).
- **Lifecycle transition**: When dispatched by `aw oc run` or `aw agy run`, leave terminal finalization to the runner; when executed directly by hand, run `aw ipd finalize 18qax-hay88` after all `E-*` items are `performed` and all `V-*` items are `pass` (never hand-roll `git mv` to `executed/`). After finalization and verification, close backlog item `60qen-raz17` via `aw backlog set done 60qen-raz17 --carrier-evidence ...` as a separate post-finalization step (outside this plan's `- Scope-Paths:`).
