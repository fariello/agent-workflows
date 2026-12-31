---
id: 90jok-sir45
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/90jok-sir45.jsonl; use `aw show 90jok-sir45`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Install reviews tree README template in target repositories

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Ship a target-neutral reviews tree README template at `.aw/system/workflows/templates/reviews-README.md` (proposed), wire the proposed `ensure_reviews_readmes` helper and retired-hash tracking in `agent_workflows/engine.py` into `aw install`, and verify fresh installation, retired-revision upgrades, user-edit preservation, and preview/doctor parity with automated tests. This closes backlog item `48toj-sex23`, where target repositories installed in the canonical `aw` layout (`.aw/records/`) via `aw install` lacked `.aw/records/reviews/README.md` even though `agent_workflows/check_engine.py::evaluate_review_decision_escalation` directs users to the reviews tree README and `agent_workflows/selectors.py::id6_ownership` cites `.aw/records/reviews/README.md`.

### Component relationships and install flow

The changes span six files: one new template, one installer module, and four test suites.

```mermaid
erDiagram
    reviews-README-md ||--o{ collect_scaffold_members : "loaded as category reviews"
    collect_scaffold_members ||--o{ ensure_reviews_readmes : "supplies template bytes"
    RETIRED_SCAFFOLD_README_HASHES ||--o{ ensure_reviews_readmes : "classifies existing README"
    RETIRED_SCAFFOLD_README_HASHES ||--o{ test_retired_scaffold_readme_hashes : "guards retired revisions"
    collect_scaffold_members ||--o{ iter_scaffold_readme_specs : "feeds doctor parity specs"
    ensure_reviews_readmes ||--o{ test_installer : "verified on install and upgrade"
```

When `aw install` runs the proposed `ensure_reviews_readmes` helper in `agent_workflows/engine.py`, each target repository follows this branching decision flow:

```mermaid
flowchart TD
    Start["ensure_reviews_readmes"] --> Layout{"Target layout is aw?"}
    Layout -->|No: legacy| SkipLegacy["Skip: collect_scaffold_members returns empty map"]
    Layout -->|Yes: aw| Exists{"Target .aw/records/reviews/README.md exists?"}
    Exists -->|No| DryNew{"dry_run?"}
    DryNew -->|Yes| LogDryNew["Record [install, dry-run]"]
    DryNew -->|No| WriteNew["Write template bytes, queue optional git add if in-repo, record [install]"]
    Exists -->|Yes| Classify["classify_records_root_readme against expected and RETIRED_SCAFFOLD_README_HASHES['reviews']"]
    Classify -->|current| LogCur["Skip: record [already current]"]
    Classify -->|user-owned| LogPres["Skip: record [preserved]"]
    Classify -->|known-stale| DryUp{"dry_run?"}
    DryUp -->|Yes| LogDryUp["Record [overwrite, dry-run]"]
    DryUp -->|No| Backup{"backup enabled?"}
    Backup -->|Yes| DoBackup["Copy existing file to backup path"]
    Backup -->|No| WriteUp["Overwrite with template bytes, queue optional git add if in-repo, record [overwrite]"]
    DoBackup --> WriteUp
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Ship target-neutral template and wire installer delivery

- [x] E-01 Create target-neutral `.aw/system/workflows/templates/reviews-README.md` derived from `.aw/records/reviews/README.md`.
  - Depends on: none
  - Expected outcome: `.aw/system/workflows/templates/reviews-README.md` exists, preserves the reviews tree lifecycle, naming, rounds, sections, enums, front-matter, `aw meta log-review`, `aw show review-decisions`, gate-threshold, and escalation rules, includes the read-before-editing pointer and durable citation guidance (`path::Symbol`, `path#Heading`, `` `path` "text" ``, `aw check citations`), omits repository-internal Python paths (`agent_workflows/*.py`) and repository-local statistics or IDs, contains zero em or en dashes (`\u2014`, `\u2013`), and triggers zero `doctor.dangling-doc-reference` findings when installed into a fresh target repository.
  - Action receipt: commit:b9a85a983e2cfde8f5699d6d66eb2085b6aff8f0 (.aw/system/workflows/templates/reviews-README.md)
  - Execution state: performed

