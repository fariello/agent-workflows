# IPD: Clear post-migration AC-1, AC-1b, and AC-9 failures across cutover patches and acceptance demo

- Date: 2026-11-30
- Kind: child
- Concern: Rehearsal `5qyba0` (`run-20261130T043438Z-3007337`) ran `.aw/system/cutover/metastore-acceptance-demo.sh` (`readonly`) on the migrated clone and hit failures on AC-1 (33 surviving hits outside `artifact_meta.py` and `migrations/m0001_*.py`, plus 21 `legacy_in_artifact_meta` hits from an extra check stricter than spec `4sd62s` AC-1), AC-1b (13 false positives across fenced code blocks, statusless walkthroughs, prompt body prose, and research body prose), and AC-9 (24 `INDEX.json`/`STATUS.md` hits across stale comments/docstrings, obsolete `generated_manifest_paths` / `doctor._DANGLING_REF_ALLOWLIST`, and 3 legacy-upgrade cleanup modules missing from the demo's cleanup exclusion), tracked in backlog `hei7g6`.
- Scope: Remove live AC-1 and AC-9 violations in `.aw/system/cutover/metastore-code.cutover.patch`, `.aw/system/cutover/metastore-docs.cutover.patch`, and 3 main strings (`agent_workflows/agy_runipd.py`, `agent_workflows/oc_runipd.py`, `agent_workflows/completion.py`); update `.aw/system/cutover/metastore-acceptance-demo.sh` so AC-1 aligns with spec `4sd62s` AC-1, AC-1b is fence-aware and record-format-aware, and AC-9 excludes the 3 legitimate legacy-upgrade cleanup modules (`migrations/chain.py`, `layout_migration.py`, `placement_switch.py`); and verify AC-1, AC-9, `aw doctor`, and switched-tree tests in a disposable clone.
- Scope-Paths: .aw/records/plans/pending/20261130-metastore-344-i1gsan-clear-post-migration-ac-1-ac-1b-and-ac-9-failures-across-cut.ipd.md, agent_workflows/agy_runipd.py, agent_workflows/oc_runipd.py, agent_workflows/completion.py, .aw/system/cutover/metastore-code.cutover.patch, .aw/system/cutover/metastore-docs.cutover.patch, .aw/system/cutover/metastore-acceptance-demo.sh
- Item-Dependencies: executed:n8c11t
- Status: to-review
- Review-Depth: standard
- Short-Description: Resolve post-migration AC-1, AC-1b, and AC-9 failures in cutover code/docs patches, 3 main strings, and metastore-acceptance-demo.sh
- Work-Kind: bug
- Priority: high
- From-Spec: 4sd62s
- From-Backlog: hei7g6
- Blocks-Release: next
- Set: metastore
- Order: 344
- Highest E allocated: 05
- Author: antigravity/gemini
- Id: i1gsan

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history

- 2026-12-01 to-review (aw set): Authored review-ready metastore cutover rehearsal prerequisite plan from 5qyba0 findings
- 2026-12-01 draft (antigravity/gemini): created.

## Goal

Bring post-migration acceptance checks AC-1, AC-1b, and AC-9 in `.aw/system/cutover/metastore-acceptance-demo.sh` to clean PASS on a patched, migrated tree by eliminating real code/comment/allowlist remnants across `main` and both cutover patches and fixing the demo script's false positives and over-narrow exclusions.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: fix AC-1 and AC-9 code, docstring, and allowlist remnants

- [ ] E-01 Resolve live AC-1 code and CLI-help violations listed in F-01: (1) in `.aw/system/cutover/metastore-code.cutover.patch`, move `_META_BULLET_LINE_RE` and `_strip_legacy_metadata_for_create` out of `artifact_rename.py` into `migrations/m0001_metadata_v2.py` (or `m0001_convert.py`) and import/call it; (2) in `metastore-code.cutover.patch`, centralize the 3 duplicated `records/meta` path checks (F-01) into one helper in `artifact_meta.py` and call it from all 3 sites; and (3) on `main`, reword the `--prompt-file` `help=` string in `agy_runipd.py` and `oc_runipd.py` to remove the literal `aw-prompt` token (`"Read prompt text from a file (strips optional UTF-8 BOM and leading prompt metadata comment)."`).
  - Depends on: none
  - Expected outcome: Zero live legacy-bullet regexes or duplicated `records/meta` path checks exist outside `artifact_meta.py` and `migrations/m0001_*.py` after applying the cutover patches, and both CLI `--prompt-file` help strings are free of `aw-prompt`.
  - Execution state: pending

- [ ] E-02 Resolve AC-9 comment, docstring, runtime-helper, and allowlist hits listed in F-03 across `main`, `metastore-code.cutover.patch`, and `metastore-docs.cutover.patch`: (1) on `main`, reword the `completion.py` docstring `INDEX.json` reference to "static index manifests"; (2) in `metastore-code.cutover.patch`, reword the 14 stale `INDEX.json`/`STATUS.md` prose/comment hits (preserving `"gitignored"` in `ipd_lifecycle._pre_commit_phase_leaves_manifests_untouched`) and simplify `runner_shared.generated_manifest_paths` to return `[]`; and (3) drop backticks around retired `INDEX.json`/`INDEX.md`/`STATUS.md` names in `metastore-docs.cutover.patch` READMEs AND remove those entries from `doctor._DANGLING_REF_ALLOWLIST` in `metastore-code.cutover.patch`.
  - Depends on: E-01
  - Expected outcome: After both patches apply, zero stale `INDEX.json`/`STATUS.md` hits remain outside legacy-upgrade cleanup modules, and `aw doctor` reports zero dangling references on the patched READMEs.
  - Execution state: pending

### Task group 2: refine `metastore-acceptance-demo.sh` for AC-1, AC-1b, and AC-9

- [ ] E-03 Update `.aw/system/cutover/metastore-acceptance-demo.sh`: (1) for AC-1, update the explicit docstring/comment exclusion filter to cover `agent_workflows/ipd_schema.py` comments/docstrings, `agent_workflows/engine.py` embedded `.aw/records/README.md` template lines, and the 7 surviving docstrings in `artifact_rename.py`, `runner_shared.py`, and `ipd_authoring.py` (unless reworded in E-01), and align the AC-1 pass gate with spec `4sd62s` AC-1 (gate PASS on `outside_n == 0` while reporting `legacy_am_n` inside `artifact_meta.py` as informational rather than failing on `artifact_meta.py`'s own helpers); (2) for AC-1b, make scanning fenced-code-block-aware (` ``` ` / `~~~`) and format-aware per record tree (`plans`/`specs`/`backlog`/`releases`/`reviews` check `BULLET_RE` before first `## ` outside fences; `walkthroughs`/`roadmaps` exclude `- Status:` per spec `4sd62s` 4.1; `prompts` verify no leading `<!-- aw-prompt:` comment remains; `research` verify YAML front matter contains no legacy keys such as `created`, `set`, `order`, `topic`, `outcome`, `summary`, `consumed-by`); and (3) for AC-9, widen the explicit cleanup-code exclusion to `^agent_workflows/(migrations/(m0001_|chain\.py)|layout_migration\.py|placement_switch\.py):`.
  - Depends on: E-02
  - Expected outcome: `metastore-acceptance-demo.sh` accurately enforces spec `4sd62s` AC-1, AC-1b, and AC-9 with zero false positives and passes `bash -n`.
  - Execution state: pending

### Task group 3: switched-tree verification and core test gate

- [ ] E-04 Verify the patched tree in a disposable temporary clone/export (applying `metastore-docs.cutover.patch` + `metastore-code.cutover.patch` without modifying the worktree's tracked source files): run the AC-1 and AC-9 checks from `.aw/system/cutover/metastore-acceptance-demo.sh` confirming `outside_n == 0` (AC-1 PASS) and `0` non-cleanup hits (AC-9 PASS), run `aw doctor` check for dangling doc references on the patched READMEs, and run targeted switched-tree pytest modules covering the modified helpers (`tests/test_orchestrator_retirement.py`, `tests/test_placement_switch_execute.py`, `tests/test_readers_check_engine.py`, and rename/dep-gate tests). Remove the disposable directory afterward.
  - Depends on: E-03
  - Expected outcome: AC-1 and AC-9 pass on the patched tree, `aw doctor` finds zero dangling doc references on the patched READMEs, targeted switched-tree tests pass, and no temporary directory remains.
  - Execution state: pending

- [ ] E-05 Run `bash -n .aw/system/cutover/metastore-acceptance-demo.sh`, `python3 -m pytest tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py`, and the bare core test suite (`python3 -m pytest`).
  - Depends on: E-04
  - Expected outcome: Shell syntax check, both cutover patch guards, and the bare core test suite all exit 0.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Both `.aw/system/cutover/metastore-docs.cutover.patch` and `.aw/system/cutover/metastore-code.cutover.patch` touch `agent_workflows/` (`metastore-docs.cutover.patch` patches `cli.py`, `engine.py`, and `ipd_schema.py`). Verifying AC-1 and AC-9 requires applying BOTH patches in sequence.
- Spec `4sd62s` AC-1 states that the legacy-syntax grep *"finds matches ONLY in `artifact_meta.py` and `migrations/m0001_metadata_v2.py`."* Requiring `legacy_am_n == 0` in `metastore-acceptance-demo.sh` went beyond the spec and failed on 21 shared helper regexes/docstrings owned by `artifact_meta.py` (used by `m0001_*`, `chain.py`, `backlog.py`, `check_engine.py`, `record_history.py`, and `runner_shared.py`).
- All 13 AC-1b hits from `5qyba0` are false positives in `metastore-acceptance-demo.sh`: 1 fenced code block in backlog `7w6zsl`, 2 statusless walkthroughs whose `- Status:` prose is deliberately preserved per spec `4sd62s` 4.1, 1 prompt body line (`06nu85`), and 9 research body prose lines.
- `tests/test_orchestrator_retirement.py` asserts `"gitignored"` (not `"INDEX.json"`) in `ipd_lifecycle._pre_commit_phase_leaves_manifests_untouched`; rewording `"INDEX.json"` while keeping `"gitignored"` preserves that test.
- Removing `"INDEX.json"` from `doctor.py::_DANGLING_REF_ALLOWLIST` without dropping backticks around retired filenames in `metastore-docs.cutover.patch` would trigger `doctor.dangling-doc-reference`; both must be updated together.

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | Simulated docs+code cutover tree (`metastore-acceptance-demo.sh` AC-1) | 33 outside hits break down into 1 live regex (`artifact_rename._META_BULLET_LINE_RE`), 3 live `records/meta` path checks (`check_engine`, `ipd_dependency_statement_gate`, `runner_shared`), 2 CLI `help=` strings (`agy_runipd`, `oc_runipd`), and 27 docstrings/comments/embedded README lines (`ipd_schema`, `engine`, `artifact_rename`, `runner_shared`, `ipd_authoring`), plus 21 `legacy_in_artifact_meta` hits from an over-strict check beyond spec `4sd62s` AC-1. |
| F-02 | Simulated `m0001_convert.rewrite_record_file` across 5,320 tracked records | All 13 AC-1b hits (1 fenced code block `7w6zsl`, 2 walkthroughs, 1 prompt `06nu85`, 9 research body lines) stem from `metastore-acceptance-demo.sh` lacking fence-awareness and per-record-type format rules. |
| F-03 | Simulated docs+code cutover tree (`metastore-acceptance-demo.sh` AC-9) | 24 `INDEX.json`/`STATUS.md` hits break down into 15 stale comments/docstrings/prose (`completion.py` on `main`, plus `cli.py`, `ipd_lifecycle.py`, `lane_containment.py`, `plans_index.py`, `status_set.py` in `metastore-code.cutover.patch`), 4 obsolete runtime/allowlist lines (`runner_shared.generated_manifest_paths`, `doctor._DANGLING_REF_ALLOWLIST`), and 5 legitimate legacy-upgrade cleanup lines (`migrations/chain.py`, `layout_migration.py`, `placement_switch.py`). |

## Proposed changes (ordered, validatable)

1. E-01: Move `_META_BULLET_LINE_RE` out of `artifact_rename.py`, centralize the 3 `records/meta` path checks into `artifact_meta.py` (in `metastore-code.cutover.patch`), and reword 2 CLI `--prompt-file` help strings on `main`.
2. E-02: Clean up the 15 stale `INDEX.json`/`STATUS.md` comments/docstrings, simplify `runner_shared.generated_manifest_paths`, and coordinate `doctor._DANGLING_REF_ALLOWLIST` + `metastore-docs.cutover.patch` backtick removal.
3. E-03: Update `metastore-acceptance-demo.sh` for AC-1 (exclusions + spec-aligned `legacy_am_n`), AC-1b (fence-aware and format-aware), and AC-9 (3 cleanup modules).
4. E-04: Verify AC-1, AC-9, `aw doctor`, and switched-tree tests on a disposable patched tree and clean it up.
5. E-05: Run `bash -n`, both cutover patch guards, and bare core pytest.

```mermaid
flowchart TD
    A["hei7g6 failures (AC-1, AC-1b, AC-9)"] --> B["E-01: Move live bullet regex & centralize meta path helper in code patch + 2 CLI help strings"]
    A --> C["E-02: Clean 15 AC-9 prose hits, simplify generated_manifest_paths, sync doctor allowlist & docs patch"]
    B --> D["E-03: Update metastore-acceptance-demo.sh (AC-1 exclusions/gate, AC-1b fence+format, AC-9 cleanup)"]
    C --> D
    D --> E["E-04: Verify AC-1, AC-9, aw doctor & switched-tree tests in disposable clone"]
    E --> F["E-05: bash -n, cutover patch guards & bare core pytest"]
```

## Deferred / out of scope (with reason)

- AC-41 case 4 (`aw show --history` displaying current filenames for renamed legacy citations).
  - Carrier: i7wzcf
  - Carrier-Evidence: .aw/records/plans/executed/20261127-o97nzp-01-i7wzcf-display-current-filenames-for-renamed-legacy-citations-in-aw.ipd.md
- Formatting and lint-cleaning `.aw/system/cutover/metastore-code.cutover.patch` under `ruff v0.4.4`.
  - Carrier: 3xpxrk
- Full clone cutover rehearsal running the entire `metastore-acceptance-demo.sh` suite end to end on a migrated repository.
  - Carrier: 5qyba0

## Scope check

- Over-scope: none. Only AC-1, AC-1b, and AC-9 defects from `hei7g6` (and the coupled `aw doctor` backtick safety fix) are included.
- Under-scope: none. Addresses every one of the 33 AC-1 hits, the hidden 21 `legacy_in_artifact_meta` blocker, all 13 AC-1b false positives, and all 24 AC-9 hits.

## Required tests / validation

- Disposable patched-tree check: AC-1 (`outside_n == 0`), AC-9 (`0` non-cleanup hits), `aw doctor` dangling-ref check, and targeted switched-tree pytest modules
- `bash -n .aw/system/cutover/metastore-acceptance-demo.sh`
- `python3 -m pytest tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py`
- `python3 -m pytest` (bare core gate)

## Spec / documentation sync

- Updates `.aw/system/cutover/metastore-docs.cutover.patch` (removing backticks on retired `INDEX.json`/`INDEX.md`/`STATUS.md` filenames so post-cutover `aw doctor` stays clean). No spec `4sd62s` changes are required; AC-1 in `metastore-acceptance-demo.sh` is brought back into alignment with spec `4sd62s` AC-1.

## Open questions

None open.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste `git diff -- agent_workflows/agy_runipd.py agent_workflows/oc_runipd.py` plus the relevant `metastore-code.cutover.patch` diff excerpts showing `_META_BULLET_LINE_RE` moved out of `artifact_rename.py` and the 3 `records/meta` path checks centralized into `artifact_meta.py`.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: paste `git diff -- agent_workflows/completion.py` plus the relevant `metastore-docs.cutover.patch` and `metastore-code.cutover.patch` diff excerpts showing retired-filename backticks removed from patched READMEs, `doctor._DANGLING_REF_ALLOWLIST` cleaned, `generated_manifest_paths` returning `[]`, and the 14 comment/docstring hits reworded.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: paste `git diff -- .aw/system/cutover/metastore-acceptance-demo.sh` showing the AC-1, AC-1b, and AC-9 updates.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: paste the actual AC-1 and AC-9 check outputs (both PASS / 0 outside hits), the `aw doctor` dangling-reference check output, and the targeted switched-tree pytest summary from the disposable patched clone, plus confirmation that the disposable directory was removed.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: paste the actual output of `bash -n .aw/system/cutover/metastore-acceptance-demo.sh`, `python3 -m pytest tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py`, and the bare core gate `python3 -m pytest` (all 0 failed).
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) and after `executed:n8c11t`. Commit all changes path-scoped through `aw commit i1gsan -- <paths>`, verify `aw ipd lint --phase pre-transition`, and finalize via `aw ipd finalize`. Never push.
