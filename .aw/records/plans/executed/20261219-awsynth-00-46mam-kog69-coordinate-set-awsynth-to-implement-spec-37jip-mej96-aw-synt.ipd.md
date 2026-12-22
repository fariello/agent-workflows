---
id: 46mam-kog69
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/46mam-kog69.jsonl; use `aw show 46mam-kog69`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Coordinate Set awsynth to implement spec 37jip-mej96 (aw synth)

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Coordinate thirteen child Implementation Plan Documents (IPDs) in Set `awsynth` that implement approved specification `37jip-mej96` (multi-participant specification and research synthesis, `aw synth`).
Child `58xac-woj13` adds the closed Decision D177 Agent Coding Environment (ACE) facet grammar (`ACES`), `aw research new/mv --ace` (including `research_refs.py` unset and `set-assign` preservation), ACE drift checking, and the status-aware `R-97` pipeline position rule.
Child `67ras-gic15` enables `variant` support on Antigravity (`agy`) runner profiles (including `aw agy profile add --variant`), ships starter vocabulary tokens (`opus55high`, `gpt61solmedium`), adds `aw specs set --from-spec` / `aw set --from-spec` and `aw specs new --order`, and updates `aw runs` to display synth dispatch queue items without missing-artifact defects.
Child `32wis-suh39` amends implemented Artifact Metadata Store (MS) specification `45xew-rij49` and `artifact_meta`/`meta_cli`/`reviews` for synth fields, relations (`assessment_subject`, `reused_from`, and research `supersedes`), refinement loop verdicts, and assessment-backed refinement review events.
Child `28quq-num96` implements user-local synth preferences, project policy ceilings, profile/catalog/capability resolution, release-1 refusals, OpenCode limit discovery, heuristic token budgets, dispatch arithmetic (`Q`/`W`/`M`), two-digit Set order (`NN`) bounds, 240-byte filename guards, and `--gates each` preview calculations.
Child `38cay-zon70` implements `mint_run_dir` run directories, `state.json` dispatch queues, hash-chained event logs, locks, companion provenance mirroring, brief freezing and obligation numbering, source packets with `--source-scope`, `--request-id` idempotency, `set-busy`, and `--from-run` superseding and reuse.
Child `80kev-sec91` ships the eight versioned prompt templates and nine companion/outcome JSON schemas under `agent_workflows/data/synth/`, `SYNTH-DATA` block isolation and override safety validators, outcome-envelope/end-marker verification, `Q-1..Q-9` checks, finding allocation, and materiality checks.
Child `99bog-fut54` implements detached worktree and outbox isolation, `oc` and `agy` shell-free argv launch, isolation labels (`enforced` vs `instruction-only`), host identity observation, split timings/cost reporting, failure classification with backoff retries, `SIGINT` handling, and `unknown-outcome` recovery.
Child `32fir-xak20` implements bounded review-revise loops, reviewer rotation, convergence, oscillation, cap outcomes, global dispatch and `--max-seconds` counters, unit splitting and assembly with integration review, blind-labeled synthesis with deterministic provenance verification, conflicts, and `thorough`-mode verification.
Child `46cap-zar80` implements research question partitioning (`same|split`), claims/sources ledger validation and `after-as-of` tagging, primary-origin corroboration counting, citation checks, deterministic confidence caps (`R-114` through `R-114f`), research report structure validation (`R-115`), inconclusive-answer completeness, and research `findings` staging via `synth_state.publish_research_record`.
Child `18piz-mus56` implements the foreground run engine, `--from-spec` incumbent handling, working-spec creation and single-survivor fallback, reduced participation, `--gates each`, `accept`, `reject`, `decide`, `import`, `import --returns`, `resume`, `cancel`, `status`, `findings`, `list`, and `prune`.
Child `95wan-xax29` implements crash-safe journaled finalization, `R-62` and `R-63` checks, `R-64` multi-model `to-review` auto-advance rules, `## Synthesis provenance` and `## Known limitations`, research promotion, and repository, companion, and home storage-backend verification.
Child `12boz-zix68` wires every `aw synth` Command-Line Interface (CLI) leaf, the `aw.agent/v1` single-result stdout and JSONL stderr progress protocol, `CommandDeclaration` entries, cross-noun help epilogs, and dynamic `<run>` completion.
Child `43fuv-pec81` authors `docs/synth.md`, updates `docs/runner-profiles.md`, `.aw/records/research/README.md`, and `CHANGELOG.md`, and executes whole-Set end-to-end (E2E) validation across all acceptance criteria of specification `37jip-mej96`.

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Coordinate Set awsynth children

