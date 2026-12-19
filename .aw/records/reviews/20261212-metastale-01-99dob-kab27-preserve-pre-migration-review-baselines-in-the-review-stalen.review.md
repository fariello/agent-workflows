---
subject: 99dob-kab27
subject_type: ipd
ref: .aw/records/reviews/20261212-metastale-01-99dob-kab27-preserve-pre-migration-review-baselines-in-the-review-stalen.review.md
---
<!-- aw-managed: review metadata lives in .aw/records/meta/99dob-kab27.jsonl; use `aw show 99dob-kab27`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 99dob-kab27

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Scope`, `## Deferred / out of scope` | Referenced backlog `35reg-roq41` without sibling plan `70gun-juh43`; used short module names | Normalized to Section 11.1 `path::Symbol` anchors and noted `35reg-roq41` graduated to sibling plan `70gun-juh43` (Order 02 in Set `metastale`) | Citation conformance and cross-plan accuracy (`PR-005`) |
| `E-01`, `V-01`, `E-04` test 6 | Left `reviewed_text == current_text` early return and `substantive_edit` text-inequality guard unchanged when states are passed | Required updating both identical-text guards so passing non-`None` `reviewed_state` or `current_state` still evaluates `frozen_region_digest`, plus behavioral coverage in `E-04` test 6 | Prevents silent false-negative when identical post-migration text is compared with differing metadata states (`PR-003`) |
| `E-02`, `V-02` | Streamed per-commit paths without grouping; dropped `legacy_candidates` whenever zero `log_rel` commits existed; indexed `.fields["scope_paths"]` directly | Required per-commit path grouping before classification, keeping `legacy_candidates` when zero `log_rel` commits exist and `plan-review:` did not touch `log_rel`, explicit skip on present log blob or missing plan blob with `prev_newest` advance, and guarded `.fields.get("scope_paths")` | Prevents silent batch wipe on `KeyError`, path-order misclassification, and missed pre-migration approvals under uncommitted migration (`PR-001`, `PR-002`) |
| `E-04`, `## Required tests / validation`, `V-03`, `V-04` | Omitted `tests/test_artifact_meta_body_cache.py` and `tests/test_staleness_and_research_perf.py`; omitted `--dir <repo>` in test 4 and several legacy bullet fields in fixture setup; omitted temporary worktree cleanup in `V-04` | Added both staleness-cache test modules to regression commands and `V-03`, specified full legacy fixture fields and `--dir <repo>`, added direct `read_review_staleness_cache` check in test 5, and required `git worktree remove --force` cleanup in `V-04` | Complete cache-regression coverage and reproducible fixture execution (`PR-004`, `PR-005`) |
| `## Goal`, `## Validation and cross-check`, `## Approval and execution gate` | Two em dashes (U+2014) in the validation reachability boilerplate (`IPD-C802`); short module names in prerequisites | Replaced em dashes with parentheses and normalized prerequisite symbols to `path::Symbol` form | Eliminates `IPD-C802` lint advisories and aligns with Section 11.1 (`PR-005`) |

#### Issues

(none)

### Step T

