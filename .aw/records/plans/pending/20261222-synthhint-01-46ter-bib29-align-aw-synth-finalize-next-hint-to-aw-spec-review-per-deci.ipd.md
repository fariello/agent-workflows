---
id: 46ter-bib29
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/46ter-bib29.jsonl; use `aw show 46ter-bib29`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Align aw synth finalize Next hint to /aw-spec-review per Decision D178

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Update the multi-participant synthesis specification `37jip-mej96`, `agent_workflows/synth_finalize.py`, `agent_workflows/synth_engine.py`, `docs/synth.md`, and the affected `aw synth` test suites so finalized specifications that reach `to-review` emit `Next  /aw-spec-review <id6>` instead of the retired bare `/spec-review <id6>` command. This aligns `aw synth` output with Decision D178 (`DECISIONS.md` "D178. Public slash-command syntax is `/aw-<verb>` only; remove the unreleased `/aw` dispatcher") and implements graduated backlog item `50vas-ric52`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Align specification `37jip-mej96` and user documentation

- [x] E-01 Update specification `37jip-mej96` (resolved through `aw show 37jip-mej96`, currently at `.aw/records/specs/implementing/20261024-specflow-30-37jip-mej96-synth-merged.spec.md`) so all nine `/spec-review` references use `/aw-spec-review`, and log the amendment through `aw specs note`.
  1. Replace every bare `/spec-review` reference in specification `37jip-mej96` with `/aw-spec-review` across these nine locations:
     - Section `1.1 Summary` (step 6): change ``hands the spec to `/spec-review` `` to ``hands the spec to `/aw-spec-review` ``.
     - Section `1.2 Problem` (item 3): change ``without a `/spec-review` `` to ``without a `/aw-spec-review` ``, keeping the historical dates, record IDs, and `14tek-feh52` verification citation intact.
     - Section `1.3 Actors` (table row): change ``| `/spec-review` |`` to ``| `/aw-spec-review` |``.
     - Section `4.8 Finalization and lifecycle` (`R-67`): change ``Next  /spec-review <spec-id6>`` to ``Next  /aw-spec-review <spec-id6>``.
     - Section `6.11 Revisions, renames, and refinement events under MS`: change ``without a `/spec-review` `` to ``without a `/aw-spec-review` ``, keeping the `60tad-deg11` historical note intact.
     - Section `7.7 Spec flow` (Mermaid flowchart node): change `TR --> HAND["Next: /spec-review"]` to `TR --> HAND["Next: /aw-spec-review"]`.
     - Section `9. Requirement-to-acceptance matrix` (`AC-69`): change ``Next  /spec-review <id6>`` to ``Next  /aw-spec-review <id6>``.
     - Section `10.1 Risks` (table row): change ``; `/spec-review` remains the gate.`` to ``; `/aw-spec-review` remains the gate.``.
     - Section `12.3.2 Multi-model thorough spec run with \`--gates each\`` (worked transcript): change `Next  /spec-review h4ty6e` to `Next  /aw-spec-review h4ty6e`.
  2. Append a workflow history note to `.aw/records/meta/37jip-mej96.jsonl` through the owner verb (do not edit the JSON Lines (JSONL) file by hand):
     `aw specs note 37jip-mej96 --message "Align /spec-review references and R-67/AC-69 Next hint to /aw-spec-review per Decision D178 (plan 46ter-bib29, backlog 50vas-ric52)"`
  3. Run `aw specs check 37jip-mej96` to verify the updated specification conforms.
  - Depends on: none
  - Expected outcome: Specification `37jip-mej96` contains zero bare `/spec-review` tokens, specifies `Next  /aw-spec-review <spec-id6>` in `R-67` and `AC-69`, carries the audit note in `.aw/records/meta/37jip-mej96.jsonl`, and passes `aw specs check 37jip-mej96`.
  - Execution state: performed

- [x] E-02 Update `docs/synth.md` under `docs/synth.md#Finalization rules` ("Specification finalization (`to-review` versus `draft`)") so the multi-model auto-advance summary reads ``Next  /aw-spec-review <id6>`` instead of ``Next  /spec-review <id6>``. Leave the existing `/aw-spec-review` reference later in the same section and all non-multi-model `Next  aw specs set to-review <id6>` guidance intact.
  - Depends on: E-01
  - Expected outcome: `docs/synth.md` contains zero bare `/spec-review` tokens and matches updated specification `37jip-mej96` `R-67`.
  - Execution state: performed

### Task group 2: Update `synth_finalize.py` and `synth_engine.py` production emitters

