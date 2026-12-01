# IPD: Allow explicitly named records paths in m0001 preflight and include-paths

- Date: 2026-11-30
- Kind: child
- Concern: Rehearsal `5qyba0` (`run-20261130T043438Z-3007337`) showed that `.aw/system/cutover/metastore-docs.cutover.patch` modifies 9 files under `.aw/records/` (7 records `README.md` files plus 2 implemented legacy-timestamp specs). Today `agent_workflows/migrations/m0001_preflight.py::_check_uncommitted_records` unconditionally refuses all 9 paths as `UNCOMMITTED` without `--force`, `agent_workflows/migrations/m0001_metadata_v2.py::normalize_include_paths` and spec `4sd62s` section 5.2 step 7 refuse every path under the records root, and 5 of the 7 patched READMEs produce zero migration operations so `_collect_stageable_paths` never stages them before `_step_4a_write_marker`. This blocks `5qyba0` E-03 and `cxxmyv` E-10 from producing one cutover commit without `--force`.
- Scope: Amend spec `4sd62s` section 5.2 step 1 and step 7, update `m0001_metadata_v2.normalize_include_paths`, `m0001_preflight.check_preflight` / `_check_uncommitted_records`, `m0001_metadata_v2.run`, and `cli.py` `--include-paths` help text so explicitly named non-directory, non-gitignored files under `.aw/records/` (excluding generated `meta/` logs) pass preflight without `--force` and are staged into the single cutover commit before step 4a writes `terminal_commit_marker.json`, while unlisted dirty `.aw/records/` files and `meta/` paths still fail closed. Add behavioral tests in `tests/test_m0001_extra_paths.py` and `tests/test_m0001_preflight.py`.
- Scope-Paths: .aw/records/plans/pending/20261130-metastore-341-0p4b6x-allow-explicitly-named-records-paths-in-m0001-preflight-and.ipd.md, .aw/records/specs/approved/20260925-metastore-01-4sd62s-artifact-metadata-store.spec.md, agent_workflows/migrations/m0001_metadata_v2.py, agent_workflows/migrations/m0001_preflight.py, agent_workflows/cli.py, tests/test_m0001_extra_paths.py, tests/test_m0001_preflight.py
- Item-Dependencies: executed:0zylig
- Status: executed
- Review-Depth: standard
- Readiness: go-pending-approval
- Short-Description: Allow explicitly included .aw/records/ paths (excluding meta/) in m0001 preflight, --include-paths, and spec 4sd62s 5.2
- Work-Kind: bug
- Priority: high
- From-Spec: 4sd62s
- From-Backlog: blnx50
- Blocks-Release: next
- Set: metastore
- Order: 341
- Highest E allocated: 05
- Author: antigravity/gemini
- Id: 0p4b6x

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history

- 2026-12-01 executed (aw agy run model=Gemini-4-Neon-High): aw agy run self-finalize: 0p4b6x verified (set metastore, attempt 2).
- 2026-12-01 approved (aw set): status set to approved
- 2026-12-01 reviewed (aw set): /plan-review: APPROVE WITH REVISIONS APPLIED; PR-001, PR-002, PR-003, PR-004, PR-005
- 2026-12-01 /plan-review (antigravity/claude-opus-5.5): APPROVE WITH REVISIONS APPLIED; PR-001, PR-002, PR-003, PR-004, PR-005
- 2026-12-01 to-review (aw set): Authored review-ready metastore cutover rehearsal prerequisite plan from 5qyba0 findings
- 2026-12-01 draft (antigravity/gemini): created.

## Goal

Enable `aw migrate metadata --apply --include-paths ...` to carry all 9 `.aw/records/` files modified by `.aw/system/cutover/metastore-docs.cutover.patch` (7 records READMEs and 2 implemented specs) into the single cutover commit without `--force`, while continuing to refuse unlisted uncommitted `.aw/records/` modifications and any path under `records_root / "meta"`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: spec amendment

- [x] E-01 Amend spec `4sd62s` (the artifact metadata store spec, `.aw/records/specs/approved/20260925-metastore-01-4sd62s-artifact-metadata-store.spec.md`) in four places. (1) Section 5.2 step 7: `--include-paths` accepts an explicitly named tracked file, or an existing non-ignored file, under the records root. It still refuses a directory, a gitignored file, a path outside the repository, a path neither tracked nor present on disk, and any path at or under the generated event-log directory `records_root / "meta"`. Replace the clause that refuses every path "inside the records root (which the migration itself rewrites)" with the `meta/` refusal. (2) Section 5.2 step 1: the uncommitted-records condition exempts a dirty `.aw/records/` entry only when every path of that entry is named in `--include-paths`. Any dirty entry under `.aw/records/` that is not named still refuses without `--force`, and `--force` still overrides it and reports the override. (3) Section 4.9.6 diagram node `P`: change the label text "uncommitted change under .aw/records" to "uncommitted change under .aw/records not named in --include-paths", so the diagram agrees with step 1. (4) `## 3b. Acceptance criteria` row AC-27: qualify test case (1) so that its uncommitted change under `.aw/records/` is one NOT named in `--include-paths`, and add a case (5): a dirty `.aw/records/` file named in `--include-paths` passes the step-1 preflight without `--force`, while a second, unlisted dirty file in the same run still refuses. Then run `aw specs note .aw/records/specs/approved/20260925-metastore-01-4sd62s-artifact-metadata-store.spec.md --message "0p4b6x E-01: 5.2 step 1 and step 7, 4.9.6 node P and AC-27: --include-paths accepts explicitly named records-root files outside meta/; step-1 UNCOMMITTED exempts only named entries"` so that the spec's `## Workflow history` records the amendment, as earlier plans did (for example the `jq82as E-01` note).
  - Depends on: none
  - Expected outcome: Spec `4sd62s` Section 5.2 step 1, Section 5.2 step 7, the Section 4.9.6 diagram, and AC-27 state the same rule: explicitly named records-root files outside `meta/` are accepted and exempt from the step-1 uncommitted-records refusal, while unlisted dirty records-root files and `meta/` paths still fail closed. The spec's `## Workflow history` carries one new `note (aw specs)` line naming `0p4b6x E-01`.
  - Execution state: performed

