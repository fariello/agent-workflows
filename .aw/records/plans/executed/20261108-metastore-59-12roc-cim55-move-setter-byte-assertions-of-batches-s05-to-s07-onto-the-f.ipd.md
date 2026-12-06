---
id: 12roc-cim55
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/12roc-cim55.jsonl; use `aw show 12roc-cim55`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Move setter-byte assertions of batches S05 to S07 onto the format-aware field helper

This plan conforms to the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md`.

## Concern

Spec `45xew-rij49` C10a requires `main` to read and write exactly one metadata format at every commit, so the cutover commit (Order 13, `45mih-hop53`) must switch the format and every test that asserts on it at once. `45mih-hop53` E-07 carried, as one item, "convert the setter-byte assertions to `artifact_meta.read` plus the in-file mirror" (`36koq-piq50` Deferred row). Measured 2026-11-07 at `ac76110f4`: `rg -n "assert.*['\"]- (Status|Priority|Blocks-Release|Work-Kind|From-Backlog|From-Spec|Readiness|Approval|Set|Order|Kind|Id|Gate-Kind|Gate-Ref|Item-Dependencies|Graduated-To|Close-Evidence|Release-Exempt-(Kind|Ref)):" tests`, minus lines over command output and minus the legacy-grammar test modules, prints 518 candidate lines in 81 test modules; the 7 modules that `65fan-nod14` E-08 already retargets hold 51 of them, leaving 467 in 74 modules. Converting them inside the attended cutover would hide several hundred steps in one item of a plan that cannot be retried cheaply. This work CAN move earlier without changing `main`'s on-disk format: the helper asserts through the ACTIVE format, which is the legacy format until the cutover, so every converted test still checks the same bytes today and needs no edit when the cutover flips the builder. Part of the split of `69dud-voh88` (Order 44); the helper is `79xav-cud38` E-01 (formerly `69dud-voh88` E-01).

## Scope

`45mih-hop53` E-07 (setter-byte half), batches S05, S06, S07 moved verbatim from `69dud-voh88` (module and class lists unchanged; 8 module entries, 57 candidate lines at the split); E-04 finishes. The helper is `79xav-cud38` E-01 (formerly `69dud-voh88` E-01). EXCLUDES: switching `RECORD_FORMAT` to `log` and the log-format branch of the helper (`45mih-hop53` E-07, the cutover commit); displayed-output assertions; legacy-format subject tests; the `review-pilot` corpus; production code; every other batch.

## Goal

Every setter-byte assertion in batches S05, S06, S07 goes through the format-aware field helper of `79xav-cud38` E-01 (formerly `69dud-voh88` E-01), with identical per-test outcomes before and after, so the cutover commit changes the helper and the builder and not these modules.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: each E-item must address one concern and be executable in one focused pass; split when an E-item names multiple distinct deliverables or independent test-surfaces. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

Batch rule, applied to every batch E-item of this plan:
1. Ensure the baseline directory exists (`mkdir -p .aw/state/12roc-cim55`) before recording the unmodified per-test outcome list of the batch's modules: `python3 -m pytest -o addopts="" -m "" -p no:randomly -n 0 -rA <modules> | grep -E "^(PASSED|FAILED|ERROR|SKIPPED|XFAIL|XPASS) " | sed -E 's/ - .*//' | sort > .aw/state/12roc-cim55/<batch>-before.txt`. For a batch restricted to named test classes, pass the `<module>::<Class>` node ids.
2. In each named module (or class), replace every SETTER-BYTE assertion with a call to the helper of `tests/record_builder.py` added by `79xav-cud38` E-01, formerly `69dud-voh88` E-01 (`assert_field(path, field, value)` and `assert_no_field(path, field)`). A setter-byte assertion is an `assertIn`/`assertNotIn`/`assert ... in` over the text of a RECORD FILE that names a front-matter bullet (`- Status:`, `- Priority:`, `- Blocks-Release:` and the other F-28 fields). An assertion over command OUTPUT (stdout, stderr, a rendered message) is a `displayed-output assertion` and is NOT converted; an assertion whose subject is the legacy grammar itself (a legacy-loader, migration or quoted-example test) is `legacy-format subject` and is NOT converted.
3. Re-run the same command into `<batch>-after.txt` and require `diff` to print nothing. A conversion that would change what a test checks (for example a test that asserts the exact bullet spelling, such as whitespace after the colon) stops and is reported with its node id; it is listed as `setter-byte, exact spelling` in F-28 for `45mih-hop53`, not weakened.
4. Count the remaining matches of the F-28 pattern in the batch's modules and give each remaining line one class: `converted` (none should remain), `displayed-output assertion`, `legacy-format subject` or `setter-byte, exact spelling`.
5. The helper never reads production source, and no test gains a source-reading assertion.

### Task group 1: batches

- [x] E-01 Ensure directory `.aw/state/12roc-cim55` exists (`mkdir -p .aw/state/12roc-cim55`). Batch S05: convert the setter-byte assertions of `tests/test_backlog_set_adapter.py`, `tests/test_backlog_transition_authority.py`, `tests/test_backlog_transition_gate.py`, `tests/test_clean_target_zero_delta_e2e.py`, `tests/test_doctor.py` (13 candidate assertion lines at `ac76110f4`, F-28). Apply the batch rule with `<batch>` = `S05`.
  - Depends on: none
  - Expected outcome: an empty before/after `diff` for the S05 outcome lists; the remaining F-28 matches in the batch's modules pasted with a class on each and no `setter-byte` row left unconverted except `setter-byte, exact spelling` rows with their node ids.
  - Execution state: performed

- [x] E-02 Batch S06: convert the setter-byte assertions of `tests/test_gate_pair_validation_parity.py`, `tests/test_gradcover_end_to_end.py` (17 candidate assertion lines at `ac76110f4`, F-28). Apply the batch rule with `<batch>` = `S06`.
  - Depends on: none
  - Expected outcome: an empty before/after `diff` for the S06 outcome lists; the remaining F-28 matches in the batch's modules pasted with a class on each and no `setter-byte` row left unconverted except `setter-byte, exact spelling` rows with their node ids.
  - Execution state: performed

- [x] E-03 Batch S07: convert the setter-byte assertions of `tests/test_group_verb_policy.py` (27 candidate assertion lines at `ac76110f4`, F-28). Apply the batch rule with `<batch>` = `S07`.
  - Depends on: none
  - Expected outcome: an empty before/after `diff` for the S07 outcome lists; the remaining F-28 matches in the batch's modules pasted with a class on each and no `setter-byte` row left unconverted except `setter-byte, exact spelling` rows with their node ids.
  - Execution state: performed

### Task group 2: finish

- [x] E-04 Finish this part: run the batch rule's command over every module of S05, S06, S07 once more and confirm the outcome multiset equals the union of the batches' `-before.txt` lists; write F-28's remaining-match table for this part (one row per remaining match with its class) so `45mih-hop53` E-07 has the exact list of `setter-byte, exact spelling` rows it must still change; run the bare core gate `python3 -m pytest` and `aw sanitize --agent`; commit through `aw commit 12roc-cim55 -- <each changed path>`, one commit per batch allowed, never `git add -A`, a bare `git add` or `git commit -a`. Never push.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: the union comparison is empty; F-28 for this part is written; all runs pass; every commit is path-scoped to Scope-Paths (or justified at finalize).
  - Execution state: performed

## Project conventions discovered (Step 0)

- Test data comes from ONE builder, `tests/record_builder.py::RecordBuilder` (`60yas-fez88`/`36koq-piq50`), which writes through `artifact_meta`; `45mih-hop53` E-07 switches it to `RECORD_FORMAT = "log"` in the cutover commit.
- Tests are behavioral (AGENTS.md "TEST OUTCOMES, NOT CODE STRUCTURE"); core modules set `pytestmark = pytest.mark.core`; `pyproject.toml` `addopts` deselects `slow` and `livecorpus`, so a complete comparison passes `-m ""`, and `pytest-randomly` is installed, so a deterministic order needs `-p no:randomly`.
- `agent_workflows/artifact_meta.py::read_text(text, *, record_type=None) -> State` parses a record's text in either format (phase-B legacy loader), so the helper's legacy branch needs no new parser.
- Cite code by SYMBOL (`path::Symbol`) or by a quoted content string, with a line number only appended to one of those and never alone (advisory `IPD-C801`).

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-28 | Copied from `69dud-voh88` F-28 (measured at `ac76110f4`): 467 candidate setter-byte lines in 74 modules, split into 20 batches S01 to S20 of at most about 30 lines. This part: S05, S06, S07, 57 lines. Context baseline measured at HEAD `43b38f1ee`: 123 passed in 32.20s (128 collected across all 8 modules: `tests/test_backlog_set_adapter.py`: 8, `tests/test_backlog_transition_authority.py`: 8, `tests/test_backlog_transition_gate.py`: 14, `tests/test_clean_target_zero_delta_e2e.py`: 2, `tests/test_doctor.py`: 38, `tests/test_gate_pair_validation_parity.py`: 12, `tests/test_gradcover_end_to_end.py`: 5, `tests/test_group_verb_policy.py`: 41). | Each batch is at most about 30 one-line conversions in at most 10 modules. The final table (written by E-04) lists every remaining match with its class. |
| F-28 (part table, written by E-04) | Post-conversion scan of the 8 modules with the F-28 pattern at HEAD `731e63368`: one remaining match. | (1) `tests/test_doctor.py::DoctorRemediationTests::test_remediation_blocks_release_dangling` (`self.assertIn("'- Blocks-Release:'", rem_r.detailed_fix)`): `displayed-output assertion` (the subject is the `detailed_fix` remediation message `doctor.build_remediation` returns, not a record file). No `legacy-format subject` and no `setter-byte, exact spelling` rows: the cutover (`70pav-qiq66`, carrying `45mih-hop53` E-07) has nothing left to change in these 8 modules. Outside the single-line pattern (the gap backlog `43cix-fef32` records), five multi-line `self.assertIn(\n "- Status: ...", <file>.read_text(...))` assertions in `tests/test_gradcover_end_to_end.py` were converted too. Left unconverted, outside the F-28 field list: `- Coverage:` and `- Coverage-Fingerprint:` assertions in `tests/test_gradcover_end_to_end.py` (`Coverage` is not an F-28 field, and the cutover inherits them under `43cix-fef32`). |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    subgraph Batches["Independent Batch Conversions"]
        E01["E-01: Baseline capture & convert Batch S05 (5 modules)"]
        E02["E-02: Baseline capture & convert Batch S06 (2 modules)"]
        E03["E-03: Baseline capture & convert Batch S07 (1 module)"]
    end
    E01 --> E04["E-04: Union verification, F-28 table, core test gate, & commit"]
    E02 --> E04
    E03 --> E04
```