- [x] E-02 Wire `reviews-README.md` into `agent_workflows/engine.py` for scaffold collection, retired-hash tracking, installation, and clean-delta preview.
  - Depends on: E-01
  - Expected outcome: `agent_workflows/engine.py` registers `"reviews": frozenset()` in `RETIRED_SCAFFOLD_README_HASHES`; maps `f"{dirs['reviews']}/README.md"` in `scaffold_readme_retired_hashes` and `iter_scaffold_readme_specs` only when `"reviews" in dirs`; adds the `category == "reviews"` branch (also included when `category is None`) to `collect_scaffold_members` with defensive `OSError` omission; updates `_repair_or_skip_existing_readme` from `if not retired_hashes:` to `if retired_hashes is None:` so empty `frozenset()` retired sets still classify current vs user-owned copies; adds `ensure_reviews_readmes(plan, use_git, installed, skipped, *, records_dir_override=None)` and calls it in `_install_into_repo_impl` immediately after `ensure_prompts_readmes`; and adds `"reviews"` to the `clean`-mode preview category tuple in `_run_repo_roots`.
  - Action receipt: commit:b9a85a983e2cfde8f5699d6d66eb2085b6aff8f0 (agent_workflows/engine.py)
  - Execution state: performed

### Task group 2: Update guard and parity tests and add install/upgrade regression coverage

- [x] E-03 Register `"reviews"` in `tests/test_retired_scaffold_readme_hashes.py` and cover upgrade, preservation, and unretired-edit detection.
  - Depends on: E-02
  - Expected outcome: `tests/test_retired_scaffold_readme_hashes.py` adds `"reviews"` (`reviews-README.md` -> `.aw/records/reviews/README.md`) to `SCAFFOLD_README_SPECS`; handles initial-revision-only keys via an explicit allowlist so `"reviews"` may carry `frozenset()` only while zero prior git revisions exist; invokes `engine.ensure_reviews_readmes` in `test_in_process_ensurers_repair_previous_revision_and_preserve_custom_text_for_every_key` (verifying repair of a prior revision via patched retired hash while v1 is initial, and `[preserved]` on user-edited content); and asserts that an uncommitted or committed v1-to-v2 edit of `reviews-README.md` is flagged by `_find_unretired_template_revisions` with remediation targeting `agent_workflows/engine.py::RETIRED_SCAFFOLD_README_HASHES["reviews"]`.
  - Action receipt: commit:b9a85a983e2cfde8f5699d6d66eb2085b6aff8f0 (tests/test_retired_scaffold_readme_hashes.py)
  - Execution state: performed

- [x] E-04 Extend `tests/test_doctor_doc_parity.py` and `tests/test_records_readme_pointers.py` to cover `.aw/records/reviews/README.md`.
  - Depends on: E-02
  - Expected outcome: `tests/test_doctor_doc_parity.py::test_engine_scaffold_readme_specs_and_retired_hashes_single_source` asserts `.aw/records/reviews/README.md` maps to `engine.RETIRED_SCAFFOLD_README_HASHES["reviews"]` in `aw` layout, appears in `iter_scaffold_readme_specs` with `template_name == "reviews-README.md"`, and is absent in `legacy` layout; `tests/test_doctor_doc_parity.py::test_healthy_customized_copies_and_remediation_fallbacks_have_zero_false_positives` includes `".aw/records/reviews/README.md"` in `expected_subset`; and `tests/test_records_readme_pointers.py::test_install_into_repo_emits_read_tree_readme_pointers_and_templates` includes `".aw/records/reviews/README.md"` in `aw_templated_readmes`.
  - Action receipt: commit:b9a85a983e2cfde8f5699d6d66eb2085b6aff8f0 (tests/test_doctor_doc_parity.py, tests/test_records_readme_pointers.py)
  - Execution state: performed

