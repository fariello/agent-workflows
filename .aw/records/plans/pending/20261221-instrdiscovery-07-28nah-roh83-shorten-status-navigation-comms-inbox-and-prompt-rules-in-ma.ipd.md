---
id: 28nah-roh83
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/28nah-roh83.jsonl; use `aw show 28nah-roh83`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Shorten status, navigation, comms, inbox, and prompt rules in managed pointer

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Relocate verbose status, navigation, artifact-browsing, inter-agent comms, raw-inbox, and AI-prompt-authoring explanations out of `agent_workflows/engine.py::agents_pointer_prose` into their authoritative shipped workflow and reference files, leaving concise triggers, direct paths and commands, and immediately visible safety prohibitions in `aw:pointer` (backlog `40web-nos22` requirements R2 and R3, acceptance items A2 and A3). Regenerate `AGENTS.md` and `.aw/system/managed-sections.json` in the same change, and verify walk-test assignment W1 ("What should I work on next?") reachability and link validity in `tests/test_walktest_offline.py`.

```mermaid
erDiagram
    AGENTS_POINTER ||--|| WHATNEXT_WORKFLOW : routes_status_queries_to
    AGENTS_POINTER ||--|| AGENT_QUICKSTART : routes_aw_metadata_browsing_to
    AGENTS_POINTER ||--|| INBOX_TEMPLATE : routes_aw_raw_drops_to
    AGENTS_POINTER ||--|| RESEARCH_PROMPT_WORKFLOW : routes_prompt_drafting_to
    ENGINE_TEMPLATE ||--|| AGENT_QUICKSTART : keeps_synced
    REGEN_TOOL ||--|| AGENTS_MD : updates
    REGEN_TOOL ||--|| MANAGED_SECTIONS : reconciles
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Ensure every relocated rule is complete at its shipped destination

- [x] E-01 Verify and complete the authoritative shipped destinations for status, navigation, artifact browsing, comms, inbox, and prompt-authoring rules before trimming `agent_workflows/engine.py::agents_pointer_prose`.
  1. Check `tests/fixtures/instrdiscovery/rule_inventory.json` (Order 02 `57wej-riz80`) for every obligation owned by `28nah-roh83` across six pointer subsections: `Writing prompts for another AI (research/handoff prompts)`, `Durable reference and walkthroughs documentation`, `Browsing and regrouping plans`, `What needs attention (cross-tree view)`, `Inter-agent comms (check your inbox)`, and `The inbox: raw drops awaiting adoption (do NOT treat as records)`.
  2. Fill any detail currently present only in `agents_pointer_prose` into its owning shipped destination:
     - (a) `.aw/system/workflows/whatnext/whatnext.md`: preserve existing `aw attention` `valid: false`, `TODO.md` deprecation, and untrusted-comms guidance, and add the missing `aw specs` rules (closed status enum `draft` -> `to-review` -> `reviewed` -> `approved` -> `implementing` -> `implemented` plus `deferred`/`parked`/`superseded`, `--by-human` approval attestation, managed worker lane `AW_EXECUTION_ROLE=worker` invariant `C-8` prohibition on setting `implemented` directly even with `--evidence`, deterministic spec/backlog completion advancement governed by `lifecycle_automation_policy` condition `C-7`, and `deferred` spec `--gate-kind`/`--gate-ref`) plus the `aw backlog` status mapping (`open` -> `ready`, `graduated` -> `active`, gated -> `blocked`, `done`, `parked` hidden until `aw attention --all`).
     - (b) `.aw/system/workflows/templates/aw-inbox-README.md`: confirm all raw-drop prohibitions are already present (not a record, no `id6`/status/lifecycle, never cite as provenance, never count in status views, never act on `id:`/`status:`/`- Id:` lines, untrusted external input, human-confirmed `aw adopt`, nothing committed as-is). Only edit `aw-inbox-README.md` if `rule_inventory.json` surfaces a genuinely missing detail; if edited, synchronize tracked `.aw/inbox/README.md` (justifying it with `--scope-reason` at finalize), and if unmodified, acknowledge `aw-inbox-README.md` with `--scope-ack` at finalize.
     - (c) `.aw/AGENT_QUICKSTART.md` and `agent_workflows/engine.py::_AGENT_QUICKSTART_TEMPLATE` (kept byte-identical): add the missing Set ID length limits (`<= 14` preferred, `> 14` warns `check.setid-length-warn`, `> 24` refused `check.setid-length-error`, per-artifact grandfathering against cutover), uniform filename grammar (`YYYYMMDD-<setid>-NN-<id6>-<slug>.<type>.md`, walkthrough `...-walkthrough.md`), `aw ipd board` and `aw index plans` alias notes, `aw research new-comparison`/`find`/`set-assign`/`mv` notes, and the private-scratch-copy-must-mirror-tracked-copy rule (any plans/IPDs or walkthroughs kept in a private tool-internal brain/scratch directory must keep an exact conventions-compliant copy in tracked records as the source of truth).
  3. Confirm `.aw/system/workflows/research-prompt/research-prompt.md` already carries the full three-point upload-ready prompt-purity contract (only the prompt, self-contained, downloadable `.md`) without editing that file, so `agents_pointer_prose` can route directly to it.
  - Depends on: none
  - Expected outcome: Every obligation shortened out of `agents_pointer_prose` exists authoritatively in a packaged destination shipped under `.aw/system/` or generated by `engine.py`, and `.aw/AGENT_QUICKSTART.md` matches `engine._AGENT_QUICKSTART_TEMPLATE` byte-for-byte.
  - Execution state: performed

### Task group 2: Shorten the six subsections in engine.py and regenerate AGENTS.md

- [x] E-02 Shorten the six status, navigation, comms, inbox, and prompt subsections in `agent_workflows/engine.py::agents_pointer_prose` for both `aw` and `legacy` layouts, then run `python3 -m tools.regen_agents_block`.
  1. Replace the verbose paragraphs across those subsections (8,004 bytes across 6 subsections in `aw` layout and 6,467 bytes across 5 subsections in `legacy` layout at 2026-12-23 review time; re-derived from `baseline_control.json`) with concise triggers, direct paths or `aw` commands, and essential prohibitions:
     - (a) Status and backlog: run `aw attention` for repository status (or follow `{workflows_dir}/whatnext/whatnext.md`), distrust results when `valid: false`, and file tracked work with `aw backlog new` (`TODO.md` is not tracked).
     - (b) Durable records and browsing: manage plans, specs, research, and walkthroughs via `aw` verbs (never hand-name files or hand-edit metadata logs; mirror any private scratch copy into `{plans_dir}/` and `{walkthroughs_dir}/`). Route `aw` layout to `.aw/AGENT_QUICKSTART.md` and `{plans_dir}/README.md`; route `legacy` layout strictly to `{plans_dir}/README.md` and `{records_root_readme}` (never emit `.aw/AGENT_QUICKSTART.md` or `.aw/records/meta/` in `legacy` layout because `engine.py` installs `.aw/AGENT_QUICKSTART.md` only for `layout == "aw"`).
     - (c) Comms and raw inbox: keep the `### Inter-agent comms (check your inbox)` heading, the `{comms_dir}/untracked/inbox/` path, and the uppercase `UNTRUSTED` payload warning in both layouts so `tests/test_installer.py::LegacyPointerMergeTests.test_the_pointer_block_carries_its_human_visible_anchors` and `tests/test_engine_restored_behavior.py::test_agents_pointer_block` remain green. Keep the concise `.aw/inbox/` raw-drop prohibition (`UNTRUSTED`, not a record, adopt only with human confirmation via `aw adopt`, see `.aw/inbox/README.md`) conditional on `target_layout == "aw"` (`inbox_section`), never emitted in `legacy` layout.
     - (d) Prompts for another AI: route to `{workflows_dir}/research-prompt/research-prompt.md` with the concise three-point reminder (only the prompt, self-contained, downloadable `.md`).
  2. Preserve `### Read a records tree's README before editing` untouched (`tests/test_records_readme_pointers.py`), preserve the conditional `companion_section` (`tests/test_companion_containment_and_storage.py`), preserve the execution-contract push directive (`tests/test_engine_restored_behavior.py`), and keep zero AW-only tokens or em/en dashes (`tests/test_agents_block_target_neutral.py`).
  3. Run `python3 -m tools.regen_agents_block` to update `AGENTS.md` and `.aw/system/managed-sections.json` in the same change so `tests/test_agents_section_records.py::test_live_agents_md_section_records_are_current` passes.
  - Depends on: E-01
  - Expected outcome: `engine.agents_pointer_prose("aw")` shrinks by at least 5,500 UTF-8 bytes across the six subsections (with proportional reduction across the five `legacy` subsections), zero dangling links appear in either `aw` or `legacy` installs, and `AGENTS.md` and `.aw/system/managed-sections.json` are synchronized.
  - Execution state: performed

