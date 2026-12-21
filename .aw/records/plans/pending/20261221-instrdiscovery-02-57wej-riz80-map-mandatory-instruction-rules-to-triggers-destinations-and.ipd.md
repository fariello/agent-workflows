---
id: 57wej-riz80
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/57wej-riz80.jsonl; use `aw show 57wej-riz80`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Map mandatory instruction rules to triggers, destinations, and checks

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Build the complete, machine-verified rule-allocation inventory required by backlog `40web-nos22` R1 and R2 before shortening `agent_workflows/engine.py::agents_pointer_prose`. Account for every distinct obligation across all seventeen subsections of `aw:pointer`, `aw:reporting`, command shims, and runner prompts; resolve duplicates and conflicts against `DECISIONS.md`; assign every relocated rule to an existing packaged destination with a recognizable user-language trigger; and prove the allocated entry-file byte budget meets the 8,192-byte target.

```mermaid
erDiagram
    BASELINE_CONTROL ||--|{ OBLIGATION : contains
    OBLIGATION ||--|| DESTINATION_DOC : routes_to
    OBLIGATION ||--o| SOFTWARE_GATE : enforced_by
    OBLIGATION ||--|| SET_CHILD : implemented_by
    INVENTORY_TEST ||--|| OBLIGATION : verifies
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Author the machine-readable rule inventory

- [ ] E-01 Create `tests/fixtures/instrdiscovery/rule_inventory.json` mapping every distinct obligation from the frozen baseline (`tests/fixtures/instrdiscovery/baseline_control.json`) and sibling instruction surfaces.
  1. Enumerate every subsection of `engine.agents_pointer_prose` (all 17 subsections in `aw` layout plus the conditional `companion_section` and `legacy` layout differences) and `reporting_contract.contract_text`, splitting each into discrete, uniquely identified obligations (`RULE-01`, `RULE-02`, ...).
  2. For each obligation record: `id`, `source_subsection`, `summary`, `applicable_tasks` (mapped to ordinary user language and walk-test cases W1-W10 where relevant), `latest_safe_point` (before first action, before asking human, before authoring, before editing, before committing, before publishing, etc.), `entry_action` (`keep_in_entry` or `trigger_and_relocate`), `trigger_phrase`, `destination_path_aw`, `destination_path_legacy`, `duplicate_of` (identifying repeated rules such as the duplicated `askme` blocks in `Guidelines for Antigravity & Other Agents` and `Ask self-contained questions`), `conflict_resolution` (citing `DECISIONS.md` or backlog `40web-nos22` when two copies diverged), `software_enforcement` (exact `aw` command or runtime gate, or `none`), `owning_child_id6` (one of `28nah-roh83`, `86jey-zop17`, `11juh-hev88`, `44zaw-pav94`), `target_entry_bytes`, and `verification_test`.
  3. Confirm every relocated destination lives inside an already-shipped tree (`.aw/system/workflows/...`, `.aw/system/workflows/templates/...`, or `.aw/AGENT_QUICKSTART.md` with its legacy equivalent) so no destination depends on the AW development checkout, and confirm the sum of `target_entry_bytes` across `aw:pointer`, `aw:reporting` (2,482 bytes), and `aw:block` markers (80 bytes) is at most 8,192 UTF-8 bytes.
  - Depends on: none
  - Expected outcome: `tests/fixtures/instrdiscovery/rule_inventory.json` accounts for 100 percent of baseline subsections and obligations, resolves all duplicates, maps each rule to a shipped destination and owning child plan, and budgets total `aw:block` size at or below 8,192 UTF-8 bytes.
  - Execution state: pending

### Task group 2: Document the allocation matrix and conflict resolutions

- [ ] E-02 Write `tests/fixtures/instrdiscovery/rule_inventory.md` presenting the rule allocation table, duplicate/conflict resolutions, and byte-budget breakdown per `.aw/system/workflows/technical-writing/technical-writing.md`.
  1. Present a concise allocation table aligned with the R2 table in backlog `40web-nos22` (any assignment, concurrent work, user decision needed, inspect status, write or review a plan, execute or verify, publish or release) showing what stays immediately visible in `AGENTS.md` versus what moves to each authoritative shipped procedure.
  2. Document every duplicate rule (including the two `askme` paragraphs, overlapping plan-authoring notes, and reporting-contract delivery across `AGENTS.md`, shims, and runner prompts) and record the single authoritative source after consolidation.
  3. Include the per-child byte-reduction trajectory across Orders 07 (`28nah-roh83`), 08 (`86jey-zop17`), 09 (`11juh-hev88`), and 10 (`44zaw-pav94`) from the 36,843-byte baseline down to at most 8,192 UTF-8 bytes, noting how both representative projects (`agent-workflows` and synthetic VeraClavis) retain their local rules under the 32,768-byte default.
  - Depends on: E-01
  - Expected outcome: `tests/fixtures/instrdiscovery/rule_inventory.md` agrees with `rule_inventory.json` on every rule ID, destination, owning child, and byte budget, and passes `aw sanitize --agent`.
  - Execution state: pending

### Task group 3: Add automated completeness and destination verification tests

- [ ] E-03 Create `tests/test_instrdiscovery_rule_inventory.py` to validate `rule_inventory.json` against the frozen baseline and repository tree.
  1. Assert that every `###` subsection present in `tests/fixtures/instrdiscovery/baseline_control.json` (`aw:pointer`) and `aw:reporting` is referenced by at least one `RULE-*` entry in `rule_inventory.json`.
  2. Assert that every `destination_path_aw` exists in the repository under `.aw/system/` or `.aw/AGENT_QUICKSTART.md` (or `.aw/records/*/README.md` backed by a template under `.aw/system/workflows/templates/`), that every `destination_path_legacy` maps cleanly to `.agents/workflows/...` or `.agents/...`, and that every `owning_child_id6` is one of the four pointer-editing children (`28nah-roh83`, `86jey-zop17`, `11juh-hev88`, `44zaw-pav94`).
  3. Assert that no `RULE-*` entry has an empty `trigger_phrase` or empty `latest_safe_point`, that duplicate entries point to valid primary rule IDs, and that the budgeted `aw:pointer` + `aw:reporting` + marker UTF-8 bytes total at most 8,192 bytes. Mark tests `@pytest.mark.core`.
  - Depends on: E-01, E-02
  - Expected outcome: `tests/test_instrdiscovery_rule_inventory.py` passes, `python3 -m mypy agent_workflows` passes, and bare `python3 -m pytest` passes with zero regressions.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Run tests bare with `python3 -m pytest`; use `-o addopts=""` only for narrowed single-file runs.
