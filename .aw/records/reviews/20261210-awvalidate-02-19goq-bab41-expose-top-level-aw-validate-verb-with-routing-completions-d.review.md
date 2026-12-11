---
subject: 19goq-bab41
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/19goq-bab41.jsonl; use `aw show 19goq-bab41`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 19goq-bab41

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `E-02`, `## Project conventions discovered`, `## Findings`, `## Proposed changes`, `V-02`, `## Approval and execution gate` | Omitted `tests/test_shared_flag_honored.py::SECTION_1_3_EXEMPT_LEAVES` from `E-02` and `scope_paths` (9 paths) | Added `tests/test_shared_flag_honored.py` to `scope_paths` (10 paths) and required adding `"validate"` to `SECTION_1_3_EXEMPT_LEAVES` beside `"review"`, `"exec"`, and `"plan"` | Prevent guaranteed failure of `tests/test_shared_flag_honored.py` (`no_json_leaves == set(SECTION_1_3_EXEMPT_LEAVES.keys())`) (`PR-001`, `D-1`) |
| `E-03` step 1, `## Findings`, `V-03` | Named only the verb-first CLI section of `docs/cli-output-contract.md` and said to remove the `51yuf-boh78` deferral note without preserving the adjacent `28jiz-mif11` sentence | Named all three `docs/cli-output-contract.md` locations (Section 1.3 verbatim-forwarding exempt list, normalized-selector list, and verb-first CLI section with `--host <oc|agy|kiro|codex>`) and preserved the `28jiz-mif11` sentence | Keep Section 1.3 synchronized with `SECTION_1_3_EXEMPT_LEAVES` and avoid accidentally deleting the unrelated `28jiz-mif11` deferral note (`PR-001`, `PR-003`) |
| `E-04` step 1, `V-01` | Asserted zero run directories under `.aw/state/runs/` and omitted `aw validate all` / `aw validate reviews` status-selector refusal | Corrected the run-directory assertion to `.aw/records/runs/` (matching `runner_shared.py` and `tests/test_cli_verbs.py`) and added `aw validate all` / `aw validate reviews` refusal coverage (even with zero `to-review` items) | Fix vacuous false-positive run-dir path assertion and maintain end-to-end parity with Order 01 (`40cuq-xux97`) (`PR-002`, `PR-003`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguities remain. | None | None | very strong |

### Step T

1. Public interface, spec, contract, or workflow instructions: **Yes** - exposes the new top-level `aw validate` CLI command, extends `run_dispatch.VERB_ROUTES`, updates `command_surface.py`, `completion.py`, `tests/conformance_matrix.py`, `tests/test_shared_flag_honored.py`, `docs/cli-output-contract.md`, and `CHANGELOG.md`, and satisfies spec `12com-duv52` `R-15` and `AC-07`.
2. Sensitive/private data, git commits, worktree isolation, merges to main, or sandbox boundaries: **No** - thin CLI routing, surface declarations, completions, docs, and tests; worktree isolation, mutation safety, and locked integration live in Order 01 (`40cuq-xux97`).
3. Large or cross-cutting across modules or Set coordination: **Yes** - cross-cutting across 10 CLI/surface/completion/docs/test `scope_paths` in Set `awvalidate` (Order `02`, depending on Order `01` `40cuq-xux97` and coordinated by Order `00` `57ziq-baz71`).
4. All modified files listed in `scope_paths`: **Yes** - all 10 modified files (including newly added `tests/test_shared_flag_honored.py`) are declared in `.aw/records/meta/19goq-bab41.jsonl`.
5. Risk of data loss, breaking existing behavior, or hard-to-undo mistakes: **Yes** - missing surface or Section 1.3 exemption entries break repository conformance tests, and broken preflight forwarding could bypass Order 01's refusal contract or regress existing top-level runner verbs.
- Selected tier: `complex`

AW-TIER: complex

### Step R1

- Checked: `.aw/records/plans/pending/20261210-awvalidate-02-19goq-bab41-expose-top-level-aw-validate-verb-with-routing-completions-d.ipd.md`, `.aw/records/meta/19goq-bab41.jsonl`, `.aw/records/plans/pending/20261210-awvalidate-00-57ziq-baz71-coordinate-standalone-action-validate-and-top-level-aw-valid.ipd.md`, `.aw/records/plans/pending/20261210-awvalidate-01-40cuq-xux97-implement-standalone-action-validate-verify-execution-in-run.ipd.md`, `.aw/records/backlog/graduated/20261127-cliverbs-01-51yuf-boh78-standalone-validate-runner-action-and-aw-validate.backlog.md`, `.aw/records/specs/implemented/20261122-specnormsel-01-12com-duv52-normalized-selectors-show-and-verb-first-cli.spec.md`, `agent_workflows/run_dispatch.py`, `agent_workflows/cli.py`, `agent_workflows/command_surface.py`, `agent_workflows/completion.py`, `agent_workflows/runner_shared.py`, `agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, `agent_workflows/runners/kiro.py`, `agent_workflows/runners/codex.py`, `tests/conformance_matrix.py`, `tests/test_shared_flag_honored.py`, `tests/test_cli_verbs.py`, `tests/test_completion.py`, `tests/test_codex_cli_surface.py`, `tests/test_codex_profiles_dispatch.py`, `tests/test_kiro_integration.py`, `docs/cli-output-contract.md`, `docs/runner-profiles.md`, and `CHANGELOG.md`.
- Verified `cli._dispatch` already intercepts `VERB_ROUTES` pre-parse, `runner_profiles.STATE_NAMES` already contains `"validate"`, all four host `start` parsers require `selectors` (`nargs="+"`) so bare `aw validate` exits 2 before creating a run directory, and `docs/runner-profiles.md` already documents the `"validate"` state binding.
- Found and fixed `PR-001` (missing `tests/test_shared_flag_honored.py::SECTION_1_3_EXEMPT_LEAVES` entry and `scope_paths` declaration), `PR-002` (`.aw/state/runs/` -> `.aw/records/runs/` in `E-04` step 1), and `PR-003` (missing `docs/cli-output-contract.md` Section 1.3 and normalized-selector list updates, preserving the `28jiz-mif11` sentence, and adding `aw validate all`/`reviews` refusal parity with Order 01).

### Step R2

- Checked: `E-01` through `E-05`, `V-01` through `V-05`, `scope_paths`, `item_dependencies`, `## Required tests / validation`, `## Open questions`, `## Deferred / out of scope`, and `## Approval and execution gate`.
- Verified `E-*`/`V-*` 1:1 bijection (`5/5`), `item_dependencies: executed:40cuq-xux97`, runtime-demonstration reachability (all `V-*` items name concrete commands and modified symbols), zero disguised human preconditions (`IPD-Q502`), and conforming execution gate (scope fence, path-scoped `aw commit`, honesty rule, and conditional managed-runner vs. standalone `aw ipd finalize` ownership).
- Added `tests/test_shared_flag_honored.py` to `scope_paths` via `aw ipd scope add` and verified `aw ipd lint --phase review-finalize --agent` returns `outcome: "clean"`, exit 0, with 0 errors/warnings.

### Step R3

- Checked (full form, `complex` tier):
  - **No flag-override or privilege smuggling**: `run_dispatch.dispatch_verb` appends `"--action", "validate"` after `remaining`, so argparse's last-wins semantics prevents `--action execute` smuggling through `aw validate`.
  - **Fail-closed preflight before run creation**: Bare `aw validate`, status selectors (`all`, `reviews`), and non-executed or non-IPD targets exit 2 before creating any run directory under `.aw/records/runs/`.
  - **No `--agent` collision and no duplicate credential/flag handling**: Thin `add_help=False` + `argparse.REMAINDER` parser avoids `--agent` collision with OpenCode and peels only `--host` and `--as` via `peel_router_flags`.

### Step R4

- Checked: correctness, surface/conformance/completion parity, anti-regression invariants, testing/validation commands, KISS, right-sizing (`IPD-Z603`), and `## Spec / documentation sync`.
- Verified all conformance gates (`test_command_surface_declarations.py`, `test_agent_surface_conformance.py`, `test_shared_flag_honored.py`, `test_completion.py`, `test_docs_check.py`) will stay green in one atomic cutover after fixing `PR-001`..`PR-003`.
- Verified `E-01`..`E-05` conceptual density (5 cohesive items: routing+CLI -> declarations+exemptions+completions -> docs+changelog -> CLI/completion tests -> whole-Set sweep) and truthful `## Spec / documentation sync` (`docs/cli-output-contract.md`, `CHANGELOG.md`, `docs/runner-profiles.md` verified already current).

### Step R5

- Checked through all eight reviewer viewpoints by reference to `.aw/system/workflows/release-review/00-run-protocol.md#Review mindset: the eight reviewer personas`:
  - **QA / QC**: Caught `PR-001` (guaranteed `test_shared_flag_honored.py` red test on `SECTION_1_3_EXEMPT_LEAVES`) and `PR-002` (vacuous `.aw/state/runs/` assertion instead of `.aw/records/runs/`).
  - **Testing and regression**: Verified `tests/test_codex_cli_surface.py`, `tests/test_codex_profiles_dispatch.py`, and `tests/test_kiro_integration.py` iterate over `("review", "exec", "plan")` without negative assertions on `"validate"`, and aligned `E-04` refusal tests with Order 01's status-selector guard (`PR-003`).
  - **UI / UX**: Verified `aw validate --help` works without `default_runner`, completes host flags and `executed` status values, and keeps `docs/cli-output-contract.md` and `CHANGELOG.md` free of em/en dashes.
  - **Architect**: Verified single-source `VERB_ROUTES` dispatch, zero duplicate parser flags, and clean Order 01 / Order 02 scope separation.
  - **Software engineer**: Verified exact symbol names (`VERB_ROUTES`, `verb_route_help`, `peel_router_flags`, `_DESCRIPTIONS`, `MUTATION_EXEMPTION_REGISTRY`, `SECTION_1_3_EXEMPT_LEAVES`, `_attach_delegated_subtrees`, `_is_status_position`).
  - **Power user**: Verified `--host`, `--as`, normalized selectors (`-s executed`, `--priority`, `--not-status`, `--sid`), and `--prepare-only` forwarding across all four hosts.
  - **Novice**: Verified clear distinction between AI `/verify-execution` (`aw validate`) and deterministic local checks (`aw check` / `aw doctor`) in help and docs.
  - **Stakeholder**: Verified complete delivery of backlog `51yuf-boh78` and spec `12com-duv52` `R-15`/`AC-07` across Set `awvalidate`.

### Step R6

- Checked: 5 focused `E-*` items across 3 task groups and 10 `scope_paths`. Because top-level forwarded CLI verbs are enforced atomically by `test_command_surface_declarations.py`, `test_agent_surface_conformance.py`, `test_shared_flag_honored.py`, and `test_completion.py`, splitting Order 02 further would break the test suite mid-Set.
- Split-Recommended: no

### Step R7

- Checked: Set `awvalidate` (Order 00 orchestrator `57ziq-baz71`, Order 01 backend `40cuq-xux97`, Order 02 CLI/docs `19goq-bab41`).
- Verified `item_dependencies: executed:40cuq-xux97` matches `57ziq-baz71`'s child table, Order 01 and Order 02 `scope_paths` are strictly disjoint (10 + 10 = 20 distinct paths), Order 02's whole-Set `mypy` list covers all 7 Order-01 modules plus all 4 Order-02 `agent_workflows/` modules, and Order 02's refusal tests (`PR-002`, `PR-003`) align with Order 01's pre-`expand_selectors_fn` status-selector guard and `.aw/records/runs/` layout.

### Step S5

- Checked: `## Open questions` (`None.`), `## Deferred / out of scope` (both deferred items carry `- Carrier-Declined:`), and all three findings (`PR-001` through `PR-003`).
- Every finding has `Overall:Low` remediation risk and was fixed in place from verified repository evidence. Recorded one reversible engineering decision (`D-1`) below. No blocking human questions remain; wrote `{"questions": []}` to `.aw/state/lane-submissions/run-20261211T002309Z-1013283/03-19goq-bab41/attempt-1/outcomes/03-19goq-bab41.json`.

### Pass 2

- Performed Pass 2 after widening `scope_paths` via `aw ipd scope add 19goq-bab41 tests/test_shared_flag_honored.py` (`steps/s6-rereview.md`).
- Re-read `.aw/records/plans/pending/20261210-awvalidate-02-19goq-bab41-expose-top-level-aw-validate-verb-with-routing-completions-d.ipd.md` and swept superseded wording (`.aw/state/runs/`, `9 work \`scope_paths\``) with zero matches remaining.
- Verified all three fixes (`PR-001`..`PR-003`) are reconciled across `E-02`, `E-03`, `E-04`, `## Project conventions discovered`, `## Findings`, `## Proposed changes`, `V-01`..`V-03`, and `## Approval and execution gate`, with zero structural preservation violations and `aw ipd lint --phase review-finalize --agent` passing clean with 0 errors/warnings.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | BLOCKER | UNDER-SCOPE | R1 / R2 / R4 / Missing `tests/test_shared_flag_honored.py::SECTION_1_3_EXEMPT_LEAVES` entry and `scope_paths` declaration | `.aw/records/plans/pending/20261210-awvalidate-02-19goq-bab41-expose-top-level-aw-validate-verb-with-routing-completions-d.ipd.md:40-48,141,164`; `.aw/records/meta/19goq-bab41.jsonl`; `tests/test_shared_flag_honored.py::SECTION_1_3_EXEMPT_LEAVES:69-74,350-353`; `docs/cli-output-contract.md:116-127` | `p_validate` is registered without `parents=[common]` (so it has no `--json` flag, matching `review`, `exec`, and `plan`). `tests/test_shared_flag_honored.py:350` asserts exact equality `no_json_leaves == set(SECTION_1_3_EXEMPT_LEAVES.keys())`, so omitting `"validate"` from `SECTION_1_3_EXEMPT_LEAVES` (and `tests/test_shared_flag_honored.py` from `scope_paths`) causes `tests/test_shared_flag_honored.py` (required by `V-02` and `E-05`/`V-05`) to fail with `Extra without --json: {'validate'}`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `tests/test_shared_flag_honored.py` to `scope_paths` via `aw ipd scope add` (`D-1`), updated `E-02`, `## Project conventions discovered`, `## Findings`, `## Proposed changes`, `V-02`, and `## Approval and execution gate` to add `"validate"` to `SECTION_1_3_EXEMPT_LEAVES`, and updated `E-03`/`V-03` to include `docs/cli-output-contract.md` Section 1.3. Recommendation strength: very strong. |
| PR-002 | MEDIUM | IN-SCOPE | R1 / R4 / Wrong run-directory path `.aw/state/runs/` in `E-04` refusal assertion | `.aw/records/plans/pending/20261210-awvalidate-02-19goq-bab41-expose-top-level-aw-validate-verb-with-routing-completions-d.ipd.md:65`; `agent_workflows/runner_shared.py:467,32274`; `tests/test_cli_verbs.py:316,488` | `E-04` step 1 asserted that refused `aw validate` calls create zero run directories under `.aw/state/runs/`, whereas `runner_shared` creates run directories under `.aw/records/runs/` (`tests/test_cli_verbs.py:488`), making the `.aw/state/runs/` assertion vacuous. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-04` step 1 and `V-01` to assert zero run directories created under `.aw/records/runs/`. Recommendation strength: very strong. |
| PR-003 | MEDIUM | IN-SCOPE | R1 / R4 / R7 / Incomplete `docs/cli-output-contract.md` targets (`Section 1.3`, normalized-selector list, `28jiz-mif11` preservation) and status-selector refusal parity with Order 01 | `.aw/records/plans/pending/20261210-awvalidate-02-19goq-bab41-expose-top-level-aw-validate-verb-with-routing-completions-d.ipd.md:51,65`; `docs/cli-output-contract.md:127,668-669,759,775-778`; `.aw/records/plans/pending/20261210-awvalidate-01-40cuq-xux97-implement-standalone-action-validate-verify-execution-in-run.ipd.md:31,80` | (1) `E-03` step 1 did not list all three `docs/cli-output-contract.md` locations mentioning `review`/`exec`/`plan` (Section 1.3, normalized-selector list, verb-first CLI section with `--host <oc|agy|kiro|codex>`) and did not guard against deleting the adjacent `28jiz-mif11` sentence sitting in the same bullet as the `51yuf-boh78` deferral; (2) `E-04` step 1 omitted `aw validate all` / `aw validate reviews` refusal coverage matching Order 01's pre-`expand_selectors_fn` guard. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-03` step 1, `## Findings`, and `V-03` to name all three `docs/cli-output-contract.md` locations and preserve the `28jiz-mif11` sentence, and added `aw validate all` / `aw validate reviews` refusal coverage (including zero `to-review` items) to `E-04` step 1 and `V-01`. Recommendation strength: very strong. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | Should `tests/test_shared_flag_honored.py` be added to `19goq-bab41`'s `scope_paths` (making 10 work `scope_paths`) or left outside the fence for finalize `--scope-reason`? | Add `tests/test_shared_flag_honored.py` to `scope_paths` via `aw ipd scope add 19goq-bab41` before approval and update the `Cohesion rationale` (9 -> 10 paths). | Leave `tests/test_shared_flag_honored.py` out of `scope_paths` and rely on `--scope-reason` at execution time (rejected: the edit is 100% certain before execution begins, so declaring it truthfully in `scope_paths` prevents an unnecessary out-of-scope commit refusal). | `tests/test_shared_flag_honored.py::SECTION_1_3_EXEMPT_LEAVES:69-74,350-353`; `agent_workflows/work_cmd.py:1328-1354`. | yes |

### Verdict

- Verdict: `APPROVE WITH REVISIONS APPLIED`
- Readiness: `go-pending-approval`
- Review depth: `complex`
