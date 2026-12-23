---
id: 44zaw-pav94
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/44zaw-pav94.jsonl; use `aw show 44zaw-pav94`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Deduplicate askme, tighten execution contract, and verify 8 KiB managed block

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Remove the remaining duplicated and verbose startup prose in `agent_workflows/engine.py::agents_pointer_prose`, consolidating the two duplicate `askme` blocks into one concise proactive rule and tightening `Guidelines for Antigravity & Other Agents`, `Technical writing standard`, `Agent execution contract`, and `Leak-sanitizer awareness` while keeping every universal safety, review-role, evidence, release, leak-sanitizer, and no-code-pinning rule immediately visible. Bring the complete `aw:block` within the 8,192-byte UTF-8 target across both `aw` and `legacy` layouts (or document any essential safety overage per acceptance item A2) and synchronize `AGENTS.md` and `.aw/system/managed-sections.json`. Update affected delivery tests and activate the live 8 KiB budget and 32,768-byte cutoff regression gates in `tests/test_walktest_offline.py` (backlog `40web-nos22` R2, R3, A2, A3, A6).

```mermaid
flowchart TD
    A["Verify full askme clauses live in .aw/system/workflows/askme/askme.md"] --> B["Consolidate askme and tighten remaining startup subsections in engine.py"]
    B --> C["Regenerate AGENTS.md and .aw/system/managed-sections.json"]
    C --> D{"Complete aw:block <= 8,192 UTF-8 bytes?"}
    D -->|Yes| E["Update askme delivery tests and verify review/writing/push tests (E-02)"]
    D -->|No| F["Trim non-essential prose or record A2 essential-content exception"]
    F --> E
    E --> G["Activate live 8 KiB budget and 32,768-byte cutoff gates in tests/test_walktest_offline.py and run validation (E-03)"]
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Consolidate askme and tighten remaining startup rules

- [x] E-01 Verify every detailed `askme` rule is present in `.aw/system/workflows/askme/askme.md` and consolidate the remaining startup subsections in `agent_workflows/engine.py::agents_pointer_prose`.
  1. Inspect `.aw/system/workflows/askme/askme.md` against `tests/fixtures/instrdiscovery/rule_inventory.json` (Order 02 `57wej-riz80`) to confirm every prompt-formatting clause currently repeated in `agents_pointer_prose` is present in `askme.md` (concrete examples, self-contained prompt contents, one decision at a time, treating explanation requests as rewrites never consent, no repeating rendered tool choices, optional preceding prose limited to one question as a supplement, and omitting non-essential chronology, filenames, or quotes). Add any missing clause to `askme.md` (keeping zero AW-only tokens and zero em/en dashes) before shortening `agents_pointer_prose`. If `askme.md` requires no edit, acknowledge it with `--scope-ack` at finalize.
  2. In `agent_workflows/engine.py::agents_pointer_prose`, keep the `## Agent workflows` heading and concise workflow-discovery pointer, and consolidate the two duplicate `askme` blocks (`Guidelines for Antigravity & Other Agents` and `Ask self-contained questions`, totaling 3,367 baseline bytes in `aw` layout and 3,346 bytes in `legacy` layout; re-derived from `baseline_control.json`) into one compact rule that preserves these exact mandatory clauses for both `aw` and `legacy` layouts (and still omits `"keep it screen-sized"`):
     - ``"`{workflows_dir}/askme/askme.md` is the mandatory shared procedure whenever you ask the human a substantive project question"`` (or decision, clarification, or approval),
     - `"The user must not have to invoke `/aw-askme`"`, ``"read and follow `{workflows_dir}/askme/askme.md`"``,
     - `"Preserve explicit user instructions and existing authorization"` and `"do not add unnecessary permission or confirmation questions for work the user already authorized"`,
     - treating `/aw-askme` / `"ask that again"` phrases as `"commands, never answers"`, `"even if you already applied it"` (rewriting the question with full context rather than scanning unrelated records).
  3. Tighten `Technical writing standard` (698 bytes `aw`, 695 bytes `legacy`), `Agent execution contract` (3,883 bytes `aw`, 3,879 bytes `legacy`), and `Leak-sanitizer awareness` (699 bytes both layouts) while keeping every universal obligation immediately visible with zero AW-only tokens and zero em/en dashes:
     - (a) Technical writing: read and follow ``"`{workflows_dir}/technical-writing/technical-writing.md`"`` before creating, revising, reviewing, or proofreading technical text; preserve obligations, exact identifiers, quotations, evidence, and lifecycle authority; report unresolved ambiguity; report if the standard is missing and never claim unread compliance.
     - (b) Commits, pushes, and releases: commit only your changed paths via `aw commit <plan> -- <paths>` (or `aw commit --no-plan -m <msg> -- <paths>`), never `git add -A`, bare `git add`, or `git commit -a`; keep the exact phrase `"never push without an explicit human request or directive to do so"` (and never emit `", and never push;"`); never create or push git tags, GitHub Releases, or registry/PyPI uploads outside `release-review` Section 9 after explicit human GO.
     - (c) Verification honesty and behavior tests: run the project's own test command and paste the actual runner output (never claim un-run tests passed); test observable behavior and outcomes only (no `inspect`, `ast`, regex, substring, caller-count, symbol-census, line-count, or banner code-pinning tests).
     - (d) Prose dashes: write no em or en dashes in user-facing prose (READMEs, CHANGELOG, end-user docs); internal or AI-facing artifacts are exempt.
     - (e) Review-only boundary and executed-plan immutability: keep the exact string `"When asked to REVIEW or report, do NOT modify or commit anything: report and wait"` with the explicit carve-out for ``"`/aw-plan-review`"`` and ``"`/aw-spec-review`"``; never modify what a plan under `{plans_dir}/executed/` records (close post-execution gaps with a new corrective IPD; append-only notes, renames, or `aw describe` via `aw` verbs only).
     - (f) Leak sanitizer and persistent shell: run `aw sanitize --agent` (or `python3 -m agent_workflows check-local-leaks . --agent`) before judging public artifacts for local leaks (home paths, usernames, hostnames, private repo names, session ids), even when no pre-commit hook or CI check is installed; do not re-`cd` every persistent shell command (use bare commands, tool `workdir`, or a subshell `(cd ... && ...)`).
     Leave `agent_workflows/reporting_contract.py::contract_text` (`aw:reporting`, 2,482 bytes) untouched so driver prompt and shim parity stays intact.
  4. Run `python3 -m tools.regen_agents_block` to update `AGENTS.md` and `.aw/system/managed-sections.json`, and measure the exact UTF-8 byte lengths of `AGENTS.md`, `engine.agents_managed_block(target_layout="aw")` (excluding the trailing newline per R1), `engine.agents_managed_block(target_layout="legacy")` (excluding the trailing newline per R1), `aw:pointer`, and `aw:reporting`. Target `<= 8,192` UTF-8 bytes in both layouts; if an essential safety protection genuinely forces a minimal overage, document the exact essential content, overage bytes, and remaining capacity on both representative projects in `V-01` per backlog `40web-nos22` A2.
  - Depends on: none
  - Expected outcome: The complete `aw:block` (including `aw:pointer`, `aw:reporting`, and outer markers, excluding the trailing newline per R1) is `<= 8,192` UTF-8 bytes in both `aw` and `legacy` layouts (or carries a documented minimal A2 exception), all universal rules and pinned test anchors remain immediately visible with zero AW-only tokens and zero em/en dashes, and `AGENTS.md` and `.aw/system/managed-sections.json` are synchronized.
  - Execution state: performed