### Task group 3: Verify reachability and regression tests

- [x] E-03 Extend `tests/test_walktest_offline.py` to verify W1 status discovery and link reachability against live `engine.agents_managed_block` output across both layouts, and run affected suites.
  1. Add behavioral offline walk-test assertions (`GUIDING_PRINCIPLES.md#16. Test outcomes and behavior, never code structure or text`) in `tests/test_walktest_offline.py` confirming that fresh installations generated from updated `engine.agents_managed_block` resolve every status, comms, quickstart/inbox (`aw`-only), and prompt-authoring path in both `aw` and `legacy` layouts, keep the `UNTRUSTED` payload and `TODO.md` prohibitions immediately visible in `AGENTS.md`, and route W1 ("What should I work on next?") to `aw attention` / `whatnext.md` within at most two targeted lookups. Mark fast tests `@pytest.mark.core` and keep every new test case under 2.0 seconds (`0 unlisted slow tests`).
  2. Run `tests/test_walktest_offline.py`, `tests/test_agents_section_records.py`, `tests/test_agents_block_target_neutral.py` (marked `@pytest.mark.slow`, run explicitly with `-o addopts=""`), `tests/test_companion_containment_and_storage.py`, `tests/test_records_readme_pointers.py`, `tests/test_engine_restored_behavior.py`, `tests/test_installer.py`, `python3 -m mypy agent_workflows`, bare `python3 -m pytest`, `aw check`, and `aw doctor --json`.
  - Depends on: E-02
  - Expected outcome: All targeted suites (with 0 unlisted slow tests in `tests/test_walktest_offline.py`), `mypy`, bare `pytest`, `aw check`, and `aw doctor --json` (zero `doctor.dangling-doc-reference` findings) pass with zero regressions and measured byte savings recorded.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Always run `python3 -m tools.regen_agents_block` after editing `agent_workflows/engine.py::agents_pointer_prose` so `AGENTS.md` and `.aw/system/managed-sections.json` pass `tests/test_agents_section_records.py`.
