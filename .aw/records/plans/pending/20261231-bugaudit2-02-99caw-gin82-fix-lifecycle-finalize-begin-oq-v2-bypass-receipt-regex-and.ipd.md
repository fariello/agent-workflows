---
id: 99caw-gin82
status: reviewed
---
<!-- aw-managed: metadata lives in .aw/records/meta/99caw-gin82.jsonl; use `aw show 99caw-gin82`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Fix lifecycle finalize/begin, OQ v2 bypass, receipt regex, and sync rollback bugs

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Prevent a reusable plan from starting with invalid dependencies. Check each plan's own Git commits at completion without letting sibling commits fail grandfathered empty-scope plans. Reject obsolete Markdown question blocks and unsafe file references without rejecting valid evidence. Keep a plan's bytes and highest assigned action number consistent when synchronization fails. This plan resolves five defects (`BUG-02`, `BUG-09` through `BUG-12`) from the bug assessment `20261231-183550`.

The following diagram shows the shared checks updated by this plan.

```mermaid
classDiagram
    Lifecycle --> DependencyEvaluator : check reusable plan
    Lifecycle --> CommitVerifier : compare owned paths
    PlanLint --> Questions : read question sources
    StatusSetter --> Questions : read question sources
    StatusSetter --> PlanLint : apply question rules
    PlanLint --> ReceiptParser : validate evidence
    PlanSync --> MetadataLog : record highest action number
```

The recovery path below applies to both synchronization branches.

```mermaid
flowchart TD
    A["Read raw bytes and preview changes"] --> B{"Ready to write?"}
    B -->|No| C["Leave both records unchanged"]
    B -->|Yes| D["Save original bytes and replace plan"]
    D --> E{"Number to record?"}
    E -->|No| F["Keep new plan"]
    E -->|Yes| G{"Did the log commit?"}
    G -->|Yes| F
    G -->|No| H{"On-disk bytes still match this write?"}
    G -->|Uncertain| I["Check log and report any unresolved conflict"]
    H -->|Yes| J["Restore original bytes verbatim and report failure"]
    H -->|No| K["Preserve newer edit and report conflict"]
```

## Detailed Implementation Checklist (TODO)

Mark each action `performed` only after doing the work. Record its receipt. Validate it separately. Execution states are `pending`, `blocked`, `failed`, and `performed`. Only `performed` permits completion.

### Task group 1: Lifecycle gate fixes

- [ ] E-01 Fix reusable plan dependency severity handling (`BUG-02`) in `agent_workflows/ipd_lifecycle.py::begin`, and add behavioral regression tests in `tests/test_ipd_lifecycle_bugs_bugaudit2.py`.
  - Resolve each finding's effective severity from explicit `d.severity` when non-empty, falling back to `agent_workflows/check_engine.py::rule_spec` when empty, and treating unknown or empty severities as `"error"`.
  - Reject dependency findings unless effective severity is `"warning"` or `"info"`, keeping this severity policy identical to `60hix-pos26`.
  - Keep the subsequent check that every prerequisite is satisfied (`dependency_status_detailed`), and keep one-off plan start behavior unchanged.
  - Depends on: none
  - Expected outcome: An un-enriched (empty severity) dependency error such as `check.ipd-dependency-findings-blocked` fails a reusable plan start with `EXIT_FINDINGS` before writing a receipt, leaving the source file unchanged. Explicit warnings and info findings with satisfied prerequisites still pass.
  - Action receipt:
  - Execution state: pending

- [ ] E-02 Fix grandfathered empty-scope commit ownership (`BUG-09`) in `agent_workflows/ipd_lifecycle.py::_finalize_precheck_impl`, and add behavioral regression tests in `tests/test_ipd_lifecycle_bugs_bugaudit2.py`.
  - Only when the receipt's frozen `scope_paths` is empty (`not scope_paths`), subtract `set(trailered.foreign_paths) - set(trailered.paths)` from `committed_owned` alongside the existing `unknown_only_paths` exclusion.
  - Preserve the full audit evidence, shared paths touched by both this plan and a sibling (`- set(trailered.paths)`), ancestry checks, and the fail-closed verifier for plans with declared `scope_paths`.
  - Depends on: none
  - Expected outcome: A sibling's separate trailered commit no longer fails `RUN-COMMIT-CONTENTS` on a grandfathered `scope_paths=[]` plan, while a sibling commit still cannot satisfy required work on a plan with declared `scope_paths`.
  - Action receipt:
  - Execution state: pending

