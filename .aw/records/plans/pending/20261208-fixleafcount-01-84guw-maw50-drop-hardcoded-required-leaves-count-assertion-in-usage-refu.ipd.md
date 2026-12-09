---
id: 84guw-maw50
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/84guw-maw50.jsonl; use `aw show 84guw-maw50`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Drop hardcoded REQUIRED_LEAVES count assertion in usage refusal tests

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Remove the hardcoded `REQUIRED_LEAVES` integer count assertion from `tests/test_usage_refusal_agent_record.py::test_exclusion_set_size_and_members` and replace it with structural and canonical-surface invariants. This resolves backlog item `22way-fir25` so adding, removing, or modifying required arguments on a command-line interface (CLI) leaf no longer forces an out-of-scope test edit while preserving exclusion-set visibility and non-vacuous sweep coverage.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: replace hardcoded count assertion with structural invariants

- [x] E-01 Update `tests/test_usage_refusal_agent_record.py` to drop the hardcoded `REQUIRED_LEAVES` count assertion, enforce structural and canonical-surface invariants in `test_exclusion_set_size_and_members`, and accept an optional `parser` parameter in `_discover_required_arg_leaves`.
  - Depends on: none
  - Expected outcome:
    1. Import `command_surface` alongside `agent_schema` and `cli` from `agent_workflows` in `tests/test_usage_refusal_agent_record.py`.
    2. Update `_discover_required_arg_leaves` to accept `parser: argparse.ArgumentParser | None = None` and call `cli._build_parser()` only when `parser is None`. Existing zero-argument calls keep identical behavior, and `REQUIRED_LEAVES` and `_capture_cli` remain exported at module level for downstream importer `tests/test_shared_flag_honored.py`.
    3. Update the comment immediately above `EXCLUDED_LEAVES` so it no longer cites a hardcoded leaf count (`68`); state instead that zero leaves are excluded and every discovered required-argument leaf refuses cleanly.
    4. In `test_exclusion_set_size_and_members`, remove the hardcoded `assert len(REQUIRED_LEAVES) == <N>` line (currently `93` at authoring; another integer if a concurrent CLI plan such as `42kuw-rib95` lands first) and its rolling per-plan tally comment block.
    5. In `test_exclusion_set_size_and_members`, retain `assert len(EXCLUDED_LEAVES) == 0` and assert these count-independent invariants:
       - `discovered = _discover_required_arg_leaves()` is non-empty (`assert discovered`), `REQUIRED_LEAVES` is non-empty (`assert REQUIRED_LEAVES`), and `REQUIRED_LEAVES` contains no duplicate entries (`assert len(REQUIRED_LEAVES) == len(set(REQUIRED_LEAVES))`);
       - every entry in `EXCLUDED_LEAVES` belongs to `discovered` (`assert EXCLUDED_LEAVES.issubset(discovered)`) so stale exclusions fail closed;
       - `set(REQUIRED_LEAVES) == set(discovered) - EXCLUDED_LEAVES` so `REQUIRED_LEAVES` stays aligned with live discovery and `EXCLUDED_LEAVES`;
       - the four representative argparse-refusal anchor leaves originally measured in executed Implementation Plan Document (IPD) `12xoj-nar57` (`F-01`) remain present: `assert {"ipd scaffold", "research new", "research new-comparison", "storage move"}.issubset(REQUIRED_LEAVES)`;
       - every leaf in `REQUIRED_LEAVES` is a canonical parser leaf (`assert set(REQUIRED_LEAVES).issubset(command_surface.discover_parser_leaves(cli._build_parser()))`) and is declared in `command_surface.COMMAND_INVENTORY` (`assert set(REQUIRED_LEAVES).issubset(command_surface.get_declared_leaves())`).
  - Execution state: performed

### Task group 2: add behavioral discovery regression test

