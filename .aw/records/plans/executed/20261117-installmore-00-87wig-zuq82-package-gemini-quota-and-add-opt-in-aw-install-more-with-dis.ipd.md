---
id: 87wig-zuq82
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/87wig-zuq82.jsonl; use `aw show 87wig-zuq82`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Package gemini-quota and add opt-in aw install more with discovery tip

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

Make `gemini-quota` part of `agent-workflows`, installed after asking via `aw install more`, and advertise `aw install more` from `aw install`.

## Scope

Orchestration only: sequence the two child plans below (`14nep-vod52` Order 01 and `50siz-wuf70` Order 02) in dependency order and confirm each reaches `executed`. No code, test, or record work of its own.

## Goal

Coordinate packaging `gemini-quota` inside `agent_workflows` and wiring `aw install more` plus its `aw install` discovery tip across two sequenced child plans.

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Child sequencing

- [ ] E-01 CONFIRM 14nep-vod52 REACHED executed
  - Depends on: none
  - Expected outcome: `20261117-installmore-01-14nep-vod52-add-gemini-quota-cli-module-and-behavioral-tests-to-agent-wo.ipd.md` (Order 01) is in `.aw/records/plans/executed/` with `status: executed`, providing `agent_workflows/gemini_quota.py` and `tests/test_gemini_quota.py`.
  - Execution state: pending

- [ ] E-02 CONFIRM 50siz-wuf70 REACHED executed
  - Depends on: E-01
  - Expected outcome: `20261117-installmore-02-50siz-wuf70-add-aw-install-more-opt-in-companion-installer-and-discovery.ipd.md` (Order 02) is in `.aw/records/plans/executed/` with `status: executed`, providing `aw install more` (`gemini-quota` and `agy-quota` launchers), the opt-in prompt, the `aw install` discovery tip, docs, and tests.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `14nep-vod52` | `20261117-installmore-01-14nep-vod52-add-gemini-quota-cli-module-and-behavioral-tests-to-agent-wo.ipd.md` | Package `gemini-quota` into `agent_workflows/gemini_quota.py` with stdlib-only dependencies and behavioral tests in `tests/test_gemini_quota.py` | none |
| 02 | `50siz-wuf70` | `20261117-installmore-02-50siz-wuf70-add-aw-install-more-opt-in-companion-installer-and-discovery.ipd.md` | Add extensible `install_more` catalog and ask-first `aw install more` command, emit `aw install more` tip after `aw install`, update docs, and run full verification | Order 01 |

## Completion criteria (the whole Set is done only when)

- `agent_workflows/gemini_quota.py` runs standalone (`python3 -m agent_workflows.gemini_quota --help`) and passes `tests/test_gemini_quota.py` (`aw check-local-leaks` clean). Owner: `14nep-vod52`
- `aw install more` presents available extras (`gemini-quota`), prompts before writing, installs executable launchers under `--bin-dir` / `$XDG_BIN_HOME` / `~/.local/bin`, `aw install` displays the discovery tip once per run when uninstalled extras remain, and `tests/test_install_more.py` + `tests/test_command_surface_declarations.py` + `tests/test_exit_contract_conformance.py` + `README.md` are updated and verified. Owner: `50siz-wuf70`

## Cross-IPD validation

- Whole-Set integration, CLI contract conformance, leak checking, and full core pytest verification across both modules are performed by `50siz-wuf70` (Order 02) after `14nep-vod52` lands. Owner: `50siz-wuf70`

## Deferred / out of scope (with reason)

- Unattended default installation without user consent, dotfile RC modification, and additional extras beyond `gemini-quota` and its `agy-quota` alias: handled or explicitly deferred by `50siz-wuf70`.
  - Carrier: 50siz-wuf70
  - Carrier-Evidence: .aw/records/plans/executed/20261117-installmore-02-50siz-wuf70-add-aw-install-more-opt-in-companion-installer-and-discovery.ipd.md

## Scope check

- Over-scope: none.
- Under-scope: none. All implementation, wiring, documentation, and cross-module validation are owned by `14nep-vod52` and `50siz-wuf70`.

## Required tests / validation

- This orchestrator runs no tests of its own; child validation is executed by `14nep-vod52` (`tests/test_gemini_quota.py`, core suite) and `50siz-wuf70` (`tests/test_install_more.py`, `tests/test_gemini_quota.py`, `tests/test_command_surface_declarations.py`, `tests/test_exit_contract_conformance.py`, core suite).

## Open questions

None in `87wig-zuq82` itself (`14nep-vod52` reached `executed` on 2026-11-27; `50siz-wuf70` is `reviewed` with no blocking open questions).

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)—as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction—name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste `aw find plans 14nep-vod52` confirming `20261117-installmore-01-14nep-vod52-add-gemini-quota-cli-module-and-behavioral-tests-to-agent-wo.ipd.md` is in `.aw/records/plans/executed/` with `status: executed`.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste `aw find plans 50siz-wuf70` confirming `20261117-installmore-02-50siz-wuf70-add-aw-install-more-opt-in-companion-installer-and-discovery.ipd.md` is in `.aw/records/plans/executed/` with `status: executed`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract (proceed only after human approval, `status: approved` in `aw show 87wig-zuq82`, or runner dispatch of an approved plan):
- **Open questions**: None in `87wig-zuq82` itself; child-level open questions are gated inside `14nep-vod52` (already `executed`) and `50siz-wuf70` before child execution.
- **Scope fence**: Declared work paths are listed in `scope_paths` in `.aw/records/meta/87wig-zuq82.jsonl` (inspected with `aw show 87wig-zuq82`). An out-of-scope edit must be justified at finalize with `--scope-reason`, and any declared path left unmodified must be acknowledged with `--scope-ack`.
- **Safety stop**: Stop and report only on a genuinely unsafe condition (such as an unresolvable concurrent-edit conflict or a child plan failing to reach `executed`).
- **Evidence honesty**: MUST paste the actual `aw find plans` output confirming both children reached `.aw/records/plans/executed/` with `status: executed` before marking `V-01`/`V-02` `pass`.
- **Commit and push**: Commit only orchestrator-owned changes, limited to named paths, via `aw commit 87wig-zuq82 -- <paths>`. Never use `git add -A`, `git commit -a`, or `--no-verify`, and never push without an explicit human directive.
- **Lifecycle transition**: Sequence execution as `14nep-vod52` -> `50siz-wuf70`. Once both children reach `executed` on disk, the runner retires `87wig-zuq82` automatically (for a hand executor: start with `aw ipd begin 87wig-zuq82 --actor <agent/model>` and finalize after the evidence commit with `aw ipd finalize 87wig-zuq82 --actor <agent/model> --message "<summary>" --apply` once `aw ipd lint --phase pre-transition 87wig-zuq82` conforms); never perform a hand `git mv` to `executed/`.
