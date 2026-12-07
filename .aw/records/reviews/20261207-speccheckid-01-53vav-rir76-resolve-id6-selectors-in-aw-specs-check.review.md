---
subject: 53vav-rir76
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/53vav-rir76.jsonl; use `aw show 53vav-rir76`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 53vav-rir76

## Subject-Path

.aw/records/plans/pending/20261207-speccheckid-01-53vav-rir76-resolve-id6-selectors-in-aw-specs-check.ipd.md

## Round 1

Pre-execution plan review conducted 2026-12-07 at `standard` tier against the current repository state. Structural preflight `aw ipd lint --phase author --agent` passed (exit 0, `outcome: clean`, 0 findings). All cited production modules (`agent_workflows/selectors.py`, `agent_workflows/specs.py`, `agent_workflows/cli.py`, `agent_workflows/command_surface.py`, `agent_workflows/project_context.py`, `agent_workflows/result_types.py`, `agent_workflows/renderers.py`, `agent_workflows/artifact_core.py`, `agent_workflows/layout.py`), documentation (`.aw/records/specs/README.md`, `CHANGELOG.md`), test suites (`tests/test_specs_verbs.py`, `tests/test_validator_nonsurveyable_dir.py`, `tests/test_selector_type_containment.py`, `tests/test_agent_checked_count.py`), backlog item `46jag-zon90`, and all five repository specs named in `46jag-zon90` (`62zek-fof27`, `50wuq-buw14`, `52zoy-zeg35`, `76hik-sih74`, `72wad-nit19`) were verified directly from repository files and narrow read-only checks. Three findings (`PR-001`..`PR-003`) were identified, all with `Low` overall remediation risk, and fixed in place across the plan. Zero blocking open questions remain.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Goal` | Described backlog item `46jag-zon90` as `"open"` | Describes `46jag-zon90` as `graduated` | Check R1 (`PR-002`) |
| `E-02` items 1, 2, 3b, `E-04` items 2a, 2c, 2d, `E-05` item 2, `V-02` | Constructed `cannot-run` `CommandResult` without `verified=False, complete=False` or typed `diagnostics`; left `target is None` duplicating the refusal block; asked `--agent` tests to assert `violations`, `"no spec matched id6"`, and collision text that `CommandResult.to_agent_record` does not emit without `diagnostics` | Sets `verified=False, complete=False` on `_emit_check_cannot_run`, routes `target is None` refusal through it with `diagnostics=None`, adds typed path-safe diagnostics (`specs.id-not-found`, `specs.id-collision`) for ID refusals, aligns `E-04` per-audience assertions (`--agent` vs `--json` vs human), and adds `aw specs check 46jag-zon90 --agent` to `E-05` and `V-02` | Check R4 Correctness & Testing / R2 Executability (`PR-001`, `PR-002`, `PR-003`) |
| `E-03` item 2, `E-04` item 2f, `## Approval and execution gate` | Omitted exact `p_specs` epilog target line (`cli.py:9527`), did not specify legacy markdown-bullet fixture shape for `.agents/docs/specs/`, and used legacy `- Scope-Paths:` wording in gate | Quotes exact `p_specs` epilog target line, specifies a conformant legacy markdown-bullet spec under `.agents/docs/specs/` (without `.aw/`), and normalizes `scope_paths` in the gate | Check R1 & Check P (`PR-002`, `PR-003`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

- Checked: `.aw/records/meta/53vav-rir76.jsonl` (`plan_role: child`, `order: 1`, `set: speccheckid`, `from_backlog: 46jag-zon90`, `item_dependencies: none`, 6 `scope_paths`), plan file (5 `E-*` items across 3 task groups, 5 `V-*` items).

1. Yes — changes the public CLI behavior of `aw specs check` / `aw spec check` (adding `id6`/`id10` selector resolution and exit-2 `cannot-run` refusals with typed diagnostics) and adds `.agents/docs/specs` read-path resolution to shared `agent_workflows/selectors.py::_compute_record_dirs`.
2. No — does not touch code guarding private data, commits, worktree isolation, merges to main, or the sandbox.
3. No — focused 5-item bug-fix plan across 3 task groups and 6 files.
4. Yes — `scope_paths` lists all 6 modified files (`agent_workflows/selectors.py`, `agent_workflows/specs.py`, `agent_workflows/cli.py`, `.aw/records/specs/README.md`, `tests/test_specs_verbs.py`, `CHANGELOG.md`).
5. Yes — a defect in `selectors.py::_compute_record_dirs` or `specs.py::run_check` could break spec discovery, `test_selector_type_containment.py`, single-file carve-out behavior, or `--agent`/`--json` output contracts.

Tier: `standard`.

### Step R1

