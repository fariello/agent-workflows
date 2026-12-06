---
id: 65fan-nod14
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/65fan-nod14.jsonl; use `aw show 65fan-nod14`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Fold the value writers into artifact_meta, delete the writer adapters and record text readers, and move the borrowed grammars

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

Spec `45xew-rij49` C5 allows exactly one metadata reader and writer (`artifact_meta`). After phase B, four groups of metadata code still live outside it: the record and selector modules' public text readers (`selectors.read_front_matter_*`, `plans.read_status`, `prompts.read_metadata_*`, `specs._read_*`, `backlog.parse_item`), twelve pure value writers that rewrite one bullet line (`releases.set_*_line`, `backlog.set_*_line`, `research_cmd._set_priority_line`), four thin adapters that `22mik-mep48` kept between a caller and `artifact_meta` (`22mik-mep48` F-08), and seven grammars that `artifact_meta`'s legacy loader still borrows from other modules. Measured 2026-11-07 at `ac76110f4`: `rg -n "def set_[a-z_]+_line|def _in_metadata_region|def _set_priority_line" agent_workflows` prints 12 definitions in 3 files with 18 production call sites; 10 test modules call them; the adapters have 16 lines in 4 files and 13 lines in 4 test modules; the seven grammars have 7 definitions and 102 production references, of which 85 sit in modules a phase-B reader plan already moves and 17 remain; the text readers have 170 references, of which 56 remain (F-25). Part 3 of the split of `99vep-riv91` (Order 11).

## Scope

The finishing gate of `99vep-riv91` E-08, E-09, E-10, E-11 and E-18 (originally carried here verbatim with their ids): E-17 checks, on the whole family's result, every expected outcome those items stated, then runs the gates. Every work item moved in the round-3 split (2026-11-09, research `22weq-nix66` guidance) to Orders 280 to 299; see Deferred. EXCLUDES: every other parser and regex literal (`99vep-riv91` E-12, Orders 45, 46 and 238 to 249); the INDEX and STATUS code (Orders 41 and 42); switching `write_legacy` off and removing the folded value writers again at the cutover (`45mih-hop53`).

## Goal

Confirm, after Orders 280 to 299 have run, that every bullet-line value writer and every grammar the legacy loader needs lives privately inside `artifact_meta`, that no adapter stands between a caller and `artifact_meta`, and that no record or selector module defines a metadata text reader, so the regex literals deleted by Orders 45, 46 and 238 to 249 have nothing left to serve; `aw find`, `aw attention` and `aw check` give the same results as the Order 280 baseline. A plan depending on `executed:65fan-nod14` therefore still means the whole family is done.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: each E-item must address one concern and be executable in one focused pass; split when an E-item names multiple distinct deliverables or independent test-surfaces. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

Item ids E-01, E-08, E-09, E-10, E-11 and E-18 moved to Orders 280 to 299 in the round-3 split; E-17 keeps its id, and `- Highest E allocated:` stays 18. The baseline files under `.aw/state/65fan-nod14/` are written by Order 280 (`87gaf-tes26`) (ensure `.aw/state/65fan-nod14/` exists via `mkdir -p .aw/state/65fan-nod14/before/`).

### Task group 5: finish

- [x] E-17 Finish: before running checks, ensure `.aw/state/65fan-nod14/` exists (`mkdir -p .aw/state/65fan-nod14/before/`). Run the four family searches (`rg -n "def set_[a-z_]+_line|def _in_metadata_region|def _set_priority_line" agent_workflows`, `rg -n "_set_metadata\b|_update_frontmatter_metadata|render_metadata_comment|rederive_front_matter" agent_workflows tests`, `rg -n "def (parse_metadata_block|parse_frontmatter|_parse_metadata_comment|history_block|last_history_at|newest_history_record)\b|SPEC_STATUS_RE\s*=" agent_workflows`, and the subset-1 and subset-2 reader searches of Orders 296 and 299), `python3 -m pytest -o addopts="" -v tests/test_runner_shared.py -k CrossHostReadIdReExport` unchanged, the bare core gate `python3 -m pytest` (compare with `.aw/state/65fan-nod14/core-before.txt`), `aw check all --agent`, `aw ipd lint` on this plan, and `aw sanitize --agent`; commit this plan's own record update through `aw commit 65fan-nod14 -- <paths>` with only Scope-Paths files, never `git add -A`, a bare `git add` or `git commit -a`; never push.
  - Depends on: none
  - Expected outcome: the first two searches list only `agent_workflows/artifact_meta.py` or print nothing, the grammar search lists only `artifact_meta.py`, the reader searches print nothing; all runs pass.
  - Execution state: performed