1. Yes. The plan amends spec `37fer-pey79` ("Review staleness advisory"), extends the public signature of `agent_workflows/plan_readiness.py::review_staleness_from_texts` (consumed by sibling plan `70gun-juh43`), and bumps `agent_workflows/artifact_meta.py::LOADER_VERSION` from `"log_v7"` to `"log_v8"`.
2. No. The plan touches review-staleness detection and SQLite staleness-cache invalidation (`plan_readiness.py`, `artifact_meta.py`); it does not touch leak sanitization, commit locks, worktree isolation, merge gates, or sandbox policy.
3. No. Five focused E-items in two task groups across two closely related production modules (`plan_readiness.py`, `artifact_meta.py`), one new test file, one spec paragraph, and `CHANGELOG.md`.
4. Yes. `scope_paths` lists six paths (`agent_workflows/plan_readiness.py`, `agent_workflows/artifact_meta.py`, `tests/test_migrated_review_staleness.py`, `.aw/records/specs/implemented/20260726-ipdauthor-01-37fer-pey79-ipd-spec.spec.md`, `.aw/records/meta/37fer-pey79.jsonl`, `CHANGELOG.md`) per `aw show 99dob-kab27`.
5. Yes. An uncaught exception in `review_staleness_index` silently blanks staleness results for all plans (`except Exception: return {}`), a flaw in legacy-candidate gating could let a post-migration edit forge a legacy approval baseline, and a broken cache check in `_open_existing_staleness_db` could disable persistent caching or serve stale rows.
- Selected tier: `standard` (matches the plan's size assessment).

AW-TIER: standard

### Step R1

- Checked: `agent_workflows/plan_readiness.py` (`ReviewStaleness:1800`, `review_contract_diff:1848`, `review_staleness_from_texts:1941`, `_encode_staleness_cache_row:2108`, `_LEGACY_HUMAN_APPROVAL_HIST_RE:2177`, `_parse_baseline_candidates_git_log:2208`, `_batch_read_git_blobs:2271`, `_qualifying_human_approval_from_log_blob:2323`, `_newest_legacy_history_record:2372`, `_qualifying_human_approval_from_legacy_blob:2384`, `clear_review_staleness_cache:2440`, `review_staleness_index:2472`, `last_plan_review_baseline:3190`), `agent_workflows/artifact_meta.py` (`LAYOUT_VERSION:3187`, `LOADER_VERSION:3210`, `compute_schema_hash:3264`, `open_cache:3654`, `read_text:6838`, `_open_existing_staleness_db:8441`, `read_review_staleness_cache:8477`, `write_review_staleness_cache:8534`, `clear_review_staleness_cache_rows:8580`, `read_at:9378`), `agent_workflows/ipd_lifecycle.py` (`frozen_region_digest:1220`, `_requirements_from_plan:1339`, `_frozen_scope_paths:1398`), `agent_workflows/ipd_lint.py` (`_overlay_state_into_meta_fields:701`, `parse:944`), `agent_workflows/review_rereview.py::evaluate_nogo_clearing:94`, `agent_workflows/status_set.py::run_scope_add_command:6991`, `tools/migrations/m0001_metadata_v2.py::run:2551`, `agent_workflows/cli.py:18939,19061`, `agent_workflows/check_engine.py:5225`, `agent_workflows/attention.py:2574,8189`, `tests/test_m0001_roundtrip.py:30,51,66`, `tests/test_artifact_meta_cache.py:1183`, `tests/test_artifact_meta_read.py:1217,1232`, `tests/test_artifact_meta_body_cache.py:114,1079,1141`, `tests/test_staleness_and_research_perf.py:298,379`, `.aw/records/specs/implemented/20260726-ipdauthor-01-37fer-pey79-ipd-spec.spec.md:46`, `.aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md:889,1818,2021`, `.aw/records/backlog/graduated/20261212-metastale-01-42nik-xuq14-migrated-review-staleness.backlog.md`, `.aw/records/research/reference/202612/20261212-metastale-01-91kig-nuy66-post-migration-review-staleness.findings.md`, sibling plan `70gun-juh43`, executed plan `34pis-dup46`, and `CHANGELOG.md`.
- Verified all cited symbols, files, spec sections, and test lower bounds (`LOADER_VERSION >= log_v7` across all cache tests). Verified `aw show stale-reviews --json` returns `count: 0` on the current repository. Verified `_parse_baseline_candidates_git_log` has only one caller (`plan_readiness.py:2983`).

### Step R2

- Checked: E/V bijection (`E-01`..`E-05` mapped 1:1 to `V-01`..`V-05`), `scope_paths` coverage (all 6 paths in `.aw/records/meta/99dob-kab27.jsonl` match the work), `item_dependencies: none` (sibling `70gun-juh43` depends on `executed:99dob-kab27`), concrete non-tautological evidence in every `V-*`, runtime-demonstration reachability of `V-02` (observable via `plan_readiness.review_staleness_index` and `m0001_metadata_v2.run` after `E-01`/`E-02`), absence of hardcoded live-corpus or test-count bars, absence of disguised human preconditions (`IPD-Q502`), and complete execution contract in `## Approval and execution gate` (resolved open questions, scope fence with `--scope-reason`/`--scope-ack`, honesty rule, `aw commit`/never-push, conditional runner/executor `aw ipd finalize`).
- Structural preflight (`aw ipd lint --phase author --agent`) returned exit 0 (`outcome: clean`, 2 info `IPD-C802` advisories on line 169). After revisions, `aw ipd lint --phase review-finalize --agent` will be verified for 0 findings.

### Step R3

- Checked (full form): approval-provenance trust boundary, git subprocess safety, SQLite query safety, and resource/error handling.
- Verified that post-migration `.ipd.md`-only edits cannot forge a pre-migration `--by-human` approval baseline: defense in depth comes from both `_parse_baseline_candidates_git_log` (excluding commits newer than or equal to the oldest `log_rel` commit, and excluding all legacy candidates when `plan-review:` touched `log_rel`) and `review_staleness_index` (requiring `(cand_sha, target.log_rel)` to be missing in git).
- Verified all git calls remain argv-only with `--`, SQLite lookup in `_open_existing_staleness_db` uses a fixed constant query with explicit connection close on mismatch or `sqlite3.Error`, and no secrets or private data are exposed.
- Found and fixed `PR-001` (uncaught `KeyError` on missing `- Scope-Paths:` in a legacy approval blob would silently discard all staleness results for the batch via the top-level `except Exception: return {}`).

### Step R4

- Checked: correctness and data integrity (A), architecture and operability (C), anti-regression and invariants (D), testing and verification (E), KISS/principles/UX (F), right-sizing and conceptual density, and spec/documentation sync.
- Found and fixed:
  - `PR-001`: guarded `.fields.get("scope_paths")` read for legacy approval blobs in `E-02` step 3.
  - `PR-002`: per-commit path grouping in `_parse_baseline_candidates_git_log`, uncommitted-migration (`commit=False`) handling when no `log_rel` commit was collected and `plan-review:` did not touch `log_rel`, and explicit missing-blob/`prev_newest` handling in `E-02` step 3.
  - `PR-003`: updated `reviewed_text == current_text` guards in `review_staleness_from_texts` (`E-01`) so identical text with differing metadata states still computes `frozen_region_digest`, plus test coverage in `E-04` test 6.
  - `PR-004`: added `tests/test_artifact_meta_body_cache.py` and `tests/test_staleness_and_research_perf.py` to regression tests and `V-03`, specified full legacy fixture fields and `--dir <repo>` in `E-04`, and added direct `read_review_staleness_cache` verification in `E-04` test 5.
  - `PR-005`: updated sibling `70gun-juh43` traceability, normalized Section 11.1 citations, removed `IPD-C802` em dashes, and required temporary worktree cleanup in `V-04`.
- Right-sizing check: 5 focused E-items in 2 task groups across 2 related modules; well-sized for one `standard` IPD without artificial splitting.
- Spec/documentation sync: verified `37fer-pey79` L46 honest-limits paragraph needs the exact amendment in `E-05`, `45xew-rij49` Sections 4.3/5.2 already permit `artifact_meta.read_text` on historical blobs (no change needed), and `CHANGELOG.md` `## 2.0.0 (pending)` receives one `- Fixed:` bullet with no em/en dashes.

### Step S5

- Checked: zero pre-existing open questions; zero disguised prose preconditions (`IPD-Q502`); zero findings left `OPEN` or `DEFERRED` (all `PR-001`..`PR-005` are `FIXED` with Low Remediation Risk); all self-resolved clarifications are `Reversible: yes` and recorded in `### Decisions` below.

### Step S6

- Checked: no `E-*` or `V-*` items were added or removed, and `scope_paths` and `item_dependencies` did not change. Swept the entire revised plan (`Scope`, `Goal`, `E-01`..`E-05`, `Findings`, `Proposed changes`, `Deferred / out of scope`, `Required tests / validation`, `V-01`..`V-05`, and `Approval and execution gate`) for consistency with every revision; zero stale references remain. One pass is sufficient.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | R4 Correctness / R3 Error handling | Plan `E-02` step 3; `agent_workflows/plan_readiness.py::review_staleness_index:3169` | `E-02` step 3 specified direct dictionary indexing `artifact_meta.read_text(reviewed_text, record_type="ipd").fields["scope_paths"]` without guarding missing keys or errors; a legacy approval blob lacking `- Scope-Paths:` would raise `KeyError` into `review_staleness_index`'s top-level `except Exception: return {}` and silently wipe out staleness verdicts for every plan in the batch. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced bracket indexing in `E-02` step 3 and `V-02` with a `try...except Exception:` guarded `(artifact_meta.read_text(reviewed_text, record_type="ipd").fields or {}).get("scope_paths")` read and guarded `target.cur_log_state` access. Recommendation strength: very strong. |
| PR-002 | MEDIUM | IN-SCOPE | R4 Correctness & Ordering | Plan `E-02` steps 1 and 3; `agent_workflows/plan_readiness.py::_parse_baseline_candidates_git_log:2241-2259`, `review_staleness_index:3064-3079` | Three edge cases in legacy-candidate collection: (1) streaming `lines[1:]` line-by-line can misclassify a commit touching both `rel` and `log_rel` if `rel` sorts before `log_rel`; (2) dropping `legacy_candidates` whenever zero `log_rel` commits were collected falsely discards committed pre-migration approvals when migration ran with `commit=False`; (3) `E-02` step 3 did not specify skipping missing `(sha, rel)` blobs or advancing `prev_newest`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02` steps 1 and 3 and `V-02` to group per-commit touched paths first, drop `legacy_candidates` on zero `log_rel` commits only when `plan-review:` touched `log_rel`, skip present log blobs and missing plan blobs, and advance `prev_newest` on examined pre-log candidates. Recommendation strength: strong. |
| PR-003 | MEDIUM | IN-SCOPE | R4 Correctness / API contract | Plan `E-01`, `V-01`; `agent_workflows/plan_readiness.py::review_staleness_from_texts:1968,1979` | `review_staleness_from_texts` short-circuits on `reviewed_text == current_text and not scope_paths_differ` (L1968) and guards digest comparison with `reviewed_text != current_text` (L1979). Adding `reviewed_state` and `current_state` without updating those two guards causes identical post-migration text with differing metadata states (and omitted `*_scope_paths`) to silently return `None`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01`, `E-04` test 6, and `V-01` so identical text short-circuits only when states are both `None` (or identical) and digest comparison runs whenever either state is supplied. Recommendation strength: strong. |
| PR-004 | MEDIUM | UNDER-SCOPE | R4 Testing & Verification | Plan `E-04`, `## Required tests / validation`, `V-03`; `tests/test_artifact_meta_body_cache.py:1079,1141`, `tests/test_staleness_and_research_perf.py:298,379` | Two test suites that directly exercise `_open_existing_staleness_db`, `read_review_staleness_cache`, `write_review_staleness_cache`, and persistent `review_staleness_index` caching were omitted from regression commands and `V-03`. Additionally, `E-04` omitted `--dir <repo>` on `ipd scope add`, omitted required legacy fixture bullets (`Set`, `Order`, `Kind`, `Item-Dependencies`, `Short-Description`), and did not assert `read_review_staleness_cache` returns `{}` directly in test 5. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added both test files to `## Required tests / validation` and `V-03`, specified complete legacy fixture fields and `--dir <repo>` in `E-04`, and added the direct `read_review_staleness_cache` check in `E-04` test 5 and `V-03`. Recommendation strength: strong. |
| PR-005 | LOW | IN-SCOPE | Check P / R1 / R2 Polish | Plan `## Scope`, `## Deferred / out of scope`, `## Validation and cross-check:169`, `V-04`, `## Approval and execution gate` | Short module references instead of Section 11.1 `path::Symbol` anchors, two `IPD-C802` em dashes in the validation reachability rule, omitted mention that carrier backlog `35reg-roq41` graduated to sibling plan `70gun-juh43`, and missing temporary-worktree removal in `V-04`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Normalized citations to `path::Symbol`, replaced the two em dashes with parentheses, noted sibling plan `70gun-juh43` beside `35reg-roq41`, and added `git worktree remove --force` cleanup to `V-04`. Recommendation strength: strong. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | How should `review_staleness_from_texts` behave when `reviewed_text == current_text`, `*_scope_paths` are omitted, and `reviewed_state` or `current_state` is supplied? | Evaluate `frozen_region_digest` with each side's state rather than short-circuiting on equal text. | Keep the `reviewed_text == current_text` early return and require callers to also pass `reviewed_scope_paths` and `current_scope_paths`. | `agent_workflows/plan_readiness.py::review_staleness_from_texts:1968,1979` and `E-01`'s stated contract that each side's digest is computed with that side's metadata state. | yes |
| D-2 | When zero `log_rel` commits are collected after `plan-review:`, when should `_parse_baseline_candidates_git_log` retain `legacy_candidates`? | Retain them when the `plan-review:` commit did not touch `log_rel` (letting step 3's missing-log-blob check filter out post-log commits), and drop them when `plan-review:` touched `log_rel`. | Always drop `legacy_candidates` when zero `log_rel` commits were collected, or always retain them even for post-cutover `plan-review:` commits. | `tools/migrations/m0001_metadata_v2.py::run:2559` supports `commit=False` (leaving `log_rel` untracked), while post-cutover `plan-review:` commits always touch `log_rel` via `aw meta log-review` and `aw ipd set reviewed`. | yes |
| D-3 | How should `review_staleness_index` read `rev_sp` from a legacy approval blob in `E-02` step 3? | Use `(artifact_meta.read_text(reviewed_text, record_type="ipd").fields or {}).get("scope_paths")` inside a `try...except Exception:` guard, defaulting to `None`. | Direct `.fields["scope_paths"]` indexing as originally written. | `agent_workflows/plan_readiness.py::review_staleness_index:3169` catches all exceptions and returns `{}`, so an unguarded `KeyError` would drop staleness for the entire batch; matches sibling plan `70gun-juh43` `E-01`. | yes |
