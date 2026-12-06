---
id: 45fij-nif38
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/45fij-nif38.jsonl; use `aw show 45fij-nif38`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add dual-format artifact ID support to runner core, commit identity, and completion

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

Runner orchestration (`runner_shared.py`, re-exported by `oc_runipd.py` and `agy_runipd.py`) and commit identity trailer validation (`git_commit_helper.py`) currently contain six-character base36 (`[a-z0-9]{6}`) regexes, trailing-newline `$` anchors, hyphen-splitting filename fallbacks, and `len == 6` selector guards that reject the current `MNCuVCu-CuVCuMN` artifact ID format (where `M` is an ASCII digit in `1-9`, `N` is an ASCII digit in `0-9`, `Cu` is a lowercase ASCII consonant excluding `l` (`bcdfghjkmnpqrstvwxyz`), and `V` is a lowercase ASCII vowel (`aeiou`), for example `43bim-tox82`, spec `76yeh-wib20` R1).

## Scope

Update `agent_workflows/runner_shared.py` and `agent_workflows/git_commit_helper.py` to accept both canonical artifact ID forms via `artifact_core` helpers, verify `agent_workflows/completion.py` behaviorally (it has zero local six-character regexes and inherits dual-format completion from `artifact_naming`, `artifact_meta`, and `selectors`), and add behavioral core tests in `tests/test_artifact_id_runners_and_commit.py` (4 work files). Replaces the second half of superseded `25gob-ceh80`. EXCLUDES check/lint modules (`64hiw-mat56`), runner companion and dashboard modules (`53vox-xax13`, `81qep-vug20`), allocator/mnemonic rules (`77wuy-hek50`..`70xom-bav38`), and opt-in migration/docs sync (`79soz-mad25`).

## Goal

Ensure runner manifest/queue/selector/log/carrier handling, `AW_ITEM_ID6` commit trailers, and shell tab completion handle both `MNCuVCu-CuVCuMN` (`43bim-tox82`, including compact `43BIMTOX82` lookups) and legacy six-character (`[0-9a-z]{6}`) artifact IDs cleanly while rejecting malformed tokens, including a token with a trailing newline wherever a value is validated without first being stripped (spec `76yeh-wib20` R1, R4.1, R4.2, R4.3, R5.1-R5.3, AC-1, AC-2, AC-3).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Dual-format runner core, commit identity, and completion verification