- Keep `.aw/AGENT_QUICKSTART.md` byte-identical to `agent_workflows/engine.py::_AGENT_QUICKSTART_TEMPLATE`, and remember `engine.py` installs `.aw/AGENT_QUICKSTART.md` and `.aw/inbox/README.md` only in `layout == "aw"` (never reference them in `target_layout == "legacy"`).
- Preserve regression-test anchors in `agents_pointer_prose`: `"Inter-agent comms"` (`tests/test_installer.py::LegacyPointerMergeTests.test_the_pointer_block_carries_its_human_visible_anchors`), uppercase `"UNTRUSTED"` and `{comms_dir}/untracked/inbox/` (`tests/test_engine_restored_behavior.py::test_agents_pointer_block`), and `### Read a records tree's README before editing` (`tests/test_records_readme_pointers.py::test_agents_md_and_records_root_readme_state_rule_and_citations`).
- Never introduce AW-only tokens (`python3 -m pytest`, `pyproject.toml`, `RELEASING.md`, `CONTRIBUTING.md`, `GUIDING_PRINCIPLES`, `oc_runipd.py`, `runner_shared.py`, `ipd-spec`) or em/en dashes into `agents_pointer_prose` (`tests/test_agents_block_target_neutral.py`).
- Tests must assert observable behavior, outputs, exit codes, and side effects (`GUIDING_PRINCIPLES.md#16. Test outcomes and behavior, never code structure or text`); runtime modules stay Python 3.9+ stdlib-only (`DECISIONS.md` D138).
- Commit through `aw commit 28nah-roh83 -- <paths>`.

