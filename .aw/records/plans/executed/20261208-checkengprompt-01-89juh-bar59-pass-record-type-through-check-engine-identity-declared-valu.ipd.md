---
id: 89juh-bar59
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/89juh-bar59.jsonl; use `aw show 89juh-bar59`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Pass record_type through check_engine._identity_declared_values to artifact_meta.read_text

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Fix graduated backlog item `11boj-vin59` so `agent_workflows/check_engine.py::_identity_declared_values` accepts an optional `record_type` argument and forwards the normalized singular artifact type to `agent_workflows/artifact_meta.py::read_text`. Update `agent_workflows/check_engine.py::check_name_identity` to pass each scanned tree's `meta_type` on its text-fallback path. With `record_type` forwarded, `check_name_identity` extracts declared `Id` and `Set` values from canonical `<!-- aw-prompt: ... -->` and `<!-- aw-managed-prompt: ... -->` HTML comment headers instead of silently emitting zero findings on uncached prompt files.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Forward `record_type` in `agent_workflows/check_engine.py`

- [x] E-01 Update `agent_workflows/check_engine.py::_identity_declared_values` and its call site in `agent_workflows/check_engine.py::check_name_identity` so `record_type` is accepted, normalized, and forwarded to `artifact_meta.read_text`.
  1. Update the signature of `agent_workflows/check_engine.py::_identity_declared_values` from `def _identity_declared_values(text: str):` to `def _identity_declared_values(text: str, record_type: Optional[str] = None):` (positional-or-keyword with default `None`) so every existing single-argument caller continues to work unchanged.
  2. Inside `_identity_declared_values`, when `region` is non-empty, normalize `record_type` through `_meta._LEGACY_PLURAL_TO_TYPE.get(record_type, record_type) if record_type else None` and call `_meta.read_text(region, record_type=meta_type)`. Preserve the existing extraction of `raw_id` via `_meta_single_token((st_reg.fields or {}).get("id"))` (stripped of backticks and quotes), the existing extraction of `raw_set` via `st_reg.legacy_raw_set` (stripped of backticks and quotes), and the existing `_body_quote_scan` fallback when an in-region value is `None`.
  3. Update the docstring of `_identity_declared_values` to state that `record_type` accepts either a singular artifact type (for example `"prompt"`) or a plural tree name (for example `"prompts"`). State that it normalizes plural names through `artifact_meta._LEGACY_PLURAL_TO_TYPE` and forwards the result to `artifact_meta.read_text` so prompt HTML comment headers (`<!-- aw-prompt: ... -->` and `<!-- aw-managed-prompt: ... -->`) are parsed for prompt records.
  4. Update the text-fallback call inside `agent_workflows/check_engine.py::check_name_identity` (the `else:` branch when `st_cached is None`) from `_identity_declared_values(text)` to `_identity_declared_values(text, record_type=meta_type)`. Reuse the `meta_type` already resolved from `_meta._LEGACY_PLURAL_TO_TYPE.get(record_type)` at the top of the loop.
  - Depends on: none
  - Expected outcome: `_identity_declared_values(text, record_type="prompt")` and `_identity_declared_values(text, record_type="prompts")` extract `(id_value, True)` and `(set_value, True)` from `<!-- aw-prompt: ... -->` headers and `(id_value, True)` from `<!-- aw-managed-prompt: ... -->` headers. Omitting `record_type` preserves the default `"ipd"` behavior. Calling `check_name_identity` emits `check.identity-absent-from-name` findings for uncached prompt files whose declared `Id` or `Set` is absent from the filename.
  - Execution state: performed

### Task group 2: Add behavioral tests in `tests/test_readers_check_engine.py`

