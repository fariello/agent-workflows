---
subject: 18wez-tud24
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/18wez-tud24.jsonl; use `aw show 18wez-tud24`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 18wez-tud24

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal` | Combined three deliverables and a five-constant parenthetical list into one 79-word sentence | Split into three short, complete active sentences preserving every identifier, commit hash, constant name, and backlog `69vah-qum94` reference | Readability per `.aw/system/workflows/technical-writing/technical-writing.md` requirement 2 (`PR-002`) |
| `E-03` steps 2-3 | Did not specify projecting 6-tuple `TOP_LEVEL_TEMPLATE_README_SPECS` rows to 4-tuples for `_collect_prior_template_revisions`/`_find_unretired_template_revisions`, updating `_load_repo_history`/`_require_repo_history` to cover all 17 specs, or using `.read_bytes()` on throwaway `.md` checks | Made the 4-tuple projection, 17-spec completeness/history check in `_load_repo_history`/`_require_repo_history`, and `.read_bytes()` check explicit | Prevents tuple-unpack errors, vacuous-pass holes on the 4 new templates, and `tests/tools/pinscan.py` `md_doc_prose` hits (`PR-001`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguity remains. | None | None | strong |

### Step T

1. No. This plan changes no spec, CLI option, output format, file format, or configuration key; it backfills omitted retired README hashes and aligns `RETIRED_RECORDS_ROOT_README_HASHES` with the existing installer upgrade contract.
2. No. Declared `scope_paths` (`agent_workflows/engine.py`, `tests/test_installer.py`, `tests/test_retired_scaffold_readme_hashes.py`) do not touch `quickpipe.excluded_paths` modules guarding private data, commits, worktree isolation, merges to main, or the sandbox.
3. No. Four execution items across three task groups touching three tightly coupled files.
4. Yes. `.aw/records/meta/18wez-tud24.jsonl` explicitly declares all three `scope_paths` and `item_dependencies: "none"`.
5. Yes. Adding a wrong hash (such as a current or user-owned README hash) to `RETIRED_*_README_HASHES` in `agent_workflows/engine.py` would cause installer upgrades to overwrite a user's README.
- Selected tier: `standard` (question 5 is "yes" because retired-hash sets govern no-clobber README overwrites during install/upgrade; full `R1`, `R2`, `R3`, and `R4` checks applied).

AW-TIER: standard

### Step R1

- Checked: `aw check citations --agent` (clean, 0 findings), backlog `.aw/records/backlog/graduated/20261221-retiredtop-01-69vah-qum94-guard-sibling-retired-readme-hashes.backlog.md`, `agent_workflows/engine.py` (`RETIRED_RECORDS_ROOT_README_HASHES` line 4798, `RETIRED_AW_RECORDS_ROOT_README_HASHES` line 4810, `RETIRED_RESEARCH_README_HASHES` line 4823, `RETIRED_SPECS_README_HASHES` line 4848, `RETIRED_COMMS_README_HASHES` line 4863, `_COMMS_README_TEMPLATE` line 7582, `ensure_plans_readmes` line 8585, `ensure_docs_readmes` line 8658, `create_setup_artifacts` line 8848, `resolve_target_layout`, `collect_scaffold_members`, `WORKFLOWS_DIR`), `tests/test_installer.py` (`pytestmark = pytest.mark.slow` line 73, `ClassifyRecordsRootReadmeUnitTests` line 5872, `test_retired_hash_literals_match_historical_texts` line 5885, `test_install_to_aw_refreshes_shipped_legacy_readmes_and_preserves_custom_readme` line 6321), `tests/test_retired_scaffold_readme_hashes.py` (all 703 lines), `tests/test_installed_text_current.py::PRE_PLAN_COMMS_README_TEXT`, and `tests/tools/pinscan.py::PATTERNS`.
- Independently recomputed all template hashes via `agent_workflows/manifest.py::hash_content` across `git log --raw` and `engine.collect_scaffold_members` (`aw` and `legacy` layouts): confirmed all 8 referenced commit SHAs exist (`5079765c0`, `1ddfb7f91`, `8c73db5dc`, `c1b447bc5`, `06b22eebd`, `9bb36273`, `3fb5dd3be`, `1039ce1e3`), `agents-docs-research-README.md` has 12 prior commits and 11 distinct prior hashes with exactly `f3dc0c40...` (`5079765c0`, 2026-12-03) and `8fe74769...` (`1ddfb7f91`, 2026-11-23) missing in exact reverse-chronological order below `846c6f18...` (`ee74541e`, 2026-12-06), `agents-legacy-README.md` prior hash `cec5b676...` (`8c73db5dc`) is missing from `RETIRED_RECORDS_ROOT_README_HASHES` while current `63383650...` stays exclusively in `RETIRED_AW_RECORDS_ROOT_README_HASHES`, `aw` comms hash `a1f62797...` and `legacy` comms hash `a55ac629...` match current output verbatim, and `PRE_PLAN_COMMS_README_TEXT` hashes to `73aa2304...` (present in `RETIRED_COMMS_README_HASHES`). Verified empirically that `resolve_target_layout` returns `"legacy"` for a throwaway dir containing `.agents/workflows/` and no `.aw/`, `create_setup_artifacts` repairs the `3fb5dd3be` comms fixture with `".aw/records/comms/README.md [overwrite]"`, and the `V-02`/`E-04` `-k` expression selects 18 tests cleanly.

### Step R2

- Checked: `E-01`..`E-04` to `V-01`..`V-04` 1:1 bijection, `scope_paths` (3 files) and `item_dependencies` (`none`) in `.aw/records/meta/18wez-tud24.jsonl`, `aw ipd lint --phase author --agent` (clean, exit 0), `IPD-Q502` (no disguised prose preconditions), live-artifact re-derivation convention (all counts in `V-*` are fixed code/history facts, not mutable record trees), runtime-demonstration reachability, and execution contract in `## Approval and execution gate` (all five required elements present and conformant).
- Caught and fixed `PR-001` (MEDIUM): made the 4-tuple projection for `TOP_LEVEL_TEMPLATE_README_SPECS`, 17-spec coverage in `_load_repo_history`/`_require_repo_history`, and `.read_bytes()` check for `pinscan` `md_doc_prose` safety explicit in `E-03`.

