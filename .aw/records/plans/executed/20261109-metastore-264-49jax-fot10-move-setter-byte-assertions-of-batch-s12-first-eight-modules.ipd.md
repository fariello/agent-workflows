---
id: 49jax-fot10
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/49jax-fot10.jsonl; use `aw show 49jax-fot10`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Move setter-byte assertions of batch S12 first eight modules onto the helper

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

Spec `45xew-rij49` C10a requires `main` to read and write exactly one metadata format at every commit, so the cutover commit (Order 13, `45mih-hop53`) must switch the format and every test that asserts on it at once. `45mih-hop53` E-07 carried, as one item, "convert the setter-byte assertions to `artifact_meta.read` plus the in-file mirror" (`36koq-piq50` Deferred row). Measured 2026-11-07 at `ac76110f4`: `rg -n "assert.*['\"]- (Status|Priority|Blocks-Release|Work-Kind|From-Backlog|From-Spec|Readiness|Approval|Set|Order|Kind|Id|Gate-Kind|Gate-Ref|Item-Dependencies|Graduated-To|Close-Evidence|Release-Exempt-(Kind|Ref)):" tests`, minus lines over command output and minus the legacy-grammar test modules, prints 518 candidate lines in 81 test modules; the 7 modules that `65fan-nod14` E-08 already retargets hold 51 of them, leaving 467 in 74 modules. Converting them inside the attended cutover would hide several hundred steps in one item of a plan that cannot be retried cheaply. This work CAN move earlier without changing `main`'s on-disk format: the helper asserts through the ACTIVE format, which is the legacy format until the cutover, so every converted test still checks the same bytes today and needs no edit when the cutover flips the builder. Round-3 split of `73qis-dig68` (research `22weq-nix66`): this part converts S12a and S12b; the helper is `79xav-cud38` E-01 (formerly `69dud-voh88` E-01).

## Scope

Batches S12a and S12b: 8 modules (`tests/test_records_only_lane_rederive.py`, `tests/test_releases_cli.py`, `tests/test_release_sentinel_succession.py`, `tests/test_releases.py`, `tests/test_rereview_reviewed_plan.py`, `tests/test_review_record_classifier.py`, `tests/test_review_rereview.py`, `tests/test_review_sequence.py`). EXCLUDES the `73qis-dig68` exclusions: switching `RECORD_FORMAT` to `log`, the log branch of the helper, displayed-output assertions, legacy-format subject tests, the `review-pilot` corpus, production code.

## Goal

Every setter-byte assertion in this part's 8 test modules goes through the format-aware field helper, with identical per-test outcomes before and after.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

Batch rule, applied to every batch E-item of this plan:
1. Record the unmodified per-test outcome list of the batch's modules: `python3 -m pytest -o addopts="" -m "" -p no:randomly -n 0 -rA <modules> | grep -E "^(PASSED|FAILED|ERROR|SKIPPED|XFAIL|XPASS) " | sed -E 's/ - .*//' | sort > .aw/state/49jax-fot10/<batch>-before.txt`. For a batch restricted to named test classes, pass the `<module>::<Class>` node ids.
2. In each named module (or class), replace every SETTER-BYTE assertion with a call to the helper of `tests/record_builder.py` added by `79xav-cud38` E-01, formerly `69dud-voh88` E-01 (`assert_field(path, field, value)` and `assert_no_field(path, field)`). A setter-byte assertion is an `assertIn`/`assertNotIn`/`assert ... in` over the text of a RECORD FILE that names a front-matter bullet (`- Status:`, `- Priority:`, `- Blocks-Release:` and the other F-28 fields). An assertion over command OUTPUT (stdout, stderr, a rendered message) is a `displayed-output assertion` and is NOT converted; an assertion whose subject is the legacy grammar itself (a legacy-loader, migration or quoted-example test) is `legacy-format subject` and is NOT converted.
3. Re-run the same command into `<batch>-after.txt` and require `diff` to print nothing. A conversion that would change what a test checks (for example a test that asserts the exact bullet spelling, such as whitespace after the colon) stops and is reported with its node id; it is listed as `setter-byte, exact spelling` in F-28 for `45mih-hop53`, not weakened.
4. Count the remaining matches of the F-28 pattern in the batch's modules and give each remaining line one class: `converted` (none should remain), `displayed-output assertion`, `legacy-format subject` or `setter-byte, exact spelling`.
5. The helper never reads production source, and no test gains a source-reading assertion.

### Task group 1: work

