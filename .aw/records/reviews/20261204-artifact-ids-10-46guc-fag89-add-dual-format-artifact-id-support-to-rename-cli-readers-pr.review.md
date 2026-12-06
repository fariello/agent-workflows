---
subject: 46guc-fag89
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/46guc-fag89.jsonl; use `aw show 46guc-fag89`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 46guc-fag89

## Subject-Path

.aw/records/plans/pending/20261204-artifact-ids-10-46guc-fag89-add-dual-format-artifact-id-support-to-rename-cli-readers-pr.ipd.md

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Findings` row 1 | "reject `id10`" | "reject current-format (`MNCuVCu-CuVCuMN`) IDs" | `id10` was an undefined term in this plan |
| `## Project conventions discovered (Step 0)` | "`parse_clustered_prefix` parses both formats" | names `artifact_naming.identity_parts`, already used in the same module, and its `93day-tot39` prerequisite | E-02 now uses `identity_parts`; the convention line must match |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

- Checked: `aw show 46guc-fag89` (8 work `scope_paths` plus the plan file, `item_dependencies: executed:30zam-viv94`, `from_spec: 76yeh-wib20`), 4 E-items in 1 task group.
1. No spec change; the `aw find --id` flag and positional selector start accepting the current form (spec `76yeh-wib20` R4.1 already requires it). Rule ids stay unchanged.
2. Yes: `hooks/meta_log_append_gate.py` is the path-confinement and append-only gate for `meta/<id>.jsonl`, and `production_checks.backlog_graduate_legitimacy` gates backlog graduation.
3. Cross-cutting: seven production modules, three of them pre-commit hooks.
4. Yes, all files are listed in `scope_paths`.
5. A wrong edit could weaken the metadata-log path guard or make every graduation fail its legitimacy check; both are now named and tested.
- AW-TIER: standard

### Step R1

- Checked: every cited line in the seven modules (`artifact_rename.py` 64/450/619; `cli.py` 14826/16005/16301/17047/17286/17477/17618/17758; `hooks/executed_transition_gate.py:127`; `hooks/meta_log_append_gate.py:231`; `hooks/ipd_dependency_statement_gate.py:155`; `doctor.py` 1372/1385/1443; `production_checks.py` 97/101/104/174/228/437/1246/1701/1726/1727), spec `76yeh-wib20` R1/R4/R5, sibling plans `93day-tot39`, `30zam-viv94`, `70xom-bav38`, and orchestrator `12cub-gaj65` row 10.
- Every cited line resolves to the named function. `rg` over the seven modules finds no other `is_valid_id6` / `ID6_RE` / `{6}` / `== 6` site.
- `artifact_core.is_valid_artifact_id`, `normalize_artifact_id_lookup`, and `ARTIFACT_ID_PATTERN` are defined by Order 01 `93day-tot39` E-01 (still pending), a transitive prerequisite through `30zam-viv94`. No finding.
- `hooks/ipd_dependency_statement_gate.py` depends on `artifact_meta.meta_log_id6_from_path`, which does no id validation; no change needed there.

### Step R2

- Checked: E/V bijection (E-01..E-04 to V-01..V-04), `scope_paths`, `item_dependencies`, execution contract, qualified `76yeh-wib20` citations, V-item reachability.
- F-01: E-02 told the executor to replace the `re.search(r"[a-z0-9]{6}|run-...")` free-text checks in `backlog_graduate_legitimacy` "with `_core.is_valid_artifact_id`". That helper is a whole-string validator, so it would never match a history message and every graduation would fail.
- F-04: E-03 named modules but no assertions, so V-01/V-02 "test nodes proving ..." could be met by one smoke test.
- F-05: the targeted run omitted the existing direct tests for each hook, the `find` / `describe` lookup paths, and `backlog_graduate_legitimacy`.

### Step R3

- Checked: `meta_log_append_gate.staged_log_messages` stem validation, `_resolve_find_selectors_db_first` token handling, `doctor._extract_record_id6`.
- F-06: the plan did not say the hook stem must be strictly validated. The plan's own E-01 introduces `normalize_artifact_id_lookup` nearby; an executor reaching for it in the hook would let `43BIM-TOX82.jsonl` pass a path-confinement gate. E-02 now requires strict validation and E-03 tests uppercase, `..`, and nested stems.
- F-02 (security part): `tok` is already `.strip()`ed at `cli.py:16229`, which removes newlines; normalizing `tok` instead of `raw_tok` would accept `43bim-tox82\n`, which spec `76yeh-wib20` R4.1 forbids. E-01 now normalizes the raw token.

### Step R4

