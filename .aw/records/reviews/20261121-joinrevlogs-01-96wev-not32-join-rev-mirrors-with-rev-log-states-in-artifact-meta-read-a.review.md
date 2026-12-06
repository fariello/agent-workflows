---
subject: 96wev-not32
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/96wev-not32.jsonl; use aw show 96wev-not32; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: plan 96wev-not32

## Round 1

Reviewed at HEAD `b5dcb3275` in a runner review-sweep lane worktree (non-interactive). The plan was committed and unmodified (last plan commit `61b7a48f3`), so no pre-review snapshot was taken. Before revisions, `aw ipd lint --phase author` reported 2 info advisories (`IPD-C802`) and no errors or warnings. After revisions it reported 3 advisories (`IPD-Z603` for 6 E-items, plus the same 2 `IPD-C802`) and no errors or warnings. Reviewed against backlog `83ses-xes29`, spec `45xew-rij49` (4.4, 4.5a, 4.6 Orphans, 4.9.4, AC-33), and `agent_workflows/artifact_meta.py` (`State`, `ReadAtResult`, `resolve_mirror_at`, `_load_legacy_at_blob`, `read_at`, `check_staged_log_append`, `LEGACY_LOADER_VERSION`, `compute_schema_hash`, `open_cache`, `_cache_rev_write`, `read_text`, the three strict mirror parsers). Also reviewed: every production `read_at` caller in `agent_workflows/check_engine.py`, `agent_workflows/hooks/executed_transition_gate.py`, `agent_workflows/hooks/meta_log_append_gate.py`, `agent_workflows/hooks/ipd_dependency_statement_gate.py`, `agent_workflows/runner_shared.py`, and `agent_workflows/status_set.py`; `agent_workflows/meta_cli.py::_parse_log_backed_mirror`; and the fixtures in `tests/test_meta_log_append_gate.py`, `tests/test_cutover_log_gates.py`, `tests/test_readers_read_at_gates.py`, `tests/test_readers_gate_cache_parity.py`, and `tests/test_artifact_meta_read.py`. Baseline rerun at review: `python3 -m pytest -o addopts="" --no-cov tests/test_artifact_meta_read.py tests/test_readers_read_at_gates.py tests/test_migrations_chain.py` gave `47 passed in 9.02s`.

`AW-TIER: standard`
`AW-REVIEW: DONE`

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| Scope IN/OUT, Scope-Paths | Only `artifact_meta.py` and two test files; OUT called `28wum-fon85` "pending" | Adds the log-only reader, the 4 caller switches, the cache-version bump, and `tests/test_cutover_log_gates.py`; `28wum-fon85` named as executed | PR-001, PR-002 |
| Project conventions | Stated `dataclasses.replace` as a fallback beside the SQL join | Treats the join as the contract, with in-memory assembly; adds caller-count, cache-invalidation, and `@repo/` bullets | PR-001, PR-002, PR-004, PR-007 |
| Findings | F-05 cited baseline `b7a0b2376` only | F-05 adds the review rerun; new F-06, F-07, and a caller-impact table | PR-001, PR-002, PR-006 |
| E-02 | Fallback return undefined; no cache invalidation | Defines the uncached `(id, status, True)` return; skips the `_load_legacy_at_blob` write; bumps `LEGACY_LOADER_VERSION` to `legacy_v11` | PR-002, PR-003 |
| E-03 | "via `rel_repo`"; warm path implicit; join plus fallback | Extracts `_read_log_state_at`; joins on warm and cold paths; handles `@repo/`; `mirror-` error prefixes; join assembled on disk or in memory | PR-001, PR-004, PR-005, PR-007 |
| New E-06 / V-06 | None | Moves 4 log-judging callers to `_read_log_state_at`, with 2 new gate tests | PR-001 |
| E-04, E-05, Required tests, V-04 | Three regression files | Six files, including `tests/test_meta_log_append_gate.py`, `tests/test_cutover_log_gates.py`, `tests/test_readers_gate_cache_parity.py`; dependencies on E-06 | PR-001 |
| V-02, V-03 | Diff hunks only | Add the version bump, fallback, legacy-write skip, cache-rebuild test, warm/cold and `@repo/` hunks | PR-002, PR-003, PR-004, PR-005 |
| Proposed changes, flowchart, Deferred, Scope check, Scope fence | Five steps, three paths | Adds E-06 and the accepted skip-on-corrupt callers with reasons | PR-001 |

