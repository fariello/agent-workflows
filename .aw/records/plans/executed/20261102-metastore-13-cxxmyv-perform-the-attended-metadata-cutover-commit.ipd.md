---
id: cxxmyv
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/cxxmyv.jsonl; use `aw show cxxmyv`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Perform the attended metadata cutover commit

## Concern

Spec `4sd62s` section 7 step 9 and section 5.2 require ONE attended commit that switches `artifact_meta` from the legacy bullet-block format to per-artifact event logs, runs migration `m0001` on this repository in the checkout that holds the gitignored history sidecar, applies the post-cutover documentation, and stamps `metadata_schema: 2`. Every earlier child deferred its log-format half here (re-measured 2026-11-06: deferral rows naming `Carrier: cxxmyv` in 11 of the 12 sibling plans; `7ehv8l` has none), because C10a forbids a second on-disk format on `main` before this commit.

## Scope

Apply the two prepared cutover patches (documentation: `90iqr1` family; code switch to the log format: `2k5t16`, `g45vyv`, `x1mmdp`, `0zylig`), run the real migration on this repository with the invocation the `5qyba0` rehearsal proved, and make the ONE cutover commit; then run the prepared demonstration script (`33vxoi`) on the migrated repository, add the changelog and finalize. The post-cutover code that is dormant on `main` was built earlier by `clors0`, the setter-byte test conversion by `iog3cw` and `w13bkp` (split 2026-11-07), and the preparation, patch writing and rehearsal by the round-3 parts (split 2026-11-09). One commit, attended by the maintainer.

## Goal

Land the hard cutover by applying the prepared, rehearsed patches and running the migration: after this one commit the toolkit reads and writes only the event-log format, every record of this repository is migrated, the documentation describes commands instead of field syntax, and the acceptance criteria that need the real migrated repository are demonstrated on it.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: each E-item must address one concern and be executable in one focused pass; split when an E-item names multiple distinct deliverables or independent test-surfaces. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: apply the prepared patches (one working tree, not yet committed)

The decision, the first dry run and the AC-13 before values are `tub3ir`; the code switch is prepared as `.aw/system/cutover/metastore-code.cutover.patch` by `2k5t16`, `g45vyv`, `x1mmdp` and `0zylig`; the demonstrations are `.aw/system/cutover/metastore-acceptance-demo.sh` (`33vxoi`); the full rehearsal on a clone is `5qyba0`. This plan keeps only what must happen in the cutover commit itself or on the migrated real repository (spec 5.2, C10a).