- Checked: `agent_workflows/selectors.py` (`_compute_record_dirs` L286-399, `record_dirs` L405-424, `resolve_path_selector` L1190-1255, `resolve` L1262-1360, `declared_id6` L1444, `MATCH_ID6`, `UNIQUE_KINDS`, `scan_once`), `agent_workflows/layout.py::LEGACY_RECORD_SUBPATH_OVERRIDES`, `agent_workflows/artifact_core.py::normalize_artifact_id_lookup` (L119-138), `agent_workflows/specs.py` (`_spec_files` L89-155, `drift_location` L213-242, `run_check` L974-1104), `agent_workflows/project_context.py` (`resolve_verb_repo_root` L675, `nonsurveyable_root_refusal` L968, verified legacy `.agents/docs/specs` root returns `may_proceed=True`), `agent_workflows/result_types.py::CommandResult.to_agent_record` (L356-480), `agent_workflows/renderers.py` (`AgentRenderer`, `JsonRenderer`, `emit_usage_refusal` L388-413), `agent_workflows/cli.py` (`COMMAND_HELP` L795-821, `p_specs` L9519-9545, `p_specs_check` L9750-9760, dispatch L28837-28856), `agent_workflows/command_surface.py` (`specs check` L2047-2056, `spec check` L2092-2100), `.aw/records/specs/README.md` (L102), `CHANGELOG.md`, `tests/test_specs_verbs.py`, `tests/test_validator_nonsurveyable_dir.py` (L206-253, L362-411), `tests/test_selector_type_containment.py` (L196-246), `tests/test_agent_checked_count.py`, backlog `46jag-zon90` (`graduated`), and live `aw specs check <path>` on all five specs named in `46jag-zon90` (`62zek-fof27`, `50wuq-buw14`, `52zoy-zeg35`, `76hik-sih74`, `72wad-nit19` — all 5 resolved uniquely and passed exit 0). Fixed machine-output contract mismatches (`PR-001`), backlog status and helper/CLI wording (`PR-002`), and test/validation specifics (`PR-003`).

### Step R2

- Checked: E/V bijection (`E-01`..`E-05` map 1:1 to `V-01`..`V-05`), `scope_paths` (6 files match all planned edits), `item_dependencies` (`none`), `aw ipd lint --phase author --agent` (clean, exit 0) and `aw ipd lint --phase review-finalize --agent` (clean, exit 0), re-derivation convention (no hardcoded live counts or binding test function names in `V-*`), runtime-demonstration reachability (every `V-01`..`V-05` observation maps directly to `E-01`..`E-05`, and both `AgentRenderer(strict=True)` with `specs.id-not-found`/`specs.id-collision` diagnostics and legacy `.agents/docs/specs` `validate_spec` conformance were verified directly), and execution contract in `## Approval and execution gate` (isolated worktree, `--scope-reason`/`--scope-ack` scope fence without STOP-on-scope wording, pasted-output honesty rule, path-scoped `aw commit`, never-push, and unconditional `aw ipd finalize` obligation with conditional runner/executor ownership).

### Step R3

- Checked: Path-leak and traversal safety (`drift_location` truncates absolute paths so collision messages and diagnostics never leak temp or home paths; `AgentRenderer(strict=True)` verified on both `specs.id-not-found` and `specs.id-collision`; `selectors.resolve_path_selector` refuses `..` traversal and symlink escapes; `core.normalize_artifact_id_lookup` rejects non-ASCII, newlines, and paths; `nonsurveyable_root_refusal` gates ID lookups fail-closed at exit 2 while preserving the existing single-file carve-out); no secret handling, privilege bypass, or unintended filesystem writes.

### Step R4

- Checked: Correctness and machine-output contract (`verified=False, complete=False` on `CommandResult` in `_emit_check_cannot_run` prevents anti-greenwashing contradiction in `--json`, and typed diagnostics surface `specs.id-not-found`/`specs.id-collision` cleanly in compact `--agent` mode without altering `nonsurveyable_root_refusal` tests under `PR-001`); canonical reuse (shared `selectors.resolve`, `selectors.resolve_path_selector`, `core.normalize_artifact_id_lookup`, `drift_location`, and `nonsurveyable_root_refusal`); anti-regression coverage across all 7 behavioral cases in `tests/test_specs_verbs.py` plus existing suites; right-sizing (5 focused E-items, 6 `scope_paths`, 3 task groups); and truthful `## Spec / documentation sync` (`73wub-pof77` terminal `implemented`, zero em/en dashes in CLI help, README, and CHANGELOG).

### Step S5

