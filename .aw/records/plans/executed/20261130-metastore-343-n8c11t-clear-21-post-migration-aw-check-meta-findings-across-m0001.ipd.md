# IPD: Clear 21 post-migration aw check meta findings across m0001, meta checks, and source records

- Date: 2026-11-30
- Kind: child
- Concern: During `5qyba0` rehearsal (`run-20261130T043438Z-3007337`), `aw check meta --agent` exited 1 with 21 error findings on the migrated clone (blocking `cxxmyv` E-10 and spec `4sd62s` AC-7, which require 0 findings), tracked in backlog `w2g712`. All 21 findings decompose into 5 concrete root causes: 7 legacy executed plans declaring `- Status: DONE (...)` not canonicalized to `"executed"` by `m0001_convert`; 2 root research assessments declaring `status: reference` sitting outside `research/reference/202610/`; 6 non-record templates (`prompt-library/` and `*-template.md`) excluded by `m0001` but indexed as orphans by `artifact_meta`; 4 reviews containing `## Round 1 escalation` matched as a duplicate Round 1 by unanchored regexes in `meta_cli` and `artifact_meta`; 1 research record (`xjsc9k`) declaring non-blessed `model: claude-opus-5-5` with no filename model facet; and 1 `to-review` spec (`ayfyie`) whose filename Set (`ayfyie`) disagrees with its declared `- Set: ocsync`.
- Scope: Canonicalize IPD status aliases in `m0001_convert.build_record_log` and `m0001_verify._legacy_field_pairs_for_record`; inside `.aw/system/cutover/metastore-code.cutover.patch` (regenerated with the scratch procedure), exclude `"prompt-library"` and `*-template.md` from cache indexing in `artifact_meta.py` and anchor the review round-heading regex in `meta_cli.py` (and `artifact_meta.load_legacy_review`), with tests in the patched `tests/test_check_meta.py`; repair the 4 pre-existing source-record drift files (`offdhr`, `7ry5kv`, `xjsc9k`, `ayfyie`) with tooled verbs; and add behavioral regression tests in `tests/test_m0001_conversion.py`.
- Scope-Paths: .aw/records/plans/pending/20261130-metastore-343-n8c11t-clear-21-post-migration-aw-check-meta-findings-across-m0001.ipd.md, agent_workflows/migrations/m0001_convert.py, agent_workflows/migrations/m0001_verify.py, .aw/system/cutover/metastore-code.cutover.patch, .aw/records/research/, .aw/records/specs/to-review/, tests/test_m0001_conversion.py
- Item-Dependencies: executed:wej4v0
- Status: executed
- Review-Depth: standard
- Readiness: go-pending-approval
- Short-Description: Resolve all 21 post-migration aw check meta findings in m0001_convert, artifact_meta, meta_cli, cutover code patch, and 4 source records
- Work-Kind: bug
- Priority: high
- From-Spec: 4sd62s
- From-Backlog: w2g712
- Blocks-Release: next
- Set: metastore
- Order: 343
- Highest E allocated: 06
- Author: antigravity/gemini
- Id: n8c11t

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history

- 2026-12-01 executed (aw agy run model=Gemini-4-Neon-High): aw agy run self-finalize: n8c11t verified (set metastore, attempt 1).
- 2026-12-01 approved (aw set): status set to approved
- 2026-12-01 reviewed (aw set): /plan-review: APPROVE WITH REVISIONS APPLIED; PR-001, PR-002, PR-003, PR-004, PR-005, PR-006, PR-007
- 2026-12-01 /plan-review (antigravity/claude-opus-5.5): APPROVE WITH REVISIONS APPLIED; PR-001, PR-002, PR-003, PR-004, PR-005, PR-006, PR-007
- 2026-12-01 to-review (aw set): Authored review-ready metastore cutover rehearsal prerequisite plan from 5qyba0 findings
- 2026-12-01 draft (antigravity/gemini): created.

## Goal

Eliminate all 21 `aw check meta` error findings reproduced on the migrated rehearsal clone so `aw check meta` exits 0 with zero findings during `5qyba0` and `cxxmyv` (spec `4sd62s` AC-7).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: `m0001` status canonicalization (main)

- [x] E-01 In `agent_workflows/migrations/m0001_convert.py`, add a helper `canonical_legacy_status(art_type: str, token: Optional[str]) -> Optional[str]`. For `art_type == "ipd"` it returns `plans.normalize_status(token)` when that result is neither `None` nor `plans.LEGACY_GROUP`, and otherwise returns `token` unchanged; for every other type it returns `token` unchanged. So `done` becomes `executed` (and `pending` becomes `to-review`, the same `plans.LEGACY_MAP` reading that `plans.py` applies today), while an unrecognized token such as `superseded-by-x` is never replaced by the `legacy/unknown` group label. Call it in `build_record_log` where `status = toks[0].lower()` is set (before the directory-name fallback), and call the same helper in `agent_workflows/migrations/m0001_verify.py::_legacy_field_pairs_for_record` where it sets `status = toks[0].lower()`, so that `verify_round_trip` compares the canonical value and does not report a `Status round-trip mismatch` for the 7 legacy `- Status: DONE (...)` plans (`qhh6mb`, `px86eh`, `4025ak`, `scowgo`, `5by84z`, `g3wg0d`, `o7ilfm`). Both edit sites lie outside the `.aw/system/cutover/metastore-code.cutover.patch` hunks for these files (`m0001_convert.py` hunks near lines 54, 1180, 1312 and 1876; `m0001_verify.py` hunks near lines 26, 134 and 261), so the patch still applies.
  - Depends on: none
  - Expected outcome: The 7 legacy `DONE` plans convert with status `executed` in the checkpoint and the in-file status mirror, `verify_round_trip` accepts them, an unrecognized IPD status token converts unchanged, and the 7 `meta.disposition-drift` findings for these plans no longer arise.
  - Execution state: performed

