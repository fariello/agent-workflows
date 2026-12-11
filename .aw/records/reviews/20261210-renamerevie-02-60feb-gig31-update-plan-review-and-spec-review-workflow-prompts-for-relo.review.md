---
subject: 60feb-gig31
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/60feb-gig31.jsonl; use `aw show 60feb-gig31`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 60feb-gig31

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `E-02` item 1, `F-01`, `F-02`, `V-01`, `V-02` | Counted matching lines rather than occurrences: stated 13 occurrences across `/plan-review` (7 in `s7-finalize.md`), 13 occurrences in `spec-review.md`, and 1 occurrence in `spec-review/README.md` (14 total). | Corrected to exact verified counts: 14 occurrences across 13 lines in `/plan-review` (8 across 7 lines in `s7-finalize.md`, with 2 on line 100) and 16 occurrences across 14 lines in `/spec-review` (14 across 13 lines in `spec-review.md` with 2 on line 65, and 2 on line 27 of `spec-review/README.md`), and added zero-match `git grep` checks to `V-01` and `V-02`. | Prevent executors from leaving the second occurrence behind on multi-hit lines (`PR-001`). |
| `E-02` item 2, `E-04` items 1-2, `## Required tests / validation`, `V-04` | Omitted four tokens from `WorkflowPackageTests.REQUIRED` (`aw specs set reviewed`, `review_findings`, `plan_readiness.VERDICTS`, `/spec-review`), omitted `tests/test_workflow_bodies_writing_standard.py`, and grepped only `"aw reviews|reviews record"`. | Listed every token in `tests/test_spec_review_attestation.py::WorkflowPackageTests.REQUIRED`, added `tests/test_workflow_bodies_writing_standard.py` to targeted validation, and expanded the grep regex to `"aw reviews|reviews record|reviews-record"`. | Close attestation-token, writing-standard test, and rule-prefix sweep gaps (`PR-002`). |
| `E-04` item 4, `## Scope check`, `## Approval and execution gate` | Used legacy bullet spelling `- Scope-Paths:` alongside schema-2 `.aw/records/meta/60feb-gig31.jsonl`. | Standardized terminology to `scope_paths` (inspected with `aw show 60feb-gig31`). | Maintain consistent schema-2 terminology (`PR-003`). |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguities remain. | None | None | very strong |

### Step T

1. Public interface, spec, contract, or workflow instructions: **Yes** - updates `/plan-review` and `/spec-review` workflow instructions and the `.aw/system/workflows/templates/plans-README.md` template installed into target repositories.
2. Sensitive/private data, git commits, worktree isolation, merges to main, or sandbox boundaries: **No** - edits only workflow prompt and template markdown files under `.aw/system/workflows/` (commits through standard `aw commit 60feb-gig31`).
3. Large or cross-cutting across modules or Set coordination: **Yes** - Order 02 of six-plan Set `renamerevie` (`item_dependencies: executed:66kos-fij26`), spanning 7 workflow and template files and feeding Order 05 (`62gaz-ver17`).
4. All modified files listed in `scope_paths`: **Yes** - all 7 files are declared in `.aw/records/meta/60feb-gig31.jsonl`.
5. Risk of data loss, breaking existing behavior, or hard-to-undo mistakes: **Yes** - leaving a stale `aw reviews record` invocation in `/plan-review` or `/spec-review` breaks automated review runs after `66kos-fij26` retires top-level `aw reviews`, and accidentally dropping a load-bearing token breaks `tests/test_spec_review_attestation.py` or `tests/test_plan_review_step_files.py`.
- Selected tier: `complex`

AW-TIER: complex

### Step R1

