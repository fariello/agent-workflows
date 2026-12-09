---
subject: 48dah-yox82
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/48dah-yox82.jsonl; use `aw show 48dah-yox82`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 48dah-yox82

## Subject-Path

.aw/records/plans/pending/20261208-stopmirrorfix-01-48dah-yox82-stop-fixture-codemod-from-matching-two-key-yaml-mirrors-as-r.ipd.md

## Round 1

Pre-execution plan review conducted 2026-12-09 at `standard` tier against the current repository state. Structural preflight `aw ipd lint --phase author --agent` passed (exit 0, `outcome: clean`, 0 findings). All cited code, tests, documentation, and records (`tools/fixture_codemod.py`, `tests/test_fixture_codemod.py`, `tests/test_fixture_codemod_slow.py`, `tests/test_meta_repair_cli.py`, `tests/record_builder.py`, `tests/slow_allowlist.txt`, `agent_workflows/artifact_meta.py`, `agent_workflows/research_contract.py`, `tools/README.md`, `Makefile`, and backlog `81beg-zah22`) were verified directly from repository files, plus one fast dry-run baseline check on `tests/test_meta_repair_cli.py`. Four findings (`PR-001`..`PR-004`) were identified, all with `Low` overall Remediation Risk, and fixed in place. Zero open blocking questions remain.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Goal` | Described backlog item `81beg-zah22` as "open" ("Graduate open backlog item `81beg-zah22`") | States "Implement graduated backlog item `81beg-zah22`" | Check R1 factual accuracy and Check P (`PR-003`) |
| `E-03` item 1, `V-03` | Treated exact site counts (`4 -> 1`) on `tests/test_meta_repair_cli.py` as the pass bar | Expresses the pass bar as the re-derived delta against `meta-repair-before.json` (all three two-key mirror rewrites removed, `legacy_record` site refused as `legacy-format subject` / `legacy-kept`, zero remaining rewrites), keeping `4 -> 1` as authoring-time context | Check R2 live-artifact re-derivation (`PR-004`) |
| `OQ-01` | Claimed narrowing `_YAML_RESEARCH_SITE_RE` reclassifies "the `12` two-key mirrors with `F01_PATTERN` body overlap" | States `8` two-key mirrors with `F01_PATTERN` body overlap (and the other `4` of the `12` changed sites via `"legacy_record"`), matching `F-03` | Check R1 internal consistency (`PR-002`) |
| `V-02`, `V-04` | Demanded `rg -n "inspect\.|getsource" tests/test_fixture_codemod.py` evidence in `V-02` while the command lives in `E-04` item 7 | Moved the `rg` evidence demand from `V-02` to `V-04` to match `E-04` item 7 cleanly | Check R2 E/V bijection alignment (`PR-004`) |
| `## Approval and execution gate` (`POST-GATE LIFECYCLE MOVE`) | Unconditionally instructed running `aw ipd finalize 48dah-yox82 ... --apply` | States unconditional finalize obligation with conditional runner (`aw oc run`/`aw agy run` self-finalizes; leave in `pending/`) vs. standalone (`aw ipd begin` + `aw ipd finalize`) ownership and forbids hand-`git mv` | Check R2 and S7 execution-contract gate requirement (`PR-001`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

- Checked: `.aw/records/meta/48dah-yox82.jsonl` (`plan_role: child`, `order: 1`, `set: stopmirrorfix`, `from_backlog: 81beg-zah22`, `blocks_release: next`, `item_dependencies: none`, `work_kind: bug`, `priority: low`, 2 `scope_paths`), plan file (4 `E-*` items across 4 task groups, 4 `V-*` items, 1 resolved non-blocking open question `OQ-01`).

1. No - modifies internal classification helpers (`_YAML_RESEARCH_SITE_RE` and `_LEGACY_SUBJECT_FUNC_MARKERS`) in `tools/fixture_codemod.py` without changing CLI flags, JSON/table output formats, refusal reason codes, dispositions, or specifications.
2. No - touches only `tools/fixture_codemod.py` and `tests/test_fixture_codemod.py`; does not touch private-data, commit, worktree-isolation, merge, or sandbox guards.
3. No - bounded 4-item plan modifying 2 declared files (`tools/fixture_codemod.py` and `tests/test_fixture_codemod.py`).
4. Yes - `scope_paths` in `.aw/records/meta/48dah-yox82.jsonl` lists both modified files (`tools/fixture_codemod.py`, `tests/test_fixture_codemod.py`).
5. Yes - a flawed YAML front-matter regex or legacy-subject marker could silently drop genuine legacy research fixtures or misclassify post-cutover mirror fixtures across the `tests/` corpus during future codemod `--apply` runs.

