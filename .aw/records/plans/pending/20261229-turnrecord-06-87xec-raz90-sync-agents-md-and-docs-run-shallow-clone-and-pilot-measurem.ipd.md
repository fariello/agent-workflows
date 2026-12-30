---
id: 87xec-raz90
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/87xec-raz90.jsonl; use `aw show 87xec-raz90`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Sync AGENTS.md and docs, run shallow-clone and pilot measurements, and verify Set turnrecord

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Complete specification `11dih-koc76` (`implementing`, graduated from `approved`) on combined `HEAD` after parallel children `41ziz-tup75` and `66cut-mow28` execute. Update the managed `AGENTS.md` block (respecting the 8,192-byte `aw:block` instruction budget) and user-facing documentation (`docs/run-analytics.md`, `docs/cli-human-guide.md`, `docs/cli-output-contract.md`), add real `git clone --depth 1` end-to-end and deterministic pilot tests (measuring and reporting both the deterministic-fixture `unattributed` step share and representative executed-Set JSON Lines (JSONL) byte growth and write cost), and run whole-Set verification across all Set `turnrecord` deliverables (`11dih-koc76 G1`, `11dih-koc76 G2`, `11dih-koc76 G3`, `11dih-koc76 R-01` through `11dih-koc76 R-08`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Documentation sync, shallow-clone and pilot verification, and whole-Set gate

- [x] E-01 Update `agent_workflows/engine.py::agents_pointer_prose` with concise `AW-ITEM` and `self-reported` guidance within the 8,192-byte `aw:block` budget and regenerate `AGENTS.md` and `.aw/system/managed-sections.json` (`11dih-koc76 R-07`).
  - Depends on: none
  - Expected outcome: `agent_workflows/engine.py::agents_pointer_prose` (for both `aw` and `legacy` layouts) explains that agents emit standalone `AW-ITEM: <id>` lines when starting `E-*`/`V-*` work and that per-item cost and token figures are `self-reported`, using plain ASCII hyphens (zero Unicode em or en dashes). The rendered `aw:block` stays at or below 8,192 UTF-8 bytes for both `aw` and `legacy` layouts (and companion installs stay within `AW_BLOCK_BUDGET_BYTES + 750`, tightening redundant phrasing inside `agents_pointer_prose` as needed while preserving every sentence, companion token, and AW-internal token exclusion asserted by `tests/test_askme_command_delivery.py`, `tests/test_authoring_coverage_guidance.py`, `tests/test_companion_containment_and_storage.py`, `tests/test_orchestrator_retirement.py`, `tests/test_records_readme_pointers.py`, `tests/test_technical_writing_delivery.py`, `tests/test_instrdiscovery_install_upgrade.py`, `tests/test_instrdiscovery_packaging_layouts.py`, and `tests/test_walktest_offline.py`). Running `python3 -m tools.regen_agents_block` updates `AGENTS.md` and `.aw/system/managed-sections.json` so `python3 -m tools.regen_agents_block --check` exits `0`.
  - Execution state: performed

- [x] E-02 Update `docs/run-analytics.md` for per-host token mapping (OpenCode, Antigravity, Codex, Kiro), exact decimal currencies and offline conversion, `AW-ITEM` `self-reported` figures, and citations to `11dih-koc76` (`11dih-koc76 R-07`).
  - Depends on: E-01
  - Expected outcome: `docs/run-analytics.md` documents: (a) per-host token mapping for OpenCode (`cache.read`/`cache.write`), Antigravity (`output_tokens` unchanged, `thinking_tokens -> reasoning`, fallback `total = input + output`), Codex (`cached_input_tokens -> cache_read`, uncached `input = max(0, input_tokens - cached_input_tokens)`, `reasoning_tokens -> reasoning`), and Kiro/generic usage keys; (b) exact canonical base-10 decimal amounts with ISO 4217 currency codes, `host-recorded` vs `priced` sources, and offline display conversion from `.aw/config/project.json` `currency_exchange_rates` (zero network calls, `converted` label with rate, source, and date, refusal on missing rates or un-converted mixed currencies); (c) `AW-ITEM: <id>` self-reported per-item splits, `unattributed` absorption, and `attribution_errors`; (d) `aw runs turns` and `aw runs import-turns` in the commands table; and (e) updates all `turn_steps`, `turns`, and `turn_items` citations from `34yef-mak44` to `11dih-koc76` while preserving `34yef-mak44` for `changed_paths` and `plan_items` (splitting mixed references so `turns`/`turn_items` cite `11dih-koc76` and `changed_paths`/`plan_items` cite `34yef-mak44`). Contains zero Unicode em or en dashes.
  - Execution state: performed

- [x] E-03 Update `docs/cli-human-guide.md` and `docs/cli-output-contract.md` for `aw runs turns` and `aw runs import-turns` (`11dih-koc76 R-07`).
  - Depends on: E-02
  - Expected outcome: `docs/cli-human-guide.md` documents `aw runs turns` (clone-safe per-turn and per-item query examples including `--item-kind V` and `--currency EUR` (Euro)) and `aw runs import-turns <run-id>` (`--dry-run`, idempotent crash recovery, live-run refusal). `docs/cli-output-contract.md` documents the structured `--json` and `--agent` output shapes, `self-reported` and `converted` labels, and `(0, 1, 2)` exit contracts for both Command-Line Interface (CLI) commands. Both files contain zero Unicode em or en dashes and pass `tests/test_docs_check.py`.
  - Execution state: performed

- [x] E-04 Add `tests/test_turn_events_e2e_and_pilot.py` (proposed) covering real `git clone --depth 1` queries, `34yef-mak44` `op: finalize` interoperability, `aw runs analyze` non-regression, and deterministic pilot measurements of `unattributed` step share and Set JSONL byte growth (`11dih-koc76 G2`, `11dih-koc76 R-03`, `11dih-koc76 R-04`, `11dih-koc76 R-07`).
  - Depends on: E-03
  - Expected outcome: New behavioral test module `tests/test_turn_events_e2e_and_pilot.py` (proposed) proves: (a) on a real `git clone --depth 1` with zero local `.aw/records/runs/` and no pre-existing `.aw/state/index.db`, `aw runs turns --item-kind V` answers "median tokens and cost per V-item" labelled `self-reported`, `aw runs turns --item-kind V --currency EUR` converts using `.aw/config/project.json` `currency_exchange_rates` with zero network calls and labels output `converted` (naming rate, source, and date), and `aw show <id6> --with-runs` renders tracked `turns` and `turn_items`; (b) `aw ipd finalize` on a plan with prior `op: turn` events records their `seq` list in `op: finalize.turns`, and a subsequent audit turn driven through `agent_workflows/runner_shared.py::handle_audit_command` with a stubbed `launch_audit_turn` callback (zero live host or network calls) appends its `audit` `op: turn` after `op: finalize` without altering `op: finalize.turns`; (c) `aw runs analyze` on a fixture run does not regress; and (d) a deterministic pilot harness runs representative fixture multi-turn execute/verify/correction sessions (with realistic pre-marker orientation steps and `AW-ITEM` markers) across a multi-child executed Set, computing and printing the measured deterministic-fixture `unattributed` step share (`unattributed_steps / total_steps`, noting per `11dih-koc76` Section 9 that live-agent marker compliance is observable only on real host runs) plus the mean and p95 JSONL byte growth per `op: turn` event, per-plan log delta, and append write latency in milliseconds (addressing `11dih-koc76 AC-04` part c and Section 9).
  - Execution state: performed

- [x] E-05 Run whole-Set verification on combined `HEAD` across all Set `turnrecord` deliverables and capture the pilot measurement figures (`11dih-koc76 G1`, `11dih-koc76 G2`, `11dih-koc76 G3`, `11dih-koc76 R-01`, `11dih-koc76 R-02`, `11dih-koc76 R-03`, `11dih-koc76 R-04`, `11dih-koc76 R-05`, `11dih-koc76 R-06`, `11dih-koc76 R-07`, `11dih-koc76 R-08`).
  - Depends on: E-04
  - Expected outcome: All 10 new Set `turnrecord` test modules (`tests/test_turn_telemetry_and_currencies.py`, `tests/test_run_index_turn_steps_parity.py`, `tests/test_artifact_meta_turn.py`, `tests/test_turn_recording_and_routing.py`, `tests/test_meta_log_append_gate.py`, `tests/test_runner_turn_events_wiring.py`, `tests/test_runner_aw_item_prompts.py`, `tests/test_runs_import_turns_cli.py`, `tests/test_runs_turns_query_cli.py`, `tests/test_turn_events_e2e_and_pilot.py`), the `aw:block` instruction-budget and containment tests (`tests/test_instrdiscovery_install_upgrade.py`, `tests/test_instrdiscovery_packaging_layouts.py`, `tests/test_walktest_offline.py`, `tests/test_companion_containment_and_storage.py`), bare `python3 -m pytest`, `python3 -m mypy agent_workflows`, `python3 -m tools.regen_agents_block --check`, `aw check --agent`, `aw check meta --agent`, `aw check citations docs/run-analytics.md docs/cli-human-guide.md docs/cli-output-contract.md`, `aw attention --check`, and `aw sanitize --agent` all exit `0` with zero errors on combined `HEAD`, and the measured pilot deterministic-fixture `unattributed` step share plus JSONL byte-growth and write-cost figures are pasted into `V-04`.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Measured on current `HEAD`: `aw` layout `aw:block` in `AGENTS.md` is 8,144 UTF-8 bytes (48 bytes below the hard 8,192-byte `AW_BLOCK_BUDGET_BYTES` cap; `legacy` layout is 7,971 bytes, 221 bytes below the cap), enforced by `tests/test_instrdiscovery_install_upgrade.py`, `tests/test_instrdiscovery_packaging_layouts.py`, and `tests/test_walktest_offline.py`. Additionally, `tests/test_companion_containment_and_storage.py` enforces required companion tokens and excludes AW-internal tokens (`runner_shared.py`, `oc_runipd.py`, `ipd-spec`) from `managed_comp`. Updating `agent_workflows/engine.py::agents_pointer_prose` must therefore tighten wording elsewhere in `agents_pointer_prose` if needed so `aw:block` stays `<= 8,192` UTF-8 bytes across both layouts without breaking any pointer-prose or companion-containment assertions.
- `python3 -m tools.regen_agents_block` regenerates only the `<!-- aw:block -->` region of `AGENTS.md` and updates `.aw/system/managed-sections.json` without touching unrelated files; `python3 -m tools.regen_agents_block --check` verifies zero drift.
- `AGENTS.md` forbids Unicode em dashes (`U+2014`) and en dashes (`U+2013`) in all user-facing prose (`AGENTS.md`, `docs/*.md`, `agents_pointer_prose`), enforced by `tests/test_docs_check.py` (which also checks internal links and fenced CLI command references across `docs/`).
- `docs/run-analytics.md` currently cites `34yef-mak44` for `turn_steps`, `turns`, and `turn_items` at three locations (the `turn_steps` bullet, the tracked-execution tables paragraph, and the `--with-runs` summary); `11dih-koc76 R-07` and `11dih-koc76 AC-07` require updating those citations to `11dih-koc76` while preserving `34yef-mak44` citations for `changed_paths` and `plan_items`.
- `agent_workflows/ipd_lifecycle.py::_collect_prior_turn_seqs` already populates `op: finalize.turns` from prior `op: turn` events in `.aw/records/meta/<id>.jsonl`.
- Run tests bare with `python3 -m pytest` (never add extra `-q`, `-n0`, or `-p no:randomly`). Test observable behavior only; never inspect source code via `inspect` or `ast`.

## Findings

- Discovering the 48-byte headroom under the 8,192-byte `AW_BLOCK_BUDGET_BYTES` ceiling and `tests/test_companion_containment_and_storage.py`'s token invariants prevents a silent breakage of `test_instrdiscovery_install_upgrade.py`, `test_instrdiscovery_packaging_layouts.py`, `test_companion_containment_and_storage.py`, and `test_walktest_offline.py` when adding `AW-ITEM` and `self-reported` guidance to `AGENTS.md`.
- Running the pilot `unattributed` step-share measurement (`11dih-koc76 AC-04` part c) and representative executed-Set log-growth measurement (`11dih-koc76` Section 9) inside a deterministic end-to-end harness exercising the real `runner_shared` + `turn_recording` + `artifact_meta` + `turn_cli` pipeline ensures reproducibility in isolated worktrees and Continuous Integration (CI) without network calls or paid model invocations, while honestly labelling the `unattributed` share as a deterministic-fixture baseline (since live-agent compliance requires real host sessions after prompts ship).

## Proposed changes (ordered, validatable)

### Documentation sync and end-to-end verification flow

```mermaid
flowchart LR
    Eng["engine.py::agents_pointer_prose (<= 8,192 B aw:block)"] --> Regen["tools.regen_agents_block -> AGENTS.md + managed-sections.json"]
    Docs["docs/run-analytics.md + cli-human-guide.md + cli-output-contract.md"] --> DashCheck["Zero em/en dashes + test_docs_check + aw check citations"]
    Clone["git clone --depth 1 (zero local runs)"] --> E2E["test_turn_events_e2e_and_pilot.py (V-item medians, EUR conversion, finalize + stubbed audit interop, deterministic pilot baseline & byte growth)"]
    Regen --> Gate["Whole-Set verification on combined HEAD (pytest, mypy, aw check, aw attention --check, aw sanitize)"]
    DashCheck --> Gate
    E2E --> Gate
```

### Ordered changes

1. **Managed `AGENTS.md` block (`agent_workflows/engine.py`, `AGENTS.md`, `.aw/system/managed-sections.json`):**
   - Add concise `AW-ITEM: <id>` and `self-reported` guidance in `agents_pointer_prose` for both `aw` and `legacy` layouts while keeping `aw:block <= 8,192` UTF-8 bytes and preserving all tested rules and companion-containment invariants.
   - Regenerate `AGENTS.md` and `.aw/system/managed-sections.json` via `python3 -m tools.regen_agents_block`.
2. **Run analytics and CLI docs (`docs/run-analytics.md`, `docs/cli-human-guide.md`, `docs/cli-output-contract.md`):**
   - Document per-host token mapping (OpenCode, Antigravity, Codex, Kiro), exact decimal currencies and offline `.aw/config/project.json` conversion, `AW-ITEM` `self-reported` splits, `aw runs turns`, and `aw runs import-turns`, updating `turn_steps`/`turns`/`turn_items` citations to `11dih-koc76` (preserving `34yef-mak44` for `changed_paths`/`plan_items`) with zero em/en dashes.
3. **Shallow-clone end-to-end and pilot measurements (`tests/test_turn_events_e2e_and_pilot.py` (proposed)):**
   - Test `git clone --depth 1` queries (`aw runs turns --item-kind V`, `--currency EUR`, `aw show --with-runs`), `op: finalize` `turns[]` interop with `34yef-mak44` and stubbed `handle_audit_command`, `aw runs analyze` non-regression, and deterministic pilot measurement of fixture `unattributed` step share and executed-Set JSONL byte growth / append latency.
4. **Whole-Set verification on combined `HEAD`:**
   - Run all 10 new Set `turnrecord` test modules, instruction-budget and companion-containment tests, bare `python3 -m pytest`, `python3 -m mypy agent_workflows`, `python3 -m tools.regen_agents_block --check`, `aw check --agent`, `aw check meta --agent`, `aw check citations docs/run-analytics.md docs/cli-human-guide.md docs/cli-output-contract.md`, `aw attention --check`, and `aw sanitize --agent`.

## Deferred / out of scope (with reason)

- Retroactively backfilling `op: turn` events into already-committed pre-`11dih-koc76` terminal `.aw/records/meta/<id>.jsonl` logs: explicitly non-goal `N4` of specification `11dih-koc76` (`45xew-rij49` `OQ-30`).
  - Carrier-Declined: explicitly non-goal N4 of approved specification 11dih-koc76; historical terminal logs are not rewritten.
- Fetching exchange rates over the network or converting money amounts at storage time: explicitly non-goal `N3` of specification `11dih-koc76` (`45xew-rij49` constraint `C8`).
  - Carrier-Declined: explicitly non-goal N3 of approved specification 11dih-koc76; stored amounts stay in original currency and display conversion is strictly offline.

## Scope check

- Over-scope: none. Touches only `agent_workflows/engine.py`, `AGENTS.md`, `.aw/system/managed-sections.json`, `docs/run-analytics.md`, `docs/cli-human-guide.md`, `docs/cli-output-contract.md`, and `tests/test_turn_events_e2e_and_pilot.py` (7 total `scope_paths`).
- Under-scope: none. Completes `11dih-koc76 R-07`, `11dih-koc76 AC-04` (parts b and c), `11dih-koc76 AC-05`, `11dih-koc76 AC-07`, Section 9 log-growth measurement, and whole-Set verification on combined `HEAD`.

## Required tests / validation

- Targeted tests: `python3 -m pytest -o addopts="" tests/test_turn_events_e2e_and_pilot.py tests/test_instrdiscovery_install_upgrade.py tests/test_instrdiscovery_packaging_layouts.py tests/test_walktest_offline.py tests/test_companion_containment_and_storage.py tests/test_records_readme_pointers.py tests/test_docs_check.py tests/test_run_index_analyze_migration.py`
- Managed block check: `python3 -m tools.regen_agents_block --check`
- Whole-Set gate on combined `HEAD`:
  - `python3 -m pytest -o addopts="" tests/test_turn_telemetry_and_currencies.py tests/test_run_index_turn_steps_parity.py tests/test_artifact_meta_turn.py tests/test_turn_recording_and_routing.py tests/test_meta_log_append_gate.py tests/test_runner_turn_events_wiring.py tests/test_runner_aw_item_prompts.py tests/test_runs_import_turns_cli.py tests/test_runs_turns_query_cli.py tests/test_turn_events_e2e_and_pilot.py`
  - `python3 -m pytest`
  - `python3 -m mypy agent_workflows`
  - `aw check --agent`
  - `aw check meta --agent`
  - `aw check citations docs/run-analytics.md docs/cli-human-guide.md docs/cli-output-contract.md`
  - `aw attention --check`
  - `aw sanitize --agent`

## Spec / documentation sync

- Specification `11dih-koc76` is `implementing` (graduated from `approved`) and requires no amendment.
- Updates `AGENTS.md` (via `agent_workflows/engine.py` and `tools.regen_agents_block`), `.aw/system/managed-sections.json`, `docs/run-analytics.md`, `docs/cli-human-guide.md`, and `docs/cli-output-contract.md` per `11dih-koc76 R-07` and `11dih-koc76 AC-07`.

## Open questions

No open questions. Specification `11dih-koc76` Section 8 delegated choice (5) (pilot measurement of `unattributed` step share) and Section 9 log-growth measurement are executed deterministically in `E-04` and recorded in `V-04`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Pasted `python3 -m tools.regen_agents_block --check` output (exit `0`), pasted `python3 -m pytest -o addopts="" tests/test_instrdiscovery_install_upgrade.py tests/test_instrdiscovery_packaging_layouts.py tests/test_walktest_offline.py tests/test_companion_containment_and_storage.py tests/test_records_readme_pointers.py tests/test_askme_command_delivery.py tests/test_authoring_coverage_guidance.py tests/test_orchestrator_retirement.py tests/test_technical_writing_delivery.py` output confirming (`11dih-koc76 AC-07`) `AGENTS.md` explains `AW-ITEM` and `self-reported` figures with zero em/en dashes, preserves companion-containment invariants, and keeps `aw:block <= 8,192` UTF-8 bytes across both `aw` and `legacy` layouts.
  - Observed evidence: (1) `python3 -m tools.regen_agents_block --check` (exit 0): `Up to date: AGENTS.md managed block and section records.` Measured `aw:block` sizes: `aw 8166 headroom_8192: 26`, `legacy 7993 headroom_8192: 199`, `companion 8802 headroom_8942: 140`. (2) `python3 -m pytest -o addopts="" tests/test_instrdiscovery_install_upgrade.py tests/test_instrdiscovery_packaging_layouts.py tests/test_walktest_offline.py tests/test_companion_containment_and_storage.py tests/test_records_readme_pointers.py tests/test_askme_command_delivery.py tests/test_authoring_coverage_guidance.py tests/test_orchestrator_retirement.py tests/test_technical_writing_delivery.py` (exit 0, `--randomly-seed=531140971`): `collected 142 items`, `0 unlisted slow tests`, `142 passed in 48.90s`.
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Pasted `git diff --stat` for `docs/run-analytics.md`, pasted `python3 -m pytest -o addopts="" tests/test_docs_check.py`, pasted `aw check citations docs/run-analytics.md` output (0 unresolved), and pasted em/en-dash check confirming (`11dih-koc76 AC-07`) `docs/run-analytics.md` documents OpenCode/Antigravity/Codex/Kiro token mapping, exact decimal currencies, offline `.aw/config/` conversion, `AW-ITEM` `self-reported` figures, updates `turn_steps`/`turns`/`turn_items` citations to `11dih-koc76` while preserving `34yef-mak44` for `changed_paths`/`plan_items`, and has zero Unicode em or en dashes.
  - Observed evidence: (1) `git diff --stat 5e476864901ef0b894a356aeb0be06778ddcb2b7..HEAD -- docs/run-analytics.md`: `docs/run-analytics.md | 86 ++++++++++++++++++++++++++++++++++++++++++++++++---` / `1 file changed, 81 insertions(+), 5 deletions(-)`. (2) `python3 -m pytest -o addopts="" tests/test_docs_check.py` (exit 0, `--randomly-seed=2401257726`): `collected 15 items`, `15 passed in 0.40s`. (3) `aw check citations docs/run-analytics.md` (exit 0): `0 unresolved citation(s) across 1 file(s) (6 checked)`. (4) Em/en-dash check (exit 0): `em_en_dash_files: []`. Verified `turn_steps`/`turns`/`turn_items` cite `11dih-koc76` and `changed_paths`/`plan_items` retain `34yef-mak44`.
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Pasted `git diff --stat` for `docs/cli-human-guide.md` and `docs/cli-output-contract.md`, pasted `python3 -m pytest -o addopts="" tests/test_docs_check.py`, pasted `aw check citations docs/cli-human-guide.md docs/cli-output-contract.md` output (0 unresolved), pasted `aw runs turns --help` and `aw runs import-turns --help` outputs, and pasted Python check (`python3 -c 'from pathlib import Path; bad=[p for p in ("AGENTS.md","docs/run-analytics.md","docs/cli-human-guide.md","docs/cli-output-contract.md") if any(c in Path(p).read_text(encoding="utf-8") for c in ("\u2014","\u2013"))]; print("em_en_dash_files:", bad); assert not bad'`) confirming (`11dih-koc76 AC-07`) CLI docs and `--help` describe the new commands/flags with zero Unicode em or en dashes.
  - Observed evidence: (1) `git diff --stat 5e476864901ef0b894a356aeb0be06778ddcb2b7..HEAD -- docs/cli-human-guide.md docs/cli-output-contract.md`: `docs/cli-human-guide.md | 50 +++++++++++++++++++++++++++++-----`, `docs/cli-output-contract.md | 66 ++++++++++++++++++++++++++++++++++++++++++++-`, `2 files changed, 109 insertions(+), 7 deletions(-)`. (2) `python3 -m pytest -o addopts="" tests/test_docs_check.py` (exit 0): `15 passed in 0.40s`. (3) `aw check citations docs/cli-human-guide.md docs/cli-output-contract.md` (exit 0): `0 unresolved citation(s) across 2 file(s) (37 checked)`. (4) `aw runs turns --help` (exit 0): documents `--id6`/`--ipd`, `--role`, `--item-kind {all,E,V,unattributed}`, `--currency ISO4217`, `--dir`/`--repo`, `--agent`, `--json`, `self-reported` and `converted` labels, and `(0, 1, 2)` exit codes. (5) `aw runs import-turns --help` (exit 0): documents `<run-id>`, `--dry-run`, `--dir`/`--repo`, `--agent`, `--json`, live `driver.lock` refusal, `adhoc-prompt` skip, `interrupted` outcome, and `(0, 1, 2)` exit codes. (6) Em/en-dash check (exit 0): `em_en_dash_files: []`.
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Pasted `python3 -m pytest -o addopts="" -s tests/test_turn_events_e2e_and_pilot.py` output confirming (`11dih-koc76 AC-03`, `11dih-koc76 AC-04`, `11dih-koc76 AC-05`) real `git clone --depth 1` queries answer "median tokens and cost per V-item" labelled `self-reported`, `EUR` conversion reads `.aw/config/project.json` labelled `converted` with zero network calls, `op: finalize` `turns[]` interop with stubbed `handle_audit_command` and `aw runs analyze` non-regression pass, and the printed pilot report states the deterministic-fixture `unattributed` step share (labelled as fixture baseline) plus mean/p95 JSONL byte growth per turn, per-plan log delta, and append write latency in milliseconds on a representative executed Set.
  - Observed evidence: `python3 -m pytest -o addopts="" -s tests/test_turn_events_e2e_and_pilot.py` (exit 0, `--randomly-seed=2189870886`): `collected 4 items`, `0 unlisted slow tests`, `4 passed in 2.48s`. Printed pilot report: `Scope: 5-child executed Set (pilotset), 12 op: turn events across execute/verify/correction`; `Label: DETERMINISTIC-FIXTURE BASELINE (per 11dih-koc76 Section 9, live-agent AW-ITEM compliance is observable only on real host runs)`; `Deterministic-fixture unattributed step share: 17/56 (30.36%), attribution_errors=1`; `JSONL byte growth per op: turn event: mean=1042.0 B, p95=1123.0 B (min=840 B, max=1123 B)`; `Per-plan meta/<id>.jsonl delta: mean=2500.8 B, total_set=12504 B, by_plan={'51pab-pob11': 2236, '52pab-pob22': 3173, '53pab-pob33': 1686, '54pab-pob44': 3173, '55pab-pob55': 2236}`; `artifact_meta.append write latency: mean=5.133 ms, p95=7.492 ms`; `Shallow-clone V-item summary (self-reported): count=10, tokens_median=1740, cost_median=0.0365 USD (cost_samples=8)`. Verified real `git clone --depth 1` V-item medians (`self-reported`), zero-socket offline EUR conversion (`converted: rate=0.92 source=ECB date=2026-12-28`), `aw show --with-runs` tracked rendering, `op: finalize.turns` interop + stubbed post-finalize `handle_audit_command`, and `aw runs analyze` non-regression.
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: Pasted outputs on combined `HEAD` covering all 10 new Set `turnrecord` test modules (`tests/test_turn_telemetry_and_currencies.py`, `tests/test_run_index_turn_steps_parity.py`, `tests/test_artifact_meta_turn.py`, `tests/test_turn_recording_and_routing.py`, `tests/test_meta_log_append_gate.py`, `tests/test_runner_turn_events_wiring.py`, `tests/test_runner_aw_item_prompts.py`, `tests/test_runs_import_turns_cli.py`, `tests/test_runs_turns_query_cli.py`, `tests/test_turn_events_e2e_and_pilot.py`), bare `python3 -m pytest`, `python3 -m mypy agent_workflows`, `python3 -m tools.regen_agents_block --check`, `aw check --agent`, `aw check meta --agent`, `aw check citations docs/run-analytics.md docs/cli-human-guide.md docs/cli-output-contract.md`, `aw attention --check`, and `aw sanitize --agent`, all passing with zero errors (`11dih-koc76 AC-01`, `11dih-koc76 AC-02`, `11dih-koc76 AC-03`, `11dih-koc76 AC-04`, `11dih-koc76 AC-05`, `11dih-koc76 AC-06`, `11dih-koc76 AC-07`).
  - Observed evidence: All combined-HEAD gates exited 0 on commit `e9bb028877a5c551b9730efec5c011df9ed37e03`: (1) All 10 Set `turnrecord` test modules (`python3 -m pytest -o addopts="" ...`, `--randomly-seed=2042205179`): `collected 189 items`, `0 unlisted slow tests`, `189 passed in 22.70s`. (2) Bare `python3 -m pytest`: `0 unlisted slow tests`, `4059 passed, 1 skipped, 7 warnings in 29.95s` (within 30.00s core wall-time budget; `aw suite` also exited 0 in `29.89s`). (3) `python3 -m mypy agent_workflows`: `Success: no issues found in 272 source files`. (4) `python3 -m tools.regen_agents_block --check`: `Up to date: AGENTS.md managed block and section records.` (5) `aw check --agent`: `{"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"conforms","exit":0,"verified":true,"complete":true,"target":"all","findings":48,"findings_by_severity":{"error":0,"warning":0,"info":48},"evidence":["inventory","rules"]}`. (6) `aw check meta --agent`: `{"schema":"aw.agent/v1","kind":"summary","cmd":"check meta","outcome":"clean","exit":0,"total":0,"emitted":0,"omitted":0,"complete":true,"checked":4288,"counts_by_rule":{},"not_applicable":[]}`. (7) `aw check citations docs/run-analytics.md docs/cli-human-guide.md docs/cli-output-contract.md`: `0 unresolved citation(s) across 3 file(s) (43 checked)`. (8) `aw attention --check`: `aw attention --check: the view is valid. 4249 items checked, 0 violations.` (9) `aw sanitize --agent`: `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":13029,"findings":0,"evidence":["leak-scan"],"next":null}`.
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 87xec-raz90 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none. This plan is ready for review and, once approved by a human, execution.
2. Scope fence: this plan declares `scope_paths` covering `agent_workflows/engine.py`, `AGENTS.md`, `.aw/system/managed-sections.json`, `docs/run-analytics.md`, `docs/cli-human-guide.md`, `docs/cli-output-contract.md`, and `tests/test_turn_events_e2e_and_pilot.py`. Do not expand scope casually; if the work genuinely requires editing a file outside the declared `scope_paths`, make the edit and justify it in the two-way scope reconciliation at finalize (`--scope-reason`), and acknowledge any unmodified declared path with `--scope-ack`. Stop only for an unsafe condition such as an unresolvable conflict with concurrent edits or a missing prerequisite symbol.
3. Honesty rule: paste the ACTUAL runner output for every test and check claimed in `Observed evidence`; never claim un-run tests passed.
4. Path-scoped commits: commit only this plan's changed files via `aw commit 87xec-raz90 -- <paths>`; never run `git add -A`, bare `git add`, or `git commit -a`, and never push without an explicit human directive.
5. Terminal transition: finalization is required once every `E-*` is `performed` and every `V-*` is `pass` with pasted evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 87xec-raz90 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