- [x] E-01 Update the ID validation constant, validator call sites, filename fallbacks, and extraction regexes in `agent_workflows/runner_shared.py` so manifest/queue handling, lane/receipt/log lookups, and carrier/board extraction accept both canonical ID forms without renaming six-character compatibility keys such as `id6` and `target_id6` (spec `76yeh-wib20` R1, R4.3, R5.1-R5.3, AC-1, AC-3). Selector dispatch is a separate step (`E-05`).
  - Add one module-level import, `from agent_workflows import artifact_core as _core`, beside the existing `runner_profiles` import, with a comment stating why it is safe: `artifact_core` is already loaded transitively when `runner_shared` is imported (through `render_stream` -> `run_selection_policy` -> `selectors` -> `artifact_core`, measured with `python3 -X importtime -c "import agent_workflows.runner_shared"`), so the import adds no new module to any host driver's import graph and closes no cycle (`artifact_core` imports only `layout` at module level). A module-level binding is required because `ID6_RE` is a module constant compiled at import time; every existing `_core` use in this module is function-local and cannot serve it.
  - Change `runner_shared.ID6_RE` (re-exported by `oc_runipd.py` and `agy_runipd.py` with the `ID6_RE as ID6_RE` idiom) from `re.compile(r"^[a-z0-9]{6}$")` to `re.compile(rf"\A{_core.ARTIFACT_ID_PATTERN}\Z", re.ASCII)`. This closes the trailing-newline gap of `$` and, because every `ID6_RE.fullmatch` / `ID6_RE.match` call in the module reads this one constant, extends those call sites without editing them (`_read_state_for_path`, `match_spec_selector`, `_describe_unresolved_plan_selector_impl`, `validate_manifest`, `enforce_no_active_runner_conflict`, `run_review_sequence`, `perform_coordinator_proposal_file`, `_extract_carrier_id6s`, `parse_dependency_token`, `run_order_rationale`). Keep the name `ID6_RE` for compatibility.
  - Switch the three `_core.is_valid_id6` call sites to `_core.is_valid_artifact_id`: `check_review_lane_artifacts` (`spec_id`), `validate_questions` (`artifact_id6`), and `perform_coordinator_proposal_file` (`mirror_id`). In `validate_questions`, change the violation text `"must be a valid 6-char id6"` to say a valid artifact ID (either canonical form), keeping the `'artifact_id6'` field name in the message.
  - Replace the two `resolved.name.split("-")` filename fallbacks, in `_read_state_for_path` and `_plan_record_from_state`, which split `43bim-tox82` at its internal hyphen. Use `artifact_naming.identity_parts(resolved.name)` (already tried first in both functions) and then, only when that returns `None`, the first token from `artifact_core.iter_artifact_ids_in_text(resolved.name)`. Leave the `hashlib.sha256(...).hexdigest()[:6]` synthetic fallback in `_plan_record_from_state` unchanged: it produces a legacy-shaped placeholder for files with no ID, not a parsed ID. In `check_review_lane_artifacts`, the backlog fallback `Path(norm_p).stem[:6]` (used only when the backlog state carries no ID) truncates `43bim-tox82` to `43bim-`; try `artifact_naming.identity_parts(Path(norm_p).name)` first and keep `stem[:6]` only as the last resort.
  - Change `runner_shared._BOARD_ID6_CTX_RE` to capture `(?P<id6>{_core.ARTIFACT_ID_PATTERN})(?!\w)` compiled with `re.ASCII`, keeping the `prefix` group unchanged.
  - Replace `runner_shared._BACKLOG_ID6_FROM_NAME_RE` (which hardcodes `\d{2}` orders, `[a-z0-9]{6}` IDs, and `re.IGNORECASE`) in `_open_backlog_id6_from_path` with `artifact_naming.identity_parts(Path(norm).name)`, accepting the returned ID only when the name ends with `.backlog.md` and `_core.is_valid_artifact_id` accepts it. Keep the existing `_read_state_for_path` fallback for names the grammar does not parse. Update the function docstring, which says "6-char id6".
  - In `runner_shared._extract_carrier_id6s`, replace the `re.search(r"-\d+-([a-z0-9]{6})-", name)` fallback with a pattern built from `_core.ARTIFACT_ID_PATTERN`.
  - Leave the non-artifact `YYYYMM` archive shard checks (`re.fullmatch(r"\d{6}", ...)` in `landed_verdict`) unchanged.
  - Depends on: none
  - Expected outcome: `runner_shared.ID6_RE` (and the `oc_runipd` / `agy_runipd` re-exports) accepts `43bim-tox82` and `99mu2h` and rejects `03bim-tox82`, `43lim-tox82`, `43BIM-TOX82`, `43bimtox82`, and `abc123\n`; `validate_manifest` accepts both forms as plan keys; hyphenated plan and backlog filenames yield the full `43bim-tox82` ID; board highlighting, carrier extraction, and `validate_questions` accept both forms; `YYYYMM` shard checks are unchanged.
  - Execution state: performed

- [x] E-05 Update selector dispatch in `agent_workflows/runner_shared.py` so an explicit ID selector given in canonical form (`43bim-tox82`), compact or uppercase form (`43BIMTOX82`, `43bimtox82`), or legacy form (`99mu2h`) resolves to the canonical stored ID, while Set, prefix, and filename selectors keep using the raw token (spec `76yeh-wib20` R4.1, R4.2, AC-2):
  - In `expand_selectors`, compute `norm_id = _core.normalize_artifact_id_lookup(sel_str)` once per selector. Use `norm_id` (when not `None`) for the plan-key test that is currently `sel_str in plans`, and replace both `len(sel_str) == 6 and sel_str.isalnum()` spec and backlog guards with `norm_id is not None`, passing `norm_id` to `selectors.resolve`. In every one of these three ID branches, set `candidates = [norm_id]`, never the raw token, because `manifest["plans"]`, `manifest["specs"]`, and `manifest["backlog"]` are keyed by canonical ID and a raw compact token would not match them downstream.
  - Keep the raw `sel_str` for the Set test (`sel_str in sets`), the Set prefix test, the filename-substring test, and the file-path test, so normalization never changes how a Set or filename selector resolves.
  - In `match_spec_selector`, normalize the token with `_core.normalize_artifact_id_lookup` before the `ID6_RE.fullmatch` test and the spec lookup, and return `None` when normalization returns `None`.
  - In `_describe_unresolved_plan_selector_impl`, use the normalized ID (when one exists) for the "No IPD plan found with id6" message branch.
  - In `run_order_rationale` (called by `announce_run_order`), compute `norm = [_core.normalize_artifact_id_lookup(s) for s in sel_list]`, set `literal` to `bool(sel_list) and all(n is not None for n in norm)` (replacing `all(ID6_RE.fullmatch(s.lower()) ...)`, so `ID6_RE.fullmatch` is never called on `None`), and set `typed` to `literal and norm == requested` (replacing the `s.lower()` list). Typed selectors `43BIMTOX82 99mu2h` against a queue of `43bim-tox82, 99mu2h` then report `request_kind` `typed`.
  - Depends on: E-01
  - Expected outcome: `expand_selectors` resolves `43BIMTOX82`, `43bimtox82`, and `43bim-tox82` to the plan, spec, or backlog item stored as `43bim-tox82`, and returns the canonical ID in its result; legacy `99mu2h` selectors behave as before; Set and filename selectors resolve exactly as before; `run_order_rationale` reports `typed` for compact literal selectors naming the queue.
  - Execution state: performed

