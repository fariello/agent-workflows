# IPD: Clear post-migration AC-1, AC-1b, and AC-9 failures across cutover patches and acceptance demo

- Date: 2026-11-30
- Kind: child
- Concern: Rehearsal plan `5qyba0` (`run-20261130T043438Z-3007337`) ran `.aw/system/cutover/metastore-acceptance-demo.sh` (`readonly` section) on a migrated clone and hit failures on three acceptance criteria of specification `4sd62s` (Artifact Metadata Store), tracked in backlog item `hei7g6`: (1) AC-1 (metadata-ownership grep) had 33 surviving hits outside `agent_workflows/artifact_meta.py` and `agent_workflows/migrations/m0001_*.py`, plus 21 `legacy_in_artifact_meta` hits from an extra demo check stricter than spec `4sd62s` AC-1; (2) AC-1b (no legacy bullet blocks on migrated records) had 13 false positives across a fenced code block, two status-less walkthroughs, one prompt body line, and nine research body prose lines; and (3) AC-9 (no retired `INDEX.json`/`STATUS.md` references outside migration cleanup) had 24 hits across stale comments/docstrings, `agent_workflows/runner_shared.py::generated_manifest_paths`, `agent_workflows/doctor.py::_DANGLING_REF_ALLOWLIST`, and three legitimate legacy-upgrade cleanup modules omitted from the demo's exclusion filter.
- Scope: Remove live spec `4sd62s` AC-1 and AC-9 violations across three `main` strings (`agent_workflows/agy_runipd.py`, `agent_workflows/oc_runipd.py`, `agent_workflows/completion.py`), `.aw/system/cutover/metastore-docs.cutover.patch`, and `.aw/system/cutover/metastore-code.cutover.patch` (regenerating both stacked patches cleanly in a `HEAD`-based scratch worktree); update `.aw/system/cutover/metastore-acceptance-demo.sh` so AC-1 aligns with spec `4sd62s` AC-1, AC-1b is fence-aware and record-format-aware, and AC-9 excludes all three legacy-upgrade cleanup modules (`agent_workflows/migrations/chain.py`, `agent_workflows/layout_migration.py`, `agent_workflows/placement_switch.py`); and verify AC-1, AC-1b, AC-9, `aw doctor`, and switched-tree tests in the scratch tree.
- Scope-Paths: .aw/records/plans/pending/20261130-metastore-344-i1gsan-clear-post-migration-ac-1-ac-1b-and-ac-9-failures-across-cut.ipd.md, agent_workflows/agy_runipd.py, agent_workflows/oc_runipd.py, agent_workflows/completion.py, .aw/system/cutover/metastore-code.cutover.patch, .aw/system/cutover/metastore-docs.cutover.patch, .aw/system/cutover/metastore-acceptance-demo.sh
- Item-Dependencies: executed:n8c11t
- Status: approved
- Review-Depth: standard
- Readiness: go-pending-approval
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
- Approval: 2026-12-01, recorded via aw ipd set: status set to approved

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history

- 2026-12-01 approved (aw set): status set to approved
- 2026-12-01 reviewed (aw set): /plan-review: APPROVE WITH REVISIONS APPLIED; PR-001, PR-002, PR-003, PR-004, PR-005, PR-006
- 2026-12-01 /plan-review (antigravity/gemini): APPROVE WITH REVISIONS APPLIED; PR-001, PR-002, PR-003, PR-004, PR-005, PR-006
- 2026-12-01 to-review (aw set): Authored review-ready metastore cutover rehearsal prerequisite plan from 5qyba0 findings
- 2026-12-01 draft (antigravity/gemini): created.

## Goal

Bring post-migration acceptance checks AC-1, AC-1b, and AC-9 (spec `4sd62s`) in `.aw/system/cutover/metastore-acceptance-demo.sh` to clean PASS on a patched, migrated tree by removing real code, docstring, comment, and allowlist remnants across `main` and both stacked cutover patches, and by fixing the demo script's false positives and over-narrow exclusions.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: fix AC-1 and AC-9 code, docstring, and allowlist remnants