## Project conventions discovered (Step 0)

- The `artifact_meta` interface (names from `96jav-hug94`, `33reh-nuq85`, `22mik-mep48`): `read(id6) -> State`, `query(...)`, `history(id6)`, `resolve(path_or_id6)`, `read_at(id6, rev)`, `read_text(text, *, record_type=None) -> State`, `create(...)`, `append(id6, events, *, expect_seq)` with `dry_run`, the phase-B legacy writer (`append_legacy`, `render_legacy`, `LegacyRender`, `LegacyTarget`), and the legacy loader (`load_legacy_artifact`, `load_legacy_review`, `_parse_bullet_metadata`, `_parse_yaml_front_matter`).
- `artifact_meta.append_legacy` already calls `backlog.set_close_evidence_line` (one of the E-08 call sites), which is why the fold target is the legacy writer.
- Test data comes from ONE builder, `tests/record_builder.py` (`36koq-piq50`).
- `selectors.read_front_matter_id` and `read_front_matter_status` are the loose-spelling readers (`^-\s*Id:`), and `oc_runipd`/`agy_runipd` re-export them as `_read_id`; `tests/test_runner_shared.py::CrossHostReadIdReExportTests` pins that behavior.
- `backlog.parse_item` returns a `BacklogItem` with metadata fields and body sections; its body parsing (N3) may stay, its metadata fields come from `artifact_meta`.
- Cite code by SYMBOL (`module.function`) or by a quoted content string, with a line number only appended to one of those and never alone (advisory `IPD-C801`).

## Findings

Measured 2026-11-07 at `ac76110f4`. F-08 and F-09 are copied from `99vep-riv91`.

| Id | Evidence | Finding |
|---|---|---|
| F-08 | Value writers: 7 `releases.set_*_line`, 3 `backlog` (`set_release_exempt_kind_line`, `set_release_exempt_ref_line`, `set_close_evidence_line`), `research_cmd._set_priority_line`; callers re-measured: `status_set` 4, `backlog` 5, `research_cmd` 1, `artifact_meta` 1, plus 7 internal `releases._in_metadata_region` calls. | E-08. |
| F-09 | `22mik-mep48` F-08 adapters: `plans_refs._set_metadata` (caller `apply_renames`), `artifact_rename._update_frontmatter_metadata` (caller `run_rename_generic`), `prompts.render_metadata_comment` (caller `run_new`), `runner_shared.rederive_front_matter` (caller `apply_records_only_rederivation`); 16 production lines in 4 files, 13 test lines in 4 files. | E-09. |
| F-24 | Borrowed-grammar references, `rg` of the seven names over `agent_workflows` and `tools`, comments excluded: 102 total, 85 in a module that a phase-B reader plan names in Scope-Paths, 17 not (listed in E-10). Re-derived by E-01. | E-10 is bounded by what phase B leaves; E-01 re-measures. |
| F-25 | `rg -n "\b<symbol>\b" agent_workflows tools`, comments excluded, at `ac76110f4`, classed by whether the file is in a phase-B reader plan's Scope-Paths (Orders 27 to 36): `selectors` readers 63 references, 9 left; `plans`/`prompts`/`attention` readers 19, 12 left; `specs._read_*` 51, 20 left; `backlog.parse_item` 37, 15 left. Re-derived by E-01. | E-11 owns subset 1, E-18 subset 2; each about 25 units at the split. |
| F-32 | Round-3 split (2026-11-09) per research `22weq-nix66`: 7 E-items, 58 work Scope-Paths and five items naming 11 to 15 units each were over guidance. | E-01 and E-08 to E-18 moved to Orders 280 to 299 (see Deferred); each new part has at most 5 E-items and 8 work Scope-Paths. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    SUB["Orders 280-299: split child plans<br/>fold value writers, remove adapters & text readers"] --> E17["E-17: Finishing family verification & gate run (65fan-nod14)<br/>run 4 family searches, test suite, aw check, aw sanitize"]
    E17 --> PASS["Verify core test gate & commit"]