#### Issues

- `IPD-C802` (line about the reachability rule): an em dash in boilerplate the plan inherited; advisory only and left unchanged.

### Step T

1. Yes: `read_at` is the shared revision reader for the commit gates and hooks, and its result for v2 records changes from `ok` to `corrupt` on a mirror fault; `State` gains a field.
2. Yes: the change alters what the pre-commit gates (`ipd-executed-gate`, `meta-log-append-gate`, the commit-invariant drift rule) accept.
3. No: 6 E-items in one task group, but four modules change.
4. Yes: no `.spec.md` path in Scope-Paths.
5. Medium: wrong handling makes post-cutover gates fail open (drift unreported) or refuse valid commits; pre-cutover repositories carry no `meta/*.jsonl` logs, so they are unaffected.

Tier: standard.

### Step R1

- Checked: F-01 to F-04 hold. The v2 branch of `read_at` returns right after `rev_log_states` on both the warm cached-row path and the cold replay path, and never resolves the `.md` blob. `State` has no `mirror_status`. `resolve_mirror_at` calls `read_text(text)` without `record_type` and inserts into `rev_mirrors` unvalidated. The three named fixtures write logs without `.md` files.
- Missed: `read_at` has 13 production callers. Once `read_at` returns `corrupt` on a mirror fault, `check_staged_log_append` refuses with "loader refused staged log", and `check_staged_meta_mirror_drift`, `_staged_log_only_executed_transitions`, and `terminal_log_refusals` skip the record. That makes the drift rule fail open on exactly the faults it exists to report (PR-001).
- `_load_legacy_at_blob` also writes `rev_mirrors`, and rows already on disk survive because `open_cache` rebuilds only on a `compute_schema_hash` change (PR-002).

### Step R2

- Checked: E/V bijection (6/6 after revision). Every V-item demands pasted diffs and runner output. `Item-Dependencies: none` is correct for Order 1 of a one-child Set. `From-Backlog: 83ses-xes29` and `Blocks-Release: next` are inherited.
- `tests/test_meta_log_append_gate.py::_seed_committed_log` commits logs with no `.md` mirror, so its 18 tests depend on how `check_staged_log_append` reads; the file was missing from the regression list (PR-001).
- F-05 cited a baseline commit that is not the lane HEAD (PR-006).

### Step R3

- Checked: the fail-closed direction is correct per spec 4.4 step 3 and the 4.6 Orphans rule. The risk is in the callers, not in `read_at`, and PR-001 covers it. No new subprocess, path, or input surface: the `.md` blob is read through the existing `_git_blob_sha` and `_read_git_blob_bytes` helpers.
- No further security finding.

### Step R4

- Checked: A data model: no table change, and the join on `l.id6 = m.id6` works with the 4.5a columns. C: `resolve_mirror_at` must still return `exists=True` with best-effort values on an invalid mirror, or the drift rule and `executed_transition_gate` lose their drift report; the plan left this undefined (PR-003). D invariants: `state.path` may be records-relative or `@repo/...`, and E-03 said only "via `rel_repo`" (PR-004). The warm `rev_log_states` hit returns early, so the join must run there too (PR-005). F smallest design: a log-only reader shared by the four log-judging callers is smaller than special-casing a `mirror-` error in each of them, and it keeps `read_at` itself strictly fail-closed. G: the spec says `read_at` "joins this table with `rev_log_states`", so the join is the contract; the SQL join and the in-memory `dataclasses.replace` are two ways to build the same `State` (PR-007). Spec sync: no amendment, because the plan implements 4.4 and 4.5a as written.

### Step S5