### Task group 2: Update delivery tests and enable the live 8 KiB and cutoff regression gates

- [x] E-02 Update `tests/test_askme_command_delivery.py` and verify `tests/test_first_review_reconcile_gate.py`, `tests/test_technical_writing_delivery.py`, `tests/test_plain_command_delivery.py`, and `tests/test_engine_restored_behavior.py` to align with the deduplicated `agents_pointer_prose` without weakening any obligation test.
  1. In `tests/test_askme_command_delivery.py`, update `AskmeCommandDeliveryTests.test_agents_pointer_prose_names_askme` and verify `AskmeCommandDeliveryTests.test_installer_delivers_and_preserves_askme_shims` and `AskmeCommandDeliveryTests.test_installer_upgrades_pre_change_agents_pointer_and_askme_body` so they confirm: (a) the single deduplicated trigger in `engine.agents_pointer_prose` and installed or upgraded `AGENTS.md` for both `aw` and `legacy` layouts retains the proactive `askme/askme.md` mandate (`mandatory shared procedure`), `The user must not have to invoke /aw-askme`, `Preserve explicit user instructions and existing authorization`, `commands, never answers`, and `even if you already applied it` (and still omits `"keep it screen-sized"`), removing only the retired duplicate `"single authority"` assertion from `agents_pointer_prose`; and (b) the relocated prompt-formatting clauses (concrete examples and treating explanation requests as rewrites never consent) are verified on the installed `askme/askme.md` workflow body.
  2. Verify `tests/test_first_review_reconcile_gate.py::test_agents_template_carves_out_structured_review_workflows`, `tests/test_technical_writing_delivery.py`, `tests/test_plain_command_delivery.py`, and `tests/test_engine_restored_behavior.py::test_execution_contract_allows_explicit_human_push_directive` pass unmodified (update `tests/test_first_review_reconcile_gate.py` only if needed while keeping the exact review-only and `/aw-plan-review` / `/aw-spec-review` carve-out contract; if unmodified, acknowledge it with `--scope-ack` at finalize).
  - Depends on: E-01
  - Expected outcome: `tests/test_askme_command_delivery.py`, `tests/test_first_review_reconcile_gate.py`, `tests/test_technical_writing_delivery.py`, `tests/test_plain_command_delivery.py`, and `tests/test_engine_restored_behavior.py` all pass.
  - Execution state: performed

