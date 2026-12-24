---
id: 16fiz-ven11
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/16fiz-ven11.jsonl; use `aw show 16fiz-ven11`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Rewrite workflow path prefixes in legacy-layout index.md installs

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Implement graduated backlog item `74rox-hiv77` (legacy-layout installs copy `workflows/index.md` with `.aw/system/workflows/` paths instead of `.agents/workflows/`). Fix legacy-layout installations (`target_layout="legacy"`, where workflow files live under `.agents/workflows/` instead of `.aw/system/workflows/`) so the installed workflow index at `.agents/workflows/index.md` rewrites `.aw/system/workflows/` workflow path prefixes to `.agents/workflows/`. Keep install writes, install diff previews (`aw install --diff`), and manifest parsing (`agent_workflows/engine.py::parse_manifest`) in lockstep, and enforce zero missing legacy workflow procedures in offline walk-test checks.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Rewrite legacy workflow path prefixes in installer byte derivation

- [x] E-01 Add a proposed `_rewrite_index_paths` helper in `agent_workflows/engine.py` and thread `target_layout` through `agent_workflows/engine.py::_member_source_bytes`, `agent_workflows/engine.py::install_all`, `agent_workflows/engine.py::show_install_diffs`, `agent_workflows/engine.py::_install_into_repo_impl`, and `agent_workflows/engine.py::run` so legacy-layout installs and diff previews rewrite `.aw/system/workflows/` prefixes in `index.md` to `.agents/workflows/` while preserving version stamping and canonical `aw`-layout output.
  - Depends on: none
  - Expected outcome: Calling `agent_workflows/engine.py::_member_source_bytes` for `source_relative == "index.md"` with `target_layout="legacy"` applies `agent_workflows/engine.py::_stamp_index_version` and then replaces every `agent_workflows/engine.py::AW_SYSTEM_WORKFLOWS_DIR` prefix (`.aw/system/workflows/`) with `agent_workflows/engine.py::WORKFLOWS_DIR` (`.agents/workflows/`). Both `agent_workflows/engine.py::install_all` and `agent_workflows/engine.py::show_install_diffs` pass the active `target_layout` (defaulting per member when omitted by direct callers), and `agent_workflows/engine.py::parse_manifest` parses the installed legacy `.agents/workflows/index.md` cleanly.
  - Execution state: performed

### Task group 2: Behavioral regression tests and offline walk-test enforcement

- [x] E-02 Add a `LegacyIndexPathRewriteTests` behavioral test class in `tests/test_installer.py` verifying legacy-layout `index.md` path rewriting, resolved version stamping, `agent_workflows/engine.py::parse_manifest` round-trip resolution, `aw install --diff` preview parity, re-install idempotency, non-UTF-8 safety, and unchanged `aw`-layout installs.
  - Depends on: E-01
  - Expected outcome: `tests/test_installer.py` proves that installing into a legacy-layout repository writes zero `.aw/system/workflows/` paths in `.agents/workflows/index.md`, stamps the resolved version matching `.agents/workflows/VERSION`, parses cleanly via `agent_workflows/engine.py::parse_manifest` with every body and lens file present on disk, matches `aw install --diff` before and after install, remains byte-identical on re-install, preserves non-UTF-8 bytes safely, and keeps `aw`-layout installs byte-identical to source paths.
  - Execution state: performed

- [x] E-03 Remove the backlog `74rox-hiv77` workaround branch in `tests/test_walktest_offline.py::test_fresh_install_live_8kib_block_resolves_all_relocated_links` so fresh installs in both `aw` and `legacy` layouts unconditionally assert `report.passed is True` and `report.missing_procedures == ()`.
  - Depends on: E-01
  - Expected outcome: `tests/test_walktest_offline.py::test_fresh_install_live_8kib_block_resolves_all_relocated_links` runs `agent_workflows/walktest_scorer.py::run_offline_checks` on both `aw` and `legacy` fresh installs without filtering `missing_procedures` failures, and both parametrizations pass.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Workflow bundles live at `.aw/system/workflows/` (`agent_workflows/engine.py::AW_SYSTEM_WORKFLOWS_DIR`) in canonical `aw`-layout repositories and at `.agents/workflows/` (`agent_workflows/engine.py::WORKFLOWS_DIR`) in legacy-layout repositories (`agent_workflows/engine.py::resolve_target_layout`).
