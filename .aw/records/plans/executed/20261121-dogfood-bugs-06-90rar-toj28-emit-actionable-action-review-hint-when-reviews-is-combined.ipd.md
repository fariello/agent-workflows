---
id: 90rar-toj28
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/90rar-toj28.jsonl; use `aw show 90rar-toj28`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Refuse a status selector combined with another selector and name the correct review command

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

`aw agy run reviews perf-opt` and `aw oc run reviews perf-opt` do not tell the operator that `reviews` is a status selector that must stand alone, or that `aw <host> review perf-opt` (the same as `--action review perf-opt`) reviews one Set. On `polyopen` the run failed with `No IPD plan, Set, or file matching 'reviews' found under .aw/records/plans/.`. In this repository it fails with `Ambiguous filename selector: reviews matches multiple plans: [...]`. When exactly one plan filename contains the token, it silently queues that plan instead of failing.

## Scope

Add one guard at the top of `agent_workflows/runner_shared.py::expand_selectors`. The guard refuses a selector list that holds a status selector token (`reviews`, `review`, `to-review`, `all`) together with any other selector, and names the host's correct commands. Add function-level and CLI-level tests for both hosts, and one CHANGELOG bullet.

## Goal

When an operator passes a status selector (`reviews`, `review`, `to-review`, or `all`) together with any other selector to `aw oc run` or `aw agy run`, the run is refused before any queue, session, or run directory exists. The refusal names the token, the other selectors, and the exact command that does what the operator most likely meant, spelled for the host in use.

A status selector picks items by their state rather than by name. Spec `76hik-sih74` 2.1 already says "A new run accepts exactly one selector", and both hosts treat these tokens as status selectors only when they are the sole selector (`agent_workflows/runner_shared.py::is_status_selector`, `len(tokens) == 1`). In any longer list, each token goes through the per-name resolver, where `reviews` is not a plan, Set, or id6, so it falls through to filename-substring matching.