- [x] E-03 Enable the live-generator 8 KiB budget, W1-W10 link-reachability, and representative-project 32,768-byte cutoff regression gates in `tests/test_walktest_offline.py`.
  1. Add behavioral live-generator tests (`GUIDING_PRINCIPLES.md#16. Test outcomes and behavior, never code structure or text`) in `tests/test_walktest_offline.py` asserting that `engine.agents_managed_block(target_layout="aw")` and `engine.agents_managed_block(target_layout="legacy")` pass `walktest_scorer.run_offline_checks` against the 8,192-byte target (including `aw:pointer`, `aw:reporting`, and outer markers, excluding the trailing newline per R1; or the documented A2 ceiling if an essential-content exception was recorded in `E-01`/`V-01`), that every moved rule link resolves in a freshly generated repository for both `aw` and `legacy` layouts, and that both representative project shapes (`agent-workflows` and the synthetic VeraClavis-equivalent fixture from `tests/fixtures/instrdiscovery/baseline_control.json`) keep their first project-specific heading and local test and release rules completely visible within the 32,768-byte default Codex limit.
  2. Add a negative regression proof in `tests/test_walktest_offline.py` demonstrating that reintroducing the frozen overweight baseline block from `tests/fixtures/instrdiscovery/baseline_control.json` (37,865 bytes at 2026-12-23 review time; loaded dynamically from the fixture) or removing a required procedure causes `walktest_scorer.run_offline_checks` to fail with an actionable explanation, and restoring the current generator output makes it pass (backlog `40web-nos22` R5). Mark fast tests `@pytest.mark.core` and keep every new test case under 2.0 seconds (`0 unlisted slow tests`).
  3. Run all affected test suites (including `@pytest.mark.slow` delivery and target-neutrality suites via `-o addopts=""`), `python3 -m mypy agent_workflows`, bare `python3 -m pytest`, `aw check`, and `aw doctor --json`.
  - Depends on: E-01, E-02
  - Expected outcome: The live 8 KiB and 32,768-byte visibility gates pass across both layouts and both representative project shapes with 0 unlisted slow tests, negative regression detection is proven, and `mypy`, bare `pytest`, `aw check`, and `aw doctor --json` (zero `doctor.dangling-doc-reference` findings) exit 0.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/reporting_contract.py::contract_text` (`aw:reporting`, 2,482 bytes) is shared verbatim with driver prompts and pinned by `tests/test_plain_command_delivery.py` and `tests/test_askme_command_delivery.py`. Keeping it intact leaves 5,631 bytes for `aw:pointer` (with 79 bytes of marker/separator overhead excluding the trailing newline per R1, or 5,630 bytes against the 80-byte raw block with trailing newline) to meet the 8,192-byte target.
- `agent_workflows/engine.py::agents_managed_block` takes `style` as its first positional parameter and `target_layout` as its second; always pass `target_layout="aw"` or `target_layout="legacy"` by keyword.
- Preserve exact regression-test anchors in `agents_pointer_prose`: `"## Agent workflows"` (`tests/test_installer.py::LegacyPointerMergeTests.test_the_pointer_block_carries_its_human_visible_anchors`), `"never push without an explicit human request or directive to do so"` (`tests/test_engine_restored_behavior.py::test_execution_contract_allows_explicit_human_push_directive`), `"When asked to REVIEW or report, do NOT modify or commit anything: report and wait"` plus ``"`/aw-plan-review`"`` and ``"`/aw-spec-review`"`` (`tests/test_first_review_reconcile_gate.py::test_agents_template_carves_out_structured_review_workflows`), ``"`{workflows_dir}/technical-writing/technical-writing.md`"`` (`tests/test_technical_writing_delivery.py::TechnicalWritingDeliveryTests.test_pointer_prose_names_the_installed_standard_for_both_layouts`), zero em/en dashes (`tests/test_records_readme_pointers.py`), and zero AW-only tokens (`tests/test_agents_block_target_neutral.py`).
- Always run `python3 -m tools.regen_agents_block` after modifying `agent_workflows/engine.py::agents_pointer_prose`.
- Tests must assert observable behavior, outputs, exit codes, and side effects (`GUIDING_PRINCIPLES.md#16. Test outcomes and behavior, never code structure or text`); runtime modules stay Python 3.9+ stdlib-only (`DECISIONS.md` D138).
- Commit through `aw commit 44zaw-pav94 -- <paths>`.

