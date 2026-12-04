---
id: 99gqto
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/99gqto.jsonl; use `aw show 99gqto`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add dual-format artifact ID support to prompt, research, set-record, status, and meta CLI readers

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

Read, indexing, selector-matching, status-transition, and metadata-repair paths across `prompts.py`, `prompts_index.py`, `research_cmd.py`, `research_index.py`, `set_records.py`, `status_set.py`, and `meta_cli.py` still reject the current `MNCuVCu-CuVCuMN` artifact ID format (where `M` is an ASCII digit in `1-9`, `N` is an ASCII digit in `0-9`, `Cu` is a lowercase ASCII consonant excluding `l` (`bcdfghjkmnpqrstvwxyz`), and `V` is a lowercase ASCII vowel (`aeiou`), for example `43bim-tox82`, spec `2aqq1c` R1) via six-character `ID6_RE` / `is_valid_id6` guards.

## Scope

Update read and selector/validation sites in `agent_workflows/prompts.py` (`_existing_id6s` only), `agent_workflows/prompts_index.py`, `agent_workflows/research_cmd.py` (`_resolved_research_id6` only), `agent_workflows/research_index.py`, `agent_workflows/set_records.py` (`new_walkthrough` target lookup only), `agent_workflows/status_set.py`, and `agent_workflows/meta_cli.py` to use `artifact_core` dual-format helpers, with behavioral core tests in `tests/test_artifact_id_tree_readers.py` (8 work files). EXCLUDES minting in `prompts.py`, `research_cmd.py`, and `set_records.py` (owned by Order 15 `s2hrcv`), and rename/CLI/hook/diagnostic readers (`cwo5ru`).

## Goal

Ensure prompt, research, walkthrough/roadmap, `aw set`, and `aw check meta` / `aw meta repair` read and selector paths handle both `MNCuVCu-CuVCuMN` (`43bim-tox82`, including compact `43BIMTOX82` selector lookups) and legacy six-character (`[0-9a-z]{6}`) artifact IDs cleanly (spec `2aqq1c` R1, R4.1, R4.3, R5.1-R5.3, AC-1, AC-2).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Dual-format prompt, research, set-record, status, and meta CLI readers

- [ ] E-01 Update read/index/lookup sites in `agent_workflows/prompts.py`, `agent_workflows/prompts_index.py`, `agent_workflows/research_cmd.py`, `agent_workflows/research_index.py`, and `agent_workflows/set_records.py` (spec `2aqq1c` R1, R5.1-R5.3, AC-1):
  - `agent_workflows/prompts.py`: switch `core.ID6_RE.fullmatch` in `_existing_id6s` (line 171) to `core.is_valid_artifact_id` (leave `run_new` minting for `s2hrcv`).
  - `agent_workflows/prompts_index.py`: switch `_core.is_valid_id6` in `_scan_prompts_with_states` (line 169) to `_core.is_valid_artifact_id`.
  - `agent_workflows/research_cmd.py`: switch `R.is_valid_id6` in `_resolved_research_id6` (line 870) to `artifact_core.is_valid_artifact_id` (leave `generate_id6`/`_mint_research_id6`/`_mk` minting for `s2hrcv`).
  - `agent_workflows/research_index.py`: switch `R.is_valid_id6` in `_state_to_frontmatter` (line 278) to `artifact_core.is_valid_artifact_id`.
  - `agent_workflows/set_records.py`: switch `_core.ID6_RE.fullmatch` in `new_walkthrough` (line 656) to `_core.is_valid_artifact_id` (leave `write_walkthrough`/`promote_question_to_backlog` minting for `s2hrcv`).
  - Depends on: none
  - Expected outcome: Prompt scanning, research indexing/resolution, and walkthrough target validation accept `43bim-tox82` and legacy `id6` records while rejecting malformed IDs.
  - Execution state: pending

