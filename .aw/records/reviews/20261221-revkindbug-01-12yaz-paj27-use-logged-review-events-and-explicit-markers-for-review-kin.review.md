---
subject: 12yaz-paj27
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/12yaz-paj27.jsonl; use `aw show 12yaz-paj27`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 12yaz-paj27

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `E-01` item 3 | Instructed `review_kind_for_file` to load log events via non-existent `read_log`, omitted explicit `_core.is_valid_artifact_id(subject_id6)` validation, and omitted `bullets is None` guard in `_extract_review_file_ref` | Specified `_core.is_valid_artifact_id(subject_id6)` validation, CRLF-normalized decoding via `_split_lf_lines_keepends` and `decode_line` (failing open on `(OSError, UnicodeDecodeError, ValueError)`), and a `None` guard on `bullets` | Removes non-existent symbol citation `read_log` and makes log decoding and input validation explicit (`PR-001`) |
| `E-01` item 5 | Instructed `query_review_files` to query `reviews` by binding all distinct `subject_id6` values into a single parameterized `IN (?, ..., ?)` clause | Specified `AND subject_id6 = ?` when `subject_id6` is set, `AND subject_id6 IN (SELECT subject_id6 FROM review_files WHERE INSTR(path, ?) > 0)` when only `path_contains` is set, and unfiltered `SELECT DISTINCT subject_id6, review_ref, review_kind` otherwise | Prevents exceeding SQLite's `SQLITE_MAX_VARIABLE_NUMBER` limit on full-corpus queries (`PR-003`) |
| `E-02`, `E-04` item 1, `## Proposed changes` item 2, `V-02` | Passed only `legacy_context(root)`'s `records_root` to `review_kind_for_file` in `review_findings.py`, missing companion-staged `.aw/records/meta/<id6>.jsonl` logs | Added `_meta_records_root_for_review(repo_root, subject_id6, records_root)` preferring `lane_containment.companion_staged_records_root(repo_root)` when its `meta/<id6>.jsonl` file exists, and added companion-staged `review_findings` regression coverage | Ensures companion lanes with `companion-staged-baseline.json` honor staged `op: "review"` events in `review_findings.review_attestation_missing` (`PR-002`) |
| `E-03` item 2 | Referred to "the companion context's resolved `records` root" without showing reuse of `_resolve_companion_context(repo)` or `logical_roots["records"]` | Specified binding `companion_ctx = _resolve_companion_context(repo)` once and reading `(getattr(companion_ctx, "logical_roots", None) or {}).get("records")` | Avoids duplicate context resolution and makes the `ProjectContext` lookup exact (`PR-005`) |
| `## Proposed changes (ordered, validatable)` Mermaid diagram | Node `B` checked only for logged `op: review` events and node `C` assumed every matching event had `"gate"` or `"refinement"`, omitting fallback when `review_kind` is absent or unrecognized | Updated node `B` to check for logged `op: review` events with `review_kind in {'gate', 'refinement'}` so fallback matches `E-01` item 2 | Keeps the diagram faithful to the normative text per Technical Writing Requirement 12(d) (`PR-004`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguity remains. | None | None | strong |

### Step T

1. Yes. Changes review-kind classification in `artifact_meta.review_kind_of_file`, `artifact_meta.review_rows`, `artifact_meta.query_review_files`, `review_findings.review_attestation_missing`, and `runner_shared._review_attestation_missing_in_tree`, which enforce the spec `45xew-rij49` `->reviewed` gate-review attestation contract relied on by `aw specs set`, `aw set`, `aw check`, and the runners. Does not edit a `.spec.md` file.
2. No. None of the declared `scope_paths` (`agent_workflows/artifact_meta.py`, `agent_workflows/review_findings.py`, `agent_workflows/runner_shared.py`, `tests/test_review_kind_classification.py`) guard private data, commits, worktree isolation, merges to main, or the sandbox; the `runner_shared.py` edit is limited to `_review_attestation_missing_in_tree`.
3. No. Four execution items across three task groups touching three closely related review-classification modules plus one new test file.
4. Yes. `scope_paths` is declared in `.aw/records/meta/12yaz-paj27.jsonl` (four work paths, unchanged during review).
5. Yes. A bug in review-kind classification could either block valid gate reviews on plans/specs or weaken the `AC-14a (4)` / `SR-601` refinement-only refusal gate on `->reviewed` transitions and `aw check all`.
- Selected tier: `standard` (questions 1 and 5 are yes; full `R1`, `R2`, `R3`, and `R4` checks applied).

AW-TIER: standard

### Step R1

- Checked: backlog `.aw/records/backlog/graduated/20261221-revkindbug-01-22cof-yat71-review-kind-of-file-slug-false-positive.backlog.md`, spec `.aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md` (`Section 4.1a` K1-K4, `AC-14a (4)` / `SR-601`), `agent_workflows/artifact_meta.py` (`decode_line` line 608, `_split_lf_lines_keepends` line 2686, `parse_review_mirror` line 2982, `review_files` and `reviews` schema lines 3484-3506, `_parse_bullet_metadata` line 4943, `load_legacy_review` lines 5198-5325, JSONL decoding lines 5781-5788 and 10769-10772, `query_review_files` lines 8807-8859, `review_rows` lines 9032-9070, `review_kind_of_file` lines 9073-9080, `legacy_context` lines 10070-10112), `agent_workflows/artifact_naming.py` (`parse_clustered` line 290, `parse_attributed` line 480), `agent_workflows/review_findings.py` (`review_dirs` lines 331-368, `_cached_subject_review_files` lines 1015-1122, `review_attestation_missing` lines 1331-1419, `_attestation_review_kinds` lines 1422-1459), `agent_workflows/runner_shared.py` (`_resolve_companion_context` line 10847, `_is_companion_records_context` line 10857, `_review_attestation_missing_in_tree` lines 56808-56840), `agent_workflows/lane_containment.py` (`companion_staged_records_root` lines 709-738), `agent_workflows/reviews.py` (line 174), `agent_workflows/plan_readiness.py` (`_is_gate_review_log_event` line 498), `agent_workflows/review_sequence.py` (`_log_event_verdict_summary` line 640), `tools/migrations/m0001_convert.py` (line 1222), all nine cited test files in `E-04`, the five mixed-event subjects (`12cub-gaj65`, `12vif-had28`, `25gob-ceh80`, `34qek-kuy17`, `57wuc-fon53`), and all 1,931 tracked `.review.md` files under `.aw/records/reviews/`.
- Verified every caller of `review_kind_of_file`, `review_rows`, and `query_review_files` across `agent_workflows/` and `tools/`, confirmed the 24 real `specflow` refinement files on `60tad-deg11`, confirmed zero unintended diffs against all 1,931 tracked `.review.md` files, and caught non-existent symbol `read_log` (`PR-001`) plus companion-staged metadata log omission (`PR-002`), unbounded SQLite `IN` binding (`PR-003`), flowchart edge case (`PR-004`), and `_resolve_companion_context` lookup detail (`PR-005`).

### Step R2

- Checked: E/V bijection (`E-01`..`E-04` <-> `V-01`..`V-04`), declared `scope_paths` (`agent_workflows/artifact_meta.py`, `agent_workflows/review_findings.py`, `agent_workflows/runner_shared.py`, `tests/test_review_kind_classification.py`), `item_dependencies: none`, concrete non-tautological evidence in every `V-*`, absence of hardcoded live-artifact or collected-test-count bars, reachability of all validation items, `## Approval and execution gate` execution contract (resolved open questions, scope fence with `--scope-reason`/`--scope-ack`, paste-actual-output honesty rule, path-scoped `aw commit` and never-push, conditional `AW_EXECUTION_ROLE=worker` vs standalone `aw ipd finalize`), and absence of disguised human preconditions (`IPD-Q502`).
- Lint: `aw ipd lint --phase author --agent` returned `outcome: clean`, exit 0, 0 findings; `aw ipd lint --phase review-finalize --agent` after revisions returned `outcome: clean`, exit 0, 0 findings.

### Step R3

- Checked (full form):
  - Identity and authorization: local metadata and review-file classification; no credentials, privilege bypasses, or outbound network calls.
  - Trust-boundary inputs and path safety: `PR-001` made `_core.is_valid_artifact_id(subject_id6)` validation explicit before constructing `records_root / "meta" / f"{subject_id6}.jsonl"`, preventing path traversal from malformed subject IDs; SQLite queries in `review_rows` and `query_review_files` remain strictly parameterized (`PR-003`).
  - Fail-closed attestation integrity: `PR-002` closed a companion-lane bypass where a staged neutral-slug review whose staged log recorded only `review_kind="refinement"` would have bypassed `review_findings.review_attestation_missing` when `companion-staged-baseline.json` was present.
  - Error and data minimization: unreadable or corrupt JSONL logs fail open to pure path-marker classification (`review_kind_of_file`) rather than crashing `aw check` or `aw set`; zero writes under `.aw/state/` when called inside `ephemeral_if_uninitialized()`.
- No unresolved security or privacy finding remains.

### Step R4

- Checked:
  - Correctness and data integrity: fixed non-existent `read_log` and `bullets is None` guard (`PR-001`), fixed companion-staged log precedence in `review_findings.py` (`PR-002`), fixed unbounded SQLite `IN` variable list in `query_review_files` (`PR-003`), verified zero-diff compatibility across all 1,931 tracked `.review.md` files and all five mixed `gate` + higher-`seq` `refinement` subjects (`12cub-gaj65`, `12vif-had28`, `25gob-ceh80`, `34qek-kuy17`, `57wuc-fon53`), and verified compatibility with all nine existing regression test suites.
  - Architecture and operability: reuses `_naming.parse_attributed`, `_naming.parse_clustered`, `_split_lf_lines_keepends`, `decode_line`, `parse_review_mirror`, `_parse_bullet_metadata`, `lane_containment.companion_staged_records_root`, and `_resolve_companion_context` with zero schema changes and zero new dependencies.
  - Anti-regression and domain invariants: preserves `45xew-rij49` Section 4.1a K1-K4 and `AC-14a (4)` / `SR-601` refinement-only refusal rules while unblocking descriptive slugs containing `refinement` (such as `32fir-xak20`).
  - Testing and verification: P16-compliant behavioral tests in `tests/test_review_kind_classification.py` (`pytestmark = pytest.mark.core`), targeted regression run across all nine existing test files, `mypy`, bare `python3 -m pytest`, `aw check meta`, and `aw sanitize --agent`.
  - KISS, right-sizing, and spec/doc sync: four focused single-file E-items across three task groups and four work `scope_paths`; `## Spec / documentation sync` is accurate because `45xew-rij49` already specifies logged `review_kind` events as authoritative and docstrings are updated in place.

### Step S5

- Checked: `## Open questions` (`None`), all five findings raised in Round 1 (`PR-001`..`PR-005`), and whether any decision requires human input.
- All five findings have `Overall: Low` remediation risk and were fixed in place. Zero findings remain `OPEN` or `DEFERRED`, zero open questions were resolved or added, and zero human questions are required (`questions: []` in the outcome JSON).

### Step S6

- Checked: Pass 1 added or removed zero `E-*` or `V-*` items, changed zero `scope_paths` or `item_dependencies`, and left zero unresolved ambiguities or new findings; `aw ipd lint --phase review-finalize --agent` returned `outcome: clean`, exit 0, 0 findings. No Pass 2 is required.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | Non-existent `read_log` symbol and missing ID/None guards in `E-01` (R1/R2/R3) | `.aw/records/plans/pending/20261221-revkindbug-01-12yaz-paj27-use-logged-review-events-and-explicit-markers-for-review-kin.ipd.md` `E-01` item 3; `agent_workflows/artifact_meta.py:5781-5788`, `10769-10772` (`_split_lf_lines_keepends`, `decode_line`) | `E-01` item 3 instructed `review_kind_for_file` to load events via `read_log`, which does not exist in `agent_workflows/artifact_meta.py`, omitted explicit `_core.is_valid_artifact_id(subject_id6)` validation before path joining, and omitted guarding `bullets is None` in `_extract_review_file_ref`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01` item 3 to validate `subject_id6` with `_core.is_valid_artifact_id`, decode `records_root / "meta" / f"{subject_id6}.jsonl"` via `_split_lf_lines_keepends` + `decode_line` (failing open on `(OSError, UnicodeDecodeError, ValueError)`), and guard `bullets` against `None` in `_extract_review_file_ref` (recommendation strength: `very strong`). |
| PR-002 | HIGH | IN-SCOPE | Companion-staged metadata log missed by `review_findings.py` uncached path (R3/R4) | `.aw/records/plans/pending/20261221-revkindbug-01-12yaz-paj27-use-logged-review-events-and-explicit-markers-for-review-kin.ipd.md` `E-02` items 1-2; `agent_workflows/review_findings.py:352-357`, `1066-1116`, `1436-1458`; `agent_workflows/lane_containment.py:709-738` (`companion_staged_records_root`) | In companion-records mode with an active staged baseline, `review_dirs(root)` yields `<lane>/.aw/records/reviews/` while `legacy_context(root)` points `records_root` at the companion repo's `records/`. Passing only `records_root` to `review_kind_for_file` ignores staged `op: "review"` events in `<lane>/.aw/records/meta/<id6>.jsonl`, risking both false passes on staged refinement-only neutral-slug reviews and false refusals on staged gate overrides. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02`, `E-04` item 1, `## Proposed changes` item 2, and `V-02` to add `_meta_records_root_for_review(repo_root, subject_id6, records_root)` preferring `companion_staged_records_root(repo_root)` when its `meta/<id6>.jsonl` exists, and to test companion-staged `review_findings.review_attestation_missing` directly (recommendation strength: `very strong`). |
| PR-003 | MEDIUM | IN-SCOPE | Unbounded SQLite `IN (?, ..., ?)` variable list in `query_review_files` (R4) | `.aw/records/plans/pending/20261221-revkindbug-01-12yaz-paj27-use-logged-review-events-and-explicit-markers-for-review-kin.ipd.md` `E-01` item 5; `agent_workflows/artifact_meta.py:8807-8859` (`query_review_files`) | Binding every distinct `subject_id6` from an unfiltered `review_files` scan into one `IN (?, ..., ?)` clause passes 1,900+ SQL parameters on this repository, risking `sqlite3.OperationalError: too many SQL variables` on SQLite builds with `SQLITE_MAX_VARIABLE_NUMBER = 999`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01` item 5 to use at most one `?` parameter: `AND subject_id6 = ?` when `subject_id6` is supplied, `AND subject_id6 IN (SELECT subject_id6 FROM review_files WHERE INSTR(path, ?) > 0)` when only `path_contains` is supplied, or unfiltered `SELECT DISTINCT subject_id6, review_ref, review_kind` when neither is supplied (recommendation strength: `very strong`). |
| PR-004 | LOW | IN-SCOPE | Mermaid flowchart omits fallback for logged events without recognized `review_kind` (P) | `.aw/records/plans/pending/20261221-revkindbug-01-12yaz-paj27-use-logged-review-events-and-explicit-markers-for-review-kin.ipd.md` `## Proposed changes (ordered, validatable)` flowchart vs `E-01` item 2 | Node `B` and node `C` in the Mermaid flowchart assumed every matching `op: review` event carries `"gate"` or `"refinement"`, disagreeing slightly with `_resolve_review_file_kind_from_events`'s fallback to `review_kind_of_file(path)` when neither value is present. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated node `B` in the Mermaid flowchart to test for logged `op: review` events with `review_kind in {'gate', 'refinement'}` so the diagram matches `E-01` item 2 per Technical Writing Requirement 12(d) (recommendation strength: `strong`). |
| PR-005 | LOW | IN-SCOPE | Implicit companion records-root extraction in `E-03` item 2 (R2/R4) | `.aw/records/plans/pending/20261221-revkindbug-01-12yaz-paj27-use-logged-review-events-and-explicit-markers-for-review-kin.ipd.md` `E-03` item 2; `agent_workflows/runner_shared.py:56822` (`_resolve_companion_context`) | `E-03` item 2 referenced "the companion context's resolved `records` root" without specifying that `_resolve_companion_context(repo)` should be bound once and read through `(getattr(companion_ctx, "logical_roots", None) or {}).get("records")`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Clarified `E-03` item 2 to bind `companion_ctx = _resolve_companion_context(repo)` once and extract `records` from `companion_ctx.logical_roots` (recommendation strength: `strong`). |
