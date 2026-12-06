---
id: 12cub-gaj65
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/12cub-gaj65.jsonl; use `aw show 12cub-gaj65`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Coordinate human-scannable artifact IDs and mnemonic set IDs

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

Coordinate the phased transition from six-character base36 artifact IDs (`[0-9a-z]{6}`) and ID-shaped set IDs to human-scannable `MNCuVCu-CuVCuMN` artifact IDs (where `M` is `1-9`, `N` is `0-9`, `Cu` is a lowercase ASCII consonant excluding `l`, and `V` is a lowercase ASCII vowel `aeiou`, for example `43bim-tox82`, spec `76yeh-wib20` R1) and letter-first mnemonic set IDs (`76yeh-wib20` R2) without breaking any existing artifact, history log, or concurrent infrastructure cutover.

## Scope

Orchestrate the 13 active child plans (`93day-tot39`, `64hiw-mat56`, `45fij-nif38`, `47yek-wer64`, `66bit-yoh27`, `30zam-viv94`, `46guc-fag89`, `53vox-xax13`, `81qep-vug20`, `77wuy-hek50`, `51sup-roz29`, `70xom-bav38`, `79soz-mad25`; superseding `25gob-ceh80`, `57wuc-fon53`, and `62tim-vaj20` per the maintainer's 2026-12-04 replanning decisions) implementing spec `76yeh-wib20` after prerequisites `metastore` (`49hok-bak49`, already `executed`), `selectors` (`58saq-qas76`, pending), and `comphome` (`12fed-fuf45`, pending) have executed. Performs zero direct code or documentation edits itself.

## Goal

Coordinate execution of the 13 declared child plans in `## Child IPDs, sequence, and dependencies` in strict reader-before-writer order: dual-format core readers (`93day-tot39`), dual-format checks/lint (`64hiw-mat56`), runner core and commit identity (`45fij-nif38`), all consumer/hook/diagnostic/companion/observability readers (`47yek-wer64`, `66bit-yoh27`, `30zam-viv94`, `46guc-fag89`, `53vox-xax13`, `81qep-vug20`), config/allocator/mnemonic primitives (`77wuy-hek50`), spec/backlog/plan creators (`51sup-roz29`), remaining minters and `check.setid-mnemonic` (`70xom-bav38`), and opt-in enablement preflight, mixed-format rehearsal, and docs/spec sync (`79soz-mad25`).

```mermaid
flowchart TD
    PRE["Prerequisites: 49hok-bak49 (executed); 58saq-qas76, 12fed-fuf45 (pending)"] --> C01["01 93day-tot39: Core grammar and readers"]
    C01 --> C05["05 64hiw-mat56: Checks, research_contract, IPD schema/lint"]
    C05 --> C06["06 45fij-nif38: Runner core, commit identity, completion"]
    C05 --> C07["07 47yek-wer64: Review, release, attention, plan, citation callees"]
    C07 --> C08["08 66bit-yoh27: Spec, backlog, authoring, lifecycle, plan-index readers"]
    C08 --> C09["09 30zam-viv94: Prompt, research, set-record, status, meta CLI readers"]
    C09 --> C10["10 46guc-fag89: Rename/CLI readers, pre-commit hooks, diagnostics"]
    C06 --> C11["11 53vox-xax13: Runner companions, question inbox, partition"]
    C11 --> C12["12 81qep-vug20: Dashboard, viewer, telemetry, profiler readers"]
    C10 --> C13["13 77wuy-hek50: Issuance config, mnemonic cutover, lock-guarded allocator"]
    C12 --> C13
    C13 --> C14["14 51sup-roz29: Specs, backlog, and IPD scaffold creators"]
    C14 --> C15["15 70xom-bav38: Remaining minters, rename mnemonics, check.setid-mnemonic"]
    C15 --> C16["16 79soz-mad25: Opt-in enablement preflight, rehearsal, docs/spec sync"]
```

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Child plan execution confirmation

- [ ] E-01 CONFIRM 93day-tot39 REACHED executed
  - Depends on: none
  - Expected outcome: Child plan `93day-tot39` (Order 01: dual-format artifact ID grammar, pattern constants, normalizer, filename parsing, and core readers, spec `76yeh-wib20` R1, R4.1, R4.3, R4.4, R5.1-R5.3, AC-1..AC-3, AC-7) is in `.aw/records/plans/executed/` with `status: executed`.
  - Execution state: pending

- [ ] E-02 CONFIRM 64hiw-mat56 REACHED executed
  - Depends on: E-01
  - Expected outcome: Child plan `64hiw-mat56` (Order 05: dual-format `check_engine`, `research_contract`, `ipd_schema`, and `ipd_lint`, spec `76yeh-wib20` R1, R4.3, R5.1-R5.3, AC-1, AC-2, AC-7) is in `.aw/records/plans/executed/` with `status: executed`.
  - Execution state: pending

- [ ] E-03 CONFIRM 45fij-nif38 REACHED executed
  - Depends on: E-02
  - Expected outcome: Child plan `45fij-nif38` (Order 06: dual-format `runner_shared`, `git_commit_helper`, and `completion` verification, spec `76yeh-wib20` R1, R4.1, R4.3, R5.1-R5.3, AC-1..AC-3, AC-7) is in `.aw/records/plans/executed/` with `status: executed`.
  - Execution state: pending

- [ ] E-04 CONFIRM 47yek-wer64 REACHED executed
  - Depends on: E-02
  - Expected outcome: Child plan `47yek-wer64` (Order 07: dual-format `review_findings`, `reviews`, `ipd_set_plan`, `releases` read sites, `attention`, `plans`, and `spec_citations`, spec `76yeh-wib20` R1, R4.1, R4.3, R5.1-R5.3, AC-1..AC-3, AC-7) is in `.aw/records/plans/executed/` with `status: executed`.
  - Execution state: pending

- [ ] E-05 CONFIRM 66bit-yoh27 REACHED executed
  - Depends on: E-04
  - Expected outcome: Child plan `66bit-yoh27` (Order 08: dual-format read sites in `specs`, `backlog`, `ipd_authoring`, `ipd_lifecycle`, `plans_index`, `plans_archive`, and `plans_refs`, spec `76yeh-wib20` R1, R4.3, R5.1-R5.3, AC-1, AC-2, AC-7) is in `.aw/records/plans/executed/` with `status: executed`.
  - Execution state: pending

- [ ] E-06 CONFIRM 30zam-viv94 REACHED executed
  - Depends on: E-05
  - Expected outcome: Child plan `30zam-viv94` (Order 09: dual-format read/selector sites in `prompts`, `prompts_index`, `research_cmd`, `research_index`, `set_records`, `status_set`, and `meta_cli`, spec `76yeh-wib20` R1, R4.1, R5.1-R5.3, AC-1, AC-2, AC-7) is in `.aw/records/plans/executed/` with `status: executed`.
  - Execution state: pending

- [ ] E-07 CONFIRM 46guc-fag89 REACHED executed
  - Depends on: E-06
  - Expected outcome: Child plan `46guc-fag89` (Order 10: dual-format read sites in `artifact_rename` and `cli`, three pre-commit hooks, `doctor`, and `production_checks`, spec `76yeh-wib20` R1, R4.1, R4.3, R5.1-R5.3, AC-1, AC-2, AC-7) is in `.aw/records/plans/executed/` with `status: executed`.
  - Execution state: pending

- [ ] E-08 CONFIRM 53vox-xax13 REACHED executed
  - Depends on: E-03
  - Expected outcome: Child plan `53vox-xax13` (Order 11: dual-format `work_cmd`, `agy_run`, `review_sequence`, `question_inbox`, and `partition`, spec `76yeh-wib20` R1, R4.1, R4.3, R5.1-R5.3, AC-1, AC-2, AC-7) is in `.aw/records/plans/executed/` with `status: executed`.
  - Execution state: pending

- [ ] E-09 CONFIRM 81qep-vug20 REACHED executed
  - Depends on: E-08
  - Expected outcome: Child plan `81qep-vug20` (Order 12: dual-format `run_dashboard`, `run_viewer`, `run_analytics_telemetry`, and `aw_profile`, spec `76yeh-wib20` R1, R4.3, R5.1-R5.3, AC-1, AC-2, AC-7) is in `.aw/records/plans/executed/` with `status: executed`.
  - Execution state: pending

- [ ] E-10 CONFIRM 77wuy-hek50 REACHED executed
  - Depends on: E-07, E-09
  - Expected outcome: Child plan `77wuy-hek50` (Order 13: `.aw/config/project.json` issuance mode policy, `mnemonic_setid` cutover, pure `artifact_naming` mnemonic helpers, and cross-worktree lock-guarded `MNCuVCu-CuVCuMN` allocator, spec `76yeh-wib20` R2.1-R2.6, R3.1-R3.5, R4.2, AC-4, AC-5, AC-8) is in `.aw/records/plans/executed/` with `status: executed`.
  - Execution state: pending

- [ ] E-11 CONFIRM 51sup-roz29 REACHED executed
  - Depends on: E-10
  - Expected outcome: Child plan `51sup-roz29` (Order 14: wire `specs`, `backlog`, `ipd_authoring`, and `cli` to lock-guarded allocation and mnemonic `<setid>` rules plus aligned spec tests, spec `76yeh-wib20` R2.1-R2.5, R3.1-R3.5, R4.2, AC-4, AC-5, AC-8) is in `.aw/records/plans/executed/` with `status: executed`.
  - Execution state: pending

- [ ] E-12 CONFIRM 70xom-bav38 REACHED executed
  - Depends on: E-11
  - Expected outcome: Child plan `70xom-bav38` (Order 15: wire `releases`, `prompts`, `research_cmd`, `set_records`, `ipd_authoring`, and `artifact_rename` through lock-guarded allocation and mnemonic `<setid>` defaults, add `check.setid-mnemonic` in `check_engine`, and align affected tests, spec `76yeh-wib20` R2.1-R2.6, R3.1-R3.5, R4.2, AC-4, AC-5, AC-8) is in `.aw/records/plans/executed/` with `status: executed`.
  - Execution state: pending

- [ ] E-13 CONFIRM 79soz-mad25 REACHED executed
  - Depends on: E-12
  - Expected outcome: Child plan `79soz-mad25` (Order 16: opt-in `aw migrate artifact-ids` enablement/pause preflight, mixed-format repository rehearsal, and CLI/QUICKSTART/standing-spec sync, spec `76yeh-wib20` R6, AC-6, AC-7, AC-8) is in `.aw/records/plans/executed/` with `status: executed`.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `93day-tot39` | `20261127-artifact-ids-01-93day-tot39-add-dual-format-artifact-id-grammar-normalizer-and-core-read.ipd.md` | Add authoritative `MNCuVCu-CuVCuMN` and legacy `id6` pattern constants, validators, normalizer, free-text extractor, clustered filename parsing, and core metadata/adoption/ref/selector readers (`76yeh-wib20` R1, R4.1, R4.3, R4.4, R5.1-R5.3, AC-1..AC-3, AC-7). | `executed:49hok-bak49`, `executed:58saq-qas76`, `executed:12fed-fuf45` |
| 05 | `64hiw-mat56` | `20261204-artifact-ids-05-64hiw-mat56-add-dual-format-artifact-id-support-to-check-engine-research.ipd.md` | Update `check_engine`, `research_contract`, `ipd_schema`, and `ipd_lint` for both canonical ID forms (`76yeh-wib20` R1, R4.3, R5.1-R5.3, AC-1, AC-2, AC-7). | `executed:93day-tot39` |
| 06 | `45fij-nif38` | `20261204-artifact-ids-06-45fij-nif38-add-dual-format-artifact-id-support-to-runner-core-commit-id.ipd.md` | Update `runner_shared` and `git_commit_helper` and verify `completion` for both canonical ID forms (`76yeh-wib20` R1, R4.1, R4.3, R5.1-R5.3, AC-1..AC-3, AC-7). | `executed:64hiw-mat56` |
| 07 | `47yek-wer64` | `20261204-artifact-ids-07-47yek-wer64-add-dual-format-artifact-id-support-to-review-release-attent.ipd.md` | Update `review_findings`, `reviews`, `ipd_set_plan`, `releases` read sites, `attention`, `plans`, and `spec_citations` for dual-format IDs (`76yeh-wib20` R1, R4.1, R4.3, R5.1-R5.3, AC-1..AC-3, AC-7). | `executed:64hiw-mat56` |
| 08 | `66bit-yoh27` | `20261204-artifact-ids-08-66bit-yoh27-add-dual-format-artifact-id-support-to-spec-backlog-authorin.ipd.md` | Update read sites in `specs`, `backlog`, `ipd_authoring`, `ipd_lifecycle`, `plans_index`, `plans_archive`, and `plans_refs` for dual-format IDs (`76yeh-wib20` R1, R4.3, R5.1-R5.3, AC-1, AC-2, AC-7). | `executed:47yek-wer64` |
| 09 | `30zam-viv94` | `20261204-artifact-ids-09-30zam-viv94-add-dual-format-artifact-id-support-to-prompt-research-set-r.ipd.md` | Update read/selector sites in `prompts`, `prompts_index`, `research_cmd`, `research_index`, `set_records`, `status_set`, and `meta_cli` for dual-format IDs (`76yeh-wib20` R1, R4.1, R5.1-R5.3, AC-1, AC-2, AC-7). | `executed:66bit-yoh27` |
| 10 | `46guc-fag89` | `20261204-artifact-ids-10-46guc-fag89-add-dual-format-artifact-id-support-to-rename-cli-readers-pr.ipd.md` | Update read sites in `artifact_rename` and `cli`, three pre-commit hooks, `doctor`, and `production_checks` for dual-format IDs (`76yeh-wib20` R1, R4.1, R4.3, R5.1-R5.3, AC-1, AC-2, AC-7). | `executed:30zam-viv94` |
| 11 | `53vox-xax13` | `20261204-artifact-ids-11-53vox-xax13-add-dual-format-artifact-id-support-to-runner-companions-que.ipd.md` | Update `work_cmd`, `agy_run`, `review_sequence`, `question_inbox`, and `partition` for dual-format IDs (`76yeh-wib20` R1, R4.1, R4.3, R5.1-R5.3, AC-1, AC-2, AC-7). | `executed:45fij-nif38` |
| 12 | `81qep-vug20` | `20261204-artifact-ids-12-81qep-vug20-add-dual-format-artifact-id-support-to-run-dashboard-viewer.ipd.md` | Update `run_dashboard`, `run_viewer`, `run_analytics_telemetry`, and `aw_profile` regexes for dual-format IDs (`76yeh-wib20` R1, R4.3, R5.1-R5.3, AC-1, AC-2, AC-7). | `executed:53vox-xax13` |
| 13 | `77wuy-hek50` | `20261204-artifact-ids-13-77wuy-hek50-add-per-repository-artifact-id-issuance-mode-config-mnemonic.ipd.md` | Add `.aw/config/project.json` issuance mode policy, `mnemonic_setid` cutover, pure `artifact_naming` mnemonic helpers, and cross-worktree lock-guarded `MNCuVCu-CuVCuMN` allocator (`76yeh-wib20` R2.1-R2.6, R3.1-R3.5, R4.2, AC-4, AC-5, AC-8). | `executed:46guc-fag89`, `executed:81qep-vug20` |
| 14 | `51sup-roz29` | `20261204-artifact-ids-14-51sup-roz29-add-mnemonic-set-id-rules-and-wire-specs-backlog-and-ipd-sca.ipd.md` | Wire `specs`, `backlog`, `ipd_authoring`, and `cli` (`aw specs new --set`) to lock-guarded allocation and mnemonic `<setid>` rules, aligning existing spec tests (`76yeh-wib20` R2.1-R2.5, R3.1-R3.5, R4.2, AC-4, AC-5, AC-8). | `executed:77wuy-hek50` |
| 15 | `70xom-bav38` | `20261204-artifact-ids-15-70xom-bav38-wire-remaining-artifact-minters-standalone-rename-mnemonics.ipd.md` | Route `releases`, `prompts`, `research_cmd`, `set_records`, `ipd_authoring`, and `artifact_rename` through lock-guarded allocation and mnemonic `<setid>` defaults, add `check.setid-mnemonic` in `check_engine`, and align affected existing tests (`76yeh-wib20` R2.1-R2.6, R3.1-R3.5, R4.2, AC-4, AC-5, AC-8). | `executed:51sup-roz29` |
| 16 | `79soz-mad25` | `20261204-artifact-ids-16-79soz-mad25-add-opt-in-artifact-id-enablement-preflight-mixed-format-reh.ipd.md` | Implement opt-in `aw migrate artifact-ids` enablement/pause preflight, run end-to-end mixed-format repository rehearsal, and sync CLI help, `.aw/QUICKSTART.md`, and standing specs (`76yeh-wib20` R6, AC-6, AC-7, AC-8). | `executed:70xom-bav38` |

## Completion criteria (the whole Set is done only when)

- Dual-format validators, pattern constants, explicit lookup normalization, free-text extraction, filename parsing, and core metadata/adoption/ref/selector readers accept both `MNCuVCu-CuVCuMN` and legacy six-character IDs without regressions. Owner: `93day-tot39`.
- Check engine, research contract, IPD schema/lint, runner core, commit identity trailers, and completion verification handle both canonical ID forms. Owners: `64hiw-mat56`, `45fij-nif38`.
- Every consumer module, pre-commit hook, diagnostic, runner companion, and observability reader across `agent_workflows/` handles both canonical ID forms. Owners: `47yek-wer64`, `66bit-yoh27`, `30zam-viv94`, `46guc-fag89`, `53vox-xax13`, `81qep-vug20`.
- Per-repository `.aw/config/project.json` issuance gating, cross-worktree lock-guarded `MNCuVCu-CuVCuMN` allocation, mnemonic `<setid>` enforcement across all artifact creators and renames, and `check.setid-mnemonic` are implemented and tested. Owners: `77wuy-hek50`, `51sup-roz29`, `70xom-bav38`.
- Opt-in enablement preflight, pause-issuance compatibility, isolated mixed-format repository rehearsal, and specification/help synchronization pass validation. Owner: `79soz-mad25`.

## Cross-IPD validation

- End-to-end mixed-format repository rehearsal exercising creation, lookup, `aw find`, `aw check`, `aw attention`, index rebuild, rollback before issuance, and pausing issuance after a current-format ID exists is performed by `79soz-mad25`.
- Full repository `python3 -m mypy agent_workflows`, `ruff`, `aw check-local-leaks`, `pre-commit`, and bare `python3 -m pytest` verification across the completed Set is performed by `79soz-mad25`.

## Deferred / out of scope (with reason)

- Bulk rekeying of existing six-character artifact IDs or rewriting historical filenames and append-only logs: excluded by design in spec `76yeh-wib20` to preserve permanent citations and history bytes.
  - Carrier-Declined: intentional exclusion by spec `76yeh-wib20` (existing six-character IDs remain permanent and valid on read)
- Changing non-artifact identifiers (run IDs, attempt IDs, session IDs, Git hashes, `E-01`/`V-01`/`OQ-01`): excluded by spec `76yeh-wib20` Scope.
  - Carrier-Declined: intentional exclusion by spec `76yeh-wib20` (unrelated identifier classes retain their own contracts)
- Updating one-time pre-v2 legacy metadata migration modules (`agent_workflows/migrations/m0001_*.py`): excluded because `aw migrate artifact-ids` preflight requires `metadata_schema >= 2` with no pending `m0001` before `id10` issuance can be enabled (spec `76yeh-wib20` R6.3).
  - Carrier-Declined: pre-v2 `m0001` migration runs strictly on `id6` repositories before `id10` enablement

## Scope check

- Over-scope: none. This orchestrator performs no direct edits and delegates every deliverable listed in its table to `93day-tot39`, `64hiw-mat56`, `45fij-nif38`, `47yek-wer64`, `66bit-yoh27`, `30zam-viv94`, `46guc-fag89`, `53vox-xax13`, `81qep-vug20`, `77wuy-hek50`, `51sup-roz29`, `70xom-bav38`, and `79soz-mad25`.
- Under-scope: none. Every previously unowned consumer module, remaining artifact minter, and `check.setid-mnemonic` rule surfaced in `OQ-01` / `F-04` is assigned to a child plan (12 of 13 children stay at `<= 8` work files; reviewed child `70xom-bav38` holds 11 work files to align three affected existing test files alongside its minters; `oc_runipd.py` and `agy_runipd.py` inherit `runner_shared.ID6_RE` by re-export under `45fij-nif38`), and superseded plans `25gob-ceh80`, `57wuc-fon53`, and `62tim-vaj20` have been retired.

## Required tests / validation

This orchestrator runs no tests directly. Whole-Set mixed-format rehearsal and full test/type/lint validation are performed by child `79soz-mad25` (Order 16).

## Open questions

### OQ-01: How should Set `artifact-ids` close the ~28 unowned consumer modules and 5 additional artifact-minting modules?

- Blocking: yes
- Status: resolved
- Finding: F-04
- Owner: maintainer
- Resolution or deferral rationale: RESOLVED 2026-12-04 by the user via /askme: Option 1 (add new numbered child plans to `12cub-gaj65` covering all ~28 unowned consumer modules and 5 additional minting modules; aligned with Option 2 on `25gob-ceh80` and Option 1 on `57wuc-fon53`). Executed on 2026-12-04: authored right-sized replacement children `64hiw-mat56` (05), `45fij-nif38` (06), `47yek-wer64` (07), `66bit-yoh27` (08), `30zam-viv94` (09), `46guc-fag89` (10), `53vox-xax13` (11), `81qep-vug20` (12), `77wuy-hek50` (13), `51sup-roz29` (14), `70xom-bav38` (15), and `79soz-mad25` (16); superseded `25gob-ceh80`, `57wuc-fon53`, and `62tim-vaj20`; updated `12cub-gaj65`'s table and confirmation rows.

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result (which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste `aw find plans 93day-tot39` showing `93day-tot39` under `.aw/records/plans/executed/` with `status: executed` (spec `76yeh-wib20` R1, R4.1, R4.3, R4.4, R5.1-R5.3, AC-1..AC-3, AC-7).
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste `aw find plans 64hiw-mat56` showing `64hiw-mat56` under `.aw/records/plans/executed/` with `status: executed` (spec `76yeh-wib20` R1, R4.3, R5.1-R5.3, AC-1, AC-2, AC-7).
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `aw find plans 45fij-nif38` showing `45fij-nif38` under `.aw/records/plans/executed/` with `status: executed` (spec `76yeh-wib20` R1, R4.1, R4.3, R5.1-R5.3, AC-1..AC-3, AC-7).
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste `aw find plans 47yek-wer64` showing `47yek-wer64` under `.aw/records/plans/executed/` with `status: executed` (spec `76yeh-wib20` R1, R4.1, R4.3, R5.1-R5.3, AC-1..AC-3, AC-7).
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: paste `aw find plans 66bit-yoh27` showing `66bit-yoh27` under `.aw/records/plans/executed/` with `status: executed` (spec `76yeh-wib20` R1, R4.3, R5.1-R5.3, AC-1, AC-2, AC-7).
  - Observed evidence:
  - Result: pending

- [ ] V-06 validates E-06
  - Required evidence: paste `aw find plans 30zam-viv94` showing `30zam-viv94` under `.aw/records/plans/executed/` with `status: executed` (spec `76yeh-wib20` R1, R4.1, R5.1-R5.3, AC-1, AC-2, AC-7).
  - Observed evidence:
  - Result: pending

- [ ] V-07 validates E-07
  - Required evidence: paste `aw find plans 46guc-fag89` showing `46guc-fag89` under `.aw/records/plans/executed/` with `status: executed` (spec `76yeh-wib20` R1, R4.1, R4.3, R5.1-R5.3, AC-1, AC-2, AC-7).
  - Observed evidence:
  - Result: pending

- [ ] V-08 validates E-08
  - Required evidence: paste `aw find plans 53vox-xax13` showing `53vox-xax13` under `.aw/records/plans/executed/` with `status: executed` (spec `76yeh-wib20` R1, R4.1, R4.3, R5.1-R5.3, AC-1, AC-2, AC-7).
  - Observed evidence:
  - Result: pending

- [ ] V-09 validates E-09
  - Required evidence: paste `aw find plans 81qep-vug20` showing `81qep-vug20` under `.aw/records/plans/executed/` with `status: executed` (spec `76yeh-wib20` R1, R4.3, R5.1-R5.3, AC-1, AC-2, AC-7).
  - Observed evidence:
  - Result: pending

- [ ] V-10 validates E-10
  - Required evidence: paste `aw find plans 77wuy-hek50` showing `77wuy-hek50` under `.aw/records/plans/executed/` with `status: executed` (spec `76yeh-wib20` R2.1-R2.6, R3.1-R3.5, R4.2, AC-4, AC-5, AC-8).
  - Observed evidence:
  - Result: pending

- [ ] V-11 validates E-11
  - Required evidence: paste `aw find plans 51sup-roz29` showing `51sup-roz29` under `.aw/records/plans/executed/` with `status: executed` (spec `76yeh-wib20` R2.1-R2.5, R3.1-R3.5, R4.2, AC-4, AC-5, AC-8).
  - Observed evidence:
  - Result: pending

- [ ] V-12 validates E-12
  - Required evidence: paste `aw find plans 70xom-bav38` showing `70xom-bav38` under `.aw/records/plans/executed/` with `status: executed` (spec `76yeh-wib20` R2.1-R2.6, R3.1-R3.5, R4.2, AC-4, AC-5, AC-8).
  - Observed evidence:
  - Result: pending

- [ ] V-13 validates E-13
  - Required evidence: paste `aw find plans 79soz-mad25` showing `79soz-mad25` under `.aw/records/plans/executed/` with `status: executed` (spec `76yeh-wib20` R6, AC-6, AC-7, AC-8).
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:
1. **Approval & prerequisite gate:** Execute only after human approval (`status: approved`), governing spec `76yeh-wib20` approval, and prerequisites `executed:49hok-bak49` (already satisfied), `executed:58saq-qas76`, and `executed:12fed-fuf45`. When dispatching the full Set under a runner, pass `--ack-spec-edits` (spec `72bir-bef11`) because child `79soz-mad25` (Order 16) updates three implemented `.spec.md` files.
2. **Scope fence:** This orchestrator performs zero direct code or documentation edits; its `scope_paths` (recorded in `.aw/records/meta/12cub-gaj65.jsonl`, inspected with `aw show 12cub-gaj65`) contains only this plan file.
3. **Validation honesty (hard MUST):** For any manual retirement, paste actual `aw find plans <id6>` output into `V-01..V-13` `Observed evidence:` fields before marking `V-*` as `pass`. Under runner retirement, the runner verifies every declared child is `executed` on disk before retiring `12cub-gaj65`.
4. **Isolation, commit, and push hygiene:** Work inside an isolated git worktree (never edit directly on `main`), commit only modified paths through `aw commit` (never raw `git commit`, `git add -A`, `-a`, or `--no-verify`), and never push, tag, or release without an explicit human directive.
5. **Lifecycle transition (conditional ownership):** When run under a runner (`aw oc run` / `aw agy run`), the runner retires `12cub-gaj65` to `.aw/records/plans/executed/` automatically once every child in `## Child IPDs, sequence, and dependencies` reaches `executed` on disk; do NOT run `aw ipd finalize` or `git mv` manually. In a standalone retirement after all children reach `executed`, finalize via `aw ipd finalize 12cub-gaj65 --apply` (never raw `git mv`).
