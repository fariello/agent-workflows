---
subject: 72qoh-duz54
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/72qoh-duz54.jsonl; use aw show 72qoh-duz54; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 72qoh-duz54

## Round 1

This review ran non-interactively in an isolated review-sweep lane worktree (run `run-20261124T195117Z-1319864`, HEAD `7af52b8ac`). The target plan `.aw/records/plans/pending/20261121-fixturecodemod-01-72qoh-duz54-preserve-concern-and-scope-bullets-in-fixture-codemod-plan-s.ipd.md` was committed and unmodified (last commit `454131249`), so no pre-review snapshot commit was made. Before and after edits, `aw ipd lint --phase author --agent` returned `clean` with zero findings.

The review read backlog item `55sef-zug17` (graduated, `Work-Kind: bug`, `Blocks-Release: next`), `tools/fixture_codemod.py::_plan_site` (the `norm in ("concern", "scope") and inferred_type == "ipd": continue` branch), `ModuleResult.totals`, `analyze_module`, `apply_rewrites_to_source`, `tests/record_builder.py::RecordBuilder.plan` and `_apply_raw_fields`, `agent_workflows/ipd_authoring.py::_AUTHORING_PLACEHOLDERS` and `authoring_placeholders_resolved`, `agent_workflows/ipd_lint.py::lint_text`, `LintResult`, `_draft_ready_advisory`, and `C_DRAFT_READY`, `tests/test_fixture_codemod.py`, `tests/test_fixture_codemod_slow.py`, `tests/slow_allowlist.txt`, and executed plans `96joc-von20`, `93rer-tuc90`, and `36koq-piq50`. Scratch probes under `/tmp/opencode/72qoh-duz54/` (no repository writes) measured:

- The defect reproduces: on a four-site fixture (static IPD, lowercase-label plus f-string IPD, `Status: EXECUTED` IPD, spec), unpatched `_plan_site` emits empty `raw_fields` for the IPD sites, and a subprocess `--apply` refuses all three IPD sites as `not-equivalent`.
- The one-branch fix (`raw_fields_code[{"concern": "Concern", "scope": "Scope"}[norm]] = vexpr.code`) yields `raw_fields` `{'Concern', 'Scope'}` with `rewrite_class` `standard`, `{'Status', 'Concern'}` with `invalid-input` on the invalid sibling, leaves the spec site refused `unsupported-shape`, and a subprocess `--apply` reports `rewrites 3, refusals 1, not-equivalent 0, equivalent True`.
- A literal IPD with real values but no body headings lints `error` (`IPD-H202` x8, `IPD-Z601`), while its skeleton-built rewrite lints `conforming`. Both carry the `check.ipd-draft-ready-to-review` advisory.
- `RecordBuilder().plan(..., raw_fields={"Concern": "", ...})` renders `- Concern: ` (the overwrite path works with an empty value too).
- `tests/test_fixture_codemod.py` baseline: `11 passed in 7.96s` under `-n 0`; each subprocess case costs about 1.1 s.
- `git grep -l -E '"- (Concern|Scope): '` over `tests/test_*.py`: 54 modules at authoring commit `39400b74c`, 6 at HEAD. All 8 codemod sites in those 6 modules refuse for unrelated reasons (`legacy-format subject`, `setter-byte assertion`).
- `aw sanitize --agent` at HEAD: `clean`, 7188 files checked.

`AW-TIER: standard`
`AW-REVIEW: DONE`

### Step T

1. No: no spec, CLI flag, refusal reason code, or file format changes; the codemod's JSON report gains `raw_fields` entries it already supports.
2. No: none of the guard modules is touched; the change is one branch in a standalone maintenance tool plus tests.
3. Moderately: 4 E-items, one production branch, a new fixture, and edits to two test modules and the slow allowlist.
4. Yes: `- Scope-Paths:` lists every file; it covers the fallback move into the slow module that E-02 item 3 allows.
5. Low to medium: a wrong mapping would make codemod rewrites diverge from the original literals, but the apply-time equivalence proof refuses any such site.

