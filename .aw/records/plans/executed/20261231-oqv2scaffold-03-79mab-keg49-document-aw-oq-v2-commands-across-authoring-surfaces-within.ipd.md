---
id: 79mab-keg49
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/79mab-keg49.jsonl; use `aw show 79mab-keg49`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Document aw oq v2 commands across authoring surfaces within block budget

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Document the real structured Open Question (OQ) Command-Line Interface (CLI) verbs (`aw oq add <id6> --from-json <FILE|->`, `revise`, `list`, `show`, `resolve`, `defer`, `check`, schema `aw.question/v2`, per `/aw-askme`) across all four Implementation Plan Document (IPD) authoring surfaces (`agent_workflows/engine.py` managed `AGENTS.md` block while staying at or below 8,192 UTF-8 bytes, `.aw/AGENT_QUICKSTART.md`, `.aw/system/workflows/templates/plans-README.md`, and `.aw/system/workflows/assess/assess.md`) and synchronize their tracked repository mirrors and `agent_workflows/manifest.py::hash_content` normalized SHA-256 digests.

```mermaid
flowchart LR
    Engine["agent_workflows/engine.py"] --> Agents["AGENTS.md and GEMINI.md (aw:block <= 8,192 B)"]
    Engine --> Quick[".aw/AGENT_QUICKSTART.md"]
    PlansTmpl[".aw/system/workflows/templates/plans-README.md"] --> PlansRepo[".aw/records/plans/README.md"]
    PlansTmpl --> Retired["engine.py::RETIRED_SCAFFOLD_README_HASHES (manifest.hash_content)"]
    Assess[".aw/system/workflows/assess/assess.md"] --> Manifest[".aw/system/managed-sections.json (manifest.hash_content)"]
    Agents --> Manifest
    PlansTmpl --> Manifest
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Update `engine.py` managed block and quickstart template

- [x] E-01 Update `agent_workflows/engine.py::agents_pointer_prose` to direct IPD authors to manage open questions with `aw oq add <id6> --from-json <FILE|->` (`aw.question/v2`, never legacy Markdown `### OQ-*` blocks), and restore the literal `aw ipd coverage <id6>` command in `### Acting on a backlog item` (shortened to `coverage` in commit `0cafb4263`, which currently fails 4 tests in `tests/test_walktest_offline.py`) while keeping `dependencies set`. Tighten adjacent phrasing in `agents_pointer_prose` so `engine.agents_managed_block(target_layout="aw")` and `engine.agents_managed_block(target_layout="legacy")` both remain strictly at or below 8,192 UTF-8 bytes (current `aw` measurement: 8,134 bytes, 58 bytes of headroom; `legacy`: 7,961 bytes, 231 bytes of headroom), contain zero em or en dashes, and preserve every string and link checked by `tests/test_walktest_offline.py`, `tests/test_records_readme_pointers.py`, and `tests/test_instrdiscovery_install_upgrade.py`. Also update `agent_workflows/engine.py::_AGENT_QUICKSTART_TEMPLATE` (`## Which command writes which field`) to add a row for structured `aw.question/v2` open questions documenting `aw oq add <id6> --from-json <FILE|->`, `aw oq revise`, `aw oq list`, `aw oq show`, `aw oq resolve`, `aw oq defer`, and `aw oq check` (per `/aw-askme`) with zero em or en dashes.
  - Depends on: none
  - Expected outcome: `engine.agents_managed_block(target_layout="aw")` and `target_layout="legacy"` both document `aw oq add` (`aw.question/v2`), restore `aw ipd coverage <id6>`, measure `<= 8192` UTF-8 bytes with zero em or en dashes, and pass `tests/test_walktest_offline.py`; `engine._AGENT_QUICKSTART_TEMPLATE` documents all seven `aw oq` verbs (`add`, `revise`, `list`, `show`, `resolve`, `defer`, `check`), `aw.question/v2`, and `/aw-askme`.
  - Action receipt: commit:7e7a250fb3cfde5662ff90b460dad78442b5042f
  - Execution state: performed

