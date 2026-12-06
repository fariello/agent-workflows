---
subject: 50siz-wuf70
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/50siz-wuf70.jsonl; use aw show 50siz-wuf70; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 50siz-wuf70

## Round 1

This review ran at HEAD `ab5973dcf` in an isolated runner review-sweep lane worktree. The tracked plan at `.aw/records/plans/pending/20261117-installmore-02-50siz-wuf70-add-aw-install-more-opt-in-companion-installer-and-discovery.ipd.md` was committed and clean at turn start, so the pre-review snapshot commit was skipped unchanged. Before edits, `aw ipd lint --phase author --agent` returned `clean` (`exit: 0`, `2` non-blocking `info` `IPD-C802` advisories on the boilerplate validation rule), while `aw ipd lint --phase review-finalize --agent --verbose` exited `1` with error `check.ipd-uncarried-obligation` on both rows of `## Deferred / out of scope (with reason)`. Inspection against `agent_workflows/cli.py`, `agent_workflows/command_surface.py`, `agent_workflows/completion.py`, `agent_workflows/agent_schema.py`, `agent_workflows/result_types.py`, `agent_workflows/check_engine.py`, `pyproject.toml`, `.pre-commit-config.yaml`, `conftest.py`, `tests/test_command_surface_declarations.py`, `tests/test_exit_contract_conformance.py`, `tests/test_agent_surface_conformance.py`, `tests/test_completion.py`, `tests/test_installer.py`, `tests/test_cli.py`, and sibling plans `87wig-zuq82` / `14nep-vod52` produced findings PR-001..PR-005, all fixed in place.

### Proofreading

Checked `.aw/records/plans/pending/20261117-installmore-02-50siz-wuf70-add-aw-install-more-opt-in-companion-installer-and-discovery.ipd.md` against all 12 numbered requirements of `.aw/system/workflows/technical-writing/technical-writing.md` and `.aw/system/workflows/plan-review/steps/p-proofread.md`.

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| Front matter | `- Status: to-review`, missing `- Readiness:` / `- Review-Depth:`, `- Scope:` / `- Scope-Paths:` listed `tests/test_command_surface_declarations.py` as edited | Updated `- Status: reviewed` via `aw ipd set`, added `- Readiness: go-pending-approval` and `- Review-Depth: standard`, and scoped `test_command_surface_declarations.py` to execution validation rather than file edits | Step S7 front-matter requirements and accurate `- Scope-Paths:`. |
| Workflow history | `to-review` and `draft` lines only | Prepended `reviewed (aw set)` and `/plan-review` lines citing `APPROVE WITH REVISIONS APPLIED; PR-001..PR-005` and review record path | Step S7 newest-first history requirement. |
| E-01, Project conventions | Omitted `from __future__ import annotations`, Windows `.cmd` / whitespace-safe POSIX wrappers, `INSTALL_SENTINEL`, atomic writes, and symlink refusal | Added Python 3.9+ typing rules, `INSTALL_SENTINEL`, atomic writes, symlink refusal, `force=True` backup rules, and POSIX + Windows launcher generation | PR-002, PR-004, Compatibility / Security / Atomicity. |
| E-02, E-03, V-02, V-03 | Referenced non-existent `--quiet` flag, omitted `OutputContext` wiring and `agent_schema.redact_home_paths`, left `--bin-dir` without `more` and foreign collisions ambiguous, and had `V-03` contradict `E-03` on `--dry-run` | Removed `--quiet`, wired `context: OutputContext` and `redact_home_paths` + `render_guarded_jsonl_record`, added exit-2 validation and interactive/non-interactive foreign-collision rules, updated `_DESCRIPTIONS["install"]` / `targets` help, and fixed `V-03` to use a non-dry-run temp-repo install | PR-003, PR-004, References / CLI Contract / Internal Consistency. |
| E-04, E-05, Required tests, V-04, V-05 | Omitted `pytestmark = pytest.mark.core`, sub-2s timing, and direct `mypy` / `ruff` checks | Required `pytestmark = pytest.mark.core`, fast in-process calls, `test_agent_surface_conformance.py`, and direct `mypy` / `ruff check` / `ruff format --check` commands | PR-002, Core-tier and static-gate coverage. |
| Proposed changes diagram | Omitted exit-2 target/flag check, separate `--yes` vs interactive prompt paths, and foreign-file collision branch | Added exit-2 validation branch, split `--yes` vs interactive `[y/N]`, added foreign-file collision branch, and aligned `K` with human non-dry-run tip conditions | PR-003, PR-004, Technical Writing Standard Requirement 12(d)/(e). |
| Deferred / out of scope | Two rows with no durable carriers | Added `- Carrier-Declined:` with explicit rationale to both rows | PR-001, `check.ipd-uncarried-obligation` compliance. |
| Approval and execution gate | Single sentence without execution contract | Replaced with full execution contract (open questions, scope fence, safety stop, evidence honesty, path-scoped `aw commit`, conditional runner/hand-executor finalize) | PR-005, `steps/s7-finalize.md` execution-contract rules. |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | | | | | |

