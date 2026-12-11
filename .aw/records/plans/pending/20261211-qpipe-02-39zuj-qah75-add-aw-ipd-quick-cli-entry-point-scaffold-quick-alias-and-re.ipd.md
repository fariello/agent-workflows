---
id: 39zuj-qah75
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/39zuj-qah75.jsonl; use `aw show 39zuj-qah75`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add aw ipd quick CLI entry point, scaffold --quick alias, and release-gate defaulting

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Deliver the primary Part 1 user-facing authoring entry point for approved specification `96kuv-bif43`: implement `aw ipd quick` and its `aw ipd scaffold --quick` alias through one shared path in `agent_workflows/ipd_authoring.py`, register the command in `agent_workflows/cli.py` and `agent_workflows/command_surface.py`, enforce creation-time admission refusals before allocating an ID or writing any file, assign the lowest free child Order when `--order` is omitted, default `blocks_release` through `backlog.decide_gate_default`, and verify all CLI paths with behavioral tests.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Authoring engine, CLI surface, and behavioral CLI tests

- [ ] E-01 Extend `agent_workflows/ipd_authoring.py` with `run_quick` and `--quick` support in `run_scaffold` sharing one implementation (`96kuv-bif43 R-02`, `96kuv-bif43 R-03`, `96kuv-bif43 R-06`, `96kuv-bif43 R-07`, `96kuv-bif43 R-10`, `96kuv-bif43 R-11`, `96kuv-bif43 R-12`).
  1. Add a helper `_next_free_child_order(repo_root, set_name) -> int` in `agent_workflows/ipd_authoring.py` that scans existing plans in `set_name` (via `artifact_meta.query`) and returns the smallest positive integer (`>= 1`) not already used as an `order` in that Set, preventing duplicate Orders when `--order` is omitted on `aw ipd quick`.
  2. Extend `run_scaffold` to handle `quick=True` (from either `aw ipd quick` or `aw ipd scaffold --quick`) and add `run_quick(args)` delegating to `run_scaffold` with `plan_role="child"`, `quick=True`, and `--scope` mapped to `scope_paths`.
  3. Under quick mode, enforce before allocating any artifact ID or writing any file: `plan_role` must be `"child"` (refuse orchestrators); `--set`, `--title`, `--priority`, `--work-kind`, and `--scope` / `--scope-paths` are required (no `--from-backlog` required); evaluate `quick_pipeline.evaluate_creation_admission(scope_paths, config.quickpipe_excluded_paths(repo_root))` and on any violation refuse with nonzero exit (exit 2), print every violated rule and offending path, and write no file (never fall back to `standard`).
  4. Support optional `--blocks-release` (including `-` to explicitly clear/opt out) and call `backlog.decide_gate_default(repo_root, kind=work_kind, status="draft", explicit_blocks_release=explicit_blocks_release)` as the single authority for `blocks_release`. When `decide_gate_default` returns a notice, print it (stderr under `--agent`/`--json`, stdout otherwise); when `next` resolves to no planned release, write the plan ungated with that notice rather than refusing.
  5. Write `"pipeline": S.PIPELINE_QUICK` and `"status": "draft"` into the `artifact_meta.create` fields dictionary, preserving the full conformant IPD skeleton (`E-*`/`V-*` checklists, event-log workflow history, review readiness gates) and never writing `"approved"`.
  - Depends on: none
  - Expected outcome: Both `aw ipd quick` and `aw ipd scaffold --quick` share one code path that creates a `pending/` `child` `draft` plan with `pipeline: quick`, auto-assigned free Order, `decide_gate_default` release gate, and strict fail-closed creation refusals (`96kuv-bif43 R-02`, `96kuv-bif43 R-03`, `96kuv-bif43 R-06`, `96kuv-bif43 R-07`, `96kuv-bif43 R-10`, `96kuv-bif43 R-11`, `96kuv-bif43 R-12`).
  - Execution state: pending

