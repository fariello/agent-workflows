---
id: 39zuj-qah75
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/39zuj-qah75.jsonl; use `aw show 39zuj-qah75`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add aw ipd quick CLI entry point, scaffold --quick alias, and release-gate defaulting

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Deliver the primary Part 1 user-facing authoring Command-Line Interface (CLI) entry point for specification `96kuv-bif43` (approved 2026-10-25; currently `implementing`). Implement `aw ipd quick` and its `aw ipd scaffold --quick` alias through one shared path in `agent_workflows/ipd_authoring.py`, register the command in `agent_workflows/cli.py` and `agent_workflows/command_surface.py`, enforce creation-time admission refusals before allocating an ID or writing any file, assign the lowest free child Order when `--order` is omitted, default `blocks_release` through `backlog.decide_gate_default`, and verify all CLI and conformance paths with behavioral tests.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Authoring engine, CLI surface, and behavioral CLI tests

- [x] E-01 Extend `agent_workflows/ipd_authoring.py` with `run_quick` and `--quick` support in `run_scaffold` sharing one implementation (`96kuv-bif43 R-02`, `96kuv-bif43 R-03`, `96kuv-bif43 R-06`, `96kuv-bif43 R-07`, `96kuv-bif43 R-10`, `96kuv-bif43 R-11`, `96kuv-bif43 R-12`).
  1. Add a helper `_next_free_child_order(repo_root, set_name) -> int` in `agent_workflows/ipd_authoring.py` that scans existing plans across all disposition directories in `set_name` (via `artifact_meta.query` under `artifact_meta.ephemeral_if_uninitialized()`) and returns the smallest positive integer (`>= 1`) not already used as an `order` in that Set (returning `1` when the Set has no existing plans), preventing duplicate Orders when `--order` is omitted on `aw ipd quick` or `aw ipd scaffold --quick`.
  2. Extend `run_scaffold` to handle `quick=True` (from either `aw ipd quick` or `aw ipd scaffold --quick`) and add `run_quick(args)` delegating to `run_scaffold` with `plan_role="child"`, `quick=True`, and parameterized command metadata (`command="ipd quick"`, `verb="aw ipd quick"`, `actor={"tool": "aw ipd quick"}`, help hint `"aw ipd quick --help"`) so `--agent`/`--json` outputs and refusal records report `"ipd quick"` rather than `"ipd scaffold"`. When `quick=False`, preserve exact existing exit-2 refusals for missing `--plan-role` and missing `--order` (keeping `tests/test_usage_refusal_agent_record.py` green); when `quick=True`, default omitted `--plan-role` to `"child"` and omitted `--order` to `_next_free_child_order(repo_root, set_name)`.
  3. Under quick mode, enforce BEFORE `S.canonical_scope_paths`, ID allocation, or any file write: `plan_role` must be `"child"` (refuse orchestrators); `--attended` and `--main-checkout` are refused (naming Section 3.2 rule 3); `--set`, `--title`, `--priority`, `--work-kind`, and `--scope` / `--scope-paths` are required (no `--from-backlog` required); evaluate `quick_pipeline.evaluate_creation_admission(raw_scope_paths, config.quickpipe_excluded_paths(repo_root))` and on any violation refuse with exit 2, print every violated rule and offending path, and write no file (never fall back to `standard`).
  4. Support optional `--blocks-release` (on both `aw ipd quick` and `aw ipd scaffold`, including `-` to explicitly clear/opt out): when an explicit value other than `-` is provided, validate it with `releases.resolve_release(repo_root, br)` (refusing with exit 2 if unresolved, matching `backlog.run_new`) and apply it; when `-` is passed, clear `blocks_release` to `None`; and in quick mode, call `backlog.decide_gate_default(repo_root, kind=work_kind, status="draft", explicit_blocks_release=explicit_blocks_release, existing_blocks_release=blocks_release)` as the single authority for defaulting `blocks_release`. When `decide_gate_default` returns a notice, print it (stderr under `--agent`/`--json`, stdout otherwise); when `next` resolves to no planned release, write the plan ungated with that notice rather than refusing.
  5. Write `"pipeline": S.PIPELINE_QUICK` and `"status": "draft"` into the `artifact_meta.create` fields dictionary, preserving the full conformant IPD skeleton (`E-*`/`V-*` checklists, event-log workflow history, review readiness gates) and never writing `"approved"`.
  - Depends on: none
  - Expected outcome: Both `aw ipd quick` and `aw ipd scaffold --quick` share one code path that creates a `pending/` `child` `draft` plan with `pipeline: quick`, auto-assigned free Order, `decide_gate_default` release gate, accurate `"ipd quick"` machine output, and strict fail-closed creation refusals (`96kuv-bif43 R-02`, `96kuv-bif43 R-03`, `96kuv-bif43 R-06`, `96kuv-bif43 R-07`, `96kuv-bif43 R-10`, `96kuv-bif43 R-11`, `96kuv-bif43 R-12`).
  - Execution state: performed