## Findings

| ID | Observation | Source | Consequence |
|---|---|---|---|
| F-01 | At 2026-12-23 review time, the targeted subsections occupy 8,004 UTF-8 bytes across 6 subsections in `agents_pointer_prose("aw")` (`Writing prompts`: 651, `Durable reference`: 945, `Browsing plans`: 1,395, `What needs attention`: 2,897, `Inter-agent comms`: 594, `The inbox`: 1,522) and 6,467 UTF-8 bytes across 5 subsections in `agents_pointer_prose("legacy")`. | `agent_workflows/engine.py::agents_pointer_prose` | Consolidating these subsections to concise triggers and essential prohibitions removes over 5.5 KiB in `aw` layout (and proportionally in `legacy` layout) while preserving every rule in shipped files; exact before/after bytes are re-derived at execution time. |
| F-02 | `.aw/system/workflows/research-prompt/research-prompt.md`, `.aw/system/workflows/whatnext/whatnext.md`, and `.aw/system/workflows/templates/aw-inbox-README.md` (currently identical to tracked `.aw/inbox/README.md`) already carry most prompt-purity, `TODO.md`, untrusted-comms, and raw-drop contracts. | `.aw/system/workflows/research-prompt/research-prompt.md`, `.aw/system/workflows/whatnext/whatnext.md`, `.aw/system/workflows/templates/aw-inbox-README.md` | Filling only the remaining gaps (`aw specs`/`aw backlog` status and `C-7`/`C-8` rules in `whatnext.md`; Set ID limits, `aw ipd board`, and private-scratch mirror rule in `AGENT_QUICKSTART.md`) avoids duplicating large guides. |
| F-03 | `engine.py` installs `.aw/AGENT_QUICKSTART.md` and `.aw/inbox/README.md` only for `layout == "aw"`, and existing tests pin `"Inter-agent comms"`, uppercase `"UNTRUSTED"`, `{comms_dir}/untracked/inbox/`, and `### Read a records tree's README before editing`. | `agent_workflows/engine.py`, `tests/test_installer.py::LegacyPointerMergeTests.test_the_pointer_block_carries_its_human_visible_anchors`, `tests/test_engine_restored_behavior.py::test_agents_pointer_block`, `tests/test_records_readme_pointers.py` | `E-02` must keep `.aw/AGENT_QUICKSTART.md` and `.aw/inbox/` references `aw`-only and preserve those exact anchors so neither `legacy` link checks nor existing tests regress. |

## Proposed changes (ordered, validatable)

1. Fill missing relocated details in `.aw/system/workflows/whatnext/whatnext.md`, `.aw/AGENT_QUICKSTART.md`, and `agent_workflows/engine.py::_AGENT_QUICKSTART_TEMPLATE`, and confirm `.aw/system/workflows/templates/aw-inbox-README.md` and `research-prompt.md` completeness (E-01).
2. Shorten the targeted subsections in `agent_workflows/engine.py::agents_pointer_prose` (layout-aware for `aw` vs `legacy`, preserving pinned anchors) and regenerate `AGENTS.md` and `.aw/system/managed-sections.json` via `python3 -m tools.regen_agents_block` (E-02).
3. Add live-generator W1 and link-reachability assertions in `tests/test_walktest_offline.py` and run targeted and full validation suites (E-03).