- [x] E-02 Add behavioral unit and end-to-end tests in `tests/test_readers_check_engine.py` covering `_identity_declared_values` and `check_name_identity` for prompt records.
  1. Write behavioral tests only. Execute `check_engine._identity_declared_values`, `check_engine.check_name_identity`, and `aw check all --agent` against real temporary repositories and prompt texts. Do not inspect source code with `inspect`, `ast`, regex, or line counting.
  2. Add unit test coverage in `tests/test_readers_check_engine.py` (in `TestCheckEngineReadersOrder29`, which owns `test_identity_declared_values_and_name_identity`) verifying `check_engine._identity_declared_values` on prompt texts:
     - Canonical `<!-- aw-prompt: Kind: run-once | Id: pr0001 | Set: mytopic | Order: 01 | Status: pending | Created: 2026-11-22 . This HTML comment is pipeline metadata only. -->` with `record_type="prompt"` and with plural `record_type="prompts"` both return `(("pr0001", True), ("mytopic", True))`.
     - Backticked and descriptive `<!-- aw-prompt: ... | Id: `pr0001` | Set: `mytopic` (Description) | ... -->` and a UTF-8 byte order mark (BOM) prefixed `\ufeff<!-- aw-prompt: ... -->` with `record_type="prompt"` return `(("pr0001", True), ("mytopic", True))`.
     - Managed prompt mirror header `<!-- aw-managed-prompt: id: pr0002 | status: pending . Pipeline metadata only; not part of the prompt. Metadata: .aw/records/meta/pr0002.jsonl -->` with `record_type="prompt"` returns `(("pr0002", True), (None, False))`.
     - Omitting `record_type` on an `<!-- aw-prompt: ... -->` text continues to return `((None, False), (None, False))` because `artifact_meta.read_text` defaults to `record_type="ipd"` and must not treat leading HTML comments on non-prompt records as prompt metadata.
     - A prompt whose `<!-- aw-prompt: ... -->` header declares `Id: pr0003` without `Set`, followed by `## Example` containing `- Id: oth999` and `- Set: othset`, returns `(("pr0003", True), ("othset", False))`. This confirms the header wins for `Id` (`in_region=True`) while the body quote stays classified as `in_region=False`.
  3. Add end-to-end `check_name_identity` and `aw check all --agent` coverage in `tests/test_readers_check_engine.py` using `_setup_repo(tmp_path)` (which configures `metadata_schema: 2`) and creating `.aw/records/prompts/pending/` with uncached prompt files (no `.aw/records/meta/<id>.jsonl` log for those files, forcing the `st_cached is None` fallback path):
     - A legacy-named prompt `.aw/records/prompts/pending/20260712-1200-01-a-prompt.prompt.md` with canonical `<!-- aw-prompt: ... | Id: pr0001 | Set: mytopic | ... -->` emits two `check.identity-absent-from-name` `[legacy]` findings (one for `Id: pr0001` and one for `Set: mytopic`) with recovery command `aw rename prompts pr0001 --to-id6 --apply`.
     - A modern-named prompt `.aw/records/prompts/pending/20260712-oldset-01-pr0004-drift-prompt.prompt.md` with canonical `<!-- aw-prompt: ... | Id: pr0004 | Set: newset | ... -->` emits one `check.identity-absent-from-name` `[drift]` finding for `Set: newset` with recovery command `aw group prompts pr0004 --set <setid> --rename --apply`.
     - A conforming modern-named prompt `.aw/records/prompts/pending/20260712-mytopic-01-pr0005-ok-prompt.prompt.md` with canonical `<!-- aw-prompt: ... | Id: pr0005 | Set: mytopic | ... -->` emits zero `check.identity-absent-from-name` findings.
     - A legacy-named prompt `.aw/records/prompts/pending/20260712-1200-02-managed-prompt.prompt.md` with `<!-- aw-managed-prompt: id: pr0002 | status: pending ... -->` emits one `check.identity-absent-from-name` `[legacy]` finding for `Id: pr0002` with recovery command `aw rename prompts pr0002 --to-id6 --apply`.
  - Depends on: E-01
  - Expected outcome: Every new and existing behavioral test in `tests/test_readers_check_engine.py` passes with zero failures and zero unlisted slow tests.
  - Execution state: performed

### Task group 3: Static typing, regression validation, and path-scoped commit

- [x] E-03 Run static type checking, targeted pytest suites, the bare full pytest suite, repository checks, and leak scanning, then commit path-scoped via `aw commit 89juh-bar59 -- agent_workflows/check_engine.py tests/test_readers_check_engine.py`.
  1. Run `python3 -m mypy agent_workflows/check_engine.py`.
  2. Run `python3 -m pytest tests/test_readers_check_engine.py tests/test_identity_rename_hint.py tests/test_check_engine.py tests/test_walkthrough_id6.py`.
  3. Run bare `python3 -m pytest` (must not pass `-n0`, an extra `-q`, or `-p no:randomly`).
  4. Run `aw check plans` and `aw sanitize --agent`.
  5. Commit only this plan's changed work paths using `aw commit 89juh-bar59 -- agent_workflows/check_engine.py tests/test_readers_check_engine.py`.
  - Depends on: E-02
  - Expected outcome: Static typing, targeted regression tests, bare full pytest suite, `aw check plans`, and `aw sanitize --agent` all pass cleanly, and one path-scoped commit lands in the lane worktree.
  - Execution state: performed