### Task group 2: migration preflight and `--include-paths` handling

- [x] E-02 Update `agent_workflows/migrations/m0001_metadata_v2.py::normalize_include_paths`, `agent_workflows/migrations/m0001_metadata_v2.py::run`, and `agent_workflows/cli.py` (`--include-paths` parser help). In `normalize_include_paths`, replace the blanket `records_root` refusal with a targeted refusal for `records_root / "meta"` (`resolved == meta_res or meta_res in resolved.parents`, where `meta_res` is the resolved `records_root / "meta"`). Word that refusal so it contains the stable substring `inside the records meta/ directory` (for example `f"{text}: inside the records meta/ directory, whose event logs the migration itself writes"`), because the E-04 test asserts it. Explicitly named tracked or existing non-ignored files under `records_root` (both non-record READMEs and convertible records) are then accepted and reach `_collect_stageable_paths` before `_step_4a_write_marker`. Update the `normalize_include_paths` docstring, which today says the paths must lie "outside the records root", to state the `meta/` rule. In `m0001_metadata_v2.run`, pass `allowed_uncommitted=included` to the step-1 `m0001_preflight.check_preflight` call. Leave `_resume_applying_journal` unchanged: it already calls `check_preflight` with `skip_uncommitted=True`. Update the `--include-paths` help string in `agent_workflows/cli.py` so it no longer says a records-root path is refused and instead says a path under the records `meta/` directory is refused.
  - Depends on: E-01
  - Expected outcome: `normalize_include_paths` accepts explicitly named `.aw/records/` files outside `meta/`, refuses `.aw/records/meta/...` with the `inside the records meta/ directory` message, and `run` forwards the validated `included` paths to `check_preflight` as `allowed_uncommitted`. The docstring and the `--include-paths` help text describe the same rule.
  - Execution state: performed

- [x] E-03 Update `agent_workflows/migrations/m0001_preflight.py::check_preflight` and `_check_uncommitted_records` to accept `allowed_uncommitted: Optional[Sequence[str]] = None`. In `_check_uncommitted_records`, run `git status --porcelain -z --untracked-files=all` with the existing pathspecs. `--untracked-files=all` lists each untracked file instead of collapsing a new untracked directory into one `?? dir/` entry that no named file could match. Parse both ordinary `XY path\0` entries and rename/copy `XY new\0old\0` entries. Porcelain paths are relative to the git root that produced them (the repository root, or the companion records git root). Convert each to an absolute path by joining it to that resolved git root, and compare it with the absolute paths `repo_path.resolve() / p` for each `p` in `allowed_uncommitted`. Never compare bare relative strings: a companion-root entry such as `src/feature.py` must not match a repository path of the same text, so in the companion case no entry is exempt. Exempt an entry only when every path in that entry is in the allowed set; any other entry is "unlisted". When every dirty entry is exempt, record no `UNCOMMITTED` failure and no override. When an unlisted entry remains, the `UNCOMMITTED` failure (without `--force`) or the override detail and warning (with `--force`) name only the unlisted entries. Update the module docstring's condition 2 to describe the exemption.
  - Depends on: E-02
  - Expected outcome: Dirty `.aw/records/` files explicitly named in `--include-paths` pass the step-1 preflight without `--force`, while any unlisted dirty `.aw/records/` file still fails closed with `UNCOMMITTED`, and the refusal or override text names only the unlisted entries.
  - Execution state: performed

### Task group 3: behavioral tests and validation

- [x] E-04 Update `tests/test_m0001_extra_paths.py` and `tests/test_m0001_preflight.py` with behavioral tests that drive `m0001_metadata_v2.run`, the `aw migrate metadata` CLI, or `m0001_preflight.check_preflight` and assert on exit codes, raised messages, staged and committed content, and the step-4a marker. The tests must prove: (1) an existing, non-ignored file under `.aw/records/meta/` named in `--include-paths` is refused with the `inside the records meta/ directory` message (the file exists, so the `meta/` rule and not the missing-file rule refuses it); in `test_include_paths_are_inert_without_apply_and_bad_paths_refuse_before_writing`, replace the legacy executed-plan path and its `"inside the records root"` assertion with this `meta/` case, keeping the other bad-path assertions; (2) a dirty `.aw/records/` README that produces zero migration operations and a dirty convertible legacy-timestamp record that the migration renames, both named in `--include-paths`, pass the dry run and `--apply` without `--force`; the one migration commit contains the README with exactly the dirty bytes, removes the old record path, and contains the renamed, converted record whose body still carries the dirty edit (place that edit in body prose above `## Workflow history`, which the conversion removes); and the marker's `tree_id` equals `git write-tree` of the staged tree (run with `commit=False`, as `test_extra_path_staged_after_the_marker_is_refused_by_the_installed_hooks` does, then commit through the installed hooks), which proves both paths were staged before `_step_4a_write_marker`; (3) with one dirty `.aw/records/` file named and a second dirty `.aw/records/` file not named, the run refuses with `UNCOMMITTED` without `--force`, the message names the unlisted file and not the named one, and with `--force` the `UNCOMMITTED` override detail names only the unlisted file; (4) through `check_preflight(..., allowed_uncommitted=...)`: a staged rename under `.aw/records/` passes only when both its new and old paths are named and refuses when only the new path is named, and a new untracked file inside a new untracked `.aw/records/` subdirectory passes when that file is named.
  - Depends on: E-03
  - Expected outcome: The tests for cases (1) to (4) pass in both modules, and each case asserts the outcome named above (refusal message, exemption, staged and committed bytes, marker tree, or override detail).
  - Execution state: performed