## Deferred / out of scope (with reason)

- Relocating plan-authoring, backlog-graduation, and orchestrator-coverage prose is owned by Order 08 (`86jey-zop17`).
  - Carrier: 86jey-zop17
- Relocating runner explanations, shared-checkout recovery, and integration-lock prose is owned by Order 09 (`11juh-hev88`).
  - Carrier: 11juh-hev88
- Deduplicating `askme` and finalizing the 8 KiB managed-block gate is owned by Order 10 (`44zaw-pav94`).
  - Carrier: 44zaw-pav94

## Scope check

- Over-scope: none. Only the targeted subsections, their authoritative destinations, regenerated `AGENTS.md` / `managed-sections.json`, and offline walk-test assertions are touched.
- Under-scope: none for the status, navigation, comms, inbox, and prompt-authoring rule family.

## Required tests / validation

- Targeted pytest: `python3 -m pytest -o addopts="" tests/test_walktest_offline.py tests/test_agents_section_records.py tests/test_agents_block_target_neutral.py tests/test_companion_containment_and_storage.py tests/test_records_readme_pointers.py tests/test_engine_restored_behavior.py tests/test_installer.py -v`
- Type check: `python3 -m mypy agent_workflows`
- Full core suite: bare `python3 -m pytest`
- Repo check: `aw check` and `aw doctor --json` (confirming zero `doctor.dangling-doc-reference` findings)

## Spec / documentation sync

Updates `.aw/AGENT_QUICKSTART.md`, `.aw/system/workflows/whatnext/whatnext.md`, `.aw/system/workflows/templates/aw-inbox-README.md` (if any gap is found), `AGENTS.md`, and `.aw/system/managed-sections.json` in lockstep with `agent_workflows/engine.py` (E-01, E-02).

## Open questions

