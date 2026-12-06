---
subject: 64jig-han33
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/64jig-han33.jsonl; use aw show 64jig-han33; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 64jig-han33

## Round 1

This review ran in the isolated review-sweep lane worktree `review-sweep-run-20261201T041846Z-3200633`. The target plan `.aw/records/plans/pending/20261130-metastore-342-64jig-han33-preserve-inline-short-description-in-m0001-and-allow-cached.ipd.md` was committed and unchanged, so the pre-review snapshot commit was skipped. Before edits, `aw ipd lint --phase author --agent` returned `clean` (exit 0, 0 findings). After edits, `aw ipd lint --phase review-finalize --agent` returned `clean` (exit 0) with one advisory `info` finding, `IPD-Z603` (6 E-items against a guidance of 5), which the plan's `Cohesion rationale` now addresses. The plan is a child, so `aw ipd coverage` does not apply. The review ran two passes because pass 1 added an E-item and a Scope-Path (s6 rule 1).

### Step T

1. Yes; the plan amends approved spec `45xew-rij49` (Section 4.2, Section 5.2 step 4) and changes the public `--describe-limit` CLI option.
2. No; it touches no code that guards private data, commits, worktree isolation, merges, or the sandbox. The leak-sanitizer validation it adds reuses `m0001_describe.validate` unchanged.
3. No; one code path (the m0001 short-description flow) across three migration modules, `cli.py`, and three test modules.
4. Yes; `- Scope-Paths:` lists every file (review added `CHANGELOG.md`).
5. Yes; the migration writes these values into the one cutover commit, and overwriting an inline description loses a legacy value.

AW-TIER: standard

### Step P

- Checked: the whole plan against `.aw/system/workflows/technical-writing/technical-writing.md` requirements 1 to 12, including the Mermaid flowchart.
- Found: the flowchart had no branch for an invalid inline value; the Goal said "valid" while E-02 said "non-empty", leaving the invalid case undefined (`PR-002`). Fixed in place.

### Step R1

- Checked: `agent_workflows/migrations/m0001_convert.py::build_record_log` (1155-1385: the field loop stores `short_description` at 1338, then `_resolve_describer_result` overwrites it at 1357-1375), `::_resolve_describer_result` (840-915); `agent_workflows/migrations/m0001_verify.py::verify_round_trip` (955-959 requires each log field to equal the legacy value), census (155-185); `agent_workflows/migrations/m0001_describe.py::validate` (75-108), `::build_describe_ruleset` (53-55, returns `artifact_meta._writer_ruleset`), `::DescribeTarget` (1074), `::Describer.__init__` (1152 refuses `limit <= 0`), `::describe_all` (1298-1326 `--no-describe` branch; 1355 journal lookup before the 1402 limit check; policy probe only in the 1418 `else:`); `agent_workflows/oc_models.py::resolve_host_default_model` (reads config only, spawns nothing); `agent_workflows/migrations/m0001_metadata_v2.py::_plan_and_apply_stage2_locked` (1875-1947; `--no-describe` empties `merged_descs` at 1917); `agent_workflows/cli.py::_positive_int` (1191), `--describe-limit` (6099); spec `45xew-rij49` Section 4.2 `SHORT DESCRIPTION` (713-760), OQ-22 (2304-2313), OQ-31, AC-10 (272), AC-36 (297), Section 5.2 step 4 (1924), diagram 4.9.6 node `S4` (1737); backlog `89nog-bis84`; both cutover patches' diff headers and `m0001_convert.py` hunks; `CHANGELOG.md:33`.
- Found: the plan's convention "Neither `m0001_describe.py` nor `tests/test_m0001_*.py` is modified by either cutover patch; the edits in `m0001_convert.py` ... do not overlap any hunk context" was partly wrong. The code patch modifies four other `tests/test_m0001_*.py` modules and has four `m0001_convert.py` hunks, three of which re-point legacy-reader calls to `_legacy_loader()`, a constraint the new helper must respect (`PR-003`). The spec-sync claim missed the Section 4.9.6 diagram, AC-36, and the `CHANGELOG.md` entry that lists `--describe-limit` (`PR-004`). Fixed in place.

### Step R2

- Checked: E/V bijection (now 6/6 after adding E-06/V-06, `- Highest E allocated: 06`), the dependency graph (E-01 -> E-02 -> E-03; E-01 -> E-06; E-03 and E-06 -> E-04 -> E-05), `- Scope-Paths:`, `- Item-Dependencies: executed:80wub-vad39` (reviewed earlier in this sweep; it serializes two plans that both edit `m0001_metadata_v2.py`, `cli.py` and spec `45xew-rij49`, and holds no hazard), concrete evidence in each `V-*`, runtime-demonstration reachability (no `V-*` demands an observation beyond diffs, `--help` output and test output), and the gate's execution contract.
- Found: the gate lacked the open-questions line, scope fence, honesty rule, and conditional finalize ownership (`PR-005`). V-03 demanded a diff for a design that review replaced (`PR-001`). Fixed in place.

