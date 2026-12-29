---
id: 40nex-vig96
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/40nex-vig96.jsonl; use `aw show 40nex-vig96`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add post-finalize evidence integrity check in aw check meta

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Implement specification `34yef-mak44` requirement `R-08` and acceptance criterion `AC-03(b)` in `agent_workflows/meta_cli.py::check_meta`: for every plan finalized with an `op: finalize` event (`plan_items.source == "finalize"`), compare the on-disk plan body's `E-*` and `V-*` items and normalized `Observed evidence` SHA-256 digests against the finalized `plan_items` record, reporting any post-finalize addition, deletion, presence mismatch, or digest mismatch as `evidence-changed-after-finalize` without ever rewriting the plan body from the log.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Post-finalize evidence integrity check in aw check meta

- [x] E-01 Query finalized `plan_items` rows (`source = 'finalize'`) in `agent_workflows/meta_cli.py::check_meta` (`34yef-mak44 R-08`).
  - Depends on: none
  - Expected outcome: Within the single SQLite cache read inside `meta_cli.check_meta`, load `plan_items` rows where `source = 'finalize'` (grouped by `id6`, ordered by `ordinal`), capturing `item_id`, `item_kind`, `evidence_present`, and `evidence_digest`. Plans with no `source = 'finalize'` rows (pre-finalize plans, rollup-retired orchestrators, and pre-`34yef-mak44` historical finalized plans) and plans legitimately reopened out of `executed` status via `--allow-terminal-reopen` (`st.status != "executed"`) are excluded cleanly with zero extra file parses.
  - Execution state: performed