- [ ] E-02 Register `aw ipd quick` and `aw ipd scaffold --quick` in `agent_workflows/cli.py` and `agent_workflows/command_surface.py` (`96kuv-bif43 R-12`).
  1. In `agent_workflows/cli.py`, add `--quick` (`action="store_true"`, default `False`) and `--blocks-release` (`default=None`) to `p_ipd_scaffold`.
  2. Add the `quick` subparser (`p_ipd_quick`) under `ipd_sub` in `agent_workflows/cli.py` with `parents=[common]` and flags `--dir`, `--title` (required), `--set` (required), `--order` (optional `int`, default `None` for auto-assignment), `--author`, `--priority`, `--work-kind`, `--scope` / `--scope-paths` (required for creation admission; accept either flag spelling), `--blocks-release`, `--summary`, `--path`, `--legacy-name`, `--apply`, and `--overwrite`, dispatching to `ipd_authoring.run_quick`.
  3. In `agent_workflows/command_surface.py`, add a `CommandDeclaration(command="ipd quick", command_class="mutation", human_recipe="preview", agent_record_kind="result", mutation_gate="dry_run_default", empty_error_renderer="renderer_boundary", ...)` entry to `COMMAND_INVENTORY` and add `"--quick"` and `"--blocks-release"` to `ipd scaffold`'s `legacy_flags` so CLI surface inventory tests pass.
  - Depends on: E-01
  - Expected outcome: `aw ipd quick --help` and `aw ipd scaffold --help` expose the new verb and flags, dispatch cleanly to `ipd_authoring`, and conform to `command_surface.COMMAND_INVENTORY` (`96kuv-bif43 R-12`).
  - Execution state: pending

- [ ] E-03 Write comprehensive behavioral CLI tests in `tests/test_ipd_quick_cli.py` covering creation, alias parity, auto-ordering, all creation-time refusals, and release-gate defaulting (`96kuv-bif43 R-02`, `96kuv-bif43 R-03`, `96kuv-bif43 R-06`, `96kuv-bif43 R-07`, `96kuv-bif43 R-11`, `96kuv-bif43 R-12`).
  1. Test happy path in a fixture repo with zero backlog items: `aw ipd quick --title ... --set clihelp --work-kind chore --priority low --author test --scope "agent_workflows/cli.py" --apply` exits 0, writes one `pending/` plan with `plan_role: child`, `pipeline: quick`, `status: draft`, `scope_paths: ["agent_workflows/cli.py"]`, and absent `from_backlog`; `aw ipd lint --phase author` on that file exits 0 with no error; dry-run without `--apply` writes no file.
  2. Test `aw ipd scaffold --quick` alias parity and lowest-free `--order` auto-assignment when `--order` is omitted in a Set that already holds Orders 1 and 2 (assigns Order 3).
  3. Test one dedicated refusal case per rule from `AC-02` of spec `96kuv-bif43`: (a) `.spec.md` scope entry, (b) exact `quickpipe.excluded_paths` entry, (c) path under a `/`-terminated `quickpipe.excluded_paths` directory entry, (d) 4 scope entries, (e) glob/pathspec entries (`*`, `?`, `[`, leading `:`), and (f) empty `--scope`. Each test asserts nonzero exit, message naming both the rule and the offending path, and zero files created under `.aw/records/plans/pending/` or `.aw/records/meta/`.
  4. Test release-gate defaulting via `backlog.decide_gate_default`: `--work-kind bug` with one planned release writes `blocks_release: next`; `--work-kind bug` with no planned release writes no gate and prints the `decide_gate_default` notice; `--work-kind bug --blocks-release -` writes no gate; non-bug kind writes no gate; and assert no created plan carries `status: approved` or `approval`.
  - Depends on: E-02
  - Expected outcome: Every creation, alias, auto-order, refusal, and release-gate behavior is verified end-to-end through the CLI entry points (`96kuv-bif43 R-02`, `96kuv-bif43 R-03`, `96kuv-bif43 R-06`, `96kuv-bif43 R-07`, `96kuv-bif43 R-11`, `96kuv-bif43 R-12`).
  - Execution state: pending

