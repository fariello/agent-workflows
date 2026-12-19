---
subject: 23qup-qot76
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/23qup-qot76.jsonl; use `aw show 23qup-qot76`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 23qup-qot76

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal`, `E-01`, `E-03`, `E-04`, `## Project conventions`, `## Proposed changes`, `## Deferred`, `## Scope check`, `## Required tests`, `V-03`, `V-04` | Covered only `oc`, `agy`, and `kiro`; omitted `codex` (`codex.main_prompt`), `tests/test_codex_runipd.py`, and `tests/test_codex_workflows_parity.py` | Covers all four hosts (`oc`, `agy`, `kiro`, `codex`), adds `tests/test_codex_runipd.py` to `scope_paths` and `E-03`/`V-03`, notes `aw drain` delegation via `prompt_run`, and runs `tests/test_codex_workflows_parity.py` in `E-04`/`V-04` | `codex.main_prompt` calls `runner_shared.run_adhoc_prompt_turn` and `tests/test_codex_runipd.py` asserts `== 0` (`PR-001`) |
| `E-01` items 3 and 4 | Allowed editing `continue_session_turn` events and printing to bare `stdout` | Emits one terminal `prompt-run-finished` event in `run_adhoc_prompt_turn` (leaving shared `continue_session_turn` untouched) and prints to `file=out` | Avoids side effects on mid-run prompt injection and ensures test stream capture (`PR-003`) |
| `OQ-01` | Listed `- Owner: maintainer` on an author-defaulted resolution | Sets `- Owner: plan author` and cites the `2026-12-12` human approval of orchestrator `83giy-nag36` naming `EXIT_PROMPT_TRANSPORT_OK = 10` | `steps/s5-questions.md` rule 5 (`PR-002`) |
| `V-05`, `## Approval and execution gate` | Omitted post-commit `git show --stat HEAD`, used legacy `Status: approved`, omitted implicit `.aw/records/meta/23qup-qot76.jsonl`, phrased `79qed-xof87` as future | Adds `git show --stat HEAD` to `V-05`; updates gate wording (`status: approved`, `79qed-xof87` already `executed`, implicit metadata log, hard-MUST honesty rule) | Complete validation and execution contract (`PR-004`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguity remains. The Mermaid flowchart agrees with the revised text and exit-code paths. | None | None | strong |

### Step T

1. Yes. The plan changes the public CLI exit code of `aw {oc,agy,kiro,codex} prompt` on transport completion from `0` to `10` (`EXIT_PROMPT_TRANSPORT_OK`) and adds `verification_status="unavailable"`, `transport_only=True`, and `outcome` fields to ad-hoc prompt run state.
2. No. It edits `runner_shared.py`, `prompt_run.py`, and `research_run.py`, none of which are in the guarded security/isolation module list (`leak_sanitizer.py`, `local_leaks.py`, `git_commit_helper.py`, `commit_lock.py`, `lane_containment.py`, `egress_policy.py`, `host_sandbox_profile.py`).
3. Moderate. Five execution items across three task groups touching three production modules and six test files, inside a three-child Set (`hostprompt`).
4. Yes. `scope_paths` originally listed 8 files and was widened to 9 files to include `tests/test_codex_runipd.py` (`PR-001`).
5. Yes. Changing `run_adhoc_prompt_turn`'s success exit code from `0` to `10` breaks any direct caller or test asserting `== 0`, including `tests/test_codex_runipd.py` and internal callers (`prompt_run`, `research_run`, `drain_cmd`).
- Selected tier: `complex` (public CLI exit-code change across all four hosts inside an active Set, requiring full R1-R7 including cross-plan R7 against Set `hostprompt`).

AW-TIER: complex

### Step R1

- Checked: `agent_workflows/runner_shared.py` (`initialize_adhoc_prompt_run` line 75979, `continue_session_turn` line 76042, `run_adhoc_prompt_turn` line 76187, `finally:` `file=out` stream lines 76419-76424), `agent_workflows/runners/{oc,agy,kiro,codex}.py::main_prompt` (all four route to `runner_shared.run_adhoc_prompt_turn`), `agent_workflows/prompt_run.py` (`_prompt_adapter_for` lines 199-216 includes `codex`, `run_prompt_command` lines 485-531 check `rc == 0` and return `rc`), `agent_workflows/drain_cmd.py::run_drain_command` (delegates to `prompt_run.run_prompt_command` at line 405), `agent_workflows/research_run.py::_default_host_turn_runner` (lines 801-840), `agent_workflows/run_viewer.py` (`StepSummary.verification_status`, `load_run_summary`), `agent_workflows/run_cli.py` (`EXIT_OK`..`EXIT_NOT_A_LEDGER` codes `0..7`, no collision with `10`), `agent_workflows/command_surface.py` (no existing command uses `10`; `"codex prompt"` exists at line 3236 alongside `oc`/`agy`/`kiro`), spec `76hik-sih74` Section 1.3 (line 191 verified verbatim), Set `hostprompt` orchestrator `83giy-nag36` (`approved` 2026-12-12), Order 01 `79qed-xof87` (`executed`), Order 03 `32wub-tic83` (`to-review`), and all test files referencing `main_prompt` (`tests/test_adhoc_prompt_runner.py`, `tests/test_runner_parity_capabilities.py`, `tests/test_kiro_runipd.py`, `tests/test_codex_runipd.py`, `tests/test_codex_workflows_parity.py`, `tests/test_codex_cli_surface.py`, `tests/test_kiro_integration.py`, `tests/test_prompt_runner.py`, `tests/test_research_run.py`).
- Found missing Codex coverage and un-scoped `tests/test_codex_runipd.py` assertions (`PR-001`), plus `file=out` and `continue_session_turn` sharing details (`PR-003`). Fixed in place.

### Step R2

- Checked: E/V bijection (`E-01`..`E-05` to `V-01`..`V-05`), `scope_paths` (widened to include `tests/test_codex_runipd.py`), `item_dependencies: executed:79qed-xof87` (already satisfied), every `V-*` evidence demand, `## Deferred / out of scope` carrier (`32wub-tic83`), `## Approval and execution gate`, `OQ-01`, and deterministic lint checkpoints.
- `aw ipd lint --phase author --agent` and `--phase review-finalize --agent` both returned `outcome: clean`, exit 0, 0 findings.
- Added `git show --stat HEAD` to `V-05` and tightened gate wording (`PR-004`).

### Step R3

- Checked (full form): the change strengthens honesty and safety by preventing ad-hoc transport-only prompt turns from returning run-and-verify exit `0` or claiming `verified`, adds a collision guard remapping failing child exit `10` to `1` so a failing subprocess cannot spoof transport success, guarantees zero lifecycle transitions on tracked files passed via `--file`, preserves `DriverError` (exit 2) and interrupt (exit 130) handling, and keeps leak scanning (`aw sanitize --agent`) and path-scoped `aw commit` with no push. No security finding.

### Step R4

- Checked: correctness (all five exit paths in `run_adhoc_prompt_turn` covered; `prompt_run.run_prompt_command` protects both `aw prompt run` and `aw drain`; `research_run._default_host_turn_runner` translates `10 -> 0`; collision guard prevents spoofing), anti-regression (all four hosts and all six affected test files updated/verified; shared `continue_session_turn` left untouched), testing (behavioral tests across all four hosts, collision guard, `run_viewer`, zero lifecycle transitions, and caller translation), KISS (single `EXIT_PROMPT_TRANSPORT_OK` constant and shared engine edit), right-sizing (5 focused E-items in 3 task groups), and spec/doc sync (runtime enforcement here; declarations/help/docs/spec preamble in sibling `32wub-tic83`).

### Step R5

- Checked (eight personas): QA/QC and testing/regression caught the missing Codex test file (`PR-001`) and `file=out` stream mismatch (`PR-003`); architect/software engineer confirmed `continue_session_turn` isolation (`PR-003`) and `drain_cmd` delegation through `prompt_run`; UI/UX, power user, novice, and stakeholder views confirmed the explicit plain-ASCII `Transport: ok (unverified; exit 10, no lifecycle transition)` stdout line makes non-zero exit `10` self-explanatory without em/en dashes.

### Step R6

- Checked: whether `23qup-qot76` should be split further. It is already Order 02 of a three-child Set (`hostprompt`), focused on one cohesive runtime contract change (`EXIT_PROMPT_TRANSPORT_OK = 10` in `runner_shared`, its two internal callers, and their tests). Splitting callers from the exit-code change would break bare `python3 -m pytest` on the intermediate commit.
- Split-Recommended: no

### Step R7

- Checked: Set `hostprompt` orchestrator `83giy-nag36` (`approved` 2026-12-12), executed child 01 `79qed-xof87`, and pending child 03 `32wub-tic83` (`to-review`).
- Alignment: `item_dependencies: executed:79qed-xof87` is satisfied; `32wub-tic83` depends on `executed:23qup-qot76` and owns `command_surface.py`, `tests/test_exit_vocabulary_boundary.py`, host `--help`, `docs/cli-output-contract.md`, and spec `76hik-sih74` preamble.
- Cross-plan note for sibling `32wub-tic83` (outside this review's ledger): `agent_workflows/command_surface.py:3236` now also declares `"codex prompt"` with `exit_contract=(0, 1, 2)`, and `agent_workflows/runners/codex.py` defines `build_prompt_parser()`. When `32wub-tic83` is reviewed, `"codex prompt"` should be added alongside `oc`, `agy`, and `kiro`. Recorded in `23qup-qot76`'s `## Deferred / out of scope` carrier row (`32wub-tic83`).

### Step S5

- Checked: `OQ-01` (`Blocking: no`, `Status: resolved`) and all four findings (`PR-001`..`PR-004`).
- Fixed `OQ-01`'s `- Owner:` from `maintainer` to `plan author` (`PR-002`) with explicit citation of orchestrator `83giy-nag36`'s `2026-12-12` human approval naming `EXIT_PROMPT_TRANSPORT_OK = 10`.
- All four findings were fixed in place. Zero findings remain `OPEN` or `DEFERRED`, and zero blocking open questions remain. Outcome JSON records `"questions": []`.

### Step S6

- Checked: Pass 1 widened `scope_paths` to add `tests/test_codex_runipd.py`, triggering a Pass 2 re-review of the changed sections (`R1`, `R2`, `R4`, `R7`, `S5`).

### Pass 2

- Re-checked (`R1`, `R2`, `R4`, `R7`, `S5`): verified `scope_paths` in `.aw/records/meta/23qup-qot76.jsonl` now lists all 9 files (3 production modules + 6 test files including `tests/test_codex_runipd.py`), verified every reference to `codex`, `tests/test_codex_runipd.py`, and `tests/test_codex_workflows_parity.py` is consistent across `Goal`, `E-01`, `E-03`, `E-04`, `V-03`, `V-04`, `V-05`, `Project conventions`, `Scope check`, `Required tests`, and `Deferred / out of scope`, and verified `aw ipd lint --phase review-finalize --agent` returns `outcome: clean`, exit 0, 0 findings. No further edits required.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | BLOCKER | UNDER-SCOPE | Missing Codex host & broken `test_codex_runipd.py` (R1/R2/R4/R7) | `agent_workflows/runners/codex.py::main_prompt` (line 3472); `tests/test_codex_runipd.py:817,832`; `tests/test_runner_parity_capabilities.py:702,882,1127`; `.aw/records/meta/23qup-qot76.jsonl` `scope_paths` | `codex.main_prompt` calls `runner_shared.run_adhoc_prompt_turn`, so E-01 changes `aw codex prompt` to return `10` too, breaking `tests/test_codex_runipd.py` lines 817 and 832 (which assert `== 0`) because `tests/test_codex_runipd.py` was omitted from `scope_paths` and `E-03`. `tests/test_codex_workflows_parity.py` was also omitted from `E-04`/`V-04`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `tests/test_codex_runipd.py` to `scope_paths` via `aw ipd set to-review`; updated `Goal`, `E-01`, `E-03`, `E-04`, `V-03`, `V-04`, `Project conventions`, `Scope check`, `Required tests`, and `Deferred` to cover `codex`, `tests/test_codex_runipd.py`, and `tests/test_codex_workflows_parity.py`. |
| PR-002 | MEDIUM | IN-SCOPE | Open-question ownership (S5 rule 5) | `.aw/records/plans/pending/20261207-hostprompt-02-23qup-qot76-enforce-distinct-transport-only-exit-code-and-unverified-con.ipd.md` `OQ-01`; `.aw/records/meta/83giy-nag36.jsonl:12` | `OQ-01` recorded `- Owner: maintainer` on an author-defaulted integer (`10`) before any maintainer answer, violating `steps/s5-questions.md` rule 5. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Changed `OQ-01` `- Owner:` to `plan author` and noted orchestrator `83giy-nag36`'s `2026-12-12` human approval naming `EXIT_PROMPT_TRANSPORT_OK = 10` (`D-1`). |
| PR-003 | MEDIUM | IN-SCOPE | Stream capture & shared helper isolation (R2/R4) | `agent_workflows/runner_shared.py::continue_session_turn` (line 76042), `run_adhoc_prompt_turn` (lines 76187, 76419-76424); plan `E-01` items 3 and 4 | `E-01` item 4 said "to `stdout`" rather than `file=out` (breaking tests passing `stdout=io.StringIO()`), and item 3 allowed modifying `continue_session_turn`'s event even though `continue_session_turn` is shared with mid-run prompt injection and runs before `--audit` Turn 2 finishes. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Tightened `E-01` item 3 to emit one terminal `prompt-run-finished` event from `run_adhoc_prompt_turn` (leaving `continue_session_turn` untouched) and item 4 to write to `file=out`. |
| PR-004 | LOW | IN-SCOPE | Validation and gate completeness (R2/S7) | `.aw/records/plans/pending/20261207-hostprompt-02-23qup-qot76-enforce-distinct-transport-only-exit-code-and-unverified-con.ipd.md` `V-05`, `## Approval and execution gate`; `.aw/records/meta/79qed-xof87.jsonl` | `V-05` omitted post-commit `git show --stat HEAD`; gate used legacy `Status: approved`, omitted implicit `.aw/records/meta/23qup-qot76.jsonl`, and phrased already-executed `79qed-xof87` as future. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `git show --stat HEAD` to `V-05` and updated `## Approval and execution gate` wording. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | Keep `OQ-01` resolved with default `EXIT_PROMPT_TRANSPORT_OK = 10` (changing `Owner` to `plan author`), or reopen it as `Blocking: yes` for human input? | Keep `OQ-01` resolved non-blocking with `Owner: plan author`, citing the `2026-12-12` human approval of orchestrator `83giy-nag36`. | Reopen `OQ-01` as `Blocking: yes` and park `23qup-qot76` as `no-go`. | Human already approved Set `hostprompt` orchestrator `83giy-nag36` on `2026-12-12` explicitly naming `EXIT_PROMPT_TRANSPORT_OK = 10`; `23qup-qot76` itself still requires explicit human approval (`aw ipd set approved --by-human`) before executing; code `10` is a single named constant with zero collisions in `command_surface.py` or `run_cli.py`. | yes |