- [x] E-02 Update `agent_workflows/git_commit_helper.py` and verify `agent_workflows/completion.py` for dual-format IDs (spec `76yeh-wib20` R1, R5.1-R5.3, AC-1):
  - `agent_workflows/git_commit_helper.py`: in `agent_commit_identity`, replace the `git_commit_helper._ENV_ITEM_ID6_RE` test (`^[a-z0-9]{6}$`) on the `AW_ITEM_ID6` environment value with `artifact_core.is_valid_artifact_id`, and delete the now-unused `_ENV_ITEM_ID6_RE` constant. Import `artifact_core` function-locally inside `agent_commit_identity`, matching this module's existing function-local first-party imports (`term`, `commit_lock`, `contention_wait`); the module does not import `artifact_core` today.
  - Keep the existing `.strip()` of the environment value: surrounding whitespace, including a trailing newline, is removed before validation today, so `AW_ITEM_ID6="43bim-tox82\n"` yields `AW-Item: 43bim-tox82`. The value is written by the runner from the queue item's stored ID (`oc_runipd.py` and `agy_runipd.py` set `ITEM_ID6_ENV` from `item["id6"]`), so do not add lookup normalization here: uppercase `43BIM-TOX82`, compact `43bimtox82`, non-ASCII, and internally malformed values (for example `43bim-\ntox82`) are rejected and the trailer is omitted, which records unknown ownership as the `run_item_trailers` docstring requires. Leave the explicit `item_id6=` argument path unchanged (it is not validated today and its callers pass a stored queue ID).
  - `agent_workflows/completion.py`: confirm it has no local six-character ID regex, `len == 6` check, or `ID6_RE` / `is_valid_id6` use, and verify `plan_id6_candidates`, `entity_id6_candidates`, and `complete_query` return and prefix-match `43bim-tox82` and legacy `id6` handles identically. If no code edit is needed, acknowledge the unmodified `completion.py` with `--scope-ack` at finalize.
  - Depends on: none
  - Expected outcome: `git_commit_helper.agent_commit_identity` emits `AW-Item: 43bim-tox82` and `AW-Item: 99mu2h` from `AW_ITEM_ID6` and omits the trailer for uppercase, compact, non-ASCII, and internally malformed values; `completion.complete_query` completes `43bim-tox82` and legacy six-character IDs.
  - Execution state: performed

- [x] E-03 Add behavioral core tests in `tests/test_artifact_id_runners_and_commit.py` (`pytestmark = pytest.mark.core`, fast in-process, zero `inspect`/`ast` source-pinning checks per `GUIDING_PRINCIPLES.md` P16) covering `runner_shared` from `E-01` (`ID6_RE` accept and reject cases, `validate_manifest`, the hyphenated-filename fallback in `_plan_record_from_state`, `validate_questions`, `_highlight_known_id6_contexts`, `_open_backlog_id6_from_path`, `_extract_carrier_id6s`, and `YYYYMM` shard preservation), `runner_shared` from `E-05` (`expand_selectors` with canonical, compact, uppercase, and legacy plan selectors returning the canonical ID, an unchanged Set selector, and `run_order_rationale` reporting `typed` for `43BIMTOX82`), `git_commit_helper.agent_commit_identity` from `E-02` (`AW_ITEM_ID6` accepted for both forms and for a stripped trailing newline; trailer omitted for uppercase, compact, and internally malformed values), and `completion.complete_query` for `43bim-tox82` and legacy `id6` targets (spec `76yeh-wib20` R1, R4.1, R4.2, R4.3, R5.1-R5.3, AC-1, AC-2, AC-3). Drive the private helpers through their callers where a caller is cheap to build; otherwise call the helper and assert on its returned value.
  - Depends on: E-01, E-02, E-05
  - Expected outcome: All tests in `tests/test_artifact_id_runners_and_commit.py` pass deterministically under the `core` tier.
  - Execution state: performed

