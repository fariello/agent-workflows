---
id: 32wub-tic83
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/32wub-tic83.jsonl; use `aw show 32wub-tic83`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Align command surface, host prompt help, output contract, and spec 76hik-sih74 L96

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Align the CLI contract declarations, host prompt help text, user-facing output contract documentation, and the stale preamble snapshot in specification `76hik-sih74` with the shipped `aw {oc,agy,kiro} prompt` implementation completed by sibling children `79qed-xof87` (`--text`) and `23qup-qot76` (`EXIT_PROMPT_TRANSPORT_OK = 10` transport-only contract), then run whole-Set validation for backlog item `26wog-yab82`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Command surface declaration and boundary allowlist

- [ ] E-01 Update `agent_workflows/command_surface.py::COMMAND_INVENTORY` and `tests/test_exit_vocabulary_boundary.py::OUT_OF_RANGE_DECLARATION_ALLOWLIST` to declare exit code `10` (`runner_shared.EXIT_PROMPT_TRANSPORT_OK`) on `"oc prompt"`, `"agy prompt"`, and `"kiro prompt"`.
  1. In `agent_workflows/command_surface.py`, change `exit_contract` on `"oc prompt"`, `"agy prompt"`, and `"kiro prompt"` from `(0, 1, 2)` to `(0, 1, 2, 10)` with a brief inline comment citing specification `76hik-sih74` Section 1.3 (`0` for `--help` only, `10` for unverified transport completion, `1` for host failure, `2` for usage or driver error). Keep `"prompts run"` at `(0, 1, 2)`.
  2. In `tests/test_exit_vocabulary_boundary.py`, add `"oc prompt"`, `"agy prompt"`, and `"kiro prompt"` to `OUT_OF_RANGE_DECLARATION_ALLOWLIST`, each naming specification `76hik-sih74` Section 1.3 and `EXIT_PROMPT_TRANSPORT_OK = 10`.
  - Depends on: none
  - Expected outcome: All command-surface, exit-contract, and exit-vocabulary-boundary conformance suites pass with `(0, 1, 2, 10)` declared for all three host prompt verbs.
  - Execution state: pending

### Task group 2: Host prompt help text, CLI output contract, and spec `76hik-sih74` preamble alignment