### Task group 2: Open questions v2, receipt parsing, and sync atomicity

- [ ] E-03 Close the `IPD-Q503` legacy Markdown shadow bypass (`BUG-10`) in `agent_workflows/open_questions.py::unified_open_questions` and `agent_workflows/ipd_lint.py::check_open_questions_list`, and add behavioral regression tests in `tests/test_ipd_lifecycle_bugs_bugaudit2.py`.
  - In `agent_workflows/open_questions.py::unified_open_questions`, when a structured `v2` question replaces one or more legacy Markdown blocks sharing the same `qid`, retain evidence of all shadowed legacy blocks (including each block's line number and `Owner`) on the merged `v2` entry while preserving one effective question with the `v2` status and resolution and preserving `mypy` type compatibility across existing callers of `unified_open_questions`.
  - In `agent_workflows/ipd_lint.py::check_open_questions_list`, inspect retained shadowed legacy evidence only when `enforce_v2` is `True`, emitting `IPD-Q503` for each shadowed legacy Markdown block and for each prohibited non-human legacy owner (`executor` or `agent`).
  - Reuse the existing cutover date rule (`plan_requires_v2_open_questions`) and both callers (`ipd_lint` and `status_set.validate_transition_allowed`). Do not add a second status check or change pre-cutover resolution precedence.
  - Depends on: none
  - Expected outcome: On or after the `open_questions_v2` cutover date, `aw ipd lint`, `aw ipd set to-review`, and `aw set plans to-review` report `IPD-Q503` for a shadowed legacy Markdown block and for prohibited legacy owners. Pre-cutover, unstamped, and structured-only plans keep existing behavior, and a resolved `v2` question is never reopened.
  - Action receipt:
  - Execution state: pending

- [ ] E-04 Fix receipt regex false positives while preserving unsafe path rejection (`BUG-11`) in `agent_workflows/ipd_schema.py::parse_action_receipt_tokens`, and add behavioral regression tests in `tests/test_ipd_lifecycle_bugs_bugaudit2.py`.
  - Update both the whole-input and per-token safety checks in `agent_workflows/ipd_schema.py::parse_action_receipt_tokens`.
  - Unconditionally reject Windows drive paths with separators (`[A-Za-z]:[\\/]`), UNC/backslash paths, `..` traversal segments, and ASCII control characters anywhere in the receipt.
  - Outside `cmd:` spans, recognize uppercase action/validation labels (such as `E:01`, `V:01`) as safe while continuing to reject drive-relative Windows path tokens (such as `C:foo.txt`, `C:foo/bar`).
  - Inside both inline and backticked `cmd:` spans, exempt literal-output arguments to `echo`/`printf` (such as `cmd:echo a:b`) strictly from the drive-relative `x:y` check (never from absolute POSIX paths such as `cmd:echo /etc/passwd`, `[A-Za-z]:[\\/]`, UNC/backslash paths, traversal, or control characters), and exempt only the regex pattern operand of recognized search commands (such as `grep`, `egrep`, `fgrep`, `rg`, e.g. `cmd:grep -E /foo/bar agent_workflows/x.py`) from the leading-slash check, while still inspecting file operands and ambiguous tokens for absolute POSIX paths and drive-prefixed or drive-relative Windows paths.
  - Preserve URL masking, Git revision range handling (`HEAD~1..HEAD`), extracted command tokens, and the requirement for at least one concrete evidence token in `agent_workflows/ipd_schema.py::execution_receipt_error`. Never execute commands while parsing.
  - Depends on: none
  - Expected outcome: `receipt:ev-1; E:01`, `cmd:echo a:b`, and `cmd:grep -E /foo/bar agent_workflows/x.py` pass with valid extracted tokens, while real absolute POSIX paths, Windows drive paths, drive-relative file operands, UNC paths, traversal, control characters, and bare labels without concrete evidence fail.
  - Action receipt:
  - Execution state: pending

- [ ] E-05 Recover exact prior plan bytes when watermark metadata append fails (`BUG-12`) in `agent_workflows/ipd_authoring.py::run_sync`, and add behavioral regression tests in `tests/test_ipd_lifecycle_bugs_bugaudit2.py`.
  - Share one apply-and-recover helper across both the allocation-locked ID-backfill branch and the normal unlocked branch in `agent_workflows/ipd_authoring.py::run_sync` (keeping ID backfill inside `artifact_allocation_lock`).
  - Read raw bytes with `path.read_bytes()` before writing and decode with `.decode("utf-8")` (avoiding `path.read_text()`, which strips `\r\n` via universal newlines). In the allocation-locked ID-backfill branch, capture the rollback snapshot from the post-lock `path.read_bytes()` re-read rather than the pre-lock initial read so an edit that landed before lock acquisition is never overwritten. Record the exact post-write bytes (`written_bytes = path.read_bytes()`) immediately after writing `res.new_text`.
  - Distinguish the `dry_run=True` preview from the real `_meta.append` call. On an exception from the real append, check the authoritative metadata log if commit status is uncertain.
  - If the real append returned `committed=False` or raised without committing the new watermark, verify `path.read_bytes() == written_bytes` before rolling back. If unchanged, restore the exact original bytes atomically using `agent_workflows/artifact_core.py::atomic_write` with `verbatim=True` and exit 2. If another edit intervened or the log status is uncertain, preserve the newer on-disk content and report concrete reconciliation guidance. If recovery itself fails, report both the append error and the recovery error.
  - Never roll back a committed append (`committed=True`) because of a post-commit warning.
  - Depends on: none
  - Expected outcome: A confirmed watermark append failure returns exit 2 and restores the exact prior plan bytes (including CRLF line endings and trailing spaces) unless a concurrent edit intervened or recovery failed. A subsequent retry records one clean watermark increment. This covers handled errors, without promising atomicity across a process crash.
  - Action receipt:
  - Execution state: pending

### Task group 3: Combined cross-suite validation and static type checking

- [ ] E-06 Run the combined targeted pytest suites, repository core pytest suite, and mypy static type check across all six changed files, verifying complete behavioral coverage of `BUG-02` and `BUG-09` through `BUG-12`.
  - Depends on: E-01, E-02, E-03, E-04, E-05
  - Expected outcome: Every targeted suite, the core pytest suite, and mypy across all six modified Python files pass with zero failures and zero type errors.
  - Action receipt:
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/artifact_core.py::Drift` defaults to an empty severity (`""`). Both `60hix-pos26` and `99caw-gin82` resolve empty severity through `agent_workflows/check_engine.py::rule_spec` and allow only `warning` and `info`.
- Git commits identify their plan with an `AW-Item` trailer. `agent_workflows/ipd_lifecycle.py::_trailer_owned_committed_paths` already separates `paths`, `foreign_paths`, and `unknown_paths`.
- `agent_workflows/artifact_meta.py::append` returns `committed=False` on write failure before commit and `committed=True` with an optional `warning` after commit. Reading raw bytes with `path.read_bytes().decode("utf-8")` and restoring via `agent_workflows/artifact_core.py::atomic_write(..., verbatim=True)` preserves CRLF and trailing spaces byte-for-byte.

## Findings

| ID | Severity | Remediation Risk | Persona | Location | Summary |
|---|---|---|---|---|---|
| BUG-02 | Medium | Low (functionality) | QA, runner operator | `agent_workflows/ipd_lifecycle.py::begin` (2716-2723) | The reusable start check skips dependency errors with empty severity. |
| BUG-09 | High | Low (functionality) | Maintainer, concurrent agent | `agent_workflows/ipd_lifecycle.py::_finalize_precheck_impl` (5364-5384) | Grandfathered `scope_paths=[]` plans fail `RUN-COMMIT-CONTENTS` on sibling `AW-Item:` commits. |
| BUG-10 | Medium | Low-Medium (functionality) | Plan author, reviewer | `agent_workflows/open_questions.py::unified_open_questions` (1138-1149) | `v2` entry replaces legacy Markdown entry before `IPD-Q503` runs. |
| BUG-11 | Medium | Low (functionality) | Executing agent, finalizer | `agent_workflows/ipd_schema.py::parse_action_receipt_tokens` (2551-2556, 2738-2759) | Falsely rejects `E:01`, `cmd:echo a:b`, `cmd:grep -E /foo/bar`. |
| BUG-12 | Medium | Low-Medium (functionality) | Plan author, agent | `agent_workflows/ipd_authoring.py::run_sync` (1749-1759, 1858-1869) | Leaves mutated markdown on disk if watermark `_meta.append` fails. |

## Proposed changes (ordered, validatable)

1. Resolve empty dependency severity in reusable starts via `rule_spec` (E-01).
2. Exclude foreign-only trailered paths from `committed_owned` strictly when `scope_paths` is empty (E-02).
3. Retain shadowed legacy question evidence in `unified_open_questions` and enforce `IPD-Q503` in `check_open_questions_list` (E-03).
4. Distinguish labels, `echo`/`printf` text, and search patterns from unsafe file operands in `parse_action_receipt_tokens` (E-04).
5. Share byte-exact rollback recovery across both `run_sync` branches on confirmed watermark append failure (E-05).
6. Run the combined targeted pytest, core pytest, and mypy checks across all six modified files (E-06).

## Deferred / out of scope (with reason)

None.

## Scope check

- `agent_workflows/ipd_lint.py` is declared in `scope_paths` alongside `agent_workflows/open_questions.py` to support E-03's shared `check_open_questions_list` update; no sibling plan in Set `bugaudit2` edits `agent_workflows/ipd_lint.py`.
- Keep status-transition dependency gates with `60hix-pos26` (Order 01); its setter already delegates to `check_open_questions_list`.
- Sibling plan `21vay-mef19` (Order 04 in Set `bugaudit2`, currently slated for a 3-child domain split as `storlock26`) also declares `agent_workflows/ipd_lifecycle.py` for finalize-lock functions (`acquire_finalize_lock` and `release_finalize_lock`). Whichever child owns those finalize-lock functions, its edits remain disjoint from `begin` and `_finalize_precheck_impl` edited here; isolated worktrees and the runner's merge-and-revalidate gate integrate both cleanly.
- Preserve current behavior for one-off starts, commits with declared paths, pre-cutover question records, and successful synchronization. Leave metadata storage and locking policy unchanged.

## Required tests / validation

Run these checks during implementation and paste actual runner output. Require zero failures and zero type errors.

- `python3 -m pytest -v tests/test_ipd_lifecycle_bugs_bugaudit2.py tests/test_reusable_ipd_records.py tests/test_run_commit_contents.py tests/test_open_questions_gates.py tests/test_open_questions_v2_enforcement.py tests/test_ipd_exec_evidence_checks.py tests/test_ipd_authoring.py`
- `python3 -m mypy agent_workflows/ipd_lifecycle.py agent_workflows/open_questions.py agent_workflows/ipd_lint.py agent_workflows/ipd_schema.py agent_workflows/ipd_authoring.py tests/test_ipd_lifecycle_bugs_bugaudit2.py`
- `python3 -m pytest` (runs the repository's core test suite; do not pass `-n0`, extra `-q`, or `-p no:randomly`).

## Spec / documentation sync

No specification or command syntax changes are required. The runner specification `76hik-sih74` covers reusable source stability and commit ownership (`RUN-COMMIT-CONTENTS`). The question specification `95cah-bic45` and rule `IPD-Q503` govern structured questions. The plan specification `41tav-mey84` covers action numbering and evidence (`IPD-S409` and `IPD-S410`). The metadata specification `45xew-rij49`, section 4.3, defines the commit boundary. Preserve these contracts and existing error codes.

## Open questions

None.

<!-- To add an open question that requires a human decision, run:
     aw oq add <id6> --from-json <FILE|->
     (uses the structured aw.question/v2 schema; do not write legacy ### OQ-* Markdown blocks). -->

## Validation and cross-check (verify before reporting done)

Inspect evidence independently of action receipts. Leave the result `pending` until verified. Record `blocked`, `failed`, or `pass` from actual results. Only `pass` permits completion. Paste actual runner output for each check.

- [ ] V-01 validates E-01
  - Required evidence: Paste pytest output from `tests/test_ipd_lifecycle_bugs_bugaudit2.py` and `tests/test_reusable_ipd_records.py`. Start a reusable plan that passes initial `pre-execution` lint and show `EXIT_FINDINGS`, the `check.ipd-dependency-findings-blocked` rule and detail, no receipt, and an unchanged source file for an empty-severity error. Cover explicit errors, warnings and info findings (explicit and `rule_spec`-resolved) with satisfied prerequisites, an unsatisfied prerequisite, and a one-off control.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Paste pytest output from `tests/test_ipd_lifecycle_bugs_bugaudit2.py` and `tests/test_run_commit_contents.py` using real Git history and a valid older receipt with `scope_paths=[]`. Show passing `commit_contents` for owned plus distinct sibling commits, retained shared paths, and complete audit history. Verify that a plan with declared `scope_paths` changed only by a sibling still fails closed as missing (`test_05_foreign_only_trailered_commits_fail_closed`). Cover unknown trailers and invalid ancestry.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Paste pytest output from `tests/test_ipd_lifecycle_bugs_bugaudit2.py`, `tests/test_open_questions_gates.py`, and `tests/test_open_questions_v2_enforcement.py` covering `aw ipd lint`, `aw ipd set to-review`, and `aw set plans to-review`. Use a resolved structured `v2` question and one or more shadowed legacy Markdown blocks with the same ID on and after the `open_questions_v2` cutover date. Check `IPD-Q503` for the legacy block alone and the owner diagnostic for `executor` and `agent`. Require exit 1, the correction command, and unchanged status and metadata log. Verify that structured-only, pre-cutover, and unstamped controls retain normal behavior and that a resolved `v2` question is never reopened (`test_resolved_v2_supersedes_legacy_blocking_block`).
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Paste pytest output from `tests/test_ipd_lifecycle_bugs_bugaudit2.py` and `tests/test_ipd_exec_evidence_checks.py` showing acceptance, extracted token values, and passing `execution_receipt_error` for `receipt:ev-1; E:01`, `cmd:echo a:b`, and `cmd:grep -E /foo/bar agent_workflows/x.py` (both inline and backticked). Show rejection for `cmd:cat /etc/passwd`, `cmd:echo /etc/passwd`, `cmd:grep -E pattern /etc/passwd`, `cmd:cat C:\foo\bar`, `cmd:cat C:foo.txt`, `C:foo/bar`, UNC/backslash paths, `..` traversal, control characters, and valid evidence mixed with an unsafe path. Check URL and Git revision range (`HEAD~1..HEAD`) controls and verify that a bare label (`E:01`) alone fails `execution_receipt_error`.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: Paste pytest output from `tests/test_ipd_lifecycle_bugs_bugaudit2.py` and `tests/test_ipd_authoring.py` for `aw ipd sync --apply` covering both the normal unlocked branch and the allocation-locked ID-backfill branch using a new `E-NEW` leaf that advances `highest_e_allocated`. For the locked branch, use an ID-less plan with a date anchor and a tracked metadata record for its path (supplied at the lookup boundary if needed). Let preview (`dry_run=True`) succeed, then inject both a pre-commit exception and a `committed=False` return on the real append. Show exit 2, byte-exact restoration of original CRLF (`\r\n`) and trailing spaces, unchanged metadata log, and a single clean increment on retry of the tracked case. Cover dry-run preview, ID-only updates, committed warnings (`committed=True`), intervening concurrent edits (preserved with reconciliation guidance), and rollback write failure reporting both errors.
  - Observed evidence:
  - Result: pending
- [ ] V-06 validates E-06
  - Required evidence: Paste the full actual output and exit codes of the combined targeted pytest command, the core `python3 -m pytest` run, and the `python3 -m mypy` check across all six changed files, with zero failures and zero type errors, and confirm coverage of all five defect IDs (`BUG-02`, `BUG-09` through `BUG-12`).
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: Five surgical lifecycle/authoring bug fixes (~120 lines total production diff) across six declared scope paths, split into six focused single-concern E-items with paired behavioral tests, preserving Set `bugaudit2` Order 02 and the `60hix-pos26` carrier reference.

No open human questions remain. Explicit human approval (`aw ipd set approved 99caw-gin82 --by-human`) is required before execution.

1. Scope fence: this plan declares `agent_workflows/ipd_lifecycle.py`, `agent_workflows/open_questions.py`, `agent_workflows/ipd_lint.py`, `agent_workflows/ipd_schema.py`, `agent_workflows/ipd_authoring.py`, and `tests/test_ipd_lifecycle_bugs_bugaudit2.py`. Do not expand scope casually. If the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize, supplying `--scope-reason` for each extra path and `--scope-ack` for each unchanged declared path.
2. Honesty rule (HARD MUST): paste the actual runner output into `Observed evidence` for every `V-*` item. Never claim an unrun test or check passed.
3. Path-scoped commit and never-push: commit only your own changes through `aw commit 99caw-gin82 -- <paths>`. Never use bare `git add`, `git add -A`, or `git commit -a`. Never push, tag, or release without explicit human authorization.
4. Lifecycle transition: finalization is mandatory once every `E-*` item is `performed` and every `V-*` item is `pass`. In a managed lane, the runner owns finalization; otherwise the executor must run `aw ipd finalize 99caw-gin82 --actor <agent/model> --message "<summary>" --apply`. Never hand-move the plan to `executed/`.