- `agent_workflows/engine.py::_member_source_bytes` is the single shared byte producer for install members; both `agent_workflows/engine.py::install_all` (apply) and `agent_workflows/engine.py::show_install_diffs` (preview) call it so `--diff` never diverges from apply.
- `agent_workflows/engine.py::_stamp_index_version` already treats `index.md` as a derived member, decodes UTF-8 defensively (returning original bytes on `UnicodeDecodeError`), and returns original bytes when unchanged to preserve line endings and re-install idempotency (`tests/test_installer.py::ResolvedIndexStampTests`).
- `agent_workflows/engine.py::parse_manifest` reads `index.md` between `<!-- WORKFLOWS-MANIFEST:BEGIN -->` and `<!-- WORKFLOWS-MANIFEST:END -->` and parses each table row's `body` and `lens` cells as written without hardcoding a layout prefix.
- Existing tests in `tests/test_installer.py` place `.agents/workflows/` rows in synthetic sources installed into `aw` targets, and `tests/test_askme_command_delivery.py::AskmeCommandDeliveryTests` asserts that `agent_workflows/engine.py::shim_body` emits `@{workflow.body}` for both layouts; keeping the rewrite scoped to `index.md` when `target_layout == "legacy"` preserves all existing contracts.
- Tests must verify observable behavior and outcomes only (no `inspect`, `ast`, regex, substring, caller-count, symbol-census, line-count, or banner code-pinning tests).
- Run the core test suite bare as `python3 -m pytest` (never pass `-n0`, an extra `-q`, or `-p no:randomly`). For narrowed per-test runs, clear defaults with `python3 -m pytest -o addopts=""`.

## Findings

| ID | Finding | Evidence | Impact |
| --- | --- | --- | --- |
| F-01 | `agent_workflows/engine.py::_member_source_bytes` copies `.aw/system/workflows/index.md` into `.agents/workflows/index.md` for `target_layout="legacy"` while rewriting only version stamps via `agent_workflows/engine.py::_stamp_index_version`. | `.aw/system/workflows/index.md` contains 105 `.aw/system/workflows/` occurrences (102 across 64 manifest table rows plus 3 in the universal fallback table row), yielding 63 unique `.md` paths extracted by `agent_workflows/walktest_scorer.py::_extract_workflow_md_paths`. | In a legacy-layout repository, `.aw/system/workflows/` does not exist; every workflow path in `.agents/workflows/index.md` dangles, causing 63 `missing_procedure` failures in `agent_workflows/walktest_scorer.py::run_offline_checks`. |
| F-02 | Neither `agent_workflows/engine.py::install_all` nor `agent_workflows/engine.py::show_install_diffs` passes `target_layout` to `agent_workflows/engine.py::_member_source_bytes`, even though both callers (`agent_workflows/engine.py::_install_into_repo_impl` and `agent_workflows/engine.py::run`) already resolve `target_layout`. | `agent_workflows/engine.py::install_all` and `agent_workflows/engine.py::show_install_diffs` both call `_member_source_bytes(plan.source_root, source_relative, source_path)`. | Rewriting in only one site would cause `aw install --diff` to advertise `.aw/system/workflows/` paths while apply writes `.agents/workflows/` paths, or vice versa. |
| F-03 | `tests/test_walktest_offline.py::test_fresh_install_live_8kib_block_resolves_all_relocated_links` currently carries a `74rox-hiv77` workaround that filters out `missing_procedure` failures under `.aw/system/workflows/` for legacy installs. | The `else:` branch in `tests/test_walktest_offline.py::test_fresh_install_live_8kib_block_resolves_all_relocated_links` explicitly references `backlog 74rox-hiv77`. | Leaving the workaround in place would mask any future regression in legacy `index.md` path rewriting. |

## Proposed changes (ordered, validatable)

The flowchart below shows the derived-byte path for `index.md` across both install apply and diff preview.

```mermaid
flowchart TD
    Caller["install_all or show_install_diffs"] --> Resolve["Resolve effective target_layout (explicit arg or member prefix)"]
    Resolve --> Producer["_member_source_bytes(source_root, source_relative, source_path, target_layout)"]
    Producer --> IsIndex{"source_relative == index.md?"}
    IsIndex -->|No| Other["Return VERSION resolved bytes or verbatim file bytes"]
    IsIndex -->|Yes| Stamp["_stamp_index_version(data, read_version(source_root))"]
    Stamp --> IsLegacy{"target_layout == legacy?"}
    IsLegacy -->|No| Canonical["Return stamped bytes unchanged (aw layout)"]
    IsLegacy -->|Yes| Rewrite["_rewrite_index_paths: replace .aw/system/workflows/ with .agents/workflows/"]
    Rewrite --> LegacyOut["Write to .agents/workflows/index.md or render unified diff"]
    Canonical --> AwOut["Write to .aw/system/workflows/index.md or render unified diff"]
```