- Checked: no question needs a human. Fail-closed behavior is required by spec 4.4. The caller handling, cache invalidation, and fallback contract are resolved from repository evidence and recorded as decisions D-1 to D-3. The hook modules belong to executed plan `28wum-fon85`, and this plan changes only which reader they call.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | HIGH | IN-SCOPE | C compatibility / D invariant | `agent_workflows/artifact_meta.py::check_staged_log_append` (staged `read_at` non-ok refuses "loader refused staged log"); `agent_workflows/check_engine.py::check_staged_meta_mirror_drift` (`if res.kind != "ok" ... continue`); `agent_workflows/hooks/executed_transition_gate.py::_staged_log_only_executed_transitions` (`continue`); `agent_workflows/hooks/meta_log_append_gate.py::terminal_log_refusals` (`return []`); `tests/test_meta_log_append_gate.py::_seed_committed_log` | Making `read_at` fail closed on mirror faults, as the spec requires, would make four log-judging callers either refuse valid appends or silently skip drift and terminal-log checks, and would break `tests/test_meta_log_append_gate.py`. The plan had no caller-impact analysis. | C:Medium; U:Low; S:Low; F:Low; Overall:Medium | FIXED | Caller-impact table under Findings; E-03 extracts `_read_log_state_at`; new E-06/V-06 switches the four callers and adds two gate tests; regression list widened to six files. |
| PR-002 | MEDIUM | IN-SCOPE | D invariant (cache) | `agent_workflows/artifact_meta.py::compute_schema_hash` hashes `LAYOUT_VERSION`, `LEGACY_LOADER_VERSION` (`"legacy_v10"`), and the registry; `open_cache` rebuilds only on hash change; `_load_legacy_at_blob` writes `rev_mirrors` keyed by `md_blob_sha` | Unvalidated `rev_mirrors` rows already in a user's `index.db` would survive the fix and be served as valid mirrors. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-02 bumps to `legacy_v11` with a comment line and skips the `_load_legacy_at_blob` write for log-backed blobs; V-02 demands a cache-rebuild test. |
| PR-003 | MEDIUM | IN-SCOPE | C compatibility | `agent_workflows/check_engine.py::check_staged_meta_mirror_drift` (`if not exists: continue`); `agent_workflows/hooks/executed_transition_gate.py` mirror reads; `agent_workflows/meta_cli.py::_parse_log_backed_mirror` `read_text` fallback | The plan did not define what `resolve_mirror_at` returns when strict v2 parsing fails; returning `exists=False` or `None` values would hide drift. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-02 returns `(fallback.id6 or None, fallback.status, True)` from `read_text(text, record_type=art_type)` with no cache write. |
| PR-004 | MEDIUM | IN-SCOPE | D invariant (paths) | `agent_workflows/artifact_meta.py` stored-path helpers (`@repo/` prefix); `agent_workflows/check_engine.py::check_staged_meta_mirror_drift` (`sp[len("@repo/"):]` else `rec_prefix + sp`) | `state.path` may be `@repo/...`; "via `rel_repo`" would build a wrong git path and fail every extra-root record as `mirror-missing`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-03 states both conversions, matching the drift rule; V-03 demands the `@repo/` hunk. |
| PR-005 | LOW | IN-SCOPE | G executability | `agent_workflows/artifact_meta.py::read_at` warm `rev_log_states` hit returns early | E-03 did not say the join also runs on a warm `rev_log_states` hit, so an executor could fix only the cold path. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-03 and its expected outcome name warm and cold paths. |
| PR-006 | LOW | IN-SCOPE | Evidence | F-05 cites `b7a0b2376`; review lane HEAD `b5dcb3275`; rerun `47 passed in 9.02s` | The baseline commit was stale. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | F-05 records both runs; V-01 re-records on the executor's HEAD. |
| PR-007 | LOW | IN-SCOPE | F simplicity | Spec `45xew-rij49` 4.5a ("`read_at` joins this table with `rev_log_states`"); `agent_workflows/artifact_meta.py::_cache_rev_write` | The SQL join plus a separate `dataclasses.replace` "fallback" read as two code paths; they are one contract built two ways. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-03 and Project conventions describe one joined result assembled from disk rows or in memory. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | How do log-judging callers survive a fail-closed `read_at`? | A private log-only reader `_read_log_state_at`, used by the four callers that judge the log | Special-case a `mirror-` error in each caller (rejected: four copies of one rule); keep `read_at` fail-open (rejected: violates spec 4.4) | Spec 4.4 step 3; caller-impact table; `28wum-fon85` rules judge log events, not the mirror | yes |
| D-2 | How are poisoned `rev_mirrors` rows removed? | Bump `LEGACY_LOADER_VERSION` to `legacy_v11` | Delete rows at open (rejected: new code path); document `aw index rebuild` (rejected: silent until run) | `compute_schema_hash` and `open_cache` rebuild rule; existing `legacy_vN` bump convention | yes |
| D-3 | What does `resolve_mirror_at` return on an invalid v2 mirror? | `exists=True` with best-effort id and status, uncached | Return `(None, None, True)` (rejected: drift rule reports false id drift); `exists=False` (rejected: hides the file) | `meta_cli._parse_log_backed_mirror` precedent | yes |
| D-4 | Skip-on-corrupt callers `check_staged_illegal_backlog_transition` and `_staged_ipd_overlay` | Leave unchanged | Make each refuse on mirror faults (rejected: the drift rule reports the same fault in the same commit after E-06) | Caller-impact table | yes |
| D-5 | Review tier | standard | simple | Step T answers 1 and 2 yes, 5 medium | yes |