Tier: standard.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| Concern | "34 test modules (45 IPD rewrite sites measured on `HEAD`)" | 54 modules at `39400b74c`, 6 at HEAD with all 8 sites refused for other reasons; the defect stays live for future runs | PR-004 |
| E-01 | No instruction for the stale branch comment; non-IPD check unstated | Replace the comment; spec `- Concern:` still refuses `unsupported-shape` | PR-007 |
| E-02 item 1 | Fixture asserted `lint_text(...).disposition == "conforming"`; fixture tests' execution path unstated | Four exact sites with assertions that hold on literal and rewrite; `conforming` forbidden on a heading-less literal; fixture runs only under E-03 | PR-001, PR-003 |
| E-02 item 2 | Unspecified mix of dry-run and in-process tests | One dry-run subprocess call with exact totals and per-site assertions, plus one rendered-text test | PR-005 |
| E-02 item 3 | Bound only confirmed | Fallback to the slow module per `96joc-von20` if the bound is exceeded | PR-005 |
| E-03 | `totals["rewrites"] == 2`; one `rewrite_class` for all sites | `rewrites == 3`, `refusals == 1`, per-site classes; nested pytest shaped like `test_case_h` | PR-002 |
| E-04 | Ran pre-transition lint inside the item it gates; "lint" in outcome | Lint and finalize moved to the gate clause; typecheck labeled no-regression | PR-006 |
| Project conventions | Single baseline | Adds the review measurement and `96joc-von20` E-09 | PR-005 |
| F-04 | 34 modules, 45 sites, now-rewritten examples | Measured counts at both commits and their refusal reasons | PR-004 |
| Ordered changes 4, flowchart, Required tests | Pre-transition lint among the E-04 gates | Lifecycle gate listed separately | PR-006 |
| Deferred row 1 | "the 34 repository test modules" | "already done by hand for most of them" | PR-004 |
| V-02, V-03, V-04 | Vague assertion demands; V-04 demanded pre-transition lint `clean` | Exact assertion lines and counts; V-04 drops the lint demand | PR-002, PR-005, PR-006 |
| Gate POST-GATE LIFECYCLE | Finalize without `aw ipd begin` | Runner owns begin and finalize; standalone executor runs begin, then the work commit, then finalize | PR-006 |

#### Issues

- None remaining. Lint reports zero findings after revision; the plan contains no em or en dashes.

### Step R1

- Checked: every cited symbol exists at HEAD: `_plan_site`, `_parse_bullet_site`, `_template_to_value_expr`, `_is_known_ipd_non_skeleton_role`, `F01_PATTERN`, `ModuleResult.totals`, `analyze_module`, `apply_rewrites_to_source`, `RecordBuilder.plan`, `_apply_raw_fields`, `set_legacy_bullet_line`, `build_skeleton`, `_AUTHORING_PLACEHOLDERS`, `authoring_placeholders_resolved`, `lint_text`, `C_DRAFT_READY`, `_draft_ready_advisory`, `check_engine.check_ipd_draft_ready`. Executed plan `36koq-piq50` exists at the cited `Carrier-Evidence` path; backlog items `96pah-woy68` and `78puf-pox35` exist.
- F-04 and the Concern reported 34 modules and 45 sites. Neither number reproduces: the counts are 54 at authoring and 6 at HEAD, and no HEAD site reaches `_plan_site`'s rewrite path (PR-004).

### Step R2

- Checked: E/V bijection 4/4; `Highest E allocated: 04` unchanged; dependencies E-01 -> E-02 -> E-03 -> E-04 are acyclic. `From-Backlog: 55sef-zug17`, `Work-Kind: bug`, and `Blocks-Release: next` match the backlog item.
- E-02 item 1 demanded `disposition == "conforming"` on a fixture literal; a literal that lacks body headings lints `error` while its rewrite lints `conforming`, so the demand either fails on the original or forces a `not-equivalent` refusal (PR-001).
- E-03 demanded `totals["rewrites"] == 2` and one `rewrite_class == "standard"` while E-02 requires an invalid-sibling site and a non-IPD site in the fixture (PR-002).
- The plan put assertions inside a `.py.txt` fixture without saying that only E-03's apply proof and nested pytest execute them (PR-003).
- E-04 ran `aw ipd lint --phase pre-transition` inside the item whose `pending` state makes that lint refuse, and ordered `aw ipd finalize` without `aw ipd begin` (PR-006).

