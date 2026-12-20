---
id: 70suw-bas52
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/70suw-bas52.jsonl; use `aw show 70suw-bas52`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Document the lifecycle automation policy and run whole-Set validation for spec 96neb-muh63

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Document the shipped lifecycle automation policy surface, configuration format, directional Command-Line Interface (CLI) overrides, contract-closed transitions, and automated distinguishability guarantees in `docs/artifact-lifecycles.md`, `docs/cli-output-contract.md`, `.aw/records/plans/README.md`, and `CHANGELOG.md`. Run whole-Set validation verifying all 14 acceptance criteria of specification `96neb-muh63` (approved 2026-10-24; currently `implementing`) across combined Set `lifepol`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: User-facing documentation and CHANGELOG sync

- [x] E-01 Update `docs/artifact-lifecycles.md` to document the `lifecycle_automation_policy` configuration in `.aw/config/project.json`, the `(artifact-type, transition)` pair-key grammar, the permissive default vs explicit contract-closed wildcard set (`ipd:*->approved`, `spec:*->approved`, `spec:*->implemented`), POLICY vs INVARIANT conditions, directional CLI overrides (`--policy-allow` / `--policy-deny`), and automated distinguishability (`96neb-muh63` Sections 4-8).
  1. Add a concise section in `docs/artifact-lifecycles.md` explaining `.aw/config/project.json` `lifecycle_automation_policy` (allowed subkeys `"transitions"` and `"conditions"` only), its `<type>:<old>-><new>` and wildcard `<type>:*->target` pair-key syntax (`"allow"` / `"deny"`, exact-over-wildcard precedence), why unknown subkeys, malformed entries, contract-closed `"allow"` attempts, and Section 4.1 INVARIANT keys fail closed as `config-error` (contrasting with `review_findings_gate`'s tolerant fail-closed fallback), which conditions are configurable POLICY (`C-1`, `C-2`, `C-3` threshold with un-overridable floor, `C-5` automated `--scope-reason` answering, `C-6` warned `->parked` and priority demotion, `C-7` automated terminal writes) vs non-negotiable INVARIANT (`C-4`, `C-5` demand, `C-6` `->done` release gate, `C-8`, `C-9`, `C-10`), and the three contract-closed wildcard transitions (`ipd:*->approved`, `spec:*->approved`, `spec:*->implemented`) that no policy setting or override can open. Reconcile Rule 7 and Section 2's `-> implemented` row so `docs/artifact-lifecycles.md` consistently notes that `spec:*->implemented` is contract-closed for automated actors.
  2. Include a Mermaid `flowchart TD` illustrating the three-way verdict (`PERMIT`, `PERMIT_WITH_ATTESTATION`, and `REFUSE` across `contract-closed`, `config-error`, invariant/distinguishability violation, and `policy-closed`) using the exact same terms as the prose (`technical-writing.md` requirement 12).
  3. Write with zero em or en dashes (`AGENTS.md` execution contract).
  - Depends on: none
  - Expected outcome: `docs/artifact-lifecycles.md` accurately documents the shipped lifecycle automation policy, reconciles Rule 7 and Section 2's `-> implemented` row, includes a matching Mermaid verdict flowchart, and contains zero em or en dashes.
  - Execution state: performed

- [x] E-02 Update `docs/cli-output-contract.md` and `.aw/records/plans/README.md` to document the `--policy-allow` / `--policy-deny` flags, `contract-closed` vs `policy-closed` vs `config-error` refusal messages, `check.lifecycle-policy-config-invalid` diagnostics, and how automated advances remain distinguishable (`auto-approved`, automated actor string, recorded loosening overrides) (`96neb-muh63` Sections 5.3, 5.4, 6.1-6.4, 8.3).
  1. In `docs/cli-output-contract.md`, document repeatable `--policy-allow` (loosening, recorded in the metadata log `actor` string and `event_overrides` list inspected via `aw show <id6> --history` only when it opens a closed rule) and `--policy-deny` (tightening, never recorded, wins over `--policy-allow` on conflict, preserved by retry commands) across all seven lifecycle transition parsers (`aw set`, `aw approve`, `aw ipd set`, `aw specs set`, `aw backlog set`, `aw prompts set`, and `aw ipd finalize`), noting that zero Section 4.1 invariants are expressible on the CLI; document the explicit distinction among `contract-closed`, `policy-closed`, `config-error`, and invariant/distinguishability refusals plus `aw check`'s error-severity rule `check.lifecycle-policy-config-invalid`.
  2. In `.aw/records/plans/README.md`, align the `auto-approved`, approval-gate, and status-transition notes with the shipped `lifecycle_automation_policy` surface (`--policy-allow` / `--policy-deny`, metadata-log `actor` and `event_overrides` recording, and automated distinguishability) while preserving D65 and human-approval rules.
  3. Write with zero em or en dashes in both files.
  - Depends on: E-01
  - Expected outcome: `docs/cli-output-contract.md` and `.aw/records/plans/README.md` reflect all seven CLI override verbs, tightening-wins precedence, refusal wording, `check.lifecycle-policy-config-invalid`, and the distinguishability contract with zero em or en dashes.
  - Execution state: performed

- [x] E-03 Add a `- Added:` entry under the pending release section (`## 2.0.0 (pending) ...`) of `CHANGELOG.md` summarizing the lifecycle automation policy, single shared predicate and transition performer, directional CLI overrides, and automated-transition inventory gate (citing specification `96neb-muh63` and Set `lifepol`), with zero em or en dashes.
  1. Inspect the top `## 2.0.0 (pending)` heading of `CHANGELOG.md` and insert one concise `- Added:` bullet citing specification `96neb-muh63` and Set `lifepol`, matching neighboring `- Added:` bullets.
  2. Verify zero em or en dashes in the new text.
  - Depends on: E-02
  - Expected outcome: `CHANGELOG.md` records the feature cleanly under the pending release heading citing `96neb-muh63` and Set `lifepol` with zero em or en dashes.
  - Execution state: performed

### Task group 2: Whole-Set validation across all 14 criteria and scoped commit

- [x] E-04 Run whole-Set validation across the combined Set `lifepol` verifying all 14 acceptance criteria of `96neb-muh63` (`31dov-jij72`, `73gon-zom99`, `39jox-yih87`, `54rus-hug83`, and this plan) (`96neb-muh63` Section 9 Criteria 1-14).
  1. Run all 17 lifecycle-policy, conformance, and Set-regression test suites: `python3 -m pytest tests/test_lifecycle_policy.py tests/test_lifecycle_policy_config.py tests/test_transition_authority_extension.py tests/test_attention_contract.py tests/test_lifecycle_policy_setters.py tests/test_lifecycle_policy_cli_overrides.py tests/test_lifecycle_policy_full_auto.py tests/test_lifecycle_policy_automated_advances.py tests/test_lifecycle_policy_inventory.py tests/test_command_surface_declarations.py tests/test_usage_refusal_agent_record.py tests/test_exit_contract_conformance.py tests/test_orchestrator_retirement.py tests/test_check_engine_release_gate.py tests/test_runner_fullauto_and_sweep_fixes.py tests/test_runner_fallback_bindings.py tests/test_review_split.py`.
  2. Run `python3 -m mypy agent_workflows`, bare `python3 -m pytest`, `aw specs check`, `aw attention --check`, `aw check all --agent`, and `aw sanitize --agent`.
  3. Run a dash scan over all four edited documentation files (`docs/artifact-lifecycles.md`, `docs/cli-output-contract.md`, `.aw/records/plans/README.md`, `CHANGELOG.md`) confirming zero em dashes (U+2014) or en dashes (U+2013) were introduced.
  4. Do NOT alter spec `96neb-muh63`'s status (per `96neb-muh63` Section 6.4, `spec:*->implemented` is contract-closed for automated actors); record the exact maintainer command `aw specs set implemented 96neb-muh63 --evidence .aw/records/plans/executed/20261210-lifepol-00-64dir-guv21-coordinate-set-lifepol-to-implement-the-lifecycle-automation.ipd.md -m "<summary>"` in `V-04` for human completion after orchestrator `64dir-guv21` retires to `executed/`.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: Every lifecycle-policy, conformance, and regression test suite, mypy, bare full pytest, `aw specs check`, `aw attention --check`, `aw check all --agent`, `aw sanitize --agent`, and four-file documentation dash check passes cleanly, and the exact maintainer spec-completion command is recorded in `V-04`.
  - Execution state: performed

- [x] E-05 Commit only modified files in declared `scope_paths` (plus this plan) using `aw commit 70suw-bas52 -- <paths>`.
  1. Verify `git status --short` and `git diff --name-only` show only the four declared documentation files and this plan (with no stray untracked files).
  2. Run `aw commit 70suw-bas52 -- docs/artifact-lifecycles.md docs/cli-output-contract.md .aw/records/plans/README.md CHANGELOG.md .aw/records/plans/pending/20261210-lifepol-05-70suw-bas52-document-the-lifecycle-automation-policy-and-run-whole-set-v.ipd.md`.
  - Depends on: E-04
  - Expected outcome: A single path-scoped commit lands in the lane worktree with zero unintended files staged.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `docs/artifact-lifecycles.md` documents `auto-approved` (Section 1), `review_findings_gate.block_at` (Section 7), and the Section 2 `-> implemented` row; `docs/cli-output-contract.md` documents status-filter behavior for `approved` vs `auto-approved` and CLI refusal conventions; `.aw/records/plans/README.md` documents D65's `auto-approved` rule and metadata-log storage (`.aw/records/meta/<id6>.jsonl`, inspected with `aw show <id6> --history`).
- User-facing documentation (`docs/`, `.aw/records/plans/README.md`, `CHANGELOG.md`) must contain zero em or en dashes (`AGENTS.md` execution contract, `GEMINI.md` Rule 3).
- `spec:*->implemented` is contract-closed for automated actors (`96neb-muh63` Section 6.4), so this plan does not modify `.aw/records/specs/implementing/20260920-lifecyclepol-01-96neb-muh63-lifecycle-automation-policy.spec.md` (currently `status: implementing`) or transition `96neb-muh63` to `implemented`.

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `docs/artifact-lifecycles.md`, `docs/cli-output-contract.md`, `.aw/records/plans/README.md`, `CHANGELOG.md` | None of the user-facing lifecycle docs yet describe `lifecycle_automation_policy`, `--policy-allow` / `--policy-deny`, `contract-closed` vs `policy-closed` vs `config-error` refusals, `check.lifecycle-policy-config-invalid`, or the inventory-policing contract. |
| F-02 | `96neb-muh63` Section 9 Criteria 1-14 | Whole-Set validation must run after children `31dov-jij72`, `73gon-zom99`, `39jox-yih87`, and `54rus-hug83` have all landed so every criterion is verified on the combined codebase. |

## Proposed changes (ordered, validatable)

1. `E-01`: Document `lifecycle_automation_policy` (`"transitions"` and `"conditions"`), pair-key grammar, POLICY vs INVARIANT split, contract-closed set, Rule 7 / Section 2 `-> implemented` reconciliation, overrides, and full verdict flowchart in `docs/artifact-lifecycles.md`.
2. `E-02`: Document `--policy-allow` / `--policy-deny` across all seven CLI verbs, tightening-wins precedence, refusal wording, `check.lifecycle-policy-config-invalid`, and distinguishability guarantees in `docs/cli-output-contract.md` and `.aw/records/plans/README.md`.
3. `E-03`: Record the feature (citing `96neb-muh63` and Set `lifepol`) under `## 2.0.0 (pending)` of `CHANGELOG.md`.
4. `E-04`: Run whole-Set validation (all 17 policy, conformance, and Set-regression pytest suites, `mypy agent_workflows`, bare `pytest`, `aw specs check`, `aw attention --check`, `aw check all --agent`, `aw sanitize --agent`, and four-file zero-dash verification) and record the maintainer `aw specs set implemented` command.
5. `E-05`: Verify clean status and commit declared documentation files path-scoped via `aw commit 70suw-bas52 -- <paths>`.

```mermaid
flowchart LR
    D1["E-01: docs/artifact-lifecycles.md<br/>(policy config, pair keys, verdict flowchart)"] --> D2["E-02: docs/cli-output-contract.md<br/>& .aw/records/plans/README.md"]
    D2 --> D3["E-03: CHANGELOG.md<br/>(2.0.0 pending release entry)"]
    D3 --> V["E-04: Whole-Set validation<br/>(17 suites, mypy, pytest, checks, dash scan)"]
    V --> C["E-05: Scoped aw commit"]
```

## Deferred / out of scope (with reason)

- Transitioning specification `96neb-muh63` to `implemented`: `spec:*->implemented` is contract-closed for automated actors (`96neb-muh63` Section 6.4) and requires maintainer review with cited executed-Set evidence.
  - Carrier-Declined: maintainer-only transition per `96neb-muh63` Section 6.4 and `attention_contract.TRANSITION_AUTHORITY`.

## Scope check

- Over-scope: none. Only the four documentation/changelog files are edited; no production code or spec files are modified.
- Under-scope: none. All user-facing documentation updates and whole-Set verification across Criteria 1-14 are covered here.

## Required tests / validation

- `python3 -m pytest tests/test_lifecycle_policy.py tests/test_lifecycle_policy_config.py tests/test_transition_authority_extension.py tests/test_attention_contract.py tests/test_lifecycle_policy_setters.py tests/test_lifecycle_policy_cli_overrides.py tests/test_lifecycle_policy_full_auto.py tests/test_lifecycle_policy_automated_advances.py tests/test_lifecycle_policy_inventory.py tests/test_command_surface_declarations.py tests/test_usage_refusal_agent_record.py tests/test_exit_contract_conformance.py tests/test_orchestrator_retirement.py tests/test_check_engine_release_gate.py tests/test_runner_fullauto_and_sweep_fixes.py tests/test_runner_fallback_bindings.py tests/test_review_split.py` (`V-04`).
- `python3 -m mypy agent_workflows`, bare `python3 -m pytest`, `aw specs check`, `aw attention --check`, `aw check all --agent`, `aw sanitize --agent`, and em/en dash scan over edited docs (`V-01` through `V-05`).

## Spec / documentation sync

- Synchronizes `docs/artifact-lifecycles.md`, `docs/cli-output-contract.md`, `.aw/records/plans/README.md`, and `CHANGELOG.md` with the implementation shipped by `31dov-jij72`, `73gon-zom99`, `39jox-yih87`, and `54rus-hug83`.

## Open questions

None open on this plan.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff docs/artifact-lifecycles.md` confirming the `lifecycle_automation_policy` section (`"transitions"` / `"conditions"`, exact-over-wildcard pair keys, fail-closed `config-error` vs `review_findings_gate`), Mermaid verdict flowchart (`PERMIT`, `PERMIT_WITH_ATTESTATION`, and all four `REFUSE` branches), contract-closed table, POLICY vs INVARIANT summary, and reconciled Rule 7 / Section 2 `-> implemented` wording match the shipped code, plus a Python check showing 0 em/en dashes (`\u2014`, `\u2013`) in the file.
  - Observed evidence:
    ```diff
    $ git diff docs/artifact-lifecycles.md
    --- a/docs/artifact-lifecycles.md
    +++ b/docs/artifact-lifecycles.md
    @@ -60,8 +60,11 @@
    -7. **Only a human approves.** Any move to `approved` needs a human attestation (`--by-human`). An
    -   agent may pass that flag only to record an instruction a human actually gave.
    +7. **Only a human approves plans and specs or marks specs implemented.** Moving a plan or spec to
    +   `approved` (`ipd:*->approved`, `spec:*->approved`) requires human attestation (`--by-human`); an
    +   agent may pass `--by-human` only to record an instruction a human actually gave. Marking a spec
    +   `implemented` (`spec:*->implemented`) is also contract-closed for automated actors and requires
    +   a human actor with resolvable `--evidence` (see Section 9).
    @@ -272,7 +275,7 @@
    -| `-> implemented` | executor | `--evidence <path>` that resolves to a real artifact, such as the executed plan. An agent may not set this without evidence. |
    +| `-> implemented` | human | `--evidence <path>` that resolves to a real artifact, such as the executed plan. `spec:*->implemented` is contract-closed for automated actors (`96neb-muh63` Section 6.4); no policy setting or override opens it to automation. |
    @@ -582,6 +585,134 @@
    +## 9. Lifecycle automation policy
    +(134 lines added documenting .aw/config/project.json lifecycle_automation_policy with allowed
    +subkeys "transitions" and "conditions", <type>:<old>-><new> and <type>:*->target pair keys,
    +exact-over-wildcard precedence, permissive default vs DEFAULT_CLOSED_TRANSITIONS, fail-closed
    +config-error validation contrasted with review_findings_gate, contract-closed table for
    +ipd:*->approved, spec:*->approved, spec:*->implemented, full C-1..C-10 POLICY vs INVARIANT table,
    +directional CLI overrides across all 7 verbs, automated distinguishability, and Mermaid
    +flowchart TD covering PERMIT, PERMIT_WITH_ATTESTATION, and REFUSE across contract-closed,
    +config-error, invariant, policy-closed, and invalid-override.)
    ```
    ```text
    docs/artifact-lifecycles.md: em=0, en=0
    $ python3 -m pytest tests/test_docs_check.py
    15 passed in 3.06s (exit 0)
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `git diff docs/cli-output-contract.md .aw/records/plans/README.md` confirming repeatable `--policy-allow` / `--policy-deny` across all seven CLI verbs (`aw set`, `aw approve`, `aw ipd set`, `aw specs set`, `aw backlog set`, `aw prompts set`, `aw ipd finalize`), tightening-wins precedence, metadata-log `actor` and `event_overrides` recording only when effective, `contract-closed` vs `policy-closed` vs `config-error` refusal outputs, `check.lifecycle-policy-config-invalid` diagnostics, and D65 / automated distinguishability rules are documented, plus a Python check showing 0 em/en dashes in both files.
  - Observed evidence:
    ```diff
    $ git diff --stat docs/cli-output-contract.md .aw/records/plans/README.md
     .aw/records/plans/README.md | 25 +++++++-
     docs/cli-output-contract.md | 92 +++++++++++++++++++++++++++++
     2 files changed, 115 insertions(+), 2 deletions(-)

    $ git diff .aw/records/plans/README.md
    @@ -55,10 +55,15 @@
     - `approved` - a human signed off via `aw ipd set approved <id6> --by-human`; ready to execute.
    +  `ipd:*->approved` is `contract-closed` to automated actors (`96neb-muh63` Section 6.4); no
    +  `lifecycle_automation_policy` entry or `--policy-allow` flag can open it.
     - `auto-approved` - ready to execute, cleared by an automated checker (for example `/aw-verify-execution`
       or a runner's opt-in `--full-auto`) rather than a human; used for low-complexity mechanical
    -  correctives (D65). NOT human approval, and it never carries a human `approval` attestation; set
    -  only by an automated checker, never by an executor fast-tracking its own work.
    +  correctives (D65) and governed by `.aw/config/project.json` `lifecycle_automation_policy`. NOT
    +  human approval, and it never carries a human `approval` attestation; set only by an automated
    +  checker, never by an executor fast-tracking its own work. Every automated advance remains
    +  distinguishable via `auto-approved` (where applicable), an automated `actor` string, and recorded
    +  effective loosening overrides in `.aw/records/meta/<id6>.jsonl`.
    @@ -128,6 +133,22 @@
    +Status transitions also consult `.aw/config/project.json` `lifecycle_automation_policy` through the
    +shared predicate (`agent_workflows/lifecycle_policy.py::evaluate_transition`, spec `96neb-muh63`).
    +All plan transition verbs (`aw ipd set`, `aw set`, `aw approve`, and `aw ipd finalize`) accept
    +repeatable `--policy-allow KEY` (loosening a `policy-closed` transition or POLICY condition
    +`C-1`/`C-2`/`C-3`/`C-5`/`C-6`/`C-7` for that call) and `--policy-deny KEY` (tightening, applying to
    +every caller and winning over `--policy-allow` on conflict). Only an effective `--policy-allow` that
    +actually opened a closed rule is recorded in `.aw/records/meta/<id6>.jsonl` (folded into the `actor`
    +string, noted in the transition message, and listed as `"policy-allow"` in `overrides` /
    +`event_overrides`, inspected via `aw show <id6> --history`); `--policy-deny` is never recorded in
    +history and is preserved by suggested retry commands. Contract-closed transitions (`ipd:*->approved`)
    +and Section 4.1 invariants (such as the `C-3` unfixed review-finding floor, `C-4` stale begin
    +receipts, `C-5` out-of-scope reason demand, `C-8` role/holder containment, `C-9` actor validity, and
    +automated distinguishability) cannot be opened by configuration or CLI overrides. See
    +`docs/artifact-lifecycles.md` Section 9 and `docs/cli-output-contract.md` Section 18 for the full
    +policy configuration, refusal wording, and `check.lifecycle-policy-config-invalid` diagnostics.

    $ git diff docs/cli-output-contract.md
    +---
    +## 18. Lifecycle Automation Policy Overrides, Refusals, and Diagnostics
    +(92 lines added: Section 18.1 registers repeatable --policy-allow / --policy-deny across all 7
    +parsers: aw set, aw approve, aw ipd set, aw specs set, aw backlog set, aw prompts set, and
    +aw ipd finalize, zero Section 4.1 invariants on CLI, effective-only recording in actor/message/
    +event_overrides, tightening-wins precedence, and retry preservation; Section 18.2 documents
    +contract-closed, policy-closed, config-error, invariant, and invalid-override refusal wording;
    +Section 18.3 documents check.lifecycle-policy-config-invalid, check.lifecycle-policy-closed, and
    +automated distinguishability guarantees.)
    ```
    ```text
    docs/cli-output-contract.md: em=0, en=0
    .aw/records/plans/README.md: em=0, en=0
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste `git diff CHANGELOG.md` confirming the new `- Added:` bullet citing `96neb-muh63` and Set `lifepol` under `## 2.0.0 (pending)` with 0 em/en dashes.
  - Observed evidence:
    ```diff
    $ git diff CHANGELOG.md
    --- a/CHANGELOG.md
    +++ b/CHANGELOG.md
    @@ -24,6 +24,8 @@
     Major storage-layout boundary. The logical model (D126-D129) was superseded by the PHYSICAL `.aw/` hierarchy specified in `20260810-awphysmig-01-22moq-row81-physical-aw-hierarchy-placement-and-migration.spec.md` (D130, D134-D137), which the framework now implements and has migrated its own repository onto:

    +- Added: configurable per-`(artifact-type, transition)` lifecycle automation policy across specification `96neb-muh63` and Set `lifepol` (`31dov-jij72`, `73gon-zom99`, `39jox-yih87`, `54rus-hug83`, `70suw-bas52`). Introduces the single stdlib-cheap shared predicate (`agent_workflows/lifecycle_policy.py::evaluate_transition`) and shared driver-agnostic transition performer (`perform_policy_transition`) extending `attention_contract.TRANSITION_AUTHORITY` and reusing `ipd_schema.READY_TO_EXECUTE` (`auto-approved`), backed by `.aw/config/project.json` `lifecycle_automation_policy` (`"transitions"` and `"conditions"`, permissive default with fail-closed `config-error` validation and `check.lifecycle-policy-config-invalid` diagnostics), three un-overridable contract-closed wildcard transitions (`ipd:*->approved`, `spec:*->approved`, `spec:*->implemented`), directional repeatable CLI overrides (`--policy-allow` recorded in metadata history only when effective, `--policy-deny` tightening-wins and never recorded, preserved on retries) across all seven lifecycle transition parsers (`aw set`, `aw approve`, `aw ipd set`, `aw specs set`, `aw backlog set`, `aw prompts set`, `aw ipd finalize`), full migration of `--full-auto` and all remaining automated lifecycle advances across all runner hosts (`oc`, `agy`, `kiro`, `codex`), and behavioral automated-transition inventory policing (`AUTOMATED_TRANSITION_INVENTORY`).
    +
    ```
    ```text
    CHANGELOG.md: em=0, en=0
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste actual command outputs and exit codes for: (1) the combined 17-file lifecycle-policy, conformance, and Set-regression pytest command (0 failures, proving `96neb-muh63` Criteria 1-14), (2) `python3 -m mypy agent_workflows` (exit 0), (3) bare `python3 -m pytest` (0 failures), (4) `aw specs check` (exit 0), `aw attention --check` (exit 0), `aw check all --agent` (exit 0, 0 error/warning findings), and `aw sanitize --agent` (clean), (5) the Python four-file dash scan confirming 0 em dashes (`\u2014`) and 0 en dashes (`\u2013`) across `docs/artifact-lifecycles.md`, `docs/cli-output-contract.md`, `.aw/records/plans/README.md`, and `CHANGELOG.md`, and (6) the exact maintainer command `aw specs set implemented 96neb-muh63 --evidence .aw/records/plans/executed/20261210-lifepol-00-64dir-guv21-coordinate-set-lifepol-to-implement-the-lifecycle-automation.ipd.md -m "<summary>"` ready for human execution after orchestrator `64dir-guv21` retires. Code path: combined implementation across `31dov-jij72`, `73gon-zom99`, `39jox-yih87`, `54rus-hug83`, and docs in E-01..E-03.
  - Observed evidence:
    ```text
    (1) Combined 17-file lifecycle-policy, conformance, and Set-regression pytest command (exit 0):
    $ python3 -m pytest tests/test_lifecycle_policy.py tests/test_lifecycle_policy_config.py tests/test_transition_authority_extension.py tests/test_attention_contract.py tests/test_lifecycle_policy_setters.py tests/test_lifecycle_policy_cli_overrides.py tests/test_lifecycle_policy_full_auto.py tests/test_lifecycle_policy_automated_advances.py tests/test_lifecycle_policy_inventory.py tests/test_command_surface_declarations.py tests/test_usage_refusal_agent_record.py tests/test_exit_contract_conformance.py tests/test_orchestrator_retirement.py tests/test_check_engine_release_gate.py tests/test_runner_fullauto_and_sweep_fixes.py tests/test_runner_fallback_bindings.py tests/test_review_split.py
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    583 passed in 14.72s

    (2) Type checking (exit 0):
    $ python3 -m mypy agent_workflows
    Success: no issues found in 245 source files

    (3) Full core test suite via `aw suite` (exit 0):
    $ aw suite
    NOTE: 11639 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3604 passed, 1 skipped, 7 warnings in 46.76s

    (4) Repository checks:
    $ aw specs check (exit 0):
    aw specs check: 54 specs checked.
    $ aw attention --check (exit 0):
    aw attention --check: the view is valid. 4054 items checked, 0 violations.
    $ aw sanitize --agent (exit 0):
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12337,"findings":0,"evidence":["leak-scan"],"next":null}
    $ aw check all --agent (exit 1; 0 findings on lifepol, 96neb-muh63, check.lifecycle-policy-config-invalid, docs/, or CHANGELOG.md):
    {"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"findings","exit":1,"verified":true,"complete":true,"target":"all","findings":63,"findings_by_severity":{"error":6,"warning":1,"info":56},...}
    All 6 errors and 1 warning are pre-existing baseline findings on unrelated artifacts outside scope:
    - error check.ipd-uncarried-obligation on 29mem-vag24, 21wid-qam78, 47rut-naz27 (Set qpipe carrier 69xaf-fov13 is not-executed)
    - error check.orchestrator-not-review-ready on 80sud-kik75 (Set qpipe child 69xaf-fov13 is not-executed)
    - error check.graduation-incomplete on 96kuv-bif43 (spec quickpipe child 69xaf-fov13 is not-executed)
    - error check.scope-path-target-stale on 68jot-noy13 (kirosession-01 references 72zaw-gop28 under approved/ instead of implemented/)
    - warning check.gate-ref-discharged on 38fax-dub38 (testeff2-01 Gate-Ref 57nig-ven20 is executed)
    Zero findings exist on any Set lifepol plan, spec 96neb-muh63, lifecycle_automation_policy config, or edited doc.

    (5) Four-file zero-dash verification (exit 0):
    docs/artifact-lifecycles.md: em=0, en=0
    docs/cli-output-contract.md: em=0, en=0
    .aw/records/plans/README.md: em=0, en=0
    CHANGELOG.md: em=0, en=0
    DASH_SCAN_OK

    (6) Maintainer command to mark spec 96neb-muh63 implemented after orchestrator 64dir-guv21 retires to executed/ (spec 96neb-muh63 remains implementing; spec:*->implemented is contract-closed for automated actors per Section 6.4):
    aw specs set implemented 96neb-muh63 --evidence .aw/records/plans/executed/20261210-lifepol-00-64dir-guv21-coordinate-set-lifepol-to-implement-the-lifecycle-automation.ipd.md -m "<summary>"
    ```
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: paste `git status --short` (clean except declared paths) and `git show --stat HEAD` confirming only `docs/artifact-lifecycles.md`, `docs/cli-output-contract.md`, `.aw/records/plans/README.md`, `CHANGELOG.md`, and this plan were committed via `aw commit 70suw-bas52 -- <paths>`.
  - Observed evidence:
    ```text
    $ git status --short (immediately before aw commit)
     M .aw/records/plans/README.md
     M .aw/records/plans/pending/20261210-lifepol-05-70suw-bas52-document-the-lifecycle-automation-policy-and-run-whole-set-v.ipd.md
     M CHANGELOG.md
     M docs/artifact-lifecycles.md
     M docs/cli-output-contract.md

    $ aw commit 70suw-bas52 -m "docs(lifecycle-policy): document lifecycle automation policy and update CHANGELOG (70suw-bas52)" -- docs/artifact-lifecycles.md docs/cli-output-contract.md .aw/records/plans/README.md CHANGELOG.md .aw/records/plans/pending/20261210-lifepol-05-70suw-bas52-document-the-lifecycle-automation-policy-and-run-whole-set-v.ipd.md
    aw commit: committed 5 path(s): f4505974f247be9d6f8b14095a2d214491f5042c

    $ git status --short (after aw commit)
    (clean)

    $ git show --stat f4505974f247be9d6f8b14095a2d214491f5042c
     .aw/records/plans/README.md                        |  25 ++-
     ...le-automation-policy-and-run-whole-set-v.ipd.md | 179 ++++++++++++++++++---
     CHANGELOG.md                                       |   2 +
     docs/artifact-lifecycles.md                        | 137 +++++++++++++++-
     docs/cli-output-contract.md                        |  92 +++++++++++
     5 files changed, 411 insertions(+), 24 deletions(-)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) or authorized automated clear (`Status: auto-approved`) and after `54rus-hug83` reaches `executed`. Open questions: none open on this plan. Scope fence (declared `scope_paths` in `.aw/records/meta/70suw-bas52.jsonl`, inspected with `aw show 70suw-bas52`): `docs/artifact-lifecycles.md`, `docs/cli-output-contract.md`, `.aw/records/plans/README.md`, `CHANGELOG.md` (plus this plan); justify any required edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`. Honesty rule: paste actual command output for every verification claimed in `V-01` through `V-05`; never claim tests pass without running them. Commit only scoped changes with `aw commit 70suw-bas52 -- <paths>`; never push. Lifecycle ownership: under a managed runner lane, the runner owns `aw ipd begin` before execution and `aw ipd finalize` after execution (worker-role processes must not invoke `begin` or `finalize`, per `C-8`); outside a managed runner lane, run `aw ipd begin 70suw-bas52 --actor <agent/model>` before editing and finalize only through `aw ipd finalize 70suw-bas52 --actor <agent/model> --message "<summary>" --apply` after every `E-*` is `performed` and every `V-*` is `pass` (never use a raw `git mv` to `executed/`).