- [x] E-03 Update all four production `Next` hint emitters in `agent_workflows/synth_finalize.py` and `agent_workflows/synth_engine.py` from `f"/spec-review {working_doc_id6}"` to `f"/aw-spec-review {working_doc_id6}"`, and pass `auto_advance` in `agent_workflows/synth_engine.py::run_findings`.
  1. In `agent_workflows/synth_finalize.py::_decide_spec_outcome`, update the `auto_advance == "multi-model"` branch (`if multi_model_ok and c_to_f_all_hold:`) from `nxt = f"/spec-review {working_doc_id6}"` to `nxt = f"/aw-spec-review {working_doc_id6}"`.
  2. In `agent_workflows/synth_finalize.py::_decide_spec_outcome`, update the single-shot `--accept-limitations` `auto_advance == "limitations"` branch (`if multi_model_ok and r64.cond_c_r63_passed:`) from `nxt = f"/spec-review {working_doc_id6}"` to `nxt = f"/aw-spec-review {working_doc_id6}"`.
  3. In `agent_workflows/synth_finalize.py::_apply_followup_accept_limitations`, update the `if can_advance:` branch from `nxt = f"/spec-review {working_doc_id6}"` to `nxt = f"/aw-spec-review {working_doc_id6}"`.
  4. In `agent_workflows/synth_engine.py::build_next_actions`, update the `elif state == "finalized-clean":` branch (`if auto_advance in ("multi-model", "limitations"):`) from `actions.append(f"/spec-review {working_doc_id6}")` to `actions.append(f"/aw-spec-review {working_doc_id6}")`.
  5. In `agent_workflows/synth_engine.py::run_findings`, pass `auto_advance=run_doc.get("auto_advance")` to `build_next_actions` (matching `agent_workflows/synth_engine.py::run_status` and `agent_workflows/synth_engine.py::_invoke_finalize_seam`) so `aw synth findings <run>` on a `finalized-clean` spec run that reached `to-review` emits `/aw-spec-review <id6>` instead of falling through to `aw specs set to-review <id6>`.
  6. Leave all other `Next` outputs unchanged (`aw specs set to-review <id6>` for `not-multi-model` and `kept-draft`, `aw synth finalize <run> --accept-limitations ...` for draft specs with unresolved limitations, the final record path for research runs, and immutable receipt replay in `agent_workflows/synth_finalize.py::_result_from_receipt` per `R-63a`).
  - Depends on: E-01
  - Expected outcome: Both `agent_workflows/synth_finalize.py` and `agent_workflows/synth_engine.py` (including `run_status` and `run_findings`) emit `/aw-spec-review <id6>` (and `Next  /aw-spec-review <id6>` in `next_display`) whenever a finalized spec reaches `to-review`, and contain zero remaining `/spec-review` strings.
  - Execution state: performed

### Task group 3: Update synth tests, add behavioral coverage, validate, and commit

- [x] E-04 Update the affected `aw synth` test suites and add direct behavioral coverage for `agent_workflows/synth_engine.py::build_next_actions`, `agent_workflows/synth_engine.py::run_status`, `agent_workflows/synth_engine.py::run_findings`, and human-mode Command-Line Interface (CLI) rendering (assert observable outputs only; do not use `inspect`, `ast`, regex, or source-file inspection).
  1. In `tests/test_synth_finalize.py`:
     - In `tests/test_synth_finalize.py::test_r63_citation_keys_and_r64_decision_matrix_fast`, update `dec_mm["next"] == "/spec-review abc123"` to `"/aw-spec-review abc123"` (also assert `dec_mm["next_display"] == "Next  /aw-spec-review abc123"`), and assert `dec_lim["next"] == "/aw-spec-review abc123"` and `dec_lim["next_display"] == "Next  /aw-spec-review abc123"` for the single-shot `--accept-limitations` path.
     - In `tests/test_synth_finalize.py::test_todo_placeholder_blocks_even_with_accept_limitations_and_clean_3model_advances`, update `res_clean.next` and `res_clean.data["next_display"]` assertions to `f"/aw-spec-review {spec_id6}"` and `f"Next  /aw-spec-review {spec_id6}"`.
     - In `tests/test_synth_finalize.py::test_soft_limitations_and_accept_limitations_rules`, update `res_co_acc.next` to `f"/aw-spec-review {fx_co['working_doc_id6']}"` and assert `res_co_acc.data["next_display"] == f"Next  /aw-spec-review {fx_co['working_doc_id6']}"`.
  2. In `tests/test_synth_engine_spec.py`:
     - In `tests/test_synth_engine_spec.py::test_attention_active_at_decision_needed_and_done_after_finalize_seam`, update `_stub_finalize` from `f"/spec-review {wdoc_id}"` to `f"/aw-spec-review {wdoc_id}"`.
     - Add a behavioral test exercising `agent_workflows/synth_engine.py::build_next_actions` for `state="finalized-clean"` and `kind="spec"` across `auto_advance` values `"multi-model"`, `"limitations"`, `"not-multi-model"`, and `"kept-draft"`, and exercising both `agent_workflows/synth_engine.py::run_status` and `agent_workflows/synth_engine.py::run_findings` on a `finalized-clean` spec run with `auto_advance="multi-model"`. Assert `next == f"/aw-spec-review {wdoc_id}"` and `next_actions == (f"/aw-spec-review {wdoc_id}",)` for `"multi-model"` and `"limitations"`, and `f"aw specs set to-review {wdoc_id}"` for `"not-multi-model"` and `"kept-draft"`.
  3. In `tests/test_synth_cli_and_protocol.py`:
     - In `tests/test_synth_cli_and_protocol.py::test_agent_protocol_outcomes_fields_json_progress_and_empty_reads`, update `_fake_fin_clean` from `"/spec-review m8kd4s"` to `"/aw-spec-review m8kd4s"`, assert `rec_fin["next"] == "/aw-spec-review m8kd4s"` and `rec_fin["next_actions"] == ["/aw-spec-review m8kd4s"]`, and assert that `agent_workflows/synth_cli.py::render_human_record` with `Term(color=False)` (or human-mode CLI output with `--no-color`, so ANSI escapes do not split the line) returns text containing `Next  /aw-spec-review m8kd4s` for that finalized record.
  - Depends on: E-03
  - Expected outcome: Every affected synth test asserts `/aw-spec-review <id6>` across finalize unit paths, end-to-end finalize paths, follow-up `--accept-limitations`, `build_next_actions`, `run_status`, `run_findings`, `--agent` JSONL output, and non-color human CLI rendering.
  - Execution state: performed