- [x] E-02 Add a behavioral test `test_discover_required_arg_leaves_adds_new_leaf_without_count_edit` in `tests/test_usage_refusal_agent_record.py` proving that newly registered required-argument leaves are discovered automatically without any hardcoded count update.
  - Depends on: E-01
  - Expected outcome: `test_discover_required_arg_leaves_adds_new_leaf_without_count_edit` constructs a fresh parser via `cli._build_parser()`, records `before = _discover_required_arg_leaves(parser)`, attaches three isolated subparsers to that parser's top-level `argparse._SubParsersAction` (`synthetic-required-opt` with a required option `--target`, `synthetic-required-pos` with a required positional argument `target`, and `synthetic-optional-leaf` with only an optional flag `--flag`), and calls `after = _discover_required_arg_leaves(parser)`. The test asserts that:
    1. both required-argument leaves appear in `after` (`set(after) - set(before) == {"synthetic-required-opt", "synthetic-required-pos"}` and `len(after) == len(before) + 2`);
    2. `"synthetic-optional-leaf"` does not appear in `after`;
    3. calling `_discover_required_arg_leaves()` with no arguments returns a list containing none of the synthetic leaf names (proving the isolated test parser does not mutate subsequent `cli._build_parser()` calls); and
    4. `test_exclusion_set_size_and_members()` still passes with no literal count edit.
    The test asserts only observable parser-discovery outcomes and does not inspect source text (`AGENTS.md`).
  - Execution state: performed

## Project conventions discovered (Step 0)

- Cite code by symbol (`module.function` or `path::symbol`) or by a quoted content string, never by bare line numbers (advisory `IPD-C801`).
- Tests must assert observable behavior and outcomes, not source code structure (`AGENTS.md`, `GEMINI.md`).
- Run the full test suite bare as `python3 -m pytest` (never `-n0`, never an extra `-q`, never `-p no:randomly`). Use `-o addopts=""` only for narrowed single-file or targeted runs (`pyproject.toml`, `AGENTS.md`).
- Commit only declared scoped files through `aw commit 84guw-maw50 -- <paths>`. Never use `git add -A` or raw `git commit`, and never push.
- `tests/test_shared_flag_honored.py` imports `REQUIRED_LEAVES` and `_capture_cli` from `tests/test_usage_refusal_agent_record.py` and parametrizes `test_parser_usage_refusal_fields_honored_required_leaves` over `REQUIRED_LEAVES`. Both exports must remain intact.
- Concurrent work note: pending reviewed plan `42kuw-rib95` (`codexrunner` Order 04) currently lists `tests/test_usage_refusal_agent_record.py` in its scope to increment the pinned `REQUIRED_LEAVES` count by `+3` (`93 -> 96`). Because `42kuw-rib95` may execute either before or after this plan, `E-01` must remove whatever literal `assert len(REQUIRED_LEAVES) == <N>` line and tally comments exist at execution time rather than assuming the literal is still `93`.
- Diagrams (`technical-writing.md` requirement 12): this plan changes one test file in a linear two-step sequence with no branch, loop, or status lifecycle. Per requirement 12(c), no Mermaid diagram is included.

## Findings

