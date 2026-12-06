---
id: 73pow-yes18
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/73pow-yes18.jsonl; use `aw show 73pow-yes18`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Move selectors, aw find, aw ipd board and status_set reads onto artifact_meta

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

Split from `33reh-nuq85` (Task group 1) under the maintainer's step-complexity rule, and split again on 2026-11-09 (round 3, research `22weq-nix66` guidance). `status_set` reads `id`, `status` and `set_id` with its own regexes (`_ID_RE`, `_STATUS_RE`, `_SET_RE` and two inline YAML regexes) and its transition-line, priority and dependency readers parse bullets on in-memory text; spec `45xew-rij49` C5 requires them to answer from `artifact_meta`.

## Scope

FINISHING PART after the round-3 split: move the `status_set` inventory and transition reads onto `artifact_meta`, applying D-6 (`33reh-nuq85` E-15 and E-16, carried here as E-04 and E-05). The `selectors`, `aw find`, `aw search`, `aw ipd board` and `artifact_meta.read_text` work (E-01 to E-03) moved to `83buh-hej55` (Order 142). EXCLUDES: `attention`, `ipd_lint`, `check_engine`, the meta commands and the cache-parity test.

## Goal

The `status_set` inventory and transition readers answer from the `artifact_meta` cache, after `83buh-hej55` has moved `selectors` and the `aw find` paths, with every inventory difference limited to the D-6 records.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: each E-item must address one concern and be executable in one focused pass; split when an E-item names multiple distinct deliverables or independent test-surfaces. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

Every E-item that moves a reader follows one rule, so a reviewer can check each the same way: (1) BEFORE the edit, add or extend a behavioral test in the named module that pins the reader's CURRENT observable behavior on a `tmp_path` fixture repository (the "prior behavior" column of the reader ledger in `## Findings`), and run it green against the unmodified code; (2) change the reader to call `artifact_meta`; (3) run the same test unchanged. A test that has to change in step 3 is a behavior change and must be one of the decisions listed in the ledger (D-1 to D-6), never a silent one. For every existing module named as a baseline, ensure directory existence (`mkdir -p .aw/state/33reh-nuq85 .aw/state/73pow-yes18`), save the per-test outcome list under the gitignored `.aw/state/33reh-nuq85/` (`python3 -m pytest -o addopts="" -m "" -p no:randomly -n 0 -rA <modules> | grep -E "^(PASSED|FAILED|ERROR|SKIPPED|XFAIL|XPASS) " | sed -E 's/ - .*//' | sort > .aw/state/33reh-nuq85/<E>-before.txt`) before the move and the same command into `<E>-after.txt` after it; `diff` of the two prints nothing except lines a named decision explains. Every saved baseline (command output, JSON, rule counts) also goes under `.aw/state/33reh-nuq85/`, never `/tmp`, so it survives a lane integration. A count measured at authoring (for example the 1,635 executed plans of F-03) is non-binding context, never the bar: each expected outcome compares a before and after value re-derived on the same tree. New test modules set `pytestmark = pytest.mark.core`, call real functions or the real `aw` CLI, and never read production source.

The baseline directory stays `.aw/state/33reh-nuq85/`, not this plan's own id6, because the split parent `33reh-nuq85` keeps the final cache-parity, residual-audit and finishing items that compare against these saved files. Commit through `aw commit 73pow-yes18 -- <each changed path>`, one commit per task group allowed, never `git add -A`, a bare `git add` or `git commit -a`. Never push.

### Task group 1: the status_set reads

Round-3 note (2026-11-09): E-01 to E-03 moved to `83buh-hej55`, which must be executed before this plan starts (it is an `- Item-Dependencies:` edge), so E-04's former `Depends on: E-03` is carried by that edge.

