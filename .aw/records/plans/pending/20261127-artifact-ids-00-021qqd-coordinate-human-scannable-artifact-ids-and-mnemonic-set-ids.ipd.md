---
id: 021qqd
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/021qqd.jsonl; use `aw show 021qqd`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Coordinate human-scannable artifact IDs and mnemonic set IDs

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

Coordinate the phased transition from six-character base36 artifact IDs (`[0-9a-z]{6}`) and ID-shaped set IDs to human-scannable `MNCuVCu-CuVCuMN` artifact IDs (where `M` is `1-9`, `N` is `0-9`, `Cu` is a lowercase ASCII consonant excluding `l`, and `V` is a lowercase ASCII vowel `aeiou`, for example `43bim-tox82`, spec `2aqq1c` R1) and letter-first mnemonic set IDs (`2aqq1c` R2) without breaking any existing artifact, history log, or concurrent infrastructure cutover.

## Scope

Orchestrate the sequential child plans (`k4c3jb`, `cjq541`, `k6s16e`, `1k9mzr`) implementing spec `2aqq1c` after prerequisites `metastore` (`63ib9r`, already `executed`), `selectors` (`3xwbvs`, pending), and `comphome` (`92ujfc`, pending) have executed. Performs zero direct code or documentation edits itself. See `OQ-01` for the unresolved Set-wide scope decision covering ~28 unowned consumer modules and 5 additional artifact-minting modules (`releases.py`, `prompts.py`, `research_cmd.py`, `set_records.py`, `artifact_rename.py`) outside the four current children.

## Goal

Deliver spec `2aqq1c` (`R1`-`R6`, `AC-1`-`AC-6`) in strict reader-before-writer order across its child plans: dual-format core readers (`k4c3jb`), dual-format checks and runners (`cjq541`), current-format allocator and mnemonic set ID enforcement (`k6s16e`), and opt-in rollout preflight, rehearsal, and spec sync (`1k9mzr`), plus any additional child plans decided under `OQ-01`.

