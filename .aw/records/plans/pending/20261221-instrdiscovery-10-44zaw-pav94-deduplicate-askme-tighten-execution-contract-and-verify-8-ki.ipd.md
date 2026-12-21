---
id: 44zaw-pav94
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/44zaw-pav94.jsonl; use `aw show 44zaw-pav94`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Deduplicate askme, tighten execution contract, and verify 8 KiB managed block

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Remove the remaining duplicated and verbose startup text in `agent_workflows/engine.py::agents_pointer_prose` (consolidating the two duplicate `askme` blocks into one concise proactive rule, and tightening `Agent execution contract`, `Technical writing standard`, `Guidelines for Antigravity & Other Agents`, and `Leak-sanitizer awareness` while keeping every universal safety, review-role, evidence, release, and no-code-pinning rule immediately visible), bring the complete `aw:block` within the 8,192-byte UTF-8 target (or document any essential overage per A2), update affected delivery tests, and activate the live 8 KiB and 32,768-byte cutoff regression gates in `tests/test_walktest_offline.py` (backlog `40web-nos22` R2, R3, A2, A3, A6).

```mermaid
flowchart TD
    A["Verify full askme clauses live in .aw/system/workflows/askme/askme.md"] --> B["Consolidate askme and tighten remaining startup subsections in engine.py"]
    B --> C["Regenerate AGENTS.md and .aw/system/managed-sections.json"]
    C --> D{"Complete aw:block <= 8,192 UTF-8 bytes?"}
    D -->|Yes| E["Activate live 8 KiB budget and representative-project cutoff gate in tests/test_walktest_offline.py"]
    D -->|No| F["Trim non-essential prose or record A2 essential-content exception"]
    F --> E
    E --> G["Update askme and review-carveout delivery tests and run full validation"]
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Consolidate askme and tighten remaining startup rules

- [ ] E-01 Verify every detailed `askme` rule is present in `.aw/system/workflows/askme/askme.md` and consolidate the remaining startup subsections in `agent_workflows/engine.py::agents_pointer_prose`.
  1. Inspect `.aw/system/workflows/askme/askme.md` against `tests/fixtures/instrdiscovery/rule_inventory.json` (Order 02 `57wej-riz80`) to confirm every detailed prompt-formatting clause currently repeated in `agents_pointer_prose` (including concrete examples, self-contained prompt contents, one decision at a time, treating explanation requests as rewrites never consent, and no repeating rendered tool choices) is present in `askme.md`; add any missing clause to `askme.md` before shortening `agents_pointer_prose`.
  2. In `agent_workflows/engine.py::agents_pointer_prose`, consolidate the two duplicate `askme` paragraphs (`Guidelines for Antigravity & Other Agents` and `Ask self-contained questions`, totaling 3,367 baseline bytes) into one compact rule that preserves the mandatory proactive trigger (`{workflows_dir}/askme/askme.md` without waiting for `/aw-askme`), preserving explicit user authorization, and treating `/aw-askme` / "ask that again" phrases as commands, never answers (even if already applied).
  3. Tighten `Technical writing standard` (698 bytes), `Agent execution contract` (3,883 bytes), and `Leak-sanitizer awareness` (699 bytes) while keeping every universal obligation immediately visible: (a) read and follow `{workflows_dir}/technical-writing/technical-writing.md` before creating or reviewing technical text (report if missing; never claim unread compliance); (b) commit only your paths via `aw commit`, never push without explicit authorization, never create/push tags or releases outside `release-review` Section 9 with human GO; (c) run the project's own test command and paste actual runner output (never claim un-run tests passed); (d) write behavior/outcome tests only (no `inspect`/`ast`/regex/line-count code-pinning tests); (e) write no em or en dashes in user-facing prose; (f) keep the exact review-only boundary (`When asked to REVIEW or report, do NOT modify or commit anything: report and wait`, explicitly carving out `/aw-plan-review` and `/aw-spec-review`); (g) never modify executed plans in place (append-only notes via `aw` only); (h) run `aw sanitize --agent` before judging public artifacts for local leaks; and (i) do not re-`cd` every persistent shell command. Leave `agent_workflows/reporting_contract.py` (`aw:reporting`, 2,482 bytes) untouched so driver prompt and shim parity stays intact.
  4. Run `python3 -m tools.regen_agents_block` to update `AGENTS.md` and `.aw/system/managed-sections.json` and measure the exact UTF-8 byte length of `engine.agents_managed_block("aw")` and `engine.agents_managed_block("legacy")` (targeting <= 8,192 UTF-8 bytes; if any essential safety protection forces an overage, document the exact overage and remaining capacity per A2).
  - Depends on: none
  - Expected outcome: The complete `aw:block` (including `aw:pointer`, `aw:reporting`, and outer markers) is <= 8,192 UTF-8 bytes (or carries a documented minimal A2 exception), all universal rules remain immediately visible, and `AGENTS.md` / `.aw/system/managed-sections.json` are synchronized.
  - Execution state: pending

### Task group 2: Update delivery tests and enable the live 8 KiB and cutoff regression gates

- [ ] E-02 Update `tests/test_askme_command_delivery.py` and `tests/test_first_review_reconcile_gate.py` to align with the deduplicated `agents_pointer_prose` without weakening any obligation test.
  1. In `tests/test_askme_command_delivery.py`, update `test_agents_pointer_prose_names_askme` and `test_installer_delivers_and_preserves_askme_shims` so they verify: (a) the single deduplicated trigger in `agents_pointer_prose` and installed `AGENTS.md` for both `aw` and `legacy` layouts retains the proactive `askme/askme.md` mandate, `Preserve explicit user instructions and existing authorization`, `commands, never answers`, and `even if you already applied it` (and still omits `"keep it screen-sized"`), and (b) the detailed formatting and rewrite-versus-consent clauses are present in the installed `askme/askme.md` workflow body.
  2. Verify `tests/test_first_review_reconcile_gate.py::test_agents_template_carves_out_structured_review_workflows` and `tests/test_technical_writing_delivery.py` pass unmodified (or update only if wording tightened while keeping the exact review-only and `/aw-plan-review` / `/aw-spec-review` carve-out contract).
  - Depends on: E-01
  - Expected outcome: `tests/test_askme_command_delivery.py`, `tests/test_first_review_reconcile_gate.py`, `tests/test_technical_writing_delivery.py`, and `tests/test_plain_command_delivery.py` all pass.
  - Execution state: pending

- [ ] E-03 Enable the live-generator 8 KiB budget, W1-W10 link-reachability, and representative-project 32,768-byte cutoff regression gates in `tests/test_walktest_offline.py`.
  1. Add live-generator tests in `tests/test_walktest_offline.py` asserting that `engine.agents_managed_block("aw")` and `engine.agents_managed_block("legacy")` pass `walktest_scorer.run_offline_checks` against the 8,192-byte target (including `aw:pointer`, `aw:reporting`, and markers), that every moved rule link resolves in a freshly generated repo, and that both representative project shapes (`agent-workflows` and the synthetic VeraClavis-equivalent fixture from `baseline_control.json`) keep their first project-specific heading and local test/release rules completely visible within the 32,768-byte default Codex limit.
  2. Add a negative regression proof in `tests/test_walktest_offline.py` demonstrating that reintroducing an overweight block (such as the frozen 36.8 KiB baseline) or removing a required procedure causes the offline walk-test gate to fail, and restoring the current generator output makes it pass (backlog `40web-nos22` R5).
  3. Run all affected test suites, `python3 -m mypy agent_workflows`, bare `python3 -m pytest`, and `aw check`.
  - Depends on: E-01, E-02
  - Expected outcome: The live 8 KiB and 32,768-byte visibility gates pass on both representative project shapes, negative regression detection is proven, and `mypy`, bare `pytest`, and `aw check` exit 0.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/reporting_contract.py` (`aw:reporting`, 2,482 bytes) is shared verbatim with driver prompts and pinned by `tests/test_plain_command_delivery.py` and `tests/test_askme_command_delivery.py`; keeping it intact leaves 5,630 bytes for `aw:pointer` (plus 80 bytes of markers) to meet 8,192 UTF-8 bytes.