- [ ] E-01 CONFIRM 58xac-woj13 REACHED executed
  - Depends on: none
  - Expected outcome: Child `58xac-woj13` adds `ACES` to `artifact_naming.py`, extends `research_contract.py`, `model_vocab.py`, `research_cmd.py`, `research_refs.py`, `research_index.py`, and `cli.py` for D177 ACE facets, `ace` drift checks, and the `R-97` status-aware pipeline rule, and passes `tests/test_synth_grammar_and_pipeline.py`, `tests/test_research_index.py`, `tests/test_readers_record_modules.py`, and `tests/test_staleness_and_research_perf.py`.
  - Execution state: pending

- [ ] E-02 CONFIRM 67ras-gic15 REACHED executed
  - Depends on: E-01
  - Expected outcome: Child `67ras-gic15` enables `variant` on `agy` runner profiles (`runner_profiles.py` and `aw agy profile add --variant`), ships `opus55high` and `gpt61solmedium` in package data, adds `aw specs set --from-spec` / `aw set --from-spec` (`specs.py`, `status_set.py`, `cli.py`) and `aw specs new --order`, updates `artifact_audit.py` and `run_viewer.py` for synth `action: dispatch` queue items, and passes `tests/test_synth_profiles_specs_viewer.py` and `tests/test_runner_profiles.py`.
  - Execution state: pending

- [ ] E-03 CONFIRM 32wis-suh39 REACHED executed
  - Depends on: none
  - Expected outcome: Child `32wis-suh39` amends specification `45xew-rij49` Sections 4.1a, 4.2c, and 4.6, registers synth fields, relations (`assessment_subject`, `reused_from`, and research `supersedes`), and refinement verdicts in `artifact_meta.py`, updates `reviews.py` and `meta_cli.py` for assessment-backed refinement review events, and passes `tests/test_synth_metastore_amendment.py`.
  - Execution state: pending

- [ ] E-04 CONFIRM 28quq-num96 REACHED executed
  - Depends on: E-01, E-02
  - Expected outcome: Child `28quq-num96` implements `synth_config.py` and `synth_budget.py` for user preferences, project policy ceilings, profile/catalog/capability resolution, release-1 refusals, OpenCode limit discovery, heuristic token budgets, dispatch arithmetic, NN bounds, 240-byte guards, and `--gates each` previews, and passes `tests/test_synth_config.py` and `tests/test_synth_budget_and_planning.py`.
  - Execution state: pending

- [ ] E-05 CONFIRM 38cay-zon70 REACHED executed
  - Depends on: E-01, E-03, E-04
  - Expected outcome: Child `38cay-zon70` implements `synth_state.py` and `synth_freeze.py` for `mint_run_dir` runs, `state.json` queues, hash-chained event logs, locks, companion mirroring, brief freezing, obligation numbering, source packets, `--request-id`, `set-busy`, and `--from-run` reuse, and passes `tests/test_synth_state.py` and `tests/test_synth_freeze_and_reuse.py`.
  - Execution state: pending