- [ ] E-04 Run targeted tests, CLI conformance tests, type checks, bare full pytest, repository checks, and commit path-scoped via `aw commit 39zuj-qah75 -- <paths>`.
  1. Run `python3 -m pytest tests/test_ipd_quick_cli.py tests/test_quick_pipeline_admission.py`.
  2. Run `python3 -m mypy agent_workflows/ipd_authoring.py agent_workflows/cli.py agent_workflows/command_surface.py`.
  3. Run bare `python3 -m pytest`, `aw attention --check`, and `aw sanitize --agent`.
  4. Commit only declared `Scope-Paths` (plus this plan) via `aw commit 39zuj-qah75 -- <paths>`.
  - Depends on: E-03
  - Expected outcome: All targeted tests, CLI inventory checks, mypy, bare full pytest, `aw attention --check`, and `aw sanitize --agent` pass with zero regressions, and a clean path-scoped commit lands.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/ipd_authoring.py::run_scaffold` validates inputs BEFORE calling `artifact_core.allocate_and_create` so a refusal exits 2 with zero IDs minted and zero files written.
- `agent_workflows/ipd_authoring.py::run_scaffold` writes post-cutover metadata exclusively through `artifact_meta.create` (two-key YAML mirror in `.ipd.md` + `.aw/records/meta/<id6>.jsonl`).
- `agent_workflows/backlog.py::decide_gate_default` is the single authority for defaulting `blocks_release` (keyword-only `kind`, `status`, `explicit_blocks_release`; takes no `priority`; returns `(value_to_apply, notice)`).
- `agent_workflows/command_surface.py::COMMAND_INVENTORY` is policed by CLI surface tests; every new subcommand registered under `cli.py` must have a matching `CommandDeclaration`.
- Dry-run is the default for mutation verbs (`--apply` required to write), and both human and `--agent`/`--json` outputs route through `renderers.get_renderer` / `emit_usage_refusal`.

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `agent_workflows/cli.py` (`ipd_sub`, `p_ipd_scaffold`) and `agent_workflows/command_surface.py::COMMAND_INVENTORY` | `ipd_sub` currently registers `lint`, `scaffold`, `sync`, `recheck-readiness`, `execute-set`, `board`, `set`, `dependencies`, `scope`, `begin`, `finalize`, and `coverage`, with no `quick` verb and no `--quick` / `--blocks-release` flags on `scaffold`. |
| F-02 | `agent_workflows/backlog.py::decide_gate_default` | `decide_gate_default` checks `config.release_gate_work_kinds(repo_root)`, respects explicit `--blocks-release` (including `-`), returns `("next", notice)` when a single planned release exists, and returns `(None, notice)` without raising when no planned release exists. |
| F-03 | `agent_workflows/ipd_authoring.py::run_scaffold` | `run_scaffold` currently requires `--order` unconditionally; adding `_next_free_child_order` lets `aw ipd quick` default `--order` to the lowest unused child Order (`>= 1`) in `--set` without risking duplicate-Order warnings from `plans.set_warnings`. |

## Proposed changes (ordered, validatable)

1. `E-01`: Add `_next_free_child_order`, `--quick` handling, creation-time admission refusals, and `backlog.decide_gate_default` wiring in `agent_workflows/ipd_authoring.py`.
2. `E-02`: Register `aw ipd quick` and `aw ipd scaffold --quick` / `--blocks-release` in `agent_workflows/cli.py` and `agent_workflows/command_surface.py`.
3. `E-03`: Add end-to-end CLI tests in `tests/test_ipd_quick_cli.py`.
4. `E-04`: Run targeted pytest, mypy, bare full pytest, `aw attention --check`, and `aw sanitize --agent`, then commit path-scoped.

```mermaid
flowchart TD
    Cmd["aw ipd quick or aw ipd scaffold --quick"] --> Parse["Validate required flags and scope"]
    Parse --> Adm{"evaluate_creation_admission passes?"}
    Adm -->|No| Refuse["Exit nonzero; name rule and path; write nothing"]
    Adm -->|Yes| Gate["backlog.decide_gate_default"]
    Gate --> Order{"--order provided?"}
    Order -->|Yes| UseOrd["Use explicit child Order >= 1"]
    Order -->|No| AutoOrd["Pick lowest free child Order >= 1 in Set"]
    UseOrd --> Write["artifact_meta.create (child, draft, pipeline=quick)"]
    AutoOrd --> Write
    Write --> Dry{"--apply set?"}
    Dry -->|No| Preview["Print preview (no write)"]
    Dry -->|Yes| Saved["Write pending .ipd.md and meta jsonl"]