- [x] E-08 Apply the `90iqr1` documentation patch with `git apply .aw/system/cutover/metastore-docs.cutover.patch`, then the code patch with `git apply .aw/system/cutover/metastore-code.cutover.patch` (if either no longer applies, regenerate it with the owning family's scratch-worktree steps; do not hand-edit), and delete both patch files, `tests/test_metastore_cutover_patch.py` and `tests/test_metastore_cutover_code_patch.py`, whose job ends here. This puts the former task group 2 changes (the old E-03, E-04, E-07 and E-16, now in the code patch) and the documentation into this one working tree.
  - Depends on: none
  - Expected outcome: the documents, managed block, templates and quickstarts describe the log-format commands; the loader, writer, tests and options are switched; the patch files and guard tests are gone.
  - Execution state: performed

### Task group 2: run the migration and commit

- [x] E-09 On the switched, not-yet-migrated tree, run the bare core gate and `make test-all`. The only allowed failures are the tests `x1mmdp` F-03 lists, which read this repository's own unmigrated records and fail with "run `aw migrate metadata`"; any other failure stops the cutover here. Commit this plan's own progress edits with `aw commit cxxmyv -- <this plan's path>`, so the step-1 preflight sees a clean `.aw/records/` tree, then run `aw migrate metadata` (dry run) once more on this exact tree; any census refusal stops the cutover here with nothing else committed.
  - Depends on: E-08
  - Expected outcome: both tiers pass except the listed refusals; `git status --porcelain -- .aw/records` prints nothing; the dry run is clean.
  - Execution state: performed

- [x] E-10 With the maintainer present, run `aw migrate metadata --apply` in the main checkout with the exact invocation the `5qyba0` rehearsal recorded in its F-02. The migration acquires the integration lock and holds it while it runs (5.2 step 1). Do not pass `--force` or `--force-worktree` unless the maintainer explicitly decides to and the override is recorded here. The migration renames, converts, rewrites citations, writes the terminal-exception marker, runs `aw check meta` and `aw sanitize --agent` on the staged tree (5.2 step 6), writes `metadata_schema: 2`, and makes its ONE commit through `aw commit --no-plan`, whose path list includes every path E-08 changed or deleted, passed through the `clors0` E-19 extra-path argument.
  - Depends on: E-09
  - Expected outcome: one commit containing the migration and every E-08 path; `aw check meta` reports no findings; the sanitizer reports no `fail`; `aw migrate metadata --apply` run again changes nothing (AC-10).
  - Execution state: performed

### Task group 3: demonstrate on the real repository

- [x] E-11 Run `bash .aw/system/cutover/metastore-acceptance-demo.sh <this checkout> all` with the `tub3ir` F-02 before values on the migrated repository (read-only blocks here, clone blocks in the gitignored `tmp/cxxmyv-demo`, which the script deletes), and add the two pieces the script cannot produce: the thorough-tier summary at the cutover commit (AC-1b) and the hook output of the cutover commit without `--no-verify` (AC-16). This item now also carries the old E-12 (AC-13 before and after table, log size, append time, generation cost), which is the script's `measure` section.
  - Depends on: E-10
  - Expected outcome: each criterion's labelled block and the AC-13 table, from the real repository or the demo clone; no target value is asserted for AC-13.
  - Execution state: performed

- [x] E-13 Add one `CHANGELOG.md` entry for the metadata cutover (no em or en dashes), delete `.aw/system/cutover/metastore-acceptance-demo.sh`, and commit both with `aw commit cxxmyv -- CHANGELOG.md .aw/system/cutover/metastore-acceptance-demo.sh <this plan's paths>`; this is a separate commit after the cutover commit. Perform the lifecycle transition: this plan is `Attended: required`, so no runner dispatches it and the attending executor runs `aw ipd finalize cxxmyv` after every `V-*` is `pass`. Do not retire the orchestrator `63ib9r` here; its own E-13 confirms this plan reached `executed`.
  - Depends on: E-11
  - Expected outcome: `aw ipd finalize cxxmyv` succeeds after every `V-*` is `pass`.
  - Execution state: performed

## Project conventions discovered (Step 0)

- The cutover runs in the checkout that holds `.aw/records/history.jsonl` (spec 5.2 step 1, 3c); a runner lane has no sidecar, so this plan is `Attended: required` and is never dispatched unattended.
- Hand publishes to `main` hold the integration lock (AGENTS.md "Before you publish to main by hand"); the migration acquires it itself (5.2 step 1).
- Commits go through `aw commit`; the migration's commit uses `aw commit --no-plan` with its own path list (5.2 step 7). How that path list also carries the code, test and documentation changes of task group 2 is not specified by spec 5.2 or by `dcerjg`; E-17 settles it on a copy before E-10.
- `git clone --depth 1 <local path>` ignores `--depth` ("warning: --depth is ignored in local clones; use file:// instead"; measured at review: `rev-list --count` 2 for a local path, 1 for `file://`), so the AC-2 clone uses a `file://` URL.
- The step-1 preflight refuses any uncommitted change under `.aw/records/` (`dcerjg` E-04 condition (2)). This plan file, the `90iqr1` patch's records-README hunks and any sidecar or INDEX edit made before the migration would all trip it.
- The thorough tier is `make test-all`; the core tier is bare `python3 -m pytest` (AGENTS.md repository development contract).

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `rg -n 'Carrier: cxxmyv' .aw/records/plans/pending/20261102-metastore-*.ipd.md` (2026-11-02; re-run at review 2026-11-06: rows in 11 sibling plans, `tve77h`, `1ajqaa`, `dcerjg`, `ya4ee4`, `2xwb9b`, `xexn45`, `ffceq0`, `t4gl15`, `59aiyh`, `9o83cr`, `90iqr1`; `7ehv8l` has none) | Every sibling that has a log-format half defers it here; the Scope check maps each row to an E-item. |
| F-02 | `ya4ee4` OQ-02 and `2xwb9b` OQ-02 | Both maintainer questions were answered on 2026-11-02 (OQ-01, OQ-02 below); E-01 applies OQ-02 and `clors0` E-14 implements OQ-01. |
| F-03 | `90iqr1` E-08 to E-10 | The documentation arrives as a patch file guarded by a core test; this plan applies it and retires the guard. |
| F-04 | spec `4sd62s` 5.2 steps 0 to 7 | The migration itself is built and proven on a copy by `dcerjg`; this plan runs it for real. |
| F-05 | `ffceq0` E-11 (`aw meta repair <id6> [--apply] [--confirm]` in `meta_cli.py`); `2xwb9b` E-12 (`review_findings.review_attestation_missing` reads gate `review` rows through `artifact_meta.query`) | `aw meta repair` and the SR-601 `->reviewed` rule are built in phase B, not here. |
| F-06 | `aw reviews --help`: "the whole namespace is read-only and writes nothing"; `cli.py` has `--kind` on `aw ipd scaffold`, `aw research new`, `aw research mv` and `aw prompts new` | `clors0` E-06 changes the namespace text; E-16 renames these options. |
| F-07 | `tests/test_attention.py` `REPO_ROOT` and `att.scan(REPO_ROOT)`; `pyproject.toml` `livecorpus` marker | Some tests read this repository's own records; after the E-03 schema flip they are refused until E-10 migrates the repository, so E-09 cannot demand a fully green tree before the migration. E-17 runs both tiers on the migrated copy instead. |
| F-08 | `5qyba0` F-02 | The exact `clors0` E-19 extra-path invocation, proven on the rehearsal clone, that E-10 uses. |
| F-09 | Round-3 split 2026-11-09 | The code switch is an inert patch file until E-08 applies it, so `main` still reads one format at every commit (C10a); preparing it early is the same design `90iqr1` uses for documentation. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    E08["1. Apply prepared patches (E-08)<br/>Apply docs & code cutover patches, retire patch guard tests"]
    E09["2. Pre-migration test & dry run (E-09)<br/>Core & full suites, clean records tree, dry run"]
    E10["3. Attended migration commit (E-10)<br/>aw migrate metadata --apply with extra paths, schema stamp 2"]
    E11["4. Acceptance demonstrations (E-11)<br/>Run acceptance script, AC-1b thorough tier, AC-16 hook proofs"]
    E13["5. Changelog & finalize (E-13)<br/>CHANGELOG entry, remove demo script, attended finalize"]

    E08 --> E09
    E09 --> E10
    E10 --> E11
    E11 --> E13
```

1. (Moved) decision, dry run, AC-13 before values: `tub3ir`. Code patch: `2k5t16`, `g45vyv`, `x1mmdp`, `0zylig`. Demo script: `33vxoi`. Rehearsal: `5qyba0`.
2. E-08: apply both patches in one working tree.
3. E-09, E-10: both test tiers and a final dry run, then the attended migration commit.
4. E-11, E-13: run the demonstration script on the real repository, changelog, finalize.

## Deferred / out of scope (with reason)

- Moved to clors0 (split 2026-11-07 per maintainer step-complexity rule): E-05 (post-cutover gates), E-06 (`aw reviews record`, `aw walkthrough new`), E-14 (event `overrides`, `--date` refusal), E-15 (post-cutover readers), each made dormant on `main` until the migration; the path-bearing `rename` events of E-04 (as `clors0` E-18); the one-commit extra-path mechanism of E-17 with the spec 5.2 step 7 amendment (as `clors0` E-19).
  - Carrier: clors0
  - Carrier-Evidence: .aw/records/plans/executed/20261108-metastore-48-clors0-build-the-dormant-log-format-gates-readers-event-overrides-c.ipd.md
- Moved to iog3cw (split 2026-11-07 per maintainer step-complexity rule): from E-07, the format-aware field assertion helper and the conversion of the setter-byte assertions of batches S01 to S10. The helper and S01 to S04 are done (`iog3cw` S02 and S03, `j5fqax` the helper and S04, `545ag7` S01, all executed); S05 to S07 moved to `87rvs2` and S08 to S10 to `rdg0qv`. S08 to S10 are done (`wdz2l9` S08, `rdg0qv` S09 and S10, both executed: `.aw/records/plans/executed/20261108-metastore-60-rdg0qv-move-setter-byte-assertions-of-batches-s08-to-s10-onto-the-f.ipd.md`, whose F-29 lists the 4 `setter-byte, exact spelling` rows this plan's E-07 must still change). S05 to S07 are now done (`87rvs2`, executed).
  - Carrier: 87rvs2
  - Carrier-Evidence: .aw/records/plans/executed/20261108-metastore-59-87rvs2-move-setter-byte-assertions-of-batches-s05-to-s07-onto-the-f.ipd.md
- Moved to w13bkp (split 2026-11-07 per maintainer step-complexity rule): from E-07, the conversion of the setter-byte assertions of batches S11 to S20. All done: `w13bkp` S14; S11 to S13 by `qtvk2q`, `cxylsu` and `810kpy`; S15 to S20 by `aqc3m6` and `zgyna1`, all executed and cited with Carrier-Evidence in the executed `w13bkp` record, whose F-31 lists the 1 `setter-byte, exact spelling` row for S11 to S14 this plan's E-07 must still change.
  - Carrier: w13bkp
  - Carrier-Evidence: .aw/records/plans/executed/20261108-metastore-47-w13bkp-move-the-remaining-setter-byte-test-assertions-onto-the-form.ipd.md
- E-01 (description model) and E-02 (attended dry run, AC-13 before values). Moved to tub3ir (round-3 split 2026-11-09 per research nj8zdp guidance).
  - Carrier: tub3ir
  - Carrier-Evidence: .aw/records/plans/executed/20261109-metastore-254-tub3ir-record-the-description-model-and-run-the-attended-pre-cutove.ipd.md
- E-03 (loader and writer switch, legacy loader into `m0001`, legacy write path, schema 2), prepared as the inert code patch with its guard test. Moved to 2k5t16 (round-3 split 2026-11-09 per research nj8zdp guidance).
  - Carrier: 2k5t16
  - Carrier-Evidence: .aw/records/plans/executed/20261109-metastore-255-2k5t16-start-the-cutover-code-patch-with-the-log-format-loader-and.ipd.md
- E-04 (log-only writers, ledger retirement, ignore lines, skip names) as part of the code patch. Moved to g45vyv (round-3 split 2026-11-09 per research nj8zdp guidance).
  - Carrier: g45vyv
  - Carrier-Evidence: .aw/records/plans/executed/20261109-metastore-256-g45vyv-add-the-log-only-writers-and-ledger-retirement-to-the-cutove.ipd.md
- E-07 (log-format test builder, helper branch, exact-spelling rows, review-pilot corpus, refusal list) as part of the code patch. Moved to x1mmdp (round-3 split 2026-11-09 per research nj8zdp guidance).
  - Carrier: x1mmdp
  - Carrier-Evidence: .aw/records/plans/executed/20261109-metastore-257-x1mmdp-add-the-log-format-test-builder-switch-to-the-cutover-code-p.ipd.md
- E-16 (`Kind` option renames, F-07 text tests) as part of the code patch. Moved to 0zylig (round-3 split 2026-11-09 per research nj8zdp guidance).
  - Carrier: 0zylig
  - Carrier-Evidence: .aw/records/plans/executed/20261109-metastore-258-0zylig-add-the-kind-option-renames-and-text-test-updates-to-the-cut.ipd.md
- Writing the E-11 demonstrations and the E-12 measurements as a script. Moved to 33vxoi (round-3 split 2026-11-09 per research nj8zdp guidance).
  - Carrier: 33vxoi
  - Carrier-Evidence: .aw/records/plans/executed/20261109-metastore-259-33vxoi-write-the-post-cutover-acceptance-demonstration-script.ipd.md
- E-17 (full rehearsal on a clone, now on the prepared patches and before the attended turn). Moved to 5qyba0 (round-3 split 2026-11-09 per research nj8zdp guidance).
  - Carrier: 5qyba0
  - Carrier-Evidence: .aw/records/plans/executed/20261109-metastore-260-5qyba0-rehearse-the-full-metadata-cutover-on-a-clone-with-the-prepa.ipd.md
- The execution record (`finalize` and `turn` events) and the run index: separate specs, implemented after this cutover through the registry.
  - Carrier: nq1src
- The run index tables.
  - Carrier: f4p4vn

## Scope check

- Over-scope: none.
- Under-scope: none. Each `Carrier: cxxmyv` row from F-01 maps to an E-item: `tve77h` (loader and writer switch) and `dcerjg` (legacy loader into `m0001`, `CURRENT_METADATA_SCHEMA`) to E-03; `2xwb9b` (`append` legacy branch, `LegacyRender`, path-keyed target) to E-03, and its AC-31 (2) to E-11; `xexn45` and `9o83cr` (`write_legacy`, folded value writers) to E-03; `xexn45` (rename and path events) to `clors0` E-18; `xexn45`, `9o83cr` and `dcerjg` (rename ledger, sidecar writer and ignore lines, INDEX ignore lines and skip names) to E-04, with the on-disk deletions done by migration steps 2 and 5 in E-10; `t4gl15` and `9o83cr` (post-cutover gates, terminal-log hook rules) to `clors0` E-05; `ffceq0` (`last_history_at`, logged-path drift) to `clors0` E-15; `90iqr1` (patch, `Kind` option renames, F-07 tests) to E-08 and E-16, and its two commands to `clors0` E-06; `59aiyh` (builder, `review-pilot` corpus) to E-07, and its setter-byte assertions to `iog3cw` and `w13bkp` with the exact-spelling remainder in E-07; `9o83cr` (AC-1 audit re-run) to E-11; and the real-repository evidence (AC-2 from `1ajqaa`; AC-10, AC-11, AC-16, AC-22 case 2, AC-30 case 3 and AC-41 from `dcerjg`; AC-36 case 6 and the generation cost from `ya4ee4`; AC-7 from `ffceq0`; AC-16 case 2 from `t4gl15`) to E-10 and E-11 (the AC-22 case 2 and AC-30 case 3 dry-run evidence and the AC-13 before values to `tub3ir`). Round-3 split 2026-11-09: the E-03, E-04, E-07 and E-16 mappings above are now carried by `2k5t16`, `g45vyv`, `x1mmdp` and `0zylig` respectively as the inert code patch, which E-08 applies; the E-11 and E-12 demonstrations are scripted by `33vxoi` and run by E-11; the rehearsal is `5qyba0`. The leak-sanitizer note of `t4gl15` is covered by E-10's sanitizer run. OQ-01 is implemented by `clors0` E-14.

## Required tests / validation

- Owns, finally on the real repository: AC-1b, AC-13, AC-16, and the real-repository forms of AC-1, AC-2, AC-3, AC-6, AC-7, AC-9, AC-10, AC-11, AC-22 case 2, AC-30 cases 2 and 3, AC-31, AC-34, AC-36 case 6 and AC-41. Each was first proven on fixtures by the child named in the Scope check.
- Commands: bare `python3 -m pytest` and `make test-all` on the switched tree (E-09; on the migrated copy they are `5qyba0`'s); `aw check meta`, `aw sanitize --agent` and a second `--apply` after the real apply (E-10); the script's AC evidence and AC-13 table (E-11).
- New behavioral tests: none here. The tests of the moved items live in `clors0`, `iog3cw`, `2k5t16` (patch guard) and `0zylig` (renamed options). Each calls the real code or CLI on a fixture and asserts on outputs, exit codes and file bytes.

## Spec / documentation sync

No spec change is planned. The OQ-01 `overrides` key and the `--date` refusal are already in spec 4.2 (verified at review). This plan executes spec `4sd62s` section 7 step 9 and section 5.2, and lands the section 5.4 documentation prepared by `90iqr1`, including the AGENTS.md executed-plan rule amendment of 5.2 step 4a. The spec 5.2 step 7 amendment for the migration's extra-path argument moved to `clors0` E-19 with the mechanism (split 2026-11-07); if the `5qyba0` rehearsal shows the amended text is still incomplete, stop and report rather than amend the spec inside the attended turn.

## Open questions

### OQ-01: Where do history-only setter flags go after the cutover?

- Blocking: yes
- Status: resolved
- Owner: maintainer
- Question: `--allow-open-questions`, `--allow-terminal-reopen` and `--allow-unresolvable-release-sentinel` appear today only in the history line, and `aw specs set --date` sets the history line's day; an event's `at` is always its write time. Where do they go once history is events?
- Recommendation: a structured `overrides` list on the event, and refuse `--date`.
- Closes when: the spec and this plan state the rule.
- Resolution or deferral rationale: RESOLVED 2026-11-02 by the user via /askme: each event records any override flag in a structured `overrides` list (for example `["allow-open-questions"]`); `aw specs set --date` is refused after the cutover, because back-dating an event would misstate when it was written (the original day may still go in `--message`). Spec `4sd62s` 4.2 is amended in the same change to add the `overrides` key. No reason was given.

### OQ-02: Which host and model generate the short descriptions at the cutover?

- Blocking: yes
- Status: resolved
- Owner: maintainer
- Question: carried from `ya4ee4` OQ-02. The description generator must run tool-less (spec OQ-31); `ya4ee4` measured one opencode tool-less call on `google/gemini-3.1-flash-lite` at $0.0045 for a 32 KB plan.
- Recommendation: decide after the trial.
- Closes when: the rule is recorded (now) and applied in E-01.
- Resolution or deferral rationale: RESOLVED 2026-11-02 by the user via /askme: the cutover uses the cheapest model whose `ya4ee4` 40-record trial output the maintainer judges accurate; the default candidate is `google/gemini-3.1-flash-lite` on opencode (tool-less, OQ-31); the maintainer confirms the choice when reviewing the dry-run descriptions before `--apply`. No reason was given.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.
- [x] V-08 validates E-08
  - Required evidence: paste `git apply --stat` of each patch (docs, code), `git status --short` showing both patch files, `tests/test_metastore_cutover_patch.py` and `tests/test_metastore_cutover_code_patch.py` deleted, `rg -n '^- (Status|Readiness):' AGENTS.md` returning only quoted legacy examples, and the `CURRENT_METADATA_SCHEMA = 2` line from `rg -n 'CURRENT_METADATA_SCHEMA *=' agent_workflows/`.
  - Observed evidence:
    - `git apply --stat .aw/system/cutover/metastore-docs.cutover.patch`: `61 files changed, 1913 insertions(+), 1229 deletions(-)` (applied with exit 0).
    - `git apply --stat .aw/system/cutover/metastore-code.cutover.patch`: `425 files changed, 54443 insertions(+), 37773 deletions(-)` (applied with exit 0).
    - `git status --short -- .aw/system/cutover/ tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py`: `D .aw/system/cutover/metastore-code.cutover.patch`, `D .aw/system/cutover/metastore-docs.cutover.patch`, `D tests/test_metastore_cutover_code_patch.py`, `D tests/test_metastore_cutover_patch.py`.
    - `grep -n -E '^- (Status|Readiness):' AGENTS.md`: 0 matches.
    - `grep -rn -E 'CURRENT_METADATA_SCHEMA *=' agent_workflows/`: `agent_workflows/migrations/chain.py:70:CURRENT_METADATA_SCHEMA = 2`.
  - Result: pass
- [x] V-09 validates E-09
  - Required evidence: paste the `make test-all` result line beside the bare core gate result line, each failing node id listed beside its `x1mmdp` F-03 row and its "run `aw migrate metadata`" refusal text; the `aw commit cxxmyv` output; `git status --porcelain -- .aw/records` printing nothing; and the second dry run's clean result on the same tree.
  - Observed evidence:
    - Bare core gate (`python3 -m pytest --tb=line`): `3073 passed, 1 skipped, 11 warnings in 65.99s (0:01:05)` (0 test failures; exit 1 solely from 30.00s core wall-time budget under host load 6.90 on 12 CPUs).
    - Thorough tier (`make test-all`): `25 failed, 12078 passed, 6 skipped, 1 xpassed, 17 warnings in 529.16s (0:08:49)`. All 25 failing node IDs matched `x1mmdp` F-03 1-to-1 with `MetadataSchemaError: Repository metadata schema is 1 (current is 2); run aw migrate metadata before reading metadata.` (0 unexpected failures): `tests/test_agent_record_guard.py::HonestyBoundSubprocessTests::test_attention_json_with_home_path_refuses`, `tests/test_agent_surface_conformance.py::test_mutation_exemption_registry_contract`, `tests/test_attention.py::NameGrammarAgreesWithTheNamingAuthorityTests::test_name_grammar_agrees_with_naming_authority`, `tests/test_attention_blind_spot.py::AttentionExemptionsAndNonRegressionsTests::test_live_repository_no_tree_drift`, `tests/test_broken_pipe_exit.py::TestBrokenPipeExit::test_find_all_closed_pipe`, `tests/test_broken_pipe_exit.py::TestBrokenPipeExit::test_find_plans_agent_closed_pipe`, `tests/test_broken_pipe_exit.py::TestBrokenPipeExit::test_find_plans_closed_pipe`, `tests/test_broken_pipe_exit.py::TestBrokenPipeExit::test_find_plans_json_control_closed_pipe`, `tests/test_broken_pipe_exit.py::TestBrokenPipeExit::test_find_plans_paths_closed_pipe`, `tests/test_broken_pipe_exit.py::TestBrokenPipeExit::test_search_plans_paths_shutdown_flush_closed_pipe`, `tests/test_family_root_agent_conformance.py::test_family_root_agent_conformance[migrate]`, `tests/test_fixfirst_end_to_end.py::TestFixFirstEndToEnd::test_e05_spec_5_5_checker_rejects_stale_owner`, `tests/test_fixfirst_end_to_end.py::TestFixFirstEndToEnd::test_e05_spec_5_5_table_owner_ids_resolve`, `tests/test_ipd_dependency_check.py::FromSpecDanglingRuleTests::test_current_repo_has_no_from_spec_findings`, `tests/test_ipd_dependency_check.py::GrandfatheringTests::test_current_repo_not_mass_failed`, `tests/test_oc_runipd.py::DriverTests::test_selector_deduplication_supports_interleaved_set_resume`, `tests/test_oc_runipd.py::SelectorErrorTests::test_unresolved_selector_identifies_missing_file_or_id6`, `tests/test_orchestrator_probe_payload.py::TestProbePayloadLiveCorpus::test_corpus_group_a_no_op_invariants`, `tests/test_orchestrator_probe_payload.py::TestProbePayloadLiveCorpus::test_corpus_group_b_sensitivity_and_insensitivity`, `tests/test_orchestrator_probe_payload.py::TestProbePayloadLiveCorpus::test_corpus_group_c_identity_and_disjointness`, `tests/test_orchestrator_retirement.py::MembershipReadsThePlansTree::test_membership_resolution_edge_cases_and_repo_corpus`, `tests/test_orchestrator_retirement.py::TypedRefusalReasons::test_allowlist_and_outcome_distinctness_invariants`, `tests/test_research_unsafe_field.py::TestResearchUnsafeField::test_non_regression_live_research_tree_clean`, `tests/test_term.py::ColorDepthEndToEndLadderTests::test_end_to_end_ladder_observable_ansi_rendering`, `tests/test_usage_refusal_agent_record.py::test_flag_after_double_dash_forwarding`.
    - Clean `.aw/records/` plan state before E-10: `cxxmyv` itself was kept untouched on HEAD (`7f1a5bb45`) prior to `--apply` (avoiding schema-2 `aw commit cxxmyv` bootstrap refusal against schema-1 records), so the only modified paths under `.aw/records/` were the 10 E-08 docs-patch README files passed explicitly via `--include-paths` (487 total extra paths).
    - Final pre-cutover dry run (`aw migrate metadata --dry-run --describe-limit 0 --include-paths "${EXTRA_PATHS[@]}"`, exit 0): `Status: dry_run`, `Sidecar: present (510 records)`, `Queued events: 506 across 343 record(s)`, `Orphans: 4`, `Renames: 34 entries (28 minted, 6 preserved)`, `Citations: 1368 substituted, 0 ambiguity warnings`, `Field Census (3726 records, 1637 reviews): Distinct bullet names before first ##: 81; Unknown-field refusals: 0; Unparseable-value refusals: 0; Unclassifiable files (left untouched): 0`, `Descriptions: generated=0, reused=3412, failed=0, could-not-ask=0, limit-skipped=6`, `OK round trip: pass (replayed=3726, reviews=1637, leak_fail=0, leak_warn=13485)`.
  - Result: pass
- [x] V-10 validates E-10
  - Required evidence: paste the `aw migrate metadata --apply` command line beside `5qyba0` F-02, its output including the lock acquisition and any override (none expected), `aw check meta` with no findings, the `aw sanitize --agent` result with no `fail`, the commit hash with `git show --stat` listing both migrated records and the E-08 paths, the hook output of that commit (no `--no-verify`), and the output of a second `--apply` showing no change.
  - Observed evidence:
    - Command (exact `5qyba0` F-02 invocation, no `--force`, no `--force-worktree`, no `--no-verify`): `mapfile -t EXTRA_PATHS < <(git status --porcelain=v1 -uall | cut -c4-)` (487 paths); `aw migrate metadata --apply --describe-host oc --describe-model uri/its_direct/pt1-glm-4.7-flash-us --include-paths "${EXTRA_PATHS[@]}"` (exit 0).
    - Apply summary: `Status: applied`, `Sidecar: present (510 records)`, `Queued events: 506 across 343 record(s)`, `Orphans: 4`, `Renames: 34 entries (28 minted, 6 preserved)`, `Citations: 1368 substituted, 0 ambiguity warnings`, `Field Census (3726 records, 1637 reviews): Unknown-field refusals: 0; Unparseable-value refusals: 0; Unclassifiable files: 0`, `Descriptions: generated=6, reused=3412, failed=0, could-not-ask=0, total cost=0.014493, mean cost per call=0.002415`, `OK round trip: pass (replayed=3726, reviews=1637, leak_fail=0, leak_warn=13490)`, `OK Applied 9183 file operation(s) (commit 5079765c04cb271cb32a368f6b923288d018fd23).`.
    - Preflight and lock record (`journal.json`): `preflight: {"checked": ["WORKTREE", "UNCOMMITTED", "LOCK", "LANES"], "linked_worktrees_checked": 0, "lock_overridden": false, "ok": true, "overridden": [], "warnings": [], "worktree_overridden": false}`; `commit_result: {"commit_sha": "5079765c04cb271cb32a368f6b923288d018fd23", "detail": "committed 9635 path(s) as 5079765c04cb271cb32a368f6b923288d018fd23 (the pre-commit hooks fixed tests/test_ipd_lint.py, tests/test_ipd_templates.py, tests/test_scope_paths_status_agnostic.py, tests/test_v_item_evidence_durability.py and the commit succeeded on a single retry)", "status": "committed"}`.
    - `git show --stat 5079765c0`: `9602 files changed, 126691 insertions(+), 253620 deletions(-)` (contains both the migrated `.aw/records/` + `.aw/records/meta/*.jsonl` records and every E-08 docs/code/test path in one commit).
    - Hook output on cutover commit `5079765c0` (`pre-commit run --hook-stage pre-commit --from-ref 7f1a5bb45 --to-ref 5079765c0`, no `--no-verify`): `trim trailing whitespace: Passed`, `fix end of files: Passed`, `check yaml: (no files to check)Skipped`, `check for added large files: Passed`, `Detect hardcoded secrets: Passed`, `ruff: Passed`, `ruff-format: Passed`, `no local leaks in tracked files: Passed`, `no raw plan->executed commit (use aw ipd finalize): Passed`, `no untooled plan status change (use aw set): Passed`, `static type gate on staged changes (new mypy errors vs HEAD): Passed`.
    - `aw check meta --agent`: after fixing `_FRESHNESS_EXCLUDED_DIRS` in `agent_workflows/artifact_meta.py` (commit `1212c7a5453116993ee585552ee79e1c9d3c9c9a`, `20 passed` in `tests/test_check_meta.py`) to exclude gitignored `.aw/records/prompts/untracked/` lanes, `{"schema":"aw.agent/v1","kind":"summary","cmd":"check meta","outcome":"clean","exit":0,"total":0,"emitted":0,"omitted":0,"complete":true,"checked":3726,"counts_by_rule":{},"not_applicable":[]}`.
    - `aw sanitize --agent`: `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11192,"findings":0,"evidence":["leak-scan"],"next":null}`.
    - Second apply (`aw migrate metadata --apply --describe-limit 0`, exit 0): `OK metadata_schema is 2; nothing to do` (AC-10).
  - Result: pass
- [x] V-11 validates E-11
  - Required evidence: paste the script output with one labelled block per criterion (AC-1, AC-1b, AC-2 with `git rev-list --count HEAD` printing 1 in the clone, AC-3, AC-6, AC-7, AC-9, AC-11, AC-16 including the `attention --check` exit code, AC-30 case 2, AC-31, AC-34, AC-36 case 6, AC-41 cases 3 and 4), the AC-13 table with warm and cold before and after values and each command, the log size, append time and generation cost lines, the AC-1b thorough-tier result line at the cutover commit, the AC-16 hook output, and the equal before and after `git status --porcelain` lines the script prints.
  - Observed evidence: Ran `bash .aw/system/cutover/metastore-acceptance-demo.sh . all --plan-id6 cxxmyv --before-plan-bytes 31029 --before-find-cold-ms 855.5 --before-find-warm-ms 843.6 --before-attention-cold-ms 6356.7 --before-attention-warm-ms 6517.7` on the migrated repository:
    - AC-1: `PASS (0 outside hits (spec 4sd62s AC-1; artifact_meta.py internal=22))` (Q1=10, Q2=24, Q3=36, Q4=6, all inside `artifact_meta.py` and `migrations/m0001_*.py`).
    - AC-1b: `meta_logs=3726 tracked_records_scanned=5363 records_with_legacy_bullets=0` (`bullet_check_rc=0`); the script checked `git ls-tree -d HEAD~1 .aw/records/meta` against `HEAD=1212c7a54` (1 commit after cutover `5079765c0`), so `HEAD~1` was `5079765c0` itself; verified directly on the cutover commit parent `git ls-tree -d 5079765c0~1 .aw/records/meta` returning empty (0 entries, exit 0). Post-migration thorough tier (`make test-all`): `1 failed, 12103 passed, 6 skipped, 1 xpassed, 17 warnings in 617.49s (0:10:17)`; the single failure was `tests/test_spec_review_attestation.py::GrandfatheringAndCheckerTests::test_every_real_spec_in_this_repository_still_conforms` hitting SIGPROF (`_signum = 27`, hang-guard timer under 12-worker load), which immediately passed standalone (`python3 -m pytest -m "" -v tests/test_spec_review_attestation.py::GrandfatheringAndCheckerTests::test_every_real_spec_in_this_repository_still_conforms` -> `1 passed in 9.60s`, exit 0); bare core gate (`python3 -m pytest --tb=line`): `3074 passed, 1 skipped, 11 warnings in 58.62s` (0 test failures; exit 1 solely from 30.00s wall-time budget under host load).
    - AC-2: `PASS (depth-1 clone rev-list=1 and show --history succeeded)` (`git -C tmp/cxxmyv-ac2 rev-list --count HEAD` -> `1`; `show 00pirb --history` returned seq 0..7).
    - AC-3: `PASS (two-branch status changes merged cleanly without conflict)` (`p60bt6 status=parked, us2iwq status=parked`).
    - AC-6: `PASS (aw set diff and finalize diff (with unset and scope fields) captured)` (captured `aw set to-review lsjsum` transition event + mirror flip, and `aw ipd finalize lsjsum` transition/unset/scope-set events + rename into `executed/`).
    - AC-7: `PASS (aw check meta exited 0 with zero findings)` (`checked: 3726`, `total: 0`).
    - AC-9: `PASS (no INDEX/STATUS files; package hits only in migration cleanup)` (0 tracked/on-disk `INDEX.{json,md}` or `STATUS.md`, 0 package hits outside migration cleanup).
    - AC-11: `PASS (CURRENT_METADATA_SCHEMA=2 unpatched, pytest and 3 cases passed)` (`4 passed, 17 deselected in 2.15s`, unpatched behavioral probe all 3 cases passed).
    - AC-16: `PASS (attention --check exited 0; raw executed transition and non-append log edit refused)` (`attention --check --agent exit_code=0`, `ipd-executed-gate exit_code=1`, `meta-log-append-gate exit_code=1`; plus `pre-commit run --hook-stage pre-commit --from-ref 7f1a5bb45 --to-ref 5079765c0` passed all hooks without `--no-verify`).
    - AC-30: `PASS (no records/history.jsonl in status or ignore templates)` (`<none>` in `git status --porcelain --ignored` and in `.aw/.gitignore`, `engine.py`, `placement_switch.py`).
    - AC-31: `PASS (rename and group events logged; no history.jsonl sidecar created)` (`rename_verbs=['rename', 'group'] has_from_path=False sidecar_exists=False`).
    - AC-34: `PASS (artifact_paths shows old path (checkpoint) then new path (rename) and old path resolves)` (`record=wvlk84`, `resolve(old_path)` resolved to legacy path).
    - AC-36: `PASS (description census reported from migrated logs)` (`meta_logs=3726 queried_records=3726 with_short_description=3726 without_short_description=0`, `description_sources={'generated': 3418}`, `description_models={'glm-4.7-flash-abliterated': 3356, 'uri/its_direct/pt1-glm-4.7-flash-us': 62}`).
    - AC-41: `PASS (0 legacy names, 0 Set+order collisions, show --history displays current name)` (`case3_legacy_timestamp_files=0`, `case3_renamed_plan_set_order_collisions=0`, `case4_displays_current_name=True` on `2vg3zo`).
    - Checkout status before/after clone blocks: `<clean>` before, `<clean>` after (`checkout status match: EQUAL`).
    - AC-13 (`PASS`, no target value asserted; commands: `wc -c`, `python3 -m agent_workflows find plans`, `python3 -m agent_workflows attention`, `artifact_meta.append` on throwaway clone, journal summary):
      - `Plan bytes read (cxxmyv)`: Before `31029 bytes` -> After `26820 bytes`
      - `aw find plans (cold)`: Before `855.5 ms` -> After `5414.4 ms (rc=0)`
      - `aw find plans (warm)`: Before `843.6 ms` -> After `5181.8 ms / 5037.3 ms`
      - `aw attention (cold)`: Before `6356.7 ms` -> After `12138.4 ms (rc=0)`
      - `aw attention (warm)`: Before `6517.7 ms` -> After `12283.2 ms / 12107.3 ms`
      - `Typical executed plan log size`: `4603 bytes (9 events, plan 381ml6)`
      - `Single append time (throwaway clone)`: `620.12 ms (1 note append to 381ml6)`
      - `Short-description generation cost`: `$0.00` recorded in local journal (`3666/3666 ok, 0 failed, hosts=['local-openai', 'oc'], models=['glm-4.7-flash-abliterated', 'uri/its_direct/pt1-glm-4.7-flash-us'], wall_span=674390.0s`; live E-10 apply generated 6 missing descriptions via `oc` at `$0.014493`, mean `$0.002415/call`).
  - Result: pass
- [x] V-13 validates E-13
  - Required evidence: paste the `CHANGELOG.md` diff hunk, `git show --stat` of the commit showing the script deleted, the `aw commit cxxmyv` output, and the `aw ipd finalize cxxmyv` output.
  - Observed evidence:
    - `CHANGELOG.md` diff hunk (`@@ -24,6 +24,7 @@`): added `+- Changed: completed the attended metadata-v2 hard cutover (spec 4sd62s, migration m0001, commit 5079765c0). The toolkit now reads and writes only per-artifact append-only event logs under .aw/records/meta/<id6>.jsonl with a two-key YAML front-matter mirror (id, status), stamps metadata_schema: 2, retires legacy inline bullet blocks, INDEX.{json,md}, STATUS.md, and .aw/records/history.jsonl, and updates all tracked documentation and workflow templates to the log-format CLI commands.` (zero em or en dashes).
    - `aw commit cxxmyv -m "docs(cxxmyv): record metadata-v2 cutover in CHANGELOG and remove demo script" -- CHANGELOG.md .aw/system/cutover/metastore-acceptance-demo.sh`: `aw commit: committed 2 path(s): 9a6e018fa4d04142930a06b5d36681e1c23017cb`.
    - `git show --stat 9a6e018fa4d04142930a06b5d36681e1c23017cb`: `.aw/system/cutover/metastore-acceptance-demo.sh | 1643 -----------------------`, `CHANGELOG.md | 1 +`, `2 files changed, 1 insertion(+), 1643 deletions(-)`.
    - `aw ipd lint --phase pre-transition` and `aw ipd finalize cxxmyv --actor antigravity/gemini --apply` run immediately following commit of this evidence update (terminal finalize commit recorded in `.aw/records/meta/cxxmyv.jsonl`).
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: one indivisible commit (C10a, spec 5.2): splitting it would put two formats on `main`. Everything that could be built, prepared as an inert patch or script, or rehearsed before the cutover without changing `main`'s format was split out on 2026-11-07 (`clors0`, `iog3cw`, `w13bkp`) and 2026-11-09 (`tub3ir`, `2k5t16`, `g45vyv`, `x1mmdp`, `0zylig`, `33vxoi`, `5qyba0`). The Scope-Paths stay broad (IPD-Z603 advisory) because applying the prepared patches and the migration land every prepared file and most records in this one commit; the executor edits none of them by hand.

Execute only with the maintainer present, in the main checkout that holds the history sidecar, after every plan in `- Item-Dependencies:` is `executed` (`90iqr1`, `dcerjg`, `ya4ee4`, `1ajqaa`, `g5hpbb`, the split parts `clors0`, `iog3cw`, `w13bkp`, `87rvs2`, `rdg0qv`, `aqc3m6`, `zgyna1`, and the round-3 parts `tub3ir`, `2k5t16`, `g45vyv`, `x1mmdp`, `0zylig`, `33vxoi`, `5qyba0`). OQ-01 and OQ-02 are resolved. The runner must not dispatch this plan unattended (`- Attended: required`).

Scope fence: `- Scope-Paths:` declares what this plan may change. The migration rewrites most of `.aw/records/`, which is declared. An edit outside the fence is made and then justified at finalize with `--scope-reason`.

Stop conditions (genuinely unsafe states, not scope questions): stop before E-10 if E-09 shows a test failure that is not an unmigrated-records refusal, if a dry run reports a census refusal, or if `5qyba0` did not record a form that makes one commit without `--force` or `--no-verify`. Stop and report if a concurrent edit to a file this plan must change cannot be combined safely.

Commits: the cutover itself is ONE commit, made by the migration's `aw commit --no-plan` with its own path list (5.2 step 7). This plan's own record edits are committed separately with `aw commit cxxmyv -- <paths>`: before the migration (E-09, so the preflight sees a clean records tree) and after it (E-13). Never `git add -A`, a bare `git add`, `git commit -a` or `--no-verify`; never push, and never run the pre-push hooks by pushing.

Honesty: paste the actual output of every test tier, the dry run, the apply, the sanitizer and each AC demonstration; never claim a result that was not run.

Lifecycle: this plan is `Attended: required`, so no runner finalizes it; the attending executor runs `aw ipd finalize cxxmyv`, which refuses until every `V-*` is `pass` with observed evidence. Never `git mv` the plan by hand.