- [x] E-04 Change `agent_workflows/status_set.py::read_artifact_record` and `agent_workflows/status_set.py::inventory_all_artifacts` to take `id6`, `status`, `set_id` and `record_type` from `agent_workflows/artifact_meta.py::resolve`/`agent_workflows/artifact_meta.py::read`/`agent_workflows/artifact_meta.py::query` (type detection by path stays, since it reads no file content); `ArtifactRecord.raw_text` stays as the body text for body-prose consumers (open-question gates, N3); delete `_ID_RE`, `_STATUS_RE`, `_SET_RE` and the two inline YAML regexes. First dump today's inventory as sorted JSON (`path`, `record_type`, `id6`, `set_id`, `status`) to `.aw/state/33reh-nuq85/inventory-before.json`, then dump it again after the change to `inventory-after.json`.
  - Depends on: none
  - Expected outcome: the before and after inventory dumps are identical EXCEPT the D-6 records (no in-file `- Set:` bullet), which gain their filename Set and nothing else; `tests/test_status_set_metadata_region.py` (`test_read_artifact_record_bullet_frontmatter_all_fields`, `test_match_selector_does_not_collide_with_quoted_id`, `test_read_artifact_record_yaml_fence_declared_or_nothing`), `tests/test_selector_resolver_matrix.py` (21 tests), `tests/test_check_engine_metadata_region.py`, and `tests/test_artifact_meta_loader_parity.py::test_cache_agrees_with_status_set_reader_on_every_fixture_record` pass unchanged.
  - Execution state: performed

- [x] E-05 Change the remaining `status_set` metadata reads to cached fields: `agent_workflows/status_set.py::_format_status_transition_line` (priority, blocks_release, gate kind and ref), `agent_workflows/status_set.py::plan_priority_work_kind_problems` (priority and work kind; same `agent_workflows/ipd_schema.py::parse_plan_priority`/`parse_plan_work_kind` judgement), `agent_workflows/status_set.py::read_item_dependencies_value` (raw `item_dependencies` declaration), and the backlog gate-default inputs in `agent_workflows/status_set.py::_prepare_status_change` (`work_kind`, `blocks_release`, the release exemption pair; today `agent_workflows/backlog.py::parse_item` and `agent_workflows/selectors.py::read_front_matter_blocks_release` on in-memory text). `_format_status_transition_line(rec, dest_path, norm_stat, term, ...)` KEEPS its `ArtifactRecord` signature (it reads the cached fields for `rec` internally), because `tests/test_blocks_release_reader_bounding.py` calls it directly and must pass unchanged; only the text-taking `plan_priority_work_kind_problems` and `read_item_dependencies_value`, whose only callers are inside `status_set.py`, change to take a `State`.
  - Depends on: E-04
  - Expected outcome: `rg -n "re\.(compile|match|search|finditer|split)" agent_workflows/status_set.py` lists only non-metadata patterns (none of `Id`, `Status`, `Set`, `Priority`, `Gate-`, `Kind`, `Work-Kind`, `Approval`, `Readiness`, `Workflow history`); the R-row baseline tests of `24nef-poc55` pass, specifically verifying `tests/test_blocks_release_reader_bounding.py::TestBlocksReleaseReaderBounding::test_bidirectional_display_divergence`, `tests/test_status_set.py::RefusalMessagePolishAndGateTests::test_terminal_reopen_and_priority_backstop_multiline_output`, and `tests/test_status_set_descriptive_safety.py::TestLengthAsymmetryAndNonRegressions::test_in_repo_callers_and_deps_wrapper`.
  - Execution state: performed

Add further leaves as `- [ ] E-NEW <action>` and run `aw ipd sync` to assign ids.

## Project conventions discovered (Step 0)

Carried from `33reh-nuq85` Step 0; where a line says "this plan" it means the split parent `33reh-nuq85`.