- [x] E-02 Sync `AGENTS.md`, `GEMINI.md`, and `.aw/AGENT_QUICKSTART.md` from `agent_workflows/engine.py`. Run `python3 tools/regen_agents_block.py` to update the `<!-- aw:block -->` region of `AGENTS.md` and reconcile the `pointer` section key for `AGENTS.md` in `.aw/system/managed-sections.json`, apply `agent_workflows/engine.py::merge_aw_block` with `engine.agents_managed_sections("aw")` to `GEMINI.md` (which `tools/regen_agents_block.py` intentionally leaves untouched and which currently lags commit `0cafb4263`), and write `engine._AGENT_QUICKSTART_TEMPLATE` verbatim to `.aw/AGENT_QUICKSTART.md`.
  - Depends on: E-01
  - Expected outcome: The `pointer` section parsed by `agent_workflows/engine.py::parse_aw_block` in both `AGENTS.md` and `GEMINI.md` equals `engine.agents_pointer_prose(target_layout="aw")`, `.aw/AGENT_QUICKSTART.md` equals `engine._AGENT_QUICKSTART_TEMPLATE` byte-for-byte, and `AGENTS.md` stays below the 32,768-byte cutoff verified in `tests/test_walktest_offline.py::test_representative_projects_stay_visible_under_32768_byte_codex_cutoff`.
  - Action receipt: commit:7e7a250fb3cfde5662ff90b460dad78442b5042f
  - Execution state: performed

### Task group 2: Update plans README template, repo mirror, assess workflow, and manifest hashes

- [x] E-03 Compute the pre-edit normalized SHA-256 of `.aw/system/workflows/templates/plans-README.md` using `agent_workflows/manifest.py::hash_content` (currently `191bea73e4ff0afa1238bc6ef36f6095eb31be4e71e3f945b599fbe3e1fb0c1a`, not raw `hashlib.sha256`; recompute with `manifest.hash_content` before editing in case an earlier commit changed the template) and add it to `agent_workflows/engine.py::RETIRED_SCAFFOLD_README_HASHES["plans"]`. Then update both `.aw/system/workflows/templates/plans-README.md` (general installed template) and `.aw/records/plans/README.md` (repository-specific guide) to document structured `aw.question/v2` open questions (`aw oq add <id6> --from-json <FILE|->`, `revise`, `list`, `show`, `resolve`, `defer`, `check`, authored per `/aw-askme`) and state that post-cutover plans must leave `## Open questions` as `None.` when there are no human decisions and must not write legacy Markdown `### OQ-*` blocks or non-human (`Owner: executor` / `Owner: agent`) items. Preserve every phrase and link verified by `tests/test_walktest_offline.py` and `tests/test_records_readme_pointers.py`, introducing zero dangling references and zero em or en dashes.
  - Depends on: E-01
  - Expected outcome: Both `.aw/system/workflows/templates/plans-README.md` and `.aw/records/plans/README.md` document the `aw oq` command family (`aw.question/v2`, per `/aw-askme`) with zero em or en dashes, `RETIRED_SCAFFOLD_README_HASHES["plans"]` records the pre-edit `manifest.hash_content` digest, and `tests/test_retired_scaffold_readme_hashes.py`, `tests/test_doctor_doc_parity.py`, and `tests/test_records_readme_pointers.py` pass.
  - Action receipt: commit:7e7a250fb3cfde5662ff90b460dad78442b5042f
  - Execution state: performed

- [x] E-04 Update `.aw/system/workflows/assess/assess.md#Operating mode (assess, then propose)` and `.aw/system/workflows/assess/assess.md#The IPD you produce` to direct authors to record any unresolved human decisions with `aw oq add <id6> --from-json <FILE|->` (`aw.question/v2`, per `/aw-askme`) rather than legacy Markdown `### OQ-*` stubs, leaving `## Open questions` as `None.` when no human decisions remain.
  - Depends on: E-03
  - Expected outcome: `.aw/system/workflows/assess/assess.md` explicitly names `aw oq add <id6> --from-json <FILE|->` (`aw.question/v2`) and `/aw-askme` without em or en dashes.
  - Action receipt: commit:7e7a250fb3cfde5662ff90b460dad78442b5042f
  - Execution state: performed