### Step R3

- Checked (full form): an inline value becomes a tracked public field without passing through the generation safeguards. Spec 4.2 SAFEGUARDS (OQ-31) require each value to pass `refuse_unsafe_descriptive` and the leak sanitizer. The original E-02 kept any non-empty inline value unchecked (`PR-002`). E-02 now runs `m0001_describe.validate`, which applies both checks plus the absolute-path check, and refuses the run on failure. No new subprocess, network, or permission surface: `--describe-limit 0` removes model calls rather than adding any.

### Step R4

- Checked: data integrity (AC-10 round trip; no truncation, consistent with OQ-31), architecture (smallest change point for the inline skip), anti-regression (`test_e08_cli_help_options_agy_refusal_header_model_limit_and_no_describe` keeps the `--no-describe` contract; existing fixtures with inline values use `--no-describe` or no journal), testing, KISS, right-sizing per E-item, and spec/documentation sync.
- Found: the original E-03 bundled two independent concerns (inline skip, `--describe-limit 0`) across three files and two test surfaces, and its inline skip added a `DescribeTarget` field and a `describe_all` branch with unspecified result accounting (`total_records`, `limit_skipped`, summary line). Leaving inline records out of `describe_targets` in `_plan_and_apply_stage2_locked` gives the same outcome with no change to `describe_all` (`PR-001`). E-04's outcome was not verifiable and did not cover the invalid-value refusal, helper/checkpoint agreement, or negative limits (`PR-006`). Fixed in place.

### Step S5

