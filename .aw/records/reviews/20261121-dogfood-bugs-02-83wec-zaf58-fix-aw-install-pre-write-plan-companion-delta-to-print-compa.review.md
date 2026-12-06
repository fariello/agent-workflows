---
subject: 83wec-zaf58
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/83wec-zaf58.jsonl; use aw show 83wec-zaf58; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 83wec-zaf58

## Round 1

This review ran at local HEAD `6c3c2c1b0` in an isolated runner review-sweep lane worktree. The target plan `.aw/records/plans/pending/20261121-dogfood-bugs-02-83wec-zaf58-fix-aw-install-pre-write-plan-companion-delta-to-print-compa.ipd.md` was committed and clean at turn start, so no pre-review snapshot commit was needed. It is Order 2 of Set `dogfood-bugs`, graduated from backlog `84keg-bir99` (`Work-Kind: bug`), and carries `- Blocks-Release: next`. Before edits, `aw ipd lint --phase author --agent` returned `clean` (exit 0, 0 findings).

The defect is real and reproduces at HEAD. With `--companion-dir <TD>/priv`, the `records` row of the pre-write plan reads `<TD>/priv/records/` while `Companion Delta:` reads `<TD>/priv/.aw/records and config created/updated.` (`<TD>` is the temporary directory). The plan's one-line fix was right in direction, but its test recipe could not reach the companion branch, its test glob matched no file, and its "companion config" wording claimed a write the installer does not make.

AW-TIER: standard

### Step T

- Checked: the five tier questions in `steps/t-tier.md`.

1. No: no flag, reason code, or spec text changes; one CHANGELOG bullet is added at review.
2. No: preview text only; nothing the installer writes changes.
3. No: three E-items, three work Scope-Paths.
4. Yes: `- Scope-Paths:` is present; review added `CHANGELOG.md`.
5. Low: one formatted line in one function.

`AW-TIER: standard`

### Step R1

- Checked: `agent_workflows/install_wizard.py::render_pre_write_plan` (the `resolved_roots` build from `resolve_project_context(...).physical_classes`, the `records` row, and the `Expected Deltas` companion branch); both callers (`cli.py` dry-run preview and the wizard in `install_wizard.py`); `get_preset_defaults` and `ProjectPolicy` defaults; `storage.attach_companion` and the `cli.py` attach block; existing tests that call `render_pre_write_plan` (`tests/test_install_consent_truth.py`, `tests/test_records_untracked_backend.py`); sibling plan `71poz-kov41` and orchestrator `54vap-ran14`.
- Reproduced at HEAD through `render_pre_write_plan` and through `aw install --dry-run` in a throwaway repository, with an explicit companion directory and with the default `<repo>.aw` companion. Both print `/.aw/records`; the default case prints `<TD>/t.aw/.aw/records ...`.
- Found F1: the plan's proposed text, `{comp_path}/records/ and companion config created/updated.`, names a "companion config" that is never written. Measured: with `--companion-dir`, the install writes `records/`, `.gitignore`, `.aw/companion_identity.json` and runs `git init`; with the default companion, only `records/`. No case writes a config file. It also re-derives the path by hand, so it can drift from the `records` row again. Fixed: E-01 takes the path from `resolved_roots["records"]` (the same value the row prints) with a `comp_path` fallback for a failed resolver, and drops "and config". DF-04a records the evidence.
- Noted F6 (not fixed in this plan): with the default companion, `<repo>.aw/` gets `records/` but no `git init`, identity file, or `.gitignore`, while the preview labels `records` as `companion-git`. This is a different code path from the preview text. It is recorded in Deferred and raised as a non-gating question for human triage, because filing a backlog item is outside this review's edit authority.

### Step R2