| Id | Finding | Evidence |
|---|---|---|
| F-01 | **The hardcoded count assertion has required repeated out-of-scope edits across ten CLI changes.** `tests/test_usage_refusal_agent_record.py::test_exclusion_set_size_and_members` currently asserts `assert len(REQUIRED_LEAVES) == 93`, with a comment block documenting ten bumps since initial creation (`68 -> 69 -> 70 -> 69 -> 70 -> 72 -> 76 -> 78 -> 86 -> 91 -> 93`), and pending plan `42kuw-rib95` is queued for an eleventh bump (`93 -> 96`). Backlog `22way-fir25` documents three failures (`20jez-pep11`, `77zot-vet48` / `86qob-nim46`, and `76wad-sax64`). | `tests/test_usage_refusal_agent_record.py::test_exclusion_set_size_and_members`; `git log -- tests/test_usage_refusal_agent_record.py`; `.aw/records/backlog/graduated/20261123-fixleafcount-01-22way-fir25-every-new-required-argument-cli-leaf-must-edit-the.backlog.md`. |
| F-02 | **The original plan (`12xoj-nar57` `E-05`) required exclusion-set visibility, not a pinned `REQUIRED_LEAVES` literal.** Executed IPD `12xoj-nar57` `E-05` required that excluded leaves live in a named, reasoned set whose size is visible or asserted (`EXCLUDED_LEAVES`), while `REQUIRED_LEAVES` was intended to be computed dynamically from the live parser tree so new required-argument leaves enter the sweep automatically. | `.aw/records/plans/executed/20261012-argparsesilent-01-12xoj-nar57-emit-an-aw-agent-v1-cannot-run-record-when-argparse-or-an-ea.ipd.md` (`## Goal` and `E-05`). |
| F-03 | **`agent_workflows/command_surface.py::CommandDeclaration` does not declare required arguments.** `agent_workflows/command_surface.py::CommandDeclaration` records `command`, `command_class`, `human_recipe`, `agent_record_kind`, `mutation_gate`, `empty_error_renderer`, `legacy_flags`, `exit_contract`, `migrated`, `in_boundary`, and `canonical_command`, with no required-argument field. Live measurement shows `226` canonical parser leaves, `237` declared leaves, `93` required-argument leaves, `0` leaves outside `agent_workflows/command_surface.py::discover_parser_leaves`, `0` undeclared required-argument leaves, and `0` excluded leaves. | `agent_workflows/command_surface.py::CommandDeclaration`; live probe of `agent_workflows/command_surface.py::discover_parser_leaves(agent_workflows/cli.py::_build_parser())`, `agent_workflows/command_surface.py::get_declared_leaves()`, and `tests/test_usage_refusal_agent_record.py::REQUIRED_LEAVES`. |
| F-04 | **`cli._build_parser()` returns a fresh `argparse.ArgumentParser` on each call and all four anchor leaves remain present.** Live probe confirmed `cli._build_parser() is not cli._build_parser()` and `{"ipd scaffold", "research new", "research new-comparison", "storage move"}.issubset(REQUIRED_LEAVES)` is `True`. | Live interpreter probe at authoring HEAD `d4a32333e`. |

## Proposed changes (ordered, validatable)

1. **`E-01` (`tests/test_usage_refusal_agent_record.py`).** Import `command_surface`, add an optional `parser` parameter to `_discover_required_arg_leaves`, update the stale `EXCLUDED_LEAVES` comment, remove the hardcoded `assert len(REQUIRED_LEAVES) == <N>` line and tally comment block from `test_exclusion_set_size_and_members`, keep `assert len(EXCLUDED_LEAVES) == 0`, and assert non-vacuity, uniqueness, exclusion-set integrity, four anchor leaves, and canonical-surface membership (`discover_parser_leaves` and `get_declared_leaves`).
2. **`E-02` (`tests/test_usage_refusal_agent_record.py`).** Add `test_discover_required_arg_leaves_adds_new_leaf_without_count_edit` to prove that adding required-argument leaves (both required-option and required-positional) is discovered automatically without editing any literal count while optional-only leaves are excluded and subsequent `cli._build_parser()` calls stay clean.

## Deferred / out of scope (with reason)

- **Adding a required-argument field to `agent_workflows/command_surface.py::CommandDeclaration` (Option 2 in backlog `22way-fir25`).** Rejected in `OQ-01` because `CommandDeclaration` does not track required arguments (`F-03`); adding a parallel declaration across all `237` inventory entries would duplicate argparse truth and reintroduce manual edits whenever an existing leaf changes whether an argument is required.
  - Carrier-Declined: rejected alternative among the two explicit options in backlog `22way-fir25`; no remaining obligation.
- **Updating the stale `67` docstring mention in `tests/test_shared_flag_honored.py::test_parser_usage_refusal_fields_honored_required_leaves`.** That file is not part of backlog `22way-fir25`'s defect (it has no hardcoded count assertion) and is concurrently edited by pending plan `42kuw-rib95`. Leaving it untouched avoids unnecessary cross-plan scope overlap.
  - Carrier-Declined: cosmetic comment outside `22way-fir25`'s scope; no behavioral defect or obligation.