- [x] E-05 Add end-to-end `aw install` regression coverage for `.aw/records/reviews/README.md` in `tests/test_installer.py`.
  - Depends on: E-02
  - Expected outcome: `tests/test_installer.py` includes a regression test verifying that (a) `aw install` creates and stages `.aw/records/reviews/README.md` matching `.aw/system/workflows/templates/reviews-README.md` in a fresh `aw`-layout target repo with zero `doctor.probe_installed_doc_references` findings, (b) re-installing on an unmodified copy reports `[already current]` without modifying it, (c) upgrading over a retired prior revision (with backup enabled) overwrites it with the current template, reports `[overwrite]`, and writes a backup under `.agent-workflows-installer-backups/`, (d) upgrading over user-edited content preserves the user's bytes verbatim and reports `[preserved]`, and (e) `aw install` in a `legacy`-layout repository creates no `.aw/records/reviews/README.md` or `.agents/reviews/README.md`. In addition, `test_coalesced_optional_git_adds_stages_non_ignored_tolerates_ignored_and_honors_monkeypatch` asserts `.aw/records/reviews/README.md` is staged and routed through `git_add_optional`.
  - Action receipt: commit:b9a85a983e2cfde8f5699d6d66eb2085b6aff8f0 (tests/test_installer.py)
  - Execution state: performed

## Project conventions discovered (Step 0)

- **Layout boundary for `reviews`**: `agent_workflows/engine.py::_record_scaffold_dirs` defines `"reviews": ".aw/records/reviews"` only for `target_layout == "aw"` and intentionally omits `"reviews"` from the `legacy` (`.agents/`) map because reviews are net-new in the `aw` layout. Every `engine.py` helper touching `dirs["reviews"]` must guard with `if "reviews" in dirs:`.
- **Single-source scaffold README specs and retired hashes**: `agent_workflows/engine.py::collect_scaffold_members`, `agent_workflows/engine.py::scaffold_readme_retired_hashes`, and `agent_workflows/engine.py::iter_scaffold_readme_specs` back `ensure_*_readmes`, `--diff` preview (`agent_workflows/engine.py::_run_repo_roots`), `agent_workflows/doctor.py::probe_installed_doc_parity`, and `agent_workflows/doc_cleanup.py::_plan_internal`.
- **Preview/apply parity**: `tests/test_installer_scaffold_preview_parity.py::test_preview_proposed_set_is_superset_of_declarative_scaffolding_parity` fails if `install_into_repo` writes any declarative scaffold file that `collect_scaffold_members` does not emit; `agent_workflows/engine.py::_run_repo_roots` enumerates `("plans", "docs", "prompts", "setup")` in `clean` mode, so `"reviews"` must be added there as well.
- **Empty retired-hash set behavior**: `agent_workflows/engine.py::_repair_or_skip_existing_readme` currently short-circuits on `if not retired_hashes:` and emits `[already current]`. Because `agent_workflows/engine.py::classify_records_root_readme` already accepts an empty `frozenset()` (returning `"current"` or `"user-owned"`), narrowing that guard to `if retired_hashes is None:` preserves behavior for unregistered paths (such as `plans/executed/README.md`) while classifying registered empty-set paths (`reviews`) accurately as `[already current]` or `[preserved]`.
- **Dangling reference and prose constraints in target repos**: `agent_workflows/doctor.py::probe_installed_doc_references` scans every `.aw/records/**/README.md` for backticked paths matching `.py`, `.md`, `.json`, `.toml`, `.yaml`, or `.yml` (per `agent_workflows/doctor.py::_is_path_candidate`) and flags missing paths as `doctor.dangling-doc-reference`. Target repositories do not contain `agent_workflows/*.py` source files, so shipped templates under `.aw/system/workflows/templates/` never backtick `agent_workflows/*.py` paths. `tests/test_records_readme_pointers.py::test_install_into_repo_emits_read_tree_readme_pointers_and_templates` requires every installed templated README to contain `"before creating or editing"` (case-insensitive), the durable citation tokens (`path::Symbol`, `path#Heading`, `` `path` "text" ``, `aw check citations`), zero em/en dashes (`\u2014`, `\u2013`), and zero `"plan-review-long"` references.
- **Packaging**: `pyproject.toml` maps `".aw/system" = "agent_workflows/_data/.aw/system"` under `[tool.hatch.build.targets.wheel.force-include]` and includes `"/.aw/system"` in sdist, so adding `.aw/system/workflows/templates/reviews-README.md` automatically ships it in both wheel and sdist builds without editing `pyproject.toml`.
- **Retired-hash guard parity**: `tests/test_retired_scaffold_readme_hashes.py::RetiredScaffoldReadmeHashesTests` enforces exact key parity between `SCAFFOLD_README_SPECS` and `agent_workflows/engine.py::RETIRED_SCAFFOLD_README_HASHES`, and currently requires every key to have at least one prior git revision and a non-empty retired hash set. Adding a brand-new template with zero prior shipped revisions requires an explicit initial-revision allowlist in the guard test while retaining automatic failure on any future unretired edit.