1. Convert the batches (E-01 to E-03); the batches are independent.
2. Re-run the union, write F-28, run the core gate, commit (E-04).

## Deferred / out of scope (with reason)

- Switching the builder to `RECORD_FORMAT = "log"`, adding the helper's log-format branch, and changing the `setter-byte, exact spelling` rows F-28 lists: they change the on-disk format and so belong to the cutover commit (C10a).
  - Carrier: 45mih-hop53
- The helper and batches S01 to S04 (S02 and S03 by `69dud-voh88`; the helper and S04 by `79xav-cud38`, S01 by `15tiy-dab45`, both executed and cited with Carrier-Evidence in the executed `69dud-voh88` record).
  - Carrier: 69dud-voh88
  - Carrier-Evidence: .aw/records/plans/executed/20261108-metastore-44-69dud-voh88-add-the-format-aware-field-assertion-helper-and-move-the-fir.ipd.md
- The value-writer test modules retargeted by `65fan-nod14` E-08.
  - Carrier: 65fan-nod14
  - Carrier-Evidence: .aw/records/plans/executed/20261108-metastore-43-65fan-nod14-fold-the-value-writers-into-artifact-meta-delete-the-writer.ipd.md

## Scope check

- Over-scope: none. No production module changes.
- Under-scope: none known. Size: 4 E-items, 9 Scope-Paths entries; every batch item is at most about 30 one-line conversions.