- [ ] E-01 Resolve live spec `4sd62s` AC-1 code and CLI-help violations listed in F-01 using a `HEAD`-based scratch worktree (`.aw/state/i1gsan/scratch`, following the `2k5t16` scratch procedure so patched-only modules are never edited in the executing checkout and the `main` edits do not leak into either patch):
  1. On `main` (executing checkout), reword the `--prompt-file` `help=` string in `agent_workflows/agy_runipd.py` and `agent_workflows/oc_runipd.py` to remove the literal `aw-prompt` token (`"Read prompt text from a file (strips optional UTF-8 BOM and leading prompt metadata comment)."`). Neither cutover patch touches these two files.
  2. Create `.aw/state/i1gsan/scratch` via `git worktree add --detach .aw/state/i1gsan/scratch HEAD`. Inside the scratch worktree, apply `.aw/system/cutover/metastore-docs.cutover.patch` with `git apply --index`, edit the four doctor-scanned documentation/template files for E-02 part (3) in Stage 1 before computing `DOCS_BASE`, or defer Stage 1 until E-02 begins so `DOCS_BASE` reflects the updated docs patch before code-patch regeneration (see E-02).
  3. Inside the scratch worktree (with both cutover patches applied on top of `HEAD`), fix the four live AC-1 code sites:
     (a) Move `_META_BULLET_LINE_RE`, `_HEADING_H2_PLUS_RE`, and `_strip_legacy_metadata_for_create` out of `agent_workflows/artifact_rename.py` into `agent_workflows/artifact_meta.py` (as `strip_legacy_metadata_for_create`, alongside `_LEADING_PROMPT_COMMENT_LINE_RE` and `_strip_leading_yaml_mirror` which it already uses) and call `_meta.strip_legacy_metadata_for_create(...)` from `agent_workflows/artifact_rename.py`. Do not move it into `agent_workflows/migrations/m0001_*.py` (that would couple runtime `artifact_rename` to one-shot migrations, reach into private `artifact_meta` symbols, and add unnecessary hunks to `m0001_*` ahead of Order 345 plan `3xpxrk`).
     (b) Add a shared helper in `agent_workflows/artifact_meta.py` (for example `meta_log_id6_from_path(rel_path: str, *, extra_meta_dirs: Sequence[str] = ()) -> Optional[str]` plus `is_meta_log_path(rel_path: str, *, extra_meta_dirs: Sequence[str] = ()) -> bool`) that recognizes default `.aw/records/meta` and `.agents/meta` plus any caller-supplied `extra_meta_dirs` and rejects nested subpaths, and call it from all three duplicated sites: `agent_workflows/check_engine.py::_is_meta_log_path`, `agent_workflows/hooks/ipd_dependency_statement_gate.py` (preserving its custom `project_records_dir(repo_root)` `<rec_rel>/meta` support), and `agent_workflows/runner_shared.py::_companion_meta_log_id6`.
  - Depends on: none
  - Expected outcome: After applying both cutover patches on top of the updated `main`, zero live legacy-bullet regexes or duplicated `records/meta` path checks exist outside `agent_workflows/artifact_meta.py` and `agent_workflows/migrations/m0001_*.py`, both CLI `--prompt-file` help strings are free of `aw-prompt`, and no patched-only module is modified in the executing checkout.
  - Execution state: pending