- [x] E-05 Run `python3 -m pytest tests/test_m0001_extra_paths.py tests/test_m0001_preflight.py tests/test_m0001_roundtrip.py tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py` and then the bare core test suite (`python3 -m pytest`). Verify both cutover patches still apply cleanly against `HEAD` and no regressions were introduced.
  - Depends on: E-04
  - Expected outcome: All targeted suites, both cutover patch guard suites, and the bare core test suite exit 0.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `.aw/system/cutover/metastore-docs.cutover.patch` modifies 9 paths inside `.aw/records/`: 7 `README.md` files (`backlog`, `plans`, `prompts`, `releases`, `reviews`, `specs`, `walkthroughs`) and 2 implemented legacy-timestamp specs (`20260726-1340-01-ipd-spec.spec.md`, `20260802-1904-01-ipd-structure-and-linting.spec.md`).
- `agent_workflows/migrations/m0001_metadata_v2.py::run` already validates `include_paths` via `normalize_include_paths` before calling `m0001_preflight.check_preflight`, so the normalized allowlist is available in step 1 without changing phase ordering.
- For the 2 patched implemented specs, `_stage_scratch` copies working-tree bytes into scratch before step-3 rename and step-4 conversion; `_collect_stageable_paths` deduplicates `rename_rm` (`src`) with `include_paths` via `seen`, and `git add -A` stages both the removal of the old path and addition of the renamed/converted path cleanly.
- No cutover patch modifies `agent_workflows/migrations/m0001_preflight.py`, `tests/test_m0001_extra_paths.py`, `tests/test_m0001_preflight.py`, or spec `4sd62s`. `agent_workflows/migrations/m0001_metadata_v2.py` has one EOF hunk in `.aw/system/cutover/metastore-code.cutover.patch` (`def rollback(...)`), and `agent_workflows/cli.py` has hunks far away from the `--include-paths` parser definition.
- `tests/test_m0001_extra_paths.py::test_include_paths_are_inert_without_apply_and_bad_paths_refuse_before_writing` currently asserts `"inside the records root"` for a plan path and must be updated to assert the new `meta/` refusal and records-root inclusion contract.
- `agent_workflows/migrations/m0001_metadata_v2.py::_stage_scratch` copies the working-tree records tree into scratch, and `_save_backup_bytes_keyed` saves the pre-apply bytes read from disk. So a named dirty record's edit flows into its conversion, and a rollback restores the dirty bytes rather than the committed ones; the exemption therefore cannot lose a named edit.
- `agent_workflows/migrations/m0001_metadata_v2.py::_resume_applying_journal` calls `check_preflight` with `skip_uncommitted=True`, so a resumed apply needs no `allowed_uncommitted` change.

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `agent_workflows/migrations/m0001_preflight.py::_check_uncommitted_records` | Unconditionally appends `UNCOMMITTED` for any dirty path under `records_root` when `force=False`, blocking all 9 `.aw/records/` files patched by `metastore-docs.cutover.patch`. |
| F-02 | `agent_workflows/migrations/m0001_metadata_v2.py::normalize_include_paths` and spec `4sd62s` Section 5.2 step 7 | Refuses every path under `records_root`, leaving the 5 zero-operation patched READMEs unable to enter `_collect_stageable_paths` even when `--force` is passed. |
| F-03 | `agent_workflows/migrations/m0001_metadata_v2.py::run` | Already invokes `normalize_include_paths` prior to `m0001_preflight.check_preflight`, enabling a clean `allowed_uncommitted=included` hand-off without altering migration order. |

## Proposed changes (ordered, validatable)

1. E-01: Amend spec `4sd62s` Section 5.2 step 1 and step 7, the Section 4.9.6 diagram, and AC-27 for explicitly named records-root paths (excluding `meta/`), and record the amendment with `aw specs note`.
2. E-02: Update `m0001_metadata_v2.normalize_include_paths`, `m0001_metadata_v2.run`, and `cli.py` `--include-paths` help text.
3. E-03: Add `allowed_uncommitted` filtering using `git status --porcelain -z --untracked-files=all` and absolute-path comparison in `m0001_preflight.check_preflight` and `_check_uncommitted_records`.
4. E-04: Update and expand behavioral tests in `tests/test_m0001_extra_paths.py` and `tests/test_m0001_preflight.py`.
5. E-05: Run targeted suites, both cutover patch guards, and the bare core test suite.

```mermaid
flowchart TD
    A["E-01: Amend spec 4sd62s 5.2 steps 1 and 7, 4.9.6, AC-27"] --> B["E-02: normalize_include_paths allows .aw/records/ except meta/"]
    B --> C{"Path under records_root/meta/?"}
    C -->|Yes| D["Refuse run before preflight"]
    C -->|No| E["E-03: _check_uncommitted_records exempts named entries"]
    E --> F{"Any dirty .aw/records/ entry not named in --include-paths?"}
    F -->|"Yes, without --force"| G["Refuse with UNCOMMITTED naming only the unlisted entries"]
    F -->|"Yes, with --force"| O["Report the UNCOMMITTED override for the unlisted entries"]
    O --> H
    F -->|No| H["Stage migration ops + included paths before step 4a marker"]
    H --> I["E-04 & E-05: Behavioral tests & cutover patch guards pass"]
```