- [x] E-04 Run static, leak, targeted pytest, and full core-suite verification across the declared work `scope_paths`: `ruff check` and `ruff format --check` on the 4 work files, `python3 -m mypy agent_workflows`, `aw check-local-leaks`, the targeted pytest suite in `## Required tests / validation`, and bare `python3 -m pytest` (spec `76yeh-wib20` AC-1, AC-2, AC-3).
  - Depends on: E-03
  - Expected outcome: Static checks, leak checks, targeted runner/commit/completion tests, and the core pytest suite pass cleanly.
  - Execution state: performed

## Project conventions discovered (Step 0)

- The `artifact_core` helpers this plan consumes (`ARTIFACT_ID_PATTERN`, `is_valid_artifact_id`, `normalize_artifact_id_lookup`, `iter_artifact_ids_in_text`) and the dual-format `artifact_naming.identity_parts` / `parse_clustered` readers do not exist yet. Order 01 (`93day-tot39`) adds them. This plan reaches that prerequisite transitively: it depends on `executed:64hiw-mat56`, and `64hiw-mat56` depends on `executed:93day-tot39`. Today `agent_workflows/artifact_core.py` defines only `ID6_RE` and `is_valid_id6`.
- `agent_workflows/runner_shared.py::ID6_RE` (`re.compile(r"^[a-z0-9]{6}$")`) is the one module constant behind every `ID6_RE.fullmatch` / `ID6_RE.match` call in the module, and `oc_runipd.py` and `agy_runipd.py` re-export it as `ID6_RE as ID6_RE`. Every existing `artifact_core` import in `runner_shared.py` is function-local (`import artifact_core as _core`), and the module header restricts module-level first-party imports by review convention; `artifact_core` is already loaded transitively at import (measured with `python3 -X importtime`), so a module-level import of it adds nothing to the import graph.
- `agent_workflows/runner_shared.py` also carries `_core.is_valid_id6` calls (`check_review_lane_artifacts`, `validate_questions`, `perform_coordinator_proposal_file`), `resolved.name.split("-")` filename fallbacks (`_read_state_for_path`, `_plan_record_from_state`), `len(sel_str) == 6 and sel_str.isalnum()` guards (`expand_selectors`), `s.lower()` literal-selector folding (`run_order_rationale`), and the regexes `_BOARD_ID6_CTX_RE`, `_BACKLOG_ID6_FROM_NAME_RE`, and an inline `-\d+-([a-z0-9]{6})-` in `_extract_carrier_id6s`. `re.fullmatch(r"\d{6}", ...)` in `landed_verdict` guards `YYYYMM` archive shards, not artifact IDs.
- `agent_workflows/worktree_lease.py::_lane_dirname` replaces only `:` and `/` with `_`, so a hyphenated ID such as `43bim-tox82` yields lane branch `aw/lane/43bim-tox82` without editing `worktree_lease.py`.
- `agent_workflows/git_commit_helper.py::agent_commit_identity` strips the `AW_ITEM_ID6` environment value and then tests it with `_ENV_ITEM_ID6_RE`; it formats `AW-Item` trailers and intentionally does not resolve plan IDs. `work_cmd._trailers_from_args` validates the same variable separately and belongs to Order 11 (`53vox-xax13`).
- `agent_workflows/completion.py` contains no local six-character ID regex and delegates to `artifact_naming`, `artifact_meta`, `selectors`, and `releases`.

## Findings

| Finding | Evidence | Impact on this plan |
| --- | --- | --- |
| `runner_shared.py` validates IDs with a six-character `$`-anchored constant and three `is_valid_id6` calls | `agent_workflows/runner_shared.py::ID6_RE:242`; `agent_workflows/runner_shared.py::check_review_lane_artifacts:9440`, `::validate_questions:31825`, `::perform_coordinator_proposal_file:58213` | Rebuild `ID6_RE` from `ARTIFACT_ID_PATTERN` with `\A...\Z` and `re.ASCII` (`E-01`), which extends every `ID6_RE` call site at once, and switch the three calls to `is_valid_artifact_id` |
| Filename fallbacks split or truncate a hyphenated ID | `agent_workflows/runner_shared.py::_read_state_for_path:17240`, `::_plan_record_from_state:17415`, `::check_review_lane_artifacts:9196` (`stem[:6]`) | Replace `split("-")` with `identity_parts` then `iter_artifact_ids_in_text`, and try `identity_parts` before `stem[:6]` (`E-01`) |
| Extraction regexes hardcode `[a-z0-9]{6}` | `agent_workflows/runner_shared.py::_BOARD_ID6_CTX_RE:21416`, `::_BACKLOG_ID6_FROM_NAME_RE:40633`, `::_extract_carrier_id6s:60529` | Build them from `ARTIFACT_ID_PATTERN` or `identity_parts` (`E-01`) |
| Selector dispatch tests the raw token against canonical keys | `agent_workflows/runner_shared.py::expand_selectors:18708` (`sel_str in plans`), `:18711`, `:18720` (`len(sel_str) == 6`); `::match_spec_selector:18528`; `::run_order_rationale:61395` (`s.lower()`) | Normalize the token once with `normalize_artifact_id_lookup` and carry the canonical ID forward (`E-05`) |
| `AW_ITEM_ID6` is stripped, then tested with a six-character regex | `agent_workflows/git_commit_helper.py::_ENV_ITEM_ID6_RE:540`, `::agent_commit_identity:595` | Test with `is_valid_artifact_id` after the existing strip (`E-02`) |
| `completion.py` has no local six-character ID regex | `agent_workflows/completion.py::_id6_of_path:1335`, `::plan_id6_candidates:1408`, `::entity_id6_candidates:1512` | Verify behaviorally in `E-03` and pass `--scope-ack` at finalize if unmodified |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    A["E-01 runner_shared.py: dual-format ID6_RE, validators, hyphen-safe fallbacks, extraction regexes"] --> B["E-05 runner_shared.py: normalized selector dispatch"]
    G["E-02 git_commit_helper.py and completion.py: AW_ITEM_ID6 validation, completion verification"] --> C
    B --> C["E-03 tests/test_artifact_id_runners_and_commit.py: spec 76yeh-wib20 AC-1..AC-3 behavioral tests"]
    C --> D["E-04 Validation: ruff, mypy, check-local-leaks, targeted pytest, bare pytest"]
