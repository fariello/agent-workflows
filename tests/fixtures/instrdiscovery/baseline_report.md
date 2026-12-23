# Startup Instruction Baseline Report (Set `instrdiscovery`, Order 01)

This report freezes the pre-reduction startup instruction baseline for Agent Workflows (AW) under backlog `40web-nos22` (requirements R1 and A1) and Implementation Plan Document (IPD) `80hup-nib34`. Every byte measurement in this report comes from `agent_workflows/walktest_baseline.py` and matches the machine-readable control snapshot in `tests/fixtures/instrdiscovery/baseline_control.json`.

## 1. Environment, Checkout State, and Historical Recheck

### 1.1 Checkout, package version, and default install options

| Property | Measured value |
| --- | --- |
| Git commit | `a4b04574fd11bdea404646005b1f65ec21345b2a` |
| AW version (`agent_workflows/versioning.py::resolve_version`) | `1.3.0rc2.dev17733+ga4b04574f` |
| Resolved target layout (`agent_workflows/engine.py::resolve_target_layout`) | `aw` |
| Repository delivery mode (`.aw/config/project.json`) | `tracked` (`preset: private-target`, `role: target`, `records_backend: repository`) |
| Repository enabled hosts (`.aw/config/project.json`) | `opencode`, `claude`, `antigravity` |
| `engine.install_into_repo` defaults | `dry_run=False`, `backup=True`, `prune=True`, `yes=False`, `no_color=False`, `target_layout=None` (resolves to `aw` for fresh repos), `federation_name=None`, `register=True` |

### 1.2 Observed host CLI versions

Host probes ran with fixed argument lists (`<binary> --version`), `shell=False`, and a 3.0-second timeout without modifying host state.

| Host CLI | Status | Observed version | Exit code |
| --- | --- | --- | ---: |
| `codex` | `ok` | `codex-cli 0.180.0` | 0 |
| `opencode` | `ok` | `opencode v2.5.1` | 0 |
| `agy` | `ok` | `1.6.3` | 0 |
| `claude` | `ok` | `2.1.310 (Claude Code)` | 0 |
| `gemini` | `ok` | `0.58.0` | 0 |
| `kiro` | `not_found` | unavailable | n/a |

### 1.3 Root, nested, and host configuration paths

- Root instruction files present in this checkout: `AGENTS.md` (56,756 UTF-8 bytes) and `GEMINI.md` (2,713 UTF-8 bytes). `AGENTS.override.md` and `CLAUDE.md` are absent at the repository root.
- Nested instruction files in tracked workspace directories (excluding `.git` and `.aw`): none (`[]`).
- AW quickstart files present: `.aw/AGENT_QUICKSTART.md` (9,198 bytes) and `.aw/QUICKSTART.md` (5,653 bytes).
- Native mirror candidates defined by `agent_workflows/engine.py::NATIVE_AGENT_FILES`: `CLAUDE.md`, `GEMINI.md`.
- Command shim directories defined by `agent_workflows/engine.py::COMMAND_SHIM_DIRS`: `.opencode/commands` (27 Markdown files, 22,761 bytes total) and `.claude/commands` (27 Markdown files, 24,829 bytes total).
- Shared agent skill directory: `.agents/skills` (64 `SKILL.md` files totaling 72,611 bytes; 128 Markdown files totaling 84,809 bytes).
- Host configuration path existence (existence-only check; private configuration contents were not read):
  - Present files: `$HOME/.codex/config.toml`, `$HOME/.config/opencode/opencode.json`, `$HOME/.claude/settings.json`, `$HOME/.gemini/GEMINI.md`.
  - Present directories: `$HOME/.kiro/settings`.
  - Absent paths: `$HOME/.codex/AGENTS.md`, `$HOME/.codex/AGENTS.override.md`, `$HOME/.config/opencode/AGENTS.md`, `$HOME/.claude/CLAUDE.md`, `$HOME/.gemini/antigravity/config.json`.
  - Tracked repository configuration files: `.aw/config/project.json`, `.aw/config/config.json`, `.aw/system/managed-sections.json`.