## Round 2

Re-reviewed at HEAD `1991be8a8` in an isolated runner review-sweep lane worktree (non-interactive) after `aw migrate metadata` (`5079765c0`), the post-cutover removal of Phase B legacy helpers from `artifact_meta.py` (`97mac-xac31` / `68guy-yox20`), and stale-review demotion (`approved -> to-review`). The plan was committed and clean before edits, so no pre-review snapshot was taken. Before edits, `aw ipd lint --phase author --agent` returned `clean` (`exit: 0`, 3 `info` advisories: 1 `IPD-Z603` for 6 E-items and 2 `IPD-C802` em dashes); after edits, `aw ipd lint --phase review-finalize --agent` returned `clean` (`exit: 0`, 0 errors, 0 warnings, 1 `info` `IPD-Z603`). Re-verified against backlog `83ses-xes29`, spec `45xew-rij49` (`20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md`), `agent_workflows/artifact_meta.py` (`State`, `LAYOUT_VERSION`, `LOADER_VERSION`, `compute_schema_hash`, `_index_stage_of`, `_git_blob_sha`, `resolve_mirror_at`, `resolve_id_at`, `_mirror_id6_at_blob`, `read_path_at`, `read_at`, `check_staged_log_append`, `read_text`), `agent_workflows/meta_cli.py` (`_parse_log_backed_mirror`), every production `read_at` caller across `agent_workflows/check_engine.py`, `agent_workflows/hooks/executed_transition_gate.py`, `agent_workflows/hooks/ipd_dependency_statement_gate.py`, `agent_workflows/hooks/meta_log_append_gate.py`, `agent_workflows/plan_readiness.py`, `agent_workflows/runner_shared.py`, and `agent_workflows/status_set.py`, plus `tests/test_artifact_meta_read.py`, `tests/test_readers_read_at_gates.py`, `tests/test_ipd_dependency_statement_gate.py`, `tests/test_migrations_chain.py`, `tests/test_meta_log_append_gate.py`, `tests/test_cutover_log_gates.py`, and `tests/test_artifact_meta_cache.py`.

`AW-TIER: standard`
`AW-REVIEW: DONE`

### Proofreading