- [ ] E-06 CONFIRM 80kev-sec91 REACHED executed
  - Depends on: E-04, E-05
  - Expected outcome: Child `80kev-sec91` ships the eight v1 templates and nine companion/outcome JSON schemas under `agent_workflows/data/synth/`, implements `synth_templates.py` and `synth_outcome.py`, and passes `tests/test_synth_templates_and_outcome.py`.
  - Execution state: pending

- [ ] E-07 CONFIRM 99bog-fut54 REACHED executed
  - Depends on: E-02, E-05, E-06
  - Expected outcome: Child `99bog-fut54` implements `synth_dispatch.py` for `oc` and `agy` worktree/outbox launches, isolation labeling, host identity observation, split timings/cost metrics, failure classification with backoff, `SIGINT` handling, and `unknown-outcome` recovery, and passes `tests/test_synth_dispatch.py`.
  - Execution state: pending

- [ ] E-08 CONFIRM 32fir-xak20 REACHED executed
  - Depends on: E-06, E-07
  - Expected outcome: Child `32fir-xak20` implements `synth_loops.py` and `synth_synthesis.py` for bounded refinement loops, unit splitting/assembly, blind synthesis provenance checks, conflicts, and `thorough`-mode verification, and passes `tests/test_synth_loops_and_synthesis.py`.
  - Execution state: pending

- [ ] E-09 CONFIRM 46cap-zar80 REACHED executed
  - Depends on: E-06, E-07
  - Expected outcome: Child `46cap-zar80` implements `synth_research.py` for question partitioning, claims/sources ledgers and `after-as-of` tagging, origin corroboration, citation checks, deterministic confidence caps, `R-115` report structure validation, `R-117a` completeness, and research `findings` staging via `synth_state.publish_research_record`, and passes `tests/test_synth_research_evidence.py`.
  - Execution state: pending

- [ ] E-10 CONFIRM 18piz-mus56 REACHED executed
  - Depends on: E-08, E-09
  - Expected outcome: Child `18piz-mus56` implements `synth_engine.py` for preview/start execution, `--from-spec`, working-spec creation, reduced participation, `--gates each`, `accept`, `reject`, `decide`, `import`, `import --returns`, `resume`, `cancel`, `status`, `findings`, `list`, and `prune`, and passes `tests/test_synth_engine_spec.py` and `tests/test_synth_engine_recovery_and_gates.py`.
  - Execution state: pending

- [ ] E-11 CONFIRM 95wan-xax29 REACHED executed
  - Depends on: E-03, E-10
  - Expected outcome: Child `95wan-xax29` implements `synth_finalize.py` for crash-safe journaled finalization, `R-62`/`R-63`/`R-64` rules, `## Synthesis provenance`, research promotion, and repository/companion/home backend support, and passes `tests/test_synth_finalize.py`.
  - Execution state: pending

- [ ] E-12 CONFIRM 12boz-zix68 REACHED executed
  - Depends on: E-11
  - Expected outcome: Child `12boz-zix68` implements `synth_cli.py` and wires `cli.py`, `command_surface.py`, and `completion.py` for every `aw synth` leaf, `aw.agent/v1` output, cross-noun epilogs, and dynamic `<run>` completion, and passes `tests/test_synth_cli_and_protocol.py` and `tests/test_cli_quality_gates.py`.
  - Execution state: pending

- [ ] E-13 CONFIRM 43fuv-pec81 REACHED executed
  - Depends on: E-12
  - Expected outcome: Child `43fuv-pec81` writes `docs/synth.md`, updates `docs/runner-profiles.md`, `.aw/records/research/README.md`, and `CHANGELOG.md`, adds `tests/test_synth_e2e.py`, and completes whole-Set validation across specification `37jip-mej96`.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `58xac-woj13` | `20261219-awsynth-01-58xac-woj13-add-d177-ace-facet-grammar-research-ace-verbs-drift-checks-a.ipd.md` | Adds D177 `ACES` grammar, `aw research new/mv --ace`, ACE drift check, and `R-97` status-aware pipeline position. | none |