- [x] E-05 Refresh the normalized SHA-256 digests in `.aw/system/managed-sections.json` via `agent_workflows/manifest.py::hash_content` (never raw SHA-256) for the `pointer` section keys of `AGENTS.md` and `GEMINI.md` (`logical_id: "pointer"`, hashing each parsed `pointer` section body), `.aw/system/workflows/templates/plans-README.md`, and `.aw/system/workflows/assess/assess.md`, leaving all unrelated entries (including assess IPD templates updated by `86zaq-fez18`) untouched.
  - Depends on: E-02, E-03, E-04
  - Expected outcome: Every updated managed file and section in `.aw/system/managed-sections.json` matches its on-disk `manifest.hash_content` digest with zero drift, `python3 tools/regen_agents_block.py --check` exits 0, and `tests/test_agents_section_records.py` passes.
  - Action receipt: commit:7e7a250fb3cfde5662ff90b460dad78442b5042f
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/engine.py::agents_managed_block(target_layout="aw")` currently measures 8,134 UTF-8 bytes against the hard 8,192-byte budget enforced by `tests/test_walktest_offline.py` and `tests/test_instrdiscovery_install_upgrade.py` (58 bytes of headroom; `legacy` layout measures 7,961 bytes with 231 bytes of headroom). Any wording added to `agents_pointer_prose` must fit within 8,192 bytes for both layouts without dropping any link or rule tested by `tests/test_walktest_offline.py`, `tests/test_records_readme_pointers.py`, or `tests/test_instrdiscovery_install_upgrade.py`.
- Commit `0cafb4263` shortened `aw ipd coverage <id6>` to `coverage` in `agent_workflows/engine.py::agents_pointer_prose`, causing 4 pre-existing test failures in `tests/test_walktest_offline.py` (`test_live_agents_block_w2_w8_w10_plan_and_backlog_discovery` and `test_fresh_install_live_managed_block_resolves_plan_authoring_and_lifecycle_destinations`, both `aw` and `legacy` layouts). Restoring `aw ipd coverage <id6>` (+11 bytes) in `E-01` resolves that regression.
- `tests/test_walktest_offline.py::test_fresh_install_live_managed_block_resolves_status_comms_and_prompt_destinations` asserts that a freshly installed repository's `.aw/AGENT_QUICKSTART.md` equals `engine._AGENT_QUICKSTART_TEMPLATE` byte-for-byte; this repository's tracked `.aw/AGENT_QUICKSTART.md` must be synced to match `engine._AGENT_QUICKSTART_TEMPLATE` and checked directly in `V-02`.
- Both `agent_workflows/engine.py::RETIRED_SCAFFOLD_README_HASHES["plans"]` (checked via `agent_workflows/engine.py::classify_records_root_readme` in `tests/test_retired_scaffold_readme_hashes.py` and `tests/test_doctor_doc_parity.py`) and `.aw/system/managed-sections.json` (checked by `tests/test_agents_section_records.py` and `tools/regen_agents_block.py --check`) store **normalized** SHA-256 digests computed by `agent_workflows/manifest.py::hash_content`, never raw `hashlib.sha256` bytes.
- `tools/regen_agents_block.py` reconciles `AGENTS.md` and its `pointer` manifest section only and never touches `GEMINI.md` or unrelated manifest entries. The `pointer` manifest section for `GEMINI.md`, `.aw/system/workflows/templates/plans-README.md`, and `.aw/system/workflows/assess/assess.md` currently lag commit `0cafb4263` (the manifest holds pre-`0cafb4263` digests for `plans-README.md` and `assess.md`), so `E-02` and `E-05` bring all four into alignment.
- `.aw/system/workflows/templates/plans-README.md` (219 lines, general installed template) and `.aw/records/plans/README.md` (556 lines, repository-specific guide) are distinct files that both require updates while keeping zero dangling doc references and zero em or en dashes.
- User-facing prose (READMEs, quickstarts, and workflow guides) must contain zero em dashes (`\u2014`) or en dashes (`\u2013`).
- The real `aw oq` CLI verbs implemented in `agent_workflows/oq_cli.py` are `add` (`aw oq add <id6> --from-json <FILE|->`), `revise`, `list`, `show`, `resolve`, `defer`, and `check` (never `aw oq open`).

## Findings

| ID | Severity | Area | Evidence | Impact |
|---|---|---|---|---|
| F-01 | High | `agent_workflows/engine.py::agents_pointer_prose`, `AGENTS.md`, `GEMINI.md` | The always-loaded managed pointer block never mentions `aw oq` or `aw.question/v2`. | Authors have no prompt-time pointer to the structured `aw oq add` command. |
| F-02 | High | `agent_workflows/engine.py::_AGENT_QUICKSTART_TEMPLATE`, `.aw/AGENT_QUICKSTART.md` | The `## Which command writes which field` table omits `aw oq` completely. | Agents consulting the command-to-field reference find no CLI verb for open questions and fall back to hand-writing Markdown. |
| F-03 | High | `.aw/system/workflows/templates/plans-README.md`, `.aw/records/plans/README.md`, `.aw/system/workflows/assess/assess.md` | Neither the plans README template/mirror nor the assess workflow mentions `aw oq add <id6> --from-json <FILE|->` or `aw.question/v2`. | Plans drafted via `/aw-assess` or backlog graduation rely on legacy Markdown `### OQ-*` conventions. |
| F-04 | Medium | `agent_workflows/engine.py::agents_pointer_prose`, `GEMINI.md`, `.aw/system/managed-sections.json` | Commit `0cafb4263` shortened `aw ipd coverage <id6>` to `coverage` (failing 4 tests in `tests/test_walktest_offline.py`) and left the `pointer` section of `GEMINI.md`, `plans-README.md`, and `assess.md` lagging in `.aw/system/managed-sections.json`. | `tests/test_walktest_offline.py` fails until `aw ipd coverage <id6>` is restored, and `GEMINI.md` / manifest entries drift until reconciled with `manifest.hash_content`. |

