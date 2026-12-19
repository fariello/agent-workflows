---
subject: 99rup-tof18
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/99rup-tof18.jsonl; use `aw show 99rup-tof18`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 99rup-tof18

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `E-03`, `V-03`, `## Project conventions`, `## Scope check`, `## Required tests`, `V-05`, `scope_paths` | Omitted three existing test files asserting `schema_version == 8` (`tests/test_attended_first_class_and_drain_fixes.py`, `tests/test_discharged_gate_visibility_and_runner.py`, `tests/test_review_staleness_advisory.py`) | Adds all three test files to `scope_paths`, instructs `E-03` to update their `schema_version` assertions alongside `tests/test_attention.py`, and runs them in `V-03` and `V-05` | Bumping `attention.SCHEMA_VERSION` from `8` to `9` breaks all three files in bare `python3 -m pytest` (`PR-001`) |
| `## Goal`, `E-01`, `E-02`, `## Proposed changes`, `V-01`, `V-02` | Did not specify companion/external records path resolution, canonical helpers for `unknown`/`disabled` gate distinction, `_render_item_row` (`## release-blockers`), `--json --details` parity, compact vs verbose `Evidence` construction, or `inspection_command: null` on terminal `no-go` plans | Specifies active `meta_ctx` / records-root path resolution, `config.findings_gate_threshold` + `review_findings.subject_review_records`, `_render_item_row` + `--json --details` + `--desc`/`-desc` parity, compact-vs-verbose `Evidence` split, and `inspection_command: null` on terminal `no-go` plans | Prevents runtime bugs in companion storage, release-blocker boards, compact `--agent`, and terminal plans (`PR-002`) |
| `E-04`, `V-04`, `## Spec / documentation sync`, `scope_paths` | Amended spec `73wub-pof77` without naming `#8.3` / `#8.8` anchors or recording `aw specs note 73wub-pof77`; omitted `.aw/records/meta/73wub-pof77.jsonl` from `scope_paths` | Cites `#8.3 Output contract (versioned API)` and `#8.8 Output safety and the agent trust boundary`, adds `aw specs note 73wub-pof77` and `.aw/records/meta/73wub-pof77.jsonl` in `scope_paths`, and requires zero em/en dashes in `docs/cli-output-contract.md` and `--details` help | Spec amendment history and prose-style compliance (`PR-003`, `PR-004`) |
| `E-05`, `V-05`, `## Approval and execution gate` | Omitted `mypy`, `aw sanitize --agent`, `git show --stat HEAD`, `--agent` checks, `--ack-spec-edits`, worktree isolation, resolved-OQ note, `--scope-reason`/`--scope-ack`, implicit metadata log, hard-MUST honesty wording, and raw `git mv` prohibition | Adds `mypy`, `aw sanitize --agent`, `--agent` check flags, and `git show --stat HEAD` to `E-05`/`V-05`; completes the execution gate with `--ack-spec-edits` and conditional managed-lane versus standalone finalize ownership | Complete verification and S7 execution contract (`PR-004`) |
| `## Findings`, `## Project conventions`, `E-01`..`E-04` | Bare module-dot citations and `## Findings` without `Id` column | Canonical Section 11.1 `path::Symbol` and Markdown heading citations, plus `F-01`..`F-03` IDs in `## Findings` | Proofreading and Section 11.1 citation forms (`PR-005`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguity remains. `IPD-Z603` info advisory notes 9 work `scope_paths` (guidance: <= 8) because three existing test files hardcode `schema_version == 8` and must update in the same commit as the schema bump (evaluated in Step R6). | None | None | strong |

### Step T

1. Yes. The plan increments `agent_workflows/attention.py::SCHEMA_VERSION` (`8` -> `9`), adds an opt-in `review_context` object to `--format json --details`, `--json --details`, and `--agent [--verbose] --details`, modifies `--details` human table/board rendering and CLI help text, amends implemented specification `73wub-pof77`, and updates `docs/cli-output-contract.md`.
2. No. It touches none of the guarded security/isolation modules (`leak_sanitizer.py`, `local_leaks.py`, `git_commit_helper.py`, `commit_lock.py`, `lane_containment.py`, `egress_policy.py`, `host_sandbox_profile.py`).
3. Moderate. Five execution items in one task group touching ten `scope_paths` (widened from six to include the three existing `schema_version == 8` test files and `.aw/records/meta/73wub-pof77.jsonl`).
4. Yes. `scope_paths` in `.aw/records/meta/99rup-tof18.jsonl` explicitly lists all ten modified work files.
5. Yes (moderate). Incrementing `attention.SCHEMA_VERSION` breaks three existing tests outside the original `scope_paths`, and exposing untrusted review text or absolute paths in `--details` / `--agent` would violate output-safety and leak contracts.
- Selected tier: `complex` (public versioned JSON schema bump, implemented specification amendment, and untrusted-text rendering across human, JSON, and agent surfaces, running full R1-R6 and noting R7 for this single-child Set).

AW-TIER: complex

### Step R1

- Checked: `agent_workflows/attention.py` (`SCHEMA_VERSION = 8` line 70, `MAPPING_VERSION = 1` line 76, `Item` lines 112-158 including `review_stale`, `_item_dict` line 733, `_item_from_state` line 1107, `render_json` lines 4170-4240, `_render_item_row` line 4881, `render_table` line 6187, `render_board` line 6456, agent `Evidence` builder lines 8388-8470, `fmt == "json" or ctx.is_json` line 8472, `## release-blockers` `_render_item_row` loop lines 8524-8540), `agent_workflows/plan_readiness.py` (`_read_readiness_and_review` lines 962-1036, `recheck_conditions` lines 1271-1470), `agent_workflows/review_findings.py` (`subject_gating_blocks` lines 1124-1163, `subject_review_records` line 1279), `agent_workflows/cli.py` (`--details` / `--desc` / `-desc` lines 7745-7755), `agent_workflows/result_types.py::CommandResult.to_agent_record` (lines 356-506, showing compact `sanitize_evidence_item` vs verbose `to_dict`), `agent_workflows/specs.py::run_note` (lines 1480-1590, confirming `aw specs note` appends cleanly on `implemented` specs), `.aw/records/specs/implemented/20260808-awattention-01-73wub-pof77-attention-registry-and-cross-tree-status.spec.md` (`### 8.3 Output contract (versioned API)` lines 157-187, `### 8.8 Output safety and the agent trust boundary` lines 231-241), `docs/cli-output-contract.md`, research `78vew-rik42`, active carriers `89xag-dey90` (`graduated`) and `27nik-res48` (`graduated`), and every test file asserting `schema_version == 8` (`tests/test_attention.py`, `tests/test_attended_first_class_and_drain_fixes.py:413`, `tests/test_discharged_gate_visibility_and_runner.py:403,414`, `tests/test_review_staleness_advisory.py:853`, `tests/test_attention_priority_blocker.py:150`, `tests/test_attention_output_safety.py`, `tests/test_attention_contract.py`).
- Found three un-scoped `schema_version == 8` test files (`PR-001`), four attention implementation/rendering gaps (`PR-002`), missing `aw specs note` and `.aw/records/meta/73wub-pof77.jsonl` (`PR-003`), validation/gate gaps (`PR-004`), and citation normalization (`PR-005`). Fixed in place.

### Step R2

- Checked: E/V bijection (`E-01`..`E-05` to `V-01`..`V-05`, exact 1:1), `scope_paths` (widened via `aw ipd set to-review` to 10 files adding the 3 `schema_version == 8` test files and `.aw/records/meta/73wub-pof77.jsonl`), `item_dependencies: none` (accurate: standalone single-child Set), every `V-*` evidence demand and runtime-demonstration code path (`attention` enrichment in `E-01`, renderers/agent `Evidence` in `E-02`, tests in `E-03`), `## Deferred / out of scope` carriers (`89xag-dey90`, `27nik-res48`, and `- Carrier-Declined:`), `## Open questions` (none; zero disguised human preconditions per `IPD-Q502`), and deterministic lint checkpoints.
- `aw ipd lint --phase author --agent` before edits returned `outcome: clean`, exit 0, 0 findings; `aw ipd lint --phase review-finalize --agent` after edits returned `outcome: clean`, exit 0, 0 errors, 0 warnings, 1 `IPD-Z603` info advisory (9 work `scope_paths` vs guidance <= 8, justified in Step R6).

### Step R3

- Checked (full form):
  - Untrusted input & output safety: review verdicts, condition reasons, refusals, and stale reasons are treated as untrusted text, normalized to single lines with control characters neutralized, bounded to 300 characters per line with explicit truncation markers and 20 entries per list with omitted-count markers, Markdown-escaped for human output, JSON-encoded for machine output, and stripped of absolute local paths.
  - Fail-closed condition reporting: missing review files, lookup exceptions, and malformed typed reviews report `unknown` (never `clear`); disabled findings gates (`findings_gate_threshold == "off"`) report `disabled` (never `clear`); unreadable plans report all three codes as `unknown`.
  - Read-only guarantee & safe recommendations: enrichment performs zero writes, does not run on non-`--details` paths, omits `inspection_command` on terminal plans, and never recommends applying `recheck-readiness` to clear a negative verdict.
  - Spec-edit gate & leak posture: editing implemented spec `73wub-pof77` is declared in `scope_paths`, logged via `aw specs note`, and gated by `--ack-spec-edits <justification>` in unattended runs; validation includes `aw sanitize --agent`, path-scoped `aw commit 99rup-tof18`, and no push. No security finding.

### Step R4

- Checked: correctness (resolves plan paths through active `meta_ctx` / records root for companion layouts; covers `_render_item_row` for `## release-blockers`, `--format json --details`, `--json --details`, `--desc`/`-desc`, and compact vs verbose `--agent` `Evidence`), anti-regression (all four files asserting `schema_version == 8` are updated in the same commit; non-`--details` output preserves existing fields, selection, list modes, validity, exit codes, and `MAPPING_VERSION = 1`; no detail reads on non-`--details` path), KISS (reuses `plan_readiness.recheck_conditions`, `_read_readiness_and_review`, `config.findings_gate_threshold`, `review_findings.subject_review_records`, and existing `Evidence` patterns), right-sizing (5 focused E-items; 10 `scope_paths` driven by 3 one-line `schema_version` test updates), and spec/doc sync (`73wub-pof77` `#8.3` and `#8.8`, `.aw/records/meta/73wub-pof77.jsonl`, `docs/cli-output-contract.md`, and `cli.py` `--details` help text with zero em or en dashes).

### Step R5

- Checked (eight personas): QA/QC and testing/regression caught the three un-scoped `schema_version == 8` test files (`PR-001`), companion-storage path resolution (`PR-002`), and missing `mypy`/`aw sanitize` checks (`PR-004`); architect and software engineer caught the `_render_item_row` `## release-blockers` path, compact `sanitize_evidence_item` stripping behavior, and `subject_review_records` + `findings_gate_threshold` helper reuse (`PR-002`); UI/UX, power user, novice, and stakeholder views confirmed `inspection_command: null` on terminal plans, zero em/en dashes in CLI help and `docs/cli-output-contract.md`, and clear explanation of `ready` class versus `no-go` readiness.

### Step R6

- Checked: whether `99rup-tof18` should be split after `scope_paths` grew to 10 (9 work paths + 1 spec metadata log, triggering `IPD-Z603` info advisory). Three of those paths are 1-line `schema_version` assertion updates (`tests/test_attended_first_class_and_drain_fixes.py`, `tests/test_discharged_gate_visibility_and_runner.py`, `tests/test_review_staleness_advisory.py`) that MUST land atomically with `attention.SCHEMA_VERSION` (`8` -> `9`) or bare `python3 -m pytest` fails on the intermediate commit. Splitting implementation from tests or schema updates would break intermediate validation with zero cohesion gain.
- Split-Recommended: no

### Step R7

- Checked: `revattention` is a single-child Set (`99rup-tof18` only, no orchestrator or sibling plans). Verified its `## Deferred / out of scope` carriers (`89xag-dey90` graduated to `revrecover`, `27nik-res48` graduated to `splitcov`) do not conflict with this read-only attention enrichment.

### Step S5

- Checked: `## Open questions` (none open) and all five findings (`PR-001`..`PR-005`).
- All five findings had Low remediation risk across all axes and were fixed in place. Zero findings remain `OPEN` or `DEFERRED`, and zero blocking open questions remain.
- One reversible design choice (`D-1`: omitting `inspection_command` as `null` when a terminal-disposition refusal applies on a `no-go` plan) was resolved from repository evidence (`plan_readiness.py:1460` terminal refusal) and recorded in `### Decisions`. Outcome JSON records `"questions": []`.

### Step S6

- Checked: Pass 1 widened `scope_paths` from 6 to 10 work files, triggering a Pass 2 re-review of the changed sections (`R1`, `R2`, `R4`, `R6`, `S5`).

### Pass 2

- Re-checked (`R1`, `R2`, `R4`, `R6`, `S5`): verified `.aw/records/meta/99rup-tof18.jsonl` `scope_paths` lists all 10 work files matching `E-01`..`E-05`, verified every reference to the 3 updated `schema_version` test files, `aw specs note 73wub-pof77`, `_render_item_row`, `--json --details`, `findings_gate_threshold`, `subject_review_records`, and `#8.3`/`#8.8` is consistent across `Goal`, `E-01`..`E-05`, `Project conventions`, `Findings`, `Proposed changes`, `Scope check`, `Required tests`, `Spec / documentation sync`, `V-01`..`V-05`, and `Approval and execution gate`, and verified `aw ipd lint --phase review-finalize --agent` returns `outcome: clean`, exit 0, 0 errors, 0 warnings (1 `IPD-Z603` info advisory justified in Step R6). No further edits required.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | BLOCKER | UNDER-SCOPE | Un-scoped `schema_version == 8` tests broken by schema bump (R1/R2/R4) | `agent_workflows/attention.py::SCHEMA_VERSION:70`; `tests/test_attended_first_class_and_drain_fixes.py:413`; `tests/test_discharged_gate_visibility_and_runner.py:403,414`; `tests/test_review_staleness_advisory.py:853`; `.aw/records/meta/99rup-tof18.jsonl` `scope_paths` | `E-02` increments `attention.SCHEMA_VERSION` from `8` to `9`, which breaks three existing test files outside `99rup-tof18`'s `scope_paths` (all hardcoding `schema_version == 8`), causing bare `python3 -m pytest` to fail in `E-05`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added all three test files to `scope_paths` via `aw ipd set to-review`; updated `E-03`, `V-03`, `## Project conventions`, `## Scope check`, `## Required tests`, and `V-05` to update their `schema_version` assertions and run them. |
| PR-002 | HIGH | IN-SCOPE | Attention enrichment, companion path resolution, and rendering parity (R1/R2/R4) | `agent_workflows/attention.py:8472,8524-8540`; `agent_workflows/review_findings.py::subject_review_records:1279`; `agent_workflows/cli.py:7745-7755`; `agent_workflows/result_types.py::CommandResult.to_agent_record:471-477`; `agent_workflows/plan_readiness.py:1460` | `E-01`/`E-02` did not address companion/external records path resolution via active `meta_ctx`, canonical helper reuse (`config.findings_gate_threshold` and `review_findings.subject_review_records`), `_render_item_row` for `## release-blockers` in board mode, `--json --details` and `--desc`/`-desc` parity, compact `sanitize_evidence_item` stripping, or `inspection_command: null` on terminal `no-go` plans (`D-1`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Made all four behaviors explicit across `Goal`, `E-01`, `E-02`, `## Project conventions`, `## Proposed changes`, `V-01`, and `V-02`. |
| PR-003 | MEDIUM | UNDER-SCOPE | Spec amendment note and metadata log scope (R1/R2/R4) | `.aw/records/meta/73wub-pof77.jsonl`; `agent_workflows/specs.py::run_note:1480`; `.aw/records/specs/implemented/20260808-awattention-01-73wub-pof77-attention-registry-and-cross-tree-status.spec.md:157,231`; `.aw/records/meta/99rup-tof18.jsonl` `scope_paths` | `E-04` amends implemented spec `73wub-pof77` without citing `#8.3` / `#8.8` anchors or recording the amendment via `aw specs note 73wub-pof77`, and `.aw/records/meta/73wub-pof77.jsonl` was omitted from `scope_paths`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `.aw/records/meta/73wub-pof77.jsonl` to `scope_paths`, specified `#8.3` and `#8.8` anchors plus `aw specs note 73wub-pof77` in `E-04`, and added `aw show 73wub-pof77 --history` to `V-04`. |
| PR-004 | MEDIUM | IN-SCOPE | Validation and execution-gate completeness (R2/S7) | `99rup-tof18` `E-05`, `V-05`, `## Approval and execution gate`; `steps/s7-finalize.md`; spec `76hik-sih74` Section 2.5c | `E-05`/`V-05` omitted `mypy`, `aw sanitize --agent`, `--agent` check flags, and `git show --stat HEAD`; `E-01`/`E-04` lacked zero-em/en-dash check on user-facing CLI help and `docs/cli-output-contract.md`; gate omitted `--ack-spec-edits`, resolved-OQ status, worktree isolation, `--scope-reason`/`--scope-ack`, implicit metadata log, hard-MUST honesty wording, and raw `git mv` prohibition. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Strengthened `E-01`, `E-04`/`V-04`, `E-05`/`V-05`, and `## Approval and execution gate` with complete verification and execution-contract wording. |
| PR-005 | LOW | IN-SCOPE | Proofreading and Section 11.1 citation normalization (P/R1) | `99rup-tof18` `## Project conventions`, `## Findings`, `E-01`..`E-04` | Module-dot references used bare `module.symbol` rather than `path::Symbol`, and `## Findings` lacked an `Id` column. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Normalized all Python and Markdown citations to Section 11.1 forms and added `F-01`..`F-03` IDs to `## Findings`. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | What should `inspection_command` be for a terminal plan (`executed`/`superseded`/`not-executed`) with `readiness == "no-go"` shown via `--all --details`? | `null` (recheck refusals explain the terminal disposition; no recheck command is recommended). | Emit `aw ipd recheck-readiness <id6>` even on terminal plans (always refuses because terminal records are history). | `agent_workflows/plan_readiness.py::recheck_conditions:1460` refuses terminal plans by contract; recommending a command guaranteed to refuse misleads operators. | yes |
