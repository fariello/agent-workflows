---
subject: 25cix-suh33
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/25cix-suh33.jsonl; use `aw show 25cix-suh33`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 25cix-suh33

## Subject-Path

.aw/records/plans/pending/20261207-askmerequired-04-25cix-suh33-route-guided-workflows-through-askme-md-and-verify-installed.ipd.md

## Round 1

Pre-execution plan review conducted 2026-12-07 at `standard` tier against the current repository state. Structural preflight `aw ipd lint --phase author --agent` passed (exit 0, `outcome: clean`, 0 findings). All seven target workflow files (`.aw/system/workflows/setup-repo/setup-repo.md`, `.aw/system/workflows/benchmark/benchmark.md`, `.aw/system/workflows/scaffold/scaffold.md`, `.aw/system/workflows/release-notes/release-notes.md`, `.aw/system/workflows/incident/incident.md`, `.aw/system/workflows/research-prompt/research-prompt.md`, `.aw/system/workflows/handoff/handoff.md`), all 23 routed workflow paths across Orders 02 through 04, `.aw/system/workflows/verify/verify.md`, `tests/test_plan_review_step_files.py`, `tests/test_workflow_bodies_writing_standard.py`, `agent_workflows/engine.py::merge_aw_block`, and backlog item `34xiw-boc63` were verified directly from repository files. Four findings (`PR-001`..`PR-004`) were identified, all with `Low` overall remediation risk, and fixed in place across the plan. Zero blocking open questions remain.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Goal` | Omitted graduated backlog path and combined 7-workflow routing and 23-workflow test additions into one 64-word sentence | Cites graduated backlog `34xiw-boc63` path, accurately scopes the 23 routed workflows to Orders 02..04, and splits into two concise sentences | Check P Req 2 (`PR-004`) |
| `E-01` items 1-3, `E-03` items 1-2 | Shortened `## Operating principles (MUST)` headings; omitted exact `handoff.md` headings (`## Sensitivity and privacy contract (MANDATORY)`, `## Step 2: Harvest the nuance ...`) and `research-prompt.md`'s pinned `technical-writing.md` reference | Cites exact headings across `setup-repo.md`, `benchmark.md`, `scaffold.md`, and `handoff.md`, and preserves `research-prompt.md`'s `technical-writing/technical-writing.md` link | Check R1 References & R4 Anti-regression (`PR-002`, `PR-003`) |
| `E-04` item 3, `## Project conventions discovered`, `V-04` | Update test parenthetical overwrote only `spec-review.md` / `s5-questions.md` (not `AGENTS.md`), omitted the `merge_aw_block` consent case 1 hash requirement in `.aw/system/managed-sections.json`, and did not isolate its temp repo from the module-scoped `installed_repo` fixture | Requires a dedicated `TemporaryDirectory`, seeds pre-change `AGENTS.md#aw:pointer` with its matching `.aw/system/managed-sections.json` hash plus stale `spec-review.md` and `s5-questions.md`, re-runs `aw install -y`, and verifies both `AGENTS.md` and installed workflows update cleanly | Check R4 Correctness & Testing / R2 Executability (`PR-001`) |
| `E-05`, `V-05` | Targeted run omitted `test_plan_review_feasibility_rule.py`, `test_spec_review_attestation.py`, and `test_workflow_bodies_writing_standard.py`; `aw check all --agent` phrasing lacked Set-attribution clarity | Adds all three workflow-contract suites to `E-05` item 1 / `V-05`, clarifies execution-time re-derivation, and checks zero `aw check all --agent` findings introduced by Set `askmerequired` | Check R4 Testing & R2 Executability (`PR-003`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

- Checked: `.aw/records/meta/25cix-suh33.jsonl` (`plan_role: child`, `order: 4`, `set: askmerequired`, `from_backlog: 34xiw-boc63`, `blocks_release: next`, `item_dependencies: executed:57vef-dug56, executed:65roj-yiy41`, 8 `scope_paths`), plan file (5 `E-*` items across 3 task groups, 5 `V-*` items).

1. Yes — routes seven guided/producer workflows through `askme.md` and adds whole-Set installed-target routing and update behavioral tests across all 23 routed workflows in core suite `tests/test_plan_review_step_files.py`.
2. No — does not touch code guarding private data, commits, worktree isolation, merges to main, or the sandbox.
3. No — focused 5-item plan across 3 task groups and 8 cohesive `scope_paths`.
4. Yes — `scope_paths` lists all 8 modified files.
5. Yes — a broken update fixture (violating `merge_aw_block` consent case 1 or mutating the shared module-scoped `installed_repo` fixture in `@pytest.mark.core` `test_plan_review_step_files.py`) would break core test runs under `pytest-randomly`, though bounded and reversible via Git.

Tier: `standard`.

### Step R1

- Checked: `.aw/system/workflows/setup-repo/setup-repo.md` (`## Operating principles (MUST)` L23-33), `.aw/system/workflows/benchmark/benchmark.md` (`## Operating principles (MUST)` L24-48), `.aw/system/workflows/scaffold/scaffold.md` (`## Operating principles (MUST)` L14-28, `## Step 1: Ask what to create` L42-54), `.aw/system/workflows/release-notes/release-notes.md` (`## Protocol` L18-48), `.aw/system/workflows/incident/incident.md` (`## Protocol` L34-61), `.aw/system/workflows/research-prompt/research-prompt.md` (`## Step 1: Gather topic, scope, and constraints` L43-50), `.aw/system/workflows/handoff/handoff.md` (`## Step 2: Harvest the nuance ...` L49-56, `## Sensitivity and privacy contract (MANDATORY)` L86-105), `.aw/system/workflows/verify/verify.md` (L1-90, confirmed CLI helper `run_checks.py` owns routine interactive check confirmation), all 23 workflow paths named in `E-04` item 1 (all 23 verified present under `.aw/system/workflows/`), `tests/test_plan_review_step_files.py` (L1-103), `tests/test_workflow_bodies_writing_standard.py` (L15-27, confirms `research-prompt/research-prompt.md` is pinned), `agent_workflows/engine.py::merge_aw_block` (L2197) and `write_file` (L2756-2828), and backlog `34xiw-boc63` (`graduated`). Found and fixed update-fixture flaw (`PR-001`) and shortened/missing headings (`PR-002`).

### Step R2

- Checked: E/V bijection (`E-01`..`E-05` map 1:1 to `V-01`..`V-05`), `scope_paths` (8 files cover every planned edit), `item_dependencies` (`executed:57vef-dug56, executed:65roj-yiy41`), `aw ipd lint --phase author --agent` (clean, exit 0) and `aw ipd lint --phase review-finalize --agent` (clean, exit 0), re-derivation convention (`V-04`/`V-05` demand pinned behaviors re-derived at execution time), runtime-demonstration reachability (after `PR-001` specifies matching `managed-sections.json` hash seeding in a dedicated temp repo, `aw install -y` demonstrably upgrades both `AGENTS.md` and stale workflow bodies cleanly), and execution contract in `## Approval and execution gate` (approval + dependency gate, scope fence with `--scope-reason`/`--scope-ack` and no STOP-on-scope clause, honesty rule noting automated delivery tests do not prove live model compliance, path-scoped `aw commit`, never-push, and unconditional `aw ipd finalize` obligation with conditional runner/executor ownership).

### Step R3

- Checked: All safety and privacy guardrails preserved across the seven workflows (`setup-repo` per-step yes/no/skip and staging-only; `benchmark` read-only system state and per-submission HPC consent never bypassed by `--yes`; `scaffold` no-overwrite; `release-notes` never publish/tag/push/deploy; `incident` repo-scoped honesty and blameless discipline; `research-prompt` Prompt-Purity Contract and `aw prompts new`; `handoff` `## Sensitivity and privacy contract (MANDATORY)`, `untracked/` lane, and no-auto-commit); `aw sanitize --agent` runs in `E-05`.

### Step R4

- Checked: Correctness and test isolation (`PR-001` ensures the update test uses a dedicated `TemporaryDirectory` instead of mutating the module-scoped `installed_repo` fixture and seeds a matching `.aw/system/managed-sections.json` hash so `merge_aw_block` exercises consent case 1); canonical reuse (single source of truth in `askme.md` per P8); P16 compliance (behavioral assertions strictly on installed files and CLI exit codes); anti-regression (`PR-003` preserves `research-prompt.md`'s `technical-writing.md` reference and includes all seven targeted suites in `E-05`/`V-05`); right-sizing (5 focused E-items across 3 task groups, 8 cohesive `scope_paths`, no split needed); and truthful `## Spec / documentation sync`.

### Step S5

- Checked: Pre-existing open questions (`None.`) and all four review findings (`PR-001`..`PR-004`, all `Low` overall Remediation Risk and fixed in place). One reversible test-design decision resolved from repository evidence was recorded in `### Decisions` (`D-1`). Zero open or deferred findings remain; zero human decisions required.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | HIGH | IN-SCOPE | R4 Correctness & Testing / R2 Executability | `tests/test_plan_review_step_files.py:14-34` (`installed_repo` module fixture, `@pytest.mark.core`), `agent_workflows/engine.py:2197,3452-3459` (`merge_aw_block`, `update_agents_pointer`), plan `E-04` item 3 (`L47`), `V-04` (`L145`) | `E-04` item 3's parenthetical overwrote only `spec-review.md` and `s5-questions.md` (making its assertion that `aw install -y` updates `AGENTS.md` vacuous), omitted the `merge_aw_block` consent case 1 hash requirement in `.aw/system/managed-sections.json` (overwriting `AGENTS.md` without updating the manifest causes `merge_aw_block` to preserve the stale file as user-modified), and did not require a dedicated `TemporaryDirectory` separate from the module-scoped `installed_repo` fixture (risking order-dependent failures under `pytest-randomly`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-04` item 3, `## Project conventions discovered`, and `V-04` to require an isolated `TemporaryDirectory`, seed pre-change `AGENTS.md#aw:pointer` prose with its matching `.aw/system/managed-sections.json` hash alongside stale `spec-review.md` and `s5-questions.md`, re-run `aw install -y`, and verify both `AGENTS.md` and installed workflows update cleanly (recommendation strength: very strong). |
| PR-002 | MEDIUM | IN-SCOPE | R1 References | `.aw/system/workflows/setup-repo/setup-repo.md:23`, `benchmark/benchmark.md:24`, `scaffold/scaffold.md:14`, `handoff/handoff.md:49-56,86-105`, plan `E-01` (`L21-23`), `E-03` item 2 (`L37`) | Shortened or omitted section headings: `setup-repo.md`, `benchmark.md`, and `scaffold.md` use `## Operating principles (MUST)`, and `handoff.md` carries its interactive approval prompts under `## Sensitivity and privacy contract (MANDATORY)` and `## Step 2: Harvest the nuance (working style, preferences, the why)`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01` items 1-3 and `E-03` item 2 to cite the exact Markdown headings across all four files (recommendation strength: strong). |
| PR-003 | MEDIUM | IN-SCOPE | R4 Anti-regression / Testing | `tests/test_workflow_bodies_writing_standard.py:15-27,49-73`, `tests/test_plan_review_feasibility_rule.py`, `tests/test_spec_review_attestation.py`, plan `E-03` item 1 (`L36`), `E-05` (`L54-57`), `V-05` (`L150`) | `E-03` item 1 did not warn to preserve `research-prompt.md`'s backticked `technical-writing/technical-writing.md` reference pinned by `tests/test_workflow_bodies_writing_standard.py`; `E-05` item 1 omitted `test_plan_review_feasibility_rule.py`, `test_spec_review_attestation.py`, and `test_workflow_bodies_writing_standard.py` from the whole-corpus targeted run; and `E-05` item 3 / `V-05` did not clarify Set-attribution for `aw check all --agent` or execution-time re-derivation. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added the `technical-writing.md` preservation note in `E-03` item 1 and `## Project conventions discovered`, added all three workflow-contract suites to `E-05` item 1 and `V-05`, and clarified execution-time re-derivation and Set-scoped `aw check all --agent` verification (recommendation strength: strong). |
| PR-004 | LOW | IN-SCOPE | Check P Proofread | `.aw/system/workflows/technical-writing/technical-writing.md:30`, plan `## Goal` (`L12`) | `## Goal` omitted the graduated backlog path for `34xiw-boc63`, wrote `"Orders 01 through 04"` where the 23 routed workflows span Orders 02 through 04, and packed all clauses into a single 64-word sentence. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added the graduated backlog path, corrected `"Orders 02 through 04"` for the 23 routed workflows, and split `## Goal` into two concise sentences (recommendation strength: strong). |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | How should `E-04` item 3 test `aw install -y` updating both `AGENTS.md` and stale workflow bodies inside `@pytest.mark.core` `tests/test_plan_review_step_files.py` without flaking under `pytest-randomly` or triggering `merge_aw_block` consent case 3? | Use a dedicated `TemporaryDirectory` separate from the module-scoped `installed_repo` fixture, seed a pre-change `AGENTS.md#aw:pointer` body with its matching hash recorded in `.aw/system/managed-sections.json` via `agent_workflows.manifest` alongside stale `spec-review.md` and `s5-questions.md`, and re-run `aw install -y` to verify both update cleanly. | Mutate `installed_repo` in place (breaks test isolation under `pytest-randomly`) or overwrite only workflow bodies without seeding pre-change `AGENTS.md` (leaves the `AGENTS.md` update claim untested). | `tests/test_plan_review_step_files.py:14-34`, `agent_workflows/engine.py:2197,3452-3459`. | yes |