- Tests must test observable outputs and data contracts, not source-code AST or line counts.
- Commit through `aw commit 57wej-riz80 -- <paths>`; never use raw `git commit` and never push.
- Shipped wheel data comes from `[tool.hatch.build.targets.wheel.force-include]` in `pyproject.toml`, which ships `.aw/system` into `agent_workflows/_data/.aw/system`. Any relocated rule destination must live under `.aw/system/` (or be generated by `engine.py` for target installations).

## Findings

| ID | Observation | Source | Consequence |
|---|---|---|---|
| F-01 | `agents_pointer_prose` repeats `askme` guidance in two separate subsections: `Guidelines for Antigravity & Other Agents` (1,637 bytes) and `Ask self-contained questions` (1,730 bytes). | `agent_workflows/engine.py::agents_pointer_prose` | Deduplicating into one concise rule pointing to `askme/askme.md` immediately removes over 2.5 KiB without losing any obligation. |
| F-02 | `The runners own ordering, isolation, and orchestrators` (5,936 bytes) and `Authoring and executing IPDs` (5,766 bytes) together account for 11,702 bytes (34 percent of `aw:pointer`), largely consisting of historical defect narratives and detailed checklists. | `agent_workflows/engine.py::agents_pointer_prose` | Relocating procedural detail to `exec-set/exec-set.md`, `ipd-lifecycle/ipd-lifecycle.md`, and `templates/plans-README.md` frees over 10 KiB while keeping short triggers and prohibitions visible at startup. |
| F-03 | `reporting_contract.contract_text` is 2,482 bytes and is shared verbatim with driver prompts and pinned by existing delivery tests (`tests/test_plain_command_delivery.py`, `tests/test_askme_command_delivery.py`). | `agent_workflows/reporting_contract.py` | Keeping `aw:reporting` at 2,482 bytes leaves 5,630 UTF-8 bytes for `aw:pointer` (plus 80 bytes of markers) to stay within the 8,192-byte total target without churning driver prompt parity. |

## Proposed changes (ordered, validatable)

1. Author `tests/fixtures/instrdiscovery/rule_inventory.json` covering every obligation, duplicate, destination, enforcement check, owning child, and byte budget (E-01).
2. Author `tests/fixtures/instrdiscovery/rule_inventory.md` documenting the R2 allocation matrix, conflict resolutions, and reduction plan (E-02).
3. Add `tests/test_instrdiscovery_rule_inventory.py` verifying inventory completeness, destination resolvability, and the 8,192-byte target budget (E-03).

## Deferred / out of scope (with reason)

- Performing the actual prose reductions and destination edits in `engine.py` and workflow files is owned by Orders 07 through 10 (`28nah-roh83`, `86jey-zop17`, `11juh-hev88`, `44zaw-pav94`).
  - Carrier: 28nah-roh83
- Executing offline and live walk tests to verify discoverability is owned by Orders 03 (`86qob-rep95`), 04 (`99qoz-soc17`), and 13 (`33qap-xaz73`).
  - Carrier: 86qob-rep95

## Scope check

- Over-scope: none. This plan authors only the rule inventory artifacts and their verification tests.
- Under-scope: none for R1/R2 obligation mapping and conflict resolution.

## Required tests / validation

- Targeted pytest: `python3 -m pytest -o addopts="" tests/test_instrdiscovery_rule_inventory.py -v`
- Leak check: `aw sanitize --agent`
- Full core suite: bare `python3 -m pytest`
- Repo check: `aw check`

## Spec / documentation sync

N/A with reason: this plan produces the planning inventory consumed by Orders 03 and 07 through 10; end-user documentation is updated in Order 14 (`98zin-fuy39`).

## Open questions

None open. Keeping `aw:reporting` unchanged at 2,482 bytes while budgeting `aw:pointer` at or below 5,630 bytes achieves the 8,192-byte target without breaking existing `reporting_contract` parity across shims and driver prompts.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste a Python summary command over `tests/fixtures/instrdiscovery/rule_inventory.json` printing total rule count, count of distinct source subsections covered (must match all 17 baseline subsections plus `aw:reporting` and conditional companion section), duplicate count, and total budgeted UTF-8 bytes (must be <= 8,192).
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste the section headings and byte-trajectory table from `tests/fixtures/instrdiscovery/rule_inventory.md` and `aw sanitize --agent` output confirming exit 0.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste passing output of `python3 -m pytest -o addopts="" tests/test_instrdiscovery_rule_inventory.py -v`, bare `python3 -m pytest` summary line, and `aw check` exit code 0.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

This plan must be reviewed and approved before execution. After all `E-*` items are `performed` and all `V-*` items are `pass` with pasted evidence, commit through `aw commit 57wej-riz80 -- <paths>` and finalize via `aw ipd finalize 57wej-riz80`.