```mermaid
flowchart TD
    PRE["Prerequisites: 63ib9r (executed); 3xwbvs, 92ujfc (pending)"] --> C1["Order 01 (k4c3jb): Grammar, normalizer, core readers"]
    C1 --> C2["Order 02 (cjq541): Checks, lint, runners, commit helper, completion"]
    C2 --> C3["Order 03 (k6s16e): Allocator, issuance gate, mnemonic set IDs"]
    C3 --> C4["Order 04 (1k9mzr): Enablement preflight, rehearsal, docs sync"]
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Child plan execution confirmation

- [ ] E-01 CONFIRM k4c3jb REACHED executed
  - Depends on: none
  - Expected outcome: Child plan `k4c3jb` (Order 01: dual-format artifact ID grammar, pattern constants, normalizer, filename parsing, and core readers, spec `2aqq1c` R1, R4.1, R4.3, R4.4, R5.1-R5.3, AC-1, AC-2, AC-3) is in `.aw/records/plans/executed/` with `status: executed`.
  - Execution state: pending

- [ ] E-02 CONFIRM cjq541 REACHED executed
  - Depends on: E-01
  - Expected outcome: Child plan `cjq541` (Order 02: dual-format checks, research contract, IPD schema/lint, runners, commit helper, and completion verification, spec `2aqq1c` R1, R4.1, R4.3, R5.1-R5.3, AC-1, AC-2, AC-3) is in `.aw/records/plans/executed/` with `status: executed`.
  - Execution state: pending

- [ ] E-03 CONFIRM k6s16e REACHED executed
  - Depends on: E-02
  - Expected outcome: Child plan `k6s16e` (Order 03: `MNCuVCu-CuVCuMN` allocator, issuance gate, and mnemonic set ID enforcement, spec `2aqq1c` R2, R3, R4.2, AC-4, AC-5) is in `.aw/records/plans/executed/` with `status: executed`.
  - Execution state: pending

- [ ] E-04 CONFIRM 1k9mzr REACHED executed
  - Depends on: E-03
  - Expected outcome: Child plan `1k9mzr` (Order 04: opt-in enablement preflight, mixed-format rehearsal, and docs/spec sync, spec `2aqq1c` R6, AC-6) is in `.aw/records/plans/executed/` with `status: executed`.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `k4c3jb` | `20261127-artifact-ids-01-k4c3jb-add-dual-format-artifact-id-grammar-normalizer-and-core-read.ipd.md` | Add authoritative `MNCuVCu-CuVCuMN` and legacy `id6` pattern constants, validators, normalizer, free-text extractor, clustered filename parsing, and core metadata/adoption/ref/selector readers (`2aqq1c` R1, R4.1, R4.3, R4.4, R5.1-R5.3, AC-1..AC-3). | `executed:63ib9r`, `executed:3xwbvs`, `executed:92ujfc` |
| 02 | `cjq541` | `20261127-artifact-ids-02-cjq541-add-dual-format-artifact-id-support-to-checks-lint-runners-a.ipd.md` | Update `check_engine`, `research_contract`, `ipd_schema` (including string-form `Item-Dependencies` and `Carrier:`), `ipd_lint`, `runner_shared`, `git_commit_helper`, and verify `completion` for both canonical ID forms (`2aqq1c` R1, R4.1, R4.3, R5.1-R5.3, AC-1..AC-3). | `executed:k4c3jb` |
| 03 | `k6s16e` | `20261127-artifact-ids-03-k6s16e-add-mncuvcu-cuvcumn-id-allocator-issuance-gate-and-mnemonic.ipd.md` | Implement uniform CSPRNG `MNCuVCu-CuVCuMN` allocation with lock-guarded uniqueness/retry, per-repo issuance gate, and mnemonic `<setid>` enforcement on new specs, plans, and backlog graduations (`2aqq1c` R2, R3, R4.2, AC-4, AC-5). | `executed:cjq541` |
| 04 | `1k9mzr` | `20261127-artifact-ids-04-1k9mzr-add-opt-in-artifact-id-enablement-preflight-mixed-format-reh.ipd.md` | Add opt-in enablement/pause preflight in migration and config flows, run end-to-end mixed-format repository rehearsal, and sync naming/organization/metadata specs and CLI help (`2aqq1c` R6, AC-6). | `executed:k6s16e` |

## Completion criteria (the whole Set is done only when)

- Dual-format validators, pattern constants, explicit lookup normalization, free-text extraction, filename parsing, and core metadata/adoption/ref/selector readers accept both `MNCuVCu-CuVCuMN` and legacy six-character IDs without regressions on existing records. Owner: `k4c3jb`.
- Check engine, research contract, IPD schema/lint, runners, commit helper, and shell completion verification handle both canonical ID forms. Owner: `cjq541`.
- Lock-guarded `MNCuVCu-CuVCuMN` allocation, per-repository issuance gating, and letter-first mnemonic `<setid>` enforcement (forbidding artifact IDs in new `<setid>` slots) are implemented and tested. Owner: `k6s16e`.
- Opt-in enablement preflight, pause-issuance compatibility, isolated mixed-format repository rehearsal, and specification/help synchronization pass validation. Owner: `1k9mzr`.

## Cross-IPD validation

- End-to-end mixed-format repository rehearsal exercising creation, lookup, `aw find`, `aw check`, `aw attention`, index rebuild, rollback before issuance, and pausing issuance after a current-format ID exists is performed by `1k9mzr`.
- Full repository `python3 -m mypy agent_workflows`, `ruff`, `aw check-local-leaks`, and bare `python3 -m pytest` verification across the completed Set is performed by `1k9mzr`.

## Deferred / out of scope (with reason)

- Bulk rekeying of existing six-character artifact IDs or rewriting historical filenames and append-only logs: excluded by design in spec `2aqq1c` to preserve permanent citations and history bytes.
  - Carrier-Declined: intentional exclusion by spec `2aqq1c` (existing six-character IDs remain permanent and valid on read)
- Changing non-artifact identifiers (run IDs, attempt IDs, session IDs, Git hashes, `E-01`/`V-01`/`OQ-01`): excluded by spec `2aqq1c` Scope.
  - Carrier-Declined: intentional exclusion by spec `2aqq1c` (unrelated identifier classes retain their own contracts)

## Scope check

- Over-scope: none. This orchestrator performs no direct edits and delegates every deliverable to its child plans.
- Under-scope: OPEN (`OQ-01`, finding `F-04`). Static audit across `agent_workflows/` found two Set-wide gaps not assigned to any of the four current children (`k4c3jb`, `cjq541`, `k6s16e`, `1k9mzr`): (1) ~28 consumer modules (including direct callees `review_findings.py`, `reviews.py`, `ipd_set_plan.py`, `releases.py`, `attention.py`, `plans.py`, metadata-log readers in `specs.py`/`backlog.py`/`ipd_authoring.py`, plus `ipd_lifecycle.py`, `plans_index/archive/refs.py`, `prompts*.py`, `research_cmd/index.py`, `set_records.py`, `status_set.py`, `meta_cli.py`, `artifact_rename.py`, `cli.py`, `hooks/*`, `doctor.py`, `production_checks.py`, `spec_citations.py`, `work_cmd.py`, `agy_run.py`, `review_sequence.py`, `question_inbox.py`, `run_dashboard/viewer/analytics`, `aw_profile.py`, and `partition.py`) still enforce six-character `id6` only; and (2) 5 additional minting modules (`releases.py`, `prompts.py`, `research_cmd.py`, `set_records.py`, and `artifact_rename.py`, which also assigns `set_id=mint_id6` for standalone renames) still call `mint_id6` directly outside `k6s16e`.

## Required tests / validation

This orchestrator runs no tests directly. Whole-Set mixed-format rehearsal and full test/type/lint validation are performed by child `1k9mzr` (Order 04).

## Open questions

### OQ-01: How should Set `artifact-ids` close the ~28 unowned consumer modules and 5 additional artifact-minting modules?

- Blocking: yes
- Status: open
- Finding: F-04
- Owner: maintainer
- Resolution or deferral rationale: Static code audit during Round 1 review of `021qqd` found that none of the four declared children (`k4c3jb`, `cjq541`, `k6s16e`, `1k9mzr`) owns updating (a) ~28 consumer modules that still reject `43bim-tox82` via six-character `is_valid_id6`/`ID6_RE` or hardcoded `[0-9a-z]{6}` regexes (including `attention.py`, `reviews.py`, `review_findings.py`, `ipd_set_plan.py`, `releases.py`, `plans.py`, `ipd_lifecycle.py`, `plans_index.py`, `status_set.py`, `meta_cli.py`, `hooks/*`, and read sites in `specs.py`/`backlog.py`/`ipd_authoring.py`/`cli.py`), or (b) 5 additional minting modules (`releases.py`, `prompts.py`, `research_cmd.py`, `set_records.py`, `artifact_rename.py`) covered by spec `2aqq1c` Scope (which names all tracked `.aw/records/` trees). Without closing these gaps, `1k9mzr`'s mixed-format rehearsal (`aw attention`, `aw check`) will fail and `021qqd` could retire before all record types support `id10`. Recommended answer (strength: medium): add numbered child plan(s) to `021qqd` before `k6s16e`/`1k9mzr` covering the ~28 unowned consumer modules and the 5 remaining minting/mnemonic-setid modules (or alternatively widen `artifact_core.is_valid_id6`/`mint_id6` in `k4c3jb`/`k6s16e` and add one focused child plan for the ~10 custom regexes and `artifact_rename.py`).

## Coverage findings

- "Under-scope: OPEN (`OQ-01`, finding `F-04`). Static audit across `agent_workflows/` found two Set-wide gaps not assigned to any of the four current children (`k4c3jb`, `cjq541`, `k6s16e`, `1k9mzr`):"
- "(1) ~28 consumer modules (including direct callees `review_findings.py`, `reviews.py`, `ipd_set_plan.py`, `releases.py`, `attention.py`, `plans.py`, metadata-log readers in `specs.py`/`backlog.py`/`ipd_authoring.py`, plus `ipd_lifecycle.py`, `plans_index/archive/refs.py`, `prompts*.py`, `research_cmd/index.py`, `set_records.py`, `status_set.py`, `meta_cli.py`, `artifact_rename.py`, `cli.py`, `hooks/*`, `doctor.py`, `production_checks.py`, `spec_citations.py`, `work_cmd.py`, `agy_run.py`, `review_sequence.py`, `question_inbox.py`, `run_dashboard/viewer/analytics`, `aw_profile.py`, and `partition.py`) still enforce six-character `id6` only"
- "(2) 5 additional minting modules (`releases.py`, `prompts.py`, `research_cmd.py`, `set_records.py`, and `artifact_rename.py`, which also assigns `set_id=mint_id6` for standalone renames) still call `mint_id6` directly outside `k6s16e`."
- "plus any additional child plans decided under `OQ-01`."

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result (which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste `aw find plans k4c3jb` showing `k4c3jb` under `.aw/records/plans/executed/` with `status: executed` (spec `2aqq1c` R1, R4.1, R4.3, R4.4, R5.1-R5.3, AC-1, AC-2, AC-3).
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste `aw find plans cjq541` showing `cjq541` under `.aw/records/plans/executed/` with `status: executed` (spec `2aqq1c` R1, R4.1, R4.3, R5.1-R5.3, AC-1, AC-2, AC-3).
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `aw find plans k6s16e` showing `k6s16e` under `.aw/records/plans/executed/` with `status: executed` (spec `2aqq1c` R2, R3, R4.2, AC-4, AC-5).
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste `aw find plans 1k9mzr` showing `1k9mzr` under `.aw/records/plans/executed/` with `status: executed` (spec `2aqq1c` R6, AC-6).
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:
1. **Approval & prerequisite gate:** Execute this Set only after `OQ-01` is resolved by the maintainer, after human approval (`status: approved`, recorded with `aw ipd set approved 021qqd --by-human`), after governing spec `2aqq1c` (currently `to-review`) reaches `approved`, and after prerequisites `executed:63ib9r` (already satisfied), `executed:3xwbvs`, and `executed:92ujfc` are satisfied on disk.
2. **Scope fence:** This orchestrator performs zero direct code or documentation edits; its `scope_paths` (recorded in `.aw/records/meta/021qqd.jsonl`, inspected with `aw show 021qqd`) contains only this plan file.
3. **Validation honesty (hard MUST):** For any manual retirement, paste actual `aw find plans <id6>` output into `V-01..V-04` `Observed evidence:` fields before marking `V-*` as `pass`. Under runner retirement, the runner verifies every declared child is `executed` on disk before retiring `021qqd`.
4. **Isolation, commit, and push hygiene:** Work inside an isolated git worktree (never edit directly on `main`), commit only modified paths through `aw commit` (never raw `git commit`, `git add -A`, `-a`, or `--no-verify`), and never push, tag, or release without an explicit human directive.
5. **Lifecycle transition (conditional ownership):** When run under a runner (`aw oc run` / `aw agy run`), the runner retires `021qqd` to `.aw/records/plans/executed/` automatically once every child in `## Child IPDs, sequence, and dependencies` reaches `executed` on disk; do NOT run `aw ipd finalize` or `git mv` manually. In a standalone retirement after all children reach `executed`, finalize via `aw ipd finalize 021qqd --apply` (never raw `git mv`).
