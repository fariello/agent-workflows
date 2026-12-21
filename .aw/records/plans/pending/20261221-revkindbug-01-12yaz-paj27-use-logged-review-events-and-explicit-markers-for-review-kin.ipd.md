---
id: 12yaz-paj27
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/12yaz-paj27.jsonl; use `aw show 12yaz-paj27`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Use logged review events and explicit markers for review_kind classification

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Fix `agent_workflows/artifact_meta.py::review_kind_of_file` and its review-classification callers (`artifact_meta`, `review_findings`, and `runner_shared`) so review kind reads logged `op: "review"` events from artifact metadata when present and falls back only to explicit refinement markers rather than matching the substring `"refinement"` anywhere in a file path or descriptive slug. This unblocks gate-review attestation for plans and specifications whose descriptive slug contains the word `refinement` (such as `32fir-xak20` in Set `awsynth`) while preserving refinement-only refusal rules under specification `45xew-rij49` (`AC-14a (4)` / `SR-601`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Metadata-first review kind resolution and explicit fallback markers in `artifact_meta.py`

- [x] E-01 Update `agent_workflows/artifact_meta.py` so `review_rows` and `query_review_files` resolve `review_kind` from logged `op: "review"` events first, expose a shared metadata-first file classifier, and restrict `review_kind_of_file` to explicit refinement markers.
  1. Tighten `agent_workflows/artifact_meta.py::review_kind_of_file(path: Union[str, Path]) -> str` (keeping its signature pure with zero disk I/O) to return `"refinement"` only when `path` carries one of three explicit refinement markers, and `"gate"` otherwise:
     - **Dedicated refinement subdirectory inside `reviews/`**: normalize separators to `/`, split parent directory parts, find the last part equal to `"reviews"` (case-insensitive), and match if any directory part strictly after that `"reviews"` part equals `"refinement"` or `"spec-refinement"` (case-insensitive). Do not inspect ancestor directory parts before `"reviews"`, so paths such as `/tmp/refinement/.../.aw/records/reviews/<gate>.review.md` classify as `"gate"`.
     - **Dedicated refinement filename facet**: split the lowercased filename on `.`; if there are at least three segments and any segment strictly between the first segment and the final `"md"` segment equals `"refinement"` or `"spec-refinement"` (for example `...my-plan.refinement.review.md` or `...my-plan.spec-refinement.review.md`), return `"refinement"`.
     - **Explicit refinement slug marker**: lowercase `name` to `name_lc`, extract the filename slug using `artifact_naming.parse_attributed(name_lc)` first, then `artifact_naming.parse_clustered(name_lc)`, and otherwise the stem before the first `.` for non-clustered filenames; match only when the slug equals `"refinement"` or `"spec-refinement"`, starts with `"spec-refinement-"`, or ends with `"-spec-refinement"`. Do not match arbitrary descriptive slugs that contain `"refinement"` as an ordinary word (such as `add-aw-synth-refinement-loops-unit-splitting-and-assembly-an`, `refinement-loops`, or `prompt-refinement`).
  2. Add a small internal helper `_resolve_review_file_kind_from_events(logged_kinds: Optional[Iterable[str]], path: Union[str, Path]) -> str`: when `logged_kinds` contains `"gate"`, return `"gate"`; else when `logged_kinds` contains `"refinement"`, return `"refinement"`; else return `review_kind_of_file(path)`. Aggregating over all matching logged events ensures a file with both a `gate` round and a backfilled `refinement` round at a higher `seq` (as observed on `12cub-gaj65`, `12vif-had28`, `25gob-ceh80`, `34qek-kuy17`, and `57wuc-fon53`) still resolves as `"gate"`.
  3. Extract the existing binding-ref calculation in `agent_workflows/artifact_meta.py::load_legacy_review` (specification `45xew-rij49` Section 4.1a K4) into `_extract_review_file_ref(filename: str, subject_id: str, *, mirror: Optional[Dict[str, Any]] = None, bullets: Optional[Dict[str, str]] = None) -> Optional[str]` (guarding `bullets` against `None`), reuse it in `load_legacy_review`, and add `review_kind_for_file(path: Union[str, Path], *, subject_id6: Optional[str] = None, records_root: Optional[Path] = None, review_ref: Optional[str] = None, review_text: Optional[str] = None) -> str`. When `records_root` is supplied, `subject_id6` passes `_core.is_valid_artifact_id(subject_id6)`, and `log_path = records_root / "meta" / f"{subject_id6}.jsonl"` is a file, `review_kind_for_file` derives `effective_ref`: use `review_ref` when provided, otherwise call `_extract_review_file_ref` after reading `review_text` (or `Path(path).read_text(encoding="utf-8")` when readable), trying `parse_review_mirror(text)` first and otherwise `_parse_bullet_metadata(text)`. Decode `log_path` using `_split_lf_lines_keepends(log_path.read_bytes().decode("utf-8").replace("\r\n", "\n"))` and `decode_line(line)` for each non-blank line (failing open to `review_kind_of_file(path)` on `(OSError, UnicodeDecodeError, ValueError)`), collect `ev.get("review_kind")` for `op == "review"` events whose `ev.get("review_ref") == effective_ref` (exact match including `None == None`), and return `_resolve_review_file_kind_from_events(logged_kinds, path)`.
  4. Update `agent_workflows/artifact_meta.py::review_rows` to select `path, review_ref, parse_ok, round_count` from `review_files` and query logged review kinds from `reviews` (`SELECT review_ref, review_kind FROM reviews WHERE subject_id6 = ? AND source_path = '' AND review_kind IS NOT NULL`) inside the existing SQLite connection. Resolve each row's `review_kind` via `_resolve_review_file_kind_from_events` using the logged kinds bound to that file's `review_ref` (matching `None` to `NULL`), preserving the existing return dict keys (`path`, `parse_ok`, `round_count`, `review_kind`). Keep `source_path = ''` so legacy file-synthesized rows (`source_path != ''`) never bleed across sibling legacy files that share `review_ref IS NULL`.
  5. Update `agent_workflows/artifact_meta.py::query_review_files` in the same way inside its existing read-only SQLite connection (zero schema changes and zero writes under `.aw/state/` when called inside `ephemeral_if_uninitialized()`). Avoid unbounded `IN (?, ..., ?)` parameter lists (which risk hitting SQLite's `SQLITE_MAX_VARIABLE_NUMBER` limit on large corpora): query `SELECT DISTINCT subject_id6, review_ref, review_kind FROM reviews WHERE source_path = '' AND review_kind IS NOT NULL` with `AND subject_id6 = ?` when `subject_id6` is provided, with `AND subject_id6 IN (SELECT subject_id6 FROM review_files WHERE INSTR(path, ?) > 0)` when only `path_contains` is provided, or with no extra filter when neither is provided. Resolve each row's `review_kind` via `_resolve_review_file_kind_from_events`.
  6. Update the docstrings of `review_kind_of_file`, `review_rows`, and `query_review_files` to state the metadata-first rule and explicit fallback markers accurately.
  - Depends on: none
  - Expected outcome: `artifact_meta.review_rows` and `artifact_meta.query_review_files` classify review files from logged `op: "review"` metadata events when bound by `(subject_id6, review_ref)`, fall back to `review_kind_of_file` when no matching logged event exists, and `review_kind_of_file` classifies `32fir-xak20`'s slug as `"gate"` while preserving `"refinement"` for explicit markers (`spec-refinement`, exact `refinement` slug, dedicated refinement facets, and `reviews/refinement/` or `reviews/spec-refinement/` subdirectories).
  - Execution state: performed

### Task group 2: Align uncached review-file callers in `review_findings.py` and `runner_shared.py`

- [x] E-02 Update `agent_workflows/review_findings.py::_cached_subject_review_files` and `agent_workflows/review_findings.py::_attestation_review_kinds` so uncached fallback files outside `records_root` use `artifact_meta.review_kind_for_file` with full paths and staged-log awareness instead of filename-only substring matching.
  1. Add a small internal helper `_meta_records_root_for_review(repo_root: Path, subject_id6: str, records_root: Optional[Path]) -> Optional[Path]` in `agent_workflows/review_findings.py`: when `lane_containment.companion_staged_records_root(repo_root)` returns a `staged_root` whose `staged_root / "meta" / f"{subject_id6}.jsonl"` is a file, return `staged_root`; otherwise return `records_root`.
  2. In `agent_workflows/review_findings.py::_cached_subject_review_files`, keep cached rows under `records_root` consuming `row["review_kind"]` from `artifact_meta.review_rows` (which now reads logged review events first). In the fallback loop scanning `review_dirs(root)` outside `records_root` (such as companion-staged `.aw/records/reviews/` or legacy `.agents/reviews/`), compute `meta_root = _meta_records_root_for_review(root, wanted, records_root)` and replace `_am.review_kind_of_file(p.name)` with `_am.review_kind_for_file(p, subject_id6=wanted, records_root=meta_root)` so logged review events in either a companion-staged log or `records_root` are consulted when present and dedicated `reviews/refinement/` subdirectories are preserved while ancestor directories above `reviews/` are ignored.
  3. In `agent_workflows/review_findings.py::_attestation_review_kinds`, compute `meta_root = _meta_records_root_for_review(Path(repo_root), subject_id6, records_root)` and update the uncached fallback branch to call `_am.review_kind_for_file(p, subject_id6=subject_id6, records_root=meta_root)` instead of `_am.review_kind_of_file(rel or Path(p).name)`. Update the function docstring to document metadata-first resolution.
  - Depends on: E-01
  - Expected outcome: `review_findings.review_attestation_missing` and `review_findings._attestation_review_kinds` accept gate reviews whose descriptive slug contains `refinement`, honor logged `review_kind` events from both `records_root` and companion-staged `.aw/records/meta/` logs even when a filename lacks or carries a refinement marker, and continue to refuse refinement-only specs and plans across cached, companion-staged, and legacy uncached review trees.
  - Execution state: performed

- [x] E-03 Update `agent_workflows/runner_shared.py::_review_attestation_missing_in_tree` so companion-records fallback scanning classifies staged review files through `artifact_meta.review_kind_for_file`.
  1. In `agent_workflows/runner_shared.py::_review_attestation_missing_in_tree`, inside the companion-records fallback branch (`source/.aw/records/reviews/`), scan `lane_reviews.rglob("*.review.md")` (skipping `README.md`) so both flat and nested `reviews/refinement/` staged files are inspected consistently with `review_findings`.
  2. Bind `companion_ctx = _resolve_companion_context(repo)` once for the `_is_companion_records_context(companion_ctx)` check, and determine `meta_records_root` as `source / ".aw" / "records"` when `(source / ".aw" / "records" / "meta" / f"{id6}.jsonl").is_file()`, otherwise `Path(companion_records)` when `(getattr(companion_ctx, "logical_roots", None) or {}).get("records")` is an existing directory, otherwise `source / ".aw" / "records"`.
  3. Replace `_meta.review_kind_of_file(rev_p.name)` with `_meta.review_kind_for_file(rev_p, subject_id6=id6, records_root=meta_records_root)`.
  - Depends on: E-01, E-02
  - Expected outcome: Companion-records fallback attestation recognizes staged gate reviews whose slug contains `refinement` (including `32fir-xak20`'s exact filename), honors logged `review_kind` events from staged or companion metadata logs when present, rejects staged refinement-only reviews (by logged event, explicit slug marker, facet, or `reviews/refinement/` subdirectory), and ignores ancestor directories containing `refinement`.
  - Execution state: performed

### Task group 3: Behavioral regression tests, verification, and commit

- [x] E-04 Add `tests/test_review_kind_classification.py` (marked `pytestmark = pytest.mark.core`), run targeted and full verification suites, and commit path-scoped.
  1. Create `tests/test_review_kind_classification.py` with behavioral tests (zero source-inspection assertions, per `GUIDING_PRINCIPLES.md` P16) covering:
     - `review_kind_of_file` false-positive elimination: `20261219-awsynth-08-32fir-xak20-add-aw-synth-refinement-loops-unit-splitting-and-assembly-an.review.md` (bare filename, `reviews/...`, `.aw/records/reviews/...`, and under `/tmp/refinement/repo/.aw/records/reviews/...`), plus other descriptive slugs containing `refinement` (`refinement-loops`, `prompt-refinement`, `fix-spec-refinement-parser`) all return `"gate"`.
     - `review_kind_of_file` explicit refinement markers: `spec-refinement` exact slug (attributed and clustered, including the real `specflow` shape `20261024-specflow-04-94mud-rif85-spec-refinement.agy.gemini38flashhigh.review.md`), `spec-refinement-<suffix>` and `<prefix>-spec-refinement` slugs, exact `refinement` slug, dedicated facets (`.refinement.review.md`, `.spec-refinement.review.md`), and dedicated subdirectories under `reviews/` (`reviews/refinement/<file>.review.md`, `.aw/records/reviews/spec-refinement/<file>.review.md`) all return `"refinement"`.
     - Metadata-first precedence in `artifact_meta.review_rows`, `artifact_meta.query_review_files`, `review_findings.review_attestation_missing`, and `aw specs set reviewed` / `aw set reviewed`:
       - a plan or spec whose slug contains `refinement` (reproducing `32fir-xak20`) with a logged `review_kind="gate"` event passes `review_rows`, `query_review_files`, `review_attestation_missing`, and `runner_shared._review_attestation_missing_in_tree` (returning `None`, no `ipd-review-missing-attestation`);
       - a review file whose slug is `spec-refinement` but whose bound logged `op: "review"` event has `review_kind="gate"` resolves as `"gate"` (metadata overrides filename fallback);
       - a review file with a neutral slug (no refinement marker) whose bound logged `op: "review"` event has only `review_kind="refinement"` resolves as `"refinement"` and is refused by `review_attestation_missing` and `aw specs set reviewed`;
       - a review file whose bound logged `op: "review"` events contain both a `gate` round and a backfilled `refinement` round at a higher `seq` resolves as `"gate"`;
       - a subject with two review files distinguished by `review_ref` (one `refinement` with `ref: rf0001` and one `gate` with `review_ref=None`) resolves each file to its own bound `review_kind`, and `query_review_files` under `ephemeral_if_uninitialized()` creates no `.aw/state/` directory;
       - companion-records attestation in `review_findings.review_attestation_missing` (with `companion-staged-baseline.json`) and `runner_shared._review_attestation_missing_in_tree` (both with and without `companion-staged-baseline.json`) passes a staged gate review with `32fir-xak20`'s slug, honors a staged metadata log with `review_kind="refinement"` on a neutral-slug file (refusing it), honors a staged metadata log with `review_kind="gate"` on a `spec-refinement` file (passing it), and refuses a staged file under `reviews/refinement/` when no metadata log exists.
  2. Run targeted pytest (`python3 -m pytest tests/test_review_kind_classification.py tests/test_spec_review_gate_kind.py tests/test_companion_review_attestation_kind.py tests/test_readers_review_modules.py tests/test_artifact_meta_legacy.py tests/test_cutover_log_reviews_prompts_and_checks.py tests/test_spec_review_attestation.py tests/test_first_review_reconcile_gate.py tests/test_query_commands_perf.py tests/test_m0001_review_conversion.py`), `python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/review_findings.py agent_workflows/runner_shared.py`, bare `python3 -m pytest`, `aw check meta` (confirming zero findings on `12yaz-paj27` or any record touched by this plan), and `aw sanitize --agent`.
  3. Verify `git diff --cached --name-only` contains only this plan's scope paths (and this plan when updated) and commit through `aw commit 12yaz-paj27 -- <paths>`.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: Every new and existing behavioral test, mypy check, bare `python3 -m pytest`, `aw check meta`, and `aw sanitize --agent` pass cleanly, and one path-scoped commit lands.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/artifact_meta.py::review_kind_of_file` currently evaluates `"spec-refinement" in Path(p).name or "refinement" in p`, which matches any path or descriptive slug containing the substring `"refinement"`.
- Logged `op: "review"` events from `.aw/records/meta/<subject_id6>.jsonl` are projected into SQLite table `reviews` with `source_path = ''` and `review_ref` matching the review file's binding ref (`NULL` for the default file or the explicit/own-id6 ref per specification `45xew-rij49` Section 4.1a K4). Legacy file-synthesized rows carry `source_path != ''`.
- Five real subjects in this repository (`12cub-gaj65`, `12vif-had28`, `25gob-ceh80`, `34qek-kuy17`, and `57wuc-fon53`) carry a backfilled Round 1 `refinement` event at a higher `seq` than their Round 2 and Round 3 `gate` events on the same `(subject_id6, review_ref=None)` binding, so taking only the highest `seq` would misclassify their gate reviews as `refinement`.
- All 24 real refinement review files under `.aw/records/reviews/` belong to spec `60tad-deg11` (Set `specflow`) with attributed slug `spec-refinement` (`20261024-specflow-NN-<ref-id6>-spec-refinement.<ace>.<model>.review.md`).
- Existing behavioral tests cover these explicit refinement filenames without metadata logs or with mismatched `review_ref` after rename: `slug="spec-refinement"` (`tests/test_spec_review_gate_kind.py`, `tests/test_artifact_meta_legacy.py`, `tests/test_companion_review_attestation_kind.py`, `tests/test_m0001_review_conversion.py`), `slug="spec-refinement-sp3002"` and `slug="spec-refinement-sp4002"` (`tests/test_readers_review_modules.py`), and exact `slug="refinement"` (`tests/test_companion_review_attestation_kind.py::test_spec_staged_refinement_review_without_baseline_fails_attestation`).
- `agent_workflows/artifact_meta.py` already imports `artifact_naming as _naming` and uses `_naming.parse_attributed` and `_naming.parse_clustered` inside `load_legacy_review`.
- `tools/migrations/m0001_convert.py` delegates to `agent_workflows/artifact_meta.py::review_kind_of_file` when migrating pre-log legacy review files, so tightening `review_kind_of_file` automatically fixes migration classification without needing edits to `m0001_convert.py`.
- `agent_workflows/plan_readiness.py::_is_gate_review_log_event` and `agent_workflows/review_sequence.py::_log_event_verdict_summary` already read `ev.get("review_kind")` directly from logged metadata events.

## Findings

| Id | Evidence | Finding |
| --- | --- | --- |
| F-01 | `agent_workflows/artifact_meta.py::review_kind_of_file` | Checking `"refinement" in p` misclassifies any plan or specification whose descriptive slug contains the English word `refinement` (such as `32fir-xak20`'s `20261219-awsynth-08-32fir-xak20-add-aw-synth-refinement-loops-unit-splitting-and-assembly-an.review.md`) and any file under an ancestor directory containing `refinement` as `"refinement"`, triggering false `ipd-review-missing-attestation` refusals. |
| F-02 | `agent_workflows/artifact_meta.py::review_rows` and `agent_workflows/artifact_meta.py::query_review_files` | Both functions query `review_files` and compute `review_kind` exclusively by calling `review_kind_of_file(r[0])`, ignoring authoritative logged `op: "review"` events already stored in the `reviews` table (`source_path = ''`, keyed by `(subject_id6, review_ref)`). |
| F-03 | `agent_workflows/review_findings.py::_cached_subject_review_files`, `agent_workflows/review_findings.py::_attestation_review_kinds`, and `agent_workflows/runner_shared.py::_review_attestation_missing_in_tree` | Uncached fallback paths pass only `p.name` (or `rel or Path(p).name`) directly to `review_kind_of_file`, bypassing logged metadata events when a metadata log exists and discarding any dedicated `reviews/refinement/` subdirectory segment. |

## Proposed changes (ordered, validatable)

1. `E-01`: Tighten `agent_workflows/artifact_meta.py::review_kind_of_file` to explicit refinement markers, add shared metadata-first helpers (`_resolve_review_file_kind_from_events`, `_extract_review_file_ref`, `review_kind_for_file`), and update `review_rows` and `query_review_files` to consult logged `op: "review"` rows (`source_path = ''`, matched by `(subject_id6, review_ref)`) before falling back to `review_kind_of_file`.
2. `E-02`: Update `agent_workflows/review_findings.py::_cached_subject_review_files` and `_attestation_review_kinds` to call `artifact_meta.review_kind_for_file` with full paths and companion-staged log awareness on uncached fallback files.
3. `E-03`: Update `agent_workflows/runner_shared.py::_review_attestation_missing_in_tree` to scan `lane_reviews.rglob("*.review.md")` (excluding `README.md`) and classify each candidate via `artifact_meta.review_kind_for_file` against the staged or companion metadata log before falling back to explicit path markers.
4. `E-04`: Add behavioral regression tests in `tests/test_review_kind_classification.py`, run targeted and full test suites, `mypy`, `aw check meta`, and `aw sanitize --agent`, and commit via `aw commit 12yaz-paj27 -- <paths>`.

```mermaid
flowchart TD
    A["Review file (path, subject_id6, review_ref)"] --> B{"Any logged op: review event with review_kind in {'gate', 'refinement'} for (subject_id6, review_ref) (source_path = '' in SQLite)?"}
    B -->|Yes| C{"Any matching event has review_kind == 'gate'?"}
    C -->|Yes| G["Return 'gate'"]
    C -->|No, all 'refinement'| R["Return 'refinement'"]
    B -->|No| D["Fallback: review_kind_of_file(path)"]
    D --> E{"Dir segment strictly after last 'reviews' in {'refinement', 'spec-refinement'}?"}
    E -->|Yes| R
    E -->|No| F{"Filename dot facet before .md in {'refinement', 'spec-refinement'}?"}
    F -->|Yes| R
    F -->|No| H{"Parsed slug is 'refinement', 'spec-refinement', 'spec-refinement-*', or '*-spec-refinement'?"}
    H -->|Yes| R
    H -->|No| G
```

## Deferred / out of scope (with reason)

- None.

## Scope check

- Over-scope: none. Every declared path is one of the three production modules implementing or invoking review-kind classification (`artifact_meta.py`, `review_findings.py`, `runner_shared.py`) or the new behavioral regression test module (`tests/test_review_kind_classification.py`).
- Under-scope: none. `tools/migrations/m0001_convert.py` already calls `artifact_meta.review_kind_of_file` directly and needs no separate edit; `plan_readiness.py` and `review_sequence.py` already read `review_kind` from logged events; `specs.py`, `status_set.py`, and `check_engine.py` already delegate to `review_findings.review_attestation_missing`.

## Required tests / validation

- Targeted behavioral regression suite: `python3 -m pytest tests/test_review_kind_classification.py tests/test_spec_review_gate_kind.py tests/test_companion_review_attestation_kind.py tests/test_readers_review_modules.py tests/test_artifact_meta_legacy.py tests/test_cutover_log_reviews_prompts_and_checks.py tests/test_spec_review_attestation.py tests/test_first_review_reconcile_gate.py tests/test_query_commands_perf.py tests/test_m0001_review_conversion.py` (`V-01` through `V-04`).
- Static type checking: `python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/review_findings.py agent_workflows/runner_shared.py` (`V-04`).
- Full core suite and repository checks: bare `python3 -m pytest`, `aw check meta`, and `aw sanitize --agent` (`V-04`).

## Spec / documentation sync

- N/A: this plan restores conformance with existing implemented specification `45xew-rij49` (`Section 4.1a` K1-K4 and `AC-14a (4)` / `SR-601`, which already establish logged `review_kind` events as authoritative) without altering the specification or public CLI contracts. Docstrings of `review_kind_of_file`, `review_rows`, `query_review_files`, and `_attestation_review_kinds` are updated in place under `E-01` and `E-02`.

## Open questions

None.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste pytest output from `tests/test_review_kind_classification.py`, `tests/test_artifact_meta_legacy.py`, `tests/test_cutover_log_reviews_prompts_and_checks.py`, `tests/test_query_commands_perf.py`, and `tests/test_m0001_review_conversion.py` confirming that (a) `review_kind_of_file` returns `"gate"` for `32fir-xak20`'s filename, other descriptive slugs containing `refinement`, and ancestor directories containing `refinement`, while returning `"refinement"` for `spec-refinement`, `spec-refinement-*`, `*-spec-refinement`, exact slug `refinement`, `.refinement.`/`.spec-refinement.` facets, and `reviews/refinement/`/`reviews/spec-refinement/` subdirectories; (b) `review_rows` and `query_review_files` resolve `review_kind` from logged `op: "review"` rows (`source_path = ''`, matched by `(subject_id6, review_ref)`) first, classify mixed `gate` + higher-`seq` `refinement` bindings as `"gate"`, and leave `.aw/state/` uncreated under `ephemeral_if_uninitialized()`; and (c) `review_kind_for_file` reads logged review events from `records_root/meta/<subject_id6>.jsonl` when present and falls back cleanly when absent or unreadable.
  - Observed evidence: `python3 -m pytest tests/test_review_kind_classification.py tests/test_artifact_meta_legacy.py tests/test_cutover_log_reviews_prompts_and_checks.py tests/test_query_commands_perf.py tests/test_m0001_review_conversion.py` -> `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt). 167 passed in 4.06s` (exit 0). Live-repo spot checks also confirmed all 5 mixed-round subjects (`12cub-gaj65`, `12vif-had28`, `25gob-ceh80`, `34qek-kuy17`, `57wuc-fon53`) resolve as `'gate'` and all 24 `specflow` refinement files on `60tad-deg11` resolve as `'refinement'`.
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste pytest output from `tests/test_review_kind_classification.py`, `tests/test_spec_review_gate_kind.py`, `tests/test_readers_review_modules.py`, and `tests/test_spec_review_attestation.py` confirming that `review_findings.review_attestation_missing`, `review_findings._attestation_review_kinds`, `aw specs set reviewed`, and `aw set reviewed` accept a gate review whose descriptive slug contains `refinement` (including `32fir-xak20`), honor logged `review_kind` events from both `records_root` and companion-staged `.aw/records/meta/` logs even when the filename carries or omits a refinement marker, and refuse refinement-only specs and plans across cached `records_root`, companion-staged, and uncached `.agents/reviews/` fallback trees (including `reviews/refinement/` subdirectories).
  - Observed evidence: `python3 -m pytest tests/test_review_kind_classification.py tests/test_spec_review_gate_kind.py tests/test_readers_review_modules.py tests/test_spec_review_attestation.py` -> `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt). 107 passed in 3.99s` (exit 0).
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste pytest output from `tests/test_review_kind_classification.py`, `tests/test_companion_review_attestation_kind.py`, and `tests/test_first_review_reconcile_gate.py` confirming that `runner_shared._review_attestation_missing_in_tree` and `runner_shared.reconcile_disposition` (a) pass a companion-staged gate review carrying `32fir-xak20`'s slug (with and without `companion-staged-baseline.json`), (b) refuse a staged neutral-slug review whose staged or companion metadata log records only `review_kind="refinement"`, (c) pass a staged `spec-refinement`-slug review whose staged metadata log records `review_kind="gate"`, (d) refuse a staged review under `reviews/refinement/` with no metadata log, and (e) ignore ancestor directories containing `refinement`.
  - Observed evidence: `python3 -m pytest tests/test_review_kind_classification.py tests/test_companion_review_attestation_kind.py tests/test_first_review_reconcile_gate.py` -> `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt). 60 passed in 3.54s` (exit 0).
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste final summary lines of the targeted pytest run (`tests/test_review_kind_classification.py` plus the nine existing review-kind regression test files), `python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/review_findings.py agent_workflows/runner_shared.py`, bare `python3 -m pytest`, `aw check meta` (confirming zero findings on `12yaz-paj27` or any record touched by this plan), `aw sanitize --agent`, and `git diff --cached --name-only` recorded before `aw commit 12yaz-paj27`.
  - Observed evidence:
    - Targeted 10-file pytest: `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt). 244 passed in 8.05s` (exit 0).
    - `python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/review_findings.py agent_workflows/runner_shared.py`: `Success: no issues found in 3 source files` (exit 0).
    - Bare `python3 -m pytest`: `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt). 3740 passed, 1 skipped, 7 warnings in 22.80s` (exit 0).
    - `aw check meta`: `2 metadata drift finding(s) across 4136 record(s)` — both pre-existing on unrelated record `62qez-yen27` (`meta.review-rounds-drift`), zero findings on `12yaz-paj27` or any record touched by this plan.
    - `aw sanitize --agent`: `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12463,"findings":0,"evidence":["leak-scan"],"next":null}` (exit 0).
    - `git diff --cached --name-only` before `aw commit 12yaz-paj27`: empty index (0 pre-staged paths); committed exact 5 in-scope paths via `aw commit 12yaz-paj27 -- agent_workflows/artifact_meta.py agent_workflows/review_findings.py agent_workflows/runner_shared.py tests/test_review_kind_classification.py .aw/records/plans/pending/20261221-revkindbug-01-12yaz-paj27-use-logged-review-events-and-explicit-markers-for-review-kin.ipd.md`.
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) or an authorized automated clear (`Status: auto-approved`). Scope fence (declared `scope_paths`, inspect with `aw show 12yaz-paj27`): `agent_workflows/artifact_meta.py`, `agent_workflows/review_findings.py`, `agent_workflows/runner_shared.py`, `tests/test_review_kind_classification.py`, plus this plan; justify any out-of-scope edit with `--scope-reason` and any declared-but-unmodified path with `--scope-ack` on `aw ipd finalize`. This plan has no prerequisite plans (`item_dependencies: none`) and no open questions. Paste actual command output for every `V-*` item; never claim that an unrun check passed. Commit only this plan's changed files through `aw commit 12yaz-paj27 -- <paths>`; never push without an explicit human instruction. Lifecycle transition: when running as an isolated runner worker (`AW_EXECUTION_ROLE=worker`), fill the `E-*` and `V-*` items, commit, and leave finalization to the runner. When running standalone, after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`, run `aw ipd finalize 12yaz-paj27 --actor <agent/model> --message "<summary>" --apply`; never hand-run `git mv` to `executed/`.
