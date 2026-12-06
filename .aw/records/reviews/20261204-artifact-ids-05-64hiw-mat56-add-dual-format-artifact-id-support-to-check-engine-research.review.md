---
subject: 64hiw-mat56
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/64hiw-mat56.jsonl; use aw show 64hiw-mat56; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 64hiw-mat56

## Round 1

This review ran in the isolated review-sweep lane worktree `review-sweep-run-20261204T153805Z-3038231`. The plan was committed and clean at HEAD `5c753964b`, so no pre-review snapshot commit was needed. Before edits, `aw ipd lint --phase author --agent` returned `clean` (exit 0, 0 findings). Static reading only; no test suite was run.

### Step T

1. Yes; it changes the shared artifact-ID validation contract read by `check_engine` rules, `ipd_schema` metadata/dependency/carrier parsing, the `ipd_lint` orchestrator row grammar (`ORCH_ROW_GRAMMAR`, also consumed by `production_checks`), and `research_contract`'s public re-exports.
2. No; none of the four modules guards private data, commits, worktree isolation, merges, or the sandbox.
3. No; 4 execution items in 1 task group across 4 related ID-consuming modules plus 1 new test file.
4. Yes; `scope_paths` in `.aw/records/meta/64hiw-mat56.jsonl` names the 5 work files and the plan file. One known out-of-scope test edit (`tests/test_ipd_schema.py`) is now named in E-02 with a finalize `--scope-reason`.
5. Yes; a too-loose validator would accept malformed ids repository-wide, and a missed site would silently drop new-format records from checks and release-gate lookups (`find_from_backlog_plans` feeds `evaluate_blocking_close`). The change is code-only and reversible.

AW-TIER: standard

### Step R1

- Checked: every symbol and line the plan cites in `agent_workflows/check_engine.py` (all 19 `_ID6_RE` / `_core.ID6_RE` hits, `_CITED_SPEC_TOKEN_RE` at 10758 and its use in `parse_cited_spec_ids` at 10854, `_is_real_id6` at 2201), `agent_workflows/ipd_schema.py` (`classify_source_link` 290, `validate_metadata` 561, `_parse_item_dependency_edge` 956/969/996, `CARRIER_ID6_RE` 1817, `parse_carrier_ids` 1836), `agent_workflows/ipd_lint.py` (`ORCH_ROW_GRAMMAR` 291-297, `_ORCH_ROW_RE` 325, `_overlay_state_into_meta_fields` 754, `_child_id6_index` 2931), `agent_workflows/research_contract.py` (re-exports 39-44, `_CITE_RSCH_RE` 52, `iter_id6_citations` 69, `_CORE_RE` 297, `validate_frontmatter` 537); `artifact_core.py` (current `ID6_RE`/`is_valid_id6`; the dual-format helpers are absent and are delivered by `93day-tot39` E-01); spec `76yeh-wib20` R1, R4, R5, AC-1, AC-2; sibling scope paths (`30zam-viv94`, `70xom-bav38`, `46guc-fag89`, `66bit-yoh27`); the `12cub-gaj65` child table.
- Found: six symbol names in E-01/E-02 and the conventions section do not exist (PR-001); five live `check_engine` sites were omitted (PR-002); the public research re-exports had no stated disposition while Order 09 callers depend on them (PR-003); one existing test pins an error string the plan changes (PR-004).

### Step R2

- Checked: E/V bijection (4/4, E-01..E-04 to V-01..V-04), dependency chain E-01 -> E-02 -> E-03 -> E-04, `item_dependencies: executed:93day-tot39` (correct: every new helper comes from `93day-tot39`), `scope_paths` against every file the steps edit, concrete evidence demands in each V item, the execution contract in `## Approval and execution gate` (approval and spec gate, scope fence without a stop directive, paste-real-output rule, `aw commit` path-scoped commit, conditional runner/standalone finalize ownership).
- Found: V-01/V-02 demanded generic "passing output" without naming each unit or a completion check that every site was switched (PR-005); E-03 asserted trailing-newline rejection against units that strip or tokenize whitespace by design, which would make the tests unwritable as stated (PR-006). The execution contract is complete.

### Step R3

