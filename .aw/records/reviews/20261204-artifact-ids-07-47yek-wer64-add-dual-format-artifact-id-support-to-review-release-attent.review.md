---
subject: 47yek-wer64
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/47yek-wer64.jsonl; use `aw show 47yek-wer64`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 47yek-wer64

## Subject-Path

.aw/records/plans/pending/20261204-artifact-ids-07-47yek-wer64-add-dual-format-artifact-id-support-to-review-release-attent.ipd.md

## Round 1

### Proofreading

#### Changes
| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Concern` | "Direct runtime callees of check_engine, ipd_lint, attention, and completion" (lists `attention.py` as a callee of `attention`) | Names the seven modules first, then states they are called by those four or back `aw attention` itself | Requirement 5: the old sentence named `attention` as its own callee |
| E-02 `attention.py` bullet | Listed `_add` (line 4470) and `_extract_dependency_id6s` (line 4480) as separate functions | `_add` is the nested helper inside `_extract_dependency_id6s`; both lines named under that one function | Requirement 5: correct symbol attribution |
| `## Spec / documentation sync` | One line deferring all spec and help work to `79soz-mad25` | States no spec edit is needed and why, and names the one user-visible text change (refusal message) and why `cli.py` help stays unchanged | Rubric R4 spec-sync truthfulness |

#### Issues
| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

1. No spec change. It changes one user-visible refusal message (`reviews-record.invalid-id6` in `reviews.py::record_review`) and widens accepted input of `aw reviews record` and `aw attention` selectors; rule ids and output formats are unchanged.
2. No. None of the seven modules guards private data, commits, worktree isolation, merges to main, or the sandbox.
3. Moderately: four E-items in one task group, but seven production modules across review, release, attention, plan, and citation surfaces.
4. Yes. `scope_paths` lists the 7 production modules, `tests/test_artifact_id_callees.py`, and the plan file (`aw show 47yek-wer64`).
5. Yes, moderately: a regression in `attention`, `releases.resolve_release_outcome`, or review lookup would break `aw attention`, release-gate checks, and review gating that many other surfaces depend on. All edits are in-place reader changes and easy to revert.

AW-TIER: standard

### Step R1

- Checked: every cited symbol and line hint in `agent_workflows/review_findings.py` (`_cached_subject_review_files` lines 948/963, `_cached_gate_review_in_reviews_table` line 1181), `agent_workflows/reviews.py` (`_resolve_selector_paths` line 230, `record_review` line 655), `agent_workflows/ipd_set_plan.py` (`_dep_tokens` line 315), `agent_workflows/plans.py` (`_resolve_companion_state` line 145), `agent_workflows/releases.py` (lines 72, 163, 224, 312, 592, 919 and `_create_release_preview` line 348), `agent_workflows/attention.py` (lines 1302, 4402, 4470, 4480, 7520, 7574), `agent_workflows/spec_citations.py` (line 67 and the seven `stale_spec_anchors` sites), spec `76yeh-wib20` R1/R4/R5/AC-1..AC-3, and prerequisite `93day-tot39` E-01/E-02 (which defines `is_valid_artifact_id`, `normalize_artifact_id_lookup`, `iter_artifact_ids_in_text`, `ARTIFACT_ID_PATTERN`, and dual-format `artifact_naming`).
- Every cited site resolves at the stated line. A whole-file grep of the seven modules for `ID6_RE`, `is_valid_id6`, `[0-9a-z]{6}`, and `[a-z0-9]{6}` finds no site the plan omits (the `attention.py:4114` hit is a docstring quoting `selectors._ID_RE`, owned by `93day-tot39`).
- `_add` at `attention.py:4469` is a nested helper inside `_extract_dependency_id6s`, not a separate function (wording fixed, PR-005).
- The helpers this plan calls do not exist yet in `artifact_core.py` (only `ID6_RE` and `is_valid_id6`); they are delivered by `93day-tot39` E-01, which is upstream of `64hiw-mat56`, this plan's declared dependency. Correct as a prerequisite, not a finding.
- Test files cited exist: `tests/test_attention.py`, `tests/test_releases.py`, `tests/test_readers_review_modules.py`. `tests/test_artifact_id_callees.py` is a new file created by E-03.

### Step R2

