---
subject: 12boz-zix68
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/12boz-zix68.jsonl; use `aw show 12boz-zix68`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 12boz-zix68

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `E-02` items 1-3, `Step 0`, `F-01`, `E-03`, `V-02` | Inherited both `common` and `presentation` on subparsers, omitted `_AwArgumentParser`/`_handle_conflict_error`, distinct nested `dest` names, `_build_parser_impl(_only_cmd)` lazy-loading, optional `<brief>` / `--synthesizers` parser support, and the full CLI conformance test suite (`test_command_surface_declarations.py`, `test_conformance_matrix_structure.py`, `test_agent_surface_conformance.py`, `test_exit_contract_conformance.py`, `test_cli_dest_shadowing.py`, `test_cli_lazy_startup.py`, `test_cli_parser_conflict_policy.py`) | Required `parents=[common]` only (since `common` already inherits `presentation`), strict `_handle_conflict_error`, unique nested `dest`s (`synth_command`, `synth_config_command`, `synth_roster_command`), lazy dispatch import + selective parser wiring, optional `<brief>` (`nargs="?"`) and `--synthesizers`, all 19 leaf `CommandDeclaration` rows in `COMMAND_INVENTORY` with `(0, 1, 2)` exit contracts, and full conformance-suite verification | Prevents `ArgumentError` in `test_cli_parser_conflict_policy.py`, dest-shadowing failures, lazy-startup regressions, `--synthesizers` argparse errors (`AC-64`), and conformance-gate breaks (`PR-001`) |
| `E-01` items 1-4, `F-02`, `E-03`, `V-01` | Omitted dual-mode `import` and triple-mode `decide` exclusivity, exact `validate_agent_record` invariants (`verified`, `complete`, `applied: False`, `error` `complete: False`, ANSI/home-path rejection), `--fields` (`filter_record_fields`) and `--json`, empty-state read-leaf conformance (`list`, `status`, `config show`), `--no-color`/`NO_COLOR`, and `--agent`/`--json` bypass + declined behavior on the `W > 40` prompt | Specified dual-mode `import` and triple-mode `decide` exclusivity, exact `agent_schema.validate_agent_record` fields for `result`/`error`/`item`, `redact_home_paths` + `filter_record_fields` + `--json`, empty-state read-leaf parity for `test_agent_surface_conformance.py`, `--no-color`/`NO_COLOR`, and non-mutating decline + `--agent`/`--json` skip on the `W > 40` prompt | Guarantees `aw.agent/v1` schema and conformance compliance across every leaf and mode (`PR-002`) |
| `E-02` item 4, `Step 0`, `F-03`, `E-03`, `V-02` | Did not distinguish active synth runs from `completion.py::run_id_candidates` (which returns all non-synth and terminal `run-*` dirs) or specify the exact `complete_query` command-slot wiring | Added `synth_active_run_candidates(repo_root)` filtered to non-terminal `driver.id == "synth"` runs under `runner_shared.state_root` without building the full parser, wired into `complete_query` at `cword == 3` for the nine `<run>`-accepting synth leaves within the 50 ms budget | Prevents completing non-synth or terminal runs and avoids exceeding the 50 ms completion budget (`PR-003`) |
| `E-03`, `Required tests / validation`, `V-01`, `V-02`, `V-03` | Omitted tests for `--fields`, `--json`, `data.engine_exit`, empty-state read leaves, dual-mode `import`/triple-mode `decide`/`--synthesizers`, TTY `W > 40` prompt, warm-cache 300 ms `status`/`list` + 50 ms completion in `V-01`/`V-02`, and `agent_workflows/cli.py` in `mypy` | Added full test coverage in `E-03` and matching required evidence in `V-01`..`V-03`, including `agent_workflows/cli.py` in `mypy` and all CLI conformance/completion suites | Closes `E-01`/`E-02` to `V-01`/`V-02` coverage gaps and ensures all four edited modules are type-checked (`PR-004`) |
| `## Goal`, `E-01`..`E-03`, `Step 0`, Mermaid, `## Spec / documentation sync`, `## Approval and execution gate` | Left `CLI`/`JSONL`/`TTY`/`JSON`/`ACE` unexpanded, used informal `mod.func` citations, omitted `R-09`/`R-19a`/`R-88` traceability, omitted `--json` branch in Mermaid, and used `"do not expand scope casually"` without transitive prerequisites | Expanded abbreviations on first use, normalized citations to Section 11.1 `path::Symbol` anchors, added qualified `R-09`/`R-19a`/`R-88` citations, synced Mermaid diagram, and updated gate with transitive prerequisites and `--scope-reason`/`--scope-ack` wording | Satisfies Technical Writing Requirements 1, 4, 12(d)-(e), `p-proofread.md` Section 11.1, `SPEC-PLAN-TRACE`, and `s7-finalize.md` (`PR-005`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguity remains. | None | None | strong |

### Step T

1. Yes. Exposes all nineteen public `aw synth` CLI subcommands, the `aw.agent/v1` stdout/stderr machine protocol, `CommandDeclaration` inventory rows, cross-noun help epilogs (`specs`, `research`, `run`), and dynamic `<run>` shell completion.
2. No. Modifies none of the private-data, commit, worktree, merge, or sandbox guard modules directly; enforces `project_context.redact_public_context` and `agent_schema.redact_home_paths` on CLI machine output and guards `--apply` starts when `W > 40`.
3. No. Three execution items across three task groups touching five tightly coupled CLI files (`synth_cli.py`, `cli.py`, `command_surface.py`, `completion.py`, and one test file) inside Set `awsynth`.
4. Yes. `scope_paths` declares `agent_workflows/synth_cli.py`, `agent_workflows/cli.py`, `agent_workflows/command_surface.py`, `agent_workflows/completion.py`, and `tests/test_synth_cli_and_protocol.py`.
5. Yes. Parser option conflicts, dest shadowing, undeclared leaves, invalid `aw.agent/v1` records, or slow completion imports break global CLI conformance tests (`test_cli_parser_conflict_policy.py`, `test_cli_dest_shadowing.py`, `test_command_surface_declarations.py`, `test_agent_surface_conformance.py`, `test_exit_contract_conformance.py`, `test_cli_lazy_startup.py`).

AW-TIER: complex

### Step R1

- Checked: `37jip-mej96` Sections 3.2, 3.6, 4.12 (`R-100`..`R-104`), 8.2 (300 ms latency), 8.3 (TTY `W > 40` prompt), and Section 9 (`AC-53`, `AC-59`, `AC-64`, `AC-107`); existing repo modules `agent_workflows/cli.py::_build_parser_impl` (lines 2140-2235, `p_run` line 4006, `p_research` line 5161, `p_specs` line 10214), `agent_workflows/command_surface.py::CommandDeclaration`/`COMMAND_INVENTORY`/`find_undeclared_leaves` (lines 21, 105, 3835), `agent_workflows/agent_schema.py::validate_agent_record`/`redact_home_paths`/`filter_record_fields` (lines 24-60, 168, 235-377, 506), and `agent_workflows/completion.py::run_id_candidates`/`complete_query` (lines 1514-1534, 1859-1965); live test suites `tests/test_cli_quality_gates.py`, `tests/test_command_surface_declarations.py`, `tests/test_conformance_matrix_structure.py`, `tests/test_agent_surface_conformance.py`, `tests/test_exit_contract_conformance.py`, `tests/test_cli_dest_shadowing.py`, `tests/test_cli_lazy_startup.py`, `tests/test_cli_parser_conflict_policy.py`; and sibling plans `46mam-kog69` (Order 00), `28quq-num96` (Order 04), `18piz-mus56` (Order 10), `95wan-xax29` (Order 11), and `43fuv-pec81` (Order 13).
- Verified `cli.py` line 2231 already sets `common = _AwArgumentParser(add_help=False, parents=[presentation])` (confirming `PR-001`), verified `agent_schema.validate_agent_record` requires `verified`/`complete` on `result`, `complete != True` on `error`, and zero ANSI/home paths (`PR-002`), and verified `completion.run_id_candidates` enumerates all `run-*` directories rather than active synth runs (`PR-003`).
- Normalized all code citations to Section 11.1 `path::Symbol` anchors and added missing qualified `R-09`/`R-19a`/`R-88` citations (`PR-005`).

### Step R2

- Checked: E/V bijection (`E-01`..`E-03` <-> `V-01`..`V-03`), declared `scope_paths`, `item_dependencies` (`executed:95wan-xax29`), qualified `37jip-mej96` spec citations, runtime-demonstration reachability, absence of hardcoded mutable counts or code-pinning assertions (P16), absence of disguised human preconditions (`IPD-Q502`), and execution-contract completeness.
- Closed missing `E-03`/`V-01`/`V-02` coverage for `--fields`, `--json`, `data.engine_exit`, empty-state read leaves, dual-mode `import`, triple-mode `decide`, `--synthesizers`, TTY `W > 40` prompt, 300 ms `status`/`list`, 50 ms active-synth completion, and all CLI conformance test suites (`PR-001`, `PR-002`, `PR-003`, `PR-004`).
- Updated Scope-fence wording to canonical `--scope-reason`/`--scope-ack` and named transitive prerequisites (`PR-005`).
- `aw ipd lint --phase author --agent` and `aw ipd lint --phase review-finalize --agent` both returned `outcome: clean`, exit 0, 0 findings.

### Step R3

- Checked (full form):
  - Redaction and privacy (`R-88`, `agent_schema.validate_agent_record`): required `project_context.redact_public_context` and `agent_schema.redact_home_paths` before emitting `--agent` records so zero home paths, user names, host names, or ANSI escapes leak into stdout or stderr (`PR-002`).
  - Input and mode validation: required strict mutual-exclusivity refusals on dual-mode `import` and triple-mode `decide`, and refused `--apply` starts when a user declines the interactive `W > 40` prompt without creating any run (`PR-002`).
  - Parser safety: prohibited `conflict_handler="resolve"` and duplicate inherited flags (`--agent`), keeping CLI option parsing fail-closed (`PR-001`).
- No unresolved security or privacy finding remains.

### Step R4

- Checked:
  - Correctness and data integrity: exact `aw.agent/v1` `result`/`error`/`item` contract aligned with `agent_schema.validate_agent_record`, single-line stdout guarantee under `--agent`, `parents=[common]`-only inheritance, distinct nested `dest`s, lazy `synth_cli` import, exact 19-leaf `COMMAND_INVENTORY` bijection, and active-synth-only `synth_active_run_candidates` (`PR-001`, `PR-002`, `PR-003`).
  - Architecture and operability: thin CLI adapter in `synth_cli.py` delegating domain logic to `synth_config`, `synth_engine`, and `synth_finalize`; zero parser-build overhead in `completion.py` (`PR-001`, `PR-003`).
  - Anti-regression and domain invariants: preserves all existing CLI conformance gates (`test_cli_parser_conflict_policy.py`, `test_cli_dest_shadowing.py`, `test_cli_lazy_startup.py`, `test_command_surface_declarations.py`, `test_conformance_matrix_structure.py`, `test_agent_surface_conformance.py`, `test_exit_contract_conformance.py`, `test_cli_quality_gates.py`).
  - Testing and verification: comprehensive behavioral tests in `tests/test_synth_cli_and_protocol.py` plus all live CLI conformance suites and `mypy` across all four edited source modules (`PR-004`).
  - KISS and right-sizing: 3 E-items across 5 tightly coupled CLI `scope_paths`; `## Spec / documentation sync` accurately names every implemented `37jip-mej96` requirement.

### Step R5

- Checked (eight reviewer personas per `.aw/system/workflows/release-review/00-run-protocol.md#Review mindset: the eight reviewer personas`):
  1. QA / QC: Caught `parents=[common, presentation]` duplicate-option conflict, missing `test_cli_dest_shadowing.py`/`test_cli_lazy_startup.py`/`test_agent_surface_conformance.py`/`test_exit_contract_conformance.py` requirements, missing `--synthesizers` parser support, and `run_id_candidates` returning non-synth/terminal runs.
  2. Testing and regression: Added all live CLI conformance suites to `E-03`/`V-02`, added `cli.py` to `mypy`, and closed missing test proofs for `--fields`, `--json`, `data.engine_exit`, empty-state read leaves, dual/triple modes, and TTY `W > 40`.
  3. UI / UX: Preserved house human render order, `--no-color`/`NO_COLOR`/non-TTY accessibility (no color-only signals), interactive `W > 40` prompt with non-interactive bypass, and `Multi-model drafting: aw synth spec|research --help` discoverability epilogs.
  4. Architect: Kept `synth_cli.py` lazily imported inside `cli.py` dispatch and isolated active-synth completion into `synth_active_run_candidates` without parser construction.
  5. Software engineer: Pinned exact `validate_agent_record` fields (`verified`, `complete`, `applied: False`, `error` `complete: False`, `redact_home_paths`, `filter_record_fields`) and distinct nested parser `dest` names.
  6. Power user: Preserved `--explicit` and `--export-config` -> `--config` digest round-tripping, `--progress jsonl` stderr streaming, `--fields`, and fast `<run>` tab completion.
  7. Novice: Expanded `CLI`, `JSONL`, `TTY`, `JSON`, and `ACE` on first use and synced the Mermaid diagram with `--json`.
  8. Stakeholder: Confirmed complete coverage of `37jip-mej96` CLI, machine-protocol, epilog, and completion requirements (`R-100`..`R-104`, `AC-53`, `AC-59`, `AC-107`).

### Step R6

- Checked: Conceptual density across `E-01`..`E-03` and 5 work `scope_paths` (`synth_cli.py`, `cli.py`, `command_surface.py`, `completion.py`, and one test file). The parser leaves, `CommandDeclaration` entries, adapter handlers, and completion hooks must land together to keep `test_command_surface_declarations.py` and `test_conformance_matrix_structure.py` green; splitting would leave undeclared or unreachable leaves across commits. Well within the standard size envelope (`IPD-Z603` clean, 0 findings).
- Split-Recommended: no

### Step R7

- Checked: Set `awsynth` Order 00 orchestrator `46mam-kog69` and sibling plans `58xac-woj13` (Order 01), `67ras-gic15` (Order 02), `28quq-num96` (Order 04), `18piz-mus56` (Order 10), `95wan-xax29` (Order 11), and `43fuv-pec81` (Order 13).
- Interface and file-partition alignment:
  - `item_dependencies: executed:95wan-xax29` matches `46mam-kog69` row 12 and serializes the sole shared file (`agent_workflows/cli.py`) strictly after `58xac-woj13` and `67ras-gic15`.
  - Consumes `synth_config`, `synth_engine`, and `synth_finalize` entry points and delivers the complete `aw synth` CLI surface consumed by Order 13 (`43fuv-pec81`) end-to-end tests.

### Step S5

- Checked: `## Open questions` (`None`), all five findings raised in Round 1 (`PR-001`..`PR-005`), and whether any decision requires human input.
- All five findings have `Overall: Low` remediation risk and were fixed in place directly from approved specification `37jip-mej96` and verified repository code/tests. Zero findings remain `OPEN` or `DEFERRED`, zero `Reversible: no` reviewer decisions exist, and zero human questions are required (`questions: []` in the outcome JSON).

### Step S6

- Checked: Pass 1 added or removed zero `E-*` or `V-*` items, changed zero `scope_paths` or `item_dependencies`, and left zero unresolved ambiguities or new findings; `aw ipd lint --phase review-finalize --agent` returned `outcome: clean`, exit 0, 0 findings. No Pass 2 is required.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | BLOCKER | IN-SCOPE | Parser parent conflict, nested `dest` shadowing, lazy startup, `--synthesizers`/`<brief>` grammar, and live CLI conformance gates (`R-104`, R1/R2/R4) | `.aw/records/plans/pending/20261219-awsynth-12-12boz-zix68-wire-aw-synth-cli-subcommands-aw-agent-v1-machine-protocol-c.ipd.md:32-36,53`; `agent_workflows/cli.py:2178,2231`; `tests/test_cli_parser_conflict_policy.py:71-138`; `tests/test_cli_dest_shadowing.py:195-279`; `tests/test_cli_lazy_startup.py:20-71`; `tests/test_command_surface_declarations.py:49-147`; `tests/test_conformance_matrix_structure.py:37-94`; `tests/test_exit_contract_conformance.py:27-95` | `E-02` instructed inheriting both `common` and `presentation` (which causes duplicate-option `ArgumentError` because `cli.py:2231` already makes `common` inherit `presentation`), omitted distinct nested `dest` names and lazy dispatch/`_build_parser_impl(_only_cmd)` wiring, omitted optional `<brief>` (`nargs="?"`) and `--synthesizers` (`AC-64`), and omitted the live declaration, matrix, exit-contract, dest-shadowing, conflict-policy, and lazy-startup test suites. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Revised `E-02` items 1-3, `Step 0`, `F-01`, `E-03`, and `V-02` to pass `parents=[common]` only, keep `_handle_conflict_error`, use unique nested `dest`s, lazy-load `synth_cli`, accept optional `<brief>` and `--synthesizers`, register all 19 leaf `CommandDeclaration` rows with `(0, 1, 2)` exit contracts, and run all live CLI conformance suites. |
| PR-002 | BLOCKER | IN-SCOPE | `aw.agent/v1` `validate_agent_record` invariants, empty-state read-leaf conformance, `--fields`/`--json`, dual/triple modes, and TTY `W > 40` prompt (`R-88`/`R-100`..`R-103`, R1/R2/R3/R4) | `.aw/records/plans/pending/20261219-awsynth-12-12boz-zix68-wire-aw-synth-cli-subcommands-aw-agent-v1-machine-protocol-c.ipd.md:20-26`; `agent_workflows/agent_schema.py:235-377,506`; `tests/test_agent_surface_conformance.py:1-95`; `.aw/records/specs/implementing/20261024-specflow-30-37jip-mej96-synth-merged.spec.md:238-250,717-730,1516` | `E-01` omitted exact `validate_agent_record` fields (`verified`, `complete`, `applied: False` for `preview`, `complete: False` for `error`, zero ANSI/home paths via `redact_home_paths`), omitted `--fields` (`filter_record_fields`) and `--json`, omitted empty-state read-leaf parity (`list`, `status`, `config show`) required by `test_agent_surface_conformance.py`, omitted dual-mode `import` and triple-mode `decide` exclusivity, omitted `--no-color`/`NO_COLOR`, and omitted `--agent`/`--json` bypass and decline behavior on the TTY `W > 40` prompt. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Hardened `E-01` items 1-4, `F-02`, `E-03`, and `V-01` with exact `validate_agent_record` contracts, `redact_home_paths` + `filter_record_fields` + `--json`, empty-state read-leaf parity, dual/triple-mode exclusivity, `--no-color`/`NO_COLOR`, and non-mutating decline + machine-mode bypass on `W > 40`. |
| PR-003 | HIGH | IN-SCOPE | Active-synth-only `<run>` completion without full parser build (`Section 3.6`, R1/R4) | `.aw/records/plans/pending/20261219-awsynth-12-12boz-zix68-wire-aw-synth-cli-subcommands-aw-agent-v1-machine-protocol-c.ipd.md:36`; `agent_workflows/completion.py:1514-1534,1859-1965`; `.aw/records/specs/implementing/20261024-specflow-30-37jip-mej96-synth-merged.spec.md:435` | `E-02` item 4 did not distinguish synth active runs from `completion.run_id_candidates` (which enumerates all `run-*` dirs, including non-synth and terminal runs) or specify `complete_query` slot wiring within the 50 ms budget. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Specified `synth_active_run_candidates(repo_root)` filtered to non-terminal `driver.id == "synth"` runs under `runner_shared.state_root` without building the full parser, wired into `complete_query` at `cword == 3` for the nine `<run>`-accepting synth leaves, and added completion tests to `E-03`/`V-02`. |
| PR-004 | HIGH | IN-SCOPE | Missing behavioral test proofs in `E-03`/`V-01`/`V-02` and missing `cli.py` in `mypy` (`AC-53`, `AC-59`, `AC-107`, R2/R4) | `.aw/records/plans/pending/20261219-awsynth-12-12boz-zix68-wire-aw-synth-cli-subcommands-aw-agent-v1-machine-protocol-c.ipd.md:43-54,95-96,112-124` | `E-03` and `V-01`/`V-02` omitted tests for `--fields`, `--json`, `data.engine_exit`, empty-state read leaves, dual-mode `import`/triple-mode `decide`/`--synthesizers`, TTY `W > 40` prompt, warm-cache 300 ms `status`/`list` + 50 ms completion in `V-01`/`V-02`, and omitted `agent_workflows/cli.py` from `mypy`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Expanded `E-03`, `Required tests / validation`, and `V-01`..`V-03` to cover every missing CLI/protocol test case and include `agent_workflows/cli.py` in `mypy`. |
| PR-005 | MEDIUM | IN-SCOPE | Technical writing abbreviations, Section 11.1 code citations, `R-09`/`R-19a`/`R-88` traceability, Mermaid `--json` sync, and Scope-fence / transitive prerequisites (P/R1/R2/S7) | `.aw/records/plans/pending/20261219-awsynth-12-12boz-zix68-wire-aw-synth-cli-subcommands-aw-agent-v1-machine-protocol-c.ipd.md:10,23-24,59-61,76-83,100-102,131`; `.aw/system/workflows/technical-writing/technical-writing.md`; `.aw/system/workflows/plan-review/steps/s7-finalize.md` | Left `CLI`/`JSONL`/`TTY`/`JSON`/`ACE` unexpanded, used informal `mod.func` citations, omitted qualified `R-09`/`R-19a`/`R-88` traceability, omitted `--json` branch in Mermaid, and used `"do not expand scope casually"` without transitive prerequisites or canonical `--scope-reason`/`--scope-ack` wording. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Expanded abbreviations on first use, normalized citations to Section 11.1 `path::Symbol` anchors, added qualified `R-09`/`R-19a`/`R-88` citations, synced Mermaid diagram, and updated `## Approval and execution gate` with transitive prerequisites and `--scope-reason`/`--scope-ack` wording. |