Tier: `standard`.

### Step R1

- Checked: `tools/fixture_codemod.py` (`F01_PATTERN` L59, `_PROMPT_COMMENT_SITE_RE` L66, `_YAML_RESEARCH_SITE_RE` L67-69, `_LEGACY_SUBJECT_MODULE_GLOBS` L144-157, `_LEGACY_SUBJECT_FUNC_MARKERS` L159-166, `_is_site_text` L368-376, `_is_legacy_subject_module` L701-711, `_looks_like_full_record_literal` L907-911, `_is_body_prose_text` L1098-1108, `_infer_type_from_template` L1286-1291, `_parse_yaml_research_site` L1329-1372, `_plan_site` L1568-1760), `agent_workflows/artifact_meta.py` (`REGISTRY["research"]`, `render_in_file_mirror`, `parse_artifact_mirror`), `agent_workflows/research_contract.py` (`FRONTMATTER_FIELDS`), `tests/record_builder.py` (`RecordBuilder.research`), `tests/test_fixture_codemod.py`, `tests/test_fixture_codemod_slow.py`, `tests/test_meta_repair_cli.py` (including live `--dry-run --format json` verification: `sites=4, rewrites=4, standard=1, invalid-input=3, refusals=0`), `tools/README.md` (`fixture_codemod.py` L504-525), `Makefile` (`typecheck` L10-11), and backlog `81beg-zah22` (`status: graduated`). Fixed `OQ-01` vs. `F-03` count contradiction (`PR-002`) and `81beg-zah22` graduated status wording (`PR-003`).

### Step R2

- Checked: E/V bijection (`E-01`..`E-04` map 1:1 to `V-01`..`V-04`, aligned `rg` evidence demand into `V-04` under `PR-004`), `scope_paths` (2 declared files match all planned edits), `item_dependencies: none`, concrete behavioral evidence and runtime-demonstration reachability in every `V-*` item, re-derivation of `tests/test_meta_repair_cli.py` and whole-tree dry-run deltas against `E-01` baselines (`PR-004`), valid `Carrier-Declined` justifications in `## Deferred / out of scope`, execution contract in `## Approval and execution gate` (fixed unconditional `aw ipd finalize` wording under `PR-001`), and `aw ipd lint --phase author --agent` / `aw ipd lint --phase review-finalize --agent` (both clean, exit 0). Not an orchestrator (`plan_role: child`), so `IPD-S407`/`IPD-S408` do not apply.

### Step R3

- Checked: `_YAML_RESEARCH_SITE_RE` uses single-pass line-bounded negative lookahead loops (`[^\n]*\n`) with linear matching complexity (no catastrophic backtracking/ReDoS on long non-matching literals). Both `E-01` baselines and `E-03` outputs write only inside gitignored `.aw/state/48dah-yox82/`; `--dry-run` tests assert target bytes remain unchanged. No subprocesses added, no secrets, no outbound calls, and no trust-boundary or privilege bypasses.

### Step R4

- Checked: Single shared `_YAML_RESEARCH_SITE_RE` authority covers all five callers in `tools/fixture_codemod.py` (`_is_site_text`, `_looks_like_full_record_literal`, `_is_body_prose_text`, `_infer_type_from_template`, `_plan_site`) and aligns closing delimiter `---(?:\n|\Z)` with `_parse_yaml_research_site` L1336; all four research keys (`kind`, `outcome`, `topic`, `consumed-by`) map cleanly through `REGISTRY["research"]` and `RecordBuilder.research`; fast in-process P16 behavioral tests in `E-02` avoid subprocess overhead and code-pinning checks; whole-tree dry-run comparison (`E-03`) and core pytest + slow codemod + mypy + `aw check all` + `aw sanitize` gates (`E-04`) cover regressions; right-sizing (4 cohesive E-items across 2 files; no split needed); truthful `## Spec / documentation sync` (`tools/README.md` unchanged); both Mermaid diagrams (`erDiagram` and `flowchart TD`) match the normative text.

### Step S5