### Step R3

- Checked: full security and privacy rubric (authentication/authorization, trust boundaries, file safety, sensitive-data exposure, privileged bypasses).
- Every hash added or moved in `agent_workflows/engine.py` was independently verified against committed historical repository templates (`5079765c0`, `1ddfb7f91`, `8c73db5dc`), preserving the strict no-clobber boundary: unrecognized or user-modified READMEs still classify as `user-owned` and are preserved verbatim. Moving `cec5b676...` keeps the `aw` union (`RETIRED_RECORDS_ROOT_README_HASHES | RETIRED_AW_RECORDS_ROOT_README_HASHES`) byte-identical and keeps current `agents-legacy-README.md` (`63383650...`) absent from `RETIRED_RECORDS_ROOT_README_HASHES`. All new test writes occur inside throwaway `tempfile.TemporaryDirectory` roots with `use_git=False`.

### Step R4

- Checked: correctness and data integrity (moving `cec5b676...` fixes legacy-layout upgrades without altering `aw` behavior or clobbering current legacy READMEs; relaxing `ClassifyRecordsRootReadmeUnitTests` from `assertEqual` to `issubset` preserves v1/v2 verification while permitting retired legacy hashes), architecture and KISS (reuses the single batched `git log --raw` + `git cat-file --batch` pass across all 17 templates and guards inline `_COMMS_README_TEMPLATE` behaviorally via `collect_scaffold_members` with zero P16 source inspection), anti-regression and domain invariants (preserves all 13 `RETIRED_SCAFFOLD_README_HASHES` checks and guards all 5 sibling top-level constants in the fast core tier), right-sizing (4 focused E-items across 3 files), Mermaid `erDiagram` and `flowchart TD` alignment with normative prose (`technical-writing.md` requirement 12), and `## Spec / documentation sync` truthfulness (`N/A` verified: internal retired-hash backfill and regression tests only).

### Step S5

- Checked: `## Open questions` (`OQ-01` and `OQ-02` both `Blocking: no`, `Status: resolved`, `Owner: plan author`, grounded in verified repository evidence), `## Deferred / out of scope (with reason)` (both rows carry explicit `Carrier-Declined` rationales), and Round 1 findings (`PR-001`, `PR-002`).
- Both findings had `Overall: Low` remediation risk and were fixed in place. Zero findings remain `OPEN` or `DEFERRED`, zero open questions were resolved or added by this review round (so `### Decisions` is omitted), and zero human decisions are required (`questions: []` in the outcome JSON).

### Step S6

- Checked: Pass 1 added or removed zero `E-*` or `V-*` items, changed zero `scope_paths` or `item_dependencies`, swept touched sections (`## Goal`, `E-03`) against `## Proposed changes`, Mermaid diagrams, and `V-03`/`V-04`, and introduced no new ambiguities or findings. No Pass 2 is needed.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | MEDIUM | IN-SCOPE | Helper tuple arity, 17-spec history guard, and `pinscan` `.read_bytes()` rule in `E-03` (R2/R4) | `tests/test_retired_scaffold_readme_hashes.py::_collect_prior_template_revisions:134-138`, `_find_unretired_template_revisions:343-348`, `RetiredScaffoldReadmeHashesTests._load_repo_history:428-445`, `_require_repo_history:447-464`, `tests/tools/pinscan.py::PATTERNS:45`, `.aw/records/plans/pending/20261222-retiredtop-01-18wez-tud24-backfill-retired-research-readme-hashes-and-guard-sibling-to.ipd.md#Detailed Implementation Checklist (TODO)` (`E-03`) | `E-03` defined `TOP_LEVEL_TEMPLATE_README_SPECS` as 6-tuples without noting the 4-tuple projection required by `_collect_prior_template_revisions` and `_find_unretired_template_revisions`, did not instruct updating `_load_repo_history` and `_require_repo_history` from 13 to all 17 history specs, and did not note using `.read_bytes()` on throwaway `.md` assertions to avoid `pinscan`'s `md_doc_prose` regex. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-03` steps 2 and 3 to specify the 4-tuple projection, updating `_load_repo_history` and `_require_repo_history` across all 17 history specs, and using `.read_bytes()` for throwaway `.md` file checks (recommendation strength: `strong`). |
| PR-002 | LOW | IN-SCOPE | Goal sentence length and clarity (Check P) | `.aw/records/plans/pending/20261222-retiredtop-01-18wez-tud24-backfill-retired-research-readme-hashes-and-guard-sibling-to.ipd.md#Goal`, `.aw/system/workflows/technical-writing/technical-writing.md#Requirements` (requirement 2) | `## Goal` combined three distinct deliverables and a five-constant list into a single 79-word sentence. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Split `## Goal` into three short, complete active sentences preserving every identifier, commit hash, constant name, and backlog `69vah-qum94` reference (recommendation strength: `medium`). |
