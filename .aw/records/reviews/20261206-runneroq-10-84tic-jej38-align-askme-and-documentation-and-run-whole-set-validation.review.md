---
subject: 84tic-jej38
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/84tic-jej38.jsonl; use `aw show 84tic-jej38`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 84tic-jej38

## Subject-Path

.aw/records/plans/pending/20261206-runneroq-10-84tic-jej38-align-askme-and-documentation-and-run-whole-set-validation.ipd.md

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Goal`, `E-01`..`E-05`, `## Project conventions discovered`, `## Findings`, `## Deferred / out of scope`, `## Spec / documentation sync`, `## Approval and execution gate` | unexpanded acronyms (`CLI`, `IPD`, `OQ`, `JSON`), unqualified code citations, bare sibling IDs in gate, missing `compute_workflow_semantic_digest` basis for unchanged `SKILL.md`, and missing `--scope-ack` guidance | expands acronyms on first use, qualifies code citations as `path::Symbol`, grounds all nine upstream child IDs with their roles, explains why `.agents/skills/askme/SKILL.md` stays valid, and adds `--scope-ack` guidance | Check P Section 11.1 and technical-writing Requirements 1, 4, and 5 |
| `## Proposed changes (ordered, validatable)` Mermaid diagram | showed only `aw oq add / resolve` and omitted sibling askme regression tests, `mypy`, and non-vacuous trace verification | aligns flowchart nodes with `aw oq add/resolve/revise/defer (--yes)`, all three regression test modules, flat `CHANGELOG.md` bullets, and whole-Set validation | technical-writing Requirement 12(d)-(e) (diagram must match normative text) |
| `E-01`..`E-05`, `## Required tests / validation`, `V-01`..`V-05` | omitted `--yes`, `--by evidence`, `aw oq revise`/`defer`, and verbatim regression-pinned legacy phrases in `E-01`/`E-02`; omitted `revise`/`check` from `E-03`; lacked flat `CHANGELOG.md` bullet shape and `LOADER_VERSION` bump details in `E-04`; used incomplete `grep` invocation in `V-04`; and omitted `mypy` and non-vacuous `_compute_spec_trace_coverage` verification in `E-05`/`V-05` | aligns `askme.md` recording rules with shipped child `15dat-bor18`, pins exact regression phrases and test modules, documents all seven `aw oq` leaves and flat changelog format with exact dash checks, and strengthens whole-Set validation with `mypy` and non-vacuous trace coverage | Checks R1, R2, R4, and R7 |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

- Checked: `.aw/records/meta/84tic-jej38.jsonl` (`plan_role: child`, `order: 10`, `set: runneroq`, `from_spec: 95cah-bic45`, `item_dependencies` listing all nine upstream children, 4 `scope_paths`), 5 E-items (`E-01`..`E-05`) across 3 task groups, specification `95cah-bic45` (R-01..R-08, AC-01..AC-07), Set `runneroq` orchestrator `79xuv-toz41`, and all nine upstream children (`26mew-ziv99`, `41vow-paz55`, `95dor-gud91`, `93gim-xeb44`, `41yev-hew25`, `15dat-bor18`, `20zur-yer96`, `38mas-yip75`, `84qum-vin29`).
1. Yes: updates `.aw/system/workflows/askme/askme.md` (an installed agent workflow across all hosts), documents the new public `aw oq` and `aw migrate questions` CLI surfaces in `docs/cli-human-guide.md` and `CHANGELOG.md`, and gates the whole 10-child `runneroq` Set.
2. No: does not modify private-data, commit-lock, worktree-isolation, merge-to-main, or sandbox guard modules.
3. No: focused 5 E-items across 3 task groups touching 4 files (`.aw/system/workflows/askme/askme.md`, `tests/test_askme_command_delivery.py`, `docs/cli-human-guide.md`, `CHANGELOG.md`).
4. Yes: all 4 `scope_paths` are declared in `.aw/records/meta/84tic-jej38.jsonl`.
5. No: low data-loss risk, though editing `askme.md` carelessly would regress multiple installer/workflow tests and this child is the final cross-Set integration gate.
- AW-TIER: complex

### Step R1