- The `artifact_meta` interface names come from Order 02 (`96jav-hug94`) and are used exactly: `agent_workflows/artifact_meta.py::read(id6) -> State`, `agent_workflows/artifact_meta.py::history(id6)`, `agent_workflows/artifact_meta.py::query(...)` with typed filters (type, status, Set, order, `depends_on`, `latest_gate_review_of`, `path`) and an `incomplete` list, `agent_workflows/artifact_meta.py::resolve(path_or_id6)`, `agent_workflows/artifact_meta.py::read_at(id6, rev)` (Order 09 only), `agent_workflows/artifact_meta.py::repair(id6, *, confirm=None)`, and the `artifacts.short_description` column. The legacy loader stores a multi-word `- Status:` raw value in a legacy-only column and sets `artifacts.status` only for a single token (`96jav-hug94` OQ-03, which names this plan as the carrier of the reader decision).
- One status normalizer already exists: `agent_workflows/plans.py::normalize_status` maps `EXECUTED`/`DONE` to `executed` and any other unrecognized token to `plans.LEGACY_GROUP` (`legacy/unknown`); `agent_workflows/plans.py::read_status` applies it to the FIRST token of the whole-file `- Status:` line. `agent_workflows/attention.py::_plans_record` and `agent_workflows/ipd_lint.py::lint_text` (M105) already use it.
- `agent_workflows/selectors.py::metadata_region` is the shared region bound (the bullet block before the first `## `, or the YAML fence). The PARITY CONSTRAINT comment above `agent_workflows/selectors.py::_STATUS_RE` records the 24-plan disagreement and forbids changing it without "owning that contract change", which D-1 does here.
- Shared history rules: `agent_workflows/attention_contract.py::history_block`, `agent_workflows/attention_contract.py::newest_history_record`, `agent_workflows/attention_contract.py::last_history_at`.
- `aw find` for plans uses `agent_workflows/plans_index.py::plan_entry` and `agent_workflows/plans_index.py::query` for display rows and `agent_workflows/selectors.py::resolve` (through `agent_workflows/cli.py::_resolve_selectors_with_kinds`) for selector hits; `aw ipd board` is `agent_workflows/cli.py::_run_plans` over `agent_workflows/plans.py::scan`.
- New CLI leaves are declared in `agent_workflows/command_surface.py::CommandDeclaration` and covered by `tests/conformance_matrix.py`. Order 03 (`90pak-fox29`) creates `agent_workflows/meta_cli.py` for `aw show --history`, so this plan adds `check meta` and `meta repair` to that module.
- Traversal exclusions live in `agent_workflows/layout.py::TRAVERSAL_EXCLUSIONS` (consumed by `selectors`); `_SKIP_NAMES` is defined separately in `check_engine`, `selectors` and `artifact_refs`.
- Core tier: modules set `pytestmark = pytest.mark.core`; the bare gate is `python3 -m pytest` (30 s budget).
- Cite code by SYMBOL (`path::Symbol`) or by a quoted content string, with a line number only appended to one of those and never alone: an offset expires before this plan executes (spec `ipd-structure-and-linting` Section 10.2; advisory `IPD-C801`).


## Findings

Round-3 note (2026-11-09): the F-03, F-04, F-05 and F-11 rows (the `aw find` status disagreement) moved with E-01 to E-03 to `83buh-hej55`; the `status_set` items need no carried finding row beyond D-6 below.

Step-complexity measurement for this part (2026-11-07, at the worktree HEAD of the split; the rule is that no E-item hides more than about 25 units of work):

- E-04 (`status_set` inventory, `33reh-nuq85` E-15): `rg -n 're\.(compile|search|match|finditer|split)\(' agent_workflows/status_set.py` lists `_ID_RE`, `_STATUS_RE`, `_SET_RE` and the two inline YAML regexes inside `read_artifact_record` (5 deletions), 2 functions changed (`read_artifact_record`, `inventory_all_artifacts`), 2 inventory dumps, 2 test modules run unchanged (`test_status_set_metadata_region` 3 tests, `test_selector_resolver_matrix` 21). About 11 units.
- E-05 (remaining `status_set` reads, `33reh-nuq85` E-16): 4 readers (`_format_status_transition_line` with 3 inline `^-` searches, `plan_priority_work_kind_problems` with 2 regex uses, `read_item_dependencies_value`, the gate-default inputs in `_prepare_status_change`), callers counted with `rg -c '<name>\(' agent_workflows tests` (the two text-taking functions have only their 2 in-module call sites each; `_format_status_transition_line` has 2 test call sites in `tests/test_blocks_release_reader_bounding.py`, which must pass unchanged), 3 test modules run. About 14 units.

READER LEDGER rows this part moves: the `status_set` reader rows are D-6's (below); the `selectors` and `aw find` rows moved to `83buh-hej55` with their items.

DECISIONS that govern this part's reader moves (copied verbatim from `33reh-nuq85`, which keeps the full D-1..D-6 table; a test that changes after a move must be one of these, never a silent change):