| 02 | `67ras-gic15` | `20261219-awsynth-02-67ras-gic15-enable-agy-profile-variants-add-starter-tokens-add-spec-from.ipd.md` | Enables `agy` profile `variant`, adds starter model tokens, adds `aw specs set --from-spec` and `new --order`, and teaches `aw runs` to display synth dispatches. | 01 |
| 03 | `32wis-suh39` | `20261219-awsynth-03-32wis-suh39-amend-metadata-store-spec-45xew-rij49-and-registry-for-synth.ipd.md` | Amends `45xew-rij49` and `artifact_meta`/`meta_cli`/`reviews` for synth fields, relations, refinement verdicts, and assessment-backed refinement events. | none |
| 04 | `28quq-num96` | `20261219-awsynth-04-28quq-num96-add-aw-synth-configuration-rosters-capabilities-policy-ceili.ipd.md` | Adds `synth_config.py` and `synth_budget.py` for preferences, policy ceilings, capabilities, discovery, token/dispatch planning, NN bounds, and gate previews. | 01, 02 |
| 05 | `38cay-zon70` | `20261219-awsynth-05-38cay-zon70-add-aw-synth-state-store-event-log-freeze-obligations-packet.ipd.md` | Adds `synth_state.py` and `synth_freeze.py` for `mint_run_dir` runs, event log, locks, freeze, obligations, packets, `--request-id`, and `--from-run` reuse. | 01, 03, 04 |
| 06 | `80kev-sec91` | `20261219-awsynth-06-80kev-sec91-add-aw-synth-prompt-templates-data-block-isolation-outcome-e.ipd.md` | Ships v1 prompt templates and companion schemas under `data/synth/`, plus `synth_templates.py` and `synth_outcome.py`. | 04, 05 |
| 07 | `99bog-fut54` | `20261219-awsynth-07-99bog-fut54-add-aw-synth-dispatch-runner-worktree-isolation-identity-obs.ipd.md` | Adds `synth_dispatch.py` for `oc`/`agy` worktree isolation, argv launches, identity observation, retries/backoff, `SIGINT`, and `unknown-outcome` recovery. | 02, 05, 06 |
| 08 | `32fir-xak20` | `20261219-awsynth-08-32fir-xak20-add-aw-synth-refinement-loops-unit-splitting-and-assembly-an.ipd.md` | Adds `synth_loops.py` and `synth_synthesis.py` for refinement loops, splitting/assembly, blind synthesis provenance, conflicts, and `verify`. | 06, 07 |
| 09 | `46cap-zar80` | `20261219-awsynth-09-46cap-zar80-add-aw-synth-research-evidence-engine-question-partitioning.ipd.md` | Adds `synth_research.py` for question partitioning, claims/sources ledgers, origin corroboration, citation checks, confidence caps, and `findings` staging. | 06, 07 |
| 10 | `18piz-mus56` | `20261219-awsynth-10-18piz-mus56-add-aw-synth-run-engine-stage-gates-resume-cancel-reject-acc.ipd.md` | Adds `synth_engine.py` for preview/start execution, `--from-spec`, reduced participation, `--gates each`, `import`, `resume`, `accept`, `reject`, `decide`, `cancel`, and `prune`. | 08, 09 |
| 11 | `95wan-xax29` | `20261219-awsynth-11-95wan-xax29-add-aw-synth-finalize-pipeline-publication-journal-provenanc.ipd.md` | Adds `synth_finalize.py` for journaled finalize, `R-62`/`R-63`/`R-64` rules, `## Synthesis provenance`, research promotion, and multi-backend verification. | 03, 10 |
| 12 | `12boz-zix68` | `20261219-awsynth-12-12boz-zix68-wire-aw-synth-cli-subcommands-aw-agent-v1-machine-protocol-c.ipd.md` | Adds `synth_cli.py` and wires `cli.py`, `command_surface.py`, and `completion.py` for all `aw synth` leaves, `aw.agent/v1`, epilogs, and completion. | 11 |
| 13 | `43fuv-pec81` | `20261219-awsynth-13-43fuv-pec81-author-aw-synth-documentation-update-runner-profiles-and-res.ipd.md` | Writes `docs/synth.md`, updates `docs/runner-profiles.md`, `.aw/records/research/README.md`, and `CHANGELOG.md`, and runs whole-Set E2E validation. | 12 |

