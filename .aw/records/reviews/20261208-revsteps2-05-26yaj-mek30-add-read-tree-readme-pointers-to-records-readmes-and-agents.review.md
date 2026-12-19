---
subject: 26yaj-mek30
subject_type: ipd
ref: .aw/records/reviews/20261208-revsteps2-05-26yaj-mek30-add-read-tree-readme-pointers-to-records-readmes-and-agents.review.md
---
<!-- aw-managed: review metadata lives in .aw/records/meta/26yaj-mek30.jsonl; use `aw show 26yaj-mek30`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 26yaj-mek30

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `E-03`, `## Findings`, `## Proposed changes`, `## Scope check`, `## Spec / documentation sync`, `V-03` | Listed only 6 installer README templates, omitting `agents-README.md` (`aw` `.aw/records/README.md`), `agents-legacy-README.md` (`legacy` `.agents/README.md`), and `agents-docs-prompts-README.md` (`prompt-library/README.md`) | Added all 3 missing templates to `scope_paths`, `E-03`, `## Findings`, `## Proposed changes`, `## Scope check`, `## Spec / documentation sync`, and `V-03` (9 templates total) | Matches `agent_workflows/engine.py:8186-8233` installer mapping so `aw` and `legacy` scratch installs actually receive the pointers (`PR-001`) |
| `E-02`, `E-04`, `## Proposed changes`, `V-02`, `V-04` | Scanned all `.aw/records/*` subdirectories without excluding `.aw/records/meta/` (which has no `README.md`) or untracked runtime directories; omitted `tests/test_agents_section_records.py` | Clarified that `.aw/records/meta/` is the tracked metadata-log store (excluded from typed-artifact README scan alongside untracked dirs), noted `meta/` in `.aw/records/README.md`, added `tests/test_agents_section_records.py`, and aligned `V-04` checks with `agents-README.md` and `agents-docs-prompts-README.md` | Prevents false test failure on `.aw/records/meta/` and adds `agents_pointer_prose` regression coverage (`PR-002`, `PR-003`) |
| `E-01`, `V-01`, `## Approval and execution gate` | Named `.aw/records/README.md` only in `E-01` prose; omitted prerequisites, open-questions status, scope fence (`--scope-reason`/`--scope-ack`), honesty rule, and conditional runner/executor `aw ipd finalize` in gate | Parameterized records-root path for both `aw` (`.aw/records/README.md`) and `legacy` (`.agents/README.md`) in `E-01`, added `34var-nim29 G5` to `V-01`, normalized citations to `path::Symbol`, and replaced the gate with the complete R2/S7 execution contract | Layout parity, citation conformance, and mandatory R2/S7 execution contract (`PR-003`, `PR-004`) |

#### Issues

(none)

### Step T

1. Yes. The plan modifies `agent_workflows/engine.py::agents_pointer_prose`, `AGENTS.md`, `.aw/system/managed-sections.json`, and 9 installer README templates shipped to target repositories.
2. No. The plan edits documentation prose, READMEs, and installer README templates; it does not touch leak sanitization, commit locks, worktree isolation, merge gates, or sandbox policy.
3. Yes. `IPD-Z603` flags 22 (now 25) work `scope_paths` across `engine.py`, `AGENTS.md`, `managed-sections.json`, 12 records READMEs, 9 templates, and tests, though organized into 4 small E-items adding one short documentation pointer.
4. Yes. `scope_paths` lists all 25 paths in `.aw/records/meta/26yaj-mek30.jsonl` (including the 3 missing templates added during review).
5. No. Changes are documentation/template text and `AGENTS.md` pointer prose verified deterministically by `tools/regen_agents_block.py --check` and `tests/test_installer.py`.
- Selected tier: `complex` (to run R5, R6 decomposition review for `IPD-Z603`, and R7 cross-plan consistency inside Set `revsteps2`).

AW-TIER: complex

### Step R1

- Checked: `agent_workflows/engine.py` (`agents_pointer_prose:1408-1470`, template installation mapping L8170-8245, `install_into_repo:9356`), `tools/regen_agents_block.py`, `.aw/records/README.md` (all 50 lines), all 12 subdirectories under `.aw/records/` (verified all 11 typed-artifact trees have `README.md` with 0 em/en dashes, while `meta/` has no `README.md`), all 23 files under `.aw/system/workflows/templates/` (verified 0 em/en dashes and 0 `/plan-review-long` references, and identified the 3 omitted README templates), `DECISIONS.md` D73 (L2036-2042), `tests/test_agents_section_records.py`, `tests/test_installer.py`, Set `revsteps2` orchestrator `86pac-diy28`, and prerequisite sibling `79rov-coh11`.
- Verified `.aw/records/README.md` lines 40-44 still contain outdated `records/history.jsonl` and `records/plans/INDEX.*` / `records/research/INDEX.*` phrasing targeted by `E-02`.

### Step R2

