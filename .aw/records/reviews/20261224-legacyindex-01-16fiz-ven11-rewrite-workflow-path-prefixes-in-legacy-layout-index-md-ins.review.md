---
subject: 16fiz-ven11
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/16fiz-ven11.jsonl; use `aw show 16fiz-ven11`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 16fiz-ven11

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal`, `E-03`, `## Deferred / out of scope (with reason)` | Cited bare `74rox-hiv77` starting in `E-03` without stating in `## Goal` that it is the graduated backlog item this plan implements | Named graduated backlog item `74rox-hiv77` and its problem statement in `## Goal` and labeled `backlog item 74rox-hiv77` in `E-03` and `## Deferred / out of scope (with reason)` | Complies with technical writing requirement 1 and reference-consistency rules (`PR-003`) |
| `## Proposed changes (ordered, validatable)` item 2 | Described the `--diff` test without specifying `--no-color`, legacy target seeding, or scoping the `+`-line check to `Diff: .agents/workflows/index.md` | Specified seeding `.agents/workflows/` without `.aw/system/` so `resolve_target_layout` selects `"legacy"`, passing `--diff --no-color`, and scoping the `+`-line check to the `Diff: .agents/workflows/index.md` section | Prevents false failures from ANSI color codes or unrelated shim/body diff sections (`PR-002`) |
| `## Approval and execution gate` item 5 | Unconditionally instructed the executor to run `aw ipd finalize 16fiz-ven11 ... --apply` | Assigned conditional runner/executor ownership for `aw ipd finalize` (runner owns finalize under a managed runner; executor runs `aw ipd finalize` when executing by hand; never raw `git mv`) | Satisfies `r2-executability.md` and `s7-finalize.md` execution-contract rule (`PR-001`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step T

- Checked: `aw show 16fiz-ven11`, `.aw/records/meta/16fiz-ven11.jsonl`, `.aw/records/plans/pending/20261224-legacyindex-01-16fiz-ven11-rewrite-workflow-path-prefixes-in-legacy-layout-index-md-ins.ipd.md` (3 `E-*` items, 2 task groups, 3 declared `scope_paths`, `plan_role: child`, `set: legacyindex`, `from_backlog: 74rox-hiv77`, `blocks_release: next`, `work_kind: bug`).

1. Yes: changes installed `.agents/workflows/index.md` content and `aw install --diff` output for legacy-layout targets, and adds optional `target_layout` parameters to `agent_workflows/engine.py::_member_source_bytes`, `agent_workflows/engine.py::install_all`, and `agent_workflows/engine.py::show_install_diffs`, consumed by `agent_workflows/engine.py::parse_manifest` and `agent_workflows/walktest_scorer.py::run_offline_checks`.
2. No: touches none of the guarded modules in `.aw/config/project.json` `quickpipe.excluded_paths` (`leak_sanitizer.py`, `local_leaks.py`, `git_commit_helper.py`, `commit_lock.py`, `lane_containment.py`, `egress_policy.py`, `host_sandbox_profile.py`).
3. No: focused three-item change across two task groups and three closely related files (`agent_workflows/engine.py`, `tests/test_installer.py`, `tests/test_walktest_offline.py`).
4. Yes: all three modified files are explicitly declared in `scope_paths`.
5. Yes: a mistake in `_member_source_bytes` or `install_all` could corrupt installed `index.md` manifests, break `aw`-layout version stamping, or break install/diff parity and re-install idempotency across target repositories.

AW-TIER: standard

### Step R1

- Checked: `aw check citations .aw/records/plans/pending/20261224-legacyindex-01-16fiz-ven11-rewrite-workflow-path-prefixes-in-legacy-layout-index-md-ins.ipd.md` (0 unresolved across 89 checked), `aw show 16fiz-ven11`, `aw show 74rox-hiv77` (`status: graduated`, `blocks_release: next`, `work_kind: bug`), `.aw/system/workflows/index.md` (105 `.aw/system/workflows/` occurrences: 102 across 64 manifest table rows plus 3 on line 113 universal fallback; 63 unique `.md` paths via `agent_workflows/walktest_scorer.py::_extract_workflow_md_paths`; non-workflow `.aw/` lines on lines 4, 127, 144, 145, 222, 250, 251), `agent_workflows/engine.py` (`WORKFLOWS_DIR` line 95, `AW_SYSTEM_WORKFLOWS_DIR` line 98, `resolve_target_layout` line 111, `_member_to_source_relative` line 202, `_stamp_index_version` line 373, `_member_source_bytes` line 395, `parse_manifest` line 1046, `shim_body` line 1152, `install_all` line 2832, `show_install_diffs` line 5014, `_install_into_repo_impl` line 9505, `run` line 9886), `agent_workflows/host_adapters.py::_render_skill_main_file` (line 310), `agent_workflows/walktest_scorer.py::run_offline_checks` (line 550), `tests/test_installer.py::ResolvedIndexStampTests` (line 4004), `tests/test_walktest_offline.py::test_fresh_install_live_8kib_block_resolves_all_relocated_links` (line 1950; `74rox-hiv77` workaround branch at lines 2009-2022), and `tests/test_askme_command_delivery.py::AskmeCommandDeliveryTests` (line 29).
- Confirmed all callers of `agent_workflows/engine.py::_member_source_bytes` (`install_all` line 2866 and `show_install_diffs` line 5044), `install_all` (`_install_into_repo_impl` line 9594), and `show_install_diffs` (`run` line 9996) are accounted for in `E-01`.
- Confirmed via a read-only tempdir probe that `engine.main(["--repo", ..., "--diff", "--no-color"])` after a legacy `install_into_repo` exits 0 and prints `"No changes (everything is already current)."`.

### Step R2

- Checked: `aw ipd lint --phase author --agent` (exit 0, clean), `aw ipd lint --phase review-finalize --agent` (re-run after revisions), E/V 1:1 bijection (`E-01`..`E-03` <-> `V-01`..`V-03`), `scope_paths` (3 paths), `item_dependencies: none`, execution contract in `## Approval and execution gate`, and runtime-demonstration reachability.
- Found unconditional `aw ipd finalize` instruction in `## Approval and execution gate` item 5 (`PR-001`) and fixed it in place to assign conditional runner/executor ownership without raw `git mv`.
- Found under-specified `--diff` test setup in `## Proposed changes (ordered, validatable)` item 2 (`PR-002`) and clarified `--no-color`, legacy target seeding, and scoping `+`-line checks to `Diff: .agents/workflows/index.md`.
- Confirmed zero hardcoded live-artifact counts in acceptance criteria, zero unsatisfiable exit-0 demands, zero unreachable runtime-demonstration demands, and zero disguised prose preconditions (`IPD-Q502`).

### Step R3

- Checked: full security and privacy rubric across `agent_workflows/engine.py` (`_member_source_bytes`, `_stamp_index_version`, `install_all`, `show_install_diffs`, `_install_into_repo_impl`, `run`).
- Identity/authorization unchanged: installer operates only on caller-selected repository targets with existing repo-root containment and ownership-manifest drift checks intact.
- Trust boundaries and safe file handling: proposed `_rewrite_index_paths` performs a pure in-memory literal string replacement on bytes already read from validated `source_path`, guards non-UTF-8 bytes with `UnicodeDecodeError`, introduces no regex backtracking, shell execution, or path traversal, and keeps `--diff` strictly read-only.
- Privacy and error minimization: no secrets, sensitive data collection, new logging, or outbound calls introduced.

### Step R4

- Checked: correctness and data integrity (A), architecture and operability (C), anti-regression and domain invariants (D), testing and verification (E), KISS/principles/UX (F), right-sizing and conceptual density, and spec/documentation sync.
- Correctness and architecture: single derived-byte chokepoint (`agent_workflows/engine.py::_member_source_bytes`) serves both `install_all` (apply) and `show_install_diffs` (preview); `_stamp_index_version` and `_rewrite_index_paths` touch disjoint substrings, preserve line endings and re-install idempotency, and leave canonical `aw`-layout output unchanged.
- Anti-regression and testing: every affected invariant (legacy path rewriting, resolved version stamping, `parse_manifest` lockstep, `--diff` preview parity, re-install idempotency, non-UTF-8 safety, canonical `aw`-layout preservation, and offline walk-test enforcement for both layouts) maps to observable behavioral tests with no code-pinning assertions.
- Right-sizing: 3 single-concern `E-*` items across 3 cohesive files (`agent_workflows/engine.py`, `tests/test_installer.py`, `tests/test_walktest_offline.py`); each item is executable in one focused pass without splitting.
- Spec and documentation sync: truthfully marked `N/A`; aligning legacy `index.md` paths matches the existing legacy-layout contract (`WORKFLOWS_DIR` and `run_offline_checks`).

### Step S5

- Checked: `## Open questions`, `## Deferred / out of scope (with reason)`, `## Approval and execution gate`, and findings `PR-001`..`PR-003`.
- All three findings carry `Overall: Low` remediation risk and were fixed in place. Zero open questions, zero disguised prose preconditions (`IPD-Q502`), zero reviewer-resolved open questions, and both deferred items carry valid `Carrier-Declined` rationales.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | MEDIUM | IN-SCOPE | R2 Executability / S7 Execution contract | `.aw/records/plans/pending/20261224-legacyindex-01-16fiz-ven11-rewrite-workflow-path-prefixes-in-legacy-layout-index-md-ins.ipd.md:156` (`## Approval and execution gate` item 5) | Item 5 unconditionally instructs the executor to run `aw ipd finalize 16fiz-ven11 ... --apply` instead of distinguishing conditional runner/executor ownership (`r2-executability.md` and `s7-finalize.md` require flagging unconditional `aw ipd finalize` instructions). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Rewrote `## Approval and execution gate` item 5 in place to state the unconditional finalize obligation (never raw `git mv`) with conditional ownership: managed runners own `aw ipd finalize`, while standalone hand executors run it after `pre-transition` lint conforms. |
| PR-002 | LOW | IN-SCOPE | R2 Executability / R4 Testing | `.aw/records/plans/pending/20261224-legacyindex-01-16fiz-ven11-rewrite-workflow-path-prefixes-in-legacy-layout-index-md-ins.ipd.md:88` (`## Proposed changes (ordered, validatable)` item 2) and `agent_workflows/engine.py:5024` (`agent_workflows/engine.py::show_install_diffs`) | The `--diff` preview test bullet omits `--no-color`, does not state that the legacy target must be seeded with `.agents/workflows/` and no `.aw/system/` so `resolve_target_layout` selects `"legacy"`, and does not explicitly scope the `+`-line check to the `Diff: .agents/workflows/index.md` section (generated shims, skills, and workflow bodies still mention `.aw/system/workflows/`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Clarified `## Proposed changes (ordered, validatable)` item 2 to seed `.agents/workflows/` without `.aw/system/`, pass `--diff --no-color`, and scope the `+`-line assertion to the `Diff: .agents/workflows/index.md` section. |
| PR-003 | LOW | IN-SCOPE | Check P Proofread | `.aw/records/plans/pending/20261224-legacyindex-01-16fiz-ven11-rewrite-workflow-path-prefixes-in-legacy-layout-index-md-ins.ipd.md:10` (`## Goal`) and `:32` (`E-03`) | `## Goal` omitted the graduated backlog item `74rox-hiv77` that this plan implements, while `E-03`, `F-03`, and `## Deferred / out of scope` cited bare `74rox-hiv77` without explaining the artifact on first mention (`technical-writing.md` requirement 1 and reference-consistency rules). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added a plain-language first-mention link to graduated backlog item `74rox-hiv77` in `## Goal` and labeled `backlog item 74rox-hiv77` in `E-03` and `## Deferred / out of scope (with reason)`. |