## Proposed changes (ordered, validatable)

1. Update `agent_workflows/engine.py::agents_pointer_prose` to cite `aw oq add <id6> --from-json <FILE|->` (`aw.question/v2`, never legacy `### OQ-*`) and restore `aw ipd coverage <id6>` in `### Acting on a backlog item` (keeping `dependencies set`), tightening adjacent phrasing so both `aw` and `legacy` layouts stay `<= 8,192` UTF-8 bytes with zero em or en dashes; add the 7-verb `aw oq` row to `_AGENT_QUICKSTART_TEMPLATE`.
2. Run `python3 tools/regen_agents_block.py` for `AGENTS.md`, apply `engine.merge_aw_block` to `GEMINI.md`, and write `engine._AGENT_QUICKSTART_TEMPLATE` to `.aw/AGENT_QUICKSTART.md`.
3. Add the pre-edit `agent_workflows/manifest.py::hash_content` digest of `.aw/system/workflows/templates/plans-README.md` to `agent_workflows/engine.py::RETIRED_SCAFFOLD_README_HASHES["plans"]`, and document `aw oq add|revise|list|show|resolve|defer|check` (`aw.question/v2`, per `/aw-askme`) in both `.aw/system/workflows/templates/plans-README.md` and `.aw/records/plans/README.md`.
4. Document `aw oq add <id6> --from-json <FILE|->` (`aw.question/v2`, per `/aw-askme`) in `.aw/system/workflows/assess/assess.md#Operating mode (assess, then propose)` and `.aw/system/workflows/assess/assess.md#The IPD you produce`.
5. Update the normalized `manifest.hash_content` SHA-256 digests in `.aw/system/managed-sections.json` for the `pointer` section keys of `AGENTS.md` and `GEMINI.md` (`logical_id: "pointer"`), `.aw/system/workflows/templates/plans-README.md`, and `.aw/system/workflows/assess/assess.md`.