### Step R3

- Checked: no new subprocess, filesystem, network, or untrusted-input surface. `vexpr.code` is the same expression source the branch already emits for other `raw_fields` entries; the apply-time proof still reverts any non-equivalent site. No security finding.

### Step R4

- Checked (KISS): the fix is one branch body; declining new `RecordBuilder.plan` keyword parameters and an `F01_PATTERN` change is justified by repository evidence (`tests/test_finalize_sendback.py`, `tests/test_attention.py` already pass `raw_fields={"Concern": ...}`).
- Checked (performance): `tests/test_fixture_codemod.py` has about 2 s of headroom under its 10-second serial bound, enough for one more subprocess call; E-02 now allows exactly one and names the fallback (PR-005).
- Checked (code pinning): the `rg -n "inspect\.|getsource"` checks are hygiene greps over test files, not tests that read production source. Evaluating the codemod's emitted `replacement` string is an output assertion and complies with P16.
- E-01 left the branch comment `# Template-owned IPD skeleton bullets (not in REGISTRY["ipd"]).`, which would misdescribe the new behavior (PR-007).

### Step S5

- Checked: no question needs a human. OQ-01 stays resolved; every revision rests on measured repository behavior.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | MEDIUM | IN-SCOPE | G executability | Probe: heading-less literal lints `error` (`IPD-H202` x8, `IPD-Z601`); skeleton-built rewrite lints `conforming` | A fixture assertion of `disposition == "conforming"` fails on the original literal or forces a `not-equivalent` refusal. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-02 item 1 forbids it unless the literal carries every required heading; the fixture asserts `C_DRAFT_READY` among advisories instead. |
| PR-002 | MEDIUM | IN-SCOPE | V correctness | Probe on the four-site fixture: `rewrites 3, refusals 1, not-equivalent 0`; `ModuleResult.totals` | `totals["rewrites"] == 2` and a single `standard` class contradict the fixture E-02 requires. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-03 and V-03 assert `rewrites == 3`, `refusals == 1`, and per-site classes. |
| PR-003 | LOW | IN-SCOPE | G executability | `tests/test_fixture_codemod_slow.py::test_case_h_rewritten_fixture_module_tests_pass` runs the rewritten fixture under nested pytest; the core module never imports `.py.txt` fixtures | The plan did not say which step executes the fixture's own assertions. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-02 item 1 states that only E-03's apply proof and nested pytest run them. |
| PR-004 | LOW | IN-SCOPE | R1 references | `git grep` for `"- Concern: "` or `"- Scope: "` literals over `tests/test_*.py`: 54 at `39400b74c`, 6 at HEAD; `analyze_module` refuses all 8 HEAD sites for other reasons | "34 test modules (45 IPD rewrite sites measured on HEAD)" does not reproduce and overstates current impact. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Concern, F-04, and deferred row 1 carry the measured counts and state the defect is live for future runs. |
| PR-005 | LOW | IN-SCOPE | Performance / testability | `11 passed in 7.96s`; each subprocess case about 1.1 s; `96joc-von20` E-09 fallback rule | Unbounded new dry-run calls could breach the 10-second bound; assertions were unspecified. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-02 item 2 allows one subprocess call with exact assertions; item 3 names the slow-module fallback. |
| PR-006 | MEDIUM | IN-SCOPE | Lifecycle | `aw ipd finalize --help` ("Validates the matching `aw ipd begin` receipt"); pre-transition lint refuses a `pending` E-item | E-04 ran pre-transition lint on itself and the gate ordered finalize without begin. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Lint and finalize moved to POST-GATE LIFECYCLE: runner-owned under `aw oc run`/`aw agy run`; otherwise begin, work commit, finalize. |
| PR-007 | LOW | IN-SCOPE | Maintainability | `_plan_site` comment `# Template-owned IPD skeleton bullets (not in REGISTRY["ipd"]).` | The stale comment would misdescribe the fixed branch. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-01 replaces it and states the spec-refusal invariant. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | What should the fixture assert about lint? | `C_DRAFT_READY` among advisories plus `authoring_placeholders_resolved` | `disposition == "conforming"` (rejected: literal and rewrite disagree) | Probe; PR-001 | yes |
| D-2 | How many subprocess calls may the core module add? | One `--dry-run`, with the slow-module fallback | Several (rejected: about 2 s headroom) | Baseline timing; PR-005 | yes |
| D-3 | Review tier | standard | simple, deep | Step T answers 3 and 5 | yes |

