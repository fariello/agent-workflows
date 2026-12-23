---
subject: 78vih-vim66
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/78vih-vim66.jsonl; use `aw show 78vih-vim66`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 78vih-vim66

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `E-01`, `## Project conventions discovered`, `## Proposed changes` item 1 | Offered passing a pre-read metadata `state` to `lint_text` (or caching `read_text`) without warning about `state_from_read_text` | Required caching pure `artifact_meta.read_text(text, record_type="ipd")` via a bounded `@functools.lru_cache(maxsize=512)` helper inside `lint_text`'s `if state is None:` branch so `state_from_read_text` stays `True` and `_fence_guard` is preserved | Prevents passing a pre-read `state` from flipping `state_from_read_text` to `False` and silently disabling `_fence_guard` across nine lint checks (`PR-001`) |
| `E-02`, `E-04`, `## Project conventions discovered`, `## Proposed changes` items 2 & 3 | Referenced a non-existent dummy `pytest.ini` in `test_suite_slot_lock.py` and omitted `register_process_tempdir` and post-clone `_mypy_seed` copy in `E-02` | Named the actual two nested pytest calls (`fallback_proc` and `override_proc`) and `0.6s`/`0.4s` timeout margins in `test_suite_slot_lock.py`, and required `tests/support.py::register_process_tempdir`, lock-file filtering, and post-clone `_mypy_seed` copy in `E-02` | Matches actual test implementations and repository tempdir-cleanup convention (`PR-002`) |
| `E-03`, `E-04`, `V-01`..`V-04` | Used rigid "identical collected test counts" and hardcoded "all 9 tests" bars | Replaced with execution-time re-derived non-deletion bars (`after >= before`) plus explicit pinned behaviors for each suite | Follows R2 re-derivation convention (`PR-003`) |
| `E-01`, `E-05`, `## Project conventions discovered`, `## Spec / documentation sync` | Used pytest `path::Class::method` syntax at line 51 and left `YAML`, `JSON`, and `CLI` unexpanded | Rewrote line 51 to Section 11.1 `path::Class.method`, expanded `YAML`, `JSON`, and `CLI` on first use, and formatted `E-01`/`E-02` into numbered steps | Resolves the `aw check citations` finding and meets `technical-writing.md` (`PR-004`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguity remains. | None | None | strong |

### Step T

1. No. Memoizing pure `ipd_schema.e_item_density_advisory` and caching pure `artifact_meta.read_text` inside `ipd_lint.lint_text` preserve all signatures, diagnostics, CLI flags, and output formats.
2. No. None of the 6 `scope_paths` touch `quickpipe.excluded_paths`.
3. No. Five E-items across 3 task groups touching 2 lint modules and 4 test suites in one cohesive Order 05 child plan.
4. Yes. `.aw/records/meta/78vih-vim66.jsonl` declares all 6 `scope_paths` (`agent_workflows/ipd_schema.py`, `agent_workflows/ipd_lint.py`, `tests/test_ipd_lint.py`, `tests/test_attributable_typecheck.py`, `tests/test_hang_guard_budget.py`, `tests/test_suite_slot_lock.py`) and `item_dependencies: none`.
5. Yes. A bug in `ipd_lint.lint_text` caching (such as flipping `state_from_read_text` and disabling `_fence_guard`) would silently alter IPD conformance linting across the repository, and tightening timer/lock margins in `test_suite_slot_lock.py` or `test_hang_guard_budget.py` would introduce load flakiness.
- Selected tier: `standard` (question 5 is "yes"; questions 1 through 3 are "no"; full `R1` through `R4` checks applied).

AW-TIER: standard

### Step R1

- Checked: `aw check citations` on the plan (initial 1 `[file-missing]` hit at line 51; 0 unresolved after `PR-004`), `.aw/records/meta/78vih-vim66.jsonl`, orchestrator `77meg-kiq16`, backlog `38fax-dub38`, `agent_workflows/ipd_schema.py::e_item_density_advisory:2195-2292`, `agent_workflows/ipd_lint.py` (`check_density:1938-1958`, `lint_text:3456-3582`), `agent_workflows/artifact_meta.py::read_text:7224-7330`, `agent_workflows/typecheck_gate.py` (`mypy_cache_dir:108`, `compare_trees:275`, `staged_main:337-380`), `agent_workflows/suite_cache.py::suite_slot:1010-1060`, `tests/test_ipd_lint.py` (`C_SIZE_DENSITY:2499,3067,3076`, `_assert_corpus_shard_neutrality:4849-4934`, `AllRootRegressionTests:4348`), `tests/test_ipd_schema.py` (exists, exercises `e_item_density_advisory`), `tests/test_attributable_typecheck.py`, `tests/test_hang_guard_budget.py`, and `tests/test_suite_slot_lock.py`.
- Verified `e_item_density_advisory` is pure (`str -> Optional[str]`), `ipd_lint.py` never mutates `state`, `tests/test_ipd_lint.py` asserts `C_SIZE_DENSITY` (`IPD-Z602`) and never mocks `artifact_meta.read_text`, `staged_main` emits `"HEAD already carries 1"` to `out`, and all 4 `V-05` mutation targets are reachable and killable (including `@contextlib.contextmanager def suite_slot` under `--op raise`). Caught `_fence_guard=state_from_read_text` (`PR-001`) and the non-existent dummy `pytest.ini` in `E-04` (`PR-002`).

### Step R2

- Checked: `E-01`..`E-05` to `V-01`..`V-05` 1:1 bijection, `scope_paths` (6 files, strictly disjoint from Set `testeff3` Orders 01-04 and 06), `item_dependencies: none`, `from_backlog: 38fax-dub38`, `aw ipd lint --phase author --agent` (clean, exit 0, 0 findings), `IPD-Q502` (no disguised prose preconditions), live-artifact/test-count re-derivation convention (`PR-003`), runtime-demonstration reachability (`V-05` mutation probes), carrier validity (`17fej-puq13` exists in `pending/` and depends on `executed:78vih-vim66`), and `## Approval and execution gate` execution contract (all 5 required elements present and conformant, including `--scope-ack` guidance if `tests/test_suite_slot_lock.py` stays unmodified).

### Step R3

- Checked: full security and privacy rubric across `agent_workflows/ipd_schema.py`, `agent_workflows/ipd_lint.py`, and the 4 test suites.
- Bounded `@functools.lru_cache` sizes (`maxsize=4096` for `e_item_density_advisory`, `maxsize=512` for `_read_ipd_text_state`) prevent unbounded memory growth, cache only pure deterministic string parses, and touch no secrets, trust boundaries, or shell commands.
- `PR-001` guarantees `_fence_guard` enforcement in `agent_workflows/ipd_lint.py::lint_text` is never weakened.
- `tests/test_suite_slot_lock.py` preserves `AW_SUITE_LOCK_DIR` isolation checks and `0o700` lock-directory handling unchanged.

### Step R4

- Checked: correctness and data integrity (`PR-001` preserves `state_from_read_text = True` and `_fence_guard` across all 9 checks; `e_item_density_advisory` purity verified; `state` immutability inside `lint_text` verified; `PR-002` preserves post-clone `_mypy_seed` copy and `register_process_tempdir` cleanup), architecture and KISS (minimal stdlib `functools.lru_cache`, zero new dependencies, reuses `clone_template_git_repo` and `typecheck_gate.staged_main`), anti-regression and domain invariants (keeps 1 real subprocess `.pre-commit-config.yaml` hook test in `StagedHookTests`, preserves `@pytest.mark.core` marks, preserves all POSIX timer, `SIGKILL`, and heartbeat margins), testing and verification (behavioral-only tests under P16, four post-commit `tools/mutation_probe.py` killed verdicts, `mypy`, `tests/test_ipd_schema.py`), right-sizing (5 E-items, 6 `scope_paths`), Mermaid `flowchart TD` alignment (`technical-writing.md` requirement 12), and `## Spec / documentation sync` (`N/A` verified).

### Step S5

- Checked: `## Open questions` (`No open questions`), `IPD-Q502` (zero disguised human preconditions), `## Deferred / out of scope (with reason)` (`17fej-puq13` live pending carrier depending on `executed:78vih-vim66`), and Round 1 findings (`PR-001` through `PR-004`).
- All four findings had `Overall: Low` remediation risk and were fixed in place. Zero findings remain `OPEN` or `DEFERRED`, zero human decisions are needed (`questions: []` in the outcome JSON), and no open questions were autonomously resolved from evidence (`### Decisions` omitted).

### Step S6

- Checked: No `E-*` or `V-*` items were added or removed, `scope_paths` and `item_dependencies` did not change, all four findings were fixed cleanly in place without introducing new ambiguities or questions, and `aw ipd lint --phase review-finalize --agent` plus `aw check citations` pass cleanly.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | R4 Correctness & Anti-Regression | `agent_workflows/ipd_lint.py::lint_text:3476-3545` (`state_from_read_text`, `_fence_guard`) | `E-01` suggested accepting/passing a pre-read metadata `state` to `lint_text`, which already accepts `state` and sets `state_from_read_text = True` only when `state is None`; passing a pre-read `state` directly from `tests/test_ipd_lint.py` would silently flip `_fence_guard` to `False` across nine lint checks. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01`, `## Project conventions discovered`, and `## Proposed changes` item 1 to memoize `artifact_meta.read_text(text, record_type="ipd")` via a bounded `@functools.lru_cache(maxsize=512)` helper inside `lint_text`'s `if state is None:` branch, keeping `state_from_read_text = True` and `lint_text`'s signature intact. Recommendation strength: very strong. |
| PR-002 | MEDIUM | IN-SCOPE | R1 References / R4 Correctness | `tests/test_suite_slot_lock.py::test_unit_tests_calling_run_suite_check_ignore_held_host_slots:752-808`, `test_suite_slot_lock.py:372`; `tests/test_attributable_typecheck.py::_RepoCase.setUp:103-119` | `E-04` referred to a non-existent dummy `pytest.ini` instead of the two direct nested `pytest` subprocess invocations (`fallback_proc` and `override_proc`) and cited `2s` instead of actual `0.6s`/`0.4s` timeout values; `E-02` omitted `tests/support.py::register_process_tempdir` cleanup, lock-file filtering, and post-clone `_mypy_seed` copy. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02`, `E-04`, `## Project conventions discovered`, and `## Proposed changes` items 2 & 3 to name the exact nested pytest calls, actual timeout values, `register_process_tempdir`, and post-clone `_mypy_seed` copy. Recommendation strength: strong. |
| PR-003 | MEDIUM | IN-SCOPE | R2 Executability / Re-derivation | Plan `E-03`, `E-04`, `V-01`, `V-02`, `V-03`, `V-04`; `.aw/system/workflows/plan-review/steps/r2-executability.md` | `V-01`/`V-02` used rigid "identical collected test counts" bars and `V-03`/`V-04` used hardcoded "all 9 tests" bars without execution-time re-derivation or explicit pinned behavioral requirements. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-03`, `E-04`, and `V-01` through `V-04` to require zero removed tests (`after >= before`, re-derived at execution time) plus explicit pinned behaviors for each suite. Recommendation strength: strong. |
| PR-004 | LOW | IN-SCOPE | Check P / R1 Citations | `aw check citations` (1 `[file-missing]` hit at line 51); `.aw/system/workflows/technical-writing/technical-writing.md` | Line 51 used pytest `path::Class::method` syntax instead of Section 11.1 `path::Class.method`, `YAML`/`JSON`/`CLI` were unexpanded on first use, and `E-01`/`E-02` were dense paragraphs. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Rewrote line 51 to `path::Class.method`, expanded `YAML`, `JSON`, and `CLI` on first use, and structured `E-01`/`E-02` into clear numbered steps. Recommendation strength: strong. |