## Deferred / out of scope (with reason)

- Updating IPD scaffold skeletons and assess IPD templates (owned by prerequisite plan `86zaq-fez18`).
  - Carrier: 86zaq-fez18
  - Carrier-Evidence: .aw/records/plans/executed/20261231-oqv2scaffold-01-86zaq-fez18-stop-scaffolding-legacy-v1-oq-stubs-in-ipd-skeletons-and-ass.ipd.md
- Updating runner preflight behavior and production prompt lines in `agent_workflows/runner_shared.py` (owned by sibling plan `22ses-kos92`).
  - Carrier: 22ses-kos92

## Scope check

- Over-scope: none. Every file in `scope_paths` is one of the four authoring surfaces requested in backlog item `28wet-toy35` or its required repository mirror/manifest hash file.
- Under-scope: none. All four requested documentation surfaces, both `AGENTS.md` and `GEMINI.md`, `.aw/records/plans/README.md`, `RETIRED_SCAFFOLD_README_HASHES`, and `.aw/system/managed-sections.json` are covered.

## Required tests / validation

- Measure exact UTF-8 byte lengths of `engine.agents_managed_block(target_layout="aw")` and `engine.agents_managed_block(target_layout="legacy")` and confirm both are `<= 8,192`.
- Run `python3 tools/regen_agents_block.py --check` and confirm exit 0.
- Run targeted suites: `python3 -m pytest tests/test_walktest_offline.py tests/test_instrdiscovery_install_upgrade.py tests/test_records_readme_pointers.py tests/test_agents_section_records.py tests/test_retired_scaffold_readme_hashes.py tests/test_doctor_doc_parity.py tests/test_engine_restored_behavior.py`.
- Run the core test suite bare: `python3 -m pytest`, plus `aw check citations`.

## Spec / documentation sync

- Updates `AGENTS.md`, `GEMINI.md`, `.aw/AGENT_QUICKSTART.md`, `.aw/system/workflows/templates/plans-README.md`, `.aw/records/plans/README.md`, `.aw/system/workflows/assess/assess.md`, and `.aw/system/managed-sections.json`. No `.spec.md` edits are needed in this plan.

## Open questions