## Findings

| ID | Area | Evidence | Finding |
| --- | --- | --- | --- |
| F-01 | Template absence | `.aw/system/workflows/templates/` vs `.aw/records/reviews/README.md` | No `reviews-README.md` template exists under `.aw/system/workflows/templates/`, so `aw install` creates `.aw/records/reviews/.gitkeep` but never installs `.aw/records/reviews/README.md`. |
| F-02 | Missing installer wiring | `agent_workflows/engine.py::collect_scaffold_members`, `agent_workflows/engine.py::_install_into_repo_impl`, `agent_workflows/engine.py::iter_scaffold_readme_specs`, `agent_workflows/engine.py::scaffold_readme_retired_hashes`, `agent_workflows/engine.py::_run_repo_roots` | None of the scaffold collection, retired-hash, doc-parity spec, install, or clean-delta preview paths include `reviews/README.md`. |
| F-03 | Target-repo dangling references in source README | `.aw/records/reviews/README.md` vs `agent_workflows/doctor.py::_is_path_candidate` | `.aw/records/reviews/README.md` backticks five `agent_workflows/*.py` paths (`agent_workflows/ipd_lint.py`, `agent_workflows/check_engine.py`, `agent_workflows/review_findings.py`, `agent_workflows/set_records.py`, `agent_workflows/artifact_meta.py`) plus repo-local statistics (`28 of 28`) and IDs (`68sif-zek41`, `Order 13 / 45mih-hop53`). Copying it verbatim into a target repository would trigger `doctor.dangling-doc-reference` findings. |
| F-04 | Empty retired-hash set classification | `agent_workflows/engine.py::_repair_or_skip_existing_readme` | Checking `if not retired_hashes:` treats an empty `frozenset()` identically to `None`, causing user-edited files on a newly-tracked template to log `[already current]` instead of `[preserved]`. |
| F-05 | Retired-hash guard initial-revision assumption | `tests/test_retired_scaffold_readme_hashes.py::RetiredScaffoldReadmeHashesTests` | Both `test_key_and_scaffold_member_parity` and `_require_repo_history` assume every key in `RETIRED_SCAFFOLD_README_HASHES` already has prior committed revisions in git history, which is false on a template's first commit (v1). |

## Proposed changes (ordered, validatable)