- [ ] E-02 Update `build_prompt_parser()` descriptions in `agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, and `agent_workflows/runners/kiro.py` to state the transport-only unverified contract clearly (no em or en dashes in user-facing CLI text).
  1. State on all three host parsers that `aw <host> prompt` reports transport completion only (`verification_status=unavailable`, never `verified`), performs no repository lifecycle transitions, and exits `10` on transport success rather than the run-and-verify success code `0` (`0` is returned only for `--help`).
  - Depends on: E-01
  - Expected outcome: `aw oc prompt --help`, `aw agy prompt --help`, and `aw kiro prompt --help` each document the `--text`/`--file` inputs and the exit-`10` transport-only unverified contract.
  - Execution state: pending

- [ ] E-03 Update `docs/cli-output-contract.md` and the stale preamble snapshot in `.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md` (bounded snapshot correction only; do not alter normative sections of the spec).
  1. In `docs/cli-output-contract.md` Section 1.3 ("Flag Availability: uniform across every subcommand"), include `aw kiro prompt` alongside `aw oc prompt` and `aw agy prompt` in the verbatim-forwarding host-driver leaf list. In Section 3 / 3.1 ("Exit Code Semantics" and "Run-Execution Exit Vocabulary"), document the `aw {oc,agy,kiro} prompt` transport-only exit code `10` (`runner_shared.EXIT_PROMPT_TRANSPORT_OK`), explaining why it is distinct from run-and-verify exit `0` and why these forwarded non-`aw.agent/v1` leaves sit outside `{0, 1, 2}` (write user-facing prose with zero em or en dashes).
  2. In `.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md`, update the dated preamble paragraph containing the stale claim `"and \`aw <host> prompt\` does not exist (the nearest shipped surface is \`aw agy exec --prompt/--file\`); both spellings exit 2."` with a dated correction citing `61qef-zed35` and Set `hostprompt` (`79qed-xof87`, `23qup-qot76`, `32wub-tic83`): record that `aw {oc,agy,kiro} prompt` now ships supporting `(--text <text> | --file <path> | [prompt])`, emits unverified transport completion (`verification_status="unavailable"`, never `verified`), performs no lifecycle transitions, and returns `runner_shared.EXIT_PROMPT_TRANSPORT_OK` (`10`) instead of run-and-verify exit `0`, while `aw agy exec` was retired by `15ceh-vom86`.
  - Depends on: E-02
  - Expected outcome: `docs/cli-output-contract.md` and the preamble snapshot of specification `76hik-sih74` accurately describe the shipped `aw {oc,agy,kiro} prompt` contract.
  - Execution state: pending

### Task group 3: Conformance tests and whole-Set validation

- [ ] E-04 Add behavioral `--help` and `command_surface.get_declaration` exit-contract tests for `oc prompt`, `agy prompt`, and `kiro prompt` in `tests/test_adhoc_prompt_runner.py`, and run all CLI conformance suites.
  1. Extend `test_help_forwarding_both_hosts` (or add a sibling test covering `oc`, `agy`, and `kiro`) to assert each host's `--help` mentions `--text`, unverified transport completion, and exit `10`.
  2. Assert `command_surface.get_declaration(cmd).exit_contract == (0, 1, 2, 10)` for `"oc prompt"`, `"agy prompt"`, and `"kiro prompt"`, and `(0, 1, 2)` for `"prompts run"`.
  - Depends on: E-03
  - Expected outcome: All host prompt help surfaces and `command_surface` declarations are pinned by behavioral tests.
  - Execution state: pending

- [ ] E-05 Perform whole-Set validation across Set `hostprompt` (`79qed-xof87`, `23qup-qot76`, `32wub-tic83`): run static type checks (`make typecheck` or `mypy` across all Set-modified modules), targeted conformance suites, bare core pytest suite (`python3 -m pytest`), `aw check all --agent`, and `aw sanitize --agent`, then commit path-scoped via `aw commit 32wub-tic83 -- <changed paths>`.
  - Depends on: E-04
  - Expected outcome: Whole-Set type check, conformance suites, core test suite, repo checks, and leak scan pass cleanly, and one path-scoped commit lands inside the lane worktree.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/command_surface.py::COMMAND_INVENTORY` declares `exit_contract=(0, 1, 2)` on `"oc prompt"`, `"agy prompt"`, and `"kiro prompt"`; `tests/test_exit_vocabulary_boundary.py::test_out_of_range_declarations_covered_by_allowlist` requires any declaration containing a code outside `{0, 1, 2}` to have an explicit entry in `OUT_OF_RANGE_DECLARATION_ALLOWLIST`.
- `docs/cli-output-contract.md` Section 3 explicitly permits forwarded non-`aw.agent/v1` leaves to use codes outside `{0, 1, 2}` when declared in `command_surface.py` and documented in Section 3.1.
- User-facing prose in `docs/cli-output-contract.md` and CLI `--help` descriptions must contain zero em or en dashes (`AGENTS.md` execution contract).
- Specification `76hik-sih74`'s preamble explicitly documents itself as a point-in-time snapshot whose stale entries are corrected with dated `CORRECTED YYYY-MM-DD by plan <id6>` notes (as done previously by `54tub-yas34`, `73zub-veb62`, and `33jam-xug87`).
- Editing an approved specification triggers the spec-edit acknowledgement gate (`--ack-spec-edits <justification>` in unattended runner runs per specification `76hik-sih74` Section 2.5c); isolating the spec edit to this Order-03 child lets Orders 01 and 02 execute without touching any spec file.

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `agent_workflows/command_surface.py` (`"oc prompt"`, `"agy prompt"`, `"kiro prompt"`) and `tests/test_exit_vocabulary_boundary.py::OUT_OF_RANGE_DECLARATION_ALLOWLIST` | All three host prompt declarations currently list `exit_contract=(0, 1, 2)` and are absent from `OUT_OF_RANGE_DECLARATION_ALLOWLIST`, so they must be updated to `(0, 1, 2, 10)` and allowlisted after child `23qup-qot76` lands. |
| F-02 | `docs/cli-output-contract.md` Section 1.3 and Section 3 / 3.1 | Section 1.3 omits `aw kiro prompt` from the forwarded-leaf list, and Section 3 / 3.1 does not document the `aw {oc,agy,kiro} prompt` transport-only exit code `10`. |
| F-03 | `.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md` preamble paragraph (`"and \`aw <host> prompt\` does not exist (the nearest shipped surface is \`aw agy exec --prompt/--file\`); both spellings exit 2."`) | The preamble snapshot is doubly stale: `aw {oc,agy,kiro} prompt` now ships (via `61qef-zed35` and Set `hostprompt`) and `aw agy exec` was retired by `15ceh-vom86`. |

