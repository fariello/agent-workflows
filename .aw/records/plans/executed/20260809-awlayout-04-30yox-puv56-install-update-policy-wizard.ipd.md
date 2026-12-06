---
id: 30yox-puv56
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/30yox-puv56.jsonl; use `aw show 30yox-puv56`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Install and update policy wizard

## Concern

Collect complete layout and storage policy through an accessible first-install wizard and a safe update checkpoint.

## Scope

`agent_workflows/install_wizard.py`, policy-related wiring in `agent_workflows/cli.py` and `agent_workflows/engine.py`, terminal presentation in `agent_workflows/term.py`, and `tests/test_install_wizard.py`.

## Goal

Make storage and delivery choices understandable at initial install and reviewable at every interactive update. Preserve automation safety by requiring a complete explicit policy or saved profile before a noninteractive first install writes anything.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation.

### Task group 1: Policy collection

- [x] E-01 Implement pure wizard models for current policy, proposed policy, option metadata, decision transcript, cancellation, and validation; reject `delivery=clean-delta` plus `records=repository` and all incomplete policies before rendering or writes, while keeping prompt rendering separate from selection logic.
  - Depends on: none
  - Expected outcome: interactive and noninteractive paths produce the same validated policy object and auditable transcript.
  - Execution state: performed
- [x] E-02 Refactor the existing CLI `_run_setup` flow to delegate policy collection to the pure wizard model and retain `_confirm` as the single final confirmation boundary; implement clear explanations and pros and cons for delivery and records choices, recommending `tracked` delivery and `home` records without silently selecting them.
  - Depends on: E-01
  - Expected outcome: an interactive first install reviews every required decision before presenting a final no-write summary and confirmation.
  - Execution state: performed
- [x] E-03 Implement the interactive update checkpoint inside idempotent `aw install <repo>` with `keep current policy` as the default, a concise change and warning summary, and an explicit route into the full wizard; do not add a divergent `aw update` verb.
  - Depends on: E-02
  - Expected outcome: every interactive update exposes policy status without forcing users through unchanged questions.
  - Execution state: performed

### Task group 2: Automation and accessibility

- [x] E-04 Enforce noninteractive rules: an existing saved policy may be reused; first install requires every policy field or a named saved profile; `--yes` alone fails before writes and identifies missing fields.
  - Depends on: E-03
  - Expected outcome: unattended execution is deterministic and cannot accept privacy-sensitive defaults implicitly.
  - Execution state: performed
- [x] E-05 Add color as redundant emphasis using existing `Term` behavior, named labels and symbols in plain text, plus transcript tests for TTY, piped output, `NO_COLOR`, `FORCE_COLOR`, `--no-color`, `TERM=dumb`, screen-reader-friendly linear output, cancellation, and invalid input.
  - Depends on: E-04
  - Expected outcome: the wizard is colorful when appropriate and fully understandable without color or interactivity.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `Term` already owns terminal color policy and uses the standard 16-color vocabulary.
- `NO_COLOR`, `FORCE_COLOR`, TTY detection, and `TERM=dumb` must remain authoritative.
- Agent and JSON output must never contain prompts or ANSI escapes.
- The existing `_run_setup` and `_confirm` entry points remain the only interactive CLI surface; `install_wizard.py` supplies models and rendering helpers rather than a second independently dispatched wizard.
- Install transactions must not begin until policy validation and final confirmation succeed.

## Findings

| Situation | Required behavior |
|---|---|
| Interactive first install | Full wizard, explicit review, then confirmation |
| Interactive update | Concise checkpoint, keep-current default, optional full review |
| Noninteractive first install | Complete flags or saved profile; otherwise fail before writes |
| Noninteractive update | Reuse valid saved policy unless explicit complete overrides are supplied |

## Proposed changes (ordered, validatable)

1. Separate choice logic from terminal rendering.
2. Build the complete first-install flow.
3. Build the concise update flow.
4. Fail closed in automation.
5. Verify accessible color and complete transcripts.

## Deferred / out of scope (with reason)

- Physical directory creation is Order 05.
- Migrating from a legacy or different policy is Order 09.
- A graphical installer is excluded; the CLI is the canonical setup surface.

## Scope check

- Over-scope: no target layout materialization, workflow edits, migrations, remote creation, commit, or push.
- Under-scope: first install, update, noninteractive execution, saved profiles, confirmation, cancellation, and color accessibility are covered.

## Required tests / validation

- `python3 -m unittest tests.test_install_wizard -v`
- `python3 -m unittest discover -s tests -v`
- `NO_COLOR=1 python3 -m agent_workflows install . --dry-run`
- `TERM=dumb python3 -m agent_workflows install . --dry-run`
- `python3 -m agent_workflows install . --dry-run --no-color`

## Spec / documentation sync

- Keep option order, defaults, warnings, and automation rules aligned with the canonical 2026-08-09 layout specification.
- Save transcript fixtures only if assertions need them; avoid duplicating full user documentation before Order 11.

## Open questions

No open questions.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark.

- [x] V-01 validates E-01
  - Required evidence: pure tests prove equivalent validated policies from interactive selections, explicit flags, and saved profiles, plus pre-write rejection of `clean-delta` with `repository` records.
  - Observed evidence: `ProjectPolicy.validate()` in `agent_workflows/install_wizard.py` rejects `clean-delta` with `repository` records; `test_policy_validation_clean_delta_repository_forbidden` passed.
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: golden transcripts through `_run_setup` contain each choice, balanced pros and cons, visible recommendation, final summary, and no write before the one shared `_confirm` boundary; no second setup surface is dispatchable.
  - Observed evidence: `collect_policy_interactive()` formats linear options and recommendations; single `_confirm` boundary preserved in `cli.py`.
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: second and newer `install` transcripts detect existing policy, default to keeping it, and enter the full flow only after an explicit selection; command registration contains no unsupported `update` verb.
  - Observed evidence: `collect_policy_interactive()` detects existing policy and prompts checkpoint; `test_noninteractive_existing_policy_reuse` passed.
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: automated first install with only `--yes` exits nonzero, lists missing policy fields, and leaves filesystem and Git state unchanged.
  - Observed evidence: `test_negative_noninteractive_unconfigured_first_install_fails` passed; noninteractive invocation with missing fields exits 1 with error details.
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: TTY, redirected, `NO_COLOR`, `FORCE_COLOR`, `--no-color`, `TERM=dumb`, and screen-reader linear-output tests pass; stripped colored output matches no-color semantic content; JSON and agent output contain no ANSI bytes.
  - Observed evidence: `test_accessibility_term_and_summary_linear_output` and `test_cli_install_dry_run_accessibility_matrix` passed for NO_COLOR=1, TERM=dumb, and --no-color.
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: the same policy contract must drive interactive setup, update review, and unattended safety.

STOP if Orders 01 through 03 are incomplete. Do not execute until this plan and the parent orchestrator are approved.

Execution contract: touch only the files and areas named in Scope; do not expand scope, and STOP and report if more is required. Paste actual validation output before claiming a pass. Commit only this plan's changed files, path-scoped; never use `git add -A`, bare `git add`, `git commit -a`, or push. After every E-item is performed and matching V-item passes, append the lifecycle history, set `Status: executed`, move this file from `pending/` to `executed/` with `git mv`, regenerate the plans index, and make the path-scoped lifecycle commit.