### Plans reviewed and not reviewed

- ELIGIBLE: 72qoh-duz54 (reviewed; APPROVE WITH REVISIONS APPLIED; PR-001..PR-007 FIXED)
- NOT REVIEWED: (none)

## Round 2

This re-review ran non-interactively in an isolated review-sweep lane worktree (`run-20261204T173843Z-3287941`) after `72qoh-duz54` was demoted from `approved` to `to-review` (`stale-review` following the `45xew-rij49`/`85zam-nus69` metadata-v2 log-format cutover). The target plan `.aw/records/plans/pending/20261121-fixturecodemod-01-72qoh-duz54-preserve-concern-and-scope-bullets-in-fixture-codemod-plan-s.ipd.md` was committed and unmodified, so no pre-review snapshot commit was made. Preflight `aw ipd lint --phase author --agent` returned `clean` (`0` findings).

Static inspection and an isolated temporary-directory probe (zero repository writes) confirmed that `tools/fixture_codemod.py::_plan_site` still drops `- Concern:` and `- Scope:` bullets on IPD fixtures, while `tests/record_builder.py::RecordBuilder.plan` (`RECORD_FORMAT == "log"`) now renders `raw_fields={"Concern": ..., "Scope": ...}` as `## Concern` and `## Scope` body sections ahead of `## Goal` via `_apply_raw_fields_to_text` and `_upsert_body_section_before_goal` rather than overwriting legacy `- Concern: TODO.` / `- Scope: TODO.` bullets. As a result, the Round 1 fixture assertions (`read_text(...).fields["concern"]`, `authoring_placeholders_resolved`, `C_DRAFT_READY`, and `- Concern:` / `- Scope:` lines on the rendered rewrite) and the `< 10s` serial wall-time bar on `tests/test_fixture_codemod.py` (which now measures `11 passed in 10.68s` unmodified) had become unsatisfiable. All five findings (`PR-201` through `PR-205`) were fixed in place and reconciled across the entire plan, including both Mermaid diagrams.

`AW-TIER: standard`
`AW-REVIEW: DONE`

### Step T

1. No: no spec, CLI flag, refusal reason code, or file format changes; the codemod's JSON report gains `raw_fields` entries (`"Concern"`, `"Scope"`) that the schema already supports.
2. No: none of the guard modules is touched; the change is one branch in a standalone maintenance tool plus tests.
3. Moderately: 4 E-items across one production branch, a new fixture module, two test modules, and `tests/slow_allowlist.txt`.
4. Yes: `scope_paths` (inspected via `aw show 72qoh-duz54`) lists all five files (`tools/fixture_codemod.py`, `tests/test_fixture_codemod.py`, `tests/test_fixture_codemod_slow.py`, `tests/fixtures/fixture_codemod/ipd_concern_scope.py.txt`, `tests/slow_allowlist.txt`).
5. Low to medium: a wrong field mapping would cause rewritten IPD test fixtures to lose or misplace `Concern`/`Scope` sections, though the apply-time equivalence proof reverts non-equivalent sites.