## Project conventions discovered (Step 0)

- **Single prompt comment parser in `agent_workflows/artifact_meta.py::read_text`**: `artifact_meta.read_text(text, *, record_type=None)` defaults `art_type` to `"ipd"` when `record_type` is `None`. It runs `_parse_metadata_comment(first_line)` only when `art_type == "prompt" and text.startswith("<!--")` (after stripping a leading UTF-8 BOM `\ufeff`). Both legacy `<!-- aw-prompt: ... -->` headers (yielding `fields["id"]` and `legacy_raw_set`) and schema-v2 `<!-- aw-managed-prompt: ... -->` mirror headers (yielding `fields["id"]` and `legacy_raw_set=None`) use that single path.
- **Plural-to-singular type map (`agent_workflows/artifact_meta.py::_LEGACY_PLURAL_TO_TYPE`)**: `check_engine.check_name_identity` iterates plural tree names from `SUPPORTED` (for example `"prompts"`) and maps each name to its singular `meta_type` via `_meta._LEGACY_PLURAL_TO_TYPE.get(record_type)` (`"prompts"` -> `"prompt"`). Other `check_engine.py` readers (`is_retired`, `check_collisions`, `find_lifecycle_placement_conflicts`, and `_meta_records_with_fields`) already forward this `meta_type` into `_meta.read_text(..., record_type=meta_type)`.
- **Metadata-region boundary (`agent_workflows/check_engine.py::_identity_metadata_region`)**: For non-YAML records, `_identity_metadata_region(text)` slices from offset 0 up to the first fenced block or `##` heading. A leading `<!-- aw-prompt: ... -->` or `<!-- aw-managed-prompt: ... -->` line (with or without a UTF-8 BOM) always sits inside `region`, while quoted lines after `##` or inside code fences remain outside `region`.
- **Two-path scan in `agent_workflows/check_engine.py::check_name_identity`**: `check_name_identity` checks `state_map` (backed by `.aw/records/meta/<id>.jsonl` logs) first and falls back to reading file text via `_identity_declared_values(text)` whenever `st_cached is None` (uncached, unmigrated, or text-only records). On the live repository at authoring, all 31 tracked `.prompt.md` files have metadata logs in `state_map`, so `check_name_identity` produces 0 findings on live and retired trees and remains clean after this fix.
- **Status of `tests/test_identity_rename_hint.py`**: When backlog item `11boj-vin59` was filed on 2026-11-22 (during plan `20bit-taj59` E-03, commit `74a26d45d`), `TestIdentityRenameHint.test_all_other_mapped_types_hints_resolve` kept a legacy bullet literal `"- Id: pr0001\n- Status: draft\n"` for prompts because that test used text-only fixtures with no metadata log. On 2026-12-03, commit `5079765c0` (`chore(migrate): apply m0001 metadata-v2 migration`) converted `tests/test_identity_rename_hint.py` to `_create_record(..., artifact_type="prompt", ...)`, removing the legacy bullet literal. No edit to `tests/test_identity_rename_hint.py` is required; `E-03` runs it unchanged as a regression check.
- **Existing callers of `_identity_declared_values`**: Verified across `agent_workflows/` and `tests/` that the only callers are `agent_workflows/check_engine.py::check_name_identity`, `tests/test_readers_check_engine.py::TestCheckEngineReadersOrder29.test_identity_declared_values_and_name_identity`, and `tests/test_walkthrough_id6.py`. Each existing caller passes one positional `text` argument, so adding `record_type: Optional[str] = None` preserves full backward compatibility.
- **Core pytest tier (`tests/test_readers_check_engine.py`)**: `tests/test_readers_check_engine.py` sets `pytestmark = pytest.mark.core`, so tests added there run automatically in the bare `python3 -m pytest` suite.
- **Behavioral testing rule (`GUIDING_PRINCIPLES.md` P16)**: Tests must execute real code and assert on returned tuples, drift findings, observed fields, and recovery hints rather than inspecting source code.

## Findings

