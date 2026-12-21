---
subject: 95wan-xax29
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/95wan-xax29.jsonl; use `aw show 95wan-xax29`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 95wan-xax29

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `E-01` items 1-5, `Step 0`, `F-01`, `V-01` | Omitted per-run locking (`run-locked`), Section 3.6 preview-by-default (`apply=False`), wrong-state refusals, Section 6.4 missing-working-spec guidance, dual `<run_dir>`/`<C>` receipt checks, atomic journal persistence, and dynamic `<C>` re-resolution when `research_archive.apply_moves` moves `<C>` into `reference/YYYYMM/` | Added `synth_state.acquire_run_lock`, Section 3.6 preview-by-default, dual-receipt idempotency, complete `WAITING_REASONS` hard-block + missing-working-spec guidance, atomic `journal.json`/`receipt.json` persistence, and dynamic `research_contract.companion_dir_for` re-resolution across brief promotion and crash re-entry | Prevents lock races, prevents writing stale pre-move `<C>` companion directories after brief promotion, and ensures crash recovery works after every journal step (`PR-001`) |
| `E-02` items 1-4, `E-04`, `V-02` | Left `R-36` `fixes-unverified` provenance field, `R-29a` `format_independence_label`, `R-06a` supplied imported identity under `R-64 (b)`, `R-96` open-finding listing in `## Known limitations`, `--keep-draft` limitation exit behavior, and `--accept-limitations` exit codes/non-empty validation implicit | Added `format_independence_label`, `fixes-unverified` in `## Synthesis provenance`, `AC-58` revision/dispatch links, `R-06a` supplied-identity counting under `R-64 (b)`, `R-96` open-finding listing in `## Known limitations`, explicit `--keep-draft` and `--accept-limitations` exit/attester rules, and `specs.run_note`/`specs.run_set` MS history wiring | Closes `R-29a`/`R-36`/`R-64`/`R-65`/`R-69`/`R-69a`/`R-96` edge cases and guarantees honest provenance and auto-advance gating (`PR-002`) |
| `E-03` items 1-4, `Step 0`, `E-04`, `V-03` | Left front-matter mirror preservation (`apply_in_file_mirror`) and leak scanning on live-body flush, writing `## Synthesis provenance`/`R-114f`/`## Known limitations` before research promotion, pre-mutation `not-applicable` refusal, `R-117a` verified inconclusive completeness, machine-output redaction, and path-scoped `work_cmd.run_commit(no_plan=True)` implicit | Added `apply_in_file_mirror` and `leak_sanitizer.scan_text` on `<C>/matrix.md`/`<C>/working.md` flush, pre-promotion research provenance/`R-114f`/limitations writing, `research_archive.plan_transition`/`apply_moves` and `research_cmd.run_set_outcome` delegation, `R-117a` completeness rules, `project_context.redact_public_context`, `synth_dispatch.cleanup_run_worktrees`, and path-scoped `work_cmd.run_commit(no_plan=True)` | Prevents front-matter mirror corruption, leak bypasses, dangling research metadata, and unsafe `--commit` staging (`PR-003`) |
| `E-04`, `V-01`, `V-02`, `V-03` | Omitted behavioral tests for preview (`apply=False`), wrong-state/hard-block guidance, `AC-51c` real-finalize `aw attention`, `AC-96` provenance isolation labels, `AC-56d` `<C>/working.md` flush, `AC-94` research exit codes, `AC-24b`/`AC-30`/`AC-32` soft-limitation finalize paths, and post-brief-promotion companion-move crash recovery | Added comprehensive test bullets in `E-04` and matching required evidence in `V-01`..`V-03` covering every finalize path and every AC limb handed off by `99bog-fut54`, `46cap-zar80`, and `18piz-mus56` | Closes test coverage gaps and fulfills cross-plan AC handoffs across Set `awsynth` (`PR-004`) |
| `## Goal`, `E-01`..`E-04`, `Step 0`, Mermaid, `## Spec / documentation sync`, `## Approval and execution gate` | Left `JSON`/`ACE`/`MS`/`CLI` unexpanded, used informal `mod.func` citations, omitted qualified `R-*` traceability, omitted preview and failed-`R-63` branches from Mermaid flowchart, and used `"do not expand scope casually"` without transitive prerequisites | Expanded abbreviations on first use, normalized citations to Section 11.1 `path::Symbol` anchors, added missing qualified `37jip-mej96` `R-*` citations, synced Mermaid diagram with revised text, and updated gate with transitive prerequisites and `--scope-reason`/`--scope-ack` wording | Satisfies Technical Writing Requirements 1, 4, 12(d)-(e), `p-proofread.md` Section 11.1, `SPEC-PLAN-TRACE`, and `s7-finalize.md` (`PR-005`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguity remains. | None | None | strong |

### Step T

1. Yes. Defines `agent_workflows/synth_finalize.py` (journaled publication, `R-63`/`R-64`/`R-117` verdicts, `journal.json`/`receipt.json` contract, `## Synthesis provenance` format) consumed by `18piz-mus56` (lazy `finalize_fn` seam), `12boz-zix68` (Order 12 CLI), and `43fuv-pec81` (Order 13 E2E).
2. Yes. Invokes `agent_workflows/leak_sanitizer.py::scan_text`, path-scoped commits via `agent_workflows/work_cmd.py::run_commit` (`no_plan=True`), dispatch worktree removal (`synth_dispatch.cleanup_run_worktrees`), and permanent record/companion promotions across repository, companion, and home backends.
3. No. Four execution items across four task groups touching two new files (`agent_workflows/synth_finalize.py` and `tests/test_synth_finalize.py`), situated inside the 13-child Set `awsynth` with strict upstream and downstream interfaces.
4. Yes. `scope_paths` declares `agent_workflows/synth_finalize.py` and `tests/test_synth_finalize.py`.
5. Yes. Bugs in the publication journal, dynamic `<C>` tracking after brief promotion, `R-62` `reviews/` non-mutation guard, `R-64` auto-advance gate, or `--commit` path scoping could duplicate records, leave orphaned companions, advance unverified specs to `to-review`, or corrupt tracked metadata.

AW-TIER: complex

### Step R1

- Checked: `37jip-mej96` Sections 3.6, 4.8 (`R-62`..`R-69a`), 4.10 (`R-81`, `R-85`, `R-88`), 4.11 (`R-97`), 4.12 (`R-103`), 4.13 (`R-114d`..`R-118`), 6.4, 6.5, 6.7.4, and Section 9 (`AC-24b`, `AC-30`, `AC-32`, `AC-36`..`AC-39`, `AC-44c`, `AC-51c`, `AC-56`..`AC-56d`, `AC-58`, `AC-69`, `AC-92`, `AC-94`, `AC-96`, `AC-105`); existing repo symbols `agent_workflows/research_archive.py::plan_transition` and `apply_moves` (lines 183, 325-367), `agent_workflows/research_cmd.py::run_set_outcome` (line 1010), `agent_workflows/specs.py::run_check`/`run_set`/`run_note` (lines 1136, 1245, 1480), `agent_workflows/production_checks.py::parse_spec_requirement_ids` (line 854), `agent_workflows/record_placement.py::resolve_creation_path` (line 106), `agent_workflows/project_context.py::resolve_project_context`/`redact_public_context` (lines 1882, 2077), and `agent_workflows/leak_sanitizer.py::build_ruleset`/`scan_text` (lines 602, 698); and sibling plans `46mam-kog69` (Order 00), `32wis-suh39` (Order 03), `38cay-zon70` (Order 05), `80kev-sec91` (Order 06), `99bog-fut54` (Order 07), `46cap-zar80` (Order 09), `18piz-mus56` (Order 10), `12boz-zix68` (Order 12), and `43fuv-pec81` (Order 13).
- Verified `agent_workflows/research_archive.py::apply_moves` (lines 359-367) moves `research_contract.companion_dir_for(m.old_path)` alongside the promoted brief into `reference/YYYYMM/`, confirming `PR-001` (finalize must re-resolve `<C>` dynamically after brief promotion and on journal re-entry).
- Normalized all code citations to Section 11.1 `path::Symbol` anchors and added missing qualified `37jip-mej96` `R-*` citations (`PR-005`).

### Step R2

- Checked: E/V bijection (`E-01`..`E-04` <-> `V-01`..`V-04`), declared `scope_paths` (`agent_workflows/synth_finalize.py`, `tests/test_synth_finalize.py`), `item_dependencies` (`executed:18piz-mus56, executed:32wis-suh39`), qualified `37jip-mej96` spec citations, runtime-demonstration reachability, absence of hardcoded mutable counts or code-pinning assertions (P16), absence of disguised human preconditions (`IPD-Q502`), and execution-contract completeness.
- Closed missing `E-04` and `V-01`..`V-03` behavioral coverage for preview-by-default, hard-block guidance, `AC-24b`/`AC-30`/`AC-32` soft-limitation finalizes, `AC-44c` finalize worktree cleanup, `AC-51c` real-finalize `aw attention`, `AC-56d` `<C>/working.md` flush, `AC-94` research exit codes, `AC-96` provenance isolation labels, and brief-companion move crash recovery (`PR-001`, `PR-004`).
- Updated Scope-fence wording to canonical `--scope-reason`/`--scope-ack` and named transitive prerequisites (`PR-005`).
- `aw ipd lint --phase author --agent` and `aw ipd lint --phase review-finalize --agent` both returned `outcome: clean`, exit 0, 0 findings.

### Step R3

- Checked (full form):
  - Gate and lifecycle authority (`R-62`, `R-64`, `R-117`): hard-enforced zero writes to `reviews/`, zero gate review events, zero transitions past `to-review`, `--by-human` + non-empty `<text>` on `--accept-limitations`, failed `R-63` never advancing to `to-review`, and `--accept-limitations` refused with `not-applicable` on research runs (`PR-001`, `PR-002`, `PR-003`).
  - Locking, leak scanning, and redaction (`R-63`, `R-85`, `R-88`): enforced `synth_state.acquire_run_lock` (`run-locked`), `leak_sanitizer.scan_text` across published records and flushed bodies, and `project_context.redact_public_context` on machine output (`PR-001`, `PR-003`).
  - Commit and filesystem safety (`R-68`, `R-81`): enforced zero deletion of records/revisions/companions, path-scoped `work_cmd.run_commit(no_plan=True)` commits under `--commit`, and `synth_dispatch.cleanup_run_worktrees` (`PR-003`).
- No unresolved security or privacy finding remains.

### Step R4

- Checked:
  - Correctness and data integrity: atomic `journal.json`/`receipt.json` persistence, dual `<run_dir>`/`<C>` receipt check, dynamic `<C>` re-resolution across `research_archive.apply_moves` brief promotion, `apply_in_file_mirror` on live-body flush, exact `R-64 (a)`-`(f)` and five `auto_advance` values, and idempotent `R-114d..f` re-application (`PR-001`, `PR-002`, `PR-003`).
  - Architecture and operability: reuses `synth_state`, `synth_engine.WAITING_REASONS`, `synth_outcome.validate_companion_files`, `synth_dispatch.format_independence_label`/`cleanup_run_worktrees`, `synth_research`, `specs.run_check`/`run_set`/`run_note`, `production_checks.parse_spec_requirement_ids`, `research_cmd.run_set_outcome`, `research_archive.plan_transition`/`apply_moves`, `record_placement`, `project_context`, and `work_cmd.run_commit` (`PR-001`, `PR-002`, `PR-003`).
  - Anti-regression and domain invariants: preserves `consumed-by: []` + `outcome: informational` on research runs (avoiding `14tek-feh52` V-21 drift), preserves MS owner-verb history (`R-69a`), and verifies repository, companion, and home backends (`AC-105`).
  - Testing and verification: comprehensive fault-injection, traceability-walker, and multi-backend behavioral tests in `tests/test_synth_finalize.py` (`E-04`, `V-01`..`V-04`), zero code-pinning assertions (P16).
  - KISS and right-sizing: 4 E-items across 2 work `scope_paths`; `## Spec / documentation sync` accurately enumerates every implemented `37jip-mej96` requirement.

### Step R5

- Checked (eight reviewer personas per `.aw/system/workflows/release-review/00-run-protocol.md#Review mindset: the eight reviewer personas`):
  1. QA / QC: Caught `research_archive.apply_moves` moving `<C>` during brief promotion (which would have broken post-promotion journal/receipt mirroring and crash recovery), missing preview-by-default and per-run lock, missing `R-36` `fixes-unverified` in provenance, and missing failed-`R-63` guard on `--accept-limitations`.
  2. Testing and regression: Closed `E-04`/`V-01`..`V-03` gaps for preview, hard-block guidance, `AC-24b`/`AC-30`/`AC-32`/`AC-44c`/`AC-51c`/`AC-56d`/`AC-94`/`AC-96`, and post-brief-promotion companion-move crash recovery.
  3. UI / UX: Enforced exact `Next` guidance (`Next  /spec-review <id6>`, `Next  aw specs set to-review <id6>`, missing-working-spec recovery guidance, final research record path) and `next`/`next_actions`.
  4. Architect: Connected `synth_finalize.py` cleanly to `synth_engine.WAITING_REASONS`, `research_contract.companion_dir_for`, `artifact_meta.apply_in_file_mirror`, `synth_dispatch.format_independence_label`/`cleanup_run_worktrees`, and `work_cmd.run_commit(no_plan=True)`.
  5. Software engineer: Specified atomic journal/receipt writes, dynamic `<C>` lookup on re-entry, pre-mutation `not-applicable` refusal, and `R-06a` supplied-identity counting under `R-64 (b)`.
  6. Power user: Preserved `--keep-draft`, `--accept-limitations --by-human`, `--commit`, and all three storage backends (`repository`, `companion`, `home`).
  7. Novice: Expanded `JSON`, `ACE`, `MS`, and `CLI` on first use and updated the Mermaid flowchart with preview and failed-`R-63` branches.
  8. Stakeholder: Confirmed complete coverage of `37jip-mej96` finalization, promotion, provenance, and multi-backend requirements and every AC limb delegated to Order 11 by upstream siblings.

### Step R6

- Checked: Conceptual density across `E-01`..`E-04` and 2 work `scope_paths` (`agent_workflows/synth_finalize.py` and `tests/test_synth_finalize.py`). Clean single-module scope well within the standard size envelope (`IPD-Z603` clean, 0 findings).
- Split-Recommended: no

### Step R7

- Checked: Set `awsynth` Order 00 orchestrator `46mam-kog69` and sibling plans `32wis-suh39` (Order 03), `38cay-zon70` (Order 05), `80kev-sec91` (Order 06), `99bog-fut54` (Order 07), `46cap-zar80` (Order 09), `18piz-mus56` (Order 10), `12boz-zix68` (Order 12), and `43fuv-pec81` (Order 13).
- Interface and file-partition alignment:
  - `item_dependencies: executed:18piz-mus56, executed:32wis-suh39` matches `46mam-kog69` row 11 and transitively guarantees Orders 01 through 10 are `executed`.
  - Zero file overlap with every other child in Set `awsynth`.
  - Supplies `run_finalize` matching `18piz-mus56`'s lazy `finalize_fn` seam and `12boz-zix68`'s CLI adapter, and fulfills every AC handoff delegated to `95wan-xax29` by `99bog-fut54` (`AC-44c`, `AC-96`), `46cap-zar80` (`AC-56`, `AC-56d`, `AC-94`), and `18piz-mus56` (`AC-51c`).

### Step S5

- Checked: `## Open questions` (`None`), all five findings raised in Round 1 (`PR-001`..`PR-005`), and whether any decision requires human input.
- All five findings have `Overall: Low` remediation risk and were fixed in place directly from approved specification `37jip-mej96`, verified repository code, and reviewed sibling plans. Zero findings remain `OPEN` or `DEFERRED`, zero `Reversible: no` reviewer decisions exist, and zero human questions are required (`questions: []` in the outcome JSON).

### Step S6

- Checked: Pass 1 added or removed zero `E-*` or `V-*` items, changed zero `scope_paths` or `item_dependencies`, and left zero unresolved ambiguities or new findings; `aw ipd lint --phase review-finalize --agent` returned `outcome: clean`, exit 0, 0 findings. No Pass 2 is required.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | BLOCKER | IN-SCOPE | Per-run lock, preview-by-default, hard-block guidance, dual receipt check, and dynamic `<C>` re-resolution across `research_archive.apply_moves` brief promotion (`R-62`/`R-63`/`R-63a`/`R-85`/`R-88`, Section 3.6, Section 6.4, R1/R2/R3/R4/R7) | `.aw/records/plans/pending/20261219-awsynth-11-95wan-xax29-add-aw-synth-finalize-pipeline-publication-journal-provenanc.ipd.md:20-29`; `agent_workflows/research_archive.py:325-367`; `.aw/records/specs/implementing/20261024-specflow-30-37jip-mej96-synth-merged.spec.md:450,635,1075-1081` | `E-01` omitted `synth_state.acquire_run_lock` (`run-locked`), omitted Section 3.6 preview-by-default (`apply=False`) and wrong-state refusals, omitted Section 6.4's required missing-working-spec recovery guidance (`resume --continue-reduced` / `--from-run --reuse refine`), omitted dual `<run_dir>`/`<C>` receipt checks, and did not account for `research_archive.apply_moves` moving `<C>` into `reference/YYYYMM/<brief-stem>.data/` during brief promotion (which would cause post-promotion journal/receipt mirroring or crash recovery to write into a stale pre-move path). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Revised `E-01` items 1-5, `Step 0`, `F-01`, and `V-01` to add `acquire_run_lock`, preview-by-default, dual-receipt idempotency, complete hard-block/missing-working-spec guidance, atomic journal/receipt writes, and dynamic `research_contract.companion_dir_for` re-resolution across brief promotion and crash re-entry. |
| PR-002 | BLOCKER | IN-SCOPE | Spec finalization provenance (`R-29a`/`R-36`/`AC-58`), `R-64 (b)` supplied imported identity, `R-96` open-finding limitations, and `--keep-draft`/`--accept-limitations` exit and attester rules (`R-29a`/`R-36`/`R-46`/`R-49`/`R-64`/`R-65`/`R-67`/`R-69`/`R-69a`/`R-96`, R1/R2/R4) | `.aw/records/plans/pending/20261219-awsynth-11-95wan-xax29-add-aw-synth-finalize-pipeline-publication-journal-provenanc.ipd.md:33-47`; `.aw/records/specs/implementing/20261024-specflow-30-37jip-mej96-synth-merged.spec.md:567,574-577,636-650,1591-1592` | `E-02` omitted `synth_dispatch.format_independence_label` and `R-36` `fixes-unverified` in `## Synthesis provenance`, omitted `R-06a` supplied imported identity counting under `R-64 (b)`, omitted `R-96` open findings on `accepted` loops in `## Known limitations`, omitted non-empty `<text>` validation and failed-`R-63` exit-1 behavior under `--accept-limitations`, and left `--keep-draft` behavior on soft limitations unstated. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Hardened `E-02` items 1-4, `E-04`, and `V-02` with `format_independence_label`, `fixes-unverified`, `AC-58` links, `R-06a` identity counting, `R-96` open-finding limitations, explicit `--keep-draft`/`--accept-limitations` exit and attester contracts, and `specs.run_note`/`specs.run_set` history wiring. |
| PR-003 | HIGH | IN-SCOPE | Live-body flush mirror preservation and leak scan, pre-promotion research provenance/`R-114f`/limitations writing, `R-117a` verified inconclusive completeness, redaction, and path-scoped `--commit` (`R-66`/`R-68`/`R-81`/`R-88`/`R-97`/`R-116`/`R-117`/`R-117a`/`R-118`, R2/R3/R4/R7) | `.aw/records/plans/pending/20261219-awsynth-11-95wan-xax29-add-aw-synth-finalize-pipeline-publication-journal-provenanc.ipd.md:51-57`; `.aw/records/specs/implementing/20261024-specflow-30-37jip-mej96-synth-merged.spec.md:643-648,698,709,745-749` | `E-03` omitted `artifact_meta.apply_in_file_mirror` and `leak_sanitizer.scan_text` when flushing `<C>/matrix.md`/`<C>/working.md`, omitted writing `## Synthesis provenance`/`R-114f`/`## Known limitations` into research `findings` before `R-63`/`R-115` checks and promotion, omitted pre-mutation `not-applicable` refusal and `R-117a` verified-evidence completeness criteria, omitted `project_context.redact_public_context`, and did not scope `--commit` strictly to finalize-touched tracked paths via `work_cmd.run_commit(no_plan=True)`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Hardened `E-03` items 1-4, `Step 0`, `E-04`, and `V-03` with `apply_in_file_mirror` and leak scanning on live-body flush, pre-promotion research section writing, `research_archive`/`research_cmd` delegation, `R-117a` verified-source completeness, `redact_public_context`, `cleanup_run_worktrees`, and path-scoped `work_cmd.run_commit(no_plan=True)`. |
| PR-004 | HIGH | IN-SCOPE | Missing behavioral test coverage in `E-04` and `V-01`..`V-03` for preview, hard-block guidance, brief-companion move crash recovery, and sibling-deferred AC limbs (`AC-24b`, `AC-30`, `AC-32`, `AC-44c`, `AC-51c`, `AC-56d`, `AC-94`, `AC-96`, R2/R4/R7) | `.aw/records/plans/pending/20261219-awsynth-11-95wan-xax29-add-aw-synth-finalize-pipeline-publication-journal-provenanc.ipd.md:61-78,155-172`; `.aw/records/plans/pending/20261219-awsynth-09-46cap-zar80-add-aw-synth-research-evidence-engine-question-partitioning.ipd.md:115-116`; `.aw/records/plans/pending/20261219-awsynth-10-18piz-mus56-add-aw-synth-run-engine-stage-gates-resume-cancel-reject-acc.ipd.md:124-126` | `E-04` and `V-01`..`V-03` omitted behavioral tests for preview (`apply=False`), hard-block guidance on missing working spec, `AC-51c` real-finalize `aw attention`, `AC-96` provenance isolation labels, `AC-56d` `<C>/working.md` flush, `AC-94` research clean/limitations exit codes, `AC-24b`/`AC-30`/`AC-32` soft-limitation finalize paths, and crash recovery right after brief promotion moves `<C>`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added behavioral test bullets in `E-04` and matching required evidence in `V-01`..`V-03` covering all missing finalize paths and every AC limb delegated to Order 11 by upstream siblings. |
| PR-005 | MEDIUM | IN-SCOPE | Technical writing abbreviations, Section 11.1 code citations, qualified `R-*` traceability, Mermaid diagram sync, and Scope-fence / transitive prerequisites (P/R1/R2/S7) | `.aw/records/plans/pending/20261219-awsynth-11-95wan-xax29-add-aw-synth-finalize-pipeline-publication-journal-provenanc.ipd.md:10,25-27,82-83,103-124,144-146,184`; `.aw/system/workflows/technical-writing/technical-writing.md`; `.aw/system/workflows/plan-review/steps/s7-finalize.md` | Left `JSON`/`ACE`/`MS`/`CLI` unexpanded, used informal `mod.func` citations, omitted qualified `R-29a`/`R-36`/`R-46`/`R-49`/`R-68`/`R-81`/`R-85`/`R-88`/`R-96`/`R-97`/`R-103`/`R-114d`..`R-114f`/`R-115`/`R-117a`/`R-118` traceability, omitted preview and failed-`R-63` branches from Mermaid flowchart, and used `"do not expand scope casually"` without transitive prerequisites or canonical `--scope-reason`/`--scope-ack` wording. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Expanded abbreviations on first use, normalized citations to Section 11.1 `path::Symbol` anchors, added missing qualified `37jip-mej96` `R-*` citations, synced Mermaid diagram with revised text, and updated `## Approval and execution gate` with transitive prerequisites and `--scope-reason`/`--scope-ack` wording. |
