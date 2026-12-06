---
id: 14wat-fiy61
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/14wat-fiy61.jsonl; use `aw show 14wat-fiy61`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Hoist generic test git identity tokens into leak_sanitizer

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

`agent_workflows/leak_sanitizer.py::derive_warn_tokens` currently derives synthetic test git identities such as `Test` (`tests/support.py::init_repo`), `Test User`, `Tester`, `Test Runner`, `Test Agent`, `Test Committer`, and `test@example.com` as personal `derived:` warn tokens because `agent_workflows/leak_sanitizer.py::_GENERIC_DERIVED_TOKENS` omits them. IPD `11cex-suw20` added a local workaround (`_GENERIC_FIXTURE_GIT_TOKENS`) inside `agent_workflows/artifact_meta.py::_writer_ruleset` to unblock `artifact_meta.validate_new_events` in tests such as `tests/test_generators_writing_standard_pointer.py::test_specs_new_writing_standard_pointer`. However, `derive_warn_tokens` and other `build_ruleset(..., include_warn=True)` callers (`artifact_adopt.scan_drop_for_leaks`, `install_history._redact_details`, `migrations/m0001_verify`) remain exposed to the same collision.

## Scope

Move the generic test-fixture git identity tokens into `agent_workflows/leak_sanitizer.py::_GENERIC_DERIVED_TOKENS`, remove `_GENERIC_FIXTURE_GIT_TOKENS` and its git-identity filter branch from `agent_workflows/artifact_meta.py::_writer_ruleset`, and add behavioral regression and non-vacuous control tests in `tests/test_local_leaks.py` and `tests/test_artifact_meta_write.py`. EXCLUDES modifying `tests/support.py::init_repo` or inline `git config user.name` / `user.email` fixtures across existing test files, and excludes altering the unconditional `reason == "sibling checkout dir name"` filter in `agent_workflows/artifact_meta.py::_writer_ruleset`.

## Goal

Eliminate false-positive `derived:` leak findings on generic test git identities at the single source of truth in `agent_workflows/leak_sanitizer.py::derive_warn_tokens` (`_GENERIC_DERIVED_TOKENS`), and remove the duplicated `_GENERIC_FIXTURE_GIT_TOKENS` workaround from `agent_workflows/artifact_meta.py::_writer_ruleset`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Hoist generic test tokens and remove writer workaround

- [x] E-01 Update `agent_workflows/leak_sanitizer.py::_GENERIC_DERIVED_TOKENS` to include lowercase synthetic test-fixture git identity tokens (`"test"`, `"tester"`, `"test user"`, `"test runner"`, `"test agent"`, `"test committer"`, `"test author"`, `"test@example.com"`, `"test@example.invalid"`, `"tester@example.com"`, `"tester@example.invalid"`, `"test@test.com"`, `"test@test.local"`, `"tests@example.com"`, `"test-agent@example.com"`, `"committer@example.com"`, `"runner@example.com"`, `"runner@example.invalid"`), and update the comment above `_GENERIC_DERIVED_TOKENS` to explain that it covers both generic machine/CI identifiers and generic test-fixture identities.
  - Depends on: none
  - Expected outcome: `agent_workflows/leak_sanitizer.py::derive_warn_tokens` omits all listed generic test identity tokens regardless of case while continuing to derive non-generic `user.name` and `user.email` values, and `tests/test_leak_sanitizer.py::SelfCleanTests::test_engine_source_is_self_clean` passes without self-leak findings.
  - Execution state: performed

- [x] E-02 In `agent_workflows/artifact_meta.py`, delete `_GENERIC_FIXTURE_GIT_TOKENS`, remove the `elif reason in ("git user.name", "git user.email") and tok.lower() in _GENERIC_FIXTURE_GIT_TOKENS:` branch inside `_writer_ruleset`, keep the unconditional `if reason == "sibling checkout dir name":` filter and `_WRITER_RULESET_CACHE` / `_writer_ruleset_cache_key` caching unchanged (do NOT re-introduce an `in_lane` guard), and update the `_writer_ruleset` docstring to remove the synthetic test-fixture git identity clause while retaining the sibling checkout directory rationale (covering both `.aw/worktrees/` lanes and normal workspaces).
  - Depends on: E-01
  - Expected outcome: `agent_workflows/artifact_meta.py` contains no `_GENERIC_FIXTURE_GIT_TOKENS` symbol and no git-identity exemption inside `_writer_ruleset`, while `_writer_ruleset` keeps `_WRITER_RULESET_CACHE` intact, continues removing `sibling checkout dir name` tokens unconditionally, and relies on `leak_sanitizer.build_ruleset` (`derive_warn_tokens`) to skip generic test git identities.
  - Execution state: performed