### 1.4 Historical assumption recheck against `b8fad49b`

Backlog `40web-nos22` recorded measurements from commit `b8fad49bf7f936de1d425e674cc0afef6c57b46c`. Rechecking those numbers against the current pre-reduction checkout (`a4b04574fd11bdea404646005b1f65ec21345b2a`) confirms that the managed block grew further rather than shrinking:

| Metric (UTF-8 bytes, LF) | Historical `b8fad49b` | Current `a4b04574` | Delta |
| --- | ---: | ---: | ---: |
| Whole `AGENTS.md` | 53,832 | 56,756 | +2,924 |
| `aw:block` (outer markers included, trailing LF excluded) | 36,802 | 37,865 | +1,063 |
| `aw:pointer` parsed body | 34,241 | 35,304 | +1,063 |
| `aw:reporting` parsed body (`reporting_contract.contract_text()` is 2,482 bytes with trailing LF) | 2,481 | 2,481 | 0 |
| Marker and separator overhead (against parsed bodies / against `contract_text()`) | 80 / 79 | 80 / 79 | 0 |
| `aw:pointer` `###` subsection count (`aw` layout) | 16 | 17 | +1 |
| User-owned bytes outside `aw:block` | 17,030 | 18,891 | +1,861 |
| Excess of `aw:block` alone above 32,768-byte default Codex limit | +4,034 | +5,097 | +1,063 |

Key changes verified since `b8fad49b`:

1. One new `###` subsection was added to `agent_workflows/engine.py::agents_pointer_prose`: `### Read a records tree's README before editing` (615 bytes with separator), alongside updates inside existing pointer prose totaling +1,063 bytes.
2. Repo-local text below `<!-- /aw:block -->` grew by +1,861 bytes (including updated wall-time budget and core-tier rules).
3. Two inline mentions of `<!-- /aw:block -->` appear inside repo-local prose below the real closing marker. Because `agent_workflows/engine.py::parse_aw_block` matches markers only on standalone lines via `AwCommentStyle.match_body`, raw byte measurement must match standalone lines rather than substring searches.

### 1.5 Existing working tests covering related requirements

Later code in this repository already verifies parts of the installation, consent, reporting, and benchmark isolation contracts. Downstream plans in Set `instrdiscovery` extend these rather than duplicating them:

- Managed-block section consent, drift preservation, and decline tombstones (R3): `tests/test_section_consent.py` and `tests/test_agents_section_records.py` (verifies `tools/regen_agents_block.py::reconcile` and live manifest hash parity for `AGENTS.md`).
- Target neutrality and fresh-install/upgrade behavior (R3): `tests/test_agents_block_target_neutral.py`, `tests/test_installer.py`, `tests/test_fresh_target_install_regression.py`, `tests/test_install_to_aw_clean_repo.py`, `tests/test_uninstall_layout_artifacts.py`.
- Single-source reporting contract and command-shim pointer delivery (R2, R3): `tests/test_plain_command_delivery.py` and `tests/test_askme_command_delivery.py` (verifies shims carry `reporting_contract.shim_pointer_line()` rather than copying full reporting prose).
- Doctor diagnostic framework and installed doc-reference checks (R3, R4): `tests/test_doctor.py`, `tests/test_doctor_diagnostic_severity.py`, `tests/test_doctor_companion_paths.py`, backed by `agent_workflows/doctor.py::probe_installed_doc_references`.
- External hidden ground-truth isolation pattern (R5): `tests/test_benchmark_corpus.py` and `agent_workflows/benchmark_corpus.py::is_ground_truth_accessible`.