- Checked: Pre-existing open question `OQ-01` is non-blocking (`Blocking: no`), `Status: resolved`, `Owner: plan author`, and grounded in whole-tree dry-run evidence (reconciled with `F-03` under `PR-002`). All four findings (`PR-001`..`PR-004`) have `Low` overall Remediation Risk and were fixed in place. Zero open or deferred findings remain, zero irreversible autonomous decisions were made, and zero human decisions are required.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | HIGH | IN-SCOPE | R2 Executability and S7 Execution Contract | `.aw/records/plans/pending/20261208-stopmirrorfix-01-48dah-yox82-stop-fixture-codemod-from-matching-two-key-yaml-mirrors-as-r.ipd.md:221` (`POST-GATE LIFECYCLE MOVE`), `.aw/system/workflows/plan-review/steps/r2-executability.md:59-62`, `.aw/system/workflows/plan-review/steps/s7-finalize.md:31-36` | `## Approval and execution gate` (`POST-GATE LIFECYCLE MOVE`) unconditionally instructed the executor to run `aw ipd finalize 48dah-yox82 --actor <agent/model> --message "<summary>" --apply` without distinguishing runner-driven execution (`aw oc run` / `aw agy run`, where the runner owns the begin receipt and self-finalizes and the plan stays in `pending/`) from standalone execution (`aw ipd begin` + `aw ipd finalize`, never hand-`git mv`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Rewrote `POST-GATE LIFECYCLE MOVE` in `## Approval and execution gate` to state the unconditional finalize obligation with conditional runner vs. standalone executor ownership and the explicit prohibition against hand-`git mv` to `.aw/records/plans/executed/` (recommendation strength: very strong). |
| PR-002 | MEDIUM | IN-SCOPE | R1 Internal Consistency and Check P Accuracy | `.aw/records/plans/pending/20261208-stopmirrorfix-01-48dah-yox82-stop-fixture-codemod-from-matching-two-key-yaml-mirrors-as-r.ipd.md:106` (`F-03`), `.aw/records/plans/pending/20261208-stopmirrorfix-01-48dah-yox82-stop-fixture-codemod-from-matching-two-key-yaml-mirrors-as-r.ipd.md:185` (`OQ-01`) | `OQ-01` contradicted `F-03` by claiming narrowing `_YAML_RESEARCH_SITE_RE` reclassifies "the `12` two-key mirrors with `F01_PATTERN` body overlap", conflating the `12` total changed sites (`8` two-key mirrors with `F01_PATTERN` overlap plus `4` legacy-detection sites reclassified via `"legacy_record"`) with the `8` `F01_PATTERN` sites. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Corrected `OQ-01` to state `8` two-key mirrors with `F01_PATTERN` body overlap (and the other `4` of the `12` changed sites via `"legacy_record"`), matching `F-03` (recommendation strength: very strong). |
| PR-003 | LOW | IN-SCOPE | R1 Factual Accuracy and Check P Technical Writing | `.aw/records/backlog/graduated/20261122-stopmirrorfix-01-81beg-zah22-stop-fixture-codemod-yaml-research-site-re-from-ma.backlog.md:3`, `.aw/records/meta/81beg-zah22.jsonl:3`, plan `## Goal` (`L12`) | `## Goal` referred to backlog item `81beg-zah22` as "open" ("Graduate open backlog item `81beg-zah22`"), whereas `81beg-zah22` is already at `status: graduated` in `.aw/records/backlog/graduated/`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Goal` to say "Implement graduated backlog item `81beg-zah22`" (recommendation strength: very strong). |
| PR-004 | LOW | IN-SCOPE | R2 E/V Bijection Alignment and Live-Artifact Re-Derivation | `.aw/records/plans/pending/20261208-stopmirrorfix-01-48dah-yox82-stop-fixture-codemod-from-matching-two-key-yaml-mirrors-as-r.ipd.md:65,84,196,200,204` (`E-03`, `E-04`, `V-02`, `V-03`, `V-04`), `.aw/system/workflows/plan-review/steps/r2-executability.md:4,67` | (1) `E-04` item 7 runs `rg -n "inspect\.|getsource" tests/test_fixture_codemod.py`, but its evidence was demanded in `V-02` instead of `V-04`. (2) `E-03` item 1 and `V-03` treated exact `4 -> 1` counts on `tests/test_meta_repair_cli.py` as the bar rather than the re-derived delta against `meta-repair-before.json`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Moved the `rg` evidence demand from `V-02` into `V-04` (matching `E-04` item 7), and phrased `E-03` item 1 and `V-03` around the re-derived delta from `meta-repair-before.json` with `4 -> 1` noted as authoring-time context (recommendation strength: strong). |
