---
subject: 30zam-viv94
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/30zam-viv94.jsonl; use `aw show 30zam-viv94`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 30zam-viv94

## Subject-Path

.aw/records/plans/pending/20261204-artifact-ids-09-30zam-viv94-add-dual-format-artifact-id-support-to-prompt-research-set-r.ipd.md

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Goal` | Cited `R4.3` (free-text extraction) | Removed stray `R4.3`; added `R4.2` and `AC-8` | None of the 7 modules touch free-text extraction (`12cub-gaj65` omits `R4.3` for `30zam-viv94`), while ID-flag canonicalization covers `R4.2` / `AC-8` |
| `## Findings` row 1 | Used undefined term `id10` and bare module.func strings | Replaced `id10` with `current-format (\`MNCuVCu-CuVCuMN\`) IDs` and cited `path::Symbol` | Technical writing standard requirement 1 (no undefined terms) and Section 11.1 (`path::Symbol` citations) |
| `E-01`, `E-02` | Cited `(line NNN)` hints and inconsistent `artifact_core` vs `_core` aliases | Used `path::Symbol` citations and each module's actual import alias (`core` in `prompts.py`, `_core` in the other six) | Prevents redundant imports and aligns with Section 11.1 citation form |
| `## Proposed changes` Mermaid diagram | Generic "dual-format read sites" / "selector normalization" labels | Aligned node labels with revised strict file-read vs newline-safe selector/flag normalization prose | Technical writing standard requirement 12(e) (diagram terms match text) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

- Checked: `aw show 30zam-viv94` (8 work `scope_paths` plus the plan file, `item_dependencies: executed:66bit-yoh27`, `from_spec: 76yeh-wib20`), 4 E-items in 1 task group.
1. Yes (narrowly): updates CLI selector and ID-flag lookup behavior (`aw set`, `aw show`, `aw meta repair`, `aw walkthrough new --target`, `aw research find --id`) and human-readable refusal text in `set_records.new_walkthrough` and `meta_cli.meta_repair` (keeping rule IDs unchanged); no spec file or schema key changes.
2. No: none of the seven modules guard private data, commits, worktree isolation, merges to main, or the sandbox (path confinement on `meta/<id>.jsonl` and newline rejection are still audited under R3).
3. Moderately cross-cutting: seven production modules and one new test file, all serving one cohesive dual-format reader/lookup concern.
4. Yes, all modified and created files are listed in `scope_paths`.
5. Yes: a mistake in `status_set.match_selector` (type-narrowing guards or non-ID fallthrough), `meta_cli.meta_repair` (rebinding canonical `tok` before `meta/<tok>.jsonl` / journal lookup), or `set_records.new_walkthrough` (path confinement / canonical `target_id`) could break status transitions, corrupt repair/link writes, or weaken type guards.
- AW-TIER: standard

### Step R1

- Checked: every cited symbol and line across `agent_workflows/prompts.py`, `agent_workflows/prompts_index.py`, `agent_workflows/research_cmd.py`, `agent_workflows/research_index.py`, `agent_workflows/set_records.py`, `agent_workflows/status_set.py`, `agent_workflows/meta_cli.py`, `agent_workflows/artifact_core.py`, `agent_workflows/selectors.py`, `agent_workflows/research_archive.py`, spec `76yeh-wib20` (R1, R4.1, R4.2, R5.1-R5.3, AC-1, AC-2, AC-8), orchestrator `12cub-gaj65`, and sibling plans `93day-tot39`, `64hiw-mat56`, `66bit-yoh27`, `46guc-fag89`, and `70xom-bav38`.
- Every cited line resolved to the named function: `prompts.py::_existing_id6s:171`, `prompts_index.py::_scan_prompts_with_states:169`, `research_cmd.py::_resolved_research_id6:870`, `research_index.py::_state_to_frontmatter:278`, `set_records.py::new_walkthrough:656`, `status_set.py::match_selector:700`, `status_set.py::_prepare_status_change:1789`, `meta_cli.py::resolve_selector:117`, `meta_cli.py::meta_repair:1790`.
- `artifact_core.is_valid_artifact_id` and `artifact_core.normalize_artifact_id_lookup` do not exist yet on HEAD; Order 01 `93day-tot39` E-01 defines them, and the dependency chain `93day-tot39` -> `64hiw-mat56` -> `47yek-wer64` -> `66bit-yoh27` -> `30zam-viv94` makes them a transitive prerequisite.
- F-07: E-01 and E-02 named `artifact_core.*` even though six of the seven modules import `artifact_core as _core` (and `prompts.py` imports `core`), and used bare `(line N)` references instead of `path::Symbol`.
- F-08: `## Goal` cited `R4.3` (free-text extraction) despite no free-text extractor in scope, and `## Findings` used undefined `id10`.