- Checked: `.aw/records/plans/pending/20261210-renamerevie-02-60feb-gig31-update-plan-review-and-spec-review-workflow-prompts-for-relo.ipd.md`, `.aw/records/meta/60feb-gig31.jsonl`, backlog `28jiz-mif11`, Set `renamerevie` orchestrator `66bot-sod24` and prerequisite `66kos-fij26`, all seven target files under `.aw/system/workflows/`, `.agents/skills/plan-review/SKILL.md`, `.agents/skills/spec-review/SKILL.md`, `agent_workflows/host_adapters.py::compute_workflow_semantic_digest`, `tests/test_spec_review_attestation.py`, `tests/test_plan_review_step_files.py`, `tests/test_plan_review_feasibility_rule.py`, `tests/test_workflow_bodies_writing_standard.py`, and `tests/test_host_adapters_skills.py`.
- Verified repo-wide `git grep` across `.aw/system/workflows/`, `.agents/`, `.opencode/`, and `.claude/`: all 7 files with `aw reviews` / `reviews record` matches are in `scope_paths`, zero matches exist in `.agents/`, `.opencode/`, or `.claude/`, and `host_adapters.compute_workflow_semantic_digest` hashes manifest metadata rather than markdown body bytes (so skill shims do not drift).
- Found and fixed `PR-001` (occurrence counts vs. matching line counts on three multi-hit lines: `s7-finalize.md:100`, `spec-review.md:65`, `spec-review/README.md:27`) and `PR-002` (four omitted tokens from `WorkflowPackageTests.REQUIRED` at `tests/test_spec_review_attestation.py:174-264` and missing `tests/test_workflow_bodies_writing_standard.py`).

### Step R2

- Checked: `E-01` through `E-04`, `V-01` through `V-04`, `## Required tests / validation`, `## Scope check`, `## Deferred / out of scope`, `## Open questions`, and `## Approval and execution gate`.
- Verified `E-*`/`V-*` 1:1 bijection (`4/4`), all 7 declared `scope_paths` match the edited files, `item_dependencies: executed:66kos-fij26` accurately gates this plan on Order 01, zero disguised human preconditions (`IPD-Q502`), all deferred items carry explicit `Carrier:` id6s (`88net-zih61`, `80dew-xag29`, `62gaz-ver17`), and the execution gate carries all required contract clauses (resolved OQs, scope fence without a stop-on-edit clause, pasted-output honesty rule, `aw commit 60feb-gig31`, never-push, and conditional managed-runner vs. standalone `aw ipd finalize`).
- Strengthened `V-01`, `V-02`, and `V-04` with zero-match `git grep` verification (`PR-001`) and `tests/test_workflow_bodies_writing_standard.py` (`PR-002`).

### Step R3

- Checked (full form, `complex` tier):
  - **Prohibitions and fail-closed gates:** `E-01` preserves the S6 prohibition against recording verdict/readiness early and the R2 honest-exhaustion rule; `E-02` preserves every `--readiness` prohibition on specs and every anti-forgery prohibition checked by `tests/test_spec_review_attestation.py::test_every_mention_of_a_forbidden_act_is_a_prohibition`.
  - **Secrets, leaks, and commits:** No code, network, or secret changes; `E-04`/`V-04` runs `aw sanitize --agent` and commits path-scoped via `aw commit 60feb-gig31`.
  - No security or privacy findings raised.

### Step R4

- Checked:
  - **Correctness and data integrity (A):** All 32 occurrences across the 7 workflow files are now accurately counted and verified by `git grep` (`PR-001`).
  - **Architecture and operability (C):** Edits the canonical `.aw/system/workflows/` source of truth directly; verified `.agents/skills/` routers and command shims do not inline workflow bodies or drift on body edits.
  - **Anti-regression and domain invariants (D):** `tests/test_spec_review_attestation.py`, `tests/test_plan_review_step_files.py`, `tests/test_plan_review_feasibility_rule.py`, `tests/test_workflow_bodies_writing_standard.py`, and `tests/test_installer.py` cover every invariant on the edited workflow bodies and installer templates.
  - **Testing and verification (E):** Strengthened with `tests/test_workflow_bodies_writing_standard.py` and the expanded `"aw reviews|reviews record|reviews-record"` grep regex (`PR-002`).
  - **KISS, principles, and UX (F):** Surgical wording updates preserving all flags, ordering rules, and zero em/en dashes in `plans-README.md`.
  - **Right-sizing and conceptual density:** 4 focused E-items across 2 task groups and 7 workflow markdown files; each E-item targets one logical workflow family or template.
  - **Spec and documentation sync:** Truthfully scopes workflow and template updates here while citing sibling carriers `88net-zih61`, `80dew-xag29`, and `62gaz-ver17`.

### Step R5

