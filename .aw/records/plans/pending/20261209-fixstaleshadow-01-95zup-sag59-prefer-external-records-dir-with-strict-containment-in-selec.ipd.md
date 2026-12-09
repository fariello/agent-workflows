---
id: 95zup-sag59
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/95zup-sag59.jsonl; use `aw show 95zup-sag59`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Prefer external records_dir with strict containment in selectors._resolve_physical_path

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Fix `agent_workflows/selectors.py::_resolve_physical_path` so logical `.aw/records/...` paths resolve inside a provided `records_dir` with strict containment before falling back to `repo_root / rel`, and route `agent_workflows/selectors.py::selector_records` through `_resolve_physical_path` without an earlier `repo_root` existence check. This Implementation Plan Document (IPD) implements graduated backlog item `40yot-rac28` so direct callers of `selectors.batched_artifact_timestamps`, `selectors.filter_records`, and `selectors.selector_records` read active external records from companion repositories or `AW_HOME` (the user-home external records root) instead of stale local files under `<repo_root>/.aw/records/`, while rejecting parent-traversal and symlink escapes.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Enforce `records_dir`-first resolution and strict containment in `agent_workflows/selectors.py`

- [x] E-01 Update `agent_workflows/selectors.py::_resolve_physical_path`, `agent_workflows/selectors.py::batched_artifact_timestamps`, and `agent_workflows/selectors.py::selector_records` as specified in `## Proposed changes`, section 1. In `_resolve_physical_path(repo_root, records_dir, rel)`: (1) return `Path(rel)` unchanged when `Path(rel).is_absolute()`; (2) return `repo_root / rel` when `records_dir is None`; (3) normalize `rel` by replacing `\` with `/` and stripping leading `./` prefixes into `norm_rel`; (4) when `norm_rel == ".aw/records"` or `norm_rel.startswith(".aw/records/")`, resolve `rec_res = records_dir.resolve()` and `alt_res = (rec_res / tail).resolve()` (or `rec_res` when `tail` is empty), raising `ValueError` on `OSError` or when `not alt_res.is_relative_to(rec_res)`, returning `alt_res` when `alt_res.exists()` or when `rec_res` is outside `repo_root.resolve()`, and returning `repo_root / rel` only when `rec_res` is inside `repo_root.resolve()` and `alt_res` does not exist; and (5) for non-logical relative paths, return `repo_root / rel` if it exists, else return `(rec_res / norm_rel).resolve()` when strictly contained in `rec_res` and existing on disk, else return `repo_root / rel`. In `batched_artifact_timestamps`, catch `ValueError` from `_resolve_physical_path` and skip the escaping path cleanly. In `selector_records`, delegate non-absolute path resolution directly to `_resolve_physical_path(root_path, records_root, str(raw_p))` instead of checking `(root_path / orig_p).exists()` first, catching `ValueError` as `phys_p = None` and skipping cached-state lookups and `_read_header` disk reads when `phys_p is None`.
  - Depends on: none
  - Expected outcome: For logical `.aw/records/...` inputs when `records_dir` is provided, `_resolve_physical_path` prefers `records_dir` with strict containment over stale local `<repo_root>/.aw/records/...` files, raises `ValueError` on parent-traversal or symlink escapes without falling back to `repo_root / rel`, omits escaping paths cleanly in `batched_artifact_timestamps`, and prevents stale local shadowing or escape reads in `selector_records`. Both `python3 -m ruff check --select F agent_workflows/selectors.py` and `python3 -m mypy agent_workflows/selectors.py` exit `0`.
  - Execution state: performed

### Task group 2: Add behavioral regression tests in `tests/test_companion_doctor_and_carriers.py`

- [x] E-02 Add behavioral test method `test_selectors_resolve_physical_path_prefers_external_records_and_enforces_containment` to `TestExternalRecordsCliAttentionAndCheckEngine` in `tests/test_companion_doctor_and_carriers.py` (with zero source-inspection or code-pinning assertions). Use `_provision_backend(Path(td), backend)` across both `"companion"` and `"home"` (`AW_HOME`) external backends plus an in-repo check to verify five behaviors: (a) active external record timestamps beat a stale local file at `<target>/.aw/records/...` in both `_resolve_physical_path` (including `./` and backslash forms) and `batched_artifact_timestamps` (companion git commit timestamp with `source="git"`, and `AW_HOME` filesystem modification time with `source="stat"` even when the stale local file is force-committed to the target repository); (b) an external record removed from disk in companion git history or absent from `AW_HOME` is never shadowed by a stale local `<target>/.aw/records/...` file; (c) parent-traversal paths (`..`) and symlinks inside `records_root` pointing to an outside sentinel file raise `ValueError` in `_resolve_physical_path` and are omitted cleanly without raising in `batched_artifact_timestamps`; (d) `selector_records` reads the active external record's ID and status instead of a stale local file with different metadata, and skips disk reads for escaping traversal and symlink paths without raising; and (e) non-logical relative paths (`app.py`), `records_dir=None`, and in-repo `records_dir` resolution keep existing fallback behavior while enforcing strict containment on in-repo `.aw/records/...` escapes.
  - Depends on: E-01
  - Expected outcome: Every test in `tests/test_companion_doctor_and_carriers.py` passes via `python3 -m pytest tests/test_companion_doctor_and_carriers.py` with zero source-inspection assertions, and `python3 -m ruff check --select F tests/test_companion_doctor_and_carriers.py` exits `0`.
  - Execution state: performed

### Task group 3: Run static checks, test suites, and repository integrity gates

- [x] E-03 Run the static checks (`ruff` and `mypy`), the targeted selector, attention, and companion pytest suites, the full bare `python3 -m pytest` suite (corroborating with `aw suite` if the core-tier wall-time budget triggers under host load), and the repository integrity gates (`aw check meta`, `aw check plans`, `aw check release-gates`, and `aw sanitize --agent`) specified in `## Required tests / validation`.
  - Depends on: E-01, E-02
  - Expected outcome: `ruff`, `mypy`, targeted pytest suites, bare `python3 -m pytest` (or `aw suite` corroboration with zero test failures), `aw check meta`, `aw check plans`, `aw check release-gates`, and `aw sanitize --agent` all exit `0` with zero failures.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/attention.py::resolve_logical_record_path` already establishes the repository's containment convention for logical `.aw/records` and `.aw/records/<tail>` paths: normalize `\` to `/`, strip leading `./` prefixes, resolve `(records_root.resolve() / tail).resolve()`, and raise `ValueError` when `not candidate.is_relative_to(rec_res)`.
- `agent_workflows/selectors.py::_resolve_physical_path` has only two callers in the codebase: `agent_workflows/selectors.py::batched_artifact_timestamps` and `agent_workflows/selectors.py::selector_records`.
- `agent_workflows/selectors.py::batched_artifact_timestamps` documents that paths absent from both git history and disk must be omitted cleanly without raising (`tests/test_normalized_selectors.py::BatchedArtifactTimestampsTests` verifies this contract with missing and synthetic paths such as `lane:aw/lane/synthetic`).
- `agent_workflows/selectors.py::filter_records` calls `batched_artifact_timestamps` directly with logical `rec.path` strings whenever an `--mtime` or `--ctime` expression is present and `times` was not pre-supplied, so fixing `_resolve_physical_path` fixes timestamp filtering across `aw attention`, `aw find`, `aw archive`, and other callers automatically.
- `tests/test_companion_doctor_and_carriers.py::TestExternalRecordsCliAttentionAndCheckEngine` provides `_provision_backend(Path(td), backend)` for both `"companion"` and `"home"` external backends, `_patched_env(env)`, and `_write_plan(...)`. No `tests/test_selectors.py` file exists in this repository; `tests/test_companion_doctor_and_carriers.py` is explicitly named by backlog item `40yot-rac28`.
- Bare `python3 -m pytest` is the required full test invocation (never pass `-n0`, an extra `-q`, or `-p no:randomly`). Tests must assert observable behavior and outcomes, never source text (`inspect`, `ast`, regex, or line counts).
- Code citations use repository-relative paths and symbol names (`path::Symbol`) without standalone line numbers (`IPD-C801`).

## Findings

| Finding | Location | Evidence | Impact |
| --- | --- | --- | --- |
| `_resolve_physical_path` checks `(repo_root / rel).exists()` before checking `records_dir`. | `agent_workflows/selectors.py::_resolve_physical_path` | Reproduced directly at HEAD: when both `<repo>/.aw/records/plans/pending/20261201-s-01-aaa111-x.ipd.md` and `<ext_records>/plans/pending/20261201-s-01-aaa111-x.ipd.md` exist, `_resolve_physical_path(repo, ext, ".aw/records/plans/pending/20261201-s-01-aaa111-x.ipd.md")` returned the stale local file instead of the external active record. | Direct callers of `batched_artifact_timestamps` and `filter_records` read git or filesystem timestamps from a stale local file instead of the configured companion repository or `AW_HOME` records root. |
| `_resolve_physical_path` performs no containment check on `records_dir / tail` or symlinks inside `records_dir`. | `agent_workflows/selectors.py::_resolve_physical_path` | Reproduced directly at HEAD: `_resolve_physical_path(repo, ext, ".aw/records/../outside.txt")` resolved to `<ext_records>/../outside.txt`, and a symlink `<ext_records>/plans/pending/escape.ipd.md -> <outside.txt>` resolved to `<outside.txt>`. | Parent-traversal (`..`) or symlink inputs under `.aw/records/...` escape `records_dir` and can expose timestamps or metadata of files outside the records tree. |
| `selector_records` checks `(root_path / orig_p).exists()` before calling `_resolve_physical_path`. | `agent_workflows/selectors.py::selector_records` | Inspected `agent_workflows/selectors.py::selector_records`: for any non-absolute path, it computes `cand = root_path / orig_p` and only calls `_resolve_physical_path(root_path, records_root, str(raw_p))` when `not cand.exists()`. | Even after `_resolve_physical_path` is fixed, `selector_records` would still bypass `_resolve_physical_path` and read stale local `.aw/records/...` metadata whenever a stale local file exists. |

## Proposed changes (ordered, validatable)

### 1. Resolve logical `.aw/records/...` paths inside `records_dir` with strict containment in `agent_workflows/selectors.py` (`E-01`)

Update three functions in `agent_workflows/selectors.py`:

1. **Rewrite `agent_workflows/selectors.py::_resolve_physical_path`**:
   ```python
   def _resolve_physical_path(
       repo_root: Path, records_dir: Optional[Path], rel: str
   ) -> Path:
       p = Path(rel)
       if p.is_absolute():
           return p
       cand = repo_root / rel
       if records_dir is None:
           return cand
       norm_rel = rel.replace("\\", "/")
       while norm_rel.startswith("./"):
           norm_rel = norm_rel[2:]
       if norm_rel == ".aw/records" or norm_rel.startswith(".aw/records/"):
           tail = (
               norm_rel[len(".aw/records/") :]
               if norm_rel.startswith(".aw/records/")
               else ""
           )
           try:
               rec_res = records_dir.resolve()
               alt_res = (rec_res / tail).resolve() if tail else rec_res
           except OSError as exc:
               raise ValueError(
                   f"logical record path {rel!r} cannot be resolved within {records_dir}"
               ) from exc
           if not alt_res.is_relative_to(rec_res):
               raise ValueError(
                   f"logical record path {rel!r} escapes records root {rec_res}"
               )
           if alt_res.exists():
               return alt_res
           # External records root (companion repo or AW_HOME): keep resolution inside
           # records_dir so git-history-only or missing external records are never shadowed
           # by a stale local `<repo_root>/.aw/records/` file.
           try:
               records_in_repo = rec_res.is_relative_to(repo_root.resolve())
           except OSError:
               records_in_repo = False
           if not records_in_repo:
               return alt_res
           return cand
       if cand.exists():
           return cand
       try:
           rec_res = records_dir.resolve()
           alt2_res = (rec_res / norm_rel).resolve()
           if alt2_res.is_relative_to(rec_res) and alt2_res.exists():
               return alt2_res
       except OSError:
           pass
       return cand
   ```

   ```mermaid
   flowchart TD
       A["Receive repo_root, records_dir, rel"] --> B{"Path(rel).is_absolute()?"}
       B -->|Yes| C["Return Path(rel)"]
       B -->|No| D{"records_dir is None?"}
       D -->|Yes| E["Return cand = repo_root / rel"]
       D -->|No| F["Normalize rel to norm_rel (replace backslash, strip ./)"]
       F --> G{"norm_rel == .aw/records or starts with .aw/records/?"}
       G -->|Yes| H["Resolve rec_res and alt_res = (rec_res / tail).resolve() or rec_res"]
       H --> I{"Resolve succeeded and alt_res.is_relative_to(rec_res)?"}
       I -->|No| J["Raise ValueError (never fall back to cand)"]
       I -->|Yes| K{"alt_res.exists()?"}
       K -->|Yes| L["Return alt_res"]
       K -->|No| M{"rec_res inside repo_root.resolve()?"}
       M -->|No| L
       M -->|Yes| E
       G -->|No| N{"cand.exists()?"}
       N -->|Yes| E
       N -->|No| O{"alt2_res = (rec_res / norm_rel).resolve() in rec_res and exists?"}
       O -->|Yes| P["Return alt2_res"]
       O -->|No| E
   ```

2. **Handle `ValueError` cleanly in `agent_workflows/selectors.py::batched_artifact_timestamps`**:
   - In the `for orig_rel in unique_rels:` loop, wrap `phys = _resolve_physical_path(root_path, records_dir, orig_rel)` in `try ... except ValueError: continue`.
   - Escaping logical paths are therefore omitted from the returned timestamp dictionary without raising and without touching git history or `stat()` outside `records_dir`.

3. **Delegate non-absolute resolution directly in `agent_workflows/selectors.py::selector_records`**:
   - Change the `prepared` list type annotation to `List[Tuple[Path, Optional[Path], str, Optional[str]]]`.
   - For each `raw_p` in `paths`:
     - If `orig_p.is_absolute()`, set `phys_p = orig_p`.
     - Otherwise, call `phys_p = _resolve_physical_path(root_path, records_root, str(raw_p))` inside `try ... except ValueError:` setting `phys_p = None` on escape.
     - Pass `phys_p if phys_p is not None else orig_p` to `_infer_tree_from_path`.
   - In the second loop over `prepared`, guard both `cached_by_tree` lookup and `_read_header(phys_p)` with `phys_p is not None` so an escaping logical path never reads disk content or cached entries outside `records_root`.

### 2. Add behavioral regression tests in `tests/test_companion_doctor_and_carriers.py` (`E-02`)

Add `test_selectors_resolve_physical_path_prefers_external_records_and_enforces_containment` to `TestExternalRecordsCliAttentionAndCheckEngine` in `tests/test_companion_doctor_and_carriers.py` (importing `selectors` from `agent_workflows`, using existing `_provision_backend`, `_patched_env`, `_write_plan`, and `support.git`, with zero source-inspection assertions):

1. **Active external record beats stale local `.aw/records/...` shadow (`companion` and `home`)**:
   - Provision each backend via `_provision_backend(Path(td), backend)` for `backend in ("companion", "home")`.
   - Inside `with _patched_env(env):`, create an active plan `p_active` in `records_root` via `_write_plan(target, "pending", id6="s7eiv1", ..., status="approved")` with logical path `logical_rel = f".aw/records/plans/pending/{p_active.name}"`.
   - Create a stale local file at `target / logical_rel` containing different metadata (`id: z9zzz-zzz99`, `status: draft`).
   - Force-commit the stale local file into `target` with `git add -f` and an older commit timestamp (`2025-01-01T00:00:00Z`) plus an older filesystem `os.utime` (`1650000000` Unix epoch seconds).
   - For `"companion"`, commit `p_active` into `companion` at `2026-08-15T12:00:00Z` (distinct from both the target commit and disk modification time). For `"home"`, set `os.utime(p_active, (1760000000, 1760000000))` (Unix epoch seconds).
   - Assert `selectors._resolve_physical_path(target, records_root, logical_rel) == p_active.resolve()`, and verify the same result for `f"./{logical_rel}"` and `logical_rel.replace("/", "\\")`.
   - Assert `selectors.batched_artifact_timestamps(target, [logical_rel])` returns:
     - for `"companion"`: `source == "git"` and `created == modified == 2026-08-15T12:00:00Z` (not the stale `2025-01-01T00:00:00Z` target commit);
     - for `"home"`: `source == "stat"` and `int(modified.timestamp()) == 1760000000` (not `source == "git"` or `1650000000` from the stale local file).
2. **Removed or missing external record is never shadowed by a stale local file (`companion` and `home`)**:
   - For `"companion"`, commit a second plan `p_removed` in `companion`, delete it from the companion working tree (`p_removed.unlink()`), create a stale local copy at `target / removed_logical`, and assert `_resolve_physical_path(target, records_root, removed_logical) == p_removed.resolve()` (still inside `records_root`, not `target`).
   - For `"home"`, create a stale-only file at `target / ".aw/records/plans/pending/20261124-stale-01-z9stale-ghost.ipd.md"` with no corresponding file in `records_root`, force-commit it in `target`, and assert `selectors.batched_artifact_timestamps(target, [stale_only_logical])` omits `stale_only_logical` cleanly.
3. **Strict containment rejects parent traversal (`..`) and symlink escapes (`companion` and `home`)**:
   - Create `outside_file = Path(td) / "outside_secret.txt"` outside both `target` and `records_root` containing fake metadata (`- Id: leak01\n- Status: approved\n`).
   - Create a symlink `escape_link = records_root / "plans" / "pending" / "escape-link.ipd.md"` pointing to `outside_file`.
   - Compute `trav_rel = f".aw/records/{Path(os.path.relpath(outside_file, records_root)).as_posix()}"` so the parent-traversal path targets the real `outside_file` across both `"companion"` and nested `"home"` (`AW_HOME`) `records_root` depths, alongside `symlink_rel = ".aw/records/plans/pending/escape-link.ipd.md"`.
   - Assert `selectors._resolve_physical_path(target, records_root, trav_rel)` and `selectors._resolve_physical_path(target, records_root, symlink_rel)` both raise `ValueError`.
   - Assert `selectors.batched_artifact_timestamps(target, [trav_rel, symlink_rel, logical_rel])` omits `trav_rel` and `symlink_rel` without raising and still returns timestamps for `logical_rel`.
4. **`selector_records` prefers active external record and skips disk reads on escaping paths (`companion` and `home`)**:
   - Assert `selectors.selector_records(target, [logical_rel])` returns one `SelectorRecord` with `id == "s7eiv1"` and `native_status == "approved"` (matching the active external record, not the stale local file's `z9zzz-zzz99` / `draft`).
   - Assert `selectors.selector_records(target, [trav_rel, symlink_rel])` completes without raising and neither returned `SelectorRecord` carries `id == "leak01"` or `native_status == "approved"`.
5. **Non-logical relative paths, `records_dir=None`, and in-repo fallback**:
   - Assert `selectors._resolve_physical_path(target, records_root, "app.py") == target / "app.py"`.
   - Assert `selectors._resolve_physical_path(target, None, logical_rel) == target / logical_rel`.
   - In a standalone temporary in-repo directory where `records_dir = in_repo / ".aw" / "records"`, assert a contained logical path resolves to the in-repo file (existing or missing fallback) while `".aw/records/../../outside_secret.txt"` raises `ValueError`.

### 3. Verification pass (`E-03`)

Run `ruff`, `mypy`, the targeted pytest suites, bare `python3 -m pytest` (with `aw suite` corroboration if host-load wall-time budget triggers), `aw check meta`, `aw check plans`, `aw check release-gates`, and `aw sanitize --agent`.

## Deferred / out of scope (with reason)

- None.

## Scope check

- Over-scope: none. Both declared paths in `Scope-Paths` (`agent_workflows/selectors.py`, `tests/test_companion_doctor_and_carriers.py`) are directly required to fix logical `.aw/records/...` resolution and containment in `selectors.py` and verify the behavior across both external backends (`companion` and `AW_HOME`) and in-repo fallback. `agent_workflows/attention.py` is deliberately untouched because its `resolve_logical_record_path` calls already pass absolute physical paths that `_resolve_physical_path` fast-paths unchanged (see `OQ-03`).
- Under-scope: none. A repository-wide search confirmed `_resolve_physical_path` has only two callers (`batched_artifact_timestamps` and `selector_records`, both in `agent_workflows/selectors.py`), both are covered by `E-01`, and `filter_records` delegates directly to `batched_artifact_timestamps`.

## Required tests / validation

- Lint check on modified Python files: `python3 -m ruff check --select F agent_workflows/selectors.py tests/test_companion_doctor_and_carriers.py` (expect exit `0`, `All checks passed!`).
- Static type check on modified source module: `python3 -m mypy agent_workflows/selectors.py` (expect exit `0`).
- Targeted behavioral test suites: `python3 -m pytest tests/test_companion_doctor_and_carriers.py tests/test_normalized_selectors.py tests/test_attention.py tests/test_companion_containment_and_storage.py tests/test_selector_type_containment.py` (expect exit `0`).
- Full repository test suite (bare invocation): `python3 -m pytest` (expect exit `0`; if exit `1` occurs solely from `conftest.py`'s core-tier wall-time budget under host load, corroborate with `aw suite` exit `0` and paste both summaries).
- Metadata, plans, release-gate, and leak checks: `aw check meta` (expect exit `0`), `aw check plans` (expect exit `0`), `aw check release-gates` (expect exit `0`), and `aw sanitize --agent` (expect exit `0`, `findings: 0`).

## Spec / documentation sync

- N/A. Backlog item `40yot-rac28` aligns `agent_workflows/selectors.py::_resolve_physical_path` with the existing logical-path containment contract implemented in `agent_workflows/attention.py::resolve_logical_record_path`; no specification or user-facing documentation requires amendment.

## Open questions

### OQ-01: How should `_resolve_physical_path` report a parent-traversal or symlink escape on a logical `.aw/records/...` path?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Raise `ValueError`, matching `agent_workflows/attention.py::resolve_logical_record_path`, and catch `ValueError` in `batched_artifact_timestamps` (omitting the path cleanly per its docstring) and `selector_records` (setting `phys_p = None` and skipping disk/cache reads). Falling back to `repo_root / rel` on escape would defeat containment. Recommendation strength: very strong.

### OQ-02: Should `agent_workflows/selectors.py::selector_records` also remove its pre-call `(root_path / orig_p).exists()` check and delegate non-absolute paths directly to `_resolve_physical_path`?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Yes. `selector_records` is the only other caller of `_resolve_physical_path` in the codebase and currently duplicates the exact same stale-local-shadowing check (`cand = root_path / orig_p; cand if cand.exists() else _resolve_physical_path(...)`). Delegating directly to `_resolve_physical_path` eliminates stale-local shadowing and enforces containment in `selector_records` while preserving existing behavior for absolute and non-`.aw/records/...` paths. Recommendation strength: very strong.

### OQ-03: Should `agent_workflows/attention.py` remove its `resolve_logical_record_path` calls before `batched_artifact_timestamps` in this plan?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: No. `attention.py` passes absolute physical paths that `_resolve_physical_path` returns immediately without extra filesystem work, and keeping `attention.py` untouched avoids unrelated churn outside the defect scope of backlog item `40yot-rac28`. Recommendation strength: strong.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff agent_workflows/selectors.py` showing `_resolve_physical_path` resolving logical `.aw/records` and `.aw/records/...` paths inside `records_dir` with `is_relative_to` strict containment before falling back to `repo_root / rel` (and never falling back on escape or external records root), `batched_artifact_timestamps` catching `ValueError` to omit escaping paths cleanly, and `selector_records` delegating non-absolute paths directly to `_resolve_physical_path` with `ValueError` handling and `phys_p is not None` guards, together with passing outputs (exit `0`) of `python3 -m ruff check --select F agent_workflows/selectors.py` and `python3 -m mypy agent_workflows/selectors.py`.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/selectors.py b/agent_workflows/selectors.py
    index a3490d7be..cccd38d03 100644
    --- a/agent_workflows/selectors.py
    +++ b/agent_workflows/selectors.py
    @@ -3276,21 +3276,49 @@ def _resolve_physical_path(
         if p.is_absolute():
             return p
         cand = repo_root / rel
    -    if cand.exists() or records_dir is None:
    +    if records_dir is None:
             return cand
         norm_rel = rel.replace("\\", "/")
    -    if norm_rel.startswith(".aw/records/"):
    -        alt = records_dir / norm_rel[len(".aw/records/") :]
    -        if alt.exists():
    -            return alt
    -        # Companion records root where the file may exist in git history even if removed on disk.
    +    while norm_rel.startswith("./"):
    +        norm_rel = norm_rel[2:]
    +    if norm_rel == ".aw/records" or norm_rel.startswith(".aw/records/"):
    +        tail = (
    +            norm_rel[len(".aw/records/") :]
    +            if norm_rel.startswith(".aw/records/")
    +            else ""
    +        )
    +        try:
    +            rec_res = records_dir.resolve()
    +            alt_res = (rec_res / tail).resolve() if tail else rec_res
    +        except OSError as exc:
    +            raise ValueError(
    +                f"logical record path {rel!r} cannot be resolved within {records_dir}"
    +            ) from exc
    +        if not alt_res.is_relative_to(rec_res):
    +            raise ValueError(
    +                f"logical record path {rel!r} escapes records root {rec_res}"
    +            )
    +        if alt_res.exists():
    +            return alt_res
    +        # External records root (companion repo or AW_HOME): keep resolution inside
    +        # records_dir so git-history-only or missing external records are never shadowed
    +        # by a stale local `<repo_root>/.aw/records/` file.
             try:
    -            records_dir.resolve().relative_to(repo_root.resolve())
    -        except (OSError, ValueError):
    -            return alt
    -    alt2 = records_dir / norm_rel
    -    if alt2.exists():
    -        return alt2
    +            records_in_repo = rec_res.is_relative_to(repo_root.resolve())
    +        except OSError:
    +            records_in_repo = False
    +        if not records_in_repo:
    +            return alt_res
    +        return cand
    +    if cand.exists():
    +        return cand
    +    try:
    +        rec_res = records_dir.resolve()
    +        alt2_res = (rec_res / norm_rel).resolve()
    +        if alt2_res.is_relative_to(rec_res) and alt2_res.exists():
    +            return alt2_res
    +    except OSError:
    +        pass
         return cand


    @@ -3346,7 +3374,10 @@ def batched_artifact_timestamps(
         ungrouped: List[Tuple[str, Path]] = []

         for orig_rel in unique_rels:
    -        phys = _resolve_physical_path(root_path, records_dir, orig_rel)
    +        try:
    +            phys = _resolve_physical_path(root_path, records_dir, orig_rel)
    +        except ValueError:
    +            continue
             try:
                 phys_res = phys.resolve()
             except OSError:
    @@ -3679,23 +3710,24 @@ def selector_records(
             and (state_has_db or meta_dir_exists or bool(_meta._SCAN_ONCE_CONNS.get()))
         )

    -    prepared: List[Tuple[Path, Path, str, Optional[str]]] = []
    +    prepared: List[Tuple[Path, Optional[Path], str, Optional[str]]] = []
         trees_seen: set[str] = set()
         for raw_p in paths:
             orig_p = raw_p if isinstance(raw_p, Path) else Path(raw_p)
    +        phys_p: Optional[Path]
             if orig_p.is_absolute():
                 phys_p = orig_p
             else:
    -            cand = root_path / orig_p
    -            phys_p = (
    -                cand
    -                if cand.exists()
    -                else _resolve_physical_path(root_path, records_root, str(raw_p))
    -            )
    +            try:
    +                phys_p = _resolve_physical_path(root_path, records_root, str(raw_p))
    +            except ValueError:
    +                phys_p = None
             rel_posix = _path_to_rel_posix(
                 orig_p, root_path, repo_root_res, records_root, records_root_res
             )
    -        inferred_tree = _infer_tree_from_path(phys_p, rel_posix)
    +        inferred_tree = _infer_tree_from_path(
    +            phys_p if phys_p is not None else orig_p, rel_posix
    +        )
             prepared.append((orig_p, phys_p, rel_posix, inferred_tree))
             if inferred_tree and inferred_tree in _META_TYPE_FOR_RECORD:
                 trees_seen.add(inferred_tree)
    @@ -3713,7 +3745,7 @@ def selector_records(
         out: List[SelectorRecord] = []
         for orig_p, phys_p, rel_posix, inferred_tree in prepared:
             st: Any = None
    -        if inferred_tree and inferred_tree in cached_by_tree:
    +        if phys_p is not None and inferred_tree and inferred_tree in cached_by_tree:
                 by_path = cached_by_tree[inferred_tree]
                 st = by_path.get(phys_p)
                 if st is None:
    @@ -3721,7 +3753,7 @@ def selector_records(
                         st = by_path.get(phys_p.resolve())

             hdr: Optional[str] = None
    -        if st is None:
    +        if st is None and phys_p is not None:
                 hdr = _read_header(phys_p)
                 if hdr is not None:
                     clean_hdr = hdr.lstrip("\ufeff")
    ```
    Static checks on `agent_workflows/selectors.py`:
    - `python3 -m ruff check --select F agent_workflows/selectors.py` (exit `0`): `All checks passed!`
    - `python3 -m mypy agent_workflows/selectors.py` (exit `0`): `Success: no issues found in 1 source file`
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `git diff --stat tests/test_companion_doctor_and_carriers.py`, list the assertions in `test_selectors_resolve_physical_path_prefers_external_records_and_enforces_containment` covering scenarios (a) through (e) across both `"companion"` and `"home"` backends plus in-repo containment, and paste passing outputs (exit `0`) of `python3 -m pytest tests/test_companion_doctor_and_carriers.py` and `python3 -m ruff check --select F tests/test_companion_doctor_and_carriers.py`.
  - Observed evidence:
    ```text
     tests/test_companion_doctor_and_carriers.py | 265 ++++++++++++++++++++++++++++
     1 file changed, 265 insertions(+)
    ```
    Assertions in `TestExternalRecordsCliAttentionAndCheckEngine.test_selectors_resolve_physical_path_prefers_external_records_and_enforces_containment` (zero source-inspection assertions):
    - Scenario (a) across `"companion"` and `"home"`: `_resolve_physical_path` resolves `logical_rel`, `./{logical_rel}`, and backslash form to `p_active.resolve()` over a force-committed stale local file; `batched_artifact_timestamps` returns `source == "git"` with `2026-08-15T12:00:00Z` for `"companion"` and `source == "stat"` with `1760000000` for `"home"`.
    - Scenario (b) across `"companion"` and `"home"`: companion record removed from disk still resolves inside `records_root` and reports its companion git commit timestamp (`2026-08-16T12:00:00Z`) instead of the force-committed stale local shadow; stale-only file under `"home"` is omitted cleanly by `batched_artifact_timestamps`.
    - Scenario (c) across `"companion"` and `"home"`: parent traversal (`trav_rel`) and symlink escape (`symlink_rel`) pointing to `outside_secret.txt` both raise `ValueError` in `_resolve_physical_path`, and `batched_artifact_timestamps` omits both escaping paths without raising while keeping `logical_rel`.
    - Scenario (d) across `"companion"` and `"home"`: `selector_records(target, [logical_rel])` returns `id == "s7eiv1"` and `native_status == "approved"` from the active external record; `selector_records(target, [trav_rel, symlink_rel])` completes without raising with `id is None` and `native_status is None` (never reading `leak01` / `approved` from `outside_secret.txt`).
    - Scenario (e): `_resolve_physical_path` returns `target / "app.py"` for non-logical relative path and `target / logical_rel` when `records_dir=None`; in a standalone in-repo directory, existing and missing contained `.aw/records/...` paths resolve to the in-repo file while `".aw/records/../../outside_secret.txt"` raises `ValueError`.
    Command outputs:
    - `python3 -m ruff check --select F tests/test_companion_doctor_and_carriers.py` (exit `0`): `All checks passed!`
    - `python3 -m pytest tests/test_companion_doctor_and_carriers.py` (exit `0`): `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).` / `20 passed in 4.73s`
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste the exit code and summary output of every verification command from `## Required tests / validation`: (1) `python3 -m ruff check --select F agent_workflows/selectors.py tests/test_companion_doctor_and_carriers.py`; (2) `python3 -m mypy agent_workflows/selectors.py`; (3) the targeted pytest run across all five test files; (4) bare `python3 -m pytest` (plus `aw suite` if core-tier wall-time budget triggers under host load); and (5) `aw check meta`, `aw check plans`, `aw check release-gates`, and `aw sanitize --agent`.
  - Observed evidence:
    1. `python3 -m ruff check --select F agent_workflows/selectors.py tests/test_companion_doctor_and_carriers.py` -> exit `0`: `All checks passed!`
    2. `python3 -m mypy agent_workflows/selectors.py` -> exit `0`: `Success: no issues found in 1 source file`
    3. `python3 -m pytest tests/test_companion_doctor_and_carriers.py tests/test_normalized_selectors.py tests/test_attention.py tests/test_companion_containment_and_storage.py tests/test_selector_type_containment.py` -> exit `0`: `162 passed in 9.43s`
    4. Bare `python3 -m pytest` -> exit `1` solely due to core-tier wall-time budget under host load (`Host 1-minute load average: 6.80 on 12 CPUs`, `Core tier wall time: 87.67s exceeded budget of 30.00s`), zero test failures: `0 unlisted slow tests` / `4321 passed, 1 skipped, 11 warnings in 87.67s (0:01:27)`. Corroborated with `aw suite` -> exit `0`: `0 unlisted slow tests` / `4321 passed, 1 skipped, 11 warnings in 66.82s (0:01:06)`.
    5. Repository integrity gates:
       - `aw check meta` -> exit `0`: `0 metadata drift findings across 3909 record(s)`
       - `aw check plans` -> exit `0`: `CONFORMS  10 plans checked` (`errors 0  warnings 0  info 9`)
       - `aw check release-gates` -> exit `0`: `CONFORMS  78 release-gates checked` (`errors 0  warnings 0  info 0`)
       - `aw sanitize --agent` -> exit `0`: `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11809,"findings":0,"evidence":["leak-scan"],"next":null}`
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved`). EXECUTION CONTRACT:
1. Open questions: `OQ-01`, `OQ-02`, and `OQ-03` are resolved and non-blocking; no open questions remain.
2. Scope fence: restrict edits to the declared `scope_paths` (`agent_workflows/selectors.py`, `tests/test_companion_doctor_and_carriers.py`). Do not expand scope casually; if execution genuinely requires editing a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize.
3. Honesty rule: every `E-*` and `V-*` item must be performed and validated with pasted command output before finalization. Never claim a test or static check passed without running it on the final code and pasting its output.
4. Commit discipline: commit all changes inside an isolated worktree using `aw commit 95zup-sag59 -- <paths>`. Never use `git add -A`, bare `git add`, `git commit -a`, or raw `git commit`, and never push without an explicit human request.
5. Lifecycle transition: never perform a manual `git mv` to `.aw/records/plans/executed/`. Under runner-driven execution (`aw oc run` or `aw agy run`), the runner owns the begin receipt and finalization, so leave the plan in `.aw/records/plans/pending/` after recording all `E-*` and `V-*` evidence. Under standalone execution, run `aw ipd begin 95zup-sag59 --actor <agent/model>` before editing, then run `aw ipd lint --phase pre-transition` followed by `aw ipd finalize 95zup-sag59 --actor <agent/model> --message "<summary>" --apply` on completion.