- [x] E-05 Run targeted tests, full-suite tests, type checking, repository checks, and commit all modified scope paths through `aw commit 46ter-bib29`.
  1. Run `python3 -m pytest tests/test_synth_finalize.py tests/test_synth_engine_spec.py tests/test_synth_cli_and_protocol.py tests/test_synth_e2e.py`.
  2. Run bare `python3 -m pytest` (without `-n0`, extra `-q`, or `-p no:randomly`).
  3. Run `python3 -m mypy agent_workflows`, `aw specs check 37jip-mej96`, `aw check --agent`, `aw check citations`, `aw attention --check`, and `aw sanitize --agent`.
  4. Verify `git diff --cached --name-only` contains zero unrelated staged files, then commit the modified scope paths through `aw commit 46ter-bib29 -- <modified scope paths>`.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: Targeted suites, full pytest suite, `mypy`, `aw specs check`, `aw check`, `aw check citations`, `aw attention --check`, and `aw sanitize` all pass with exit code 0, and only this plan's declared scope paths are committed cleanly.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Decision D178 (`DECISIONS.md` "D178. Public slash-command syntax is `/aw-<verb>` only; remove the unreleased `/aw` dispatcher", 2026-12-08, closing backlog `50gov-zib19`) replaced all 25 bare `/<verb>` slash commands with prefixed `/aw-<verb>` commands and removed the unreleased `/aw <verb>` dispatcher.
- Specification `37jip-mej96` (`.aw/records/specs/implementing/20261024-specflow-30-37jip-mej96-synth-merged.spec.md`, status `implementing`) was authored on 2026-10-24 and reviewed on 2026-11-07, before Decision D178. Its `R-67` (`### 4.8 Finalization and lifecycle`), `AC-69` (`## 9. Requirement-to-acceptance matrix`), `### 7.7 Spec flow` diagram, `#### 12.3.2` transcript, and five prose/table mentions still name `/spec-review`.
- `agent_workflows/synth_finalize.py` emits `/spec-review <id6>` in three places: `agent_workflows/synth_finalize.py::_decide_spec_outcome` (`auto_advance == "multi-model"` and single-shot `auto_advance == "limitations"`) and `agent_workflows/synth_finalize.py::_apply_followup_accept_limitations` (`can_advance` follow-up `--accept-limitations`).
- `agent_workflows/synth_engine.py::build_next_actions` emits `/spec-review <id6>` in one place (`state == "finalized-clean"` when `kind == "spec"` and `auto_advance in ("multi-model", "limitations")`), which `agent_workflows/synth_engine.py::run_status`, `agent_workflows/synth_engine.py::_invoke_finalize_seam`, and `agent_workflows/synth_engine.py::run_findings` call when reporting a finalized spec run. `run_findings` currently omits `auto_advance=run_doc.get("auto_advance")`, causing it to fall through to `aw specs set to-review <id6>` on finalized multi-model specs; `E-03` aligns `run_findings` with `run_status` and `_invoke_finalize_seam`.
- `agent_workflows/synth_cli.py::render_human_record` does not hardcode `/spec-review`; it formats `record["next_actions"]` or `record["next"]` through `term.format_next_action(act)`, so updating `synth_finalize.py` and `synth_engine.py` updates both human CLI output and `--agent` JSONL output automatically.
- `docs/synth.md` already uses `/aw-spec-review` in its review-tree separation paragraph under `docs/synth.md#Finalization rules` ("Specification finalization (`to-review` versus `draft`)"), while the opening sentence of that same subsection still prints `Next  /spec-review <id6>`.
- Spec metadata lives in `.aw/records/meta/37jip-mej96.jsonl` (never hand-edited); recording a spec amendment note uses `aw specs note 37jip-mej96 --message "..."`, and `.aw/records/plans/README.md` recommends the status-agnostic glob `.aw/records/specs/**/20261024-specflow-30-37jip-mej96-synth-merged.spec.md` in `scope_paths` so the declaration survives if `37jip-mej96` transitions from `implementing` to `implemented` before execution.
- Behavioral test rule (`GEMINI.md` Rule 6): tests must assert observable outputs, exit codes, and side effects rather than inspecting Python source files with `inspect`, `ast`, regex, or line counting.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | Medium | Low | Spec / Contract | Specification `37jip-mej96` still specifies `Next  /spec-review <spec-id6>` in `R-67` and `AC-69` and uses bare `/spec-review` in seven other sections, contradicting Decision D178. |
| F-02 | Medium | Low | Runtime / User Experience | `agent_workflows/synth_finalize.py::_decide_spec_outcome`, `agent_workflows/synth_finalize.py::_apply_followup_accept_limitations`, and `agent_workflows/synth_engine.py::build_next_actions` emit `/spec-review <id6>`, which no longer exists in host slash-command menus after Decision D178, and `agent_workflows/synth_engine.py::run_findings` omits `auto_advance` when calling `build_next_actions` on finalized runs. |
| F-03 | Low | Low | Documentation | `docs/synth.md#Finalization rules` ("Specification finalization (`to-review` versus `draft`)") is internally inconsistent: its first sentence documents `Next  /spec-review <id6>` while a later paragraph in the same subsection names `/aw-spec-review`. |
| F-04 | Low | Low | Quality Assurance | `tests/test_synth_finalize.py`, `tests/test_synth_engine_spec.py`, and `tests/test_synth_cli_and_protocol.py` still assert or stub `/spec-review`, and no existing test directly exercises `agent_workflows/synth_engine.py::build_next_actions`, `run_status`, or `run_findings` for `finalized-clean` spec runs with `auto_advance` set to `"multi-model"` or `"limitations"`. |