- Checked (full form, standard tier):
  - Input validation and trust boundary: ids come from repository records (metadata logs, front matter, filenames, plan text). The plan keeps whole-token `\A...\Z` matching with `re.ASCII`, so non-ASCII digits, fullwidth digits, and Unicode hyphens are rejected; the `meta/<id>.jsonl` stem checks (`_indexed_meta_logs`, `_resolve_staged_item_id`) stay whole-token, which keeps path segments confined.
  - Free-text extraction: `parse_cited_spec_ids` keeps its `tok in known` inventory filter after switching to `iter_artifact_ids_in_text`, satisfying spec R4.3's resolve-before-acting rule; `_CITE_RSCH_RE` uses non-consuming lookarounds so `RSCH-43bim-tox820` is not truncated into a false match.
  - Abuse and widening: keeping `research_contract.is_valid_id6` six-character prevents an unreviewed widening of `research_cmd`/`research_index` validation ahead of Order 09.
  - No network, shell, secret, or write paths are added.

### Step R4

- Checked: correctness of each site switch (all are whole-token today, so `fullmatch`/`match` semantics are preserved under `\A...\Z`); `_is_real_id6` digit discrimination (new-format ids always contain digits, so no change needed); `_ORCH_ROW_RE` flag change versus `tests/test_orchestrator_row_grammar_source.py` (`.pattern` equality is unaffected by flags); `production_checks._compute_spec_trace_coverage` skips orchestrator rows via `_ORCH_ROW_RE.match`, so widening the row grammar keeps that skip correct for new-format rows; backward compatibility for legacy `[0-9a-z]{6}` ids at every site.
- Found: PR-002 (functional gap: `_normalize_id6_filter` would silently empty release-gate filters and `find_from_backlog_*` would block closing a new-format backlog item) and PR-004 (an existing test row would fail on the reworded `validate_metadata` error). Both fixed in place.
- Spec and documentation sync check: `## Spec / documentation sync` correctly defers spec and CLI-help text to Order 16 (`79soz-mad25`); this plan changes no user-facing documentation.

### Step S5

- Checked: `## Open questions` (`None blocking.`). Every finding has Low remediation risk and was resolved from repository evidence (cited code, sibling scope paths, and the existing test); none needs a maintainer decision. Spec `76yeh-wib20` is still `to-review`; the plan's execution contract already requires its approval before execution, so it is not a review blocker.

### Pass 2

