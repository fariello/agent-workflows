---
subject: 67ras-gic15
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/67ras-gic15.jsonl; use `aw show 67ras-gic15`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 67ras-gic15

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `Goal`, `E-01`, `E-04`, `Step 0`, `F-01`, `V-01` | Validated `AGY_VARIANTS` only in profile parsing, omitted `--variant` on `aw agy profile add` (`p_agyp_add`), and mentioned only `supports_variant=False` in `tests/test_runner_profiles.py` | Required a shared `AGY_VARIANTS` validator called by BOTH `runner_profiles.parse_profile` and `runner_profiles.resolve`, added `--variant` to `p_agyp_add` in `agent_workflows/cli.py`, and updated BOTH the `"store"` and `"resolve"` `agy` `variant` rows in `tests/test_runner_profiles.py` | `resolve` validates explicit `variant` separately from `parse_profile` (pinned for parity in `tests/test_runner_profiles.py:3740-3791`), and `aw agy profile add` lacked `--variant` even though the shared handler reads `args.variant` (`PR-001`) |
| `E-03`, `Step 0`, `F-03`, `Proposed changes`, `V-03` | Placed `host_labels_for_driver_id` in `run_viewer.py`, proposed modifying `audit_row_is_issue`, and omitted `id6: null`, `stage`/`participant`, and `Landed: n/a` handling | Kept `host_labels_for_driver_id` untouched in `runner_shared.py` (handling `driver_id == "synth"` in `run_viewer.load_run_summary`), kept `audit_row_is_issue` unchanged as `return audit.has_discrepancy` while short-circuiting `act == "dispatch"` in `artifact_audit.audit_artifact`, normalized `id6 = str(item.get("id6") or "").strip()`, added `stage`/`participant` on `StepSummary`, and rendered `Landed: n/a` and `ID: step.id6 or "-"` | `host_labels_for_driver_id` lives in `runner_shared.py` (outside `scope_paths`), existing tests pin `audit_row_is_issue == audit.has_discrepancy`, and JSON `"id6": null` causes `item.get("id6", "")` to return `None` (`PR-002`) |
| `E-02`, `Step 0`, `F-02`, `V-02` | Misstated `specs.run_set` vs `status_set.py` `--from-spec` ownership, omitted `--from-spec` on `p_set`, and omitted `--order` bounds and dual write sites in `specs.run_new` | Added `--from-spec` to both `p_specs_set` and `p_set`, aligned `status_set.py`'s pre-write unresolvable-spec refusal onto `_emit_exit2` for `--agent`/`--json`, validated `0 <= order <= 999` in `specs.run_new`, and required passing `order` to BOTH `build_clustered_name` and `spec_fields["order"]` | `specs.run_set` delegates both spellings to `status_set.run_set_command`, `p_set` also lacked `--from-spec`, and updating only one `order=1` site in `specs.run_new` would cause `meta.filename-order-drift` (`PR-003`) |
| `E-04` item 2, `## Required tests / validation`, `V-01`, `V-02`, `V-03` | `## Required tests / validation` omitted `tests/test_artifact_audit.py`, `tests/test_run_viewer.py`, `tests/test_specs_verbs.py`, `tests/test_specs_set_adapter.py`, and `tests/test_specs_from_backlog.py` | Listed exact existing test files across `E-04` item 2, `## Required tests / validation`, `V-02`, and `V-03` and covered both `aw specs set` spellings plus `aw agy profile add --variant` | Ensures targeted verification exercises every touched subsystem (`PR-004`) |
| `Goal`, `E-01`..`E-03`, `## Findings`, Mermaid flowchart, `## Approval and execution gate` | Left `CLI` unexpanded, used informal symbol citations, had a flat Mermaid fan-in, and omitted `--scope-reason`/`--scope-ack` guidance in the Scope fence | Expanded Command-Line Interface (CLI), normalized citations to `path::Symbol`, aligned the Mermaid flowchart with `E-01`..`E-04` (showing `artifact_audit` -> `run_viewer`), and aligned the Scope fence with `aw ipd finalize` `--scope-reason`/`--scope-ack` rules | Satisfies Technical Writing Requirements 1, 4, 6, 12(d)-(e), `p-proofread.md` Section 11.1, and `s7-finalize.md` (`PR-005`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguity remains. | None | None | strong |

### Step T

1. Yes. Changes public runner-profile schema (`agy` `supports_variant=True` and closed `AGY_VARIANTS`), package model vocabulary (`agent_workflows/data/research-models.toml`), public CLI flags (`aw agy profile add --variant`, `aw specs set --from-spec`, `aw set --from-spec`, `aw specs new --order`), and `aw runs` viewer output (`artifact_audit` and `run_viewer`) relied on by downstream Set `awsynth` children `28quq-num96`, `38cay-zon70`, and `99bog-fut54`.
2. No. Does not touch private-data guards, commit helpers, worktree isolation, merge locks, or sandbox profile modules.
3. Moderate / Yes. Four execution items across four task groups and nine declared `scope_paths` spanning four prerequisite areas (runner profiles/vocab, spec flags, run viewer, tests).
4. Yes. All 9 work `scope_paths` are declared in `.aw/records/meta/67ras-gic15.jsonl` and remained unchanged in Round 1.
5. Yes. Modifying `audit_row_is_issue` carelessly breaks published `aw runs --agent`/`--json` audit parity tests; omitting `AGY_VARIANTS` in `resolve` breaks profile store/resolve parity; updating only one `order=1` site in `specs.run_new` causes `meta.filename-order-drift`.
- Selected tier: `complex` (public profile, CLI, and run-viewer contracts shared across Set `awsynth`; full `R1` through `R7` applied).

AW-TIER: complex

### Step R1

- Checked: specification `37jip-mej96` (`.aw/records/specs/implementing/20261024-specflow-30-37jip-mej96-synth-merged.spec.md`, `R-11`, `R-81a`, `R-81b`, `R-91`, `AC-10`, `AC-75`, `AC-100`, `OQ-4`, `OQ-8`), `agent_workflows/runner_profiles.py` (`SCHEMA_VERSION = 3`, `FLAT_MODEL_RE` line 447, `RUNNER_REGISTRY` lines 495-535, `validate_model` lines 920-955, `parse_profile` lines 1030-1065, `resolve` lines 1741-1875), `agent_workflows/data/research-models.toml` (lines 1-66), `agent_workflows/cli.py` (`p_ipd_set` line 3194, `p_set` lines 7296-7325, `p_agyp_add` lines 8490-8545, `p_specs_new` lines 10242-10278, `p_specs_set` lines 10280-10340, shared profile-add handler line 28106), `agent_workflows/specs.py` (`run_set` lines 1245-1305, `run_new` lines 1643-1840), `agent_workflows/status_set.py` (`from_spec` handling lines 2824-2834 and 4848-4859), `agent_workflows/artifact_audit.py` (`ArtifactAudit` and `has_discrepancy` lines 540-605, `audit_artifact` lines 1708-1840), `agent_workflows/run_viewer.py` (`StepSummary` lines 176-230, `audit_step_artifact` lines 671-705, `load_run_summary` lines 1123-1380, `audit_row_is_issue` lines 2209-2250, `render_steps_table` lines 2499-2593, `format_run_human` lines 2851-3060), `agent_workflows/runner_shared.py` (`host_labels_for_driver_id` lines 48163-48198), `tests/test_runner_profiles.py` (`SUPPORT` lines 3740-3810), `tests/test_runner_profiles_verbs.py`, `tests/test_artifact_audit.py`, `tests/test_run_viewer.py`, and `tests/test_specs*.py`.
- Found five actionable defects (`PR-001` through `PR-005`); all fixed in place.

### Step R2

- Checked: E/V bijection (`E-01`..`E-04` <-> `V-01`..`V-04`), `scope_paths` (9 work paths in `.aw/records/meta/67ras-gic15.jsonl`, unchanged), `item_dependencies: executed:58xac-woj13`, post-cutover qualified spec citations (`37jip-mej96 R-11`, `R-81a`, `R-81b`, `R-91`, `AC-10`, `AC-75`, `AC-100`), absence of hardcoded mutable corpus counts or test counts, runtime-demonstration reachability of all `V-*` items (`V-01` via `aw agy profile add --variant`, `runner_profiles.parse_profile`/`resolve`, and `model_vocab.load`, noting dispatch argv verification lives in sibling `99bog-fut54`; `V-02` via `aw specs set`, `aw set`, and `aw specs new`; `V-03` via `runner_shared.load_state`, `artifact_audit.audit_artifact`, and `aw runs`; `V-04` via pytest/mypy/sanitize/git), `## Deferred / out of scope` carrier subfields (`43fuv-pec81`, `99bog-fut54`, `38cay-zon70`), `## Approval and execution gate` execution contract (prerequisite `58xac-woj13`, conditional `AW_EXECUTION_ROLE=worker` vs standalone `aw ipd finalize`, `--scope-reason`/`--scope-ack` without stop-on-scope anti-pattern, `aw commit 67ras-gic15`, never-push), absence of disguised human preconditions (`IPD-Q502`), and deterministic lint checkpoints.
- Lint: `aw ipd lint --phase author --agent` and `aw ipd lint --phase review-finalize --agent` both returned `outcome: clean`, exit 0, 0 errors, 0 warnings, 1 info (`IPD-Z603` advisory for 9 work `scope_paths`).

### Step R3

- Checked (full form):
  - Input validation at trust boundaries: `AGY_VARIANTS` is a closed tuple enforced on both `parse_profile` and `resolve` (`PR-001`); `FLAT_MODEL_RE` preserves the narrow shell-safe character class (`[A-Za-z0-9._+:-]` and `/`, blocking whitespace, quotes, shell metacharacters); `--from-spec` validates against `check_engine.known_spec_ids` before writing; `--order` validates `0 <= order <= 999` before allocating an ID (`PR-003`).
  - Existing containment checks in `specs.run_new` remain intact; no secrets, network calls, or privilege bypasses are introduced; `aw sanitize --agent` remains part of `E-04`/`V-04`.
- No unresolved security or privacy finding remains.

### Step R4

- Checked:
  - Correctness and data integrity: enforced `AGY_VARIANTS` on both `parse_profile` and `resolve` and exposed `--variant` on `aw agy profile add` (`PR-001`); normalized JSON `"id6": null` in `run_viewer.load_run_summary` (`PR-002`); wired `--order` into BOTH `build_clustered_name` and `spec_fields["order"]` in `specs.run_new` (`PR-003`).
  - Architecture and operability: kept `host_labels_for_driver_id` untouched in `runner_shared.py` and handled `driver_id == "synth"` directly in `run_viewer.load_run_summary`; kept `audit_row_is_issue` untouched as `return audit.has_discrepancy` while short-circuiting `act == "dispatch"` cleanly inside `artifact_audit.audit_artifact` (`PR-002`); aligned `status_set.py` unresolvable `--from-spec` refusal onto `_emit_exit2` (`PR-003`).
  - Anti-regression and domain invariants: updated both `"store"` and `"resolve"` `agy` `variant` rows in `tests/test_runner_profiles.py` while preserving `supports_agent=False`, `supports_effort=False`, and `validate_default=True`, and verified `tests/test_artifact_audit.py` and `tests/test_run_viewer.py` parity invariants remain unbroken.
  - Testing and verification: aligned `## Required tests / validation` and `E-04` with exact existing test modules covering all four modified areas (`PR-004`).
  - KISS, right-sizing, and spec/doc sync: four focused E-items across 9 `scope_paths`; `docs/runner-profiles.md` update is tracked by sibling `43fuv-pec81`.

### Step R5

- Checked (eight reviewer personas per `.aw/system/workflows/release-review/00-run-protocol.md#Review mindset: the eight reviewer personas`):
  1. QA / QC: Caught JSON `"id6": null` turning into Python `None` in `run_viewer.load_run_summary` and caught `specs.run_new` hardcoding `order=1` in two separate places (filename and `spec_fields`).
  2. Testing and regression: Protected `test_the_one_definition_delegates_to_the_dataclass` (`audit_row_is_issue == audit.has_discrepancy`), caught both `"store"` and `"resolve"` rows in `tests/test_runner_profiles.py`, and added `test_artifact_audit.py`, `test_run_viewer.py`, `test_specs_verbs.py`, `test_specs_set_adapter.py`, and `test_specs_from_backlog.py` to targeted validation.
  3. UI / UX: Added `--variant` to `aw agy profile add` so operators can create `agy` variant profiles via CLI, added `--from-spec` to `aw set` alongside `aw specs set`, and aligned `--agent`/`--json` exit-2 refusal on unresolvable `--from-spec`.
  4. Architect: Kept `runner_shared.py` clean and untouched (avoiding a fake `HostLabels` entry for `"synth"` that could affect `run_dashboard.py` and `runners_monitor.py`) and kept `audit_row_is_issue` single-sourced to `ArtifactAudit.has_discrepancy`.
  5. Software engineer: Caught dual `parse_profile`/`resolve` validation paths in `runner_profiles.py` and `specs.run_set` delegation to `status_set.run_set_command`.
  6. Power user: Ensured `aw runs` renders synth dispatch rows with `stage`, `participant`, `status`, `ID` (`id6` or `-`), and `Landed: n/a` cleanly in both human and `--agent` output.
  7. Novice: Expanded `CLI` on first use and made exact symbol locations, bounds (`0 <= order <= 999`), and test files explicit.
  8. Stakeholder: Confirmed complete coverage of `37jip-mej96 R-11`, `R-81b`, `R-91` (spec flags), `OQ-8`, `AC-10` (profile/load portion), `AC-75` (spec portion), and `AC-100`.

### Step R6

- Checked: Conceptual density across `E-01`..`E-04` and the 9 declared `scope_paths`. Each E-item addresses one clear, bounded prerequisite (`E-01` runner profiles + starter tokens, `E-02` spec `--from-spec` and `--order`, `E-03` `artifact_audit` + `run_viewer` synth dispatch support, `E-04` tests + verification). Splitting into smaller child plans would add unnecessary Set overhead.
- Split-Recommended: no

### Step R7

- Checked: Set `awsynth` Order 00 orchestrator `46mam-kog69` and sibling plans `58xac-woj13` (Order 01), `32wis-suh39` (Order 03), `28quq-num96` (Order 04), `38cay-zon70` (Order 05), `99bog-fut54` (Order 07), and `43fuv-pec81` (Order 13).
- Interface and file-partition alignment:
  - `item_dependencies: executed:58xac-woj13` serializes `agent_workflows/cli.py` edits after Order 01. Zero file overlap with Order 03 (`32wis-suh39`).
  - Delivers `agy` `supports_variant=True` + `AGY_VARIANTS` for `28quq-num96` and `99bog-fut54`, starter tokens (`opus55high`, `gpt61solmedium`) for `28quq-num96`, `aw specs set --from-spec` and `aw specs new --order` for `18piz-mus56`/`95wan-xax29`, and `aw runs` synth dispatch rendering for `38cay-zon70` (`R-81a`/`R-81b`). `docs/runner-profiles.md` stays cleanly assigned to `43fuv-pec81`.

### Step S5

- Checked: `## Open questions` (`None`), all five findings raised in Round 1 (`PR-001`..`PR-005`), and whether any decision requires human input.
- All five findings have `Overall: Low` remediation risk and were fixed in place directly from approved specification `37jip-mej96` (`R-11`, `R-81a`, `R-81b`, `R-91`, `OQ-8`, `AC-10`, `AC-75`, `AC-100`) and repository code/tests. Zero findings remain `OPEN` or `DEFERRED`, zero `Reversible: no` reviewer decisions exist, and zero human questions are required (`questions: []` in the outcome JSON).

### Step S6

- Checked: Pass 1 added or removed zero `E-*` or `V-*` items, changed zero `scope_paths` or `item_dependencies`, and left zero unresolved ambiguities or new findings; `aw ipd lint --phase review-finalize --agent` returned `outcome: clean`, exit 0, 0 errors, 0 warnings. No Pass 2 is required.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | BLOCKER | UNDER-SCOPE | `E-01` omits `AGY_VARIANTS` validation in `runner_profiles.resolve` and omits `--variant` on `aw agy profile add` (R1/R4) | `agent_workflows/runner_profiles.py:1044-1050` (`parse_profile`), `1860-1865` (`resolve`); `agent_workflows/cli.py:8490-8544` (`p_agyp_add`), `28106`; `tests/test_runner_profiles.py:3740-3791` | `parse_profile` and `resolve` validate `variant` separately (pinned for parity in `tests/test_runner_profiles.py:3740-3791`), so validating `AGY_VARIANTS` only in `parse_profile` lets explicit `resolve(..., runner="agy", variant="bogus")` pass. Also, `p_agyp_add` (`aw agy profile add`) lacks `--variant` even though the shared profile-add handler already reads `args.variant`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01`, `E-04`, and `V-01` to enforce `AGY_VARIANTS` via one shared helper in both `parse_profile` and `resolve`, add `--variant` to `p_agyp_add` in `cli.py`, and update both `"store"` and `"resolve"` `agy` `variant` rows in `tests/test_runner_profiles.py`. |
| PR-002 | BLOCKER | IN-SCOPE | `E-03` misplaces `host_labels_for_driver_id` in `run_viewer.py`, risks breaking `audit_row_is_issue` parity, and omits `id6: null`/`stage`/`participant`/`Landed: n/a` handling (R1/R4) | `agent_workflows/runner_shared.py:48163` (`host_labels_for_driver_id`); `agent_workflows/run_viewer.py:176-230` (`StepSummary`), `1168-1169`, `1256` (`load_run_summary`), `2209-2245` (`audit_row_is_issue`), `2499-2593` (`render_steps_table`); `agent_workflows/artifact_audit.py:579-592` (`has_discrepancy`), `1708-1840` (`audit_artifact`) | `host_labels_for_driver_id` lives in `runner_shared.py` (outside `scope_paths`); `audit_row_is_issue` is pinned equal to `audit.has_discrepancy`; and `load_run_summary` reads `id6 = item.get("id6", "")`, returning `None` when JSON has `"id6": null` (`37jip-mej96 R-81a`). `StepSummary` also lacks `stage`/`participant` and `render_steps_table` lacked `Landed: n/a` for `action == "dispatch"`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Rewrote `E-03`, `## Proposed changes`, and `V-03` to short-circuit `act == "dispatch"` as non-discrepancy in `artifact_audit.audit_artifact`, leave `audit_row_is_issue` and `runner_shared.py` untouched, handle `driver_id == "synth"` and `id6 = str(item.get("id6") or "").strip()` in `run_viewer.load_run_summary`, add `stage`/`participant` to `StepSummary`, and render `Landed: n/a` and `ID: step.id6 or "-"`. |
| PR-003 | HIGH | IN-SCOPE | `E-02` misstates `specs.run_set` vs `status_set.py` `--from-spec` ownership, omits `p_set`, and leaves `--order` bounds and dual `order=1` write sites underspecified (R1/R4) | `agent_workflows/specs.py:1245-1305` (`run_set`), `1765`, `1814` (`run_new`); `agent_workflows/status_set.py:2824-2834`, `4848-4859`; `agent_workflows/cli.py:3194`, `7296-7325` (`p_set`), `10242-10340` (`p_specs_new`, `p_specs_set`) | `specs.run_set` delegates both spellings to `status_set.run_set_command`, which already persists/clears `from_spec` (using `term.status` rather than `_emit_exit2` on pre-write refusal), while both `p_specs_set` and `p_set` omit `--from-spec`. `specs.run_new` hardcodes `order=1` in both `build_clustered_name` and `spec_fields["order"]`, and `--order` lacked explicit `0 <= order <= 999` validation. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02`, `Step 0`, `F-02`, and `V-02` to add `--from-spec` to both `p_specs_set` and `p_set`, align `status_set.py` refusal onto `_emit_exit2`, validate `0 <= order <= 999` in `specs.run_new`, and pass `order_int` to both `build_clustered_name` and `spec_fields["order"]`. |
| PR-004 | MEDIUM | IN-SCOPE | `## Required tests / validation` omits existing audit, viewer, and spec test suites (R1/R2) | `.aw/records/plans/pending/20261219-awsynth-02-67ras-gic15-enable-agy-profile-variants-add-starter-tokens-add-spec-from.ipd.md` `E-04`, `## Required tests / validation`; `tests/test_artifact_audit.py`; `tests/test_run_viewer.py`; `tests/test_specs_verbs.py`; `tests/test_specs_set_adapter.py`; `tests/test_specs_from_backlog.py` | `## Required tests / validation` listed only `test_synth_profiles_specs_viewer.py` and `test_runner_profiles.py`, omitting the concrete existing regression suites for `artifact_audit`, `run_viewer`, and `specs`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Aligned `E-04` item 2, `## Required tests / validation`, `V-02`, and `V-03` to name the exact existing test modules for all four modified subsystems. |
| PR-005 | LOW | IN-SCOPE | Proofreading, Section 11.1 citation anchors, Mermaid diagram clarity, and Scope-fence wording polish (P/R1/R2) | `.aw/records/plans/pending/20261219-awsynth-02-67ras-gic15-enable-agy-profile-variants-add-starter-tokens-add-spec-from.ipd.md` `Goal`, `E-01`..`E-03`, `## Findings`, Mermaid flowchart, `## Approval and execution gate` | `CLI` was unexpanded on first use, symbol citations lacked `path::Symbol` anchors, the Mermaid flowchart flattened the `artifact_audit` -> `run_viewer` dependency, and the Scope fence omitted `--scope-reason`/`--scope-ack` guidance. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Expanded Command-Line Interface (CLI), normalized Section 11.1 anchors, updated the Mermaid flowchart, and aligned the Scope fence with `aw ipd finalize` `--scope-reason`/`--scope-ack` rules. |
