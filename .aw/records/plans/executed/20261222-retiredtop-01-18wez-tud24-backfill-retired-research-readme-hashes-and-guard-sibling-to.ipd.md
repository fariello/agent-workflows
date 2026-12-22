---
id: 18wez-tud24
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/18wez-tud24.jsonl; use `aw show 18wez-tud24`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Backfill RETIRED_RESEARCH_README_HASHES and guard sibling top-level retired README hashes

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Fulfill backlog `69vah-qum94` across three related changes. First, backfill the two omitted historical hashes (`5079765c0` and `1ddfb7f91`) in `agent_workflows/engine.py::RETIRED_RESEARCH_README_HASHES`. Second, move the retired pre-`26yaj-mek30` legacy records-root hash (`cec5b676...`) into `agent_workflows/engine.py::RETIRED_RECORDS_ROOT_README_HASHES` so legacy-layout upgrades repair it. Third, extend the fast core-tier guard in `tests/test_retired_scaffold_readme_hashes.py` to cover all five sibling top-level `RETIRED_*_README_HASHES` constants (`RETIRED_RECORDS_ROOT_README_HASHES`, `RETIRED_AW_RECORDS_ROOT_README_HASHES`, `RETIRED_RESEARCH_README_HASHES`, `RETIRED_SPECS_README_HASHES`, and `RETIRED_COMMS_README_HASHES`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Backfill omitted research hashes and align legacy records-root retirement

- [x] E-01 Backfill the two omitted historical hashes in `agent_workflows/engine.py::RETIRED_RESEARCH_README_HASHES` and move the superseded legacy records-root hash into `agent_workflows/engine.py::RETIRED_RECORDS_ROOT_README_HASHES`.
  1. In `agent_workflows/engine.py::RETIRED_RESEARCH_README_HASHES`, add the two normalized template hashes produced by `agent_workflows/manifest.py::hash_content` for `.aw/system/workflows/templates/agents-docs-research-README.md` in reverse-chronological comment order matching the existing entries:
     - `"f3dc0c407c8852af4e0abc6f4f936c66d82b802e762e80131d9cffa13cb8c377"` (commit `5079765c0`, `2026-12-03`: `chore(migrate): apply m0001 metadata-v2 migration`), placed directly below `"846c6f18581ea58229135c26379043c9eda92363b2d79f067f04900cef3bb078"` (pre-`26yaj-mek30`).
     - `"8fe74769b9d4e48aafc8736039111fd64619c7c9eb5ac3d6167da30288e0a0cb"` (commit `1ddfb7f91`, `2026-11-23`: `docs(kkftwj): describe the metadata cache instead of generated INDEX files in the plans and research READMEs`), placed directly below `"f3dc0c407c8852af4e0abc6f4f936c66d82b802e762e80131d9cffa13cb8c377"`.
     Update the census comment above `RETIRED_RESEARCH_README_HASHES` to record 12 prior commits and 11 distinct hashes (citing `69vah-qum94`).
  2. Move `"cec5b6766b17ee049872cb401bb05699e1199810bc8240afa27806acbfa91047"` (commit `8c73db5dc`, prior `.aw/system/workflows/templates/agents-legacy-README.md`, superseded by `26yaj-mek30` commit `c1b447bc5`) from `agent_workflows/engine.py::RETIRED_AW_RECORDS_ROOT_README_HASHES` into `agent_workflows/engine.py::RETIRED_RECORDS_ROOT_README_HASHES`, and update the census comment above `RETIRED_RECORDS_ROOT_README_HASHES` to record 3 retired hashes (citing `69vah-qum94`). Keep `"633836503a5e5ee14729db7cd073e8eed43c045781a4ac6e15e1f2598700196e"` (current `agents-legacy-README.md`) and `"604b435ea4a0d65ae477dd5a12769f83741536aa43b96f3d512b0f0f6d7f6355"` (prior `agents-README.md`, pre-`26yaj-mek30`) in `RETIRED_AW_RECORDS_ROOT_README_HASHES`.
  3. Leave all other constants and functions in `agent_workflows/engine.py` unchanged.
  - Depends on: none
  - Expected outcome: Every distinct prior committed revision of `agents-docs-research-README.md` (11 hashes), `agents-docs-specs-README.md` (4 hashes), `agents-README.md` (3 hashes under `RETIRED_RECORDS_ROOT_README_HASHES | RETIRED_AW_RECORDS_ROOT_README_HASHES`), and `agents-legacy-README.md` (1 prior hash under `RETIRED_RECORDS_ROOT_README_HASHES`, plus both current and prior hashes under `RETIRED_RECORDS_ROOT_README_HASHES | RETIRED_AW_RECORDS_ROOT_README_HASHES`) classifies as `known-stale`, while current `agents-legacy-README.md` stays absent from `RETIRED_RECORDS_ROOT_README_HASHES`.
  - Execution state: performed

- [x] E-02 Relax `tests/test_installer.py::ClassifyRecordsRootReadmeUnitTests` historical self-check from exact-set equality to subset containment so `RETIRED_RECORDS_ROOT_README_HASHES` can carry superseded legacy records-root hashes.
  1. In `tests/test_installer.py::ClassifyRecordsRootReadmeUnitTests` (`test_retired_hash_literals_match_historical_texts`), replace `self.assertEqual(INS.RETIRED_RECORDS_ROOT_README_HASHES, frozenset({v1_hash, v2_hash}), ...)` with `self.assertTrue(frozenset({v1_hash, v2_hash}).issubset(INS.RETIRED_RECORDS_ROOT_README_HASHES), "RETIRED_RECORDS_ROOT_README_HASHES in engine.py is missing computed hashes of historical v1/v2 texts")`.
  2. Leave all other unit and behavioral tests in `tests/test_installer.py` unchanged.
  - Depends on: E-01
  - Expected outcome: `ClassifyRecordsRootReadmeUnitTests` verifies that both historical v1 and v2 fixture hashes remain in `RETIRED_RECORDS_ROOT_README_HASHES` while allowing superseded `agents-legacy-README.md` hashes (`cec5b676...`) in the same constant.
  - Execution state: performed

### Task group 2: Extend the fast core-tier retired README hash guard to sibling top-level constants

- [x] E-03 Extend `tests/test_retired_scaffold_readme_hashes.py` (`pytestmark = pytest.mark.core`) to guard `RETIRED_RECORDS_ROOT_README_HASHES`, `RETIRED_AW_RECORDS_ROOT_README_HASHES`, `RETIRED_RESEARCH_README_HASHES`, `RETIRED_SPECS_README_HASHES`, and `RETIRED_COMMS_README_HASHES` within the shared batched git history pass.
  1. Keep `SCAFFOLD_README_SPECS` (all 13 `RETIRED_SCAFFOLD_README_HASHES` keys) intact, and add `TOP_LEVEL_TEMPLATE_README_SPECS` for the four template-backed sibling top-level entries, where each row carries `(key, template_name, rel_path, layout, remediation_target, why)`:
     - `("records_root_aw", "agents-README.md", ".aw/records/README.md", "aw", "agent_workflows/engine.py::RETIRED_AW_RECORDS_ROOT_README_HASHES", ...)`
     - `("records_root_legacy", "agents-legacy-README.md", ".agents/README.md", "legacy", "agent_workflows/engine.py::RETIRED_RECORDS_ROOT_README_HASHES", ...)`
     - `("research", "agents-docs-research-README.md", ".aw/records/research/README.md", "aw", "agent_workflows/engine.py::RETIRED_RESEARCH_README_HASHES", ...)`
     - `("specs", "agents-docs-specs-README.md", ".aw/records/specs/README.md", "aw", "agent_workflows/engine.py::RETIRED_SPECS_README_HASHES", ...)`
  2. Reuse the single batched git history call in `_collect_prior_template_revisions` across all 17 templates (the 13 `SCAFFOLD_README_SPECS` templates plus the 4 `TOP_LEVEL_TEMPLATE_README_SPECS` templates projected to 4-tuples `(key, template_name, rel_path, why)` to match `_collect_prior_template_revisions` and `_find_unretired_template_revisions`) by loading `aw` members once and `legacy` members once in `RetiredScaffoldReadmeHashesTests.setUpClass` via `engine.collect_scaffold_members(support.REPO_ROOT, support.SOURCE_WORKFLOWS, target_layout=...)`. Update `RetiredScaffoldReadmeHashesTests._load_repo_history` and `_require_repo_history` to validate member completeness and non-empty prior history across all 17 combined history specs (not only the 13 `SCAFFOLD_README_SPECS` rows). Add an optional `remediation_target_by_key: dict[str, str] | None = None` parameter to `_find_unretired_template_revisions` so findings for top-level constants name the exact top-level constant (instead of `RETIRED_SCAFFOLD_README_HASHES[...]`) in `finding.remediation`.
  3. Add behavioral core-tier test methods to `RetiredScaffoldReadmeHashesTests` (avoiding every `tests/tools/pinscan.py` pattern: no `inspect`, no `ast`, no `read_text` on `agent_workflows/` or `.md` path literals - use `.read_bytes()` when asserting throwaway README contents - and no `len(engine.CONST) ==`):
     - **Top-level constant parity and layout separation**: assert every one of the five sibling constants (`RETIRED_RECORDS_ROOT_README_HASHES`, `RETIRED_AW_RECORDS_ROOT_README_HASHES`, `RETIRED_RESEARCH_README_HASHES`, `RETIRED_SPECS_README_HASHES`, `RETIRED_COMMS_README_HASHES`) is non-empty; assert `collect_scaffold_members` delivers non-empty bytes for every row in `TOP_LEVEL_TEMPLATE_README_SPECS` and for comms READMEs in both `aw` (`.aw/records/comms/README.md`) and `legacy` (`.agents/comms/README.md`); assert current `agents-legacy-README.md` hash is in `RETIRED_AW_RECORDS_ROOT_README_HASHES`, is absent from `RETIRED_RECORDS_ROOT_README_HASHES`, and classifies as `known-stale` against current `agents-README.md` under `RETIRED_RECORDS_ROOT_README_HASHES | RETIRED_AW_RECORDS_ROOT_README_HASHES`.
     - **Full-history `known-stale` classification for template-backed sibling constants**: using the shared batched history result (with the same explicit git-unavailable and shallow-clone skip guards and full-clone non-empty history assertion), assert `_find_unretired_template_revisions` returns zero findings for `research` (`RETIRED_RESEARCH_README_HASHES`), `specs` (`RETIRED_SPECS_README_HASHES`), `records_root_aw` (`RETIRED_RECORDS_ROOT_README_HASHES | RETIRED_AW_RECORDS_ROOT_README_HASHES`), and `records_root_legacy` (`RETIRED_RECORDS_ROOT_README_HASHES`), and also assert every prior revision of `agents-legacy-README.md` classifies as `known-stale` against current `agents-README.md` under `RETIRED_RECORDS_ROOT_README_HASHES | RETIRED_AW_RECORDS_ROOT_README_HASHES`.
     - **In-process repair and user-preservation for template-backed sibling constants**: in throwaway `tempfile.TemporaryDirectory` roots, verify: (a) `ensure_plans_readmes` and `ensure_docs_readmes` in an `aw` root repair prior `agents-README.md` (`.aw/records/README.md`), prior `agents-docs-research-README.md` (`.aw/records/research/README.md`), and prior `agents-docs-specs-README.md` (`.aw/records/specs/README.md`) with `[overwrite]` and matching shipped bytes, and preserve custom user text with `[preserved]`; (b) in an `aw` root, planting current `agents-legacy-README.md` at `.aw/records/README.md` (simulating `--to-aw` migration) repairs to current `agents-README.md` with `[overwrite]`; and (c) in a `legacy` root (containing `.agents/workflows/` and no `.aw/`), `ensure_plans_readmes` repairs prior `agents-legacy-README.md` at `.agents/README.md` with `[overwrite]`, leaves current `agents-legacy-README.md` untouched with `[already current]`, and preserves custom user text with `[preserved]`.
     - **Behavioral guard for inline `RETIRED_COMMS_README_HASHES`**: define a pinned current-output hash sentinel for the shipped `aw` (`a1f62797ebcc2f8525cefeee400ad7a6feffb44d30e2aa0f803e769fc666f976`) and `legacy` (`a55ac629856317ae32d0f31bbc4f4be69dfa173865ab7e00743db51c710dec32`) comms README bytes returned by `collect_scaffold_members` (with a helper function tested for mutation sensitivity so future edits to `_COMMS_README_TEMPLATE` fail with an actionable message naming `RETIRED_COMMS_README_HASHES` and the superseded hash); define a local immutable historical `3fb5dd3be` comms README fixture (`73aa23045e247db4210cab5759b7a4993c4776179b7f6d71ed0a6421cb9ba235`, identical to `tests/test_installed_text_current.py::PRE_PLAN_COMMS_README_TEXT` without importing that module) and assert `classify_records_root_readme` classifies it as `known-stale` for both layouts; and verify in throwaway directories that `engine.create_setup_artifacts(root, use_git=False, dry_run=False, backup=False, installed=..., skipped=...)` repairs that retired fixture at `.aw/records/comms/README.md` (`[overwrite]` + matching shipped bytes) and preserves custom user text verbatim (`[preserved]`).
     - **Mutation sensitivity for sibling top-level remediation**: extend the throwaway git repository mutation test (or add a focused assertion in it) to confirm that an unretired edit to `agents-docs-research-README.md` emits a finding naming `agent_workflows/engine.py::RETIRED_RESEARCH_README_HASHES`, and that a simulated comms current-output change without retiring the pinned hash fails the comms sentinel helper naming `agent_workflows/engine.py::RETIRED_COMMS_README_HASHES`.
  - Depends on: E-01, E-02
  - Expected outcome: All 13 `RETIRED_SCAFFOLD_README_HASHES` keys and all 5 sibling top-level `RETIRED_*_README_HASHES` constants are guarded in the bare core tier in under 1.0 second per test with zero `pinscan` findings.
  - Execution state: performed

### Task group 3: Validate core tier, installer tests, pinscan, repository checks, and commit

- [x] E-04 Run targeted pytest, core-tier collection verification, bare `python3 -m pytest`, `tests.tools.pinscan`, `aw check --agent`, and `aw sanitize --agent`, then commit all three scope files path-scoped via `aw commit 18wez-tud24`.
  1. Run `python3 -m pytest -v --durations=0 tests/test_retired_scaffold_readme_hashes.py` and confirm every collected test passes with zero skips and every call duration is well below 2.0 seconds.
  2. Run `python3 -m pytest -m "" -v tests/test_installer.py -k "ClassifyRecordsRootReadmeUnitTests or test_install_to_aw_refreshes_shipped_legacy_readmes_and_preserves_custom_readme"` and confirm every matching installer test passes.
  3. Run `python3 -m pytest --collect-only -q` and confirm every test in `tests/test_retired_scaffold_readme_hashes.py` is collected under bare core-tier invocation.
  4. Run bare `python3 -m pytest` (without `-n0`, extra `-q`, or `-p no:randomly`) and confirm 0 failures and 0 unlisted slow tests.
  5. Run `python3 -m tests.tools.pinscan --json` and confirm zero candidate findings on `tests/test_retired_scaffold_readme_hashes.py`.
  6. Run `aw check --agent` and `aw sanitize --agent` and confirm both exit 0.
  7. Inspect `git diff --cached --name-only` and commit only `agent_workflows/engine.py`, `tests/test_installer.py`, and `tests/test_retired_scaffold_readme_hashes.py` via `aw commit 18wez-tud24 -- agent_workflows/engine.py tests/test_installer.py tests/test_retired_scaffold_readme_hashes.py`.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: Targeted tests, installer legacy/records-root tests, bare core-tier pytest, `pinscan`, `aw check --agent`, and `aw sanitize --agent` all exit 0, and all three scope files land in a path-scoped commit.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `tests/test_retired_scaffold_readme_hashes.py` carries module-level `pytestmark = pytest.mark.core` (required by `conftest.py::pytest_collection_modifyitems` so bare `python3 -m pytest` selects it) and loads git history for all scaffold templates in one batched `git rev-parse`, one batched `git log --format=COMMIT %H --raw --no-renames --no-abbrev`, and one `git cat-file --batch` call. Extending this module to include the four template-backed sibling constants inside the same batched git call keeps total history load time at about `0.13s` (measured empirically across 17 templates) and protects the 30.00-second core-tier wall-time budget enforced by `conftest.py::pytest_sessionfinish` (backlog `15gez-jaw54`).
- `agent_workflows/engine.py::ensure_plans_readmes` selects `RETIRED_RECORDS_ROOT_README_HASHES | RETIRED_AW_RECORDS_ROOT_README_HASHES` for `.aw/records/README.md` (`layout == "aw"`) and `RETIRED_RECORDS_ROOT_README_HASHES` alone for `.agents/README.md` (`layout == "legacy"`). `agent_workflows/engine.py::ensure_docs_readmes` passes `RETIRED_RESEARCH_README_HASHES` for `research/README.md` and `RETIRED_SPECS_README_HASHES` for `specs/README.md`. `agent_workflows/engine.py::create_setup_artifacts` passes `RETIRED_COMMS_README_HASHES` for `comms/README.md`.
- `agent_workflows/engine.py::_COMMS_README_TEMPLATE` is an inline Python function (parameterized by `layout`) rather than a Markdown file under `.aw/system/workflows/templates/`. Under `GUIDING_PRINCIPLES.md` P16 and `tests/tools/pinscan.py`, tests must not inspect `agent_workflows/engine.py` source via `inspect`, `ast`, or `read_text`; instead, behavioral tests must obtain current bytes from `agent_workflows/engine.py::collect_scaffold_members`.
- `tests/test_installer.py` carries module-level `pytestmark = pytest.mark.slow`, so targeted runs against `tests/test_installer.py` must pass `-m ""`. Its unit test `tests/test_installer.py::ClassifyRecordsRootReadmeUnitTests` (`test_retired_hash_literals_match_historical_texts`) currently asserts exact equality between `RETIRED_RECORDS_ROOT_README_HASHES` and the two pre-`8c73db5dc` v1/v2 fixture hashes.
- `conftest.py::pytest_terminal_summary` flags any test exceeding `2.0s` that is not listed in `tests/slow_allowlist.txt`.
- `tests/support.py` exports `REPO_ROOT`, `SOURCE_WORKFLOWS`, `clean_git_env`, and `init_repo`. Linked worktrees under `.aw/worktrees/` have a `.git` file rather than a `.git` directory, so git availability checks must use `git rev-parse --is-inside-work-tree`.

## Findings

| Id | Evidence | Finding |
| --- | --- | --- |
| F-01 | Empirical audit of `git log --raw` on `.aw/system/workflows/templates/agents-docs-research-README.md` and `.agents/workflows/templates/agents-docs-research-README.md` against `agent_workflows/engine.py::RETIRED_RESEARCH_README_HASHES` | Two historical revisions classify as `user-owned` instead of `known-stale`: commit `5079765c0` (`f3dc0c407c8852af4e0abc6f4f936c66d82b802e762e80131d9cffa13cb8c377`) and commit `1ddfb7f91` (`8fe74769b9d4e48aafc8736039111fd64619c7c9eb5ac3d6167da30288e0a0cb`). The other 9 prior distinct hashes are already present. |
| F-02 | Empirical audit of `agents-legacy-README.md` against `agent_workflows/engine.py::ensure_plans_readmes`, `RETIRED_RECORDS_ROOT_README_HASHES`, and `RETIRED_AW_RECORDS_ROOT_README_HASHES` | Commit `c1b447bc5` (`26yaj-mek30`) updated `agents-legacy-README.md` from `cec5b6766b17ee049872cb401bb05699e1199810bc8240afa27806acbfa91047` (`8c73db5dc`) to `633836503a5e5ee14729db7cd073e8eed43c045781a4ac6e15e1f2598700196e`, but left `cec5b676...` solely inside `RETIRED_AW_RECORDS_ROOT_README_HASHES`. Because `ensure_plans_readmes` uses `RETIRED_RECORDS_ROOT_README_HASHES` alone for `layout == "legacy"`, legacy-layout repositories carrying the `8c73db5dc` `.agents/README.md` classify as `user-owned` and are not repaired. `tests/test_installer.py::ClassifyRecordsRootReadmeUnitTests` pins `RETIRED_RECORDS_ROOT_README_HASHES` with exact `assertEqual` to the two older v1/v2 hashes. |
| F-03 | Empirical audit of `agents-README.md` and `agents-docs-specs-README.md` | All 3 distinct prior committed revisions of `agents-README.md` classify as `known-stale` under `RETIRED_RECORDS_ROOT_README_HASHES | RETIRED_AW_RECORDS_ROOT_README_HASHES`, and all 4 distinct prior committed revisions of `agents-docs-specs-README.md` classify as `known-stale` under `RETIRED_SPECS_README_HASHES`. |
| F-04 | Line history of `agent_workflows/engine.py::_COMMS_README_TEMPLATE` (`06b22eebd`, `9bb36273`, `3fb5dd3be`, `1039ce1e3`) and `agent_workflows/engine.py::RETIRED_COMMS_README_HASHES` | All 3 pre-`1039ce1e3` historical comms README versions are present in `RETIRED_COMMS_README_HASHES`. Because `_COMMS_README_TEMPLATE` is an inline Python function rather than a template file, template-file git history does not apply; guarding it without violating P16 requires a behavioral current-output hash sentinel via `collect_scaffold_members` paired with historical fixture classification and in-process `create_setup_artifacts` repair/preservation checks. |
| F-05 | Benchmark of `_collect_prior_template_revisions` across all 17 templates (13 scaffold + 4 sibling top-level) | Extending the existing batched `git log --raw` + `git cat-file --batch` call from 13 to 17 templates runs in `0.134s` total with zero additional subprocesses. |

## Proposed changes (ordered, validatable)

1. `E-01`: Add the two omitted historical hashes (`5079765c0` and `1ddfb7f91`) to `agent_workflows/engine.py::RETIRED_RESEARCH_README_HASHES`, update its census comment, and move `"cec5b6766b17ee049872cb401bb05699e1199810bc8240afa27806acbfa91047"` (prior `agents-legacy-README.md`) from `RETIRED_AW_RECORDS_ROOT_README_HASHES` into `RETIRED_RECORDS_ROOT_README_HASHES`.
2. `E-02`: Relax `tests/test_installer.py::ClassifyRecordsRootReadmeUnitTests` (`test_retired_hash_literals_match_historical_texts`) from exact equality to subset containment for the historical v1/v2 fixture hashes.
3. `E-03`: Extend `tests/test_retired_scaffold_readme_hashes.py` to cover all five sibling top-level constants in the shared batched git history pass, layout-separation and `--to-aw` migration checks, in-process repair and custom-text preservation checks (`ensure_plans_readmes`, `ensure_docs_readmes`, `create_setup_artifacts`), comms current-output hash sentinel checks, and mutation-sensitivity checks.
4. `E-04`: Run targeted tests, installer tests, core-tier collection check, bare `python3 -m pytest`, `tests.tools.pinscan`, `aw check --agent`, and `aw sanitize --agent`, then commit all three scope files via `aw commit 18wez-tud24`.

### Entities across retired-hash constants, README sources, and ensurers

```mermaid
erDiagram
    RETIRED_RESEARCH_README_HASHES ||--|| AGENTS_DOCS_RESEARCH_TEMPLATE : guards
    RETIRED_SPECS_README_HASHES ||--|| AGENTS_DOCS_SPECS_TEMPLATE : guards
    RETIRED_RECORDS_ROOT_README_HASHES ||--|| AGENTS_README_TEMPLATE : guards_shared_prior
    RETIRED_RECORDS_ROOT_README_HASHES ||--|| AGENTS_LEGACY_README_TEMPLATE : guards_legacy_prior
    RETIRED_AW_RECORDS_ROOT_README_HASHES ||--|| AGENTS_README_TEMPLATE : guards_aw_prior
    RETIRED_AW_RECORDS_ROOT_README_HASHES ||--|| AGENTS_LEGACY_README_TEMPLATE : guards_current_for_to_aw
    RETIRED_COMMS_README_HASHES ||--|| COMMS_README_TEMPLATE_FN : guards_inline
    AGENTS_DOCS_RESEARCH_TEMPLATE ||--|| ENSURE_DOCS_READMES : repaired_by
    AGENTS_DOCS_SPECS_TEMPLATE ||--|| ENSURE_DOCS_READMES : repaired_by
    AGENTS_README_TEMPLATE ||--|| ENSURE_PLANS_READMES : repaired_by
    AGENTS_LEGACY_README_TEMPLATE ||--|| ENSURE_PLANS_READMES : repaired_by
    COMMS_README_TEMPLATE_FN ||--|| CREATE_SETUP_ARTIFACTS : repaired_by
```

### Extended core-tier retired README guard flow

```mermaid
flowchart TD
    A["Load aw and legacy bytes via engine.collect_scaffold_members"] --> B["Verify non-empty constants and scaffold delivery for all 13 scaffold keys + 5 sibling top-level constants"]
    B --> C["Verify current agents-legacy-README.md is in RETIRED_AW_RECORDS_ROOT_README_HASHES and absent from RETIRED_RECORDS_ROOT_README_HASHES"]
    C --> D{"Git work tree available? (rev-parse)"}
    D -->|No| E["Skip git-history tests with explicit reason"]
    D -->|Yes| F["Run one batched git log --raw and git cat-file --batch over all 17 templates"]
    F --> G{"Prior distinct blobs present for every key?"}
    G -->|No and shallow clone| H["Skip with explicit shallow-clone reason"]
    G -->|No and full clone| I["Fail test to prevent vacuous pass"]
    G -->|Yes| J["Classify every prior revision with engine.classify_records_root_readme"]
    J --> K{"All prior revisions known-stale?"}
    K -->|No| L["Fail naming key, template, commit hash, missing hash, and exact target constant"]
    K -->|Yes| M["Verify in-process repair and preservation via ensure_plans_readmes (aw + legacy) and ensure_docs_readmes"]
    B --> N["Compare aw and legacy comms bytes against pinned current-output hash sentinel"]
    N --> O{"Comms hash matches sentinel?"}
    O -->|No| P["Fail naming RETIRED_COMMS_README_HASHES and superseded hash"]
    O -->|Yes| Q["Verify historical 3fb5dd3be comms fixture repairs via create_setup_artifacts and custom text is preserved"]
```

## Deferred / out of scope (with reason)

- Retiring the current `1039ce1e3` legacy comms README heading (`# .agents/comms/`, hash `a55ac629856317ae32d0f31bbc4f4be69dfa173865ab7e00743db51c710dec32`) during `--to-aw` migration: backlog `69vah-qum94` scopes this work to backfilling omitted historical hashes and extending the core-tier guard to the existing top-level constants, not changing `--to-aw` comms layout migration policy.
  - Carrier-Declined: Deliberate non-goal for `69vah-qum94`; changing `--to-aw` comms README layout-migration behavior is outside the scope of a retired-hash backfill and regression guard.
- Removing or rewriting the thorough-tier subprocess tests in `tests/test_installed_text_current.py` or `tests/test_installer.py` (beyond relaxing the exact-set self-check in `E-02`): those thorough-tier tests exercise full Command-Line Interface (CLI) subprocess installs and backups under `make test-all` and remain valuable.
  - Carrier-Declined: Deliberate non-goal; thorough-tier CLI subprocess tests complement the fast in-process core-tier guard and require no refactor.

## Scope check

- Over-scope: none. Only `agent_workflows/engine.py` (the two omitted `RETIRED_RESEARCH_README_HASHES` hashes and the `cec5b676...` legacy records-root move required for the legacy guard to pass), `tests/test_installer.py` (relaxing the exact-set assertion on `RETIRED_RECORDS_ROOT_README_HASHES`), and `tests/test_retired_scaffold_readme_hashes.py` (extending the core-tier guard) are modified.
- Under-scope: none. All five sibling top-level constants named in backlog `69vah-qum94` (`RETIRED_RECORDS_ROOT_README_HASHES`, `RETIRED_AW_RECORDS_ROOT_README_HASHES`, `RETIRED_RESEARCH_README_HASHES`, `RETIRED_SPECS_README_HASHES`, and `RETIRED_COMMS_README_HASHES`) are guarded for parity, classification, in-process repair/preservation, and mutation sensitivity in the core tier while keeping all 13 `RETIRED_SCAFFOLD_README_HASHES` checks intact.

## Required tests / validation

- Targeted retired-hash guard suite: `python3 -m pytest -v --durations=0 tests/test_retired_scaffold_readme_hashes.py` (`V-03`, `V-04`).
- Targeted installer legacy and records-root tests: `python3 -m pytest -m "" -v tests/test_installer.py -k "ClassifyRecordsRootReadmeUnitTests or test_install_to_aw_refreshes_shipped_legacy_readmes_and_preserves_custom_readme"` (`V-02`, `V-04`).
- Core-tier collection check: `python3 -m pytest --collect-only -q` (`V-04`).
- Full core-tier test suite and slow-test report: bare `python3 -m pytest` (`V-04`).
- Structure-pin scan: `python3 -m tests.tools.pinscan --json` (`V-04`).
- Repository checks: `aw check --agent` and `aw sanitize --agent` (`V-04`).

## Spec / documentation sync

- N/A: this plan backfills omitted retired README hashes, aligns `RETIRED_RECORDS_ROOT_README_HASHES` with the documented legacy-layout contract in `agent_workflows/engine.py`, and extends regression tests; it introduces no CLI, schema, configuration, or user-facing documentation change.

## Open questions

### OQ-01: Should this plan move `cec5b676...` (prior `agents-legacy-README.md`, commit `8c73db5dc`) from `RETIRED_AW_RECORDS_ROOT_README_HASHES` to `RETIRED_RECORDS_ROOT_README_HASHES` and relax `tests/test_installer.py::ClassifyRecordsRootReadmeUnitTests` from exact equality to subset containment?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Resolved from repository evidence (F-02). `agent_workflows/engine.py::ensure_plans_readmes` uses `RETIRED_RECORDS_ROOT_README_HASHES` alone for `layout == "legacy"` and `RETIRED_RECORDS_ROOT_README_HASHES | RETIRED_AW_RECORDS_ROOT_README_HASHES` for `layout == "aw"`. The comment on `RETIRED_AW_RECORDS_ROOT_README_HASHES` states that it stays separate from `RETIRED_RECORDS_ROOT_README_HASHES` so `layout == "legacy"` treats the current `agents-legacy-README.md` as current. Once `26yaj-mek30` (`c1b447bc5`) superseded `cec5b676...` with `63383650...`, `cec5b676...` ceased to be current in legacy layout; moving it to `RETIRED_RECORDS_ROOT_README_HASHES` keeps the `aw` union identical, keeps current `agents-legacy-README.md` (`63383650...`) exclusively in `RETIRED_AW_RECORDS_ROOT_README_HASHES`, fixes legacy-layout upgrades, and allows the core-tier guard for `RETIRED_RECORDS_ROOT_README_HASHES` to pass on `main`. Relaxing `test_retired_hash_literals_match_historical_texts` to subset containment preserves both v1/v2 checks without blocking future legacy template retirements.

### OQ-02: How does "where applicable" in backlog `69vah-qum94` apply to `RETIRED_COMMS_README_HASHES` given that `_COMMS_README_TEMPLATE` is an inline Python function rather than a Markdown template file?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Resolved from repository evidence (F-04). Because `agent_workflows/engine.py::_COMMS_README_TEMPLATE` is inline Python code and `GUIDING_PRINCIPLES.md` P16 (`tests/tools/pinscan.py`) prohibits source-code inspection (`inspect`, `ast`, or `read_text` on `agent_workflows/`), git template-file history cannot audit it. Guarding `RETIRED_COMMS_README_HASHES` behaviorally through `engine.collect_scaffold_members` (with a pinned current-output hash sentinel for `aw` and `legacy` layouts), historical `3fb5dd3be` fixture classification, and in-process `engine.create_setup_artifacts` repair and preservation checks prevents unretired future edits to `_COMMS_README_TEMPLATE` while obeying P16 with zero source inspection.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff agent_workflows/engine.py` showing `"f3dc0c407c8852af4e0abc6f4f936c66d82b802e762e80131d9cffa13cb8c377"` (`5079765c0`) and `"8fe74769b9d4e48aafc8736039111fd64619c7c9eb5ac3d6167da30288e0a0cb"` (`1ddfb7f91`) added to `RETIRED_RESEARCH_README_HASHES`, `"cec5b6766b17ee049872cb401bb05699e1199810bc8240afa27806acbfa91047"` (`8c73db5dc`) moved from `RETIRED_AW_RECORDS_ROOT_README_HASHES` into `RETIRED_RECORDS_ROOT_README_HASHES`, `"633836503a5e5ee14729db7cd073e8eed43c045781a4ac6e15e1f2598700196e"` retained exclusively in `RETIRED_AW_RECORDS_ROOT_README_HASHES`, updated census comments, and zero unrelated edits to `agent_workflows/engine.py`.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/engine.py b/agent_workflows/engine.py
    index 53bc25911..69790fa87 100755
    --- a/agent_workflows/engine.py
    +++ b/agent_workflows/engine.py
    @@ -4793,7 +4793,7 @@ def is_shim_customized_vs_expected(content: str, expected: str) -> bool:
         return norm_actual != norm_expected


    -# Pinned historical records-root README hashes (closed census of 5 commits, 3 distinct hashes; F-02).
    +# Pinned historical records-root README hashes (3 retired hashes; F-02, 69vah-qum94).
     # Hashed via manifest.normalize_for_hash (manifest.hash_content) under the M13 invariant.
     RETIRED_RECORDS_ROOT_README_HASHES: frozenset[str] = frozenset(
         {
    @@ -4801,6 +4801,8 @@ RETIRED_RECORDS_ROOT_README_HASHES: frozenset[str] = frozenset(
             "7bc1cdde5ef768f1d05ca8979db8cca78c42cff25815537521b08cce8a41ab7f",
             # e2a362bf: heading '# .aw/records/'
             "d31ab028bcc84f3172a3db9dfd04fd8e3dbb1148765c817d9072cf2ec3d350e5",
    +        # 8c73db5dc (pre-26yaj-mek30): prior .aw/system/workflows/templates/agents-legacy-README.md
    +        "cec5b6766b17ee049872cb401bb05699e1199810bc8240afa27806acbfa91047",
         }
     )

    @@ -4811,19 +4813,21 @@ RETIRED_AW_RECORDS_ROOT_README_HASHES: frozenset[str] = frozenset(
         {
             # .aw/system/workflows/templates/agents-legacy-README.md (current, retired in aw layout)
             "633836503a5e5ee14729db7cd073e8eed43c045781a4ac6e15e1f2598700196e",
    -        # .aw/system/workflows/templates/agents-legacy-README.md (prior, pre-26yaj-mek30)
    -        "cec5b6766b17ee049872cb401bb05699e1199810bc8240afa27806acbfa91047",
             # .aw/system/workflows/templates/agents-README.md (prior, pre-26yaj-mek30)
             "604b435ea4a0d65ae477dd5a12769f83741536aa43b96f3d512b0f0f6d7f6355",
         }
     )

    -# Pinned historical research README template hashes (closed census of 10 commits, 9 distinct hashes; 76bor-sid24 E-06, 33juw-zon88 E-07, 41zox-yub52, 26yaj-mek30).
    +# Pinned historical research README template hashes (closed census of 12 prior commits, 11 distinct hashes; 76bor-sid24 E-06, 33juw-zon88 E-07, 41zox-yub52, 26yaj-mek30, 69vah-qum94).
     # Hashed via manifest.normalize_for_hash (manifest.hash_content) under the M13 invariant.
     RETIRED_RESEARCH_README_HASHES: frozenset[str] = frozenset(
         {
             # pre-26yaj-mek30: before read-before-editing rule and aw check citations pointer
             "846c6f18581ea58229135c26379043c9eda92363b2d79f067f04900cef3bb078",
    +        # 5079765c0 (2026-12-03): chore(migrate): apply m0001 metadata-v2 migration
    +        "f3dc0c407c8852af4e0abc6f4f936c66d82b802e762e80131d9cffa13cb8c377",
    +        # 1ddfb7f91 (2026-11-23): docs(kkftwj): describe the metadata cache instead of generated INDEX files in the plans and research READMEs
    +        "8fe74769b9d4e48aafc8736039111fd64619c7c9eb5ac3d6167da30288e0a0cb",
             # 416f4e2d (2026-10-13): companion directories; still described generated INDEX files (41zox-yub52)
             "76a49e6008ac0c4e93facbb9c0b63cc25a825195073f5f6cb0555e11598479e3",
             # 1039ce1e (2026-10-12): removed retired paths, statuses and naming rules; pre-rescomp
    ```
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: paste (a) `git diff tests/test_installer.py` showing `ClassifyRecordsRootReadmeUnitTests` (`test_retired_hash_literals_match_historical_texts`) updated from exact equality (`assertEqual`) to subset containment (`issubset`) for `{v1_hash, v2_hash}` in `RETIRED_RECORDS_ROOT_README_HASHES` with no unrelated edits, and (b) output of `python3 -m pytest -m "" -v tests/test_installer.py -k "ClassifyRecordsRootReadmeUnitTests or test_install_to_aw_refreshes_shipped_legacy_readmes_and_preserves_custom_readme"` confirming every selected test passes.
  - Observed evidence:
    (a) `git diff tests/test_installer.py`:
    ```diff
    diff --git a/tests/test_installer.py b/tests/test_installer.py
    index 2fa4d493f..c8c5c0206 100644
    --- a/tests/test_installer.py
    +++ b/tests/test_installer.py
    @@ -5883,13 +5883,14 @@ class ClassifyRecordsRootReadmeUnitTests(unittest.TestCase):
             ).read_text(encoding="utf-8")

         def test_retired_hash_literals_match_historical_texts(self):
    -        """Self-check: pinned hash literals in engine.py match normalized fixture texts."""
    +        """Self-check: pinned hash literals in engine.py include normalized fixture texts."""
             v1_hash = INS.manifest_mod.hash_content(_RETIRED_V1_TEXT)
             v2_hash = INS.manifest_mod.hash_content(_RETIRED_V2_TEXT)
    -        self.assertEqual(
    -            INS.RETIRED_RECORDS_ROOT_README_HASHES,
    -            frozenset({v1_hash, v2_hash}),
    -            "RETIRED_RECORDS_ROOT_README_HASHES in engine.py does not match computed hashes of historical texts",
    +        self.assertTrue(
    +            frozenset({v1_hash, v2_hash}).issubset(
    +                INS.RETIRED_RECORDS_ROOT_README_HASHES
    +            ),
    +            "RETIRED_RECORDS_ROOT_README_HASHES in engine.py is missing computed hashes of historical v1/v2 texts",
             )

         def test_current_template_classifies_current(self):
    ```
    (b) `python3 -m pytest -m "" -v tests/test_installer.py -k "ClassifyRecordsRootReadmeUnitTests or test_install_to_aw_refreshes_shipped_legacy_readmes_and_preserves_custom_readme"` (exit 0):
    ```text
    6 workers [18 items]
    ..................                                                       [100%]
    NOTE: 144 tests were deselected by -m/-k and did not run (no marker filter was active; deselected by -k/--deselect)
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 18 passed in 4.03s ==============================
    ```
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: paste (a) verbose pytest output from `python3 -m pytest -v --durations=0 tests/test_retired_scaffold_readme_hashes.py` confirming every collected test passes with zero skips and every call duration is well below 2.0 seconds, covering all 13 `RETIRED_SCAFFOLD_README_HASHES` keys plus all 5 sibling top-level constants (`RETIRED_RECORDS_ROOT_README_HASHES`, `RETIRED_AW_RECORDS_ROOT_README_HASHES`, `RETIRED_RESEARCH_README_HASHES`, `RETIRED_SPECS_README_HASHES`, `RETIRED_COMMS_README_HASHES`), layout separation (`agents-legacy-README.md` current hash in `RETIRED_AW_RECORDS_ROOT_README_HASHES` and absent from `RETIRED_RECORDS_ROOT_README_HASHES`), in-process `ensure_plans_readmes` (`aw` and `legacy`), `ensure_docs_readmes`, and `create_setup_artifacts` repair plus custom-text preservation, comms current-output hash sentinel, and mutation sensitivity for both template-backed and comms top-level constants, and (b) `git diff --stat -- tests/test_retired_scaffold_readme_hashes.py`.
  - Observed evidence:
    (a) `python3 -m pytest -v --durations=0 tests/test_retired_scaffold_readme_hashes.py` (exit 0):
    ```text
    6 workers [9 items]
    .........                                                                [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== slowest durations ===============================
    0.15s call     tests/test_retired_scaffold_readme_hashes.py::RetiredScaffoldReadmeHashesTests::test_in_process_ensurers_repair_and_preserve_sibling_top_level_readmes
    0.13s call     tests/test_retired_scaffold_readme_hashes.py::RetiredScaffoldReadmeHashesTests::test_sibling_top_level_templates_classify_prior_committed_revisions_as_known_stale
    0.13s call     tests/test_retired_scaffold_readme_hashes.py::RetiredScaffoldReadmeHashesTests::test_all_scaffold_readme_keys_classify_prior_committed_revisions_as_known_stale
    0.05s call     tests/test_retired_scaffold_readme_hashes.py::RetiredScaffoldReadmeHashesTests::test_guard_detects_missing_retired_hash_on_uncommitted_and_committed_template_edits
    0.04s call     tests/test_retired_scaffold_readme_hashes.py::RetiredScaffoldReadmeHashesTests::test_comms_readme_current_sentinel_historical_classification_and_repair
    0.04s call     tests/test_retired_scaffold_readme_hashes.py::RetiredScaffoldReadmeHashesTests::test_guard_reports_top_level_constant_remediation_on_template_and_comms_mutations
    0.02s call     tests/test_retired_scaffold_readme_hashes.py::RetiredScaffoldReadmeHashesTests::test_in_process_ensurers_repair_previous_revision_and_preserve_custom_text_for_every_key
    0.01s setup    tests/test_retired_scaffold_readme_hashes.py::RetiredScaffoldReadmeHashesTests::test_all_scaffold_readme_keys_classify_prior_committed_revisions_as_known_stale
    0.01s setup    tests/test_retired_scaffold_readme_hashes.py::RetiredScaffoldReadmeHashesTests::test_key_and_scaffold_member_parity
    0.01s setup    tests/test_retired_scaffold_readme_hashes.py::RetiredScaffoldReadmeHashesTests::test_in_process_ensurers_repair_and_preserve_sibling_top_level_readmes
    0.01s setup    tests/test_retired_scaffold_readme_hashes.py::RetiredScaffoldReadmeHashesTests::test_sibling_top_level_templates_classify_prior_committed_revisions_as_known_stale
    0.01s setup    tests/test_retired_scaffold_readme_hashes.py::RetiredScaffoldReadmeHashesTests::test_guard_detects_missing_retired_hash_on_uncommitted_and_committed_template_edits
    0.01s setup    tests/test_retired_scaffold_readme_hashes.py::RetiredScaffoldReadmeHashesTests::test_sibling_top_level_constant_parity_and_layout_separation

    (14 durations < 0.005s hidden.  Use -vv to show these durations.)
    ============================== 9 passed in 2.49s ===============================
    ```
    (b) `git show --stat e709c9327300bde4b7ae24d5405249dfb5bd0ac4 -- tests/test_retired_scaffold_readme_hashes.py` (pre-format diff stat was `1 file changed, 681 insertions(+), 21 deletions(-)`; post-pre-commit formatting in commit `e709c9327`):
    ```text
     tests/test_retired_scaffold_readme_hashes.py | 723 ++++++++++++++++++++++++++-
     1 file changed, 702 insertions(+), 21 deletions(-)
    ```
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: paste (a) matching lines from `python3 -m pytest --collect-only -q` confirming every test in `tests/test_retired_scaffold_readme_hashes.py` is selected by bare core-tier invocation, (b) summary line and slow-tests report section from bare `python3 -m pytest` confirming 0 failures and 0 unlisted slow tests, (c) output of `python3 -m tests.tools.pinscan --json` filtered to `tests/test_retired_scaffold_readme_hashes.py` showing `0` candidates, (d) exit-0 output of `aw check --agent` and `aw sanitize --agent`, and (e) `git diff --cached --name-only` recorded immediately before `aw commit 18wez-tud24` plus the commit hash confirming only `agent_workflows/engine.py`, `tests/test_installer.py`, and `tests/test_retired_scaffold_readme_hashes.py` were committed.
  - Observed evidence:
    (a) `python3 -m pytest --collect-only -q | grep test_retired_scaffold_readme_hashes.py`:
    ```text
    tests/test_retired_scaffold_readme_hashes.py: 9
    ```
    (b) Bare `python3 -m pytest` (exit 0; an initial run under concurrent host load 3.38 finished in 30.42s with 0 test failures; immediate re-run completed under the 30.00s budget):
    ```text
    NOTE: 11959 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3980 passed, 1 skipped, 7 warnings in 29.55s
    ```
    (c) `python3 -m tests.tools.pinscan --json` filtered to `tests/test_retired_scaffold_readme_hashes.py`:
    ```json
    {
      "file": "tests/test_retired_scaffold_readme_hashes.py",
      "count": 0,
      "candidates": []
    }
    ```
    (d) `aw check --agent` (exit 0) and `aw sanitize --agent` (exit 0):
    ```json
    {"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"conforms","exit":0,"verified":true,"complete":true,"target":"all","findings":49,"findings_by_severity":{"error":0,"warning":0,"info":49},"evidence":["inventory","rules"],"next":"aw ipd board"}
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12612,"findings":0,"evidence":["leak-scan"],"next":null}
    ```
    (e) `git diff --cached --name-only` immediately before `aw commit 18wez-tud24` returned empty output (clean index), and `aw commit 18wez-tud24` produced commit `e709c9327300bde4b7ae24d5405249dfb5bd0ac4` with:
    ```text
    e709c9327300bde4b7ae24d5405249dfb5bd0ac4 (HEAD -> aw/lane/18wez-tud24) fix(retiredtop): backfill retired research README hashes and guard sibling top-level constants (18wez-tud24)
    agent_workflows/engine.py
    tests/test_installer.py
    tests/test_retired_scaffold_readme_hashes.py
    ```
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:
- Declared scope fence (inspect with `aw show 18wez-tud24`): `agent_workflows/engine.py`, `tests/test_installer.py`, and `tests/test_retired_scaffold_readme_hashes.py`, plus this plan. Do not expand scope casually; if execution genuinely requires an edit outside the fence, make the edit and justify it with `--scope-reason` (and acknowledge any declared-but-unmodified path with `--scope-ack`) during two-way scope reconciliation at finalize.
- Open questions: none blocking (`OQ-01` and `OQ-02` are resolved from repository evidence).
- Honesty rule: paste actual command output for every `V-*` item. Never claim that an unrun check passed. If any required test or check fails or cannot run, paste the observed output and mark that `V-*` item `failed` or `blocked`.
- Commit and push rule: inspect `git diff --cached --name-only` before committing and commit only this plan's changed files through `aw commit 18wez-tud24 -- <paths>`. Never push without explicit human instruction.
- Lifecycle transition: when running as an isolated runner worker (`AW_EXECUTION_ROLE=worker`), complete `E-01` through `E-04`, record all `V-01` through `V-04` evidence, commit, and leave finalization to the runner. When running standalone, after `aw ipd lint --phase pre-transition` reports conforming and every `V-*` reads `pass`, run `aw ipd finalize 18wez-tud24 --actor <agent/model> --message "<summary>" --apply`; never hand-run `git mv` to `executed/`.