Checked `.aw/records/plans/pending/20261121-joinrevlogs-01-96wev-not32-join-rev-mirrors-with-rev-log-states-in-artifact-meta-read-a.ipd.md` against all 12 numbered requirements of `.aw/system/workflows/technical-writing/technical-writing.md` and `.aw/system/workflows/plan-review/steps/p-proofread.md`.

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| Concern, Scope, E-02, Project conventions, F-03, F-07, Proposed changes #2, Deferred, V-02, Approval and execution gate | Referenced removed `LEGACY_LOADER_VERSION` (`"legacy_v10"` -> `"legacy_v11"`) and removed `_load_legacy_at_blob`; omitted `_mirror_id6_at_blob` | Bumps `LOADER_VERSION` (`"log_v2"` -> `"log_v3"`), hardens `_mirror_id6_at_blob` alongside `resolve_mirror_at` against `rev_mirrors` poisoning, and removes defunct Phase B references | PR-201 |
| Scope, E-04, F-04, Flowchart, Proposed changes #5, OQ-02, V-04 | Listed 3 log-only `read_at` fixtures | Adds 4th log-only fixture `tests/test_artifact_meta_read.py::test_read_at_accepts_crlf_jsonl_log` (added after Round 1 in `6fbe0b561`) | PR-202 |
| Scope, E-01, E-03, Flowchart, Proposed changes #1/#3, OQ-02, V-03 | Resolved `.md` mirror only at exact `rev` | Adds `:0:` fallback when `rev` is a merge stage (`:1:`/`:2:`/`:3:`) and `.md` merged cleanly at `:0:`, plus regression test in `E-01` | PR-203 |
| Project conventions, F-06, Caller-impact table, Deferred | Cited 13 callers and listed `ipd_dependency_statement_gate.py::_staged_ipd_overlay` as skip-on-corrupt | Updated caller-impact table for `plan_readiness.py:2574`, `runner_shared.py:9437`, and `ipd_dependency_statement_gate.py::_staged_ipd_overlay`'s fail-closed behavior; removed hardcoded mutable caller count | PR-204 |
| Concern, E-05, Proposed changes #4/#5, Scope check, Validation-state rule, V-05, Approval and execution gate, metadata log | Legacy bullet spellings (`- Scope-Paths:`, `- Status:`, `- Item-Dependencies:`, `- Blocks-Release:`), missing `--from-spec 45xew-rij49`, two em dashes (`IPD-C802`), steps 4/5 inverted vs flowchart | Metadata-v2 field names via `aw show 96wev-not32`, linked `--from-spec 45xew-rij49` (clearing `check.plan-spec-link-missing`), replaced em dashes with parentheses, aligned Proposed changes step order (`E-06` then `E-04`) | PR-205 |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

1. Yes: `read_at` is the shared revision reader for commit gates, hooks, runner integration, and readiness staleness; `State` gains `mirror_status` and `LOADER_VERSION` bumps to `"log_v3"`.
2. Yes: modifies reader calls in pre-commit gates (`executed_transition_gate.py`, `meta_log_append_gate.py`, `check_engine.py`, `artifact_meta.py::check_staged_log_append`).
3. No: 6 cohesive E-items in 1 task group across 7 `scope_paths` (must land together so fail-closed `read_at`, log-only caller switching, and test fixtures stay green atomically).
4. Yes: `scope_paths` (via `aw show 96wev-not32`) lists all 7 modified code and test files; no `.spec.md` path.
5. Yes: wrong mirror validation or caller handling makes post-cutover gates fail open or reject valid commits/merges.

Tier: standard.

### Step R1

- Checked: `agent_workflows/artifact_meta.py` post-cutover state (`LOADER_VERSION = "log_v2"` at line 2369, `compute_schema_hash` at lines 2422-2440, `State` at line 1373, `_index_stage_of`/`_git_blob_sha` at lines 7081-7117, `resolve_mirror_at` at line 7170, `_mirror_id6_at_blob` at line 7249, `read_path_at` at line 7280, `read_at` at line 7325, `check_staged_log_append` at line 7436). Found `LEGACY_LOADER_VERSION` and `_load_legacy_at_blob` were removed after Round 1, while `_mirror_id6_at_blob` is an active unvalidated `rev_mirrors` writer (PR-201).
- Checked: all production `read_at(` callers across `agent_workflows/` (18 call sites outside `artifact_meta.py`, including new `plan_readiness.py:2574` and `runner_shared.py:9437`, and updated fail-closed `ipd_dependency_statement_gate.py:187-226`) (PR-204).
- Checked: all tests calling `read_at(` (`tests/test_artifact_meta_read.py`, `tests/test_readers_read_at_gates.py`, `tests/test_migrations_chain.py`) plus `tests/test_ipd_dependency_statement_gate.py`, `tests/test_meta_log_append_gate.py`, `tests/test_cutover_log_gates.py`. Found 4th log-only fixture `test_read_at_accepts_crlf_jsonl_log` added since Round 1 (PR-202).

### Step R2

- Checked: E/V bijection is 6/6 (`E-01..E-06` to `V-01..V-06`); `scope_paths` covers all 7 files; `item_dependencies` is `none`; `--from-spec 45xew-rij49` linked to clear `check.plan-spec-link-missing` (PR-205); every deferred item has a durable carrier (`28wum-fon85` or `- Carrier-Declined:`); every `V-*` demands concrete pasted diffs and runner output; execution contract is complete.

### Step R3