- Checked: the E/V bijection, `Depends on` edges, Scope-Paths, test placement and tier marker, fail-before proof, and whether each V-item demands concrete evidence.
- Found F2: a test built as `ProjectPolicy(preset="public-target-private-companion")` keeps `records_backend="repository"` and renders `Companion Delta:  None.` (measured), so a test following the authored wording could pass without reaching the bug. Fixed: E-02 builds each policy from `get_preset_defaults(preset)` and states why.
- Found F3: the required test command `tests/test_install_wizard*.py` matches no file at HEAD. Fixed: Required tests name the real neighbouring callers, plus `tests/test_install_no_interactive_tty.py` once `71poz-kov41` adds it.
- Found F4: no step proved the new test fails without the fix, and no tier marker was set. Fixed: E-01 records the base commit; E-02 adds `pytestmark = pytest.mark.core` and runs the module at the base commit in a `mktemp -d` worktree; E-02's expected outcome says (a) and (b) fail there and (c) passes.
- Found F5: no CHANGELOG entry for a user-visible preview fix, unlike sibling plans `71poz-kov41` and `20hes-yep53`. Fixed: new E-03 and V-03; `CHANGELOG.md` in Scope-Paths.

### Step R3

- Checked (short form): no input parsing, subprocess, network, or credential change. `aw sanitize --agent` was run at finalize.
- No security finding.

### Step R4

- Checked: both callers of `render_pre_write_plan` get the fix through the one function. `Item-Dependencies: executed:71poz-kov41` matches orchestrator `54vap-ran14` ordering. Deferred carrier `57kiy-mew14` exists in `pending/`.

### Step S5

- Checked: the plan has no open questions. The one decision this review made (D1) is reversible. F6 is a separate observation for triage and does not gate this plan.

### Pass 2

- Re-read the revised plan end to end. E-01, E-02, E-03 map one-to-one to V-01, V-02, V-03, and `Highest E allocated: 03`. The flowchart uses decision shapes for both branches. `aw ipd lint --phase author --agent` returned `clean` (exit 0, 0 findings) after the edits.
- `AW-REVIEW: DONE`

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F1 | MEDIUM | IN-SCOPE | R1 / Wrong replacement text | Throwaway installs: companion receives no config file; `records` row path already in `resolved_roots` | The proposed "and companion config" names a write that does not happen, and the hand-built path can drift from the `records` row. | C:Low;U:Low;S:Low;F:Low;Overall:Low | FIXED | E-01 uses `resolved_roots["records"]` with a `comp_path` fallback and drops "and config"; DF-04a added. |
| F2 | MEDIUM | IN-SCOPE | R2 / Test reaches the bug | `ProjectPolicy(preset=...)` renders `Companion Delta:  None.` | A test following the authored wording could pass without exercising the companion branch. | C:Low;U:Low;S:Low;F:Low;Overall:Low | FIXED | E-02 builds policies from `get_preset_defaults`. |
| F3 | LOW | IN-SCOPE | R2 / Dead test glob | `ls tests/test_install_wizard*` finds nothing | The neighbouring-suite command ran no existing preview test. | C:Low;U:Low;S:Low;F:Low;Overall:Low | FIXED | Required tests and V-02 name the real modules. |
| F4 | LOW | IN-SCOPE | R2 / Fail-before proof and tier | No base-commit run; no marker | Nothing showed the test catches the bug, and the bare gate would skip it. | C:Low;U:Low;S:Low;F:Low;Overall:Low | FIXED | Core marker; base-commit run in a `mktemp -d` worktree. |
| F5 | LOW | IN-SCOPE | R2 / User docs | Sibling bug plans add `- Fixed:` bullets | A user-visible fix had no CHANGELOG entry. | C:Low;U:Low;S:Low;F:Low;Overall:Low | FIXED | New E-03 and V-03; `CHANGELOG.md` in Scope-Paths. |
| F6 | LOW | OUT-OF-SCOPE | R1 / Adjacent behaviour | Default-companion install: `<repo>.aw/` has only `records/`, no `.git`; preview says `companion-git` | The default companion is not initialized as a git repository although the preview says its records are git-tracked. | C:Low;U:Low;S:Low;F:Low;Overall:Low | DEFERRED | Recorded in Deferred; raised as non-gating question `default-companion-git` for human triage. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D1 | Where should the delta line get its path? | `resolved_roots.get("records")`, falling back to `f"{comp_path}/records/"` | Hardcode `{comp_path}/records/` as authored | The row and the delta then cannot disagree, which is the defect itself; the fallback keeps output when the resolver fails | yes |

