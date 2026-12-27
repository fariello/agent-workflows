---
subject: 74sew-dob12
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/74sew-dob12.jsonl; use `aw show 74sew-dob12`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 74sew-dob12

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal`, `E-01`..`E-04`, `## Findings`, `## Proposed changes (ordered, validatable)` | Used unexpanded `E2E`, `v2`, `id6`, and `id10` on first use, mixed `setid`/`set-ID`/`set id`, and packed multiple conditions into long sentences | Expanded `end-to-end (E2E)`, `version-2 .aw/records/`, 6-character `id6` and 10-character `id10` artifact identifiers, aligned Set-identifier terminology, and split dense instructions into short active-voice sentences | Conforms to `.aw/system/workflows/technical-writing/technical-writing.md` Requirements 1, 2, 3, and 4 (`PR-005`) |
| `E-01` item 3, `E-03` item 3, `V-01`, `## Proposed changes (ordered, validatable)` | Lexical fast path in `companion_owner_stem` checked `COMPANION_SUFFIX` and symlinks but omitted `".."` parent-traversal segments | Added `".." not in rel.parts` requirement to the lexical fast path and parent-traversal regression coverage | Preserves exact parity with `p.resolve().relative_to(rr.resolve())` (`PR-002`) |
| `E-02` items 1 and 3, `## Proposed changes (ordered, validatable)` | Instructed Step 2 of `repository_id6s` to skip `records_res` directories while scanning `_iter_type_files`, omitted completed-walk flag placement, symlink/skip-dir checks, and namespaced immutable tuple caching in `_type_dirs` | Specified `_type_dirs` `is_dir()` guard inside `try ... except OSError`, namespaced tuple cache returning `list(cached)`, post-walk `walked_records_res` assignment, and Step 2 per-`record_type` skip via `_type_dirs` containment/symlink/skip-dir checks without altering `_iter_type_files` | Prevents `selectors.scan_once()` cache poisoning, partial-walk skipping, and symlinked-directory omission (`PR-001`) |
| `E-01` item 1, `E-03`, `E-04`, `## Required tests / validation`, `V-03` | Used collected test counts (`after >= before`) as a `V-03` bar and wrote "before-and-after timings" inside post-commit `E-04` | Replaced collected-count bar with same-host pre-edit (`E-01`) vs post-edit (`E-04`) 0-failure pass outputs and wall-clock reduction plus `git diff` confirming zero deleted tests/assertions, `register_process_tempdir`, git lock filtering, and behavioral-only tests | Conforms to `.aw/system/workflows/plan-review/steps/r2-executability.md` re-derivation convention and explicit timing (`PR-003`) |
| `E-03` item 3, `E-04`, `## Required tests / validation`, `V-01`, `V-02` | Omitted existing direct suites (`tests/test_artifact_id_allocator.py`, `tests/test_artifact_id_readers.py`, `tests/test_readers_review_modules.py`) and lacked a legacy `.agents/` regression check for Step 2 | Added the three existing direct regression suites to `V-01`/`V-02` and added case (c) in `E-03` verifying `repository_id6s` discovers artifacts under legacy `.agents/plans/` alongside `.aw/records/` without `index.db` | Closes direct anti-regression gaps on the modified hot paths (`PR-004`) |
| `## Proposed changes (ordered, validatable)` | Linear 4-node task-list Mermaid diagram (`E1 -> E2 -> E3 -> E4`) with zero branches | Replaced with a branching Mermaid `flowchart TD` depicting the runtime `repository_id6s` Step 1/Step 2 fast-path and fallback decision flow | Conforms to `.aw/system/workflows/technical-writing/technical-writing.md` Requirement 12(b), (d), and (e) (`PR-005`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step T

- Checked: `aw show 74sew-dob12`, `.aw/records/meta/74sew-dob12.jsonl`, `.aw/records/plans/pending/20261226-testeff5-01-74sew-dob12-optimize-setid-validation-companion-path-checks-repository-i.ipd.md`, and Set `testeff5` orchestrator `56mew-few55` (4 `E-*` items across 3 task groups, 6 `scope_paths`: `agent_workflows/config.py`, `agent_workflows/research_contract.py`, `agent_workflows/check_engine.py`, `agent_workflows/artifact_adopt.py`, `tests/test_synth_e2e.py`, `tests/test_synth_engine_spec.py`; child plan Order 01 of Set `testeff5`, `from_backlog: 36vip-buv51`, `item_dependencies: none`, no `.spec.md` edits).

1. No: optimizes four shared internal helpers and two test suites without changing specifications, CLI flags, output contracts, file formats, or configuration keys.
2. No: touches none of the seven guarded modules in `.aw/config/project.json` `quickpipe.excluded_paths`.
3. No: four cohesive execution items across six related files sharing one optimization target, disjoint from sibling Set `testeff5` children.
4. Yes: `scope_paths` explicitly declares all six modified files.
5. Yes: a mistake in `validate_setid_for_authoring`, `companion_owner_stem`, `_type_dirs`, or `repository_id6s` could silently miss artifact-ID collisions, misclassify `.data` companion files, poison `selectors.scan_once()`, or miss existing IDs during minting.

AW-TIER: standard

### Step R1

- Checked: `aw check citations .aw/records/plans/pending/20261226-testeff5-01-74sew-dob12-optimize-setid-validation-companion-path-checks-repository-i.ipd.md` (0 unresolved across 77 checked pre-edit; re-verified post-edit), `agent_workflows/config.py::validate_setid_for_authoring`, `agent_workflows/artifact_core.py::global_artifact_ids`, `agent_workflows/artifact_core.py::global_id6s`, `agent_workflows/artifact_core.py::is_valid_artifact_id`, `agent_workflows/artifact_naming.py::validate_mnemonic_set_id`, `agent_workflows/research_contract.py::companion_owner_stem`, `agent_workflows/check_engine.py::_type_dirs`, `agent_workflows/check_engine.py::_iter_type_files`, `agent_workflows/selectors.py::scan_once`, `agent_workflows/selectors.py::current_scan_cache`, `agent_workflows/artifact_adopt.py::repository_id6s`, `agent_workflows/artifact_adopt.py::_UNINDEXED_SKIP_DIRS`, `tests/support.py::register_process_tempdir`, `tests/test_synth_e2e.py`, `tests/test_synth_engine_spec.py`, `tools/mutation_probe.py`, backlog `36vip-buv51`, orchestrator `56mew-few55`, and carrier `38wat-yib42`.
- Verified every value produced by `global_artifact_ids` matches `ARTIFACT_ID_RE` (`is_valid_artifact_id`), `check_engine.SUPPORTED` and `artifact_adopt._UNINDEXED_SKIP_DIRS` are disjoint (`set()`), all three `tools/mutation_probe.py` CLI invocations and JSON fields (`head`, `baseline_failing`, `verdict`, `newly_failing_total`) match `tools/mutation_probe.py::main`, and `tests/test_synth_engine_spec.py`'s new regression test kills `repository_id6s --op return-none` even though `global_id6s` catches `TypeError` and returns `set()`.

### Step R2

- Checked: `aw ipd lint --phase author --agent` (exit 0, clean) and `aw ipd lint --phase review-finalize --agent` (re-verified post-edit), E/V bijection (`E-01`..`E-04` to `V-01`..`V-04`), `scope_paths` (6 files, disjoint from all sibling Set `testeff5` plans Orders 02-07), `item_dependencies: none`, execution contract in `## Approval and execution gate` (resolved open questions, non-stopping scope fence, honesty rule, path-scoped commit and never-push, conditional runner vs standalone finalize ownership), `## Deferred / out of scope` carrier (`- Carrier: 38wat-yib42`), and absence of disguised human preconditions (`IPD-Q502`).
- Repaired `V-03` collected-count bar and `E-04` timing wording (`PR-003`) and clarified the cache-safe Step 2 skip mechanism in `E-02` (`PR-001`).

### Step R3

- Checked: Security and privacy across all six declared files. No secrets, outbound calls, privileged bypasses, or guarded modules are modified. Verified symlink-escape and parent-traversal (`".."`) boundary preservation in `agent_workflows/research_contract.py::companion_owner_stem` (`PR-002`) and non-symlinked containment checks in `agent_workflows/artifact_adopt.py::repository_id6s` (`PR-001`) so trust-boundary path resolution cannot be bypassed by symlinked directories or `".."` segments.

### Step R4

- Checked: Correctness and data integrity, architecture and operability, anti-regression and domain invariants, testing and verification, KISS and right-sizing (4 focused E-items, 6 cohesive scope paths; no split needed), and `## Spec / documentation sync` (confirmed `N/A` truthful: no CLI flags, contracts, specs, or user docs change).
- Verified and fixed three technical gaps: Step 2 cache-safety / completion-flag / symlink checks plus `_type_dirs` namespaced tuple caching (`PR-001`), `".."` guard in `companion_owner_stem` (`PR-002`), and direct regression suite coverage (`tests/test_artifact_id_allocator.py`, `tests/test_artifact_id_readers.py`, `tests/test_readers_review_modules.py`) plus unindexed legacy `.agents/` regression test (`PR-004`).

### Step S5

- Checked: `## Open questions`, `## Goal`, `E-01`..`E-04`, and `## Approval and execution gate` for open questions, disguised prose preconditions (`IPD-Q502`), unfixed `HIGH`/`BLOCKER` findings, or irreversible reviewer decisions. Confirmed zero open questions, zero disguised preconditions, and all five findings (`PR-001`..`PR-005`) resolved and `FIXED` in place with Low Remediation Risk.

### Step S6

- Checked: No `E-*` or `V-*` items were added or removed, `scope_paths` and `item_dependencies` did not change, all five findings were swept across every section (`## Goal`, `E-01`..`E-04`, `## Findings`, `## Proposed changes`, `## Required tests / validation`, `V-01`..`V-03`), and post-edit `aw ipd lint --phase review-finalize --agent` and `aw check citations` confirm zero structural or citation issues.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | R4 Correctness / R2 Executability | `agent_workflows/artifact_adopt.py::repository_id6s:305-481`; `agent_workflows/check_engine.py::_type_dirs:1349-1400`; `agent_workflows/check_engine.py::_iter_type_files:1441-1555`; plan `E-02` | `E-02` instructed Step 2 of `repository_id6s` to skip `records_res` directories while scanning `_iter_type_files` (which has no skip parameter and shares a `selectors.scan_once()` cache key), omitted setting the completed-walk marker only after Step 1's `os.walk` finishes cleanly, omitted symlink and `_UNINDEXED_SKIP_DIRS`/skipped-subdir checks before skipping a `record_type`, and omitted namespaced immutable tuple caching and `OSError`-guarded `is_dir()` in `_type_dirs`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Revised `E-02` items 1 and 3 and `## Proposed changes` item 2 to guard `p.is_dir()` inside `try ... except OSError`, cache `tuple(out)` under `("check_engine._type_dirs", str(repo_root), record_type)` returning `list(cached)`, set `walked_records_res` only after Step 1's `os.walk` completes cleanly, and skip calling `_iter_type_files` per `record_type` in Step 2 only when every `_type_dirs` entry is non-symlinked and strictly inside `walked_records_res` outside skipped directories (leaving `_iter_type_files` unmodified and cache-safe). |
| PR-002 | MEDIUM | IN-SCOPE | R4 Correctness / R3 Security | `agent_workflows/research_contract.py::companion_owner_stem:518-548`; plan `E-01` item 3 | The lexical fast path in `companion_owner_stem` checked `COMPANION_SUFFIX` and `os.path.islink` but did not reject parent-traversal `".."` segments in `rel.parts`, which can diverge from `p.resolve().relative_to(rr.resolve())` across symlinks or escaping paths. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `".." not in rel.parts` to the lexical fast path in `E-01` item 3 (falling back to `resolve()` whenever `".."` appears), synced `## Proposed changes` item 1, and added parent-traversal coverage to `E-03` item 3(b) and `V-01`. |
| PR-003 | MEDIUM | IN-SCOPE | R2 Executability (Re-derivation convention) | `.aw/system/workflows/plan-review/steps/r2-executability.md`; plan `E-01` item 1, `E-03`, `E-04`, `V-03` | `V-03` used collected test counts (`after >= before`) as a validation bar rather than demanding behavioral preservation via diff and execution-time pass/timing outputs, and `E-04` referred to running "before-and-after timings" after committing edits even though the pre-edit baseline is captured in `E-01` item 1. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Rewrote `V-03` (and aligned `E-01` item 1, `E-03`, `E-04`, and `## Required tests / validation`) to demand same-host pre-edit (`E-01`) vs post-edit (`E-04`) 0-failure pass outputs and wall-clock reduction plus `git diff tests/test_synth_e2e.py tests/test_synth_engine_spec.py` confirming zero deleted tests/assertions, `register_process_tempdir`, transient git lock filtering, and behavioral-only tests. |
| PR-004 | MEDIUM | UNDER-SCOPE | R4 Anti-regression / Testing | `tests/test_artifact_id_allocator.py`; `tests/test_artifact_id_readers.py`; `tests/test_readers_review_modules.py`; plan `E-03` item 3, `V-01`, `V-02` | `V-01` and `V-02` omitted existing direct suites for `validate_setid_for_authoring` (`tests/test_artifact_id_allocator.py`) and unindexed/indexed `repository_id6s` parity (`tests/test_artifact_id_readers.py`, `tests/test_readers_review_modules.py`), and `E-03` lacked a behavioral regression test pinning unindexed legacy `.agents/` discovery alongside `.aw/records/` in `repository_id6s`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `tests/test_artifact_id_allocator.py` to `V-01`, added `tests/test_artifact_id_readers.py` and `tests/test_readers_review_modules.py` to `V-02` (and `## Required tests / validation` and `E-04`), and added case (c) to `E-03` item 3 verifying `repository_id6s` discovers an artifact under legacy `.agents/plans/` alongside `.aw/records/` when `index.db` is absent. |
| PR-005 | LOW | IN-SCOPE | P Proofreading (Technical Writing Reqs 1, 2, 4, 12) | `.aw/system/workflows/technical-writing/technical-writing.md`; plan `## Goal`, `E-01`..`E-04`, `## Proposed changes (ordered, validatable)` | First-use terms (`E2E`, `v2`, `id6`, `id10`) lacked brief expansion, several steps combined multiple conditions into long sentences with mixed Set-identifier terminology, and the `## Proposed changes` Mermaid diagram showed a linear 4-step list with zero branches instead of a branching runtime flow. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Expanded first-use terms, split dense steps into crisp active-voice sentences with consistent terminology, and replaced the linear task-list Mermaid diagram with a branching `repository_id6s` Step 1/Step 2 flowchart matching `E-02`. |