- Checked: E/V bijection (`E-01`..`E-04` mapped 1:1 to `V-01`..`V-04`), qualified post-cutover spec citations (`34var-nim29 G5`), `scope_paths` coverage (updated to 25 paths), `item_dependencies` (`executed:17wuj-buc76, executed:53kuj-pem47, executed:79rov-coh11`), concrete evidence and runtime-demonstration reachability (`agent_workflows/engine.py::install_into_repo` in `V-04`), absence of disguised human preconditions (`IPD-Q502`), and complete R2/S7 execution contract in `## Approval and execution gate`.
- Found and fixed `PR-001` (3 missing installer README templates), `PR-002` (`.aw/records/meta/` exclusion in `E-04`), `PR-003` (incomplete execution contract, layout-parameterized `E-01`, and `tests/test_agents_section_records.py`), and `PR-004` (`path::Symbol` normalization).

### Step R3

- Checked (full form): installer template hygiene and manifest integrity. Verified `tools/regen_agents_block.py` updates only `AGENTS.md` and `.aw/system/managed-sections.json` via `engine.merge_aw_block` without touching unrelated files; no secrets, trust-boundary bypasses, or executable shell hooks are introduced.

### Step R4

- Checked: correctness and data integrity (A), architecture and operability (C), anti-regression and domain invariants (D), testing and verification (E), KISS/principles/UX (F), right-sizing and conceptual density, and spec/documentation sync.
- Found and fixed `PR-001` (installer installs `.aw/records/README.md` from `agents-README.md`, `.agents/README.md` from `agents-legacy-README.md`, and `.aw/records/prompt-library/README.md` from `agents-docs-prompts-README.md`, NOT `agents-docs-README.md` for `aw` layout), `PR-002` (`meta/` exclusion in `E-04`), and `PR-003` (`tests/test_agents_section_records.py` regression coverage and layout-parameterized `E-01`).
- Spec/documentation sync: implements `34var-nim29` Section 15 Order 08 directly; no spec amendments needed.

### Step R5

- Checked (eight reviewer personas against `.aw/system/workflows/release-review/00-run-protocol.md#Review mindset: the eight reviewer personas`):
  1. QA/QC: caught the 3 missing templates (`PR-001`) that would have left `aw`-layout scratch installs missing the pointer in `.aw/records/README.md` and `prompt-library/README.md`.
  2. Testing/regression: fixed `.aw/records/meta/` scan trap in `E-04` (`PR-002`) and added `tests/test_agents_section_records.py` (`PR-003`).
  3. UI/UX: verified zero em/en dashes across all target READMEs and templates and layout-accurate paths in `AGENTS.md`.
  4. Architect: confirmed single-source `AGENTS.md` generation through `engine.py::agents_pointer_prose` + `tools/regen_agents_block.py` and exact alignment with `engine.py:8186-8233`.
  5. Software engineer: ensured every template name and `scope_paths` entry matches the exact installer mapping.
  6. Power user: preserved non-limiting bucket standard (D73) and removed stale `INDEX.*` / `history.jsonl` claims in `.aw/records/README.md`.
  7. Novice: elevated the read-tree-README rule to the opening section of `.aw/records/README.md`, every tree README, and `AGENTS.md`.
  8. Stakeholder: confirmed full coverage of `34var-nim29` Section 15 Order 08 and alignment with `86pac-diy28`.

### Step R6

- Checked: `IPD-Z603` advisory (25 work `scope_paths` vs guidance 8), E-item count (4 E-items, within guidance 5), conceptual density per E-item, comparison with executed `revsteps2` sibling `63gij-nek86` (5 E-items, 24 `scope_paths`), and membership as Order 05 under approved orchestrator `86pac-diy28`.
- Assessment: 21 of the 25 paths are short parallel README/template markdown files receiving the same 2-3 sentence pointer update across just 4 focused E-items (`E-01` generator, `E-02` records READMEs, `E-03` installer templates, `E-04` tests). Splitting a 4-item documentation-pointer child plan inside an already-approved orchestrator Set would add unnecessary nested Set overhead without reducing risk.
- Split-Recommended: no

### Step R7

- Checked: Set `revsteps2` orchestrator `86pac-diy28` (`approved`), executed siblings `72gor-hay50`, `34daj-tek48`, `63gij-nek86`, and reviewed prerequisite sibling `79rov-coh11`.
- Verified `26yaj-mek30` aligns with `86pac-diy28` E-05 and Completion criteria, cleanly depends on `executed:79rov-coh11` so `aw check citations` exists before `26yaj-mek30` documents and tests it, and shares zero `scope_paths` with `79rov-coh11`.

### Step S5

- Checked: `OQ-01` is `Status: resolved` (both `aw` and `legacy` layouts receive the pointer); zero open questions remain; zero disguised prose preconditions (`IPD-Q502`); all 4 findings (`PR-001`..`PR-004`) are `FIXED` with Low Remediation Risk; all self-resolved clarifications are `Reversible: yes` and recorded in `### Decisions`.