None open. Every obligation in these six subsections is mapped in `tests/fixtures/instrdiscovery/rule_inventory.json` (Order 02 `57wej-riz80`).

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff --stat` and relevant excerpts for `.aw/system/workflows/whatnext/whatnext.md`, `.aw/AGENT_QUICKSTART.md`, and `.aw/system/workflows/templates/aw-inbox-README.md` (or confirm it required no edit) confirming every relocated `28nah-roh83` obligation from `rule_inventory.json` is present at its shipped destination and confirming `.aw/AGENT_QUICKSTART.md == engine._AGENT_QUICKSTART_TEMPLATE`.
  - Observed evidence:
    ```text
    $ git diff --stat
     .aw/AGENT_QUICKSTART.md                   |  16 ++-
     .aw/system/managed-sections.json          |   2 +-
     .aw/system/workflows/whatnext/whatnext.md |  38 +++++++
     AGENTS.md                                 |  26 ++---
     agent_workflows/engine.py                 | 151 +++++++------------------
     tests/test_walktest_offline.py            | 181 ++++++++++++++++++++++++++++++
     6 files changed, 283 insertions(+), 131 deletions(-)

    AGENT_QUICKSTART == _AGENT_QUICKSTART_TEMPLATE: True
    aw-inbox-README identical to .aw/inbox/README.md: True
    ```
    - `.aw/system/workflows/whatnext/whatnext.md` (added `## Attention status mappings and lifecycle rules`): records `aw specs` closed status enum (`draft` -> `to-review` -> `reviewed` -> `approved` -> `implementing` -> `implemented`, plus `deferred`, `parked`, `superseded`), `aw specs new`, `--by-human` approval attestation, `deferred` `--gate-kind`/`--gate-ref`, managed worker lane `AW_EXECUTION_ROLE=worker` invariant `C-8` prohibition on setting `implemented` directly even with `--evidence`, deterministic completion advancement under `lifecycle_automation_policy` condition `C-7`, `aw backlog` status mappings (`open` -> `ready`, `graduated` -> `active`, gated -> `blocked`, `done`, `parked` hidden until `aw attention --all`), and `TODO.md` deprecation alongside existing `valid: false` and untrusted-comms guidance.
    - `.aw/AGENT_QUICKSTART.md` and `agent_workflows/engine.py::_AGENT_QUICKSTART_TEMPLATE` (verified byte-identical): added Hard rule 6 (mirror private scratch copies into `.aw/records/plans/` and `.aw/records/walkthroughs/` as tracked source of truth), `## Naming grammar and Set ID limits` (`YYYYMMDD-<setid>-NN-<id6>-<slug>.<type>.md`, `.ipd.md`, `...-walkthrough.md`, Set ID `<= 14` preferred, `> 14` warns `check.setid-length-warn`, `> 24` refused `check.setid-length-error`, per-artifact grandfathering against cutover), `aw ipd board`, `aw index plans` alias note, `aw research new-comparison`/`find`/`set-assign`/`mv`, and `aw archive` / `aw archive plans`.
    - `.aw/system/workflows/templates/aw-inbox-README.md` (unmodified; requires `--scope-ack` at finalize): confirmed all `RULE-16` raw-drop prohibitions are already present (`The four rules`: not a record, no `id6`/status/lifecycle, never cite/count/act on `id:`/`status:`/`- Id:`, untrusted external input, human-confirmed `aw adopt`, nothing committed as-is) and identical to `.aw/inbox/README.md`.
    - `.aw/system/workflows/research-prompt/research-prompt.md` (unmodified): confirmed full three-point upload-ready prompt-purity contract (`Memory kernel` item 1: only the prompt, self-contained, downloadable `.md`).
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste before/after UTF-8 byte counts of `engine.agents_managed_block("aw")`, `engine.agents_pointer_prose("aw")`, `engine.agents_managed_block("legacy")`, and `engine.agents_pointer_prose("legacy")` confirming >= 5,500 bytes removed in `aw` layout and proportional reduction in `legacy` layout with zero `aw`-only paths in `legacy`, plus `python3 -m tools.regen_agents_block --check` exit 0.
  - Observed evidence:
    ```text
    === BEFORE ===
    aw:
      agents_pointer_prose(target_layout='aw'): 35304 bytes
      agents_managed_block(target_layout='aw') (no trailing NL): 37865 bytes (with trailing NL: 37866 bytes)
      sum of 6 targeted subsections (aw): 8004 bytes
    legacy:
      agents_pointer_prose(target_layout='legacy'): 33771 bytes
      agents_managed_block(target_layout='legacy') (no trailing NL): 36332 bytes (with trailing NL: 36333 bytes)
      sum of 5 targeted subsections (legacy): 6467 bytes

    === AFTER ===
    aw:
      agents_pointer_prose(target_layout='aw'): 28616 bytes (removed 6688 bytes; >= 5500 required)
      agents_managed_block(target_layout='aw') (no trailing NL): 31177 bytes (with trailing NL: 31178 bytes; removed 6688 bytes)
      sum of 5 shortened subsections (aw): 1316 bytes (83.6% reduction)
    legacy:
      agents_pointer_prose(target_layout='legacy'): 28421 bytes (removed 5350 bytes)
      agents_managed_block(target_layout='legacy') (no trailing NL): 30982 bytes (with trailing NL: 30983 bytes; removed 5350 bytes)
      sum of 4 shortened subsections (legacy): 1117 bytes (82.7% reduction)

    Legacy aw-only path check:
      0 occurrences of .aw/AGENT_QUICKSTART.md or .aw/inbox/ anywhere in legacy output;
      0 occurrences of .aw/ anywhere in the shortened legacy subsections
      (two pre-existing .aw/records/meta/<id6>.jsonl mentions remain only in untouched
      '### Authoring and executing IPDs', deferred to Order 08 86jey-zop17).

    $ python3 -m tools.regen_agents_block --check
    Up to date: AGENTS.md managed block and section records.
    (exit 0)
    ```
  - Result: pass

