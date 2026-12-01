# IPD: Clear 21 post-migration aw check meta findings across m0001, meta checks, and source records

- Date: 2026-11-30
- Kind: child
- Concern: During `5qyba0` rehearsal (`run-20261130T043438Z-3007337`), `aw check meta --agent` exited 1 with 21 error findings on the migrated clone (blocking `cxxmyv` E-10 and spec `4sd62s` AC-7, which require 0 findings), tracked in backlog `w2g712`. All 21 findings decompose into 5 concrete root causes: 7 legacy executed plans declaring `- Status: DONE (...)` not canonicalized to `"executed"` by `m0001_convert`; 2 root research assessments declaring `status: reference` sitting outside `research/reference/202610/`; 6 non-record templates (`prompt-library/` and `*-template.md`) excluded by `m0001` but indexed as orphans by `artifact_meta`; 4 reviews containing `## Round 1 escalation` matched as a duplicate Round 1 by unanchored regexes in `meta_cli` and `artifact_meta`; 1 research record (`xjsc9k`) declaring non-blessed `model: claude-opus-5-5` with no filename model facet; and 1 `to-review` spec (`ayfyie`) whose filename Set (`ayfyie`) disagrees with its declared `- Set: ocsync`.
- Scope: Canonicalize IPD status aliases in `m0001_convert.build_record_log`; exclude `"prompt-library"` and `*-template.md` from cache indexing in `artifact_meta.py` (and `.aw/system/cutover/metastore-code.cutover.patch`); anchor review round-heading regexes in `meta_cli.py` and `artifact_meta.py` (and `metastore-code.cutover.patch`); repair the 4 pre-existing source-record drift files (`offdhr`, `7ry5kv`, `xjsc9k`, `ayfyie`); and add behavioral regression tests in `tests/test_check_meta.py` and `tests/test_m0001_conversion.py`.
- Scope-Paths: .aw/records/plans/pending/20261130-metastore-343-n8c11t-clear-21-post-migration-aw-check-meta-findings-across-m0001.ipd.md, agent_workflows/migrations/m0001_convert.py, agent_workflows/artifact_meta.py, agent_workflows/meta_cli.py, .aw/system/cutover/metastore-code.cutover.patch, .aw/records/research/, .aw/records/specs/to-review/, tests/test_check_meta.py, tests/test_m0001_conversion.py
- Item-Dependencies: executed:wej4v0
- Status: to-review
- Review-Depth: standard
- Short-Description: Resolve all 21 post-migration aw check meta findings in m0001_convert, artifact_meta, meta_cli, cutover code patch, and 4 source records
- Work-Kind: bug
- Priority: high
- From-Spec: 4sd62s
- From-Backlog: w2g712
- Blocks-Release: next
- Set: metastore
- Order: 343
- Highest E allocated: 05
- Author: antigravity/gemini
- Id: n8c11t

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history

- 2026-12-01 to-review (aw set): Authored review-ready metastore cutover rehearsal prerequisite plan from 5qyba0 findings
- 2026-12-01 draft (antigravity/gemini): created.

## Goal

Eliminate all 21 `aw check meta` error findings reproduced on the migrated rehearsal clone so `aw check meta` exits 0 with zero findings during `5qyba0` and `cxxmyv` (spec `4sd62s` AC-7).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: `m0001` canonicalization and `artifact_meta` / `meta_cli` fixes

- [ ] E-01 In `agent_workflows/migrations/m0001_convert.py::build_record_log`, when `art_type == "ipd"` and `status` is extracted from legacy bullet headers, normalize the status alias through `plans.normalize_status(status) or status` so legacy `- Status: DONE (...)` plans (`qhh6mb`, `px86eh`, `4025ak`, `scowgo`, `5by84z`, `g3wg0d`, `o7ilfm`) migrate with canonical status `"executed"` instead of `"done"`, eliminating the 7 `meta.disposition-drift` findings.
  - Depends on: none
  - Expected outcome: Legacy executed plans declaring `- Status: DONE (...)` convert to canonical `"executed"` in both the event log and the in-file status mirror.
  - Execution state: pending