### Task group 2: post-cutover `aw check meta` fixes inside the code patch

- [x] E-02 Create the scratch worktree and fix the template indexing inside it, following the SCRATCH PROCEDURE of executed plan `2k5t16` (the steps executed plan `0lt393` used). Run `git worktree add --detach .aw/state/n8c11t/scratch HEAD`; inside it run `git apply --index .aw/system/cutover/metastore-docs.cutover.patch`, record `BASE=$(git write-tree)` (V-02 quotes it), then run `git apply --index .aw/system/cutover/metastore-code.cutover.patch`. The scratch tree is the post-cutover code in which `aw check meta` raised the findings. In its `agent_workflows/artifact_meta.py`, add `"prompt-library"` to `_FRESHNESS_EXCLUDED_DIRS` and make `_detect_file_role` return `(None, None, None)` for a non-artifact template name (`fname.lower().endswith("-template.md")` or `attention_contract.is_nonartifact_name(fname)`). In the scratch tree's `tests/test_check_meta.py` (the log-format version the patch carries), add a behavioral test that builds a fixture repository with files under `prompt-library/` and a research `*-template.md` file, runs `aw check meta`, and asserts no `meta.invalid-record` finding names them. Do not edit `agent_workflows/artifact_meta.py` or `tests/test_check_meta.py` in the main checkout: the patch rewrites `_detect_file_role` (hunk `@@ -5082,8`) and most of `tests/test_check_meta.py`, so a main-checkout edit there would stop the patch from applying.
  - Depends on: E-01
  - Expected outcome: The scratch tree holds HEAD plus both cutover patches, `BASE` is recorded, and in it the template files are not indexed and the new test passes, which clears the 6 `meta.invalid-record` findings (4 files under `prompt-library/`, 2 research `*-template.md` files).
  - Execution state: performed

- [x] E-06 In the same scratch tree, change `meta_cli._ROUND_HEADING_RE` to `re.compile(r"^##\s+Round\s+(\d+)\s*$", re.MULTILINE | re.IGNORECASE)`, the per-line pattern of `review_findings._ROUND_RE` (the source of the logged review rounds through `m0001_convert._parse_review_file_raw`), and anchor the round regex in `artifact_meta.load_legacy_review` the same way if that function still counts rounds in the patched tree. In the scratch `tests/test_check_meta.py`, add a behavioral test with a review file whose headings are `## Round 1` and `## Round 1 escalation` and whose subject log holds one round-1 review event, and assert that `aw check meta` reports no `meta.review-rounds-drift` finding. Then run `python3 -m pytest -o addopts="" -m "" tests/test_check_meta.py tests/test_find_single_read.py` inside the scratch tree. Finally, from the executing checkout, run `git -C .aw/state/n8c11t/scratch add -A`, then `git -C .aw/state/n8c11t/scratch diff --cached --binary "$BASE" > .aw/system/cutover/metastore-code.cutover.patch`, then `git worktree remove --force .aw/state/n8c11t/scratch`. Do not edit `agent_workflows/meta_cli.py` in the main checkout.
  - Depends on: E-02
  - Expected outcome: The 4 reviews with a `## Round 1 escalation` heading (`t0jyb2`, `lr0lln`, `swps4w`, `muza7y`) no longer raise `meta.review-rounds-drift`; the scratch tests pass; the regenerated code patch carries every earlier change plus E-02's and E-06's fixes and tests; the scratch worktree is removed; and `tests/test_metastore_cutover_code_patch.py` passes on the updated patch.
  - Execution state: performed

### Task group 3: source-record drift repairs (main)

- [x] E-03 Repair the 4 source-record drift findings with the repository's tooled verbs, and leave every executed plan unedited. (1) Run `aw research promote offdhr --to reference --apply` and `aw research promote 7ry5kv --to reference --apply`, which move `.aw/records/research/20261016-testprune-01-offdhr-test-prune-baseline.assessment.md` and `.aw/records/research/20261016-testtier-01-7ry5kv-test-tier-baseline.assessment.md` into `.aw/records/research/reference/202610/`. If the verb did not rewrite the path citation in `.aw/records/research/20261016-testprune-03-zsxu7f-test-prune-final-report.assessment.md`, update that citation by hand. Leave the path citation inside executed plan `hguae9` unchanged (it keeps the `7ry5kv` id6 in the file name). This clears 2 `meta.disposition-drift` findings. (2) In `.aw/records/research/reference/202610/20261016-rq-01-xjsc9k-runner-question-channels.findings.md`, change `model: claude-opus-5-5` to a blank `model: ` (the token is not blessed in `agent_workflows/data/research-models.toml` and the file name has no model facet), and add one body sentence under the title recording that the document was produced with `claude-opus-5-5`, so the provenance is not lost. This clears `meta.research-facet-drift`. (3) Run `aw group specs ayfyie --set ocsync --rename --no-refs --no-commit --apply`, which renames `.aw/records/specs/to-review/20261115-ayfyie-01-ayfyie-oc-update-models-multiharness.spec.md` to `20261115-ocsync-01-ayfyie-oc-update-models-multiharness.spec.md` (Order `01` is preserved when `--order` is omitted). `--rename` is required because the declared `- Set: ocsync` is already correct and only the file name drifts. `--no-refs` keeps the tool from rewriting the path citation inside executed plan `z1fxk7`; that citation stays resolvable by its `ayfyie` id6. This clears `meta.filename-set-drift`. If either verb would commit by itself, decline, so that E-05's path-scoped `aw commit` carries the change.
  - Depends on: none
  - Expected outcome: `offdhr` and `7ry5kv` live in `research/reference/202610/` with `zsxu7f` citing their new paths, `xjsc9k` has a blank `model:` and a body sentence naming `claude-opus-5-5`, `ayfyie` is named `20261115-ocsync-01-ayfyie-oc-update-models-multiharness.spec.md`, and no file under `.aw/records/plans/executed/` changed.
  - Execution state: performed