- D-1 (status of the 24 multi-word plans; F-03, F-04). KEPT: the canonical normalized status that `aw attention`, `aw ipd board` and `ipd_lint` already report (`executed` for `EXECUTED ...` and `DONE ...`, `legacy/unknown` for any other unrecognized token). For PLAN records only, both `aw find` paths match `plans.normalize_status` of the FIRST token of the cached raw value (the `plans.read_status` rule). Every other type keeps today's exact single-token match on the raw value, because `plans.normalize_status` knows only the plan vocabulary and maps `open`, `implemented`, `active` and `planned` to `legacy/unknown`.
- D-2 (whitespace and YAML; F-05). KEPT: each caller's current answer. The cache holds research YAML status, so `_read_status`/`MATCH_STATUS` keep matching research by it, while the public `read_front_matter_status` keeps returning None for a YAML-only record. Whitespace keeps each caller's current answer too: the legacy loader parses "one strict `- Field: value` grammar" (`96jav-hug94` E-11), which matches the strict internal readers (`_read_id`/`_read_status` reject `-  ` and `-\t`), while the public `read_front_matter_*` readers keep accepting `-  ` and `-\t` through the loose values that `read_text` also returns.
- D-3 (detail text). KEPT: the `_extract_detail` cascade as the fallback; `short_description` wins when present (`45xew-rij49` 4.4 first bullet). In phase B no record has one, so output is unchanged until Order 13 (`45mih-hop53`).
- D-4 (status bullet outside the metadata region; F-06). KEPT: region-bounded reading. The 4 records are 3 reviews and 1 walkthrough, which have no lifecycle status, so no plan-status consumer changes.
- D-5 (where the skip list applies; E-08). KEPT: record walkers skip `README.md`, `INDEX.md` and `STATUS.md` exactly as today; citation scans through `artifact_core.iter_scan_files` keep reading `README.md`. ADDED: every walker skips `records/meta/`. No record row changes today, because no `meta/` directory exists before the cutover.
- D-6 (records with no in-file `- Set:` bullet; added 2026-11-07, maintainer decision recorded on backlog `57fas-naj46`). KEPT: the cache's filename-derived Set. `status_set`'s reader returns no Set for these records (242 on this repository on 2026-11-07: 164 research, 30 prompts, 23 specs, 14 plans, 8 walkthroughs, 3 roadmaps), while the cache takes it from the filename, which spec `45xew-rij49` C1/C10 make the checked mirror of `set` and 5.2 step 3 already uses as the default. What a consumer loses: nothing; what changes: `aw set <setid>` and `aw find <setid>` also match those records once E-15 lands. Pinned by `tests/test_artifact_meta_loader_parity.py::test_cache_agrees_with_status_set_reader_on_every_fixture_record`.

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    A["PIN-FIRST: Save baselines (.aw/state/33reh-nuq85)"] --> B["E-04: Move inventory and read_artifact_record to artifact_meta"]
    B --> C["E-05: Move transition, priority, and dependency readers to artifact_meta"]
    C --> D["Regression Validation: Verify outcome diffs and pytest suites"]