- Checked through all eight reviewer personas (`.aw/system/workflows/release-review/00-run-protocol.md#Review mindset: the eight reviewer personas`):
  - **QA / QC & Testing/Regression:** Caught `PR-001` (multi-hit lines miscounted as single hits) and `PR-002` (incomplete `REQUIRED` list, missing `test_workflow_bodies_writing_standard.py`, narrower grep regex).
  - **UI / UX & Novice:** Verified `plans-README.md` keeps zero em or en dashes and clear operator instructions.
  - **Architect & Software Engineer:** Verified skill shims and `host_adapters.compute_workflow_semantic_digest` do not require shim regeneration for body-only edits.
  - **Power User & Stakeholder:** Verified seamless workflow transition for `/plan-review` and `/spec-review` after `66kos-fij26` lands.

### Step R6

- Checked: `E-01` through `E-04`, 7 `scope_paths`, and Set `renamerevie` decomposition.
- The 7 workflow/template files form one small, cohesive child plan (Order 02); splitting further would add coordination overhead without reducing risk.
- Split-Recommended: no

### Step R7

- Checked: Set `renamerevie` orchestrator `66bot-sod24` and siblings `66kos-fij26` (Order 01), `88net-zih61` (Order 03), `80dew-xag29` (Order 04), and `62gaz-ver17` (Order 05).
- Verified disjoint `scope_paths`, valid `item_dependencies: executed:66kos-fij26`, consistent `aw meta log-review` spelling across the entire Set, and accurate `Carrier:` attribution for all deferred surfaces.

### Step S5

- Checked: `## Open questions`, `## Approval and execution gate`, and findings `PR-001` through `PR-003`.
- No open questions exist on `60feb-gig31` (`OQ-01` belongs to prerequisite `66kos-fij26`, which has been reviewed).
- All three findings (`PR-001` through `PR-003`) had `Low` Remediation Risk and were fixed in place; zero findings remain `OPEN` or `DEFERRED`, and zero questions were resolved from evidence on this plan (so `### Decisions` is omitted per `s5-questions.md`).

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | MEDIUM | IN-SCOPE | R1/R2 Accuracy & Executability | `.aw/system/workflows/plan-review/steps/s7-finalize.md:100`, `.aw/system/workflows/spec-review/spec-review.md:65`, `.aw/system/workflows/spec-review/README.md:27`, `60feb-gig31.ipd.md:28,61-62,114,119` | `E-02`, `F-01`, `F-02`, `V-01`, and `V-02` reported matching line counts as occurrence counts (`13` in `/plan-review`, `13` in `spec-review.md`, `1` in `spec-review/README.md`), overlooking that `s7-finalize.md:100`, `spec-review.md:65`, and `spec-review/README.md:27` each contain two `aw reviews record` occurrences (actual totals: 14 across 13 lines in `/plan-review`, 16 across 14 lines in `/spec-review`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated occurrence and line counts in `E-02`, `F-01`, `F-02`, `V-01`, and `V-02`, and added zero-match `git grep` checks to `V-01` and `V-02` so multi-hit lines cannot be partially updated (recommendation strength: strong). |
| PR-002 | MEDIUM | UNDER-SCOPE | R1/R2 Testing & Attestation Coverage | `tests/test_spec_review_attestation.py:174-264` (`WorkflowPackageTests.REQUIRED`), `tests/test_workflow_bodies_writing_standard.py:15-24`, `60feb-gig31.ipd.md:29,43-44,97-98,129` | `E-02` item 2 omitted four load-bearing tokens from `WorkflowPackageTests.REQUIRED` (`aw specs set reviewed` in the body and `review_findings`, `plan_readiness.VERDICTS`, `/spec-review` in the README); `E-04`/`V-04` omitted `tests/test_workflow_bodies_writing_standard.py` and used a narrower grep regex `"aw reviews|reviews record"` that skips `"reviews-record"`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added all four omitted tokens to `E-02` item 2 referencing `WorkflowPackageTests.REQUIRED`, added `tests/test_workflow_bodies_writing_standard.py` to `E-04`, `## Required tests / validation`, and `V-04`, and expanded the grep regex to `"aw reviews|reviews record|reviews-record"` (recommendation strength: strong). |
| PR-003 | LOW | IN-SCOPE | P Technical Writing & Terminology | `60feb-gig31.ipd.md:46,93,138` (`E-04`, `## Scope check`, `## Approval and execution gate`) | Used legacy bullet spelling `- Scope-Paths:` while citing schema-2 `.aw/records/meta/60feb-gig31.jsonl`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Standardized all three references to `scope_paths` (inspected with `aw show 60feb-gig31`) (recommendation strength: strong). |