- [ ] E-02 Update `agent_workflows/artifact_meta.py`, `agent_workflows/meta_cli.py`, and the corresponding hunks in `.aw/system/cutover/metastore-code.cutover.patch`: (1) add `"prompt-library"` to `artifact_meta._FRESHNESS_EXCLUDED_DIRS` and make `artifact_meta._detect_file_role` return `(None, None, None)` for non-artifact template files (`fname.lower().endswith("-template.md")` or `attention_contract.is_nonartifact_name(fname)`), eliminating the 6 `meta.invalid-record` findings on `prompt-library/` (4 files) and research `*-template.md` (2 files); and (2) anchor `meta_cli._ROUND_HEADING_RE` and the review round-heading regex in `artifact_meta.load_review_file` to `r"^##\s+Round\s+(\d+)\s*$"` with `re.MULTILINE | re.IGNORECASE` (matching `review_findings._ROUND_RE`), eliminating the 4 `meta.review-rounds-drift` findings (`t0jyb2`, `lr0lln`, `swps4w`, `muza7y`).
  - Depends on: E-01
  - Expected outcome: Both `main` and `.aw/system/cutover/metastore-code.cutover.patch` exclude `prompt-library/` and `*-template.md` from cache indexing and anchor review round-heading parsing to exact `## Round N` headings.
  - Execution state: pending

### Task group 2: source-record drift repairs on `main`

- [ ] E-03 Repair the 4 pre-existing source-record drift files on `main`: (1) move `.aw/records/research/20261016-testprune-01-offdhr-test-prune-baseline.assessment.md` and `.aw/records/research/20261016-testtier-01-7ry5kv-test-tier-baseline.assessment.md` into `.aw/records/research/reference/202610/` (updating the path citation in `.aw/records/research/20261016-testprune-03-zsxu7f-test-prune-final-report.assessment.md` and refreshing the research index if tracked), clearing the remaining 2 `meta.disposition-drift` findings; (2) clear `model: claude-opus-5-5` to blank `model: ` in `.aw/records/research/reference/202610/20261016-rq-01-xjsc9k-runner-question-channels.findings.md`, clearing `meta.research-facet-drift`; and (3) regroup `.aw/records/specs/to-review/20261115-ayfyie-01-ayfyie-oc-update-models-multiharness.spec.md` to Set `ocsync` via `aw group specs ayfyie --set ocsync --order 01 --apply` (producing `20261115-ocsync-01-ayfyie-oc-update-models-multiharness.spec.md`), clearing `meta.filename-set-drift`.
  - Depends on: none
  - Expected outcome: `offdhr` and `7ry5kv` live in `research/reference/202610/`, `xjsc9k` has a blank `model:` matching its filename, and `ayfyie`'s filename Set matches `- Set: ocsync`.
  - Execution state: pending

### Task group 3: behavioral tests and validation

- [ ] E-04 Add behavioral regression tests in `tests/test_m0001_conversion.py` and `tests/test_check_meta.py` proving: (1) an IPD carrying `- Status: DONE (legacy)` converts to canonical status `"executed"` and passes `aw check meta` with zero `meta.disposition-drift`; (2) files under `.aw/records/prompt-library/` and research `*-template.md` files are excluded from cache indexing and produce zero `meta.invalid-record` findings; and (3) a review containing `## Round 1` followed by `## Round 1 escalation` yields round list `[1]` in both `artifact_meta.load_review_file` and `meta_cli` with zero `meta.review-rounds-drift`.
  - Depends on: E-02, E-03
  - Expected outcome: New regression tests pass and exercise all three code-fix categories directly.
  - Execution state: pending

