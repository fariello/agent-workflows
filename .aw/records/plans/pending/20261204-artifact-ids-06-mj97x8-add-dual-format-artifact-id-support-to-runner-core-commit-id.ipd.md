---
id: mj97x8
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/mj97x8.jsonl; use `aw show mj97x8`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add dual-format artifact ID support to runner core, commit identity, and completion

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

Runner orchestration (`runner_shared.py`, re-exported by `oc_runipd.py` and `agy_runipd.py`) and commit identity trailer validation (`git_commit_helper.py`) currently contain six-character base36 (`[a-z0-9]{6}`) regexes, trailing-newline `$` anchors, hyphen-splitting filename fallbacks, and `len == 6` selector guards that reject the current `MNCuVCu-CuVCuMN` artifact ID format (where `M` is an ASCII digit in `1-9`, `N` is an ASCII digit in `0-9`, `Cu` is a lowercase ASCII consonant excluding `l` (`bcdfghjkmnpqrstvwxyz`), and `V` is a lowercase ASCII vowel (`aeiou`), for example `43bim-tox82`, spec `2aqq1c` R1).

## Scope

Update `agent_workflows/runner_shared.py` and `agent_workflows/git_commit_helper.py` to accept both canonical artifact ID forms via `artifact_core` helpers, verify `agent_workflows/completion.py` behaviorally (it has zero local six-character regexes and inherits dual-format completion from `artifact_naming`, `artifact_meta`, and `selectors`), and add behavioral core tests in `tests/test_artifact_id_runners_and_commit.py` (4 work files). Replaces the second half of superseded `cjq541`. EXCLUDES check/lint modules (`a7amz0`), runner companion and dashboard modules (`rgh871`, `2rijnq`), allocator/mnemonic rules (`ffuujj`..`s2hrcv`), and opt-in migration/docs sync (`lgh4yc`).

## Goal

Ensure runner manifest/queue/selector/log/carrier handling, `AW_ITEM_ID6` commit trailers, and shell tab completion handle both `MNCuVCu-CuVCuMN` (`43bim-tox82`, including compact `43BIMTOX82` lookups) and legacy six-character (`[0-9a-z]{6}`) artifact IDs cleanly while rejecting malformed or newline-bearing tokens (spec `2aqq1c` R1, R4.1, R4.3, R5.1-R5.3, AC-1, AC-2, AC-3).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Dual-format runner core, commit identity, and completion verification

- [ ] E-01 Update `agent_workflows/runner_shared.py` so manifest/queue handling, selector dispatch, lane/receipt/log lookups, and carrier/board extraction accept both canonical ID forms without breaking six-character compatibility keys such as `target_id6` (spec `2aqq1c` R1, R4.1, R4.3, R5.1-R5.3, AC-1, AC-2, AC-3):
  - Update `ID6_RE` (re-exported by `oc_runipd.py` and `agy_runipd.py`) from `^[a-z0-9]{6}$` to `re.compile(rf"\A{_core.ARTIFACT_ID_PATTERN}\Z", re.ASCII)` (closing the trailing-newline `$` gap).
  - Switch `_core.is_valid_id6` call sites (`9440`, `31825`, `58213`) to `_core.is_valid_artifact_id`.
  - Replace `resolved.name.split("-")` filename fallbacks in metadata/plan loading (which split `43bim-tox82` across its internal hyphen) with `artifact_core.iter_artifact_ids_in_text` / `artifact_naming.parse_clustered_prefix`.
  - Replace hardcoded `len(sel_str) == 6 and sel_str.isalnum()` spec/backlog selector guards with `artifact_core.normalize_artifact_id_lookup(sel_str)` (also normalizing explicit literal selectors in `match_spec_selector` and `announce_run_order` so `43BIMTOX82` resolves to `43bim-tox82`).
  - Update `_BOARD_ID6_CTX_RE` (`ARTIFACT_ID_PATTERN` + `(?!\w)` + `re.ASCII`), `_BACKLOG_ID6_FROM_NAME_RE` (`\d{2,3}` + case-sensitive ID validation via `is_valid_artifact_id`), and `_extract_carrier_ids` (`ARTIFACT_ID_PATTERN`). Leave non-artifact `YYYYMM` 6-digit archive shard checks (`\d{6}`) untouched.
  - Depends on: none
  - Expected outcome: `runner_shared` (and re-exports in `oc_runipd`/`agy_runipd`) validates manifests, resolves canonical and compact `43BIMTOX82` selectors, parses hyphenated plan filenames, and extracts board/backlog/carrier IDs across both formats while rejecting malformed or newline-bearing tokens.
  - Execution state: pending