- Checked: E/V bijection (E-01..E-04 to V-01..V-04), `scope_paths` and `item_dependencies` in `.aw/records/meta/47yek-wer64.jsonl`, qualified `76yeh-wib20` citations, execution contract, and the core-marker status of existing regression suites.
- Bijection holds; lint `--phase author` and `--phase review-finalize` both return `clean`, exit 0.
- `item_dependencies: executed:64hiw-mat56`; `64hiw-mat56` depends on `executed:93day-tot39`. The helper chain is satisfied transitively. Downstream `66bit-yoh27` depends on `executed:47yek-wer64`.
- PR-004: existing regression suites for four of the seven modules were not in the targeted run. `tests/test_ipd_set_plan.py` (which exercises `_dep_tokens`) and `tests/test_spec_citation_anchors.py` (which exercises `stale_spec_anchors`) carry no `core` marker, so bare `python3 -m pytest` in E-04 never runs them. Fixed by adding them and `tests/test_reviews_record_walkthrough_new.py` / `tests/test_review_findings_gate.py` to `## Required tests / validation`, V-01, and V-02.
- Execution contract has all five elements with conditional finalize ownership and no stop-on-scope wording. No runtime-demonstration V-item; all demand test output.

### Step R3

- Checked: path construction from IDs (`meta/{id6}.jsonl` in `plans._resolve_companion_state`, `releases._read_release_state`, `_read_artifact_state_for_path`, `_declared_blocks_release`, `reviews.record_review`), regex built from data in `spec_citations._find_anchors_on_line`, and selector inputs.
- Every log path is built only after `is_valid_artifact_id` or `normalize_artifact_id_lookup` accepts the token, and both reject `/`, `.`, whitespace, and non-ASCII per `93day-tot39` E-01, so path confinement is preserved.
- PR-003: `_find_anchors_on_line` interpolates each known spec ID into a regex without escaping. Today every ID is `[a-z0-9]`; after this change an ID contains `-`, which is harmless outside a character class but the pattern is still built from record data. Fixed by requiring `re.escape` in E-02.
- No secrets, network, or privileged path is touched.

### Step R4

- Checked: correctness of each replacement against spec `76yeh-wib20` R4.1 (explicit lookup normalizes) versus R4.2 (stored references are canonical), anti-regression coverage, KISS, and spec-sync truthfulness.
- PR-001: E-01 said to replace `ID6_RE.fullmatch` in `record_review` with `is_valid_artifact_id`, which would reject the compact `43BIMTOX82` spelling for `aw reviews record`'s `subject` argument, an explicit ID argument that R4.1 requires to normalize. The refusal message "expected 6 lowercase base36 characters" would also become false. The `_resolve_selector_paths` instruction mixed two helpers without saying which token flows where. Fixed: normalize the subject, use only the canonical ID for the log path and event, keep the rule id, and update the message; route the canonical ID to the cache lookup and the raw token to the `selectors` fallback.
- PR-002: E-02 said `resolve_release_outcome` should use "`normalize_artifact_id_lookup` / `is_valid_artifact_id`", leaving the choice open. Its input is a stored `Blocks-Release` value (callers: `check_engine`, `backlog`, `runner_shared`, `artifact_meta`), which R4.2 requires canonical; normalizing would make `aw check` silently accept a non-canonical gate. Fixed: validate only, never normalize, and test that stored `43BIMTOX82` stays unresolved. Conversely `attention._scan_db_first` matches explicit `aw attention` selector tokens and must normalize (R4.1); E-02 and E-03 now say so. The rule is recorded once in `## Project conventions discovered`.
- PR-006: E-02 offered two alternatives for the gate-ref filename extraction. The maintainer ruling quoted at `attention.py::_extract_identity_parts` ("The ONE file-name library reads the identity ... no private grammar") selects `artifact_naming.identity_parts`, made dual-format by `93day-tot39` E-02. Fixed with a pattern fallback only for non-clustered refs.
- `ipd_set_plan._dep_tokens`: verified the Order-range branch (`if "-" in tok`, then `lo.isdigit() and hi.isdigit()`) does not capture `43bim-tox82`, since `43bim` and `tox82` are not all digits. Added the explicit keep-this-behavior note and a test case.
- Spec sync: no spec edit is needed because `76yeh-wib20` already states the behavior; the user-visible message change is now named (PR-007).

### Step S5

