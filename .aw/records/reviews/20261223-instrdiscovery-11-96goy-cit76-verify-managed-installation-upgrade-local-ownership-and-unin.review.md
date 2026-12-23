---
subject: 96goy-cit76
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/96goy-cit76.jsonl; use `aw show 96goy-cit76`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 96goy-cit76

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `E-01` (1)-(2) | Single 230-word run-on item; omitted `register=False` / `AW_HOME` isolation, `@pytest.mark.core` per-scenario test splitting, `doctor.probe_installed_doc_references`, R1/A2 alignment; hardcoded `36.8 KiB` baseline and had 2 broken backticked manifest-key citations | Split into 8 concise sub-bullets (a)-(h); added `register=False` + `AW_HOME`/`HOME` isolation, per-scenario `@pytest.mark.core` methods under 2.0 s, `doctor.probe_installed_doc_references`, dynamic `baseline_control.json` loading (37,865 bytes at 2026-12-23 review time), and clean `manifest.Manifest.mark_declined` / `engine.NATIVE_AGENT_FILES` wording | Prevents mutating host `$AW_HOME/config/registry.json`, fixes broken citations, eliminates stale byte figure, and improves readability (`PR-002`, `PR-003`, `PR-004`) |
| `E-02` (1)-(3) | Said `"Inspect runner prompt builders"` without naming callable builders or behavioral-only P16 enforcement | Named real callable builders (`runner_shared.build_prompt`, `build_review_prompt`, `build_verifier_prompt`, `ipd_authoring.build_skeleton`), required behavioral output assertions per `GUIDING_PRINCIPLES.md#16. Test outcomes and behavior, never code structure or text`, and required `@pytest.mark.core` / `0 unlisted slow tests` | Prevents P16 code-pinning violations and slow-test failures (`PR-002`) |
| `## Project conventions discovered (Step 0)`, `## Findings` (`F-01`..`F-02`), `## Scope check`, `## Required tests / validation`, `V-01`..`V-02` | `F-01` had 2 broken backticked manifest-key citations; `Scope check` used `"stop and report"` scope wording; `Required tests` and `V-02` omitted `tests/test_installer.py` | Repaired `F-01` citations, documented `register=False` in `F-02` and `Project conventions`, replaced `"stop and report"` with `--scope-reason` / `aw backlog new` guidance, and aligned `Required tests` and `V-02` with `tests/test_installer.py` and `tests/test_section_consent.py` | Fixes unresolved citations, conforms scope wording to 2026-09-01 ruling, and aligns validation commands (`PR-001`, `PR-002`, `PR-003`, `PR-004`) |
| `## Approval and execution gate` | Omitted open-questions status, scope fence, pasted-output honesty rule, and isolated-worktree path-scoped commit/never-push; unconditionally directed `aw ipd finalize 96goy-cit76` | Added complete five-element execution contract naming `tests/test_instrdiscovery_install_upgrade.py`, 2026-09-01 `--scope-reason`/`--scope-ack` wording, hard-MUST pasted-output rule, path-scoped `aw commit`/never-push, and conditional runner/executor `aw ipd finalize` ownership | Conforms gate to `.aw/records/plans/README.md` and `steps/s7-finalize.md` (`PR-001`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step T

- Checked: `aw show 96goy-cit76`, `.aw/records/meta/96goy-cit76.jsonl`, `.aw/records/plans/pending/20261221-instrdiscovery-11-96goy-cit76-verify-managed-installation-upgrade-local-ownership-and-unin.ipd.md` (2 `E-*` items, 2 task groups, 1 `scope_paths` entry, no `.spec.md` edits), and Set `instrdiscovery` siblings (`80hup-nib34`, `44zaw-pav94`, `60rub-foq30`, `33qap-xaz73`, `97zud-mew53`).

1. No: adds only `tests/test_instrdiscovery_install_upgrade.py` without modifying specs, CLI contracts, or runtime code.
2. No: modifies no guarded security, commit, worktree-isolation, or sandbox module.
3. No: bounded to 2 `E-*` items across 2 task groups and 1 test file.
4. Yes: `scope_paths` explicitly lists `tests/test_instrdiscovery_install_upgrade.py`.
5. Yes: omitting `register=False` pollutes the host's `$AW_HOME/config/registry.json`, and weak upgrade/non-bloat coverage or unlisted slow tests would break bare `pytest` or undermine acceptance item A4 relied on by Orders 13 and 14.

Assigned tier: `standard`.

### Step R1

- Checked: `aw check citations .aw/records/plans/pending/20261221-instrdiscovery-11-96goy-cit76-verify-managed-installation-upgrade-local-ownership-and-unin.ipd.md` (found 4 unresolved citations pre-edit for backticked `AGENTS.md` section-key literals; re-checked post-edit with 0 unresolved across plan and review record), `agent_workflows/engine.py` (`install_into_repo`, `update_agents_pointer`, `merge_aw_block`, `_apply_section_consent`, `uninstall_repo`, `NATIVE_AGENT_FILES`), `agent_workflows/manifest.py::Manifest.mark_declined`, `agent_workflows/reporting_contract.py::shim_pointer_line`, `agent_workflows/runner_shared.py` (`build_prompt`, `build_review_prompt`, `build_verifier_prompt`), `agent_workflows/ipd_authoring.py::build_skeleton`, `tests/test_section_consent.py`, and backlog `40web-nos22` R3/A4.
- Caught `install_into_repo` default `register=True` host mutation (`PR-002`) and 4 broken citations plus stale `36.8 KiB` constant (`PR-003`).

### Step R2

- Checked: `E-01`..`E-02` to `V-01`..`V-02` 1:1 bijection, `scope_paths` (1 file, unchanged), `item_dependencies: executed:44zaw-pav94, executed:80hup-nib34` (guarantees both the frozen baseline control and the compacted 8 KiB block exist before execution), `from_backlog: 40web-nos22`, `blocks_release: next`, `priority: high`, `work_kind: bug`, `aw ipd lint --phase author --agent` (clean, exit 0, 0 findings), `IPD-Q502` (no disguised human preconditions; no `attended: required` needed), durable carrier in `## Deferred / out of scope (with reason)` (`60rub-foq30` resolves to pending plan), and `## Approval and execution gate` execution contract.
- Repaired missing execution-contract elements, unconditional `aw ipd finalize`, and `"stop and report"` scope phrasing (`PR-001`).

### Step R3

- Checked: full security and privacy rubric over test isolation (passing `register=False` and isolating `AW_HOME`/`HOME` so tests never write temp paths to host `$AW_HOME/config/registry.json`), preserving local user-owned instruction bytes during upgrades and uninstalls, honoring prior section opt-out tombstones, and never creating absent native files (`CLAUDE.md`, `GEMINI.md`).

### Step R4

- Checked: correctness and data integrity (all eight R3 install/upgrade/ownership/opt-out/native/uninstall scenarios plus `doctor.probe_installed_doc_references`, R1 trailing-newline boundary, and A2 alignment), architecture and KISS (reusing in-process `engine.py`, `manifest.py`, `runner_shared.py`, `ipd_authoring.py`, and `baseline_control.json`), anti-regression and domain invariants (behavioral non-bloat verification of shims, runner prompts, and IPD scaffolds per `GUIDING_PRINCIPLES.md#16. Test outcomes and behavior, never code structure or text`), testing and verification (one `@pytest.mark.core` test method per scenario `< 2.0 s`, `0 unlisted slow tests`, plus `tests/test_installer.py` and `tests/test_section_consent.py`), right-sizing (2 focused E-items, 1 scope path), Mermaid diagram alignment (`technical-writing.md` requirement 12), and `## Spec / documentation sync` (accurate and verified).

### Step S5

- Checked: `## Open questions` (none pre-existing), `IPD-Q502` disguised preconditions (none), and gating findings (`PR-001`..`PR-004` all carry Low remediation risk and are `FIXED` in place; zero unfixed `HIGH` or `BLOCKER` findings remain; zero self-resolved open questions requiring a `### Decisions` row).

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | UNDER-SCOPE | R2 / S7 execution contract and scope-fence wording | `.aw/records/plans/pending/20261221-instrdiscovery-11-96goy-cit76-verify-managed-installation-upgrade-local-ownership-and-unin.ipd.md#Approval and execution gate`, `#Scope check` | Gate omitted four mandatory execution-contract elements (open-questions status, scope fence with 2026-09-01 `--scope-reason`/`--scope-ack` wording, pasted-output honesty rule, and isolated-worktree path-scoped commit/never-push) and unconditionally directed `aw ipd finalize 96goy-cit76`; `## Scope check` also contained `"stop and report"` scope phrasing conflicting with the 2026-09-01 ruling. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added the complete five-element execution contract to `## Approval and execution gate` and updated `## Scope check` to direct `--scope-reason` at finalize or `aw backlog new` for any discovered defect (recommendation strength: very strong). |
| PR-002 | HIGH | IN-SCOPE | R1 / R3 / R4 host-registry isolation, P16 behavioral tests, and slow-test guard | `agent_workflows/engine.py::install_into_repo:10077`; `GUIDING_PRINCIPLES.md#16. Test outcomes and behavior, never code structure or text`; `.aw/records/plans/pending/20261221-instrdiscovery-11-96goy-cit76-verify-managed-installation-upgrade-local-ownership-and-unin.ipd.md` `E-01`, `E-02` | `E-01` omitted `register=False` and `AW_HOME`/`HOME` isolation on `install_into_repo` (whose default `register=True` writes temporary test paths into `$AW_HOME/config/registry.json`), omitted per-scenario `@pytest.mark.core` method splitting (`< 2.0 s`) and `doctor.probe_installed_doc_references`, and `E-02` (2) said `"Inspect runner prompt builders"` without naming callable builders or forbidding P16 source inspection. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Required `register=False` + isolated `AW_HOME`/`HOME`, one `@pytest.mark.core` method per scenario (`0 unlisted slow tests`), `doctor.probe_installed_doc_references`, and direct behavioral calls to `runner_shared.build_prompt`, `build_review_prompt`, `build_verifier_prompt`, and `ipd_authoring.build_skeleton` (recommendation strength: very strong). |
| PR-003 | MEDIUM | IN-SCOPE | R1 citations, stale `36.8 KiB` figure, and R1/A2 alignment | `.aw/records/plans/pending/20261221-instrdiscovery-11-96goy-cit76-verify-managed-installation-upgrade-local-ownership-and-unin.ipd.md` `E-01`, `F-01` | `aw check citations` flagged 4 unresolved citations for backticked `AGENTS.md` section-key literals (`E-01` and `F-01`); `E-01` (2)(b) hardcoded `"frozen 36.8 KiB baseline"` instead of loading `baseline_control.json` (37,865 bytes at 2026-12-23 review time); and `E-01` (2)(a)/(b) omitted R1 trailing-newline exclusion and A2 exception alignment. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Rewrote section-key references without triggering broken heading citations, loaded `managed_blocks["aw"]` dynamically from `baseline_control.json`, aligned R1/A2 byte checks, and cited `manifest.Manifest.mark_declined` and `engine.NATIVE_AGENT_FILES` (recommendation strength: strong). |
| PR-004 | LOW | IN-SCOPE | Check P technical writing and validation alignment | `.aw/records/plans/pending/20261221-instrdiscovery-11-96goy-cit76-verify-managed-installation-upgrade-local-ownership-and-unin.ipd.md` `E-01`, `## Required tests / validation`, `V-02` | `E-01` (2) was a 230-word run-on paragraph combining all eight lifecycle scenarios (`technical-writing.md` requirement 2), and `## Required tests / validation` and `V-02` omitted `tests/test_installer.py` required by `E-02` (3). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Broke `E-01` (2) into eight concise labeled sub-bullets (a)-(h) and aligned `## Required tests / validation` and `V-02` with `tests/test_installer.py` and `tests/test_section_consent.py` (recommendation strength: strong). |