- Checked: Pre-existing open questions (`None open.`) and all three review findings (`PR-001`..`PR-003`, all `Low` overall Remediation Risk and fixed in place). One reversible design choice resolved from repository evidence was recorded in `### Decisions` (`D-1`). Zero open or deferred findings remain; zero human decisions required.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | HIGH | IN-SCOPE | R4 Correctness & Testing / R2 Executability | `agent_workflows/result_types.py:356-480` (`CommandResult.to_agent_record`), `agent_workflows/renderers.py:388-413` (`emit_usage_refusal`), `agent_workflows/specs.py:1001-1017` (`run_check`), plan `E-02` items 1 & 3b (`L29,L37-38`), `E-04` items 2a, 2c, 2d (`L60,L62-63`) | `E-02` constructed `cannot-run` `CommandResult` without `verified=False, complete=False` (causing `--json` to emit `verified: true, complete: true` on a refusal) and without `diagnostics` on ID refusals. Meanwhile `CommandResult.to_agent_record` never emits `summary` or `violations` in compact `--agent` mode (clean output uses `findings`, and `cannot-run` without `diagnostics` omits the refusal cause and collision paths), so `E-04` items 2a, 2c, and 2d asserted fields that `E-02` would not emit. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02` item 1 so `_emit_check_cannot_run` passes `verified=False, complete=False` and optional `diagnostics`, updated `E-02` item 3b to attach typed path-safe diagnostics (`specs.id-not-found` and `specs.id-collision` via `drift_location`, verified with `AgentRenderer(strict=True)`), and reconciled `E-04` items 2a, 2c, 2d and `V-02` to assert the exact per-audience fields across human, `--agent`, and `--json` modes (recommendation strength: very strong). |
| PR-002 | MEDIUM | IN-SCOPE | R1 References / Check P | `.aw/records/backlog/graduated/20261025-specaudit-01-46jag-zon90-specs-check-id6-unreadable.backlog.md:1-4`, `agent_workflows/specs.py:998-1019`, `agent_workflows/cli.py:9527`, plan `## Goal` (`L12`), `E-02` item 2 (`L30`), `E-03` item 2 (`L48`), `## Approval and execution gate` (`L186`) | Four factual/consistency issues: (1) `## Goal` described graduated backlog item `46jag-zon90` as `"open"`; (2) `E-02` item 2 left the `target is None` refusal branch duplicating the `cannot-run` emission (and keeping `verified=True, complete=True` in `--json`) instead of routing through `_emit_check_cannot_run`; (3) `E-03` item 2 omitted the exact `p_specs` epilog line at `cli.py:9527`; and (4) `## Approval and execution gate` used legacy `- Scope-Paths:` wording. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Goal` to `graduated`, routed the `target is None` nonsurveyable-root refusal in `E-02` item 2 through `_emit_check_cannot_run` (with `diagnostics=None`), quoted the exact `cli.py:9527` epilog line in `E-03` item 2, and normalized `scope_paths` in the gate (recommendation strength: strong). |
| PR-003 | LOW | IN-SCOPE | R2 Executability / R4 Testing | Plan `E-04` item 2f (`L65`), `E-05` item 2 (`L73`), `V-02` (`L165`) | `E-04` item 2f did not specify writing a legacy markdown-bullet spec (`- Id:`, `- Status:`, `## Workflow history`) directly under `.agents/docs/specs/` (without `.aw/`, avoiding `RecordBuilder`'s `.aw/` tree creation), and `E-05`/`V-02` did not include a live `--agent` refusal check on `46jag-zon90` to verify `verified: false`, `complete: false`, and `specs.id-not-found` end to end. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Specified the legacy markdown-bullet fixture shape directly under `.agents/docs/specs/` in `E-04` item 2f (verified with `specs.validate_spec` returning `[]` and `selectors.declared_id6` returning `ab12cd`), and added `aw specs check 46jag-zon90 --agent` to `E-05` item 2 and `V-02` (recommendation strength: strong). |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | How should `aw specs check` report unmatched and colliding `id6` refusals in compact `--agent` mode given `CommandResult.to_agent_record` omits `summary`? | Attach typed, path-safe `Diagnostic` entries (`specs.id-not-found` with `location=norm_id`; `specs.id-collision` with `location=drift_location(p)` per conflicting file) to the `cannot-run` `CommandResult` (with `verified=False, complete=False`), while keeping `diagnostics=[]` on `nonsurveyable_root_refusal` for compatibility with `tests/test_validator_nonsurveyable_dir.py`. | Omit `diagnostics` on ID refusals (leaves `--agent` consumers unable to tell unmatched ID, collision, and nonsurveyable root apart and breaks `E-04` items 2c/2d) or alter `AgentRenderer` globally (out of scope and touches the shared `aw.agent/v1` schema). | `agent_workflows/result_types.py:356-480`, `agent_workflows/renderers.py:388-413`, `tests/test_validator_nonsurveyable_dir.py:215-253`, verified with `AgentRenderer(strict=True)`. | yes |