- Checked: the plan's `## Open questions` (none), and every question raised by PR-001..PR-007.
- All questions resolved from spec `76yeh-wib20` R4.1/R4.2 and code evidence. None is a human decision. Recorded as D-1..D-4.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | HIGH | IN-SCOPE | correctness / spec 76yeh-wib20 R4.1 | `agent_workflows/reviews.py:655` `reviews.record_review` "expected 6 lowercase base36 characters"; `reviews.py:230` `_resolve_selector_paths` | `aw reviews record` subject is an explicit ID argument but E-01 only validated it, so compact `43BIMTOX82` would be refused and the refusal text would stay false; selector-path instruction did not say which token goes to which lookup | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-01 normalizes the subject, uses the canonical ID for `meta/<id>.jsonl`, keeps rule id, updates message; canonical ID to cache, raw token to `selectors` fallback; E-03/V-01 test it |
| PR-002 | MEDIUM | IN-SCOPE | correctness / spec 76yeh-wib20 R4.2 | `agent_workflows/releases.py:592` `resolve_release_outcome`; callers `check_engine.py:7417`, `backlog.py:1268`, `runner_shared.py:58307` | Plan left normalize-vs-validate open for a function whose input is a stored `Blocks-Release` value; normalizing would hide non-canonical gates from `aw check`. `attention._scan_db_first` (explicit selector) had the opposite gap | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | `resolve_release_outcome` validates only and a test pins stored `43BIMTOX82` unresolved; `_scan_db_first` normalizes selector tokens; rule recorded in Project conventions |
| PR-003 | MEDIUM | IN-SCOPE | security / input to regex | `agent_workflows/spec_citations.py` `_find_anchors_on_line` `r"(?:`?" + id6 + r"`?)..."` | Spec IDs from records are interpolated into regexes unescaped; new IDs contain `-` | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-02 requires `re.escape` on each interpolated ID |
| PR-004 | MEDIUM | UNDER-SCOPE | testing / regression | `tests/test_ipd_set_plan.py` and `tests/test_spec_citation_anchors.py` have zero `pytest.mark.core`; `conftest.py:156` keeps only core-marked items on bare runs | Existing regression suites for `_dep_tokens`, `stale_spec_anchors`, `record_review`, and review gating were not in the targeted run, and two are not in the bare core run | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added four suites to `## Required tests / validation`, V-01, and V-02 |
| PR-005 | LOW | IN-SCOPE | references / wording | `agent_workflows/attention.py:4469` nested `def _add` inside `_extract_dependency_id6s`; `## Concern` listed `attention.py` as a callee of `attention` | Symbol attribution and Concern sentence were inaccurate | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Reworded E-02 bullet and `## Concern` |
| PR-006 | LOW | IN-SCOPE | architecture / single grammar | `agent_workflows/attention.py` `_extract_identity_parts` comment "The ONE file-name library reads the identity (maintainer ruling 2026-11-09: no private grammar)" | E-02 offered two alternatives for gate-ref filename ID extraction; the repository ruling selects the shared reader | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-02 uses `artifact_naming.identity_parts` with an `ARTIFACT_ID_PATTERN` fallback for non-clustered refs |
| PR-007 | LOW | IN-SCOPE | spec / documentation sync | `agent_workflows/cli.py:4658` `reviews record` `subject` help "The id6 of the reviewed plan or spec" | Spec-sync section did not name the user-visible message change or justify leaving CLI help unchanged | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Spec-sync section now states no spec edit, names the message change, and explains `id6` stays as the compatibility name |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | Should `aw reviews record <subject>` accept compact and uppercase spellings? | Yes: normalize with `normalize_artifact_id_lookup`, store only the canonical ID | Validate-only (refuses `43BIMTOX82`) | spec `76yeh-wib20` R4.1 "Explicit ID lookup (CLI selectors, ID-specific flags, and direct lookup APIs)" | yes |
| D-2 | Should `resolve_release_outcome` normalize its input? | No: validate only | Normalize (would let `aw check` accept a non-canonical stored `Blocks-Release`) | spec `76yeh-wib20` R4.2 canonical serialization of typed references; callers pass stored values | yes |
| D-3 | Keep the refusal rule id `reviews-record.invalid-id6`? | Keep the id, change only the message text | Rename the rule id (breaks any consumer keyed on it) | spec `76yeh-wib20` R1 compatibility names stay readable; Order 16 `79soz-mad25` owns broader help/doc sync | yes |
| D-4 | Which mechanism extracts an ID from a gate-ref filename in `attention`? | `artifact_naming.identity_parts`, with `ARTIFACT_ID_PATTERN` fallback | A private `ARTIFACT_ID_PATTERN` regex only | `attention._extract_identity_parts` maintainer ruling 2026-11-09 "no private grammar" | yes |

### Pass 2

- Re-read the revised plan end to end. Swept every item quoting the replaced wording: E-01 header now cites R4.1/AC-2 for normalization; E-02 header cites R4.2; E-03 cases, V-01, and V-02 match the normalize-vs-validate split; `## Project conventions discovered` matches E-02's `identity_parts` choice; no stale `normalize_artifact_id_lookup / is_valid_artifact_id` alternative remains.
- E/V ids, checkbox states, execution states, H2 order, and front matter unchanged. No em or en dashes. `aw ipd lint --phase review-finalize` returns `clean`, exit 0. No new findings.