## Proposed changes (ordered, validatable)

1. `E-01`: Declare `exit_contract=(0, 1, 2, 10)` for `"oc prompt"`, `"agy prompt"`, and `"kiro prompt"` in `agent_workflows/command_surface.py` and allowlist them in `tests/test_exit_vocabulary_boundary.py`.
2. `E-02`: Update `build_prompt_parser` descriptions across `agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, and `agent_workflows/runners/kiro.py` to document the unverified exit-`10` contract.
3. `E-03`: Sync `docs/cli-output-contract.md` (Section 1.3 and Section 3 / 3.1) and correct the stale preamble paragraph in specification `76hik-sih74`.
4. `E-04`: Add behavioral `--help` and `command_surface` assertions in `tests/test_adhoc_prompt_runner.py`.
5. `E-05`: Run whole-Set validation (mypy, conformance suites, bare core pytest suite, `aw check all --agent`, and `aw sanitize --agent`), then commit path-scoped.

```mermaid
flowchart LR
    C2["Child 23qup-qot76 landed:<br/>EXIT_PROMPT_TRANSPORT_OK = 10"] --> CS["E-01: command_surface.py (0,1,2,10)<br/>+ test_exit_vocabulary_boundary.py allowlist"]
    CS --> HLP["E-02: oc/agy/kiro build_prompt_parser<br/>--help contract descriptions"]
    HLP --> DOC["E-03: docs/cli-output-contract.md<br/>+ spec 76hik-sih74 preamble correction"]
    DOC --> TST["E-04: test_adhoc_prompt_runner.py<br/>--help + exit_contract checks"]
    TST --> VAL["E-05: Whole-Set mypy, pytest,<br/>aw check all, aw sanitize"]