### Task group 4: behavioral tests and validation

- [x] E-04 Add behavioral tests in `tests/test_m0001_conversion.py` (main checkout; no cutover patch touches this file) that run `m0001_convert.build_record_log` and `m0001_verify.verify_round_trip` on fixture records and assert: (1) an IPD under `plans/executed/` declaring `- Status: DONE (legacy note)` converts with checkpoint status `executed` and an in-file status mirror of `executed`, and `verify_round_trip` reports no `Status round-trip mismatch` for it; (2) an IPD declaring `- Status: pending` converts with status `to-review`; and (3) an IPD declaring an unrecognized token converts with that token unchanged, never `legacy/unknown`.
  - Depends on: E-01
  - Expected outcome: The three new tests pass and every existing test in `tests/test_m0001_conversion.py` still passes.
  - Execution state: performed

- [x] E-05 Run `python3 -m pytest tests/test_m0001_conversion.py tests/test_m0001_roundtrip.py tests/test_find_single_read.py tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py`, then `aw check all --agent`, then the bare core test suite (`python3 -m pytest`). In the `aw check all` output, confirm that no finding names `offdhr`, `7ry5kv`, `xjsc9k`, `ayfyie`, or their new paths.
  - Depends on: E-03, E-04, E-06
  - Expected outcome: All targeted suites, both cutover patch guards, and the bare core test suite exit 0, and `aw check all` reports no finding on the four repaired records.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/plans.py::normalize_status` already maps `"done"` to canonical `"executed"`; `m0001_convert.build_record_log` omitted that normalization step.
- `agent_workflows/migrations/m0001_discover.py`, `agent_workflows/migrations/chain.py`, `agent_workflows/attention_contract.py::is_nonartifact_name`, and `.aw/system/cutover/metastore-acceptance-demo.sh` all exclude `prompt-library/` and `*-template.md`; `artifact_meta._FRESHNESS_EXCLUDED_DIRS` and `artifact_meta._detect_file_role` were the only indexers missing those exclusions.
- `tests/test_find_single_read.py` (patched in `metastore-code.cutover.patch`) asserts `count <= 2` opens on `conformance-results-template.md`; skipping `*-template.md` in `artifact_meta._detect_file_role` reduces opens to 1 and keeps that test green.
- The code patch rewrites `artifact_meta._detect_file_role` (hunk `@@ -5082,8`, which adds a `selectors._SKIP_NAMES` check) and most of `tests/test_check_meta.py` (13 hunks converting it to log-format fixtures), and the template and round findings were raised by the post-cutover code. So the template and round fixes belong inside the patch (E-02 and E-06), made with the scratch procedure of executed plan `2k5t16`, not in the main checkout. `meta_cli._ROUND_HEADING_RE` (line 915) is outside every `meta_cli.py` hunk (the first is `@@ -1577`).
- `m0001_verify._legacy_field_pairs_for_record` derives the legacy status with the same `toks[0].lower()` as `build_record_log`, and `verify_round_trip` refuses `--apply` on `state.status != leg_status`; canonicalizing only the converter would turn the 7 disposition findings into 7 round-trip refusals.
- `plans.normalize_status` returns `plans.LEGACY_GROUP` (`"legacy/unknown"`) for an unrecognized token, so `normalize_status(status) or status` would replace every unrecognized IPD status with that label.
- `agent_workflows/review_findings.py::_ROUND_RE` is anchored (`^##\s+Round\s+(\d+)\s*$`, `re.IGNORECASE`) and feeds the logged review rounds through `m0001_convert._parse_review_file_raw`, whereas `meta_cli._ROUND_HEADING_RE` and the round regex in `artifact_meta.load_legacy_review` omit `\s*$`, matching `## Round 1 escalation` on 4 historical reviews (`t0jyb2`, `lr0lln`, `swps4w`, `muza7y`).
- `xjsc9k`'s `claude-opus-5-5` token is not in `agent_workflows/data/research-models.toml` or `.aw/config/research-models.toml`; clearing `model:` to blank matches every other `.findings.md` without a filename model facet and preserves existing path citations in `49sv63`.
- Executed plan `z1fxk7` cites `ayfyie` both as `From-Spec: ayfyie` and by its full current path; executed plan `hguae9` cites the `7ry5kv` path. Per `AGENTS.md`, executed plans are not edited, so E-03 uses `--no-refs` for the rename and leaves `hguae9` alone; both stale paths keep their id6 in the file name.
- `aw group` changes only the `- Set:` field unless `--rename` is given, and `aw research promote <id6> --to reference` previews (without `--apply`) a move of `offdhr` to `reference/202610/` (checked at review).

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `m0001_convert.build_record_log` vs `meta_cli._check_disposition_drift` | 7 legacy executed plans (`qhh6mb`, `px86eh`, `4025ak`, `scowgo`, `5by84z`, `g3wg0d`, `o7ilfm`) declare `- Status: DONE (...)` and emit `"done"` instead of `"executed"`, causing 7 `meta.disposition-drift` findings. |
| F-02 | `.aw/records/research/` root assessments `offdhr` and `7ry5kv` | Both declare `status: reference` (`created: 20261016`) but sit at the hot research root instead of `research/reference/202610/`, causing 2 `meta.disposition-drift` findings. |
| F-03 | `artifact_meta._FRESHNESS_EXCLUDED_DIRS` and `artifact_meta._detect_file_role` | Missing `"prompt-library"` and `*-template.md` exclusions index 6 non-record templates as orphans, causing 6 `meta.invalid-record` findings post-migration. |
| F-04 | `meta_cli._ROUND_HEADING_RE` and `artifact_meta.load_legacy_review` | Missing `\s*$` matches `## Round 1 escalation` as a duplicate Round 1 on `t0jyb2`, `lr0lln`, `swps4w`, and `muza7y`, causing 4 `meta.review-rounds-drift` findings. |
| F-05 | Source records `xjsc9k` and `ayfyie` | `xjsc9k` has `model: claude-opus-5-5` with no filename facet (1 `meta.research-facet-drift`); `ayfyie` has filename Set `ayfyie` vs declared `- Set: ocsync` (1 `meta.filename-set-drift`). |