| Id | Location | Finding |
|---|---|---|
| F-01 | `agent_workflows/check_engine.py::_identity_declared_values` | `_identity_declared_values(text)` calls `_meta.read_text(region)` without `record_type`. Because `artifact_meta.read_text` defaults `record_type` to `"ipd"` and parses `<!-- aw-prompt: ... -->` and `<!-- aw-managed-prompt: ... -->` HTML comment headers only when `record_type == "prompt"`, `_identity_declared_values` returns `((None, False), (None, False))` for canonical prompt records. |
| F-02 | `agent_workflows/check_engine.py::check_name_identity` | In the `else:` text-fallback branch (`st_cached is None`), `check_name_identity` calls `_identity_declared_values(text)` without passing the `meta_type` it already computed via `_meta._LEGACY_PLURAL_TO_TYPE.get(record_type)`. As a result, uncached prompt files in canonical `aw-prompt` or `aw-managed-prompt` format emit zero `check.identity-absent-from-name` findings even when `Id` or `Set` is absent from the filename. |
| F-03 | `tests/test_identity_rename_hint.py::TestIdentityRenameHint.test_all_other_mapped_types_hints_resolve` | Verified at HEAD that commit `5079765c0` already migrated this test from the legacy bullet literal `"- Id: pr0001\n- Status: draft\n"` onto `_create_record(..., artifact_type="prompt", ...)`. The underlying bug in `check_engine.py` remains unfixed on the uncached text-fallback path and on direct `_identity_declared_values` calls, so new behavioral regression tests belong in `tests/test_readers_check_engine.py`. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    A["check_name_identity scans record_type tree"] --> B["Resolve meta_type via _LEGACY_PLURAL_TO_TYPE.get(record_type)"]
    B --> C{"File in state_map?"}
    C -->|Yes| D["Read cached id_decl and set_decl from st_cached"]
    C -->|No| E["Read file text and call _identity_declared_values(text, record_type=meta_type)"]
    E --> F{"_identity_metadata_region(text) non-empty?"}
    F -->|Yes| G["Normalize record_type and call artifact_meta.read_text(region, record_type=meta_type)"]
    F -->|No| H["reg_id = None, reg_set = None"]
    G --> I{"meta_type == 'prompt' and region starts with HTML comment?"}
    I -->|Yes| J["Parse aw-prompt or aw-managed-prompt comment for Id and Set"]
    I -->|No| K["Parse YAML front matter or bullet Id and Set"]
    J --> L{"In-region Id or Set found?"}
    K --> L
    H --> L
    L -->|Yes| M["Return (value, True): legacy, drift, non-identifier, or conforming"]
    L -->|No| N["Run _body_quote_scan: return (value, False) for artifact or non-identifier"]