### Step T

1. Yes. Adds `--bin-dir` to `aw install`, defines `aw install more` target dispatch with interactive/`--yes`/`--dry-run`/`--agent`/`--json` behavior, adds `_install_more_tip`, and updates `CommandDeclaration(command="install")` in `agent_workflows/command_surface.py`.
2. No. Does not touch code guarding private data, commits, worktree isolation, or sandboxes.
3. No. Compact child plan with 5 execution items in 1 task group and 6 scope paths.
4. Yes. `- Scope-Paths:` lists `agent_workflows/install_more.py`, `agent_workflows/cli.py`, `agent_workflows/command_surface.py`, `tests/test_install_more.py`, `README.md`, and this plan file.
5. Yes. Clobbering a user's existing non-AW binary in `~/.local/bin`, breaking `aw install` / `aw install all`, emitting raw `/home/` paths in `--agent` records, or breaking Python 3.9 / Windows / core-tier gates would harm users or CI.

AW-TIER: standard

### Step R1

- Checked: `agent_workflows/cli.py` (`_DESCRIPTIONS["install"]`, `p_install`, `_run_install`, `_install_all`, `_completion_tip`, `_configure_completion`, `_confirm`, `_dispatch`), `agent_workflows/command_surface.py` (`CommandDeclaration(command="install")`), `agent_workflows/completion.py` (`INSTALL_SENTINEL`, `install_shell_completion`, `uninstall_shell_completion`, `installed_completion_state`), `agent_workflows/agent_schema.py` (`validate_agent_record`, `redact_home_paths`), `agent_workflows/result_types.py` (`select_output`, `OutputMode`, `OutputContext`), `agent_workflows/check_engine.py` (`evaluate_carrier_obligation`), `pyproject.toml`, `.pre-commit-config.yaml`, `conftest.py`, `README.md`, `tests/test_command_surface_declarations.py`, `tests/test_exit_contract_conformance.py`, `tests/test_agent_surface_conformance.py`, `tests/test_completion.py`, `tests/test_installer.py`, `tests/test_cli.py`, and sibling plans `87wig-zuq82` and `14nep-vod52`.
- Checked: Confirmed `p_install` and `common` in `agent_workflows/cli.py` define no `--quiet` flag, `_run_install` does not receive `context: OutputContext` in `_dispatch`, and `tests/test_command_surface_declarations.py` checks `find_undeclared_leaves` with no flag allowlist on `install`.

### Step R2

- Checked: 1:1 bijection between `E-01..E-05` and `V-01..V-05`; `- Scope-Paths:` completeness; `- Item-Dependencies: executed:14nep-vod52`; concrete pasted evidence in `V-01..V-05` (resolved `V-03` `--dry-run` contradiction); runtime-demonstration reachability (`install_more.*`, `aw install more`, `aw install <tmp_repo> --yes`); durable carriers on `## Deferred / out of scope` (`PR-001`); and full execution contract in `## Approval and execution gate` (`PR-005`).

### Step R3

