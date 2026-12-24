---
subject: 18roc-cif11
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/18roc-cif11.jsonl; use `aw show 18roc-cif11`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 18roc-cif11

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `E-01`, `E-05`, `Project conventions`, `Findings` `F-01`, `Proposed changes` item 1, `V-01`, `V-05` | Expected `env` `Evidence` advisory fields on bare `aw doctor --agent` without `--verbose` | Distinguished compact `--agent` (`outcome: "clean"`, `exit: 0`, `findings: 0`) from `--agent --verbose` and `--json` (carrying full `env` `Evidence` fields) | Compact `--agent` collapses dict-valued `Evidence` entries to bare keys via `agent_workflows/agent_schema.py::sanitize_evidence_item` (`PR-001`) |
| `Approval and execution gate` item 5 | Unconditionally instructed the executor to run `aw ipd finalize` | Stated unconditional finalization obligation after carrier discharge with conditional runner vs. standalone executor ownership | Aligns with `steps/r2-executability.md` and `steps/s7-finalize.md` (`PR-002`) |
| `E-01`, `E-02`, `E-05`, `Proposed changes` items 1-2, `V-01`, `V-02`, `V-05` | Omitted malformed `artifact_ids` test case, omitted `try/except Exception:` isolation and path-safety/dash constraints in `doctor.py`, and hedged `setup-repo.md` placement | Added malformed `artifact_ids` test case, required isolated `try/except`, `"unapplicable"` suppression, no absolute paths or em/en dashes in `doctor.py`, and specified concrete placement under `### 1b. Plan / IPD lifecycle` with explicit non-failing/no-auto-edit guidance in `setup-repo.md` | Closes untested branch, prevents home-path leaks and probe crashes, and removes placement ambiguity (`PR-003`) |
| `E-04`, `Findings` `F-04`, `Proposed changes` item 4, `Spec / documentation sync`, `V-04` | Listed only `Non-goals`, `R6.2`, `D-6`, `Open questions`, and `AC-6` on spec `76yeh-wib20` and omitted `docs/migrate.md` disposition | Added `R1` summary table and `R6` flowchart alignment on `76yeh-wib20` and explained why `docs/migrate.md` needs no edit | Keeps spec `76yeh-wib20` internally consistent (text and diagram) and substantiates documentation sync (`PR-004`) |
| `E-01`, `E-03`, `E-04`, `E-05`, `V-01`, `V-03`, `V-05` | Contained long multi-clause sentences and abbreviated code references (`engine.install_into_repo`, `run_doctor(repo)`) | Split run-on sentences into short, complete sentences and upgraded references to full durable `path::Symbol` citations | Conforms to Technical Writing Standard Requirement 2 and Check P Section 11.1 (`PR-005`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step T

- Checked: `aw show 18roc-cif11`, `.aw/records/meta/18roc-cif11.jsonl`, `.aw/records/plans/pending/20261223-install-id10-02-18roc-cif11-add-aw-doctor-id6-default-advisory-update-setup-repo-and-gui.ipd.md` (5 `E-*` items, 2 task groups, 6 `scope_paths`, `blocks_release: next`, `work_kind: bug`, `from_backlog: 81cav-zok56`, `set: install-id10`, `order: 2`, `item_dependencies: executed:93puz-kup32`, includes `.spec.md` amendment of `76yeh-wib20`).

1. Yes: amends implemented specification `76yeh-wib20`, adds three structured fields to `agent_workflows/doctor.py::EnvironmentProbeResult` and `inspect_repo`'s `env` `Evidence` payload, and updates `.aw/QUICKSTART.md` / `agent_workflows/engine.py::_QUICKSTART_TEMPLATE` and `.aw/system/workflows/setup-repo/setup-repo.md`.
2. No: touches `doctor.py`, `engine.py`, `.aw/QUICKSTART.md`, `setup-repo.md`, spec `76yeh-wib20`, and `tests/test_doctor_artifact_ids.py`; none are in `quickpipe.excluded_paths` or guard private-data sanitization, commits, worktree isolation, merges to main, or sandboxing.
3. No: five cohesive `E-*` items across two task groups and six declared files covering Requirements 5 and 6 of backlog item `81cav-zok56`.
4. Yes: all six modified files (including the status-agnostic glob for spec `76yeh-wib20`) are explicitly declared in `scope_paths`.
5. Yes: emitting an `artifact_ids` drift item into `all_drift` would break `aw doctor` exit code `0` / CI and existing `test_doctor.py` assertions, and amending implemented spec `76yeh-wib20` modifies a governing contract.

AW-TIER: standard

### Step R1

- Checked: `aw check citations .aw/records/plans/pending/20261223-install-id10-02-18roc-cif11-add-aw-doctor-id6-default-advisory-update-setup-repo-and-gui.ipd.md` (0 unresolved across 73 checked), backlog `81cav-zok56`, sibling `93puz-kup32`, orchestrator `52juy-foz63`, spec `76yeh-wib20`, `agent_workflows/doctor.py`, `agent_workflows/result_types.py`, `agent_workflows/agent_schema.py`, `agent_workflows/renderers.py`, `agent_workflows/engine.py`, `.aw/QUICKSTART.md`, `.aw/system/workflows/setup-repo/setup-repo.md`, `docs/migrate.md`, `tests/test_doctor.py`, and `tests/test_doctor_diagnostic_severity.py`. Identified `--agent` vs. `--agent --verbose` evidence serialization mismatch (`PR-001`) and `76yeh-wib20` `R1` table / `R6` flowchart alignment (`PR-004`).

### Step R2

- Checked: `E-*`/`V-*` 1:1 bijection (`E-01`..`E-05` <-> `V-01`..`V-05`), `scope_paths` (all 6 files declared including `.spec.md`), `item_dependencies` (`executed:93puz-kup32` serializes edits to shared `agent_workflows/engine.py`), runtime-demonstration reachability (all `V-*` items demand test/diff/command outputs reachable via `E-01`..`E-05`), disguised human preconditions (`IPD-Q502`: none), and Execution contract item 5 (fixed unconditional `aw ipd finalize` wording via `PR-002`).

### Step R3

- Checked: Full security and privacy rubric against `doctor.py`, `engine.py`, `.aw/QUICKSTART.md`, `setup-repo.md`, and spec `76yeh-wib20`. `aw doctor` remains strictly read-only, writes no files, introduces no shell calls or network calls, and enforces no-absolute-path wording in `artifact_id_advisory` so home-backed config paths never leak into human or `--agent --verbose` / `--json` outputs.

### Step R4

- Checked: Correctness and error handling (`try/except Exception:` isolation around `project.json` probe in `probe_environment`), anti-regression (`tests/test_doctor.py::DoctorTests` `test_untracked_dir_excluded_by_default` stays green because `all_drift` is unchanged; `agent_workflows/engine.py::ensure_quickstarts` writes `_QUICKSTART_TEMPLATE` on fresh installs), test coverage (added missing malformed `artifact_ids` test case via `PR-003`), KISS and right-sizing (5 focused E-items across 6 files; no split needed), and `Spec / documentation sync` (confirmed `76yeh-wib20`, `setup-repo.md`, `_QUICKSTART_TEMPLATE`, `.aw/QUICKSTART.md` cover all changes and `docs/migrate.md` stays accurate).

### Step S5

- Checked: No pre-existing open questions, no disguised prose preconditions (`IPD-Q502`), all five findings (`PR-001`..`PR-005`) resolved and fixed in place (zero `OPEN` or `DEFERRED` findings), zero questions resolved on reviewer authority (so `### Decisions` is omitted), and both deferred items carry valid carriers (`- Carrier: 93puz-kup32` with discharge note to `- Carrier-Evidence:` once `93puz-kup32` reaches `executed/`, and `- Carrier-Declined:` citing backlog `81cav-zok56` Requirement 5).

### Step S6

- Checked: Revisions did not add or remove any `E-*` or `V-*` item, did not change `scope_paths` or `item_dependencies`, and introduced no new questions or structural ambiguities. Re-ran `aw ipd lint --phase review-finalize --agent` and `aw check citations` after revisions.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | R1 References / R2 Executability | `agent_workflows/result_types.py:472-478` (`CommandResult.to_agent_record`); `agent_workflows/agent_schema.py:191-209` (`sanitize_evidence_item`); `tests/test_doctor_diagnostic_severity.py:124` | `E-01`, `E-05`, `V-01`, and `V-05` expected the structured `env` `Evidence` fields (`artifact_id_issuance_mode`, `artifact_id_issuance_source`, `artifact_id_advisory`) on bare `aw doctor --agent`. Compact `--agent` without `--verbose` collapses dict-valued `Evidence` entries to the bare key `"env"`, so nested fields appear only under `--agent --verbose` and `--json`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01`, `E-05`, `Project conventions`, `Findings` `F-01`, `Proposed changes` item 1, `V-01`, and `V-05` to verify `outcome: "clean"` / `exit: 0` / `findings: 0` on compact `--agent` and inspect the structured `env` `Evidence` payload on `--agent --verbose` and `--json`. Recommendation strength: `very strong`. |
| PR-002 | HIGH | UNDER-SCOPE | R2 Executability / S7 Execution Contract | `.aw/system/workflows/plan-review/steps/r2-executability.md:57-58`; `.aw/system/workflows/plan-review/steps/s7-finalize.md:33-38`; `.aw/records/plans/pending/20261223-install-id10-02-18roc-cif11-add-aw-doctor-id6-default-advisory-update-setup-repo-and-gui.ipd.md:159` | Execution contract item 5 unconditionally instructed the executor to run `aw ipd finalize`, omitting conditional runner vs. standalone executor ownership (`AW_EXECUTION_ROLE=worker` or `--no-self-finalize` vs. standalone sessions). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Revised `Approval and execution gate` Execution contract item 5 to require discharging `- Carrier: 93puz-kup32` to `- Carrier-Evidence:` before finalization and state unconditional finalization obligation with conditional runner vs. standalone executor ownership (forbidding hand-running `git mv` to `executed/`). Recommendation strength: `very strong`. |
| PR-003 | MEDIUM | UNDER-SCOPE | R3 Privacy / R4 Correctness & Testing | `agent_workflows/doctor.py:581-608` (isolated `try/except` probes in `probe_environment`); `agent_workflows/doctor.py:2425-2498` (`render_human_report`); `.aw/records/plans/pending/20261223-install-id10-02-18roc-cif11-add-aw-doctor-id6-default-advisory-update-setup-repo-and-gui.ipd.md` (`E-01`, `E-02`, `E-05`, `Proposed changes` items 1-2) | `E-01` handled a malformed `artifact_ids` branch that `E-05`/`V-01`/`V-05` left untested, omitted `try/except Exception:` isolation and no-absolute-path / no-em-or-en-dash guardrails on `artifact_id_advisory` and `"unapplicable"` rendering suppression, and hedged placement in `setup-repo.md` without stating that omitting `artifact_ids.issuance_mode` is strictly advisory and never auto-edited. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added the malformed `artifact_ids` test case to `E-05`/`V-01`/`V-05`, added isolated `try/except`, `"unapplicable"` suppression, and path-safe / dash-free constraints to `E-01`, and pinned concrete placement under `### 1b. Plan / IPD lifecycle` with non-failing / no-auto-edit rules in `E-02`. Recommendation strength: `strong`. |
| PR-004 | MEDIUM | IN-SCOPE | R4 Spec & Doc Sync | `.aw/records/specs/implemented/20261127-humanidset-01-76yeh-wib20-human-scannable-artifact-ids-and-mnemonic-setids.spec.md:54-59` (`R1` table); `lines 118-130` (`R6` flowchart and `R6.2`); `docs/migrate.md:168-183` | `E-04` amended `Non-goals`, `R6.2`, `D-6`, `Open questions`, and `AC-6` on spec `76yeh-wib20` without reconciling the `R1` summary table and `R6` flowchart that also describe `id10` as opt-in only, and `Spec / documentation sync` did not substantiate why `docs/migrate.md` requires no edit. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `R1` summary table and `R6` flowchart alignment to `E-04`, `Findings` `F-04`, `Proposed changes` item 4, and `V-04`, and recorded why `docs/migrate.md` remains accurate unchanged in `Spec / documentation sync`. Recommendation strength: `strong`. |
| PR-005 | LOW | IN-SCOPE | Check P Proofreading | `.aw/records/plans/pending/20261223-install-id10-02-18roc-cif11-add-aw-doctor-id6-default-advisory-update-setup-repo-and-gui.ipd.md` (`E-01`, `E-03`, `E-04`, `E-05`, `V-01`, `V-03`, `V-05`) | Long multi-clause sentences (85-130 words) and abbreviated module references (`engine.install_into_repo`, `run_doctor(repo)`) reduced readability and citation durability. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Split run-on sentences into short, complete sentences and upgraded references to full durable `path::Symbol` citations while preserving all headings, IDs, fields, and requirements. Recommendation strength: `strong`. |