### Proofreading

Checked the plan against all 12 numbered requirements of `.aw/system/workflows/technical-writing/technical-writing.md`.

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| Front matter | Two work Scope-Paths; `Highest E allocated: 02` | Adds `CHANGELOG.md`; `03` | F5 |
| Scope, Goal | Display `records/` | Same path as the `records` row; drop "and config" | F1 |
| E-01 | Format-string change to "and companion config" | Path from `resolved_roots`; records base commit | F1, F4 |
| E-02 | One sentence naming the module | Exact policy construction, three cases, base-commit run | F2, F4; requirement 4 |
| E-03 | (none) | CHANGELOG bullet | F5 |
| Conventions, Findings | Authoring observation only | Measured install writes, callers, real test modules; DF-04 reproduced, DF-04a added | F1, F3 |
| Proposed changes | Text list | Flowchart with decision shapes plus list | requirement 12 |
| Deferred, Scope check, Required tests, Spec sync, V-items | Dead glob; no fail-before evidence | Real modules; default-companion observation; V-01 to V-03 with concrete evidence | F3, F4, F6 |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

## Round 2

This re-review ran at local HEAD `49076ed9b` (after the metadata-v2 cutover `5079765c0` and the 2026-12-04 stale-review demotion of `83wec-zaf58` from `approved` to `to-review`) in an isolated review-sweep lane worktree. The target plan `.aw/records/plans/pending/20261121-dogfood-bugs-02-83wec-zaf58-fix-aw-install-pre-write-plan-companion-delta-to-print-compa.ipd.md` was committed and clean at turn start, so no pre-review snapshot commit was needed. Before edits, `aw ipd lint --phase author --agent` returned `clean` (exit 0, 0 findings).

The central result: the defect in `agent_workflows/install_wizard.py::render_pre_write_plan` (lines 546-550 still hardcoding `f"  Companion Delta:  {comp_path}/.aw/records and config created/updated."`) is unchanged at HEAD `49076ed9b` and the planned fix (`E-01`..`E-03`) remains sound. Three issues surfaced and were fixed in place: the execution gate omitted required contract clauses and unconditionally demanded `aw ipd finalize 83wec-zaf58` (`PR-001`); E-02/V-02 used `git worktree add` for the base-commit red-phase check, which mutates shared `.git/worktrees` and fails in hardened lane sandboxes (`PR-002`); and `## Scope` still cited retired plan `57kiy-mew14` while E-01's fallback did not strip a trailing slash from `comp_path` (`PR-003`).

AW-TIER: standard

### Step T

- Checked: the five tier questions in `steps/t-tier.md` against `aw show 83wec-zaf58 --history` and the plan body.

1. No: no CLI flag, reason code, or spec text changes; one `CHANGELOG.md` bullet is included.
2. No: preview text only; nothing the installer writes changes.
3. No: 3 E-items in 1 task group across 1 production file, 1 new test file, and `CHANGELOG.md`.
4. Yes: `scope_paths` in `.aw/records/meta/83wec-zaf58.jsonl` declares `agent_workflows/install_wizard.py`, `tests/test_install_wizard_companion_preview.py`, `CHANGELOG.md`, and the plan file itself.
5. Low: one formatted line in `agent_workflows/install_wizard.py::render_pre_write_plan`.

AW-TIER: standard

### Step R1