- [ ] E-05 Run `python3 -m pytest tests/test_check_meta.py tests/test_m0001_conversion.py tests/test_find_single_read.py tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py`, verify `aw check all` reports zero new issues for `offdhr`, `7ry5kv`, `xjsc9k`, and `ayfyie`, and run the bare core test suite (`python3 -m pytest`).
  - Depends on: E-04
  - Expected outcome: All targeted suites, both cutover patch guards, `aw check all` checks on the repaired records, and the bare core test suite pass with 0 failures.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/plans.py::normalize_status` already maps `"done"` to canonical `"executed"`; `m0001_convert.build_record_log` omitted that normalization step.
- `agent_workflows/migrations/m0001_discover.py`, `agent_workflows/migrations/chain.py`, `agent_workflows/attention_contract.py::is_nonartifact_name`, and `.aw/system/cutover/metastore-acceptance-demo.sh` all exclude `prompt-library/` and `*-template.md`; `artifact_meta._FRESHNESS_EXCLUDED_DIRS` and `artifact_meta._detect_file_role` were the only indexers missing those exclusions.
- `tests/test_find_single_read.py` (patched in `metastore-code.cutover.patch`) asserts `count <= 2` opens on `conformance-results-template.md`; skipping `*-template.md` in `artifact_meta._detect_file_role` reduces opens to 1 and keeps that test green.
- `agent_workflows/review_findings.py::_ROUND_RE` is anchored (`^##\s+Round\s+(\d+)\s*$`, `re.IGNORECASE`), whereas `meta_cli._ROUND_HEADING_RE` and `artifact_meta.load_review_file` omitted `\s*$`, matching `## Round 1 escalation` on 4 historical reviews (`t0jyb2`, `lr0lln`, `swps4w`, `muza7y`).
- `xjsc9k`'s `claude-opus-5-5` token is not in `agent_workflows/data/research-models.toml` or `.aw/config/research-models.toml`; clearing `model:` to blank matches every other `.findings.md` without a filename model facet and preserves existing path citations in `49sv63`.
- Executed plan `z1fxk7` cites `From-Spec: ayfyie` by `id6`; per `AGENTS.md`, executed plans must not be edited when regrouping `ayfyie`.

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `m0001_convert.build_record_log` vs `meta_cli._check_disposition_drift` | 7 legacy executed plans (`qhh6mb`, `px86eh`, `4025ak`, `scowgo`, `5by84z`, `g3wg0d`, `o7ilfm`) declare `- Status: DONE (...)` and emit `"done"` instead of `"executed"`, causing 7 `meta.disposition-drift` findings. |
| F-02 | `.aw/records/research/` root assessments `offdhr` and `7ry5kv` | Both declare `status: reference` (`created: 20261016`) but sit at the hot research root instead of `research/reference/202610/`, causing 2 `meta.disposition-drift` findings. |
| F-03 | `artifact_meta._FRESHNESS_EXCLUDED_DIRS` and `artifact_meta._detect_file_role` | Missing `"prompt-library"` and `*-template.md` exclusions index 6 non-record templates as orphans, causing 6 `meta.invalid-record` findings post-migration. |
| F-04 | `meta_cli._ROUND_HEADING_RE` and `artifact_meta.load_review_file` | Missing `\s*$` matches `## Round 1 escalation` as a duplicate Round 1 on `t0jyb2`, `lr0lln`, `swps4w`, and `muza7y`, causing 4 `meta.review-rounds-drift` findings. |
| F-05 | Source records `xjsc9k` and `ayfyie` | `xjsc9k` has `model: claude-opus-5-5` with no filename facet (1 `meta.research-facet-drift`); `ayfyie` has filename Set `ayfyie` vs declared `- Set: ocsync` (1 `meta.filename-set-drift`). |

## Proposed changes (ordered, validatable)

1. E-01: Normalize IPD status aliases via `plans.normalize_status` in `m0001_convert.build_record_log`.
2. E-02: Exclude `"prompt-library"` and `*-template.md` in `artifact_meta.py` and anchor review round regexes in `meta_cli.py` and `artifact_meta.py` (synced into `metastore-code.cutover.patch`).
3. E-03: Repair source records `offdhr`, `7ry5kv`, `xjsc9k`, and `ayfyie` on `main`.
4. E-04: Add behavioral regression tests in `tests/test_m0001_conversion.py` and `tests/test_check_meta.py`.
5. E-05: Run targeted suites, cutover patch guards, `aw check all`, and bare core pytest.