```mermaid
flowchart TD
    A["expand_selectors(manifest, selectors, labels=host)"] --> B{"More than one selector, and one of them is reviews / review / to-review / all, and not an exact Set id?"}
    B -->|"Yes (new guard, E-01)"| C["DriverError naming the token, the other selectors, and the host's commands; exit 2, no run directory"]
    B -->|No| D{"Exactly one selector and it is a status token?"}
    D -->|Yes| E["Status sweep (unchanged)"]
    D -->|No| F["Per-name resolution (unchanged)"]
    F -.->|"today, for 'reviews' in a list"| G["Filename-substring match: ambiguous error, silent wrong plan, or 'No IPD plan ... matching' via describe_unresolved_plan_selector"]
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: The guard

- [x] E-01 In `agent_workflows/runner_shared.py::expand_selectors`, immediately after `selectors_list` is built and before the single-token `reviews` branch, add the guard. Let `misused` be the tokens in `selectors_list` whose `.lower()` is in `STATUS_SELECTOR_TOKENS` and that are not an exact key of `sets`, and let `non_status` be the tokens in `selectors_list` not matching that misused predicate (preserving their original order). If `len(selectors_list) > 1` and `misused` is not empty, raise `DriverError`. Do not raise `EmptyStatusSelection`, because that class exits 0. The message has this shape, with `{tok}` the first misused token as typed, `{others}` equal to `" ".join(non_status)`, and `{cmd}` and `{review}` taken from `labels.command` and `labels.review_command`:
  - If `non_status` is empty (every selector is a misused status token, for example `reviews all`): `'{tok}' is a status selector and must be the only selector. No run was started.`
  - Else if `tok.lower()` is in `REVIEW_SELECTOR_TOKENS`: `'{tok}' is a status selector and must be the only selector; it was combined with: {others}. To review only those, run: {review} {others} (the same as {cmd} {others} --action review). To review everything awaiting review, run: {review}. No run was started.`
  - Else (`tok.lower() == "all"`): `'{tok}' is a status selector and must be the only selector; it was combined with: {others}. To run every actionable pending IPD, run: {cmd} all. To run only the others, run: {cmd} {others}. No run was started.`
  - Depends on: none
  - Expected outcome: `oc_runipd.expand_selectors(m, ["reviews", "perfopt"])` raises `DriverError` whose message contains `aw oc review perfopt` and `aw oc run perfopt --action review`; the `agy_runipd` call contains `aw agy review perfopt`. A single `["reviews"]` or `["all"]` call and every list without a status token behave exactly as before.
  - Execution state: performed

### Task group 2: Tests and changelog

- [x] E-02 Create `tests/test_runner_reviews_selector_hint.py` with `pytestmark = pytest.mark.core`, as in `tests/test_runner_shared.py`. Build a small in-memory manifest of the shape `agent_workflows/runner_shared.py::build_dynamic_manifest` returns. Use plan `aaa111` in Set `perfopt` (file `.aw/records/plans/pending/20261121-perfopt-01-aaa111-speed-up.ipd.md`, status `to-review`) and plan `bbb222` in Set `docs` (file `.aw/records/plans/pending/20261121-docs-01-bbb222-to-review-cleanup.ipd.md`, status `to-review`). Parametrize over both hosts (`oc_runipd`, `agy_runipd`) and assert on the raised message. Cases: (a) `["reviews", "perfopt"]`, `["review", "perfopt"]`, and `["REVIEWS", "perfopt"]` refuse with the host's review command and `--action review`; (b) `["to-review", "perfopt"]` refuses, where today it silently returns `['bbb222', 'aaa111']` because `bbb222`'s filename contains `to-review`; (c) `["all", "perfopt"]` refuses with `{cmd} all` and `{cmd} perfopt`; (d) `["perfopt", "reviews"]` (status token second) refuses; (e) `["reviews", "all"]` refuses; (f) `["reviews"]` returns `['aaa111', 'bbb222']` and `["all"]` returns `['aaa111', 'bbb222']`, unchanged; (g) `["perfopt", "docs"]` returns `['aaa111', 'bbb222']`, unchanged; (h) with a third Set literally named `reviews` holding plan `ccc333`, `["reviews", "perfopt"]` returns `['ccc333', 'aaa111']`, unchanged. Pass each call a fresh copy of the manifest, because `expand_selectors` mutates it.
  - Depends on: E-01
  - Expected outcome: All cases pass for both hosts. Before E-01, cases (a) through (e) fail and (f) through (h) pass; the review observed (b), (f), and (h) by hand at `34792ea0b`.
  - Execution state: performed

- [x] E-03 In the same file, add one CLI test per host. Create a repository with `tests/repo_template.py::copy_template_repo` and one `to-review` plan in Set `perfopt`, then call `oc_runipd.main(["reviews", "perfopt", "--repo", str(repo), "--prepare-only"])`, and the `agy_runipd.main` equivalent, under `redirect_stdout` and `redirect_stderr`, as `tests/test_agy_runipd_cli.py` (`test_main_exit_codes_for_empty_sweep_and_missing_id6`) does. Assert that the return code is 2, that the output contains the host's review command followed by `perfopt`, that it does not contain `No IPD plan, Set, or file matching` or `Ambiguous filename selector`, and that `repo / ".aw" / "records" / "runs"` does not exist.
  - Depends on: E-01
  - Expected outcome: Both CLI tests pass.
  - Execution state: performed

- [x] E-04 Add one bullet to `CHANGELOG.md` under `## 2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state`, in the existing `- Fixed:` style and with no em or en dashes: `- Fixed: \`aw oc run\` and \`aw agy run\` now refuse a status selector (\`reviews\`, \`review\`, \`to-review\`, \`all\`) combined with another selector, and print the command to use instead, such as \`aw oc review <set>\`. Before, the run failed with a misleading "not found" or "ambiguous" message, or silently queued a plan whose filename contained the word.`
  - Depends on: E-01
  - Expected outcome: One new bullet exists, and `git diff -- CHANGELOG.md` shows no other change.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/runner_shared.py::STATUS_SELECTOR_TOKENS` (`frozenset({"reviews", "review", "to-review", "all"})`) and `agent_workflows/runner_shared.py::REVIEW_SELECTOR_TOKENS` (`frozenset({"reviews", "review", "to-review"})`) are the shared token sets. `agent_workflows/runner_shared.py::is_status_selector` and `agent_workflows/runner_shared.py::is_review_selector` require `len(tokens) == 1`.
- Both hosts' `expand_selectors` (`agent_workflows/oc_runipd.py::expand_selectors`, `agent_workflows/agy_runipd.py::expand_selectors`) are thin wrappers over `agent_workflows/runner_shared.py::expand_selectors`. They pass `labels=runner_shared.OC_HOST_LABELS` or `AGY_HOST_LABELS`, whose `command` is `aw oc run` / `aw agy run` and whose `review_command` is `aw oc review` / `aw agy review`. So one guard in the shared function fixes both hosts and can render each host's own commands.
- The plan's first fix site, `agent_workflows/runner_shared.py::describe_unresolved_plan_selector`, is reached only after the filename-substring step finds zero matches. Measured at `34792ea0b`: in this repository `reviews` is a substring of 9 plan filenames, `review` of 89, `to-review` of 4, and `all` of 141. Both hosts' `expand_selectors(manifest, ["reviews", "dogfood-bugs"], repo)` raised `Ambiguous filename selector: reviews matches multiple plans: [...]`. That is also what `aw oc run --prepare-only reviews dogfood-bugs` and `aw agy run --prepare-only reviews dogfood-bugs` printed, with exit 2. A fix there would never run in a repository with review-related plan names. The `polyopen` message appeared only because no plan filename there contained `reviews` (re-verified at `be53ffb4f` on a temp repo).
- `aw <host> review <selector>` is defined as `aw <host> run <selector> --action review` (spec `76hik-sih74` 2.1; `agent_workflows/cli.py::expand_host_review_argv`), and passes several selectors through unchanged. So `aw oc review perfopt` is the correct suggestion.
- Spec `76hik-sih74` 2.3 puts an exact Set id before an exact status token, so a Set literally named `reviews` must keep resolving as that Set in a list. That is why the guard exempts exact Set ids.
- A `DriverError` from `expand_selectors` exits 2 before any run directory exists (observed at `34792ea0b` and re-verified at `be53ffb4f`). No existing test passes a status token together with another selector to `expand_selectors` or a host `main` (searched `tests/` for both shapes).

## Findings

| ID | Severity | Area | Finding |
|---|---|---|---|
| DF-06 | Medium | `agent_workflows/runner_shared.py::expand_selectors` | Observed on `polyopen`: `aw agy run reviews perf-opt` printed `runagy: No IPD plan, Set, or file matching 'reviews' found under .aw/records/plans/.`, with no hint that `reviews` must stand alone or that `aw agy review perf-opt` was the right command. In repositories where plan filenames contain the token, the same input gives an `Ambiguous filename selector` error or silently queues the wrong plan. |

## Proposed changes (ordered, validatable)

1. `agent_workflows/runner_shared.py::expand_selectors` (`E-01`): the multi-selector status-token guard, with host-specific commands.
2. `tests/test_runner_reviews_selector_hint.py` (`E-02`, `E-03`): function-level cases (a) through (h) for both hosts, and one CLI test per host.
3. `CHANGELOG.md` (`E-04`): one `- Fixed:` bullet.

## Deferred / out of scope (with reason)

- Accepting `reviews <setid>` as a review filtered to one Set. `aw <host> review <setid>` already does exactly that (spec `76hik-sih74` 2.1), so a second spelling would add grammar without adding capability.
  - Carrier-Declined: the alias `aw <host> review <selector>` already provides it; the refusal message points there.
- Enforcing spec `76hik-sih74` 2.1's "exactly one selector" for ordinary names (for example `aw oc run abc123 def456`). The runner accepts several named selectors today, and refusing them would break existing invocations. That divergence between spec and code is a contract decision, not part of this bug.
  - Carrier-Declined: no reported harm; changing it would break working multi-name runs.
- Changing `agent_workflows/runner_shared.py::describe_unresolved_plan_selector`. After E-01, a status token never reaches it inside a list, and a lone status token never reaches it at all.
  - Carrier-Declined: unreachable for this input once E-01 lands.

## Scope check

- Over-scope: none. One guard, one new test module, and one CHANGELOG bullet.
- Under-scope: corrected at review. The original E-01 changed a function the reported input does not reach in this repository, and it had no test for the silent wrong-plan case. The original Scope-Paths had no user-facing note for a user-visible change. All three are now covered (findings F1, F2, F6). Orchestrator `54vap-ran14` (E-06 expected outcome, child table row 06, and Cross-IPD validation) has already been updated to match this guard site and `V-04`.

## Required tests / validation

- Run `python3 -m pytest -o addopts="" -v tests/test_runner_reviews_selector_hint.py` and paste the per-test lines.
- Run `python3 -m pytest -o addopts="" -q tests/test_runner_shared.py tests/test_agy_runipd_cli.py tests/test_unresolved_selector_near_match.py` and paste the summary line.
- Run `make typecheck` and `aw sanitize --agent`.

## Spec / documentation sync

No spec edit. Spec `76hik-sih74` 2.1 already says a new run accepts exactly one selector; this plan enforces that rule for status tokens only, and the refusal text adds no new contract. `aw oc run --help` and `aw agy run --help` already describe `reviews` and `all` as standalone selectors. User documentation: one CHANGELOG bullet (E-04).

## Open questions

None.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste `git diff -- agent_workflows/runner_shared.py`, showing one guard placed before the single-token `reviews` branch, using `STATUS_SELECTOR_TOKENS`, exempting exact `sets` keys, raising `DriverError` (not `EmptyStatusSelection`), and reading `labels.command` and `labels.review_command`. Fail if any other hunk changes behavior, or if a host command is a literal string instead of a `labels` field.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/runner_shared.py b/agent_workflows/runner_shared.py
    index 8c08bc86d..176d487e9 100644
    --- a/agent_workflows/runner_shared.py
    +++ b/agent_workflows/runner_shared.py
    @@ -18581,6 +18581,40 @@ def expand_selectors(
         sets = manifest.get("sets", {})
         selectors_list = [str(s).strip() for s in selectors]

    +    misused = [
    +        s
    +        for s in selectors_list
    +        if s.lower() in STATUS_SELECTOR_TOKENS and s not in sets
    +    ]
    +    non_status = [
    +        s
    +        for s in selectors_list
    +        if not (s.lower() in STATUS_SELECTOR_TOKENS and s not in sets)
    +    ]
    +    if len(selectors_list) > 1 and misused:
    +        tok = misused[0]
    +        if not non_status:
    +            raise DriverError(
    +                f"'{tok}' is a status selector and must be the only selector. "
    +                "No run was started."
    +            )
    +        others = " ".join(non_status)
    +        if tok.lower() in REVIEW_SELECTOR_TOKENS:
    +            raise DriverError(
    +                f"'{tok}' is a status selector and must be the only selector; "
    +                f"it was combined with: {others}. To review only those, run: "
    +                f"{labels.review_command} {others} "
    +                f"(the same as {labels.command} {others} --action review). "
    +                f"To review everything awaiting review, run: {labels.review_command}. "
    +                "No run was started."
    +            )
    +        raise DriverError(
    +            f"'{tok}' is a status selector and must be the only selector; "
    +            f"it was combined with: {others}. To run every actionable pending IPD, "
    +            f"run: {labels.command} all. To run only the others, run: "
    +            f"{labels.command} {others}. No run was started."
    +        )
    +
         if len(selectors_list) == 1 and selectors_list[0].lower() in (
             "reviews",
             "review",
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Paste the `-v` lines of `python3 -m pytest -o addopts="" -v tests/test_runner_reviews_selector_hint.py` for cases (a) through (h) under both hosts, each `PASSED`. Paste the assertion lines that check for `aw oc review perfopt`, `aw agy review perfopt`, and `--action review`, and the unchanged return values for (f), (g), and (h). Fail if a case or a host is missing.
  - Observed evidence:
    ```text
    tests/test_runner_reviews_selector_hint.py::test_case_a_review_tokens_combined_with_set_refuse[reviews-agy] PASSED [  4%]
    tests/test_runner_reviews_selector_hint.py::test_case_g_non_status_multi_selectors_unchanged[oc] PASSED [  9%]
    tests/test_runner_reviews_selector_hint.py::test_case_a_review_tokens_combined_with_set_refuse[reviews-oc] PASSED [ 13%]
    tests/test_runner_reviews_selector_hint.py::test_case_f_single_status_selectors_unchanged[agy] PASSED [ 18%]
    tests/test_runner_reviews_selector_hint.py::test_case_c_all_combined_with_set_refuses[oc] PASSED [ 22%]
    tests/test_runner_reviews_selector_hint.py::test_case_b_to_review_combined_with_set_refuses_instead_of_filename_match[oc] PASSED [ 27%]
    tests/test_runner_reviews_selector_hint.py::test_case_f_single_status_selectors_unchanged[oc] PASSED [ 31%]
    tests/test_runner_reviews_selector_hint.py::test_case_e_multiple_status_tokens_only_refuse[agy] PASSED [ 36%]
    tests/test_runner_reviews_selector_hint.py::test_case_h_exact_set_named_reviews_unchanged[agy] PASSED [ 40%]
    tests/test_runner_reviews_selector_hint.py::test_case_c_all_combined_with_set_refuses[agy] PASSED [ 45%]
    tests/test_runner_reviews_selector_hint.py::test_case_a_review_tokens_combined_with_set_refuse[REVIEWS-agy] PASSED [ 50%]
    tests/test_runner_reviews_selector_hint.py::test_case_a_review_tokens_combined_with_set_refuse[review-oc] PASSED [ 59%]
    tests/test_runner_reviews_selector_hint.py::test_case_d_status_token_second_refuses[agy] PASSED [ 63%]
    tests/test_runner_reviews_selector_hint.py::test_case_d_status_token_second_refuses[oc] PASSED [ 68%]
    tests/test_runner_reviews_selector_hint.py::test_case_g_non_status_multi_selectors_unchanged[agy] PASSED [ 72%]
    tests/test_runner_reviews_selector_hint.py::test_case_h_exact_set_named_reviews_unchanged[oc] PASSED [ 77%]
    tests/test_runner_reviews_selector_hint.py::test_case_a_review_tokens_combined_with_set_refuse[REVIEWS-oc] PASSED [ 81%]
    tests/test_runner_reviews_selector_hint.py::test_case_e_multiple_status_tokens_only_refuse[oc] PASSED [ 90%]
    tests/test_runner_reviews_selector_hint.py::test_case_b_to_review_combined_with_set_refuses_instead_of_filename_match[agy] PASSED [ 95%]
    tests/test_runner_reviews_selector_hint.py::test_case_a_review_tokens_combined_with_set_refuse[review-agy] PASSED [100%]
    ============================== 22 passed in 0.59s ==============================
    ```
    Assertion lines in `tests/test_runner_reviews_selector_hint.py`:
    ```python
    # case (a), lines 91-97:
    if host_mod is oc_runipd:
        assert "aw oc review perfopt" in msg
        assert "aw oc run perfopt --action review" in msg
    else:
        assert "aw agy review perfopt" in msg
        assert "aw agy run perfopt --action review" in msg
    assert f"{review_cmd} perfopt (the same as {cmd} perfopt --action review)" in msg
    # case (f), lines 171-178:
    assert host_mod.expand_selectors(_base_manifest(), ["reviews"]) == [
        "aaa111",
        "bbb222",
    ]
    assert host_mod.expand_selectors(_base_manifest(), ["all"]) == [
        "aaa111",
        "bbb222",
    ]
    # case (g), lines 186-189:
    assert host_mod.expand_selectors(_base_manifest(), ["perfopt", "docs"]) == [
        "aaa111",
        "bbb222",
    ]
    # case (h), lines 197-199:
    assert host_mod.expand_selectors(
        _base_manifest(include_reviews_set=True), ["reviews", "perfopt"]
    ) == ["ccc333", "aaa111"]
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Paste the same run's lines for both CLI tests, each `PASSED`, and the assertion lines for return code 2, the host review command, the two absent old messages, and the absent `runs` directory.
  - Observed evidence:
    ```text
    tests/test_runner_reviews_selector_hint.py::test_cli_combined_reviews_and_set_refuses_cleanly[oc] PASSED [ 54%]
    tests/test_runner_reviews_selector_hint.py::test_cli_combined_reviews_and_set_refuses_cleanly[agy] PASSED [ 86%]
    ```
    Assertion lines in `tests/test_runner_reviews_selector_hint.py` (lines 228-232):
    ```python
    assert rc == 2, combined
    assert f"{review_cmd} perfopt" in combined, combined
    assert "No IPD plan, Set, or file matching" not in combined, combined
    assert "Ambiguous filename selector" not in combined, combined
    assert not (repo / ".aw" / "records" / "runs").exists()
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Paste `git diff -- CHANGELOG.md` showing exactly one added `- Fixed:` line under `## 2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state`, with no em or en dash in it. Paste the summary line of `python3 -m pytest -o addopts="" -q tests/test_runner_shared.py tests/test_agy_runipd_cli.py tests/test_unresolved_selector_near_match.py` with 0 failed and 0 errors, `make typecheck` with 0 errors, and the `aw sanitize --agent` JSONL result record with `"exit": 0` and `"outcome"` not `"fail"` or `"error"`.
  - Observed evidence:
    ```diff
    diff --git a/CHANGELOG.md b/CHANGELOG.md
    index 113c0903b..8d1a247ae 100644
    --- a/CHANGELOG.md
    +++ b/CHANGELOG.md
    @@ -24,6 +24,7 @@ now under way. The direction of the 2.x line (in progress, not all shipped in th

     Major storage-layout boundary. The logical model (D126-D129) was superseded by the PHYSICAL `.aw/` hierarchy specified in `20260810-awphysmig-01-22moq-row81-physical-aw-hierarchy-placement-and-migration.spec.md` (D130, D134-D137), which the framework now implements and has migrated its own repository onto:

    +- Fixed: `aw oc run` and `aw agy run` now refuse a status selector (`reviews`, `review`, `to-review`, `all`) combined with another selector, and print the command to use instead, such as `aw oc review <set>`. Before, the run failed with a misleading "not found" or "ambiguous" message, or silently queued a plan whose filename contained the word.
     - Fixed: `aw checkup` (`checkup.read_ci_status`) now checks for a bare `.yml` or `.yaml` workflow file under `.github/workflows/` before invoking `gh`, returning CI `UNKNOWN` with an actionable reason naming the missing file instead of a raw GitHub API HTTP 404 when the file is absent.
    ```
    Regression pytest summary (`python3 -m pytest -o addopts="" -q tests/test_runner_shared.py tests/test_agy_runipd_cli.py tests/test_unresolved_selector_near_match.py`):
    ```text
    203 passed, 1 skipped in 51.34s
    ```
    `make typecheck`:
    ```text
    python3 -m mypy agent_workflows
    agent_workflows/cli.py:1146: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
    Success: no issues found in 236 source files
    ```
    `aw sanitize --agent`:
    ```json
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11286,"findings":0,"evidence":["leak-scan"],"next":null}
    ```
    Full core suite (`aw suite`):
    ```text
    3168 passed, 1 skipped, 11 warnings in 143.55s (0:02:23)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required. Four E-items: one guard in one function, its tests in one new module, and one changelog line.

Execution contract:
- Approval and open questions: this plan must reach `approved` with all blocking open questions resolved before execution.
- Scope fence: `Scope-Paths` declares `agent_workflows/runner_shared.py`, `tests/test_runner_reviews_selector_hint.py`, `CHANGELOG.md`, and this plan file. Justify any out-of-scope edit with `--scope-reason` and acknowledge any unmodified declared path with `--scope-ack` at finalize; stop only for genuinely unsafe conditions (such as an unresolvable concurrent-edit conflict or missing prerequisite symbols), not for a scope-boundary question.
- Honesty and evidence: paste actual runner and command output into each `V-*` Observed evidence block; never claim a check passed without running it.
- Commits and push: execute inside an isolated worktree, commit path-scoped through `aw commit 90rar-toj28 -- <paths>`, and never push without an explicit human request.
- Lifecycle transition: every executed plan must complete the `aw ipd finalize 90rar-toj28` lifecycle transition (never hand-roll `git mv` to `.aw/records/plans/executed/`). When run by a runner (`aw oc run` / `aw agy run`), commit the code changes and updated checklist/evidence and leave `aw ipd finalize 90rar-toj28` to the runner; when executed standalone outside a runner, run `aw ipd finalize 90rar-toj28` after all `E-*` and `V-*` items are complete.