- Checked: `agent_workflows/install_wizard.py::get_preset_defaults` (168-255) and `render_pre_write_plan` (453-582: `resolved_roots` built at 470-493 with `_format_path` and trailing `/`, `- records` row formatted at 516 with path as 4th whitespace token, companion branch still hardcoding `{comp_path}/.aw/records and config created/updated.` at 546-550); callers in `agent_workflows/cli.py:9972` and `agent_workflows/install_wizard.py:1260`; `tests/test_install_consent_truth.py:76-120`, `tests/test_records_untracked_backend.py`, and `tests/test_companion_containment_and_storage.py` (all exist; `tests/test_install_wizard_companion_preview.py` and `tests/test_install_no_interactive_tty.py` do not yet exist); `CHANGELOG.md` line 7 (`## 2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state`); dependency `71poz-kov41` (`reviewed` in `pending/`), backlog `84keg-bir99` (`graduated`), backlog `78jay-rew16` (`done` at cited path), `50fag-vax19` (`executed`), and `57kiy-mew14` (`not-executed`).

### Step R2

- Checked: E/V bijection (`E-01`..`E-03` <-> `V-01`..`V-03`), `scope_paths`, `item_dependencies` (`executed:71poz-kov41`), runtime-demonstration reachability (`V-01` names `render_pre_write_plan` in `cli.py`'s dry-run branch), sandbox safety of E-02/V-02 red-phase verification, and `## Approval and execution gate`.
- Found `PR-001` (MEDIUM): `## Approval and execution gate` unconditionally instructed `finalize via aw ipd finalize 83wec-zaf58` instead of conditional runner/executor ownership, and omitted required contract clauses (resolved blocking open questions, `--scope-reason`/`--scope-ack` fence wording, never-push, no hand-`git mv`). Fixed in place.
- Found `PR-002` (MEDIUM): E-02 and V-02 instructed `git worktree add --detach "$BASE_WT" <base>` for the red-phase check, which mutates shared `.git/worktrees` and fails inside hardened lane sandboxes (`agent_workflows/host_sandbox_profile.py:20-26`). Fixed to run before editing `install_wizard.py` or against a read-only `git archive <base>` snapshot.
- Found `PR-003` (LOW): `## Scope` still cited retired plan `57kiy-mew14` rather than completed backlog `78jay-rew16` (`2c0a0fe21`), E-01's `comp_path` fallback did not strip a trailing slash (`comp_path.rstrip('/')`), and E-03 cited only `## 2.0.0 (pending)`. Fixed in place.

### Step R3

- Checked (full form): read-only preview text formatting with `_format_path` home-path redaction already in place; no new input parsing, subprocess, network, or credential handling. Replacing `git worktree add` in E-02/V-02 (`PR-002`) removes shared `.git/worktrees` writes during execution.

### Step R4

- Checked: both `render_pre_write_plan` callers (`cli.py:9972` and `install_wizard.py:1260`) get the fix; `resolved_roots.get("records") or f"{comp_path.rstrip('/')}/records/"` prevents double slashes on fallback while keeping the `Companion Delta:` line guaranteed identical to the `- records` row whenever the resolver succeeds; right-sizing verified (3 focused E-items, 4 Scope-Paths); `## Spec / documentation sync` verified truthful.

### Step S5

- Checked: `## Open questions` is `None.`. All three Round 2 findings (`PR-001`..`PR-003`) have Low remediation risk and were fixed from repository evidence. Recorded reversible decision `D-1` in `### Decisions`. Round 1's low out-of-scope observation (default-companion `git init`) remains documented in `## Deferred / out of scope` with a `Carrier-Declined` reason and does not gate this plan. No human decision is required before approval.

### Step S6

- Checked: re-read the complete revised plan end to end. No `E-*`/`V-*` items were added or removed, `scope_paths` and `item_dependencies` did not change, every cross-reference is reconciled, and `aw ipd lint --phase review-finalize --agent` returned `clean` (exit 0, 0 findings).
- AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | MEDIUM | IN-SCOPE | R2 / S7 Execution gate contract | `.aw/records/plans/pending/20261121-dogfood-bugs-02-83wec-zaf58-fix-aw-install-pre-write-plan-companion-delta-to-print-compa.ipd.md:133` `## Approval and execution gate`; `steps/r2-executability.md:59-62`; `steps/s7-finalize.md:31-46` | The gate unconditionally instructed `finalize via aw ipd finalize 83wec-zaf58` instead of conditional runner/executor ownership, and omitted required contract clauses (resolved blocking open questions, `--scope-reason`/`--scope-ack` fence wording, never-push, no hand-rolled `git mv`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced the gate paragraph with the full execution contract including conditional runner/standalone finalize ownership, `--scope-reason`/`--scope-ack` fence wording, honesty rule, path-scoped commit and never-push, and no hand-rolled `git mv`. Recommendation strength: very strong. |
| PR-002 | MEDIUM | IN-SCOPE | R2 / R3 Sandbox-safe base-commit check | `.aw/records/plans/pending/20261121-dogfood-bugs-02-83wec-zaf58-fix-aw-install-pre-write-plan-companion-delta-to-print-compa.ipd.md:38,119`; `agent_workflows/host_sandbox_profile.py:20-26` | E-02 and V-02 prescribed `git worktree add --detach "$BASE_WT" <base>` for the red-phase check, which mutates shared `.git/worktrees` and fails inside hardened lane sandboxes. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated E-02 and V-02 to run the test module before editing `install_wizard.py` or against a read-only `git archive <base>` snapshot extracted into a temp directory, forbidding `git worktree add` and `git stash`. Recommendation strength: strong. |
| PR-003 | LOW | IN-SCOPE | R1 / P Scope citation and fallback slash hygiene | `.aw/records/plans/pending/20261121-dogfood-bugs-02-83wec-zaf58-fix-aw-install-pre-write-plan-companion-delta-to-print-compa.ipd.md:16,28,43`; `aw show 57kiy-mew14` (`not-executed`), `aw show 78jay-rew16` (`done`); `CHANGELOG.md:7` | `## Scope` still referred to `57kiy-mew14` as owning `config_project` preview (reconciled in `Deferred` to `78jay-rew16` / `2c0a0fe21`), E-01's `comp_path` fallback did not strip a trailing slash, and E-03 omitted the full `CHANGELOG.md` heading anchor. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Scope` to cite completed backlog `78jay-rew16` (`57kiy-mew14` retired `not-executed`), changed E-01 fallback to `f"{comp_path.rstrip('/')}/records/"`, and added the full `CHANGELOG.md` heading anchor in E-03. Recommendation strength: strong. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | How should E-02/V-02 capture the red-phase failure against unmodified `install_wizard.py` without `git worktree add`? | Run the new test module before editing `install_wizard.py`, or extract a read-only `git archive <base>` snapshot into a temp directory if already edited | Keep `git worktree add --detach` (rejected: mutates shared `.git/worktrees` and fails in hardened lane sandboxes) or drop the red-phase proof (rejected: weakens test sensitivity proof) | `agent_workflows/host_sandbox_profile.py:20-26`, `AGENTS.md` shared-checkout rules | yes |

### Proofreading

Checked the complete revised plan against all 12 numbered requirements of `.aw/system/workflows/technical-writing/technical-writing.md`, including requirement 12 (the Mermaid flowchart in `## Proposed changes` matches the text).

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Scope` | Cited `57kiy-mew14` as owning `config_project` preview | Cites completed backlog `78jay-rew16` (commit `2c0a0fe21`; `57kiy-mew14` retired `not-executed`) and names `tests/test_install_wizard_companion_preview.py` | PR-003 |
| `E-01` | Fallback `f"{comp_path}/records/"` | Fallback `f"{comp_path.rstrip('/')}/records/"` | PR-003 |
| `E-02`, `V-02` | Used `git worktree add --detach` + `git worktree remove` for base-commit run | Uses pre-edit run or read-only `git archive <base>` snapshot in a temp directory | PR-002 |
| `E-03` | Cited `## 2.0.0 (pending)` only | Adds full heading anchor `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` | PR-003; Section 11.1 |
| `## Approval and execution gate` | One-sentence gate unconditionally demanding `aw ipd finalize 83wec-zaf58` | Complete execution contract with approval/open-questions, `--scope-reason`/`--scope-ack` fence, honesty rule, path-scoped commit and never-push, and conditional runner/standalone finalize ownership | PR-001 |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