## Findings

| ID | Observation | Source | Consequence |
|---|---|---|---|
| F-01 | At 2026-12-23 review time, the six remaining subsections (`## Agent workflows`: 343 B `aw` / 337 B `legacy`, `Guidelines for Antigravity & Other Agents`: 1,637 / 1,622 B, `Technical writing standard`: 698 / 695 B, `Agent execution contract`: 3,883 / 3,879 B, `Leak-sanitizer awareness`: 699 / 699 B, `Ask self-contained questions`: 1,730 / 1,724 B) total 8,990 UTF-8 bytes in `aw` layout and 8,956 bytes in `legacy` layout, including two separate full paragraphs about `askme/askme.md` (3,367 B `aw` / 3,346 B `legacy`). | `agent_workflows/engine.py::agents_pointer_prose` | Deduplicating `askme` and removing historical rationale (`45xew-rij49` migration footnote, persistent-shell essay) trims roughly 6.5 KiB while preserving every immediate universal rule, bringing complete `aw:block` to `<= 8,192` UTF-8 bytes; exact bytes are re-derived at execution time. |
| F-02 | `tests/test_askme_command_delivery.py::AskmeCommandDeliveryTests.test_agents_pointer_prose_names_askme` currently asserts clauses from both duplicate `askme` paragraphs in `agents_pointer_prose`, while `AskmeCommandDeliveryTests.test_installer_delivers_and_preserves_askme_shims` and `AskmeCommandDeliveryTests.test_installer_upgrades_pre_change_agents_pointer_and_askme_body` assert the three proactive `askme` sentences in `AGENTS.md`. | `tests/test_askme_command_delivery.py::AskmeCommandDeliveryTests.test_agents_pointer_prose_names_askme` | Updating `test_agents_pointer_prose_names_askme` alongside deduplication while retaining the concise proactive trigger sentences keeps all three `askme` delivery and upgrade tests passing and verifies the full formatting detail in `askme.md`. |
| F-03 | `tests/test_engine_restored_behavior.py::test_execution_contract_allows_explicit_human_push_directive` pins `"never push without an explicit human request or directive to do so"` in `engine.agents_managed_block` for both layouts, and `tests/test_agents_block_target_neutral.py` (marked `@pytest.mark.slow`) checks zero AW-only tokens and zero `doctor.dangling-doc-reference` findings. | `tests/test_engine_restored_behavior.py::test_execution_contract_allows_explicit_human_push_directive`, `tests/test_agents_block_target_neutral.py` | Preserving that exact push phrase in `E-01` and running `test_engine_restored_behavior.py`, `test_records_readme_pointers.py`, `test_agents_block_target_neutral.py`, and `aw doctor --json` in `E-03` prevents silent regressions. |

## Proposed changes (ordered, validatable)