## Proposed changes (ordered, validatable)

### Artifact and component alignment

```mermaid
erDiagram
    DECISION_D178 ||--|| SPEC_37JIP_MEJ96 : "governs slash syntax in"
    SPEC_37JIP_MEJ96 ||--|| DOCS_SYNTH_MD : "documented by"
    SPEC_37JIP_MEJ96 ||--|| SYNTH_FINALIZE_PY : "implemented by"
    SPEC_37JIP_MEJ96 ||--|| SYNTH_ENGINE_PY : "implemented by"
    SYNTH_FINALIZE_PY ||--o{ SYNTH_TESTS : "verified by"
    SYNTH_ENGINE_PY ||--o{ SYNTH_TESTS : "verified by"
```

### Finalized specification `Next` hint selection flow

```mermaid
flowchart TD
    Fin["synth_finalize or synth_engine.build_next_actions"] --> State{"Spec finalized to-review?"}
    State -->|Yes: auto_advance is multi-model or limitations| ReviewHint["Emit /aw-spec-review <id6> and Next  /aw-spec-review <id6>"]
    State -->|No: clean not-multi-model or kept-draft| SetHint["Emit aw specs set to-review <id6>"]
    State -->|No: finalized-with-limitations| LimHint["Emit aw synth finalize <run> --accept-limitations <text> --by-human --apply"]
    ReviewHint --> Cli["synth_cli.render_human_record and --agent JSONL output"]
```

1. **Specification `37jip-mej96` (`E-01`, Remediation Risk: Low):** Replace all nine bare `/spec-review` references with `/aw-spec-review`, append an audit note via `aw specs note 37jip-mej96`, and validate with `aw specs check 37jip-mej96`.
2. **`docs/synth.md` (`E-02`, Remediation Risk: Low):** Update `Next  /spec-review <id6>` to `Next  /aw-spec-review <id6>` under `docs/synth.md#Finalization rules` ("Specification finalization (`to-review` versus `draft`)").
3. **`agent_workflows/synth_finalize.py` and `agent_workflows/synth_engine.py` (`E-03`, Remediation Risk: Low):** Update all four production `Next` hint emitters (`_decide_spec_outcome` multi-model, `_decide_spec_outcome` single-shot `--accept-limitations`, `_apply_followup_accept_limitations`, and `build_next_actions`) to emit `f"/aw-spec-review {working_doc_id6}"`, and pass `auto_advance=run_doc.get("auto_advance")` in `agent_workflows/synth_engine.py::run_findings`.
4. **Synth test suites (`E-04`, Remediation Risk: Low):** Update existing assertions and stubs in `tests/test_synth_finalize.py`, `tests/test_synth_engine_spec.py`, and `tests/test_synth_cli_and_protocol.py` to `/aw-spec-review`, and add behavioral assertions covering single-shot `--accept-limitations`, `build_next_actions`, `run_status`, `run_findings`, and non-color `render_human_record` (`Term(color=False)` or `--no-color`).
5. **Validation and commit (`E-05`, Remediation Risk: Low):** Run targeted synth tests, bare `python3 -m pytest`, `mypy`, `aw specs check`, `aw check`, `aw check citations`, `aw attention --check`, and `aw sanitize`, then commit path-scoped through `aw commit 46ter-bib29`.