## Scope check

- Over-scope: none. Declared `Scope-Paths` contains only `tests/test_usage_refusal_agent_record.py` (the plan file and its metadata log are implicitly allowed by `agent_workflows/ipd_lifecycle.py::_is_implicitly_allowed`).
- Under-scope: none. `git grep` across `tests/`, `agent_workflows/`, and `docs/` confirmed `tests/test_usage_refusal_agent_record.py::test_exclusion_set_size_and_members` is the only test asserting a hardcoded `REQUIRED_LEAVES` count. Downstream consumer `tests/test_shared_flag_honored.py` is exercised in `V-01` to verify its imports and parametrization remain intact.
- Right-sizing: two E-items touching one test file (`tests/test_usage_refusal_agent_record.py`), well within the `IPD-Z603` budget.

## Required tests / validation

1. Targeted usage-refusal and downstream shared-flag suites:
   `python3 -m pytest tests/test_usage_refusal_agent_record.py tests/test_shared_flag_honored.py -o addopts="" -q`
   Must exit `0` with `0` failures.
2. Targeted invariant and synthetic-discovery tests:
   `python3 -m pytest tests/test_usage_refusal_agent_record.py -o addopts="" -v -k "test_exclusion_set_size_and_members or test_discover_required_arg_leaves_adds_new_leaf_without_count_edit"`
   Must show both named tests `PASSED` with `0` failures.
3. Full test suite:
   `python3 -m pytest` (bare, with default `addopts` intact)
   Must exit `0` with `0` failures. If any failure appears, prove whether it reproduces on unmodified `HEAD` before calling it pre-existing.
4. Repository and plan conformance checks:
   - `aw check` (must report `0` errors and zero findings on `tests/test_usage_refusal_agent_record.py` or `84guw-maw50`);
   - `aw ipd lint --phase pre-transition .aw/records/plans/pending/20261208-fixleafcount-01-84guw-maw50-drop-hardcoded-required-leaves-count-assertion-in-usage-refu.ipd.md` (must report conforming).

## Spec / documentation sync

N/A. No specification, user-facing documentation under `docs/`, or `CHANGELOG.md` entry references the hardcoded `REQUIRED_LEAVES` count assertion (`git grep` over `docs/`, `CHANGELOG.md`, and `README.md` returned zero matches). This change is an internal test-suite maintenance fix with no user-facing CLI or contract change.

## Open questions