- Checked: `.aw/system/workflows/askme/askme.md` (1-294); `tests/test_askme_command_delivery.py` (1-433, including `@pytest.mark.slow` delivery tests and exact pinned strings); `tests/test_plan_review_step_files.py` (96-98); `tests/test_question_carrier.py` (488, 536, 642); `.agents/skills/askme/SKILL.md` (1-23) and `.agents/skills/askme/reference/canonical-body.md` (1-4); `agent_workflows/host_adapters.py` (`compute_workflow_semantic_digest` 262-279, `build_skill_package` 358-392); `docs/cli-human-guide.md` (1-139, 0 existing em/en dashes); `CHANGELOG.md` (1-90, flat `- Added:`/`- Changed:`/`- Fixed:` bullets, 0 existing em/en dashes); `Makefile` (`typecheck`, `test`, `test-all` 1-40); `agent_workflows/suite_cache.py` (`SUITE_THOROUGH_ARGV` 58-66); `agent_workflows/production_checks.py` (`_compute_spec_trace_coverage` 1009-1083, `spec_uncited_trace_ids` 1118-1125, `spec_plan_trace` 1127-1155, verified live returning `[]` with `is_traceable=True`, `unknown_refs=set()`); `aw sanitize --agent` (clean, exit 0, 0 findings); `aw check --help` and `aw specs check --help`; and Set `runneroq` plans `79xuv-toz41`, `26mew-ziv99`, `95dor-gud91`, `93gim-xeb44`, `41yev-hew25`, `15dat-bor18`, `20zur-yer96`, `38mas-yip75`, and `84qum-vin29`.
- Caught missing `aw oq` verbs/flags (`--yes`, `--by evidence`, `revise`, `defer`), unmentioned regression-pinned phrases in `askme.md`, omitted `revise`/`check` leaves in `E-03`, flat `CHANGELOG.md` bullet convention, incomplete `V-04` grep command, and vacuous-pass gap in `spec_uncited_trace_ids` (`PR-001`..`PR-003`).

### Step R2

- Checked: `aw ipd lint --phase author --agent` (clean, exit 0; 2 info `IPD-C802`), `aw ipd lint --phase review-finalize --agent` (clean, exit 0; 2 info `IPD-C802`), E/V 1:1 bijection (`E-01`..`E-05` -> `V-01`..`V-05`), qualified spec citations (`95cah-bic45` R-01..R-08 in E-items, `95cah-bic45` AC-01..AC-07 in V-items), scope fence parity with `.aw/records/meta/84tic-jej38.jsonl` (4 paths), `item_dependencies` (all 9 upstream children), carrier references (`34xiw-boc63`, `14maq-vav20`, `79xuv-toz41`), runtime-demonstration reachability, and execution gate contract.

### Step R3

- Checked: workflow prompt safety (`askme.md` preserves non-bypassable decision-rule boundaries, never authorizes approval/code execution from a question answer), leak-sanitizer whole-Set gate (`aw sanitize --agent` clean, exit 0), and no secrets, hardcoded tokens, or privileged bypasses.

### Step R4

- Checked: anti-regression across all three `askme.md` test suites (`test_askme_command_delivery.py`, `test_plan_review_step_files.py`, `test_question_carrier.py`; `PR-001`), user-facing documentation accuracy and dash hygiene (`PR-002`), non-vacuous whole-Set validation including `make test-all` / `aw suite --thorough`, `Makefile::typecheck`, repository checks, read-only migration preview, `aw sanitize --agent`, and `_compute_spec_trace_coverage` (`PR-003`), right-sizing (5 cohesive E-items, 4 scope_paths), and `## Spec / documentation sync`.

### Step R5