Tier: standard.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| Concern, Scope, Goal | Described legacy `build_skeleton` `Concern: TODO.` / `Scope: TODO.` bullets, `authoring_placeholders_resolved`, `C_DRAFT_READY`, and `6` matching HEAD modules | Describes post-cutover log-format `RecordBuilder.plan` `## Concern` / `## Scope` body sections via `_apply_raw_fields_to_text` / `_upsert_body_section_before_goal` and `12` matching HEAD modules (2 rewriting) | PR-201, PR-202, PR-204 |
| E-01 | Cited removed `_apply_raw_fields` and `set_legacy_bullet_line` overwriting `TODO.` bullets | Cites `_apply_raw_fields_to_text` and `_upsert_body_section_before_goal` emitting `## Concern` and `## Scope` body sections ahead of `## Goal` and updates the branch comment accordingly | PR-202 |
| E-02, V-02 | Fixture asserted `authoring_placeholders_resolved`, `C_DRAFT_READY`, and `read_text(...).fields["concern"]`; core test spawned a subprocess and demanded module total `< 10s` | Fixture asserts `read_text` id/status plus Concern/Scope text containment (holds on legacy literal and log-format rewrite; fails unpatched); site (ii) exercises lowercase + mixed f-string + single-placeholder f-string; core test runs in-process (`< 0.5s`, `0 unlisted slow tests`) and verifies `## Concern` / `## Scope` ahead of `## Goal` | PR-201, PR-203 |
| E-03, V-03 | Asserted `rewrites == 3` and `'Concern':` | Adds `sites == 4`, `standard_rewrites == 2`, `invalid_input_rewrites == 1`, `'Scope':`, and Round 2 temp-dir probe baseline (`3` `not-equivalent` unpatched -> `0` patched) | PR-201 |
| Project conventions, Findings (F-02..F-05), Proposed changes, Mermaid diagrams, Deferred, OQ-01 | Cited removed `_apply_raw_fields`, `set_legacy_bullet_line`, `_COMPLETE_PLAN`, stale `test_finalize_sendback.py` / `test_attention.py`, and pre-cutover `7.96s` timing | Reconciled every symbol, claim, measurement (`10.68s` core / `5.53s` slow), and both Mermaid diagrams (`erDiagram`, `flowchart TD`) to current HEAD | PR-202, PR-203, PR-204 |
| E-04, Scope check, V-04, Approval and execution gate | Referenced legacy front-matter bullets (`- Scope-Paths:`, `- Status: approved`, `- Item-Dependencies: none`, `- Blocks-Release: next`) | Uses post-cutover metadata-log field names (`scope_paths`, `status`, `item_dependencies`, `blocks_release`, inspected via `aw show 72qoh-duz54`) | PR-205 |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | - | None remaining. Every post-cutover discrepancy was verified statically and demonstrated in an isolated temp-dir probe; the plan has zero em or en dashes. | - | - | - |

### Step R1

- Checked: `tools/fixture_codemod.py` (`_plan_site`, `_parse_bullet_site`, `_template_to_value_expr`, `_is_known_ipd_non_skeleton_role`, `F01_PATTERN`, `ModuleResult`, `analyze_module`, `apply_rewrites_to_source`), `tests/record_builder.py` (`RECORD_FORMAT`, `RecordBuilder.plan`, `_apply_raw_fields_to_text`, `_upsert_body_section_before_goal`, `_normalize_raw_key`, `_validate_fields`), `agent_workflows/migrations/m0001_convert.py::FIELD_DESTINATIONS`, `agent_workflows/artifact_meta.py` (`registry_fields`, `read_text`), `agent_workflows/ipd_authoring.py` (`build_skeleton`, `_AUTHORING_PLACEHOLDERS`, `authoring_placeholders_resolved`), `agent_workflows/ipd_lint.py` (`lint_text`, `C_DRAFT_READY`, `_draft_ready_advisory`), `agent_workflows/check_engine.py::check_ipd_draft_ready`, `agent_workflows/attention.py::_extract_detail`, `tests/test_fixture_codemod.py`, `tests/test_fixture_codemod_slow.py`, `tests/slow_allowlist.txt`, `tests/test_ipd_lint.py::_conforming_child`, `tests/test_readers_attention.py::test_short_description_wins_over_extract_detail_fallback`, `tests/test_record_builder.py::RecordBuilderGoldenTests`, `tests/test_finalize_sendback.py`, `tests/test_attention.py`, `tests/test_run_selection_policy.py`, `tools/README.md`, `Makefile`, backlog `55sef-zug17`, `96pah-woy68`, `78puf-pox35`, executed plan `36koq-piq50`, and sibling pending plans `37yov-xey14` and `39vuq-duf77`.
- Found removed/superseded symbols and stale rationale (`PR-202`) and stale HEAD corpus count (`PR-204`). All repaired and swept.