```mermaid
flowchart TD
    S["Spec 37jip-mej96 (implementing)"] --> C01["01 58xac-woj13 (D177 grammar + R-97)"]
    S --> C03["03 32wis-suh39 (MS 45xew-rij49 amendment)"]
    C01 --> C02["02 67ras-gic15 (agy variant + specs + viewer)"]
    C01 --> C04["04 28quq-num96 (config + budgets)"]
    C02 --> C04
    C01 --> C05["05 38cay-zon70 (state + freeze + reuse)"]
    C03 --> C05
    C04 --> C05
    C04 --> C06["06 80kev-sec91 (templates + outcome)"]
    C05 --> C06
    C02 --> C07["07 99bog-fut54 (dispatch + worktrees)"]
    C05 --> C07
    C06 --> C07
    C06 --> C08["08 32fir-xak20 (loops + synthesis)"]
    C07 --> C08
    C06 --> C09["09 46cap-zar80 (research evidence)"]
    C07 --> C09
    C08 --> C10["10 18piz-mus56 (run engine + gates + recovery)"]
    C09 --> C10
    C03 --> C11["11 95wan-xax29 (finalize + journal)"]
    C10 --> C11
    C11 --> C12["12 12boz-zix68 (CLI + aw.agent/v1 + completion)"]
    C12 --> C13["13 43fuv-pec81 (docs + whole-Set E2E)"]
```

## Completion criteria (the whole Set is done only when)

