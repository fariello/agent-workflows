---
subject: 39zuj-qah75
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/39zuj-qah75.jsonl; use `aw show 39zuj-qah75`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 39zuj-qah75

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal` | Single 69-word sentence omitting `96kuv-bif43`'s current `implementing` status and using unexpanded `CLI` | Two direct active sentences expanding `Command-Line Interface (CLI)` on first use and citing `96kuv-bif43` (approved 2026-10-25; currently `implementing`) | Technical writing reqs 1, 2, 8 (`PR-005`) |
| `E-01`, `E-02`, `E-03`, `V-01`, `V-02` | Left `p_ipd_scaffold`'s `--plan-role` and `--order` as `required=True` and omitted `--scope` alias on `p_ipd_scaffold`, breaking `aw ipd scaffold --quick` alias parity | Relaxed `--plan-role` and `--order` to `default=None` on `p_ipd_scaffold`, added `--scope` alias, preserved exact exit-2 non-quick refusals in `run_scaffold`, and defaulted quick mode to `plan_role="child"` and `_next_free_child_order` | Achieve true `aw ipd scaffold --quick` alias parity without breaking `test_usage_refusal_agent_record.py` (`PR-001`) |
| `E-01` items 3-4, `E-03` items 3-4, `V-01`, `V-03` | Did not order `evaluate_creation_admission` ahead of `S.canonical_scope_paths`, did not refuse `--attended`/`--main-checkout` on `scaffold --quick`, and omitted `releases.resolve_release` validation and `"-"` clearing for explicit `--blocks-release` | Ordered `evaluate_creation_admission` before `S.canonical_scope_paths` and allocation, refused `--attended`/`--main-checkout` in quick mode, validated explicit `--blocks-release` via `releases.resolve_release`, cleared on `"-"`, and passed `existing_blocks_release` to `decide_gate_default` | Close creation-time bypasses and align `--blocks-release` with `backlog.run_new` (`PR-002`) |
| `E-01` items 1-2, `E-02` item 3, `E-04`, `## Required tests / validation`, `V-02`, `V-04` | Left `command="ipd scaffold"` / `actor={"tool": "aw ipd scaffold"}` hardcoded, left `_next_free_child_order` scope/empty-repo behavior vague, omitted `exit_contract=(0, 1, 2)` and zero-dash help rule, and omitted six CLI conformance test suites from `E-04` | Parameterized `"ipd quick"` command/verb/actor, scanned all dispositions in `_next_free_child_order` under `ephemeral_if_uninitialized()`, set `exit_contract=(0, 1, 2)` and zero em/en dashes in help text, and named all six CLI conformance suites explicitly | Satisfy `--agent`/`--json` contract and tree-wide CLI conformance gates (`PR-003`) |
| `E-04` item 4, `## Scope check`, `V-04`, `## Approval and execution gate` | Unconditionally instructed executor to run `aw ipd begin` and `aw ipd finalize`, omitted `Open questions:` clause and `git status --short`, and used mixed `Scope-Paths` casing | Added `Open questions: none open on this plan.`, conditional managed-runner vs standalone lifecycle ownership (`C-8`), `git status --short` verification, and consistent `scope_paths` casing | Satisfy R2 / S7 execution-gate contract (`PR-004`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguities remain. | None | None | very strong |

### Step T

1. Public interface, spec, contract, or workflow instructions: **Yes** - adds new public CLI subcommand `aw ipd quick`, adds `--quick`, `--blocks-release`, and `--scope` alias to `aw ipd scaffold`, relaxes parser `required=True` on `p_ipd_scaffold` `--plan-role` and `--order` (enforced in `run_scaffold` for non-quick calls), and registers `ipd quick` in `command_surface.COMMAND_INVENTORY`.
2. Sensitive/private data, git commits, worktree isolation, merges to main, or sandbox boundaries: **No** - edits authoring, CLI parser, and command-surface modules only (though it calls `quick_pipeline.evaluate_creation_admission` to refuse quick plans targeting `quickpipe.excluded_paths` guarded modules).
3. Large or cross-cutting across modules or Set coordination: **Yes** - Order 02 of six-child Set `qpipe` (`80sud-kik75`, depends on `executed:90bof-xow27`, prerequisite for Orders 03, 04, and 05), spanning `ipd_authoring.py`, `cli.py`, `command_surface.py`, and `tests/test_ipd_quick_cli.py`, and policed by six tree-wide CLI conformance test suites.
4. All modified files listed in `scope_paths`: **Yes** - all 4 files (`agent_workflows/ipd_authoring.py`, `agent_workflows/cli.py`, `agent_workflows/command_surface.py`, `tests/test_ipd_quick_cli.py`) are declared in `.aw/records/meta/39zuj-qah75.jsonl`.
5. Risk of data loss, breaking existing behavior, or hard-to-undo mistakes: **Yes** - regressions in `run_scaffold`, `p_ipd_scaffold`, or `COMMAND_INVENTORY` could break existing `aw ipd scaffold` callers/tests or allow ungated/disqualified quick plans to be created.
- Selected tier: `complex`

AW-TIER: complex

### Step R1

- Checked: `.aw/records/plans/pending/20261211-qpipe-02-39zuj-qah75-add-aw-ipd-quick-cli-entry-point-scaffold-quick-alias-and-re.ipd.md`, `.aw/records/meta/39zuj-qah75.jsonl`, `.aw/records/specs/implementing/20261023-quickpipe-01-96kuv-bif43-quick-pipeline-small-changes.spec.md`, reviewed Order 01 (`90bof-xow27`), sibling Set `qpipe` plans (`80sud-kik75`, `29mem-vag24`, `21wid-qam78`), `agent_workflows/ipd_authoring.py` (`_refuse_scaffold:400-408`, `_setid_length_guard:422-462`, `run_scaffold:465-1082`), `agent_workflows/cli.py` (`p_ipd_scaffold:2756-2861`, dispatch `ipd_cmd == "scaffold":30057-30060`), `agent_workflows/command_surface.py` (`ipd scaffold:1205-1229`), `agent_workflows/backlog.py` (`decide_gate_default:987-1060`, `run_new:1254-1277`), and tree-wide CLI conformance suites (`tests/test_command_surface_declarations.py`, `tests/test_exit_contract_conformance.py`, `tests/test_shared_flag_honored.py`, `tests/test_flag_surface_uniformity.py`, `tests/test_usage_refusal_agent_record.py`, `tests/test_completion.py`).
- Found and fixed `PR-001` (`p_ipd_scaffold` `required=True` on `--plan-role`/`--order` and missing `--scope` alias), `PR-002` (creation-admission ordering ahead of `S.canonical_scope_paths`, `--attended`/`--main-checkout` quick refusal, and explicit `--blocks-release` validation/clearing), `PR-003` (parameterized `"ipd quick"` command/actor, `_next_free_child_order` scope, and all six CLI conformance suites), `PR-004` (execution gate), and `PR-005` (goal concision and `]` glob test alignment with `90bof-xow27`).

### Step R2

- Checked: `E-01`..`E-04`, `V-01`..`V-04`, `scope_paths`, `item_dependencies: executed:90bof-xow27`, `## Required tests / validation`, `## Open questions`, `## Deferred / out of scope`, and `## Approval and execution gate`.
- Verified `E-*`/`V-*` 1:1 bijection (`4/4`), qualified `96kuv-bif43` citations across `E-*` and `V-*`, zero hardcoded test or live-artifact counts as `V-*` bars, zero disguised human preconditions (`IPD-Q502`), valid `- Carrier:` links on all four deferred items, and runtime-demonstration reachability for all four `V-*` items.
- Found and fixed `PR-004` (`## Approval and execution gate` unconditional `aw ipd begin` / `aw ipd finalize` and missing `Open questions:` clause).
- Verified `aw ipd lint --phase author --agent` (pre-edit) and `aw ipd lint --phase review-finalize --agent` (post-edit) both exited `0` (`clean`, 0 findings).

### Step R3

- Checked (full form, `complex` tier):
  - **Fail-closed creation admission (`PR-002`)**: running `quick_pipeline.evaluate_creation_admission` and rejecting `--plan-role orchestrator`, `--attended`, and `--main-checkout` BEFORE `S.canonical_scope_paths`, ID allocation, or any disk write guarantees zero leaked files or minted IDs on refusal and prevents bypassing Section 3.2 rules via `aw ipd scaffold --quick`.
  - **Release-gate integrity (`PR-002`)**: explicit `--blocks-release` values (other than `-`) are validated with `releases.resolve_release` before writing, preventing dangling release gates, while `backlog.decide_gate_default` remains the single authority for defaulting bug gates.
  - **Attestation boundary (`96kuv-bif43 R-07`, `AC-05`)**: quick plans always initialize to `status: draft` with `pipeline: quick` and never write `approved` or human `approval`.
  - **Leak and commit hygiene**: `E-04` runs `aw sanitize --agent`, checks `git status --short` and `git diff --name-only`, and commits path-scoped via `aw commit 39zuj-qah75 -- <paths>`.

### Step R4

- Checked: correctness, single shared authoring path for `aw ipd quick` and `aw ipd scaffold --quick`, anti-regression preservation of non-quick `aw ipd scaffold` refusals (`test_usage_refusal_agent_record.py`), machine-output conformance (`test_shared_flag_honored.py`, `test_command_surface_declarations.py`, `test_exit_contract_conformance.py`, `test_flag_surface_uniformity.py`, `test_completion.py`), right-sizing (4 focused E-items, 1 task group, 4 `scope_paths`), and `## Spec / documentation sync` (user docs assigned to sibling `29mem-vag24`).
- Found and fixed `PR-001`, `PR-002`, `PR-003`, `PR-004`, and `PR-005`.

### Step R5

- Checked through all eight reviewer viewpoints by reference to `.aw/system/workflows/release-review/00-run-protocol.md#Review mindset: the eight reviewer personas`:
  - **QA / QC**: caught `PR-001` (`p_ipd_scaffold` `required=True` blocking `aw ipd scaffold --quick` without `--order`) and `PR-002` (`S.canonical_scope_paths` preemption and `--attended` bypass on `scaffold --quick`).
  - **Testing and regression**: caught `PR-003` (naming all six tree-wide CLI conformance suites and preserving `test_usage_refusal_agent_record.py`'s `scaffold_unreachable_missing_order`).
  - **UI / UX**: verified `cmd == "ipd quick"` in `--agent`/`--json` outputs, plain-hyphen zero-dash CLI help text, and explicit rule + offending path in creation refusals.
  - **Architect**: verified single shared authoring path (`run_quick` -> `run_scaffold`), single `decide_gate_default` authority, and `_next_free_child_order` scanning all dispositions.
  - **Software engineer**: aligned explicit `--blocks-release` validation with `backlog.run_new` (`releases.resolve_release`) and `existing_blocks_release` preservation.
  - **Power user**: verified both `aw ipd quick` and `aw ipd scaffold --quick` accept `--scope` / `--scope-paths`, optional `--order`, and `--blocks-release -` opt-out cleanly.
  - **Novice**: split `## Goal` into concise active sentences and aligned `## Project conventions` with actual code (`PR-005`).
  - **Stakeholder**: verified full delivery of `96kuv-bif43 R-02`, `R-11` (creation half), `R-12`, `AC-01`, `AC-02`, and `AC-08` (creation half) cleanly separated from Part 2 and `OQ-03`.

### Step R6

- Checked: `E-01`..`E-04` conceptual density, 4 `scope_paths`, and Set `qpipe` partitioning. Order 02 is a clean, self-contained CLI authoring layer building directly on reviewed Order 01 (`90bof-xow27`).
- Split-Recommended: no

### Step R7

- Checked: Set `qpipe` orchestrator `80sud-kik75`, reviewed Order 01 (`90bof-xow27`), and sibling Orders 03 (`29mem-vag24`) and 05 (`21wid-qam78`).
- Verified `item_dependencies: executed:90bof-xow27`, exact alignment with `90bof-xow27`'s `quick_pipeline.evaluate_creation_admission(scope_paths, excluded_paths)` (including `]` glob rejection) and `config.quickpipe_excluded_paths(repo_root)`, and clean handoff to `29mem-vag24` (bug release-gate check and Part 1 docs).

### Step S5

- Checked: `## Open questions` (`No open questions.`), `## Deferred / out of scope` (every deferred item carries a valid `- Carrier:`), and all five findings (`PR-001`..`PR-005`).
- Every finding has `Overall:Low` remediation risk and was fixed in place from verified repository evidence. Recorded two reversible engineering decisions (`D-1`, `D-2`) below. Zero blocking human questions remain; wrote `{"questions": []}` to `.aw/state/lane-submissions/run-20261211T151251Z-3367265/04-39zuj-qah75/attempt-1/outcomes/04-39zuj-qah75.json`.

### Step S6

- No `E-*`/`V-*` items were added or removed, `scope_paths` and `item_dependencies` did not change, and no new ambiguities were introduced; re-read all revised sections and confirmed `aw ipd lint --phase review-finalize --agent` exits `0` (`clean`, 0 findings).

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | R1 (References) & R4 (CLI alias parity) | `.aw/records/plans/pending/20261211-qpipe-02-39zuj-qah75-add-aw-ipd-quick-cli-entry-point-scaffold-quick-alias-and-re.ipd.md:20-36`; `agent_workflows/cli.py:2766-2792,2831-2837`; `tests/test_usage_refusal_agent_record.py:1001-1005` | `p_ipd_scaffold` sets `required=True` on `--plan-role`/`--kind` and `--order` and lacks `--scope` as an alias of `--scope-paths`; leaving those parser constraints unchanged breaks `aw ipd scaffold --quick` alias parity with `aw ipd quick` (`96kuv-bif43` OQ-01). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01`, `E-02`, `E-03`, `V-01`, and `V-02` to relax `--plan-role` and `--order` to `default=None` on `p_ipd_scaffold`, add `--scope` alias, preserve exact exit-2 refusals in `run_scaffold` when `quick=False`, and default quick mode to `plan_role="child"` and `_next_free_child_order` (`D-1`). Recommendation strength: very strong. |
| PR-002 | HIGH | IN-SCOPE | R3 (Security) & R4 (Correctness) | `.aw/records/plans/pending/20261211-qpipe-02-39zuj-qah75-add-aw-ipd-quick-cli-entry-point-scaffold-quick-alias-and-re.ipd.md:23-24`; `agent_workflows/ipd_authoring.py:678-724`; `agent_workflows/backlog.py:1035-1060,1254-1277` | `E-01` did not order `evaluate_creation_admission` ahead of `S.canonical_scope_paths` (which preempts empty-scope diagnostics and accepts bounded globs/`grandfathered`), did not refuse `--attended`/`--main-checkout` on `aw ipd scaffold --quick` (Section 3.2 rule 3), and omitted `releases.resolve_release` validation and `"-"` clearing for explicit `--blocks-release` (where `decide_gate_default` returns `(None, None)`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01`, `E-03`, `V-01`, and `V-03` to run `evaluate_creation_admission` before `S.canonical_scope_paths` and allocation, refuse `--attended`/`--main-checkout` in quick mode, validate explicit non-`"-"` `--blocks-release` via `releases.resolve_release`, clear on `"-"`, and pass `existing_blocks_release` into `decide_gate_default` (`D-2`). Recommendation strength: very strong. |
| PR-003 | HIGH | IN-SCOPE | R1 (References) & R4 (CLI conformance) | `.aw/records/plans/pending/20261211-qpipe-02-39zuj-qah75-add-aw-ipd-quick-cli-entry-point-scaffold-quick-alias-and-re.ipd.md:21,25,33,48,135`; `agent_workflows/ipd_authoring.py:405,549,780,794,886,940,1022,1054,1070`; `agent_workflows/command_surface.py:1205-1229`; `tests/test_shared_flag_honored.py:290-334` | `ipd_authoring.py` hardcodes `command="ipd scaffold"` and `actor={"tool": "aw ipd scaffold"}` across refusals, results, and `artifact_meta.create`; `_next_free_child_order` did not specify scanning all dispositions or empty-repo behavior; `E-02` omitted `exit_contract=(0, 1, 2)` and zero-dash help text; and `E-04`/`V-02` omitted naming the six CLI conformance test suites. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Parameterized command/verb/actor for `"ipd quick"` vs `"ipd scaffold"` in `E-01`, required all-disposition scanning with `ephemeral_if_uninitialized()` in `_next_free_child_order`, specified `exit_contract=(0, 1, 2)` and zero em/en dashes in `E-02`, and named all six CLI conformance suites in `E-04`, `## Required tests / validation`, `V-02`, and `V-04`. Recommendation strength: very strong. |
| PR-004 | MEDIUM | IN-SCOPE | R2 (Executability / G) & S7 (Execution gate) | `.aw/records/plans/pending/20261211-qpipe-02-39zuj-qah75-add-aw-ipd-quick-cli-entry-point-scaffold-quick-alias-and-re.ipd.md:51,145,154`; `.aw/system/workflows/plan-review/steps/r2-executability.md:59-62`; `.aw/system/workflows/plan-review/steps/s7-finalize.md:31-36` | `## Approval and execution gate` unconditionally instructed the executor to run `aw ipd begin` and `aw ipd finalize` (ignoring managed runner lane ownership where `C-8` forbids worker-role `begin`/`finalize`) and omitted `Open questions:`; `E-04` omitted `git status --short` and mixed `Scope-Paths` casing. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `Open questions: none open on this plan.` and conditional managed-runner vs standalone lifecycle ownership (`C-8`) in `## Approval and execution gate`, added `git status --short` to `E-04`/`V-04`, and standardized `scope_paths` casing. Recommendation strength: very strong. |
| PR-005 | LOW | IN-SCOPE | P (Proofreading / Tech Writing Reqs 1, 2, 8) & R7 (Cross-plan) | `.aw/records/plans/pending/20261211-qpipe-02-39zuj-qah75-add-aw-ipd-quick-cli-entry-point-scaffold-quick-alias-and-re.ipd.md:12,41`; reviewed `90bof-xow27:37-38` | `## Goal` was a single 69-word sentence with unexpanded `CLI` and omitted `96kuv-bif43`'s current `implementing` status; `E-03` item 3 omitted `]` from the glob metacharacters matching reviewed `90bof-xow27`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Split `## Goal` into two active sentences expanding `Command-Line Interface (CLI)` and citing `96kuv-bif43` (`implementing`), and aligned `E-03` item 3 with `]` glob rejection and `TODO`/`grandfathered` checks. Recommendation strength: strong. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | How should `p_ipd_scaffold` support `aw ipd scaffold --quick` without `--order` or `--kind` while preserving non-quick `aw ipd scaffold` refusals? | Change `--plan-role`/`--kind` and `--order` on `p_ipd_scaffold` from `required=True` to `default=None` (and add `--scope` alias), enforce them in `run_scaffold` with the exact existing exit-2 messages when `quick=False`, and default to `plan_role="child"` plus `_next_free_child_order` when `quick=True`. | Keep `required=True` on `p_ipd_scaffold` (rejected: makes `aw ipd scaffold --quick` fail at argparse unless the user supplies `--kind child --order N`, breaking OQ-01 alias parity with `aw ipd quick`). | `agent_workflows/cli.py:2766-2792`; `agent_workflows/ipd_authoring.py:479-493`; `tests/test_usage_refusal_agent_record.py:996-1005`. | yes |
| D-2 | How should `run_scaffold` handle explicit `--blocks-release` alongside `backlog.decide_gate_default`? | Validate any explicit non-`"-"` `--blocks-release` value via `releases.resolve_release(repo_root, br)` (refusing with exit 2 if unresolved, matching `backlog.run_new`), clear `blocks_release` to `None` when `"-"` is given, and invoke `decide_gate_default(..., existing_blocks_release=blocks_release)` in quick mode. | Pass explicit `--blocks-release` straight through without resolution check or rely on `decide_gate_default` to return it (rejected: `decide_gate_default` returns `(None, None)` whenever `explicit_blocks_release is not None`, and unvalidated explicit values would write dangling release gates). | `agent_workflows/backlog.py::decide_gate_default:1035-1060`; `agent_workflows/backlog.py::run_new:1254-1277`. | yes |

### Verdict

- Verdict: `APPROVE WITH REVISIONS APPLIED`
- Readiness: `go-pending-approval`
- Review depth: `complex`
