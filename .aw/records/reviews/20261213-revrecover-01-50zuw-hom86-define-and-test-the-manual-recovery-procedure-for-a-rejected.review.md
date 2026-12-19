---
subject: 50zuw-hom86
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/50zuw-hom86.jsonl; use `aw show 50zuw-hom86`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 50zuw-hom86

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `E-01` preamble and `V-01` | Checked `aw show` only for `60tay-niz17`, `80wip-kot49`, `99rup-tof18`, and `93cak-vah64`; `V-01` said `grep -c` returning `0` without exit-code note | Also checks `37juk-joh93` and `40bas-ted77` so Set `splitcov` coverage is complete; notes `grep -c` prints `0` and exits 1 on zero matches | Prevent partial Set `splitcov` status check and exit-1 confusion (`PR-005`) |
| `E-01` item 7 | Listed `aw ipd scaffold --from-backlog <source>` or `--from-spec <source>` | Uses `aw ipd scaffold --from-backlog <source>` for backlog sources and `aw ipd scaffold ...` plus `aw ipd set draft <repl> --from-spec <source>` for spec sources | `aw ipd scaffold` has no `--from-spec` flag (`PR-001`) |
| `E-02` item 2 and `## Proposed changes` case table | Allowed unattended work only for bounded revision and redesign; `Abandonment` row said "Human only (`OQ-01`)" without the already-done/obsolete exception | Allows unattended authoring for bounded revision, redesign, and hand split carrying requirements forward (keeping original pending until approval); aligns `Abandonment` row with human `OQ-01` answer | Reconcile post-`OQ-01` wording across the plan (`PR-003`) |
| `E-04` item 1, `E-04` Expected outcome, `E-05` item 2, `## Required tests / validation`, `V-04` | Passed `-p no:randomly`; set a 5-second wall-time bar; omitted `--review-depth standard` in `aw meta log-review` | Removes `-p no:randomly`; uses non-skip behavioral pass bar with in-process core-tier speed; adds `--review-depth standard` | Enforce repository test policy and avoid flaky wall-time bar (`PR-005`) |
| `E-05` item 1, `E-05` item 3, `E-05` Expected outcome, `## Required tests / validation`, `V-05` | Short `CHANGELOG.md` heading; demanded `aw check all` pass repo-wide; checked only pre-commit `git diff --cached --name-only` | Uses exact `CHANGELOG.md` heading; runs `aw check all --agent` requiring zero errors/warnings on touched paths and records; adds post-commit `git show --stat HEAD` permitting `.aw/records/meta/50zuw-hom86.jsonl` | Live `aw check all --agent` has unrelated pre-existing corpus errors; commit stat proves committed scope (`PR-002`, `PR-005`, `PR-006`) |
| `## Project conventions discovered (Step 0)` | Said `.aw/system/managed-sections.json` lists neither `drain/drain.md` nor plan-review step files without mentioning `plan-review/README.md` | Notes historical `.aw/system/workflows/plan-review/README.md` entry in `.aw/system/managed-sections.json` and that `tests/test_agents_section_records.py` guards only `AGENTS.md` section records | Factual accuracy (`PR-006`) |
| `## Approval and execution gate` | Unconditionally told executor to run `aw ipd finalize`; omitted resolved-open-questions precondition, isolated worktree, `aw commit`, never-push, and hard-MUST honesty wording | Adds full execution contract with conditional managed-runner vs. hand-run `aw ipd finalize` ownership and explicit prohibition on raw `git mv` | Required execution contract (`PR-004`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguity remains. The plan's Mermaid flowchart and case table agree with the text and `OQ-01`. | None | None | strong |

### Step T

1. Yes. The plan creates a new shipped workflow body (`.aw/system/workflows/plan-review/rejected-plan-recovery.md`) and modifies two shipped workflows (`drain.md`, `plan-review/steps/_findings.md`, and `plan-review/steps/s7-finalize.md`) that define agent and operator behavior on rejected plans.
2. No. It modifies no Python modules guarding private data, commits, worktree isolation, merges to main, or the sandbox.
3. Moderate. Five execution items in three task groups across seven work files (four workflow docs, one README, one test file, and `CHANGELOG.md`).
4. Yes. `scope_paths` lists all seven files explicitly (`.aw/records/meta/50zuw-hom86.jsonl`).
5. Moderate. Wrong retirement instructions could cause an agent to drop release gates or strand dependents, and edits to `drain.md` or plan-review step files are exercised by core workflow tests.
- Selected tier: `standard` (matches the plan's size assessment and operational workflow scope).

AW-TIER: standard

### Step R1

- Checked: backlog `89xag-dey90` (`graduated`, `graduated_to: revrecover`), research `78vew-rik42` (`reference`), backlog `27nik-res48` (`graduated`), Set `splitcov` (`37juk-joh93` `reviewed`, `60tay-niz17` `reviewed`, `80wip-kot49` `to-review`, `40bas-ted77` `to-review`), plan `99rup-tof18` (`to-review`), backlog `93cak-vah64` (`open`), spec `34var-nim29` (`implementing`, Section 10 verified), plan `54rus-hug83` (`approved`), unavailable records `39yif-yiv88`/`72jej-cuz38`/`55yet-heh55`/`76xex-tum59` (all returned `no artifact matched selector`), commit `632c6d36b` (ancestor of `HEAD`), `.aw/system/workflows/drain/drain.md` (Step 3 verdict 2 line 140, Step 4 item 6 lines 177-180), `.aw/system/workflows/plan-review/steps/_findings.md` (line 95), `.aw/system/workflows/plan-review/steps/s7-finalize.md` (line 121), `.aw/system/workflows/plan-review/README.md` (byte table verified stale vs. live `wc -c`, confirming E-03 item 3), `.aw/system/managed-sections.json` (line 441 lists `plan-review/README.md`, hash already differs, guarded only for `AGENTS.md` by `tests/test_agents_section_records.py`), `CHANGELOG.md` line 7, `agent_workflows/engine.py::collect_source_members`, `agent_workflows/review_split.py` (`REFUSAL_APPROVED`, `REFUSAL_ALREADY_SPLIT`, `TRANSFER_FIELDS`, `check_split_eligibility`), `agent_workflows/artifact_meta.py` (`supersedes`), `agent_workflows/runner_shared.py::dependency_status`, `agent_workflows/host_adapters.py::compute_workflow_semantic_digest` (hashes manifest metadata only, not workflow body text), `tests/test_review_split.py` (`_init_git_repo`, `_git_commit_all`, `_create_plan_record`), `tests/test_plan_review_step_files.py`, `tests/test_drain_workflow.py`, `tests/test_workflow_bodies_writing_standard.py`, `tests/test_review_sequence.py`, `tests/test_run_scratch_path_guard.py`, and CLI help/behavior for `aw ipd scaffold`, `aw ipd set`, `aw ipd dependencies set`, `aw ipd recheck-readiness`, `aw backlog set`, `aw find -t reviews`, `aw search executed:<id6> --files-with-matches`, `aw graduation`, `aw review`, `aw meta log-review`, `aw check all --agent`, and `aw sanitize --agent`.
- Found nonexistent `aw ipd scaffold --from-spec` flag (`PR-001`), live-corpus `aw check all` failure (`PR-002`), and omitted `plan-review/README.md` entry in `.aw/system/managed-sections.json` note (`PR-006`). All fixed in place.

### Step R2

- Checked: E/V bijection (`E-01`..`E-05` to `V-01`..`V-05`), `scope_paths`, `item_dependencies: none`, every `V-*` evidence demand and runtime-demonstration reachability, `## Deferred / out of scope (with reason)` typed carriers (`93cak-vah64`, `37juk-joh93`, `99rup-tof18`, `Carrier-Declined`), `## Approval and execution gate`, `## Open questions`, and deterministic lint checkpoints.
- Bijection holds and all deferred rows carry valid durable carriers (`aw ipd lint --phase author --agent` and `--phase review-finalize --agent` both returned `outcome: clean`, exit 0, 0 findings).
- Found unsatisfiable repo-wide `aw check all` pass bar (`PR-002`), post-`OQ-01` contradiction in `E-02` item 2 and case table (`PR-003`), incomplete execution contract in `## Approval and execution gate` with unconditional `aw ipd finalize` wording (`PR-004`), and `-p no:randomly`, fragile 5s timing bar, incomplete `splitcov` status check, `grep -c` exit note, and missing `git show --stat HEAD` check (`PR-005`). All fixed in place.
- No disguised human preconditions (`IPD-Q502`).

### Step R3

- Checked (full form): the plan authors workflow documentation, a test file using temporary repositories, and a changelog entry. It touches no authentication, authorization, secret-handling, egress, or sandbox code, preserves all release-gate and approval safeguards (and explicitly documents that negative review verdicts have no approval override), verifies leak hygiene with `aw sanitize --agent`, and commits path-scoped via `aw commit` with no push. No finding.

### Step R4

- Checked: correctness (all CLI verbs and flags verified against live help and behavior; `PR-001` fixed `--from-spec`), anti-regression (preserves drain Step 3 retirement evidence authority and all existing review/workflow tests; behavioral test suite tests real CLI and `runner_shared` behavior with zero source-text inspection), testing (`tests/test_rejected_review_recovery.py` covers all 8 recovery, gate-preservation, rollback, characterization, and unavailable-record paths under `pytest-randomly`), KISS (documents shipped manual steps and defers new static checks to `93cak-vah64`), right-sizing (5 focused E-items across 7 work files, well within guidance), and spec/doc sync (`34var-nim29` Section 10 is unchanged; `plan-review/README.md` byte table and `CHANGELOG.md` are updated).

### Step S5

- Checked: `OQ-01` (`Blocking: yes`, `Status: resolved`, answered 2026-12-14 by user via `/askme`), `OQ-02` (`Blocking: no`, `Status: resolved`), `OQ-03` (`Blocking: no`, `Status: resolved`), and all six Round 1 findings (`PR-001`..`PR-006`).
- All six findings had Low remediation risk and were fixed in place. Zero findings remain `OPEN` or `DEFERRED`, and zero blocking open questions remain.
- One reversible judgement call (`D-1`: leave `.aw/system/managed-sections.json` out of scope) is recorded in `### Decisions`. No human decision is required; the outcome file records `"questions": []`.

### Step S6

- Checked: whether review edits added or removed `E-*` or `V-*` items, changed `scope_paths` or `item_dependencies`, or introduced new questions or structural ambiguities. None of those occurred. One review pass is sufficient.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | Command accuracy (R1/R2) | `.aw/records/plans/pending/20261213-revrecover-01-50zuw-hom86-define-and-test-the-manual-recovery-procedure-for-a-rejected.ipd.md` `E-01` item 7; `aw ipd scaffold --help`; `aw ipd set --help` | `E-01` item 7 instructed documenting `aw ipd scaffold --from-backlog <source>` or `--from-spec <source>`. `aw ipd scaffold` has no `--from-spec` flag; linking a spec requires `aw ipd set <status> <repl> --from-spec <source>` (plus `--blocks-release <release>` when copying a gate). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01` item 7 to specify `aw ipd scaffold --from-backlog <source>` for backlog sources and `aw ipd scaffold ...` followed by `aw ipd set draft <repl> --from-spec <source>` (plus `--blocks-release <release>` when needed) for spec sources. |
| PR-002 | HIGH | IN-SCOPE | Evidence feasibility (R2, live-corpus `aw check all`) | `.aw/records/plans/pending/20261213-revrecover-01-50zuw-hom86-define-and-test-the-manual-recovery-procedure-for-a-rejected.ipd.md` `E-05` item 3, `E-05` Expected outcome, `## Required tests / validation`, `V-05`; live `aw check all --agent` output | `E-05` required repo-wide `aw check all` to pass (`every listed command passes`), which is unsatisfiable because `aw check all --agent` currently exits 1 with pre-existing unrelated corpus findings (`73gon-zom99`, `85suh-gof99`, `18pup-fuc99`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-05`, `## Required tests / validation`, and `V-05` to run `aw check all --agent` and verify zero errors or warnings on any path or record touched by `50zuw-hom86`. |
| PR-003 | MEDIUM | IN-SCOPE | Internal consistency with resolved `OQ-01` (R2/S5) | `.aw/records/plans/pending/20261213-revrecover-01-50zuw-hom86-define-and-test-the-manual-recovery-procedure-for-a-rejected.ipd.md` `E-02` item 2, `## Proposed changes` case table, `OQ-01` | `E-02` item 2 limited unattended authoring to bounded revision and redesign (omitting hand split), and the `Abandonment` row omitted the already-done/obsolete exception, conflicting with the human's 2026-12-14 `OQ-01` resolution. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Reconciled `E-02` item 2 and the `## Proposed changes` `Abandonment` row with `OQ-01` (agents may author bounded revision, redesign, and hand split carrying requirements forward while holding the original pending until approval; evidence-backed already-done/obsolete retirement preserved under drain Step 3). |
| PR-004 | MEDIUM | UNDER-SCOPE | Execution contract (R2/S7) | `.aw/records/plans/pending/20261213-revrecover-01-50zuw-hom86-define-and-test-the-manual-recovery-procedure-for-a-rejected.ipd.md` `## Approval and execution gate`; `.aw/system/workflows/plan-review/steps/s7-finalize.md` | Gate unconditionally told the executor to run `aw ipd finalize` and omitted the resolved-open-questions precondition, isolated worktree requirement, `aw commit` / never-push rule, hard-MUST honesty wording, and implicitly allowed `.aw/records/meta/50zuw-hom86.jsonl`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Completed `## Approval and execution gate` with all required execution-contract elements, including conditional managed-runner vs. hand-run `aw ipd finalize` ownership and explicit prohibition on raw `git mv` to `executed/`. |
| PR-005 | MEDIUM | IN-SCOPE | Test policy compliance and validation rigor (R2/R4) | `.aw/records/plans/pending/20261213-revrecover-01-50zuw-hom86-define-and-test-the-manual-recovery-procedure-for-a-rejected.ipd.md` `E-01`, `E-04`, `E-05`, `## Required tests / validation`, `V-01`, `V-04`, `V-05`; `pyproject.toml:66`; `GEMINI.md` Rule 5; `agent_workflows/ipd_lifecycle.py::_is_implicitly_allowed` | `E-05`/`V-04` passed `-p no:randomly` (violating repository test policy); `E-04` set a fragile `<5 seconds` wall-time bar and omitted `--review-depth standard` in `aw meta log-review`; `E-01`/`V-01` omitted `37juk-joh93` and `40bas-ted77` from Set `splitcov` checks and did not note `grep -c` exits 1 on 0 matches; `V-05` omitted post-commit `git show --stat HEAD`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Removed `-p no:randomly`; replaced the 5s bar with non-skip behavioral pass criteria; added `--review-depth standard`; added `37juk-joh93` and `40bas-ted77` and `grep -c` exit note to `E-01`/`V-01`; added `git show --stat HEAD` (permitting `.aw/records/meta/50zuw-hom86.jsonl`) to `V-05`. |
| PR-006 | LOW | IN-SCOPE | Factual accuracy (R1) | `.aw/records/plans/pending/20261213-revrecover-01-50zuw-hom86-define-and-test-the-manual-recovery-procedure-for-a-rejected.ipd.md:138`; `.aw/system/managed-sections.json:441-446`; `tests/test_agents_section_records.py`; `CHANGELOG.md:7` | `## Project conventions discovered (Step 0)` omitted that `.aw/system/managed-sections.json` carries a historical entry for `.aw/system/workflows/plan-review/README.md` (unguarded by `tests/test_agents_section_records.py`); `E-05` item 1 truncated the `CHANGELOG.md` H2 heading. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Clarified the `.aw/system/managed-sections.json` note in `## Project conventions discovered (Step 0)` (`D-1`) and cited the full `CHANGELOG.md` heading in `E-05` item 1. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | Should `E-03` also update `.aw/system/managed-sections.json` because `.aw/system/workflows/plan-review/README.md` has a file entry at line 441? | No. Leave `.aw/system/managed-sections.json` untouched and out of `scope_paths`. | Add `.aw/system/managed-sections.json` to `scope_paths` and update the recorded hash for `plan-review/README.md`. | The recorded hash in `.aw/system/managed-sections.json:445` already differs from on-disk `plan-review/README.md`, and `tests/test_agents_section_records.py` guards only `AGENTS.md` section records (`AGENTS.md#aw:pointer`, `AGENTS.md#aw:reporting`). | yes |