- Child `58xac-woj13` is `executed`: closed `ACES` grammar, `aw research new/mv --ace` (`research_cmd.py`, `research_refs.py`), `ace` drift checks, and `R-97` status-aware `derive_pipeline_positions` with corpus re-measurement pass all checks.
- Child `67ras-gic15` is `executed`: `agy` profile `variant` support (`aw agy profile add --variant`), starter model tokens (`opus55high`, `gpt61solmedium`), `aw specs set --from-spec` / `aw set --from-spec`, `aw specs new --order`, and `aw runs` dispatch display pass all checks.
- Child `32wis-suh39` is `executed`: specification `45xew-rij49` and `artifact_meta`/`meta_cli`/`reviews` support all synth fields, relations (`assessment_subject`, `reused_from`, and research `supersedes`), refinement loop verdicts, and assessment-backed refinement review events without triggering review-file round-count drift or satisfying gate attestation.
- Child `28quq-num96` is `executed`: `synth_config.py` and `synth_budget.py` enforce user preferences, project policy ceilings, profile/catalog/capability resolution, release-1 refusals, OpenCode limit discovery, heuristic token estimates, `Q/W/M` arithmetic, NN bounds, 240-byte filename guards, and `--gates each` previews.
- Child `38cay-zon70` is `executed`: `synth_state.py` and `synth_freeze.py` manage `mint_run_dir` runs, `state.json` queues, hash-chained event logs, locks, companion provenance mirroring, brief freezing and obligations, source packets with `--source-scope`, `--request-id`, `set-busy`, and `--from-run` superseding and reuse.
- Child `80kev-sec91` is `executed`: all eight v1 templates and nine companion/outcome schemas ship under `agent_workflows/data/synth/`, and `synth_templates.py` and `synth_outcome.py` enforce `SYNTH-DATA` block isolation, override validation, envelope/digest/end-marker checks, `Q-1..Q-9`, findings allocation, and materiality.
- Child `99bog-fut54` is `executed`: `synth_dispatch.py` executes isolated `oc` and `agy` dispatches with worktree/outbox confinement, honest isolation labels, host identity verification, split timings/cost metrics, failure classification with backoff, `SIGINT` handling, and `unknown-outcome` recovery.
- Child `32fir-xak20` is `executed`: `synth_loops.py` and `synth_synthesis.py` enforce bounded review-revise loops, rotation, oscillation, cap diagnostics, `--max-seconds`, unit splitting/assembly, blind synthesis provenance verification, conflicts, and `thorough`-mode verification.
- Child `46cap-zar80` is `executed`: `synth_research.py` enforces question partitioning, claims/sources ledgers and `after-as-of` tagging, origin-based corroboration, citation checks, deterministic confidence caps (`R-114` to `R-114f`), `R-115` report structure validation, inconclusive-answer completeness, and research `findings` staging via `synth_state.publish_research_record`.
- Child `18piz-mus56` is `executed`: `synth_engine.py` executes spec and research stage graphs, `--from-spec`, working-spec creation, reduced participation, `--gates each`, `accept`, `reject`, `decide`, `import`, `import --returns`, `resume`, `cancel`, `status`, `findings`, `list`, and `prune`.
- Child `95wan-xax29` is `executed`: `synth_finalize.py` executes crash-safe journaled finalization, `R-62` and `R-63` checks, `R-64` multi-model `to-review` auto-advance rules, `## Synthesis provenance`, research promotion, and repository, companion, and home storage-backend lifecycle verification.
- Child `12boz-zix68` is `executed`: `synth_cli.py`, `cli.py`, `command_surface.py`, and `completion.py` expose every `aw synth` CLI leaf with validated `aw.agent/v1` output, zero undeclared leaves, cross-noun help epilogs, and fast dynamic `<run>` completion.
- Child `43fuv-pec81` is `executed`: `docs/synth.md`, `docs/runner-profiles.md`, `.aw/records/research/README.md`, and `CHANGELOG.md` are updated with zero em or en dashes, `tests/test_synth_e2e.py` passes, and whole-Set validation passes across all tests, mypy, repo checks, and leak sanitizer.

## Cross-IPD validation

- Child `58xac-woj13` establishes `artifact_naming.ACES`, two-facet `research_contract` parsing, `aw research new/mv --ace`, and `R-97` before child `67ras-gic15` updates `cli.py` and before child `28quq-num96` and child `38cay-zon70` consume D177 attribution and pipeline status rules; edits to the sole shared file across the Set (`agent_workflows/cli.py`) are strictly serialized `58xac-woj13` -> `67ras-gic15` -> `12boz-zix68`. Owner: `58xac-woj13`, `67ras-gic15`, `28quq-num96`, `38cay-zon70`, `12boz-zix68`.
- Child `32wis-suh39` registers the synth metadata fields, relations (`assessment_subject`, `reused_from`, research `supersedes`), and refinement review event rules in `artifact_meta.py`, `meta_cli.py`, and `reviews.py` before child `38cay-zon70` publishes synth records, child `32fir-xak20` records spec refinement events, and child `95wan-xax29` runs finalization checks. Owner: `32wis-suh39`, `38cay-zon70`, `32fir-xak20`, `95wan-xax29`.
- Child `28quq-num96`, child `38cay-zon70`, and child `80kev-sec91` establish the resolved plan, frozen state (`publish_research_record`), prompt rendering (`make_prompt_renderer`), and outcome envelope (`citation_verdicts`, `claims.json`) contracts before child `99bog-fut54` launches dispatches and before child `32fir-xak20` and child `46cap-zar80` drive loops, synthesis, and research evidence checks. Owner: `28quq-num96`, `38cay-zon70`, `80kev-sec91`, `99bog-fut54`, `32fir-xak20`, `46cap-zar80`.
- Child `18piz-mus56` integrates all stage modules into `synth_engine.py`, child `95wan-xax29` wires journaled finalization, child `12boz-zix68` exposes the complete `aw synth` CLI and `aw.agent/v1` protocol, and child `43fuv-pec81` runs whole-Set end-to-end tests (`tests/test_synth_*.py`, `tests/test_cli_quality_gates.py`), `mypy`, bare `python3 -m pytest`, `aw check meta`, `aw check plans`, `aw check prompts --all`, `aw research index --check`, and `aw sanitize --agent`. Owner: `18piz-mus56`, `95wan-xax29`, `12boz-zix68`, `43fuv-pec81`.

