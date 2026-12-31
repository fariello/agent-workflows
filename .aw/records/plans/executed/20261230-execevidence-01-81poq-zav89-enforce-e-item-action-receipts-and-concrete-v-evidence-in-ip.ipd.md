---
id: 81poq-zav89
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/81poq-zav89.jsonl; use `aw show 81poq-zav89`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Enforce E-item action receipts and concrete V-evidence in ipd_schema, ipd_lint, and runner_shared

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Close the pre-transition enforcement gap tracked by backlog item `98vek-hot86` so `agent_workflows/ipd_lint.py::check_checkpoint` deterministically verifies action receipts or artifact bindings on `E-*` items (`IPD-S409`) and concrete, non-gibberish evidence on `V-*` items (`IPD-S410`) for post-cutover child Implementation Plan Documents (IPDs), while `agent_workflows/runner_shared.py::retryable_finalize_finding_codes` routes both refusals to bounded retry per specification `76hik-sih74` Section 4.6 (`RETRY, then FAIL ITEM`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Canonical schema validators and pre-transition linter checks

- [x] E-01 Add pure action-receipt and concrete-evidence validators to `agent_workflows/ipd_schema.py`
  - Depends on: none
  - Expected outcome: `agent_workflows/ipd_schema.py` exports four pure, stdlib-only schema surfaces:
    1. `ACTION_RECEIPT_FIELDS = ("Action receipt", "Artifact binding")` (proposed) and `EVIDENCE_BINDING_FIELDS = ("Evidence binding", "Evidence ID", "Evidence ref")` (proposed).
    2. `parse_action_receipt_tokens(value: str)` (proposed), returning `(tokens, errors)` where `tokens` is a list of `(kind, ref)` pairs with `kind` in `{"commit", "path", "receipt", "artifact_id", "command"}`:
       - Safety checks inspect the whole value and every extracted/candidate token, recording errors for ASCII control characters (`ord(ch) < 32` except newline/tab, or `127`), embedded or leading absolute paths (POSIX `/...`, UNC/backslash `\...`, or Windows drive prefixes `[A-Za-z]:`), and `..` path-traversal segments (`(^|[/\\])\.\.($|[/\\])`) while permitting git revision ranges such as `HEAD~1..HEAD` inside `cmd:` commands.
       - Recognizes typed references (`commit:<7-40 hex>`, `git:<7-40 hex>`, `commit <7-40 hex>`, `sha256:<12-64 hex>`, `receipt:<id>`, `ev:<id>`, `evidence:<id>`, `run:<id>`, `turn:<seq>`, `cmd:<command>`, `artifact:<ref>`).
       - Recognizes repo-relative POSIX file paths (with optional `::Symbol` or `#Heading` durable anchors) and recognized root filenames (`AGENTS.md`, `README.md`, `DECISIONS.md`, `CHANGELOG.md`, `Makefile`, `pyproject.toml`), excluding URLs (`http://`, `https://`) and slash-joined prose tokens (such as `read/write`, `pass/fail`, `3/3`, or `E-01/V-01`) so downstream candidate-state path checks never treat prose or URLs as filesystem paths.
       - Recognizes untagged artifact IDs only when unambiguous: either `agent_workflows/artifact_core.py::ID10_PATTERN` (for example `81poq-zav89`) or a digit-bearing legacy `id6` (`(?=[0-9a-z]*\d)[0-9a-z]{6}`, for example `abc123`), so ordinary 6-letter English words (`tested`, `manual`, `worked`) never match as artifact IDs. Explicitly tagged `artifact:<id>` accepts any ID passing `agent_workflows/artifact_core.py::is_valid_artifact_id`.
    3. `execution_receipt_error(value: str) -> Optional[str]` (proposed), returning `None` when `value` is non-empty, not a bare placeholder (`todo`, `tbd`, `fixme`, `xxx`, `pending`, `n/a`, `none`, `-`, `done`, `ok`, `pass`, `passed`, `yes`, `true`, `performed`, `complete`, `completed`, `verified`, `confirmed`, `looks good`, `lgtm`, `see above`, `same as above`), yields zero safety errors from `parse_action_receipt_tokens`, and contains at least one concrete token from `parse_action_receipt_tokens`. Otherwise it returns a specific actionable error string.
    4. `validation_evidence_error(observed_evidence: str, *, evidence_binding: str = "", matching_e_bound: bool = True) -> Optional[str]` (proposed), returning `None` only when all three checks pass (reporting `observed_evidence` and `evidence_binding` defects first or combined with `matching_e_bound=False` so an executor fixes both in one retry):
       - `observed_evidence` is non-empty, not a bare placeholder, has no ASCII control characters, and contains no unredacted machine home-directory paths (matched via `agent_workflows/home_path_patterns.py::fused_home_path_pattern`).
       - `observed_evidence` contains at least one concrete observable evidence signal: a captured command invocation (`pytest`, `python3`, `aw <verb>`, `git diff|status|log|show`, `make <target>`, `ruff`, `mypy`, `cargo`, `npm`, `node`, `go test`, `sh`, `bash`); an explicit exit status (`exit 0`, `exited 0`, `exit code 0`, `returncode=0`); a test-runner pass summary (`N passed`, `collected N items`, `OK (N tests)`, `Ran N tests`); a unified diff header (`diff --git`, `@@ -... +... @@`); or a concrete repo-relative file path, durable `::Symbol` / `#Heading` anchor, typed `ev:` / `evidence:` / `receipt:` / `run:` / `turn:` / `commit:` / `sha256:` / `artifact:` reference, commit SHA in git/commit/HEAD context, or unambiguous artifact ID (`ID10_PATTERN` or digit-bearing `id6`).
       - If `evidence_binding` is non-empty, `execution_receipt_error(evidence_binding)` returns `None`; and `matching_e_bound` is `True`. Rejects gibberish (`"qqq gibberish, no receipt, no artifact, no command"`), bare assertions (`"done, verified."`, `"looks good"`), and 6-letter-word prose (`"manual check worked"`).
  - Action receipt: commit:1690ce611, agent_workflows/ipd_schema.py::parse_action_receipt_tokens, agent_workflows/ipd_schema.py::execution_receipt_error, agent_workflows/ipd_schema.py::validation_evidence_error
  - Execution state: performed

- [x] E-02 Enforce `IPD-S409` and `IPD-S410` at `pre-transition` in `agent_workflows/ipd_lint.py`
  - Depends on: E-01
  - Expected outcome: In `agent_workflows/ipd_lint.py`:
    1. Define `C_EXEC_RECEIPT = "IPD-S409"` (proposed), `C_VALID_EVIDENCE = "IPD-S410"` (proposed), `EXEC_EVIDENCE_CUTOVER_DATE = "20261230"` (proposed), and pure helper `exec_evidence_applies(doc: ParsedDoc, *, state: Optional[Any] = None, path: Optional[Path] = None, _fence_guard: bool = False) -> bool` (proposed).
       - `exec_evidence_applies` returns `False` for orchestrators (`_read_state_field(state, "plan_role", doc, "Kind", fence_guard=_fence_guard)` or `doc.meta_fields.get("Kind")` equal to `S.KIND_ORCHESTRATOR`, case-insensitive; orchestrators whose rows match `agent_workflows/ipd_lint.py::_ORCH_ROW_RE` are natively child-artifact-bound and exempt).
       - Otherwise it resolves the plan date from `doc.meta_fields.get("Date") or _resolve_state_date(state, path=path)` and returns `True` only when a parseable `YYYY-MM-DD` date exists and its compact `YYYYMMDD` value is `>= EXEC_EVIDENCE_CUTOVER_DATE`. Plans dated strictly earlier (`< EXEC_EVIDENCE_CUTOVER_DATE`) or carrying no parseable date are suppressed (matching `agent_workflows/ipd_lint.py::FOLLOWABLE_CUTOVER_DATE` and `agent_workflows/ipd_lint.py::_citation_anchor_applies`, because `IPD-M101`/`IPD-M104` own missing/malformed `Date` and every tracked or clustered plan on disk resolves a real date).
    2. Add `"Action receipt"`, `"Artifact binding"`, `"Evidence binding"`, `"Evidence ID"`, and `"Evidence ref"` to `agent_workflows/ipd_lint.py::_CONTINUATION_SUBFIELDS` so multi-line indented receipts and evidence bindings parse cleanly without truncating or affecting `Execution state`, `Result`, or `Depends on`.
    3. Add optional keyword-only `path: Optional[Path] = None` to `agent_workflows/ipd_lint.py::check_checkpoint` (passed by `agent_workflows/ipd_lint.py::lint_text`) and update `checkpoint == "pre-transition"` when `exec_evidence_applies(doc, state=state, path=path, _fence_guard=_fence_guard)` is `True`:
       - For each `E-*` leaf, read the first non-empty field in `ACTION_RECEIPT_FIELDS` and call `execution_receipt_error(receipt_val)`. When an error is returned, append `Diagnostic(lf.line, 1, C_EXEC_RECEIPT, f"{lf.ident}: {err}")`. Record `e_bound_by_suffix[S.suffix_of(lf.ident)] = (err is None and lf.fields.get("Execution state") == "performed")`.
       - For each `V-*` leaf whose `Observed evidence` is non-empty (empty remains owned by `IPD-S402` and `IPD-S404`), read the first non-empty field in `EVIDENCE_BINDING_FIELDS` and call `validation_evidence_error(obs_val, evidence_binding=binding_val, matching_e_bound=e_bound_by_suffix.get(S.suffix_of(lf.ident), True))`. When an error is returned, append `Diagnostic(lf.line, 1, C_VALID_EVIDENCE, f"{lf.ident}: {err}")`.
    4. `agent_workflows/ipd_lint.py::leaf_action_blocks` continues stopping at sub-fields, so adding or filling `- Action receipt:` or `- Evidence binding:` never changes `agent_workflows/ipd_lifecycle.py::frozen_region_digest`.
  - Action receipt: commit:1690ce611, agent_workflows/ipd_lint.py::exec_evidence_applies, agent_workflows/ipd_lint.py::check_checkpoint
  - Execution state: performed

- [x] E-03 Route `IPD-S409` and `IPD-S410` to bounded retry and add executor receipt guidance in `agent_workflows/runner_shared.py`
  - Depends on: E-02
  - Expected outcome: In `agent_workflows/runner_shared.py`:
    1. `agent_workflows/runner_shared.py::retryable_finalize_finding_codes` returns `frozenset({ipd_lint.C_EXEC_STATE, ipd_lint.C_VALID_STATE, ipd_lint.C_CROSS_STATE, ipd_lint.C_EXEC_RECEIPT, ipd_lint.C_VALID_EVIDENCE})`, keeping catch-all `ipd_lint.C_CHECKPOINT` (`IPD-S404`) strictly excluded per `F-17`.
    2. `agent_workflows/runner_shared.py::finalize_refusal_is_retryable` therefore classifies `pre-transition gate did NOT conform` refusals carrying `IPD-S409` and/or `IPD-S410` lines as `True`, honoring specification `76hik-sih74` Section 4.6 (`RETRY, then FAIL ITEM`).
    3. In `agent_workflows/runner_shared.py::build_prompt`, add pure-ASCII guidance strictly inside the one-off (`not is_reusable`) branch instructing executors to record `- Action receipt: <commit:<sha> | repo/path | cmd:...>` on each `E-*` item alongside `Execution state: performed` and concrete `Observed evidence:` (real command + exit status/output, diff, or concrete artifact/commit/evidence reference) on each `V-*` item before finalize, leaving standing reusable IPD prompts (`is_reusable=True`) and `agent_workflows/runner_shared.py::V_ITEM_REQUIRED_EVIDENCE_RULE` anchors untouched.
  - Action receipt: commit:1690ce611, agent_workflows/runner_shared.py::retryable_finalize_finding_codes, agent_workflows/runner_shared.py::build_prompt
  - Execution state: performed

### Task group 2: Behavioral tests and corpus verification

- [x] E-04 Add `tests/test_ipd_exec_evidence_checks.py` and update `tests/test_quick_pipeline_simulation.py`
  - Depends on: E-03
  - Expected outcome:
    1. `tests/test_quick_pipeline_simulation.py::_conforming_body` includes `  - Action receipt: src/app.py\n` when `performed=True` so dynamically scaffolded post-cutover plans in the quick-pipeline simulation pass the new `IPD-S409` check.
    2. `tests/test_ipd_exec_evidence_checks.py` (proposed) provides table-driven behavioral tests (case-first, mandatory `why` column, accumulate pattern, literal expected diagnostic codes per `GUIDING_PRINCIPLES.md` P16) covering:
       - `execution_receipt_error` and `parse_action_receipt_tokens` accepting valid commit SHAs, repo-relative paths, durable anchors, typed receipt/evidence/run/turn/command refs, git revision ranges inside `cmd:` (`cmd:git diff HEAD~1..HEAD`), `id10` IDs, digit-bearing `id6` IDs, and explicitly tagged `artifact:<id>`, while rejecting empty values, placeholders, bare prose/gibberish, 6-letter English words (`tested`, `manual`, `worked`), URLs or non-path slash prose (`read/write`, `3/3`), control chars, leading or embedded absolute POSIX/Windows paths (`commit:abc1234, /etc/passwd`, `commit:abc1234, C:\tmp\x.py`), and `..` path-traversal segments (`commit:abc1234, ../secret.txt`);
       - `validation_evidence_error` accepting concrete command outputs, exit codes, pytest summaries, unified diffs, concrete paths/anchors/commits/evidence IDs, and optional valid `Evidence binding:`, while rejecting gibberish (`"qqq gibberish, no receipt, no artifact, no command"`), bare placeholders (`"done, verified."`, `"looks good"`), 6-letter-word prose (`"manual check worked"`), invalid `Evidence binding:`, unredacted absolute home paths, and `matching_e_bound=False` (reporting concrete-evidence defects even when `matching_e_bound=False`);
       - `ipd_lint.lint_text` / `ipd_lint.lint_file(..., checkpoint="pre-transition")` emitting `"IPD-S409"` and `"IPD-S410"` on post-cutover plans (via explicit `- Date:`, tracked `state`, or clustered `20261230-...ipd.md` filename), emitting zero `IPD-S4xx` diagnostics on valid concrete receipts + evidence, grandfathering pre-cutover dated plans (`< 2026-12-30`), suppressing undated/unparseable fixtures, exempting orchestrators, supporting multi-line continuation receipts, and leaving `frozen_region_digest` unchanged when `- Action receipt:` and `- Evidence binding:` are added after begin;
       - `runner_shared.finalize_refusal_is_retryable` returning `True` for `IPD-S409` and `IPD-S410` pre-transition refusals while still returning `False` for non-retryable `IPD-S404` status/checkpoint mismatches, and `runner_shared.build_prompt` including the pure-ASCII `- Action receipt:` guidance on one-off plans while omitting it on standing reusable plans.
  - Action receipt: commit:1690ce611, tests/test_ipd_exec_evidence_checks.py, tests/test_quick_pipeline_simulation.py
  - Execution state: performed

- [x] E-05 Run targeted regression tests and empirically verify zero false positives on recent executed plans
  - Depends on: E-04
  - Expected outcome:
    1. Targeted pytest run over `tests/test_ipd_exec_evidence_checks.py`, `tests/test_ipd_lint.py`, `tests/test_ipd_schema.py`, `tests/test_finalize_sendback.py`, `tests/test_quick_pipeline_simulation.py`, `tests/test_ipd_exec_finding_codes.py`, `tests/test_driver_prompt_ascii.py`, and `tests/test_prompt_required_evidence.py` exits `0` with zero failures.
    2. A read-only Python check invoking `ipd_schema.validation_evidence_error` over every `V-*` leaf's `Observed evidence` across all child plans in `.aw/records/plans/executed/202612*.ipd.md` confirms zero false positives (`0` unexpected rejections).
  - Action receipt: commit:1690ce611, cmd:python3 -m pytest tests/test_ipd_exec_evidence_checks.py tests/test_ipd_lint.py tests/test_ipd_schema.py tests/test_finalize_sendback.py tests/test_quick_pipeline_simulation.py tests/test_ipd_exec_finding_codes.py tests/test_driver_prompt_ascii.py tests/test_prompt_required_evidence.py
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/ipd_lint.py::check_checkpoint` is pure (zero filesystem or git I/O) and is called by both `agent_workflows/ipd_lint.py::lint_text` and `agent_workflows/ipd_lint.py::lint_file`.
- Existing `IPD-S4xx` constants in `agent_workflows/ipd_lint.py` run through `C_ORCH_NOT_READY = "IPD-S408"`, so `"IPD-S409"` and `"IPD-S410"` are the next free codes in the state/checkpoint family.
- `agent_workflows/ipd_lint.py::FOLLOWABLE_CUTOVER_DATE` (`"20261108"`) and `agent_workflows/ipd_lint.py::_citation_anchor_applies` (`CITATION_ANCHOR_CUTOVER_DATE`) establish the pure authoring-date cutover convention for structural presence rules: explicit dates `< cutover` and undated/unparseable fixtures are suppressed (`IPD-M101`/`IPD-M104` own missing/malformed `Date`), while dates `>= cutover` (resolved via `doc.meta_fields["Date"]` or `agent_workflows/ipd_lint.py::_resolve_state_date`) are enforced.
- `agent_workflows/ipd_lifecycle.py::frozen_region_digest` uses `agent_workflows/ipd_lint.py::leaf_action_blocks`, which stops at indented `- Key: value` sub-fields, so adding or populating `- Action receipt:` or `- Evidence binding:` during execution never invalidates a begin receipt.
- `agent_workflows/runner_shared.py::retryable_finalize_finding_codes` explicitly excludes catch-all `C_CHECKPOINT` (`IPD-S404`, `F-17`); dedicated codes `IPD-S409` and `IPD-S410` allow safe retry routing without admitting unanswerable checkpoint errors.
- `agent_workflows/runner_shared.py::build_prompt` renders pure ASCII (`tests/test_driver_prompt_ascii.py`) and keeps standing reusable plan instructions (`is_reusable=True`, which forbid editing the standing file) strictly separate from one-off plan instructions (`is_reusable=False`).
- `GUIDING_PRINCIPLES.md` P15 requires checking for honest mistakes (missing receipts, placeholder/gibberish evidence, unsafe paths) with actionable remedies rather than anti-malice forgery machinery, and P16 prohibits code-pinning tests.

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `agent_workflows/run_evidence.py::IPD_EXEC_FINDING_CODES` | `IPD-EXEC-E-COMPLETE` and `IPD-EXEC-V-EVIDENCE` remain `UNBOUND_BY_DEPENDENCY` citing live backlog `98vek-hot86` because `agent_workflows/ipd_lint.py::check_checkpoint` checks only `Execution state == 'performed'`, `Result == 'pass'`, and non-empty `Observed evidence`. |
| F-02 | `tests/test_ipd_exec_finding_codes.py::IpdExecFindingCodesTests` (`test_binding_honesty_e05`) | A synthetic plan with `Execution state: performed`, no `E-*` receipt, and `Observed evidence: qqq gibberish, no receipt, no artifact, no command` currently emits zero `IPD-S40x` diagnostics. |
| F-03 | Empirical scan of `.aw/records/plans/executed/202612*.ipd.md` | Across all 1,577 `V-*` items in 373 December 2026 executed child plans, every real `Observed evidence` block contains at least one concrete command/exit/test-summary/diff or artifact/path/symbol/commit/evidence-ID signal (`0` misses). |
| F-04 | `agent_workflows/runner_shared.py::retryable_finalize_finding_codes` | Spec `76hik-sih74` Section 4.6 assigns `RETRY, then FAIL ITEM` to both `IPD-EXEC-E-COMPLETE` and `IPD-EXEC-V-EVIDENCE`, so new pre-transition refusal codes must be dedicated `IPD-S40x` codes added to `retryable_finalize_finding_codes()` rather than overloaded onto `IPD-S404`. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    Plan["Plan at pre-transition checkpoint"] --> Cutover{"Pre-cutover (< 2026-12-30), undated, or orchestrator?"}
    Cutover -- "Yes" --> Exempt["Exempt from IPD-S409 and IPD-S410"]
    Cutover -- "No" --> CheckE["ipd_schema.execution_receipt_error on each E-item"]
    CheckE --> EValid{"Valid action receipt or artifact binding?"}
    EValid -- "No" --> EmitS409["Emit IPD-S409 in ipd_lint.check_checkpoint"]
    EValid -- "Yes" --> CheckV["ipd_schema.validation_evidence_error on each V-item"]
    EmitS409 --> CheckV
    CheckV --> VValid{"Concrete evidence and matching E-item bound?"}
    VValid -- "No" --> EmitS410["Emit IPD-S410 in ipd_lint.check_checkpoint"]
    VValid -- "Yes" --> Pass["Pre-transition pure checks pass"]
    EmitS409 --> Retry["runner_shared.finalize_refusal_is_retryable returns True"]
    EmitS410 --> Retry
```

1. **Schema validators (`agent_workflows/ipd_schema.py`)**: add `ACTION_RECEIPT_FIELDS`, `EVIDENCE_BINDING_FIELDS`, `parse_action_receipt_tokens`, `execution_receipt_error`, and `validation_evidence_error` as pure stdlib functions with per-token path safety, unambiguous artifact-ID matching (`ID10_PATTERN` or digit-bearing `id6`), and home-path rejection.
2. **Pre-transition linter (`agent_workflows/ipd_lint.py`)**: add `C_EXEC_RECEIPT = "IPD-S409"`, `C_VALID_EVIDENCE = "IPD-S410"`, `EXEC_EVIDENCE_CUTOVER_DATE = "20261230"`, `exec_evidence_applies`, continuation support for receipt/binding sub-fields, `path` plumbing from `lint_text` into `check_checkpoint`, and enforcement at `checkpoint == "pre-transition"`.
3. **Runner retry routing and prompt guidance (`agent_workflows/runner_shared.py`)**: include `C_EXEC_RECEIPT` and `C_VALID_EVIDENCE` in `retryable_finalize_finding_codes()` and add pure-ASCII `- Action receipt:` and concrete `Observed evidence:` guidance to the one-off (`not is_reusable`) branch of `build_prompt`.
4. **Tests (`tests/test_ipd_exec_evidence_checks.py`, `tests/test_quick_pipeline_simulation.py`)**: add comprehensive table-driven unit and integration tests and update `_conforming_body` for post-cutover plans.

## Deferred / out of scope (with reason)

- Candidate-state git commit and path existence verification inside `agent_workflows/ipd_lifecycle.py::finalize_precheck` and scaffold emission of `Action receipt:` in `agent_workflows/ipd_authoring.py` (keeps this plan focused on pure schema/linter/retry logic).
  - Carrier: 99qaf-buc52
- Binding `IPD-EXEC-E-COMPLETE` and `IPD-EXEC-V-EVIDENCE` in `agent_workflows/run_evidence.py`, updating `tests/test_ipd_exec_finding_codes.py` and `tests/test_all_finding_codes_registry.py`, and amending specs `76hik-sih74`, `41tav-mey84`, and docs (must wait until both pure lint checks and candidate-state verification land so binding is strictly honest).
  - Carrier: 25moy-rex59
- Modifying the tracked `op: finalize` JSONL event schema or `LOADER_VERSION` in `agent_workflows/artifact_meta.py` (not requested by backlog `98vek-hot86`; structural `op: finalize` records already shipped via `20pic-dex34` / `34yef-mak44`).
  - Carrier-Declined: backlog `98vek-hot86` explicitly scopes follow-up enforcement to `ipd_lint.check_checkpoint` without changing the shipped `op: finalize` schema.

## Scope check

- Over-scope: none. Touches only `agent_workflows/ipd_schema.py`, `agent_workflows/ipd_lint.py`, `agent_workflows/runner_shared.py`, `tests/test_ipd_exec_evidence_checks.py`, and `tests/test_quick_pipeline_simulation.py` (5 declared `scope_paths`).
- Under-scope: none for Order 01. Candidate-state verification, scaffold updates, finding-code binding, and spec/doc sync are explicitly carried by sibling child plans `99qaf-buc52` and `25moy-rex59`.

## Required tests / validation

Run and paste actual output from:

1. `python3 -m pytest tests/test_ipd_exec_evidence_checks.py tests/test_ipd_lint.py tests/test_ipd_schema.py tests/test_finalize_sendback.py tests/test_quick_pipeline_simulation.py tests/test_ipd_exec_finding_codes.py tests/test_driver_prompt_ascii.py tests/test_prompt_required_evidence.py`
2. Read-only Python verification calling `ipd_schema.validation_evidence_error` across all `V-*` items in `.aw/records/plans/executed/202612*.ipd.md` child plans confirming `0` false positives.

## Spec / documentation sync

Spec `76hik-sih74`, spec `41tav-mey84`, `.aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md`, `.aw/system/workflows/assess/templates/ipd.md`, and `docs/artifact-lifecycles.md` are updated once all enforcement lands, in sibling child plan `25moy-rex59` (Order 03).

## Open questions

No open questions.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition; as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste actual pytest output for the table-driven `execution_receipt_error`, `parse_action_receipt_tokens`, and `validation_evidence_error` cases in `tests/test_ipd_exec_evidence_checks.py` proving acceptance of valid receipts, `cmd:git diff HEAD~1..HEAD`, `id10` / digit-bearing `id6` / `artifact:<id>`, and concrete evidence, and rejection of placeholders, gibberish (`"qqq gibberish, no receipt, no artifact, no command"`), bare 6-letter English words (`"tested"`, `"manual check worked"`), URLs or slash prose (`"read/write"`, `"3/3"`), control characters, leading or embedded absolute POSIX/Windows paths, `..` path-traversal segments, unredacted home paths, malformed `Evidence binding:`, and `matching_e_bound=False`.
  - Observed evidence: Ran `python3 -m pytest -o addopts="" -v tests/test_ipd_exec_evidence_checks.py` on commit:1690ce611 (exit 0): `tests/test_ipd_exec_evidence_checks.py::ActionReceiptValidatorTests::test_execution_receipt_table PASSED`, `tests/test_ipd_exec_evidence_checks.py::ValidationEvidenceValidatorTests::test_validation_evidence_table PASSED`, `6 passed in 0.38s`.
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Paste actual pytest output from `tests/test_ipd_exec_evidence_checks.py` proving `ipd_lint.lint_text` and `ipd_lint.lint_file(..., checkpoint="pre-transition")` emit `"IPD-S409"` and `"IPD-S410"` on post-cutover non-conforming plans (resolved from `- Date:`, tracked `state`, or clustered `20261230-...` filenames), pass on valid receipts and concrete evidence, grandfather plans dated before `2026-12-30`, suppress undated/unparseable fixtures, exempt orchestrators, parse multi-line continuation receipts, and preserve `frozen_region_digest`.
  - Observed evidence: Ran `python3 -m pytest -o addopts="" -v tests/test_ipd_exec_evidence_checks.py` on commit:1690ce611 (exit 0): `tests/test_ipd_exec_evidence_checks.py::PreTransitionLintEvidenceTests::test_pre_transition_enforcement_matrix PASSED`, `tests/test_ipd_exec_evidence_checks.py::PreTransitionLintEvidenceTests::test_lint_file_clustered_post_cutover_and_frozen_region_digest PASSED`, `6 passed in 0.38s`.
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Paste actual pytest output from `tests/test_ipd_exec_evidence_checks.py`, `tests/test_finalize_sendback.py`, `tests/test_driver_prompt_ascii.py`, and `tests/test_prompt_required_evidence.py` proving `runner_shared.retryable_finalize_finding_codes()` includes `IPD-S409` and `IPD-S410` (while excluding `IPD-S404`), `finalize_refusal_is_retryable` returns `True` for `IPD-S409`/`IPD-S410` pre-transition refusals and `False` for `IPD-S404` status/checkpoint mismatches, and `runner_shared.build_prompt` renders pure-ASCII `- Action receipt:` and concrete `Observed evidence:` guidance on one-off plans while omitting it on standing reusable plans.
  - Observed evidence: Ran `python3 -m pytest tests/test_ipd_exec_evidence_checks.py tests/test_finalize_sendback.py tests/test_driver_prompt_ascii.py tests/test_prompt_required_evidence.py` on commit:1690ce611 (exit 0): `81 passed in 5.69s` (plus verbose run confirming `RunnerRetryAndPromptGuidanceTests::test_retryable_codes_and_classifier_table PASSED` and `RunnerRetryAndPromptGuidanceTests::test_build_prompt_receipt_guidance_one_off_vs_reusable PASSED`).
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Paste actual `python3 -m pytest tests/test_ipd_exec_evidence_checks.py tests/test_quick_pipeline_simulation.py` output (exit 0) showing all table-driven checks and quick-pipeline simulation tests pass with zero failures.
  - Observed evidence: Ran `python3 -m pytest tests/test_ipd_exec_evidence_checks.py tests/test_quick_pipeline_simulation.py` on commit:1690ce611 (exit 0): `19 passed in 9.24s`.
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: Paste actual output of `python3 -m pytest tests/test_ipd_exec_evidence_checks.py tests/test_ipd_lint.py tests/test_ipd_schema.py tests/test_finalize_sendback.py tests/test_quick_pipeline_simulation.py tests/test_ipd_exec_finding_codes.py tests/test_driver_prompt_ascii.py tests/test_prompt_required_evidence.py` (exit 0) AND the read-only Python corpus check confirming `0` false positives across all December 2026 executed child plans' `V-*` `Observed evidence` blocks.
  - Observed evidence: Ran `python3 -m pytest tests/test_ipd_exec_evidence_checks.py tests/test_ipd_lint.py tests/test_ipd_schema.py tests/test_finalize_sendback.py tests/test_quick_pipeline_simulation.py tests/test_ipd_exec_finding_codes.py tests/test_driver_prompt_ascii.py tests/test_prompt_required_evidence.py` on commit:1690ce611 (exit 0): `221 passed in 19.19s` (`0 unlisted slow tests`). Read-only corpus check invoking `ipd_schema.validation_evidence_error` across `.aw/records/plans/executed/202612*.ipd.md` (exit 0): `Scanned 373 child plans (1577 V-items) in .aw/records/plans/executed/202612*.ipd.md: 0 false positives`.
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract (do not execute until status is `approved` or `auto-approved`):

1. **Open questions:** No open questions remain.
2. **Scope fence:** Declared `scope_paths` are `agent_workflows/ipd_schema.py`, `agent_workflows/ipd_lint.py`, `agent_workflows/runner_shared.py`, `tests/test_ipd_exec_evidence_checks.py`, and `tests/test_quick_pipeline_simulation.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize.
3. **Honesty rule:** Run every required validation command and paste the actual runner output in `Observed evidence:`; never claim un-run tests passed. Because this plan is dated `2026-12-30` and activates `IPD-S409` and `IPD-S410` on disk, populate `- Action receipt:` on every `E-*` item and concrete `Observed evidence:` on every `V-*` item before finalizing this plan itself.
4. **Path-scoped commits:** Commit only this plan's changed files via `aw commit 81poq-zav89 -- <paths>`. Never run `git add -A`, bare `git add`, or `git commit -a`, and never push without explicit human direction.
5. **Lifecycle transition:** After all `E-*` items are `performed` with valid `- Action receipt:` entries and all `V-*` items are `pass` with concrete `Observed evidence:`, run `aw ipd finalize 81poq-zav89 --actor <agent/model> --message "<summary>" --apply` (in a managed lane, commit product work and report completion so the driver runs finalize). Never hand-move this file with `git mv`.