### Pass 2

- Re-checked R2 (`scope_paths` and execution contract), R4 (`E-01`..`E-04`, `V-01`..`V-04`), and R7 (Set `revsteps2` alignment) after adding the 3 missing installer templates to `scope_paths` via `aw ipd scope add`.
- Confirmed all 25 `scope_paths` match `E-01`..`E-04`, `## Findings`, `## Proposed changes`, `## Scope check`, `## Spec / documentation sync`, and `V-03`, with zero em/en dashes introduced and no new findings.

### Step S6

- Checked: Pass 1 added 3 template paths to `scope_paths`, triggering Pass 2 above. Pass 2 verified complete internal and cross-plan consistency with no further `E-*`/`V-*`, `scope_paths`, or `item_dependencies` changes. Ready for Step S7.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | UNDER-SCOPE | R4 Correctness / Installer Parity | Plan `E-03`, `V-03`; `agent_workflows/engine.py:8186-8233` | `E-03` and `scope_paths` listed only 6 README templates (`plans-README.md`, `agents-docs-README.md`, `agents-docs-{specs,research,walkthroughs}-README.md`, `prompts-README.md`), omitting `agents-README.md` (which `aw`-layout installs use for `.aw/records/README.md`), `agents-legacy-README.md` (`legacy` `.agents/README.md`), and `agents-docs-prompts-README.md` (`prompt-library/README.md`). An `aw`-layout scratch install in `E-04` never copies `agents-docs-README.md` at all. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added all 3 missing templates to `scope_paths` via `aw ipd scope add`, updated `E-03`, `## Findings`, `## Proposed changes`, `## Scope check`, `## Spec / documentation sync`, `V-03`, and `V-04` to cover all 9 templates. Recommendation strength: very strong. |
| PR-002 | MEDIUM | IN-SCOPE | R4 Correctness / Testing | Plan `E-02`, `E-04` item (c); `.aw/records/meta/` (exists without `README.md`) | `E-04` item (c) asserted that every tracked directory under `.aw/records/` has a `README.md` linked from `.aw/records/README.md`, without excluding `.aw/records/meta/` (the append-only metadata-log directory, which carries no `README.md`) or untracked runtime directories such as `runs/`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02`, `E-04`, `## Proposed changes`, and `## Scope check` to distinguish the 11 typed-artifact trees from `.aw/records/meta/` and untracked runtime directories. Recommendation strength: very strong. |
| PR-003 | MEDIUM | IN-SCOPE | R2 / S7 Execution Contract & Test Coverage | Plan `E-01`, `## Required tests / validation`, `## Approval and execution gate`; `agent_workflows/engine.py::agents_pointer_prose:1408`, `tests/test_agents_section_records.py` | `E-01` prose named `.aw/records/README.md` without specifying `.agents/README.md` for `legacy` layout; `## Required tests / validation` omitted `tests/test_agents_section_records.py`; and `## Approval and execution gate` omitted open-questions status, prerequisites, scope fence (`--scope-reason`/`--scope-ack`), honesty rule, and conditional runner/executor `aw ipd finalize`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Parameterized records-root paths for both `aw` and `legacy` layouts in `E-01`, added `tests/test_agents_section_records.py` to validation and `V-04`, added `34var-nim29 G5` to `V-01`, and replaced the gate with the complete R2/S7 execution contract. Recommendation strength: strong. |
| PR-004 | LOW | IN-SCOPE | Check P / R1 Polish | Plan `E-01`, `## Proposed changes` item 4, `## Scope check` | Short module references (`engine.agents_pointer_prose`, `engine.install_into_repo`) instead of Section 11.1 `path::Symbol` anchors. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Normalized citations to Section 11.1 `path::Symbol` form and aligned `## Scope check` with `scope_paths` (`aw show 26yaj-mek30`). Recommendation strength: strong. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | Should `26yaj-mek30` be split under R6 because `IPD-Z603` flags 25 work `scope_paths`? | Keep as one child plan (`- Split-Recommended: no`). | Split into a nested Set separating `AGENTS.md`, records READMEs, and templates. | 21 of 25 files are parallel README/template markdown files receiving the same 2-3 sentence pointer update across 4 small E-items, already scoped as Order 05 under approved orchestrator `86pac-diy28` (comparable to executed sibling `63gij-nek86` with 24 paths). | yes |
| D-2 | Should `E-03` sync all 9 installer README templates (including `agents-README.md`, `agents-legacy-README.md`, and `agents-docs-prompts-README.md`)? | Yes, include all 9 templates used by `engine.py:8186-8233`. | Edit only the 6 originally listed templates. | `agent_workflows/engine.py:8188-8223` installs `agents-README.md` (not `agents-docs-README.md`) as `.aw/records/README.md` in `aw`-layout repos and `agents-docs-prompts-README.md` as `.aw/records/prompt-library/README.md`. | yes |