- [ ] E-02 Update selector and metadata-repair ID matching in `agent_workflows/status_set.py` and `agent_workflows/meta_cli.py` (spec `2aqq1c` R1, R4.1, R5.1-R5.3, AC-1, AC-2):
  - `agent_workflows/status_set.py`: in `match_selector` (line 700), replace `_core.ID6_RE.match(tok)` with `artifact_core.normalize_artifact_id_lookup(tok)` / `_core.is_valid_artifact_id` so canonical `43bim-tox82` and compact `43BIMTOX82` match cleanly; in `_prepare_status_change` (line 1789), switch `_core.ID6_RE.fullmatch(rec.id6)` to `_core.is_valid_artifact_id(rec.id6)`.
  - `agent_workflows/meta_cli.py`: in `resolve_selector` (line 117) and `meta_repair` (line 1790), replace `_core.ID6_RE.fullmatch(tok)` with `artifact_core.normalize_artifact_id_lookup(tok)` / `_core.is_valid_artifact_id` so `aw meta repair 43bim-tox82` and `aw meta repair 43BIMTOX82` resolve cleanly while malformed selectors fail.
  - Depends on: E-01
  - Expected outcome: `aw set` status transitions and `aw check meta` / `aw meta repair` accept canonical and compact `MNCuVCu-CuVCuMN` selectors alongside legacy `id6` selectors.
  - Execution state: pending

- [ ] E-03 Add behavioral core tests in `tests/test_artifact_id_tree_readers.py` (`pytestmark = pytest.mark.core`, fast in-process, zero `inspect`/`ast` checks per `GUIDING_PRINCIPLES.md` P16) exercising `43bim-tox82` (including compact `43BIMTOX82` selector lookups), legacy `id6`, and malformed-ID rejections across the seven updated reader modules (`prompts`, `prompts_index`, `research_cmd`, `research_index`, `set_records`, `status_set`, and `meta_cli`) (spec `2aqq1c` R1, R4.1, R5.1-R5.3, AC-1, AC-2).
  - Depends on: E-02
  - Expected outcome: All tests in `tests/test_artifact_id_tree_readers.py` pass deterministically under the `core` tier.
  - Execution state: pending

- [ ] E-04 Run static, leak, targeted pytest, and full core-suite verification across the declared work `scope_paths`: `ruff check` and `ruff format --check` on the 8 work files, `python3 -m mypy agent_workflows`, `aw check-local-leaks`, the targeted pytest suite in `## Required tests / validation`, and bare `python3 -m pytest` (spec `2aqq1c` AC-1, AC-2).
  - Depends on: E-03
  - Expected outcome: Static checks, leak checks, targeted prompt/research/status/meta tests, and the core pytest suite pass cleanly.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `prompts.py`, `research_cmd.py`, and `set_records.py` separate read/index paths (updated here) from minting paths (updated in Order 15 `s2hrcv`).
- `status_set.match_selector` and `meta_cli.resolve_selector` / `meta_repair` are explicit user lookup boundaries under spec `2aqq1c` R4.1 and should normalize compact `43BIMTOX82` to canonical `43bim-tox82`.

## Findings

| Finding | Evidence | Impact on this plan |
| --- | --- | --- |
| Seven prompt/research/set-record/status/meta modules reject `id10` on read and selector resolution | `prompts._existing_id6s`, `prompts_index._scan_prompts_with_states`, `research_cmd._resolved_research_id6`, `research_index._state_to_frontmatter`, `set_records.new_walkthrough`, `status_set.match_selector`, `meta_cli.resolve_selector` | Switch read/selector sites to `artifact_core` dual-format helpers while preserving minting for `s2hrcv` |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    A["prompts, prompts_index, research_cmd, research_index, set_records: dual-format read sites"] --> B["status_set & meta_cli: dual-format selector normalization and repair"]
    B --> C["tests/test_artifact_id_tree_readers.py: mixed-format behavioral core tests"]
    C --> D["Validation: ruff, mypy, check-local-leaks, targeted pytest, bare pytest"]