- Checked: anti-regression, KISS, spec sync, scope completeness.
- F-02: spec `76yeh-wib20` R4.1 requires compact lookup on "ID-specific flags", but the plan normalized only the positional rung. `aw find --id 43BIMTOX82` would skip the indexed query and then drop every row at the `explicit_id` equality filters (`cli.py` 17128, 17347, 17622).
- F-03: `_detect_id6_collisions` groups by `_FindMatch.token`, the user's spelling. After the change, a compact lookup would never be checked for collisions and `selectors.id6_ownership` would be asked about the wrong string.
- F-07: the `meta_log_append_gate` refusal text says `<id6>.jsonl`; reworded.
- Spec sync: `79soz-mad25` owns docs and help text. No finding.

### Step S5

- Checked: plan `## Open questions` ("None blocking") and every finding.
- All findings fixed with bounded, reversible planning edits. No human decision is needed.

### Pass 2

- Re-read the revised plan; `aw ipd lint --phase review-finalize` exits 0 (`clean`, 0 findings). E/V ids, checkbox states, and execution states are unchanged.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F-01 | high | in-scope | correctness | `agent_workflows/production_checks.py::backlog_graduate_legitimacy:1701`, `:1726`, `:1727` (`re.search` over history messages) | E-02 said to replace these free-text searches with the whole-string validator `is_valid_artifact_id`, which would fail every legitimate graduation | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-02 now keeps `re.search` and swaps the literal for `_core.ARTIFACT_ID_PATTERN`; E-03 tests an `43bim-tox82`-only message and the existing shapes |
| F-02 | high | under-scope | spec conformance | spec `76yeh-wib20` R4.1; `agent_workflows/cli.py::_find_type_records:16990`, `:17217`, `:17428`, filters `:17128`, `:17347`, `:17622`; `cli.py:16229` strips `tok` | `aw find --id` got no lookup normalization, and normalizing the already-stripped `tok` would accept a trailing newline | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-01 normalizes `explicit_id` once where it is read and normalizes `raw_tok` for the positional rung, leaving `tok` unmutated for later rungs |
| F-03 | medium | under-scope | anti-regression | `agent_workflows/cli.py::_detect_id6_collisions:17725`; `_FindMatch.token` set at `cli.py:16254` | Collision grouping keys on the user's spelling, so compact lookups would skip the `find.id6-collision` check | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-01 groups by the normalized id; E-03 tests a collision found through `43BIMTOX82` |
| F-04 | medium | under-scope | executability | plan E-03, V-01, V-02 | E-03 named no assertions, so the V-items could be met by one smoke test | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-03 lists per-module behaviors, malformed inputs, and a legacy case per module; V-01/V-02 reference them |
| F-05 | medium | under-scope | testing | `tests/test_meta_log_append_gate.py`, `tests/test_executed_transition_gate.py`, `tests/test_ipd_dependency_statement_gate.py`, `tests/test_find_filters.py`, `tests/test_find_agent_stream.py`, `tests/test_m0001_describe.py`, `tests/test_backlog_production.py`, `tests/test_cutover_log_gradcover_gates.py` | The regression run omitted the existing direct tests for every touched hook, the find/describe paths, and graduation legitimacy | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added them to `## Required tests / validation`, V-01, and V-02 |
| F-06 | medium | in-scope | security | `agent_workflows/hooks/meta_log_append_gate.py::staged_log_messages:231` | The plan did not forbid lenient normalization at the metadata-log path-confinement gate | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-02 requires strict `is_valid_artifact_id`; E-03 tests `43BIM-TOX82`, `../43bim-tox82`, and `sub/43bim-tox82` stems |
| F-07 | low | in-scope | UX | `agent_workflows/hooks/meta_log_append_gate.py:233` "must be `<id6>.jsonl`"; `production_checks.py:104` | Refusal text would misstate the accepted form; the filename fallback named `parse_clustered_prefix` while the module already uses `identity_parts` | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-02 rewords the message and uses `artifact_naming.identity_parts` |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | How should `backlog_graduate_legitimacy` recognize a handoff id in free text? | Keep `re.search`, add `ARTIFACT_ID_PATTERN` as the id alternative | Use `iter_artifact_ids_in_text` (adds word-boundary strictness the current check lacks, which could reject messages accepted today) | Anti-regression: the unanchored legacy body is unchanged, so every message accepted today stays accepted | yes |
| D-2 | Where to normalize `aw find --id`? | Once, where `explicit_id` is read, with raw fallback | Normalize at each equality filter (three edit sites, easy to miss one) | KISS; same behavior for malformed input as today | yes |