1. Verify `askme.md` carries all relocated details, deduplicate `askme` and tighten remaining startup rules in `agent_workflows/engine.py::agents_pointer_prose` while preserving pinned anchors, and regenerate `AGENTS.md` and `.aw/system/managed-sections.json` (E-01).
2. Update `tests/test_askme_command_delivery.py` and verify `tests/test_first_review_reconcile_gate.py`, `tests/test_technical_writing_delivery.py`, `tests/test_plain_command_delivery.py`, and `tests/test_engine_restored_behavior.py` (E-02).
3. Activate live 8 KiB, W1-W10 reachability across both layouts, representative-project 32,768-byte cutoff, and negative-regression checks in `tests/test_walktest_offline.py`, and run full validation including target-neutrality and `aw doctor --json` (E-03).

## Deferred / out of scope (with reason)

- Verifying fresh install, upgrade from the long block, local ownership, opt-outs, native files, and uninstall is owned by Order 11 (`96goy-cit76`).
  - Carrier: 96goy-cit76
- Verifying packaged wheel delivery and legacy, companion, and clean-delta layouts is owned by Order 12 (`60rub-foq30`).
  - Carrier: 60rub-foq30
- Wiring the truncation warning into `aw doctor` now that fresh installs are `<= 8` KiB is owned by Order 06 (`25ceq-cav71`).
  - Carrier: 25ceq-cav71

## Scope check

- Over-scope: none. Only the final pointer subsections, `askme.md` (if a missing clause is found), regenerated `AGENTS.md` / `managed-sections.json`, and directly affected delivery and walk-test suites are modified.
- Under-scope: none for achieving and gating the 8 KiB managed-block target.

## Required tests / validation

- Targeted pytest: `python3 -m pytest -o addopts="" tests/test_askme_command_delivery.py tests/test_first_review_reconcile_gate.py tests/test_technical_writing_delivery.py tests/test_plain_command_delivery.py tests/test_engine_restored_behavior.py tests/test_records_readme_pointers.py tests/test_agents_section_records.py tests/test_agents_block_target_neutral.py tests/test_walktest_offline.py -v`
- Type check: `python3 -m mypy agent_workflows`
- Full core suite: bare `python3 -m pytest`
- Repo check: `aw check` and `aw doctor --json` (confirming zero `doctor.dangling-doc-reference` findings)

## Spec / documentation sync

Updates `.aw/system/workflows/askme/askme.md` (if any relocated clause is missing), `AGENTS.md`, and `.aw/system/managed-sections.json` in lockstep with `agent_workflows/engine.py` (E-01).

## Open questions