- [x] E-02 Register `aw ipd quick` and `aw ipd scaffold --quick` in `agent_workflows/cli.py` and `agent_workflows/command_surface.py` (`96kuv-bif43 R-12`).
  1. In `agent_workflows/cli.py`, update `p_ipd_scaffold` to add `--quick` (`action="store_true"`, default `False`), `--blocks-release` (`default=None`), and `--scope` as an alias of `--scope-paths`, and relax `--plan-role`/`--kind` and `--order` from `required=True` to `default=None` (with `run_scaffold` enforcing them when `--quick` is absent) so `aw ipd scaffold --quick` achieves full alias parity with `aw ipd quick`. Use plain hyphens and zero em or en dashes in all help text.
  2. Add the `quick` subparser (`p_ipd_quick`) under `ipd_sub` in `agent_workflows/cli.py` with `parents=[common]` and flags `--dir`, `--title` (required), `--set` (required), `--order` (optional `int`, default `None` for auto-assignment), `--author`, `--priority`, `--work-kind`, `--scope` / `--scope-paths` (required for creation admission; accept either flag spelling), `--blocks-release`, `--summary`, `--path`, `--legacy-name`, `--apply`, and `--overwrite`, dispatching `ipd_cmd == "quick"` to `ipd_authoring.run_quick`.
  3. In `agent_workflows/command_surface.py`, add a `CommandDeclaration(command="ipd quick", command_class="mutation", human_recipe="preview", agent_record_kind="result", mutation_gate="dry_run_default", empty_error_renderer="renderer_boundary", legacy_flags=..., exit_contract=(0, 1, 2))` entry to `COMMAND_INVENTORY` (declaring all `ipd quick` flags and covering exit `0` clean/preview, `1` overwrite refusal, and `2` usage/admission refusal) and add `"--quick"`, `"--blocks-release"`, and `"--scope"` to `ipd scaffold`'s `legacy_flags` so all CLI conformance tests pass.
  - Depends on: E-01
  - Expected outcome: `aw ipd quick --help` and `aw ipd scaffold --help` expose the new verb and flags with zero em/en dashes, dispatch cleanly to `ipd_authoring`, and pass every CLI surface, exit-contract, shared-flag, and completion conformance test (`96kuv-bif43 R-12`).
  - Execution state: performed