```

1. Switch six-character read/index guards in `prompts.py`, `prompts_index.py`, `research_cmd.py`, `research_index.py`, and `set_records.py` to `artifact_core.is_valid_artifact_id`.
2. Update `status_set.py` and `meta_cli.py` to accept canonical and compact `MNCuVCu-CuVCuMN` selectors alongside legacy `id6`.
3. Add `tests/test_artifact_id_tree_readers.py` and run static, leak, targeted, and core-suite validation.

## Deferred / out of scope (with reason)

- Rename/CLI read sites, pre-commit hooks, and doctor/production checks: owned by Order 10 (`cwo5ru`).
  - Carrier: cwo5ru
- Prompt, research, and set-record minting: owned by Order 15 (`s2hrcv`).
  - Carrier: s2hrcv

## Scope check

- Over-scope: none. Bounded to 8 work files (7 production modules + 1 test file); issuance remains legacy `id6`.
- Under-scope: none. All read and selector sites across these seven modules are covered.

## Required tests / validation

- `python3 -m pytest -v tests/test_artifact_id_tree_readers.py tests/test_prompts_new.py tests/test_prompts_index.py tests/test_research_cmd_create.py tests/test_status_set.py tests/test_check_meta.py tests/test_meta_repair_cli.py`
- `ruff check` and `ruff format --check` on `agent_workflows/prompts.py`, `agent_workflows/prompts_index.py`, `agent_workflows/research_cmd.py`, `agent_workflows/research_index.py`, `agent_workflows/set_records.py`, `agent_workflows/status_set.py`, `agent_workflows/meta_cli.py`, and `tests/test_artifact_id_tree_readers.py`
- `python3 -m mypy agent_workflows`
- `aw check-local-leaks`
- Bare `python3 -m pytest`

## Spec / documentation sync

- Spec and CLI help updates are owned by Order 16 (`lgh4yc`).

## Open questions

None blocking.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result (which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste passing output from `python3 -m pytest -v tests/test_prompts_new.py tests/test_prompts_index.py tests/test_research_cmd_create.py` plus test nodes in `tests/test_artifact_id_tree_readers.py` proving `prompts._existing_id6s`, `prompts_index`, `research_cmd._resolved_research_id6`, `research_index`, and `set_records.new_walkthrough` accept `43bim-tox82` and legacy `id6` while rejecting malformed IDs (spec `2aqq1c` R1, R5.1-R5.3, AC-1).
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste passing output from `python3 -m pytest -v tests/test_status_set.py tests/test_check_meta.py tests/test_meta_repair_cli.py` plus test nodes in `tests/test_artifact_id_tree_readers.py` proving `status_set` and `meta_cli` accept canonical `43bim-tox82`, compact `43BIMTOX82`, and legacy `id6` while rejecting malformed selectors (spec `2aqq1c` R1, R4.1, R5.1-R5.3, AC-1, AC-2).
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `python3 -m pytest -v tests/test_artifact_id_tree_readers.py` showing every test node PASSED (0 failed) under `@pytest.mark.core` (spec `2aqq1c` AC-1, AC-2), and `rg -n "^(import|from) (inspect|ast)\b" tests/test_artifact_id_tree_readers.py` returning exit 1.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste passing output of `ruff check` and `ruff format --check` on all 8 work files, `python3 -m mypy agent_workflows`, `aw check-local-leaks`, the targeted pytest pass, and the summary line of bare `python3 -m pytest` (spec `2aqq1c` AC-1, AC-2).
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:
1. **Approval & prerequisite gate:** Execute only after human approval (`status: approved`), governing spec `2aqq1c` approval, and `executed:lqmca6` reached `executed` on disk.
2. **Scope fence:** Limit all edits to declared `scope_paths` (recorded in `.aw/records/meta/99gqto.jsonl`, inspected with `aw show 99gqto`). Any necessary extra path or omitted declared path must be justified via `--scope-reason` / `--scope-ack` at finalize time.
3. **Validation honesty (hard MUST):** Paste actual post-final-edit command output into every `V-01..V-04` `Observed evidence:` field after re-running every required check. Never mark a `V-*` item `pass` from memory or before the final edit.
4. **Isolation, commit, and push hygiene:** Do all editing, test runs, and commits inside an isolated git worktree (never edit directly on `main`). Commit only modified paths through `aw commit 99gqto -- <paths>` (never raw `git commit`, `git add -A`, `-a`, or `--no-verify`), and never push, tag, or release without an explicit human directive.
5. **Lifecycle transition (conditional ownership):** When run under a runner (`aw oc run` / `aw agy run`), the runner owns the terminal transition to `.aw/records/plans/executed/`; do NOT run `aw ipd finalize` or `git mv` into `executed/`. In a standalone (non-runner) execution after all `E-*` are `performed` and all `V-*` are `pass`, finalize via `aw ipd finalize 99gqto --apply` (never raw `git mv`).