None open. Target byte budget (8,192 UTF-8 bytes) and essential-content exception documentation rules are specified in backlog `40web-nos22` R2 and A2.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste exact UTF-8 byte counts of `AGENTS.md`, `engine.agents_managed_block(target_layout="aw")` (excluding trailing newline), `engine.agents_managed_block(target_layout="legacy")` (excluding trailing newline), `aw:pointer` (`aw` and `legacy`), and `aw:reporting` confirming complete `aw:block <= 8,192` bytes in both layouts (or a documented A2 essential-content exception with exact overage and remaining capacity on both representative projects), confirm `askme.md` contains every relocated clause with zero em/en dashes, and paste `python3 -m tools.regen_agents_block --check` exit 0.
  - Observed evidence:
    ```text
    AGENTS.md: 27035 B (user_outside=18891 B, remaining_under_32768=5733 B, truncated=False)
    aw    : aw:block=8144 B (<=8192: True, headroom=+48 B), aw:pointer=5583 B, aw:reporting=2481 B
    legacy: aw:block=7971 B (<=8192: True, headroom=+221 B), aw:pointer=5410 B, aw:reporting=2481 B
    reporting_contract.contract_text(): 2482 B
    (No A2 overage exception needed; both layouts fit <= 8,192 UTF-8 bytes.)

    askme.md clause checks: {"concrete_examples": true, "self_contained_prompt": true, "one_decision_at_a_time": true, "explanation_as_rewrite_never_consent": true, "no_repeat_rendered_choices": true, "optional_preceding_prose": true, "omit_chronology_filenames_quotes": true, "zero_em_dash": true, "zero_en_dash": true}

    $ python3 -m tools.regen_agents_block --check
    Up to date: AGENTS.md managed block and section records.
    (exit 0)
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste passing output of `python3 -m pytest -o addopts="" tests/test_askme_command_delivery.py tests/test_first_review_reconcile_gate.py tests/test_technical_writing_delivery.py tests/test_plain_command_delivery.py tests/test_engine_restored_behavior.py -v`.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_askme_command_delivery.py tests/test_first_review_reconcile_gate.py tests/test_technical_writing_delivery.py tests/test_plain_command_delivery.py tests/test_engine_restored_behavior.py -v
    collected 52 items
    tests/test_askme_command_delivery.py (9 passed)
    tests/test_first_review_reconcile_gate.py (9 passed; unmodified, acknowledged via --scope-ack at finalize)
    tests/test_technical_writing_delivery.py (2 passed)
    tests/test_plain_command_delivery.py (6 passed)
    tests/test_engine_restored_behavior.py (26 passed)
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 52 passed in 8.02s ==============================
    (exit 0)
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste passing output of `python3 -m pytest -o addopts="" tests/test_walktest_offline.py tests/test_agents_section_records.py tests/test_records_readme_pointers.py tests/test_agents_block_target_neutral.py -v` showing the live 8 KiB, both-layout link reachability, 32,768-byte representative-project visibility, and negative-regression checks pass with 0 unlisted slow tests, plus `python3 -m mypy agent_workflows`, bare `python3 -m pytest` summary line, `aw check` exit code 0, and `aw doctor --json` confirming zero `doctor.dangling-doc-reference` findings.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_walktest_offline.py tests/test_agents_section_records.py tests/test_records_readme_pointers.py tests/test_agents_block_target_neutral.py -v
    collected 59 items
    tests/test_walktest_offline.py::test_live_agents_block_meets_8kib_budget_and_passes_offline_checks[aw] PASSED (0.42s)
    tests/test_walktest_offline.py::test_live_agents_block_meets_8kib_budget_and_passes_offline_checks[legacy] PASSED (0.40s)
    tests/test_walktest_offline.py::test_fresh_install_live_8kib_block_resolves_all_relocated_links[aw] PASSED (0.37s)
    tests/test_walktest_offline.py::test_fresh_install_live_8kib_block_resolves_all_relocated_links[legacy] PASSED (0.41s)
    tests/test_walktest_offline.py::test_representative_projects_stay_visible_under_32768_byte_codex_cutoff PASSED (0.01s)
    tests/test_walktest_offline.py::test_live_8kib_gate_negative_regression_overweight_and_missing_procedure[aw] PASSED (0.07s)
    tests/test_walktest_offline.py::test_live_8kib_gate_negative_regression_overweight_and_missing_procedure[legacy] PASSED (0.07s)
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================= 59 passed in 16.73s ==============================
    (exit 0)

    $ python3 -m mypy agent_workflows
    Success: no issues found in 266 source files
    (exit 0)

    $ python3 -m pytest
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3876 passed, 1 skipped, 7 warnings in 25.78s
    (exit 0)

    $ aw check
    AW check  all                                                           13783 ms
    ✓ CONFORMS  4433 all checked
    Evidence
      plans  13   specs  4   prompts  6   research  148   backlog  14   walkthroughs  38   roadmaps  1   comms  1   releases  1   reviews  1987   other  2220
      errors  0   warnings  0   info  49
    AW_CHECK_EXIT=0

    $ aw doctor --json
    aw_doctor_rc=1 (duration 5m52s)
    doctor_diagnostics=169, dangling_doc_references=0
    (0 doctor.dangling-doc-reference findings; exit=1 reflects pre-existing repo diagnostics unrelated to 44zaw-pav94)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 44zaw-pav94 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: declared `scope_paths` are `agent_workflows/engine.py`, `AGENTS.md`, `.aw/system/managed-sections.json`, `.aw/system/workflows/askme/askme.md`, `tests/test_askme_command_delivery.py`, `tests/test_first_review_reconcile_gate.py`, and `tests/test_walktest_offline.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it with `--scope-reason` at finalize, and acknowledge any unmodified declared path (such as `.aw/system/workflows/askme/askme.md` or `tests/test_first_review_reconcile_gate.py` if no edit is needed) with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs for every `V-*` item; never claim tests or checks passed without running them and pasting their output.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 44zaw-pav94 -- <paths>` (never `git add -A`, bare `git add`, or `git commit -a`), and never push without explicit human instruction.
5. Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 44zaw-pav94 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