1. **Create `.aw/system/workflows/templates/reviews-README.md` (E-01):**
   - Derive from `.aw/records/reviews/README.md` and keep the complete target-repository contract:
     - Heading `# .aw/records/reviews/` and opening summary.
     - Read-before-editing instruction (`**Before creating or editing a review record, read this README.**`) and durable citation guidance (`path::Symbol`, `path#Heading`, `` `path` "text" ``, `aw check citations`).
     - Naming grammar (`YYYYMMDD-<setid>-NN-<id6>-<slug>.review.md`, reviewed artifact's `id6`, optional `ref` and `review_ref`), flat layout, rounds (`## Round <n>`, `### Pass <k>`), sections (`### Proofreading`, `### Step <check>`, `### Pass <k>`, `### Findings`, `### Decisions` with `(none)` compatibility note).
     - `### Decisions` audit trail table, `aw show review-decisions` (`--irreversible`, `<id6>`), `Reversible` (`yes`/`no`/unjudged) escalation obligation, and `check.review-decision-unescalated` (warning severity, no lifecycle gate).
     - Closed enums (`Severity`: `low | medium | high | blocker`; `Decision`: `fixed | deferred | open | replan`).
     - Front matter (`subject`, `subject_type` closed to `ipd` or `spec`, optional `ref`), `aw-managed` banner, `aw meta log-review`, `aw show <subject-id6> --history`, `aw check meta`, `REV-M101`/`REV-M102`, and `check.review-dangling`.
     - Gate threshold `.aw/config/project.json` (`review_findings_gate.block_at`: `medium`, `high`, `blocker`, `off`; default `high`), escalation via `- Blocking: yes` + `- Finding: <ID>` (`check.review-finding-unescalated`, `aw ipd lint` at `review-finalize` and `pre-execution`, pending-lane plans only), and the honest scope table.
   - Make the text target-neutral and compliant with `doctor.probe_installed_doc_references`:
     - Replace backticked `agent_workflows/*.py` file paths with tool/command descriptions (such as `aw ipd lint`, `aw check`, `aw meta log-review`, and `/aw-exec-set` coordination records) so no backticked `.py` path appears in the template.
     - Replace `agent-workflows`-local examples (`68sif-zek41` -> `<id6>`, drop `Order 13 / 45mih-hop53` and the `28 of 28` repo-local count).
     - Verify zero em or en dashes (`\u2014`, `\u2013`), zero `.agents/` legacy paths, and zero `plan-review-long` strings.
2. **Update `agent_workflows/engine.py` (E-02):**
   - Add `"reviews": frozenset()` to `RETIRED_SCAFFOLD_README_HASHES` (and update the comment above `RETIRED_SCAFFOLD_README_HASHES` to include `reviews`).
   - In `scaffold_readme_retired_hashes(layout)`: build the returned dictionary and add `f"{dirs['reviews']}/README.md": RETIRED_SCAFFOLD_README_HASHES["reviews"]` when `"reviews" in dirs`.
   - In `iter_scaffold_readme_specs`: append `(f"{dirs['reviews']}/README.md", "reviews-README.md")` when `"reviews" in dirs`.
   - In `collect_scaffold_members`: add a `# Reviews README` block for `category is None or category == "reviews"` guarded by `if "reviews" in dirs:`, reading `(templates_dir / "reviews-README.md").read_bytes()` inside `try ... except OSError: pass`; add `'reviews'` to the docstring's category list.
   - In `_repair_or_skip_existing_readme`: replace `if not retired_hashes:` with `if retired_hashes is None:`.
   - Add `ensure_reviews_readmes(plan, use_git, installed, skipped, *, records_dir_override=None)` mirroring `ensure_prompts_readmes` with `category="reviews"`.
   - In `_install_into_repo_impl`: call `ensure_reviews_readmes(plan, use_git, installed, skipped, records_dir_override=records_dir)` directly after `ensure_prompts_readmes(...)`.
   - In `_run_repo_roots`: update `for cat in ("plans", "docs", "prompts", "setup"):` to `for cat in ("plans", "docs", "prompts", "reviews", "setup"):`.
3. **Update `tests/test_retired_scaffold_readme_hashes.py` (E-03):**
   - Add `("reviews", "reviews-README.md", ".aw/records/reviews/README.md", "guards the reviews README retired hash census and repair path")` to `SCAFFOLD_README_SPECS`.
   - Add `_INITIAL_REVISION_SCAFFOLD_KEYS: frozenset[str] = frozenset({"reviews"})`.
   - Update `_require_repo_history` so keys in `_INITIAL_REVISION_SCAFFOLD_KEYS` do not fail when `history.revisions_by_key[key]` is empty.
   - Update `test_key_and_scaffold_member_parity` so `RETIRED_SCAFFOLD_README_HASHES[key]` must be a `frozenset`, and an empty `frozenset()` fails unless `key in _INITIAL_REVISION_SCAFFOLD_KEYS` AND `self._load_repo_history().revisions_by_key.get(key)` is empty (while still requiring non-empty scaffold bytes). Once a future v2 commit exists, an unretired v1 fails both `test_key_and_scaffold_member_parity` and `test_all_scaffold_readme_keys_classify_prior_committed_revisions_as_known_stale`.
   - Update `test_in_process_ensurers_repair_previous_revision_and_preserve_custom_text_for_every_key` to call `engine.ensure_reviews_readmes(...)` in both the repair and preserve passes; for any key with empty `prior_revisions_by_key[key]` (specifically `"reviews"` on v1), seed a synthetic prior revision and patch `engine.RETIRED_SCAFFOLD_README_HASHES` for that key during the repair pass so `ensure_reviews_readmes`'s `[overwrite]` path is exercised in-process alongside the other ensurers.
   - Add coverage verifying `_find_unretired_template_revisions` flags an uncommitted and committed v1-to-v2 edit of `reviews-README.md` in a temporary git repository with remediation naming `agent_workflows/engine.py::RETIRED_SCAFFOLD_README_HASHES["reviews"]`.
4. **Update `tests/test_doctor_doc_parity.py` and `tests/test_records_readme_pointers.py` (E-04):**
   - Assert `.aw/records/reviews/README.md` presence in `aw` specs/retired-hash maps and absence in `legacy` maps in `tests/test_doctor_doc_parity.py::test_engine_scaffold_readme_specs_and_retired_hashes_single_source`, and add it to `expected_subset` in `tests/test_doctor_doc_parity.py::test_healthy_customized_copies_and_remediation_fallbacks_have_zero_false_positives`.
   - Add `".aw/records/reviews/README.md"` to `aw_templated_readmes` in `tests/test_records_readme_pointers.py::test_install_into_repo_emits_read_tree_readme_pointers_and_templates`.
5. **Add end-to-end installer regression tests in `tests/test_installer.py` (E-05):**
   - Add a focused test method exercising `aw install` (via `engine.install_into_repo` / CLI) for `.aw/records/reviews/README.md`: fresh creation and staging in `aw` layout, zero `doctor.probe_installed_doc_references` findings, idempotent `[already current]` on second install, `[overwrite]` plus backup creation when a prior retired hash matches, `[preserved]` byte-for-byte retention when user-edited, and no creation in `legacy` layout.
   - Add `".aw/records/reviews/README.md"` to the expected staged and monkeypatched `git_add_optional` path assertions in `tests/test_installer.py::InstallerHotPathRegressionTests.test_coalesced_optional_git_adds_stages_non_ignored_tolerates_ignored_and_honors_monkeypatch`.

## Deferred / out of scope (with reason)

- Updating `.aw/system/workflows/templates/agents-README.md` to add `See reviews/README.md.` to its `reviews/` bullet.
  - Carrier-Declined: backlog item `48toj-sex23` scopes only the reviews tree README template, `ensure_reviews_readmes` wiring, retired-hash registration, and regression tests; editing `agents-README.md` would retire its hash and mark every existing target repository's `.aw/records/README.md` as `known-stale` without being requested.
- Adding scaffold README templates for other record trees without templates (`backlog/`, `roadmaps/`, `releases/`) or extending the `legacy` `.agents/` layout with a reviews tree.
  - Carrier-Declined: outside backlog item `48toj-sex23`, and `agent_workflows/engine.py::_record_scaffold_dirs` explicitly excludes `reviews` from the `legacy` layout.

## Scope check

- Over-scope: none. Every path in `Scope-Paths` directly implements the new template, `engine.py` wiring, retired-hash/doc-parity/pointer guards, or `aw install` regression tests requested by backlog item `48toj-sex23`.
- Under-scope: none. Verified against `collect_scaffold_members` (both default and clean-delta `--diff` preview in `_run_repo_roots`), `iter_scaffold_readme_specs` (consumed by `doctor.py` and `doc_cleanup.py`), `pyproject.toml` wheel/sdist packaging (`".aw/system"` included wholesale), `tests/test_installer_scaffold_preview_parity.py`, `tests/test_retired_scaffold_readme_hashes.py`, `tests/test_doctor_doc_parity.py`, and `tests/test_records_readme_pointers.py`.

## Required tests / validation

Run the targeted test modules first, then the repository's bare routine gate and type check, pasting actual runner output:

1. Targeted tests (keep xdist parallelism active while including `slow`-marked `tests/test_installer.py`):
   `python3 -m pytest -m "" tests/test_retired_scaffold_readme_hashes.py tests/test_doctor_doc_parity.py tests/test_records_readme_pointers.py tests/test_installer_scaffold_preview_parity.py tests/test_installer.py`
2. Routine core gate:
   `python3 -m pytest`
3. Static type gate:
   `python3 -m mypy agent_workflows`
4. Citation check on changed records/templates (if applicable):
   `aw check citations`

## Spec / documentation sync

- `.aw/system/workflows/templates/reviews-README.md` is the new shipped target-repository documentation file added by E-01.
- No `.spec.md` changes are required because this plan fixes a packaging and installer delivery gap for an already-specified reviews tree.

## Open questions

No open questions.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste actual verification output confirming `.aw/system/workflows/templates/reviews-README.md` exists and passes content verification for (a) opening read-before-editing pointer and all four durable citation tokens (`path::Symbol`, `path#Heading`, `` `path` "text" ``, `aw check citations`), (b) zero occurrences of `agent_workflows/` `.py` paths, em/en dashes (`\u2014`, `\u2013`), `.agents/` legacy paths, or `plan-review-long`, and (c) zero `doctor.dangling-doc-reference` findings when installed into a fresh target repository (exercised via `tests/test_records_readme_pointers.py` and `tests/test_doctor_doc_parity.py`).
  - Observed evidence: Content verification script on `.aw/system/workflows/templates/reviews-README.md` exited 0 (`exists: True`, `read_before_editing: True`, `path::Symbol: True`, `path#Heading: True`, `path_text: True`, `aw_check_citations: True`, `zero_agent_workflows_py: True`, `zero_em_dash: True`, `zero_en_dash: True`, `zero_legacy_agents_path: True`, `zero_plan_review_long: True`, `ALL V-01 TEMPLATE CONTENT CHECKS PASSED`); `aw check citations` exited 0 (`0 unresolved citation(s) across 6 file(s) (299 checked)`); `python3 -m pytest -m "" tests/test_doctor_doc_parity.py tests/test_records_readme_pointers.py` exited 0 (`9 passed in 6.77s`, zero `doctor.dangling-doc-reference` findings on fresh target install).
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Paste actual runner output from `python3 -m pytest -m "" tests/test_installer_scaffold_preview_parity.py tests/test_retired_scaffold_readme_hashes.py tests/test_doctor_doc_parity.py` and `python3 -m mypy agent_workflows` demonstrating `ensure_reviews_readmes`, `collect_scaffold_members(..., category="reviews")`, `scaffold_readme_retired_hashes`, `iter_scaffold_readme_specs`, `_repair_or_skip_existing_readme`, `_install_into_repo_impl`, and clean-delta `--diff` preview parity work without type errors or regressions.
  - Observed evidence: `python3 -m pytest -m "" tests/test_installer_scaffold_preview_parity.py tests/test_retired_scaffold_readme_hashes.py tests/test_doctor_doc_parity.py` exited 0 (`25 passed in 7.46s`; `0 unlisted slow tests`); `python3 -m mypy agent_workflows` exited 0 (`Success: no issues found in 272 source files`).
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Paste actual runner output from `python3 -m pytest -m "" tests/test_retired_scaffold_readme_hashes.py` showing key and member parity for `"reviews"`, in-process repair and custom-text preservation via `engine.ensure_reviews_readmes`, and unretired v1-to-v2 template edit detection for `reviews-README.md`.
  - Observed evidence: `python3 -m pytest -m "" tests/test_retired_scaffold_readme_hashes.py` exited 0 (`9 passed in 5.25s`; `0 unlisted slow tests`).
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Paste actual runner output from `python3 -m pytest -m "" tests/test_doctor_doc_parity.py tests/test_records_readme_pointers.py` confirming `.aw/records/reviews/README.md` appears in `aw` doc-parity specs (absent in `legacy`), reports `current` on fresh install and `user-owned` with zero drift on healthy customized copies, and passes all pointer and citation assertions.
  - Observed evidence: `python3 -m pytest -m "" tests/test_doctor_doc_parity.py tests/test_records_readme_pointers.py` exited 0 (`9 passed in 6.77s`).
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: Paste actual runner output from `python3 -m pytest -m "" tests/test_installer.py` (confirming the new reviews README install, upgrade, preserve, and legacy-skip regression test plus coalesced optional git-add assertions pass) and the bare routine gate `python3 -m pytest`.
  - Observed evidence: `python3 -m pytest -m "" tests/test_installer.py` exited 0 (`187 passed in 11.55s`; `0 unlisted slow tests`); bare routine gate `python3 -m pytest` exited 0 (`4068 passed, 1 skipped, 7 warnings in 27.87s`; `0 unlisted slow tests`, within the 30.00s core tier budget).
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 90jok-sir45 --by-human --message ...`) are required before execution.

Execution contract (binding on the executing agent):

1. **Open questions**: All open questions are resolved (`No open questions.`).
2. **Scope fence**: Declared `Scope-Paths` are `.aw/system/workflows/templates/reviews-README.md`, `agent_workflows/engine.py`, `tests/test_retired_scaffold_readme_hashes.py`, `tests/test_doctor_doc_parity.py`, `tests/test_records_readme_pointers.py`, and `tests/test_installer.py`. Do not expand scope casually; if the work genuinely requires editing a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize (`--scope-reason` / `--scope-ack`). Stop only for a genuinely unsafe condition such as an unresolvable conflict with a concurrent edit or missing prerequisite symbols.
3. **Honesty and empirical validation (HARD MUST)**: Execute every required test command and paste the actual runner output as `Observed evidence`. Never claim un-run tests passed. Write behavioral tests only (no `inspect`, `ast`, regex, or source-text code-pinning tests).
4. **Path-scoped commits and no pushing**: Commit only this plan's changed files via `aw commit 90jok-sir45 -- <paths>`. Never run `git add -A`, bare `git add`, or `git commit -a`, and never push without an explicit human request or directive.
5. **Post-gate lifecycle transition**: Finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 90jok-sir45 --actor <agent/model> --message "<summary>" --apply` (which runs pre-transition and post-transition gates, reconciles scope, moves the plan into `.aw/records/plans/executed/`, and creates the path-scoped lifecycle commit; never hand-run `git mv` to `executed/`).