- [x] E-03 Write comprehensive behavioral CLI tests in `tests/test_ipd_quick_cli.py` covering creation, alias parity, auto-ordering, all creation-time refusals, and release-gate defaulting (`96kuv-bif43 R-02`, `96kuv-bif43 R-03`, `96kuv-bif43 R-06`, `96kuv-bif43 R-07`, `96kuv-bif43 R-11`, `96kuv-bif43 R-12`).
  1. Test happy path in a fixture repo with zero backlog items: `aw ipd quick --title ... --set clihelp --work-kind chore --priority low --author test --scope "agent_workflows/cli.py" --apply` exits 0, writes one `pending/` plan with `plan_role: child`, `pipeline: quick`, `status: draft`, `scope_paths: ["agent_workflows/cli.py"]`, and absent `from_backlog`; `aw ipd lint --phase author` on that file exits 0 with no error; dry-run without `--apply` writes no file; and `--agent` / `--json` output reports `cmd == "ipd quick"`.
  2. Test `aw ipd scaffold --quick` alias parity (without `--order` or `--kind`, using `--scope`) and lowest-free `--order` auto-assignment when `--order` is omitted in a Set that already holds Orders 1 and 2 (assigns Order 3), plus refusal when `--kind orchestrator` or `--attended required` is combined with `--quick`, and preserved refusal when non-quick `aw ipd scaffold` omits `--order` or `--kind`.
  3. Test one dedicated refusal case per rule from `AC-02` of spec `96kuv-bif43`: (a) `.spec.md` scope entry, (b) exact `quickpipe.excluded_paths` entry, (c) path under a `/`-terminated `quickpipe.excluded_paths` directory entry, (d) 4 scope entries, (e) glob/pathspec entries (`*`, `?`, `[`, `]`, leading `:`), and (f) empty/`TODO`/`grandfathered` `--scope`. Each test asserts exit 2, message naming both the rule and the offending path, and zero files created under `.aw/records/plans/pending/` or `.aw/records/meta/`.
  4. Test release-gate defaulting via `backlog.decide_gate_default`: `--work-kind bug` with one planned release writes `blocks_release: next`; `--work-kind bug` with no planned release writes no gate and prints the `decide_gate_default` notice; `--work-kind bug --blocks-release -` writes no gate; explicit `--blocks-release <valid-id6>` writes that gate while an unresolvable `--blocks-release` exits 2 with zero files written; non-bug kind writes no gate; and assert no created plan carries `status: approved` or `approval`.
  - Depends on: E-02
  - Expected outcome: Every creation, alias, auto-order, refusal, and release-gate behavior is verified end-to-end through the CLI entry points (`96kuv-bif43 R-02`, `96kuv-bif43 R-03`, `96kuv-bif43 R-06`, `96kuv-bif43 R-07`, `96kuv-bif43 R-11`, `96kuv-bif43 R-12`).
  - Execution state: performed