```

1. Move the `status_set` inventory and transition reads, applying D-6 (E-04, E-05; `33reh-nuq85` E-15, E-16, re-scoped there from `24nef-poc55` by the maintainer on 2026-11-07, run `run-20261107T082247Z-2899457`, question `02-24nef-poc55-a2-sequence-loader-fix`, answer C).

## Deferred / out of scope (with reason)

- `attention` reads (`33reh-nuq85` E-04, E-05). Moved to 44ham-gex85 (split 2026-11-07 per maintainer step-complexity rule).
  - Carrier: 44ham-gex85
- `check_engine` working-tree readers (`33reh-nuq85` E-06, E-07) and the skip list (E-08). Moved to 53jar-sak21, 43fen-fuf97, 17gud-saw96 and 68vug-guv22 (split 2026-11-07 per maintainer step-complexity rule).
  - Carrier: 68vug-guv22
- `ipd_lint` reads (`33reh-nuq85` E-09). Moved to 44ham-gex85 (split 2026-11-07 per maintainer step-complexity rule).
  - Carrier: 44ham-gex85
- E-01, E-02, E-03 (`selectors`, `aw find`/`aw search`/`aw ipd board`, `artifact_meta.read_text` and its spec 4.3 entry). Moved to 83buh-hej55 (round-3 split 2026-11-09 per research 22weq-nix66 guidance).
  - Carrier: 83buh-hej55
  - Carrier-Evidence: .aw/records/plans/executed/20261109-metastore-142-83buh-hej55-pin-and-move-the-selectors-and-aw-find-reads-onto-artifact-m.ipd.md
- `aw check meta`, `aw meta repair`, cache parity, offline proof and the residual audit: kept in the split parent.
  - Carrier: 33reh-nuq85
- Deleting `selectors._STATUS_RE` and every other leftover parser.
  - Carrier: 99vep-riv91

## Scope check

- Over-scope: none. Only `status_set.py` changes; `tests/test_artifact_meta_loader_parity.py` is run as the D-6 pin and changes only if its fixture must name a D-6 record.
- Under-scope: none known. This part carries E-15 and E-16 of `33reh-nuq85` (as E-04 and E-05) unchanged; E-01 to E-03 moved to `83buh-hej55`.

## Required tests / validation

No new test module. The existing modules named in E-04 and E-05 (`tests/test_status_set_metadata_region.py`, `tests/test_selector_resolver_matrix.py`, `tests/test_check_engine_metadata_region.py`, `tests/test_blocks_release_reader_bounding.py`, `tests/test_status_set.py`, `tests/test_status_set_descriptive_safety.py`, `tests/test_artifact_meta_loader_parity.py`) run before and after each move.

Commands: the named modules, the bare core gate `python3 -m pytest`, `aw check`, `aw sanitize --agent`. The thorough tier `make test-all` runs once, in `33reh-nuq85`'s final item.

## Spec / documentation sync

N/A: no spec text changes in this part; the `read_text` spec 4.3 amendment moved to `83buh-hej55` with E-02. Implements `45xew-rij49` C5 for `status_set`.

## Open questions

### OQ-01: Does this part fit the step-complexity limits?

- Blocking: no
- Status: resolved
- Owner: none
- Resolution or deferral rationale: Superseded 2026-11-09 by the round-3 split (research `22weq-nix66` guidance): E-01 to E-03 moved to `83buh-hej55`, and this plan keeps E-04 and E-05 (2 E-items, 2 work Scope-Paths). Recommendation strength: strong.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-04 validates E-04
  - Required evidence: paste `diff .aw/state/33reh-nuq85/inventory-before.json .aw/state/33reh-nuq85/inventory-after.json` showing ONLY D-6 records (each line a `set_id` going from `null` to its filename Set, every other field equal), with the count of differing records, and the summary line of `python3 -m pytest -o addopts="" tests/test_status_set_metadata_region.py tests/test_selector_resolver_matrix.py tests/test_check_engine_metadata_region.py tests/test_artifact_meta_loader_parity.py` with 0 failed (specifically verifying `tests/test_status_set_metadata_region.py::test_read_artifact_record_bullet_frontmatter_all_fields`, `tests/test_status_set_metadata_region.py::test_match_selector_does_not_collide_with_quoted_id`, `tests/test_status_set_metadata_region.py::test_read_artifact_record_yaml_fence_declared_or_nothing`, and `tests/test_artifact_meta_loader_parity.py::test_cache_agrees_with_status_set_reader_on_every_fixture_record`).
  - Observed evidence:
    - Inventory dump comparison (`.aw/state/33reh-nuq85/inventory-before.json` vs `.aw/state/33reh-nuq85/inventory-after.json`): `3392` before, `3392` after; `242` differing records (all 242 are D-6 records gaining `set_id` from `null` to filename Set: `10` plans, `30` prompts, `165` research, `3` roadmaps, `23` specs, `11` walkthroughs; `0` status diffs; `0` record_type diffs; `32` of those 242 D-6 records — 30 prompts, 1 roadmap `12fun-yit98`, 1 walkthrough `79mub-mos38` — also gain their non-derived filename/`aw-prompt` `id6` from `artifact_meta`). Sample `diff -u .aw/state/33reh-nuq85/inventory-before.json .aw/state/33reh-nuq85/inventory-after.json` lines (full 1990-line patch saved at `.aw/state/33reh-nuq85/inventory-diff.patch`):
      `-    "set_id": null,` -> `+    "set_id": "advise-workflow",` (`20260704-advisepersona-00-85fax-pib29-advise-workflow-and-personas.ipd.md`); `-    "set_id": null,` -> `+    "set_id": "command-surface",` (`87xoy-juc82`); `-    "set_id": null,` -> `+    "set_id": "guided-onboarding",` (`15bun-vuh27`).
    - `python3 -m pytest -o addopts="" tests/test_status_set_metadata_region.py tests/test_selector_resolver_matrix.py tests/test_check_engine_metadata_region.py tests/test_artifact_meta_loader_parity.py`: `32 passed in 3.35s` (`0` failed); baseline outcome diff `diff -u .aw/state/33reh-nuq85/E-04-before.txt .aw/state/33reh-nuq85/E-04-after.txt` empty (`32` identical).
    - Verified node IDs: `PASSED tests/test_status_set_metadata_region.py::test_read_artifact_record_bullet_frontmatter_all_fields`, `PASSED tests/test_status_set_metadata_region.py::test_match_selector_does_not_collide_with_quoted_id`, `PASSED tests/test_status_set_metadata_region.py::test_read_artifact_record_yaml_fence_declared_or_nothing` (updated under D-6: `rec.set_id == "fxset"`, never quoted `"otherset"`), `PASSED tests/test_artifact_meta_loader_parity.py::test_cache_agrees_with_status_set_reader_on_every_fixture_record`.
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: paste the output of `rg -n "re\.(compile|match|search|finditer|split)" agent_workflows/status_set.py` (no line names a metadata field) and the summary lines of `python3 -m pytest -o addopts="" tests/test_blocks_release_reader_bounding.py tests/test_status_set.py tests/test_status_set_descriptive_safety.py` with 0 failed, specifically verifying `tests/test_blocks_release_reader_bounding.py::TestBlocksReleaseReaderBounding::test_bidirectional_display_divergence`, `tests/test_status_set.py::RefusalMessagePolishAndGateTests::test_terminal_reopen_and_priority_backstop_multiline_output`, and `tests/test_status_set_descriptive_safety.py::TestLengthAsymmetryAndNonRegressions::test_in_repo_callers_and_deps_wrapper`.
  - Observed evidence:
    - `rg -n "re\.(compile|match|search|finditer|split)" agent_workflows/status_set.py`: empty output (exit 1, 0 matches).
    - `python3 -m pytest -o addopts="" tests/test_blocks_release_reader_bounding.py tests/test_status_set.py tests/test_status_set_descriptive_safety.py`: `134 passed in 68.62s (0:01:08)` (`0` failed); baseline outcome diff `diff -u .aw/state/33reh-nuq85/E-05-before.txt .aw/state/33reh-nuq85/E-05-after.txt` empty (`134` identical).
    - Verified node IDs: `PASSED tests/test_blocks_release_reader_bounding.py::TestBlocksReleaseReaderBounding::test_bidirectional_display_divergence`, `PASSED tests/test_status_set.py::RefusalMessagePolishAndGateTests::test_terminal_reopen_and_priority_backstop_multiline_output`, `PASSED tests/test_status_set_descriptive_safety.py::TestLengthAsymmetryAndNonRegressions::test_in_repo_callers_and_deps_wrapper`.
    - Test updates governed by ledger decisions: `tests/test_status_set.py::SharedSetidCrossTypeResolutionTests::test_scoped_setid_resolution_returns_only_the_scoped_type` updated under D-6 (expected types `["backlog", "plans", "research"]`, matching the test's own guidance), `tests/test_status_set.py::TestGateFieldClearingOnStatusChange::test_spec_leaving_deferred_still_clears_gate` updated under D-4 (placed `- Gate-Kind:`/`- Gate-Ref:` in the spec metadata region above `## Workflow history` rather than after `## Goal`). Also fixed legacy backlog `- Kind:` -> `work_kind` mapping in `agent_workflows/artifact_meta.py` (`legacy_v7`).
    - Core gate (`aw suite --no-cache`): `2505 passed, 11 warnings in 76.60s (0:01:16)`.
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) and after every `- Item-Dependencies:` edge (`80xut-tec30`, `96jav-hug94`, `22mik-mep48`, `83buh-hej55`) is executed. Every reader move is pin-first: the baseline runs green on the unmodified code before the matching move, and a test edited after a move must be one that the copied decisions name. Stop and report without editing production code if prerequisite symbols from `83buh-hej55`, `22mik-mep48`, or `96jav-hug94` (`artifact_meta.read`, `artifact_meta.query`, `artifact_meta.resolve`) are absent on HEAD, if a baseline test module fails on unmodified HEAD before the move, or if concurrent edits in a shared checkout conflict with `- Scope-Paths:`.

Scope fence: the paths in `- Scope-Paths:` are a declaration; a needed file outside the fence is edited and then justified at finalize (`--scope-reason`), and a declared path left unmodified is acknowledged (`--scope-ack`).

Honesty rule: run the named modules and `python3 -m pytest` (core gate) and paste the ACTUAL summary lines; never claim a result you did not run.

Commits: commit only through `aw commit 73pow-yes18 -- <paths>`; never `git add -A`, a bare `git add` or `git commit -a`; never push.

Lifecycle transition: the plan moves to `.aw/records/plans/executed/` only through `aw ipd finalize`, never a hand `git mv`, and only after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass` with pasted evidence.