## Deferred / out of scope (with reason)

- Non-synth legacy `/spec-review` parsers, redaction guards, and containment allowlists (`agent_workflows/plan_readiness.py`, `agent_workflows/lane_containment.py`, `agent_workflows/agy_clean_sessions.py`, `agent_workflows/render_stream.py`, and historical review-record fixtures under `tests/`): intentionally preserved because they recognize historical pre-D178 workflow history lines, session logs, and slash-command redaction tokens, and fall outside backlog `50vas-ric52`.
  - Carrier-Declined: Legacy history-line parsers and redaction guards intentionally retain compatibility with pre-D178 recorded artifacts and are not user-facing Next hints emitted by aw synth.
- Rewriting previously persisted `receipt.json` files on disk via `agent_workflows/synth_finalize.py::_result_from_receipt`: declined because specification `37jip-mej96` `R-63a` requires receipt replay to return the stored receipt verbatim without mutating historical finalized runs.
  - Carrier-Declined: Historical receipt replay is immutable by design under specification 37jip-mej96 R-63a; all newly finalized runs and follow-up --accept-limitations transitions emit /aw-spec-review <id6>.

## Scope check

- Over-scope: none. Every declared scope path is named by backlog `50vas-ric52` (specification `37jip-mej96` plus its owner-verb metadata log `.aw/records/meta/37jip-mej96.jsonl`, `agent_workflows/synth_finalize.py`, `agent_workflows/synth_engine.py`, `docs/synth.md`, and the three synth test files containing `/spec-review` assertions or stubs).
- Under-scope: none. Exhaustive repository search across `agent_workflows/synth*.py`, `agent_workflows/data/`, `docs/synth.md`, `tests/test_synth*.py`, and specification `37jip-mej96` confirmed these are the exact four production emit sites, one doc site, nine spec sites, and three affected test files (`agent_workflows/synth_cli.py` forwards `result.next` / `result.next_actions` without hardcoding `/spec-review`, and `tests/test_synth_e2e.py` contains zero `/spec-review` strings).

## Required tests / validation

- Spec check: `aw specs check 37jip-mej96` (`V-01`, `V-05`).
- Targeted synth suites: `python3 -m pytest tests/test_synth_finalize.py tests/test_synth_engine_spec.py tests/test_synth_cli_and_protocol.py tests/test_synth_e2e.py` (`V-03`, `V-04`, `V-05`).
- Bare core test suite: `python3 -m pytest` (without `-n0`, extra `-q`, or `-p no:randomly`) (`V-05`).
- Static and repository checks: `python3 -m mypy agent_workflows`, `aw check --agent`, `aw check citations`, `aw attention --check`, and `aw sanitize --agent` (`V-05`).

## Spec / documentation sync

- Specification `37jip-mej96` (`.aw/records/specs/**/20261024-specflow-30-37jip-mej96-synth-merged.spec.md`) is updated in `E-01` with an `aw specs note` audit entry in `.aw/records/meta/37jip-mej96.jsonl`.
- User guide `docs/synth.md` (`docs/synth.md#Finalization rules`, subsection "Specification finalization (`to-review` versus `draft`)") is updated in `E-02`.

## Open questions