### Step R2

- Checked: E/V bijection 4/4 (`E-01..E-04` -> `V-01..V-04`), `highest_e_allocated: 04`, acyclic dependencies `E-01 -> E-02 -> E-03 -> E-04`, `scope_paths` (5 files), `item_dependencies: []`, `from_backlog: 55sef-zug17`, `blocks_release: next`, post-gate lifecycle contract (runner vs standalone `begin` + work commit + `finalize`).
- Found unsatisfiable post-cutover test assertions in `E-02`/`V-02`/`E-03`/`V-03` (`PR-201`), unsatisfiable `< 10s` module-total bar (`PR-203`), and legacy bullet names for `72qoh-duz54`'s own metadata (`PR-205`). All repaired and verified by isolated temp-dir probe and `aw ipd lint --phase review-finalize --agent`.

### Step R3

- Checked: full security/privacy rubric (identity/authorization, trust-boundary input validation, subprocess/file/network safety, data/logging exposure, privileged bypasses). `vexpr.code` comes from AST-parsed local test literals validated by `ast.parse(replacement, mode="eval")`; `apply_and_prove_module` reverts atomically on mismatch or exception; `E-02` evaluates the static replacement string in an isolated `{"RecordBuilder": RecordBuilder}` namespace; `E-04` runs `aw sanitize --agent`. No security finding.

### Step R4

- Checked: correctness and data integrity, architecture/reuse (`raw_fields` body-section upsert in `RecordBuilder.plan`), anti-regression invariants (`F01_PATTERN`, non-IPD refusal, `standard` vs `invalid-input`, golden tests), testing/verification (in-process dry-run + slow subprocess apply equivalence + nested pytest), KISS/P16 compliance, right-sizing (4 E-items, 5 `scope_paths`, one focused pass per E-item), and spec/documentation sync (`tools/README.md` verified accurate as N/A).

### Step S5

