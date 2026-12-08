---
subject: 65wog-tev34
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/65wog-tev34.jsonl; use `aw show 65wog-tev34`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 65wog-tev34

## Subject-Path

.aw/records/plans/pending/20261207-compplace-01-65wog-tev34-amend-spec-22moq-row81-section-6-companion-config-placement.ipd.md

## Round 1

Pre-execution plan review conducted 2026-12-08 at `standard` tier against the current repository state. Structural preflight `aw ipd lint --phase author --agent` passed (exit 0, `outcome: clean`, 0 findings). Every cited artifact, specification, commit, and code symbol (`.aw/records/backlog/graduated/20261101-compplace-01-80qed-pib34-companion-config-placement-drift.backlog.md`, `.aw/records/specs/implemented/20260810-awphysmig-01-22moq-row81-physical-aw-hierarchy-placement-and-migration.spec.md`, `.aw/records/meta/22moq-row81.jsonl`, `.aw/records/meta/65wog-tev34.jsonl`, `.aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md`, `README.md`, `docs/repo-migration-lifecycle.md`, commit `ca0ef6895`, `agent_workflows/project_schema.py`, `agent_workflows/install_wizard.py`, `agent_workflows/project_context.py`, `agent_workflows/placement_switch.py`, `agent_workflows/storage.py`, `agent_workflows/cli.py`, `agent_workflows/engine.py`, `agent_workflows/specs.py`, `agent_workflows/ipd_lifecycle.py`, `agent_workflows/runner_shared.py`, and `tests/test_companion_containment_and_storage.py`) was verified directly from repository files and narrow read-only checks. Four findings (`PR-001`..`PR-004`, 1 MEDIUM and 3 LOW) were identified, all with `Low` overall Remediation Risk, and fixed in place. One reversible scoping decision resolved from repository evidence was recorded in `### Decisions` (`D-1`). Post-revision `aw ipd lint --phase review-finalize --agent`, `aw check meta`, and `aw sanitize --agent` all passed cleanly. Zero blocking open questions remain.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Goal` | Referred to `open backlog item 80qed-pib34` at `.aw/records/backlog/open/...` | Refers to `graduated backlog item 80qed-pib34` at `.aw/records/backlog/graduated/...` | Check R1 / Check P (`PR-002`) |
| `E-03` items 1 & 3, `## Required tests / validation` item 2, `V-03` | Used flat dotted key quotes (`"placements.config_project"`), omitted `GIT_CONFIG_NOSYSTEM=1`, and described `aw context --public` as agreeing on the unredacted target config path `<scratch>/target/.aw/config` | Uses nested key notation (`placements["config_project"]`, `git_policies["config_project"]`), adds `GIT_CONFIG_NOSYSTEM=1`, and distinguishes plain `aw context` (shows logical roots `<scratch>/target/.aw/config` and `<scratch>/target.aw/records`) from `aw context --public` (redacts `logical_roots` and `physical_classes` to `"<REDACTED_LOCAL_PATH>"` via `redact_public_context` while reporting `preset`, `records_backend`, `durability_state`, and `git_policies`) | Check R1 / R2 / R4 (`PR-001`) |
| `## Findings` `F-04`, `## Deferred / out of scope`, `## Spec / documentation sync` | Claimed unconditionally that no other specification mentions external companion `config_project` placement | Records implemented specification `45xew-rij49` Section 5.1 (`L1796`) illustrative parenthetical, explains its normative delegation to `project_context`, and defers editing a second implemented specification with `- Carrier-Declined:` | Check R1 / R4 (`PR-003`) |
| `E-04` item 4 | Required `git status --short` to list only `22moq-row81`, `.aw/records/meta/22moq-row81.jsonl`, and the plan file | Notes `.aw/records/meta/65wog-tev34.jsonl` may also appear if updated by a standalone `aw ipd begin` (implicitly allowed by `_is_implicitly_allowed`) | Check R2 (`PR-004`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

- Checked: `.aw/records/meta/65wog-tev34.jsonl` (`plan_role: child`, `order: 1`, `set: compplace`, `from_backlog: 80qed-pib34`, `blocks_release: next`, `item_dependencies: none`, 2 `scope_paths`), plan file (4 `E-*` items across 4 task groups, 4 `V-*` items).

1. Yes — `scope_paths` includes implemented specification `.aw/records/specs/implemented/20260810-awphysmig-01-22moq-row81-physical-aw-hierarchy-placement-and-migration.spec.md` (amending its Section 6 `public-private-companion` preset table row) and its metadata log `.aw/records/meta/22moq-row81.jsonl`.
2. No — touches no Python guard code for private data, commits, worktree isolation, merges to main, or the sandbox.
3. No — focused 4-item plan across 4 task groups touching 2 declared paths (one table cell in one spec and one metadata note, plus an isolated acceptance probe and test validation).
4. Yes — `scope_paths` declares both modified paths: `.aw/records/specs/implemented/20260810-awphysmig-01-22moq-row81-physical-aw-hierarchy-placement-and-migration.spec.md` and `.aw/records/meta/22moq-row81.jsonl`.
5. No direct data loss or runtime breakage risk (changes are purely documentary plus verification runs), though an erroneous preset cell in a normative layout specification could mislead future plans and implementers.

AW-TIER: standard

### Step R1

- Checked: `.aw/records/meta/65wog-tev34.jsonl`, `.aw/records/meta/22moq-row81.jsonl`, `.aw/records/meta/80qed-pib34.jsonl`, `.aw/records/backlog/graduated/20261101-compplace-01-80qed-pib34-companion-config-placement-drift.backlog.md`, `.aw/records/specs/implemented/20260810-awphysmig-01-22moq-row81-physical-aw-hierarchy-placement-and-migration.spec.md` (Sections 4, 5, 6, 8), `.aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md` (Section 5.1 `L1796`), `README.md`, `docs/repo-migration-lifecycle.md`, `git show ca0ef6895`, `agent_workflows/project_schema.py` (`PRESET_PLACEMENTS`, `ProjectContext`), `agent_workflows/install_wizard.py` (`get_preset_defaults`, `resolve_policy_noninteractive`), `agent_workflows/project_context.py` (`_resolve_project_context_uncached`, `redact_public_context`), `agent_workflows/placement_switch.py` (`plan_placement_switch`), `agent_workflows/storage.py` (`attach_companion`, `materialize_companion_storage`), `agent_workflows/cli.py` (`_run_install`, `_install_one`, `_run_context`), `agent_workflows/engine.py` (`resolve_source_root`, `prompt_and_run_commit`), `agent_workflows/specs.py` (`run_note`, `aw specs check 22moq-row81`), `agent_workflows/ipd_lifecycle.py` (`_is_implicitly_allowed`), `agent_workflows/runner_shared.py` (`enforce_spec_edit_ack_gate`), and `tests/test_companion_containment_and_storage.py` (`TestCompanionPolicyInitMigrationAndDiff`). Every cited symbol resolved; three factual/reference discrepancies were caught and fixed (`PR-001`, `PR-002`, `PR-003`).

### Step R2

- Checked: `E-01`..`E-04` and `V-01`..`V-04` 1:1 bijection, `scope_paths` fence (includes `.aw/records/meta/22moq-row81.jsonl` explicitly because `_is_implicitly_allowed` excludes another artifact's metadata log), `item_dependencies: none`, `aw ipd lint --phase author --agent` (clean) and `--phase review-finalize --agent` (clean), runtime-demonstration reachability of `V-02` (`agent_workflows/specs.py::run_note`) and `V-03` (`agent_workflows/cli.py::_run_install`, `agent_workflows/install_wizard.py::resolve_policy_noninteractive`, `agent_workflows/storage.py::attach_companion`, `agent_workflows/cli.py::_run_context`, `agent_workflows/project_context.py::redact_public_context`), no hardcoded mutable-tree counts, and complete execution contract in `## Approval and execution gate` (human approval, `--ack-spec-edits` / `enforce_spec_edit_ack_gate`, resolved open questions, scope fence with `--scope-reason`/`--scope-ack` and no stop-on-scope-question clause, honesty rule, path-scoped `aw commit` and never-push, conditional worker-lane vs standalone `aw ipd finalize`). Fixed `PR-001`, `PR-004`.

### Step R3

- Checked: full security and privacy rubric against all four steps. Editing an implemented spec requires both human approval (`Status: approved`) and specification-edit acknowledgement (`agent_workflows/runner_shared.py::enforce_spec_edit_ack_gate`). The scratch-directory probe runs outside this checkout with isolated `HOME`, `AW_HOME`, `XDG_CONFIG_HOME`, `AW_NO_REEXEC=1`, and `GIT_CONFIG_NOSYSTEM=1`, deletes the temporary directory afterward, redacts the temporary directory prefix to `<scratch>` before pasting evidence into `V-03`, and runs `aw sanitize --agent` (`outcome: clean`, `findings: 0`, verified clean on baseline tree) before committing. No secrets, personal paths, or privilege bypasses are introduced.

### Step R4

- Checked: engineering rubric (A correctness and metadata atomicity via `aw specs note`, C reuse of canonical `aw specs note` / `aw specs check` / `aw check meta` / `aw sanitize` / `aw commit`, D anti-regression and invariants preserving all other rows/sections of `22moq-row81` and verifying shipped companion policy via `@pytest.mark.core` `TestCompanionPolicyInitMigrationAndDiff` plus scratch probe and bare `python3 -m pytest`, E concrete commands and outputs, F KISS minimal change, right-sizing and conceptual density across 4 single-concern E-items, and truthful `## Spec / documentation sync`). Fixed `PR-001`, `PR-003`.

### Step S5

- Checked: `OQ-01` (`Blocking: no`, `Status: resolved`, `Owner: maintainer`, grounded in `git show ca0ef6895` and operator graduation scope), all four findings (`PR-001`..`PR-004`, all `FIXED`, `Low` overall Remediation Risk), and all `Deferred / out of scope` entries (each carries `- Carrier-Declined:`). Recorded reversible scoping decision `D-1` in `### Decisions`. Zero blocking open questions or unescalated findings remain.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | MEDIUM | IN-SCOPE | R1 References / R2 Executability / R4 Testing | `agent_workflows/cli.py:16325-16375` (`_run_context`), `agent_workflows/project_context.py:1882-1921` (`redact_public_context`), `tests/test_companion_containment_and_storage.py:1250-1251` (`TestCompanionPolicyInitMigrationAndDiff`), plan `E-03` (`L42,L45,L49`), `## Required tests / validation` (`L121`), `V-03` (`L151`) | Three accuracy/precision gaps in the `E-03`/`V-03` scratch probe: (1) `E-03` item 3 bullet 5 and `V-03` stated `aw context` and `aw context --public` agree on `<scratch>/target/.aw/config`, whereas `redact_public_context` intentionally replaces all `logical_roots` and `physical_classes` with `"<REDACTED_LOCAL_PATH>"` under `--public` (only plain `aw context` displays `<scratch>/target/.aw/config` and `<scratch>/target.aw/records`, while `--public` emits redacted JSON with `preset`, `records_backend`, `durability_state`, and `git_policies`); (2) `E-03` item 3 bullet 1 quoted `"placements.config_project"` and `"git_policies.config_project"` as flat dotted keys instead of nested objects in `project.json`; (3) `E-03` item 1 did not set `GIT_CONFIG_NOSYSTEM=1` to isolate `/etc/gitconfig` during `aw install`'s auto-commit under `--yes`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-03` items 1 and 3, `## Required tests / validation` item 2, and `V-03` to set `GIT_CONFIG_NOSYSTEM=1`, verify nested `placements["config_project"]` and `git_policies["config_project"]`, and state the exact distinct outputs of plain `aw context` and `aw context --public` (recommendation strength: very strong). |
| PR-002 | LOW | IN-SCOPE | R1 References / Check P | `.aw/records/meta/80qed-pib34.jsonl` (seq 4-5), `.aw/records/backlog/graduated/20261101-compplace-01-80qed-pib34-companion-config-placement-drift.backlog.md:1-4`, plan `## Goal` (`L12`) | `## Goal` referred to `open backlog item 80qed-pib34` at `.aw/records/backlog/open/...`, whereas `80qed-pib34` already transitioned to `graduated` at `.aw/records/backlog/graduated/20261101-compplace-01-80qed-pib34-companion-config-placement-drift.backlog.md`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Goal` to cite graduated backlog item `80qed-pib34` at its current `.aw/records/backlog/graduated/` path (recommendation strength: very strong). |
| PR-003 | LOW | IN-SCOPE | R1 References / R4 Spec & Documentation Sync | `.aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md:1796` (`### 5.1 Numbered migration chain (new)`), plan `## Findings` `F-04` (`L81`), `## Deferred / out of scope` (`L104-112`), `## Spec / documentation sync` (`L127`) | `F-04` and `## Spec / documentation sync` claimed unconditionally that no other specification mentions external companion `config_project` placement, overlooking the illustrative parenthetical in implemented specification `45xew-rij49` Section 5.1 (`L1796`: `or the external project config under clean-delta / companion placement`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `F-04`, `## Deferred / out of scope` (with `- Carrier-Declined:`), and `## Spec / documentation sync` to cite `45xew-rij49` Section 5.1 accurately, note that its normative rule delegates to `project_context` (and `clean-target` with companion records still uses an external project config), and record why editing a second implemented specification is out of scope of backlog `80qed-pib34` (recommendation strength: strong). |
| PR-004 | LOW | IN-SCOPE | R2 Executability | `agent_workflows/ipd_lifecycle.py:3604-3628` (`_is_implicitly_allowed`), plan `E-04` item 4 (`L61`) | `E-04` item 4 required `git status --short` to list strictly `22moq-row81`, `.aw/records/meta/22moq-row81.jsonl`, and the plan file, without accounting for `.aw/records/meta/65wog-tev34.jsonl` when a standalone hand-run session invokes `aw ipd begin`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-04` item 4 to note `.aw/records/meta/65wog-tev34.jsonl` as an implicitly allowed path if modified by a standalone `aw ipd begin` (recommendation strength: strong). |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | Should `65wog-tev34` expand `scope_paths` to also amend the illustrative parenthetical in implemented specification `45xew-rij49` Section 5.1 (`L1796`)? | Keep `scope_paths` focused on layout specification `22moq-row81` and `.aw/records/meta/22moq-row81.jsonl`, while accurately documenting `45xew-rij49` Section 5.1 in `F-04`, `## Deferred / out of scope`, and `## Spec / documentation sync`. | Expand `scope_paths` to edit `.aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md` and `.aw/records/meta/45xew-rij49.jsonl` (adds a second implemented specification outside backlog `80qed-pib34`'s explicit target even though `45xew-rij49` normatively delegates the path to `project_context` and `clean-target` with companion records still uses an external project config). | `.aw/records/backlog/graduated/20261101-compplace-01-80qed-pib34-companion-config-placement-drift.backlog.md:29` and `.aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md:1796`. | yes |
