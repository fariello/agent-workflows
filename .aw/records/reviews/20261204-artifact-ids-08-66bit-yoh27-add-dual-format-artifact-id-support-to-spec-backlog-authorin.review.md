---
subject: 66bit-yoh27
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/66bit-yoh27.jsonl; use `aw show 66bit-yoh27`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 66bit-yoh27

## Subject-Path

.aw/records/plans/pending/20261204-artifact-ids-08-66bit-yoh27-add-dual-format-artifact-id-support-to-spec-backlog-authorin.ipd.md

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Concern` | "`PLAN-[0-9a-z]{6}` regexes" (plural) | names the single `plans_index._PLAN_ID_CITE_RE` regex | Only one such regex exists in the seven modules; the plural overstated the reach |
| `## Findings` row 1 | "reject `id10`" | "reject current-format (`MNCuVCu-CuVCuMN`) IDs" | `id10` was an undefined term in this plan |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

- Checked: `aw show 66bit-yoh27` (8 work `scope_paths` plus the plan file, `item_dependencies: executed:47yek-wer64`, `from_spec: 76yeh-wib20`), 4 E-items in 1 task group.
1. No spec or public interface change; only human-readable drift and refusal message wording changes. Rule ids (`backlog.id-invalid`, `id-invalid`) stay unchanged.
2. Yes: `ipd_lifecycle.is_own_meta_log_path` decides which metadata log a plan commit may include, and `begin` gates the pre-execution receipt.
3. Moderately cross-cutting: seven production modules, but each edit is a one-call validator swap.
4. Yes, all files are listed in `scope_paths`.
5. A wrong validator could let `aw ipd sync` double-mint an Id or mis-scope a commit's metadata log; both are covered by E-03 tests after revision.
- AW-TIER: standard

### Step R1

- Checked: every cited line and symbol in the seven modules, `artifact_core.py`, spec `76yeh-wib20` R1/R4/R5/AC-1/AC-2, sibling plans `93day-tot39`, `64hiw-mat56`, `47yek-wer64`, `30zam-viv94`, `51sup-roz29`, `70xom-bav38`, and orchestrator `12cub-gaj65`.
- Every cited line resolves to the named function: `specs.py` 373/405/1089/1238/1287, `backlog.py` 440/469/569/1792, `ipd_authoring.py:363` (`_declared_plan_id`), `ipd_lifecycle.py` 257/2285/3416, `plans_index.py` 241/270/383, `plans_archive.py:162`, `plans_refs.py` 57/61.
- `artifact_core.is_valid_artifact_id` and `ARTIFACT_ID_PATTERN` do not exist yet; Order 01 `93day-tot39` E-01 defines them, and the chain `93day-tot39` -> `64hiw-mat56` -> `47yek-wer64` -> `66bit-yoh27` makes them a transitive prerequisite. No finding.
- F-02: `plans_index._plan_cite_matcher` has no caller; the live dangling-citation path is `plans_index.check_drift` via `artifact_refs.make_cite_matcher("PLAN")`.

### Step R2

- Checked: E/V bijection (E-01..E-04 to V-01..V-04), `scope_paths`, `item_dependencies`, execution contract, qualified `76yeh-wib20` citations, V-item reachability.
- Execution contract has all five elements with conditional finalize ownership. No `STOP` clause on scope.
- F-03: V-01 and V-02 named "test nodes proving ..." for each module but E-03 did not say what those tests assert, so an executor could write one smoke test and claim the V-items. E-03 now lists per-module behaviors and malformed inputs.
- F-04: the targeted regression run omitted existing test files that drive `plans_archive`, `plans_refs._find_plan_by_id`, `ipd_lifecycle.begin`, and `backlog.id-invalid`.
- Reachability: `begin` invalid-Id refusal is reachable at `ipd_lifecycle.begin` step 2; `plan_shard_move` text fallback is reachable with `_states={}`.

### Step R3

- Checked: path construction from file-supplied ids in `specs.companion_log_path`, `backlog.companion_log_path`, `read_spec_state`, `read_item_state`, and `ipd_lifecycle.is_own_meta_log_path`.
- F-05: the plan did not say these sites must stay strict whole-string validators. A well-meaning executor could reach for the lenient `normalize_artifact_id_lookup` (trims, case-folds, inserts a hyphen), which would map a non-canonical file id onto another artifact's `meta/<id>.jsonl`. E-01 now requires strict validation; E-03 tests `43BIM-TOX82` rejection at the path-building and commit-scoping sites.

### Step R4