- [ ] E-02 Resolve spec `4sd62s` AC-9 comment, docstring, runtime-helper, and allowlist hits listed in F-03 across `main`, `.aw/system/cutover/metastore-docs.cutover.patch`, and `.aw/system/cutover/metastore-code.cutover.patch`, and regenerate both stacked patches cleanly in two stages from `.aw/state/i1gsan/scratch`:
  1. On `main` (executing checkout), reword the `INDEX.json` reference in `agent_workflows/completion.py` docstring to "static index manifests" (neither cutover patch touches `agent_workflows/completion.py`).
  2. Stage 1 (docs patch regeneration): on `HEAD` + `.aw/system/cutover/metastore-docs.cutover.patch`, drop backticks around retired `INDEX.json`, `INDEX.md`, `STATUS.md`, and `records/plans/INDEX.json` tokens in all four doctor-scanned docs and templates: `.aw/records/plans/README.md`, `.aw/records/prompts/README.md`, `.aw/records/research/README.md` (newly added to the docs patch; permitted by `tests/test_metastore_cutover_patch.py::RECORDS_README_RE`), and `.aw/system/workflows/templates/agents-docs-research-README.md` (installed into fresh targets and gated by `tests/test_fresh_target_install_regression.py::test_install_doctor_zero_dangling_references`). Stage all changes and write `.aw/system/cutover/metastore-docs.cutover.patch` via `git diff --cached --binary HEAD`, then record `DOCS_BASE=$(git write-tree)`.
  3. Stage 2 (code patch regeneration): on top of `DOCS_BASE` with `.aw/system/cutover/metastore-code.cutover.patch` and the E-01 scratch edits applied, (a) reword the 14 stale `INDEX.json`/`STATUS.md` comment, docstring, and message hits (`agent_workflows/cli.py`, `agent_workflows/ipd_lifecycle.py` [10 hits, preserving `"gitignored"` in `agent_workflows/ipd_lifecycle.py::_pre_commit_phase_leaves_manifests_untouched`], `agent_workflows/lane_containment.py`, `agent_workflows/plans_index.py`, and `agent_workflows/status_set.py`); (b) simplify `agent_workflows/runner_shared.py::generated_manifest_paths` to return `[]` while keeping its function signature and docstring free of `INDEX.json`/`INDEX.md` (preserving `agy_runipd` and `oc_runipd` re-exports); and (c) remove `"INDEX.json"`, `"INDEX.md"`, and `"records/plans/INDEX.json"` from `agent_workflows/doctor.py::_DANGLING_REF_ALLOWLIST`. Stage all changes and write `.aw/system/cutover/metastore-code.cutover.patch` via `git diff --cached --binary "$DOCS_BASE"`. Confirm neither regenerated patch touches `agent_workflows/agy_runipd.py`, `agent_workflows/oc_runipd.py`, or `agent_workflows/completion.py`.
  - Depends on: E-01
  - Expected outcome: Both stacked patches regenerate cleanly (`metastore-docs.cutover.patch` against `HEAD`, `metastore-code.cutover.patch` against `DOCS_BASE`); zero stale `INDEX.json`/`STATUS.md` hits remain outside legacy-upgrade cleanup modules; no `main`-only edit leaked into either patch; and `aw doctor` reports zero `doctor.dangling-doc-reference` findings across the repo and fresh template installs.
  - Execution state: pending

### Task group 2: refine `metastore-acceptance-demo.sh` for AC-1, AC-1b, and AC-9