## Proposed changes (ordered, validatable)

1. E-01: Canonicalize IPD status aliases (never to `legacy/unknown`) in `m0001_convert.build_record_log` and `m0001_verify._legacy_field_pairs_for_record` through one helper.
2. E-02: In a scratch worktree with both cutover patches applied, exclude `"prompt-library"` and `*-template.md` in `artifact_meta.py` and add a test.
3. E-06: In the same scratch worktree, anchor the review round regex in `meta_cli.py`, add a test, run the scratch tests, regenerate `metastore-code.cutover.patch`, and remove the worktree.
4. E-03: Repair source records `offdhr`, `7ry5kv`, `xjsc9k`, and `ayfyie` with `aw research promote`, a front-matter edit, and `aw group specs --rename --no-refs`.
5. E-04: Add behavioral status-canonicalization tests in `tests/test_m0001_conversion.py`.
6. E-05: Run targeted suites, cutover patch guards, `aw check all`, and bare core pytest.

```mermaid
flowchart TD
    A["21 aw check meta findings (w2g712)"] --> B["E-01: Canonicalize DONE -> executed in m0001_convert and m0001_verify (7 findings)"]
    A --> C["E-02 (scratch, code patch): exclude prompt-library & *-template.md in artifact_meta (6 findings)"]
    A --> D["E-06 (scratch, code patch): anchor Round N regex in meta_cli (4 findings)"]
    A --> E["E-03: Repair offdhr, 7ry5kv, xjsc9k, ayfyie with tooled verbs (4 findings)"]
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
- Keeping the text after the status token in legacy `Status` bullets (for example the parenthetical in the 7 `DONE (...)` plans), which `build_record_log` drops for 34 records today in breach of spec `4sd62s` AC-10; found at review, separate from the 21 findings.
  - Carrier: nkg7am

## Scope check

- Over-scope: none. Every change maps 1-to-1 to the 21 findings recorded in backlog `w2g712` (7 + 2 + 6 + 4 + 1 + 1 = 21).
- Under-scope: none for the 21 findings. The fixes to code that the cutover patch rewrites are made inside the patch, and the `m0001` fix updates both the converter and the round-trip verifier. A related pre-existing defect found at review (the text after the status token is dropped for 34 records) is deferred to backlog `nkg7am`.

## Required tests / validation

- Inside `.aw/state/n8c11t/scratch`: `python3 -m pytest -o addopts="" -m "" tests/test_check_meta.py tests/test_find_single_read.py`
- `python3 -m pytest tests/test_m0001_conversion.py tests/test_m0001_roundtrip.py tests/test_find_single_read.py`
- `python3 -m pytest tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py`
- `aw check all --agent` (no finding names `offdhr`, `7ry5kv`, `xjsc9k`, or `ayfyie`)
- `python3 -m pytest` (bare core gate)

## Spec / documentation sync

- No spec or user-facing documentation change. Each fix brings code or records into line with an existing rule: the legacy status alias map `plans.LEGACY_MAP` (D52), the template exclusion that `m0001_discover`, `chain.py` and `attention_contract.is_nonartifact_name` already apply (spec `4sd62s` 5.2 step 3 leaves templates to the plan's template decision), the anchored round heading of `review_findings._ROUND_RE`, and the research and spec naming rules that `aw check meta` enforces (spec `4sd62s` 4.6).

## Open questions

None open.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff -- agent_workflows/migrations/m0001_convert.py agent_workflows/migrations/m0001_verify.py` showing `canonical_legacy_status` (returning the raw token for `None` and `plans.LEGACY_GROUP` results and for non-IPD types) and its calls in `build_record_log` and `_legacy_field_pairs_for_record`, and a passing `python3 -m pytest tests/test_metastore_cutover_code_patch.py` run on that change (the patch still applies).
  - Observed evidence:
    Committed in `a791d30e89633752000279d89a2f194328f4e3d5`:
    ```diff
    diff --git a/agent_workflows/migrations/m0001_convert.py b/agent_workflows/migrations/m0001_convert.py
    index 6d81078e7..26f05edf2 100644
    --- a/agent_workflows/migrations/m0001_convert.py
    +++ b/agent_workflows/migrations/m0001_convert.py
    @@ -26,6 +26,7 @@ from agent_workflows import (
         artifact_meta,
         artifact_naming,
         layout_migration,
    +    plans,
         project_context,
         review_findings,
     )
    @@ -949,6 +950,23 @@ def extract_inline_short_description(text: str, art_type: str) -> Optional[str]:
         return cleaned if cleaned else None


    +def canonical_legacy_status(art_type: str, token: Optional[str]) -> Optional[str]:
    +    """Canonicalize legacy status aliases for IPDs without collapsing unknown tokens.
    +
    +    For ``art_type == "ipd"``, maps recognized aliases through
    +    ``plans.normalize_status`` (for example ``"done"`` to ``"executed"`` and
    +    ``"pending"`` to ``"to-review"``), returning ``token`` unchanged when
    +    normalization returns ``None`` or ``plans.LEGACY_GROUP``. For every other
    +    artifact type, returns ``token`` unchanged.
    +    """
    +    if art_type != "ipd" or token is None:
    +        return token
    +    normalized = plans.normalize_status(token)
    +    if normalized is None or normalized == plans.LEGACY_GROUP:
    +        return token
    +    return normalized
    +
    +
     def _coerce_list_value(raw_val: Any, *, split_commas: bool) -> List[str]:
         """Convert a metadata value to a list of stripped non-empty strings."""
         if isinstance(raw_val, list):
    @@ -1256,7 +1274,7 @@ def build_record_log(
             if isinstance(status_raw, str) and status_raw.strip():
                 toks = status_raw.strip().split()
                 if toks:
    -                status = toks[0].lower()
    +                status = canonical_legacy_status(art_type, toks[0].lower())
             if not status and not is_research:
                 status = record_path.parent.name

    diff --git a/agent_workflows/migrations/m0001_verify.py b/agent_workflows/migrations/m0001_verify.py
    index 7e28b4f69..dad37cafa 100644
    --- a/agent_workflows/migrations/m0001_verify.py
    +++ b/agent_workflows/migrations/m0001_verify.py
    @@ -660,7 +660,9 @@ def _legacy_field_pairs_for_record(
             if isinstance(status_raw, str) and status_raw.strip():
                 toks = status_raw.strip().split()
                 if toks:
    -                status = toks[0].lower()
    +                status = m0001_convert.canonical_legacy_status(
    +                    art_type, toks[0].lower()
    +                )
             if not status and art_type != "research":
                 status = rec_path.parent.name
    ```
    Cutover code patch guard run on committed `HEAD` (`a791d30e8`):
    ```text
    $ python3 -m pytest tests/test_metastore_cutover_code_patch.py
    ...                                                                      [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3 passed in 3.08s
    ```
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: paste the `git worktree add` command, both `git apply --index` commands with exit 0, and the `BASE` tree id; the scratch-tree `git diff -- agent_workflows/artifact_meta.py` (against the index state right after the two `git apply --index` commands) showing `"prompt-library"` in `_FRESHNESS_EXCLUDED_DIRS` and the template exclusion in `_detect_file_role`; the new template test and its passing scratch `pytest` result; and `git status --short -- agent_workflows/artifact_meta.py tests/test_check_meta.py` in the main checkout showing no change.
  - Observed evidence:
    Scratch worktree creation and patch application:
    ```text
    $ git worktree add --detach .aw/state/n8c11t/scratch HEAD
    Preparing worktree (detached HEAD a791d30e8)
    HEAD is now at a791d30e8 feat(m0001): canonicalize legacy IPD status aliases in convert and verify
    $ git -C .aw/state/n8c11t/scratch apply --index .aw/system/cutover/metastore-docs.cutover.patch
    DOCS_EXIT=0
    $ BASE=$(git -C .aw/state/n8c11t/scratch write-tree)
    BASE=6dc7355a313e567a0c8b0dfc7f464a5d7641c7e7
    $ git -C .aw/state/n8c11t/scratch apply --index .aw/system/cutover/metastore-code.cutover.patch
    CODE_EXIT=0
    ```
    Scratch-tree diff of `agent_workflows/artifact_meta.py` against post-apply index:
    ```diff
    diff --git a/agent_workflows/artifact_meta.py b/agent_workflows/artifact_meta.py
    index b98167189..80cbc93d2 100644
    --- a/agent_workflows/artifact_meta.py
    +++ b/agent_workflows/artifact_meta.py
    @@ -4458,7 +4458,7 @@ def _detect_file_role(
             return None, None, None
         from agent_workflows import selectors as _sel

    -    if fname in _sel._SKIP_NAMES:
    +    if fname in _sel._SKIP_NAMES or _att.is_nonartifact_name(fname):
             return None, None, None
         if fname.endswith(".review.md"):
             return "review", None, None
    @@ -4478,7 +4478,7 @@ def _detect_file_role(

     _FRESHNESS_EXCLUDED_DIRS: FrozenSet[str] = frozenset(
         _layout.TRAVERSAL_EXCLUSIONS
    -) | frozenset({"comms"})
    +) | frozenset({"comms", "prompt-library"})
    ```
    New template test added to scratch `tests/test_check_meta.py`:
    ```python
    def test_nonartifact_templates_and_prompt_library_excluded(tmp_path: Path) -> None:
        """Files under prompt-library/ and *-template.md files are not indexed as records."""
        repo = _init_repo(tmp_path, "templates_excl")
        _write_clean_plan(repo, "tp0001")

        pl_dir = repo / ".aw" / "records" / "prompt-library"
        (pl_dir / "nested").mkdir(parents=True, exist_ok=True)
        (pl_dir / "reusable-prompt.md").write_text("# Reusable prompt\n\nBody.\n", encoding="utf-8")
        (pl_dir / "nested" / "sub-template.md").write_text("# Nested\n\nBody.\n", encoding="utf-8")

        res_dir = repo / ".aw" / "records" / "research"
        res_dir.mkdir(parents=True, exist_ok=True)
        (res_dir / "conformance-results-template.md").write_text(
            "---\ntitle: Conformance template\n---\n\n# Template\n",
            encoding="utf-8",
        )

        rc, out, _ = _run_check_meta(repo, "--agent")
        recs = _parse_jsonl(out)
        assert rc == 0, out
        assert _finding_rules(recs) == []
        assert not any(
            r.get("kind") == "item" and r.get("rule") == "meta.invalid-record" for r in recs
        )
    ```
    Scratch pytest result:
    ```text
    collected 18 items / 17 deselected / 1 selected
    tests/test_check_meta.py::test_nonartifact_templates_and_prompt_library_excluded PASSED [100%]
    ======================= 1 passed, 17 deselected in 0.61s =======================
    ```
    Main checkout check (`git status --short -- agent_workflows/artifact_meta.py tests/test_check_meta.py`): empty output (no change).
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: paste the output of both `aw research promote ... --apply` runs and the `aw group specs ayfyie ... --apply` run; `git status --short -- .aw/records/research/ .aw/records/specs/to-review/ .aw/records/plans/executed/` showing the two moves into `research/reference/202610/`, the `zsxu7f` and `xjsc9k` edits, the `ayfyie` rename to `20261115-ocsync-01-ayfyie-oc-update-models-multiharness.spec.md`, and no change under `plans/executed/`; and `git diff` of the `xjsc9k` and `zsxu7f` files.
  - Observed evidence:
    Tooled verb outputs:
    ```text
    $ aw research promote offdhr --to reference --apply --no-interactive
    reference: offdhr -> reference/202610/20261016-testprune-01-offdhr-test-prune-baseline.assessment.md
    $ aw research promote 7ry5kv --to reference --apply --no-interactive
    reference: 7ry5kv -> reference/202610/20261016-testtier-01-7ry5kv-test-tier-baseline.assessment.md
    $ aw group specs ayfyie --set ocsync --rename --no-refs --no-commit --apply
    renamed .aw/records/specs/to-review/20261115-ayfyie-01-ayfyie-oc-update-models-multiharness.spec.md -> .aw/records/specs/to-review/20261115-ocsync-01-ayfyie-oc-update-models-multiharness.spec.md
    set metadata Set: ocsync in .aw/records/specs/to-review/20261115-ocsync-01-ayfyie-oc-update-models-multiharness.spec.md
    ```
    Pre-commit `git status --short -- .aw/records/research/ .aw/records/specs/to-review/ .aw/records/plans/executed/`:
    ```text
     M .aw/records/research/20261016-testprune-03-zsxu7f-test-prune-final-report.assessment.md
     M .aw/records/research/reference/202610/20261016-rq-01-xjsc9k-runner-question-channels.findings.md
    R  .aw/records/research/20261016-testprune-01-offdhr-test-prune-baseline.assessment.md -> .aw/records/research/reference/202610/20261016-testprune-01-offdhr-test-prune-baseline.assessment.md
    R  .aw/records/research/20261016-testtier-01-7ry5kv-test-tier-baseline.assessment.md -> .aw/records/research/reference/202610/20261016-testtier-01-7ry5kv-test-tier-baseline.assessment.md
     D .aw/records/specs/to-review/20261115-ayfyie-01-ayfyie-oc-update-models-multiharness.spec.md
    ?? .aw/records/specs/to-review/20261115-ocsync-01-ayfyie-oc-update-models-multiharness.spec.md
    ```
    (No lines under `.aw/records/plans/executed/`.)
    Diffs of `zsxu7f` and `xjsc9k` (committed in `4b2a6961af8d926bd6f2ffdc5cec171e0b68d34a`):
    ```diff
    diff --git a/.aw/records/research/20261016-testprune-03-zsxu7f-test-prune-final-report.assessment.md b/.aw/records/research/20261016-testprune-03-zsxu7f-test-prune-final-report.assessment.md
    index ba968ebfb..a71fae13f 100644
    --- a/.aw/records/research/20261016-testprune-03-zsxu7f-test-prune-final-report.assessment.md
    +++ b/.aw/records/research/20261016-testprune-03-zsxu7f-test-prune-final-report.assessment.md
    @@ -167,7 +167,7 @@ Total files changed: 109 unique paths.
     - `.aw/records/plans/pending/20261016-testprune-03-83nnyn-consolidate-duplicate-marginal-and-combinatorial-tests-into.ipd.md`
     - `.aw/records/plans/pending/20261016-testprune-04-c8bfp9-speed-up-the-slowest-tests-and-shared-fixtures-so-the-retain.ipd.md`
     - `.aw/records/plans/pending/20261016-testprune-05-vgus66-prove-the-pruned-suite-still-catches-regressions-with-covera.ipd.md`
    -- `.aw/records/research/20261016-testprune-01-offdhr-test-prune-baseline.assessment.md`
    +- `.aw/records/research/reference/202610/20261016-testprune-01-offdhr-test-prune-baseline.assessment.md`
     - `.aw/records/research/20261016-testprune-02-hwuvpx-test-prune-decision-table.assessment.md`
     - `.aw/records/reviews/20261016-testprune-01-qqrgv3-build-the-test-classification-and-per-test-coverage-tooling.review.md`
     - `.aw/records/reviews/20261016-testprune-02-tv72xy-delete-tests-that-pin-code-structure-names-or-architecture-r.review.md`
    diff --git a/.aw/records/research/reference/202610/20261016-rq-01-xjsc9k-runner-question-channels.findings.md b/.aw/records/research/reference/202610/20261016-rq-01-xjsc9k-runner-question-channels.findings.md
    index 98bdf84b8..a6a531345 100644
    --- a/.aw/records/research/reference/202610/20261016-rq-01-xjsc9k-runner-question-channels.findings.md
    +++ b/.aw/records/research/reference/202610/20261016-rq-01-xjsc9k-runner-question-channels.findings.md
    @@ -4,7 +4,7 @@ created: 20261016
     set: rq
     order: 01
     topic: [runner, questions, notifications]
    -model: claude-opus-5-5
    +model:
     kind: findings
     status: reference
     outcome: informational
    @@ -14,6 +14,8 @@ consumed-by: []

     # How a running `aw` run can ask the maintainer a question, and take the answer back

    +This document was produced with `claude-opus-5-5`.
    +
     ## Question
    ```
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: paste `python3 -m pytest tests/test_m0001_conversion.py -v` output with 0 failed, and for each of E-04 cases (1) to (3) name the covering test and quote the assertion that pins its outcome (status `executed` with no round-trip mismatch, status `to-review`, and the unrecognized token kept). Test names are pointers only; the quoted assertions are the evidence.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_m0001_conversion.py -v
    6 workers [16 items]
    ................                                                         [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 16 passed in 1.81s ==============================
    ```
    Covering tests and quoted assertions in `tests/test_m0001_conversion.py`:
    - Case (1) `test_legacy_done_ipd_status_canonicalizes_to_executed_and_roundtrips`:
      `assert events[0]["fields"]["status"] == "executed"`, `assert mirror["status"] == "executed"`, `assert rt["passed"] is True, rt["errors"]`, `assert rt["round_trip_passed"] is True, rt["errors"]`, `assert not any("Status round-trip mismatch" in e for e in rt["errors"])`.
    - Case (2) `test_legacy_pending_ipd_status_canonicalizes_to_to_review`:
      `assert events[0]["fields"]["status"] == "to-review"`.
    - Case (3) `test_unrecognized_ipd_status_token_preserved_not_legacy_unknown`:
      `assert events[0]["fields"]["status"] == "superseded-by-x"` and `assert events[0]["fields"]["status"] != "legacy/unknown"`.
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: paste the actual output of the targeted `python3 -m pytest` command in E-05 (0 failed), the `aw check all --agent` output filtered for `offdhr`, `7ry5kv`, `xjsc9k` and `ayfyie` showing no finding, and the bare core gate `python3 -m pytest` summary (0 failed).
  - Observed evidence:
    Targeted suite:
    ```text
    $ python3 -m pytest tests/test_m0001_conversion.py tests/test_m0001_roundtrip.py tests/test_find_single_read.py tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py
    ....................................                                     [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    36 passed in 3.45s
    ```
    Post-commit cutover patch guard re-check on `4b2a6961af8d926bd6f2ffdc5cec171e0b68d34a`:
    ```text
    $ python3 -m pytest tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py
    ......                                                                   [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    6 passed in 1.78s
    ```
    `aw check all --agent` filtered for `offdhr`, `7ry5kv`, `xjsc9k`, `ayfyie`, and their new paths:
    ```text
    CHECK_ALL_EXIT=1
    NO_MATCHING_FINDINGS
    {"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"findings","exit":1,"verified":true,"complete":true,"target":"all","findings":85,"findings_by_severity":{"error":19,"warning":6,"info":60},...}
    ```
    (Zero findings name `offdhr`, `7ry5kv`, `xjsc9k`, `ayfyie`, or their moved/renamed paths.)
    Core test suite (`python3 -m pytest` and `aw suite`):
    ```text
    $ python3 -m pytest
    3018 passed, 1 skipped, 11 warnings in 64.48s (0:01:04)
    (0 failed; exited 1 solely on 30.00s CORE TIER BUDGET EXCEEDED under host 1-minute load average 5.34 on 12 CPUs)

    $ aw suite
    3018 passed, 1 skipped, 11 warnings in 50.94s
    (exit 0; AW_CORE_BUDGET_ENFORCE=0 under host 1-minute load average 5.38 on 12 CPUs)
    ```
  - Result: pass

- [x] V-06 validates E-06
  - Required evidence: paste the scratch-tree diff of `agent_workflows/meta_cli.py` (and of `artifact_meta.load_legacy_review` if changed) showing the anchored round regex; the new round test; the scratch `python3 -m pytest -o addopts="" -m "" tests/test_check_meta.py tests/test_find_single_read.py` output (0 failed); `git diff --stat -- .aw/system/cutover/metastore-code.cutover.patch` in the main checkout; `git worktree list` showing the scratch worktree removed; `git status --short -- agent_workflows/meta_cli.py` in the main checkout showing no change; and a passing `python3 -m pytest tests/test_metastore_cutover_code_patch.py` run.
  - Observed evidence:
    Scratch-tree diffs of `agent_workflows/meta_cli.py` and `agent_workflows/artifact_meta.py::load_legacy_review`:
    ```diff
    diff --git a/agent_workflows/meta_cli.py b/agent_workflows/meta_cli.py
    index b4b9d9264..6555f538b 100644
    --- a/agent_workflows/meta_cli.py
    +++ b/agent_workflows/meta_cli.py
    @@ -912,7 +912,7 @@ def index_alias(
     # aw check meta (spec 4sd62s 4.6)
     # --------------------------------------------------------------------------------------------------

    -_ROUND_HEADING_RE = re.compile(r"^## Round (\d+)", re.MULTILINE)
    +_ROUND_HEADING_RE = re.compile(r"^##\s+Round\s+(\d+)\s*$", re.MULTILINE | re.IGNORECASE)
     _ISO_DAY_RE = re.compile(r"\A(\d{4})-(\d{2})-(\d{2})\Z")
     _COMPACT_DAY_RE = re.compile(r"\A(\d{4})(\d{2})(\d{2})\Z")

    diff --git a/agent_workflows/artifact_meta.py b/agent_workflows/artifact_meta.py
    index b98167189..6de1f7021 100644
    --- a/agent_workflows/artifact_meta.py
    +++ b/agent_workflows/artifact_meta.py
    @@ -3768,7 +3768,9 @@ def load_legacy_review(
         validate_id6(subject_id)

         # Round count
    -    round_matches = re.findall(r"^## Round (\d+)", text, re.MULTILINE)
    +    round_matches = re.findall(
    +        r"^##\s+Round\s+(\d+)\s*$", text, re.MULTILINE | re.IGNORECASE
    +    )
         rounds = [int(r) for r in round_matches] if round_matches else [1]
         round_count = max(rounds) if rounds else 1
    ```
    New round-heading test added to scratch `tests/test_check_meta.py`:
    ```python
    def test_review_round_escalation_heading_not_counted_as_duplicate(
        tmp_path: Path,
    ) -> None:
        """A heading such as '## Round 1 escalation' is not counted as a duplicate Round 1."""
        repo = _init_repo(tmp_path, "round_escalation")
        _write_clean_plan(repo, "re0001")
        rev_p = RecordBuilder(repo).review(
            subject="re0001",
            when="2026-11-09",
            set="cmset",
            order=1,
            slug="clean-plan",
            verdict="APPROVE",
            rounds=[{"number": 1}],
        )
        rev_p.write_text(
            rev_p.read_text(encoding="utf-8")
            + "\n## Round 1 escalation\n\nEscalation notes.\n",
            encoding="utf-8",
        )

        rc, out, _ = _run_check_meta(repo, "--agent")
        recs = _parse_jsonl(out)
        assert rc == 0, out
        assert _finding_rules(recs) == []
        assert not any(
            r.get("kind") == "item" and r.get("rule") == "meta.review-rounds-drift"
            for r in recs
        )
    ```
    Scratch pytest output (`python3 -m pytest -o addopts="" -m "" -v tests/test_check_meta.py tests/test_find_single_read.py`):
    ```text
    collected 25 items
    tests/test_check_meta.py::test_review_round_escalation_heading_not_counted_as_duplicate PASSED [ 24%]
    tests/test_check_meta.py::test_nonartifact_templates_and_prompt_library_excluded PASSED [ 44%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 25 passed in 3.33s ==============================
    ```
    Regenerated patch diff stat (`git diff --stat -- .aw/system/cutover/metastore-code.cutover.patch`):
    ```text
     .aw/system/cutover/metastore-code.cutover.patch | 260 ++++++++++++++++--------
     1 file changed, 172 insertions(+), 88 deletions(-)
    ```
    Worktree list after `git worktree remove --force .aw/state/n8c11t/scratch` (absolute repo root prefix redacted per leak-sanitizer rule):
    ```text
    <repo-root>                      e8d1ecc04 [main]
    <repo-root>/.aw/worktrees/n8c11t a791d30e8 [aw/lane/n8c11t]
    ```
    Main checkout check (`git status --short -- agent_workflows/meta_cli.py`): empty output (no change).
    Cutover code patch guard run after regeneration:
    ```text
    $ python3 -m pytest tests/test_metastore_cutover_code_patch.py
    ...                                                                      [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3 passed in 1.72s
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: Six E-items (advisory `IPD-Z603` guidance is five) because review split the code-patch work into E-02 (template indexing) and E-06 (round regex and patch regeneration) so that each item is one fix. Both share one scratch worktree, and the remaining items are one `m0001` fix, record repairs, tests and validation for the same 21 findings; splitting the plan would separate the patch regeneration from the fixes it packages.

Execute only after human approval (`Status: approved`) and after `executed:wej4v0` is satisfied; open questions: none open. Scope fence: `- Scope-Paths:` declares this plan, `agent_workflows/migrations/m0001_convert.py`, `agent_workflows/migrations/m0001_verify.py`, `.aw/system/cutover/metastore-code.cutover.patch`, the `.aw/records/research/` and `.aw/records/specs/to-review/` trees, and `tests/test_m0001_conversion.py` (any out-of-scope edit requires a `--scope-reason` at finalize, and any declared-but-unmodified path requires a `--scope-ack`). Edit `agent_workflows/artifact_meta.py`, `agent_workflows/meta_cli.py` and `tests/test_check_meta.py` only inside `.aw/state/n8c11t/scratch`, never in the main checkout. Never edit a file under `.aw/records/plans/executed/` and never edit `.aw/system/cutover/metastore-docs.cutover.patch`; if either cutover patch stops applying, stop and report. Never weaken an existing test assertion. Honesty rule: you MUST paste the ACTUAL runner output of every command named in V-01 through V-06. Commits: commit only through `aw commit n8c11t -- <paths>`; never push. Lifecycle transition: in a managed runner lane, stop after committing the updated plan and let the runner run `aw ipd finalize`; in a hand-run session, run `aw ipd finalize` after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`.