```

## Deferred / out of scope (with reason)

- Updating normative Section 2.1 of specification `76hik-sih74` beyond the preamble snapshot (for example adding `kiro` to Section 2.1's `<host>` rule or changing `--type` grammar): out of scope for backlog item `26wog-yab82` (the `--type prompt` selector gap is tracked in open backlog item `88wuz-zar83`).
  - Carrier: 88wuz-zar83

## Scope check

- Over-scope: none. Only the command-surface declaration, its allowlist test, the three host prompt help strings, `docs/cli-output-contract.md`, the single stale preamble paragraph of specification `76hik-sih74`, and behavioral assertions in `tests/test_adhoc_prompt_runner.py` are modified.
- Under-scope: none. Every declaration, help surface, output-contract doc section, and the stale preamble paragraph of specification `76hik-sih74` is updated and validated across the whole Set.

## Required tests / validation

- `python3 -m pytest tests/test_adhoc_prompt_runner.py tests/test_exit_vocabulary_boundary.py tests/test_command_surface_declarations.py tests/test_exit_contract_conformance.py tests/test_agent_surface_conformance.py tests/test_shared_flag_honored.py tests/test_conformance_matrix_structure.py` (`V-01`, `V-04`).
- `python3 -m mypy agent_workflows/runner_shared.py agent_workflows/runners/oc.py agent_workflows/runners/agy.py agent_workflows/runners/kiro.py agent_workflows/completion.py agent_workflows/prompt_run.py agent_workflows/research_run.py agent_workflows/command_surface.py`, bare `python3 -m pytest`, `aw check all --agent`, and `aw sanitize --agent` (`V-05`).

## Spec / documentation sync

- **Approved spec edit (declared in `- Scope-Paths:`)**: `.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md` - bounded exclusively to the dated preamble point-in-time snapshot paragraph stating `"and \`aw <host> prompt\` does not exist (the nearest shipped surface is \`aw agy exec --prompt/--file\`); both spellings exit 2."`. No normative requirements in Sections 1 through 6 are altered; the edit corrects the stale factual snapshot with a dated correction note matching the preamble's established convention.
- **Documentation sync**: `docs/cli-output-contract.md` Section 1.3 (add `aw kiro prompt`) and Section 3 / 3.1 (document exit code `10` for `aw {oc,agy,kiro} prompt`), plus `--help` text in `agent_workflows/runners/{oc,agy,kiro}.py` (zero em/en dashes).

## Open questions

None open.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste pytest output from `tests/test_exit_vocabulary_boundary.py`, `tests/test_command_surface_declarations.py`, and `tests/test_exit_contract_conformance.py` verifying `command_surface.get_declaration` returns `exit_contract == (0, 1, 2, 10)` for `"oc prompt"`, `"agy prompt"`, and `"kiro prompt"`, `(0, 1, 2)` for `"prompts run"`, and zero allowlist violations.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: paste actual CLI `--help` outputs of `python3 -m agent_workflows oc prompt --help`, `python3 -m agent_workflows agy prompt --help`, and `python3 -m agent_workflows kiro prompt --help` confirming each documents `--text`, unverified transport completion, no lifecycle transitions, and exit `10` with zero em or en dashes.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: paste `git diff docs/cli-output-contract.md` (confirming Section 1.3 lists `aw kiro prompt`, Section 3 / 3.1 documents exit `10` for `aw {oc,agy,kiro} prompt`, and zero em/en dashes were introduced) and `git diff .aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md` (confirming only the preamble snapshot paragraph changed and no normative section was edited).
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: paste the full `python3 -m pytest tests/test_adhoc_prompt_runner.py tests/test_exit_vocabulary_boundary.py tests/test_command_surface_declarations.py tests/test_exit_contract_conformance.py tests/test_agent_surface_conformance.py tests/test_shared_flag_honored.py tests/test_conformance_matrix_structure.py` output showing 0 failures.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: paste actual outputs of `python3 -m mypy agent_workflows/runner_shared.py agent_workflows/runners/oc.py agent_workflows/runners/agy.py agent_workflows/runners/kiro.py agent_workflows/completion.py agent_workflows/prompt_run.py agent_workflows/research_run.py agent_workflows/command_surface.py` (0 issues), bare `python3 -m pytest` (pass summary), `aw check all --agent` (`outcome: clean`), `aw sanitize --agent` (`outcome: clean`, `findings: 0`), `git status --short`, and the `aw commit 32wub-tic83` commit hash.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) and after prerequisite child `23qup-qot76` reaches `executed`; open questions: none open. Note for unattended runner execution: this plan declares approved specification `.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md` in `- Scope-Paths:` for the bounded preamble snapshot correction, so unattended execution requires `--ack-spec-edits <justification>` (specification `76hik-sih74` Section 2.5c). Work in an isolated git worktree, never directly on `main`. Scope fence (declared in `.aw/records/meta/32wub-tic83.jsonl`): only the declared work files plus this plan file; justify any required edit outside `- Scope-Paths:` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`. Honesty rule: paste the actual runner output of every command named in `V-01` through `V-05`; never claim a result you did not run. Commit only through `aw commit 32wub-tic83 -- <paths>`; never push. Lifecycle transition: after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass` with pasted evidence, stop in a managed runner lane so the runner runs `aw ipd finalize`; in a hand-run session run `aw ipd finalize 32wub-tic83 --actor <agent/model> --message <summary> --apply` (never use a raw `git mv` to `executed/`).