### OQ-01: Choose Option 1 (drop the exact-count assertion) or Option 2 (derive expected count from `command_surface` declarations)?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Choose **Option 1** (drop the exact-count literal assertion and keep structural plus canonical-surface invariants). Repository evidence settles the choice cleanly:
  1. `agent_workflows/command_surface.py::CommandDeclaration` does not declare whether a command has required arguments (`F-03`). Implementing Option 2 by adding a new boolean or required-argument field across all `237` entries in `agent_workflows/command_surface.py::COMMAND_INVENTORY` would duplicate what `argparse` already declares authoritatively in `agent_workflows/cli.py::_build_parser`, introduce declaration-vs-parser drift, and still force extra edits whenever an existing command changes an argument between required and optional (as happened with `ipd sync` and `partition`).
  2. Deriving the expected count from `agent_workflows/command_surface.py::discover_parser_leaves(agent_workflows/cli.py::_build_parser())` cannot identify required arguments without running the same `argparse` action inspection already performed by `_discover_required_arg_leaves()`, which would be a circular self-comparison.
  3. Executed IPD `12xoj-nar57` (`E-05`) asked only for explicit visibility of `EXCLUDED_LEAVES` (`F-02`), not a literal count of `REQUIRED_LEAVES`.
  4. Retaining `assert len(EXCLUDED_LEAVES) == 0` alongside non-vacuity, exclusion-integrity, anchor-leaf, and `command_surface.discover_parser_leaves` / `command_surface.get_declared_leaves` subset assertions prevents silent vacuity or drift without breaking whenever a required-argument leaf is added or changed.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste verbatim: (1) `git diff -- tests/test_usage_refusal_agent_record.py` confirming removal of the hardcoded `assert len(REQUIRED_LEAVES) == <N>` line and tally comments, retention of `assert len(EXCLUDED_LEAVES) == 0`, addition of the non-vacuity, uniqueness, exclusion-integrity, four-anchor, and `command_surface` subset assertions, and the optional `parser` parameter on `_discover_required_arg_leaves`; and (2) the full output of `python3 -m pytest tests/test_usage_refusal_agent_record.py tests/test_shared_flag_honored.py -o addopts="" -q` showing `0` failures and both files passing.
  - Observed evidence:
    1. `git diff -- tests/test_usage_refusal_agent_record.py`:
    ```diff
    diff --git a/tests/test_usage_refusal_agent_record.py b/tests/test_usage_refusal_agent_record.py
    index 720f2bb55..983dc0d13 100644
    --- a/tests/test_usage_refusal_agent_record.py
    +++ b/tests/test_usage_refusal_agent_record.py
    @@ -19,7 +19,7 @@ from pathlib import Path

     import pytest

    -from agent_workflows import agent_schema, cli
    +from agent_workflows import agent_schema, cli, command_surface


     def _capture_cli(argv: list[str]) -> tuple[int, str, str]:
    @@ -34,9 +34,12 @@ def _capture_cli(argv: list[str]) -> tuple[int, str, str]:
         return code if code is not None else 0, out.getvalue(), err.getvalue()


    -def _discover_required_arg_leaves() -> list[str]:
    +def _discover_required_arg_leaves(
    +    parser: argparse.ArgumentParser | None = None,
    +) -> list[str]:
         """Extract every canonical leaf parser that carries at least one required argument."""
    -    parser = cli._build_parser()
    +    if parser is None:
    +        parser = cli._build_parser()
         leaf_map: dict[str, argparse.ArgumentParser] = {}

         def walk(p: argparse.ArgumentParser, prefix: str = "") -> None:
    @@ -73,7 +76,7 @@ def _discover_required_arg_leaves() -> list[str]:


     # Named, reasoned exclusion set for leaves whose handler-free refusal is impossible.
    -# Measured at 0 leaves for this surface: all 68 required-argument leaves refuse cleanly.
    +# Zero leaves are excluded: every discovered required-argument leaf refuses cleanly.
     EXCLUDED_LEAVES: set[str] = set()

     REQUIRED_LEAVES: list[str] = [
    @@ -82,25 +85,64 @@ REQUIRED_LEAVES: list[str] = [


     def test_exclusion_set_size_and_members() -> None:
    -    """Explicit visibility of the exclusion set size and members."""
    +    """Enforce exclusion-set visibility and structural invariants for REQUIRED_LEAVES."""
         assert len(EXCLUDED_LEAVES) == 0
    -    # 69: `ipd sync` takes zero-or-more paths since legacyfin bulk mode (`--all`), so it is no
    -    # longer a required-positional leaf; its bare invocation still refuses (exit 2, a FILE is required).
    -    # 70: `describe` added in metastore 20jez-pep11 (requires <selector> and --summary|--clear).
    -    # 69: `partition` made `-t/--type` optional in 3734d54a7 (infers artifact type from selectors).
    -    # 70: `meta repair` added in metastore 77zot-vet48 (requires <id6>).
    -    # 72: `reviews record` (requires <subject>, --round, --kind, --verdict) and `walkthrough new`
    -    # (requires --set, --order, --target, --slug) added in metastore 76wad-sax64.
    -    # 76: `profile clear-state`, `profile remove`, `profile set-state`, `profile show` added in
    -    # cliverbs Order 01 (38xan-quv61).
    -    # 78: `show` converted to a hybrid parent (-1 bare `show`, +3 required-arg leaves
    -    # `show artifact`, `show graduation`, `show history`; `reviews record` preserved) in cliverbs
    -    # Order 02 (15vom-fum68).
    -    # 86: +3 `ipd scope {add,remove,set}`, +3 `kiro profile {remove,show,validate-default}`,
    -    # +2 `research roster {rm,set}`.
    -    # 91: +5 `oq {add,revise,show,resolve,defer}` added in runneroq Order 06 (15dat-bor18).
    -    # 93: +2 `profile {set-role,clear-role}` added in rolefinish Order 01 (77daj-nez85).
    -    assert len(REQUIRED_LEAVES) == 93
    +    discovered = _discover_required_arg_leaves()
    +    assert discovered
    +    assert REQUIRED_LEAVES
    +    assert len(REQUIRED_LEAVES) == len(set(REQUIRED_LEAVES))
    +    assert EXCLUDED_LEAVES.issubset(discovered)
    +    assert set(REQUIRED_LEAVES) == set(discovered) - EXCLUDED_LEAVES
    +    assert {
    +        "ipd scaffold",
    +        "research new",
    +        "research new-comparison",
    +        "storage move",
    +    }.issubset(REQUIRED_LEAVES)
    +    assert set(REQUIRED_LEAVES).issubset(
    +        command_surface.discover_parser_leaves(cli._build_parser())
    +    )
    +    assert set(REQUIRED_LEAVES).issubset(command_surface.get_declared_leaves())
    +
    +
    +def test_discover_required_arg_leaves_adds_new_leaf_without_count_edit() -> None:
    +    """New required-argument leaves enter discovery automatically without a hardcoded count edit."""
    +    parser = cli._build_parser()
    +    before = _discover_required_arg_leaves(parser)
    +
    +    subparsers_actions = [
    +        action
    +        for action in parser._actions
    +        if isinstance(action, argparse._SubParsersAction)
    +    ]
    +    assert len(subparsers_actions) == 1
    +    top_subparsers = subparsers_actions[0]
    +
    +    req_opt = top_subparsers.add_parser("synthetic-required-opt")
    +    req_opt.add_argument("--target", required=True)
    +
    +    req_pos = top_subparsers.add_parser("synthetic-required-pos")
    +    req_pos.add_argument("target")
    +
    +    opt_only = top_subparsers.add_parser("synthetic-optional-leaf")
    +    opt_only.add_argument("--flag", action="store_true")
    +
    +    after = _discover_required_arg_leaves(parser)
    +    assert set(after) - set(before) == {
    +        "synthetic-required-opt",
    +        "synthetic-required-pos",
    +    }
    +    assert len(after) == len(before) + 2
    +    assert "synthetic-optional-leaf" not in after
    +
    +    fresh = _discover_required_arg_leaves()
    +    assert {
    +        "synthetic-required-opt",
    +        "synthetic-required-pos",
    +        "synthetic-optional-leaf",
    +    }.isdisjoint(fresh)
    +
    +    test_exclusion_set_size_and_members()


     @pytest.mark.parametrize("leaf", REQUIRED_LEAVES)
    ```
    2. `python3 -m pytest tests/test_usage_refusal_agent_record.py tests/test_shared_flag_honored.py -o addopts="" -q` (exit code `0`):
    ```text
    ........................................................................ [ 12%]
    ........................................................................ [ 25%]
    ........................................................................ [ 38%]
    ........................................................................ [ 51%]
    ........................................................................ [ 64%]
    ........................................................................ [ 77%]
    ........................................................................ [ 90%]
    ........................................................                 [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    560 passed in 26.01s
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Paste verbatim: (1) the output of `python3 -m pytest tests/test_usage_refusal_agent_record.py -o addopts="" -v -k "test_exclusion_set_size_and_members or test_discover_required_arg_leaves_adds_new_leaf_without_count_edit"` showing both `test_exclusion_set_size_and_members` and `test_discover_required_arg_leaves_adds_new_leaf_without_count_edit` as `PASSED` with `0` failures; (2) the summary output of bare `python3 -m pytest` showing `0` failures (or a verified unmodified-`HEAD` failure-set comparison); and (3) the outputs of `aw check` (showing `0` errors and zero findings on `tests/test_usage_refusal_agent_record.py` or `84guw-maw50`) and `aw ipd lint --phase pre-transition .aw/records/plans/pending/20261208-fixleafcount-01-84guw-maw50-drop-hardcoded-required-leaves-count-assertion-in-usage-refu.ipd.md` confirming conformance.
  - Observed evidence:
    1. `python3 -m pytest tests/test_usage_refusal_agent_record.py -o addopts="" -v -k "test_exclusion_set_size_and_members or test_discover_required_arg_leaves_adds_new_leaf_without_count_edit"` (exit code `0`):
    ```text
    collected 209 items / 207 deselected / 2 selected

    tests/test_usage_refusal_agent_record.py::test_discover_required_arg_leaves_adds_new_leaf_without_count_edit PASSED [ 50%]
    tests/test_usage_refusal_agent_record.py::test_exclusion_set_size_and_members PASSED [100%]

    NOTE: 207 tests were deselected by -m/-k and did not run (no marker filter was active; deselected by -k/--deselect)
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ====================== 2 passed, 207 deselected in 0.57s =======================
    ```
    2. Full core pytest suite via `aw suite` (exit code `0`):
    ```text
    NOTE: 9758 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    4067 passed, 1 skipped, 11 warnings in 97.40s (0:01:37)
    ```
    3. Repository and plan conformance checks:
       - `aw check` (0 errors, 1 pre-existing warning on `.aw/system/layout.json`, 50 pre-existing info findings; zero findings on `tests/test_usage_refusal_agent_record.py` or `84guw-maw50`):
         ```text
         AW check  all                                                           16483 ms
         ✗ FINDINGS  51 finding(s) detected across 4121 all
         Evidence
           plans  20   specs  14   prompts  7   research  139   backlog  71   walkthroughs  33   roadmaps  1   comms  1   releases  1   reviews  1770   other  2064
           errors  0   warnings  1   info  50
         ```
       - `aw ipd lint --phase pre-transition .aw/records/plans/pending/20261208-fixleafcount-01-84guw-maw50-drop-hardcoded-required-leaves-count-assertion-in-usage-refu.ipd.md` (exit code `0`):
         ```text
         -    ◕  approved     plan        20261208-fixleafcount-01-84guw-maw50  [low]  conforming
         ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution requires review completion, all blocking open questions resolved (none are open), and explicit human approval (`status: approved`). Do not execute this plan while its status is `to-review` or `reviewed`.