- Always run `python3 -m tools.regen_agents_block` after modifying `agent_workflows/engine.py::agents_pointer_prose`.
- Commit through `aw commit 44zaw-pav94 -- <paths>`.

## Findings

| ID | Observation | Source | Consequence |
|---|---|---|---|
| F-01 | The remaining subsections (`## Agent workflows`, `Guidelines`, `Technical writing`, `Agent execution contract`, `Leak-sanitizer`, `Ask self-contained questions`) total 8,989 UTF-8 bytes in the baseline, including two separate full paragraphs about `askme/askme.md`. | `agent_workflows/engine.py::agents_pointer_prose` | Deduplicating `askme` and removing historical rationale (`45xew-rij49` migration footnote, `cd` essay) trims ~6.5 KiB while preserving every immediate universal rule, bringing total `aw:block` to <= 8,192 bytes. |
| F-02 | `tests/test_askme_command_delivery.py::test_agents_pointer_prose_names_askme` currently asserts both duplicate `askme` sentences appear in `agents_pointer_prose`. | `tests/test_askme_command_delivery.py` | Updating that test alongside the deduplication verifies the proactive trigger in `AGENTS.md` and the full detail in `askme.md`. |

## Proposed changes (ordered, validatable)

1. Verify `askme.md` carries all relocated details, deduplicate `askme` and tighten remaining startup rules in `agent_workflows/engine.py::agents_pointer_prose`, and regenerate `AGENTS.md` and `.aw/system/managed-sections.json` (E-01).
2. Update `tests/test_askme_command_delivery.py` and verify `tests/test_first_review_reconcile_gate.py` and `tests/test_technical_writing_delivery.py` (E-02).
3. Activate live 8 KiB, W1-W10 reachability, representative-project 32,768-byte cutoff, and negative-regression checks in `tests/test_walktest_offline.py` (E-03).

