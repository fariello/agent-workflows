---
subject: 88nek-naj78
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/88nek-naj78.jsonl; use aw show 88nek-naj78; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: IPD 88nek-naj78

## Round 1

Reviewed `.aw/records/plans/pending/20261229-testeff7-05-88nek-naj78-cache-suite-cache-distributions-digest-batch-working-tree-id.ipd.md` in an isolated non-interactive review-sweep lane. The target plan was at `to-review`, committed and unchanged on entry, so the pre-review snapshot commit was skipped. Structural preflight `aw ipd lint --phase author --agent` returned `clean` (exit 0), and `aw check citations` reported 0 unresolved citations across 46 checked. Three findings (`PR-001` `HIGH`, `PR-002` `MEDIUM`, `PR-003` `LOW`, all `Overall:Low` Remediation Risk) were identified and fixed in place, leaving zero open questions and zero unfixed findings (verdict: `APPROVE WITH REVISIONS APPLIED`, readiness: `go-pending-approval`, review depth: `standard`).

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal` item 1, `E-01` item 2, `## Proposed changes` item 1 & diagram, `## Spec / documentation sync` | Built `_distributions_digest` cache key from raw `sys.path` entries (`os.stat("")` fails on empty cwd entry), omitted `sys.meta_path` and archive `st_size`, and left `_DISTRIBUTIONS_DIGEST_CACHE` unbounded | Resolved `entry or os.getcwd()` via `os.path.abspath`, added `st_size` and `tuple(id(f) for f in sys.meta_path)`, and bounded `_DISTRIBUTIONS_DIGEST_CACHE` (clearing when `len > 8`) | Closed stale-cache coherence gaps across `os.chdir`, `.whl`/`.zip` path entries, and custom `sys.meta_path` finders (`PR-001`) |
| `E-03` item 1, `## Proposed changes` item 3, `## Required tests / validation`, `V-01` | Cited nonexistent `tests/test_suite_slots.py` conditionally and checked only `tests/test_core_tier_selection.py` in `V-01` | Named the exact existing sibling regression suites (`tests/test_core_tier_selection.py`, `tests/test_suite_slot_lock.py`, `tests/test_suite_baseline_direction.py`, `tests/test_suite_baseline_mode_gate.py`, `tests/test_suite_exit_code_authority.py`) | Removed nonexistent filename and tightened `V-01` regression coverage (`PR-002`) |
| `E-01` item 3, `## Proposed changes` Mermaid diagram, `## Goal` item 1 | Omitted explicit non-empty line-count check and `timeout=10.0` in `_working_tree_id`; diagram routed non-git fallback into `TREE`; long sentence in `## Goal` item 1 | Specified `len(lines) == 3 and all(lines)` / `len(lines) == 2 and all(lines)` and `timeout=10.0`, added the `Non-git -> ERR` branch to the Mermaid flowchart, and split `## Goal` item 1 | Aligned diagram with text and improved clarity (`PR-003`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step T

1. No: `agent_workflows/suite_cache.py::suite_key`, `_working_tree_id`, and `_distributions_digest` keep their exact signatures, return types, and SHA-256 cache-key values; `tests/test_suite_cache.py` is a test suite.
2. No: declared `scope_paths` (`agent_workflows/suite_cache.py` and `tests/test_suite_cache.py`) touch none of the seven guarded security/isolation modules.
3. No: 3 `E-*` items across 3 task groups touching 2 files.
4. Yes: `scope_paths` explicitly declares both files in `.aw/records/meta/88nek-naj78.jsonl`.
5. Yes: a stale `_distributions_digest()` cache key could serve a false `aw suite` pass after package or `sys.path`/`os.chdir` changes, and a broken `_working_tree_id` rev-parse fallback could break `suite_key()` on unborn-HEAD or non-git directories. Rated `standard` to run full R1, R2, R3, and R4 checks.

AW-TIER: standard

### Step R1

- Checked: `aw check citations` on `88nek-naj78` (0 unresolved across 46 checked pre-edit), `.aw/records/meta/88nek-naj78.jsonl` (`from_backlog: 46fuz-mey44`, `item_dependencies: none`, 2 `scope_paths`), backlog `46fuz-mey44`, Set `testeff7` orchestrator `42tus-fij77`, `agent_workflows/suite_cache.py` (`_distributions_digest`, `_working_tree_id`, `suite_key`), `tests/test_suite_cache.py` (`_get_suite_fixture_base_template`, `_init_fixture_repo`, `atexit`, `pytest.ini`), `tools/mutation_probe.py`, and all `tests/*suite*.py` files.
- Verified empirically with real `git -C <dir> rev-parse --git-path index --git-path objects --verify HEAD` across normal repo (`rc=0`, 3 lines), unborn-HEAD repo (`rc=128`, fallback `--git-path index --git-path objects` returns `rc=0`, 2 lines), and non-git dir (`rc=128` on both).
- Found that `tests/test_suite_slots.py` does not exist (`PR-002`); the real sibling test suites are `tests/test_suite_slot_lock.py`, `tests/test_suite_baseline_direction.py`, `tests/test_suite_baseline_mode_gate.py`, and `tests/test_suite_exit_code_authority.py`.

### Step R2

- Checked: `E-01`..`E-03` to `V-01`..`V-03` 1:1 bijection, `scope_paths` alignment, `item_dependencies: none`, concrete non-tautological evidence in every `V-*`, live-artifact/test-count rules, runtime-demonstration reachability, `## Deferred / out of scope (with reason)` carrier (`57vex-wix23`, live pending), `## Approval and execution gate` (all 5 execution contract clauses present, non-stopping scope-fence wording, conditional runner/executor finalize ownership), and `IPD-Q502` (zero disguised prose preconditions).
- Confirmed runtime-demonstration reachability for `V-01`..`V-03`: `V-01` reaches `_distributions_digest` and `suite_key` (`E-01`) plus regression suites, `V-02` reaches before/after `--durations=0` timings and `git diff` (`E-01`, `E-02`), and `V-03` reaches `tools/mutation_probe.py::probe` targeting `agent_workflows/suite_cache.py::suite_key` (`--op return-none`) and `agent_workflows/suite_cache.py::_working_tree_id` (`--op raise`) on committed `HEAD`.

### Step R3

- Checked: full security and privacy rubric (identity/authorization, trust boundaries, subprocess/file safety, sensitive data minimization, privileged bypasses).
- Confirmed `_working_tree_id` uses argument-list `subprocess.run` (no shell), preserves temporary index/object isolation (never mutating the real index or object store), and `_distributions_digest` persists only a SHA-256 hex digest with no raw paths or environment values leaked.

### Step R4

- Checked: correctness/data integrity, architecture/operability, anti-regression/domain invariants, testing/verification, KISS/principles, right-sizing/conceptual density (3 `E-*` items across 3 groups, 1 focused concern per item), and `## Spec / documentation sync` (`N/A`, truthful).
- Caught and fixed `PR-001`: resolving `entry or os.getcwd()` via `os.path.abspath`, including `st_size` and `tuple(id(f) for f in sys.meta_path)`, and bounding `_DISTRIBUTIONS_DIGEST_CACHE` ensures coherence across `os.chdir`, `.whl`/`.zip` path entries, and custom meta-path finders.
- Confirmed `-p no:cov -p no:anyio` in dummy fixture `pytest.ini` is a safe no-op even if either plugin is absent and breaks no assertions in `tests/test_suite_cache.py`.

### Step S5

- Checked: `## Open questions`, `## Approval and execution gate`, `## Deferred / out of scope (with reason)`, and all three findings (`PR-001` through `PR-003`).
- Confirmed zero open questions, zero disguised human preconditions (`IPD-Q502`), deferred allowlist pruning carries valid live pending carrier `57vex-wix23`, and all three findings are `FIXED` in place at `Low` Remediation Risk with no autonomous scope/design trade-offs requiring a `### Decisions` row.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | R4/Correctness | `agent_workflows/suite_cache.py:353-370` (`_distributions_digest`); `88nek-naj78` `E-01` item 2 | `E-01` item 2 stat'd raw `sys.path` entries without resolving `""` / relative paths against `os.getcwd()` (so `os.stat("")` always fails and misses `os.chdir()` into directories with different metadata), omitted `sys.meta_path` finder identities and archive `st_size`, and left `_DISTRIBUTIONS_DIGEST_CACHE` unbounded. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01` item 2 (and `## Goal`, `## Proposed changes`, and Mermaid diagram) to resolve `os.path.abspath(entry or os.getcwd())`, record `(resolved, st.st_mtime_ns, st.st_ino, st.st_size)` for both directories and archives, include `tuple(id(f) for f in sys.meta_path)`, and bound `_DISTRIBUTIONS_DIGEST_CACHE` (`len > 8` clear). Recommendation strength: very strong. |
| PR-002 | MEDIUM | IN-SCOPE | R1/References & R2/Executability | `88nek-naj78` `E-03` item 1, `## Required tests / validation`, `V-01`; `tests/` directory | `E-03` item 1 cited nonexistent `tests/test_suite_slots.py` conditionally instead of the actual sibling `tests/*suite*.py` modules, and `V-01` checked only `tests/test_core_tier_selection.py`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Named the exact existing sibling regression suites (`tests/test_core_tier_selection.py`, `tests/test_suite_slot_lock.py`, `tests/test_suite_baseline_direction.py`, `tests/test_suite_baseline_mode_gate.py`, `tests/test_suite_exit_code_authority.py`) in `E-03`, `## Proposed changes`, `## Required tests / validation`, and `V-01`. Recommendation strength: strong. |
| PR-003 | LOW | IN-SCOPE | P/Proofread & R4/Correctness | `88nek-naj78` `## Goal` item 1, `E-01` item 3, `## Proposed changes` Mermaid diagram | `E-01` item 3 omitted explicit non-empty line-count validation (`len(lines) == 3 and all(lines)` / `len(lines) == 2 and all(lines)`) and `timeout=10.0`; the Mermaid flowchart routed non-git fallback unconditionally to `TREE` (disagreeing with the text, Technical Writing Standard Requirement 12(d)/(e)); and `## Goal` item 1 was a long multi-clause sentence. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added explicit non-empty line-count validation and `timeout=10.0` in `E-01` item 3, added the `Non-git -> ERR` branch in the Mermaid flowchart, and split `## Goal` item 1 cleanly. Recommendation strength: medium. |