```

1. After Orders 280 to 299, verify the family and run the gates (E-17).

## Deferred / out of scope (with reason)

- `99vep-riv91` E-01-style baseline (this plan's E-01) and the copy of the seven `releases` value writers (first half of E-08): Moved to 87gaf-tes26 (round-3 split 2026-11-09 per research 22weq-nix66 guidance).
  - Carrier: 87gaf-tes26
  - Carrier-Evidence: .aw/records/plans/executed/20261109-metastore-280-87gaf-tes26-baseline-the-65fan-nod14-family-and-copy-the-releases-value-write.ipd.md
- E-08: copy of the `backlog` and `research_cmd` writers and the production caller retargets: Moved to 12vuj-vek10 (round-3 split 2026-11-09 per research 22weq-nix66 guidance).
  - Carrier: 12vuj-vek10
  - Carrier-Evidence: .aw/records/plans/executed/20261109-metastore-281-12vuj-vek10-copy-the-backlog-and-research-value-writers-and-retarget-the.ipd.md
- E-08: test retargets, first five modules: Moved to 23pim-nin82 (round-3 split 2026-11-09 per research 22weq-nix66 guidance).
  - Carrier: 23pim-nin82
  - Carrier-Evidence: .aw/records/plans/executed/20261109-metastore-282-23pim-nin82-retarget-the-value-writer-tests-part-1-to-artifact-meta.ipd.md
- E-08: test retargets, last five modules: Moved to 40caq-taq55 (round-3 split 2026-11-09 per research 22weq-nix66 guidance).
  - Carrier: 40caq-taq55
  - Carrier-Evidence: .aw/records/plans/executed/20261109-metastore-283-40caq-taq55-retarget-the-value-writer-tests-part-2-to-artifact-meta.ipd.md
- E-08: deleting the original writers and the comment sites: Moved to 36tez-qaz18 (round-3 split 2026-11-09 per research 22weq-nix66 guidance).
  - Carrier: 36tez-qaz18
  - Carrier-Evidence: .aw/records/plans/executed/20261109-metastore-284-36tez-qaz18-delete-the-original-value-writers-and-update-their-comment-s.ipd.md
- E-09: `plans_refs` and `artifact_rename` adapters: Moved to 69jeq-cok91 (round-3 split 2026-11-09 per research 22weq-nix66 guidance).
  - Carrier: 69jeq-cok91
  - Carrier-Evidence: .aw/records/plans/executed/20261109-metastore-285-69jeq-cok91-delete-the-plans-refs-and-artifact-rename-metadata-adapters.ipd.md
- E-09: `prompts` and `runner_shared` adapters: Moved to 39daf-nis97 (round-3 split 2026-11-09 per research 22weq-nix66 guidance).
  - Carrier: 39daf-nis97
  - Carrier-Evidence: .aw/records/plans/executed/20261109-metastore-286-39daf-nis97-delete-the-prompts-and-runner-shared-metadata-adapters.ipd.md
- E-10: `ipd_schema.parse_metadata_block` and `prompts_index._parse_metadata_comment`: Moved to 58dab-wuc96 (round-3 split 2026-11-09 per research 22weq-nix66 guidance).
  - Carrier: 58dab-wuc96
  - Carrier-Evidence: .aw/records/plans/executed/20261109-metastore-287-58dab-wuc96-move-parse-metadata-block-and-parse-metadata-comment-into-ar.ipd.md
- E-10: `research_contract.parse_frontmatter` copy and production readers: Moved to 26gar-guj54 (round-3 split 2026-11-09 per research 22weq-nix66 guidance).
  - Carrier: 26gar-guj54
  - Carrier-Evidence: .aw/records/plans/executed/20261109-metastore-288-26gar-guj54-move-parse-frontmatter-into-artifact-meta-and-retarget-its-p.ipd.md
- E-10: `parse_frontmatter` test retargets: Moved to 69xaw-mah59 (round-3 split 2026-11-09 per research 22weq-nix66 guidance).
  - Carrier: 69xaw-mah59
  - Carrier-Evidence: .aw/records/plans/executed/20261109-metastore-289-69xaw-mah59-retarget-the-tests-that-still-call-parse-frontmatter.ipd.md
- E-10: deleting `parse_frontmatter`, the history grammar copy and the migration retarget: Moved to 13sef-zad18 (round-3 split 2026-11-09 per research 22weq-nix66 guidance).
  - Carrier: 13sef-zad18
  - Carrier-Evidence: .aw/records/plans/executed/20261109-metastore-290-13sef-zad18-delete-parse-frontmatter-and-move-the-history-grammar-into-a.ipd.md
- E-10: history readers in `plan_readiness`, `review_sequence`, `backlog`, `set_records`, `status_set`: Moved to 88buf-paq34 (round-3 split 2026-11-09 per research 22weq-nix66 guidance).
  - Carrier: 88buf-paq34
  - Carrier-Evidence: .aw/records/plans/executed/20261109-metastore-291-88buf-paq34-move-the-plan-readiness-backlog-and-setter-history-readers-o.ipd.md
- E-10: history readers in `attention` and `check_engine`, `SPEC_STATUS_RE`, deleting the originals: Moved to 49muh-rif51 (round-3 split 2026-11-09 per research 22weq-nix66 guidance).
  - Carrier: 49muh-rif51
  - Carrier-Evidence: .aw/records/plans/executed/20261109-metastore-292-49muh-rif51-move-the-attention-history-readers-and-spec-status-re-and-de.ipd.md
- E-11: `metadata_region` move and its non-`selectors` callers: Moved to 64mug-qat22 (round-3 split 2026-11-09 per research 22weq-nix66 guidance).
  - Carrier: 64mug-qat22
  - Carrier-Evidence: .aw/records/plans/executed/20261109-metastore-293-64mug-qat22-move-metadata-region-into-artifact-meta-and-retarget-the-gat.ipd.md
- E-11: the `selectors` readers and patterns and the runner re-exports: Moved to 64mar-tej41 (round-3 split 2026-11-09 per research 22weq-nix66 guidance).
  - Carrier: 64mar-tej41
  - Carrier-Evidence: .aw/records/plans/executed/20261109-metastore-294-64mar-tej41-delete-the-selectors-record-text-readers-and-rebind-the-runn.ipd.md
- E-11: the `prompts` readers and `attention._frontmatter_block`: Moved to 66jaj-ney82 (round-3 split 2026-11-09 per research 22weq-nix66 guidance).
  - Carrier: 66jaj-ney82
  - Carrier-Evidence: .aw/records/plans/executed/20261109-metastore-295-66jaj-ney82-delete-the-prompts-text-readers-and-attention-frontmatter-bl.ipd.md
- E-11: the `plans` readers, deleting `selectors.metadata_region`, and the subset-1 check (V-11): Moved to 82cac-rif14 (round-3 split 2026-11-09 per research 22weq-nix66 guidance).
  - Carrier: 82cac-rif14
  - Carrier-Evidence: .aw/records/plans/executed/20261109-metastore-296-82cac-rif14-delete-the-plans-record-text-readers-and-verify-the-subset-1.ipd.md
- E-18: the `specs._read_*` readers: Moved to 51pen-dov24 (round-3 split 2026-11-09 per research 22weq-nix66 guidance).
  - Carrier: 51pen-dov24
  - Carrier-Evidence: .aw/records/plans/executed/20261109-metastore-297-51pen-dov24-delete-the-specs-record-text-readers.ipd.md
- E-18: the `backlog.parse_item` metadata callers: Moved to 55rap-hof49 (round-3 split 2026-11-09 per research 22weq-nix66 guidance).
  - Carrier: 55rap-hof49
  - Carrier-Evidence: .aw/records/plans/executed/20261109-metastore-298-55rap-hof49-move-the-backlog-parse-item-metadata-callers-onto-artifact-m.ipd.md
- E-18: removing the metadata part of `backlog.parse_item` and the subset-2 check (V-18): Moved to 60cix-dum52 (round-3 split 2026-11-09 per research 22weq-nix66 guidance).
  - Carrier: 60cix-dum52
  - Carrier-Evidence: .aw/records/plans/executed/20261109-metastore-299-60cix-dum52-remove-the-metadata-part-of-backlog-parse-item-and-verify-th.ipd.md
- The `check_engine`, runner, setter and release parsers and regex literals of `99vep-riv91` E-12.
  - Carrier: 82joc-sax58
- The remaining module regex literals of `99vep-riv91` E-12.
  - Carrier: 97mog-quh82
- Switching `write_legacy` off and removing the value writers this plan folds into it: they need the log format.
  - Carrier: 45mih-hop53
- Moving the legacy loader, with the grammars E-10 moves into it, from `artifact_meta` into `migrations/m0001_metadata_v2.py`.
  - Carrier: 45mih-hop53

## Scope check

- Over-scope: none.
- Under-scope: none known; Order 280's F-24 and F-25 catch residue. Size: 1 E-item, 0 work Scope-Paths (verification only).

## Required tests / validation

The four family searches, `tests/test_runner_shared.py -k CrossHostReadIdReExport`, `python3 -m pytest` (core gate, compared with the Order 280 baseline), `aw check all --agent`, `aw sanitize --agent`. Each new part runs its own named test modules. CONTRIBUTES to AC-1 (owned by `99vep-riv91`).

## Spec / documentation sync

No spec change; implements part of `45xew-rij49` 4.3 and section 7 step 7.

## Open questions

### OQ-01: Must every module that imports a moved grammar be edited here?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: No. Orders 27 to 36 move the readers of 85 of the 102 measured references onto `artifact_meta` before this plan runs (each lists the module in its Scope-Paths); the parts at Orders 280 to 299 edit only the references Order 280 finds still live. Recommendation strength: strong.

### OQ-02: Does `backlog.parse_item` disappear entirely?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: `99vep-riv91` E-11 deletes only "the metadata part of `backlog.parse_item`". Body sections are Markdown prose that N3 keeps, so a body-only parser may survive under the same or a narrower name; Order 299 (`60cix-dum52`) decides by whether any caller still needs body sections, and records the choice. Recommendation strength: medium.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-17 validates E-17
  - Required evidence: paste each of the four family `rg` searches with its output (only `agent_workflows/artifact_meta.py`, or nothing), `python3 -m pytest -o addopts="" -v tests/test_runner_shared.py -k CrossHostReadIdReExport` with every test PASSED, the `aw check all --agent` rule-id multiset diff against the Order 280 baseline in `.aw/state/65fan-nod14/before/` (empty, or each difference traced), then beside that specific evidence the bare `python3 -m pytest` summary line next to `.aw/state/65fan-nod14/core-before.txt`, `aw sanitize --agent` with zero `fail`, and `git show --stat` of the `aw commit 65fan-nod14` commit listing only Scope-Paths files.
  - Observed evidence: run 2026-11-24 in lane worktree at starting HEAD `f5bfcb2eb` (after `60cix-dum52`, the last split child, merged).

    Family search 1 (value writers), one hit, in `artifact_meta.py` only (the shared legacy bullet writer that the folded writers delegate to):
    ```text
    $ rg -n "def set_[a-z_]+_line|def _in_metadata_region|def _set_priority_line" agent_workflows
    agent_workflows/artifact_meta.py:6930:def set_legacy_bullet_line(
    ```
    Family search 2 (adapters), nothing:
    ```text
    $ rg -n "_set_metadata\b|_update_frontmatter_metadata|render_metadata_comment|rederive_front_matter" agent_workflows tests
    (no output, rc=1)
    ```
    Family search 3 (borrowed grammars), `artifact_meta.py` only:
    ```text
    $ rg -n "def (parse_metadata_block|parse_frontmatter|_parse_metadata_comment|history_block|last_history_at|newest_history_record)\b|SPEC_STATUS_RE\s*=" agent_workflows
    agent_workflows/artifact_meta.py:2731:def parse_metadata_block(
    agent_workflows/artifact_meta.py:2742:def _parse_metadata_comment(first_line: str) -> Dict[str, str]:
    agent_workflows/artifact_meta.py:2993:_SPEC_STATUS_RE = re.compile(r"^- Status:[ \t]*(?P<value>\S+)[ \t]*$")
    ```
    Family search 4, the reader searches of Orders 296 (`82cac-rif14` V-04, subset 1) and 297/299 (`51pen-dov24` V-05 and `60cix-dum52` V-03, subset 2):
    ```text
    $ rg -n -w "read_front_matter_(id|status|blocks_release)|selectors\.metadata_region|plans\.read_status|read_metadata_(id6|status)|_METADATA_STATUS_RE|_frontmatter_block" agent_workflows | rg -v "^\S+:\d+:\s*#"
    (no output, rc=1)
    $ rg -n "^_(ID|STATUS|SET|ORDER)_RE =" agent_workflows/selectors.py agent_workflows/plans.py
    (no output, rc=1)
    $ rg -n "specs\._read_|_specs\._read_|specs_mod\._read_|def _read_(status|gate|blocks_release|priority|work_kind|scope|summary)\b" agent_workflows/specs.py agent_workflows/attention.py agent_workflows/check_engine.py
    agent_workflows/check_engine.py:2112:def _read_blocks_release(text: str) -> str | None:
    $ rg -n "parse_item\(" agent_workflows tools
    (no output, rc=1)
    ```
    The single subset-2 hit is `check_engine._read_blocks_release`, which is not a `specs` reader. Order 45 (`82joc-sax58`) owns it, as the Concern of `51pen-dov24` and `51pen-dov24` V-05 both record. No subset-1 or subset-2 reader remains.

    Re-export pin:
    ```text
    $ python3 -m pytest -o addopts="" -v tests/test_runner_shared.py -k CrossHostReadIdReExport
    tests/test_runner_shared.py::CrossHostReadIdReExportTests::test_cross_host_read_id_permissive_reader_reexport PASSED [100%]
    ====================== 1 passed, 142 deselected in 2.05s =======================
    ```

    Baseline comparison. The Order 280 files under `.aw/state/65fan-nod14/before/` are gitignored and were absent from this lane, so I rebuilt them by running `agent_workflows` and `.aw/system` as of `470e81220` (the `87gaf-tes26` baseline commit, extracted with `git archive` and run with `python3 -P`) against this lane's current records tree (decision `14-65fan-nod14-D1`). Current code wrote the after-files in `.aw/state/65fan-nod14/after/`:
    ```text
    find_diff=0      (diff before/find-plans.json after/find-plans.json; aw find plans --agent)
    att_diff=0       (diff before/attention.json after/attention.json; aw attention --format json)
    $ diff before/check-rules.txt after/check-rules.txt   (aw check all --all --agent rule multiset)
    12d11
    <       4 check.stale-index-missing
    ```
    I traced the one difference. The four `check.stale-index-missing` diagnostics (locations `INDEX.json` x2 and `INDEX.md` x2) are emitted only by the old code. The INDEX-writer retirement under spec `45xew-rij49` 4.5 deleted that rule on purpose (commits `a5707f414` 40bic-mav34, `419e01d67` 33wof-bop69 and `972cff4cf` 72jan-waw55). It is not a 65fan-nod14-family regression. Every other (location, rule) pair matches: 544 before, 540 after.

    Core gate (`aw suite`, the bare core tier):
    ```text
    core-before.txt (87gaf-tes26 V-03): 2886 passed, 1 skipped, 11 warnings in 134.34s (0:02:14)
    now:                           2889 passed, 1 skipped, 11 warnings in 161.10s (0:02:41)
    ```
    `aw check all --agent`: rc=1, the same as at the baseline. The (location, rule) multiset from the `470e81220` code equals the current one exactly (`diff` printed nothing), so this family introduced no new finding. Every remaining diagnostic predates this plan and lies outside its scope (for example 42 `check.source-test-citation-dangling` and 32 `check.lifecycle-transition-unvalidated`).
    `aw ipd lint` on this plan: `approved plan 20261108-metastore-43-65fan-nod14 [high] [blocking] conforming`.
    `aw sanitize --agent`: `"outcome":"clean","exit":0,"checked":7157,"findings":0`.
    The `git show --stat` of the `aw commit 65fan-nod14` commit lists only this plan, which is the plan's only Scope-Path:
    ```text
    commit ccf4a8c2c6951121e57c2dc175ddcd3e5176cccd
     ...ers-into-artifact-meta-delete-the-writer.ipd.md | 67 ++++++++++++++++++++--
     1 file changed, 62 insertions(+), 5 deletions(-)
    ```
    Attempt 2 (2026-11-24) re-ran the checks in its own lane at the same base `f5bfcb2eb`. The family searches and the re-export pin (`1 passed, 142 deselected in 2.02s`) gave identical output. `aw suite` printed `2889 passed, 1 skipped, 11 warnings in 123.95s (0:02:03)`, and `aw sanitize --agent` reported clean with 0 findings. The record was brought forward as this lane's `aw commit 65fan-nod14` commit:
    ```text
    commit 28056d457711c7c34ca99b1ce62df24100617732
     ...ers-into-artifact-meta-delete-the-writer.ipd.md | 72 ++++++++++++++++++++--
     1 file changed, 67 insertions(+), 5 deletions(-)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) and after every plan in `- Item-Dependencies:` is executed. Scope fence: the paths in `- Scope-Paths:` are a declaration; a needed file outside the fence is edited and then justified at finalize (`--scope-reason`), and a declared path left unmodified is acknowledged (`--scope-ack`). Safety stop: if prerequisite metastore symbols from any of the child plans or dependencies in `- Item-Dependencies:` are absent upon starting, stop and report rather than creating conflicting implementations. Honesty rule: paste the ACTUAL summary lines; never claim a result you did not run. Commits: only through `aw commit 65fan-nod14 -- <paths>`; never push. Lifecycle: the plan moves to `.aw/records/plans/executed/` only through finalize; when `aw oc run` or `aw agy run` executes the plan, the runner performs the finalize; a hand executor runs `aw ipd finalize 65fan-nod14` itself; never a hand `git mv` to `executed/`.