## Deferred / out of scope (with reason)

- Preserving inline `Short-Description` and adding cached-only journal reuse (`--describe-limit 0`).
  - Carrier: wej4v0
- Clearing the 21 post-migration `aw check meta` findings.
  - Carrier: n8c11t
- Clearing AC-1, AC-1b, and AC-9 failures in `metastore-acceptance-demo.sh` and the cutover patches.
  - Carrier: i1gsan
- Honoring `terminal_commit_marker.json` in `ipd-status-untooled-gate`, preserving executable file modes in `m0001`, and formatting/linting `metastore-code.cutover.patch` under `ruff v0.4.4`.
  - Carrier: 3xpxrk
- Full clone cutover rehearsal.
  - Carrier: 5qyba0

## Scope check

- Over-scope: none. Only the `--include-paths` allowance, step-1 uncommitted-records exemption, matching spec `4sd62s` text, and tests are touched.
- Under-scope: none. Covers all 9 `.aw/records/` paths in `metastore-docs.cutover.patch` (both non-record READMEs and convertible implemented specs) and keeps `meta/` and unlisted dirty files fail-closed.

## Required tests / validation

- `python3 -m pytest tests/test_m0001_extra_paths.py tests/test_m0001_preflight.py tests/test_m0001_roundtrip.py`
- `python3 -m pytest tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py`
- `python3 -m pytest` (bare core gate)

## Spec / documentation sync

- Updates `.aw/records/specs/approved/20260925-metastore-01-4sd62s-artifact-metadata-store.spec.md` Section 5.2 step 1, Section 5.2 step 7, the Section 4.9.6 diagram node `P`, and acceptance criterion AC-27, and records the amendment with `aw specs note` (E-01). Updates the `normalize_include_paths` docstring and the `agent_workflows/cli.py` `--include-paths` help text (E-02) and the `m0001_preflight` module docstring (E-03). No user-facing README edits are required here: no file under `docs/`, `README.md`, or `CHANGELOG.md` mentions `--include-paths` (checked at review with `grep -rn "include-paths" docs/ README.md CHANGELOG.md .aw/system/`, excluding the cutover patches), and post-cutover README updates remain in `metastore-docs.cutover.patch`.

## Open questions