1. **Add `_rewrite_index_paths` and extend `_member_source_bytes` in `agent_workflows/engine.py` (E-01):**
   - Define `_rewrite_index_paths(data: bytes, target_layout: str) -> bytes` adjacent to `agent_workflows/engine.py::_stamp_index_version`.
   - When `target_layout != "legacy"`, return `data` unchanged.
   - Decode `data` as UTF-8; if `UnicodeDecodeError` occurs, return `data` unchanged.
   - Replace every occurrence of `f"{AW_SYSTEM_WORKFLOWS_DIR}/"` with `f"{WORKFLOWS_DIR}/"`. This rewrites all 64 manifest table rows (`body` and `lens` columns) and the 3 universal-fallback example paths in `.aw/system/workflows/index.md` while leaving manifest markers, table columns, line endings (`\r\n` or `\n`), and trailing newline shape intact.
   - Return `data` unchanged if no replacement occurred; otherwise return the UTF-8-encoded rewritten bytes.
   - Add `target_layout: str = "aw"` to `agent_workflows/engine.py::_member_source_bytes`. When `source_relative == "index.md"`, run `_stamp_index_version(data, read_version(source_root))` and then `_rewrite_index_paths(stamped, target_layout)`.
   - Add `target_layout: Optional[str] = None` to both `agent_workflows/engine.py::install_all` and `agent_workflows/engine.py::show_install_diffs`. Inside each member loop, derive `effective_layout = target_layout if target_layout is not None else ("legacy" if member.startswith(f"{WORKFLOWS_DIR}/") else "aw")` and pass `target_layout=effective_layout` to `agent_workflows/engine.py::_member_source_bytes`.
   - Update `agent_workflows/engine.py::_install_into_repo_impl` to pass `target_layout=target_layout` to `agent_workflows/engine.py::install_all`, and update `agent_workflows/engine.py::run` (inside the `if plan.diff:` branch) to pass `target_layout=target_layout` to `agent_workflows/engine.py::show_install_diffs`.
   - Keep `agent_workflows/engine.py::parse_manifest` untouched because it already parses layout-agnostic `body` and `lens` cells; verify in tests that parsing the rewritten legacy `.agents/workflows/index.md` produces the same commands, descriptions, and argument hints with valid on-disk `.agents/workflows/` paths.

2. **Add behavioral regression tests in `tests/test_installer.py` (E-02):**
   - Add `LegacyIndexPathRewriteTests` (modeled on `tests/test_installer.py::ResolvedIndexStampTests`) testing:
     - Fresh legacy install from the live canonical source and from a tagged git source whose resolved version differs from the baked `VERSION` file: `.agents/workflows/index.md` contains zero `.aw/system/workflows/` occurrences, rewrites manifest rows and universal-fallback examples to `.agents/workflows/`, and stamps the resolved version matching `.agents/workflows/VERSION`.
     - Manifest parsing lockstep: `agent_workflows/engine.py::parse_manifest(target / ".agents/workflows")` returns the same command set, descriptions, and argument hints as `parse_manifest(source_root)`, every `body` and non-empty `lens` starts with `.agents/workflows/`, and every referenced file exists under `target`.
     - Diff preview lockstep: seed a legacy target repository with `.agents/workflows/` present and no `.aw/system/` directory so `agent_workflows/engine.py::resolve_target_layout` selects `"legacy"`, then run the installer with `--diff --no-color` before install and verify that the `Diff: .agents/workflows/index.md` section prints `.agents/workflows/` additions (and zero `.aw/system/workflows/` additions) while writing nothing to disk; after running `install_into_repo`, run `--diff --no-color` again and verify it reports `"No changes (everything is already current)."`.
     - Re-install idempotency: a second `install_into_repo` into the legacy repository leaves `.agents/workflows/index.md` byte-identical and omits it from `result["installed"]`.
     - Non-UTF-8 guard: `_rewrite_index_paths` returns non-UTF-8 bytes unchanged without raising.
     - Canonical `aw`-layout preservation: installing the same source into an `aw`-layout repository retains `.aw/system/workflows/` paths unchanged.

3. **Remove the legacy workaround in `tests/test_walktest_offline.py` (E-03):**
   - In `tests/test_walktest_offline.py::test_fresh_install_live_8kib_block_resolves_all_relocated_links`, remove the `if layout == "aw": ... else: ...` split that filtered `.aw/system/workflows/` `missing_procedure` failures for legacy installs, so both `aw` and `legacy` assert `report.passed is True` and `report.missing_procedures == ()`.