- Checked: `## Open questions` (`None open`) and the questions raised by `PR-001` to `PR-006`. The main policy question is whether maintainer decision OQ-22 ("a cheap model writes it for EVERY record") requires regenerating records that already carry a tool-written inline short description. Resolved from evidence as D-1 (reversible). Because it narrows the literal wording of a recorded maintainer decision, it is also surfaced to the human as a NON-blocking question in the lane outcome (`questions[0]`, `gates_verdict: false`). Other decisions D-2 to D-4 are reversible and recorded below.
- Sweep (s6): pass 1 added E-06/V-06 and `CHANGELOG.md` to `- Scope-Paths:`, so pass 2 re-read every item, the conventions, findings, proposed changes, diagram, scope check, spec sync section, and gate against the revised text, grepping for the superseded `has_inline_description`, the old "describe_all / ..." skip wording, and the old `ruleset` note. One stale V-03 demand (`git diff --stat` cannot show which function changed) was corrected in pass 2. No further change was needed after pass 2.
- AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | MEDIUM | IN-SCOPE | R4 right-sizing and KISS | Plan E-03/V-03 (pre-review text); `agent_workflows/migrations/m0001_describe.py:1074` `DescribeTarget`, `:1298-1326` and `:1402-1417` `describe_all`; `agent_workflows/migrations/m0001_metadata_v2.py:1885-1903` | E-03 bundled two independent concerns across three files. Its inline skip added a `DescribeTarget` field and a `describe_all` branch without saying how skipped records count in `total_records`, `limit_skipped`, or the summary line. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-03 now leaves inline-described records out of `describe_targets` in `_plan_and_apply_stage2_locked` and records `inline_kept`, with `describe_all` unchanged. New E-06/V-06 carries `--describe-limit 0`. Highest E is now 06. |
| PR-002 | HIGH | UNDER-SCOPE | R3 / spec 4.2 SAFEGUARDS (OQ-31) | Spec `45xew-rij49` `.aw/records/specs/approved/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md:742-751`; `agent_workflows/migrations/m0001_describe.py:75-108` `validate`; plan Goal vs E-02 (pre-review text) | E-02 kept any non-empty inline value verbatim with no validation, so an over-long, unsafe, or path-leaking hand-edited value would become a tracked public field, bypassing the bound and leak-sanitizer checks that every generated value must pass. The Goal ("valid") and E-02 ("non-empty") disagreed, and the invalid case was undefined. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-02 validates with `m0001_describe.validate` using the run's writer ruleset and raises `MigrationError` naming the record on refusal, never truncating or dropping it. E-01 adds this rule to spec 4.2; the Goal, diagram, E-04 case (2) and V-02 match. |
| PR-003 | MEDIUM | IN-SCOPE | R1 evidence and cutover compatibility | `.aw/system/cutover/metastore-code.cutover.patch` `m0001_convert.py` hunks `@@ -54,6`, `@@ -1180,7`, `@@ -1312,7`, `@@ -1876,7`; diff headers for `tests/test_m0001_any_repo.py`, `test_m0001_gate_marker.py`, `test_m0001_review_conversion.py`, `test_m0001_sidecar.py` | The "no overlap" convention was partly false. The new helper could also break after the cutover if it called a legacy reader that the patch re-points to `_legacy_loader()` (for example `artifact_meta.load_legacy_artifact`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Convention bullet corrected. E-02 limits the helper to `_parse_multiline_bullets`, `_parse_prompt_comment` and the research front-matter calls, and places it outside the hunk contexts. V-02 adds `git apply --check`. |
| PR-004 | MEDIUM | UNDER-SCOPE | R4 spec and documentation sync | Spec `45xew-rij49` `:297` (AC-36), `:1737` (4.9.6 node `S4`), `:1924` (5.2 step 4), `:2304-2313` (OQ-22); `CHANGELOG.md:33` | E-01 did not reconcile the OQ-22 "EVERY record" wording, the 4.9.6 diagram, the 5.2 step 4 "generated ... from the description journal" wording, or AC-36, and recorded no `aw specs note`. The pending 2.0.0 CHANGELOG entry that lists `--describe-limit` and `--no-describe` was not updated. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-01 now amends five places (with the reason tied to AC-10) and runs `aw specs note`. E-06 extends the CHANGELOG entry; `CHANGELOG.md` added to `- Scope-Paths:`. V-01 and V-06 demand the evidence. |
| PR-005 | MEDIUM | IN-SCOPE | R2 G / S7 execution contract | `.aw/system/workflows/plan-review/steps/s7-finalize.md`; plan gate (pre-review text) | The gate lacked the open-questions line, the scope fence with `--scope-reason`/`--scope-ack`, the paste-actual-output honesty rule, and conditional finalize ownership, and it instructed `aw ipd finalize` unconditionally. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Gate rewritten. It now has runner-versus-hand-run finalize ownership, a stop only if a cutover patch no longer applies, and an instruction not to touch the gitignored journal (carried by `66zar-wuj71`). |
| PR-006 | MEDIUM | UNDER-SCOPE | R4 D/E testing | Plan E-04/V-04 (pre-review text) | E-04 did not test the invalid-value refusal, agreement between the helper and the checkpoint, `inline_kept`, negative limits, or counted runner invocations; its expected outcome ("All new and existing ... tests pass") was not verifiable. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-04 lists cases (1) to (5) with the assertion each must make, using a fake runner that counts invocations; V-04 demands the quoted assertion per case. |

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| Goal | Keep valid inline values; `--describe-limit 0` | Adds refusal of an invalid inline value | PR-002 |
| E-01 | Amend 4.2 and 5.2 step 4 | Five amendments (4.2 fill rule and refusal, journal, 5.2 step 4 and 4.9.6 `S4`, AC-36) plus `aw specs note` | PR-004 |
| E-02 | Helper and unchecked guard | Helper limited to cutover-safe parsers; guard validates and refuses | PR-002, PR-003 |
| E-03 / E-06 | One item with two concerns | E-03 inline filter in stage 2; E-06 `--describe-limit 0` and CHANGELOG | PR-001, PR-004 |
| E-04, V-01 to V-06 | Loose cases and evidence | Five asserted cases; evidence per obligation; new V-06 | PR-006 |
| Conventions, diagram, spec sync, gate, cohesion rationale | Partly wrong overlap claim; no invalid branch; short gate | Corrected and completed | PR-003, PR-005 |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | Does maintainer decision OQ-22 ("a cheap model writes it for EVERY record") require regenerating records that already carry a tool-written inline short description? | No: keep a valid inline value verbatim and generate only for the other records; surface the reading to the human as a non-blocking question. | Regenerate every record and move the inline value into a body section (needs a `m0001_verify` change outside this plan and spends model calls on about 278 records); regenerate and drop the inline value (violates AC-10). | Spec `45xew-rij49` AC-10 (line 272, "loses no information"); 4.2 `WHO WRITES IT` names creating commands and setters as writers; the OQ-22 measurement (line ~731) counted only `Scope`/`Summary`/title/`Concern` sources, before the phase-B writer added `Short-Description` (commit `4e0b74231`, 2026-11-16); `m0001_verify.py:955-959` already requires the legacy value; OQ-30 lets a setter change `short_description` on any log after the cutover. | yes |
| D-2 | Where should inline-described records be skipped? | Leave them out of `describe_targets` in `_plan_and_apply_stage2_locked`. | A `DescribeTarget.has_inline_description` field and a `describe_all` branch (original plan). | `m0001_metadata_v2.py:1885-1909` builds the target list in one place; a filter needs no change to `describe_all` result accounting. | yes |
| D-3 | What happens to an inline value that fails validation? | Refuse the run with `MigrationError` naming the record and reason. | Keep it unchecked (bypasses OQ-31 safeguards); replace it with a generated value (loses it, AC-10); truncate (OQ-31 forbids). | Spec 4.2 SAFEGUARDS (OQ-31, lines ~742-751); the `Malformed integer Order` refusal in `build_record_log` (`m0001_convert.py:1294-1297`). | yes |
| D-4 | Should the pending CHANGELOG entry change? | Yes, extend the 2.0.0 entry that lists the options. | Leave it to release notes. | `CHANGELOG.md:33` already documents `--describe-limit` and `--no-describe` for the pending release; plans in this repository add changelog lines (commit `d5c3c3109`). | yes |