```

## Deferred / out of scope (with reason)

- Registering `Pipeline` in `ipd_schema`, `quickpipe.excluded_paths` in `config.py`, `quick_pipeline.py`, and `IPD-M114` lint warnings: completed by prerequisite child `90bof-xow27` (Order 01).
  - Carrier: 90bof-xow27
- Plan-side `check.live-plan-bug-ungated` release-gate check and Part 1 documentation updates: assigned to sibling child `29mem-vag24` (Order 03).
  - Carrier: 29mem-vag24
- Mechanical `--by-human` enforcement on `aw ipd set approved` (spec `96kuv-bif43` OQ-03): assigned to sibling child `69xaf-fov13` (Order 04).
  - Carrier: 69xaf-fov13
- Part 2 runner auto-approval integration and simulation tests: assigned to sibling children `21wid-qam78` (Order 05) and `47rut-naz27` (Order 06).
  - Carrier: 21wid-qam78, 47rut-naz27

## Scope check

- Over-scope: none. Only `ipd_authoring.py`, `cli.py`, `command_surface.py`, and `tests/test_ipd_quick_cli.py` are modified.
- Under-scope: none. Both CLI spellings resolved by spec `96kuv-bif43` OQ-01 (`aw ipd quick` and `aw ipd scaffold --quick`), creation-time refusals, auto-ordering, and `decide_gate_default` integration are included here.

## Required tests / validation

- `python3 -m pytest -v tests/test_ipd_quick_cli.py` (`V-01`, `V-02`, `V-03`, `V-04`).
- `python3 -m mypy agent_workflows/ipd_authoring.py agent_workflows/cli.py agent_workflows/command_surface.py`, bare `python3 -m pytest`, `aw attention --check`, and `aw sanitize --agent` (`V-04`).

## Spec / documentation sync

- Updates CLI help strings in `agent_workflows/cli.py` and inventory metadata in `agent_workflows/command_surface.py`.
- User and maintainer documentation (`.aw/records/plans/README.md`, `docs/artifact-lifecycles.md`, and the IPD structure spec) is updated in sibling child `29mem-vag24` (Order 03).

## Open questions

No open questions. Specification `96kuv-bif43` resolved `OQ-01` at approval on 2026-10-25 (dedicated verb `aw ipd quick` aliasing `aw ipd scaffold --quick`, one shared implementation).

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste pytest output from `python3 -m pytest -k "authoring or order or gate" tests/test_ipd_quick_cli.py` confirming `run_quick` and `run_scaffold --quick` share one path, pick the lowest free child Order when `--order` is omitted, apply `backlog.decide_gate_default`, and refuse creation-time violations with zero writes. Code path: `agent_workflows/ipd_authoring.py::run_quick` and `run_scaffold` (updated by E-01).
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste `aw ipd quick --help` output, `aw ipd scaffold --help` output showing `--quick` and `--blocks-release`, and pytest output from the CLI command-surface conformance test suite showing 0 failures. Code path: `agent_workflows/cli.py` (`ipd_sub`) and `agent_workflows/command_surface.py::COMMAND_INVENTORY` (updated by E-02).
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste full verbose pytest output from `python3 -m pytest -v tests/test_ipd_quick_cli.py` showing 0 failures across: (a) no-backlog fixture `aw ipd quick ... --scope <path> --apply` exiting 0, writing a `pending/` `child` `draft` plan with `pipeline: quick`, given `scope_paths`, no `from_backlog`, and clean `aw ipd lint --phase author` (`96kuv-bif43 AC-01`), (b) all five creation-time refusal classes exiting nonzero with rule and path named and zero files created (`96kuv-bif43 AC-02`), (c) `--work-kind bug` gate defaulting with a planned release, ungated + notice without a planned release, and `--blocks-release -` opt-out (`96kuv-bif43 AC-08`), and (d) assertion that no quick-pipeline creation path writes `approved` (`96kuv-bif43 AC-05`). Code path: `tests/test_ipd_quick_cli.py` (added by E-03) driving `aw ipd quick` and `aw ipd scaffold --quick`.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste outputs and exit codes from `python3 -m mypy agent_workflows/ipd_authoring.py agent_workflows/cli.py agent_workflows/command_surface.py` (exit 0), bare `python3 -m pytest` (0 failures), `aw attention --check` (exit 0), `aw sanitize --agent` (clean), and `git show --stat HEAD` confirming only declared `Scope-Paths` (plus this plan) were committed via `aw commit 39zuj-qah75 -- <paths>`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) or authorized automated clear (`Status: auto-approved`) and after prerequisite child `90bof-xow27` reaches `executed`. Before beginning work, run `aw ipd begin 39zuj-qah75 --actor <agent/model>` to freeze scope and base HEAD. Scope fence (declared `scope_paths` in `.aw/records/meta/39zuj-qah75.jsonl`, inspected with `aw show 39zuj-qah75`): `agent_workflows/ipd_authoring.py`, `agent_workflows/cli.py`, `agent_workflows/command_surface.py`, `tests/test_ipd_quick_cli.py` (plus this plan); justify any required edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`. Honesty rule: paste actual command output for every verification claimed in `V-01` through `V-04`; never claim tests pass without running them. Commit only scoped changes with `aw commit 39zuj-qah75 -- <paths>`; never push. Finalize only through `aw ipd finalize 39zuj-qah75 --actor <agent/model> --message "<summary>" --apply` after every `E-*` is `performed` and every `V-*` is `pass` (never use a raw `git mv` to `executed/`).