- [ ] E-03 Update `.aw/system/cutover/metastore-acceptance-demo.sh` to enforce spec `4sd62s` AC-1, AC-1b, and AC-9 accurately with zero false positives:
  1. For spec `4sd62s` AC-1: add explicit, narrow comment/docstring/template exclusion patterns (listed transparently in the AC-1 exclusion header, never silencing live code) covering `agent_workflows/ipd_schema.py` comments and docstrings (`ipd_schema` is currently omitted from the line-187 module list, plus four docstring continuation lines), `agent_workflows/engine.py` `_AGENT_QUICKSTART_TEMPLATE` (`.aw/AGENT_QUICKSTART.md`) and `_QUICKSTART_TEMPLATE` (`.aw/QUICKSTART.md`) template lines, and the 7 surviving docstring continuation lines in `agent_workflows/artifact_rename.py` (3), `agent_workflows/runner_shared.py` (3), and `agent_workflows/ipd_authoring.py` (1) (unless reworded in E-01). Align the AC-1 PASS gate with spec `4sd62s` AC-1: gate PASS on `outside_n == 0` while printing `legacy_am_n` inside `agent_workflows/artifact_meta.py` as informational rather than failing on `artifact_meta.py`'s own helpers.
  2. For spec `4sd62s` AC-1b: skip `*-template.md` filenames consistently alongside `README.md`, `comms`, `prompt-library`, and `*.data`; make scanning fenced-code-block-aware (` ``` ` and `~~~`); and apply per-record-tree format checks:
     - `plans`, `specs`, `backlog`, `releases`, and `reviews`: check `BULLET_RE` before the first unfenced `## ` heading outside fenced code blocks.
     - `walkthroughs` and `roadmaps`: check `BULLET_RE` excluding `- Status:` before the first unfenced `## ` heading outside fenced code blocks (per spec `4sd62s` Section 4.1, status-less walkthroughs preserve free-prose `- Status:` lines in body).
     - `prompts`: verify no leading `<!-- aw-prompt:` comment (and no leading `---` YAML front matter) remains on the file.
     - `research`: verify YAML front-matter keys are a subset of `{"id", "status"}` (rejecting any legacy key such as `created`, `set`, `order`, `topic`, `model`, `kind`, `outcome`, `summary`, `consumed-by`, or `priority`).
  3. For spec `4sd62s` AC-9: widen the explicit legacy-upgrade cleanup exclusion to `^agent_workflows/(migrations/(m0001_|chain\.py)|layout_migration\.py|placement_switch\.py):` and update the echo label accordingly.
  - Depends on: E-02
  - Expected outcome: `.aw/system/cutover/metastore-acceptance-demo.sh` accurately enforces spec `4sd62s` AC-1, AC-1b, and AC-9 with zero false positives, catches unmigrated synthetic fixtures, and passes `bash -n`.
  - Execution state: pending

### Task group 3: switched-tree verification and core test gate

- [ ] E-04 Verify the combined patched tree in `.aw/state/i1gsan/scratch` (after Stage 2 has regenerated both patches, overlay the three modified `main` files `agent_workflows/agy_runipd.py`, `agent_workflows/oc_runipd.py`, and `agent_workflows/completion.py` plus the updated `.aw/system/cutover/metastore-acceptance-demo.sh` into `.aw/state/i1gsan/scratch` without touching any patched-only file in the executing checkout):
  1. Run the spec `4sd62s` AC-1 and AC-9 checks from `.aw/system/cutover/metastore-acceptance-demo.sh` against `.aw/state/i1gsan/scratch`, confirming `outside_n == 0` (AC-1 PASS) and `0` non-cleanup hits (AC-9 PASS).
  2. Verify the rewritten spec `4sd62s` AC-1b check logic against (a) simulated `m0001_convert.rewrite_record_file` outputs for the 13 historical false-positive records (`7w6zsl`, `06nu85`, the 2 walkthroughs, and the 9 research records; confirming 0 hits) and (b) synthetic unmigrated plan, prompt (`<!-- aw-prompt:`), and research (legacy YAML key) fixtures (confirming non-zero exit, not vacuous).
  3. Run `aw doctor` dangling-reference check (`agent_workflows/doctor.py::probe_installed_doc_references`) on `.aw/state/i1gsan/scratch`, confirming zero `doctor.dangling-doc-reference` findings.
  4. Run targeted switched-tree pytest modules inside `.aw/state/i1gsan/scratch` with `python3 -m pytest -o addopts="" -m ""` covering the modified helpers and doctor/template checks: `tests/test_orchestrator_retirement.py`, `tests/test_placement_switch_execute.py`, `tests/test_readers_check_engine.py`, `tests/test_cutover_log_selectors_and_rename.py`, `tests/test_cutover_log_check_engine_and_dep_hook.py`, `tests/test_fresh_target_install_regression.py`, `tests/test_installed_text_current.py`, and `tests/test_cutover_log_defects_four.py`.
  5. Remove `.aw/state/i1gsan/scratch` via `git worktree remove --force .aw/state/i1gsan/scratch` and confirm via `git worktree list` and `git status --short` that no scratch directory remains and only `- Scope-Paths:` files are modified in the executing checkout.
  - Depends on: E-03
  - Expected outcome: Spec `4sd62s` AC-1 and AC-9 pass, AC-1b passes on rewritten records and rejects unmigrated fixtures, `aw doctor` reports zero dangling doc references, all targeted switched-tree pytest modules exit 0, and `.aw/state/i1gsan/scratch` is removed cleanly.
  - Execution state: pending

- [ ] E-05 Run `bash -n .aw/system/cutover/metastore-acceptance-demo.sh`, `python3 -m pytest tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py`, and the bare core test suite (`python3 -m pytest`).
  - Depends on: E-04
  - Expected outcome: Shell syntax check, both cutover patch guard suites, and the bare core test suite all exit 0 with 0 failures.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Both `.aw/system/cutover/metastore-docs.cutover.patch` (diffed against `HEAD`) and `.aw/system/cutover/metastore-code.cutover.patch` (diffed against `HEAD` plus `metastore-docs.cutover.patch`) touch `agent_workflows/` (`metastore-docs.cutover.patch` patches `agent_workflows/cli.py`, `agent_workflows/engine.py`, and `agent_workflows/ipd_schema.py`). Verifying AC-1 and AC-9 requires applying both patches in sequence, and regenerating both patches requires the two-stage `HEAD`-based scratch procedure so neither patch includes the three `main`-only edits (`agent_workflows/agy_runipd.py`, `agent_workflows/oc_runipd.py`, `agent_workflows/completion.py`, none of which appear in either patch).
- Spec `4sd62s` AC-1 states that no module outside `artifact_meta` reads or writes front matter, staged-prompt comments, bullet metadata, `## Workflow history`, or `meta/*.jsonl`, and that the grep *"finds matches ONLY in `artifact_meta.py` and `migrations/m0001_metadata_v2.py`."* Requiring `legacy_am_n == 0` in `.aw/system/cutover/metastore-acceptance-demo.sh` went beyond the spec and failed on 21 shared helper regexes and docstrings owned by `agent_workflows/artifact_meta.py`. Moving `_strip_legacy_metadata_for_create` into `agent_workflows/artifact_meta.py` keeps runtime ownership inside `artifact_meta.py` and avoids adding hunks to `agent_workflows/migrations/m0001_metadata_v2.py` ahead of Order 345 plan `3xpxrk`.
- All 13 AC-1b hits from rehearsal `5qyba0` are false positives in `.aw/system/cutover/metastore-acceptance-demo.sh`: 1 fenced code block in backlog item `7w6zsl`, 2 status-less walkthroughs (`20260812-1200-01-order11-self-migration-decision-record-walkthrough.walkthrough.md`, `4533x3`) whose free-prose `- Status:` lines are deliberately preserved per spec `4sd62s` Section 4.1, 1 prompt body line (`06nu85`), and 9 research body prose lines (`utb2qr`, `x96s18`, `kdr9kv`, `y1eb0q`, `effzzi`, `ebh1ap`, `524dw1`, `620gq2`, `2m4i0o`).
- `tests/test_orchestrator_retirement.py` asserts `"gitignored"` (not `"INDEX.json"`) in `agent_workflows/ipd_lifecycle.py::_pre_commit_phase_leaves_manifests_untouched`; rewording `"INDEX.json"` while keeping `"gitignored"` preserves that test.
- `agent_workflows/doctor.py::_DANGLING_REF_ALLOWLIST` currently allowlists `"INDEX.json"`, `"INDEX.md"`, and `"records/plans/INDEX.json"` (not `"STATUS.md"`). On the patched tree, four doctor-scanned files carry backticked retired index names: `.aw/records/plans/README.md`, `.aw/records/prompts/README.md`, `.aw/records/research/README.md` (not yet in `metastore-docs.cutover.patch`, permitted by `tests/test_metastore_cutover_patch.py::RECORDS_README_RE`), and `.aw/system/workflows/templates/agents-docs-research-README.md` (already in `metastore-docs.cutover.patch` and gated on fresh installs by `tests/test_fresh_target_install_regression.py::test_install_doctor_zero_dangling_references`). All four files must drop backticks on those retired names together with removing the three allowlist entries.
- `agent_workflows/engine.py` lines 6510-6635 in the patched tree define `_AGENT_QUICKSTART_TEMPLATE` (`.aw/AGENT_QUICKSTART.md`) and `_QUICKSTART_TEMPLATE` (`.aw/QUICKSTART.md`), not `.aw/records/README.md`.

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | Patched docs+code tree (`metastore-acceptance-demo.sh` AC-1 audit) | 33 outside hits break down into 1 live regex (`agent_workflows/artifact_rename.py::_META_BULLET_LINE_RE`), 3 live `records/meta` path checks (`agent_workflows/check_engine.py::_is_meta_log_path`, `agent_workflows/hooks/ipd_dependency_statement_gate.py`, `agent_workflows/runner_shared.py::_companion_meta_log_id6`), 2 CLI `help=` strings (`agent_workflows/agy_runipd.py`, `agent_workflows/oc_runipd.py`), and 27 docstrings/comments/template lines (`agent_workflows/ipd_schema.py` [12], `agent_workflows/engine.py::_AGENT_QUICKSTART_TEMPLATE`/`_QUICKSTART_TEMPLATE` [8], `agent_workflows/artifact_rename.py` [3], `agent_workflows/runner_shared.py` [3], `agent_workflows/ipd_authoring.py` [1]), plus 21 `legacy_in_artifact_meta` hits from an over-strict check beyond spec `4sd62s` AC-1. |
| F-02 | Simulated `agent_workflows/migrations/m0001_convert.py::rewrite_record_file` across tracked corpus | All 13 AC-1b hits (1 fenced code block `7w6zsl`, 2 status-less walkthroughs, 1 prompt `06nu85`, 9 research body lines) stem from `.aw/system/cutover/metastore-acceptance-demo.sh` lacking fence-awareness and per-record-tree format rules. |
| F-03 | Patched docs+code tree (`metastore-acceptance-demo.sh` AC-9 audit) and `agent_workflows/doctor.py::_DANGLING_REF_ALLOWLIST` | 24 `INDEX.json`/`STATUS.md` hits break down into 15 stale comments/docstrings/messages (`agent_workflows/completion.py` on `main`, plus `agent_workflows/cli.py`, `agent_workflows/ipd_lifecycle.py` [10], `agent_workflows/lane_containment.py`, `agent_workflows/plans_index.py`, and `agent_workflows/status_set.py` in `metastore-code.cutover.patch`), 4 obsolete runtime/allowlist lines (`agent_workflows/runner_shared.py::generated_manifest_paths` [2], `agent_workflows/doctor.py::_DANGLING_REF_ALLOWLIST` [2 plus `"INDEX.md"`]), and 5 legitimate legacy-upgrade cleanup lines (`agent_workflows/migrations/chain.py`, `agent_workflows/layout_migration.py`, `agent_workflows/placement_switch.py`). Removing the allowlist entries requires dropping backticks on retired index names in four docs/templates (`.aw/records/plans/README.md`, `.aw/records/prompts/README.md`, `.aw/records/research/README.md`, and `.aw/system/workflows/templates/agents-docs-research-README.md`). |

## Proposed changes (ordered, validatable)

1. E-01: Reword two CLI `--prompt-file` help strings on `main`; in `.aw/state/i1gsan/scratch`, move `_META_BULLET_LINE_RE`/`_HEADING_H2_PLUS_RE`/`strip_legacy_metadata_for_create` from `agent_workflows/artifact_rename.py` into `agent_workflows/artifact_meta.py` and centralize the three `records/meta` path checks into `agent_workflows/artifact_meta.py`.
2. E-02: Reword `agent_workflows/completion.py` on `main`; drop retired-index backticks across all four README/template files and regenerate `.aw/system/cutover/metastore-docs.cutover.patch` against `HEAD` (recording `DOCS_BASE`); clean the 14 stale AC-9 prose hits, simplify `agent_workflows/runner_shared.py::generated_manifest_paths` to `[]`, remove the three retired entries from `agent_workflows/doctor.py::_DANGLING_REF_ALLOWLIST`, and regenerate `.aw/system/cutover/metastore-code.cutover.patch` against `DOCS_BASE`.
3. E-03: Update `.aw/system/cutover/metastore-acceptance-demo.sh` for spec `4sd62s` AC-1 (explicit exclusions and spec-aligned `outside_n == 0` gate), AC-1b (fence-aware and per-record-tree format-aware), and AC-9 (three legacy-upgrade cleanup modules).
4. E-04: Overlay the three `main` files and updated demo script in `.aw/state/i1gsan/scratch`, verify AC-1, AC-1b (positive and negative), AC-9, `aw doctor`, and all 8 targeted switched-tree pytest modules, and remove `.aw/state/i1gsan/scratch`.
5. E-05: Run `bash -n`, both cutover patch guard suites, and the bare core pytest suite.

```mermaid
flowchart TD
    A["hei7g6 failures (spec 4sd62s AC-1, AC-1b, AC-9)"] --> B["E-01: Reword 2 CLI help strings on main; move bullet stripper and centralize meta-path helper into artifact_meta in scratch"]
    B --> C["E-02: Reword completion.py on main; update 4 READMEs/templates and regenerate docs patch (DOCS_BASE); clean 14 AC-9 hits, generated_manifest_paths, doctor allowlist and regenerate code patch"]
    C --> D["E-03: Update metastore-acceptance-demo.sh (AC-1 exclusions/gate, AC-1b fence+format, AC-9 cleanup)"]
    D --> E["E-04: Overlay main edits in scratch; verify AC-1, AC-1b, AC-9, aw doctor and 8 switched-tree pytest modules; remove scratch"]
    E --> F["E-05: bash -n, both cutover patch guards and bare core pytest"]
```

## Deferred / out of scope (with reason)

- Spec `4sd62s` AC-41 case 4 (`aw show --history` displaying current filenames for renamed legacy citations; already executed in plan `i7wzcf`).
  - Carrier: i7wzcf
  - Carrier-Evidence: .aw/records/plans/executed/20261127-o97nzp-01-i7wzcf-display-current-filenames-for-renamed-legacy-citations-in-aw.ipd.md
- Formatting and lint-cleaning `.aw/system/cutover/metastore-code.cutover.patch` under `ruff v0.4.4` (Order 345 plan `3xpxrk`, which runs strictly after `i1gsan`).
  - Carrier: 3xpxrk
- Full clone cutover rehearsal running the entire `.aw/system/cutover/metastore-acceptance-demo.sh` suite end to end on a migrated repository (Order 260 rehearsal plan `5qyba0`).
  - Carrier: 5qyba0

## Scope check

- Over-scope: none. Only spec `4sd62s` AC-1, AC-1b, and AC-9 defects from backlog `hei7g6` (and the coupled `aw doctor` backtick safety fix across all four affected READMEs and templates) are included.
- Under-scope: none. Addresses every one of the 33 AC-1 hits, the hidden 21 `legacy_in_artifact_meta` blocker, all 13 AC-1b false positives, all 24 AC-9 hits, both stacked patch regenerations, and switched-tree verification including `aw doctor` and fresh-install tests.

## Required tests / validation

- Inside `.aw/state/i1gsan/scratch` (with both patches applied plus the 3 `main` files and updated demo script overlaid):
  - AC-1 check (`outside_n == 0`, PASS) and AC-9 check (`0` non-cleanup hits, PASS)
  - AC-1b check: 0 hits on the 13 rewritten corpus records from `m0001_convert.rewrite_record_file`, and non-zero exit on synthetic unmigrated plan, prompt, and research fixtures
  - `aw doctor` dangling-reference check (`probe_installed_doc_references`: 0 `doctor.dangling-doc-reference` findings)
  - `python3 -m pytest -o addopts="" -m "" tests/test_orchestrator_retirement.py tests/test_placement_switch_execute.py tests/test_readers_check_engine.py tests/test_cutover_log_selectors_and_rename.py tests/test_cutover_log_check_engine_and_dep_hook.py tests/test_fresh_target_install_regression.py tests/test_installed_text_current.py tests/test_cutover_log_defects_four.py`
- `bash -n .aw/system/cutover/metastore-acceptance-demo.sh`
- `python3 -m pytest tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py`
- `python3 -m pytest` (bare core gate)

## Spec / documentation sync

- Updates `.aw/system/cutover/metastore-docs.cutover.patch` across four files (`.aw/records/plans/README.md`, `.aw/records/prompts/README.md`, `.aw/records/research/README.md`, and `.aw/system/workflows/templates/agents-docs-research-README.md`) to remove backticks around retired `INDEX.json`, `INDEX.md`, `STATUS.md`, and `records/plans/INDEX.json` filenames so post-cutover `aw doctor` and fresh-target installs remain free of dangling references. No spec `4sd62s` changes are required; AC-1 in `.aw/system/cutover/metastore-acceptance-demo.sh` is brought back into alignment with spec `4sd62s` AC-1.

## Open questions

None open.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste `git diff -- agent_workflows/agy_runipd.py agent_workflows/oc_runipd.py` showing `aw-prompt` removed from both `--prompt-file` help strings; paste the relevant `.aw/system/cutover/metastore-code.cutover.patch` diff excerpts showing `_META_BULLET_LINE_RE`/`_HEADING_H2_PLUS_RE`/`strip_legacy_metadata_for_create` moved from `agent_workflows/artifact_rename.py` into `agent_workflows/artifact_meta.py` (with zero new hunks in `agent_workflows/migrations/m0001_*.py`) and the three `records/meta` path checks in `agent_workflows/check_engine.py`, `agent_workflows/hooks/ipd_dependency_statement_gate.py` (preserving custom `project_records_dir` support), and `agent_workflows/runner_shared.py` calling the shared `agent_workflows/artifact_meta.py` helper; and paste `git status --short` confirming no patched-only module was edited in the executing checkout.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: paste `git diff -- agent_workflows/completion.py`; paste the `DOCS_BASE` tree id and `.aw/system/cutover/metastore-docs.cutover.patch` diff excerpts showing retired-filename backticks removed across all four files (`.aw/records/plans/README.md`, `.aw/records/prompts/README.md`, `.aw/records/research/README.md`, `.aw/system/workflows/templates/agents-docs-research-README.md`); paste `.aw/system/cutover/metastore-code.cutover.patch` diff excerpts showing `"INDEX.json"`, `"INDEX.md"`, and `"records/plans/INDEX.json"` removed from `agent_workflows/doctor.py::_DANGLING_REF_ALLOWLIST`, `agent_workflows/runner_shared.py::generated_manifest_paths` returning `[]`, and all 14 stale comment/docstring/message hits reworded (with `"gitignored"` kept in `agent_workflows/ipd_lifecycle.py::_pre_commit_phase_leaves_manifests_untouched`); and paste `git apply --numstat` confirmation that neither patch touches `agy_runipd.py`, `oc_runipd.py`, or `completion.py`.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: paste `git diff -- .aw/system/cutover/metastore-acceptance-demo.sh` showing the spec `4sd62s` AC-1 exclusion and `outside_n == 0` gate updates, the fence-aware and per-record-tree AC-1b updates (including `*-template.md` exclusion and `research` YAML key subset check), and the AC-9 three-module cleanup exclusion update.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: paste the actual spec `4sd62s` AC-1 (`outside_n == 0`, PASS) and AC-9 (`0` non-cleanup hits, PASS) check outputs from `.aw/state/i1gsan/scratch` (with the 3 `main` files overlaid); paste the AC-1b verification output showing 0 hits on the 13 rewritten corpus records and non-zero exit on synthetic unmigrated plan, prompt, and research fixtures; paste the `aw doctor` dangling-reference check output (0 `doctor.dangling-doc-reference` findings); paste the passing pytest summary for all 8 switched-tree test modules (0 failed); and paste `git worktree list` and `git status --short` confirming `.aw/state/i1gsan/scratch` was removed and only `- Scope-Paths:` files are modified.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: paste the actual output of `bash -n .aw/system/cutover/metastore-acceptance-demo.sh` (exit 0), `python3 -m pytest tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py` (all collected guard tests passing with 0 failures), and the bare core gate `python3 -m pytest` (0 failed).
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) and after `executed:n8c11t` is satisfied; open questions: none open. Scope fence: `- Scope-Paths:` declares this plan, `agent_workflows/agy_runipd.py`, `agent_workflows/oc_runipd.py`, `agent_workflows/completion.py`, `.aw/system/cutover/metastore-code.cutover.patch`, `.aw/system/cutover/metastore-docs.cutover.patch`, and `.aw/system/cutover/metastore-acceptance-demo.sh` (any out-of-scope edit requires a `--scope-reason` at finalize, and any declared-but-unmodified path requires a `--scope-ack`). Edit patched-only modules and the four README/template files only inside `.aw/state/i1gsan/scratch`, never in the executing checkout. Never weaken an existing test assertion. Honesty rule: you MUST paste the ACTUAL runner output of every command named in V-01 through V-05. Commits: commit only through `aw commit i1gsan -- <paths>`; never push. Lifecycle transition: in a managed runner lane, stop after committing the updated plan and let the runner run `aw ipd finalize`; in a hand-run session, run `aw ipd finalize` after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`.