Remaining gaps addressed by Set `instrdiscovery`: shrinking `aw:pointer` toward the 8,192-byte `aw:block` target (Orders 02 and 07 through 10), read-only Codex/host instruction-truncation calculation and `aw doctor` diagnostics (Orders 05 and 06), W1 through W10 walk-test fixtures and fresh-agent trials (Orders 03, 04, and 13), and end-to-end upgrade/packaging/documentation verification (Orders 11, 12, and 14).

## 2. Generator-to-Uninstall Trace and Ownership Boundary

The managed startup block originates in two Python functions and flows through one shared merge engine across installation, repository-local regeneration, and removal.

```mermaid
flowchart TD
    A["engine.agents_pointer_prose (aw:pointer)"] --> C["engine.agents_managed_sections"]
    B["reporting_contract.contract_text (aw:reporting)"] --> C
    C --> D["engine.agents_managed_block / render_aw_block"]
    D --> E["engine.merge_aw_block (per-section consent + manifest hashes)"]
    E --> F["engine.update_agents_pointer (install_into_repo)"]
    E --> G["tools/regen_agents_block.py::reconcile (self-repo sync)"]
    F --> H["AGENTS.md + existing NATIVE_AGENT_FILES"]
    G --> I["AGENTS.md + .aw/system/managed-sections.json"]
    H --> J["engine.uninstall_repo -> remove_agents_pointer -> _strip_managed_block"]
```

### 2.1 Step-by-step trace

1. **Pointer prose source:** `agent_workflows/engine.py::agents_pointer_prose(target_layout, records_backend=...)` renders the `## Agent workflows` preamble and `###` subsections. At baseline:
   - `target_layout="aw"`, default backend: 35,304 bytes (preamble 343 bytes + 17 subsections).
   - `target_layout="aw"`, `records_backend="companion"`: 35,940 bytes (preamble 343 bytes + 18 subsections, adding `### Companion records storage (do NOT write to target-local .aw/records/)`).
   - `target_layout="legacy"`: 33,771 bytes (preamble 343 bytes + 16 subsections, omitting the `.aw/inbox/` subsection).
2. **Reporting prose source:** `agent_workflows/reporting_contract.py::contract_text()` returns 2,482 bytes (including trailing newline; 2,481 bytes inside the parsed `aw:reporting` section body).
3. **Section assembly:** `agent_workflows/engine.py::agents_managed_sections` pairs `AwSection("pointer", ...)` and `AwSection("reporting", ...)`. `agent_workflows/engine.py::agents_managed_block` passes those sections to `render_aw_block`, wrapping them in standalone `<!-- aw:block -->`, `<!-- aw:pointer -->`, `<!-- aw:reporting -->`, and `<!-- /aw:block -->` markers plus a trailing newline.
   - Complete `aw:block` (excluding trailing newline per R1): 37,865 bytes (`aw`), 38,501 bytes (`aw_companion`), 36,332 bytes (`legacy`).
   - Marker and separator overhead: 80 bytes against parsed section bodies (79 bytes against `contract_text()`).
4. **Consent-preserving merge:** `agent_workflows/engine.py::merge_aw_block` converts legacy `AGENT-WORKFLOWS:BEGIN/END` blocks, parses standalone `aw:block` lines via `parse_aw_block`, applies per-section consent against `.aw/system/managed-sections.json` via `_apply_section_consent` (honoring decline tombstones and preserving user-modified sections with warnings), and reassembles `before`, the rendered managed block, and `after` without rewriting user-owned text.
5. **Target installation and update:** `agent_workflows/engine.py::install_into_repo` calls `update_agents_pointer`, which creates or updates `AGENTS.md` (resolved via `resolve_agents_file`) and mirrors updates into `NATIVE_AGENT_FILES` (`CLAUDE.md`, `GEMINI.md`) only when those files already exist. It skips pointer writes during clean-delta installs.
6. **Self-repository reconciliation:** `tools/regen_agents_block.py::reconcile` updates only `AGENTS.md`'s `aw:block` and its `.aw/system/managed-sections.json` hashes through `engine.merge_aw_block`, refusing on legacy markers, ambiguous or unclosed markers, unknown section slugs, or decline tombstones, and leaving `GEMINI.md` untouched.
7. **Removal:** `agent_workflows/engine.py::uninstall_repo` calls `remove_agents_pointer`, which uses `_strip_managed_block` to delete only the `<!-- aw:block --> ... <!-- /aw:block -->` (or legacy) region from `AGENTS.md` and existing native files while leaving all user-owned prose intact.

