---
subject: 98dut-cix72
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/98dut-cix72.jsonl; use `aw show 98dut-cix72`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 98dut-cix72

## Subject-Path

.aw/records/plans/pending/20261208-promptmetai-01-98dut-cix72-normalize-plural-record-type-and-reject-unknown-types-in-art.ipd.md

## Round 1

Pre-execution plan review conducted 2026-12-09 at `standard` tier against the current repository state. Structural preflight `aw ipd lint --phase author --agent` passed (exit 0, `outcome: clean`, 0 findings). All cited code, tests, and records (`agent_workflows/artifact_meta.py`, `agent_workflows/check_engine.py`, `agent_workflows/status_set.py`, `agent_workflows/selectors.py`, `agent_workflows/runner_shared.py`, `agent_workflows/cli.py`, `agent_workflows/meta_cli.py`, `agent_workflows/attention.py`, `agent_workflows/research_index.py`, `agent_workflows/artifact_rename.py`, `agent_workflows/production_checks.py`, `agent_workflows/run_preflight.py`, `tests/test_artifact_meta_legacy.py`, `tests/test_readers_check_engine.py`, `tests/test_prompts_set_surface.py`, and backlog `60sit-pax21`) were verified directly from repository files, including an AST audit of all 202 `read_text(..., record_type=...)` call sites across `agent_workflows/` and `tests/`. Four findings (`PR-001` HIGH, `PR-002` MEDIUM, `PR-003`..`PR-004` LOW) were identified, all with `Low` overall Remediation Risk, and fixed in place. Post-revision `aw ipd lint --phase review-finalize --agent` passed cleanly (exit 0, 0 findings). Zero open blocking questions remain.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Goal` | Stated "This Implementation Plan Document (IPD) graduates backlog item `60sit-pax21`." | States "This Implementation Plan Document (IPD) implements graduated backlog item `60sit-pax21`." | Check P factual accuracy (`PR-003`) |
| `## Findings` row 4 | Claimed every non-`None` literal `record_type` passed to `read_text` in `agent_workflows/` and `tests/` is a `SUPPORTED_TYPES` member | Documents the one non-`SUPPORTED_TYPES` literal caller (`agent_workflows/runner_shared.py` L51528-51538 passing `record_type="review"` inside `try ... except Exception: r_kind = "gate"`) and explains why rejecting `"review"` preserves its `"gate"` fallback | Check R1 call-site accuracy (`PR-002`) |
| `## Open questions` (`OQ-01`, `OQ-02`) | Resolved rationales omitted recommendation strength labels | Appends `Recommendation strength: very strong.` to `OQ-01` and `Recommendation strength: strong.` to `OQ-02` | Check S5 (MD-9) and Check P (`PR-004`) |
| `## Approval and execution gate` | Omitted resolved open-questions declaration and scope fence, used legacy `Status: approved`, and omitted prohibition of hand-`git mv` and runner versus standalone finalize ownership | Adds complete numbered execution contract covering `status: approved`, resolved open questions (`OQ-01`, `OQ-02`), declared `scope_paths` fence with two-way finalize reconciliation, honesty rule, path-scoped `aw commit` / never-push, prohibition of hand-`git mv` to `.aw/records/plans/executed/`, and runner versus standalone finalize ownership | Check R2 and S7 execution contract (`PR-001`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

- Checked: `.aw/records/meta/98dut-cix72.jsonl` (`plan_role: child`, `order: 1`, `set: promptmetai`, `from_backlog: 60sit-pax21`, `blocks_release: next`, `item_dependencies: none`, `work_kind: bug`, `priority: low`, 2 `scope_paths`), plan file (2 `E-*` items across 2 task groups, 2 `V-*` items, 2 resolved non-blocking open questions `OQ-01` and `OQ-02`).

1. Yes - changes the public contract of `agent_workflows/artifact_meta.py::read_text(text, *, record_type=None)` (202 call sites across `agent_workflows/` and `tests/`) to normalize plural `_LEGACY_PLURAL_TO_TYPE` names to canonical singular `SUPPORTED_TYPES` and raise `ValueError` for invalid `record_type` values.
2. No - modifies only `agent_workflows/artifact_meta.py` and `tests/test_artifact_meta_legacy.py`; does not touch private-data, commit, worktree-isolation, merge, or sandbox guard code.
3. No - bounded 2-item plan across 2 task groups modifying 1 production file and 1 unit-test file.
4. Yes - `scope_paths` in `.aw/records/meta/98dut-cix72.jsonl` lists both modified files (`agent_workflows/artifact_meta.py`, `tests/test_artifact_meta_legacy.py`).
5. Yes - `artifact_meta.read_text` is a core metadata parser used across `check_engine`, `attention`, `selectors`, `status_set`, `runner_shared`, `cli`, `meta_cli`, and `research_index`; rejecting an active caller's `record_type` would raise unhandled `ValueError` during scanning or gating.

Tier: `standard`.

### Step R1

- Checked: `agent_workflows/artifact_meta.py` (`SUPPORTED_TYPES` L86-95, `_LEGACY_PLURAL_TO_TYPE` L9357-9366, `_normalize_legacy_types` L9395, `_infer_record_type_from_rel_path` L2928, `_parse_metadata_comment` L3809-3860, `read_text` L6528-6715 including BOM stripping `L6543`, prompt comment check `L6637`, and lowercase `kind` normalization for `ipd` `L6683`), `agent_workflows/check_engine.py` (`SUPPORTED` L80-89, `_identity_declared_values` L3664-3705, L2369-2450, L3875-3920, L6821, L7065-7085), `agent_workflows/status_set.py` (`TYPE_ALIASES` L94, `_RECORD_TYPE_TO_META_TYPE` L220), `agent_workflows/selectors.py` (`_META_TYPE_FOR_RECORD` L1037, L3747), `agent_workflows/runner_shared.py` (`L9945`, `L18348`, `L51528-51538`), `agent_workflows/cli.py` (`L21160`), `agent_workflows/meta_cli.py` (`L1099`), `agent_workflows/attention.py` (`L2138`, `L3062`), `agent_workflows/research_index.py` (`L1160`, `L1291`), `tests/test_artifact_meta_legacy.py` (all 6 cited `test_read_text_*` functions verified), `tests/test_readers_check_engine.py` (`test_identity_declared_values_prompt_headers` L1449-1508), `tests/test_prompts_set_surface.py`, and backlog `60sit-pax21` (`status: graduated`, `blocks_release: next`). An AST audit of all 202 `read_text(..., record_type=...)` call sites surfaced the one non-`SUPPORTED_TYPES` literal (`runner_shared.py` L51530 `record_type="review"` inside `try ... except Exception: r_kind = "gate"`), fixed in `## Findings` row 4 (`PR-002`). Fixed backlog graduated-status wording in `## Goal` (`PR-003`).

### Step R2

- Checked: E/V bijection (`E-01`..`E-02` map 1:1 to `V-01`..`V-02`), `scope_paths` (both declared files match planned edits with zero over-scope or under-scope files), `item_dependencies: none`, `from_backlog: 60sit-pax21` and `blocks_release: next` carried from `60sit-pax21`, concrete behavioral evidence and runtime-demonstration reachability in `V-01` and `V-02`, no hardcoded live-record or test counts, `aw ipd lint --phase author --agent` and `aw ipd lint --phase review-finalize --agent` (both clean, exit 0), and execution contract in `## Approval and execution gate` (completed under `PR-001`). Not an orchestrator (`plan_role: child`), so `IPD-S407`/`IPD-S408` do not apply.

### Step R3

- Checked: `_normalize_read_text_record_type` is a pure allowlist validator accepting only `None`, `SUPPORTED_TYPES`, and `_LEGACY_PLURAL_TO_TYPE` and failing closed with `ValueError` on any unknown, empty, whitespace-only, or non-string input. Introduces no subprocesses, filesystem I/O, secrets, outbound calls, or privilege bypasses, and eliminates silent empty-metadata acceptance when a caller passes a plural or misspelled `record_type`.

### Step R4

- Checked: Reuses the single authoritative `SUPPORTED_TYPES` and `_LEGACY_PLURAL_TO_TYPE` tables in `agent_workflows/artifact_meta.py` without coupling `artifact_meta.py` to `status_set.TYPE_ALIASES`. Normalizes `art_type` before `if not text:` so empty text, YAML front matter, prompt metadata comments (both `aw-prompt` and `aw-managed-prompt`, with and without UTF-8 BOM), and bullet metadata (including lowercase `- kind: child` on `"plans"`) all observe canonical singular `State.type`. All 202 repository call sites were audited (`runner_shared.py` L51528-51538 preserves `"gate"` via its `except Exception` guard). Uses P16 behavioral tests only, right-sized into 2 cohesive E-items across 2 files, with truthful `## Spec / documentation sync` and a Mermaid `flowchart TD` matching the normative text and code branches.

### Step S5

- Checked: Pre-existing open questions `OQ-01` and `OQ-02` are both non-blocking (`Blocking: no`), `Status: resolved`, `Owner: plan author`, grounded in repository evidence (`SUPPORTED_TYPES`, `_LEGACY_PLURAL_TO_TYPE`, `check_engine._identity_declared_values`, `status_set.TYPE_ALIASES`), and now carry explicit recommendation strengths (`PR-004`). All four findings (`PR-001`..`PR-004`) have `Low` overall Remediation Risk and were fixed in place. Zero open or deferred findings remain, zero irreversible autonomous decisions were made, and zero human decisions are required.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | HIGH | IN-SCOPE | R2 Executability and S7 Execution Contract | `.aw/records/plans/pending/20261208-promptmetai-01-98dut-cix72-normalize-plural-record-type-and-reject-unknown-types-in-art.ipd.md:152` (`## Approval and execution gate`), `.aw/system/workflows/plan-review/steps/r2-executability.md:59-62`, `.aw/system/workflows/plan-review/steps/s7-finalize.md:31-46` | `## Approval and execution gate` omitted two required execution-contract elements (resolved open questions declaration and declared `scope_paths` fence with two-way finalize reconciliation), used legacy capitalized `Status: approved` instead of `status: approved`, omitted the explicit prohibition against hand-rolled `git mv` to `.aw/records/plans/executed/`, and did not distinguish runner-driven (`aw oc run` / `aw agy run`, leave in `pending/`) versus standalone (`aw ipd begin` + `aw ipd finalize`) ownership. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced the gate paragraph with a complete numbered execution contract containing `status: approved`, resolved open questions (`OQ-01`, `OQ-02`), declared `scope_paths` fence with two-way finalize reconciliation (no stop clause), honesty rule, path-scoped `aw commit` / never-push, explicit prohibition against hand-`git mv` to `.aw/records/plans/executed/`, and runner versus standalone finalize ownership (recommendation strength: very strong). |
| PR-002 | MEDIUM | IN-SCOPE | R1 References and Factual Accuracy | `agent_workflows/runner_shared.py:51528-51538`, `.aw/records/plans/pending/20261208-promptmetai-01-98dut-cix72-normalize-plural-record-type-and-reject-unknown-types-in-art.ipd.md:47` (`## Findings` row 4) | `## Findings` row 4 claimed every non-`None` literal `record_type` passed to `read_text` in `agent_workflows/` and `tests/` is a `SUPPORTED_TYPES` member. Direct AST inspection of all 202 `read_text(..., record_type=...)` call sites found one non-`SUPPORTED_TYPES` literal: `agent_workflows/runner_shared.py:51528-51538` passes `record_type="review"` inside `try ... except Exception: r_kind = "gate"` (so raising `ValueError` preserves its existing `"gate"` fallback). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Findings` row 4 to accurately report the 201 conforming call sites plus the single `except Exception`-guarded `record_type="review"` caller in `agent_workflows/runner_shared.py:51528-51538` and explain why rejecting `"review"` preserves its `"gate"` fallback (recommendation strength: very strong). |
| PR-003 | LOW | IN-SCOPE | Check P Technical Writing and Factual Accuracy | `.aw/records/backlog/graduated/20261124-promptmetai-01-60sit-pax21-artifact-meta-read-text-silently-ignores-a-prompt.backlog.md:3`, `.aw/records/plans/pending/20261208-promptmetai-01-98dut-cix72-normalize-plural-record-type-and-reject-unknown-types-in-art.ipd.md:12` (`## Goal`) | `## Goal` stated "This Implementation Plan Document (IPD) graduates backlog item `60sit-pax21`.", whereas `60sit-pax21` is already at `status: graduated` under `.aw/records/backlog/graduated/`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Goal` to state "This Implementation Plan Document (IPD) implements graduated backlog item `60sit-pax21`." (recommendation strength: very strong). |
| PR-004 | LOW | IN-SCOPE | S5 Open Questions (MD-9) and Check P Technical Writing | `.aw/records/plans/pending/20261208-promptmetai-01-98dut-cix72-normalize-plural-record-type-and-reject-unknown-types-in-art.ipd.md:124,131` (`OQ-01`, `OQ-02`), `.aw/system/workflows/plan-review/steps/s5-questions.md:77` | `OQ-01` and `OQ-02` omitted the required recommendation strength label (`very weak`, `weak`, `medium`, `strong`, or `very strong`) per MD-9. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Appended `Recommendation strength: very strong.` to `OQ-01` and `Recommendation strength: strong.` to `OQ-02` (recommendation strength: very strong). |