## Deferred / out of scope (with reason)

- Rewriting body paths inside generated slash-command shims (`agent_workflows/engine.py::shim_body`) and skill routers (`agent_workflows/host_adapters.py::_render_skill_main_file`) for legacy installs is out of scope because backlog item `74rox-hiv77` addresses installed `index.md` path prefixes only and `tests/test_askme_command_delivery.py::AskmeCommandDeliveryTests` currently asserts that `shim_body` emits `@{workflow.body}` for both layouts.
  - Carrier-Declined: Out of scope for backlog item `74rox-hiv77`; changing shim path resolution would alter an unrelated tested contract (`tests/test_askme_command_delivery.py::AskmeCommandDeliveryTests`) and requires its own decision if legacy shim rewriting is ever desired.
- Rewriting non-workflow `.aw/` prose mentions in `index.md` (such as `.aw/system/VERSION`, `.aw/records/`, and `.aw/workflow-artifacts/`) is out of scope because backlog item `74rox-hiv77` specifies rewriting workflow path prefixes (`.aw/system/workflows/` to `.agents/workflows/`), and neither `agent_workflows/engine.py::parse_manifest` nor `agent_workflows/walktest_scorer.py::run_offline_checks` consumes those prose references.
  - Carrier-Declined: Out of scope for backlog item `74rox-hiv77`; only workflow path prefixes cause broken procedure links in legacy-layout `index.md` installs.

## Scope check

- Over-scope: none. Every change targets legacy `index.md` workflow path rewriting, its shared install/diff byte producer, and its behavioral regression tests.
- Under-scope: none. Checked all callers of `agent_workflows/engine.py::_member_source_bytes` (`install_all` and `show_install_diffs`), all callers of `agent_workflows/engine.py::parse_manifest`, and the `74rox-hiv77` workaround in `tests/test_walktest_offline.py`.

## Required tests / validation

1. Run targeted installer tests:
   `python3 -m pytest -o addopts="" tests/test_installer.py -k "ResolvedIndexStampTests or LegacyIndexPathRewriteTests"`
2. Run targeted walk-test offline checks:
   `python3 -m pytest -o addopts="" tests/test_walktest_offline.py -k "test_fresh_install_live_8kib_block_resolves_all_relocated_links"`
3. Run the core repository test suite bare:
   `python3 -m pytest`
4. Paste actual runner output for every command above into the `V-*` `Observed evidence` fields before finalizing.

## Spec / documentation sync

N/A: this bug fix aligns legacy-layout `index.md` installation with the existing legacy-layout contract (`agent_workflows/engine.py::WORKFLOWS_DIR` and `agent_workflows/walktest_scorer.py::run_offline_checks`) and requires no specification or user-documentation change.

## Open questions