- [x] E-01 (first part of `73qis-dig68` E-02 (S12)) Batch S12a: convert the setter-byte assertions of `tests/test_records_only_lane_rederive.py`, `tests/test_releases_cli.py`, `tests/test_release_sentinel_succession.py`, `tests/test_releases.py` (F-28). Apply the batch rule with `<batch>` = `S12a`.
  - Depends on: none
  - Expected outcome: an empty before/after `diff` for the S12a outcome lists; the remaining F-28 matches in these modules pasted with a class on each and no `setter-byte` row left unconverted except `setter-byte, exact spelling` rows with their node ids.
  - Execution state: performed

- [x] E-02 (second part of `73qis-dig68` E-02 (S12); its last two modules are in `68rib-xan61`) Batch S12b: convert the setter-byte assertions of `tests/test_rereview_reviewed_plan.py`, `tests/test_review_record_classifier.py`, `tests/test_review_rereview.py`, `tests/test_review_sequence.py` (F-28). Apply the batch rule with `<batch>` = `S12b`.
  - Depends on: none
  - Expected outcome: an empty before/after `diff` for the S12b outcome lists; the remaining F-28 matches in these modules pasted with a class on each and no `setter-byte` row left unconverted except `setter-byte, exact spelling` rows with their node ids.
  - Execution state: performed

- [x] E-03 Finish this part: run the batch rule's command over the 8 modules of this plan once more and confirm the outcome multiset equals the union of the `-before.txt` lists of S12a, S12b; write this plan's F-28 rows (one row per remaining match with its class) and F-29 (per-module PASSED, FAILED, SKIPPED and XFAIL counts of the after run) so `73qis-dig68` E-11 can assemble the part table; run `aw sanitize --agent`; commit through `aw commit 49jax-fot10 -- <each changed path>`, never `git add -A`, a bare `git add` or `git commit -a`. Never push.
  - Depends on: E-01, E-02
  - Expected outcome: the union comparison is empty; F-28 and F-29 for this part are written; every commit is path-scoped to Scope-Paths.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Test data comes from ONE builder, `tests/record_builder.py` (`60yas-fez88`/`36koq-piq50`), which writes through `artifact_meta`; `45mih-hop53` E-07 switches it to `RECORD_FORMAT = "log"` in the cutover commit.
- Tests are behavioral (AGENTS.md "TEST OUTCOMES, NOT CODE STRUCTURE"); core modules set `pytestmark = pytest.mark.core`; `pyproject.toml` `addopts` deselects `slow` and `livecorpus`, so a complete comparison passes `-m ""`, and `pytest-randomly` is installed, so a deterministic order needs `-p no:randomly`.
- `artifact_meta.read_text(text, *, record_type=None) -> State` parses a record's text in either format (phase-B legacy loader), so the helper's legacy branch needs no new parser.
- Cite code by SYMBOL (`module.function`) or by a quoted content string, with a line number only appended to one of those and never alone (advisory `IPD-C801`).

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-28 | `73qis-dig68` F-28 (measurement at `ac76110f4`); post-conversion scan with the F-28 pattern at `38a4d8be5` (`rg -c` before -> after: `tests/test_records_only_lane_rederive.py` 9 -> 0, `tests/test_releases_cli.py` 1 -> 0, `tests/test_release_sentinel_succession.py` 4 -> 0, `tests/test_releases.py` 1 -> 0, `tests/test_rereview_reviewed_plan.py` 3 -> 0, `tests/test_review_record_classifier.py` 1 -> 0, `tests/test_review_rereview.py` 2 -> 2, `tests/test_review_sequence.py` 1 -> 1) | This part: S12a and S12b, 8 modules, 22 candidate lines; 19 converted, 3 remaining, all `displayed-output assertion`, 0 `setter-byte, exact spelling`, 0 `legacy-format subject`. (1) `tests/test_review_rereview.py::test_check_limit_s7` (`assert "- Readiness: no-go" in err1`) - `displayed-output assertion` (the error string returned by `review_rereview.check_limit_s7`, not a record file); (2) `tests/test_review_rereview.py::test_limit_reached_instruction` (`assert "- Readiness: no-go" in inst`) - `displayed-output assertion` (the instruction text rendered by `review_rereview.limit_reached_instruction`); (3) `tests/test_review_sequence.py::test_render_prompt_and_reask` (`assert "- Kind: child" in rendered`) - `displayed-output assertion` (the prompt rendered by `review_sequence.render_prompt`). Three negative byte checks were subsumed rather than kept: `assert "- Status: approved\n" not in out` (`tests/test_records_only_lane_rederive.py::test_rederivation_keeps_the_target_status_and_adds_both_keys`), `assert f"- Status: {verdict.incoming_status}\n" not in out` (`::test_the_anti_revert_control_holds_on_the_shipped_allow_list`) and `self.assertNotIn("- Status: auto-approved", ...)` (`tests/test_rereview_reviewed_plan.py::TestRereviewExecutionTurn::test_execute_item_core_full_auto_skips_auto_approve`), because `assert_field` requires exactly one `- Status:` bullet in the metadata region with the expected value, which excludes any second status bullet there (decision `05-49jax-fot10-D1`). |
| F-29 | `.aw/state/49jax-fot10/union-after.txt` (batch-rule command over all 8 modules, after conversion) | Per-module after-run counts (PASSED / FAILED / SKIPPED / XFAIL): `tests/test_records_only_lane_rederive.py` 34/0/0/0; `tests/test_releases_cli.py` 37/0/0/0; `tests/test_release_sentinel_succession.py` 9/0/0/0; `tests/test_releases.py` 22/0/0/0; `tests/test_rereview_reviewed_plan.py` 10/0/0/0; `tests/test_review_record_classifier.py` 13/0/0/0; `tests/test_review_rereview.py` 12/0/0/0; `tests/test_review_sequence.py` 9/0/0/0. Total 146 PASSED. `tests/test_review_rereview.py` and `tests/test_review_sequence.py` were not modified (only displayed-output matches). |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    E01["1. Convert Batch S12a (E-01)<br/>records_only_lane_rederive, releases_cli,<br/>release_sentinel_succession, releases"]
    E02["2. Convert Batch S12b (E-02)<br/>rereview_reviewed_plan, review_record_classifier,<br/>review_rereview, review_sequence"]
    E03["3. Union Check, F-28/F-29 & Commit (E-03)<br/>Verify outcome multiset union, record tables, aw commit"]

    E01 --> E03
    E02 --> E03