None open.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff -- .aw/records/specs/approved/20260925-metastore-01-4sd62s-artifact-metadata-store.spec.md` showing (a) the Section 5.2 step 7 text accepting explicitly named records-root files outside `meta/` and refusing `meta/` paths, (b) the Section 5.2 step 1 exemption limited to entries named in `--include-paths`, with unlisted dirty files still refused without `--force`, (c) the updated Section 4.9.6 node `P` label, (d) the AC-27 case (1) qualification and new case (5), and (e) the new `## Workflow history` line `note (aw specs): 0p4b6x E-01: ...`.
  - Observed evidence:
    ```diff
    diff --git a/.aw/records/specs/approved/20260925-metastore-01-4sd62s-artifact-metadata-store.spec.md b/.aw/records/specs/approved/20260925-metastore-01-4sd62s-artifact-metadata-store.spec.md
    index 69cfa4942..76014323d 100644
    --- a/.aw/records/specs/approved/20260925-metastore-01-4sd62s-artifact-metadata-store.spec.md
    +++ b/.aw/records/specs/approved/20260925-metastore-01-4sd62s-artifact-metadata-store.spec.md
    @@ -286,7 +286,7 @@ into the plan's validation evidence.
     | AC-23 | 4.5, 4.5a | The cache schema is the schema in 4.5a, and the toolkit generates it from the registry. | Pasted: (1) a test that compares the table set and the columns of each table with 4.5a; (2) a test that adds a field to the registry, with no other change, and shows that the next read rebuilds the cache and has the new column; (3) `EXPLAIN QUERY PLAN` output that shows an index is used for: `aw find` by status and Set, "which artifacts depend on X", "the latest gate review of X", and "where did this file live" (`artifact_paths(path)`). |
     | AC-24 | 4.2, 4.5a | Dependencies, lineage and actors keep their structure through a migration and a replay. | Pasted: (1) a migration test with each form of `Item-Dependencies` (`executed:`, `exists:`, `state:`, `none`, `unresolved`, and no field). It asserts the parsed conditions and the `dependency_declaration`, and that `none` and "no field" stay different. (2) A test in which the writer refuses an event whose `actor` or `message` contains a session id, an absolute path or a user name, and the leak sanitizer reports it; a relative `path` payload is accepted. (3) a migration retains declared plan Sets, individual origin links and unresolved declarations separately. A declared Set with no individual origin link remains visible, and reverse links with no declaration remain visible. `aw graduation` combines both sources without inventing child links; malformed, duplicate and dangling declarations remain diagnosable. |
     | AC-26 | 4.3 | The next read shows a new, deleted or moved record, with no `aw index rebuild`. | Pasted tests that add a log and an artifact, delete one, and `git mv` one into another disposition directory without `artifact_meta` (as a pull or checkout does). Also replace bytes while preserving size and mtime, add a previously dangling target, and change only the target of a `next` reference. After each change, the next query shows current content and resolution. Include a new nested directory and a directory membership change with restored mtime. |
    -| AC-27 | 5.2 | Each preflight refusal in 5.2 step 1 refuses without `--force`, `--force` overrides each one, and the migration reports every override. `--force` never overrides the worktree refusal; `--force-worktree` overrides only that refusal. | Pasted tests, each in a test repository and each with no files written on a refusal: (1) for each of the three step-1 conditions (uncommitted change under `.aw/records/`, integration lock held by another process, a lane worktree with an unmerged plan change), the dry run refuses and names the condition, and the same run with `--force` continues and its output names the overridden condition; (2) in a linked worktree, the run refuses with `--force` and names `--force-worktree`; (3) in a linked worktree with `--force-worktree` and no sidecar, the run still refuses on the sidecar condition (step 2); (4) `--force-worktree` in the main checkout with an uncommitted record change still refuses on that condition. |
    +| AC-27 | 5.2 | Each preflight refusal in 5.2 step 1 refuses without `--force`, `--force` overrides each one, and the migration reports every override. `--force` never overrides the worktree refusal; `--force-worktree` overrides only that refusal. | Pasted tests, each in a test repository and each with no files written on a refusal: (1) for each of the three step-1 conditions (an uncommitted change under `.aw/records/` not named in `--include-paths`, integration lock held by another process, a lane worktree with an unmerged plan change), the dry run refuses and names the condition, and the same run with `--force` continues and its output names the overridden condition; (2) in a linked worktree, the run refuses with `--force` and names `--force-worktree`; (3) in a linked worktree with `--force-worktree` and no sidecar, the run still refuses on the sidecar condition (step 2); (4) `--force-worktree` in the main checkout with an uncommitted record change still refuses on that condition; (5) a dirty `.aw/records/` file named in `--include-paths` passes the step-1 preflight without `--force`, while a second, unlisted dirty `.aw/records/` file in the same run still refuses without `--force` (and with `--force`, the override names only the unlisted file). |
     | AC-28 | 5.1 | `aw install` starts a pending migration only after a yes answer at a terminal, or with `--migrate`. `-y`/`--yes` never starts one. | Pasted tests on a test repository with a pending migration: (1) at a terminal, answering no leaves every record byte-identical and prints the command that runs the migration; answering yes runs it; (2) with no terminal and no `--migrate`, the install only reports, and every record is byte-identical; (3) `aw install --yes` and `aw install all --yes` leave every record byte-identical and report the pending migration; (4) `aw install --migrate` runs it, and when a step-1 condition is true it still refuses, because `--migrate` adds neither `--force` nor `--force-worktree`. |
    @@ -1725,7 +1725,7 @@ flowchart TD
         Z1 -- yes --> Z2["resume or roll back from the MigrationManager journal; never restart half-applied"]
         Z1 -- no --> PW{"1: running in a linked git worktree, such as a runner lane?"}
         PW -- "yes, without --force-worktree (--force does not override this)" --> R["refuse, name the condition, write nothing"]
    -    PW -- "no, or --force-worktree given and reported" --> P{"1: preflight conditions: uncommitted change under .aw/records, a live run holds the integration lock, a lane has unmerged plan changes"}
    +    PW -- "no, or --force-worktree given and reported" --> P{"1: preflight conditions: uncommitted change under .aw/records not named in --include-paths, a live run holds the integration lock, a lane has unmerged plan changes"}
         P -- "one or more true, without --force" --> R
         P -- "none true, or --force given and each override reported" --> PL["acquire and hold the integration lock if no live run holds it; with --force past a held lock, run without it"]
         PL --> PS{"2: history sidecar present? report its record count"}
    @@ -1806,12 +1806,13 @@ flowchart LR
        the `MigrationManager` journal (5.1). It never starts again from a partly applied state.
     1. PREFLIGHT. The migration refuses to continue if one of these conditions is true. It reports the
        condition that failed.
    -   - The `.aw/records/` tree has uncommitted changes.
    +   - The `.aw/records/` tree has uncommitted changes that are not exempted by `--include-paths`. A dirty `.aw/records/` entry is exempt only when every path of that entry (both the new path and the old path for a rename or copy) is named in `--include-paths`. Any dirty entry under `.aw/records/` that is not named still refuses without `--force`.
        - A live run holds the integration lock.
        - A lane worktree has plan changes that are not merged. The migration lists each such worktree.

        `--force` overrides each of these three conditions (maintainer decision 2026-10-25, OQ-12). The
    -   migration still reports every condition that `--force` overrode. The consequences of each
    +   migration still reports every condition that `--force` overrode (for unlisted uncommitted entries
    +   under `.aw/records/`, naming only the unlisted entries). The consequences of each
        override:
    @@ -1980,15 +1981,16 @@ flowchart LR
        diagnostic refuses `--apply` (AC-16). Then write the stamp `metadata_schema: 2`.
     7. COMMIT. Commit with `aw commit --no-plan` and the migration's own list of paths. The one
        migration commit may also carry the cutover's code, test and documentation changes: `aw migrate
    -   metadata --apply --include-paths <path>...` names each extra repository file explicitly, and the
    +   metadata --apply --include-paths <path>...` names each extra repository file explicitly (including
    +   an explicitly named tracked file, or an existing non-ignored file, under the records root), and the
        migration stages those files together with its own paths BEFORE step 4a writes the terminal-commit
        marker, so the marker's `git write-tree` id covers them and the AC-16 hooks accept the commit
        through the marker without `--force` or `--no-verify`. Every named path is validated before
    -   anything is written: a path outside the repository, inside the records root (which the migration
    -   itself rewrites), a directory, a git-ignored file, or a path neither tracked nor present on disk
    -   refuses the whole run. The list is journaled so a resume stages the same files. Without `--apply`
    -   the argument stages nothing. A path staged AFTER the marker changes the staged tree, so the marker
    -   no longer matches and the hooks refuse the commit.
    +   anything is written: a path outside the repository, a path at or under the generated event-log
    +   directory `records_root / "meta"`, a directory, a git-ignored file, or a path neither tracked nor
    +   present on disk refuses the whole run. The list is journaled so a resume stages the same files.
    +   Without `--apply` the argument stages nothing. A path staged AFTER the marker changes the staged
    +   tree, so the marker no longer matches and the hooks refuse the commit.
    @@ -2429,6 +2431,7 @@ for concurrency.

     ## Workflow history

    +- 2026-12-01 note (aw specs): 0p4b6x E-01: 5.2 step 1 and step 7, 4.9.6 node P and AC-27: --include-paths accepts explicitly named records-root files outside meta/; step-1 UNCOMMITTED exempts only named entries
     - 2026-11-23 note (aw specs): jq82as E-01: add check_staged_log_append(id6) -> list[str] to 4.3 function list
    ```
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: paste `git diff -- agent_workflows/migrations/m0001_metadata_v2.py agent_workflows/cli.py` showing `normalize_include_paths` refusing `records_root / "meta"` with the `inside the records meta/ directory` message while accepting other records-root files, its updated docstring, `run` passing `allowed_uncommitted=included` to `check_preflight`, `_resume_applying_journal` unchanged, and the updated `--include-paths` help text.
  - Observed evidence:
    `_resume_applying_journal` has no diff hunks (unchanged).
    ```diff
    diff --git a/agent_workflows/cli.py b/agent_workflows/cli.py
    index 6d809bb84..88b9fe093 100644
    --- a/agent_workflows/cli.py
    +++ b/agent_workflows/cli.py
    @@ -6107,10 +6107,11 @@ def _build_parser_impl(_only_cmd: Optional[str] = None) -> argparse.ArgumentPars
             nargs="+",
             default=None,
             metavar="PATH",
    -        help="With --apply, also stage these repository files (outside the records root) into the "
    -        "one migration commit, before the step-4a marker records the staged tree, so the cutover's "
    -        "code, test and documentation changes land in the same commit. Each file is named "
    -        "explicitly; a directory, an ignored file or a records-root path is refused.",
    +        help="With --apply, also stage these repository files (including explicitly named files "
    +        "under the records root outside meta/) into the one migration commit, before the step-4a "
    +        "marker records the staged tree, so the cutover's code, test and documentation changes "
    +        "land in the same commit. Each file is named explicitly; a directory, an ignored file or "
    +        "a path under the records meta/ directory is refused.",
         )
         p_migrate_metadata.add_argument(
             "--no-describe",
    diff --git a/agent_workflows/migrations/m0001_metadata_v2.py b/agent_workflows/migrations/m0001_metadata_v2.py
    index 9e37c80cd..84da3f780 100644
    --- a/agent_workflows/migrations/m0001_metadata_v2.py
    +++ b/agent_workflows/migrations/m0001_metadata_v2.py
    @@ -1154,10 +1154,11 @@ def normalize_include_paths(
         """Validate ``--include-paths`` and return them as sorted repo-relative POSIX paths.

         Spec 4sd62s 5.2 step 7: the one migration commit may also carry explicitly named extra
    -    paths (the cutover's code, test and documentation changes). Each must be a file (or a
    -    tracked file's deletion) inside the repository, not git-ignored, and outside the records
    -    root that the migration itself rewrites. Raises ``PreflightGateError`` naming every bad
    -    path before anything is written.
    +    paths (the cutover's code, test, and documentation changes, including explicitly named
    +    files under the records root outside ``meta/``). Each must be a file (or a tracked
    +    file's deletion) inside the repository, not git-ignored, and not at or under the
    +    generated ``records_root / "meta"`` event-log directory. Raises ``PreflightGateError``
    +    naming every bad path before anything is written.
         """
         if not include_paths:
             return []
    @@ -1168,9 +1169,9 @@ def normalize_include_paths(
             repo_resolved = repo_path
         eff_records = records_root or project_context.project_records_dir(repo_path)
         try:
    -        records_resolved: Optional[Path] = eff_records.resolve()
    +        meta_res: Optional[Path] = (eff_records.resolve() / "meta").resolve()
         except OSError:
    -        records_resolved = None
    +        meta_res = None

         problems: List[str] = []
         accepted: List[str] = []
    @@ -1191,15 +1192,13 @@ def normalize_include_paths(
             if rel in ("", ".") or rel == ".git" or rel.startswith(".git/"):
                 problems.append(f"{text}: not a repository file")
                 continue
    -        if records_resolved is not None:
    -            try:
    -                resolved.relative_to(records_resolved)
    -                problems.append(
    -                    f"{text}: inside the records root, which the migration itself rewrites"
    -                )
    -                continue
    -            except ValueError:
    -                pass
    +        if meta_res is not None and (
    +            resolved == meta_res or meta_res in resolved.parents
    +        ):
    +            problems.append(
    +                f"{text}: inside the records meta/ directory, whose event logs the migration itself writes"
    +            )
    +            continue
             if resolved.is_dir():
                 problems.append(f"{text}: a directory (name each file explicitly)")
                 continue
    @@ -2345,6 +2344,7 @@ def run(
             records_root=records_root,
             force=force,
             force_worktree=force_worktree,
    +        allowed_uncommitted=included,
         )

         # Step 2 (pre-journal gate): discovery + sidecar expectedness check (writes nothing on refusal).
    ```
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: paste `git diff -- agent_workflows/migrations/m0001_preflight.py` showing `allowed_uncommitted` in `check_preflight` and `_check_uncommitted_records`, the `git status --porcelain -z --untracked-files=all` call, parsing of ordinary and rename/copy entries, comparison on absolute paths joined to the resolved git root, `UNCOMMITTED` failure and override text that name only unlisted entries, and the updated module docstring.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/migrations/m0001_preflight.py b/agent_workflows/migrations/m0001_preflight.py
    index fb002ec47..d5a03c4a5 100644
    --- a/agent_workflows/migrations/m0001_preflight.py
    +++ b/agent_workflows/migrations/m0001_preflight.py
    @@ -3,7 +3,9 @@
     Implements spec 4sd62s Section 5.2 step 1:
     1. WORKTREE: refuse linked git worktrees unless ``force_worktree=True`` (never overridden
        by ``--force``), and refuse unconditionally when git common dir cannot be established.
    -2. UNCOMMITTED: refuse uncommitted changes under ``records_root`` unless ``force=True``.
    +2. UNCOMMITTED: refuse uncommitted changes under ``records_root`` unless every path of
    +   each dirty entry is named in ``allowed_uncommitted`` (from ``--include-paths``) or
    +   ``force=True``.
     3. LOCK: refuse when the repository integration lock is held or unprobeable unless
        ``force=True``.
     4. LANES: refuse when any linked worktree has unmerged or uncommitted changes under the
    @@ -16,7 +18,7 @@ import contextlib
     import logging
     import subprocess
     from pathlib import Path
    -from typing import Any, Dict, Iterator, List, Optional, Sequence, Tuple, Union
    +from typing import Any, Dict, Iterator, List, Optional, Sequence, Set, Tuple, Union

     from agent_workflows import (
         ipd_lifecycle,
    @@ -140,44 +142,116 @@ def _check_worktree(
         return common_resolved, False


    +def _parse_porcelain_z(stdout: str) -> List[Tuple[str, List[str], str]]:
    +    """Parse ``git status --porcelain -z`` output into ``(xy, paths, display)`` tuples.
    +
    +    Handles both ordinary ``XY path\\0`` entries and rename/copy ``XY new\\0old\\0`` entries.
    +    """
    +    if not stdout:
    +        return []
    +    tokens = stdout.split("\0")
    +    entries: List[Tuple[str, List[str], str]] = []
    +    idx = 0
    +    while idx < len(tokens):
    +        token = tokens[idx]
    +        idx += 1
    +        if not token or len(token) < 4:
    +            continue
    +        xy = token[:2]
    +        path = token[3:]
    +        if ("R" in xy or "C" in xy) and idx < len(tokens):
    +            orig_path = tokens[idx]
    +            idx += 1
    +            entries.append((xy, [path, orig_path], f"{xy} {orig_path} -> {path}"))
    +        else:
    +            entries.append((xy, [path], f"{xy} {path}"))
    +    return entries
    +
    +
     def _check_uncommitted_records(
         repo_path: Path,
         records_root: Path,
         *,
         common_dir: Optional[Path],
         force: bool,
    +    allowed_uncommitted: Optional[Sequence[str]] = None,
         failures: List[str],
         overridden: List[Dict[str, str]],
         warnings: List[str],
     ) -> None:
         """Evaluate step-1 condition (2) UNCOMMITTED against ``records_root``."""
    -    status_out = ""
    +    raw_status = ""
    +    git_root: Optional[Path] = None
         if _is_within(records_root, repo_path):
             if common_dir is not None:
    -            rel = records_root.resolve().relative_to(repo_path.resolve())
    +            git_root = repo_path.resolve()
    +            rel = records_root.resolve().relative_to(git_root)
                 pathspec = "." if rel == Path(".") else rel.as_posix()
    -            rc, out, _ = _run_git(repo_path, ["status", "--porcelain", "--", pathspec])
    +            rc, out, _ = _run_git(
    +                repo_path,
    +                [
    +                    "status",
    +                    "--porcelain",
    +                    "-z",
    +                    "--untracked-files=all",
    +                    "--",
    +                    pathspec,
    +                ],
    +            )
                 if rc == 0:
    -                status_out = out.strip()
    +                raw_status = out
         else:
             rec_git_root = project_context.record_git_root(records_root)
             if rec_git_root is not None:
                 rec_res = records_root.resolve()
                 root_res = rec_git_root.resolve()
                 if (rec_res / ".git").exists() or root_res == rec_res:
    -                rc, out, _ = _run_git(rec_res, ["status", "--porcelain"])
    +                git_root = rec_res
    +                rc, out, _ = _run_git(
    +                    rec_res, ["status", "--porcelain", "-z", "--untracked-files=all"]
    +                )
                 else:
    +                git_root = root_res
                     rel = rec_res.relative_to(root_res)
                     pathspec = "." if rel == Path(".") else rel.as_posix()
                     rc, out, _ = _run_git(
    -                    root_res, ["status", "--porcelain", "--", pathspec]
    +                    root_res,
    +                    [
    +                        "status",
    +                        "--porcelain",
    +                        "-z",
    +                        "--untracked-files=all",
    +                        "--",
    +                        pathspec,
    +                    ],
                     )
                 if rc == 0:
    -                status_out = out.strip()
    +                raw_status = out
    +
    +    entries = _parse_porcelain_z(raw_status)
    +    if not entries or git_root is None:
    +        return
    +
    +    repo_resolved = repo_path.resolve()
    +    allowed_abs: Set[Path] = set()
    +    if allowed_uncommitted:
    +        for raw_allowed in allowed_uncommitted:
    +            cand = Path(raw_allowed)
    +            if not cand.is_absolute():
    +                cand = repo_resolved / cand
    +            allowed_abs.add(cand.resolve())
    +
    +    unlisted: List[str] = []
    +    for _xy, entry_paths, display in entries:
    +        entry_abs = [(git_root / rel_p).resolve() for rel_p in entry_paths]
    +        if allowed_abs and all(p in allowed_abs for p in entry_abs):
    +            continue
    +        unlisted.append(display)

    -    if not status_out:
    +    if not unlisted:
             return

    +    status_out = "\n".join(unlisted)
         detail = f"Uncommitted changes under {records_root}: {status_out}"
         if force:
             overridden.append(
    @@ -370,6 +444,7 @@ def check_preflight(
         force: bool = False,
         force_worktree: bool = False,
         skip_uncommitted: bool = False,
    +    allowed_uncommitted: Optional[Sequence[str]] = None,
     ) -> Dict[str, Any]:
         """Run spec 4sd62s 5.2 step-1 preflight checks on ``repo`` without writing to disk.

    @@ -400,6 +475,7 @@ def check_preflight(
                 resolved_records,
                 common_dir=common_dir,
                 force=force,
    +            allowed_uncommitted=allowed_uncommitted,
                 failures=failures,
                 overridden=overridden,
                 warnings=warnings,
    ```
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: paste `python3 -m pytest tests/test_m0001_extra_paths.py tests/test_m0001_preflight.py -v` output showing every test passing with 0 failed, and for each of E-04 cases (1) to (4) name the test that covers it and quote the assertion that pins its outcome: the `meta/` refusal message; the committed README bytes, the converted record's dirty edit, and the marker `tree_id` match; the `UNCOMMITTED` message and `--force` override detail naming only the unlisted file; and the rename and untracked-directory results. Test names are pointers only; the quoted assertions are the evidence.
  - Observed evidence:
    Command: `python3 -m pytest tests/test_m0001_extra_paths.py tests/test_m0001_preflight.py -v` (exit 0):
    ```text
    Using --randomly-seed=4188234477
    6 workers [17 items]
    .................                                                        [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 17 passed in 4.69s ==============================
    ```
    Case coverage and quoted assertions:
    - Case (1) (`tests/test_m0001_extra_paths.py::test_include_paths_are_inert_without_apply_and_bad_paths_refuse_before_writing`):
      `assert "inside the records meta/ directory" in msg` (against existing non-ignored `.aw/records/meta/seed.jsonl`, alongside `assert "build: a directory" in msg`, `assert "ignored.log: ignored by git" in msg`, `assert "missing.py: neither tracked nor present on disk" in msg`, `assert "outside the repository" in msg`).
    - Case (2) (`tests/test_m0001_extra_paths.py::test_include_paths_accepts_dirty_records_readme_and_convertible_record_without_force`):
      `assert dry["preflight"]["overridden"] == []`, `assert report["preflight"]["overridden"] == []`, `assert marker["tree_id"] == _git(repo, "write-tree").stdout.strip()`, `assert ok.returncode == 0, ok.stderr`, `assert len(commits) == 1`, `assert readme_blob == dirty_readme`, `assert _git(repo, "cat-file", "-e", f"HEAD:{legacy_rel}", check=False).returncode != 0`, `assert renamed_text.startswith("---\n")`, `assert "## Workflow history" not in renamed_text`, `assert dirty_edit_marker in renamed_text`.
    - Case (3) (`tests/test_m0001_preflight.py::test_preflight_uncommitted_records_named_vs_unlisted_and_force_override`):
      `assert "UNCOMMITTED" in msg`, `assert unlisted_rel in msg`, `assert named_rel not in msg`; with `--force`: `assert unlisted_rel in uncommitted_ovr["detail"]`, `assert named_rel not in uncommitted_ovr["detail"]`; after reverting unlisted file: `assert clean_named["preflight"]["overridden"] == []`.
    - Case (4) (`tests/test_m0001_preflight.py::test_preflight_allowed_uncommitted_handles_staged_rename_untracked_subdir_and_companion_root`):
      Staged rename with only new path named: `assert "UNCOMMITTED" in str(exc_only_new.value)`; with both new and old paths named: `assert both_ok["ok"] is True` and `assert both_ok["overridden"] == []`; new untracked file in new untracked subdirectory: `assert untracked_ok["ok"] is True` and `assert untracked_ok["overridden"] == []`; companion records git root with identical relative path: `assert "UNCOMMITTED" in str(exc_comp.value)` and `assert "src/feature.py" in str(exc_comp.value)`.
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: paste the actual pytest summary output for `tests/test_m0001_roundtrip.py`, `tests/test_metastore_cutover_patch.py`, `tests/test_metastore_cutover_code_patch.py`, and the bare core gate `python3 -m pytest` (all 0 failed).
  - Observed evidence:
    Command: `python3 -m pytest tests/test_m0001_roundtrip.py tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py` (exit 0):
    ```text
    .............                                                            [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    13 passed in 3.35s
    ```
    Command: `aw suite` (bare core gate `python3 -m pytest`, exit 0):
    ```text
    NOTE: 9069 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    3009 passed, 1 skipped, 11 warnings in 72.90s (0:01:12)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) and after `executed:0zylig` is satisfied; open questions: none open. Scope fence: `- Scope-Paths:` declares this plan, spec `4sd62s`, `agent_workflows/migrations/m0001_metadata_v2.py`, `agent_workflows/migrations/m0001_preflight.py`, `agent_workflows/cli.py`, `tests/test_m0001_extra_paths.py`, and `tests/test_m0001_preflight.py` (any out-of-scope edit requires a `--scope-reason` at finalize, and any declared-but-unmodified path requires a `--scope-ack`). Do not edit either cutover patch under `.aw/system/cutover/`; if a guard suite in E-05 reports that a patch no longer applies, stop and report. Never weaken an existing test assertion except the one `"inside the records root"` assertion that E-04 replaces. Honesty rule: you MUST paste the ACTUAL runner output of every command named in V-01 through V-05. Commits: commit only through `aw commit 0p4b6x -- <paths>`; never push. Lifecycle transition: in a managed runner lane, stop after committing the updated plan and let the runner run `aw ipd finalize`; in a hand-run session, run `aw ipd finalize` after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`.