- [x] E-02 Compare on-disk `E-*` and `V-*` items and normalized `Observed evidence` SHA-256 digests against finalized `plan_items` in `agent_workflows/meta_cli.py::check_meta` (`34yef-mak44 R-08`).
  - Depends on: E-01
  - Expected outcome: For each plan carrying finalized `plan_items` rows with `st.type == "ipd"` and `st.status == "executed"` whose Markdown file exists on disk, `meta_cli.check_meta` parses the file's current `E-*` and `V-*` items using `artifact_meta.extract_plan_items_from_text(text, state=st, path=abs_p)` (reusing child `42buh-dik66`'s single Line Feed (LF)-normalized SHA-256 digest helper) and compares: (a) missing finalized `E-*`/`V-*` items deleted after finalize, (b) newly added `E-*`/`V-*` items absent from the latest `op: finalize`, (c) duplicate `E-*`/`V-*` `item_id` entries added in the on-disk body, (d) `item_kind` disagreements, (e) `V-*` `evidence_present` disagreements (comparing `bool(...)` against SQLite's `0`/`1` integer), and (f) `V-*` `evidence_digest` mismatches. Every discrepancy emits an error-severity `Diagnostic` with rule `"evidence-changed-after-finalize"` (causing `aw check meta` to exit `1`), naming the affected item ID(s) and mismatch kind. Neither `check_meta` nor `aw meta repair` ever rewrites the plan body from the log.
  - Execution state: performed

- [x] E-03 Verify human (`render_check_meta_human`), agent (`render_check_meta_agent`), and `next_actions` outputs surface `evidence-changed-after-finalize` findings cleanly in `agent_workflows/meta_cli.py` (`34yef-mak44 R-08`).
  - Depends on: E-02
  - Expected outcome: Both human text output and `--agent` JSON Lines (JSONL) output from `aw check meta` report `evidence-changed-after-finalize` diagnostics with the plan's repository-relative location, clear non-mutating detail, and exit code `1`, while clean repositories exit `0`. `check_meta` emits `NextAction(command="aw meta repair <id6>")` only when at least one non-`evidence-changed-after-finalize` finding is present, avoiding misdirecting operators to `aw meta repair` for unrepairable body-evidence tampering.
  - Execution state: performed

- [x] E-04 Add behavioral tests for `evidence-changed-after-finalize` in `tests/test_check_meta.py` (`34yef-mak44 R-08`).
  - Depends on: E-03
  - Expected outcome: New tests in `tests/test_check_meta.py` prove: (a) a finalized plan with unchanged `E-*`/`V-*` items and `Observed evidence` passes `aw check meta` (exit `0`); (b) editing a finalized V-item's `Observed evidence` causes `aw check meta` (both human and `--agent`, passing `validate_agent_record`, with no `aw meta repair` next-action when no other drift exists) to exit `1` with rule `"evidence-changed-after-finalize"` and leaves the on-disk plan body byte-identical; (c) adding, deleting, or duplicating an `E-*` or `V-*` item after finalize reports `"evidence-changed-after-finalize"`; (d) CRLF line endings or trailing horizontal line whitespace that normalize to the identical LF text do not trigger false positives; and (e) pre-`34yef-mak44` finalized plans, rollup-retired orchestrators (`source = 'body'`), and plans legitimately reopened out of `executed` status (`--allow-terminal-reopen`) produce zero false positives.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/meta_cli.py::check_meta` already opens the fresh SQLite cache once (`conn = _meta.open_cache(ctx.records_root, ctx.state_root)`), reads cached tables in one pass, and iterates over `kept` records whose Markdown text `text` is already read from disk (`abs_p.read_text(encoding="utf-8", errors="replace")`).
- `agent_workflows/artifact_meta.py` (after child `42buh-dik66`) exports `extract_plan_items_from_text`, `normalize_observed_evidence`, and `observed_evidence_digest`, guaranteeing byte-identical normalization between `op: finalize` recording and `aw check meta` verification.
- `agent_workflows/meta_cli.py::check_meta` returns a `CommandResult` with exit code `0` when `diagnostics` is empty and `1` when any error-severity diagnostic is present.
- `agent_workflows/meta_cli.py::render_check_meta_human` and `render_check_meta_agent` format every `Diagnostic` in `res.diagnostics`.

## Findings

- Checking `plan_items` where `source = 'finalize'` in SQLite avoids opening or re-replaying `.aw/records/meta/*.jsonl` files inside `meta_cli.py`, preserving `45xew-rij49` Section 4.3's rule that no code outside `artifact_meta` opens or parses metadata log files.
- Reusing `text` already read during `check_meta`'s main `for st in kept:` loop incurs zero extra file opens for finalized plans and zero parse overhead for non-finalized or historical plans.

## Proposed changes (ordered, validatable)

### Post-finalize integrity check flow

```mermaid
flowchart TD
    Q["check_meta queries plan_items WHERE source = 'finalize' from SQLite cache"] --> Has{"Plan has finalized plan_items and st.status == executed?"}
    Has -->|"no (pending, reopened, rollup-retired, or pre-34yef-mak44)"| Skip["Skip evidence integrity check"]
    Has -->|"yes"| Parse["Parse on-disk plan body via artifact_meta.extract_plan_items_from_text"]
    Parse --> Cmp{"Items set (no duplicates), evidence_present, and LF SHA-256 digests all match?"}
    Cmp -->|"yes"| Clean["No finding"]
    Cmp -->|"no"| Diag["Emit error Diagnostic rule='evidence-changed-after-finalize'; exit 1; never rewrite body"]
```

### Ordered changes

1. **SQLite query and comparison (`agent_workflows/meta_cli.py`):**
   - Inside `check_meta`'s existing `conn` block, query `SELECT id6, item_id, item_kind, evidence_present, evidence_digest FROM plan_items WHERE source = 'finalize' ORDER BY id6, ordinal` and build `finalized_items_by_id6: Dict[str, List[Dict[str, Any]]]`.
   - Add helper `_check_finalized_evidence_integrity(text: str, finalized_rows: Sequence[Mapping[str, Any]], *, state: Any = None, path: Optional[Path] = None) -> List[str]` that calls `_meta.extract_plan_items_from_text(text, state=state, path=path)` and returns human-readable detail strings for:
     - any duplicate `item_id` appearing more than once in the on-disk body (`duplicate item <item_id>`),
     - any item present in `finalized_rows` but missing from the on-disk body (`deleted item <item_id>`),
     - any item present in the on-disk body but absent from `finalized_rows` (`added item <item_id>`),
     - any `item_kind` mismatch,
     - any `validation` item whose `bool(evidence_present)` disagrees with the finalized row's `bool(evidence_present)`, and
     - any `validation` item whose `evidence_digest` disagrees with the finalized row.
   - Inside the `for st in kept:` loop, when `st.type == "ipd"` and `st.status == "executed"` and `text is not None` and `st.id6 in finalized_items_by_id6`, emit `_add(loc, "evidence-changed-after-finalize", detail)` for each returned discrepancy.
   - Emit `NextAction(command="aw meta repair <id6>")` only when `any(d.rule != "evidence-changed-after-finalize" for d in diagnostics)` so operators are not misdirected to `aw meta repair` when only evidence-integrity findings exist.
   - Ensure `check_meta` never writes to disk and never attempts to repair or rewrite plan bodies from logs.
2. **Behavioral tests (`tests/test_check_meta.py`):**
   - Add full test coverage for `34yef-mak44 AC-03(b)` across clean finalized plans, edited evidence, added/deleted/duplicated items, CRLF/trailing-whitespace normalization, pre-`34yef-mak44` historical logs, rollup-retired orchestrators, reopened non-executed plans, and human + `--agent` (`validate_agent_record` + `next_actions`) output modes.

## Deferred / out of scope (with reason)

- Updating `docs/cli-output-contract.md` Section 15 and `docs/artifact-lifecycles.md` to document `evidence-changed-after-finalize`: owned by child `87fux-now67`.
  - Carrier: 87fux-now67
- Clone-safe `aw find` CLI query flags over `changed_paths` and `plan_items`: owned by child `87fux-now67`.
  - Carrier: 87fux-now67

## Scope check

- Over-scope: none. Modifies only `agent_workflows/meta_cli.py` and `tests/test_check_meta.py` (2 total `scope_paths`), disjoint from parallel children `40tan-yut50`, `78han-nah62`, and `34piy-cog36`.
- Under-scope: none. Covers every requirement of specification `34yef-mak44` `R-08` and `AC-03(b)`.

## Required tests / validation

- Targeted tests: `python3 -m pytest -o addopts="" tests/test_check_meta.py`
- Routine core gate: `python3 -m pytest`
- Type check: `python3 -m mypy agent_workflows/meta_cli.py`
- Repository checks: `aw check --agent` and `aw check meta --agent`

## Spec / documentation sync

- Specification `34yef-mak44` governs this plan; no spec amendment is needed.
- Documentation updates for `evidence-changed-after-finalize` (`R-11` / `AC-10`) are owned by child `87fux-now67`.

## Open questions

No open questions. Specification `34yef-mak44` `R-08` and `R-02(c)` define the exact rule name (`evidence-changed-after-finalize`), LF normalization, and non-mutating behavior.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_check_meta.py` output confirming (`34yef-mak44 AC-03`) `check_meta` inspects only `plan_items` rows with `source = 'finalize'` on `executed` plans and skips pre-`34yef-mak44`, rollup-retired, and reopened non-executed plans cleanly.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_check_meta.py
    Using --randomly-seed=963401367
    collected 30 items
    tests/test_check_meta.py ..............................                  [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 30 passed in 2.03s ==============================
    (exit 0; includes test_historical_rollup_and_reopened_plans_excluded_from_evidence_check and test_finalized_plan_unchanged_evidence_passes_check_meta)
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_check_meta.py` output proving (`34yef-mak44 AC-03`) edited `Observed evidence`, deleted `E-*`/`V-*` items, added `E-*`/`V-*` items, and duplicated `E-*`/`V-*` items each emit `"evidence-changed-after-finalize"` (exit `1`) without modifying the plan file bytes, while CRLF and trailing horizontal whitespace normalization produce zero false positives.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_check_meta.py
    Using --randomly-seed=963401367
    collected 30 items
    tests/test_check_meta.py ..............................                  [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 30 passed in 2.03s ==============================
    (exit 0; includes test_finalized_evidence_edit_reports_rule_in_human_and_agent_without_rewriting, test_finalized_evidence_presence_mismatch_reports_rule, test_finalized_item_added_deleted_or_duplicated_reports_rule, test_finalized_item_kind_mismatch_reports_rule, and test_finalized_crlf_and_trailing_whitespace_no_false_positive)
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_check_meta.py` output confirming (`34yef-mak44 AC-03`) both human and `--agent` renderers (`validate_agent_record`) surface `"evidence-changed-after-finalize"`, exit `1`, and omit `aw meta repair <id6>` from `next_actions` when no repairable drift exists.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_check_meta.py
    Using --randomly-seed=963401367
    collected 30 items
    tests/test_check_meta.py ..............................                  [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 30 passed in 2.03s ==============================
    (exit 0; test_finalized_evidence_edit_reports_rule_in_human_and_agent_without_rewriting verifies human output, --agent JSONL via validate_agent_record, --json next_actions == [], meta_cli.check_meta().next_actions == [], and mixed drift restoring ["aw meta repair <id6>"])
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Pasted `python3 -m pytest` (bare core suite), `python3 -m mypy agent_workflows/meta_cli.py`, `aw check --agent`, and `aw check meta --agent` outputs all passing with zero errors (`34yef-mak44 AC-03`).
  - Observed evidence:
    ```text
    $ python3 -m pytest
    NOTE: 12387 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3967 passed, 1 skipped, 7 warnings in 26.68s
    (exit 0)

    $ python3 -m mypy agent_workflows/meta_cli.py
    Success: no issues found in 1 source file
    (exit 0)

    $ aw check --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"conforms","exit":0,"verified":true,"complete":true,"target":"all","findings":49,"findings_by_severity":{"error":0,"warning":0,"info":49},"evidence":["inventory","rules"],"next":"aw ipd board"}
    (exit 0)

    $ aw check meta --agent
    {"schema":"aw.agent/v1","kind":"summary","cmd":"check meta","outcome":"clean","exit":0,"total":0,"emitted":0,"omitted":0,"complete":true,"checked":4260,"counts_by_rule":{},"not_applicable":[]}
    (exit 0)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 40nex-vig96 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none. This plan is ready for review and, once approved by a human, execution.
2. Scope fence: this plan declares `scope_paths` covering `agent_workflows/meta_cli.py` and `tests/test_check_meta.py`. Do not expand scope casually; if the work genuinely requires editing a file outside the declared `scope_paths`, make the edit and justify it in the two-way scope reconciliation at finalize (`--scope-reason`), and acknowledge any unmodified declared path with `--scope-ack`. Stop only for an unsafe condition such as an unresolvable conflict with concurrent edits or a missing prerequisite symbol.
3. Honesty rule: paste the ACTUAL runner output for every test and check claimed in `Observed evidence`; never claim un-run tests passed.
4. Path-scoped commits: commit only this plan's changed files via `aw commit 40nex-vig96 -- <paths>`; never run `git add -A`, bare `git add`, or `git commit -a`, and never push without an explicit human directive.
5. Terminal transition: finalization is required once every `E-*` is `performed` and every `V-*` is `pass` with pasted evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 40nex-vig96 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