## Deferred / out of scope (with reason)

- Codex (`OQ-3`) and Claude Code ACE dispatch adapters, `--synthesizers` multi-synthesizer selection (`R-45`, explicitly refused with `deferred-feature` in child `28quq-num96`), token/cost caps (`max_tokens`, `max_cost`), `--detach` background runs (`OQ-7`), model-authored task-specific prompts (`OQ-9`), `example-ids` citation-checker exemption (`OQ-17`), `aw runs` live stage-name view (`OQ-18`), and cancelled-Set pipeline removal (`OQ-19`) are explicitly deferred outside release 1 by specification `37jip-mej96` Sections 1.6 and 10.4.
  - Carrier-Declined: Explicitly excluded from release 1 by approved specification 37jip-mej96 Sections 1.6 and 10.4 (post-release-1 deferrals; no release-1 carrier required).
- Antigravity enforced sandbox isolation (`80waj-nam76`) was measured outside this Set and completed in backlog `80waj-nam76`.
  - Carrier: 80waj-nam76
  - Carrier-Evidence: .aw/records/backlog/done/20261106-specflow-01-80waj-nam76-measure-agy-sandbox.backlog.md

## Scope check

- Over-scope: this orchestrator owns coordination only and modifies no production code, tests, specifications, or documentation.
- Under-scope: none. Every mandatory requirement (all 135 `R-*` IDs from `R-01` through `R-131`, including letter-suffixed IDs and `R-45` deferral refusal) and every acceptance criterion (all 121 `AC-*` IDs from `AC-1` through `AC-107`, including letter-suffixed IDs) of specification `37jip-mej96` is assigned to a child plan in this Set.

## Required tests / validation

This orchestrator runs no tests directly. Child `58xac-woj13` validates D177 ACE grammar, research `--ace` verbs, drift checks, and `R-97`; child `67ras-gic15` validates `agy` variants, starter tokens, spec `--from-spec`/`--order`, and `aw runs` dispatch display; child `32wis-suh39` validates `45xew-rij49` and MS refinement review events; child `28quq-num96` validates config, capabilities, policy ceilings, and budget/dispatch planning; child `38cay-zon70` validates state, event log, freeze, packets, `--request-id`, and `--from-run`; child `80kev-sec91` validates templates, data blocks, outcome envelopes, and findings; child `99bog-fut54` validates dispatch execution, isolation, identity, backoff, `SIGINT`, and `unknown-outcome`; child `32fir-xak20` validates loops, splitting, blind synthesis provenance, conflicts, and `verify`; child `46cap-zar80` validates research partitioning, origin corroboration, citation checks, confidence caps, `R-115` report structure, and `findings` staging; child `18piz-mus56` validates the stage engine, gates, recovery, import, cancel, and prune; child `95wan-xax29` validates journaled finalization, multi-model `to-review` rules, promotion, and all three storage backends; child `12boz-zix68` validates CLI leaves, `aw.agent/v1`, command declarations, epilogs, and completion; and child `43fuv-pec81` validates documentation, prose dashes, `tests/test_synth_e2e.py`, and whole-Set verification. `V-01` through `V-13` confirm each child reached `executed`.

## Open questions

