---
subject: 65roj-yiy41
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/65roj-yiy41.jsonl; use `aw show 65roj-yiy41`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 65roj-yiy41

## Subject-Path

.aw/records/plans/pending/20261207-askmerequired-03-65roj-yiy41-route-discovery-assess-migrate-and-whatnext-workflows-throug.ipd.md

## Round 1

Pre-execution plan review conducted 2026-12-07 at `standard` tier against the current repository state. Structural preflight `aw ipd lint --phase author --agent` passed (exit 0, `outcome: clean`, 0 findings). All eight target workflow documents (`.aw/system/workflows/getting-started/getting-started.md`, `.aw/system/workflows/assess/assess.md`, `.aw/system/workflows/assess-all/assess-all.md`, `.aw/system/workflows/assess/lenses/local-leaks.md`, `.aw/system/workflows/assess/lenses/accessibility.md`, `.aw/system/workflows/assess/lenses/prose.md`, `.aw/system/workflows/migrate/migrate.md`, `.aw/system/workflows/whatnext/whatnext.md`), `agent_workflows/doctor.py::probe_installed_doc_references`, `tests/test_workflow_bodies_writing_standard.py`, `tests/test_release_readiness_producers.py`, and backlog item `34xiw-boc63` were verified directly from repository files. Four findings (`PR-001`..`PR-004`) were identified, all with `Low` overall remediation risk, and fixed in place across the plan. Zero blocking open questions remain.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Goal` | Omitted backlog item `34xiw-boc63` citation and packed goal and guardrail clauses into one 47-word sentence | Cites graduated backlog `34xiw-boc63` path and splits into two concise sentences | Check P Req 2 (`PR-004`) |
| `E-02`, `E-03`, `E-04`, `## Findings` (`F-02`, `F-03`) | Shortened or omitted exact section headings across `assess.md`, `assess-all.md`, `local-leaks.md`, `accessibility.md`, `prose.md`, `migrate.md`, and `whatnext.md`; omitted explicit preservation of `assess.md` propose-only rule, `assess-all.md` `$ARGUMENTS` confirmation, and `whatnext.md` untrusted comms-payload / no-`TODO.md` guardrails | Cites exact Markdown headings across all seven files (including `local-leaks.md` `## Triage` item 2 and `migrate.md` `## Protocol` item 1) and explicitly preserves propose-only, `$ARGUMENTS` confirmation, no-`TODO.md`, and untrusted comms-payload guardrails | Check R1 References & R4 Anti-regression / Security (`PR-002`, `PR-003`) |
| `E-05`, `## Project conventions discovered`, `## Proposed changes` item 5, `## Required tests / validation`, `V-05` | Claimed `test_fresh_install_doctor_zero_dangling_doc_references` confirms `../askme/askme.md` and `../../askme/askme.md` links resolve in the eight edited workflows (false: `doctor.probe_installed_doc_references` does not scan `.aw/system/workflows/**/*.md`), used `Class::method`, and bound `V-05` on a test function name | Replaces the vacuous `doctor` claim with a direct temporary target-repo `engine.install_into_repo` link-resolution check across all eight installed workflows and binds `V-05` on pinned behaviors re-derived at execution time | Check R2 Executability, R1 References & Check P (`PR-001`, `PR-004`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

- Checked: `.aw/records/meta/65roj-yiy41.jsonl` (`plan_role: child`, `order: 3`, `set: askmerequired`, `from_backlog: 34xiw-boc63`, `blocks_release: next`, `item_dependencies: executed:11tum-xoy32`, 8 `scope_paths`), plan file (5 `E-*` items across 3 task groups, 5 `V-*` items).

1. Yes — changes interactive human questioning instructions across eight installed discovery, assessment, migration, and next-action workflows consumed by target repositories and verified downstream by Order 04 (`25cix-suh33`) and Order 05 (`41jud-vog96`).
2. No — does not touch code guarding private data, commits, worktree isolation, merges to main, or the sandbox.
3. No — focused 5-item plan across 3 task groups and 8 cohesive workflow `scope_paths`.
4. Yes — `scope_paths` lists all 8 modified workflow files.
5. Yes — broken relative links (especially two-level `../../askme/askme.md` paths in `assess/lenses/`) or weakened read-only / untrusted-payload guardrails would degrade installed workflows and fail Order 04 checks, though bounded and reversible via Git.

Tier: `standard`.

### Step R1

- Checked: `.aw/system/workflows/getting-started/getting-started.md` (`## Step 3: Ask the goal and route` L46-71, `askme` row L62), `.aw/system/workflows/assess/assess.md` (`## Selecting the concern (which lens)` L40-57, `## What this workflow does NOT do` L82), `.aw/system/workflows/assess-all/assess-all.md` (`## Confirm scope and cost first (do not silently run everything)` L15-30), `.aw/system/workflows/assess/lenses/local-leaks.md` (`## What to cover` L84-107, `## Triage (human judgment on the parsed records)` L109-120), `.aw/system/workflows/assess/lenses/accessibility.md` (`## Interactive consult before proposing look/feel changes (this lens)` L106-119), `.aw/system/workflows/assess/lenses/prose.md` (`## Two modes (the author chooses; default is assess)` L66-85), `.aw/system/workflows/migrate/migrate.md` (`## Protocol` item 1 L20-23, `## Guardrails` L60-66), `.aw/system/workflows/whatnext/whatnext.md` (`## Memory kernel` L14-31, `## Step 4: Offer to file uncaptured findings as backlog items (opt-in, confirmed)` L117-152), `agent_workflows/doctor.py::probe_installed_doc_references` (L966-1047), `tests/test_workflow_bodies_writing_standard.py` (L49-73), `tests/test_release_readiness_producers.py`, and backlog `34xiw-boc63` (`graduated`). Found and fixed false `doctor` workflow-scan claim (`PR-001`) and shortened/incomplete section headings (`PR-002`).

### Step R2

- Checked: E/V bijection (`E-01`..`E-05` map 1:1 to `V-01`..`V-05`), `scope_paths` (8 workflow files cover every planned edit), `item_dependencies` (`executed:11tum-xoy32`), `aw ipd lint --phase author --agent` (clean, exit 0) and `aw ipd lint --phase review-finalize --agent` (clean, exit 0), re-derivation convention (`V-05` revised to bind on behaviors pinned re-derived at execution time rather than a test function name), runtime-demonstration reachability (`V-01`..`V-04` inspect `git diff`; `V-05` runs the temporary target-repo `engine.install_into_repo` link-resolution script, bare `python3 -m pytest`, and `aw sanitize --agent` — all directly reachable), and execution contract in `## Approval and execution gate` (approval + dependency gate, scope fence with `--scope-reason`/`--scope-ack` and no STOP-on-scope clause, honesty rule, path-scoped `aw commit`, never-push, and unconditional `aw ipd finalize` obligation with conditional runner/executor ownership).

### Step R3

- Checked: Read-only and trust-boundary guardrails preserved across all eight workflows (`getting-started`, `assess`, `assess-all`, `migrate`, `whatnext` Steps 1-3 read-only; `whatnext` Step 4 diff-confirmed `aw backlog new --apply` and prohibition against writing untrusted comms-message payloads verbatim into backlog items reinforced under `PR-003`; `local-leaks` deterministic `--agent --warn` consumption and human-only public-vs-leak judgment preserved); target-neutral relative paths (`../askme/askme.md` and `../../askme/askme.md`) and `aw sanitize --agent` prevent local-path leaks.

### Step R4

- Checked: Canonical reuse (single source of truth in `.aw/system/workflows/askme/askme.md` per P8 and removing `GUIDING_PRINCIPLES P12` references from target-installed workflows per P7); anti-regression and guardrail preservation (`PR-003`); non-vacuous installed link verification (`PR-001`); right-sizing (5 focused E-items across 3 task groups and 8 cohesive `scope_paths`, no split needed); and truthful `## Spec / documentation sync` (no specification, README, or CLI flag changes).

### Step S5

- Checked: Pre-existing open questions (`None.`) and all four review findings (`PR-001`..`PR-004`, all `Low` overall Remediation Risk and fixed in place). One reversible validation choice resolved from repository evidence was recorded in `### Decisions` (`D-1`). Zero open or deferred findings remain; zero human decisions required.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | HIGH | IN-SCOPE | R2 Executability / R1 References | `agent_workflows/doctor.py:966-1047` (`probe_installed_doc_references`), `tests/test_workflow_bodies_writing_standard.py:49-73`, `.aw/system/workflows/plan-review/steps/r2-executability.md:67`, plan `E-05` item 1 (`L54`), `## Project conventions discovered` (`L64`), `## Required tests / validation` (`L117`), `V-05` (`L153`) | `E-05` item 1 and `V-05` claimed running `test_fresh_install_doctor_zero_dangling_doc_references` verifies that every `../askme/askme.md` and `../../askme/askme.md` path added across the eight edited workflows resolves cleanly. In fact, `doctor.probe_installed_doc_references` scans only `AGENTS.md`, `.aw/records/**/README.md`, and `.aw/inbox/README.md` (explicitly excluding `workflows/`), so that test would pass vacuously even with broken links in all eight workflows; `V-05` also bound on a single test function name rather than pinned behaviors re-derived at execution time. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced the vacuous `doctor` claim across `E-05`, `## Project conventions discovered`, `## Proposed changes`, `## Required tests / validation`, and `V-05` with a direct temporary target-repo `engine.install_into_repo` link-resolution check verifying every backticked `*askme/askme.md` path across all eight installed workflows resolves on disk to `<target>/.aw/system/workflows/askme/askme.md`, and rewrote `V-05` to bind on pinned behaviors re-derived at execution time (recommendation strength: very strong). |
| PR-002 | MEDIUM | IN-SCOPE | R1 References | `.aw/system/workflows/assess/assess.md:40`, `assess-all/assess-all.md:15`, `assess/lenses/local-leaks.md:101-120`, `assess/lenses/accessibility.md:106`, `assess/lenses/prose.md:66`, `migrate/migrate.md:20-23`, `whatnext/whatnext.md:117`, plan `E-02` (`L27-29`), `E-03` (`L37-39`), `E-04` (`L45-46`), `## Findings` (`F-02`, `F-03`) | Several workflow heading citations were shortened or omitted: `assess.md` uses `## Selecting the concern (which lens)`; `assess-all.md` uses `## Confirm scope and cost first (do not silently run everything)`; `local-leaks.md` places advisory `warn` confirmation under `## Triage (human judgment on the parsed records)` item 2; `accessibility.md` uses `## Interactive consult before proposing look/feel changes (this lens)`; `prose.md` uses `## Two modes (the author chooses; default is assess)`; `migrate.md` scopes confirmation under `## Protocol` item 1 (`**Scope the migration.**`); and `whatnext.md` uses `## Step 4: Offer to file uncaptured findings as backlog items (opt-in, confirmed)`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02`, `E-03`, `E-04`, `F-02`, and `F-03` to cite the exact Markdown headings across all seven files (recommendation strength: strong). |
| PR-003 | MEDIUM | IN-SCOPE | R4 Anti-regression / R3 Security | `.aw/system/workflows/whatnext/whatnext.md:27,127-145`, `.aw/system/workflows/assess/assess.md:82`, `.aw/system/workflows/assess-all/assess-all.md:28-30`, plan `E-02` (`L28-29`), `E-04` item 2 (`L46`) | `E-02` and `E-04` omitted explicit preservation of three important guardrails during editing: `whatnext.md`'s trust-boundary prohibition against writing untrusted comms-message payloads verbatim into backlog items (and no-`TODO.md` rule), `assess.md`'s propose-only / never-execute contract, and `assess-all.md`'s requirement to confirm scope and cost even when `$ARGUMENTS` pre-selects a scope. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added explicit preservation clauses in `E-02` items 1-2 and `E-04` item 2 (and reflected untrusted-payload rules in `## Goal`) (recommendation strength: strong). |
| PR-004 | LOW | IN-SCOPE | Check P Proofread | `.aw/system/workflows/plan-review/steps/p-proofread.md:22`, `.aw/system/workflows/technical-writing/technical-writing.md:30`, plan `## Goal` (`L12`), `E-05` (`L54`), `## Project conventions` (`L64`), `## Required tests` (`L117`), `V-05` (`L153`) | `## Goal` omitted the governing backlog item `34xiw-boc63` citation and packed all clauses into one 47-word sentence; `E-05`, `## Project conventions`, `## Required tests`, and `V-05` used double `::` (`Class::method`) syntax instead of Section 11.1 `Class.method`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added the graduated backlog `34xiw-boc63` citation and split `## Goal` into two concise sentences, and normalized all Python symbol references per Section 11.1 (recommendation strength: strong). |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | How should Order 03 (`65roj-yiy41`) verify that relative `askme.md` links (`../askme/askme.md` and `../../askme/askme.md`) across its eight edited workflows resolve in an installed target repository, given `doctor.probe_installed_doc_references` does not scan `.aw/system/workflows/` and persistent whole-Set tests belong to Order 04 (`25cix-suh33`)? | Run a focused temporary target-repository `engine.install_into_repo` link-resolution verification command in `E-05` item 1 / `V-05` covering all eight edited workflows without adding test files to Order 03's `scope_paths`, while keeping persistent whole-corpus tests across all 23 workflows owned by Order 04 (`25cix-suh33`). | Keep `test_fresh_install_doctor_zero_dangling_doc_references` (passes vacuously without scanning workflows), or expand Order 03 `scope_paths` to modify `tests/test_plan_review_step_files.py` (overlaps Order 04 `25cix-suh33`). | `agent_workflows/doctor.py:966-1047`, `tests/test_workflow_bodies_writing_standard.py:49-73`, `.aw/records/plans/pending/20261207-askmerequired-04-25cix-suh33-route-guided-workflows-through-askme-md-and-verify-installed.ipd.md` (`E-04`). | yes |