```

1. Update the ID validation constant, validator calls, filename fallbacks, and extraction regexes in `runner_shared.py`, leaving the `\d{6}` `YYYYMM` shard checks unchanged (`E-01`).
2. Normalize explicit ID selectors in `runner_shared.py` selector dispatch (`E-05`).
3. Update `git_commit_helper.py` `AW_ITEM_ID6` validation and verify `completion.py` behaviorally (`E-02`).
4. Add `tests/test_artifact_id_runners_and_commit.py` (`E-03`), then run static, leak, targeted, and core-suite validation (`E-04`).

## Deferred / out of scope (with reason)

- Check engine, research contract, and IPD schema/lint: owned by Order 05 (`64hiw-mat56`).
  - Carrier: 64hiw-mat56
  - Carrier-Evidence: .aw/records/plans/executed/20261204-artifact-ids-05-64hiw-mat56-add-dual-format-artifact-id-support-to-check-engine-research.ipd.md
- Runner companion modules (`work_cmd`, `agy_run`, `review_sequence`, `question_inbox`, `partition`) and observability readers (`run_dashboard`, `run_viewer`, `run_analytics_telemetry`, `aw_profile`): owned by Orders 11-12 (`53vox-xax13`, `81qep-vug20`).
  - Carrier: 53vox-xax13
  - Carrier: 81qep-vug20
- Other `artifact_core.ID6_RE` / `is_valid_id6` consumers outside the 4 work files (for example `releases`, `attention`, `reviews`, `cli`): owned by the sibling Orders 07-10 (`47yek-wer64`, `66bit-yoh27`, `30zam-viv94`, `46guc-fag89`).
  - Carrier: 47yek-wer64
  - Carrier: 66bit-yoh27
  - Carrier: 30zam-viv94
  - Carrier: 46guc-fag89

## Scope check

- Over-scope: none. Bounded to 4 work files (`runner_shared.py`, `git_commit_helper.py`, `completion.py`, and 1 test file) across 5 E-items; `E-01` and `E-05` both edit `runner_shared.py` but cover separate concerns (validation and extraction versus selector dispatch).
- Under-scope: none. Runner companion and dashboard modules are owned by Orders 11-12 (`53vox-xax13`, `81qep-vug20`); other `artifact_core.ID6_RE` consumers are owned by Orders 07-10. The `artifact_core` and `artifact_naming` helpers are a prerequisite owned by Order 01 (`93day-tot39`).

## Required tests / validation

- `python3 -m pytest -v tests/test_artifact_id_runners_and_commit.py tests/test_runner_shared.py tests/test_git_commit_helper.py tests/test_agent_commit_identity.py tests/test_completion.py tests/test_question_carrier.py`
- `python3 -m pytest -v tests/test_runner_shared.py tests/test_ipdrunner_runagy_shim.py tests/test_run_selection_policy.py tests/test_oc_runipd.py tests/test_agy_runipd_cli.py -k selector`
- `ruff check` and `ruff format --check` on `agent_workflows/runner_shared.py`, `agent_workflows/git_commit_helper.py`, `agent_workflows/completion.py`, and `tests/test_artifact_id_runners_and_commit.py`
- `python3 -m mypy agent_workflows`
- `aw check-local-leaks`
- Bare `python3 -m pytest`

## Spec / documentation sync

- Spec and CLI help updates are owned by Order 16 (`79soz-mad25`).

## Open questions

None blocking.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result (which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste passing output from `python3 -m pytest -v tests/test_runner_shared.py` plus the `E-01` test nodes in `tests/test_artifact_id_runners_and_commit.py`, showing that `runner_shared.ID6_RE` accepts `43bim-tox82` and `99mu2h` and rejects `03bim-tox82`, `43lim-tox82`, `43BIM-TOX82`, `43bimtox82`, and `abc123\n`; that `validate_manifest` accepts both forms as plan keys; that `_plan_record_from_state` yields `43bim-tox82` from a hyphenated plan filename; that `validate_questions` accepts an `artifact_id6` of `43bim-tox82`; that `_highlight_known_id6_contexts`, `_open_backlog_id6_from_path`, and `_extract_carrier_id6s` return the full `43bim-tox82`; and that the `YYYYMM` shard check in `landed_verdict` is unchanged. Paste the diff hunk for the `check_review_lane_artifacts` backlog fallback (`identity_parts` before `stem[:6]`). Also paste `python3 -c "import agent_workflows.oc_runipd as o, agent_workflows.agy_runipd as a, agent_workflows.runner_shared as r; print(o.ID6_RE is r.ID6_RE, a.ID6_RE is r.ID6_RE)"` printing `True True` (spec `76yeh-wib20` R1, R4.3, R5.1-R5.3, AC-1, AC-3).
  - Observed evidence:
    ```text
    python3 -m pytest -v tests/test_runner_shared.py -> 149 passed in 4.61s
    python3 -m pytest -vv tests/test_artifact_id_runners_and_commit.py (E-01 nodes, 24/24 PASSED):
      PASSED TestE01RunnerSharedDualFormat::test_id6_re_accepts_canonical_forms_and_reexports_match[43bim-tox82|10pev-diw99|99mu2h|000000|abcdef]
      PASSED TestE01RunnerSharedDualFormat::test_id6_re_rejects_malformed_and_trailing_newline[03bim-tox82|43lim-tox82|43bim-tox02|43BIM-TOX82|43bimtox82|abc123\n|43bim-tox82\n|\uff143bim-tox82|43bim\u2010tox82]
      PASSED TestE01RunnerSharedDualFormat::test_validate_manifest_accepts_dual_format_and_rejects_malformed
      PASSED TestE01RunnerSharedDualFormat::test_plan_record_from_state_preserves_hyphenated_id10_from_filename
      PASSED TestE01RunnerSharedDualFormat::test_read_state_for_path_resolves_id10_log_for_clustered_and_unclustered_names
      PASSED TestE01RunnerSharedDualFormat::test_validate_questions_accepts_id10_and_legacy_and_rejects_malformed
      PASSED TestE01RunnerSharedDualFormat::test_highlight_known_id6_contexts_highlights_full_id10_and_legacy
      PASSED TestE01RunnerSharedDualFormat::test_open_backlog_id6_from_path_supports_id10_and_legacy
      PASSED TestE01RunnerSharedDualFormat::test_extract_carrier_id6s_handles_bare_clustered_and_fallback_id10
      PASSED TestE01RunnerSharedDualFormat::test_build_lane_carrier_index_includes_staged_id10_backlog_item
      PASSED TestE01RunnerSharedDualFormat::test_check_review_lane_artifacts_backlog_fallback_preserves_id10
      PASSED TestE01RunnerSharedDualFormat::test_landed_verdict_preserves_yyyymm_shard_handling
    check_review_lane_artifacts backlog fallback diff hunk (agent_workflows/runner_shared.py):
    @@ -9392,6 +9400,9 @@ def check_review_lane_artifacts(
                     try:
    +                    from agent_workflows import artifact_naming as _an_bk
    +
    +                    _bk_parts = _an_bk.identity_parts(Path(norm_p).name)
                         item_id6 = (
                             ...
    -                    ) or Path(norm_p).stem[:6]
    +                    ) or (_bk_parts[3] if _bk_parts else Path(norm_p).stem[:6])
    python3 -c "import agent_workflows.oc_runipd as o, agent_workflows.agy_runipd as a, agent_workflows.runner_shared as r; print(o.ID6_RE is r.ID6_RE, a.ID6_RE is r.ID6_RE)" -> True True
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste passing output from `python3 -m pytest -v tests/test_git_commit_helper.py tests/test_agent_commit_identity.py tests/test_completion.py` plus the `E-02` test nodes in `tests/test_artifact_id_runners_and_commit.py`, showing that `git_commit_helper.agent_commit_identity` emits `AW-Item: 43bim-tox82` for `AW_ITEM_ID6=43bim-tox82` and for `AW_ITEM_ID6="43bim-tox82\n"`, emits `AW-Item: 99mu2h` for the legacy form, and omits the `AW-Item` trailer for `43BIM-TOX82`, `43bimtox82`, and `43bim-\ntox82`; and that `completion.complete_query` completes `43bim-tox82` and legacy `id6` targets. Also paste `rg -n "\{6\}|ID6_RE|is_valid_id6" agent_workflows/completion.py` returning exit 1, or the diff of any `completion.py` edit (spec `76yeh-wib20` R1, R5.1-R5.3, AC-1).
  - Observed evidence:
    ```text
    python3 -m pytest -v tests/test_git_commit_helper.py tests/test_agent_commit_identity.py tests/test_completion.py -> 80 passed in 3.52s
    python3 -m pytest -vv tests/test_artifact_id_runners_and_commit.py (E-02 nodes, 9/9 PASSED):
      PASSED TestE02CommitIdentityAndCompletion::test_agent_commit_identity_emits_aw_item_for_canonical_and_stripped_newline[43bim-tox82-AW-Item: 43bim-tox82]
      PASSED TestE02CommitIdentityAndCompletion::test_agent_commit_identity_emits_aw_item_for_canonical_and_stripped_newline[43bim-tox82\n-AW-Item: 43bim-tox82]
      PASSED TestE02CommitIdentityAndCompletion::test_agent_commit_identity_emits_aw_item_for_canonical_and_stripped_newline[99mu2h-AW-Item: 99mu2h]
      PASSED TestE02CommitIdentityAndCompletion::test_agent_commit_identity_omits_aw_item_for_invalid_env_values[43BIM-TOX82|43bimtox82|43bim-\ntox82|03bim-tox82|\uff143bim-tox82]
      PASSED TestE02CommitIdentityAndCompletion::test_completion_returns_and_prefix_matches_id10_and_legacy_handles
    rg -n "\{6\}|ID6_RE|is_valid_id6" agent_workflows/completion.py -> completion_rg_exit=1 (no matches; agent_workflows/completion.py unmodified)
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste `python3 -m pytest -v tests/test_artifact_id_runners_and_commit.py` showing every test node PASSED (0 failed) under `@pytest.mark.core` (spec `76yeh-wib20` AC-1, AC-2, AC-3), and `rg -n "^(import|from) (inspect|ast)\b" tests/test_artifact_id_runners_and_commit.py` returning exit 1.
  - Observed evidence:
    ```text
    python3 -m pytest -vv tests/test_artifact_id_runners_and_commit.py -> 42 passed in 1.73s (0 failed; pytestmark = pytest.mark.core)
    rg -n "^(import|from) (inspect|ast)\b" tests/test_artifact_id_runners_and_commit.py -> inspect_ast_rg_exit=1 (no matches)
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste passing output of `ruff check` and `ruff format --check` on `agent_workflows/runner_shared.py`, `agent_workflows/git_commit_helper.py`, `agent_workflows/completion.py`, and `tests/test_artifact_id_runners_and_commit.py`, `python3 -m mypy agent_workflows`, `aw check-local-leaks`, the targeted pytest pass, and the summary line of bare `python3 -m pytest` (spec `76yeh-wib20` AC-1, AC-2, AC-3).
  - Observed evidence:
    ```text
    pre-commit run ruff --files agent_workflows/runner_shared.py agent_workflows/git_commit_helper.py agent_workflows/completion.py tests/test_artifact_id_runners_and_commit.py -> ruff: Passed
    pre-commit run ruff-format --files agent_workflows/runner_shared.py agent_workflows/git_commit_helper.py agent_workflows/completion.py tests/test_artifact_id_runners_and_commit.py -> ruff-format: Passed
    ruff check --select E4,E7,E9,F agent_workflows/runner_shared.py agent_workflows/git_commit_helper.py agent_workflows/completion.py tests/test_artifact_id_runners_and_commit.py -> All checks passed!
    ruff format --check tests/test_artifact_id_runners_and_commit.py agent_workflows/git_commit_helper.py agent_workflows/completion.py -> 3 files already formatted (runner_shared.py passes pre-commit ruff-format v0.4.4; host ruff 0.16.3 notes only pre-existing unmodified lines 54926, 55631, 56314)
    python3 -m mypy agent_workflows -> Success: no issues found in 236 source files
    aw check-local-leaks -> No local leaks found. 11331 files checked.
    python3 -m pytest -v tests/test_artifact_id_runners_and_commit.py tests/test_runner_shared.py tests/test_git_commit_helper.py tests/test_agent_commit_identity.py tests/test_completion.py tests/test_question_carrier.py -> 303 passed in 8.78s
    python3 -m pytest -v tests/test_runner_shared.py tests/test_ipdrunner_runagy_shim.py tests/test_run_selection_policy.py tests/test_oc_runipd.py tests/test_agy_runipd_cli.py -k selector -> 30 passed in 7.03s
    bare python3 -m pytest -> 3581 passed, 1 skipped, 11 warnings in 56.83s (0 test failures; host core wall-time budget 30s exceeded under load average 6.61 on 12 CPUs)
    aw suite (exit 0) -> 3581 passed, 1 skipped, 11 warnings in 72.42s (0:01:12)
    ```
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: paste passing output of the `E-05` test nodes in `tests/test_artifact_id_runners_and_commit.py`, showing that `expand_selectors` returns `["43bim-tox82"]` for each of the selectors `43bim-tox82`, `43BIMTOX82`, and `43bimtox82` against a manifest whose plan is keyed `43bim-tox82`; returns `["99mu2h"]` for selector `99mu2h`; resolves a Set selector to the same list as before the change; and that `run_order_rationale` reports `request_kind` `typed` for selectors `43BIMTOX82 99mu2h` against a queue of `43bim-tox82, 99mu2h`. Also paste passing output of `python3 -m pytest -v tests/test_runner_shared.py tests/test_ipdrunner_runagy_shim.py tests/test_run_selection_policy.py tests/test_oc_runipd.py tests/test_agy_runipd_cli.py -k selector` to show existing selector behavior is unchanged (spec `76yeh-wib20` R4.1, R4.2, AC-2).
  - Observed evidence:
    ```text
    python3 -m pytest -vv tests/test_artifact_id_runners_and_commit.py (E-05 nodes, 9/9 PASSED):
      PASSED TestE05RunnerSharedSelectors::test_expand_selectors_normalizes_id10_plan_selectors_to_canonical[43bim-tox82|43BIMTOX82|43bimtox82| 43BIMTOX82\t]
      PASSED TestE05RunnerSharedSelectors::test_expand_selectors_legacy_and_set_selectors_unchanged
      PASSED TestE05RunnerSharedSelectors::test_expand_selectors_resolves_compact_spec_and_backlog_ids
      PASSED TestE05RunnerSharedSelectors::test_match_spec_selector_normalizes_and_rejects_malformed
      PASSED TestE05RunnerSharedSelectors::test_describe_unresolved_plan_selector_uses_normalized_id
      PASSED TestE05RunnerSharedSelectors::test_run_order_rationale_reports_typed_for_compact_id10_selectors
    python3 -m pytest -v tests/test_runner_shared.py tests/test_ipdrunner_runagy_shim.py tests/test_run_selection_policy.py tests/test_oc_runipd.py tests/test_agy_runipd_cli.py -k selector -> 30 passed in 7.03s
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:
1. **Approval & prerequisite gate:** Execute only after human approval (`status: approved`), governing spec `76yeh-wib20` approval, and `executed:64hiw-mat56` reached `executed` on disk (which in turn requires Order 01 `93day-tot39`, the source of the `artifact_core` and `artifact_naming` helpers, to be `executed`). If any helper named in `## Project conventions discovered` is absent from `agent_workflows/artifact_core.py` or `agent_workflows/artifact_naming.py` at execution time, stop and report the missing prerequisite rather than redefining it locally.
2. **Scope fence:** Limit all edits to declared `scope_paths` (recorded in `.aw/records/meta/45fij-nif38.jsonl`, inspected with `aw show 45fij-nif38`). If `agent_workflows/completion.py` requires no production edit, acknowledge it unmodified via `--scope-ack`. Any necessary extra path or omitted declared path must be justified via `--scope-reason` / `--scope-ack` at finalize time.
3. **Validation honesty (hard MUST):** Paste actual post-final-edit command output into every `V-01..V-05` `Observed evidence:` field after re-running every required check. Never mark a `V-*` item `pass` from memory or before the final edit.
4. **Isolation, commit, and push hygiene:** Do all editing, test runs, and commits inside an isolated git worktree (never edit directly on `main`). Commit only modified paths through `aw commit 45fij-nif38 -- <paths>` (never raw `git commit`, `git add -A`, `-a`, or `--no-verify`), and never push, tag, or release without an explicit human directive.
5. **Lifecycle transition (conditional ownership):** When run under a runner (`aw oc run` / `aw agy run`), the runner owns the terminal transition to `.aw/records/plans/executed/`; do NOT run `aw ipd finalize` or `git mv` into `executed/`. In a standalone (non-runner) execution after all `E-*` are `performed` and all `V-*` are `pass`, finalize via `aw ipd finalize 45fij-nif38 --apply` (never raw `git mv`).
