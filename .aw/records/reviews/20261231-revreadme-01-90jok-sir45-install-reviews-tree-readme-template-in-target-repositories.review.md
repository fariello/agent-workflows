---
subject: 90jok-sir45
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/90jok-sir45.jsonl; use aw show 90jok-sir45; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: IPD 90jok-sir45

## Round 1

Reviewed `.aw/records/plans/pending/20261231-revreadme-01-90jok-sir45-install-reviews-tree-readme-template-in-target-repositories.ipd.md` in an isolated non-interactive review-sweep lane. The target plan was at `to-review`, committed and unchanged on entry, so the pre-review snapshot commit was skipped. Structural preflight `aw ipd lint --phase author --agent` returned `clean` (exit 0; 2 `info` advisories for `IPD-C802`), and `aw check citations` reported 0 unresolved citations across 59 checked. Four findings (`PR-001` `HIGH`, `PR-002` `MEDIUM`, `PR-003` `MEDIUM`, `PR-004` `LOW`, all `Overall:Low` Remediation Risk) were identified and fixed in place, leaving zero open questions and zero unfixed findings (verdict: `APPROVE WITH REVISIONS APPLIED`, readiness: `go-pending-approval`, review depth: `standard`).

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal` Mermaid `flowchart TD` | Described `WriteNew` and `WriteUp` as unconditionally queuing optional git add | Clarified `"queue optional git add if in-repo"` to match `_is_dest_in_repo` handling in `agent_workflows/engine.py::ensure_prompts_readmes` and clean-delta `records_dir_override` | Aligned diagram with code and normative text per Technical Writing Standard Requirement 12(d) (`PR-004`) |
| `## Proposed changes (ordered, validatable)` item 3 | Permitted empty `RETIRED_SCAFFOLD_README_HASHES[key]` whenever `key in _INITIAL_REVISION_SCAFFOLD_KEYS` without checking git history | Required `isinstance(retired, frozenset)` and allowed empty `frozenset()` only when `key in _INITIAL_REVISION_SCAFFOLD_KEYS` and `self._load_repo_history().revisions_by_key.get(key)` is empty | Aligned implementation detail with `E-03` requirement (`PR-003`) |
| `## Required tests / validation`, `V-01`..`V-05` | Used `python3 -m pytest -o addopts=""` (disabling xdist parallelism on the slow `tests/test_installer.py` module) and omitted explicit paste-output phrasing on `V-01`..`V-04`; Validation-state rule line contained two em dashes (`IPD-C802`) | Replaced `-o addopts=""` with `-m ""` to preserve `-n auto --dist=worksteal`, required pasting actual verification/runner output on `V-01`..`V-05`, and replaced the two em dashes with plain hyphens | Prevented 4x-6x serial slowdown on `tests/test_installer.py`, enforced uniform evidence pasting, and cleared `IPD-C802` advisories (`PR-002`, `PR-004`) |
| `## Approval and execution gate` item 5 | Unconditionally instructed the executing agent to run `aw ipd finalize 90jok-sir45 ...` and omitted the explicit human-approval precondition line | Added the human-approval gate sentence and conditional runner/executor ownership (`AW_EXECUTION_ROLE=worker` leaves `aw ipd finalize` to the runner; standalone sessions run `aw ipd finalize`; never hand-run `git mv` to `executed/`) | Enforced mandatory execution-contract finalize ownership rule (`PR-001`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step T

1. Yes: adds a shipped scaffold README template (`.aw/system/workflows/templates/reviews-README.md`), adds category `"reviews"` to `agent_workflows/engine.py::collect_scaffold_members` and a new `ensure_reviews_readmes` helper, extends `RETIRED_SCAFFOLD_README_HASHES`, `scaffold_readme_retired_hashes`, and `iter_scaffold_readme_specs` (consumed by `agent_workflows/doctor.py` and `agent_workflows/doc_cleanup.py`), and adjusts `_repair_or_skip_existing_readme` empty-set handling.
2. No: declared `scope_paths` contain none of the seven guarded privacy, commit, worktree-isolation, or sandbox modules.
3. No: 5 `E-*` items across 2 task groups touching 6 declared files (1 template, 1 installer module, 4 test modules).
4. Yes: `scope_paths` explicitly lists all 6 files (`.aw/system/workflows/templates/reviews-README.md`, `agent_workflows/engine.py`, `tests/test_retired_scaffold_readme_hashes.py`, `tests/test_doctor_doc_parity.py`, `tests/test_records_readme_pointers.py`, `tests/test_installer.py`).
5. Yes: an error in `_repair_or_skip_existing_readme` or retired-hash registration could overwrite user-owned READMEs during `aw install`, break legacy-layout installs (`"reviews"` is absent from legacy `_record_scaffold_dirs`), or break preview/apply parity and `doctor.dangling-doc-reference` checks in every installed target repository.

AW-TIER: standard

### Step R1

- Checked: `aw check citations` on the plan (0 unresolved across 59 checked), backlog item `48toj-sex23`, `.aw/records/reviews/README.md`, `.aw/system/workflows/templates/README.md`, `pyproject.toml`, `agent_workflows/engine.py` (`RETIRED_SCAFFOLD_README_HASHES`, `_record_scaffold_dirs`, `scaffold_readme_retired_hashes`, `iter_scaffold_readme_specs`, `classify_records_root_readme`, `collect_scaffold_members`, `_repair_or_skip_existing_readme`, `ensure_plans_readmes`, `ensure_docs_readmes`, `ensure_prompts_readmes`, `_install_into_repo_impl`, `_run_repo_roots`), `agent_workflows/doctor.py` (`_is_path_candidate`, `probe_installed_doc_references`), `agent_workflows/check_engine.py::evaluate_review_decision_escalation`, `agent_workflows/selectors.py::id6_ownership`, `tests/test_retired_scaffold_readme_hashes.py`, `tests/test_doctor_doc_parity.py`, `tests/test_records_readme_pointers.py`, `tests/test_installer_scaffold_preview_parity.py`, `tests/test_instrdiscovery_rule_inventory.py`, and `tests/test_installer.py`.
- Verified empirically with `agent_workflows/doctor.py::_is_path_candidate` that `.aw/records/reviews/README.md` contains exactly 8 path candidates: 3 valid installed target paths (`.aw/config/project.json`, `.aw/records/walkthroughs/`, `.aw/workflow-artifacts/`) and the exact 5 `agent_workflows/*.py` paths identified in `F-03` (`artifact_meta.py`, `check_engine.py`, `ipd_lint.py`, `review_findings.py`, `set_records.py`).

### Step R2

- Checked: 1:1 `E-01`..`E-05` to `V-01`..`V-05` bijection, declared `scope_paths` (6 files), `item_dependencies` (`none`), execution contract in `## Approval and execution gate`, pytest command ergonomics and xdist compliance, runtime-demonstration reachability, `Carrier-Declined` rationales in `## Deferred / out of scope (with reason)`, and absence of disguised prose preconditions (`IPD-Q502`).
- Raised and fixed `PR-001` (unconditional `aw ipd finalize` instruction in gate item 5) and `PR-002` (`-o addopts=""` disabling xdist on slow `tests/test_installer.py`).

### Step R3

- Checked: full security and privacy rubric against the proposed template, `agent_workflows/engine.py` wiring, and `_repair_or_skip_existing_readme` change.
- Confirmed that narrowing `if not retired_hashes:` to `if retired_hashes is None:` preserves no-clobber safety: `classify_records_root_readme` with an empty `frozenset()` returns only `"current"` or `"user-owned"` (never `"known-stale"`), so user-edited files are never overwritten and now accurately log `[preserved]`. Unregistered paths (such as `plans/executed/README.md` and `.agents/docs/README.md`) still pass `None` and behave unchanged. The new template strips repo-internal paths and contains no secrets or machine-local data.

### Step R4

- Checked: architectural reuse of `collect_scaffold_members`, `scaffold_readme_retired_hashes`, `iter_scaffold_readme_specs`, and `_repair_or_skip_existing_readme`; clean-delta `--diff` preview parity in `_run_repo_roots` and `tests/test_installer_scaffold_preview_parity.py`; `legacy` layout exclusion (`"reviews" in dirs`); wheel and sdist inclusion via `pyproject.toml` (`".aw/system"` force-include); `test_retired_scaffold_readme_hashes.py` initial-revision guard design; right-sizing (5 focused E-items across 2 task groups, no split warranted); and `## Spec / documentation sync` truthfulness.
- Raised and fixed `PR-003` (aligning `test_key_and_scaffold_member_parity` allowlist enforcement in `Proposed changes` item 3 with `E-03`'s zero-prior-revisions condition) and `PR-004` (diagram in-repo git-add parity, uniform `V-01`..`V-04` paste-output wording, and clearing the two `IPD-C802` em dashes).

### Step S5

- Checked: `## Open questions` (`No open questions.`), all 4 findings (`PR-001`..`PR-004`), and the askme three-way sort.
- All 4 findings had `Overall:Low` Remediation Risk and were fixed in place from authoritative repository evidence; zero unfixed findings remain and zero human decisions are required.

### Step S6

- Checked: Pass 1 edits did not add or remove any `E-*`/`V-*` items, did not change `scope_paths` or `item_dependencies`, and introduced no new questions or ambiguities. No Pass 2 re-review is required.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | R2 (Execution Contract / Finalize Ownership) | `.aw/records/plans/pending/20261231-revreadme-01-90jok-sir45-install-reviews-tree-readme-template-in-target-repositories.ipd.md` (`## Approval and execution gate` item 5) | Gate item 5 unconditionally instructed the executing agent to run `aw ipd finalize 90jok-sir45 ...` without the required conditional runner/executor ownership clause (`AW_EXECUTION_ROLE=worker` leaves `aw ipd finalize` to the runner) and without noting human approval precedes execution. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Approval and execution gate` to state the human-approval precondition and conditional runner/executor finalize ownership (`AW_EXECUTION_ROLE=worker` must not call `aw ipd finalize`; standalone sessions run `aw ipd finalize`; never hand-run `git mv` to `executed/`). Recommendation strength: very strong. |
| PR-002 | MEDIUM | IN-SCOPE | R2 / R4 (Testing Command / xdist Parallelism) | `.aw/records/plans/pending/20261231-revreadme-01-90jok-sir45-install-reviews-tree-readme-template-in-target-repositories.ipd.md` (`## Required tests / validation` item 1, `V-02`..`V-05`); `pyproject.toml` (`addopts`); `tests/test_installer.py` (`pytestmark = pytest.mark.slow`) | Validation commands used `python3 -m pytest -o addopts=""`, which strips `-n auto --dist=worksteal` and runs the 8,839-line `slow` `tests/test_installer.py` suite serially on 1 worker (4x-6x slower). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced `-o addopts=""` with `-m ""` in `## Required tests / validation` item 1 and `V-02`..`V-05`, preserving xdist parallelism while including `slow`-marked `tests/test_installer.py`. Recommendation strength: strong. |
| PR-003 | MEDIUM | IN-SCOPE | R4 (Correctness / Retired-Hash Guard Precision) | `.aw/records/plans/pending/20261231-revreadme-01-90jok-sir45-install-reviews-tree-readme-template-in-target-repositories.ipd.md` (`E-03`, `## Proposed changes (ordered, validatable)` item 3); `tests/test_retired_scaffold_readme_hashes.py::RetiredScaffoldReadmeHashesTests.test_key_and_scaffold_member_parity` | `E-03` required `"reviews"` to carry `frozenset()` only while zero prior git revisions exist, whereas `Proposed changes` item 3 only checked `key in _INITIAL_REVISION_SCAFFOLD_KEYS` without verifying `revisions_by_key.get(key)` is empty in `test_key_and_scaffold_member_parity`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Proposed changes (ordered, validatable)` item 3 so `test_key_and_scaffold_member_parity` checks `isinstance(retired, frozenset)` and allows an empty `frozenset()` only when `key in _INITIAL_REVISION_SCAFFOLD_KEYS` and `self._load_repo_history().revisions_by_key.get(key)` is empty. Recommendation strength: strong. |
| PR-004 | LOW | IN-SCOPE | Check P (Technical Writing Standard & Diagram Parity) | `.aw/records/plans/pending/20261231-revreadme-01-90jok-sir45-install-reviews-tree-readme-template-in-target-repositories.ipd.md` (`## Goal` Mermaid `flowchart TD`, `## Validation and cross-check` rule line, `V-01`..`V-04`) | The flowchart omitted the in-repo guard (`_is_dest_in_repo`) on optional git staging, the validation rule line contained two em dashes flagged as `IPD-C802`, and `V-01`..`V-04` omitted explicit `"Paste actual ... output"` wording. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Qualified optional git staging as `"if in-repo"` in the flowchart, replaced the two em dashes with plain hyphens (clearing `IPD-C802`), and made pasted output explicit across `V-01`..`V-05`. Recommendation strength: strong. |