### Step R2

- Checked: E/V bijection (`E-01..E-04` to `V-01..V-04`), `scope_paths`, `item_dependencies`, execution contract (all 5 clauses including conditional finalize ownership and no `STOP` clause on scope), qualified `76yeh-wib20` citations, and V-item reachability.
- Reachability: `prompts_index._scan_prompts_with_states` `st is None` fallback branch is reachable via an unindexed prompt or empty cached-state map; `research_cmd._resolved_research_id6` fallback is directly unit-callable; `meta_cli.resolve_selector`, `meta_repair`, `set_records.new_walkthrough`, and `status_set` paths are all directly exercisable in `tmp_path` fixtures.
- F-04: E-03 did not list concrete per-module behaviors or AC-1/AC-2/AC-8 edge cases, allowing a superficial smoke test to satisfy V-01/V-02. E-03 now specifies per-module assertions, malformed spellings, type-guard checks, and legacy-`id6` parity cases.
- F-05: `## Required tests / validation`, V-01, and V-02 omitted existing regression test files covering `research_index`, `set_records.new_walkthrough`, and `meta_cli.resolve_selector` (`tests/test_research_index.py`, `tests/test_research_index_name_fm_mismatch.py`, `tests/test_reviews_record_walkthrough_new.py`, `tests/test_walkthrough_id6.py`, `tests/test_cli_show.py`).

### Step R3

- Checked: path construction from user-supplied IDs (`set_records.new_walkthrough:664`, `meta_cli.meta_repair:1824-1825`), bare `.strip()` before ID validation/fallthrough (`status_set.match_selector:672`, `meta_cli.resolve_selector:114`, `meta_cli.meta_repair:1789`, `set_records.new_walkthrough:655`), and strictness of file-read sites (`prompts._existing_id6s`, `prompts_index._scan_prompts_with_states`, `research_cmd._resolved_research_id6`, `research_index._state_to_frontmatter`, `status_set._prepare_status_change`).
- F-01: bare `.strip()` strips `\n`/`\r` before `normalize_artifact_id_lookup` and fallthrough resolution, allowing `"43bim-tox82\n"` to bypass spec `76yeh-wib20` R4.1 / AC-2 newline rejection; also E-02 did not require comparing against / returning / rebinding canonical `norm` (e.g., `tok = norm` before `meta/{tok}.jsonl` in `meta_repair`).
- F-03: the plan did not separate strict file-read validation (`is_valid_artifact_id`) from lenient user-lookup normalization (`normalize_artifact_id_lookup`), risking silent folding of non-canonical stored IDs.

### Step R4

- Checked: correctness, anti-regression, KISS, right-sizing (4 E-items, 8 work files matching sibling `66bit-yoh27` and `46guc-fag89`), UX messages, and spec/doc sync (`79soz-mad25` owns CLI help and spec sync).
- F-02: missed explicit ID-flag lookup and canonical-serialization boundaries already inside these seven modules: `set_records.new_walkthrough --target`, `research_index.query`/`_query_research_db_first`/`run_find --id`, `research_cmd._outcome_update_fields`/`run_set_outcome --consumed-by`, and `status_set` `--from-backlog`/`--from-spec`/`--blocks-release` (spec `76yeh-wib20` R4.1, R4.2, AC-8).
- F-06: `set_records.new_walkthrough:659` and `meta_cli.meta_repair:1795` emit `"expected 6 lowercase base36 characters"`, which would mislead users once dual-format IDs are accepted; `rg` across `tests/` confirmed no test pins that phrase while rule IDs (`walkthrough-new.invalid-target`, `invalid-id6`) remain unchanged.
- Anti-regression: `status_set.match_selector`'s two independent `scoped_type` guards (IPD `81kin-puf33`) and `meta_cli.resolve_selector`'s fallthrough for 6-letter uppercase status/set tokens (e.g. `"PARKED"`) and unknown tokens (`"zzzzzz"`) are explicitly preserved and tested.