### Task group 2: Behavioral regression and control tests

- [x] E-03 In `tests/test_local_leaks.py::AutoDeriveTests`, add a behavioral test method that configures throwaway git repositories with generic test git identities (`user.name="Test"` with `user.email="test@example.com"`, `user.name="Tester"`, `user.name="Test User"`, and `user.email="TEST@EXAMPLE.INVALID"` to exercise case-insensitive folding), commits files containing that case's own configured `user.name` and `user.email` tokens in each repository, and asserts that `derive_warn_tokens` omits those tokens and `ll.run(repo, include_warn=True)` produces no `derived:` warn or fail findings for them. Pair those cases in the same test with a control repository configured with a non-generic synthetic git identity (such as `user.name="ci-derive-git-probe"`), committing a file containing that token and asserting that `derive_warn_tokens` returns it and `ll.run(repo, include_warn=True)` emits a `warn` finding (`fail` findings empty).
  - Depends on: E-01
  - Expected outcome: `tests/test_local_leaks.py::AutoDeriveTests` verifies both case-insensitive suppression of generic test git identities across committed content and continued warn-only derivation of non-generic git identities (preventing vacuous pass).
  - Execution state: performed

- [x] E-04 In `tests/test_artifact_meta_write.py`, add a behavioral test that initializes two distinct throwaway git repositories under `tmp_path` (avoiding `_WRITER_RULESET_CACHE` key collision): first, a repository initialized via `tests.support.init_repo` (`user.name="Test"`, `user.email="test@example.com"`) with `records_root = repo / ".aw" / "records"` (anchoring `_writer_ruleset` to that fixture repository's local `git config`), verifying `artifact_meta.validate_new_events` and `artifact_meta.create` succeed when `fields["title"]` and event `message` contain `"Test"` and `"test@example.com"`; paired in the same test with a separate control repository configured with a non-generic synthetic `git config user.name` (such as `"ci-writer-probe-user"`), asserting `artifact_meta.validate_new_events` raises `ValueError` matching `"leak sanitizer refusal"` when that derived token appears in `fields["title"]` or `message`.
  - Depends on: E-01, E-02
  - Expected outcome: `tests/test_artifact_meta_write.py` proves `artifact_meta` writer validation allows `init_repo` test identities through the hoisted `leak_sanitizer` filter while still refusing non-generic derived git identities.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Core-tier test modules set `pytestmark = pytest.mark.core` (`tests/test_local_leaks.py`, `tests/test_artifact_meta_write.py`, `tests/test_generators_writing_standard_pointer.py`); `tests/test_leak_sanitizer.py` carries `pytestmark = pytest.mark.slow`.
- Test suite execution rules (`GEMINI.md`): run bare `python3 -m pytest` (or `python3 -m pytest <paths>` for targeted runs); do not pass `-n0`, extra `-q`, or `-p no:randomly`.
- Behavioral test rule (`AGENTS.md`): tests must drive real functions and CLI entry points in temporary repositories and assert on observable outputs, return values, and exceptions, never reading production source with `ast`, `inspect`, regex, or substring matching.
- Leak-detector control rule (`tests/test_local_leaks.py`, `tests/test_leak_sanitizer.py`): every assertion that a generic token is NOT flagged must be paired in the same test with a control case whose non-generic token IS derived and reported, so a disabled detector cannot pass vacuously.
- Cite code by symbol (`module.function` or `path::Symbol`) or quoted string rather than bare line numbers (`IPD-C801`).

## Findings

| Id | Source inspected | Finding |
|---|---|---|
| F-01 | `tests/support.py::init_repo` | Sets `git config --local user.email "test@example.com"` and `git config --local user.name "Test"` for deterministic fixture commits. |
| F-02 | `tests/` scan of `git config user.name` and `user.email` | More than 30 test modules also configure synthetic git identities inline, including `"Test"`, `"Tester"`, `"Test User"`, `"Test Runner"`, `"Test Agent"`, `"Test Committer"`, `"Test Author"`, `"test@example.com"`, `"test@example.invalid"`, `"tester@example.com"`, `"tester@example.invalid"`, `"test@test.com"`, `"test@test.local"`, `"tests@example.com"`, `"test-agent@example.com"`, `"committer@example.com"`, `"runner@example.com"`, and `"runner@example.invalid"`. |
| F-03 | `agent_workflows/leak_sanitizer.py::_GENERIC_DERIVED_TOKENS`, `derive_warn_tokens` | `derive_warn_tokens` skips values `< 3` characters or matching `_GENERIC_DERIVED_TOKENS` (case-folded via `val.lower()`). `_GENERIC_DERIVED_TOKENS` currently contains only machine/CI tokens (`agent-workflows`, `runner`, `runneradmin`, `root`, `ubuntu`, `circleci`, `builder`, `user`). |
| F-04 | `agent_workflows/artifact_meta.py::_GENERIC_FIXTURE_GIT_TOKENS`, `_writer_ruleset`, `_WRITER_RULESET_CACHE` | `_writer_ruleset` caches built rulesets in `_WRITER_RULESET_CACHE` (keyed on resolved repo path and git config stat signatures via `_writer_ruleset_cache_key`), unconditionally pops `reason == "sibling checkout dir name"` (for both `.aw/worktrees/` lanes and normal workspaces), and manually pops `derived:<tok>` for `_GENERIC_FIXTURE_GIT_TOKENS` when `reason in ("git user.name", "git user.email")`. Other `build_ruleset(..., include_warn=True)` callers (`artifact_adopt.scan_drop_for_leaks`, `install_history._redact_details`, `migrations/m0001_verify.py`, `leak_sanitizer.run(..., include_warn=True)`) do not use `_writer_ruleset` and still receive `derived:Test`. |
| F-05 | `agent_workflows/leak_sanitizer.py::_FAIL_PATTERNS`, `tests/test_leak_sanitizer.py::SelfCleanTests` | None of the hoisted generic test tokens match `_FAIL_PATTERNS` (`_ACCT` uses underscores as `"test_" + "user_1"`), so adding the lowercase literals to `_GENERIC_DERIVED_TOKENS` keeps `SelfCleanTests::test_engine_source_is_self_clean` clean. |

## Behavior decisions

- **Hoist into `leak_sanitizer._GENERIC_DERIVED_TOKENS` rather than editing `tests/support.py::init_repo`.** Adjusting `init_repo` alone would leave 30+ test files that set `Test`, `Tester`, `Test User`, `Test Runner`, `Test Agent`, `Test Committer`, or `test@example.com` inline still colliding, and could alter git log fixtures expected by existing tests. Filtering generic test tokens inside `leak_sanitizer._GENERIC_DERIVED_TOKENS` fixes `derive_warn_tokens` once for `artifact_meta._writer_ruleset`, `artifact_adopt`, `install_history`, `m0001_verify`, and `aw sanitize --warn`.
- **Keep the unconditional `sibling checkout dir name` filter in `artifact_meta._writer_ruleset`.** Per spec 4.2 and `_writer_ruleset`'s docstring, sibling directory names are not among the writer-refused leak classes (whether inside `.aw/worktrees/` lanes or in a normal workspace where a sibling repo such as `../uri` would refuse `uri/its_direct/...`, `during`, or `security`), while remaining advisory-only in `leak_sanitizer.derive_warn_tokens` for `aw check-local-leaks`.

## Proposed changes (ordered, validatable)

1. Add generic test-fixture git identity tokens to `agent_workflows/leak_sanitizer.py::_GENERIC_DERIVED_TOKENS` and update its leading comment (E-01).
2. Remove `_GENERIC_FIXTURE_GIT_TOKENS` and the git-identity pop branch from `agent_workflows/artifact_meta.py::_writer_ruleset`, keeping the unconditional `if reason == "sibling checkout dir name":` filter and its docstring rationale unchanged (E-02).
3. Add paired generic-exemption and non-generic-control tests for `derive_warn_tokens` and `local_leaks.run` in `tests/test_local_leaks.py::AutoDeriveTests` (E-03).
4. Add paired `init_repo` pass and non-generic-identity refusal tests for `artifact_meta.validate_new_events` and `artifact_meta.create` in `tests/test_artifact_meta_write.py` (E-04).

```mermaid
flowchart TD
    G[Derived source: git user.name, git user.email, or sibling checkout dir name] --> D{In _GENERIC_DERIVED_TOKENS?}
    D -->|Yes: Test, test@example.com, etc.| S[Omitted by leak_sanitizer.derive_warn_tokens]
    D -->|No: personal or probe token| W[Registered as derived:token warn rule by build_ruleset]
    W --> L{Reason is sibling checkout dir name?}
    L -->|Yes| P[Popped by artifact_meta._writer_ruleset]
    L -->|No| V[Enforced by artifact_meta.validate_new_events and other callers]
```

## Deferred / out of scope (with reason)

- Changing `tests/support.py::init_repo` or inline `git config user.name` / `user.email` fixtures across existing tests.
  - Carrier-Declined: Filtering generic test identity tokens in `leak_sanitizer._GENERIC_DERIVED_TOKENS` resolves the collision across all test fixtures and `build_ruleset(..., include_warn=True)` callers without altering deterministic git author history in existing test suites.

## Scope check

- Over-scope: none.
- Under-scope: none. Every modified production and test file (`agent_workflows/leak_sanitizer.py`, `agent_workflows/artifact_meta.py`, `tests/test_local_leaks.py`, `tests/test_artifact_meta_write.py`) is listed in declared `scope_paths` (inspected via `aw show 14wat-fiy61`).

## Required tests / validation

- Core targeted run covering modified and directly exercised modules:
  `python3 -m pytest tests/test_local_leaks.py tests/test_artifact_meta_write.py tests/test_generators_writing_standard_pointer.py tests/test_core_module_coverage.py`
- Slow leak-sanitizer self-clean and tier checks (`-m ""` required because `tests/test_leak_sanitizer.py` carries `pytestmark = pytest.mark.slow`):
  `python3 -m pytest -m "" tests/test_leak_sanitizer.py -k "SelfCleanTests or RuleTierTests"`
- Static typecheck and leak-sanitizer CLI gate:
  - `make typecheck`
  - `aw sanitize --agent`
- Full core test suite (`python3 -m pytest`) before finalizing.
- Lifecycle gate, after every `V-*` reads `pass`: `aw ipd lint --phase pre-transition --agent .aw/records/plans/pending/20261119-hoisttesttok-01-14wat-fiy61-hoist-generic-test-git-identity-tokens-into-leak-sanitizer.ipd.md` reports `conforming`.

## Spec / documentation sync

N/A with reason: Internal bug fix aligning `leak_sanitizer._GENERIC_DERIVED_TOKENS` and `artifact_meta._writer_ruleset` without changing user-facing CLI flags, record schemas, or documented behavior.

## Open questions

None open. Repository evidence (`tests/support.py::init_repo`, `agent_workflows/leak_sanitizer.py`, `agent_workflows/artifact_meta.py`, and existing test git-identity fixtures) resolves the design choice between `leak_sanitizer._GENERIC_DERIVED_TOKENS` and `tests/support.py::init_repo`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result (which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff agent_workflows/leak_sanitizer.py` showing the added tokens and comment in `_GENERIC_DERIVED_TOKENS`, and paste the `python3 -m pytest -m "" tests/test_leak_sanitizer.py -k "SelfCleanTests"` output showing `test_engine_source_is_self_clean` and `test_this_repo_tree_clean` passed.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/leak_sanitizer.py b/agent_workflows/leak_sanitizer.py
    index cecde3380..aea511ff3 100644
    --- a/agent_workflows/leak_sanitizer.py
    +++ b/agent_workflows/leak_sanitizer.py
    @@ -131,7 +131,8 @@ _ALLOWED_PATHS: frozenset[str] = frozenset(
     # The load-bearing PUBLIC package/repo name is never a leak on its own.
     _PACKAGE_NAME = "agent-workflows"

    -# Generic machine / CI identifiers that must never be treated as personal derived warn tokens.
    +# Generic machine/CI identifiers and generic test-fixture identities that must never be treated as
    +# personal derived warn tokens.
     _GENERIC_DERIVED_TOKENS: frozenset[str] = frozenset(
         {
             _PACKAGE_NAME.lower(),
    @@ -142,6 +143,24 @@ _GENERIC_DERIVED_TOKENS: frozenset[str] = frozenset(
             "circleci",
             "builder",
             "user",
    +        "test",
    +        "tester",
    +        "test user",
    +        "test runner",
    +        "test agent",
    +        "test committer",
    +        "test author",
    +        "test@example.com",
    +        "test@example.invalid",
    +        "tester@example.com",
    +        "tester@example.invalid",
    +        "test@test.com",
    +        "test@test.local",
    +        "tests@example.com",
    +        "test-agent@example.com",
    +        "committer@example.com",
    +        "runner@example.com",
    +        "runner@example.invalid",
         }
     )
    ```
    ```text
    $ python3 -m pytest -m "" tests/test_leak_sanitizer.py -k "SelfCleanTests" -vv
    [gw5] [ 50%] PASSED tests/test_leak_sanitizer.py::SelfCleanTests::test_engine_source_is_self_clean
    [gw4] [100%] PASSED tests/test_leak_sanitizer.py::SelfCleanTests::test_this_repo_tree_clean
    NOTE: 16 tests were deselected by -m/-k and did not run (no marker filter was active; deselected by -k/--deselect)
    ============================== 2 passed in 6.36s ===============================
    ```
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: paste `git diff agent_workflows/artifact_meta.py` showing `_GENERIC_FIXTURE_GIT_TOKENS` and its git-identity filter branch removed while the unconditional `if reason == "sibling checkout dir name":` filter and `_WRITER_RULESET_CACHE` remain unchanged, paste `rg -n "_GENERIC_FIXTURE_GIT_TOKENS" agent_workflows/ tests/` returning zero matches (exit 1), and paste `python3 -m pytest tests/test_generators_writing_standard_pointer.py` output showing `test_specs_new_writing_standard_pointer` passed.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/artifact_meta.py b/agent_workflows/artifact_meta.py
    index f4a85da28..bef5c0f9b 100644
    --- a/agent_workflows/artifact_meta.py
    +++ b/agent_workflows/artifact_meta.py
    @@ -960,19 +960,6 @@ _PROSE_FIELDS: FrozenSet[str] = frozenset(
     )


    -_GENERIC_FIXTURE_GIT_TOKENS: FrozenSet[str] = frozenset(
    -    {
    -        "test",
    -        "tester",
    -        "test user",
    -        "test runner",
    -        "test agent",
    -        "test committer",
    -        "test@example.com",
    -    }
    -)
    -
    -
     _WRITER_RULESET_CACHE: Dict[Tuple[Any, ...], "_leak.Ruleset"] = {}
     _WRITER_RULESET_CACHE_MAX = 64

    @@ -1052,8 +1039,7 @@ def _writer_ruleset_cache_key(repo_root: Path) -> Tuple[Any, ...]:

     def _writer_ruleset(repo_root: Path) -> "_leak.Ruleset":
         """The leak ruleset the writer scans with: every `fail` rule plus every auto-derived `warn`
    -    token EXCEPT sibling checkout directory names and synthetic test-fixture git identities
    -    (e.g. `tests/support.py::init_repo` setting `git user.name = "Test"`).
    +    token EXCEPT sibling checkout directory names.

         Spec 4.2 lists what the writer refuses: session ids, command lines, absolute or home paths, user
         names and host names. A sibling directory name is none of those - whether inside `.aw/worktrees/`
    @@ -1083,11 +1069,6 @@ def _writer_ruleset(repo_root: Path) -> "_leak.Ruleset":
             for tok, reason in derived.items():
                 if reason == "sibling checkout dir name":
                     ruleset.warn.pop(f"derived:{tok}", None)
    -            elif (
    -                reason in ("git user.name", "git user.email")
    -                and tok.lower() in _GENERIC_FIXTURE_GIT_TOKENS
    -            ):
    -                ruleset.warn.pop(f"derived:{tok}", None)
         if cache_key is not None:
             if len(_WRITER_RULESET_CACHE) >= _WRITER_RULESET_CACHE_MAX:
                 _WRITER_RULESET_CACHE.clear()
    ```
    ```text
    $ rg -n "_GENERIC_FIXTURE_GIT_TOKENS" agent_workflows/ tests/; echo "rg_exit=$?"
    rg_exit=1

    $ python3 -m pytest tests/test_generators_writing_standard_pointer.py -vv
    [gw3] [ 25%] PASSED tests/test_generators_writing_standard_pointer.py::test_ipd_scaffold_orchestrator_writing_standard_pointer
    [gw5] [ 50%] PASSED tests/test_generators_writing_standard_pointer.py::test_specs_new_writing_standard_pointer
    [gw2] [ 75%] PASSED tests/test_generators_writing_standard_pointer.py::test_backlog_new_writing_standard_pointer
    [gw4] [100%] PASSED tests/test_generators_writing_standard_pointer.py::test_ipd_scaffold_child_writing_standard_pointer
    ============================== 4 passed in 2.75s ===============================
    ```
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: paste `python3 -m pytest tests/test_local_leaks.py` output showing all tests including the new `AutoDeriveTests` generic-git-identity and non-generic control test passed with zero skips.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_local_leaks.py -vv
    [gw0] [ 10%] PASSED tests/test_local_leaks.py::ThisRepoTests::test_module_source_is_self_clean
    [gw4] [ 20%] PASSED tests/test_local_leaks.py::CliSurfaceTests::test_the_cli_reports_each_tree_state_with_the_right_code_and_an_actionable_message
    [gw3] [ 30%] PASSED tests/test_local_leaks.py::StructuralRuleTests::test_every_structural_rule_fires_on_its_planted_leak_and_on_nothing_public
    [gw5] [ 40%] PASSED tests/test_local_leaks.py::SelfDocClarityTests::test_s2_no_decision_ids_in_help
    [gw1] [ 50%] PASSED tests/test_local_leaks.py::AutoDeriveTests::test_generic_test_git_identities_are_omitted_while_non_generic_control_warns
    [gw3] [ 60%] PASSED tests/test_local_leaks.py::ConfigDrivenRuleTests::test_config_and_only_config_moves_the_verdict_on_identical_content
    [gw5] [ 70%] PASSED tests/test_local_leaks.py::ScanModeTests::test_each_scan_mode_sees_exactly_the_leak_only_it_can_reach
    [gw4] [ 80%] PASSED tests/test_local_leaks.py::SelfDocClarityTests::test_the_cli_teaches_the_vocabulary_it_enforces
    [gw1] [ 90%] PASSED tests/test_local_leaks.py::AutoDeriveTests::test_derived_tokens_warn_without_failing_and_degrade_when_unavailable
    [gw2] [100%] PASSED tests/test_local_leaks.py::ThisRepoTests::test_this_repo_working_tree_is_clean
    ============================== 10 passed in 5.36s ==============================
    ```
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: paste `python3 -m pytest tests/test_artifact_meta_write.py` output showing all tests including the new `init_repo` pass and non-generic control refusal test passed, plus actual summary output of `make typecheck`, `aw sanitize --agent` (`"outcome":"clean"`), and bare `python3 -m pytest` after the final edit.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_artifact_meta_write.py -vv
    [gw3] [ 63%] PASSED tests/test_artifact_meta_write.py::test_writer_allows_init_repo_generic_git_identity_and_refuses_non_generic_control
    ============================== 22 passed in 1.95s ==============================

    $ make typecheck
    python3 -m mypy agent_workflows
    agent_workflows/cli.py:1146: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
    Success: no issues found in 236 source files

    $ aw sanitize --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11304,"findings":0,"evidence":["leak-scan"],"next":null}

    $ aw suite
    3256 passed, 1 skipped, 11 warnings in 71.59s (0:01:11)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Preconditions: execute only after human approval (`status: approved` in `aw show 14wat-fiy61`) with `item_dependencies: []` (`dependency_declaration: none`) confirmed and all blocking open questions resolved (zero open questions remain).

Scope fence: declared `scope_paths` (inspected via `aw show 14wat-fiy61`) lists the expected file set (`agent_workflows/leak_sanitizer.py`, `agent_workflows/artifact_meta.py`, `tests/test_local_leaks.py`, `tests/test_artifact_meta_write.py`); do not expand scope casually. If execution genuinely requires editing a file outside `scope_paths`, make the edit and justify it in two-way scope reconciliation at finalize (`--scope-reason`), and acknowledge any declared path left unmodified (`--scope-ack`). Only stop for genuinely unsafe conditions (for example an unresolvable conflict with a co-worker's concurrent edits).

Honesty rule: paste the ACTUAL output of each command; never claim test or check results you did not run after your final edit.

Commits and lifecycle: commit only the paths you changed for this plan using `aw commit 14wat-fiy61 -- <paths>`; never `git add -A`, bare `git add`, or `git commit -a`, and never push without explicit human instruction. Never hand-roll a `git mv` of this plan into `.aw/records/plans/executed/`. Lifecycle transition is mandatory on completion with conditional ownership: when `aw oc run` or `aw agy run` executes this plan (`AW_EXECUTION_ROLE=worker`), the runner owns the begin receipt and `aw ipd finalize`; when executing standalone outside a managed lane, start with `aw ipd begin 14wat-fiy61 --actor <agent/model>`, and after `V-01` through `V-04` reach `pass` and `aw ipd lint --phase pre-transition` reports `conforming`, finalize with `aw ipd finalize 14wat-fiy61 --actor <agent/model> --message "<summary>" --apply` so the tool moves the plan to `executed/` cleanly. This plan inherits `blocks_release: next` from backlog `88kev-rur17`, so closing `88kev-rur17` as `done` after execution follows the executed-carrier handoff path.
