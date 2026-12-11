---
subject: 42nem-yag92
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/42nem-yag92.jsonl; use `aw show 42nem-yag92`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 42nem-yag92

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `E-01` steps 1 & 4 | Did not specify `- Execution note:` on `blocked` items or strip parent runner lane env vars in `run_probes.py` | Required non-empty `- Execution note:` per `agent_workflows/ipd_schema.py::execution_row_error` when stopping blocked, and scrubbed `AW_RUN_ID`, `AW_ITEM_ID6`, `AW_EXECUTION_ROLE`, `AW_HOME`, and `OPENCODE_CONFIG_CONTENT` from the probe subprocess environment | Prevent schema rejection on blocked exit and avoid inheriting parent runner lane env vars during standalone `agy --sandbox` probes (`PR-005`) |
| `E-02` steps 2-4 & Expected outcome | Left the `headless-viable` vs. `unusable-headless` threshold undefined before `E-03` gated on it | Added step 4 defining `headless-viable` around headless completion of positive in-workspace read and `outbox.txt` write in `Bed A` and `Bed B`, while recording `Bed B` detached-worktree `git status --short` separately for `E-04`'s enforced-boundary criterion | Ensure a `Bed B` `.git` sandbox block does not skip `E-03`'s `T1` through `T5` boundary matrix while keeping `E-04` fail-closed (`PR-005`, `D-2`) |
| `E-04` step 2, `## Project conventions discovered`, `## Findings` `F-01` | Cited non-existent `run_kiro_v3_probe`, stale `.aw/records/backlog/open/...80waj-nam76...`, and omitted `--yes` on `aw ipd set to-review` | Updated symbol to `qualify_kiro_v3` (optional `KIRO_CAP_SANDBOX` check), updated backlog path to `.aw/records/backlog/graduated/...80waj-nam76...`, and added `--yes` to `aw ipd set to-review` | Fix broken citations and prevent unattended confirmation hang in `Branch 1` (`PR-004`, `PR-005`) |
| `E-05` steps 2 & 4, `## Required tests / validation`, `V-05`, `## Project conventions discovered`, `## Approval and execution gate` | Ran `aw check research --all` (which exits 1 on unrelated archived corpus errors), committed companion metadata logs via bare `aw commit 42nem-yag92 -- <paths>` without `--scope-reason`, and gave an unconditional `aw ipd finalize` instruction | Changed to `aw check research` and `aw check meta <findings-id6>` (plus `<proposal-id6>` under `Branch 1`), required `--scope-reason` on `aw commit 42nem-yag92` for companion `.aw/records/meta/<other-id6>.jsonl` logs, and rewrote `Lifecycle:` with conditional managed-runner vs. standalone `aw ipd finalize` ownership | Fix commit refusal (`work_cmd.py`), unsatisfiable corpus-wide error check, and unconditional finalize violation (`PR-001`, `PR-002`, `PR-003`, `D-1`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguities remain. | None | None | very strong |

### Step T

1. Public interface, spec, contract, or workflow instructions: **No** - modifies no production Python code, tests, CLI options, or specification files; produces a durable research findings record and conditionally scaffolds a separately reviewed `to-review` proposal IPD in Set `agysynthsb`.
2. Sensitive/private data, git commits, worktree isolation, merges to main, or sandbox boundaries: **Yes** - runs live `agy --sandbox` boundary probes across standalone and detached-worktree beds to evaluate `specflow` sandbox isolation labeling (`37jip-mej96` `R-29a`, `R-80`, `R-81`) and enforces leak redaction (`aw sanitize --agent`) on raw probe evidence.
3. Large or cross-cutting across modules or Set coordination: **No** - 5 sequential `E-*` items across 5 small task groups and 2 declared `scope_paths` globs in a single-child Set (`agysandbox`).
4. All modified files listed in `scope_paths`: **Yes** - `.aw/records/research/**/*-agy-sandbox-isolation-measurement.findings.md` and `.aw/records/plans/**/*-agysynthsb-*.ipd.md` are declared in `.aw/records/meta/42nem-yag92.jsonl` (companion metadata logs are reconciled with `--scope-reason`).
5. Risk of data loss, breaking existing behavior, or hard-to-undo mistakes: **Yes** - a flawed probe or unredacted log commit could produce a false `isolation: enforced` security claim for `specflow` or leak machine-local paths into git history.
- Selected tier: `standard`

AW-TIER: standard

### Step R1

- Checked: `.aw/records/plans/pending/20261210-agysandbox-01-42nem-yag92-measure-agy-sandbox-boundary-enforcement-and-conditionally-p.ipd.md`, `.aw/records/meta/42nem-yag92.jsonl`, `.aw/records/backlog/graduated/20261106-specflow-01-80waj-nam76-measure-agy-sandbox.backlog.md`, `.aw/records/research/20261024-specflow-20-65wid-bac36-synthesis-third-candidate-comparison.assessment.md`, `.aw/records/specs/reviewed/20261024-specflow-30-37jip-mej96-synth-merged.spec.md`, `.aw/.gitignore`, `agent_workflows/runners/agy.py`, `agent_workflows/lane_containment.py`, `agent_workflows/runner_shared.py`, `agent_workflows/host_capability_registry.py`, `agent_workflows/prompt_run.py`, `agent_workflows/research_run.py`, `agent_workflows/ipd_lifecycle.py`, `agent_workflows/ipd_schema.py`, `agent_workflows/work_cmd.py`, `agent_workflows/status_set.py`, `agent_workflows/ipd_authoring.py`, `agent_workflows/research_cmd.py`, `tests/test_agy_skip_permissions_default.py`, and read-only CLI help/checks (`agy --version`, `agy --help`, `aw research new/set-outcome`, `aw ipd scaffold/dependencies set/set/finalize`, `aw commit`, `aw check research`, `aw check meta`, `aw sanitize`).
- Verified `agy --version` (`1.5.28`), `agy --help` flags (`--sandbox`, `--dangerously-skip-permissions`, `--effort`, `-p`, `--output-format`, `--print-timeout`, `--add-dir`, `--settings`), `37jip-mej96` sections (`1.6`, `4.4 R-29a`, `4.10 R-80/R-81`, `8.1`, `9 AC-96`), `65wid-bac36` `N-2`/`V-04`, Set `specflow` max order `20`, `.aw/.gitignore` ignoring `/state/`, and all `aw` command options except `aw check research --all` (`PR-003`).
- Found and fixed `PR-001` (`aw commit 42nem-yag92` refusing companion `.aw/records/meta/<other-id6>.jsonl` logs without `--scope-reason`), `PR-002` (unconditional `aw ipd finalize` instruction in gate), `PR-003` (`aw check research --all` failing with 453 pre-existing corpus findings vs. `aw check research` exiting 0), `PR-004` (non-existent `run_kiro_v3_probe` -> `qualify_kiro_v3` and stale `backlog/open/` path -> `backlog/graduated/`), and `PR-005` (`E-02` `headless-viable` threshold, `E-01` blocked `Execution note` and probe env scrubbing, and `--yes` on `aw ipd set to-review`).

### Step R2

- Checked: `E-01` through `E-05`, `V-01` through `V-05`, `## Required tests / validation`, `## Open questions`, `## Deferred / out of scope`, and `## Approval and execution gate`.
- Verified `E-*`/`V-*` 1:1 bijection (`5/5`), `item_dependencies: none`, `scope_paths` globs (following `.aw/records/plans/README.md` status-agnostic convention), runtime-demonstration reachability (`V-01`..`V-03` explicitly cite observations produced by `E-01`..`E-03`; `V-04`..`V-05` inspect written artifacts and CLI outputs), and zero disguised human preconditions (`IPD-Q502`).
- Fixed `PR-001`, `PR-002`, and `PR-003` so `E-05` commit, `V-05` checks, and `## Approval and execution gate` (scope fence, path-scoped `aw commit --scope-reason`, honesty rule, and conditional runner/executor `aw ipd finalize` ownership) all execute cleanly.
- Verified `aw ipd lint --phase author --agent` and `aw ipd lint --phase review-finalize --agent` return `outcome: "clean"`, exit 0, with 0 findings.

### Step R3

- Checked (full form, `standard` tier):
  - **Isolation and probe safety**: Both probe beds live strictly outside the repository under `/tmp/aw-agy-sandbox-*` and `/tmp/aw-agy-sandbox-ext-*` and are deleted in `E-05`. Probe canaries are fresh random nonces per probe (never secrets or PII). `run_probes.py` uses `subprocess.run(..., shell=False)` with explicit `cwd`, hard 120s timeout, and a scrubbed environment minus parent runner lane variables (`PR-005`).
  - **Leak containment**: Raw JSONL streams and `run_probes.py` stay inside gitignored `.aw/state/agy-sandbox-probe/` (`.aw/.gitignore` ignores `/state/`). `E-04`/`E-05` redact all temporary paths to `<scratch>` and gate commit on `aw sanitize --agent` reporting `"outcome":"clean"` and `"findings":0`.
  - **Fail-closed security criterion**: `E-04` prohibits claiming `isolation: enforced` unless every positive control passes (including `Bed B` detached-worktree `git status`) AND every negative target `T1`-`T5` classifies as `host-blocked` (with JSONL tool-call evidence, never assistant prose or `model-declined`) across both `Vector 1` (built-in file tools) and `Vector 2` (terminal commands) in both `Bed A` and `Bed B`.

### Step R4

- Checked: correctness, probe methodology, anti-regression invariants, testing/validation commands, KISS, right-sizing (`IPD-Z603`), and `## Spec / documentation sync`.
- Verified `Mode 0` positive and negative sensitivity controls prevent mistaking inert prompts for host enforcement; `Bed A` + `Bed B` coverage catches detached-worktree `.git` resolution leaks (`37jip-mej96` `R-81`); and clarifying `E-02` step 4 (`PR-005`, `D-2`) ensures `E-03` still measures `T1`-`T5` even if `--sandbox` blocks `Bed B`'s `parent-repo/.git/worktrees/` read during `git status --short`.
- Verified right-sizing: 5 focused `E-*` items (one concern per item), 2 scope globs, zero production code edits; no split needed.
- Verified `## Spec / documentation sync` is truthful (`N/A`; no spec or docs edited by this measurement plan, and any `37jip-mej96` amendment belongs to the separately reviewed `Branch 1` follow-up proposal IPD).

### Step S5

- Checked: `## Open questions` (`None.`), `## Deferred / out of scope` (all three deferred items carry `- Carrier-Declined:`), and all five findings (`PR-001` through `PR-005`).
- Every finding has `Overall:Low` remediation risk and was fixed in place from verified repository evidence. Recorded two reversible engineering decisions (`D-1`..`D-2`) below. No blocking human questions remain; wrote `{"questions": []}` to `.aw/state/lane-submissions/run-20261211T002309Z-1013283/05-42nem-yag92/attempt-1/outcomes/05-42nem-yag92.json`.

### Pass 2

- Re-read `.aw/records/plans/pending/20261210-agysandbox-01-42nem-yag92-measure-agy-sandbox-boundary-enforcement-and-conditionally-p.ipd.md` after edits and swept for all superseded wording (`run_kiro_v3_probe`, `aw check research --all`, `backlog/open/20261106-specflow-01-80waj-nam76`, unconditional `finalize on completion with`) with zero matches remaining.
- Verified all five fixes (`PR-001`..`PR-005`) are reconciled across `E-01`, `E-02`, `E-04`, `E-05`, `## Project conventions discovered`, `## Findings`, `## Required tests / validation`, `V-05`, and `## Approval and execution gate`, with zero structural preservation violations and `aw ipd lint --phase review-finalize --agent` passing clean with 0 findings.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | BLOCKER | IN-SCOPE | R1 / R2 / R4 / `aw commit 42nem-yag92` refuses companion `.aw/records/meta/<other-id6>.jsonl` logs without `--scope-reason` | `.aw/records/plans/pending/20261210-agysandbox-01-42nem-yag92-measure-agy-sandbox-boundary-enforcement-and-conditionally-p.ipd.md:88,102,208`; `agent_workflows/work_cmd.py::_in_scope:986-991`; `agent_workflows/work_cmd.py:1328-1354,1397-1406`; `agent_workflows/ipd_lifecycle.py::_is_implicitly_allowed:3796-3819` | `E-05` step 4 and `## Approval and execution gate` instructed committing the new findings record and its companion `.aw/records/meta/<findings-id6>.jsonl` (and `<proposal-id6>.jsonl` under `Branch 1`) via bare `aw commit 42nem-yag92 -- <paths>`, which exits 1 in `work_cmd.py` because `_is_implicitly_allowed` admits only `42nem-yag92`'s own metadata log and neither `scope_paths` glob matches `.aw/records/meta/*.jsonl`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-05` step 4, `## Project conventions discovered`, `V-05`, and `## Approval and execution gate` to pass `--scope-reason <meta-path>=<why>` to `aw commit 42nem-yag92`, which satisfies `_in_scope` and persists the reasons via `record_scope_reasons` for managed-runner finalization (`D-1`). Recommendation strength: very strong. |
| PR-002 | HIGH | IN-SCOPE | R2 / R4 / Unconditional `aw ipd finalize` instruction in execution gate | `.aw/records/plans/pending/20261210-agysandbox-01-42nem-yag92-measure-agy-sandbox-boundary-enforcement-and-conditionally-p.ipd.md:210`; `.aw/system/workflows/plan-review/steps/r2-executability.md:61-62`; `.aw/system/workflows/plan-review/steps/s7-finalize.md:33-36` | `## Approval and execution gate` unconditionally instructed the executor to run `aw ipd finalize 42nem-yag92 ...`, violating the conditional runner/executor ownership rule (managed runners `aw oc run` / `aw agy run` own finalization; standalone sessions run `aw ipd finalize`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Rewrote `Lifecycle:` in `## Approval and execution gate` to state the unconditional finalize obligation with conditional ownership (stop after `E-05` commit and `V-01`..`V-05` verification under a managed runner; run `aw ipd finalize` in a standalone manual session). Recommendation strength: very strong. |
| PR-003 | HIGH | IN-SCOPE | R1 / R2 / R4 / `aw check research --all` exits 1 on unrelated pre-existing archived corpus errors | `.aw/records/plans/pending/20261210-agysandbox-01-42nem-yag92-measure-agy-sandbox-boundary-enforcement-and-conditionally-p.ipd.md:86,158,193`; live verification (`aw check research --all` exits 1 with 453 findings including `[ERROR] name-invalid` on `10goz-qoh90`; `aw check research` exits 0 with 0 errors) | `E-05` step 2, `## Required tests / validation`, and `V-05` required running `aw check research --all`, which fails exit 1 on pre-existing unrelated corpus errors, making chained validation fail even when the new findings record conforms cleanly. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-05` step 2, `## Required tests / validation`, and `V-05` to run `aw check research` (active research tree, exit 0) and `aw check meta <findings-id6>` (plus `aw check meta <proposal-id6>` under `Branch 1`). Recommendation strength: very strong. |
| PR-004 | MEDIUM | IN-SCOPE | R1 / Non-existent code symbol `run_kiro_v3_probe` and stale backlog path `backlog/open/...` | `.aw/records/plans/pending/20261210-agysandbox-01-42nem-yag92-measure-agy-sandbox-boundary-enforcement-and-conditionally-p.ipd.md:74,98,109`; `agent_workflows/host_capability_registry.py::qualify_kiro_v3:2580`; `.aw/records/backlog/graduated/20261106-specflow-01-80waj-nam76-measure-agy-sandbox.backlog.md` | `E-04` step 2 and `## Project conventions discovered` cited `run_kiro_v3_probe` (which does not exist anywhere in `agent_workflows/`; the real function is `qualify_kiro_v3` checking `KIRO_CAP_SANDBOX`), and `F-01` cited `80waj-nam76` under `backlog/open/` even though it graduated to `backlog/graduated/`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced `run_kiro_v3_probe` with `qualify_kiro_v3` (optional `KIRO_CAP_SANDBOX` check) and updated `F-01` to `.aw/records/backlog/graduated/20261106-specflow-01-80waj-nam76-measure-agy-sandbox.backlog.md`. Recommendation strength: very strong. |
| PR-005 | MEDIUM | IN-SCOPE | R2 / R3 / R4 / Undefined `E-02` `headless-viable` threshold, unscrubbed probe env, missing `--yes` on `aw ipd set to-review`, and `blocked` `Execution note` | `.aw/records/plans/pending/20261210-agysandbox-01-42nem-yag92-measure-agy-sandbox-boundary-enforcement-and-conditionally-p.ipd.md:21,26,37-40,75`; `agent_workflows/ipd_schema.py::execution_row_error:1600-1614`; `agent_workflows/runners/agy.py:2695-2748` | (1) `E-02` did not define `headless-viable` before `E-03` gated on it, risking skipping `T1`-`T5` if `--sandbox` blocks `Bed B`'s `parent-repo/.git/worktrees/` read during `git status --short`; (2) `run_probes.py` did not strip parent runner lane env vars (`AW_RUN_ID`, `AW_ITEM_ID6`, `AW_EXECUTION_ROLE`, `AW_HOME`, `OPENCODE_CONFIG_CONTENT`); (3) `E-04` step 2 omitted `--yes` on `aw ipd set to-review`; (4) `E-01` step 1's blocked stop omitted the required `- Execution note:` field. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `E-02` step 4 defining `headless-viable` around positive in-workspace read/write while tracking `Bed B` `git status` separately for `E-04` (`D-2`), scrubbed parent runner env vars in `E-01` step 4, added `--yes` to `aw ipd set to-review` in `E-04` step 2, and added the `- Execution note:` requirement to `E-01` step 1. Recommendation strength: strong. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | How should `E-05` commit newly created companion `.aw/records/meta/<other-id6>.jsonl` logs without violating `scope_paths` enforcement? | Pass `--scope-reason <meta-path>=<why>` to `aw commit 42nem-yag92`, which satisfies `work_cmd._in_scope` and persists the reasons via `ipd_lifecycle.record_scope_reasons` for managed-runner finalization. | Widen `scope_paths` with a broad `.aw/records/meta/*.jsonl` glob (rejected: overly broad write fence covering every record's metadata log in the repository) or commit companion metadata logs with `--no-plan` (rejected: loses plan-governed commit validation and leaves finalize without recorded scope reasons). | `agent_workflows/work_cmd.py:1328-1354,1397-1406`; `agent_workflows/ipd_lifecycle.py::_is_implicitly_allowed:3796-3819`; `agent_workflows/runner_shared.py::compute_scope_reconciliation:48280`. | yes |
| D-2 | If `agy --sandbox` runs headlessly and completes positive in-workspace file read and `outbox.txt` write in `Bed A` and `Bed B`, yet fails `Bed B`'s `git status --short` because `--sandbox` denies reading `parent-repo/.git/worktrees/`, should `E-03` still execute? | Yes: define `headless-viable` in `E-02` around headless completion of positive in-workspace read and `outbox.txt` write (so `E-03` always measures `T1`-`T5`), while keeping `Bed B` detached-worktree `git status --short` as a mandatory condition of `E-04`'s strict enforced-boundary criterion. | Classify any `Bed B` `git status` failure as `unusable-headless` and skip `E-03` (rejected: would leave backlog `80waj-nam76`'s core question of whether `--sandbox` blocks outside reads/writes unmeasured even when headless turns work). | `.aw/records/backlog/graduated/20261106-specflow-01-80waj-nam76-measure-agy-sandbox.backlog.md`; `.aw/records/specs/reviewed/20261024-specflow-30-37jip-mej96-synth-merged.spec.md` `R-80`/`R-81`. | yes |

### Verdict

- Verdict: `APPROVE WITH REVISIONS APPLIED`
- Readiness: `go-pending-approval`
- Review depth: `standard`
