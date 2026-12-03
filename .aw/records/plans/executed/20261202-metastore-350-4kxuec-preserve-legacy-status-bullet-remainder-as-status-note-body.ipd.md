# IPD: Preserve legacy Status bullet remainder as Status-Note body section in m0001

- Date: 2026-12-02
- Kind: child
- Concern: During `/plan-review` of `n8c11t`, read-only inspection revealed that `agent_workflows/migrations/m0001_convert.py::build_record_log` keeps only the first whitespace-delimited token of a legacy `- Status:` bullet (`toks[0].lower()`) and silently drops any trailing annotation text (backlog `nkg7am`). Twenty-four tracked legacy executed IPDs in `.aw/records/plans/executed/` carry trailing annotations on their leading `- Status:` bullet (for example `- Status: DONE (approved + plan-reviewed twice + executed 2026-07-06; see DECISIONS D44). ...` in `qhh6mb`, `px86eh`, `4025ak`, `scowgo`, `5by84z`, `g3wg0d`, `o7ilfm`, `bl0nph`, and `bqcbnk`; backlog `nkg7am`'s raw grep of 34 hits also included walkthroughs and body-prose examples), and `agent_workflows/migrations/m0001_verify.py::verify_round_trip` checks only the status token so step 6 never detects the loss. Spec `4sd62s` AC-10 requires every legacy field value to remain recoverable after migration.
- Scope: Mirror the existing `Date-Note` preservation pattern across `agent_workflows/migrations/m0001_convert.py` and `agent_workflows/migrations/m0001_verify.py`. First, add a pure helper `_split_legacy_status(raw: Optional[str]) -> Tuple[Optional[str], Optional[str]]` that returns `(status_token, status_note)` and reuse it for status-token and remainder extraction. Second, in `m0001_convert.build_record_log`, append `("Status-Note", status_note)` to `body_sections` when `dest.kind == "status"`, `art_type != "prompt"`, and `status_note` is non-empty (keeping staged prompts upload-ready per spec `4sd62s` AC-40). Third, in `m0001_verify.verify_round_trip`, verify verbatim preservation of `status_note` in `rewritten_text` for non-prompt records (alongside the existing `Date-Note` check). Fourth, add self-contained core behavioral tests in `tests/test_m0001_status_note.py` exercising `build_record_log`, `convert_records`, and `verify_round_trip` on synthesized fixtures (including a `qhh6mb`-shaped multi-line fixture so the test passes on both pre-cutover and post-cutover trees). Fifth, verify pre-commit-cache `ruff 0.4.4` and `mypy`, commit the three `main` files, reconcile `.aw/system/cutover/metastore-code.cutover.patch` in an isolated scratch worktree, and run final validation.
- Scope-Paths: .aw/records/plans/pending/20261202-metastore-350-4kxuec-preserve-legacy-status-bullet-remainder-as-status-note-body.ipd.md, agent_workflows/migrations/m0001_convert.py, agent_workflows/migrations/m0001_verify.py, tests/test_m0001_status_note.py, .aw/system/cutover/metastore-code.cutover.patch
- Item-Dependencies: executed:7qoo4v
- Status: executed
- Review-Depth: standard
- Readiness: go-pending-approval
- Short-Description: Preserve trailing text after the status token in legacy Status bullets as a Status-Note body section in m0001_convert and verify it in m0001_verify
- Work-Kind: bug
- Priority: high
- From-Spec: 4sd62s
- From-Backlog: nkg7am
- Blocks-Release: next
- Set: metastore
- Order: 350
- Highest E allocated: 05
- Author: antigravity/gemini
- Id: 4kxuec

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history

- 2026-12-03 executed (aw agy run model=Gemini-4-Neon-High): aw agy run self-finalize: 4kxuec verified (set metastore, attempt 1).
- 2026-12-03 approved (aw set): status set to approved
- 2026-12-03 reviewed (aw set): /plan-review: APPROVE WITH REVISIONS APPLIED; PR-001, PR-002, PR-003
- 2026-12-03 /plan-review (antigravity/gemini): APPROVE WITH REVISIONS APPLIED; PR-001, PR-002, PR-003 FIXED
- 2026-12-03 to-review (aw set): Authored review-ready metastore closeout prerequisite plan ahead of 5qyba0 and cxxmyv
- 2026-12-03 draft (antigravity/gemini): created.

## Goal

Preserve trailing annotation text after the leading status token in legacy `- Status:` bullets as a `## Status-Note` body section during `m0001` migration and verify it verbatim in `m0001_verify.verify_round_trip`, satisfying spec `4sd62s` AC-10 before the one-commit cutover while keeping staged prompts upload-ready per `4sd62s` AC-40.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: preserve `Status-Note` in `m0001_convert` and verify in `m0001_verify`

- [x] E-01 Update `agent_workflows/migrations/m0001_convert.py`:
  1. Add a helper `_split_legacy_status(raw: Optional[str]) -> Tuple[Optional[str], Optional[str]]` that returns `(None, None)` when `raw` is `None`, non-string, or empty/whitespace-only; otherwise strips `raw`, splits once on whitespace (`s.split(None, 1)`), returns `(parts[0].lower(), remainder)` where `remainder = parts[1].strip() or None` when `len(parts) > 1` else `None`. This preserves internal newlines and exact spacing of multi-line bullet continuations verbatim.
  2. Reuse `_split_legacy_status` in `build_record_log` for initial status-token extraction (keeping existing fallback to `record_path.parent.name` when the token is `None`), and inside the `ordered_pairs` loop when `dest.kind == "status"` and `art_type != "prompt"`, extract `(_, status_note)` via `_split_legacy_status(val if isinstance(val, str) else str(val))` and append `("Status-Note", status_note)` to `body_sections` whenever `status_note` is non-empty (mirroring the existing `("Date-Note", date_note)` pattern at `Date`/`Created`). Leave bare single-token `Status` bullets (for example `- Status: approved`) untouched with zero extra sections, and skip `art_type == "prompt"` because `rewrite_record_file` keeps staged prompts upload-ready without injected body sections (spec `4sd62s` AC-40).
  - Depends on: none
  - Expected outcome: Non-prompt legacy records with annotated `- Status:` bullets retain their full trailing text verbatim inside a `## Status-Note` section in the migrated Markdown body, bare-token `- Status:` bullets emit no `## Status-Note` section, and staged prompts remain upload-ready.
  - Execution state: performed

- [x] E-02 Update `agent_workflows/migrations/m0001_verify.py`:
  1. In `_legacy_field_pairs_for_record`, reuse `m0001_convert._split_legacy_status` for legacy status-token extraction so conversion and verification share one splitting rule.
  2. In `verify_round_trip`'s `ordered_pairs` loop, handle `dest.kind == "status"` before the skip block: when `art_type != "prompt"`, extract `(_, status_note)` via `m0001_convert._split_legacy_status(val if isinstance(val, str) else str(val))`; when `status_note` is non-empty and `status_note not in rewritten_text`, append `f"Status annotation note missing verbatim value in {rel_path}"` to `errors` (mirroring the existing `Date-Note` check).
  - Depends on: E-01
  - Expected outcome: `verify_round_trip` fails closed if any non-prompt legacy `Status` bullet remainder is missing from the migrated Markdown body, passes when preserved verbatim, and never flags bare-token statuses or staged prompts.
  - Execution state: performed

### Task group 2: behavioral tests and `main` commit before patch rebase

- [x] E-03 Add a new core behavioral test module `tests/test_m0001_status_note.py` (marked `pytestmark = pytest.mark.core`, using self-contained `tmp_path` fixtures with zero reads from live `.aw/records/` per `GUIDING_PRINCIPLES.md` P16 so tests pass on both pre-cutover schema-1 `main` and post-cutover schema-2 clones) covering:
  1. A synthesized `qhh6mb`-shaped legacy executed plan with multi-line `- Status: DONE (approved + plan-reviewed twice + executed 2026-07-06; see DECISIONS D44). Tag\n  \`v1.0.0\` created; \`VERSION\` baked to \`1.0.0\`; suite 52 -> 75 green.` converts to `status="executed"` in the log AND writes `## Status-Note` containing the exact multi-line remainder (including `"D44"` and the continuation line) in the migrated Markdown, passing `verify_round_trip` with 0 errors.
  2. A legacy plan with bare `- Status: approved` emits NO `## Status-Note` section and passes `verify_round_trip`.
  3. Tampering with the migrated Markdown to remove the `## Status-Note` text causes `verify_round_trip` to fail with a `Status annotation note missing verbatim value` error.
  4. A staged prompt (`art_type == "prompt"`) with trailing text after its comment `Status:` token does NOT get a `## Status-Note` body section injected and still passes `verify_round_trip` (preserving upload-readiness per `4sd62s` AC-40).
  5. Verify pre-commit-cache `ruff 0.4.4` (matching `.pre-commit-config.yaml` `rev: v0.4.4`, not venv `ruff 0.16.3` on `PATH`) `check`, `check --select F811 --target-version py312`, and `format --check` on `agent_workflows/migrations/m0001_convert.py`, `agent_workflows/migrations/m0001_verify.py`, and `tests/test_m0001_status_note.py`, plus `python3 -m mypy agent_workflows`; run `python3 -m pytest tests/test_m0001_status_note.py tests/test_m0001_conversion.py tests/test_m0001_roundtrip.py` (0 failed); and commit the three `main` files via `aw commit 4kxuec -- agent_workflows/migrations/m0001_convert.py agent_workflows/migrations/m0001_verify.py tests/test_m0001_status_note.py` so `HEAD` holds E-01 through E-03 before E-04 reconciles `.aw/system/cutover/metastore-code.cutover.patch`.
  - Depends on: E-01, E-02
  - Expected outcome: Pre-commit-cache `ruff 0.4.4`, `mypy`, and all status-note, conversion, and round-trip tests pass on `main`, and the three `main` files are committed to `HEAD`.
  - Execution state: performed

### Task group 3: reconcile cutover code patch and final validation

- [x] E-04 Reconcile `.aw/system/cutover/metastore-code.cutover.patch` against `HEAD` (since `m0001_convert.py` and `m0001_verify.py` carry hunks in the code patch):
  1. Run `git worktree add --detach .aw/state/4kxuec/scratch HEAD`, apply `.aw/system/cutover/metastore-docs.cutover.patch` via `git apply --index`, record `BASE=$(git write-tree)`, and apply `.aw/system/cutover/metastore-code.cutover.patch` via `git apply --index` (reconciling any line-offset hunks in `m0001_convert.py` and `m0001_verify.py`).
  2. Inside `.aw/state/4kxuec/scratch`, verify pre-commit-cache `ruff 0.4.4` (`check`, `check --select F811 --target-version py312`, `format --check`) passes on `agent_workflows/migrations/m0001_convert.py`, `agent_workflows/migrations/m0001_verify.py`, and `tests/test_m0001_status_note.py`, and run `python3 -m pytest -o addopts="" -m "" tests/test_m0001_status_note.py` (0 failed).
  3. Stage scratch changes (`git -C .aw/state/4kxuec/scratch add -A`), regenerate `.aw/system/cutover/metastore-code.cutover.patch` via `git -C .aw/state/4kxuec/scratch diff --cached --binary "$BASE" > .aw/system/cutover/metastore-code.cutover.patch`, confirm `git diff -- .aw/system/cutover/metastore-code.cutover.patch` changes only the `m0001_convert.py` and `m0001_verify.py` patch headers/hunks (no unintended changes to other files in the patch), and remove `.aw/state/4kxuec/scratch` via `git worktree remove --force .aw/state/4kxuec/scratch`.
  - Depends on: E-03
  - Expected outcome: `.aw/system/cutover/metastore-code.cutover.patch` applies cleanly with zero fuzz on top of `HEAD` plus docs patch, `tests/test_m0001_status_note.py` passes on the switched tree, only the expected `m0001_convert.py`/`m0001_verify.py` patch hunks changed, and `.aw/state/4kxuec/scratch` is removed.
  - Execution state: performed

- [x] E-05 Run `python3 -m pytest tests/test_m0001_status_note.py tests/test_m0001_conversion.py tests/test_m0001_roundtrip.py tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py` and the bare core test suite (`python3 -m pytest`).
  - Depends on: E-04
  - Expected outcome: All targeted tests, both cutover patch guards, and bare core `pytest` exit 0 with 0 failures.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/migrations/m0001_convert.py::build_record_log` already preserves trailing notes on `- Date:` bullets as `body_sections.append(("Date-Note", date_note))`, and `agent_workflows/migrations/m0001_verify.py::verify_round_trip` checks `date_note in rewritten_text`. Mirroring that exact convention with `("Status-Note", status_note)` for non-prompt records keeps `m0001` uniform and reversible while keeping staged prompts upload-ready per spec `4sd62s` AC-40.
- Both `agent_workflows/migrations/m0001_convert.py` (4 hunks around lines 55, 1233, 1365, and 1943) and `agent_workflows/migrations/m0001_verify.py` (3 hunks around lines 26, 134, and 261) have hunks in `.aw/system/cutover/metastore-code.cutover.patch`, so committing E-01 through E-03 to `HEAD` before regenerating the code patch in E-04 keeps `tests/test_metastore_cutover_code_patch.py` passing cleanly.
- `.pre-commit-config.yaml` pins `ruff-pre-commit` at `rev: v0.4.4` (cached in the local pre-commit cache, distinct from `ruff 0.16.3` on `PATH`) and runs `static-type-gate-commit` (`mypy`) on staged `agent_workflows/*.py`.
- The existing conversion and round-trip test modules are `tests/test_m0001_conversion.py` and `tests/test_m0001_roundtrip.py`.

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | Backlog `nkg7am` (from `/plan-review` of `n8c11t`) and probe of `.aw/records/` via `m0001_convert._walk_target_records` | 24 legacy executed IPDs carry trailing annotation text on their leading `- Status:` bullet (including `DECISIONS` D32-D37 and D44-D51; raw grep of 34 hits in `nkg7am` also matched walkthroughs and body prose) that `m0001_convert.build_record_log` drops and `m0001_verify.verify_round_trip` does not check, violating spec `4sd62s` AC-10. |

## Proposed changes (ordered, validatable)

1. E-01: Add `_split_legacy_status` and preserve non-empty `Status` bullet remainders as `("Status-Note", status_note)` for non-prompt records in `agent_workflows/migrations/m0001_convert.py`.
2. E-02: Reuse `_split_legacy_status` in `agent_workflows/migrations/m0001_verify.py` and verify non-empty `Status` bullet remainders verbatim for non-prompt records in `verify_round_trip`.
3. E-03: Add self-contained behavioral tests in `tests/test_m0001_status_note.py`, verify pre-commit-cache `ruff 0.4.4`, `mypy`, and targeted `m0001` tests on `main`, and commit the 3 `main` files to `HEAD`.
4. E-04: Reconcile `.aw/system/cutover/metastore-code.cutover.patch` in `.aw/state/4kxuec/scratch` under pre-commit-cache `ruff 0.4.4`, verify `tests/test_m0001_status_note.py` in scratch and minimal patch diff, and remove scratch.
5. E-05: Run targeted conversion/round-trip tests, both cutover patch guards, and bare core `pytest`.

```mermaid
flowchart TD
    A["build_record_log parses legacy Status via _split_legacy_status"] --> B{"Non-prompt record and non-empty status_note?"}
    B -->|Yes| C["Append (Status-Note, status_note) to body_sections"]
    B -->|No| D["Emit no Status-Note section"]
    C --> E["rewrite_record_file inserts ## Status-Note section"]
    E --> F["verify_round_trip checks status_note in rewritten_text"]
    D --> F
```

## Deferred / out of scope (with reason)

- Full clone cutover rehearsal verifying `verify_round_trip` across all migrated repository records including annotated-status executed IPDs (Order 260, `5qyba0`).
  - Carrier: 5qyba0

## Scope check

- Over-scope: none. Touches only `m0001_convert.py`, `m0001_verify.py`, a dedicated self-contained test module, and the code-patch offset rebase.
- Under-scope: none. Covers status-token reuse, `Status-Note` conversion preservation, staged-prompt AC-40 safety, round-trip verification, and cutover code-patch reconciliation.

## Required tests / validation

- On `main` (E-03): pre-commit-cache `ruff 0.4.4` (`check`, `check --select F811 --target-version py312`, `format --check`), `python3 -m mypy agent_workflows`, and `python3 -m pytest tests/test_m0001_status_note.py tests/test_m0001_conversion.py tests/test_m0001_roundtrip.py`
- Inside `.aw/state/4kxuec/scratch` (E-04): pre-commit-cache `ruff 0.4.4` (`check`, `check --select F811 --target-version py312`, `format --check`) and `python3 -m pytest -o addopts="" -m "" tests/test_m0001_status_note.py`
- Final validation (E-05): `python3 -m pytest tests/test_m0001_status_note.py tests/test_m0001_conversion.py tests/test_m0001_roundtrip.py tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py` and bare `python3 -m pytest`

## Spec / documentation sync

- N/A: Implements existing spec `4sd62s` AC-10 verbatim field recovery requirement while preserving `4sd62s` AC-40 staged-prompt upload-readiness.

## Open questions

None open.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff -- agent_workflows/migrations/m0001_convert.py` (or `git show HEAD -- agent_workflows/migrations/m0001_convert.py`) showing `_split_legacy_status` reused for status-token extraction and `("Status-Note", status_note)` appended in `build_record_log` only when `art_type != "prompt"` and a non-empty remainder exists.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/migrations/m0001_convert.py b/agent_workflows/migrations/m0001_convert.py
    index 26f05edf2..43bd89442 100644
    --- a/agent_workflows/migrations/m0001_convert.py
    +++ b/agent_workflows/migrations/m0001_convert.py
    @@ -950,6 +950,25 @@ def extract_inline_short_description(text: str, art_type: str) -> Optional[str]:
         return cleaned if cleaned else None


    +def _split_legacy_status(raw: Optional[str]) -> Tuple[Optional[str], Optional[str]]:
    +    """Split a legacy status field into ``(lowercase_token, remainder_note)``.
    +
    +    Returns ``(None, None)`` when ``raw`` is ``None``, non-string, or
    +    empty/whitespace-only. Otherwise splits once on whitespace so internal
    +    newlines and exact spacing of multi-line bullet continuations remain
    +    verbatim in ``remainder_note``.
    +    """
    +    if not isinstance(raw, str):
    +        return None, None
    +    s = raw.strip()
    +    if not s:
    +        return None, None
    +    parts = s.split(None, 1)
    +    token = parts[0].lower()
    +    remainder = (parts[1].strip() or None) if len(parts) > 1 else None
    +    return token, remainder
    +
    +
     def canonical_legacy_status(art_type: str, token: Optional[str]) -> Optional[str]:
         """Canonicalize legacy status aliases for IPDs without collapsing unknown tokens.

    @@ -1271,10 +1290,11 @@ def build_record_log(
         status: Optional[str] = None
         if not is_statusless:
             status_raw = raw_fields.get("Status") or raw_fields.get("status")
    -        if isinstance(status_raw, str) and status_raw.strip():
    -            toks = status_raw.strip().split()
    -            if toks:
    -                status = canonical_legacy_status(art_type, toks[0].lower())
    +        status_tok, _ = _split_legacy_status(
    +            status_raw if isinstance(status_raw, str) else None
    +        )
    +        if status_tok is not None:
    +            status = canonical_legacy_status(art_type, status_tok)
             if not status and not is_research:
                 status = record_path.parent.name

    @@ -1318,9 +1338,16 @@ def build_record_log(
                     body_sections.append((key, str(val)))
                 continue

    +        if dest.kind == "status":
    +            if art_type != "prompt":
    +                _, status_note = _split_legacy_status(
    +                    val if isinstance(val, str) else str(val)
    +                )
    +                if status_note:
    +                    body_sections.append(("Status-Note", status_note))
    +            continue
             if dest.kind in (
                 "identity",
    -            "status",
                 "prompt_body",
                 "comment_value",
                 "body_prose",
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `git diff -- agent_workflows/migrations/m0001_verify.py` (or `git show HEAD -- agent_workflows/migrations/m0001_verify.py`) showing `_split_legacy_status` reuse in `_legacy_field_pairs_for_record` and verbatim `status_note` verification for non-prompt records in `verify_round_trip`.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/migrations/m0001_verify.py b/agent_workflows/migrations/m0001_verify.py
    index dad37cafa..8a15a81ec 100644
    --- a/agent_workflows/migrations/m0001_verify.py
    +++ b/agent_workflows/migrations/m0001_verify.py
    @@ -657,12 +657,11 @@ def _legacy_field_pairs_for_record(
         status: Optional[str] = None
         if not is_statusless:
             status_raw = raw_fields.get("Status") or raw_fields.get("status")
    -        if isinstance(status_raw, str) and status_raw.strip():
    -            toks = status_raw.strip().split()
    -            if toks:
    -                status = m0001_convert.canonical_legacy_status(
    -                    art_type, toks[0].lower()
    -                )
    +        status_tok, _ = m0001_convert._split_legacy_status(
    +            status_raw if isinstance(status_raw, str) else None
    +        )
    +        if status_tok is not None:
    +            status = m0001_convert.canonical_legacy_status(art_type, status_tok)
             if not status and art_type != "research":
                 status = rec_path.parent.name

    @@ -884,9 +883,18 @@ def verify_round_trip(
                 if dest is None:
                     errors.append(f"Unmapped field {key!r} in {rel_path}")
                     continue
    +            if dest.kind == "status":
    +                if art_type != "prompt":
    +                    _, status_note = m0001_convert._split_legacy_status(
    +                        val if isinstance(val, str) else str(val)
    +                    )
    +                    if status_note and status_note not in rewritten_text:
    +                        errors.append(
    +                            f"Status annotation note missing verbatim value in {rel_path}"
    +                        )
    +                continue
                 if dest.kind in (
                     "identity",
    -                "status",
                     "prompt_body",
                     "comment_value",
                     "body_prose",
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste pre-commit-cache `ruff --version` (`0.4.4`), `ruff check`, `ruff check --select F811 --target-version py312`, and `ruff format --check` outputs (exit 0), `python3 -m mypy agent_workflows` output (exit 0), `python3 -m pytest tests/test_m0001_status_note.py tests/test_m0001_conversion.py tests/test_m0001_roundtrip.py -v` output (0 failed) covering the synthesized `qhh6mb`-shaped multi-line fixture, bare-token status, tamper detection, and staged-prompt AC-40 guard, plus the intermediate 3-file `aw commit 4kxuec` output and `git log -1 --stat`.
  - Observed evidence:
    ```text
    # Pre-commit-cache ruff 0.4.4 (all exit 0):
    ruff 0.4.4
    All checks passed!
    All checks passed!
    3 files already formatted

    # python3 -m mypy agent_workflows (exit 0):
    agent_workflows/cli.py:1142: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
    Success: no issues found in 234 source files

    # python3 -m pytest tests/test_m0001_status_note.py tests/test_m0001_conversion.py tests/test_m0001_roundtrip.py -vv (exit 0):
    ============================= test session starts ==============================
    platform linux -- Python 3.14.6, pytest-8.2.2, pluggy-1.6.0
    cachedir: .pytest_cache
    Using --randomly-seed=2733475054
    configfile: pyproject.toml
    plugins: anyio-4.14.1, randomly-4.1.0, cov-7.1.0, xdist-3.8.0
    6 workers [30 items]
    scheduling tests via WorkStealingScheduling

    [gw0] [ 13%] PASSED tests/test_m0001_status_note.py::test_bare_status_token_emits_no_status_note_and_verifies
    [gw0] [ 16%] PASSED tests/test_m0001_status_note.py::test_split_legacy_status_handles_empty_bare_and_multiline_annotations
    [gw0] [ 30%] PASSED tests/test_m0001_status_note.py::test_annotated_multiline_status_preserved_as_status_note_and_verified
    [gw0] [ 36%] PASSED tests/test_m0001_status_note.py::test_verify_round_trip_detects_missing_status_note_after_tampering
    [gw0] [ 53%] PASSED tests/test_m0001_status_note.py::test_staged_prompt_with_annotated_status_stays_upload_ready_ac40
    (all 25 tests in tests/test_m0001_conversion.py and tests/test_m0001_roundtrip.py also PASSED)
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 30 passed in 3.41s ==============================

    # Intermediate 3-file aw commit 4kxuec and git log -1 --stat:
    aw commit: committed 3 path(s): 310efad6a0860fcb57d39a53418da4d22ca45b92
    commit 310efad6a0860fcb57d39a53418da4d22ca45b92 (HEAD -> aw/lane/4kxuec)
        4kxuec: preserve legacy Status bullet remainder as Status-Note in m0001

        AW-Run: run-20261203T051025Z-3757657
        AW-Item: 4kxuec
        AW-Runner: aw agy run

     agent_workflows/migrations/m0001_convert.py |  37 +++-
     agent_workflows/migrations/m0001_verify.py  |  22 +-
     tests/test_m0001_status_note.py             | 303 ++++++++++++++++++++++++++++
     3 files changed, 350 insertions(+), 12 deletions(-)
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste `BASE`, pre-commit-cache `ruff --version` (`0.4.4`) `check`/`F811`/`format --check` outputs inside scratch (exit 0), scratch-tree `python3 -m pytest -o addopts="" -m "" tests/test_m0001_status_note.py` output (0 failed), `git diff --stat -- .aw/system/cutover/metastore-code.cutover.patch` (confirming only `m0001_convert.py` / `m0001_verify.py` hunks updated), and `git worktree list` confirming `.aw/state/4kxuec/scratch` was removed.
  - Observed evidence:
    ```text
    # BASE tree written after applying metastore-docs.cutover.patch in scratch:
    BASE=3d6ca44f17f5f9ebfcb444ea12fba4831ea3b41d

    # Pre-commit-cache ruff 0.4.4 inside .aw/state/4kxuec/scratch (all exit 0):
    ruff 0.4.4
    All checks passed!
    All checks passed!
    3 files already formatted

    # Scratch-tree switched-package pytest (PYTHONPATH=. python3 -m pytest -o addopts="" -m "" tests/test_m0001_status_note.py, exit 0):
    scratch import verified
    tests/test_m0001_status_note.py .....                                    [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 5 passed in 0.36s ===============================

    # git diff --stat -- .aw/system/cutover/metastore-code.cutover.patch:
     .aw/system/cutover/metastore-code.cutover.patch | 16 ++++++++--------
     1 file changed, 8 insertions(+), 8 deletions(-)
    # Diff inspection: strictly 8 index/hunk-offset lines (zero code changes):
    # - agent_workflows/migrations/m0001_convert.py (index hash + 3 hunk offsets)
    # - agent_workflows/migrations/m0001_verify.py (index hash)
    # - agent_workflows/migrations/m0001_renames.py (index hash + 2 hunk offsets shifted by prerequisite 7qoo4v; see D-01)

    # Committed patch via aw commit 4kxuec:
    aw commit: committed 1 path(s): 6d04855b01f50d704cd5a3960f6dab2be2c65d7c

    # git worktree list after git worktree remove --force .aw/state/4kxuec/scratch (redacting local mount prefix):
    <repo-root>                      455cd58e8 [main]
    <repo-root>/.aw/worktrees/4kxuec 310efad6a [aw/lane/4kxuec]
    # Confirmed: .aw/state/4kxuec/scratch is removed.
    ```
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: paste the `python3 -m pytest tests/test_m0001_status_note.py tests/test_m0001_conversion.py tests/test_m0001_roundtrip.py tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py` summary (0 failed) and the bare core `python3 -m pytest` (or `aw suite`) summary (0 failed).
  - Observed evidence:
    ```text
    # python3 -m pytest tests/test_m0001_status_note.py tests/test_m0001_conversion.py tests/test_m0001_roundtrip.py tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py (exit 0):
    ....................................                                     [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    36 passed in 6.06s

    # aw suite (core tier, exit 0):
    3040 passed, 1 skipped, 11 warnings in 65.48s (0:01:05)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) and after `executed:7qoo4v` is satisfied; open questions: none open. Scope fence: `- Scope-Paths:` declares this plan, `agent_workflows/migrations/m0001_convert.py`, `agent_workflows/migrations/m0001_verify.py`, `tests/test_m0001_status_note.py`, and `.aw/system/cutover/metastore-code.cutover.patch`; justify any necessary out-of-scope edit with `--scope-reason` and any declared-but-unmodified path with `--scope-ack` at finalize. Perform switched-tree verification strictly inside `.aw/state/4kxuec/scratch`. Never weaken an existing assertion. Honesty rule: paste the ACTUAL runner output of every command named in V-01 through V-05. Commits: commit only through `aw commit 4kxuec -- <paths>`; never push. Lifecycle transition: in a managed runner lane, stop after committing the updated plan and let the runner run `aw ipd finalize`; in a hand-run session, run `aw ipd finalize` after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`.