- Checked: anti-regression, KISS, spec sync, scope completeness.
- F-01: `_declared_plan_id` is also the "already has an Id" guard for `insert_id_line`, `_backfill_id`, and `backfill_plan_ids`. That consequence was not stated or tested; E-01 and E-03 now state and test it.
- F-06: E-01 said "leave ... backfill minting for Order 14 (`51sup-roz29`)", but `51sup-roz29` covers only `run_scaffold`, and no Set child owns the `aw ipd sync` backfill mint. The false hand-off is corrected; the gap is carried by `70xom-bav38` through a same-status note.
- F-07: changing validators without rewording the "6-char" messages in `plans_index.plan_entry`, `backlog._validate_backlog_fields`, and `ipd_lifecycle.begin` would leave messages that mislead the user. Rewording added; no test pins those strings (checked `tests/`).
- Spec sync: `79soz-mad25` owns docs and spec text; this plan changes no contract. No finding.

### Step S5

- Checked: plan `## Open questions` ("None blocking") and every finding.
- All findings fixed with bounded, reversible planning edits. No human decision is needed.

### Pass 2

- Re-read the revised plan; `aw ipd lint --phase review-finalize` exits 0 (`clean`, 0 findings). E/V ids, checkbox states, and execution states are unchanged.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F-01 | high | under-scope | anti-regression | `agent_workflows/ipd_authoring.py::_declared_plan_id:363`; callers `insert_id_line:928`, `_backfill_id:982`, `backfill_plan_ids:967` | The plan treated `_declared_plan_id` as a read-only site, but it is the "plan already has an Id" guard for `aw ipd sync`; the consequence was neither stated nor tested | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-01 states the guard role; E-01 outcome and E-03/V-01 require `insert_id_line` to return `None` for a plan declaring `43bim-tox82` |
| F-02 | low | in-scope | references | `agent_workflows/plans_index.py::_plan_cite_matcher:386` (no caller); `plans_index.check_drift:447` uses `artifact_refs.make_cite_matcher("PLAN")` | The plan implied `_PLAN_ID_CITE_RE` drives live citation scanning; it is dead code, and the real fix for `PLAN-43bim-tox82` danglers is `plan_entry` | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-02 notes the live path; the regex update is kept for consistency |
| F-03 | medium | under-scope | executability | plan E-03, V-01, V-02 | E-03 named no assertions, so V-01/V-02 "test nodes proving ..." could be met by one smoke test | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-03 lists per-module behaviors, the AC-1 malformed spellings, and a legacy case per module; V-01/V-02 reference them |
| F-04 | medium | under-scope | testing | `tests/test_plans_archive.py`, `tests/test_readers_record_modules.py:310`, `tests/test_begin_dirty_gate_scope.py`, `tests/test_backlog_log_format.py:532` | The targeted regression run omitted existing tests for `plans_archive`, `plans_refs._find_plan_by_id`, `ipd_lifecycle.begin`, and `backlog.id-invalid` | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added the four files to `## Required tests / validation`, V-01, and V-02 |
| F-05 | medium | in-scope | security | `agent_workflows/specs.py::companion_log_path:373`, `agent_workflows/backlog.py::companion_log_path:440`, `agent_workflows/ipd_lifecycle.py::is_own_meta_log_path:3416` | The plan did not forbid lenient normalization at sites that build `meta/<id>.jsonl` paths or scope commits from file-supplied ids | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-01 requires strict `is_valid_artifact_id`; E-03 tests `43BIM-TOX82` rejection at those sites |
| F-06 | medium | in-scope | scope | plan E-01 (old "leave ... backfill minting for Order 14"); `51sup-roz29` E-02 covers `run_scaffold` only | False hand-off: no Set child owns the `aw ipd sync` backfill mint (`backfill_plan_ids`, `_backfill_id`) | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Corrected E-01 and `## Scope check`; added a `## Deferred` entry carried by `70xom-bav38`, with a same-status note on `70xom-bav38` |
| F-07 | low | in-scope | UX | `agent_workflows/plans_index.py:273` "is not a 6-char base36 token"; `agent_workflows/backlog.py:571` "missing/invalid id6"; `agent_workflows/ipd_lifecycle.py:2290` "no valid 6-char '- Id:' handle" | After the change these messages would misstate what is accepted | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-01/E-02 reword the messages and keep rule ids unchanged; no test pins the strings |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | Who owns the unowned `aw ipd sync` backfill mint? | Keep it out of this reader plan; carry it on `70xom-bav38` (the "remaining minters" child) by a same-status note | Widen `66bit-yoh27` into minting (breaks the reader-before-writer order in `12cub-gaj65`); assign it to `51sup-roz29` (its review is not this one) | `12cub-gaj65` reader-before-writer ordering; `70xom-bav38` scope "remaining artifact minters" | yes |
| D-2 | Keep or drop the dead `_PLAN_ID_CITE_RE` update? | Keep it, with a note that it has no caller | Delete the dead matcher (out of scope for a validator swap) | `plans_index.py:386` has no caller | yes |
| D-3 | Reword user-facing "6-char" messages? | Reword messages, keep rule ids | Leave messages (misleading); rename rule ids (breaks consumers) | `rg` over `tests/` found no test pinning the three strings | yes |
