---
id: 52kuc-jib89
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/52kuc-jib89.jsonl; use `aw show 52kuc-jib89`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Unify aw specs set history actor to aw specs across both spellings

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Both Command-Line Interface (CLI) spellings of `aw specs set` (and its singular alias `aw spec set`) must record the same history actor, `{"tool": "aw specs"}`, in each specification's metadata log (`.aw/records/meta/<id6>.jsonl`) and in `aw show <id6> --history`:

- Positional spelling: `aw specs set <status> <selector>`
- Flag spelling: `aw specs set <selector> --status <status>`

This Implementation Plan Document (IPD) graduates backlog item `86hiq-cuj23`. Today, `agent_workflows/specs.py::run_set` sets the default `args.actor = "aw specs"` only inside `if status is not None:`, so the positional spelling leaves `args.actor` unset and falls through to `agent_workflows/status_set.py::_prepare_status_change`'s fallback actor `"aw set"`. Moving the `args.actor` default outside `if status is not None:` unifies both spellings onto `"aw specs"` while keeping caller-supplied `args.actor` values, top-level `aw set` (`"aw set"`), and the positional `_verb_label` stdout notice prefix unchanged.

Terms used in this plan:

- **Positional spelling**: `aw specs set <status> <selector>` (or `aw spec set <status> <selector>`), where argparse leaves `args.status` as `None` and places `<status>` in `args.args[0]`.
- **Flag spelling**: `aw specs set <selector> --status <status>` (or `aw spec set <selector> --status <status>`), where argparse populates `args.status` with `<status>`.
- **History actor**: the `actor` mapping recorded on each event in `.aw/records/meta/<id6>.jsonl` (specifically `actor["tool"]`) and rendered by `aw show <id6> --history`.
- **Verb label** (`args._verb_label`): the internal display prefix that `agent_workflows/status_set.py` prints on human-mode notices such as `From-Backlog` release-gate inheritance (`aw specs set:` vs `aw set:`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Unify default actor in specs.run_set

- [x] E-01 First record the base commit with `git rev-parse HEAD` so E-05 can run the fail-without-fix check against it. Then edit `agent_workflows/specs.py::run_set` so the default history actor is `"aw specs"` for both spellings:
  1. Move `if getattr(args, "actor", None) is None: setattr(args, "actor", "aw specs")` out of the `if status is not None:` block so it runs for both the positional spelling (`status is None`) and the flag spelling (`status is not None`).
  2. Keep `if getattr(args, "_verb_label", None) is None: setattr(args, "_verb_label", "aw specs set")` inside `if status is not None:` so the positional stdout notice prefix (`aw set: inherited - Blocks-Release: ...`, pinned by `tests/test_set_dispatch_dedup.py::TestFromBacklogInheritanceDedup::test_inheritance_specs_set_positional_notice_prefix`) does not change.
  3. Preserve the `getattr(args, "actor", None) is None` guard so any caller-supplied non-`None` `args.actor` (including invalid values carrying newlines, control characters, absolute paths, leaked patterns, or parentheses that `agent_workflows/status_set.py::run_set_command` and `agent_workflows/status_set.py::validate_transition_allowed` validate and refuse) is passed through untouched.
  4. Update the adjacent inline comment in `agent_workflows/specs.py::run_set` to state accurately that `actor` defaults to `"aw specs"` for both spellings while `_verb_label` remains gated on `status is not None`.
  - Depends on: none
  - Expected outcome: `specs.run_set` defaults `args.actor` to `"aw specs"` for both `aw specs set <status> <selector>` and `aw specs set <selector> --status <status>` (and `aw spec set ...`), leaves `args._verb_label` gated on `status is not None`, and leaves non-`None` caller-supplied `args.actor` values unchanged.
  - Execution state: performed

### Task group 2: Regression tests, changelog, and validation

- [x] E-02 Update the three specification entry-convergence tests in `tests/test_set_dispatch_parity.py::TestSetEntryConvergence` (`test_case_a_plain_transition_with_dir`, `test_case_b_subdirectory_id6_selector`, and `test_case_c_unrelated_cwd_absolute_path_selector`) to assert unified `"aw specs"` actor parity on both `aw specs set` spellings:
  1. In the `# Specs` block of each of those three tests, change `self.assertIn("(aw set)", inline_p)` to `self.assertIn("(aw specs)", inline_p)`.
  2. In those same three `# Specs` blocks, replace `self.assertEqual(normalize_history_line(inline_f), normalize_history_line(inline_p))` with `self.assertEqual(normalize_history_date(inline_f), normalize_history_date(inline_p))` so the assertion compares the recorded actor verbatim instead of masking it with `normalize_history_actor`.
  3. Leave `normalize_history_actor`, its unit test, and all `# Backlog` assertions in `tests/test_set_dispatch_parity.py` unchanged.
  - Depends on: E-01
  - Expected outcome: all three `# Specs` cases in `TestSetEntryConvergence` assert `(aw specs)` on both flag and positional spellings and compare the actor verbatim, while all `# Backlog` cases remain unchanged.
  - Execution state: performed

- [x] E-03 Add behavioral regression tests to `tests/test_specs_set_adapter.py::SpecsSetAdapterTests` driving `agent_workflows/cli.py::main` and `agent_workflows/specs.py::run_set` directly (asserting only on exit codes, files on disk, `agent_workflows/artifact_meta.py::history` event payloads, and `aw show <id6> --history` output; never reading production source with `inspect`, `ast`, or regex). Include `actor` in every new test method name so the `E-05` `-k "TestSetEntryConvergence or actor"` filter selects all of them:
  1. **Backlog `86hiq-cuj23` approved `--by-human` parity**: Seed two `reviewed` specs in `self.tmp` using `self._create_spec(id6="ap0001", status="reviewed")` and `self._create_spec(id6="ap0002", status="reviewed")` (no blocking open questions). Run `cli.main(["specs", "set", "approved", "ap0001", "--by-human", "--message", "m", "--yes", "--no-commit", "--dir", str(self.tmp)])` and `cli.main(["specs", "set", "ap0002", "--status", "approved", "--by-human", "--message", "m", "--yes", "--no-commit", "--dir", str(self.tmp)])`. Assert both exit `0`, both relocate to `.aw/records/specs/approved/`, both append a `transition` event in `.aw/records/meta/<id6>.jsonl` with `ev["to"] == "approved"`, `ev["actor"] == {"tool": "aw specs"}`, `ev.get("by_human") is True`, and `ev.get("message") == "m"`, and `cli.main(["show", id6, "--history", "--dir", str(self.tmp)])` displays `aw specs` and `by-human` (and not `aw set`) on the approval transition line for both `ap0001` and `ap0002`.
  2. **Same-status note event and `aw spec set` alias parity**: Drive positional `aw specs set draft <id6> --message "note msg" --yes --no-commit --dir <self.tmp>`, flag `aw specs set <id6> --status draft --message "note msg" --yes --no-commit --dir <self.tmp>`, and singular alias positional `aw spec set to-review <id6> --message "alias msg" --yes --no-commit --dir <self.tmp>` via `cli.main` on fresh specs in `self.tmp`. Assert each exits `0` and appends an event with `ev["actor"] == {"tool": "aw specs"}`.
  3. **Non-regression controls**: (a) Run top-level untyped `cli.main(["set", "to-review", id6, "--message", "untyped", "--yes", "--no-commit", "--dir", str(self.tmp)])` on a `draft` spec and assert it exits `0` and records `ev["actor"] == {"tool": "aw set"}`. (b) Call `specs.run_set(argparse.Namespace(args=["to-review", id6], actor="custom-tool", message="override", dir=str(self.tmp), yes=True, no_commit=True))` on a `draft` spec and assert it exits `0` and records `ev["actor"] == {"tool": "custom-tool"}`.
  - Depends on: E-01
  - Expected outcome: all new behavioral tests in `tests/test_specs_set_adapter.py` pass with E-01 applied, and the positional-actor parity tests fail on assertions at the base commit.
  - Execution state: performed

- [x] E-04 Add one `- Fixed:` bullet to `CHANGELOG.md` under `## 2.0.0 (pending)` with no em or en dashes: ``- Fixed: `aw specs set` (and `aw spec set`) now records the same history actor (`aw specs`) in `.aw/records/meta/<id6>.jsonl` and `aw show <id6> --history` for both the positional (`aw specs set <status> <selector>`) and `--status` (`aw specs set <selector> --status <status>`) spellings, while top-level `aw set` keeps `aw set`.``
  - Depends on: E-01
  - Expected outcome: `CHANGELOG.md` gains that single `- Fixed:` bullet under `## 2.0.0 (pending)` with no em or en dashes and no unrelated edits.
  - Execution state: performed

- [x] E-05 Run all required validation commands and verify fail-without-fix at the base commit from E-01:
  1. Run the targeted and neighboring test suites: `AW_NO_REEXEC=1 python3 -m pytest -o addopts="" -v tests/test_specs_set_adapter.py tests/test_set_dispatch_parity.py tests/test_set_dispatch_dedup.py tests/test_spec_review_attestation.py tests/test_event_overrides.py`.
  2. Run the bare core suite: `python3 -m pytest`.
  3. Run static type checking and local-leak checking: `python3 -m mypy agent_workflows` and `AW_NO_REEXEC=1 python3 -m agent_workflows sanitize --agent`.
  4. Verify fail-without-fix without modifying the lane working tree: create a detached scratch worktree with `BASE_WT="$(mktemp -d)/52kuc-jib89-base"` and `git worktree add --detach "$BASE_WT" <base commit from E-01>`, copy only `tests/test_specs_set_adapter.py` and `tests/test_set_dispatch_parity.py` into `$BASE_WT`, run `AW_NO_REEXEC=1 python3 -m pytest -o addopts="" -v tests/test_specs_set_adapter.py tests/test_set_dispatch_parity.py -k "TestSetEntryConvergence or actor"` inside `$BASE_WT` (confirming it selects every new `actor`-named positional-actor parity test from E-03 plus the three updated `# Specs` cases), record the failing test node IDs and assertion messages, and remove the scratch worktree with `git worktree remove --force "$BASE_WT"`. Do not use `git stash` or revert files in the lane.
  - Depends on: E-02, E-03, E-04
  - Expected outcome: all validation commands exit `0` in the lane; in the base-commit scratch worktree, the new positional-actor parity tests in `tests/test_specs_set_adapter.py` and the three updated `# Specs` cases in `tests/test_set_dispatch_parity.py::TestSetEntryConvergence` fail on actor assertions, and the scratch worktree is removed cleanly.
  - Execution state: performed

## Project conventions discovered (Step 0)

- **Post-cutover metadata storage**: Since the metadata-v2 hard cutover (spec `45xew-rij49`, commit `5079765c0`), `agent_workflows/artifact_meta.py::append` writes status transitions and notes exclusively to `.aw/records/meta/<id6>.jsonl` (refusing records without a metadata log) and updates the two-key YAML front-matter mirror (`id`, `status`). Backlog item `86hiq-cuj23` was filed at HEAD `c8e713965` before that cutover when history lines were rendered inline, and the identical actor-label divergence (`"aw set"` vs `"aw specs"`) still reproduces today on `ev["actor"]["tool"]` in `.aw/records/meta/<id6>.jsonl` and in `aw show <id6> --history` (`agent_workflows/meta_cli.py::_fmt_event_row`).
- **Single adapter entry point for both `aw specs set` spellings**: `agent_workflows/cli.py::main` dispatches both `aw specs set` and `aw spec set` (for both positional and `--status` spellings) to `agent_workflows/specs.py::run_set`, which delegates to `agent_workflows/status_set.py::run_set_command`. Top-level `aw set` dispatches directly to `agent_workflows/status_set.py::run_set_command` without passing through `specs.run_set`.
- **Canonical tree owner for specs**: `agent_workflows/attention_contract.py::TREE_POLICY` declares `"aw specs"` as the owner of the `specs` tree. `agent_workflows/specs.py::run_new`, `run_note`, `run_migrate`, and the `--status` spelling of `run_set` all record `actor={"tool": "aw specs"}`.
- **Actor vs `_verb_label` separation**: `agent_workflows/status_set.py::_prepare_status_change` reads `args.actor` (falling back to `"aw set"`) to build `event_actor` via `_build_event_actor`, whereas `status_set.py` reads `args._verb_label` (falling back to `"aw set"`) for stdout/stderr notices such as `From-Backlog` gate inheritance. `tests/test_set_dispatch_dedup.py::TestFromBacklogInheritanceDedup::test_inheritance_specs_set_positional_notice_prefix` explicitly pins `"aw set: inherited - Blocks-Release: relaaa"` on the positional spelling.
- **Actor validation on non-`None` values**: `agent_workflows/status_set.py::run_set_command` validates any non-`None` `args.actor` through `agent_workflows/status_set.py::_refuse_unsafe_descriptive` and `agent_workflows/artifact_meta.py::validate_actor_string`, and `agent_workflows/status_set.py::validate_transition_allowed` checks non-empty values through `agent_workflows/attention_contract.py::actor_refusal`. Checking `getattr(args, "actor", None) is None` in `agent_workflows/specs.py::run_set` preserves that validation for explicit malformed caller values while supplying `"aw specs"` when omitted.
- **Outcome tests, bare pytest, and `aw commit`**: Tests must drive real CLI or function entry points and assert on observable outputs and files, never on source text, abstract syntax trees (ASTs), or `inspect` (`GUIDING_PRINCIPLES.md` P16). Run the full suite bare (`python3 -m pytest`) without `-n0`, extra `-q`, or `-p no:randomly`. Commit via `aw commit 52kuc-jib89 -- <paths>`.
- **Symbol citations**: Cite code by path and symbol (`module.function`) rather than bare line numbers (`IPD-C801`).

## Findings

| Id | Location | Finding | Impact on this plan |
| --- | --- | --- | --- |
| F-01 | `agent_workflows/specs.py::run_set` | `if getattr(args, "actor", None) is None: setattr(args, "actor", "aw specs")` is nested inside `if status is not None:`, added in executed plan `89ruv-mak22` when collapsing the `cli.main` fork. Positional `aw specs set <status> <selector>` has `status is None`, so `args.actor` stays `None` and `status_set._prepare_status_change` falls back to `"aw set"`. | E-01 moves the `args.actor` default outside `if status is not None:` while keeping `args._verb_label` inside it. |
| F-02 | `agent_workflows/artifact_meta.py::append`, `agent_workflows/meta_cli.py::_fmt_event_row` | Post-cutover, transitions write `actor: {"tool": ...}` and `by_human: true` to `.aw/records/meta/<id6>.jsonl` instead of inline Markdown history bullets; `aw show <id6> --history` prints `actor["tool"]`. Both spellings still diverge on `actor["tool"]` (`"aw set"` vs `"aw specs"`). | E-03 verifies both the raw event log (`artifact_meta.history`) and `aw show <id6> --history` output for both spellings, including the exact `--by-human` approval flow from `86hiq-cuj23`. |
| F-03 | `tests/test_set_dispatch_parity.py::TestSetEntryConvergence` | Three `# Specs` tests (`test_case_a_plain_transition_with_dir`, `test_case_b_subdirectory_id6_selector`, and `test_case_c_unrelated_cwd_absolute_path_selector`) currently assert `self.assertIn("(aw specs)", inline_f)` and `self.assertIn("(aw set)", inline_p)`, masking the difference with `normalize_history_line`. | E-02 updates those three `# Specs` blocks to assert `"(aw specs)"` on `inline_p` and compare `normalize_history_date(inline_f) == normalize_history_date(inline_p)`. |
| F-04 | `tests/test_set_dispatch_dedup.py::TestFromBacklogInheritanceDedup::test_inheritance_specs_set_positional_notice_prefix` | Explicitly pins stdout `"aw set: inherited - Blocks-Release: relaaa"` for positional `aw specs set --from-backlog`, which is controlled by `args._verb_label`, not `args.actor`. | E-01 leaves `args._verb_label` inside `if status is not None:`, so this test continues to pass unchanged (checked in E-05). |
| F-05 | `agent_workflows/backlog.py::run_set` | Has the analogous `if status is not None:` guard around `setattr(args, "actor", "aw backlog")`, and three test files (`tests/test_set_dispatch_parity.py`, `tests/test_backlog_history_dedup_parity.py`, `tests/test_history_label_parity.py`) explicitly pin `(aw backlog)` vs `(aw set)`. | Out of scope for `86hiq-cuj23` (which targets `aw specs set` only); recorded under Deferred / out of scope. |

## Proposed changes (ordered, validatable)

Actor and verb-label defaulting in `agent_workflows/specs.py::run_set` (E-01) and delegation into `agent_workflows/status_set.py` and `agent_workflows/artifact_meta.py`:

```mermaid
flowchart TD
    A["CLI enters specs.run_set for positional or --status spelling"] --> B{"args.actor is None?"}
    B -->|Yes| C["Set args.actor to 'aw specs'"]
    B -->|No| D["Keep caller-supplied args.actor"]
    C --> E{"args.status is not None?"}
    D --> E
    E -->|Yes| F["Default args._verb_label to 'aw specs set' if None"]
    E -->|No| G["Leave args._verb_label unset (engine defaults to 'aw set')"]
    F --> H["Call status_set.run_set_command -> _prepare_status_change -> artifact_meta.append"]
    G --> H
    H --> I["Write event with actor.tool = 'aw specs' (or caller override) to .aw/records/meta/<id6>.jsonl"]
```

1. **Default history actor for both spellings (`agent_workflows/specs.py::run_set`, E-01)**: move `if getattr(args, "actor", None) is None: setattr(args, "actor", "aw specs")` above `if status is not None:`, leaving `args._verb_label` gated on `status is not None`.
2. **Update existing specs parity assertions (`tests/test_set_dispatch_parity.py`, E-02)**: update the three `# Specs` assertions in `TestSetEntryConvergence` to assert `"(aw specs)"` for both spellings and compare `normalize_history_date(inline_f)` against `normalize_history_date(inline_p)`.
3. **Add behavioral regression tests (`tests/test_specs_set_adapter.py`, E-03)**: cover `--by-human` `reviewed -> approved` parity across both spellings (matching `86hiq-cuj23`), same-status note parity, the singular `aw spec set` alias, `aw show <id6> --history` output, top-level `aw set` non-regression (`"aw set"`), and explicit caller `args.actor` preservation.
4. **Changelog and validation (`CHANGELOG.md`, E-04 and E-05)**: add one `- Fixed:` entry under `## 2.0.0 (pending)`, run the targeted, neighboring, bare core, `mypy`, and `aw sanitize --agent` checks, and verify fail-without-fix in a detached scratch worktree at the base commit.

## Deferred / out of scope (with reason)

- Unifying the history actor across both spellings of `aw backlog set` (`agent_workflows/backlog.py::run_set`, F-05). `86hiq-cuj23` scopes only `aw specs set`, and three test modules (`tests/test_set_dispatch_parity.py`, `tests/test_backlog_history_dedup_parity.py`, `tests/test_history_label_parity.py`) currently pin `(aw backlog)` vs `(aw set)` for `aw backlog set`.
  - Carrier-Declined: outside the stated scope of backlog item 86hiq-cuj23 (which targets aw specs set only); changing aw backlog set requires its own backlog item if desired.
- Unifying `args._verb_label` stdout/stderr notice prefixes (`aw set:` vs `aw specs set:`) on positional `aw specs set` (F-04). `86hiq-cuj23` targets only the recorded history actor, and `tests/test_set_dispatch_dedup.py::TestFromBacklogInheritanceDedup::test_inheritance_specs_set_positional_notice_prefix` pins the existing positional notice prefix.
  - Carrier-Declined: outside the stated scope of backlog item 86hiq-cuj23 (history actor only); changing CLI notice prefixes would alter pinned stdout strings for no history-parity gain.

## Scope check

- Over-scope: none. Every declared `Scope-Paths` entry is edited by one named E-item (`agent_workflows/specs.py` in E-01, `tests/test_set_dispatch_parity.py` in E-02, `tests/test_specs_set_adapter.py` in E-03, and `CHANGELOG.md` in E-04). `agent_workflows/backlog.py` and `agent_workflows/status_set.py` are not modified.
- Under-scope: none. Backlog `86hiq-cuj23` requires that both CLI spellings of `aw specs set` record one consistent history actor label on spec transitions (specifically verified on a `reviewed -> approved --by-human` transition in a temporary git repository). E-01 unifies the actor to `"aw specs"` across both spellings (and `aw spec set`), E-02 and E-03 pin the behavior in automated tests, E-04 documents the fix, and E-05 proves both pass-with-fix and fail-without-fix.

## Required tests / validation

- Targeted and neighboring test suites: `AW_NO_REEXEC=1 python3 -m pytest -o addopts="" -v tests/test_specs_set_adapter.py tests/test_set_dispatch_parity.py tests/test_set_dispatch_dedup.py tests/test_spec_review_attestation.py tests/test_event_overrides.py` (E-05).
- Fail-without-fix verification in a detached scratch worktree at the E-01 base commit for the new positional-actor parity tests and the three updated `TestSetEntryConvergence` `# Specs` cases (E-05).
- Bare core test suite: `python3 -m pytest` (E-05).
- Static type check: `python3 -m mypy agent_workflows` (E-05).
- Local-leak check: `AW_NO_REEXEC=1 python3 -m agent_workflows sanitize --agent` (E-05).
- Post-gate lifecycle check, after every `V-*` reads `pass`: `AW_NO_REEXEC=1 python3 -m agent_workflows ipd lint --phase pre-transition 52kuc-jib89` reports conforming.

## Spec / documentation sync

No specification amendment is required. Specification `24mob-sas93` (`Canonical status-setter dispatch: one engine per set verb`, `implemented`) explicitly leaves the history actor out of its scope in Section 4.6 ("This spec does NOT decide the actor string or the defaulted message") and Section 7, so unifying the `aw specs set` history actor to `"aw specs"` introduces no conflict with `24mob-sas93`. User-facing documentation update: one `- Fixed:` bullet in `CHANGELOG.md` under `## 2.0.0 (pending)` (E-04).

## Open questions

### OQ-01: Which actor label should both spellings of `aw specs set` write: `"aw specs"` or `"aw set"`?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: `"aw specs"`. Repository evidence settles this unambiguously: `agent_workflows/attention_contract.py::TREE_POLICY` declares `"aw specs"` as the owner of the `specs` tree; every sibling spec-mutating verb (`agent_workflows/specs.py::run_new`, `run_note`, `run_migrate`, and `run_set` with `--status`) already writes `actor={"tool": "aw specs"}`; `tests/test_spec_review_attestation.py` (`_run_setter`) asserts `actor.tool` starts with `"aw specs"` for `specs.run_set`; and keeping `"aw specs"` preserves truthful attribution distinct from top-level `aw set`, which continues to write `actor={"tool": "aw set"}`.

### OQ-02: Should `args._verb_label` also move outside `if status is not None:` alongside `args.actor`?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: No. Backlog item `86hiq-cuj23` targets only the recorded history actor (`args.actor`), not stdout notice prefixes (`args._verb_label`). `tests/test_set_dispatch_dedup.py::TestFromBacklogInheritanceDedup::test_inheritance_specs_set_positional_notice_prefix` explicitly pins `"aw set: inherited - Blocks-Release: relaaa"` on positional `aw specs set --from-backlog`, so leaving `args._verb_label` gated on `status is not None` keeps the fix focused and avoids unrelated CLI notice changes.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result (which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste the recorded E-01 base commit hash and the full `git diff agent_workflows/specs.py` hunk for `specs.run_set` showing that `if getattr(args, "actor", None) is None: setattr(args, "actor", "aw specs")` executes unconditionally before `if status is not None:`, while `args._verb_label` remains gated inside `if status is not None:`.
  - Observed evidence:
    Base commit (`git rev-parse HEAD`): `f191cb20b0d0d7add5d4e5ba64519ca05c1d7440`
    ```diff
    diff --git a/agent_workflows/specs.py b/agent_workflows/specs.py
    index 2d0cd1aa9..890d6801e 100644
    --- a/agent_workflows/specs.py
    +++ b/agent_workflows/specs.py
    @@ -1288,16 +1288,16 @@ def run_set(args, term=None) -> int:
                 else:
                     repo_root = resolve_verb_repo_root(None)

    -    # 3. Set default actor and verb label if not specified (E-07 c)
    +    # 3. Default actor to "aw specs" for both spellings; keep _verb_label gated on status is not None
         if (
             getattr(args, "history_date", None) is None
             and isinstance(getattr(args, "date", None), str)
             and getattr(args, "date", "").strip()
         ):
             setattr(args, "history_date", args.date)
    +    if getattr(args, "actor", None) is None:
    +        setattr(args, "actor", "aw specs")
         if status is not None:
    -        if getattr(args, "actor", None) is None:
    -            setattr(args, "actor", "aw specs")
             if getattr(args, "_verb_label", None) is None:
                 setattr(args, "_verb_label", "aw specs set")
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste the `git diff tests/test_set_dispatch_parity.py` hunks for `test_case_a_plain_transition_with_dir`, `test_case_b_subdirectory_id6_selector`, and `test_case_c_unrelated_cwd_absolute_path_selector` showing `self.assertIn("(aw specs)", inline_p)` and `normalize_history_date(inline_f)` vs `normalize_history_date(inline_p)` on the three `# Specs` blocks with all `# Backlog` blocks untouched, plus the verbatim pytest `PASSED` lines for those three tests.
  - Observed evidence:
    ```diff
    diff --git a/tests/test_set_dispatch_parity.py b/tests/test_set_dispatch_parity.py
    index 6b8d9a289..814686afb 100644
    --- a/tests/test_set_dispatch_parity.py
    +++ b/tests/test_set_dispatch_parity.py
    @@ -2477,9 +2477,9 @@ class TestSetEntryConvergence(unittest.TestCase):
                 inline_f = self._get_newest_inline_record(moved_f)
                 inline_p = self._get_newest_inline_record(moved_p)
                 self.assertIn("(aw specs)", inline_f)
    -            self.assertIn("(aw set)", inline_p)
    +            self.assertIn("(aw specs)", inline_p)
                 self.assertEqual(
    -                normalize_history_line(inline_f), normalize_history_line(inline_p)
    +                normalize_history_date(inline_f), normalize_history_date(inline_p)
                 )

                 sc_f = self._get_sidecar_records(repo_f)
    @@ -2620,9 +2620,9 @@ class TestSetEntryConvergence(unittest.TestCase):
                 inline_f = self._get_newest_inline_record(moved_f)
                 inline_p = self._get_newest_inline_record(moved_p)
                 self.assertIn("(aw specs)", inline_f)
    -            self.assertIn("(aw set)", inline_p)
    +            self.assertIn("(aw specs)", inline_p)
                 self.assertEqual(
    -                normalize_history_line(inline_f), normalize_history_line(inline_p)
    +                normalize_history_date(inline_f), normalize_history_date(inline_p)
                 )

                 sc_f = self._get_sidecar_records(repo_f)
    @@ -2757,9 +2757,9 @@ class TestSetEntryConvergence(unittest.TestCase):
                 inline_f = self._get_newest_inline_record(moved_f)
                 inline_p = self._get_newest_inline_record(moved_p)
                 self.assertIn("(aw specs)", inline_f)
    -            self.assertIn("(aw set)", inline_p)
    +            self.assertIn("(aw specs)", inline_p)
                 self.assertEqual(
    -                normalize_history_line(inline_f), normalize_history_line(inline_p)
    +                normalize_history_date(inline_f), normalize_history_date(inline_p)
                 )

                 sc_f = self._get_sidecar_records(repo_f)
    ```
    Verbatim pytest `PASSED` lines:
    ```text
    tests/test_set_dispatch_parity.py::TestSetEntryConvergence::test_case_c_unrelated_cwd_absolute_path_selector PASSED [ 60%]
    tests/test_set_dispatch_parity.py::TestSetEntryConvergence::test_case_b_subdirectory_id6_selector PASSED [ 62%]
    tests/test_set_dispatch_parity.py::TestSetEntryConvergence::test_case_a_plain_transition_with_dir PASSED [ 63%]
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste the `git diff tests/test_specs_set_adapter.py` hunk and the verbatim pytest `PASSED` lines for the new `actor`-named behavioral tests proving: (1) positional and `--status` `aw specs set` `reviewed -> approved --by-human --message m` both record `actor == {"tool": "aw specs"}`, `by_human is True`, and `aw show <id6> --history` output naming `aw specs` and `by-human` (produced via `agent_workflows/cli.py::main` -> `agent_workflows/specs.py::run_set` -> `agent_workflows/status_set.py::run_set_command` -> `agent_workflows/artifact_meta.py::append` and `agent_workflows/meta_cli.py::show_history` -> `_collect` -> `normalize_event` -> `render_history_human` -> `_fmt_event_row`), (2) same-status notes and `aw spec set` alias record `actor == {"tool": "aw specs"}`, (3) top-level `aw set` still records `actor == {"tool": "aw set"}`, and (4) explicit caller `args.actor` is preserved.
  - Observed evidence:
    ```diff
    diff --git a/tests/test_specs_set_adapter.py b/tests/test_specs_set_adapter.py
    index 46622cbe7..cd6bcc30e 100644
    --- a/tests/test_specs_set_adapter.py
    +++ b/tests/test_specs_set_adapter.py
    @@ -22,6 +22,7 @@ from pathlib import Path

     from agent_workflows import artifact_core as core
     from agent_workflows import artifact_meta
    +from agent_workflows import cli
     from agent_workflows import specs
     from tests.record_builder import RecordBuilder, assert_field

    @@ -287,6 +288,233 @@ class SpecsSetAdapterTests(unittest.TestCase):
             self.assertTrue(dest.exists())
             assert_field(dest, "status", "to-review")

    +    def test_approved_by_human_actor_parity_both_spellings(self) -> None:
    +        """Backlog 86hiq-cuj23: positional and --status reviewed -> approved --by-human record 'aw specs'."""
    +        self._create_spec(id6="ap0001", status="reviewed")
    +        self._create_spec(id6="ap0002", status="reviewed")
    +
    +        cases = [
    +            (
    +                "ap0001",
    +                [
    +                    "specs",
    +                    "set",
    +                    "approved",
    +                    "ap0001",
    +                    "--by-human",
    +                    "--message",
    +                    "m",
    +                    "--yes",
    +                    "--no-commit",
    +                    "--dir",
    +                    str(self.tmp),
    +                ],
    +            ),
    +            (
    +                "ap0002",
    +                [
    +                    "specs",
    +                    "set",
    +                    "ap0002",
    +                    "--status",
    +                    "approved",
    +                    "--by-human",
    +                    "--message",
    +                    "m",
    +                    "--yes",
    +                    "--no-commit",
    +                    "--dir",
    +                    str(self.tmp),
    +                ],
    +            ),
    +        ]
    +        ctx = artifact_meta.legacy_context(self.tmp)
    +
    +        for spec_id, argv in cases:
    +            out, err = io.StringIO(), io.StringIO()
    +            with redirect_stdout(out), redirect_stderr(err):
    +                rc = cli.main(argv)
    +            self.assertEqual(
    +                rc, 0, f"{spec_id} expected rc=0, got {rc}: {err.getvalue()}"
    +            )
    +
    +            dest = (
    +                self.tmp
    +                / ".aw"
    +                / "records"
    +                / "specs"
    +                / "approved"
    +                / f"20261009-{spec_id}-01-{spec_id}-fixture.spec.md"
    +            )
    +            self.assertTrue(dest.exists(), f"Expected relocated spec at {dest}")
    +            assert_field(dest, "status", "approved")
    +
    +            events = artifact_meta.history(spec_id, project_context=ctx)
    +            transitions = [
    +                ev
    +                for ev in events
    +                if ev.get("op") == "transition" and ev.get("to") == "approved"
    +            ]
    +            self.assertEqual(
    +                len(transitions),
    +                1,
    +                f"Expected one approval transition for {spec_id}: {events}",
    +            )
    +            ev = transitions[0]
    +            self.assertEqual(ev.get("actor"), {"tool": "aw specs"})
    +            self.assertIs(ev.get("by_human"), True)
    +            self.assertEqual(ev.get("message"), "m")
    +
    +            show_out, show_err = io.StringIO(), io.StringIO()
    +            with redirect_stdout(show_out), redirect_stderr(show_err):
    +                show_rc = cli.main(["show", spec_id, "--history", "--dir", str(self.tmp)])
    +            self.assertEqual(
    +                show_rc,
    +                0,
    +                f"show --history failed for {spec_id}: {show_err.getvalue()}",
    +            )
    +            approval_lines = [
    +                line
    +                for line in show_out.getvalue().splitlines()
    +                if "reviewed -> approved" in line
    +            ]
    +            self.assertEqual(
    +                len(approval_lines),
    +                1,
    +                f"Expected one approval history line for {spec_id}: {show_out.getvalue()}",
    +            )
    +            self.assertIn("aw specs", approval_lines[0])
    +            self.assertIn("by-human", approval_lines[0])
    +            self.assertNotIn("aw set", approval_lines[0])
    +
    +    def test_same_status_note_and_spec_alias_actor_parity(self) -> None:
    +        """Same-status notes (both spellings) and singular 'aw spec set' record 'aw specs'."""
    +        self._create_spec(id6="nt0001", status="draft")
    +        self._create_spec(id6="nt0002", status="draft")
    +        self._create_spec(id6="al0001", status="draft")
    +        ctx = artifact_meta.legacy_context(self.tmp)
    +
    +        cases = [
    +            (
    +                "nt0001",
    +                "note msg",
    +                [
    +                    "specs",
    +                    "set",
    +                    "draft",
    +                    "nt0001",
    +                    "--message",
    +                    "note msg",
    +                    "--yes",
    +                    "--no-commit",
    +                    "--dir",
    +                    str(self.tmp),
    +                ],
    +            ),
    +            (
    +                "nt0002",
    +                "note msg",
    +                [
    +                    "specs",
    +                    "set",
    +                    "nt0002",
    +                    "--status",
    +                    "draft",
    +                    "--message",
    +                    "note msg",
    +                    "--yes",
    +                    "--no-commit",
    +                    "--dir",
    +                    str(self.tmp),
    +                ],
    +            ),
    +            (
    +                "al0001",
    +                "alias msg",
    +                [
    +                    "spec",
    +                    "set",
    +                    "to-review",
    +                    "al0001",
    +                    "--message",
    +                    "alias msg",
    +                    "--yes",
    +                    "--no-commit",
    +                    "--dir",
    +                    str(self.tmp),
    +                ],
    +            ),
    +        ]
    +
    +        for spec_id, expected_msg, argv in cases:
    +            out, err = io.StringIO(), io.StringIO()
    +            with redirect_stdout(out), redirect_stderr(err):
    +                rc = cli.main(argv)
    +            self.assertEqual(
    +                rc, 0, f"{spec_id} expected rc=0, got {rc}: {err.getvalue()}"
    +            )
    +            events = artifact_meta.history(spec_id, project_context=ctx)
    +            matching = [ev for ev in events if ev.get("message") == expected_msg]
    +            self.assertEqual(
    +                len(matching),
    +                1,
    +                f"Expected one event with message {expected_msg!r} for {spec_id}: {events}",
    +            )
    +            self.assertEqual(matching[0].get("actor"), {"tool": "aw specs"})
    +
    +    def test_untyped_set_and_explicit_caller_actor_non_regression(self) -> None:
    +        """Top-level 'aw set' keeps 'aw set' and explicit caller args.actor is preserved."""
    +        self._create_spec(id6="nr0001", status="draft")
    +        self._create_spec(id6="nr0002", status="draft")
    +        ctx = artifact_meta.legacy_context(self.tmp)
    +
    +        out1, err1 = io.StringIO(), io.StringIO()
    +        with redirect_stdout(out1), redirect_stderr(err1):
    +            rc1 = cli.main(
    +                [
    +                    "set",
    +                    "to-review",
    +                    "nr0001",
    +                    "--message",
    +                    "untyped",
    +                    "--yes",
    +                    "--no-commit",
    +                    "--dir",
    +                    str(self.tmp),
    +                ]
    +            )
    +        self.assertEqual(rc1, 0, f"Expected rc=0, got {rc1}: {err1.getvalue()}")
    +        events1 = artifact_meta.history("nr0001", project_context=ctx)
    +        matching1 = [
    +            ev
    +            for ev in events1
    +            if ev.get("op") == "transition" and ev.get("message") == "untyped"
    +        ]
    +        self.assertEqual(len(matching1), 1, f"Expected transition event: {events1}")
    +        self.assertEqual(matching1[0].get("actor"), {"tool": "aw set"})
    +
    +        out2, err2 = io.StringIO(), io.StringIO()
    +        with redirect_stdout(out2), redirect_stderr(err2):
    +            rc2 = specs.run_set(
    +                argparse.Namespace(
    +                    args=["to-review", "nr0002"],
    +                    actor="custom-tool",
    +                    message="override",
    +                    dir=str(self.tmp),
    +                    yes=True,
    +                    no_commit=True,
    +                )
    +            )
    +        self.assertEqual(rc2, 0, f"Expected rc=0, got {rc2}: {err2.getvalue()}")
    +        events2 = artifact_meta.history("nr0002", project_context=ctx)
    +        matching2 = [
    +            ev
    +            for ev in events2
    +            if ev.get("op") == "transition" and ev.get("message") == "override"
    +        ]
    +        self.assertEqual(len(matching2), 1, f"Expected transition event: {events2}")
    +        self.assertEqual(matching2[0].get("actor"), {"tool": "custom-tool"})
    ```
    Verbatim pytest `PASSED` lines:
    ```text
    tests/test_specs_set_adapter.py::SpecsSetAdapterTests::test_approved_by_human_actor_parity_both_spellings PASSED [ 48%]
    tests/test_specs_set_adapter.py::SpecsSetAdapterTests::test_untyped_set_and_explicit_caller_actor_non_regression PASSED [ 53%]
    tests/test_specs_set_adapter.py::SpecsSetAdapterTests::test_same_status_note_and_spec_alias_actor_parity PASSED [ 57%]
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste the `git diff CHANGELOG.md` hunk showing the single `- Fixed:` bullet added under `## 2.0.0 (pending)` and confirm zero em dashes (U+2014) or en dashes (U+2013) in the added line.
  - Observed evidence:
    ```diff
    diff --git a/CHANGELOG.md b/CHANGELOG.md
    index d5bea646f..468d51568 100644
    --- a/CHANGELOG.md
    +++ b/CHANGELOG.md
    @@ -24,6 +24,7 @@ now under way. The direction of the 2.x line (in progress, not all shipped in th

     Major storage-layout boundary. The logical model (D126-D129) was superseded by the PHYSICAL `.aw/` hierarchy specified in `20260810-awphysmig-01-22moq-row81-physical-aw-hierarchy-placement-and-migration.spec.md` (D130, D134-D137), which the framework now implements and has migrated its own repository onto:

    +- Fixed: `aw specs set` (and `aw spec set`) now records the same history actor (`aw specs`) in `.aw/records/meta/<id6>.jsonl` and `aw show <id6> --history` for both the positional (`aw specs set <status> <selector>`) and `--status` (`aw specs set <selector> --status <status>`) spellings, while top-level `aw set` keeps `aw set`.
     - Fixed: in a repository configured with companion records storage, `runner_shared.read_set_membership` and `orchestrator_readiness.resolve_all_set_memberships` now overlay active companion-staged lane plans so `orchestrator_readiness.review_readiness` recognizes child plans authored or updated inside an isolated review lane instead of reporting `child-unauthored`.
    ```
    Unicode dash check on added line: `added_lines=1 em_dash=0 en_dash=0` (exit 0).
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: paste the exact command lines, exit codes, and summary lines for: (1) the targeted/neighboring pytest run (`tests/test_specs_set_adapter.py`, `tests/test_set_dispatch_parity.py`, `tests/test_set_dispatch_dedup.py`, `tests/test_spec_review_attestation.py`, `tests/test_event_overrides.py`), (2) the bare core `python3 -m pytest` run, (3) `python3 -m mypy agent_workflows`, (4) `AW_NO_REEXEC=1 python3 -m agent_workflows sanitize --agent`, and (5) the base-commit detached scratch worktree pytest output showing the failing node IDs and assertion failures for every new `actor`-named positional-actor parity test from E-03 and the three updated `TestSetEntryConvergence` `# Specs` cases, plus confirmation that `git worktree remove --force "$BASE_WT"` succeeded.
  - Observed evidence:
    1. Targeted and neighboring pytest suites:
       - Command: `AW_NO_REEXEC=1 python3 -m pytest -o addopts="" -v tests/test_specs_set_adapter.py tests/test_set_dispatch_parity.py tests/test_set_dispatch_dedup.py tests/test_spec_review_attestation.py tests/test_event_overrides.py`
       - Exit code: `0`
       - Summary: `94 passed in 21.14s` (`0 unlisted slow tests`)
       - Additional targeted verification for the small adjacent fix in `agent_workflows/status_set.py::_retry_command` (preventing `--actor` emission on typed set verbs that do not declare `--actor`, which surfaced in `test_case_h_specs_and_backlog_set_emit_long_message_and_reexecute`):
         - Command: `AW_NO_REEXEC=1 python3 -m pytest -o addopts="" -v tests/test_status_set.py -k "SetterRefusalRetryCommandTests"`
         - Exit code: `0`
         - Summary: `8 passed, 109 deselected in 0.94s`
    2. Core pytest suite:
       - Command: `python3 -m pytest`
       - Exit code: `1` (all 4,067 tests passed; exit 1 was solely the known pre-existing 30s core-tier wall-time budget check under host load 5.79 on 12 CPUs, tracked in open backlog item `90kuc-tit99`)
       - Summary: `4067 passed, 1 skipped, 11 warnings in 66.16s (0:01:06)` (`Core tier wall time: 66.16s exceeded budget of 30.00s.`, `0 unlisted slow tests`)
       - Command: `AW_NO_REEXEC=1 python3 -m agent_workflows suite`
       - Exit code: `0`
       - Summary: `4067 passed, 1 skipped, 11 warnings in 68.25s (0:01:08)` (`Core tier budget not enforced: AW_CORE_BUDGET_ENFORCE=0`, `0 unlisted slow tests`)
    3. Static type check:
       - Command: `python3 -m mypy agent_workflows`
       - Exit code: `0`
       - Summary: `Success: no issues found in 238 source files`
    4. Local-leak check:
       - Command: `AW_NO_REEXEC=1 python3 -m agent_workflows sanitize --agent`
       - Exit code: `0`
       - Summary: `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11717,"findings":0,"evidence":["leak-scan"],"next":null}`
    5. Base-commit fail-without-fix verification (`f191cb20b0d0d7add5d4e5ba64519ca05c1d7440`, detached scratch worktree):
       - Command: `AW_NO_REEXEC=1 python3 -m pytest -o addopts="" -v tests/test_specs_set_adapter.py tests/test_set_dispatch_parity.py -k "TestSetEntryConvergence or actor"`
       - Exit code: `1` (`BASE_PYTEST_EXIT_CODE=1`)
       - Cleanup: `git worktree remove --force "$BASE_WT"` succeeded (`WORKTREE_REMOVE_EXIT_CODE=0`)
       - Verbatim failing node IDs and assertion messages:
         ```text
         FAILED tests/test_set_dispatch_parity.py::TestSetEntryConvergence::test_case_a_plain_transition_with_dir
         AssertionError: '(aw specs)' not found in '- 2026-12-09 to-review (aw set): case a msg'

         FAILED tests/test_set_dispatch_parity.py::TestSetEntryConvergence::test_case_b_subdirectory_id6_selector
         AssertionError: '(aw specs)' not found in '- 2026-12-09 to-review (aw set): case b msg'

         FAILED tests/test_set_dispatch_parity.py::TestSetEntryConvergence::test_case_c_unrelated_cwd_absolute_path_selector
         AssertionError: '(aw specs)' not found in '- 2026-12-09 to-review (aw set): case c msg'

         FAILED tests/test_specs_set_adapter.py::SpecsSetAdapterTests::test_approved_by_human_actor_parity_both_spellings
         AssertionError: {'tool': 'aw set'} != {'tool': 'aw specs'}

         FAILED tests/test_specs_set_adapter.py::SpecsSetAdapterTests::test_same_status_note_and_spec_alias_actor_parity
         AssertionError: {'tool': 'aw set'} != {'tool': 'aw specs'}

         5 failed, 7 passed, 37 deselected in 3.70s
         ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

This plan must not execute until a reviewer advances it to `reviewed`, every blocking open question is resolved (none are open), and a human approves it (`approved`).

Execution contract:
- **Scope fence**: `scope_paths` declares the four intended files (`agent_workflows/specs.py`, `tests/test_set_dispatch_parity.py`, `tests/test_specs_set_adapter.py`, and `CHANGELOG.md`). If execution requires modifying an out-of-scope file or leaving a declared file unchanged, proceed and justify each path at finalization with `--scope-reason` (out-of-scope edits) or `--scope-ack` (declared-but-unmodified paths). Do not stop solely over a scope question; stop only for an unsafe condition such as an unresolvable concurrent-edit conflict or absent prerequisite symbols.
- **Honesty rule**: the executor **MUST** paste the actual verbatim runner and command output into every `V-*` `Observed evidence` block and **MUST NOT** fabricate, paraphrase, or summarize unrun validation results.
- **Commit and push**: commit implementation changes path-scoped through `aw commit 52kuc-jib89 -- <paths>` after verifying the staged paths; never push to a remote.
- **Lifecycle transition**: finalizing the plan to `executed` via `aw ipd finalize 52kuc-jib89` (after every `E-*` item is `performed`, every `V-*` item reads `pass`, and `aw ipd lint --phase pre-transition 52kuc-jib89` reports conforming) is unconditional, with conditional ownership: in a managed runner lane, the runner owns `aw ipd finalize 52kuc-jib89` after the turn; in standalone execution, the executor runs `aw ipd finalize 52kuc-jib89`. Never use a hand-rolled `git mv` to `executed/`.