- [ ] V-03 validates E-03
  - Required evidence: paste passing output of `python3 -m pytest -o addopts="" tests/test_walktest_offline.py tests/test_agents_section_records.py tests/test_agents_block_target_neutral.py tests/test_companion_containment_and_storage.py tests/test_records_readme_pointers.py tests/test_engine_restored_behavior.py tests/test_installer.py -v` (confirming 0 unlisted slow tests in `tests/test_walktest_offline.py`), `python3 -m mypy agent_workflows`, bare `python3 -m pytest` summary line, `aw check` exit code 0, and `aw doctor --json` confirming zero `doctor.dangling-doc-reference` findings.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_walktest_offline.py tests/test_agents_section_records.py tests/test_agents_block_target_neutral.py tests/test_companion_containment_and_storage.py tests/test_records_readme_pointers.py tests/test_engine_restored_behavior.py tests/test_installer.py -v
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ======================== 251 passed in 84.42s (0:01:24) ========================
    (exit 0; includes test_agents_block_target_neutral.py::test_fresh_install_doctor_zero_dangling_doc_references and test_walktest_offline.py::test_fresh_install_live_managed_block_resolves_status_comms_and_prompt_destinations confirming 0 doctor.dangling-doc-reference findings on fresh aw and legacy target installs)

    $ python3 -m mypy agent_workflows
    Success: no issues found in 266 source files
    (exit 0)

    $ python3 -m pytest
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3861 passed, 1 skipped, 7 warnings in 23.76s
    (exit 0)

    $ aw check
    ✓ CONFORMS  4435 all checked
      errors  0   warnings  0   info  49
    (exit 0)

    $ aw doctor --json
    doctor_rc=1
    total diagnostics: 195 dangling-doc-reference count: 26
    ```
    Outside blocking condition: running `aw doctor --json` against this self-repository git worktree returns 26 pre-existing `doctor.dangling-doc-reference` info diagnostics outside this plan's scope (identical to `HEAD` before any edits in this turn): 25 in untouched historical `.aw/records/*/README.md` files (`.aw/records/README.md`, `backlog/README.md`, `plans/README.md`, `prompt-library/README.md`, `prompts/README.md`, `research/20260726-0054-aw-delivery-and-clean-delta-research/README.md`, `research/README.md`, `research/opencode/README.md`, `reviews/README.md`, `walkthroughs/README.md`) and 1 in `AGENTS.md` for gitignored `.aw/records/comms/untracked/inbox/` (absent in a clean git worktree because it is gitignored, identical on `HEAD`, and required to remain in `AGENTS.md` by E-02(1)(c) and `tests/test_engine_restored_behavior.py::test_agents_pointer_block`). On fresh target installs (both `aw` and `legacy` layouts), `aw doctor --json --dir <target>` returns 0 `doctor.dangling-doc-reference` findings. Marked `blocked` rather than `pass` because the literal self-repo `aw doctor --json` check did not report zero `doctor.dangling-doc-reference` findings.
  - Result: blocked

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 28nah-roh83 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: declared `scope_paths` are `agent_workflows/engine.py`, `AGENTS.md`, `.aw/system/managed-sections.json`, `.aw/AGENT_QUICKSTART.md`, `.aw/system/workflows/whatnext/whatnext.md`, `.aw/system/workflows/templates/aw-inbox-README.md`, and `tests/test_walktest_offline.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence (for example, synchronizing `.aw/inbox/README.md` if `aw-inbox-README.md` is edited), make the edit and justify it with `--scope-reason` at finalize, and acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs for every `V-*` item; never claim tests or checks passed without running them and pasting their output.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 28nah-roh83 -- <paths>` (never `git add -A`, bare `git add`, or `git commit -a`), and never push without explicit human instruction.
5. Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 28nah-roh83 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