None open on this orchestrator. Every blocking question in specification `37jip-mej96` was resolved by the maintainer (`Q-1` through `Q-7`, `N-1`, `N-2`) or by the approved specification (`C03 OQ-10` through `OQ-16`). Non-blocking recommendations applied in release 1 are `OQ-4` and `OQ-8` (in child `67ras-gic15`) and `OQ-5` (`--commit` default `off`, in children `28quq-num96` and `18piz-mus56`); deferred non-blocking items (`OQ-3`, `OQ-7`, `OQ-9`, `OQ-17`, `OQ-18`, `OQ-19`) stay outside release 1.

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste `aw show 58xac-woj13` confirming child `58xac-woj13` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-05` evidence recorded.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste `aw show 67ras-gic15` confirming child `67ras-gic15` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-04` evidence recorded.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `aw show 32wis-suh39` confirming child `32wis-suh39` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-04` evidence recorded.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste `aw show 28quq-num96` confirming child `28quq-num96` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-04` evidence recorded.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: paste `aw show 38cay-zon70` confirming child `38cay-zon70` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-04` evidence recorded.
  - Observed evidence:
  - Result: pending

- [ ] V-06 validates E-06
  - Required evidence: paste `aw show 80kev-sec91` confirming child `80kev-sec91` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-04` evidence recorded.
  - Observed evidence:
  - Result: pending

- [ ] V-07 validates E-07
  - Required evidence: paste `aw show 99bog-fut54` confirming child `99bog-fut54` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-04` evidence recorded.
  - Observed evidence:
  - Result: pending

- [ ] V-08 validates E-08
  - Required evidence: paste `aw show 32fir-xak20` confirming child `32fir-xak20` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-04` evidence recorded.
  - Observed evidence:
  - Result: pending

- [ ] V-09 validates E-09
  - Required evidence: paste `aw show 46cap-zar80` confirming child `46cap-zar80` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-04` evidence recorded.
  - Observed evidence:
  - Result: pending

- [ ] V-10 validates E-10
  - Required evidence: paste `aw show 18piz-mus56` confirming child `18piz-mus56` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-04` evidence recorded.
  - Observed evidence:
  - Result: pending

- [ ] V-11 validates E-11
  - Required evidence: paste `aw show 95wan-xax29` confirming child `95wan-xax29` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-04` evidence recorded.
  - Observed evidence:
  - Result: pending

- [ ] V-12 validates E-12
  - Required evidence: paste `aw show 12boz-zix68` confirming child `12boz-zix68` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-03` evidence recorded.
  - Observed evidence:
  - Result: pending

- [ ] V-13 validates E-13
  - Required evidence: paste `aw show 43fuv-pec81` confirming child `43fuv-pec81` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-03` evidence recorded, including whole-Set validation across specification `37jip-mej96`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: orchestration only.

Execute only after human approval (`Status: approved`) or an authorized automated clear (`Status: auto-approved`) and after `aw ipd coverage 46mam-kog69` records that every parent obligation is child-covered. Open questions: none open on this orchestrator. Scope fence (declared `scope_paths`, inspect with `aw show 46mam-kog69`): this plan file only; the thirteen child plans own every code, test, specification amendment, documentation, and `CHANGELOG.md` edit; justify any out-of-scope edit with `--scope-reason` and any declared-but-unmodified path with `--scope-ack` on `aw ipd finalize`. Paste actual command output for every `V-*` item; never claim that an unrun check passed. Commit only this plan's changed files through `aw commit 46mam-kog69 -- <paths>`; never push without an explicit human instruction. Lifecycle transition: under `aw oc run` or `aw agy run`, the runner retires this orchestrator to `executed` once every child is terminal on disk, so no agent turn moves it. When the Set is executed by hand, after every child is `executed`, every `V-*` reads `pass`, and `aw ipd lint --phase pre-transition` conforms, run `aw ipd finalize 46mam-kog69 --actor <agent/model> --message "<summary>" --apply`; never hand-run `git mv` to `executed/`.