- Checked: `OQ-01` remains resolved with updated post-cutover repository citations and temp-dir demonstration. No open question requires human input; every Round 2 decision is reversible and recorded below.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-201 | BLOCKER | IN-SCOPE | R2 Executability / Testing | `tests/record_builder.py:79` (`RECORD_FORMAT = "log"`), `tests/record_builder.py:443-486` (`_apply_raw_fields_to_text`), `tests/record_builder.py:319-348` (`_upsert_body_section_before_goal`), `agent_workflows/ipd_authoring.py:155-168` (`_AUTHORING_PLACEHOLDERS`), `agent_workflows/artifact_meta.py:5388` (`read_text`) | Post-cutover `RecordBuilder.plan(..., raw_fields=...)` renders `## Concern` and `## Scope` body sections (not `- Concern:`/`- Scope:` bullets), `read_text` returns only mirror keys (`id`, `status`), and `build_skeleton` keeps body `TODO` markers; E-02's assertions (`fields["concern"]`, `authoring_placeholders_resolved`, `C_DRAFT_READY`, and `- Concern:` lines) crash or fail on the rewrite and cause E-03 to refuse sites as `not-equivalent`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Rewrote E-02, V-02, E-03, and V-03 for log-format assertions (verified via isolated temp-dir probe: 3 `not-equivalent` unpatched, 0 patched, 4/4 nested tests passing); strength: very strong. |
| PR-202 | HIGH | IN-SCOPE | R1 References / Diagrams | `tests/record_builder.py:443` (`_apply_raw_fields_to_text`), `agent_workflows/artifact_meta.py` (`set_legacy_bullet_line` removed), `tests/test_run_selection_policy.py` (`_COMPLETE_PLAN` removed), `tests/test_readers_attention.py:721-759`, `tests/test_ipd_lint.py:132`, `tests/test_finalize_sendback.py` | Plan prose, `F-02`, `F-03`, `OQ-01`, `Deferred`, and both Mermaid diagrams cited removed symbols (`_apply_raw_fields`, `set_legacy_bullet_line`, `_COMPLETE_PLAN`) and superseded legacy-bullet placeholder/detail-extraction behavior. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Swept and updated all affected sections and both Mermaid diagrams to cite live post-cutover symbols and verified log-format behavior; strength: very strong. |
| PR-203 | MEDIUM | IN-SCOPE | R2 Executability / R4 Performance | `tests/test_fixture_codemod.py` unmodified baseline measured `11 passed in 10.68s` under `-n 0` (`0 unlisted slow tests`, max `1.47s`); sibling plans `37yov-xey14`, `39vuq-duf77` | E-02/V-02 demanded both a new subprocess `--dry-run` call in `tests/test_fixture_codemod.py` and a module total `< 10s`, which is already exceeded by the unmodified baseline. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Changed E-02/V-02 to fast in-process dry-run tests (`< 0.5s`, `0 unlisted slow tests`), matching `37yov-xey14` and `39vuq-duf77`, while keeping the subprocess CLI test in E-03 (`tests/test_fixture_codemod_slow.py`); strength: very strong. |
| PR-204 | LOW | IN-SCOPE | R1 References | `git grep -l -E '"- (Concern|Scope): ' -- 'tests/test_*.py'` (12 modules at HEAD); `tools/fixture_codemod.py::analyze_module` on `tests/test_check_engine.py:839` and `tests/test_cutover_log_lifecycle_and_hooks.py:458` | `Concern` and `F-04` stated only 6 modules remained with 0 sites reaching `_plan_site`'s rewrite path; current HEAD has 12 matching modules and 2 live IPD sites that reach `_plan_site` with `raw_fields={}`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `Concern` and `F-04` with the measured HEAD counts while keeping repository test-module rewrites out of scope; strength: strong. |
| PR-205 | LOW | IN-SCOPE | R2 Executability | `.aw/records/meta/72qoh-duz54.jsonl`, `aw show 72qoh-duz54` | `E-04`, `Scope check`, `V-04`, and `Approval and execution gate` referred to `72qoh-duz54`'s own metadata using removed legacy bullet names (`- Scope-Paths:`, `- Status: approved`, `- Item-Dependencies: none`, `- Blocks-Release: next`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced with post-cutover metadata-log field names inspected via `aw show 72qoh-duz54`; strength: strong. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | How should the `ipd_concern_scope.py.txt` fixture assert `Concern` and `Scope` preservation across legacy literal and log-format rewrite? | Assert `artifact_meta.read_text` identity/status (`id6`, `status` / `legacy_raw_status`) plus containment of the Concern/Scope text in `text`, and verify `## Concern` / `## Scope` ahead of `## Goal` on the evaluated replacement | Keep `fields["concern"]`, `authoring_placeholders_resolved`, and `C_DRAFT_READY` (rejected: fails on log-format `RecordBuilder.plan` rewrite and triggers `not-equivalent`) | `tests/record_builder.py:443-486`; temp-dir probe; PR-201 | yes |
| D-2 | How should `tests/test_fixture_codemod.py` test `--dry-run` without breaching slow-test hygiene on a `10.68s` baseline? | Run the new `--dry-run` JSON checks in-process (`fixture_codemod.main` or `analyze_module` + `aggregate_results`, `< 0.5s`) and keep the subprocess CLI test in `tests/test_fixture_codemod_slow.py` | Add another subprocess call to `tests/test_fixture_codemod.py` (rejected: baseline already `10.68s`) | Solo timing run (`11 passed in 10.68s`); sibling plans `37yov-xey14`, `39vuq-duf77`; PR-203 | yes |
| D-3 | Review tier for Round 2 | standard | simple, complex | Step T answers 3 and 5 | yes |

### Plans reviewed and not reviewed

- ELIGIBLE: .aw/records/plans/pending/20261121-fixturecodemod-01-72qoh-duz54-preserve-concern-and-scope-bullets-in-fixture-codemod-plan-s.ipd.md (reviewed; APPROVE WITH REVISIONS APPLIED; PR-201..PR-205 FIXED)
- NOT REVIEWED: (none)
