---
subject: 49hog-res12
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/49hog-res12.jsonl; use `aw show 49hog-res12`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 49hog-res12

## Subject-Path

.aw/records/plans/pending/20261207-adopttypes-02-49hog-res12-add-prompts-tree-adoption-smart-type-suggestion-and-metadata.ipd.md

## Round 1

Pre-execution plan review conducted 2026-12-08 at `standard` tier against the current repository state. Structural preflight `aw ipd lint --phase author --agent` passed (exit 0, `outcome: clean`, 0 findings). Every cited source module, test module, and record (`agent_workflows/artifact_adopt.py`, `agent_workflows/cli.py`, `agent_workflows/command_surface.py`, `agent_workflows/artifact_meta.py`, `agent_workflows/artifact_naming.py`, `agent_workflows/research_contract.py`, `pyproject.toml`, `tests/test_artifact_adopt.py`, `tests/test_cutover_log_readiness_status_refs_adopt.py`, `tests/test_model_vocab.py`, backlog item `56set-xes12`, and prerequisite child plan `98xuv-how20`) was verified directly from repository files. Five findings (`PR-001`..`PR-005`: 1 BLOCKER, 2 HIGH, 1 MEDIUM, 1 LOW) were identified, all with `Low` overall Remediation Risk, and fixed in place. One reversible design decision resolved from repository evidence was recorded in `### Decisions` (`D-1`). Post-revision `aw ipd lint --phase review-finalize --agent`, `aw check meta`, and `aw sanitize --agent` all passed cleanly. Zero blocking open questions remain.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Goal`, `## Scope check` | Cited `56set-xes12` under `.aw/records/backlog/open/`, used unexpanded `CLI`, and wrote legacy `Scope-Path` | Cites graduated `56set-xes12` under `.aw/records/backlog/graduated/`, expands `Command-Line Interface (CLI)` on first use, and writes `scope_paths` | Check R1 / Check P (`PR-005`) |
| `E-01` items 2-4, `V-01` | Omitted `model` from research-only inference options, did not mention updating `BodyIdentities.declared`, and did not specify parsing prompts via `artifact_naming.parse_clustered` inside `find_already_adopted` | Includes `model` as a research-only option when non-conflicting, includes `prompt_comment_declared` in `BodyIdentities.declared`, and specifies `artifact_naming.parse_clustered` (with legacy prompt comment fallback) for prompt scanning in `find_already_adopted` | Check R1 / R2 / R4 (`PR-001`, `PR-003`) |
| `E-02` items 2, 4, 5, `## Project conventions discovered`, `V-02` | Passed `repo_root` positionally to keyword-only `prompts.plan_new`, omitted mixed-flag refusal and `default="prompt"` set-id re-derivation, falsely stated `migration_import=True` skips `validate_new_events` leak checks, and omitted `not note_res.get("committed")` rollback check | Passes keyword `repo_root=repo_root`, refuses mixed research/prompt flags up front, uses `default="prompt"` on set-id collision re-derivation, accurately documents `validate_new_events` behavior (`_check_no_absolute_paths_in_text` and `_check_leak_sanitizer` still run), and checks `not note_res.get("committed")` for rollback | Check R1 / R2 / R3 / R4 (`PR-002`, `PR-003`) |
| `E-05` item 1, `V-01`, `V-03`, `V-04`, `V-05` | Passed `-o addopts=""` on targeted pytest commands (disabling `-n auto --dist=worksteal`) | Runs targeted `python3 -m pytest <paths> -v` under default `addopts` | Check R2 / R4 (`PR-004`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

- Checked: `.aw/records/meta/49hog-res12.jsonl` (`plan_role: child`, `order: 2`, `set: adopttypes`, `from_backlog: 56set-xes12`, `blocks_release: 60zop-sep21`, `item_dependencies: executed:98xuv-how20`, 4 `scope_paths`), plan file (5 `E-*` items across 4 task groups, 5 `V-*` items).

1. Yes — expands `aw adopt`'s public CLI interface (`--type prompts`, `--concerns`, `--targets`, `--author`, `--status`), preview/JSON/agent output schema, `command_surface.py` declaration, and `Suggestion`/`AdoptionPlan`/`BodyIdentities` APIs.
2. Yes — modifies `agent_workflows/artifact_adopt.py`, which enforces the inbox leak-sanitizer boundary (`leak_sanitizer.scan_text`) and `--allow-leaks` redacted audit recording before unvetted external drops enter tracked history.
3. No — cohesive 5-item plan across 4 task groups touching 4 directly related files (`artifact_adopt.py`, `cli.py`, `command_surface.py`, `tests/test_artifact_adopt.py`).
4. Yes — `scope_paths` declares all 4 modified files.
5. Yes — a rollback failure or leak-redaction bug in `apply_adoption` could lose an inbox drop or write unredacted leak text into tracked `.jsonl` metadata.

AW-TIER: standard

### Step R1

- Checked: `.aw/records/meta/49hog-res12.jsonl`, `.aw/records/meta/56set-xes12.jsonl`, `.aw/records/backlog/graduated/20261106-adopttypes-01-56set-xes12-adopt-supports-prompts-not-just-research.backlog.md`, `.aw/records/plans/pending/20261207-adopttypes-01-98xuv-how20-extract-prompts-plan-new-planner-and-verbatim-write-seam-for.ipd.md`, `agent_workflows/artifact_adopt.py` (entire module `L1-1512`), `agent_workflows/cli.py:851-860,10241-10343`, `agent_workflows/command_surface.py:714-737`, `agent_workflows/research_contract.py:118-151`, `agent_workflows/artifact_meta.py:970-988,1428-1473,9472-9570`, `agent_workflows/artifact_naming.py:252-259`, `pyproject.toml:200-228`, `tests/test_artifact_adopt.py` (all drop fixtures and day-one pins), `tests/test_cutover_log_readiness_status_refs_adopt.py:1026-1071`, and `tests/test_model_vocab.py:257-274`. All symbols resolved; `PR-001`..`PR-005` were caught and fixed.

### Step R2

- Checked: `E-01`..`E-05` and `V-01`..`V-05` 1:1 bijection, `scope_paths` fence, `item_dependencies: executed:98xuv-how20`, `aw ipd lint --phase author --agent` (clean) and `--phase review-finalize --agent` (clean), runtime-demonstration reachability of `V-02` (`artifact_adopt.run_adopt` + `check_engine.validate_prompt_content`), cross-plan call signature match with `98xuv-how20`'s keyword-only `prompts.plan_new(*, repo_root: Path, ...)`, and complete execution contract in `## Approval and execution gate`. Fixed `PR-001`, `PR-003`, `PR-004`.

### Step R3

- Checked: full security and privacy rubric on the inbox adoption boundary. Pre-write leak gate (`leak_sanitizer.scan_text`), non-interactive `--allow-leaks` fail-closed TTY/`--yes` gate, inbox containment, colliding bullet `- Id:` guard, `safe_rule_name` redaction, and `artifact_meta.validate_new_events` enforcement (`_check_no_absolute_paths_in_text` + `_check_leak_sanitizer`) all stay intact; corrected the false convention claim about `migration_import=True` (`PR-002`) so `meta_message` and `meta_notes` remain strictly relative and leak-free. Destructive inbox unlink remains strictly step 3 (last) with full step 1/step 2 rollback.

### Step R4

- Checked: engineering rubric (A correctness, atomicity, and rollback on both `note_append` and `refresh_index` failure including `not note_res.get("committed")`, C reuse of `prompts.plan_new`, `artifact_naming.parse_clustered`, and `artifact_meta.create(..., verbatim=True)`, D anti-regression preserving `test_cutover_log_readiness_status_refs_adopt.py`, `test_model_vocab.py`, and `--type research` tests, E behavioral test coverage and xdist-enabled pytest runs, F KISS single-pass type inference and ambiguity preview, right-sizing across 5 cohesive E-items, and truthful `## Spec / documentation sync`). Fixed `PR-001`, `PR-002`, `PR-003`, `PR-004`.

### Step S5

- Checked: `## Open questions` (`None`), all five findings (`PR-001`..`PR-005`, all `FIXED`, `Low` overall Remediation Risk), and all `Deferred / out of scope` entries (carrying `- Carrier: 98xuv-how20`, `- Carrier: 40zeq-sah82`, and `- Carrier-Declined:`). Recorded reversible decision `D-1` in `### Decisions`. Zero blocking open questions or unescalated findings remain.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | BLOCKER | IN-SCOPE | R1 References / R2 Executability / R4 Correctness | `agent_workflows/artifact_adopt.py:482-508` (`find_already_adopted`), `agent_workflows/artifact_naming.py:252-259` (`parse_clustered`), plan `E-01` item 4 (`L33`), `E-04` (`L84`) | `E-01` item 4 extended `find_already_adopted` to scan `prompts.prompts_root(repo_root)` without addressing that `find_already_adopted` parses every filename with `research_contract.parse_name(p.name)` (`L493`), which rejects `.prompt.md` filenames and returns `None`, causing every adopted prompt to be silently skipped. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01` item 4 and `V-01` to parse research files via `research_contract.parse_name` and prompt files via `artifact_naming.parse_clustered` (with fallback to `artifact_meta.read_text(first_line, record_type="prompt").id6` for legacy pre-id6 prompts) (recommendation strength: very strong). |
| PR-002 | HIGH | IN-SCOPE | R1 References / R3 Security & Privacy / R4 Correctness | `agent_workflows/artifact_meta.py:970-988,1428-1469,9561-9569` (`_check_string_safety`, `validate_new_events`, `append`), plan `## Project conventions discovered` (`L104`), `E-02` items 4-5 (`L47-51`) | `## Project conventions discovered` falsely stated `artifact_meta.validate_new_events` skips leak checks on `message` when `migration_import=True`, whereas `migration_import=True` bypasses only `_check_string_safety` while `_check_no_absolute_paths_in_text` and `_check_leak_sanitizer` still run (`skip_leak_check=False`). Additionally, `E-02` item 5 did not check `not note_res.get("committed")` on `_meta.append` to trigger rollback if append returns uncommitted without raising. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Corrected `## Project conventions discovered` (`L104`) to accurately document `validate_new_events`, required relative-only `fail_locations` in `E-02` item 4, and added the `if not note_res.get("committed"): raise RuntimeError(...)` rollback guard in `E-02` item 5 and `V-02` (recommendation strength: very strong). |
| PR-003 | HIGH | IN-SCOPE | R1 References / R2 Executability / R4 Correctness | `.aw/records/plans/pending/20261207-adopttypes-01-98xuv-how20-extract-prompts-plan-new-planner-and-verbatim-write-seam-for.ipd.md:31` (`plan_new(*, repo_root: Path, ...)`), `agent_workflows/artifact_adopt.py:951-975` (`plan_adoption`), plan `E-01` items 2-3 (`L24,L32`), `E-02` items 2 & 4 (`L42,L45`) | Three interface mismatches: (1) `E-02` item 4 passed `repo_root` positionally to `prompts.plan_new`, which `98xuv-how20` defines as keyword-only (`TypeError`); (2) `E-01` item 2 omitted `model` from research-only inference options and neither `E-01` nor `E-02` explicitly refused mixed research-only and prompt-only flags when `--type` is omitted; (3) `artifact_adopt.py:968-975` hardcodes `default="research"` on set-id collision re-derivation (must be `"prompt"` for prompts) and omits `repo_root=repo_root` to `suggest_metadata`, and `E-01` item 3 did not specify adding `prompt_comment_declared` to `BodyIdentities.declared`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01` items 2-3, `E-02` items 2 & 4, `V-01`, and `V-02` to pass keyword `repo_root=repo_root`, include `model` as a research-only option, refuse mixed research/prompt flags up front, use `default="prompt"` on set-id collision re-derivation, pass `repo_root=repo_root` to `suggest_metadata`, and include `prompt_comment_declared` in `BodyIdentities.declared` (recommendation strength: very strong). |
| PR-004 | MEDIUM | IN-SCOPE | R2 Executability / R4 Testing | `pyproject.toml:200-228` (`[tool.pytest.ini_options]`, `addopts`), plan `E-05` (`L92`), `V-01` (`L180`), `V-03` (`L190`), `V-04` (`L195`), `V-05` (`L200`) | Targeted pytest commands passed `-o addopts=""`, disabling `-n auto --dist=worksteal` against repository policy (`pyproject.toml:215-227`); explicit test file paths already run every non-slow test they name under default `addopts`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Removed `-o addopts=""` from `E-05` and `V-01`/`V-03`/`V-04`/`V-05` so targeted runs use `python3 -m pytest <paths> -v` under default `addopts` (recommendation strength: strong). |
| PR-005 | LOW | IN-SCOPE | R1 References / Check P | `.aw/records/meta/56set-xes12.jsonl` (seq 3-4), `.aw/records/backlog/graduated/20261106-adopttypes-01-56set-xes12-adopt-supports-prompts-not-just-research.backlog.md:1-4`, plan `## Goal` (`L12`), `## Scope check` (`L157`) | `## Goal` cited `.aw/records/backlog/open/20261106-adopttypes-01-56set-xes12-adopt-supports-prompts-not-just-research.backlog.md` (already `graduated/`) and used unexpanded `CLI`; `## Scope check` used legacy `Scope-Path` phrasing instead of `scope_paths`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Goal` to cite graduated `56set-xes12` under `.aw/records/backlog/graduated/` and expand `Command-Line Interface (CLI)`, and normalized `scope_paths` in `## Scope check` (recommendation strength: very strong). |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | When `--type` is omitted and the caller passes `--model <m>` (without prompt-only flags), should `suggest_metadata` infer `type="research"`, and what if both research-only (`--topic`/`--model`) and prompt-only (`--concerns`/`--targets`/`--author`/`--status`) flags are supplied together? | Infer `type="research"` from explicit `model` (alongside `topic`) when no conflicting prompt-only option is present, and refuse any mixed research-only + prompt-only flag combination cleanly in `plan_adoption` before minting an id6. | Leave `model` out of type inference (causes `aw adopt .aw/inbox/my-prompt.md --model gpt56` to infer `prompts` from the filename and then unexpectedly fail the `--model` compatibility check). | `agent_workflows/artifact_adopt.py:562-636` (`suggest_metadata`) and `49hog-res12` `E-02` item 2 (`L42`: `--model` is research-only). | yes |
