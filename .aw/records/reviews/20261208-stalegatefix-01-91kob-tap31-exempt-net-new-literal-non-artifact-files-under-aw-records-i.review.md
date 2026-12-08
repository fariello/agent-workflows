---
subject: 91kob-tap31
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/91kob-tap31.jsonl; use `aw show 91kob-tap31`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 91kob-tap31

## Subject-Path

.aw/records/plans/pending/20261208-stalegatefix-01-91kob-tap31-exempt-net-new-literal-non-artifact-files-under-aw-records-i.ipd.md

## Round 1

Pre-execution plan review conducted 2026-12-08 at `standard` tier against the current repository state. Structural preflight `aw ipd lint --phase author --agent` passed (exit 0, `outcome: clean`, 0 findings). All cited code, tests, specifications, and records (`agent_workflows/check_engine.py`, `agent_workflows/artifact_naming.py`, `agent_workflows/ipd_schema.py`, `agent_workflows/status_set.py`, `agent_workflows/runner_shared.py`, `tests/test_scope_path_target_stale.py`, `tests/test_scope_path_stale_companion.py`, `tests/test_scope_paths_status_agnostic.py`, `tests/test_cutover_log_reviews_prompts_and_checks.py`, `tests/test_companion_doctor_and_carriers.py`, backlog `32saq-nid92`, specification `76hik-sih74` Sections 2.5c and 5.7, and sibling plan `67gaq-zij25`) were verified directly from repository files. Four findings (`PR-001`..`PR-004`) were identified, all with `Low` overall Remediation Risk, and fixed in place. Post-revision `aw ipd lint --phase review-finalize --agent` passed cleanly (exit 0, 0 findings). Zero open blocking questions remain.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Goal`, `## Approval and execution gate` | Called graduated backlog `32saq-nid92` "open", claimed `stale_record_scope_paths` flags path traversal, and used legacy `Status: approved` | Names `32saq-nid92` as graduated, distinguishes symlink/root-boundary escapes in `stale_record_scope_paths` from `ipd_schema.parse_scope_paths` `..` rejection, and updates `Status: approved` to `status: approved` | Check P technical writing and R1 accuracy (`PR-001`, `PR-004`) |
| `E-01` item 1 | Added `".roadmap.md"` and `".comms.md"` to `_RECORDS_ARTIFACT_FACETS`, omitting `".other.md"` | Adds `".roadmap.md"`, `".comms.md"`, and `".other.md"` to cover every facet in `artifact_naming.ARTIFACT_TYPE_FACETS` plus `".research.md"` | Check R4 completeness (`PR-003`) |
| `E-02` item 3, `## Proposed changes`, `V-01`, `V-02` | Demanded `SCOPE_STALE_VANISHED` for `.aw/records/../../outside_readme.md` (which `ipd_schema.parse_scope_paths` rejects before `stale_record_scope_paths` runs) and omitted singular `archive/` for archived research | Tests symlinked `README.md`, symlinked parent directory under `.aw/records/specs/candidates/auth`, and `.aw/records/` (`target == records_dir`) for `SCOPE_STALE_VANISHED`, and specifies `.aw/records/research/archive/` (singular) per `check_engine._RETIRED_PATH_SEGMENTS` | Check R1 & R2 test feasibility (`PR-001`, `PR-003`) |
| `## Deferred / out of scope` | Attributed wiring `stale_record_scope_paths` into freeze-time preflight to `- Carrier: 67gaq-zij25` | Replaces false `- Carrier: 67gaq-zij25` with `- Carrier-Declined:` accurately noting `execute_item_core` already refuses zero-turn (preserved intact by `67gaq-zij25` L92) | Check R1 & R2 carrier truthfulness (`PR-002`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

- Checked: `.aw/records/meta/91kob-tap31.jsonl` (`plan_role: child`, `order: 1`, `set: stalegatefix`, `from_backlog: 32saq-nid92`, `blocks_release: next`, `item_dependencies: none`, `work_kind: bug`, 3 `scope_paths`), plan file (4 `E-*` items across 4 task groups, 4 `V-*` items, 0 open questions).

1. Yes - modifies `agent_workflows/check_engine.py::stale_record_scope_paths` (shared by `aw check` and `runner_shared.py::execute_item_core` across `oc`, `agy`, `kiro`) and amends approved specification `76hik-sih74` Section 5.7 (`scope_paths` declares `.aw/records/specs/**/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md`).
2. Yes - modifies the records-root containment and stale-target dispatch gate (`stale_record_scope_paths`), which guards against symlink escapes outside `records_dir` and stale-pointer dispatch.
3. No - bounded 4-item plan modifying 1 production file (`agent_workflows/check_engine.py`), 1 test file (`tests/test_scope_path_target_stale.py`), and 1 specification section (`76hik-sih74` Section 5.7).
4. Yes - `scope_paths` in `.aw/records/meta/91kob-tap31.jsonl` lists all 3 modified targets.
5. Yes - a bug in `_is_tracked_record_path` or containment ordering could silently bypass stale-pointer refusal for moved-terminal or vanished tracked records, or allow symlink escapes outside `records_dir`.

Tier: `standard`.

### Step R1

- Checked: `agent_workflows/check_engine.py` (`is_retired` L1336, `_RETIRED_PATH_SEGMENTS`, `_RETIRED_STATUSES`, `_RECORDS_ARTIFACT_FACETS`, `stale_record_scope_paths` L11936-12036, `check_scope_path_target_stale` L12039-12093), `agent_workflows/artifact_naming.py` (`ARTIFACT_TYPE_FACETS`, `parse_clustered`, `identity_parts` L315, `parse_legacy_timestamp` L291), `agent_workflows/ipd_schema.py` (`parse_scope_paths`), `agent_workflows/status_set.py` (`detect_artifact_type`), `tests/test_scope_path_target_stale.py` (`test_15_predicate_non_artifact_basename_vanished_empty_resolved` L630, `test_16_dispatch_no_orphan_prompt_on_refusal` L649, `oc_runipd.execute_item` and `agy_runipd.execute_item` dispatch tests), backlog `32saq-nid92` (`graduated`), specification `76hik-sih74` (Section 2.5c L493, Section 5.7 L1612-1640), and sibling plan `67gaq-zij25` (L92). Fixed impossible `..` traversal assertion (`PR-001`), false `- Carrier: 67gaq-zij25` attribution (`PR-002`), missing `".other.md"` facet and singular `archive/` segment (`PR-003`), and `32saq-nid92` graduated status wording (`PR-004`).

### Step R2

- Checked: E/V bijection (`E-01`..`E-04` map 1:1 to `V-01`..`V-04`), `scope_paths` (all 3 declared paths match planned changes with zero over-scope or under-scope files, and spec `76hik-sih74` is declared with `--ack-spec-edits` noted in the gate), `item_dependencies: none`, concrete behavioral evidence and runtime-demonstration reachability in every `V-*` item, `aw ipd lint --phase author --agent` and `aw ipd lint --phase review-finalize --agent` (both clean, exit 0), and complete execution contract in `## Approval and execution gate` (updated `Status: approved` to `status: approved` under `PR-004`). Not an orchestrator (`plan_role: child`), so `IPD-S407`/`IPD-S408` do not apply.

### Step R3

- Checked: Records-root containment (`not target.is_relative_to(records_dir) or target == records_dir` -> `SCOPE_STALE_VANISHED`) remains strictly BEFORE `target.exists()` and BEFORE `_is_tracked_record_path`, so symlinked files or symlinked parent directories under `.aw/records/` pointing outside `records_dir` remain refused even for non-artifact basenames like `README.md`, while literal `..` escapes remain refused by `ipd_schema.parse_scope_paths`. Pure filesystem predicate introduces no subprocesses, no Git calls, no secrets, and no privilege bypasses. Approved spec edit in `E-03` is declared in `Scope-Paths` and explicitly preserves the Section 2.5c `--ack-spec-edits` gate.

### Step R4

- Checked: Single shared predicate `check_engine.stale_record_scope_paths` covers both `aw check` and `runner_shared.execute_item_core` across `oc`, `agy`, and `kiro` with zero duplication; `_RECORDS_ARTIFACT_FACETS` aligns with `artifact_naming.ARTIFACT_TYPE_FACETS` (`PR-003`); `identity_parts` fallback covers research `.<model>.<kind>.md` and attributed clustered files; `57had-quk33` declared move-pair exemption and `tests/test_scope_path_target_stale.py` Finding F-10 non-cross-resolution guarantee remain intact; P16 behavioral tests in `E-02`; right-sizing (4 cohesive E-items across 3 declared targets, no split needed); and truthful `## Spec / documentation sync` covering `76hik-sih74` Section 5.7 (`E-03`) with zero em/en dashes.

### Step S5

- Checked: Plan has zero pre-existing open questions (`## Open questions`: `None.`). All four findings (`PR-001`..`PR-004`) have `Low` overall Remediation Risk and were fixed in place. Zero open or deferred findings remain, zero irreversible autonomous decisions were made, and zero human decisions are required.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | HIGH | IN-SCOPE | R1 References and R2 Executability | `agent_workflows/ipd_schema.py` (`parse_scope_paths`), `agent_workflows/check_engine.py:11960-11991` (`stale_record_scope_paths`), plan `E-02` (`L49`), `## Goal` (`L12`), `## Proposed changes` (`L115`), `V-01` (`L152`), `V-02` (`L157`) | `E-02` item 3 bullet 5 required a test asserting that `.aw/records/../../outside_readme.md` classifies as `SCOPE_STALE_VANISHED` in `stale_record_scope_paths` and is refused at dispatch. Verified directly: `ipd_schema.parse_scope_paths(".aw/records/../../outside_readme.md")` returns an error list (`parent-directory escape ('..') is not allowed`), causing `stale_record_scope_paths` (`L11960`) to return `[]` rather than `SCOPE_STALE_VANISHED`. As written, `E-02`'s traversal assertion cannot pass. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02` item 3 bullet 5, `## Goal`, `## Proposed changes`, `V-01`, and `V-02` to test the real containment boundaries exercised by `stale_record_scope_paths` (symlinked `README.md`, symlinked parent directory under `.aw/records/specs/candidates/auth`, and `.aw/records/` where `target == records_dir`), noting that literal `..` escapes are rejected earlier by `ipd_schema.parse_scope_paths` (recommendation strength: very strong). |
| PR-002 | HIGH | IN-SCOPE | R1 References and R2 Carrier Truthfulness | `.aw/records/plans/pending/20261208-runpreflight-02-67gaq-zij25-wire-guaranteed-fail-gate-preflight-into-freeze-time-refusal.ipd.md:92`, plan `## Deferred / out of scope` (`L125-126`) | `## Deferred / out of scope` attributed "Wiring `stale_record_scope_paths` into freeze-time preflight before queue execution" to `- Carrier: 67gaq-zij25`. Verified directly in `67gaq-zij25` L92: `67gaq-zij25` keeps `stale_record_scope_paths` at its existing zero-turn dispatch seam inside `runner_shared.py::execute_item_core` and does not wire it into freeze-time preflight. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced `- Carrier: 67gaq-zij25` with `- Carrier-Declined:` explaining accurately that `execute_item_core` already refuses stale record targets zero-turn before prompt creation or lane allocation, which `67gaq-zij25` preserves intact (recommendation strength: very strong). |
| PR-003 | MEDIUM | IN-SCOPE | R1 References and R4 Completeness | `agent_workflows/artifact_naming.py` (`ARTIFACT_TYPE_FACETS`), `agent_workflows/check_engine.py:1336` (`is_retired`, `_RETIRED_PATH_SEGMENTS`), plan `E-01` (`L21`), `E-02` (`L48`) | `E-01` item 1 expanded `_RECORDS_ARTIFACT_FACETS` with `".roadmap.md"` and `".comms.md"` but omitted `".other.md"` from `artifact_naming.ARTIFACT_TYPE_FACETS`; `E-02` item 3 bullet 4 described an "archived clustered research file" expecting `SCOPE_STALE_MOVED_TERMINAL` without naming singular `archive/` per `check_engine._RETIRED_PATH_SEGMENTS`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `".other.md"` alongside `".roadmap.md"` and `".comms.md"` in `E-01` item 1, and specified `.aw/records/research/archive/` (singular `archive`) in `E-02` item 3 bullet 4 and `V-02` (recommendation strength: strong). |
| PR-004 | LOW | IN-SCOPE | Check P Technical Writing and R1 Factual Accuracy | `.aw/records/backlog/graduated/20261122-stalegatefix-01-32saq-nid92-scope-gate-refuses-new-literal-record-file.backlog.md:3`, `.aw/system/workflows/technical-writing/technical-writing.md:29-37`, plan `L12`, `L176` | `## Goal` described graduated backlog item `32saq-nid92` as "open" and combined complex clauses into one long sentence; `## Approval and execution gate` used legacy capitalized `Status: approved` instead of the YAML mirror key `status: approved`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Goal` to name `32saq-nid92` as graduated and split into clear active sentences; updated `Status: approved` to `status: approved` in `## Approval and execution gate` (recommendation strength: strong). |