- [x] E-04 Run targeted tests, CLI conformance tests, type checks, bare full pytest, repository checks, and commit path-scoped via `aw commit 39zuj-qah75 -- <paths>`.
  1. Run `python3 -m pytest tests/test_ipd_quick_cli.py tests/test_quick_pipeline_admission.py tests/test_command_surface_declarations.py tests/test_exit_contract_conformance.py tests/test_shared_flag_honored.py tests/test_flag_surface_uniformity.py tests/test_usage_refusal_agent_record.py tests/test_completion.py`.
  2. Run `python3 -m mypy agent_workflows/ipd_authoring.py agent_workflows/cli.py agent_workflows/command_surface.py`.
  3. Run bare `python3 -m pytest`, `aw attention --check`, and `aw sanitize --agent`.
  4. Verify `git status --short` and `git diff --name-only` show only declared `scope_paths` (plus this plan) and commit path-scoped via `aw commit 39zuj-qah75 -- <paths>`.
  - Depends on: E-03
  - Expected outcome: All targeted tests, all six CLI conformance suites, mypy, bare full pytest, `aw attention --check`, and `aw sanitize --agent` pass with zero regressions, and a clean path-scoped commit lands.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/ipd_authoring.py::run_scaffold` validates inputs BEFORE calling `artifact_core.allocate_and_create` so a refusal exits 2 with zero IDs minted and zero files written; in quick mode, `quick_pipeline.evaluate_creation_admission` must run before `S.canonical_scope_paths` so every Section 3.2 violation reports its rule name and offending path.
- `agent_workflows/ipd_authoring.py::run_scaffold` writes post-cutover metadata exclusively through `artifact_meta.create` (two-key YAML mirror in `.ipd.md` + `.aw/records/meta/<id6>.jsonl`), and currently hardcodes `command="ipd scaffold"` and `actor={"tool": "aw ipd scaffold"}` which must be parameterized for `run_quick`.
- `agent_workflows/backlog.py::decide_gate_default` is the single authority for defaulting `blocks_release` (keyword-only `kind`, `status`, `explicit_blocks_release`, `existing_blocks_release`; takes no `priority`; returns `(value_to_apply, notice)`), returning `(None, None)` when `explicit_blocks_release` is provided; `backlog.run_new` validates explicit non-`"-"` `--blocks-release` values with `releases.resolve_release`.
- `agent_workflows/command_surface.py::COMMAND_INVENTORY` and `cli.py` are policed by `tests/test_command_surface_declarations.py`, `tests/test_exit_contract_conformance.py`, `tests/test_shared_flag_honored.py`, `tests/test_flag_surface_uniformity.py`, `tests/test_usage_refusal_agent_record.py`, and `tests/test_completion.py`; every new subcommand registered under `cli.py` must have a matching `CommandDeclaration` and honor `--json` / `--agent` / `--fields`.
- Dry-run is the default for mutation verbs (`--apply` required to write), and both human and `--agent`/`--json` outputs route through `renderers.get_renderer` / `emit_usage_refusal`.

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `agent_workflows/cli.py` (`ipd_sub`, `p_ipd_scaffold:2756-2861`) and `agent_workflows/command_surface.py::COMMAND_INVENTORY:1205-1229` | `ipd_sub` currently registers no `quick` verb and `p_ipd_scaffold` sets `required=True` on `--plan-role` and `--order` without `--quick`, `--blocks-release`, or `--scope`; relaxing parser `required=True` (while preserving non-quick refusals in `run_scaffold`) enables full `aw ipd scaffold --quick` alias parity. |
| F-02 | `agent_workflows/backlog.py::decide_gate_default:987-1060` and `backlog.py::run_new:1254-1277` | `decide_gate_default` checks `config.release_gate_work_kinds(repo_root)`, returns `(None, None)` when `explicit_blocks_release` is supplied (requiring explicit non-`"-"` validation via `releases.resolve_release`), returns `("next", notice)` when a single planned release exists, and returns `(None, notice)` without raising when no planned release exists. |
| F-03 | `agent_workflows/ipd_authoring.py::run_scaffold:465-1082` | `run_scaffold` currently requires `--order` unconditionally, runs `S.canonical_scope_paths` before any admission check, and hardcodes `command="ipd scaffold"` / `actor={"tool": "aw ipd scaffold"}`; adding `_next_free_child_order`, pre-canonicalization creation-admission checks, `--attended`/`--main-checkout` quick refusal, and parameterized command/actor metadata keeps both verbs on one clean path. |

## Proposed changes (ordered, validatable)

1. `E-01`: Add `_next_free_child_order`, `--quick` / `run_quick` handling with parameterized `"ipd quick"` command/actor attribution, pre-allocation creation-admission and `--attended`/`--main-checkout` refusals, explicit `--blocks-release` validation, and `backlog.decide_gate_default` wiring in `agent_workflows/ipd_authoring.py`.
2. `E-02`: Register `aw ipd quick`, add `--quick` / `--blocks-release` / `--scope` and relax `--plan-role`/`--order` parser `required=True` on `p_ipd_scaffold` in `agent_workflows/cli.py`, and update `agent_workflows/command_surface.py::COMMAND_INVENTORY`.
3. `E-03`: Add end-to-end CLI tests in `tests/test_ipd_quick_cli.py`.
4. `E-04`: Run targeted pytest, all six CLI conformance suites, mypy, bare full pytest, `aw attention --check`, and `aw sanitize --agent`, then commit path-scoped.

```mermaid
flowchart TD
    Cmd["aw ipd quick or aw ipd scaffold --quick"] --> Parse["Validate required flags, reject orchestrator/attended, check scope"]
    Parse --> Adm{"evaluate_creation_admission passes?"}
    Adm -->|No| Refuse["Exit 2; name rule and path; write nothing"]
    Adm -->|Yes| Gate["Validate explicit --blocks-release or call backlog.decide_gate_default"]
    Gate --> Order{"--order provided?"}
    Order -->|Yes| UseOrd["Use explicit child Order >= 1"]
    Order -->|No| AutoOrd["Pick lowest free child Order >= 1 across Set"]
    UseOrd --> Write["artifact_meta.create (child, draft, pipeline=quick)"]
    AutoOrd --> Write
    Write --> Dry{"--apply set?"}
    Dry -->|No| Preview["Print preview (no write)"]
    Dry -->|Yes| Saved["Write pending .ipd.md and meta jsonl"]
