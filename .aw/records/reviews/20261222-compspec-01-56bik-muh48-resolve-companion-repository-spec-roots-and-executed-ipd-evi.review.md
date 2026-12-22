---
subject: 56bik-muh48
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/56bik-muh48.jsonl; use `aw show 56bik-muh48`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 56bik-muh48

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `E-01` step 3 and `V-01` | Used `PurePosixPath(norm).parts` without importing `PurePosixPath` in `agent_workflows/specs.py`, and passed raw `evidence` instead of `norm` to `check_engine.resolve_evidence_artifact` and `check_engine._resolve_evidence_candidate` | Added explicit `from pathlib import Path, PurePosixPath` note and passed `norm` to both `check_engine` calls | Prevents `NameError` and keeps the validated and resolved evidence strings identical across in-repo, companion, and home backends (`PR-001`) |
| `E-03` step 4 | Required tests under 2.0s without noting in-process `cli.main` invocation or `AGENTS.md` "CORE-TIER MARKER AUTHORING" for git-fixture tests | Specified invoking `aw specs set` via `agent_workflows.cli.main` (matching `tests/test_specs_evidence_gate_parity.py`) and omitting blanket module-level `pytestmark = pytest.mark.core` on git-fixture tests | Keeps multi-case negative tests fast (<2.0s) and protects the 30.00s core-tier wall-time budget (`PR-002`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguity remains. | None | None | strong |

### Step T

1. No. This bug fix aligns companion-records spec root and evidence resolution with the existing `--evidence` and companion-records contracts without changing CLI flags, record schemas, output formats, or configuration keys; new `repo_root` parameters on internal `specs` helpers are optional keyword-only defaults.
2. No. Declared `scope_paths` (`agent_workflows/specs.py`, `agent_workflows/status_set.py`, `agent_workflows/autoclose.py`, `tests/test_companion_spec_evidence.py`, `tests/test_autoclose_runner.py`) do not touch `quickpipe.excluded_paths` modules.
3. No. Five execution items across three task groups touching three tightly coupled production modules and two test files.
4. Yes. `.aw/records/meta/56bik-muh48.jsonl` declares all five `scope_paths` and `item_dependencies: "none"`.
5. Yes. A bug in `specs._evidence_resolvable` or `_spec_repo_root` could weaken the fail-closed `--evidence` gate (allowing traversal, symlink escape, or non-executed plans) or break `aw specs set implemented` and `process_autoclose` across in-repo, companion, home, or legacy layouts.
- Selected tier: `standard` (question 5 is "yes" because `_evidence_resolvable` is a fail-closed lifecycle transition gate with path-containment security checks; full `R1`, `R2`, `R3`, and `R4` checks applied).

AW-TIER: standard

### Step R1

- Checked: `aw check citations --agent` (clean, 0 findings), backlog `.aw/records/backlog/graduated/20261221-compspec-01-24xig-mij58-companion-spec-evidence-resolve.backlog.md`, `agent_workflows/specs.py` (imports line 22, `_repo_root_of` line 176, `run_set` line 1245, `_spec_repo_root` line 1905, `_review_attestation_refusal` line 1926, `_evidence_resolvable` line 1966, `_deferred_ids_refusal` line 1992), `agent_workflows/status_set.py` (`validate_transition_allowed` lines 1630-1795, `_offer_self_commit` lines 3841-3970), `agent_workflows/autoclose.py` (`_override_evidence_resolvable` line 880, `evaluate_spec_autoclose` lines 1360-1415), `agent_workflows/check_engine.py` (`_resolve_evidence_candidate` line 7495, `resolve_evidence_artifact` line 7563), `tests/test_autoclose_runner.py` (helpers `_make_plan`, `_make_spec`, `_make_backlog`, `_provision_companion_repos`, and `test_process_autoclose_companion_records_commits_only_touched_paths_in_companion_repo` line 1578), `tests/test_specs_evidence_gate_parity.py`, `tests/test_specs_set_gate_parity.py`, `tests/test_specs_verbs.py`, and `tests/test_companion_record_owner_root.py`.
- Verified `specs.run_set` delegates both positional and `--status` spellings to `status_set.run_set_command(..., repo_root=repo_root)`, `aw specs set` accepts `--dir`, `--status`, `--evidence`, and `--yes`, human-mode `--yes` commits only touched paths in the companion git root via `status_set._offer_self_commit`, `specs._deferred_ids_refusal` operates solely on spec text (needing no `repo_root`), all 5 existing targeted test files collect cleanly (72 tests), and `tests/test_autoclose_runner.py` currently has 0 `pinscan` candidates. Caught `PurePosixPath` missing from `agent_workflows/specs.py:22` (`PR-001`).

### Step R2

- Checked: `E-01`..`E-05` to `V-01`..`V-05` 1:1 bijection, `scope_paths` (5 files), `blocks_release: next` (matching bug backlog `24xig-mij58`), `item_dependencies: none` in `.aw/records/meta/56bik-muh48.jsonl`, `aw ipd lint --phase author --agent` (clean, exit 0), `IPD-Q502` (no disguised prose preconditions), live-artifact re-derivation convention, runtime-demonstration reachability, and execution contract in `## Approval and execution gate` (all five required elements present and conformant).
- All `V-*` evidence demands map directly to executable commands and diffs. Fixed `E-01` step 3 (`PurePosixPath` import and passing `norm` consistently) and aligned `V-01`.

### Step R3

- Checked: full security and privacy rubric with focus on path containment, symlink escape, and fail-closed evidence validation.
- Traced every negative class through `E-01` step 3 and `check_engine._resolve_evidence_candidate`: `A.is_safe_descriptive`, leading `/`, Windows drive prefix `X:`, `".." in PurePosixPath(norm).parts`, `check_engine.resolve_evidence_artifact`, `check_engine._resolve_evidence_candidate` (which resolves symlinks via `.resolve()` and enforces `candidate.relative_to(records_root)` / `candidate.relative_to(repo_resolved)`), `candidate.is_file()`, and exact tuple prefix matching (`(".aw", "records", "plans", "executed")` with `len >= 5` or `(".agents", "plans", "executed")` with `len >= 4`). Confirmed symlinks inside `<companion>/records/plans/executed/` pointing to `plans/pending/` or outside `<companion>/records/`, prefix-spoofed `executed-fake/`, directories, and physical absolute paths all return `False`. Passing `norm` instead of raw `evidence` closes the whitespace/backslash mismatch between validation and in-repo path resolution (`PR-001`).

### Step R4

- Checked: correctness and data integrity (backward-compatible optional keyword-only `repo_root` preserves every existing direct caller in tests and code; companion-only commit isolation preserves target `HEAD` and untracked peer files), architecture and KISS (reuses canonical `project_context.record_owner_root`, `check_engine.resolve_evidence_artifact`, `check_engine._resolve_evidence_candidate`, `status_set._offer_self_commit`, and `runner_shared.process_autoclose` with zero duplicated resolution paths), anti-regression and domain invariants (preserves `test_custom_companion_dir_from_target_cwd`, legacy `.agents/plans/executed/` compatibility, and all existing spec gate parity tests), right-sizing (5 focused E-items across 5 files), Mermaid `flowchart TD` alignment with normative text (`technical-writing.md` requirement 12), and `## Spec / documentation sync` truthfulness (`N/A` verified: bug fix restoring existing companion-records contract). Added in-process `cli.main` and `AGENTS.md` "CORE-TIER MARKER AUTHORING" guidance to `E-03` step 4 (`PR-002`).

### Step S5

- Checked: `## Open questions` (`- None.`), `## Deferred / out of scope (with reason)` (single item with explicit `Carrier-Declined` rationale citing `tests/test_companion_record_owner_root.py::test_custom_companion_dir_from_target_cwd`), `IPD-Q502`, and Round 1 findings (`PR-001`, `PR-002`).
- Both findings had `Overall: Low` remediation risk and were fixed in place. Zero findings remain `OPEN` or `DEFERRED`, zero open questions were resolved or added by this review round (so `### Decisions` is omitted), and zero human decisions are required (`questions: []` in the outcome JSON).

### Step S6

- Checked: Pass 1 added or removed zero `E-*` or `V-*` items, changed zero `scope_paths` or `item_dependencies`, swept every touched section (`E-01`, `E-03`, `V-01`) against `## Proposed changes` and the Mermaid diagram, and introduced no new ambiguities or findings. No Pass 2 is needed.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | MEDIUM | IN-SCOPE | Missing `PurePosixPath` import and `evidence` vs. `norm` mismatch in `E-01` (R1/R3/R4) | `agent_workflows/specs.py:22` (`from pathlib import Path`), `agent_workflows/check_engine.py::_resolve_evidence_candidate:7548`, `.aw/records/plans/pending/20261222-compspec-01-56bik-muh48-resolve-companion-repository-spec-roots-and-executed-ipd-evi.ipd.md#Detailed Implementation Checklist (TODO)` (`E-01` step 3) | `E-01` step 3 used `PurePosixPath(norm).parts` without adding `PurePosixPath` to `agent_workflows/specs.py`'s `pathlib` import, and passed raw `evidence` instead of the stripped, slash-normalized `norm` to `check_engine.resolve_evidence_artifact` and `check_engine._resolve_evidence_candidate`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01` step 3 and `V-01` to add `PurePosixPath` to `from pathlib import Path, PurePosixPath` in `agent_workflows/specs.py` and pass `norm` to both `check_engine` calls (recommendation strength: `strong`). |
| PR-002 | LOW | IN-SCOPE | Missing in-process CLI and core-tier marker guidance in `E-03` (R4) | `AGENTS.md` "CORE-TIER MARKER AUTHORING" (line 312), `tests/test_specs_evidence_gate_parity.py`, `.aw/records/plans/pending/20261222-compspec-01-56bik-muh48-resolve-companion-repository-spec-roots-and-executed-ipd-evi.ipd.md#Detailed Implementation Checklist (TODO)` (`E-03` step 4) | `E-03` required every new test in `tests/test_companion_spec_evidence.py` to stay under 2.0s without specifying in-process `agent_workflows.cli.main` invocation or noting `AGENTS.md` "CORE-TIER MARKER AUTHORING" (no blanket module-level `pytestmark = pytest.mark.core` on git-fixture tests). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added in-process `agent_workflows.cli.main` invocation and `AGENTS.md` "CORE-TIER MARKER AUTHORING" guidance to `E-03` step 4 (recommendation strength: `strong`). |