- Re-ran checks: R1, R2, P, and `aw ipd lint --phase review-finalize --agent` after applying PR-001 through PR-006.
- Result: `rg` over the plan finds none of the six stale symbol names; E/V bijection 4/4 unchanged; `scope_paths` unchanged; `item_dependencies` unchanged; the Mermaid flowchart still matches the ordered steps.
- `AW-REVIEW: DONE`

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | HIGH | IN-SCOPE | R1 / Nonexistent symbols | `check_engine.py:2981` (`check_id_outside_metadata_region`), `:3479`/`:3507` (`check_name_identity`), `:4163` (`_indexed_meta_logs`); `ipd_schema.py:561` (`validate_metadata`); `ipd_lint.py:754` (`_overlay_state_into_meta_fields`), `:2931` (`_child_id6_index`) | E-01, E-02, the conventions section, Proposed changes, and V-02 named `check_id6_outside_metadata_region`, `check_identity_absent_from_filename`, `_staged_meta_logs`, `check_metadata_fields`, `_merge_meta_from_state`, and `_child_table_ids`, none of which exist. An executor could not locate these sites. | C:Low; U:Low; S:Low; F:Low; Overall:Low | fixed | Replaced each with the real function name, listed per site in E-01/E-02. |
| PR-002 | HIGH | IN-SCOPE | R1 / R4 / Missed sites | `check_engine.py:2542` (`find_lifecycle_placement_conflicts`), `:5995` (`_normalize_id6_filter`, used at 7870/9066/9163), `:6848`/`:6865` (`find_from_backlog_plans`/`_specs`), `:7547` (`evaluate_blocking_close`) | Five executable `_ID6_RE` sites were not listed. Left unchanged, a new-format backlog item could never prove its handoff carrier, so `aw backlog set done` would refuse it, and release-gate warning filters would silently drop new-format ids. | C:Low; U:Low; S:Low; F:Low; Overall:Low | fixed | Added all five to E-01 with their consequence, plus a completion `rg` check that no executable six-character matcher remains. |
| PR-003 | MEDIUM | IN-SCOPE | R1 / R3 / Public re-exports | `research_contract.py:39-44`; `research_cmd.py:870`; `research_index.py:278`; `30zam-viv94` E-items for those two lines | The plan did not say whether `research_contract.ID6_RE`, `ID6_WORD_RE`, `is_valid_id6`, and `iter_id6_in_text` change. Rebinding them would widen `research_cmd`/`research_index` before Order 09 runs; leaving it unstated invites either outcome. | C:Low; U:Low; S:Low; F:Low; Overall:Low | fixed | E-01 now keeps the re-exports six-character and E-03 adds a test that `R.is_valid_id6("43bim-tox82")` is still false. |
| PR-004 | MEDIUM | IN-SCOPE | R4 / Pinned error text | `ipd_schema.py:562`; `tests/test_ipd_schema.py:640-643` | `validate_metadata`'s `Id must be a 6-char base36-lowercase token` is asserted by an existing case-table row. Rewording it (needed, since the text would misstate the valid set) breaks that test, and the test file is outside `scope_paths`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | fixed | E-02 now rewords the message, updates that row in the same change, and justifies the out-of-scope test edit with a finalize `--scope-reason`; Scope check records it. |
| PR-005 | MEDIUM | IN-SCOPE | R2 / Weak evidence | Original V-01 and V-02 text | V-01/V-02 asked for generic "passing output" over broad suites and did not name the unit tests or prove every site was switched, so a partial edit could still pass. | C:Low; U:Low; S:Low; F:Low; Overall:Low | fixed | V-01/V-02 now demand the named per-unit PASSED lines, a suite summary with 0 failed including the dependent suites, and the completion `rg` output. Required tests list the five dependent test files. |
| PR-006 | LOW | IN-SCOPE | R2 / Unwritable test demand | `ipd_schema.py:288-290` (`.strip()` before validation), `:1834` (`raw.strip()`), `:1028`/`:1036` (token strip); `parse_cited_spec_ids` free-text scan | E-03 demanded trailing-newline rejection for every unit, but several units strip whitespace or scan free text by design, so `43bim-tox82\n` correctly passes there. | C:Low; U:Low; S:Low; F:Low; Overall:Low | fixed | E-03 now lists one test per unit and limits the trailing-newline assertion to units that receive the value unstripped. |

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| E-01 `check_engine` bullet | One sentence listing 11 sites, three with wrong names | Per-site sub-list of 15 real sites, the cited-spec bullet, a compatibility bullet, and a completion check | PR-001, PR-002; one fact per line for a modest executor |
| E-01 `research_contract` bullets | `_CITE_RSCH_RE` and `validate_frontmatter` only | Adds expected yields for both forms and a bullet keeping the re-exports | PR-003 |
| E-02 `ipd_schema` / `ipd_lint` bullets | Wrong function names; no note on the pinned error | Real names, per-site list, the error-text and test-row instruction, the row-grammar test note, a completion check | PR-001, PR-004 |
| E-03 | One long sentence of test topics | One bullet per tested unit plus a scoped negative set | PR-005, PR-006 |
| Project conventions, Findings, Proposed changes, Scope check, Required tests | Stale names; no missed-site, re-export, or pinned-test facts | Corrected names and three new findings rows; dependent test files added | PR-001 to PR-005 |
| V-01, V-02, V-04 | Generic passing output | Named per-unit evidence, 0-failed summaries, completion `rg` output | PR-005 |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | Should `research_contract`'s public six-character re-exports be widened to dual-format? | Keep them six-character | Rebind them to the dual-format helpers | `research_cmd.py:870` and `research_index.py:278` call `R.is_valid_id6` and are owned by `30zam-viv94` E-items; widening here would change those callers outside their plan | yes |
| D-2 | Should the `validate_metadata` `Id` error text stay unchanged to avoid touching an out-of-scope test? | Reword it and update the one pinned test row with a finalize `--scope-reason` | Keep the stale six-character wording | The old text would misstate the valid set after this change; `aw ipd finalize` accepts a justified out-of-scope path (`s7-finalize.md` scope-fence ruling) | yes |