No open questions.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition; as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste Python output printing the exact UTF-8 byte lengths of `engine.agents_managed_block(target_layout="aw")` and `engine.agents_managed_block(target_layout="legacy")` (both `<= 8,192`), confirming both contain `aw oq add`, `aw.question/v2`, and `aw ipd coverage <id6>` with zero `\u2014` or `\u2013` characters, and confirming `engine._AGENT_QUICKSTART_TEMPLATE` contains `aw oq add`, `revise`, `list`, `show`, `resolve`, `defer`, `check`, `aw.question/v2`, and `/aw-askme` with zero `\u2014` or `\u2013` characters.
  - Observed evidence: Python verification on `agent_workflows/engine.py` (commit `7e7a250fb3cfde5662ff90b460dad78442b5042f`, exit 0):
    ```text
    layout=aw utf8_bytes=8188 <=8192=True
      aw contains 'aw oq add': True
      aw contains 'aw.question/v2': True
      aw contains 'aw ipd coverage <id6>': True
      aw zero_em_en_dashes: True
    layout=legacy utf8_bytes=8015 <=8192=True
      legacy contains 'aw oq add': True
      legacy contains 'aw.question/v2': True
      legacy contains 'aw ipd coverage <id6>': True
      legacy zero_em_en_dashes: True
    _AGENT_QUICKSTART_TEMPLATE all_tokens_and_zero_dashes: True
    ```
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: Paste Python verification output confirming `.aw/AGENT_QUICKSTART.md == engine._AGENT_QUICKSTART_TEMPLATE` and that the `pointer` section `.body` returned by `engine.parse_aw_block(...)` for both `AGENTS.md` and `GEMINI.md` equals `engine.agents_pointer_prose(target_layout="aw")`, plus actual runner output of `python3 -m pytest tests/test_walktest_offline.py tests/test_instrdiscovery_install_upgrade.py tests/test_records_readme_pointers.py`.
  - Observed evidence: Python equality check and targeted pytest (commit `7e7a250fb3cfde5662ff90b460dad78442b5042f`, exit 0):
    ```text
    .aw/AGENT_QUICKSTART.md == engine._AGENT_QUICKSTART_TEMPLATE: True
    AGENTS.md pointer .body == engine.agents_pointer_prose(target_layout="aw"): True
    GEMINI.md pointer .body == engine.agents_pointer_prose(target_layout="aw"): True
    ...........................................................              [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    59 passed in 4.86s
    ```
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: Paste actual runner output of `python3 -m pytest tests/test_retired_scaffold_readme_hashes.py tests/test_doctor_doc_parity.py tests/test_records_readme_pointers.py` showing all tests pass, plus Python verification confirming `.aw/system/workflows/templates/plans-README.md` and `.aw/records/plans/README.md` both document `aw oq add <id6> --from-json <FILE|->`, `aw.question/v2`, and `/aw-askme` with zero `\u2014` or `\u2013` characters.
  - Observed evidence: Targeted pytest and Python token/dash verification (commit `7e7a250fb3cfde5662ff90b460dad78442b5042f`, exit 0):
    ```text
    ..................                                                       [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    18 passed in 4.17s
    .aw/system/workflows/templates/plans-README.md: all_required_tokens=True zero_em_en_dashes=True
    .aw/records/plans/README.md: all_required_tokens=True zero_em_en_dashes=True
    ```
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: Paste `git show HEAD -- .aw/system/workflows/assess/assess.md` (or `git diff .aw/system/workflows/assess/assess.md` before committing) and Python verification confirming `aw oq add <id6> --from-json <FILE|->`, `aw.question/v2`, and `/aw-askme` guidance with zero `\u2014` or `\u2013` characters.
  - Observed evidence: `git show HEAD -- .aw/system/workflows/assess/assess.md` and Python verification (commit `7e7a250fb3cfde5662ff90b460dad78442b5042f`, exit 0):
    ```diff
    diff --git a/.aw/system/workflows/assess/assess.md b/.aw/system/workflows/assess/assess.md
    index 80454eb31..562d8008f 100644
    --- a/.aw/system/workflows/assess/assess.md
    +++ b/.aw/system/workflows/assess/assess.md
    @@ -165,7 +165,10 @@ Then read the selected lens file and adopt its focus, lead personas, and rubric.
        `aw path records`. When `aw` tooling is unavailable, write the IPD using `templates/ipd.md`,
        named per the project's filename convention. In an `aw`-managed repository, resolve
        `Item-Dependencies` with `aw ipd dependencies set <id6> none|<edge...>` (or pass
    -   `--dependencies` on `aw ipd scaffold` or `aw ipd set to-review`), then transition the
    +   `--dependencies` on `aw ipd scaffold` or `aw ipd set to-review`). Record any unresolved
    +   human decision with `aw oq add <id6> --from-json <FILE|->` (`aw.question/v2`, authored per
    +   `/aw-askme`) rather than legacy Markdown `### OQ-*` stubs, and leave `## Open questions` as
    +   `None.` when no human decisions remain. Then transition the
        plan with `aw ipd set to-review <id6> --message "/aw-assess <concern> (<agent/model>):
        assessed; proposed N changes"` (assess produces a complete proposal, which is review-ready
        by default; leave it `draft` only if you are deliberately emitting a stub). Never hand-edit
    @@ -195,8 +198,11 @@ Use `templates/ipd.md`. It must contain: goal and concern; scope (and any
     `$ARGUMENTS` narrowing); the project conventions discovered; a findings table
     (severity + Remediation Risk + persona + evidence); proposed changes as ordered,
     validatable steps with Remediation Risk; deferred items with the named axis; required
    -tests/validation; spec/doc sync if behavior changes; open questions; and an explicit
    -**approval and execution gate** stating the plan must be human-approved before
    +tests/validation; spec/doc sync if behavior changes; open questions (record any
    +unresolved human decisions with `aw oq add <id6> --from-json <FILE|->` using
    +`aw.question/v2` authored per `/aw-askme` rather than legacy Markdown `### OQ-*`
    +stubs, and leave `## Open questions` as `None.` when no human decisions remain); and an
    +explicit **approval and execution gate** stating the plan must be human-approved before
     execution and is not auto-run.
    ```
    ```text
    .aw/system/workflows/assess/assess.md: all_required_tokens=True zero_em_en_dashes=True
    ```
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: Paste Python verification using `agent_workflows/manifest.py::hash_content` confirming `.aw/system/managed-sections.json` entries for the `pointer` section keys of `AGENTS.md` and `GEMINI.md` (`logical_id: "pointer"`, hashing each `engine.parse_aw_block` `pointer` section `.body`), `.aw/system/workflows/templates/plans-README.md`, and `.aw/system/workflows/assess/assess.md` match on-disk normalized digests, plus actual runner output of `python3 tools/regen_agents_block.py --check`, `python3 -m pytest tests/test_agents_section_records.py tests/test_engine_restored_behavior.py`, bare `python3 -m pytest`, and `aw check citations`.
  - Observed evidence: Normalized `manifest.hash_content` check, `regen_agents_block.py --check`, targeted pytest, `aw check citations`, and bare `python3 -m pytest` (all exit 0 on commit `7e7a250fb3cfde5662ff90b460dad78442b5042f`):
    ```text
    AGENTS.md#aw:pointer: logical_id=pointer sha256=a6dee20ee2d8aa55f444686ee46de3f3530f59c5a01283e680eac34346de657b match=True
    GEMINI.md#aw:pointer: logical_id=pointer sha256=a6dee20ee2d8aa55f444686ee46de3f3530f59c5a01283e680eac34346de657b match=True
    .aw/system/workflows/templates/plans-README.md: sha256=0ebe86faacaa06d4e43665896462379d67232177e902edfeca1532f8eac89826 match=True
    .aw/system/workflows/assess/assess.md: sha256=54fe3d375386f2d87ccbe50be1cf16631c5bf44639a80b5d3f4699edfd59f2da match=True
    Up to date: AGENTS.md managed block and section records.
    ......................................                                   [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    38 passed in 3.74s
    0 unresolved citation(s) across 3 file(s) (158 checked)
    ```
    Bare `python3 -m pytest` (exit 0):
    ```text
    NOTE: 12621 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    4072 passed, 1 skipped, 7 warnings in 28.96s
    ```
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract (do not execute before explicit human approval):

1. **Open questions:** No open questions remain.
2. **Scope fence:** Declared `scope_paths` are `agent_workflows/engine.py`, `AGENTS.md`, `GEMINI.md`, `.aw/AGENT_QUICKSTART.md`, `.aw/system/managed-sections.json`, `.aw/system/workflows/templates/plans-README.md`, `.aw/records/plans/README.md`, and `.aw/system/workflows/assess/assess.md`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize.
3. **Honesty rule:** Paste actual runner output for every test and command reported in `Observed evidence`; never claim un-run tests passed.
4. **Path-scoped commits:** Commit only this plan's changed files via `aw commit 79mab-keg49 -- <paths>`. Never run `git add -A`, bare `git add`, or `git commit -a`, and never push without an explicit human request or directive.
5. **Lifecycle transition:** In a managed lane (`AW_EXECUTION_ROLE=worker`), report results and let the runner finalize. Outside a managed lane, run `aw ipd finalize 79mab-keg49 --actor <agent/model> --message "<summary>" --apply` after all validation passes; never hand-move this file with `git mv`.