```

1. E-01, E-02: the two batches (independent).
2. E-03: union check, F-28 rows, commit.

## Deferred / out of scope (with reason)

- Batch S14 and the assembly of the S11 to S14 F-28 table.
  - Carrier: 73qis-dig68
- Switching the builder to `RECORD_FORMAT = "log"`, the helper's log-format branch, and the `setter-byte, exact spelling` rows: cutover commit (C10a).
  - Carrier: 70pav-qiq66

## Scope check

- Over-scope: none. No production module changes.
- Under-scope: none. Each module named here is from `73qis-dig68` E-01, E-02 or E-03 as labelled in the item; together with the other round-3 parts the subsets equal those items' lists. This part's share of `73qis-dig68` E-11 maps to E-03.

## Required tests / validation

Each batch is validated by an identical per-test result list before and after (the batch rule), which is behavioral by construction. Commands: the batch rule's command per batch, the per-module F-28 `rg -c` counts, the bare core gate `python3 -m pytest` beside them, `aw sanitize --agent`. CONTRIBUTES to AC-1b (owned by `45mih-hop53`).

## Spec / documentation sync

No spec change; prepares part of `45xew-rij49` section 6 and section 7 step 9 (the test-data half of the cutover) without changing the on-disk format.

## Open questions

### OQ-01: Can this run before the cutover without breaking C10a?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Yes. The helper reads through the ACTIVE format and, in the legacy format, also asserts the exact bullet line, so each converted test checks at least what it checked before on the same legacy bytes; `main` keeps one on-disk format. Only the format switch, the log branch of the helper and the exact-spelling rows wait for the cutover commit. Recommendation strength: strong.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste the empty `diff .aw/state/49jax-fot10/S12a-before.txt .aw/state/49jax-fot10/S12a-after.txt`, the before and after F-28 `rg -c` count for each of `tests/test_records_only_lane_rederive.py`, `tests/test_releases_cli.py`, `tests/test_release_sentinel_succession.py`, `tests/test_releases.py`, and the class of every remaining match.
  - Observed evidence:
    - `diff .aw/state/49jax-fot10/S12a-before.txt .aw/state/49jax-fot10/S12a-after.txt`: empty (exit 0; 102 lines in both files, all `PASSED`).
    - F-28 `rg -c` counts (before -> after): `tests/test_records_only_lane_rederive.py` 9 -> 0; `tests/test_releases_cli.py` 1 -> 0; `tests/test_release_sentinel_succession.py` 4 -> 0; `tests/test_releases.py` 1 -> 0.
    - Remaining matches: none, so no class to assign. Two negative `- Status:` byte checks in `tests/test_records_only_lane_rederive.py` are subsumed by `assert_field`'s exactly-one-bullet check (decision `05-49jax-fot10-D1`).
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste the empty `diff .aw/state/49jax-fot10/S12b-before.txt .aw/state/49jax-fot10/S12b-after.txt`, the before and after F-28 `rg -c` count for each of `tests/test_rereview_reviewed_plan.py`, `tests/test_review_record_classifier.py`, `tests/test_review_rereview.py`, `tests/test_review_sequence.py`, and the class of every remaining match.
  - Observed evidence:
    - `diff .aw/state/49jax-fot10/S12b-before.txt .aw/state/49jax-fot10/S12b-after.txt`: empty (exit 0; 44 lines in both files, all `PASSED`).
    - F-28 `rg -c` counts (before -> after): `tests/test_rereview_reviewed_plan.py` 3 -> 0; `tests/test_review_record_classifier.py` 1 -> 0; `tests/test_review_rereview.py` 2 -> 2; `tests/test_review_sequence.py` 1 -> 1.
    - Remaining matches, each `displayed-output assertion`: `tests/test_review_rereview.py:200` `assert "- Readiness: no-go" in err1` (return value of `review_rereview.check_limit_s7`); `tests/test_review_rereview.py:219` `assert "- Readiness: no-go" in inst` (return value of `review_rereview.limit_reached_instruction`); `tests/test_review_sequence.py:122` `assert "- Kind: child" in rendered` (return value of `review_sequence.render_prompt`).
    - The plan text a fake review turn sees in `test_execute_item_core_rereview_demotes_and_turn_sees_to_review` is captured to a temporary file so `assert_field`/`assert_no_field` can read it (decision `05-49jax-fot10-D2`).
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste the empty union `diff`, this plan's F-28 rows, the F-29 table with one row per module of this plan, the `aw sanitize --agent` result with zero `fail`, and every `aw commit 49jax-fot10` output listing only Scope-Paths.
  - Observed evidence:
    - `diff .aw/state/49jax-fot10/union-before.txt .aw/state/49jax-fot10/union-after.txt` (union-before is `sort S12a-before.txt S12b-before.txt`; union-after is one batch-rule run over all 8 modules): empty (exit 0; 146 lines each).
    - F-28 rows and F-29 table for this part written in `## Findings` (3 remaining rows, all `displayed-output assertion`; F-29 146 PASSED, 0 FAILED/SKIPPED/XFAIL).
    - Bare core gate `python3 -m pytest`: `2952 passed, 1 skipped, 11 warnings in 96.91s (0:01:36)`.
    - `aw sanitize --agent`: `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":7230,"findings":0,"evidence":["leak-scan"],"next":null}`.
    - `aw commit 49jax-fot10 -m "test(49jax-fot10): move S12a setter-byte assertions onto assert_field" -- tests/test_records_only_lane_rederive.py tests/test_releases_cli.py tests/test_release_sentinel_succession.py tests/test_releases.py`: `aw commit: committed 4 path(s): f184b9f7a95766bd43f3f1a8c8e37ae19e7d4b9e`.
    - `aw commit 49jax-fot10 -m "test(49jax-fot10): move S12b setter-byte assertions onto assert_field/assert_no_field" -- tests/test_rereview_reviewed_plan.py tests/test_review_record_classifier.py`: `aw commit: committed 2 path(s): 38a4d8be5e3b145c7aeb61e0974e1bce5ab2991d`.
    - This plan update is committed in a follow-up `aw commit 49jax-fot10` naming only this IPD path. Declared but unmodified: `tests/test_review_rereview.py`, `tests/test_review_sequence.py` (only displayed-output matches; acknowledge at finalize).
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) and after every plan in `- Item-Dependencies:` is executed. Scope fence: the paths in `- Scope-Paths:` are a declaration; a needed file outside the fence is edited and then justified at finalize (`--scope-reason`), and a declared path left unmodified is acknowledged (`--scope-ack`). Honesty rule: paste the ACTUAL output; never claim a result you did not run. Commits: only through `aw commit 49jax-fot10 -- <paths>`; never push. Lifecycle: the plan moves to `.aw/records/plans/executed/` only through `aw ipd finalize`, never a hand `git mv`, after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass` with pasted evidence. When `aw oc run` or `aw agy run` executes the plan, the runner performs the finalize; a hand executor runs `aw ipd finalize 49jax-fot10` itself.