- Checked: fail-closed direction on `read_at` matches spec `45xew-rij49` Section 4.4 and Section 4.6 (`Orphans`); hardening both `resolve_mirror_at` and `_mirror_id6_at_blob` closes both `rev_mirrors` cache-poisoning vectors; the four log-judging callers using `_read_log_state_at` keep `check_staged_meta_mirror_drift` and `executed_transition_gate` from failing open on drifted/malformed mirrors; no new subprocess or external input surfaces.

### Step R4

- Checked: A correctness — merge-stage `:1:`/`:2:`/`:3:` fallback to `:0:` for cleanly-merged `.md` siblings prevents spurious `mirror-missing:` failures during 3-way `.jsonl`-only conflicts (PR-203); bumping `LOADER_VERSION` to `"log_v3"` invalidates pre-existing unvalidated `rev_mirrors` rows (PR-201).
- Checked: C/D/E — all four log-only test fixtures updated (`E-04`), new merge-stage and `_mirror_id6_at_blob` poisoning tests added (`E-01`), `tests/test_meta_log_append_gate.py` preserved unmodified via `E-06`, zero `inspect`/`ast` tests.
- Checked: F right-sizing — 6 cohesive E-items across 7 `scope_paths` (`IPD-Z603` info advisory is accepted because `E-03`/`E-06`/`E-04` are tightly coupled and must land together to avoid intermediate gate/test breakage). Spec/documentation sync is truthful (`45xew-rij49` already specifies Sections 4.4, 4.5a, 4.9.4, and `AC-33`).

### Step S5