- Checked: all eight reviewer viewpoints (`QA/QC`, `Testing/regression`, `UI/UX`, `Architect`, `Software engineer`, `Power user`, `Novice`, `Stakeholder`) against `84tic-jej38`, spec `95cah-bic45`, and Set `runneroq`.
- Key persona catches consolidated into `PR-001`..`PR-004`: QA/QC (`PR-001` preserving verbatim pinned strings in `askme.md`, `PR-003` verifying non-vacuous trace coverage and `mypy`), Testing/regression (`PR-001` running `test_plan_review_step_files.py` and `test_question_carrier.py` alongside `@pytest.mark.slow` delivery tests, `PR-002` unambiguous Python dash check on both user-facing files), UI/UX (`PR-002` covering all seven `aw oq` leaves, box-drawing vs em-dash clarity, and `NO_COLOR`/ASCII fallback in `docs/cli-human-guide.md`), Architect (`PR-004` confirming `compute_workflow_semantic_digest` manifest-only hashing so `SKILL.md` stays valid; `PR-003` recording post-Set `95cah-bic45` `implemented` boundary under `79xuv-toz41`), Software engineer (`PR-001` matching `15dat-bor18`'s `--yes`/`--by evidence`/`revise`/`defer` flags), Power user (`PR-002` `LOADER_VERSION` `"log_v3"` -> `"log_v4"` and `g-<hash>` removal in `CHANGELOG.md`), Novice (`PR-004` expanded acronyms and grounded upstream child IDs), Stakeholder (`95cah-bic45` R-01, R-08, AC-01..AC-07 whole-Set validation).

### Step R6

- Checked: decomposition and splitting boundaries for `84tic-jej38` within Set `runneroq`.
- No split recommended: `84tic-jej38` is the Order 10 closing child of Set `runneroq`; workflow alignment, delivery test, user docs/changelog, and whole-Set validation belong together as one 5-E-item, 4-file closing pass.

### Step R7

- Checked: cross-plan alignment with orchestrator `79xuv-toz41` and all nine upstream children (`26mew-ziv99`, `41vow-paz55`, `95dor-gud91`, `93gim-xeb44`, `41yev-hew25`, `15dat-bor18`, `20zur-yer96`, `38mas-yip75`, `84qum-vin29`).
- Confirmed `askme.md` and `docs/cli-human-guide.md` match `15dat-bor18` (all seven `aw oq` leaves and `--yes`/`--by evidence`) and `84qum-vin29` (`aw migrate questions` preview-token and `--include-terminal`), `CHANGELOG.md` matches `93gim-xeb44` (`"log_v3"` -> `"log_v4"`) and `41yev-hew25` (`g-<hash>` removal and timeout/hint), and deferred carriers (`34xiw-boc63`, `14maq-vav20`, `79xuv-toz41`) match orchestrator `79xuv-toz41`.

### Step S5

- Checked: `OQ-01` (`Status: resolved`, `Blocking: no`, verified against spec `95cah-bic45` D-6 and Section 8), findings `PR-001`..`PR-004`, and `askme.md` three-way sort.
- No blocking open questions require human input: all 4 findings have Low Remediation Risk and were fixed in place from repository evidence, spec `95cah-bic45`, and reviewed sibling plans, with reversible reviewer choices recorded in `### Decisions` (`D-1`..`D-2`).

### Pass 2

- Re-read revised `84tic-jej38` in full after applying all edits (`PR-001`..`PR-004`). Confirmed Check P Section 6.1 structural preservation (front matter, all 12 H2 headings and order, `E-01`..`E-05` and `V-01`..`V-05` IDs, checkbox states, `Execution state` and `Result` values, field names, and `OQ-01` unchanged), no `scope_paths` or `item_dependencies` changes, `aw ipd lint --phase author --agent` clean (exit 0), and `aw ipd lint --phase review-finalize --agent` clean (exit 0). No new questions or findings emerged (`AW-REVIEW: DONE`).

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | HIGH | IN-SCOPE | `askme.md` Shipped Tool Contract & Regression Pinning (Checks R1/R4/R7) | `.aw/system/workflows/askme/askme.md:212-265`; `tests/test_askme_command_delivery.py:268-295,402-430`; `tests/test_plan_review_step_files.py:96-98`; `tests/test_question_carrier.py:642`; `15dat-bor18` `E-02`..`E-03`:36-45; `84tic-jej38` `E-01`:20-27, `E-02`:28-33 | `E-01` named only `aw oq add` and `aw oq resolve --by user`, omitting `--yes` (required for non-interactive/agent mutations in `15dat-bor18`), `--by evidence`, `aw oq revise`, and `aw oq defer`, and did not guard verbatim legacy strings pinned by `test_askme_command_delivery.py`, `test_plan_review_step_files.py`, and `test_question_carrier.py`; `E-02` omitted the exact clarification-as-rewrite string and the two sibling test modules. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `--yes`, `--by evidence`, `aw oq revise`, `aw oq defer`, and verbatim regression-phrase guards to `E-01`/`V-01`, pinned exact assertions in `E-02`, and included `tests/test_plan_review_step_files.py` and `tests/test_question_carrier.py` in `## Required tests / validation` and `V-02` (recommendation strength: very strong). |
| PR-002 | MEDIUM | IN-SCOPE | User Documentation Completeness, Changelog Format & Dash Check (Checks R1/R2/R4) | `docs/cli-human-guide.md:104-120`; `CHANGELOG.md:7-39`; `93gim-xeb44` `E-01`:20; `84tic-jej38` `E-03`:37-43, `E-04`:44-50, `V-03`:143-146, `V-04`:147-150 | `E-03` listed only 5 of the 7 `aw oq` leaves (omitting `revise` and `check`); `E-04` did not match `CHANGELOG.md`'s flat `- Added:`/`- Changed:` bullet format directly under `## 2.0.0 (pending) ...` or name the `"log_v3"` -> `"log_v4"` loader bump; and `V-04` omitted the filename on its `grep` dash check. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Listed all seven `aw oq` leaves, box-drawing vs ASCII/`NO_COLOR` fallback in `E-03`, specified flat `- Added:`/`- Changed:` bullets and `"log_v3"` -> `"log_v4"` in `E-04`, and replaced the `V-03`/`V-04` dash checks with an exact zero-em/en-dash Python check on each file (recommendation strength: strong). |
| PR-003 | MEDIUM | IN-SCOPE | Non-Vacuous Trace Check, Type-Check & Spec-Transition Boundary (Checks R1/R2/R4/R7) | `agent_workflows/production_checks.py::spec_uncited_trace_ids:1118-1125`, `spec_plan_trace:1143-1150`; `Makefile::typecheck:10-11`; `agent_workflows/suite_cache.py::SUITE_THOROUGH_ARGV:59-66`; `84tic-jej38` `E-05`:54-62, `V-05`:151-154 | `spec_uncited_trace_ids` returns `[]` vacuously when `is_traceable` is `False` and does not inspect `unknown_refs`; `E-05`/`V-05` also omitted `python3 -m mypy agent_workflows` on the combined Set tree and did not explicitly record the post-Set `95cah-bic45` `implemented` transition and `14maq-vav20` re-ask deferral boundary. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Paired `spec_uncited_trace_ids` with `_compute_spec_trace_coverage` (`is_traceable=True`, empty uncovered/unknown sets), added `python3 -m mypy agent_workflows` to `E-05`/`## Required tests`/`V-05`, clarified `"outcome":"clean"` for `aw sanitize --agent`, and recorded the `14maq-vav20` and `79xuv-toz41` carriers in `## Deferred / out of scope` and `## Spec / documentation sync` (recommendation strength: strong). |
| PR-004 | LOW | IN-SCOPE | Technical Writing, Citations, Diagram Sync & Gate Completeness (Checks P/R2) | `84tic-jej38` lines 12, 20-62, 66-92, 161; `agent_workflows/host_adapters.py::compute_workflow_semantic_digest:262-279`; `.aw/system/workflows/technical-writing/technical-writing.md` Requirements 1, 4, 5, 12(d)-(e) | Unexpanded acronyms on first use, unqualified code symbols, bare upstream child IDs in the gate without roles or `--scope-ack` guidance, ungrounded claim that editing `askme.md` needs no `SKILL.md` update, and Mermaid diagram lagging the revised E-01..E-05 scope. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Expanded acronyms, qualified `path::Symbol` citations, documented `compute_workflow_semantic_digest` manifest-only hashing, grounded all nine upstream child IDs with `--scope-ack` in the gate, and synchronized the Mermaid flowchart (recommendation strength: strong). |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | Does editing `.aw/system/workflows/askme/askme.md` require regenerating `.agents/skills/askme/SKILL.md`? | No: keep `.agents/skills/askme/SKILL.md` untouched and out of `scope_paths`, because `compute_workflow_semantic_digest` hashes only manifest fields (`id`, `body`, `description`, `lens`), not the Markdown body. | Add `.agents/skills/askme/SKILL.md` to `E-01` and `scope_paths` (would be an unnecessary no-op edit). | `agent_workflows/host_adapters.py::compute_workflow_semantic_digest`:262-279; `.agents/skills/askme/reference/canonical-body.md`:1-4. | yes |
| D-2 | Should `84tic-jej38` transition spec `95cah-bic45` from `implementing` to `implemented` as part of E-05? | No: keep spec `95cah-bic45` at `implementing` during `84tic-jej38` and record the post-Set transition under orchestrator `79xuv-toz41`, because `84tic-jej38` itself has not yet reached `executed` while E-05 runs. | Transition `95cah-bic45` to `implemented` inside E-05 before `84tic-jej38` and `79xuv-toz41` finalize (cites an unexecuted child). | `AGENTS.md` spec lifecycle rules; orchestrator `79xuv-toz41` E-10 and completion criteria. | yes |