- Checked: Security and privacy across trust boundaries: `INSTALL_SENTINEL` ownership checks, symlink refusal, atomic temp-file writes, `extra.name` path-component validation, non-directory `--bin-dir` refusal, foreign-file non-clobbering and backup policy (`PR-004`), `shlex.quote` on printed `export PATH` guidance, zero dotfile edits, and `agent_schema.redact_home_paths` on `--agent` JSONL output (`PR-003`).

### Step R4

- Checked: Engineering rubric, Python 3.9–3.14 and POSIX/Windows compatibility (`from __future__ import annotations`, POSIX whitespace-safe fallback, Windows `.cmd` wrapper), `@pytest.mark.core` tier selection in `tests/test_install_more.py` (`conftest.py::pytest_collection_modifyitems`), direct `mypy` / `ruff` checks in `E-05` / `V-05`, right-sizing (5 single-concern E-items, 6 Scope-Paths), and `README.md` dash-free prose rule.

### Step S5

- Checked: `50siz-wuf70` has no unresolved open questions (`OQ-*`) and all findings `PR-001..PR-005` are resolved cleanly from repository evidence with `Low` remediation risk and `Reversible: yes` decisions `D-1..D-5` recorded below.

### Pass 2

- Re-checked after Round 1 edits (Step S6 triggered by updating `- Scope-Paths:`, `E-01..E-05`, `V-01..V-05`, and the Mermaid flowchart): verified 1:1 `E-*`/`V-*` mapping, zero internal contradictions (`V-03` vs `E-03`, foreign-collision handling in `E-01`/`E-02`/`E-04`), Mermaid diagram alignment with `E-02`/`E-03`, and clean `aw ipd lint --phase review-finalize` disposition.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | Governance / Durable Carriers | `.aw/records/plans/pending/20261117-installmore-02-50siz-wuf70-add-aw-install-more-opt-in-companion-installer-and-discovery.ipd.md:97-100` (`## Deferred / out of scope (with reason)`) | `aw ipd lint --phase review-finalize` exited `1` with `check.ipd-uncarried-obligation` because both deferred bullets lacked `- Carrier:`, `- Carrier-Evidence:`, or `- Carrier-Declined:`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `- Carrier-Declined:` with explicit rationale to both deferred rows. Recommendation strength: strong. |
| PR-002 | HIGH | IN-SCOPE | Compatibility / Python 3.9+, Cross-Platform Launchers & Core Tier | `pyproject.toml:12`; `conftest.py::pytest_collection_modifyitems:130-161`; `.pre-commit-config.yaml:120-125`; `.aw/records/plans/pending/20261117-installmore-02-50siz-wuf70-add-aw-install-more-opt-in-companion-installer-and-discovery.ipd.md:36,51,56,141-146` | `E-01` used `Path \| None` without requiring `from __future__ import annotations` and omitted Windows `.cmd` / whitespace-safe POSIX wrapper handling; `E-04` omitted `pytestmark = pytest.mark.core`; `E-05`/`V-05` omitted direct `mypy` and `ruff` checks (`static-type-gate-commit` skips unstaged `--files`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added Python 3.9+ typing and POSIX/Windows launcher rules to `E-01`, `pytestmark = pytest.mark.core` to `E-04`, and direct `mypy`/`ruff` checks to `E-05`/`Required tests`/`V-05`. Recommendation strength: strong. |
| PR-003 | HIGH | IN-SCOPE | CLI Contract / `--quiet`, `--agent` Path Redaction & `V-03` Consistency | `agent_workflows/cli.py:1520-1543,1587-1691,20553`; `agent_workflows/agent_schema.py::validate_agent_record:358-375`; `.aw/records/plans/pending/20261117-installmore-02-50siz-wuf70-add-aw-install-more-opt-in-companion-installer-and-discovery.ipd.md:41,46,136` | `E-03` referenced a non-existent `--quiet` flag; `E-02` omitted wiring `OutputContext` into `_run_install` and redacting home paths via `agent_schema.redact_home_paths` in `--agent` records (which `validate_agent_record` rejects); `V-03` demanded `aw install --dry-run` tip output while `E-03` explicitly skips `--dry-run`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Removed `--quiet`, added `OutputContext` + `redact_home_paths` + `aw.agent/v1` outcome contract to `E-02`, added `_DESCRIPTIONS["install"]`/`targets` help updates to `E-03`, removed unneeded `test_command_surface_declarations.py` from `- Scope-Paths:`, and fixed `V-03` to use a non-dry-run temp-repo install. Recommendation strength: strong. |
| PR-004 | MEDIUM | IN-SCOPE | Security / Sentinel Ownership, Atomicity & Foreign-File Collisions | `agent_workflows/completion.py::install_shell_completion:1205-1283`; `.aw/records/plans/pending/20261117-installmore-02-50siz-wuf70-add-aw-install-more-opt-in-companion-installer-and-discovery.ipd.md:36,41,51` | `E-01` mentioned `force=False` and leaving foreign files untouched unless confirmed/forced, while `E-02` provided no foreign-file collision flow and `E-01` omitted `INSTALL_SENTINEL`, atomic temp-file writes, symlink refusal, `extra.name` validation, and `shlex.quote` on `PATH` output. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `INSTALL_SENTINEL`, atomic writes, symlink refusal, `extra.name`/dir validation, `shlex.quote` `PATH` tip, and interactive `[y/N]` backup vs non-interactive exit-1 collision handling across `E-01`, `E-02`, `E-04`, and the Mermaid flowchart. Recommendation strength: strong. |
| PR-005 | MEDIUM | IN-SCOPE | Governance / Execution Gate | `.aw/system/workflows/plan-review/steps/s7-finalize.md:31-46`; `.aw/records/plans/pending/20261117-installmore-02-50siz-wuf70-add-aw-install-more-opt-in-companion-installer-and-discovery.ipd.md:150-155` | `## Approval and execution gate` omitted the required execution-contract clauses and used an unconditional `aw ipd finalize` instruction. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced gate prose with the full execution contract and conditional runner/hand-executor `aw ipd finalize 50siz-wuf70` ownership. Recommendation strength: strong. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | Which durable carrier subfield should the two deferred bullets in `50siz-wuf70` carry? | `- Carrier-Declined:` with explicit rationale on both bullets. | File new backlog items for programmatic-only `uninstall_extra` follow-up and dotfile editing (dotfile editing is intentionally excluded by design; CLI uninstall is explicitly deferred until more extras exist). | `agent_workflows/check_engine.py::evaluate_carrier_obligation:10074-10190`; `agent_workflows/completion.py` | yes |
| D-2 | Should `tests/test_command_surface_declarations.py` remain in `- Scope-Paths:`? | Remove `tests/test_command_surface_declarations.py` from `- Scope-Paths:` (keeping it in `E-05`/`V-02` validation) and place the `--bin-dir` `legacy_flags` assertion in `tests/test_install_more.py`. | Keep `tests/test_command_surface_declarations.py` in `- Scope-Paths:` even though it has no `install` flag allowlist to edit (requiring `--scope-ack` at finalize). | `tests/test_command_surface_declarations.py:1-150` | yes |
| D-3 | How should `E-03` handle the non-existent `--quiet` flag and `V-03` tip verification? | Remove `--quiet` and skip `_install_more_tip` when `OutputMode.HUMAN` is inactive (`--agent`/`--json`) or `--dry-run` is set; validate with a non-dry-run temp-repo `aw install <tmp_repo> --yes` run in `V-03`. | Add a brand-new global `--quiet` flag to `aw install` (over-scope) or keep the `--dry-run` contradiction in `V-03`. | `agent_workflows/cli.py:1488-1691,9583-9610`; `agent_workflows/result_types.py::select_output:66-150` | yes |
| D-4 | How should `install_more` handle foreign non-AW files at the target launcher path without adding a new `--force` CLI flag? | Embed `INSTALL_SENTINEL` in AW-managed launchers, refuse foreign files/symlinks by default in `install_extra` (`force=False`) and `uninstall_extra`, prompt `[y/N]` interactively in `aw install more` to back up (`*.bak`) and replace, and exit `1` without touching foreign files non-interactively. | Overwrite foreign files silently (data loss) or add an unrequested `--force` CLI flag to `p_install`. | `agent_workflows/completion.py::install_shell_completion:1205-1283`; `steps/r3-security.md` | yes |
| D-5 | How should `aw install more --agent` represent user bin and launcher paths in `aw.agent/v1` records? | Pass all home/user paths through `agent_schema.redact_home_paths` before emitting via `agent_schema.render_guarded_jsonl_record`. | Emit raw `Path.home()` strings (fails `agent_schema.validate_agent_record` with `Unsanitized absolute home path`). | `agent_workflows/agent_schema.py::validate_agent_record:358-375`, `redact_home_paths:168-188` | yes |


## Round 2

Re-reviewed at HEAD `33c4f41c0` in an isolated runner review-sweep lane worktree (non-interactive) after `14nep-vod52` (Order 01) reached `executed`, the 2026-11-27 `agy-quota` addition, `aw migrate metadata` (`5079765c0`), and stale-review demotion (`approved -> to-review`). The plan was committed and clean before edits, so no pre-review snapshot was taken. Before edits, `aw ipd lint --phase author --agent` returned `clean` (`exit: 0`, 3 `info` advisories: 1 `IPD-Z603` on `E-05` and 2 `IPD-C802` em dashes on the validation-state rule); after edits, `aw ipd lint --phase review-finalize --agent` returned `clean` (`exit: 0`, 0 errors, 0 warnings, 1 `info` `IPD-Z603`). Re-verified against `agent_workflows/gemini_quota.py` (`build_parser`, `main`), `agent_workflows/cli.py` (`_DESCRIPTIONS["install"]`, `p_install`, `_run_install`, `_install_all`, `_completion_tip`, `_dispatch`), `agent_workflows/command_surface.py` (`CommandDeclaration(command="install")`), `agent_workflows/agent_schema.py` (`VALID_OUTCOMES`, `validate_agent_record`, `redact_home_paths`, `render_guarded_jsonl_record`), `agent_workflows/completion.py`, `pyproject.toml`, `.pre-commit-config.yaml`, `conftest.py`, `README.md`, `tests/test_command_surface_declarations.py`, `tests/test_exit_contract_conformance.py`, `tests/test_agent_surface_conformance.py`, `tests/test_completion.py`, and Set `installmore` orchestrator `87wig-zuq82`.

`AW-TIER: standard`
`AW-REVIEW: DONE`

### Proofreading

Checked `.aw/records/plans/pending/20261117-installmore-02-50siz-wuf70-add-aw-install-more-opt-in-companion-installer-and-discovery.ipd.md` against all 12 numbered requirements of `.aw/system/workflows/technical-writing/technical-writing.md` and `.aw/system/workflows/plan-review/steps/p-proofread.md`.

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| E-01 | Hardcoded `agent_workflows.gemini_quota:main` in launcher template, checked only whitespace for POSIX `#!` fallback, omitted `extra.module`/`entrypoint` validation and shared Windows/POSIX launcher path helper | Validate `extra.module`/`extra.entrypoint` as Python identifiers, share `_launcher_path(bin_dir, name)`, render launchers dynamically from `extra.module`/`extra.entrypoint`, trigger `#!/bin/sh` fallback on whitespace or `len(sys.executable) > 120`, forbid `bin_dir` creation on `dry_run=True`, and define `has_uninstalled_extras` via `is_extra_installed`/`is_foreign_extra` | PR-203 |
| E-02 | Refusal list omitted `--migrate`, `--source`, `--no-backup`, `--no-prune`, and `--completion`; omitted stdout hygiene for `--agent`/`--json` and exact exit-1/exit-2 `aw.agent/v1` record fields | Added all five repo-only `p_install` flags to exit-2 refusal, required zero human stdout prose in `--agent`/`--json` modes (carrying `on_path`/`path_hint` in payload), and specified exact `aw.agent/v1` fields for exit `0`/`1`/`2` and `InstallMoreError` | PR-201, PR-202 |
| E-03, E-04 | `_install_all` lacked `context: OutputContext | None = None`; `_install_more_tip` tests did not isolate `XDG_BIN_HOME` | Forward `context` into `_install_all`, isolate `XDG_BIN_HOME` in `tests/test_install_more.py`, and cover `--migrate`/`--source`/`--completion` exit-2 and all `--agent` exit-code envelopes | PR-201, PR-202, PR-204 |
| E-05, V-05 | Required manual staging before `pre-commit run --files ...` and omitted `aw commit 50siz-wuf70` | Run `pre-commit run --files` on modified files directly, commit only modified `scope_paths` work files via `aw commit 50siz-wuf70` (which runs staged hooks including `static-type-gate-commit`), and require `git show --stat` in `V-05` | PR-204 |
| Validation-state rule, Approval and execution gate | Two em dashes (`IPD-C802`), legacy `- Item-Dependencies:` / `- Scope-Paths:` bullets | Replaced em dashes with parentheses, updated gate to metadata-v2 field names (`status: approved`, `item_dependencies`, `scope_paths` inspected via `aw show 50siz-wuf70`), and noted `executed:14nep-vod52` is satisfied on disk | PR-205 |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

1. Yes: adds `--bin-dir` to `aw install`, wires `aw install more` target dispatch with interactive/`--yes`/`--dry-run`/`--agent`/`--json` surfaces, adds `_install_more_tip`, and updates `CommandDeclaration(command="install")` in `agent_workflows/command_surface.py`.
2. No: does not touch leak sanitizer, commit helper, worktree isolation, merge lock, or sandbox modules.
3. No: 5 E-items in 1 task group, 6 `scope_paths` entries (5 work files plus the plan itself).
4. Yes: `scope_paths` (via `aw show 50siz-wuf70`) lists `agent_workflows/install_more.py`, `agent_workflows/cli.py`, `agent_workflows/command_surface.py`, `tests/test_install_more.py`, `README.md`, and the plan file; no `.spec.md` path.
5. Yes: clobbering a user's non-AW binary in `~/.local/bin`, corrupting `--agent`/`--json` stdout, silently ignoring repo-only flags on `aw install more`, or breaking Python 3.9/Windows/core-tier gates would cause user harm or CI regressions.

Tier: standard.

### Step R1

- Checked: `agent_workflows/gemini_quota.py` (`build_parser`, `main(argv=None) -> int`, `if __name__ == "__main__": sys.exit(main())`) is already shipped by executed plan `14nep-vod52`.
- Checked: `agent_workflows/cli.py` (`p_install` lines 1774-1878, `_DESCRIPTIONS["install"]`, `_run_install`, `_install_all`, `_completion_tip`, `_dispatch`), `agent_workflows/command_surface.py` (`CommandDeclaration(command="install")` lines 759-783), `agent_workflows/agent_schema.py` (`VALID_OUTCOMES`, `validate_agent_record`, `redact_home_paths`, `render_guarded_jsonl_record`), `agent_workflows/completion.py` (dynamically inspects `cli._build_parser()`, no static flag list to update), `conftest.py::pytest_collection_modifyitems` (confirms bare `python3 -m pytest` still selects `@pytest.mark.core`), `.pre-commit-config.yaml`, `pyproject.toml`, and `README.md`.
- Found five repo-only flags on `p_install` (including `--migrate`, added after Round 1) missing from `E-02`'s exit-2 refusal list (PR-201), `_install_all` missing `context` parameter (PR-204), and post-metadata-v2 bullet wording drift (PR-205).

### Step R2

- Checked: 1:1 bijection between `E-01..E-05` and `V-01..V-05`; `scope_paths` covers all 5 modified work files; `item_dependencies` (`executed:14nep-vod52`) is already satisfied in `.aw/records/plans/executed/`; both deferred items carry `- Carrier-Declined:`; `V-01..V-05` demand concrete pasted outputs with no hardcoded mutable counts or test counts; execution contract is complete.
- Found `E-05` omitted the `aw commit 50siz-wuf70` step and instructed manual pre-staging before `pre-commit run` (which conflicts with `aw commit`'s index-snapshot contract) (PR-204).

### Step R3

- Checked: `INSTALL_SENTINEL` ownership check, symlink refusal, atomic `mkstemp` + `chmod` + `os.replace`, `extra.name` path-component validation plus new `extra.module`/`extra.entrypoint` identifier validation before template interpolation (PR-203), non-directory `--bin-dir` refusal with exit `2`, foreign-file non-clobbering and backup policy, `shlex.quote` on `PATH` guidance, zero dotfile edits, and `agent_schema.redact_home_paths` on every path/error field in `--agent` records (PR-202).

### Step R4

- Checked: A/C — dynamic `extra.module`/`extra.entrypoint` launcher rendering, Linux >120-char `#!` shebang fallback, shared Windows/POSIX `_launcher_path`, and `dry_run=True` no-mkdir guarantee (PR-203); strict `--agent`/`--json` stdout hygiene and exit-code outcome parity (PR-202).
- Checked: D/E — `XDG_BIN_HOME` isolation for deterministic `_install_more_tip` tests (PR-204), `pytestmark = pytest.mark.core`, zero `inspect`/`ast` tests, conformance test coverage.
- Checked: F/Right-sizing — 5 cohesive E-items across 5 work files (`IPD-Z603` info advisory on `E-05` reflects explicit validation commands, not multi-concern bundling). Spec/doc sync (`README.md` dash-free user prose) is truthful.

### Step R7

- Checked: Set `installmore` orchestrator `87wig-zuq82` (`.aw/records/plans/pending/20261117-installmore-00-87wig-zuq82-package-gemini-quota-and-add-opt-in-aw-install-more-with-dis.ipd.md`) and executed child `14nep-vod52` (`.aw/records/plans/executed/20261117-installmore-01-14nep-vod52-add-gemini-quota-cli-module-and-behavioral-tests-to-agent-wo.ipd.md`). `14nep-vod52` is already `executed` and delivers `agent_workflows/gemini_quota.py` + `tests/test_gemini_quota.py`, matching `50siz-wuf70`'s `item_dependencies` (`executed:14nep-vod52`). Non-blocking cross-plan note: `87wig-zuq82` Completion criteria (line 48) still mentions only `gemini-quota` while `50siz-wuf70` was updated on 2026-11-27 to install both `gemini-quota` and its `agy-quota` alias; `87wig-zuq82` is out of scope for this review turn and will catch that wording when `87wig-zuq82` itself is reviewed.

### Step S5

- Checked: no open questions (`OQ-*`) exist and no human decision is needed. All Round 2 findings (`PR-201..PR-205`) have Low Remediation Risk and were fixed in place.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-201 | HIGH | IN-SCOPE | R1 / CLI flag contract | `agent_workflows/cli.py:1785-1878` (`p_install`); `50siz-wuf70` `E-02` bullet 2 | `E-02`'s exit-2 repo-only flag refusal list for `aw install more` omitted five repo-only flags registered on `p_install`: `--migrate` (added after Round 1 at `cli.py:1859-1863`), `--source`, `--no-backup`, `--no-prune`, and `--completion`. Passing them with `aw install more` would silently ignore them instead of failing closed with exit `2`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `--source`, `--no-backup`, `--no-prune`, `--completion`, and `--migrate` to `E-02`'s exit-2 refusal list and expanded `E-04` to test them (recommendation strength: very strong). |
| PR-202 | HIGH | IN-SCOPE | R1 / Agent & JSON stdout contract | `agent_workflows/agent_schema.py:30-60,281-375` (`VALID_OUTCOMES`, `validate_agent_record`); `50siz-wuf70` `E-02` bullet 3 | `E-02` did not suppress human `PATH` warnings or `term.status` output on stdout during `--agent`/`--json`, did not specify valid `aw.agent/v1` `kind="result"` fields for exit-1 unconfirmed/collision refusals, and did not specify exit-2 `kind="error"` handling when `resolve_bin_dir` raises `InstallMoreError`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Required zero human stdout prose in `--agent`/`--json` modes (moving `on_path`/`path_hint` into structured output), specified exact `aw.agent/v1` fields for exit `0`/`1`/`2` and `InstallMoreError`, and added test coverage for all envelopes in `E-04` (recommendation strength: very strong). |
| PR-203 | MEDIUM | IN-SCOPE | A / C / R3 launcher safety & extensibility | `50siz-wuf70` `E-01` bullets 1-3; `agent_workflows/gemini_quota.py:2299` (`main`) | `E-01` hardcoded `agent_workflows.gemini_quota:main` in generated launchers instead of using `extra.module`/`extra.entrypoint`, omitted identifier validation on `extra.module`/`extra.entrypoint`, did not guard Linux's 127-byte `#!` shebang limit (`BINPRM_BUF_SIZE`) for long virtualenv paths, and did not specify a shared Windows/POSIX launcher-path helper across install/status/uninstall. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01` to validate `extra.module`/`extra.entrypoint` as Python identifiers, share `_launcher_path(bin_dir, name)`, render launchers from `extra.module`/`extra.entrypoint`, fall back to `#!/bin/sh` on whitespace or `len(sys.executable) > 120`, keep `dry_run=True` read-only on `bin_dir`, and align `has_uninstalled_extras` (recommendation strength: strong). |
| PR-204 | MEDIUM | IN-SCOPE | R2 / E wiring, test isolation & commit contract | `agent_workflows/cli.py:9741,10198` (`_run_install`, `_install_all`); `.pre-commit-config.yaml:115-128`; `50siz-wuf70` `E-03`, `E-04`, `E-05`, `V-05` | `_install_all` lacks a `context` parameter to pass to `_install_more_tip`; `_install_more_tip` tests did not require isolating `XDG_BIN_HOME` from the host's `~/.local/bin`; and `E-05` instructed manual staging before `pre-commit run` while omitting `aw commit 50siz-wuf70` (manual pre-staging conflicts with `aw commit`'s index-snapshot contract). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-03` to pass `context` into `_install_all`, updated `E-04` to require `XDG_BIN_HOME` isolation, and updated `E-05`/`V-05` to run `pre-commit run --files` without pre-staging and finish with `aw commit 50siz-wuf70 -- ...` and `git show --stat` (recommendation strength: strong). |
| PR-205 | LOW | IN-SCOPE | R1 / R7 metadata-v2 & `IPD-C802` | Commit `5079765c0` (`aw migrate metadata`); `aw show 50siz-wuf70`; `50siz-wuf70` lines 137, 170-171 | `Approval and execution gate` still referenced retired legacy bullets (`- Item-Dependencies:`, `- Scope-Paths:`), and line 137 carried two em dashes triggering `IPD-C802`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated gate wording to metadata-v2 field names (`status: approved`, `item_dependencies`, `scope_paths`), noted `executed:14nep-vod52` is already satisfied, and replaced the two em dashes on line 137 with parentheses (recommendation strength: strong). |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | How should `aw install more` handle repo-only `p_install` flags including `--migrate`, `--source`, `--no-backup`, `--no-prune`, and `--completion`? | Refuse all of them with exit `2` (`kind="error"`, `outcome="cannot-run"` under `--agent`). | Silently ignore unrecognized/repo-only flags on `aw install more` (rejected: violates fail-closed CLI contract and surprises users expecting `--migrate` or `--completion` to run). | `agent_workflows/cli.py:1785-1878` (`p_install`); `agent_workflows/command_surface.py:759-783` (`exit_contract=(0, 1, 2)`) | yes |
| D-2 | When should POSIX launchers fall back from `#!<sys.executable>` to `#!/bin/sh` `exec`? | Whenever `sys.executable` contains whitespace or exceeds 120 characters. | Whitespace only (rejected: deep worktree/CI virtualenvs routinely exceed Linux's 127-byte `BINPRM_BUF_SIZE` shebang limit and fail with `ENOEXEC`). | POSIX/Linux kernel `BINPRM_BUF_SIZE` shebang limit; `50siz-wuf70` `E-01` | yes |
| D-3 | Review tier for Round 2 | standard | simple (rejected: adds public CLI flag/subcommand surface, updates `command_surface.py`, and writes into user bin directories). | Step T answers (1 Yes, 2 No, 3 No, 4 Yes, 5 Yes) | yes |
