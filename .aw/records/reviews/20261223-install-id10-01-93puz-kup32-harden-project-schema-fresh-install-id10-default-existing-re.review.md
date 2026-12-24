---
subject: 93puz-kup32
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/93puz-kup32.jsonl; use `aw show 93puz-kup32`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 93puz-kup32

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `Goal` item 3, `E-03`, `E-05`, `Project conventions`, `Findings` `F-03`, `Proposed changes` item 3, `V-03` | Named `aw install --diff` as the CLI flag backed by `plan_project_json_update` | Named `agent_workflows/engine.py::plan_project_json_update` and `agent_workflows/engine.py::run` (`--diff`), noting backlog `81cav-zok56` used `aw install --diff` informally | `aw install` has no `--diff` flag; prevents executor failure (`PR-001`) |
| `Goal` item 4, `E-04`, `E-05`, `Project conventions`, `Findings` `F-04`, `Proposed changes` item 4, `V-04` | Cited `agent_workflows/placement_switch.py::execute_placement_switch` as the function rebuilding `ProjectPolicySchema` | Cited `agent_workflows/placement_switch.py::_run_transaction` (shared by `execute_placement_switch` and `resume_placement_switch`) | Points executor to the exact rewrite site and covers resumed switches (`PR-002`) |
| `Approval and execution gate` item 5 | Unconditionally instructed the executor to run `aw ipd finalize` | Stated unconditional finalize obligation with conditional runner vs. standalone executor ownership | Aligns with `steps/r2-executability.md` and `steps/s7-finalize.md` (`PR-003`) |
| `E-02`, `E-05`, `Project conventions`, `Findings` `F-02`, `Proposed changes` item 2, `V-02` | Referenced top-level `config.ARTIFACT_ID_ISSUANCE_MODE_INSTALL_DEFAULT` and `proj_json.exists()`, omitting `replace_config=True` and empty `{}` cases | Used `proj_json.is_file()`, noted local lazy `_config` import in `persist_project_policy`, and specified `replace_config=True`, empty `{}`, and malformed existing `artifact_ids` handling | Prevents circular import and makes preservation edge cases explicit (`PR-004`) |
| `E-01`, `E-02`, `E-03`, `E-05`, `V-01`, `V-03`, `V-04` | Contained multi-clause run-on sentences (up to 185 words in `E-05`) and abbreviated module references (`artifact_core.is_valid_id10`, `engine.install_into_repo`) | Split run-on sentences into short, complete sentences and upgraded references to full durable `path::Symbol` anchors | Conforms to Technical Writing Standard Requirement 2 and Check P Section 11.1 (`PR-005`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step T

- Checked: `aw show 93puz-kup32`, `.aw/records/meta/93puz-kup32.jsonl`, `.aw/records/plans/pending/20261223-install-id10-01-93puz-kup32-harden-project-schema-fresh-install-id10-default-existing-re.ipd.md` (5 `E-*` items, 2 task groups, 6 `scope_paths`, `blocks_release: next`, `work_kind: bug`, `from_backlog: 81cav-zok56`, `set: install-id10`, `order: 1`, `item_dependencies: none`, no `.spec.md` edits).

1. Yes: promotes `artifact_ids` to a first-class field on `agent_workflows/project_schema.py::ProjectPolicySchema` (`.aw/config/project.json` schema) and changes fresh-install default behavior across install presets relied on by sibling child plan `18roc-cif11`.
2. No: touches `project_schema.py`, `install_wizard.py`, `engine.py`, `placement_switch.py`, and two test files; none guard private-data sanitization, commits, worktree isolation, merges to main, or sandboxing (`quickpipe.excluded_paths`).
3. No: five cohesive `E-*` items across two task groups and six files addressing one unified concern.
4. Yes: all six modified files are explicitly declared in `scope_paths`.
5. Yes: an error in `project.json` stamping or placement-switch rewriting could silently flip existing `id6` repositories to `id10` or strip `metadata_schema` and `artifact_ids` during preset relocation.

AW-TIER: standard

### Step R1

- Checked: `aw check citations .aw/records/plans/pending/20261223-install-id10-01-93puz-kup32-harden-project-schema-fresh-install-id10-default-existing-re.ipd.md` (0 unresolved across 70 checked), commit `e0b00564a`, backlog `81cav-zok56`, orchestrator `52juy-foz63`, sibling `18roc-cif11`, `agent_workflows/project_schema.py`, `agent_workflows/install_wizard.py`, `agent_workflows/engine.py`, `agent_workflows/placement_switch.py`, `agent_workflows/config.py`, `agent_workflows/cli.py`, `agent_workflows/storage.py`, `agent_workflows/project_context.py`, `agent_workflows/migrations/chain.py`, `tools/migrations/artifact_ids.py`, `tests/test_install_id10_default.py`, `tests/test_reinstall_preserves_config.py`, and `tests/test_installer_scaffold_preview_parity.py`. Verified two factual reference defects (`PR-001`, `PR-002`) and fixed both in place.

### Step R2

- Checked: `E-*`/`V-*` 1:1 bijection (`E-01`..`E-05` <-> `V-01`..`V-05`), `scope_paths` (all 6 files covered; no undeclared files needed), `item_dependencies` (`none`; sibling `18roc-cif11` depends on `executed:93puz-kup32`), runtime-demonstration reachability (all `V-*` items are test/command evidence reachable via `E-01`..`E-05`), disguised human preconditions (`IPD-Q502`: none), and Execution contract item 5 (fixed unconditional `aw ipd finalize` wording via `PR-003`). Confirmed `storage.attach_companion` writes `local.json` and companion storage without creating target `project.json`, so `proj_existed = proj_json.is_file()` in `persist_project_policy` evaluates to `False` on fresh `public-target-private-companion` installs.

### Step R3

- Checked: Full security and privacy rubric against `project_schema.py`, `install_wizard.py`, `engine.py`, and `placement_switch.py`. Confirmed `artifact_ids` is a non-secret portable policy key, malformed non-dict `artifact_ids` values fail safely to `None` / `"id6"` without crashing, `metadata_schema` fallback validation rejects `bool`, non-`int`, and `< 1`, writes remain atomic (`os.replace`), `plan_project_json_update` enforces `_is_safe_subpath`, and `ARTIFACT_ID_ISSUANCE_MODE_DEFAULT` remains fail-safe `"id6"`. No security or privacy defects found.

### Step R4

- Checked: Correctness and data integrity, architecture and operability (confirmed via repo-wide grep that `agent_workflows/install_wizard.py::persist_project_policy` and `agent_workflows/placement_switch.py::_run_transaction` are the only two external `ProjectPolicySchema(...)` reconstruction sites), anti-regression and invariants (`test_installer_scaffold_preview_parity.py`, `test_reinstall_preserves_config.py`, and `pause_issuance` preflight checks), testing and verification, KISS and right-sizing (5 single-concern E-items across 6 files; no split needed), and `Spec / documentation sync` (accurately delegated to sibling `18roc-cif11` via `- Carrier: 18roc-cif11`). Raised and fixed `PR-004` for lazy `_config` import, `proj_json.is_file()`, and `replace_config=True` / empty `{}` preservation edge cases.

### Step S5

- Checked: No pre-existing open questions, no disguised prose preconditions (`IPD-Q502`), all five findings (`PR-001`..`PR-005`) resolved and fixed in place (zero `OPEN` or `DEFERRED` findings), zero questions resolved on reviewer authority (so `### Decisions` is omitted), and both deferred items carry valid carriers (`- Carrier: 18roc-cif11` and `- Carrier-Declined:` citing backlog `81cav-zok56` Requirement 3).

### Step S6

- Checked: Revisions did not add or remove any `E-*` or `V-*` item, did not change `scope_paths` or `item_dependencies`, and introduced no new questions or structural ambiguities. Re-ran `aw ipd lint --phase review-finalize --agent` and `aw check citations` after revisions.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | R1 References / R2 Executability | `agent_workflows/cli.py:14950` (`_build_parser` install subparser); `agent_workflows/cli.py:1650` (`--diff` refusal); `agent_workflows/engine.py:858` (`parse_args` `--diff`); `agent_workflows/engine.py:4943` (`plan_project_json_update`); `tests/test_installer_scaffold_preview_parity.py:29` (`_run_diff`) | `E-03`, `E-05`, `Proposed changes`, and `V-03` named `aw install --diff` as the CLI command backed by `plan_project_json_update` and instructed testing `aw install --diff` byte parity. `aw install` accepts `--dry-run`, not `--diff`; `--diff` belongs to `agent_workflows/engine.py::run` (`python3 -m agent_workflows.engine --repo <repo> --diff`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `Goal`, `E-03`, `E-05`, `Project conventions`, `Findings` `F-03`, `Proposed changes` item 3, and `V-03` to cite `agent_workflows/engine.py::plan_project_json_update` and `agent_workflows/engine.py::run` (`--diff`), noting that backlog `81cav-zok56` used `aw install --diff` informally. Recommendation strength: `very strong`. |
| PR-002 | MEDIUM | IN-SCOPE | R1 References / R2 Executability | `agent_workflows/placement_switch.py:2136` (`_run_transaction`); `agent_workflows/placement_switch.py:2419-2485` (`parse_portable_policy` and `ProjectPolicySchema(...)`); `agent_workflows/placement_switch.py:3432` (`execute_placement_switch`); `agent_workflows/placement_switch.py:3678` (`resume_placement_switch`) | `Goal` item 4, `E-04`, `F-04`, `Proposed changes` item 4, and `V-04` stated that `execute_placement_switch` parses and rebuilds `ProjectPolicySchema`. The rewrite actually lives in `agent_workflows/placement_switch.py::_run_transaction`, which serves both `execute_placement_switch` and `resume_placement_switch`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `Goal` item 4, `E-04`, `E-05`, `Project conventions`, `Findings` `F-04`, `Proposed changes` item 4, and `V-04` to cite `agent_workflows/placement_switch.py::_run_transaction` invoked by `execute_placement_switch` and `resume_placement_switch`. Recommendation strength: `very strong`. |
| PR-003 | HIGH | UNDER-SCOPE | R2 Executability / S7 Execution Contract | `.aw/system/workflows/plan-review/steps/r2-executability.md:57-58`; `.aw/system/workflows/plan-review/steps/s7-finalize.md:33-38`; `.aw/records/plans/pending/20261223-install-id10-01-93puz-kup32-harden-project-schema-fresh-install-id10-default-existing-re.ipd.md:162` | Execution contract item 5 unconditionally instructed the executor to run `aw ipd finalize`, violating the required unconditional-obligation / conditional runner-vs-executor ownership wording (`AW_EXECUTION_ROLE=worker` or `--no-self-finalize` vs. standalone sessions). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Revised `Approval and execution gate` Execution contract item 5 to state the unconditional finalization obligation with conditional runner vs. standalone executor ownership, keeping the prohibition on hand-running `git mv` to `executed/`. Recommendation strength: `very strong`. |
| PR-004 | MEDIUM | UNDER-SCOPE | R4 Correctness / Anti-regression | `agent_workflows/install_wizard.py:1449-1536` (`persist_project_policy`); `agent_workflows/install_wizard.py:1599` (lazy `_config` import); `tests/test_reinstall_preserves_config.py:157-196` (`test_resets_config_when_replace_config_true`) | `E-02` referred to `config.ARTIFACT_ID_ISSUANCE_MODE_INSTALL_DEFAULT` as a top-level import (whereas `install_wizard.py` lazily imports `config as _config` inside `persist_project_policy`), used `proj_json.exists()` instead of `is_file()`, and left `replace_config=True` on an existing file and empty `"artifact_ids": {}` implicit. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02`, `E-05`, `Project conventions`, `Findings` `F-02`, `Proposed changes` item 2, and `V-02` to use `proj_json.is_file()`, move the lazy `_config` import above `ProjectPolicySchema(...)`, preserve empty `{}` and malformed values safely, and keep `artifact_ids=None` when `replace_config=True` on an existing file. Recommendation strength: `strong`. |
| PR-005 | LOW | IN-SCOPE | Check P Proofreading | `.aw/records/plans/pending/20261223-install-id10-01-93puz-kup32-harden-project-schema-fresh-install-id10-default-existing-re.ipd.md` (`E-01`, `E-02`, `E-03`, `E-05`, `V-01`, `V-03`, `V-04`) | Multi-clause run-on sentences (including a 185-word single sentence in `E-05`) and abbreviated module references (`artifact_core.is_valid_id10`, `engine.install_into_repo`) reduced scannability and citation durability. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Split run-on sentences into short, complete sentences and upgraded references to full durable `path::Symbol` anchors while preserving all structural elements and requirements. Recommendation strength: `strong`. |