- Checked: `OQ-01` and `OQ-02` remain resolved from repository evidence; no human decision is needed. Every Round 2 finding (`PR-201..PR-205`) has Low Remediation Risk and was fixed in place.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-201 | BLOCKER | IN-SCOPE | R1 post-cutover symbols & cache poisoning | `agent_workflows/artifact_meta.py:2361-2370` (`LOADER_VERSION = "log_v2"`, `LEGACY_LOADER_VERSION` removed); `agent_workflows/artifact_meta.py:7426-7430` (`_load_legacy_at_blob` removed); `agent_workflows/artifact_meta.py:7249-7277` (`_mirror_id6_at_blob` writes unvalidated `rev_mirrors` before `read_path_at` calls `read_at`) | After the `97mac-xac31` / `5079765c0` metadata-v2 cutover and `68guy-yox20`, `LEGACY_LOADER_VERSION` and `_load_legacy_at_blob` no longer exist in `artifact_meta.py`, so `E-02` named deleted symbols. Meanwhile, `_mirror_id6_at_blob` (called by `read_path_at` immediately before `read_at`) still writes unvalidated `rev_mirrors` rows, leaving a cache-poisoning vector open. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced `LEGACY_LOADER_VERSION` with `LOADER_VERSION` (`"log_v2"` -> `"log_v3"`), removed defunct `_load_legacy_at_blob` / pre-cutover Phase B wording, and hardened `_mirror_id6_at_blob` alongside `resolve_mirror_at` with strict `_parse_v2_mirror` validation before any `rev_mirrors` write (recommendation strength: very strong). |
| PR-202 | HIGH | IN-SCOPE | E testing / R1 fixture drift | `tests/test_artifact_meta_read.py:593-630` (`test_read_at_accepts_crlf_jsonl_log`, added in `6fbe0b561`) | `test_read_at_accepts_crlf_jsonl_log` commits only `.aw/records/meta/cr0003.jsonl` and `.aw/config/project.json` without a `.md` mirror file, then asserts `read_at("cr0003", "HEAD")` and `:0:` return `ok`. `E-04`/`V-04`/`F-04`/`OQ-02` listed only three log-only fixtures, so this fourth test would fail on execution. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `tests/test_artifact_meta_read.py::test_read_at_accepts_crlf_jsonl_log` as the fourth fixture updated in `E-04`, `V-04`, `F-04`, `Proposed changes`, and `OQ-02` (recommendation strength: very strong). |
| PR-203 | HIGH | IN-SCOPE | A merge-stage correctness | `agent_workflows/artifact_meta.py:7081-7117` (`_index_stage_of`, `_git_blob_sha`); `agent_workflows/runner_shared.py:6269,6290`; `tests/test_readers_read_at_gates.py:1085-1161` | During a git merge where `meta/<id6>.jsonl` conflicts (stages `:1:`, `:2:`, `:3:`) while its `.md` mirror merged cleanly (stage `:0:` only), `_git_blob_sha(repo_dir, rev, md_rel)` queries only exact stage `1`/`2`/`3` and returns `None`, causing `read_at` to fail spuriously with `mirror-missing:`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-03` (and `Scope`, flowchart, `Proposed changes`, `OQ-02`, `V-03`) so merge-stage `:1:`/`:2:`/`:3:` reads fall back to `_git_blob_sha(repo_dir, ":0:", md_rel)` when `rev` has no stage entry for `.md`, while keeping strict no-fallback on `:0:` and commits, and added a test in `E-01` (recommendation strength: strong). |
| PR-204 | MEDIUM | IN-SCOPE | R1 / C caller-impact inventory | `agent_workflows/plan_readiness.py:2574`; `agent_workflows/runner_shared.py:9437`; `agent_workflows/hooks/ipd_dependency_statement_gate.py:187-226`; `96wev-not32` `Project conventions`, `Findings` caller-impact table, `Deferred` | Production `read_at(` call sites outside `artifact_meta.py` grew from 13 to 18 since Round 1 (adding `plan_readiness.py:2574`, `runner_shared.py:9437`, and extra hook sites), and `ipd_dependency_statement_gate.py::_staged_ipd_overlay` now fails closed (`RULE_IPD_DEP_MALFORMED`) instead of skipping. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `Project conventions` (removing hardcoded count), `F-06`, the caller-impact table, and `Deferred` to cover every current caller accurately; confirmed no additional caller needs `_read_log_state_at` (recommendation strength: strong). |
| PR-205 | LOW | IN-SCOPE | R1 / Governance metadata-v2, spec link & `IPD-C802` | `aw check plans` advisory `check.plan-spec-link-missing` on `96wev-not32`; commit `5079765c0`; `96wev-not32` lines 12, 53, 55, 139-140, 157, 194, 217, 231, 233, 239 | `96wev-not32` lacked `--from-spec 45xew-rij49`, cited retired legacy header bullets in prose, had two em dashes on line 194 (`IPD-C802`), and listed `Proposed changes` items 4 and 5 out of dependency order relative to the flowchart. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Recorded `--from-spec 45xew-rij49` via `aw ipd set`, updated prose to metadata-v2 field names (`scope_paths`, `status: approved`, `item_dependencies: none`, `blocks_release: next`), replaced the two em dashes with parentheses, and reordered `Proposed changes` items 4 (`E-06`) and 5 (`E-04`) to match the flowchart (recommendation strength: strong). |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | Which version constant should `E-02` bump to invalidate pre-existing unvalidated `rev_mirrors` rows? | Bump `artifact_meta.LOADER_VERSION` from `"log_v2"` to `"log_v3"` | Keep Round 1's `LEGACY_LOADER_VERSION` (impossible: removed during `97mac-xac31` cutover) | `agent_workflows/artifact_meta.py:2361-2370,2422-2440` (`LOADER_VERSION`, `compute_schema_hash`) | yes |
| D-2 | How should `read_at` resolve `.md` mirrors during merge stages (`:1:`, `:2:`, `:3:`) when only `meta/<id6>.jsonl` conflicted? | Fall back to `:0:` for the `.md` blob only when `rev in (":1:", ":2:", ":3:")` and the exact stage entry is absent | Return `mirror-missing:` (rejected: breaks legitimate 3-way merges where only `.jsonl` conflicted and `.md` merged cleanly into `:0:`) | `agent_workflows/artifact_meta.py:7081-7117` (`_git_blob_sha`); `agent_workflows/runner_shared.py:6269,6290` | yes |
| D-3 | Should `96wev-not32` link `--from-spec 45xew-rij49`? | Yes, set `from_spec: 45xew-rij49` via `aw ipd set` | Leave unlinked (rejected: triggers `check.plan-spec-link-missing` when `96wev-not32` directly implements `45xew-rij49` 4.4, 4.5a, 4.9.4, and `AC-33`) | `aw check plans`; `agent_workflows/check_engine.py:336-346` | yes |
| D-4 | Review tier for Round 2 | standard | simple (rejected: modifies shared revision reader and four commit-gate callers) | Step T answers (1 Yes, 2 Yes, 3 No, 4 Yes, 5 Yes) | yes |