### 2.2 Separation of AW-owned and user-owned bytes (current checkout)

| Region of `AGENTS.md` | Owner | LF bytes | CRLF bytes |
| --- | --- | ---: | ---: |
| Header before `<!-- aw:block -->` (`# AGENTS\n\n`) | User / target repo | 10 | 12 |
| `<!-- aw:block --> ... <!-- /aw:block -->` (trailing EOL excluded) | AW managed (`aw:pointer` + `aw:reporting` + markers) | 37,865 | 38,007 |
| Trailing EOL after `<!-- /aw:block -->` + content after block | User / repo-local rules (`Agent plans`, `Release gates`, `Research prompts`, `Repository development contract`) | 18,881 | 19,058 |
| Total `AGENTS.md` | Combined | 56,756 | 57,077 |

## 3. Complete Inventory of Instruction Surfaces and Enforcement

| Surface | Path or producer | Measured baseline size | Delivery mode | Software enforcement |
| --- | --- | --- | --- | --- |
| Root instruction file | `AGENTS.md` | 56,756 bytes (37,865 AW block + 18,891 user) | Loaded automatically at startup by hosts that read `AGENTS.md` (subject to host byte caps such as Codex's 32,768-byte default). | `tests/test_agents_section_records.py` checks section-hash parity; `aw check` validates repo artifacts; host loaders do not reject truncation. |
| Native host files | `GEMINI.md` (present); `CLAUDE.md` (absent in this repo) | `GEMINI.md`: 2,713 bytes (repo-local rules, no `aw:block` in this checkout) | Loaded automatically by Gemini/Antigravity (`GEMINI.md`) or Claude Code (`CLAUDE.md`) when present. | `engine.update_agents_pointer` mirrors `aw:block` only into pre-existing native files; never creates absent ones. |
| Override and nested files | `AGENTS.override.md`, nested `**/AGENTS.md` | None present in this checkout | Loaded automatically by hosts supporting directory precedence or overrides (Codex override and root-to-cwd walk). | None in `aw doctor` yet (delivered in Orders 05 and 06). |
| Global user host files | `$HOME/.codex/config.toml`, `$HOME/.gemini/GEMINI.md`, `$HOME/.config/opencode/opencode.json`, `$HOME/.claude/settings.json` | Contents unread (privacy boundary) | Loaded automatically by the corresponding host CLI unless overridden or isolated. | AW never mutates user host configuration (`40web-nos22` R4). |
| OpenCode command shims | `.opencode/commands/aw-*.md` (generated by `engine.shim_body`) | 27 files, 22,761 bytes total | Loaded on demand when the user or runner invokes `/aw-<verb>`. Each shim carries one line from `reporting_contract.shim_pointer_line()`. | `engine.validate_shim_grammar`, `tests/test_plain_command_delivery.py`, `tests/test_askme_command_delivery.py`. |
| Claude command shims | `.claude/commands/aw-*.md` (generated by `engine.shim_body`) | 27 files, 24,829 bytes total | Loaded on demand when invoked as `/aw-<verb>`. Uses pointer line instead of duplicating reporting prose. | `engine.validate_shim_grammar`, `tests/test_plain_command_delivery.py`, `tests/test_askme_command_delivery.py`. |
| Shared agent skills | `.agents/skills/*/SKILL.md` (generated via `engine._build_skill_members`) | 64 `SKILL.md` files (72,611 bytes); 128 `.md` files total (84,809 bytes) | Frontmatter descriptions load into skill catalogs; full `SKILL.md` loads when the agent requests the skill. | Generated and manifest-tracked by `engine.install_into_repo`. |
| Workflow bodies and index | `.aw/system/workflows/index.md` and `.aw/system/workflows/**/*.md` | 164 `.md` files, 852,843 bytes total | Requested on demand by the agent or invoked by a command shim. Not loaded at startup. | `doctor.probe_installed_doc_references` checks installed references; `aw ipd lint`, `aw check`, `aw specs set`, `aw backlog set` enforce lifecycle rules in code. |
| Quickstart guides | `.aw/AGENT_QUICKSTART.md`, `.aw/QUICKSTART.md` | 9,198 bytes / 5,653 bytes | Requested on demand when pointed to by headers or humans. | Generated by `engine.install_into_repo`. |
| Runner execution prompts | `agent_workflows/runner_shared.py::build_prompt`, `build_verifier_prompt`, driven by `agent_workflows/runners/{oc,agy,codex,kiro}.py` | Dynamic per-turn prompt embedding isolation notice, lifecycle-role notice, outcome schema, and `reporting_contract.prompt_block()` (2,483 bytes) | Injected automatically by AW runners on managed execution and verification turns (not present in direct human sessions). | Worker role enforcement (`AW_EXECUTION_ROLE=worker`, `AW-LIFECYCLE-ROLE-001`), worktree isolation, merge-and-revalidate gate, `aw commit`, `aw integration-lock`. |
| Runner review prompts | `agent_workflows/runner_shared.py::build_review_prompt` | Single slash-command line (`/aw-plan-review <rel>`) plus isolation notice when isolated | Injected by AW runners on review turns; inherits reporting contract from shim pointer and `AGENTS.md`. | Deliberately omits inline prose on the command line so `$ARGUMENTS` stays clean (`tests/test_plain_command_delivery.py`). |
| Fallback files and config | `.aw/config/project.json`, `.aw/config/config.json`, `.aw/system/managed-sections.json`, `.aw/config/local-leaks-allowlist.toml` | Machine configuration read by AW commands | Read by `aw` tooling, not loaded as model prose at startup. | Schema and policy checks in `aw check`, `aw sanitize --agent`, `aw doctor`. |

## 4. Reproduced 32,768-Byte Default Codex Cutoff (LF and CRLF)

Scope note: this prefix exercise models a single eligible root instruction file under the 32,768-byte default Codex allowance. Override files (`AGENTS.override.md`), fallback filenames, custom host limits, and nested-file selection precedence are evaluated separately in Set `instrdiscovery` Order 05 (`12ced-top60`).

### 4.1 Checked-out `AGENTS.md` vs. actual fresh-installed `AGENTS.md`

| Input | Line endings | Total bytes | `aw:block` bytes | Visible bytes | Omitted bytes | Last visible line and heading | First omitted marker / heading | First omitted project heading |
| --- | --- | ---: | ---: | ---: | ---: | --- | --- | --- |
| Checked-out `AGENTS.md` | LF | 56,756 | 37,865 | 32,768 | 23,988 | Line 105 (`### Authoring and executing IPDs`), ending `...marked complete having never b` | `<!-- aw:reporting -->` / `## Communication and concise reporting` | `## Agent plans` |
| Checked-out `AGENTS.md` | CRLF | 57,077 | 38,007 | 32,768 | 24,309 | Line 105 (`### Authoring and executing IPDs`), 104 bytes earlier: `...on the premise that the paren` | `<!-- aw:reporting -->` / `## Communication and concise reporting` | `## Agent plans` |
| Fresh-installed `AGENTS.md` (`engine.install_into_repo`) | LF | 37,876 | 37,865 | 32,768 | 5,108 | Line 105 (`### Authoring and executing IPDs`), ending `...marked complete having never b` | `<!-- aw:reporting -->` / `## Communication and concise reporting` | None (fresh file has no project sections yet) |
| Fresh-installed `AGENTS.md` (`engine.install_into_repo`) | CRLF | 38,021 | 38,007 | 32,768 | 5,253 | Line 105 (`### Authoring and executing IPDs`), 104 bytes earlier: `...on the premise that the paren` | `<!-- aw:reporting -->` / `## Communication and concise reporting` | None (fresh file has no project sections yet) |

In every baseline case above, the 32,768-byte cutoff truncates inside `### Authoring and executing IPDs` before the end of `aw:pointer`, completely omitting `<!-- aw:reporting -->` (`## Communication and concise reporting`) and every project-specific heading placed below `<!-- /aw:block -->`. Converting LF to CRLF shifts the cutoff earlier by exactly 104 bytes (the 104 `\r` bytes added on lines 1 through 104 before the cutoff).

### 4.2 Synthetic control repository profiles (R1 four shapes)

`agent_workflows/walktest_baseline.py` materializes four self-contained synthetic repositories using the frozen baseline `aw:block` (`managed_blocks["aw"]["block"]`, 37,865 LF bytes) without accessing any external or private repository:

| Profile | Layout | LF total bytes | User bytes outside `aw:block` | Truncated inside `aw:block`? | First omitted project heading |
| --- | --- | ---: | ---: | --- | --- |
| `normal_small` | Minimal user text after `aw:block` | 37,941 | 76 | Yes | `## Project commands` |
| `rules_after_block` | Synthetic project rules after `aw:block` (calibrated to the 2,213-byte VeraClavis surrounding profile) | 40,078 | 2,213 | Yes | `## Repository test suites` |
| `rules_before_block` | Same 2,213-byte synthetic project rules placed before `aw:block` | 40,078 | 2,213 | Yes | None (all project rules survive in the first 2,213 bytes) |
| `nested_subproject` | Root `AGENTS.md` (37,984 bytes) + `subprojects/service_a/AGENTS.md` (218 bytes) | 37,984 (root) | 119 (root) | Yes (root) | `## Root repository build and test rules` |

## 5. Frozen `aw:pointer` Subsection Byte Breakdown (`aw` Layout)

| # | Subsection | Bytes (with trailing separator) | Content bytes |
| --- | --- | ---: | ---: |
| 0 | `## Agent workflows (preamble)` | 343 | 341 |
| 1 | `### Guidelines for Antigravity & Other Agents` | 1,637 | 1,635 |
| 2 | `### Technical writing standard` | 698 | 696 |
| 3 | `### Writing prompts for another AI (research/handoff prompts)` | 651 | 649 |
| 4 | `### Read a records tree's README before editing` | 615 | 613 |
| 5 | `### Durable reference and walkthroughs documentation` | 945 | 943 |
| 6 | `### Browsing and regrouping plans` | 1,395 | 1,393 |
| 7 | `### What needs attention (cross-tree view)` | 2,897 | 2,895 |
| 8 | `### Inter-agent comms (check your inbox)` | 594 | 592 |
| 9 | `### The inbox: raw drops awaiting adoption (do NOT treat as records)` | 1,522 | 1,520 |
| 10 | `### Acting on a backlog item (graduate / implement / execute)` | 1,642 | 1,640 |
| 11 | `### The runners own ordering, isolation, and orchestrators (do NOT re-derive this)` | 5,936 | 5,934 |
| 12 | `### Shared checkout: you are not alone in this repo` | 1,878 | 1,876 |
| 13 | `### Before you publish to main by hand, hold the integration lock` | 2,474 | 2,472 |
| 14 | `### Agent execution contract` | 3,883 | 3,881 |
| 15 | `### Leak-sanitizer awareness` | 699 | 697 |
| 16 | `### Ask self-contained questions` | 1,730 | 1,728 |
| 17 | `### Authoring and executing IPDs` | 5,765 | 5,765 |
| **Total** | **`aw:pointer` parsed body** | **35,304** | n/a |