## Deferred / out of scope (with reason)

- Verifying fresh install, upgrade from the long block, local ownership, opt-outs, native files, and uninstall is owned by Order 11 (`96goy-cit76`).
  - Carrier: 96goy-cit76
- Verifying packaged wheel delivery and legacy, companion, and clean-delta layouts is owned by Order 12 (`60rub-foq30`).
  - Carrier: 60rub-foq30
- Wiring the truncation warning into `aw doctor` now that fresh installs are <= 8 KiB is owned by Order 06 (`25ceq-cav71`).
  - Carrier: 25ceq-cav71

## Scope check

- Over-scope: none. Only the final pointer subsections, `askme.md`, regenerated `AGENTS.md` / `managed-sections.json`, and directly affected delivery/walk-test suites are modified.
- Under-scope: none for achieving and gating the 8 KiB managed-block target.

## Required tests / validation

- Targeted pytest: `python3 -m pytest -o addopts="" tests/test_askme_command_delivery.py tests/test_first_review_reconcile_gate.py tests/test_technical_writing_delivery.py tests/test_plain_command_delivery.py tests/test_agents_section_records.py tests/test_walktest_offline.py -v`
- Type check: `python3 -m mypy agent_workflows`
- Full core suite: bare `python3 -m pytest`
- Repo check: `aw check`

## Spec / documentation sync

Updates `.aw/system/workflows/askme/askme.md`, `AGENTS.md`, and `.aw/system/managed-sections.json` in lockstep with `agent_workflows/engine.py` (E-01).

## Open questions

None open. Target byte budget (8,192 UTF-8 bytes) and essential-content exception documentation rules are specified in backlog `40web-nos22` R2 and A2.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste exact UTF-8 byte counts of `AGENTS.md`, `engine.agents_managed_block("aw")`, `engine.agents_managed_block("legacy")`, `aw:pointer`, and `aw:reporting` confirming complete `aw:block` <= 8,192 bytes (or documented A2 overage), plus `python3 -m tools.regen_agents_block --check` exit 0.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste passing output of `python3 -m pytest -o addopts="" tests/test_askme_command_delivery.py tests/test_first_review_reconcile_gate.py tests/test_technical_writing_delivery.py tests/test_plain_command_delivery.py -v`.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste passing output of `python3 -m pytest -o addopts="" tests/test_walktest_offline.py tests/test_agents_section_records.py -v` showing the live 8 KiB, 32,768-byte representative-project visibility, and negative-regression checks pass, plus `python3 -m mypy agent_workflows`, bare `python3 -m pytest` summary line, and `aw check` exit code 0.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

This plan must be reviewed and approved before execution. After all `E-*` items are `performed` and all `V-*` items are `pass` with pasted evidence, commit through `aw commit 44zaw-pav94 -- <paths>` and finalize via `aw ipd finalize 44zaw-pav94`.