No open questions.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: `git diff agent_workflows/engine.py` confirms `_rewrite_index_paths` is called from `agent_workflows/engine.py::_member_source_bytes` for `source_relative == "index.md"` when `target_layout == "legacy"`, and both `agent_workflows/engine.py::install_all` (called by `agent_workflows/engine.py::_install_into_repo_impl`) and `agent_workflows/engine.py::show_install_diffs` (called by `agent_workflows/engine.py::run`) pass `target_layout`. Paste the diff summary and test output confirming zero `.aw/system/workflows/` occurrences in an installed legacy `.agents/workflows/index.md`.
  - Observed evidence: `git diff --stat agent_workflows/engine.py`: `agent_workflows/engine.py | 68 ++++++++++++++++++++++++++++++++++++++++------- (1 file changed, 59 insertions(+), 9 deletions(-))`. `git diff agent_workflows/engine.py` confirms `_rewrite_index_paths` replaces `f"{AW_SYSTEM_WORKFLOWS_DIR}/"` with `f"{WORKFLOWS_DIR}/"` for `target_layout == "legacy"`, `_member_source_bytes(..., target_layout: str = "aw")` calls `_rewrite_index_paths(_stamp_index_version(data, read_version(source_root)), target_layout)` when `source_relative == "index.md"`, `install_all` and `show_install_diffs` accept `target_layout: Optional[str] = None` (defaulting per member prefix when omitted) and pass `target_layout=effective_layout` to `_member_source_bytes`, `_install_into_repo_impl` passes `target_layout=target_layout` to `install_all`, and `run` passes `target_layout=target_layout` to `show_install_diffs`. Targeted installer run (`LegacyIndexPathRewriteTests.test_live_legacy_install_rewrites_index_paths_and_parses_in_lockstep` and `test_tagged_source_legacy_install_stamps_resolved_version_and_rewrites_paths`) passed (`11 passed, 161 deselected in 2.99s`), confirming zero `.aw/system/workflows/` occurrences in installed `.agents/workflows/index.md`.
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Actual runner output from `python3 -m pytest -o addopts="" tests/test_installer.py -k "ResolvedIndexStampTests or LegacyIndexPathRewriteTests"` showing all tests pass, covering legacy path rewriting, version stamp parity, `agent_workflows/engine.py::parse_manifest` lockstep, `aw install --diff` preview parity, re-install idempotency, non-UTF-8 safety, and `aw`-layout preservation.
  - Observed evidence: Command: `python3 -m pytest -o addopts="" tests/test_installer.py -k "ResolvedIndexStampTests or LegacyIndexPathRewriteTests"` -> Exit 0: `collected 172 items / 161 deselected / 11 selected`, `tests/test_installer.py ........... [100%]`, `11 passed, 161 deselected in 2.99s` (5 tests in `ResolvedIndexStampTests` plus 6 tests in `LegacyIndexPathRewriteTests` covering live legacy rewriting + `parse_manifest` lockstep, tagged-source version stamp + path rewriting, `--diff --no-color` before/after parity, re-install idempotency, non-UTF-8 safety, and `aw`-layout preservation). Full file run `python3 -m pytest -o addopts="-n auto --dist=worksteal" tests/test_installer.py` -> Exit 0: `172 passed in 14.04s`.
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Actual runner output from `python3 -m pytest -o addopts="" tests/test_walktest_offline.py -k "test_fresh_install_live_8kib_block_resolves_all_relocated_links"` showing both `aw` and `legacy` parametrizations pass with `report.passed is True` and `report.missing_procedures == ()`, `git diff tests/test_walktest_offline.py` confirming removal of the `74rox-hiv77` workaround branch, and actual runner output from bare `python3 -m pytest` showing the `N passed` summary line with zero failures or errors.
  - Observed evidence: (1) Command: `python3 -m pytest -o addopts="" tests/test_walktest_offline.py -k "test_fresh_install_live_8kib_block_resolves_all_relocated_links"` -> Exit 0: `collected 38 items / 36 deselected / 2 selected`, `tests/test_walktest_offline.py .. [100%]`, `2 passed, 36 deselected in 1.58s` (full file run `tests/test_walktest_offline.py`: `38 passed in 3.63s`). (2) `git diff tests/test_walktest_offline.py` confirms removal of the `if layout == "aw": ... else:` `74rox-hiv77` workaround branch (-20/+4 lines) so both `aw` and `legacy` unconditionally assert `report.passed is True` and `report.missing_procedures == ()`. (3) Bare `python3 -m pytest` (warm core run, exit 0): `3869 passed, 1 skipped, 7 warnings in 24.99s` (`0 unlisted slow tests`).
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract (applies when an approved plan is executed):

1. **Open questions:** All open questions are resolved (`No open questions.`).
2. **Scope fence:** Declared work paths are `agent_workflows/engine.py`, `tests/test_installer.py`, and `tests/test_walktest_offline.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize. Stop and report only for a genuinely unsafe condition, such as an unresolvable conflict with a concurrent edit or a missing prerequisite whose symbols do not exist.
3. **Honesty and verification:** Run every command in `## Required tests / validation` and paste the actual runner output into `Observed evidence`. Never claim un-run tests passed. Test observable behavior and outcomes only (no `inspect`, `ast`, regex, substring, caller-count, symbol-census, line-count, or banner code-pinning tests).
4. **Path-scoped commits:** Commit only this plan's changed files via `aw commit 16fiz-ven11 -- <paths>`. Never run `git add -A`, bare `git add`, or `git commit -a`, and never push without an explicit human request or directive.
5. **Post-gate lifecycle transition:** After all `E-*` items are `performed` and all `V-*` items are `pass` with pasted evidence and `aw ipd lint --phase pre-transition` conforms, the plan must finalize through `aw ipd finalize` (never use raw `git mv` to `.aw/records/plans/executed/`): under a managed runner (`aw oc run` / `aw agy run`), the runner owns `aw ipd finalize` and the executor leaves the plan unfinalized in `pending/` after committing its path-scoped changes; outside a managed runner (executed by hand), the executor runs `aw ipd finalize 16fiz-ven11 --actor <agent/model> --message "<summary>" --apply` to pass the pre-transition and post-transition gates, reconcile scope, move the plan to `.aw/records/plans/executed/`, and create the path-scoped lifecycle commit.