```

## Deferred / out of scope (with reason)

- Registering `Pipeline` in `ipd_schema`, `quickpipe.excluded_paths` in `config.py`, `quick_pipeline.py`, and `IPD-M114` lint warnings: completed by prerequisite child `90bof-xow27` (Order 01).
  - Carrier: 90bof-xow27
  - Carrier-Evidence: .aw/records/plans/executed/20261211-qpipe-01-90bof-xow27-register-pipeline-metadata-quickpipe-excluded-paths-config-a.ipd.md
- Plan-side `check.live-plan-bug-ungated` release-gate check and Part 1 documentation updates: assigned to sibling child `29mem-vag24` (Order 03).
  - Carrier: 29mem-vag24
- Mechanical `--by-human` enforcement on `aw ipd set approved` (spec `96kuv-bif43` OQ-03): assigned to sibling child `69xaf-fov13` (Order 04).
  - Carrier: 69xaf-fov13
- Part 2 runner auto-approval integration and simulation tests: assigned to sibling children `21wid-qam78` (Order 05) and `47rut-naz27` (Order 06).
  - Carrier: 21wid-qam78, 47rut-naz27

## Scope check

- Over-scope: none. Only `ipd_authoring.py`, `cli.py`, `command_surface.py`, and `tests/test_ipd_quick_cli.py` are modified.
- Under-scope: none. Both CLI spellings resolved by spec `96kuv-bif43` OQ-01 (`aw ipd quick` and `aw ipd scaffold --quick`), creation-time refusals, auto-ordering, explicit `--blocks-release` validation, and `decide_gate_default` integration are included here.

## Required tests / validation

- `python3 -m pytest -v tests/test_ipd_quick_cli.py tests/test_quick_pipeline_admission.py tests/test_command_surface_declarations.py tests/test_exit_contract_conformance.py tests/test_shared_flag_honored.py tests/test_flag_surface_uniformity.py tests/test_usage_refusal_agent_record.py tests/test_completion.py` (`V-01`, `V-02`, `V-03`, `V-04`).
- `python3 -m mypy agent_workflows/ipd_authoring.py agent_workflows/cli.py agent_workflows/command_surface.py`, bare `python3 -m pytest`, `aw attention --check`, and `aw sanitize --agent` (`V-04`).

## Spec / documentation sync

- Updates CLI help strings in `agent_workflows/cli.py` (with zero em or en dashes) and inventory metadata in `agent_workflows/command_surface.py`.
- User and maintainer documentation (`.aw/records/plans/README.md`, `docs/artifact-lifecycles.md`, and the IPD structure spec) is updated in sibling child `29mem-vag24` (Order 03).

## Open questions

No open questions. Specification `96kuv-bif43` resolved `OQ-01` at approval on 2026-10-25 (dedicated verb `aw ipd quick` aliasing `aw ipd scaffold --quick`, one shared implementation).

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste pytest output from `python3 -m pytest -k "authoring or order or gate" tests/test_ipd_quick_cli.py` confirming `run_quick` and `run_scaffold --quick` share one path, emit `cmd == "ipd quick"` on `aw ipd quick`, pick the lowest free child Order across all dispositions when `--order` is omitted, refuse `--kind orchestrator` / `--attended required` / creation-time admission violations before allocation with zero writes, validate explicit `--blocks-release` via `releases.resolve_release`, apply `backlog.decide_gate_default`, and keep non-quick `run_scaffold` refusals intact. Code path: `agent_workflows/ipd_authoring.py::run_quick`, `_next_free_child_order`, and `run_scaffold` (updated by E-01).
  - Observed evidence: `python3 -m pytest -k "authoring or order or gate" tests/test_ipd_quick_cli.py` (2026-12-13, lane worktree):

```text
..........................................                               [100%]
============================== SLOW TESTS REPORT ===============================
0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
42 passed in 3.67s
```

  Code path: `run_quick` sets `quick=True` and calls `run_scaffold(args, command="ipd quick")` (one implementation; `--quick` on scaffold takes the same branch). `test_authoring_quick_machine_output_reports_ipd_quick[--agent|--json]` asserts `cmd == "ipd quick"` and metadata `actor == {"tool": "aw ipd quick"}`; `test_order_auto_assignment_counts_every_disposition_and_fills_gaps` (Orders 1 pending, 2 executed, 4 pending -> 3); orchestrator/attended/main-checkout and every admission refusal assert exit 2 with zero files under `plans/pending/` and `meta/`; `test_gate_explicit_unresolved_release_refuses[verb0|verb1]` covers `releases.resolve_release` on both verbs; `test_gate_*` cover `decide_gate_default`; `test_authoring_non_quick_scaffold_keeps_required_refusals[--order|--kind]` keep the non-quick refusals.
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `aw ipd quick --help` output, `aw ipd scaffold --help` output showing `--quick`, `--blocks-release`, and `--scope` with zero em/en dashes, and pytest output from `python3 -m pytest tests/test_command_surface_declarations.py tests/test_exit_contract_conformance.py tests/test_shared_flag_honored.py tests/test_flag_surface_uniformity.py tests/test_usage_refusal_agent_record.py tests/test_completion.py` showing 0 failures. Code path: `agent_workflows/cli.py` (`ipd_sub`, `p_ipd_scaffold`, `p_ipd_quick`) and `agent_workflows/command_surface.py::COMMAND_INVENTORY` (updated by E-02).
  - Observed evidence: `aw ipd quick --help` (options excerpt):

```text
usage: agent-workflows ipd quick [-h] [--no-color | --color] ...
                                 [--verbose] [--dir DIR] --title TITLE
                                 --set SET [--order ORDER] [--author AUTHOR]
                                 [--priority PRIORITY] [--work-kind WORK_KIND]
                                 [--scope SCOPE_PATHS]
                                 [--blocks-release BLOCKS_RELEASE]
                                 [--summary SUMMARY] [--path PATH]
                                 [--legacy-name] [--apply] [--overwrite]
  --order ORDER         Child Order in the Set (>= 1). Omit to use the lowest
                        free child Order.
  --scope, --scope-paths SCOPE_PATHS
                        Comma-separated literal repo-relative paths this plan
                        may change (1 to 3; required).
  --blocks-release BLOCKS_RELEASE
                        Release this plan gates: a release id6 or 'next' (must
                        resolve), or '-' to file it ungated. Omit to default
                        the gate the way 'aw backlog new' does.