```

1. `E-01` (`agent_workflows/check_engine.py`): Add optional `record_type: Optional[str] = None` to `_identity_declared_values`, normalize plural names via `_meta._LEGACY_PLURAL_TO_TYPE`, forward `record_type=meta_type` to `_meta.read_text(region, record_type=meta_type)`, update the docstring, and pass `record_type=meta_type` from `check_name_identity`'s `st_cached is None` branch.
2. `E-02` (`tests/test_readers_check_engine.py`): Add behavioral unit tests in `TestCheckEngineReadersOrder29` for `_identity_declared_values` (canonical `aw-prompt`, plural `"prompts"`, backticks and description, UTF-8 BOM, `aw-managed-prompt`, omitted `record_type` default, and header-plus-body-quote precedence) and end-to-end `check_name_identity` and `aw check all --agent` tests for uncached prompt files (`legacy`, `drift`, conforming, and `aw-managed-prompt`).
3. `E-03`: Run `mypy`, targeted pytest suites, bare full `python3 -m pytest`, `aw check plans`, and `aw sanitize --agent`, then commit path-scoped via `aw commit 89juh-bar59`.

## Deferred / out of scope (with reason)

- Editing `tests/test_identity_rename_hint.py`: excluded because commit `5079765c0` already replaced the legacy bullet literal `"- Id: pr0001\n- Status: draft\n"` with `_create_record(..., artifact_type="prompt", ...)` and the test passes cleanly.
  - Carrier-Declined: No legacy bullet literal remains in `tests/test_identity_rename_hint.py`; `E-03` runs it unchanged as regression coverage.
- Modifying `agent_workflows/check_engine.py::_declared_bullet_fields`, `_from_backlog_value`, or `check_review_dangling`: excluded because those helpers deliberately read bullet-only regions on plans, specs, backlog items, or reviews rather than prompt HTML comment headers, and none of them is implicated by backlog item `11boj-vin59`.
  - Carrier-Declined: Outside backlog item `11boj-vin59`'s scope and behaviorally distinct from `_identity_declared_values`.
- Extending `_body_quote_scan` in `_identity_declared_values` to scan body text for quoted `<!-- aw-prompt: ... -->` HTML comments: excluded because `_body_quote_scan` exists to classify quoted `- Id:` / `id:` / `- Set:` / `set:` lines outside the metadata region as `artifact` findings, and no corpus record or requirement calls for scanning body HTML comments.
  - Carrier-Declined: Not requested by backlog item `11boj-vin59` and no false-positive or missed-finding case exists.

## Scope check

- Over-scope: none. Only `agent_workflows/check_engine.py` and `tests/test_readers_check_engine.py` are declared in `Scope-Paths`.
- Under-scope: none. Updating `_identity_declared_values` and its call site in `check_name_identity` fixes both direct callers and full `aw check` / `check_name_identity` sweeps across both `<!-- aw-prompt: ... -->` and `<!-- aw-managed-prompt: ... -->` headers.

## Required tests / validation

- `python3 -m pytest tests/test_readers_check_engine.py tests/test_identity_rename_hint.py tests/test_check_engine.py tests/test_walkthrough_id6.py` (`V-01`, `V-02`).
- `python3 -m mypy agent_workflows/check_engine.py`, bare `python3 -m pytest`, `aw check plans`, and `aw sanitize --agent` (`V-03`).

## Spec / documentation sync

N/A. Implemented specifications `32fex-teh78` (Agent process adherence invariant catalog, Invariant I-09) and `45xew-rij49` (Artifact metadata store, Sections 4.1 and 4.4) already define `check.identity-absent-from-name` and `artifact_meta.read_text` prompt comment parsing. This plan fixes a missing `record_type` argument in `agent_workflows/check_engine.py` with no CLI flag, output schema, or user-facing documentation change.

## Open questions

None. All design details are settled by backlog item `11boj-vin59` and verified repository evidence: adding optional `record_type: Optional[str] = None` with plural-to-singular normalization to `_identity_declared_values`, forwarding `meta_type` from `check_name_identity`, leaving `tests/test_identity_rename_hint.py` untouched because commit `5079765c0` already removed the legacy bullet literal, and adding unit plus end-to-end prompt tests in `tests/test_readers_check_engine.py`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff agent_workflows/check_engine.py` confirming `_identity_declared_values(text: str, record_type: Optional[str] = None)` normalizes `record_type` via `_meta._LEGACY_PLURAL_TO_TYPE` and forwards it to `_meta.read_text(region, record_type=meta_type)` and `check_name_identity` passes `record_type=meta_type` on the `st_cached is None` fallback path, together with `python3 -m pytest tests/test_readers_check_engine.py` output (`E-01`, exercised by `E-02`) showing 0 failures.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/check_engine.py b/agent_workflows/check_engine.py
    index 10a8fa2e7..3df3ed9fd 100644
    --- a/agent_workflows/check_engine.py
    +++ b/agent_workflows/check_engine.py
    @@ -3660,13 +3660,20 @@ def _identity_metadata_region(text: str) -> str:
         return text[: min(ends)]


    -def _identity_declared_values(text: str):
    +def _identity_declared_values(text: str, record_type: Optional[str] = None):
         """Return ((id_value, id_in_region), (set_value, set_in_region)) for one record's text.

         Each value is the STRIPPED declared token (or None when the field is absent anywhere), and the
         flag says whether the declaration was found inside the metadata region. A value present in the
         full body but NOT in the region is a QUOTED EXAMPLE, which is what the ARTIFACT bucket reports.

    +    ``record_type`` accepts either a singular artifact type (for example ``"prompt"``) or a plural
    +    tree name (for example ``"prompts"``). When provided, this helper normalizes plural names
    +    through ``artifact_meta._LEGACY_PLURAL_TO_TYPE`` and forwards the result to
    +    ``artifact_meta.read_text`` so prompt HTML comment headers (``<!-- aw-prompt: ... -->`` and
    +    ``<!-- aw-managed-prompt: ... -->``) are parsed for prompt records. Omitting ``record_type``
    +    preserves ``artifact_meta.read_text``'s default ``"ipd"`` parsing.
    +
         QUOTING IS NORMALIZED HERE, and the case is live rather than hypothetical: one tracked record
         declares ``- Set: `awoptimize` `` with backticks, so an un-normalized comparison invents drift on
         a correctly-named file. Values are compared STRIPPED of backticks and quotes.
    @@ -3678,7 +3685,12 @@ def _identity_declared_values(text: str):
         reg_id: Optional[str] = None
         reg_set: Optional[str] = None
         if region:
    -        st_reg = _meta.read_text(region)
    +        meta_type = (
    +            _meta._LEGACY_PLURAL_TO_TYPE.get(record_type, record_type)
    +            if record_type
    +            else None
    +        )
    +        st_reg = _meta.read_text(region, record_type=meta_type)
             raw_id = _meta_single_token((st_reg.fields or {}).get("id"))
             if raw_id:
                 reg_id = raw_id.strip("`\"'") or None
    @@ -3898,7 +3910,9 @@ def check_name_identity(
                             text = p.read_text(encoding="utf-8")
                         except OSError:
                             continue
    -                    id_decl, set_decl = _identity_declared_values(text)
    +                    id_decl, set_decl = _identity_declared_values(
    +                        text, record_type=meta_type
    +                    )
                     scanned.append((record_type, p, id_decl, set_decl))
    ```
    ```text
    $ python3 -m pytest tests/test_readers_check_engine.py
    ...............................................                          [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    47 passed in 3.94s
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste the full `python3 -m pytest tests/test_readers_check_engine.py tests/test_identity_rename_hint.py tests/test_check_engine.py tests/test_walkthrough_id6.py` output (`E-02`, exercising `agent_workflows/check_engine.py::_identity_declared_values`, `check_engine.check_name_identity`, and `aw check all --agent`) showing 0 failures and 0 unlisted slow tests across all new prompt header cases (`aw-prompt`, plural `"prompts"`, backticks and description, UTF-8 BOM, `aw-managed-prompt`, omitted `record_type` default, header-plus-body-quote precedence, and uncached `legacy`, `drift`, conforming, and managed prompt findings) and existing regression suites.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_readers_check_engine.py tests/test_identity_rename_hint.py tests/test_check_engine.py tests/test_walkthrough_id6.py
    ........................................................................ [ 64%]
    ........................................                                 [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    112 passed in 6.23s
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste actual outputs of `python3 -m mypy agent_workflows/check_engine.py` (0 issues), bare `python3 -m pytest` (pass summary and 0 unlisted slow tests), `aw check plans` (0 errors), `aw sanitize --agent` (`outcome: clean`, `findings: 0`), `git status --short`, and the `aw commit 89juh-bar59` commit hash (`E-03`).
  - Observed evidence:
    ```text
    $ python3 -m mypy agent_workflows/check_engine.py
    Success: no issues found in 1 source file

    $ aw suite
    NOTE: 9753 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    4044 passed, 1 skipped, 11 warnings in 65.89s (0:01:05)

    $ aw check plans
    AW check  plans                                                          5579 ms
    CONFORMS  20 plans checked
    Evidence: pending 21, reusable 1, terminal 2156; errors 0, warnings 0, info 9

    $ aw sanitize --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11685,"findings":0,"evidence":["leak-scan"],"next":null}

    $ aw commit 89juh-bar59 -m "fix(check_engine): pass record_type through _identity_declared_values (89juh-bar59)" -- agent_workflows/check_engine.py tests/test_readers_check_engine.py
    aw commit: committed 2 path(s): 8fc4171bef2dbe26b3a9c2a60427797a1b45527d

    $ git status --short
    (clean working tree after work commit 8fc4171bef2dbe26b3a9c2a60427797a1b45527d)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved`); open questions: none. Work in an isolated git worktree, never directly on `main`. Scope fence (declared in `.aw/records/meta/89juh-bar59.jsonl`): `agent_workflows/check_engine.py` and `tests/test_readers_check_engine.py`, plus this plan file. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`. Honesty rule: you must paste the actual runner output of every command named in `V-01` through `V-03`; never claim a result you did not run. Run the full suite bare as `python3 -m pytest` (no `-n0`, no extra `-q`, no `-p no:randomly`). Commit only through `aw commit 89juh-bar59 -- <paths>`; never push. Lifecycle transition: after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass` with pasted evidence, stop in a managed runner lane so the runner executes `aw ipd finalize`; in a hand-run session run `aw ipd finalize 89juh-bar59 --actor <agent/model> --message <summary> --apply` (never use a raw `git mv` to `executed/`).