Execution contract:
- Scope fence (recorded in `.aw/records/meta/84guw-maw50.jsonl`): `tests/test_usage_refusal_agent_record.py`. If execution requires editing an out-of-scope path or leaving a declared path unchanged, proceed and justify each path at finalization with `--scope-reason` (out-of-scope edits) or `--scope-ack` (declared-but-unmodified paths). Do not stop solely over a scope question; stop only for an unsafe condition such as an unresolvable concurrent-edit conflict or absent prerequisite symbols.
- Commit only declared scoped paths through `aw commit 84guw-maw50 -- <paths>`. Inspect `git diff --cached --name-only` before any fallback commit, never use `git add -A` or `git commit -a`, and never push.
- Honesty rule: the executor **MUST** paste the actual verbatim runner and command outputs into every `V-*` `Observed evidence` block before marking `Result: pass`, and **MUST NOT** fabricate, paraphrase, or summarize unrun validation results.
- Post-gate lifecycle: finalizing this plan to `executed` via `aw ipd finalize 84guw-maw50` after all `E-*` items are `performed`, all `V-*` items are `pass`, and `aw ipd lint --phase pre-transition` conforms is unconditional, with conditional ownership: under a managed runner lane (`aw oc run`, `aw agy run`, or `aw kiro run`), record all evidence, verify `aw ipd lint --phase pre-transition` conforms, commit scoped changes, and leave finalization to the runner; outside a managed runner lane, finalize only via `aw ipd finalize 84guw-maw50 --actor <actor> --message "<summary>" --apply`. Do not move the plan with raw `git mv` and do not manually mark backlog item `22way-fir25` as `done`.