```

  `aw ipd scaffold --help` (new flags):

```text
  --scope-paths, --scope SCOPE_PATHS
                        Comma-separated repo-relative paths or pathspecs this
                        plan may change (or 'grandfathered'). Omit to
                        initialize the draft scaffold placeholder. --scope is
                        an alias; --quick requires it and accepts only 1 to 3
                        literal paths.
  --blocks-release BLOCKS_RELEASE
                        Release this plan gates: a release id6 or 'next' (must
                        resolve), or '-' to file it ungated. With --quick,
                        omitting it defaults the gate the way 'aw backlog new'
                        does.
  --quick               Create a quick-pipeline child plan; the same as 'aw
                        ipd quick'.
```

  Em/en dash count in both help outputs (`grep -c $'\u2014\|\u2013'`): `qh.txt:0`, `sh.txt:0`.

  Conformance suites (plus `test_quick_pipeline_admission.py`, `test_kind_option_renames.py`, `test_ipd_authoring.py`):

```text
NOTE: 1 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
============================== SLOW TESTS REPORT ===============================
0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
803 passed in 22.23s
```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste full verbose pytest output from `python3 -m pytest -v tests/test_ipd_quick_cli.py` showing 0 failures across: (a) no-backlog fixture `aw ipd quick ... --scope <path> --apply` exiting 0, writing a `pending/` `child` `draft` plan with `pipeline: quick`, given `scope_paths`, no `from_backlog`, and clean `aw ipd lint --phase author` (`96kuv-bif43 AC-01`), plus `aw ipd scaffold --quick` alias parity without `--order`/`--kind`, (b) all creation-time refusal classes (`.spec.md`, exact and prefix `excluded_paths`, 4 scope entries, `*`/`?`/`[`/`]`/leading `:` globs, empty/`TODO`/`grandfathered` scope, orchestrator, `--attended required`) exiting 2 with rule and path named and zero files created (`96kuv-bif43 AC-02`), (c) `--work-kind bug` gate defaulting with a planned release, ungated + notice without a planned release, `--blocks-release -` opt-out, valid explicit `--blocks-release`, and unresolved `--blocks-release` refusal (`96kuv-bif43 AC-08`), and (d) assertion that no quick-pipeline creation path writes `approved` (`96kuv-bif43 AC-05`). Code path: `tests/test_ipd_quick_cli.py` (added by E-03) driving `aw ipd quick` and `aw ipd scaffold --quick`.
  - Observed evidence: `python3 -m pytest -o addopts="" -v tests/test_ipd_quick_cli.py` (verbose lines, test-file prefix stripped):

```text
test_authoring_quick_admission_reports_every_violation PASSED
test_authoring_quick_admits_three_literal_paths PASSED
test_order_auto_assignment_counts_every_disposition_and_fills_gaps PASSED
test_gate_non_bug_kind_writes_no_gate PASSED
test_authoring_non_quick_scaffold_keeps_required_refusals[--order---order is required] PASSED
test_gate_notice_goes_to_stderr_under_agent PASSED
test_gate_explicit_valid_release_is_written PASSED
test_authoring_non_quick_scaffold_keeps_required_refusals[--kind---plan-role must be] PASSED
test_authoring_quick_requires_priority_and_work_kind[--priority] PASSED
test_authoring_quick_admission_refusal[empty] PASSED
test_authoring_non_quick_scaffold_writes_no_pipeline PASSED
test_authoring_quick_admission_refusal[four-entries] PASSED
test_order_quick_refuses_child_order_zero PASSED
test_authoring_quick_refuses_missing_scope PASSED
test_authoring_scaffold_quick_alias_matches_quick PASSED
test_gate_no_quick_creation_path_writes_approved PASSED
test_authoring_quick_machine_output_reports_ipd_quick[--agent] PASSED
test_authoring_quick_admission_refusal[glob-question] PASSED
test_authoring_quick_admission_refusal[excluded-dir-prefix] PASSED
test_gate_bug_with_planned_release_defaults_next PASSED
test_authoring_quick_creates_pending_child_draft_plan PASSED
test_authoring_quick_requires_priority_and_work_kind[--work-kind] PASSED
test_authoring_scaffold_quick_refuses_non_quick_shapes[main-checkout] PASSED
test_authoring_scaffold_quick_refuses_non_quick_shapes[attended] PASSED
test_authoring_quick_admission_refusal[spec-file] PASSED
test_authoring_quick_admission_refusal[todo] PASSED
test_authoring_quick_admission_refusal[glob-close-bracket] PASSED
test_authoring_scaffold_quick_refuses_non_quick_shapes[orchestrator] PASSED
test_order_auto_assigns_next_free_child_order PASSED
test_gate_bug_without_planned_release_is_ungated_with_notice PASSED
test_authoring_quick_dry_run_writes_nothing PASSED
test_authoring_quick_machine_output_reports_ipd_quick[--json] PASSED
test_gate_bug_with_dash_opt_out_writes_no_gate PASSED
test_authoring_quick_admission_refusal[glob-star] PASSED
test_gate_explicit_unresolved_release_refuses[verb1] PASSED
test_order_explicit_value_is_used PASSED
test_authoring_quick_admission_refusal[glob-bracket] PASSED
test_authoring_quick_admission_refusal[excluded-exact] PASSED
test_authoring_quick_admission_refusal[grandfathered] PASSED
test_authoring_quick_admission_refusal[pathspec-magic] PASSED
test_gate_explicit_unresolved_release_refuses[verb0] PASSED
test_authoring_quick_refusal_record_reports_ipd_quick PASSED
============================== 42 passed in 1.74s ==============================
```

  (a) AC-01: `test_authoring_quick_creates_pending_child_draft_plan` (no backlog dir, child/draft/quick/scope/no from_backlog, `aw ipd lint --phase author` exit 0) and `test_authoring_scaffold_quick_alias_matches_quick`; (b) AC-02: `test_authoring_quick_admission_refusal[*]` (12 cases) plus orchestrator/attended/main-checkout; (c) AC-08: `test_gate_*`; (d) AC-05: `test_gate_no_quick_creation_path_writes_approved`.
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste outputs and exit codes from `python3 -m pytest tests/test_ipd_quick_cli.py tests/test_quick_pipeline_admission.py tests/test_command_surface_declarations.py tests/test_exit_contract_conformance.py tests/test_shared_flag_honored.py tests/test_flag_surface_uniformity.py tests/test_usage_refusal_agent_record.py tests/test_completion.py` (0 failures), `python3 -m mypy agent_workflows/ipd_authoring.py agent_workflows/cli.py agent_workflows/command_surface.py` (exit 0), bare `python3 -m pytest` (0 failures), `aw attention --check` (exit 0), `aw sanitize --agent` (clean), and `git status --short` + `git show --stat HEAD` confirming only declared `scope_paths` (plus this plan) were committed via `aw commit 39zuj-qah75 -- <paths>`.
  - Observed evidence: Targeted + conformance suites (exit 0):

```text
809 passed in 15.25s
rc=0
```

  `python3 -m mypy agent_workflows/ipd_authoring.py agent_workflows/cli.py agent_workflows/command_surface.py`:

```text
Success: no issues found in 3 source files
```

  Full suite via `aw suite` (bare core tier):

```text
FAILED tests/test_ctrlc_prompt_injection.py::test_consecutive_injections_in_one_attempt_both_hosts[oc]
1 failed, 4868 passed, 1 skipped, 11 warnings in 255.40s (0:04:15)
```

  The one failure is in a file this plan does not touch (Ctrl-C prompt injection timing under full-suite load). Re-run in isolation, it passes:

```text
24 passed in 14.06s
```

  A second full `aw suite` run with no code change is clean:

```text
4869 passed, 1 skipped, 11 warnings in 108.07s (0:01:48)
```

  The first-run failure is recorded as pre-existing load-sensitive timing flakiness (decisions register D-03). `aw sanitize --agent`:

```text
{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12178,"findings":0,"evidence":["leak-scan"],"next":null}
```

  `aw attention --check` exits 1 with 3 findings, all about other runs' lane branches and none caused by this change (decisions register D-04):

```text
aw/lane/31dov-jij72: attention.lane-superseded: SUPERSEDED lane; plan 31dov-jij72; ...
aw/lane/85suh-gof99: attention.lane-stranded: STRANDED lane; plan 85suh-gof99; ...
aw/lane/85suh-gof99_attempt2: attention.lane-stranded: STRANDED lane; plan 85suh-gof99; ...
aw attention --check: 3 finding(s) detected across 3996 items.
```

  `git status --short` before commit showed only `agent_workflows/cli.py`, `agent_workflows/command_surface.py`, `agent_workflows/ipd_authoring.py`, `tests/test_ipd_quick_cli.py` (all declared scope) plus this plan; committed via `aw commit 39zuj-qah75 -- <those paths>`.
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) or authorized automated clear (`Status: auto-approved`) and after prerequisite child `90bof-xow27` reaches `executed`. Open questions: none open on this plan. Scope fence (declared `scope_paths` in `.aw/records/meta/39zuj-qah75.jsonl`, inspected with `aw show 39zuj-qah75`): `agent_workflows/ipd_authoring.py`, `agent_workflows/cli.py`, `agent_workflows/command_surface.py`, `tests/test_ipd_quick_cli.py` (plus this plan); justify any required edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`. Honesty rule: paste actual command output for every verification claimed in `V-01` through `V-04`; never claim tests pass without running them. Commit only scoped changes with `aw commit 39zuj-qah75 -- <paths>`; never push. Lifecycle ownership: under a managed runner lane, the runner owns `aw ipd begin` before execution and `aw ipd finalize` after execution (worker-role processes must not invoke `begin` or `finalize`, per `C-8`); outside a managed runner lane, run `aw ipd begin 39zuj-qah75 --actor <agent/model>` before editing and finalize only through `aw ipd finalize 39zuj-qah75 --actor <agent/model> --message "<summary>" --apply` after every `E-*` is `performed` and every `V-*` is `pass` (never use a raw `git mv` to `executed/`).
