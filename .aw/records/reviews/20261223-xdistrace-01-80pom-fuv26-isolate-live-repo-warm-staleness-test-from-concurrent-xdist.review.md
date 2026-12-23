---
subject: 80pom-fuv26
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/80pom-fuv26.jsonl; use `aw show 80pom-fuv26`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 80pom-fuv26

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `E-01` step 2, `V-01`, Mermaid flowchart | Saved and restored `_SEEN_STALENESS_REPOS`, `_CLEARED_REPOS_AT_GEN`, and `_STALENESS_CLEAR_GEN` without resetting on entry and without isolating `_STALENESS_CACHE` | Save, reset on entry (`_STALENESS_CACHE`, `_SEEN_STALENESS_REPOS`, `_CLEARED_REPOS_AT_GEN`, `_STALENESS_CLEAR_GEN = 0`), and restore all four globals in `finally` | Prevents in-memory `_STALENESS_CACHE` hits from skipping private SQLite writes during prime and prevents inheriting non-zero generation counters (`PR-001`) |
| `E-01` step 1, `V-01`, Mermaid flowchart | Hardcoded `src_db = repo_root / ".aw" / "state" / "index.db"`; fallback omitted `-wal`/`-shm` sidecar cleanup, `private_ctx` parameter on `check_freshness`, and `conn.close()` in `finally` | Resolve `src_db` from `base_ctx.logical_roots["state"]`, remove partial `-wal`/`-shm` sidecars on fallback, pass `private_ctx` to `check_freshness`, and close `conn` in `finally` | Prevents fallback leaks or accidental resolution back to shared live state root (`PR-002`) |
| `E-04`, `Proposed changes` item 4, `Required tests / validation`, `V-01`, `V-04` | Required bare `python3 -m pytest` (with budget enforcement), `aw attention --check` (exit 0), and whole-repo `aw check --agent`; omitted `aw index rebuild` guidance if `.aw/state/index.db` is absent | Switched core correctness check to `AW_CORE_BUDGET_ENFORCE=0 python3 -m pytest`, scoped repo checks to `aw check plans --agent`, `aw check citations <plan>`, and `aw sanitize --agent`, and added `aw index rebuild` guidance when `.aw/state/index.db` is absent | Removes three unsatisfiable/flaky environmental gates verified against live repo state (`PR-003`) |
| `E-02` step 1, `V-03(b)` | Omitted `with _meta.scan_once():` parity in synthetic snapshot test; `rg` pattern missed whitespace inside `()` and did not distinguish executable calls from docstring text | Wrapped synthetic snapshot test in `with _meta.scan_once():` and updated `V-03(b)` to `rg -n "clear_review_staleness_cache\(\s*\)" tests/` confirming the only remaining executable zero-argument call | Matches live-corpus `scan_once()` connection-reuse path and makes `V-03(b)` exact (`PR-004`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step T

- Checked: `aw show 80pom-fuv26`, `.aw/records/meta/80pom-fuv26.jsonl`, `.aw/records/plans/pending/20261223-xdistrace-01-80pom-fuv26-isolate-live-repo-warm-staleness-test-from-concurrent-xdist.ipd.md` (4 `E-*` items, 3 task groups, 3 test-only `scope_paths`, `blocks_release: next`, `work_kind: bug`, singleton Set `xdistrace`, no `.spec.md` edits).

1. No: changes three test files only; does not change any specification, CLI option, output format, file format, or public API (zero-argument `clear_review_staleness_cache()` contract is preserved).
2. No: does not touch any guarded module under `agent_workflows/`.
3. Yes (moderate): four execution items across three task groups and three test files involving SQLite WAL online backup, patching `artifact_meta.legacy_context`, and process-global cache/generation state in `plan_readiness`.
4. Yes: all three modified test files are explicitly declared in `scope_paths`.
5. No: test-only edits are easily reversible and cannot lose repository data, though a broken context patch or leaked global state would cause cross-test pollution inside an xdist worker.

AW-TIER: standard

### Step R1

- Checked: `aw check citations .aw/records/plans/pending/20261223-xdistrace-01-80pom-fuv26-isolate-live-repo-warm-staleness-test-from-concurrent-xdist.ipd.md` (0 unresolved across 73 checked), backlog `40sij-tus70`, commit `a5271149d`, `tests/slow_allowlist.txt`, `tests/test_staleness_and_research_perf.py`, `tests/test_attention_review_context.py`, `tests/test_companion_doctor_and_carriers.py`, `agent_workflows/plan_readiness.py` (`clear_review_staleness_cache`, `review_staleness_index`), `agent_workflows/artifact_meta.py` (`legacy_context`, `_cache_refresh_lock`, `open_cache`, `check_freshness`, `_open_existing_staleness_db`), `agent_workflows/research_index.py` (`_meta_context_for_research_root`, `scoped_pipeline_state`, `cited_by_executed_ids`), and `agent_workflows/worktree_lease.py::_seed_worktree_index_db`.
- Verified zero by-value `from ... import legacy_context` imports across `agent_workflows/` and `tests/`, confirming patching `agent_workflows/artifact_meta.py::legacy_context` intercepts all three production paths.
- Exhaustive search of `clear_review_staleness_cache` across `tests/` confirmed only `tests/test_attention_review_context.py` (`repo`), `tests/test_companion_doctor_and_carriers.py` (`target`), and the already-isolated `tests/test_staleness_and_research_perf.py::test_zero_arg_clear_review_staleness_cache_cross_process_invalidation` omit `repo_root`.

### Step R2

- Checked: `aw ipd lint --phase author --agent` (clean, 0 findings), E/V 1:1 bijection, `scope_paths`, `item_dependencies`, execution contract in `## Approval and execution gate`, deferred-item carriers (both `Carrier-Declined` with valid rationales), and live behavior of `aw attention --check --agent`, `aw check plans --agent`, and `aw sanitize --agent`.
- Found and fixed `PR-003`: `aw attention --check --agent` currently exits 1 on this repository due to unrelated live lane state (`aw/lane/86qob-rep95` stranded), bare `python3 -m pytest` is exposed to the pre-existing 30s core-tier budget overrun (backlog `15gez-jaw54`, while `80pom-fuv26` touches zero `@pytest.mark.core` tests), and `V-01` required a non-skipped run without noting `aw index rebuild` if `.aw/state/index.db` is absent in a fresh lane worktree.
- Found and fixed `PR-004` (`V-03(b)` regex and executable-call wording; `E-02` `scan_once()` parity).
- Execution contract verified complete: zero open questions (no `IPD-Q502` disguised preconditions), declarative scope fence with `--scope-reason`/`--scope-ack`, pasted-output honesty rule, path-scoped `aw commit 80pom-fuv26` with never-push, and conditional runner/executor `aw ipd finalize` ownership.

### Step R3

- Checked: Security and privacy posture across all three test files against `steps/r3-security.md` (full form).
- Read-only SQLite URI (`?mode=ro`) snapshot writes only inside pytest's `tmp_path`; no production code, credentials, auth, sandbox, or network changes; `aw sanitize --agent` runs in `V-04`. Zero security or privacy findings.

### Step R4

- Checked: Concurrency correctness, SQLite WAL backup and fallback cleanup, process-global cache isolation, behavioral testing (`GEMINI.md` Rule 6 / `GUIDING_PRINCIPLES.md` P16), right-sizing (4 E-items, 3 task groups, 3 `scope_paths`), and `## Spec / documentation sync` (`N/A`, verified accurate).
- Found and fixed `PR-001` (`_isolated_state_context` must clear and reset `_STALENESS_CACHE` and the three generation globals on entry, not only save/restore them, to prevent in-memory cache hits during prime from skipping private SQLite writes) and `PR-002` (resolve `src_db` from `base_ctx.logical_roots["state"]`, remove `-wal`/`-shm` sidecars on fallback, pass `private_ctx` to `check_freshness`, and close `conn` in `finally`).

### Step S5

- Checked: `## Open questions`, `## Deferred / out of scope (with reason)`, `## Approval and execution gate`, and all findings (`PR-001` through `PR-004`).
- All four findings carry `Overall: Low` remediation risk and were fixed in place. Zero open questions, zero disguised prose preconditions (`IPD-Q502`), zero irreversible reviewer decisions, and both deferred items carry valid `Carrier-Declined` rationales.

### Step S6

- Checked: Revisions did not add or remove any `E-*` or `V-*` item, did not change `scope_paths` or `item_dependencies`, and introduced no new questions or structural ambiguities. Re-ran `aw ipd lint --phase review-finalize --agent` and `aw check citations` after revisions.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | R4 Correctness / Concurrency | `.aw/records/plans/pending/20261223-xdistrace-01-80pom-fuv26-isolate-live-repo-warm-staleness-test-from-concurrent-xdist.ipd.md` (`E-01` step 2); `agent_workflows/plan_readiness.py::review_staleness_index` | `_isolated_state_context` only saved and restored `_SEEN_STALENESS_REPOS`, `_CLEARED_REPOS_AT_GEN`, and `_STALENESS_CLEAR_GEN` without resetting them on entry and without isolating `_STALENESS_CACHE`. An earlier test in the same worker that populated `_STALENESS_CACHE` for `repo_root` would cause the prime call to hit memory and skip writing to the private SQLite `review_staleness_cache`, causing the subsequent warm call (after `_STALENESS_CACHE.clear()`) to miss SQLite and spawn `git log`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01` step 2, `V-01`, and the Mermaid flowchart so `_isolated_state_context` saves `_STALENESS_CACHE` (shallow copy) plus the three generation globals, clears all three containers and sets `_STALENESS_CLEAR_GEN = 0` on entry, and restores all four in `finally`. Recommendation strength: `very strong`. |
| PR-002 | MEDIUM | IN-SCOPE | R4 Correctness | `.aw/records/plans/pending/20261223-xdistrace-01-80pom-fuv26-isolate-live-repo-warm-staleness-test-from-concurrent-xdist.ipd.md` (`E-01` step 1); `agent_workflows/artifact_meta.py::open_cache`; `agent_workflows/artifact_meta.py::check_freshness` | `_snapshot_index_db_to_private_state` hardcoded `repo_root / ".aw" / "state" / "index.db"`, and its fallback branch omitted removing `-wal`/`-shm` sidecars, omitted passing `private_ctx` to `check_freshness`, and omitted closing the `open_cache` connection in a `finally` block. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01` step 1, `V-01`, and the Mermaid flowchart to derive `src_db` from `base_ctx.logical_roots["state"]`, unlink partial `dst_db` plus `-wal`/`-shm` sidecars on fallback, pass `private_ctx` to `check_freshness`, and close `conn` in `finally`. Recommendation strength: `strong`. |
| PR-003 | HIGH | IN-SCOPE | R2 Executability | `.aw/records/plans/pending/20261223-xdistrace-01-80pom-fuv26-isolate-live-repo-warm-staleness-test-from-concurrent-xdist.ipd.md` (`E-04`, `V-01`, `V-04`); `CONTRIBUTING.md` "load-immune cached correctness gate"; `tests/test_staleness_and_research_perf.py::test_live_repo_warm_zero_subprocess_zero_walk_and_zero_reads` | `E-04`/`V-04` demanded `aw attention --check` exit 0 (currently exits 1 on unrelated live lane `aw/lane/86qob-rep95`), whole-repo `aw check --agent`, and budget-enforced bare `python3 -m pytest` (exposed to pre-existing 30s overrun in backlog `15gez-jaw54`, while this plan edits zero `@pytest.mark.core` tests); `V-01` demanded a non-skipped live-corpus run without noting `aw index rebuild` if `.aw/state/index.db` is absent in a fresh lane worktree. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Switched `E-04`/`V-04` to `AW_CORE_BUDGET_ENFORCE=0 python3 -m pytest`, scoped repository checks to `aw check plans --agent`, `aw check citations <plan>`, and `aw sanitize --agent`, and noted running `aw index rebuild` before `V-01` if `.aw/state/index.db` is absent. Recommendation strength: `very strong`. |
| PR-004 | LOW | IN-SCOPE | R2 Executability & P Proofreading | `.aw/records/plans/pending/20261223-xdistrace-01-80pom-fuv26-isolate-live-repo-warm-staleness-test-from-concurrent-xdist.ipd.md` (`E-02` step 1, `V-03(b)`); `tests/test_staleness_and_research_perf.py::test_live_repo_warm_zero_subprocess_zero_walk_and_zero_reads` | `E-02` step 1 omitted `with _meta.scan_once():` (used by the real live-corpus test for `_open_existing_staleness_db` connection reuse), and `V-03(b)` used `clear_review_staleness_cache\(\)` without `\s*` or distinguishing executable calls from docstring mentions in `tests/test_staleness_and_research_perf.py`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Wrapped `E-02` step 1 in `with _meta.scan_once():` and updated `V-03(b)` to `rg -n "clear_review_staleness_cache\(\s*\)" tests/` confirming the only remaining executable zero-argument call is in `test_zero_arg_clear_review_staleness_cache_cross_process_invalidation`. Recommendation strength: `medium`. |