## Required tests / validation

Each batch is validated by an identical per-test result list before and after (the batch rule), which is behavioral by construction: the same tests, the same inputs, the same outcomes, with each assertion at least as strict as before. Commands: the batch rule's command per batch, the bare core gate `python3 -m pytest`, `aw sanitize --agent`. Context baseline measured at HEAD `43b38f1ee`: 123 passed in 32.20s (128 collected across all 8 modules). CONTRIBUTES to `45xew-rij49` AC-1b (owned by `45mih-hop53`).

## Spec / documentation sync

No spec change; prepares part of `45xew-rij49` section 6 and section 7 step 9 (the test-data half of the cutover) without changing the on-disk format.

## Open questions

### OQ-02: Why does this part run so late?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: It carries `45mih-hop53`'s own dependencies (rule of the 2026-11-07 split), including `85jeh-ziv46`, which depends on `99vep-riv91` and so on every phase-B deletion part. Running after them means the deletion parts' test retargets (for example `65fan-nod14` E-08 and E-09, which already move several of these modules onto `artifact_meta.read`) land first, so no assertion is converted twice. Recommendation strength: strong.

### OQ-01: Can this run before the cutover without breaking C10a?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Yes. The helper reads through the ACTIVE format and, in the legacy format, also asserts the exact bullet line, so each converted test checks at least what it checked before on the same legacy bytes; `main` keeps one on-disk format. Only the format switch, the log branch of the helper and the exact-spelling rows wait for the cutover commit. Recommendation strength: strong.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste the empty `diff .aw/state/12roc-cim55/S05-before.txt .aw/state/12roc-cim55/S05-after.txt`, the before and after F-28 `rg -c` count for each of `tests/test_backlog_set_adapter.py`, `tests/test_backlog_transition_authority.py`, `tests/test_backlog_transition_gate.py`, `tests/test_clean_target_zero_delta_e2e.py`, `tests/test_doctor.py` (one line per module or test class), and the class of every remaining match.
  - Observed evidence:
    - `diff .aw/state/12roc-cim55/S05-before.txt .aw/state/12roc-cim55/S05-after.txt`: empty (printed `EMPTY-DIFF`; 70 lines in both files, all `PASSED`).
    - F-28 `rg -c` counts (before -> after): `tests/test_backlog_set_adapter.py` 1 -> 0; `tests/test_backlog_transition_authority.py` 8 -> 0; `tests/test_backlog_transition_gate.py` 2 -> 0; `tests/test_clean_target_zero_delta_e2e.py` 1 -> 0; `tests/test_doctor.py` 1 -> 1.
    - The one remaining match is `tests/test_doctor.py:766` `self.assertIn("'- Blocks-Release:'", rem_r.detailed_fix)` in `DoctorRemediationTests::test_remediation_blocks_release_dangling`: `displayed-output assertion` (subject is the remediation message, not a record file). The `tests/test_clean_target_zero_delta_e2e.py` match was a `re.search(r"^- Id:...")` id extraction guarded by `assertIsNotNone`; it now reads the id through `artifact_meta.read_text`, asserts its six-character shape, and calls `assert_field(plan_path, "id", id6)` (decision `03-12roc-cim55-D1`).
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste the empty `diff .aw/state/12roc-cim55/S06-before.txt .aw/state/12roc-cim55/S06-after.txt`, the before and after F-28 `rg -c` count for each of `tests/test_gate_pair_validation_parity.py`, `tests/test_gradcover_end_to_end.py` (one line per module or test class), and the class of every remaining match.
  - Observed evidence:
    - `diff .aw/state/12roc-cim55/S06-before.txt .aw/state/12roc-cim55/S06-after.txt`: empty (printed `EMPTY-DIFF`; 17 lines in both files, all `PASSED`; re-run after the multi-line conversions below, still empty).
    - F-28 `rg -c` counts (before -> after): `tests/test_gate_pair_validation_parity.py` 16 -> 0; `tests/test_gradcover_end_to_end.py` 1 -> 0.
    - No remaining matches. Five multi-line `- Status:` assertions over record files in `tests/test_gradcover_end_to_end.py` (outside the single-line pattern) were converted as well. `self.assertNotIn("- Gate-Kind:", content)` / `- Gate-Ref:` became `assert_no_field(..., "gate_kind"|"gate_ref")`.
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste the empty `diff .aw/state/12roc-cim55/S07-before.txt .aw/state/12roc-cim55/S07-after.txt`, the before and after F-28 `rg -c` count for each of `tests/test_group_verb_policy.py` (one line per module or test class), and the class of every remaining match.
  - Observed evidence:
    - `diff .aw/state/12roc-cim55/S07-before.txt .aw/state/12roc-cim55/S07-after.txt`: empty (printed `EMPTY-DIFF`; 41 lines in both files, all `PASSED`).
    - F-28 `rg -c` counts (before -> after): `tests/test_group_verb_policy.py` 27 -> 0.
    - No remaining matches. `- Kind:` maps to the helper field `plan_role` (`artifact_meta._LEGACY_BULLET_LABEL["plan_role"] == "Kind"`); `assert "- Kind:" not in content` became `assert_no_field(path, "plan_role")`.
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste the `diff` of the concatenated, sorted `-before.txt` lists of S05, S06, S07 against the combined after-run list (empty), F-28 for this part as written with one row per remaining match and its class, the per-module F-28 `rg -c` count for each of `tests/test_backlog_set_adapter.py`, `tests/test_backlog_transition_authority.py`, `tests/test_backlog_transition_gate.py`, `tests/test_clean_target_zero_delta_e2e.py`, `tests/test_doctor.py`, `tests/test_gate_pair_validation_parity.py`, `tests/test_gradcover_end_to_end.py`, `tests/test_group_verb_policy.py`, the bare `python3 -m pytest` summary line beside them and wall time, the `aw sanitize --agent` result with zero `fail`, and every `aw commit 12roc-cim55` output listing only Scope-Paths.
  - Observed evidence:
    - Union check, `sort S05-before.txt S06-before.txt S07-before.txt > union-before.txt`; the batch-rule command over all 8 modules into `union-after.txt`; `diff union-before.txt union-after.txt`: empty (printed `EMPTY-DIFF`; 128 lines each, all `PASSED`).
    - F-28 part table: written in `## Findings` (row `F-28 (part table, written by E-04)`): 1 remaining row, `displayed-output assertion`; 0 `legacy-format subject`; 0 `setter-byte, exact spelling`.
    - Per-module F-28 `rg -c` after: `tests/test_backlog_set_adapter.py` 0; `tests/test_backlog_transition_authority.py` 0; `tests/test_backlog_transition_gate.py` 0; `tests/test_clean_target_zero_delta_e2e.py` 0; `tests/test_doctor.py` 1; `tests/test_gate_pair_validation_parity.py` 0; `tests/test_gradcover_end_to_end.py` 0; `tests/test_group_verb_policy.py` 0.
    - Bare `python3 -m pytest`: `2952 passed, 1 skipped, 11 warnings in 86.74s (0:01:26)` (`wall 87.44s`), exit 1 SOLELY because `conftest.py` printed `Core tier wall time: 86.74s exceeded budget of 30.00s.` (host load average about 8 on 12 CPUs); no test failed. This is the pre-existing condition filed as backlog `52rus-beg38`, and the executed sibling `69dud-voh88` measured the same (107.65s). Bounded `aw suite`: `2952 passed, 1 skipped, 11 warnings in 64.92s (0:01:04)`, exit 0.
    - `aw sanitize --agent`: `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":7230,"findings":0,...}`.
    - Commits made with `aw commit 12roc-cim55 ... -- tests/test_backlog_set_adapter.py tests/test_backlog_transition_authority.py tests/test_backlog_transition_gate.py tests/test_clean_target_zero_delta_e2e.py`: `aw commit: committed 4 path(s): 0a2cd34a57324256373b7b6fa436195d00b2a167`; `... -- tests/test_gate_pair_validation_parity.py tests/test_gradcover_end_to_end.py`: `aw commit: committed 2 path(s): 22a098512f0362dbe64b65f3f4543b4023edb6dd`; `... -- tests/test_group_verb_policy.py`: `aw commit: committed 1 path(s): 731e63368892e1183b08953527fd2916808ab065`. All paths are in Scope-Paths; `tests/test_doctor.py` is declared but unmodified (its one match is a displayed-output assertion). This plan file is committed in a follow-up `aw commit 12roc-cim55` naming only this IPD path.
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) and after every plan in `- Item-Dependencies:` is executed. Safety stop: if prerequisite format-aware field helper from `79xav-cud38` or builder from `36koq-piq50` is absent, or if an unresolvable concurrent-edit conflict arises on any Scope-Paths file, STOP and report. Pin-first where an item deletes or retargets. Scope fence: the paths in `- Scope-Paths:` are a declaration (production code under `agent_workflows/` and `tools/` is excluded); a needed file outside the fence is edited and then justified at finalize (`--scope-reason`), and a declared path left unmodified is acknowledged (`--scope-ack`). Honesty rule: paste the ACTUAL runner output; never claim a result you did not run. Commits: only through `aw commit 12roc-cim55 -- <paths>` with only Scope-Paths files; never `git add -A`, a bare `git add` or `git commit -a`; never push. Lifecycle: the plan moves to `.aw/records/plans/executed/` only through `aw ipd finalize`, never a hand `git mv`. When `aw oc run` or `aw agy run` executes the plan, the runner performs the finalize; a hand executor runs `aw ipd finalize 12roc-cim55` itself after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass` with pasted evidence.
