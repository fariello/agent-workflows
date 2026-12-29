---
subject: 77zav-vaf49
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/77zav-vaf49.jsonl; use aw show 77zav-vaf49; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: IPD 77zav-vaf49

## Round 1

Reviewed `.aw/records/plans/pending/20261229-findcodes-03-77zav-vaf49-build-unified-spec-76hik-sih74-finding-code-registry-amend-s.ipd.md` (Order 03 of Set `findcodes`) in an isolated non-interactive review-sweep lane. The target plan was at `to-review`, committed and unchanged on entry, so the pre-review snapshot commit was skipped. Structural preflight `aw ipd lint --phase author --agent` returned `clean` (exit 0), and `aw check citations` reported 0 unresolved citations across 90 checks. All five findings (`PR-001` through `PR-005`) were fixed in place with zero remaining open questions and no `scope_paths`, `item_dependencies`, or `E-*`/`V-*` count changes.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal`, `E-02`, `E-03`, `## Project conventions`, `## Proposed changes` items 2-3 | Did not account for `_validate_finding_row` failing on `BACKLOG-GRADUATE-COUNT` (`RC-MESSAGE`) and `PROMPT-UNVERIFIABLE` (`RC-RECOVERY`), omitted Section 4.5 dual-prefix rule (`IPD-HUMAN-`/`IPD-AUTO-`), omitted `predicate_verdicts_for` lookup fallback, and did not specify exact Section 4.4 `IPD-REVIEW-HISTORY` `inspects` parity or placing Section 4.6 notes after the table | Specified opt-in `_validate_finding_row` handling in `validate_all_finding_tables()`, explicit per-family prefix rules, `predicate_verdicts_for` fallback, exact `IPD-REVIEW-HISTORY` `inspects` string, and placing Section 4.3-4.11 notes after each table | Verified runtime validator and parser contracts (`PR-001`, `PR-002`) and Technical writing Requirements 4, 5, and 6 |
| `E-04`, `## Required tests / validation`, `V-02`, `V-03`, `V-04` | Omitted 11-element negative-validator tuple updates in `tests/test_ipd_exec_finding_codes.py` (`test_accessors_and_validator_e03`) and omitted `tests/test_run_evidence_completion.py` and `tests/test_host_capability_extension.py` from targeted validation | Added explicit `test_spec_pinning_e04` / `test_accessors_and_validator_e03` 11-row updates and added `tests/test_run_evidence_completion.py` and `tests/test_host_capability_extension.py` to `## Required tests / validation` and `V-04` | Anti-regression test accuracy (`PR-002`, `PR-003`) |
| `## Goal`, `## Findings`, `## Deferred / out of scope`, `## Open questions`, `## Approval and execution gate` | Described `20pic-dex34` as `open` and `post-2.0.0`, omitted citation to the 2026-12-29 maintainer `RUN-COMMIT-GATEWAY` retirement ruling (`29huc-saj30` `OQ-01`), left `IPD` unexpanded and `SPEC_76HIK_FINDING_CODES` unmarked as `(proposed)`, and gave an unconditional `aw ipd finalize` gate instruction | Corrected `20pic-dex34` to `graduated` with `Blocks-Release: next`, cited `29huc-saj30` `OQ-01`, expanded `Implementation Plan Documents (IPDs)`, marked `(proposed)`, and hardened `## Approval and execution gate` with explicit human approval, `--scope-reason`/`--scope-ack`, and conditional `AW_EXECUTION_ROLE=worker` vs standalone `aw ipd finalize` | Factual accuracy (`PR-003`), execution contract (`steps/s7-finalize.md`, `PR-004`), and Technical writing Requirements 1 and 5 (`PR-005`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step T

1. Yes: expands `agent_workflows/run_evidence.py::IPD_EXEC_FINDING_CODES` (3 -> 11 rows), introduces the unified `SPEC_76HIK_FINDING_CODES` registry (69 codes across Sections 4.2-4.11) and `validate_all_finding_tables()`, and amends approved specification `76hik-sih74` (preamble, Sections 4.3-4.12, Section 6.2).
2. No: touches `run_evidence.py`, specification `76hik-sih74`, one new open backlog item, and two finding-code test modules (does not touch commit/worktree/sandbox/leak guards).
3. Moderate: 4 E-items in 2 task groups across 6 `scope_paths`, serving as the final Order 03 whole-Set integration plan of Set `findcodes`.
4. Yes: `scope_paths` explicitly lists all 6 target paths/globs (`agent_workflows/run_evidence.py`, specification `76hik-sih74`, backlog glob, meta glob, and 2 test modules).
5. Yes: an invalid validator check or mismatched spec table cell breaks `validate_all_finding_tables()`, `tests/test_ipd_exec_finding_codes.py`, and whole-Set verification, and amending an approved specification requires verified factual accuracy.

AW-TIER: complex

### Step R1

- Checked: `aw check citations` on `77zav-vaf49` (0 unresolved across 90 citations pre-edit), `agent_workflows/run_evidence.py` (`RunFindingCode`, `predicate_verdicts_for`, `_validate_finding_row`, `validate_finding_table`, `IPD_EXEC_FINDING_CODES`, `validate_ipd_exec_finding_table`, `aggregate_run_exit`, `capture_command`), `tests/test_ipd_exec_finding_codes.py` (`_parse_spec_4_6_rows`, `test_spec_pinning_e04`, `test_binding_honesty_e05`, `test_accessors_and_validator_e03`), `.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md` (Sections 4.2-4.12: verified 70 current rows = 12 + 5 + 7 + 2 + 11 + 3 + 14 + 6 + 7 + 3, leaving 69 after `RUN-COMMIT-GATEWAY` retirement; Section 6.2: verified all 8 bullets), all 57 shipped predicate symbols via `run_evidence.prove_predicate_reachability` (0 bad/unreachable), all 16 cited artifact IDs in `.aw/state/index.db`, `aw backlog new --help`, `.aw/config/project.json` (`cutovers.dependency_schema == "2026-09-01"`), `host_capability_registry.DEFAULT_EVIDENCE_TTL_DAYS == 90`, `config.dependency_cutover_date`, and `runner_shared.py` (`--unverifiable-ok` / `--allow-unverifiable` wired to `aggregate_run_exit` via executed plan `59reh-rip26`).
- Verified empirically that `_validate_finding_row` fails on verbatim `BACKLOG-GRADUATE-COUNT` (`RC-MESSAGE`) and `PROMPT-UNVERIFIABLE` (`RC-RECOVERY`) (`PR-001`), that `_parse_spec_4_6_rows` breaks if prose is inserted before Section 4.6's table (`PR-002`), and that `20pic-dex34` is `graduated` with `Blocks-Release: next` (`PR-003`).

### Step R2

- Checked: E/V 1:1 bijection (`E-01`..`E-04` <-> `V-01`..`V-04`), `scope_paths` (6 entries), `item_dependencies` (`executed:29huc-saj30, executed:49qed-zoz47`), `from_spec: 76hik-sih74` (linked via `aw ipd set`, pre-cutover date `20260826 < 20261001`), `## Deferred / out of scope` carriers (`24qim-bev60`, `20pic-dex34`, and `Carrier-Declined` for the `E-01`-minted `IPD-REUSE-*` carrier), execution contract in `## Approval and execution gate`, and disguised human preconditions (`IPD-Q502`, none found).
- Linked `--from-spec 76hik-sih74` (`PR-003`) and hardened `## Approval and execution gate` (`PR-004`).

### Step R3

- Checked: binding honesty anti-fail-open contract (`IPD-EXEC-E-COMPLETE` and `IPD-EXEC-V-EVIDENCE` kept `UNBOUND_BY_DEPENDENCY` preserving `test_binding_honesty_e05`; `IPD-REUSE-*` and 6 `PROMPT-*` codes kept `UNBOUND_BY_DEPENDENCY` with live carriers; `RUN-COMMIT-GATEWAY` retirement authorized by maintainer in `29huc-saj30` `OQ-01` on 2026-12-29), read-only validation of `SPEC_76HIK_FINDING_CODES`, and safe `aw backlog new --apply` invocation with `--blocks-release -`.

### Step R4

- Checked: `_validate_finding_row` edge cases (`PR-001`), `predicate_verdicts_for` lookup completeness (`PR-001`), `tests/test_ipd_exec_finding_codes.py` negative-test tuple length and `_parse_spec_4_6_rows` regex sensitivity (`PR-002`), anti-regression test coverage (`test_run_evidence_completion.py`, `test_host_capability_extension.py`), right-sizing (4 focused E-items in 2 task groups, 6 `scope_paths`), behavioral-only testing, and `## Spec / documentation sync`.

### Step R5

- Checked: all eight reviewer personas (`QA / QC`, `Testing and regression`, `UI / UX`, `Architect`, `Software engineer`, `Power user`, `Novice`, `Stakeholder`) against `.aw/system/workflows/release-review/00-run-protocol.md#Review mindset: the eight reviewer personas`.
- QA/QC and Testing/regression caught the `_validate_finding_row` failures on `BACKLOG-GRADUATE-COUNT` and `PROMPT-UNVERIFIABLE` (`PR-001`), `_parse_spec_4_6_rows` regex trap and 11-element negative-test tuple breakage (`PR-002`), and missing `test_run_evidence_completion.py` / `test_host_capability_extension.py` validation (`PR-003`).
- Architect and Software engineer caught the `IPD_APPROVAL_FINDING_CODES` dual-prefix rule and `predicate_verdicts_for` fallback gap (`PR-001`).

### Step R6

- Checked: decomposition and splitting across `E-01`..`E-04` and 6 `scope_paths` (Order 03 of 3-child Set `findcodes`).
- Four focused, tightly coupled E-items delivering the unified registry, spec synchronization, and whole-Set verification; no split needed.
- Split-Recommended: no

### Step R7

- Checked: alignment with Set `findcodes` orchestrator `93gan-dur25` (`reviewed`), Order 01 `29huc-saj30` (`reviewed`, Round 2 with maintainer-resolved `OQ-01` retiring `RUN-COMMIT-GATEWAY`), and Order 02 `49qed-zoz47` (`reviewed`, `go-pending-approval`).
- Verified all 69 codes (58 `BOUND`, 11 `UNBOUND_BY_DEPENDENCY`), all six newly wired `49qed-zoz47` `SPEC-*` predicate names, `29huc-saj30`'s 11-row `RUN_FINDING_CODES`, and `item_dependencies: executed:29huc-saj30, executed:49qed-zoz47` match across the entire Set.

### Step S5

- Checked: `## Open questions` (`No open questions`), `## Deferred / out of scope (with reason)`, `## Approval and execution gate` (no disguised human preconditions per `IPD-Q502`), and all 5 findings (`PR-001` through `PR-005`).
- All 5 findings were fixed in place; zero unfixed gating findings and zero open questions remain.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | BLOCKER | IN-SCOPE | R4/Correctness | `agent_workflows/run_evidence.py:2010-2029,2158-2169` (`predicate_verdicts_for`, `_validate_finding_row`); `.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md:1012-1013,1082,1101` (`IPD-HUMAN-APPROVAL`, `IPD-AUTO-APPROVAL`, `BACKLOG-GRADUATE-COUNT`, `PROMPT-UNVERIFIABLE`) | Four mechanical mismatches in `E-02`: (a) verbatim `BACKLOG-GRADUATE-COUNT` starts with `"Zero IPDs authored: \`[BACKLOG-GRADUATE-COUNT]..."` and fails `_validate_finding_row`'s `startswith("[CODE]")` (`RC-MESSAGE`); (b) verbatim `PROMPT-UNVERIFIABLE` uses `"with aw <host> run <selector>"` (no `": aw "`) and fails `_validate_finding_row` (`RC-RECOVERY`); (c) Section 4.5 codes use two prefixes (`IPD-HUMAN-` and `IPD-AUTO-`); (d) `predicate_verdicts_for(str)` only looks up `RUN_FINDING_CODES_BY_CODE` and `IPD_EXEC_FINDING_CODES_BY_CODE`, raising `KeyError` on the 7 new families. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02`, `## Project conventions`, `## Proposed changes` item 2, and `E-04` to add opt-in `_validate_finding_row` support for multi-branch `BACKLOG-GRADUATE-COUNT` and `PROMPT-UNVERIFIABLE` (keeping `validate_finding_table()` and `validate_ipd_exec_finding_table()` strict), specify exact per-family prefixes including `("IPD-HUMAN-", "IPD-AUTO-")`, and extend `predicate_verdicts_for` to fall back to `SPEC_76HIK_FINDING_CODES_BY_CODE`. Recommendation strength: very strong. |
| PR-002 | HIGH | IN-SCOPE | R1/References & R4/Anti-regression | `tests/test_ipd_exec_finding_codes.py:36,88,268-326` (`_parse_spec_4_6_rows`, `test_spec_pinning_e04`, `test_accessors_and_validator_e03`); `.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md:1000` (`IPD-REVIEW-HISTORY`) | Three test-breakage traps: (a) `_parse_spec_4_6_rows` matches `### 4.6 One-off IPD execution verification\s*\n\n(.*?)\n\n[^\n|]`, so inserting any Section 4.6 note before the table breaks parsing; (b) `test_accessors_and_validator_e03` mocks 3-element tuples for negative validator tests and fails with `RC-COUNT` once `validate_ipd_exec_finding_table` expects 11 rows; (c) `E-02` and `E-03` did not pin the exact shared `IPD-REVIEW-HISTORY` `inspects` cell string. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Specified placing Section 4.3-4.11 notes after each Markdown table (`E-03`), pinned the exact `IPD-REVIEW-HISTORY` `inspects` string across `E-02` and `E-03`, and specified updating `test_spec_pinning_e04` and `test_accessors_and_validator_e03` (with 11-element negative-test tuples) plus `ipd_exec_finding_codes()` docstring (`E-02`, `E-04`, `V-02`, `V-03`). Recommendation strength: very strong. |
| PR-003 | MEDIUM | IN-SCOPE | R1/References & R2/Executability & R7/Cross-plan | `.aw/records/meta/77zav-vaf49.jsonl` (missing `from_spec`); `.aw/records/meta/20pic-dex34.jsonl` (`status: graduated`, `blocks_release: next`); `.aw/records/reviews/20261229-findcodes-00-93gan-dur25-coordinate-set-findcodes-bind-or-retire-finding-codes-and-re.review.md` (`### Step R7`, `PR-002`); `.aw/records/plans/pending/20261229-findcodes-03-77zav-vaf49-build-unified-spec-76hik-sih74-finding-code-registry-amend-s.ipd.md` (`## Deferred / out of scope`, `## Required tests / validation`, `V-04`) | Missing `from_spec: 76hik-sih74` in metadata (linked on `93gan-dur25`, `29huc-saj30`, and `49qed-zoz47`); `## Deferred / out of scope` described `20pic-dex34` as `open` and `post-2.0.0` (actually `graduated` to Set `execrecord` with `Blocks-Release: next`); and `## Required tests / validation` / `V-04` omitted `tests/test_run_evidence_completion.py` and `tests/test_host_capability_extension.py`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Linked `--from-spec 76hik-sih74` via `aw ipd set`, corrected `20pic-dex34` status and release gate across `E-02`, `## Findings`, `## Proposed changes`, and `## Deferred / out of scope`, and added `tests/test_run_evidence_completion.py` and `tests/test_host_capability_extension.py` to `## Required tests / validation` and `V-04`. Recommendation strength: very strong. |
| PR-004 | MEDIUM | IN-SCOPE | R2/Execution contract & S7/Lifecycle transition | `.aw/records/plans/pending/20261229-findcodes-03-77zav-vaf49-build-unified-spec-76hik-sih74-finding-code-registry-amend-s.ipd.md` (`## Approval and execution gate`) | `## Approval and execution gate` omitted the explicit human-approval line, `--scope-reason`/`--scope-ack` in item 2, and gave an unconditional `aw ipd finalize` instruction in item 5 without conditional `AW_EXECUTION_ROLE=worker` vs standalone ownership or no-hand-`git mv` wording. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Hardened `## Approval and execution gate` with explicit human approval, `--scope-reason`/`--scope-ack`, and conditional `AW_EXECUTION_ROLE=worker` vs standalone `aw ipd finalize` wording (never hand-run `git mv` to `executed/`). Recommendation strength: very strong. |
| PR-005 | LOW | IN-SCOPE | P/Proofread & R7/Cross-plan | `.aw/records/plans/pending/20261229-findcodes-03-77zav-vaf49-build-unified-spec-76hik-sih74-finding-code-registry-amend-s.ipd.md` (`## Goal`, `## Findings`, `## Open questions`, `E-03`) | Left `IPD` unexpanded on first use, omitted `(proposed)` on `SPEC_76HIK_FINDING_CODES` in `## Goal`, and did not cite the 2026-12-29 maintainer `RUN-COMMIT-GATEWAY` retirement ruling (`29huc-saj30` `OQ-01`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Expanded `Implementation Plan Documents (IPDs)`, marked `agent_workflows/run_evidence.py::SPEC_76HIK_FINDING_CODES` (proposed), and cited the 2026-12-29 maintainer ruling (`29huc-saj30` `OQ-01`) across `## Goal`, `E-03`, `## Findings`, `## Proposed changes`, and `## Open questions`. Recommendation strength: medium. |