```mermaid
flowchart TD
    A["21 aw check meta findings (w2g712)"] --> B["E-01: Normalize DONE -> executed in m0001_convert (7 findings)"]
    A --> C["E-02: Exclude prompt-library & *-template.md in artifact_meta + patch (6 findings)"]
    A --> D["E-02: Anchor Round N regex in meta_cli & artifact_meta + patch (4 findings)"]
    A --> E["E-03: Repair offdhr, 7ry5kv, xjsc9k, ayfyie on main (4 findings)"]
    B --> F["E-04 & E-05: Regression tests, cutover patch guards, aw check all"]
    C --> F
    D --> F
    E --> F
```

## Deferred / out of scope (with reason)

- Clearing AC-1, AC-1b, and AC-9 failures in `metastore-acceptance-demo.sh` and the cutover patches.
  - Carrier: i1gsan
- Reformatting and lint-cleaning `.aw/system/cutover/metastore-code.cutover.patch` under `ruff v0.4.4`.
  - Carrier: 3xpxrk
- Re-running `aw check meta` on the full migrated rehearsal clone.
  - Carrier: 5qyba0

## Scope check

- Over-scope: none. Every change maps 1-to-1 to the 21 findings recorded in backlog `w2g712` (7 + 2 + 6 + 4 + 1 + 1 = 21).
- Under-scope: none. Both `main` and `.aw/system/cutover/metastore-code.cutover.patch` are updated where `artifact_meta.py` is patched, so the fixes survive patch application.

## Required tests / validation

- `python3 -m pytest tests/test_check_meta.py tests/test_m0001_conversion.py tests/test_find_single_read.py`
- `python3 -m pytest tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py`
- `aw check all` (verifying zero drift findings for `offdhr`, `7ry5kv`, `xjsc9k`, and `ayfyie`)
- `python3 -m pytest` (bare core gate)

## Spec / documentation sync

- N/A: all 5 fixes conform to existing spec `4sd62s` contracts (`plans.normalize_status`, non-record template exclusions, anchored review round headings, and research/spec naming rules).

## Open questions

None open.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste `git diff -- agent_workflows/migrations/m0001_convert.py` showing `plans.normalize_status` canonicalizing IPD status aliases in `build_record_log`.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: paste `git diff -- agent_workflows/artifact_meta.py agent_workflows/meta_cli.py` and the matching hunk summary in `.aw/system/cutover/metastore-code.cutover.patch` showing `"prompt-library"` in `_FRESHNESS_EXCLUDED_DIRS`, `*-template.md` exclusion in `_detect_file_role`, and anchored `^##\s+Round\s+(\d+)\s*$` regexes in both `meta_cli.py` and `artifact_meta.py`.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: paste `git status --short -- .aw/records/research/ .aw/records/specs/to-review/` (or `git diff --stat` / `git diff --name-status`) showing `offdhr` and `7ry5kv` moved into `research/reference/202610/`, `zsxu7f` citation updated, `xjsc9k` `model:` cleared, and `ayfyie` renamed to `20261115-ocsync-01-ayfyie-oc-update-models-multiharness.spec.md`.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: paste `python3 -m pytest tests/test_check_meta.py tests/test_m0001_conversion.py tests/test_find_single_read.py -v` output showing all new and existing tests passing.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: paste the actual output of `python3 -m pytest tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py`, the relevant `aw check all` check showing zero findings on `offdhr`/`7ry5kv`/`xjsc9k`/`ayfyie`, and the bare core gate `python3 -m pytest` summary (0 failed).
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) and after `executed:wej4v0`. Commit all changes path-scoped through `aw commit n8c11t -- <paths>`, verify `aw ipd lint --phase pre-transition`, and finalize via `aw ipd finalize`. Never push.
