---
subject: 25tod-qab19
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/25tod-qab19.jsonl; use `aw show 25tod-qab19`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 25tod-qab19

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `E-01` steps 3-4, `## Proposed changes (ordered, validatable)` item 1 | Specified adding optional `project_context` to `_run_research_set_outcome_owner` and `_run_research_promote_owner` while omitting `record-terminal-state`, `write-receipt`, `resolve_brief_path`, and `resolve_brief_companion_dir` | Reused one stateless `ctx = _meta_context(repo)` across `write-final-research`, `write-final-spec`, `record-terminal-state`, `write-receipt`, and optional `project_context=None` on `resolve_record_path`, `resolve_brief_path`, and `resolve_brief_companion_dir`; added optional `research_root: Optional[Path] = None` to `_run_research_set_outcome_owner` and `_run_research_promote_owner` | Matches the actual call sites in `agent_workflows/synth_finalize.py` (`_run_research_set_outcome_owner` and `_run_research_promote_owner` call `_research_contract.resolve_research_root`, not `_meta_context`) (`PR-001`) |
| `E-01` step 2, `## Proposed changes (ordered, validatable)` diagram and item 1 | Guarded only the pre-step `resolve_brief_companion_dir` call and mixed runtime loop branching with task steps `E-01`..`E-03` in the Mermaid flowchart | Guarded all six non-moving `resolve_brief_companion_dir` call sites in `run_finalize` (pre-step, `record-terminal-state`, `commit-finalized`, `write-receipt`, post-step before `_persist_journal`, and post-loop before receipt load / `--commit`) with `comp is None or not comp.is_dir()`, kept unconditional refresh right after `op == "research-promote-brief"`, and aligned the Mermaid flowchart to the runtime companion-refresh flow | Covers the post-step `_persist_journal` site (half of the profiled 211 companion lookups) plus all post-promote sites, and satisfies `technical-writing.md` Requirement 12(d)-(e) (`PR-002`, `PR-005`) |
| `E-02` step 1 | Suggested `case2-one-survivor-of-three` could reuse `_clone_seeded_spec_run` (whose template defaults `include_matrix=True`) | Required preserving each subcase's exact structural shape (`include_matrix=False` and `surviving_indices=[0]` on `case2`, participant counts, imported flags, `has_hidden_incumbent`), naming structurally identical sharing targets (`case5-two-imported-unknown-identity` + `imported-identified` and the four subcases of `test_research_finalize_flush_caps_structure_completeness_and_refusals`, or shape-keyed cached templates) | Prevents silently altering `case2`'s `include_matrix=False` scenario under test (`PR-004`) |
| `E-01` step 1, `E-02` Expected outcome, `## Required tests / validation`, `V-01`, `V-02` | Used collected test counts (`after >= before`) as a bar in `V-02` and fixed `V-01`'s `-k` selector without covering a potential new standalone test function from `E-02` step 3 | Replaced the collected-count bar with same-host before/after wall-clock and 0-failure outputs plus `git diff tests/test_synth_finalize.py` confirming zero deleted tests/cases/assertions and zero code-pinning checks; framed `V-01`'s `-k` selector as a non-binding pointer extended to include any new standalone post-move companion test function | Conforms to the re-derivation convention in `.aw/system/workflows/plan-review/steps/r2-executability.md` and guarantees `E-02` step 3 executes in `V-01` (`PR-003`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step T

- Checked: `aw show 25tod-qab19`, `.aw/records/meta/25tod-qab19.jsonl`, `.aw/records/plans/pending/20261226-testeff5-02-25tod-qab19-cache-journal-companion-resolution-in-synth-finalize-and-opt.ipd.md`, and Set `testeff5` orchestrator `56mew-few55` (3 `E-*` items across 3 task groups, 2 `scope_paths`: `agent_workflows/synth_finalize.py`, `tests/test_synth_finalize.py`; child plan Order 02 of Set `testeff5`, `from_backlog: 36vip-buv51`, `item_dependencies: none`, no `.spec.md` edits).

1. No: keeps all public and internal helper signatures backward-compatible via optional keyword arguments with `None` defaults and changes no specification, CLI option, output format, or configuration key.
2. No: touches none of the seven guarded modules in `.aw/config/project.json` `quickpipe.excluded_paths`.
3. No: three execution items across one production module (`agent_workflows/synth_finalize.py`) and one test module (`tests/test_synth_finalize.py`).
4. Yes: `scope_paths` explicitly declares `agent_workflows/synth_finalize.py` and `tests/test_synth_finalize.py`.
5. Yes: `agent_workflows/synth_finalize.py::run_finalize` owns crash-safe journaled finalization, brief-companion move tracking (`37jip-mej96` `R-63a`), and receipt mirroring across `repository`, `companion`, and `home` storage backends; a stale companion cache after `research-promote-brief` could write `journal.json` or `receipt.json` to a deleted pre-move path and break crash recovery.

AW-TIER: standard

### Step R1

- Checked: `aw check citations .aw/records/plans/pending/20261226-testeff5-02-25tod-qab19-cache-journal-companion-resolution-in-synth-finalize-and-opt.ipd.md` (0 unresolved across 56 checked pre-edit, and re-verified post-edit), `.aw/records/backlog/graduated/20261224-testeff4-01-36vip-buv51-wave5-thorough-suite-speedup.backlog.md`, Set `testeff5` orchestrator `.aw/records/plans/pending/20261226-testeff5-00-56mew-few55-coordinate-set-testeff5-wave-5-thorough-suite-speedup-for-to.ipd.md`, carrier `38wat-yib42` in `pending/`, `agent_workflows/synth_finalize.py` (`_meta_context`, `resolve_record_path`, `resolve_brief_path`, `resolve_brief_companion_dir`, `_persist_journal`, `_persist_receipt`, `_build_journal_steps`, `_run_research_set_outcome_owner`, `_run_research_promote_owner`, `run_finalize`), `agent_workflows/artifact_meta.py` (`legacy_context`, `read`), `agent_workflows/research_cmd.py::run_set_outcome`, `agent_workflows/research_archive.py::apply_moves`, `tests/test_synth_finalize.py` (`_get_seeded_spec_run_template`, `_clone_seeded_spec_run`, `_seed_research_run`, `test_fault_injection_after_every_journal_step_and_cancel_after_receipt`, `test_all_five_not_multi_model_cases_stay_draft_exit_0`, `test_research_finalize_flush_caps_structure_completeness_and_refusals`, `test_multi_backend_repository_companion_and_home_ac105`), and `tools/mutation_probe.py --help`.
- Verified `agent_workflows/artifact_meta.py::legacy_context` returns a stateless root-holder with no artifact-state caching, confirming single-context reuse across the `run_finalize` journal loop cannot serve stale metadata outside `scan_once()`.
- Identified and fixed `PR-001` (actual `_meta_context` vs `resolve_research_root` call sites) and `PR-002` (all six unconditional `resolve_brief_companion_dir` sites in `run_finalize`).

### Step R2

- Checked: `aw ipd lint --phase author --agent` (clean, 0 findings) and `aw ipd lint --phase review-finalize --agent` (re-verified post-edit), E/V bijection (`E-01`..`E-03` to `V-01`..`V-03`), `scope_paths` (`agent_workflows/synth_finalize.py`, `tests/test_synth_finalize.py`, disjoint from sibling Set `testeff5` Orders 01, 03-07), `item_dependencies: none`, execution contract in `## Approval and execution gate` (resolved open questions, non-stopping scope fence wording, honesty rule, path-scoped commit and never-push, conditional runner vs standalone finalize ownership), `## Deferred / out of scope` carrier (`- Carrier: 38wat-yib42`), and `tools/mutation_probe.py` CLI arguments (`--op return-none` on `resolve_brief_companion_dir`, `--op raise` on `run_finalize`, `--format json`).
- Identified and fixed `PR-003` (removed collected test count as a `V-02` bar per `steps/r2-executability.md` and extended `V-01` to cover any new standalone post-move companion test function added in `E-02` step 3).

### Step R3

- Checked: full security and privacy rubric against `agent_workflows/synth_finalize.py::run_finalize` (`_check_text_for_leaks`, `_synth_engine._redact_payload`, per-run lock acquisition, `FORBIDDEN_SPEC_STATUSES` `R-62` guard, `_portable_record_rel_path` across `repository`/`companion`/`home` backends, and isolated `AW_HOME` + `tests/support.py::register_process_tempdir` cleanup in `tests/test_synth_finalize.py`).
- All security, redaction, locking, and leak-scanning controls remain intact; zero security regressions introduced.

### Step R4

- Checked: engineering rubric sections A (correctness/data integrity), C (architecture/operability), D (anti-regression/domain invariants), E (testing/verification), F (KISS/principles/UX), right-sizing and conceptual density (3 cohesive E-items across 2 files; no split warranted), and `## Spec / documentation sync` truthfulness (N/A verified: internal optimization only; no CLI, schema, spec, or doc changes).
- Identified and fixed `PR-004` (structural-shape preservation for `case2-one-survivor-of-three`'s `include_matrix=False` and `surviving_indices=[0]` in `E-02` step 1) and `PR-005` (Mermaid flowchart alignment per `technical-writing.md` Requirement 12(d)-(e)).

### Step S5

- Checked: `## Open questions` (none), `## Approval and execution gate` (no disguised prose preconditions under `IPD-Q502`), `## Deferred / out of scope (with reason)` (`- Carrier: 38wat-yib42` resolves to live pending Set `testeff5` Order 07), and all findings `PR-001`..`PR-005` (all fixed in place; zero unfixed findings; zero human decisions needed).

### Step S6

- Checked: post-edit sweep across the full revised plan confirming zero `E-*`/`V-*` additions or removals, unchanged `scope_paths` and `item_dependencies`, full agreement across `E-01`..`E-03`, `## Proposed changes`, `## Required tests / validation`, `V-01`..`V-03`, and the Mermaid flowchart, and zero remaining ambiguities.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | R1 References / R4 Correctness | `agent_workflows/synth_finalize.py::_run_research_set_outcome_owner:2426-2459`; `agent_workflows/synth_finalize.py::_run_research_promote_owner:2479-2494`; `agent_workflows/synth_finalize.py::run_finalize:3335,3359,3533,3624`; plan `E-01` step 3 | `E-01` step 3 specified adding `project_context` to `_run_research_set_outcome_owner` and `_run_research_promote_owner` (which never call `_meta_context`; they call `_research_contract.resolve_research_root` and delegate to `research_cmd.run_set_outcome` / `research_archive.apply_moves`), while omitting actual `_meta_context` sites in `record-terminal-state`, `write-receipt`, `resolve_brief_path`, and `resolve_brief_companion_dir`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01` steps 3-4 and `## Proposed changes` item 1 to reuse one stateless `ctx = _meta_context(repo)` across `write-final-research`, `write-final-spec`, `record-terminal-state`, `write-receipt`, and optional `project_context=None` on `resolve_record_path`/`resolve_brief_path`/`resolve_brief_companion_dir`, and pass optional `research_root=None` into `_run_research_set_outcome_owner` and `_run_research_promote_owner`. |
| PR-002 | HIGH | IN-SCOPE | R4 Correctness / Performance | `agent_workflows/synth_finalize.py::run_finalize:3316,3521,3598,3609,3690,3709`; plan `E-01` step 2 | `E-01` step 2 guarded only the pre-step `resolve_brief_companion_dir` call (line 3316), omitting five other unconditional calls inside and right after the journal loop, including post-step line 3690 before `_persist_journal` (roughly half of the 211 profiled companion lookups). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01` step 2 and `## Proposed changes` to guard all six non-moving `comp` refresh sites (`pre-step`, `record-terminal-state`, `commit-finalized`, `write-receipt`, post-step before `_persist_journal`, and post-loop before receipt load / `--commit`) on `comp is None or not comp.is_dir()`, while keeping unconditional refresh right after `op == "research-promote-brief"`. |
| PR-003 | HIGH | IN-SCOPE | R2 Executability (Re-derivation convention) | `.aw/system/workflows/plan-review/steps/r2-executability.md`; plan `E-01` step 1, `E-02`, `V-01`, `V-02` | `V-02` used collected test counts (`after >= before`) as a validation bar, and `V-01`'s fixed `-k` expression would skip a newly added standalone post-move companion test function from `E-02` step 3 if its name did not match one of the four substrings. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Rewrote `V-02` (and aligned `E-01` step 1, `E-02` Expected outcome, and `## Required tests / validation`) to demand before/after 0-failure wall-clock outputs plus `git diff tests/test_synth_finalize.py` confirming zero deleted tests/cases/assertions and zero code-pinning checks; framed `V-01`'s `-k` selector as a non-binding pointer extended to include any new standalone post-move companion test function. |
| PR-004 | MEDIUM | IN-SCOPE | R4 Correctness / Anti-regression | `tests/test_synth_finalize.py::_get_seeded_spec_run_template:117-153`; `tests/test_synth_finalize.py::test_all_five_not_multi_model_cases_stay_draft_exit_0:1767-1773`; plan `E-02` step 1 | `E-02` step 1 suggested reusing `_clone_seeded_spec_run` (which seeds `include_matrix=True`) for `case2-one-survivor-of-three` (which explicitly tests `include_matrix=False` and `surviving_indices=[0]`), risking silent scenario drift if cloned without matching structural shape. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02` step 1 to require preserving each subcase's exact structural shape (`include_matrix=False`, `surviving_indices`, participant counts, imported flags, `has_hidden_incumbent`) and named structurally matching template-sharing opportunities (`case5` + `imported-identified` and the four research subcases, or shape-keyed cached templates). |
| PR-005 | LOW | IN-SCOPE | P Proofreading (Technical Writing Req 12) | `.aw/system/workflows/technical-writing/technical-writing.md`; plan `## Proposed changes (ordered, validatable)` | The Mermaid flowchart mixed runtime journal-loop branching directly into implementation task steps (`E-01` -> `E-02` -> `E-03`) and omitted the post-step/post-loop `comp` guard and `ctx`/`research_root` reuse from `PR-001` and `PR-002`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced the Mermaid flowchart with a runtime companion-resolution flow matching `E-01` steps 2-4 directly (initial `ctx`/`research_root`/`comp` -> pre-step guard -> step execution -> unconditional `research-promote-brief` refresh -> post-step/post-loop guard -> journal/receipt persistence). |