No open questions. Decision D178 (`DECISIONS.md` "D178. Public slash-command syntax is `/aw-<verb>` only; remove the unreleased `/aw` dispatcher") and backlog item `50vas-ric52` completely determine the required `/aw-spec-review <id6>` syntax and every target file without requiring human input.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste (a) `grep -n "/spec-review" <resolved 37jip-mej96 path>` output confirming zero matches (exit 1), (b) `git diff -- <resolved 37jip-mej96 path>` showing all nine `/aw-spec-review` updates including `R-67`, `AC-69`, the Section `7.7` diagram node, and the Section `12.3.2` transcript, (c) `aw show 37jip-mej96 --history` tail showing the new `aw specs note` entry, and (d) `aw specs check 37jip-mej96` output confirming exit code 0.
  - Observed evidence:
    - (a) `grep -n "/spec-review" .aw/records/specs/implementing/20261024-specflow-30-37jip-mej96-synth-merged.spec.md`: no output, `exit=1`.
    - (b) `git diff -- .aw/records/specs/implementing/20261024-specflow-30-37jip-mej96-synth-merged.spec.md` (9 hunks, +9/-9):
      ```diff
      @@ -79,7 +79,7 @@
      -6. The engine finalizes: it runs deterministic checks and hands the spec to `/spec-review`, or it completes the research report.
      +6. The engine finalizes: it runs deterministic checks and hands the spec to `/aw-spec-review`, or it completes the research report.
      @@ -89,7 +89,7 @@
      -3. Refinement findings for `60tad-deg11` were written as review records (`20261024-specflow-04-94mud-rif85-...review.md`). `review_findings.review_attestation_missing(<repo>, "60tad-deg11")` returns `None` today (re-checked 2026-11-07), so these records already satisfy the `to-review -> reviewed` evidence check without a `/spec-review` (`14tek-feh52` V-10). The tooling must prevent this hazard (R-62).
      +3. Refinement findings for `60tad-deg11` were written as review records (`20261024-specflow-04-94mud-rif85-...review.md`). `review_findings.review_attestation_missing(<repo>, "60tad-deg11")` returns `None` today (re-checked 2026-11-07), so these records already satisfy the `to-review -> reviewed` evidence check without a `/aw-spec-review` (`14tek-feh52` V-10). The tooling must prevent this hazard (R-62).
      @@ -101,7 +101,7 @@
      -| `/spec-review` | The existing downstream review workflow. Out of scope, except that this workflow must not imitate it. |
      +| `/aw-spec-review` | The existing downstream review workflow. Out of scope, except that this workflow must not imitate it. |
      @@ -644,7 +644,7 @@
      -- R-67: Finalize MUST print `Next  /spec-review <spec-id6>` for a spec at `to-review`; `Next  aw specs set to-review <spec-id6>` for a clean run that is not multi-model; otherwise the blocking list and `aw synth finalize <run> --accept-limitations ... --by-human`. For research it MUST print the final record path.
      +- R-67: Finalize MUST print `Next  /aw-spec-review <spec-id6>` for a spec at `to-review`; `Next  aw specs set to-review <spec-id6>` for a clean run that is not multi-model; otherwise the blocking list and `aw synth finalize <run> --accept-limitations ... --by-human`. For research it MUST print the final record path.
      @@ -1276,7 +1276,7 @@
      -The 24 existing `specflow` refinement files under `reviews/` (subject `60tad-deg11`) are migrated by MS as `refinement` events. Until the MS cutover, `aw specs set reviewed 60tad-deg11` would pass without a `/spec-review` (Section 1.2 problem 3). This spec does not move `60tad-deg11` toward `reviewed`; it supersedes it (Section 10.5).
      +The 24 existing `specflow` refinement files under `reviews/` (subject `60tad-deg11`) are migrated by MS as `refinement` events. Until the MS cutover, `aw specs set reviewed 60tad-deg11` would pass without a `/aw-spec-review` (Section 1.2 problem 3). This spec does not move `60tad-deg11` toward `reviewed`; it supersedes it (Section 10.5).
      @@ -1476,7 +1476,7 @@
      -    TR --> HAND["Next: /spec-review"]
      +    TR --> HAND["Next: /aw-spec-review"]
      @@ -1630,7 +1630,7 @@
      -| AC-69 | R-65, R-67 | The final spec's `## Synthesis provenance` names the run id, matrix id6, each candidate id6 with its ACE, model token, identity class, and isolation label, and the assurance. Finalize prints `Next  /spec-review <id6>` exactly when the spec is `to-review`. |
      +| AC-69 | R-65, R-67 | The final spec's `## Synthesis provenance` names the run id, matrix id6, each candidate id6 with its ACE, model token, identity class, and isolation label, and the assurance. Finalize prints `Next  /aw-spec-review <id6>` exactly when the spec is `to-review`. |
      @@ -1672,7 +1672,7 @@
      -| Quotes check passes but the rationale is wrong | high | weak synthesis | No mechanical check. The matrix makes the rationale reviewable; `/spec-review` remains the gate. |
      +| Quotes check passes but the rationale is wrong | high | weak synthesis | No mechanical check. The matrix makes the rationale reviewable; `/aw-spec-review` remains the gate. |
      @@ -1983,7 +1983,7 @@
      -Next  /spec-review h4ty6e
      +Next  /aw-spec-review h4ty6e
      ```
    - (c) `aw show 37jip-mej96 --history` tail:
      `13  2026-12-24T00:03:08.815694+00:00  note        aw specs  Align /spec-review references and R-67/AC-69 Next hint to /aw-spec-review per Decision D178 (plan 46ter-bib29, backlog 50vas-ric52)`
    - (d) `aw specs check 37jip-mej96`: `aw specs check: all specs conform. 1 specs checked.` (`exit=0`).
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: Paste (a) `git diff -- docs/synth.md` showing `Next  /spec-review <id6>` changed to `Next  /aw-spec-review <id6>`, and (b) `grep -n "/spec-review" docs/synth.md` confirming zero matches (exit 1).
  - Observed evidence:
    - (a) `git diff -- docs/synth.md`:
      ```diff
      @@ -252,7 +252,7 @@
      -A finalized specification moves to `to-review` automatically (`auto_advance: multi-model`, exit 0, `Next  /spec-review <id6>`) only when every condition holds:
      +A finalized specification moves to `to-review` automatically (`auto_advance: multi-model`, exit 0, `Next  /aw-spec-review <id6>`) only when every condition holds:
      ```
    - (b) `grep -n "/spec-review" docs/synth.md`: no output, `exit=1`.
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: Paste (a) `git diff -- agent_workflows/synth_finalize.py agent_workflows/synth_engine.py` confirming all four emitters now produce `f"/aw-spec-review {working_doc_id6}"` and `agent_workflows/synth_engine.py::run_findings` passes `auto_advance=run_doc.get("auto_advance")` to `build_next_actions`, and (b) `grep -n "/spec-review" agent_workflows/synth_finalize.py agent_workflows/synth_engine.py` confirming zero matches (exit 1).
  - Observed evidence:
    - (a) `git diff -- agent_workflows/synth_finalize.py agent_workflows/synth_engine.py`:
      ```diff
      diff --git a/agent_workflows/synth_engine.py b/agent_workflows/synth_engine.py
      @@ -437,7 +437,7 @@ def build_next_actions(
       -                actions.append(f"/spec-review {working_doc_id6}")
       +                actions.append(f"/aw-spec-review {working_doc_id6}")
      @@ -8924,6 +8924,7 @@ def run_findings(
               has_working_doc=bool(run_doc.get("working_doc_id6")),
      +        auto_advance=run_doc.get("auto_advance"),
      diff --git a/agent_workflows/synth_finalize.py b/agent_workflows/synth_finalize.py
      @@ -1673,7 +1673,7 @@ def _decide_spec_outcome(
      -        nxt = f"/spec-review {working_doc_id6}"
      +        nxt = f"/aw-spec-review {working_doc_id6}"
      @@ -1705,7 +1705,7 @@ def _decide_spec_outcome(
      -            nxt = f"/spec-review {working_doc_id6}"
      +            nxt = f"/aw-spec-review {working_doc_id6}"
      @@ -2569,7 +2569,7 @@ def _apply_followup_accept_limitations(
      -        nxt = f"/spec-review {working_doc_id6}"
      +        nxt = f"/aw-spec-review {working_doc_id6}"
      ```
    - (b) `grep -n "/spec-review" agent_workflows/synth_finalize.py agent_workflows/synth_engine.py`: no output, `exit=1`.
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: Paste (a) `grep -n "/spec-review" tests/test_synth*.py` confirming zero matches (exit 1), and (b) pytest output from `python3 -m pytest tests/test_synth_finalize.py tests/test_synth_engine_spec.py tests/test_synth_cli_and_protocol.py` confirming all updated and newly added behavioral tests pass with zero failures or skips (covering `_decide_spec_outcome` `multi-model` and `limitations`, clean 3-model `run_finalize`, follow-up `--accept-limitations`, `build_next_actions`, `run_status`, `run_findings`, `--agent` JSONL output, and non-color `render_human_record`).
  - Observed evidence:
    - (a) `grep -n "/spec-review" tests/test_synth*.py`: no output, `exit=1`.
    - (b) `python3 -m pytest tests/test_synth_finalize.py tests/test_synth_engine_spec.py tests/test_synth_cli_and_protocol.py`:
      ```text
      ..........................................                               [100%]
      ============================== SLOW TESTS REPORT ===============================
      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      42 passed in 22.86s
      ```
      Exit code: `0` (0 failures, 0 skips).
  - Result: pass
- [ ] V-05 validates E-05
  - Required evidence: Paste actual command outputs from: (a) `python3 -m pytest tests/test_synth_finalize.py tests/test_synth_engine_spec.py tests/test_synth_cli_and_protocol.py tests/test_synth_e2e.py` (0 failures); (b) bare `python3 -m pytest` (exit 0, 0 failures); (c) `python3 -m mypy agent_workflows` (0 issues); (d) `aw specs check 37jip-mej96` (exit 0), `aw check --agent` (exit 0, `outcome: "conforms"`, and `findings_by_severity` with `error: 0` and `warning: 0`; advisory `info` items allowed), `aw check citations` (exit 0), `aw attention --check` (exit 0), and `aw sanitize --agent` (`outcome: clean`, `findings: 0`); and (e) `git show --stat HEAD` and `git status --short` confirming only the declared scope paths were committed through `aw commit 46ter-bib29` with a clean working tree.
  - Observed evidence:
    - (a) `python3 -m pytest tests/test_synth_finalize.py tests/test_synth_engine_spec.py tests/test_synth_cli_and_protocol.py tests/test_synth_e2e.py` (exit `0`):
      ```text
      ....................................................                     [100%]
      ============================== SLOW TESTS REPORT ===============================
      WARNING: 1 test(s) exceeded 2s and are not listed in tests/slow_allowlist.txt:
          2.02s  tests/test_synth_e2e.py::test_e2e_scenario5_multi_backend_placements_and_post_delete_provenance[repository]
      52 passed in 25.00s
      ```
    - (b) Bare `python3 -m pytest` (exit `1` — BLOCKED by an outside repository-wide condition: all 3,907 core-tier tests passed with 0 failures, but `conftest.py::pytest_sessionfinish` exited 1 because the repository-wide 3,907-test core tier took 110.32s against the 30.00s wall-time budget on 6 xdist workers with host 1-minute load average 3.79 on 12 CPUs; all 6 `@pytest.mark.core` tests across the three modified synth test files total 1.44s call time with max 0.46s, and none of the top 10 slowest core tests are synth tests):
      ```text
      ================================ CORE TIER BUDGET EXCEEDED ================================
      Core tier wall time: 110.32s exceeded budget of 30.00s.
      Host 1-minute load average: 3.79 on 12 CPUs
      Top 10 slowest core tests:
         1.   1.23s  tests/test_instrdiscovery_install_upgrade.py::test_uninstall_strips_only_managed_block_and_leaves_user_bytes_identical
         2.   1.17s  tests/test_core_smoke.py::test_smoke_host_capabilities_json
         3.   0.95s  tests/test_run_index_performance.py::test_cold_build_vs_warm_noop_refresh_latency_and_zero_load_state
         4.   0.95s  tests/test_instrdiscovery_install_upgrade.py::test_repeat_unchanged_install_produces_zero_diffs_and_zero_warnings
         5.   0.90s  tests/test_oc_runipd.py::SelectorFlagRegistrationTests::test_cli_forwarders_oc_and_agy_run_and_oc_review_freeze_filtered_queue
         6.   0.80s  tests/test_records_readme_pointers.py::test_install_into_repo_emits_read_tree_readme_pointers_and_templates
         7.   0.73s  tests/test_install_id10_default.py::test_aw_install_fresh_repo_stamps_id10_and_mints_id10_artifacts
         8.   0.70s  tests/test_core_tier_selection.py::test_budget_exceeded_enforced_fails
         9.   0.65s  tests/test_core_tier_selection.py::test_budget_exceeded_enforce_zero_warns
        10.   0.62s  tests/test_instrdiscovery_packaging_layouts.py::test_clean_delta_install_zero_target_writes_and_complete_home_bundle
      ===========================================================================================
      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      3907 passed, 1 skipped, 7 warnings in 110.32s (0:01:50)
      ```
    - (c) `python3 -m mypy agent_workflows` (exit `0`):
      `Success: no issues found in 266 source files`
    - (d) Repository checks (all exit `0`):
      - `aw specs check 37jip-mej96`: `aw specs check: all specs conform. 1 specs checked.` (`exit=0`)
      - `aw check --agent`: `{"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"conforms","exit":0,"verified":true,"complete":true,"target":"all","findings":48,"findings_by_severity":{"error":0,"warning":0,"info":48},...}` (`exit=0`)
      - `aw check citations`: `4 unresolved citation(s) across 7 file(s) (842 checked; advisory only)` (all 4 in unrelated `20261207-askmerequired-05-41jud-vog96-...ipd.md`; `exit=0`)
      - `aw attention --check`: `aw attention --check: the view is valid. 4147 items checked, 0 violations.` (`exit=0`)
      - `aw sanitize --agent`: `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12707,"findings":0,"evidence":["leak-scan"],"next":null}` (`exit=0`)
    - (e) `aw commit 46ter-bib29` committed `1f830bf59b2145642df51e406fba35b587cae7ff` with only the 8 declared scope paths:
      ```text
      .aw/records/meta/37jip-mej96.jsonl                 |   1 +
      ...24-specflow-30-37jip-mej96-synth-merged.spec.md |  18 ++--
      agent_workflows/synth_engine.py                    |   3 +-
      agent_workflows/synth_finalize.py                  |   6 +-
      docs/synth.md                                      |   2 +-
      tests/test_synth_cli_and_protocol.py               |  17 +++-
      tests/test_synth_engine_spec.py                    | 101 ++++++++++++++++++++-
      tests/test_synth_finalize.py                       |  20 +++-
      8 files changed, 145 insertions(+), 23 deletions(-)
      ```
      `git status --short` after commit: empty (clean working tree).
  - Result: blocked


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 46ter-bib29 --by-human --message "<reason>"`) are required before execution.

Execution contract:
1. Open questions: none blocking.
2. Scope fence: declared `scope_paths` (inspect with `aw show 46ter-bib29`) are `.aw/records/specs/**/20261024-specflow-30-37jip-mej96-synth-merged.spec.md`, `.aw/records/meta/37jip-mej96.jsonl`, `agent_workflows/synth_finalize.py`, `agent_workflows/synth_engine.py`, `docs/synth.md`, `tests/test_synth_finalize.py`, `tests/test_synth_engine_spec.py`, and `tests/test_synth_cli_and_protocol.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it with `--scope-reason` at finalize, and acknowledge any declared-but-unmodified path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs for every `V-*` item; never claim tests or checks passed without running them and pasting their output.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, inspect `git diff --cached --name-only` before committing, commit only this plan's modified paths through `aw commit 46ter-bib29 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 46ter-bib29 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
