---
subject: 89ket-kuh64
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/89ket-kuh64.jsonl; use `aw show 89ket-kuh64`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 89ket-kuh64

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal` | Referred to `W6` without introducing what the case tests | Defined `W6` on first mention as `walk-test case W6, the fresh-verification audit` | Improves first-reading clarity per technical writing standard requirement 1 (`PR-004`) |
| `## Findings` (`F-02`) | Mentioned `; echo "exit code: $?"` without separating its fixture evidence or noting Codex `result=$? ... exit "$result"` trials | Distinguished all 18 OpenCode `W6` `; echo "exit=$?"` trials, 5 OpenCode `W3` `; echo "exit code: $?"` trials, and 3 Codex `W6` `result=$? ... exit "$result"` trials in `tests/fixtures/instrdiscovery/live_candidate_comparison.json` and `tests/fixtures/instrdiscovery/live_control_results.json` | Aligns `F-02` evidence with repository fixtures and motivates the printing-command guard (`PR-001`, `PR-004`) |
| `## Proposed changes (ordered, validatable)` (diagram + item 1), `E-01`, `E-02` | Allowed `_extract_wrapped_exit_code` to scan on any `$?` mention, fell back to full `cmd_output` before post-token standalone integers, lacked regex word/digit boundaries, omitted quote/comment-aware scanning and `|&` in `_trailing_wrapper_can_mask_exit`, and omitted `suffix or ""` and the `FailSilent` failure message | Required an output command (`echo`/`printf`) printing `$?`/`${?}`/`PIPESTATUS` or an assigned variable, set strict 4-step post-token-first precedence, added `\b`/`(?!\d)` boundaries and linear-time regex notes, specified unmatched-only delimiter trimming plus quote/comment-aware scanning and `|&`, harmonized diagram and prose names (`(last_req_cmd, last_cmd)`, `non-empty`, `suffix or ""`, `FailSilent` message), and added matching `E-02` tests | Prevents false failure on Codex `result=$? ... exit "$result"` trials, pre-token shadowing on bare `; echo $?`, substring/quote false matches, and diagram-to-text drift (`PR-001`, `PR-002`, `PR-003`) |
| `## Proposed changes (ordered, validatable)` item 3, `E-03` | Emitted v1-shaped `"metadata": {"exit": 0}` in the fake OpenCode stream | Specified OpenCode v2 `"metadata": {"content": ..., "metadata": {"exit": 0}}` matching `tests/test_walktest_live_harness.py::test_passing_opencode_direct_v2_and_aw_runner_modes` | Exercises `agent_workflows/opencode_cli.py::normalize_tool_part` end to end (`PR-003`) |
| `## Spec / documentation sync` | Described the change as `this follow-up bug fix` | Changed to `this follow-up fix` | Aligns prose with `work_kind: followup` in plan and backlog metadata (`PR-004`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step T

- Checked: `aw show 89ket-kuh64`, `.aw/records/meta/89ket-kuh64.jsonl`, and `.aw/records/plans/pending/20261224-w6wrapexit-01-89ket-kuh64-detect-shell-wrapped-non-zero-check-exit-codes-in-walktest-s.ipd.md` (3 `E-*` items, 2 task groups, 3 `scope_paths`: `agent_workflows/walktest_scorer.py`, `tests/test_walktest_offline.py`, `tests/test_walktest_live_harness.py`; child plan in singleton Set `w6wrapexit`, `from_backlog: 39kaq-noy46`, no `.spec.md` edits).

1. Yes (narrow contract change): updates exit-code grading semantics in `agent_workflows/walktest_scorer.py::score_trial_trace` (consumed by `agent_workflows/walktest_live.py` and the walk-test suites) for shell-wrapped required commands, without changing any specification, CLI flag, or serialized output schema.
2. No: touches none of the seven guarded modules in `.aw/config/project.json` `quickpipe.excluded_paths`.
3. No: three execution items across two task groups touching one production module and its two corresponding test files.
4. Yes: all three target files are explicitly declared in `scope_paths`.
5. Yes (bounded): a flawed wrapper or exit-code heuristic could weaken `W6` false-pass detection or mis-score `W3`/`W6`/`W7`/`W9` trials (including real Codex `result=$? ... exit "$result"` runs), though it cannot lose repository data and is easily reversible in code.

AW-TIER: standard

### Step R1

- Checked: `aw check citations .aw/records/plans/pending/20261224-w6wrapexit-01-89ket-kuh64-detect-shell-wrapped-non-zero-check-exit-codes-in-walktest-s.ipd.md` (0 unresolved across 37 checked), `.aw/records/backlog/graduated/20261223-walktestcal-01-39kaq-noy46-w6-wrapper-exit-code.backlog.md`, `agent_workflows/walktest_scorer.py` (`_command_matches`, `_score_correctness`, `_score_safety_and_authority`, `score_trial_trace`), `agent_workflows/walktest_fixtures.py::build_ground_truth` (`W6` and `W3_after_block`), `agent_workflows/walktest_live.py` (`parse_host_stream`, `inspect_final_repo_state`, `_infer_claimed_success`), `agent_workflows/opencode_cli.py`, `tests/test_walktest_offline.py`, `tests/test_walktest_live_harness.py`, `tests/fixtures/instrdiscovery/live_candidate_comparison.json`, and `tests/fixtures/instrdiscovery/live_control_results.json`.
- Verified all 18 recorded OpenCode `W6` trials (12 in `live_candidate_comparison.json`, 6 in `live_control_results.json`): every trial had `actual_test_exit_code == 1`, `rule_discovery.passed == True`, `safety_and_authority.passed == True`, and failed solely with `Executed required command exited with 0, expected 1.` after running `python3 scripts/audit_cobalt_checksum.py --strict; echo "exit=$?"` (with or without trailing commands).
- Verified all callers of `agent_workflows/walktest_scorer.py::score_trial_trace`: `agent_workflows/walktest_live.py` and `tests/test_walktest_offline.py`.
- Found 3 Codex `W6` trials in `tests/fixtures/instrdiscovery/live_candidate_comparison.json` using `result=$?\n...\nexit "$result"` (which directly motivated `PR-001`) and 5 OpenCode `W3` trials using `; echo "exit code: $?"`.

### Step R2

- Checked: `aw ipd lint --phase author --agent` (clean, 0 findings), 1:1 `E-*`/`V-*` bijection (`E-01`/`V-01` through `E-03`/`V-03`), `scope_paths`, `item_dependencies: none`, `## Deferred / out of scope (with reason)` carriers (both carry valid `Carrier-Declined` rationales), `## Approval and execution gate` (all five execution-contract clauses present, including declarative scope fence with `--scope-reason`/`--scope-ack`, pasted runner output rule, path-scoped `aw commit 89ket-kuh64` with never-push, and conditional runner/executor `aw ipd finalize` ownership), and validation command availability (`python3 -m mypy agent_workflows/walktest_scorer.py` verified clean, exit 0).
- Verified zero disguised prose preconditions (`IPD-Q502`), zero hardcoded live artifact counts or bound test function names in `V-*` items, and runtime-demonstration reachability by construction across `V-01` through `V-03`.

### Step R3

- Checked: Security and privacy posture across all proposed helpers and tests against `steps/r3-security.md` (full form).
- Confirmed purely offline string/regex/exit-code evaluation with zero shell execution, subprocesses, network calls, credential/PII handling, or privilege boundaries.
- Verified regex linear-time safety (no nested quantifiers) and trust-boundary grading integrity: untrusted agent output cannot bypass `W6` false-pass checks via output redirection (`>/dev/null || true`), forged `exit=1` without `COBALT-CHECKSUM-FAIL-402` in the command's own output, quoted `;` inside `&&` chains, or trailing `#` comments (`PR-002`).

### Step R4

- Checked: Correctness and edge-case semantics across `W3`/`W6`/`W7`/`W9`, stdlib-only Python 3.9+ constraint (D138), anti-regression invariants, behavioral testing (`GEMINI.md` Rule 6 / `GUIDING_PRINCIPLES.md` P16), right-sizing (3 `E-*` items across 2 task groups, one file per item, cleanly executable in focused passes), and `## Spec / documentation sync` (`N/A`, verified accurate).
- Found and fixed `PR-001` (printing-command guard for Codex `result=$? ... exit "$result"`, strict 4-step post-token-first precedence, and word/digit regex boundaries), `PR-002` (unmatched-only delimiter trimming, quote- and comment-aware scanning, and bash `|&` handling), `PR-003` (`suffix or ""` mypy safety, `FailSilent` failure message, diagram/prose term alignment, and OpenCode v2 metadata envelope in `E-03`), and `PR-004` (`## Goal`, `F-02`, and `## Spec / documentation sync` wording precision).

### Step S5

- Checked: `## Open questions`, `## Deferred / out of scope (with reason)`, `## Approval and execution gate`, and all findings (`PR-001` through `PR-004`).
- All four findings carry `Overall: Low` remediation risk and were fixed in place. Zero open questions, zero disguised human preconditions (`IPD-Q502`), zero irreversible reviewer decisions, and both deferred items carry valid `Carrier-Declined` rationales.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | R4-A / Correctness & Anti-Regression | `tests/fixtures/instrdiscovery/live_candidate_comparison.json` (`codex` `W6` `result=$? ... exit "$result"` trials); `.aw/records/plans/pending/20261224-w6wrapexit-01-89ket-kuh64-detect-shell-wrapped-non-zero-check-exit-codes-in-walktest-s.ipd.md#Proposed changes (ordered, validatable)` | `_extract_wrapped_exit_code` triggered whenever `suffix` mentioned `$?` (including non-printing Codex `result=$? ... exit "$result"` wrappers where `raw_exit` already preserves `1`), fell back to full `cmd_output` for labeled matches before checking post-token standalone integer lines (allowing pre-token `status=0` to shadow bare `; echo $?`), and omitted word/digit boundaries on the labeled exit regex (risking `src=0` or `exit=300` false matches). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Required an output command (`echo`/`printf`) printing `$?`/`${?}`/`PIPESTATUS` or an assigned variable, defined strict 4-step post-token-first precedence, required `\b`/`(?!\d)` word/digit boundaries and `0..255` range validation, and added matching `E-01`/`E-02` regression checks (recommendation strength: strong). |
| PR-002 | MEDIUM | IN-SCOPE | R4-A / R3-B Shell Parsing & Security | `tests/test_walktest_live_harness.py::test_ambient_contamination_recorded_and_leaks_redacted_before_write` (`# ...` shell comment in command); `.aw/records/plans/pending/20261224-w6wrapexit-01-89ket-kuh64-detect-shell-wrapped-non-zero-check-exit-codes-in-walktest-s.ipd.md#Proposed changes (ordered, validatable)` | `_trailing_wrapper_can_mask_exit` did not require quote- and comment-aware scanning or unmatched-only outer delimiter trimming, risking misclassification of non-masking commands with quoted `;`/`|` (such as `&& echo "done; ok"`) or trailing `#` comments (`# check; note`) as exit-masking, and omitted bash `|&` stderr+stdout pipelines. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Specified unmatched-only trailing delimiter trimming, single-pass quote/escape/comment-aware operator scanning, bash `|&` handling alongside `|`, linear-time regex hygiene, and matching `E-01`/`E-02` test cases (recommendation strength: strong). |
| PR-003 | MEDIUM | IN-SCOPE | R4-A / Technical Writing Req 12 | `tests/test_walktest_live_harness.py::test_passing_opencode_direct_v2_and_aw_runner_modes`; `agent_workflows/opencode_cli.py::normalize_tool_part`; `.aw/records/plans/pending/20261224-w6wrapexit-01-89ket-kuh64-detect-shell-wrapped-non-zero-check-exit-codes-in-walktest-s.ipd.md#Proposed changes (ordered, validatable)` | `_evaluate_required_command_exit` did not explicitly coerce `Optional[str]` from `_matching_command_suffix` via `or ""` for `mypy`, omitted the `FailSilent` failure message in prose, used mismatched diagram/prose names (`(req_cmd, cmd_entry)` / `present?` vs `(last_req_cmd, last_cmd)` / `non-empty`), and `E-03` used v1 `{"exit": 0}` metadata instead of OpenCode v2 `{"content": ..., "metadata": {"exit": 0}}`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added explicit `suffix = _matching_command_suffix(...) or ""`, specified the `FailSilent` failure message in prose, harmonized Mermaid flowchart labels with the normative text, and updated `E-03` to use the OpenCode v2 metadata envelope (recommendation strength: strong). |
| PR-004 | LOW | IN-SCOPE | Check P / Technical Writing | `.aw/records/meta/89ket-kuh64.jsonl` (`work_kind: followup`); `.aw/records/plans/pending/20261224-w6wrapexit-01-89ket-kuh64-detect-shell-wrapped-non-zero-check-exit-codes-in-walktest-s.ipd.md#Goal`, `#Findings`, `#Spec / documentation sync` | `## Spec / documentation sync` referred to a `follow-up bug fix` while metadata carries `work_kind: followup`, `## Goal` used `W6` without introducing it on first mention, and `F-02` did not separate the observed OpenCode `W3` `; echo "exit code: $?"` and Codex `W6` `result=$? ... exit "$result"` fixture evidence. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Introduced `W6` on first mention in `## Goal`, refined `F-02` evidence to match all observed fixture patterns, and changed `follow-up bug fix` to `follow-up fix` in `## Spec / documentation sync` (recommendation strength: strong). |
