---
subject: 86zaq-fez18
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/86zaq-fez18.jsonl; use aw show 86zaq-fez18; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: IPD 86zaq-fez18

## Round 1

Reviewed `.aw/records/plans/pending/20261231-oqv2scaffold-01-86zaq-fez18-stop-scaffolding-legacy-v1-oq-stubs-in-ipd-skeletons-and-ass.ipd.md` in an isolated non-interactive review-sweep lane. The target plan was at `to-review`, committed and unchanged on entry, so the pre-review snapshot commit was skipped. Structural preflight `aw ipd lint --phase author --agent` returned `clean` (exit 0), and `aw check citations` reported 0 unresolved citations across 36 checked. Four findings (`PR-001` `HIGH`, `PR-002` `HIGH`, `PR-003` `MEDIUM`, `PR-004` `LOW`, all `Overall:Low` Remediation Risk) were identified and fixed in place, leaving zero open questions and zero unfixed findings (verdict: `APPROVE WITH REVISIONS APPLIED`, readiness: `go-pending-approval`, review depth: `standard`).

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal` Mermaid `flowchart LR` | Showed `assess/templates/ipd.md` and `orchestrator-ipd.md` disconnected from `build_skeleton` and omitted `test_ipd_templates.py` and `test_record_builder.py` | Connected `build_skeleton` to both assess templates, noted `manifest.hash_content` on `managed-sections.json`, and added `tests/test_ipd_templates.py` and `tests/test_record_builder.py` | Aligned diagram with codebase structure and normative text per Technical Writing Standard Requirement 12(d) (`PR-004`) |
| `E-02`, `## Project conventions discovered (Step 0)`, `## Proposed changes (ordered, validatable)` item 2, `V-02` | Specified hand-updating assess templates and generic SHA-256 digests in `.aw/system/managed-sections.json` without `manifest.hash_content` or `tests/test_ipd_templates.py` | Required regenerating both assess templates from `render_in_file_mirror + build_skeleton`, computing normalized digests via `agent_workflows/manifest.py::hash_content`, and running `tests/test_ipd_templates.py` and `tests/test_ipd_log_format.py` | Prevented raw `hashlib.sha256` manifest drift (`PR-001`) and enforced byte-for-byte template parity (`PR-002`) |
| `## Proposed changes (ordered, validatable)` item 4, `V-02` | `V-02` required bare `git diff` (empty after commit); `Proposed changes` item 4 did not specify how to preserve `check.ipd-uncarried-obligation` coverage in `tests/test_ipd_authoring.py` once `### OQ-01: TODO a question` is removed | Updated `V-02` to use `git show HEAD -- <paths>` (or `git diff` before committing) and specified inserting a real uncarried `### OQ-01:` block in the durable-carrier test | Ensured post-commit validation evidence is reproducible and anti-regression carrier coverage stays intact (`PR-003`) |
| `## Required tests / validation`, `V-04` | Omitted `tests/test_ipd_templates.py` and `tests/test_ipd_log_format.py` from targeted test command | Added `tests/test_ipd_templates.py` and `tests/test_ipd_log_format.py` to targeted validation commands | Verified template parity and schema H2 alignment directly (`PR-002`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step T

1. Yes: changes canonical IPD scaffold output in `agent_workflows/ipd_authoring.py::build_skeleton`, the packaged `/aw-assess` IPD templates, `.aw/system/managed-sections.json`, and the 64-entry golden fixture `tests/fixtures/record_builder/ready_plan_text_golden.json`, and acts as Order 01 prerequisite for sibling plans `54suy-gox90`, `79mab-keg49`, and `22ses-kos92` in Set `oqv2scaffold`.
2. No: declared `scope_paths` contain none of the seven guarded privacy, commit, worktree-isolation, or sandbox modules.
3. No: 4 `E-*` items across 1 task group touching 7 declared files.
4. Yes: `scope_paths` explicitly lists all 7 modified files.
5. Yes: writing raw `hashlib.sha256` instead of `manifest.hash_content` corrupts `.aw/system/managed-sections.json` drift detection, drifting templates break `tests/test_ipd_templates.py`, and dropping the legacy `### OQ-01:` marker from `_AUTHORING_PLACEHOLDERS` would break `check_engine._question_obligations` on pre-cutover drafts.

AW-TIER: standard

### Step R1

- Checked: `aw check citations` on the plan (0 unresolved across 36 checked), backlog item `28wet-toy35`, Set `oqv2scaffold` orchestrator `27xiw-poc23` and Order 02 sibling `54suy-gox90`, `agent_workflows/ipd_authoring.py` (`build_skeleton`, `_AUTHORING_PLACEHOLDERS`, `authoring_placeholders_resolved`), `agent_workflows/check_engine.py::_question_obligations`, `agent_workflows/manifest.py::hash_content`, `agent_workflows/ipd_lint.py` (`parse`, `lint_text`), `.aw/system/workflows/assess/templates/ipd.md`, `.aw/system/workflows/assess/templates/orchestrator-ipd.md`, `.aw/system/managed-sections.json`, `tests/test_ipd_templates.py`, `tests/test_ipd_log_format.py`, `tests/test_ipd_authoring.py`, `tests/test_ipd_scope_cli.py`, and `tests/test_record_builder.py`.
- Verified empirically: (1) `.aw/system/managed-sections.json` stores `manifest.hash_content(text)` (normalized SHA-256), not raw `hashlib.sha256` (`raw_sha256 == entry["sha256"]` is `False` while `manifest.hash_content(text) == entry["sha256"]` is `True` on `orchestrator-ipd.md`); and (2) replacing the legacy `### OQ-01:` stub with the proposed `None.` plus HTML comment yields `open_questions == []`, `authoring_placeholders_resolved == False`, and `ipd_lint.lint_text` disposition `conforming` with 0 diagnostics for both `child` and `orchestrator` roles.

### Step R2

- Checked: 1:1 `E-01`..`E-04` to `V-01`..`V-04` bijection, declared `scope_paths` (7 files), `item_dependencies` (`none`), execution contract in `## Approval and execution gate` (all 5 elements present and compliant, including conditional `AW_EXECUTION_ROLE=worker` finalize ownership), durable carriers in `## Deferred / out of scope (with reason)` (live siblings `54suy-gox90`, `79mab-keg49`, `22ses-kos92`), runtime-demonstration reachability, and absence of disguised prose preconditions (`IPD-Q502`).
- Raised and fixed `PR-002` (missing `tests/test_ipd_templates.py` and `tests/test_ipd_log_format.py`) and `PR-003` (`V-02` post-commit diff command and `tests/test_ipd_authoring.py` durable-carrier test guidance).

### Step R3

- Checked: full security and privacy rubric against `agent_workflows/ipd_authoring.py`, both assess templates, `.aw/system/managed-sections.json`, and test fixtures.
- No identity, authorization, secret-handling, command-execution, or leak-containment regressions.

### Step R4

- Checked: backward compatibility of retaining the legacy OQ-01 entry in `_AUTHORING_PLACEHOLDERS` for `check_engine._question_obligations`; cross-plan compatibility with Set `oqv2scaffold` Order 02 (`54suy-gox90`: newly scaffolded plans have `open_questions == []` and pass post-cutover `IPD-Q503` checks); normalized manifest hashing in `.aw/system/managed-sections.json`; golden fixture regeneration (`tests/test_record_builder.py::RecordBuilderGoldenTests`); right-sizing (4 focused E-items across 1 task group, no split warranted); and `## Spec / documentation sync` truthfulness.
- Raised and fixed `PR-001` (`manifest.hash_content` vs raw SHA-256 in `.aw/system/managed-sections.json`) and `PR-004` (Mermaid diagram completeness and parity).

### Step S5

- Checked: `## Open questions` (`No open questions.`), all 4 findings (`PR-001`..`PR-004`), and the askme three-way sort.
- All 4 findings had `Overall:Low` Remediation Risk and were fixed in place from authoritative repository evidence; zero unfixed findings remain and zero human decisions are required.

### Step S6

- Checked: Pass 1 edits did not add or remove any `E-*`/`V-*` items, did not change `scope_paths` or `item_dependencies`, and introduced no new questions or ambiguities. No Pass 2 re-review is required.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | R1 / R4 (Correctness / Manifest Digest Algorithm) | `.aw/records/plans/pending/20261231-oqv2scaffold-01-86zaq-fez18-stop-scaffolding-legacy-v1-oq-stubs-in-ipd-skeletons-and-ass.ipd.md` (`E-02`, `## Project conventions discovered (Step 0)`, `## Proposed changes (ordered, validatable)` item 2, `V-02`); `.aw/system/managed-sections.json`; `agent_workflows/manifest.py::hash_content` | The plan referred to generic SHA-256 hashes in `.aw/system/managed-sections.json` without specifying `agent_workflows/manifest.py::hash_content`. Empirically verified `.aw/system/managed-sections.json` stores normalized `manifest.hash_content(text)` digests, not raw `hashlib.sha256` bytes; writing raw SHA-256 breaks installer drift detection. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02`, `Project conventions`, `Proposed changes` item 2, and `V-02` to explicitly require computing and verifying normalized SHA-256 digests with `agent_workflows/manifest.py::hash_content` (not raw `hashlib.sha256`). Recommendation strength: very strong. |
| PR-002 | HIGH | UNDER-SCOPE | R2 / R4 (Testing / Template Parity Verification) | `.aw/records/plans/pending/20261231-oqv2scaffold-01-86zaq-fez18-stop-scaffolding-legacy-v1-oq-stubs-in-ipd-skeletons-and-ass.ipd.md` (`E-02`, `## Required tests / validation`, `V-02`, `V-04`); `tests/test_ipd_templates.py::TemplateParityTests`; `tests/test_ipd_log_format.py::test_schema_h2_orders_match_patched_templates` | `tests/test_ipd_templates.py` enforces exact byte-for-byte parity between `render_in_file_mirror + build_skeleton` and both assess IPD templates (plus `author`-checkpoint lint conformance), yet was omitted from `E-02`, `Required tests / validation`, `V-02`, and `V-04`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02` and `Proposed changes` item 2 to regenerate both templates from `render_in_file_mirror + build_skeleton`, and added `tests/test_ipd_templates.py` and `tests/test_ipd_log_format.py` to `Required tests / validation`, `V-02`, and `V-04`. Recommendation strength: very strong. |
| PR-003 | MEDIUM | IN-SCOPE | R2 (Executability / Post-Commit Diff & Test Update Precision) | `.aw/records/plans/pending/20261231-oqv2scaffold-01-86zaq-fez18-stop-scaffolding-legacy-v1-oq-stubs-in-ipd-skeletons-and-ass.ipd.md` (`V-02`, `## Proposed changes (ordered, validatable)` item 4); `tests/test_ipd_authoring.py` (`check_durable_carrier` assertion 3) | `V-02` demanded bare `git diff` output, which is empty after committing in a separate validation pass, and `Proposed changes` item 4 did not specify inserting a real uncarried `### OQ-01:` block in `tests/test_ipd_authoring.py` so `check.ipd-uncarried-obligation` stays exercised once the legacy placeholder stub is removed. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `V-02` to use `git show HEAD -- <paths>` (or `git diff` before committing) and clarified `Proposed changes` item 4 to insert a real uncarried `### OQ-01:` block in the durable-carrier test. Recommendation strength: strong. |
| PR-004 | LOW | IN-SCOPE | Check P (Technical Writing Requirement 12(d) — Diagram Parity) | `.aw/records/plans/pending/20261231-oqv2scaffold-01-86zaq-fez18-stop-scaffolding-legacy-v1-oq-stubs-in-ipd-skeletons-and-ass.ipd.md` (`## Goal` Mermaid `flowchart LR`) | The Mermaid diagram omitted the generator edge from `build_skeleton` to both assess templates, omitted `manifest.hash_content`, and omitted `tests/test_ipd_templates.py` and `tests/test_record_builder.py`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Connected `build_skeleton` to the assess templates, noted `manifest.hash_content`, and added `tests/test_ipd_templates.py` and `tests/test_record_builder.py` to the diagram. Recommendation strength: medium. |