### Step S5

- Checked: plan `## Open questions` ("None blocking") and all eight findings (`F-01..F-08`).
- Every finding had Low remediation risk and was fixed in place with reversible planning edits. No human decision is required.

### Pass 2

- Re-read the full revised plan and caught two pass-2 details: removed stray `R4.3` from `## Goal`, and moved `--consumed-by` normalization from `plan_set_outcome` alone into `research_cmd._outcome_update_fields` (and `run_set_outcome` dry-run summary) so `--apply` writes canonical IDs too.
- `aw ipd lint --phase review-finalize --agent` exited 0 (`clean`, 0 findings). Front matter, H2 headings, E/V IDs, checkbox states, and `Execution state` values are unchanged.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F-01 | high | under-scope | security | `agent_workflows/status_set.py::match_selector:672,700,732`; `agent_workflows/meta_cli.py::resolve_selector:114,117,159`; `agent_workflows/meta_cli.py::meta_repair:1789,1824` | Bare `.strip()` strips `\n`/`\r` before ID lookup and fallthrough, letting `"43bim-tox82\n"` match; E-02 also did not require comparing/returning/rebinding canonical `norm` (`tok = norm` before `meta/{tok}.jsonl` and journal paths in `meta_repair`) or preserving `match_selector`'s two `scoped_type` guards and `resolve_selector`'s fallthrough for uppercase status/set tokens | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-02 specifies horizontal-only `" \t"` trimming with explicit `\n`/`\r` rejection, canonical `norm` matching/return/rebinding, preserved `scoped_type` guards, and non-ID/status fallthrough; E-03/V-02 test each behavior |
| F-02 | high | under-scope | spec-compliance | `agent_workflows/set_records.py::new_walkthrough:655-670,700`; `agent_workflows/research_index.py::query:547`, `_query_research_db_first:1389`, `run_find:1502`; `agent_workflows/research_cmd.py::_outcome_update_fields:906`, `run_set_outcome:1013-1016`; `agent_workflows/status_set.py:2023-2071,3434-3469` | Missed explicit ID-flag lookup and canonical-serialization boundaries required by spec `76yeh-wib20` R4.1, R4.2, and AC-8 (`new_walkthrough --target`, `research_index --id`, `research_cmd --consumed-by`, and `status_set --from-backlog`/`--from-spec`/`--blocks-release`), where compact `43BIMTOX82` would either be rejected or written non-canonically | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added newline-safe `normalize_artifact_id_lookup` canonicalization at all four ID-flag boundaries in E-01/E-02 (updating `## Scope`, `## Goal`, `## Proposed changes`, and E-03/V-01/V-02 with `76yeh-wib20` R4.2/AC-8 citations) |
| F-03 | medium | in-scope | security | `agent_workflows/prompts.py::_existing_id6s:171`; `agent_workflows/prompts_index.py::_scan_prompts_with_states:169`; `agent_workflows/research_cmd.py::_resolved_research_id6:870`; `agent_workflows/research_index.py::_state_to_frontmatter:278`; `agent_workflows/status_set.py::_prepare_status_change:1789` | Plan did not explicitly forbid lenient `normalize_artifact_id_lookup` at file-read and loaded-record sites, risking silent folding of non-canonical stored IDs (`43BIM-TOX82`, `43bimtox82`, `43bim-tox82\n`) | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-01, E-02, and `## Project conventions discovered` explicitly require strict `is_valid_artifact_id` at file-read/loaded-record sites; E-03 tests rejection of non-canonical stored values |
| F-04 | medium | under-scope | executability | plan `E-03`, `V-01`, `V-02` | E-03 named no per-module assertions or AC-1/AC-2/AC-8 malformed cases, so V-01/V-02 could be satisfied by a shallow smoke test | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-03 enumerates concrete per-module behavioral cases (including `st is None` fallback, `scoped_type` guards, newline/path-traversal rejections, compact-flag canonicalization, and legacy-`id6` parity); V-01/V-02 reference them |
| F-05 | medium | under-scope | testing | `tests/test_research_index.py`; `tests/test_research_index_name_fm_mismatch.py`; `tests/test_reviews_record_walkthrough_new.py`; `tests/test_walkthrough_id6.py`; `tests/test_cli_show.py` | Targeted regression run omitted existing test files covering `research_index`, `set_records.new_walkthrough`, and `meta_cli.resolve_selector` | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added all five existing test files to `## Required tests / validation`, V-01, and V-02 |
| F-06 | low | in-scope | UX | `agent_workflows/set_records.py::new_walkthrough:659`; `agent_workflows/meta_cli.py::meta_repair:1795` | Refusal messages `"expected 6 lowercase base36 characters"` become inaccurate once dual-format artifact IDs are accepted | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-01 and E-02 reword both messages to name both accepted artifact ID forms while preserving rule IDs (`walkthrough-new.invalid-target`, `invalid-id6`) and `"invalid id6"` prefix |
| F-07 | low | in-scope | references | `agent_workflows/research_cmd.py:22`; `agent_workflows/research_index.py:30`; `agent_workflows/status_set.py:33`; `agent_workflows/meta_cli.py:112,1785` | E-01/E-02 named `artifact_core.*` where modules import `_core` (and `core` in `prompts.py`), and cited bare `(line N)` instead of `path::Symbol` | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Aligned aliases to each module's existing import (`core` / `_core`) and replaced bare line numbers with `path::Symbol` citations |
| F-08 | low | in-scope | proofreading | plan `## Goal`, `## Findings` row 1 | `## Goal` cited out-of-scope `R4.3` (free-text extraction) and `## Findings` used undefined term `id10` | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Removed stray `R4.3` from `## Goal`, replaced `id10` with `current-format (\`MNCuVCu-CuVCuMN\`) IDs`, and synced Mermaid diagram labels to prose |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | Include explicit ID-flag normalization/canonicalization (`--target`, `--id`, `--consumed-by`, `--from-backlog`/`--from-spec`/`--blocks-release`) in `30zam-viv94`? | Include all four in `30zam-viv94` (all four modules are already in `30zam-viv94`'s `scope_paths`) | Defer to a later plan or `79soz-mad25` (would leave `76yeh-wib20` R4.1/R4.2/AC-8 gaps across modules `30zam-viv94` already edits) | Spec `76yeh-wib20` R4.1, R4.2, AC-8; `aw show 30zam-viv94` `scope_paths` | yes |
| D-2 | Reject `\n`/`\r` explicitly in `status_set.match_selector`, `meta_cli.resolve_selector`, `meta_cli.meta_repair`, and `set_records.new_walkthrough` instead of bare `.strip()`? | Trim only `" \t"` and explicitly reject `\n`/`\r` before ID lookup and fallthrough | Keep bare `.strip()` (silently accepts `"43bim-tox82\n"` on ID lookup and substring fallthrough) | Spec `76yeh-wib20` R4.1, AC-2, and Security ("Newline injection in lookup") | yes |
| D-3 | Reword `"expected 6 lowercase base36 characters"` in `set_records.new_walkthrough` and `meta_cli.meta_repair`? | Reword human-readable text while preserving rule IDs (`walkthrough-new.invalid-target`, `invalid-id6`) and `"invalid id6"` prefix | Leave stale wording (misleads users); rename rule IDs (breaks tests/consumers) | `rg` across `tests/` found zero tests pinning `"expected 6 lowercase base36 characters"`, while `tests/test_reviews_record_walkthrough_new.py:397` pins `walkthrough-new.invalid-target` | yes |
| D-4 | Should `meta_cli.resolve_selector` fall through when `normalize_artifact_id_lookup` returns a candidate that `_meta.resolve` does not find? | Yes: return `[norm]` when `_meta.resolve(norm)` finds a record, else fall through with unmutated `tok` to path/`by_set`/`by_status`/substring | Return `[]` immediately on miss (would regress uppercase 6-letter status/set lookups like `"PARKED"` since `normalize_artifact_id_lookup` folds ASCII uppercase) | `agent_workflows/meta_cli.py:117-159`; `tests/test_cli_show.py:87` (`"zzzzzz"` still returns `[]` after fallthrough) | yes |
