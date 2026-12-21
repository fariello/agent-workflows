---
subject: 39dom-dos82
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/39dom-dos82.jsonl; use `aw show 39dom-dos82`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 39dom-dos82

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `V-02`, `V-03`, `E-03` items 1-2 | Demanded hardcoded collected test count (`all four tests`, `all four node IDs`) and binding test function names as validation bars | Required execution-time re-derivation of every collected test in `tests/test_retired_scaffold_readme_hashes.py` pinning the four required behaviors, with method names clearly labeled as non-binding pointers | Satisfies the re-derivation convention prohibiting hardcoded collected test counts and binding function names as V-item bars (`PR-001`) |
| `E-02` items 2 and 5 | Omitted empty-blob short-circuit before `git cat-file --batch`, omitted `-c core.quotepath=false`, and omitted `(plan, False, installed, skipped)` list arguments for `ensure_*_readmes` | Added empty-blob guard before `git cat-file --batch`, added `-c core.quotepath=false` on `git log`, and specified `(plan, False, installed, skipped)` plus exact `f"{aw_rel_path} [overwrite]"` / `f"{aw_rel_path} [preserved]"` assertions | Prevents edge-case `git cat-file` failure on empty history and matches exact `ensure_*_readmes` signatures (`PR-002`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguity remains. | None | None | strong |

### Step T

1. No. Backfills two omitted `5079765c0` template hashes inside `agent_workflows/engine.py::RETIRED_SCAFFOLD_README_HASHES` and adds one core-tier regression test file `tests/test_retired_scaffold_readme_hashes.py`; changes no spec, CLI, schema, configuration, or public contract.
2. No. Touches zero private-data, commit, worktree-isolation, merge, or sandbox guard modules.
3. No. Three execution items across three task groups touching one constant in `agent_workflows/engine.py` and one new test file.
4. Yes. Both work paths (`agent_workflows/engine.py`, `tests/test_retired_scaffold_readme_hashes.py`) are declared in `.aw/records/meta/39dom-dos82.jsonl` (`scope_paths`, unchanged during review).
5. No. Both added SHA-256 digests were verified directly from commit `5079765c0` via `manifest.hash_content`, so they cannot match user-owned README content and are easily reversible.
- Selected tier: `simple` (every risk/contract question is no and the change is small; `Step Q` quick-risk check applied alongside full empirical verification of all 13 keys and signatures).

AW-TIER: simple

### Step Q

- Checked: backlog `.aw/records/backlog/graduated/20261220-retiredhash-01-32xud-wab29-guard-retired-scaffold-readme-hashes.backlog.md`, open carrier backlog `.aw/records/backlog/open/20261221-retiredtop-01-69vah-qum94-guard-sibling-retired-readme-hashes.backlog.md`, `agent_workflows/engine.py` (`RETIRED_SCAFFOLD_README_HASHES` 13 keys, `classify_records_root_readme` lines 4975-5005, `_repair_or_skip_existing_readme` lines 8501-8546, `ensure_plans_readmes` line 8549, `ensure_docs_readmes` line 8622, `ensure_prompts_readmes` line 8682, `InstallPlan`, `collect_scaffold_members`, `resolve_target_layout`, `_records_member_destination`), `tests/support.py` (`REPO_ROOT`, `SOURCE_WORKFLOWS`, `init_repo`), `tests/tools/pinscan.py`, and full batched git history census across all 13 keys.
- Empirically verified: (a) commit `5079765c0`'s `manifest.hash_content` digests match the plan verbatim (`walkthroughs`: `a63b15f46169c81fdbf25c2d9cdfa77d610a6930bfadc9bea0907ebeff7b422d`, `prompts`: `d6b0623ad483e581d6b56c684bdcc654530afbf7d02949f90cc2d18854a7aef2`) and are the ONLY two missing hashes across all 13 keys; (b) `resolve_target_layout` and `_records_member_destination` stay strictly inside a bare `tempfile.TemporaryDirectory()` (zero writes to `$HOME`); (c) `collect_scaffold_members` works on a throwaway repo containing only `plans-README.md`; and (d) `aw ipd lint --phase author --agent` and `--phase review-finalize --agent` both return `outcome: clean`, exit 0, 0 findings.
- Identified and fixed two minor plan defects (`PR-001` hardcoded test counts/names in `V-02`/`V-03`, `PR-002` empty-blob guard and `ensure_*_readmes` arguments in `E-02`). No production regression risk remains.

### Step S5

- Checked: `OQ-01` (`Blocking: no`, `Status: resolved`, `Owner: plan author`), `## Deferred / out of scope` carriers (`Carrier: 69vah-qum94` verified on disk, `Carrier-Declined` for thorough-tier subprocess test), both Round 1 findings (`PR-001`, `PR-002`), and whether any decision requires human input.
- Both findings have `Overall: Low` remediation risk and were fixed in place. Zero findings remain `OPEN` or `DEFERRED`, zero open questions were resolved or added during review, and zero human questions are required (`questions: []` in the outcome JSON).

### Step S6

- Checked: Pass 1 added or removed zero `E-*` or `V-*` items, changed zero `scope_paths` or `item_dependencies`, swept `E-02`, `E-03`, `V-02`, and `V-03` for consistent phrasing, and left zero unresolved ambiguities; `aw ipd lint --phase review-finalize --agent` returned `outcome: clean`, exit 0, 0 findings. No Pass 2 is required.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | MEDIUM | IN-SCOPE | Hardcoded collected test count and binding test function names in `V-02`/`V-03` (Q/R2) | `.aw/records/plans/pending/20261221-retiredhash-01-39dom-dos82-add-core-tier-guard-and-missing-retired-hashes-for-retired-s.ipd.md` `V-02`, `V-03`, `E-03` items 1-2; `.aw/system/workflows/plan-review/steps/r2-executability.md` | `V-02` and `V-03` used a hardcoded collected test count (`all four tests`, `all four node IDs`) and four test method names as their validation bar instead of requiring execution-time re-derivation of every collected test and the pinned behaviors. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Rewrote `V-02`, `V-03`, and `E-03` items 1-2 to require every test collected at execution time to pass and pin the four required behaviors, labeling method names as non-binding pointers (recommendation strength: `strong`). |
| PR-002 | LOW | IN-SCOPE | Empty-blob `git cat-file` guard and explicit `ensure_*_readmes` parameters in `E-02` (Q/R2) | `.aw/records/plans/pending/20261221-retiredhash-01-39dom-dos82-add-core-tier-guard-and-missing-retired-hashes-for-retired-s.ipd.md` `E-02` items 2 and 5; `agent_workflows/engine.py:8549`, `8622`, `8682` (`ensure_plans_readmes`, `ensure_docs_readmes`, `ensure_prompts_readmes`) | `E-02` item 2 did not short-circuit before `git cat-file --batch` when zero blobs exist, and `E-02` item 5 bullet 3 omitted the required `installed` and `skipped` list parameters where `ensure_*_readmes` append `[overwrite]` and `[preserved]` entries. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added the empty-blob guard and `-c core.quotepath=false` in `E-02` item 2 and specified `(plan, False, installed, skipped)` plus exact `installed`/`skipped` assertions in `E-02` item 5 bullet 3 (recommendation strength: `strong`). |