- [ ] E-02 Update `agent_workflows/git_commit_helper.py` and verify `agent_workflows/completion.py` for dual-format IDs (spec `2aqq1c` R1, R4.1, R5.1-R5.3, AC-1, AC-2):
  - `agent_workflows/git_commit_helper.py`: replace `_ENV_ITEM_ID6_RE` (`^[a-z0-9]{6}$`) in `agent_commit_identity` with `artifact_core.is_valid_artifact_id` so `AW_ITEM_ID6=43bim-tox82` emits `AW-Item: 43bim-tox82` while invalid, uppercase, non-ASCII, and newline-bearing env values are rejected (preserving `git_commit_helper`'s documented boundary of validating env/trailer format without resolving plan paths).
  - `agent_workflows/completion.py`: confirm zero local six-character regexes exist and verify `plan_id6_candidates`, `entity_id6_candidates`, and `complete_query` return and prefix-match `43bim-tox82` and legacy `id6` handles identically (acknowledge unmodified `completion.py` with `--scope-ack` at finalize if no code edit is needed).
  - Depends on: E-01
  - Expected outcome: `git_commit_helper.agent_commit_identity` and `completion.complete_query` handle `43bim-tox82` and legacy six-character IDs cleanly while rejecting malformed or newline-bearing env values.
  - Execution state: pending

- [ ] E-03 Add behavioral core tests in `tests/test_artifact_id_runners_and_commit.py` (`pytestmark = pytest.mark.core`, fast in-process, zero `inspect`/`ast` source-pinning checks per `GUIDING_PRINCIPLES.md` P16) covering `runner_shared` (`ID6_RE`, `validate_manifest`, hyphenated-filename fallback, canonical and compact `43BIMTOX82` selector dispatch, `_BOARD_ID6_CTX_RE`, `_BACKLOG_ID6_FROM_NAME_RE`, `_extract_carrier_ids`, `announce_run_order`, and `YYYYMM` shard preservation), `git_commit_helper.agent_commit_identity` (`AW_ITEM_ID6` accept/reject including trailing newline), and `completion.complete_query` for `43bim-tox82` and legacy `id6` targets (spec `2aqq1c` R1, R4.1, R4.3, R5.1-R5.3, AC-1, AC-2, AC-3).
  - Depends on: E-02
  - Expected outcome: All tests in `tests/test_artifact_id_runners_and_commit.py` pass deterministically under the `core` tier.
  - Execution state: pending

- [ ] E-04 Run static, leak, targeted pytest, and full core-suite verification across the declared work `scope_paths`: `ruff check` and `ruff format --check` on the 4 work files, `python3 -m mypy agent_workflows`, `aw check-local-leaks`, the targeted pytest suite in `## Required tests / validation`, and bare `python3 -m pytest` (spec `2aqq1c` AC-1, AC-2, AC-3).
  - Depends on: E-03
  - Expected outcome: Static checks, leak checks, targeted runner/commit/completion tests, and the core pytest suite pass cleanly.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/runner_shared.py` defines `ID6_RE` (re-exported by `oc_runipd.py` and `agy_runipd.py`), hyphen-splitting fallbacks (`resolved.name.split("-")`), `len(sel_str) == 6` guards, `_BOARD_ID6_CTX_RE`, `_BACKLOG_ID6_FROM_NAME_RE`, and `_extract_carrier_ids`, while `re.fullmatch(r"\d{6}", ...)` guards `YYYYMM` archive shards (not artifact IDs).
- `agent_workflows/worktree_lease.py::_lane_dirname` replaces only `:` and `/` with `_`, so hyphenated IDs like `43bim-tox82` preserve `aw/lane/43bim-tox82` without editing `worktree_lease.py`.
- `agent_workflows/git_commit_helper.py` validates `AW_ITEM_ID6` env values via `_ENV_ITEM_ID6_RE` and formats `AW-Item` trailers; it intentionally does not resolve plan IDs.
- `agent_workflows/completion.py` contains zero local six-character regexes and delegates to `artifact_naming`, `artifact_meta`, `selectors`, and `releases`.

## Findings

| Finding | Evidence | Impact on this plan |
| --- | --- | --- |
| `runner_shared.py` and `git_commit_helper.py` have `$` newline traps, `split("-")` fallbacks, and `len == 6` guards | `runner_shared.ID6_RE`, `17240`/`17415`, `18711`/`18720`, `21416`, `40633`, `60529`; `git_commit_helper._ENV_ITEM_ID6_RE` | Switch to `artifact_core` dual-format helpers with `\A...\Z` and `re.ASCII`, protecting `\d{6}` archive shard checks |
| `completion.py` has zero local six-character regexes | `agent_workflows/completion.py::_id6_of_path`, `plan_id6_candidates`, `entity_id6_candidates` | Verify behaviorally in `E-03` and pass `--scope-ack` at finalize if unmodified |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    A["runner_shared.py: dual-format ID6_RE, hyphen-safe fallbacks, selector guards, regexes"] --> B["git_commit_helper.py & completion.py: AW_ITEM_ID6 validation and completion verification"]
    B --> C["tests/test_artifact_id_runners_and_commit.py: spec 2aqq1c AC-1..AC-3 behavioral tests"]
    C --> D["Validation: ruff, mypy, check-local-leaks, targeted pytest, bare pytest"]
```

1. Update `runner_shared.py` (`ID6_RE`, hyphen-safe filename fallbacks, `len == 6` selector guards, board/backlog/carrier regexes) while leaving `\d{6}` `YYYYMM` shard checks untouched.
2. Update `git_commit_helper.py` (`_ENV_ITEM_ID6_RE`) and verify `completion.py` behaviorally.
3. Add `tests/test_artifact_id_runners_and_commit.py` and run static, leak, targeted, and core-suite validation.

## Deferred / out of scope (with reason)

- Check engine, research contract, and IPD schema/lint: owned by Order 05 (`a7amz0`).
  - Carrier: a7amz0
- Runner companion modules (`work_cmd`, `agy_run`, `review_sequence`, `question_inbox`, `partition`) and observability readers (`run_dashboard`, `run_viewer`, `run_analytics_telemetry`, `aw_profile`): owned by Orders 11-12 (`rgh871`, `2rijnq`).
  - Carrier: rgh871

## Scope check

- Over-scope: none. Bounded to 4 work files (`runner_shared.py`, `git_commit_helper.py`, `completion.py`, and 1 test file).
- Under-scope: none. Runner companion and dashboard modules are owned by Orders 11-12 (`rgh871`, `2rijnq`).

## Required tests / validation

- `python3 -m pytest -v tests/test_artifact_id_runners_and_commit.py tests/test_runner_shared.py tests/test_git_commit_helper.py tests/test_agent_commit_identity.py tests/test_completion.py`
- `ruff check` and `ruff format --check` on `agent_workflows/runner_shared.py`, `agent_workflows/git_commit_helper.py`, `agent_workflows/completion.py`, and `tests/test_artifact_id_runners_and_commit.py`
- `python3 -m mypy agent_workflows`
- `aw check-local-leaks`
- Bare `python3 -m pytest`

## Spec / documentation sync

- Spec and CLI help updates are owned by Order 16 (`lgh4yc`).

## Open questions

None blocking.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result (which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste passing output from `python3 -m pytest -v tests/test_runner_shared.py` plus test nodes in `tests/test_artifact_id_runners_and_commit.py` proving `runner_shared` (`ID6_RE`, `validate_manifest`, hyphenated-filename fallback, canonical/compact `43BIMTOX82` selector dispatch, `_BOARD_ID6_CTX_RE`, `_BACKLOG_ID6_FROM_NAME_RE`, `_extract_carrier_ids`, `announce_run_order`, and `YYYYMM` shard preservation) handles `43bim-tox82` and legacy `id6` while rejecting malformed/newline-bearing tokens (spec `2aqq1c` R1, R4.1, R4.3, R5.1-R5.3, AC-1, AC-2, AC-3).
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste passing output from `python3 -m pytest -v tests/test_git_commit_helper.py tests/test_agent_commit_identity.py tests/test_completion.py` plus test nodes in `tests/test_artifact_id_runners_and_commit.py` proving `git_commit_helper.agent_commit_identity` (`AW_ITEM_ID6=43bim-tox82` accepted; malformed/uppercase/newline rejected) and `completion.complete_query` work for both formats (spec `2aqq1c` R1, R4.1, R5.1-R5.3, AC-1, AC-2).
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `python3 -m pytest -v tests/test_artifact_id_runners_and_commit.py` showing every test node PASSED (0 failed) under `@pytest.mark.core` (spec `2aqq1c` AC-1, AC-2, AC-3), and `rg -n "^(import|from) (inspect|ast)\b" tests/test_artifact_id_runners_and_commit.py` returning exit 1.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste passing output of `ruff check` and `ruff format --check` on `agent_workflows/runner_shared.py`, `agent_workflows/git_commit_helper.py`, `agent_workflows/completion.py`, and `tests/test_artifact_id_runners_and_commit.py`, `python3 -m mypy agent_workflows`, `aw check-local-leaks`, the targeted pytest pass, and the summary line of bare `python3 -m pytest` (spec `2aqq1c` AC-1, AC-2, AC-3).
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:
1. **Approval & prerequisite gate:** Execute only after human approval (`status: approved`), governing spec `2aqq1c` approval, and `executed:a7amz0` reached `executed` on disk.
2. **Scope fence:** Limit all edits to declared `scope_paths` (recorded in `.aw/records/meta/mj97x8.jsonl`, inspected with `aw show mj97x8`). If `agent_workflows/completion.py` requires no production edit, acknowledge it unmodified via `--scope-ack`. Any necessary extra path or omitted declared path must be justified via `--scope-reason` / `--scope-ack` at finalize time.
3. **Validation honesty (hard MUST):** Paste actual post-final-edit command output into every `V-01..V-04` `Observed evidence:` field after re-running every required check. Never mark a `V-*` item `pass` from memory or before the final edit.
4. **Isolation, commit, and push hygiene:** Do all editing, test runs, and commits inside an isolated git worktree (never edit directly on `main`). Commit only modified paths through `aw commit mj97x8 -- <paths>` (never raw `git commit`, `git add -A`, `-a`, or `--no-verify`), and never push, tag, or release without an explicit human directive.
5. **Lifecycle transition (conditional ownership):** When run under a runner (`aw oc run` / `aw agy run`), the runner owns the terminal transition to `.aw/records/plans/executed/`; do NOT run `aw ipd finalize` or `git mv` into `executed/`. In a standalone (non-runner) execution after all `E-*` are `performed` and all `V-*` are `pass`, finalize via `aw ipd finalize mj97x8 --apply` (never raw `git mv`).
