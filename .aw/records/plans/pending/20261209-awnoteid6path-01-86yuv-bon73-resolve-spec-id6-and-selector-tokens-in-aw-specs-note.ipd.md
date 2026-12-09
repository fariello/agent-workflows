---
id: 86yuv-bon73
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/86yuv-bon73.jsonl; use `aw show 86yuv-bon73`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Resolve spec id6 and selector tokens in aw specs note

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Fix `agent_workflows/specs.py::run_note` so `aw specs note` and its singular alias `aw spec note` resolve spec identifiers (`id10` and legacy `id6`) and other selector tokens through `agent_workflows/selectors.py::resolve`, instead of opening `Path(args.path)` directly and failing with `FileNotFoundError` (exit `2`). This Implementation Plan Document (IPD) implements graduated backlog item `98kuc-mah15` by routing `specs.run_note` through `selectors.resolve` with `--dir` support matching `agent_workflows/backlog.py::run_note` and `agent_workflows/specs.py::run_set`, updating Command-Line Interface (CLI) parser help and documentation examples, and adding behavioral regression tests in `tests/test_specs_verbs.py`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Route specs.run_note through selectors.resolve

- [x] E-01 In `agent_workflows/specs.py::run_note`, extract the selector from `args.path` (falling back to `args.selector` when `args.path` is `None` or whitespace-only), trim only ASCII spaces and horizontal tabs (`strip(" \t")`) to preserve the `artifact_core.normalize_artifact_id_lookup` and `selectors.resolve` contract, refuse empty/whitespace-only or newline/carriage-return-bearing selectors at exit `2`, validate `--message` (checking `_refuse_unsafe_descriptive` on the raw unstripped message before refusing empty or whitespace-only values), derive `repo_root` with `project_context.resolve_verb_repo_root(getattr(args, "dir", None))`, and resolve the target through `selectors.resolve(repo_root, "specs", target)`. Refuse rejected selector kinds, unmatched selectors (`no such spec`), and multi-match ambiguous selectors (listing candidate paths) on stderr with exit `2` without mutating any file or metadata log. Keep the existing `OSError` read guard, `_meta.legacy_context(_repo_root_of(path))` metadata context, `same_status_message_is_duplicate` deduplication, `_meta.append` error handling, and stdout confirmation; wrap `_meta.file_id6(path, id6)` in `try/except ValueError` so ID-less or unmigrated direct paths exit `2` cleanly instead of raising a traceback; and document the selector contract in the `run_note` docstring.
  - Depends on: none
  - Expected outcome: `specs.run_note` resolves canonical `id10` tokens (`12com-duv52`), case-insensitive and compact hyphen-less `id10` tokens (`12COM-DUV52`, `12COMDUV52`), legacy 6-character `id6` tokens (`sp3001`), setids, filenames, bare stems, filename substrings, and direct absolute, repo-relative, or records-relative paths through `selectors.resolve(repo_root, "specs", target)`. Empty or newline-bearing selectors, empty or unsafe `--message` values, rejected selector kinds, unknown selectors, ambiguous selectors, and ID-less direct paths all exit `2` with clear stderr diagnostics and leave all files and metadata logs unchanged. Direct absolute paths in temporary directories without `--dir` continue to resolve and write to their owning repository metadata log. Both `python3 -m ruff check --select F agent_workflows/specs.py` and `python3 -m mypy agent_workflows/specs.py` exit `0`.
  - Execution state: performed

### Task group 2: Align CLI parser flags, help text, and documentation examples

- [x] E-02 In `agent_workflows/cli.py::_build_parser_impl`, update `p_specs_note` to accept `--dir` (`default=None`, `help="Repo root (default: current directory)."`), change the positional `path` argument help from `"Spec file to annotate."` to `"Spec selector: an id6, a filename, a stem, or a path."`, and update the `p_specs` epilog example from `aw specs note <id6> "Reviewed with team"` to `aw specs note <id6> --message "Reviewed with team"`. Update `.aw/records/specs/README.md` (`aw specs note <selector> --message <text>`) and `docs/artifact-lifecycles.md` (`aw specs note <id6|path> --message "..."`) to reflect selector resolution and the required `--message` flag.
  - Depends on: E-01
  - Expected outcome: `aw specs note --help` and `aw spec note --help` list `--dir` and describe `path` as accepting an id6, filename, stem, or path; `aw specs --help` shows a runnable `--message` example; `.aw/records/specs/README.md` and `docs/artifact-lifecycles.md` match the actual CLI syntax with no em or en dashes. Both `python3 -m ruff check --select F agent_workflows/cli.py` and `python3 -m mypy agent_workflows/cli.py` exit `0`.
  - Execution state: performed

### Task group 3: Add behavioral regression tests in tests/test_specs_verbs.py

- [x] E-03 In `tests/test_specs_verbs.py`, extend `NoteTests` (or add a dedicated `NoteSelectorTests` `unittest.TestCase`) with behavioral tests driving `specs.run_note`, `cli.main(["specs", "note", ...])`, and `cli.main(["spec", "note", ...])` and asserting only observable exit codes, stdout/stderr, file bytes, and `artifact_meta.history` events (zero source-inspection or code-pinning assertions). Cover seven scenarios: (a) canonical `id10` (`12com-duv52`), uppercase `id10` (`12COM-DUV52`), compact hyphen-less `id10` (`12COMDUV52`), and legacy 6-character `id6` (`sp3001`) via both `aw specs note` and `aw spec note` with `--dir` and via working directory without `--dir` (from repo root and a subdirectory); (b) non-id selectors (`setid`, filename, bare stem, unique substring) and direct paths (absolute, repo-relative, and records-relative `specs/draft/...`); (c) legacy `.agents/docs/specs/` spec with a companion metadata log resolved by id6; (d) unmatched selector (unknown id6 and non-existent path) exiting `2` with `"no such spec"` on stderr and writing no events; (e) ambiguous selector (two specs sharing a `setid`, `status`, or filename substring) exiting `2` with `"is ambiguous"` and both candidate paths on stderr and writing no events to either spec; (f) empty/whitespace selector, newline-bearing selector (`"12com-duv52\n"`), ID-less direct path, and empty/whitespace `--message` exiting `2` without mutating files or metadata logs, while newline and control-character `--message` values still fail at exit `2` with descriptive-safety refusals; and (g) `aw specs note --help` documenting `--dir` and selector forms and `aw specs --help` showing `--message`.
  - Depends on: E-01, E-02
  - Expected outcome: Every existing and new test in `tests/test_specs_verbs.py` passes via `python3 -m pytest tests/test_specs_verbs.py` without source inspection, and `python3 -m ruff check --select F tests/test_specs_verbs.py` exits `0`.
  - Execution state: performed

### Task group 4: Run static checks, test suites, and repository integrity gates

- [x] E-04 Run the static checks (`ruff` and `mypy`), the targeted specs-note pytest suites, the full bare `python3 -m pytest` suite (corroborating with `aw suite` if the core-tier wall-time budget triggers under host load), and the repository integrity gates (`aw check meta`, `aw check release-gates`, `aw specs check`, and `aw sanitize --agent`) specified in `## Required tests / validation`.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: `ruff`, `mypy`, targeted pytest suites, bare `python3 -m pytest` (or `aw suite` corroboration with zero test failures), `aw check meta`, `aw check release-gates`, `aw specs check`, and `aw sanitize --agent` all exit `0` with zero failures.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/selectors.py::resolve` is the repository's single selector-to-file resolver across all record types, with frozen precedence (`MATCH_PATH`, `MATCH_ID6`, `MATCH_SETID`, `MATCH_STATUS`, `MATCH_STEM`, `MATCH_SUBSTRING`). `selectors.resolve(repo_root, "specs", target)` resolves specs in canonical `.aw/records/specs/`, companion and `AW_HOME` project records trees, and legacy `.agents/docs/specs/`, and matches both YAML front-matter mirrors (`id:`) and legacy bullets (`- Id:`) case-insensitively across 10-character and 6-character identifiers.
- `agent_workflows/backlog.py::run_note` is the annotation twin of `agent_workflows/specs.py::run_note`. It derives `repo_root` via `project_context.resolve_verb_repo_root(getattr(args, "dir", None))`, calls `selectors.resolve(repo_root, "backlog", target)`, refuses `rejected_kind`, empty `paths`, and multi-match ambiguity (`len(res.paths) > 1`) at exit `2`, and writes a single `op: "note"` event without changing status or moving files.
- `agent_workflows/cli.py::_build_parser_impl` registers `aw specs` with `aliases=["spec"]`, so `p_specs_note` serves both `aw specs note` and `aw spec note`. `p_backlog_note`, `p_specs_new`, `p_specs_set`, and `p_specs_check` all accept `--dir` (`default=None, help="Repo root (default: current directory)."`), while `p_specs_note` currently omits `--dir`.
- `agent_workflows/command_surface.py` declares `CommandDeclaration("specs note")` with `legacy_flags=("--message", "--date")` and `exit_contract=(0, 2)`, matching `CommandDeclaration("backlog note")`; neither declaration lists `--dir` in `legacy_flags`, so `command_surface.py` requires no change.
- `agent_workflows/specs.py::run_note` keeps `_meta.legacy_context(_repo_root_of(path))` to locate the owning repository's metadata log, which preserves `AW_HOME` and companion-repository isolation (`tests/test_record_owner_root.py` and `tests/test_companion_record_owner_root.py`) as well as direct-path temporary-directory callers that omit `--dir` (`tests/test_specs_verbs.py` and `tests/test_artifact_id_lifecycle_readers.py`).
- Under `metadata_schema: 2`, `artifact_meta.append` requires an existing companion metadata log (`meta/<id6>.jsonl`) and raises `ValueError` if none exists; `specs.run_note` catches `ValueError` and returns exit `2`.
- Bare `python3 -m pytest` is the required full test invocation (never pass `-n0`, an extra `-q`, or `-p no:randomly`). Tests must assert observable behavior and outcomes, never source text (`inspect`, `ast`, regex, or line counts).
- Code citations use repository-relative paths and symbol names (`path::Symbol`) without standalone line numbers (`IPD-C801`).

## Findings

| Finding | Location | Evidence | Impact |
| --- | --- | --- | --- |
| `specs.run_note` opens `Path(args.path)` directly instead of resolving selectors through `selectors.resolve`. | `agent_workflows/specs.py::run_note` | Reproduced directly at HEAD on a temporary repo containing spec `12com-duv52`: `cli.main(["specs", "note", "12com-duv52", "--message", "test note"])` exits `2` with `aw specs note: cannot read 12com-duv52: [Errno 2] No such file or directory: '12com-duv52'`. In contrast, `selectors.resolve(root, "specs", "12com-duv52")` resolves the spec via `kind='id6'`. | Any operator or agent passing a spec id6 or selector token to `aw specs note` (or `aw spec note`) fails with `FileNotFoundError`, unlike `aw specs set` and `aw backlog note`. |
| `p_specs_note` omits `--dir` and describes `path` only as a file path, while `p_specs` epilog omits `--message`. | `agent_workflows/cli.py::_build_parser_impl` (`p_specs`, `p_specs_note`) | Confirmed via `aw specs note --help` and source inspection: `p_specs_note` defines only `path` (`Spec file to annotate.`), `--message`, and `--date`, with no `--dir`; `p_specs` epilog displays `aw specs note <id6> "Reviewed with team"` without `--message`. | Callers outside a repository checkout cannot pass `--dir` when resolving an id6 selector on `aw specs note`, and the `aw specs --help` example fails argument parsing. |
| Spec documentation still shows `<path>` only and `docs/artifact-lifecycles.md` uses an unsupported `-m` flag. | `.aw/records/specs/README.md`, `docs/artifact-lifecycles.md` | `.aw/records/specs/README.md` documents `aw specs note <path> --message <text>`; `docs/artifact-lifecycles.md` documents `aw specs note <path> -m "..."`, although `p_specs_note` accepts only `--message`. | Operators following the lifecycle guide hit an unknown-flag error or believe `aw specs note` only accepts file paths. |
| Direct-path tests call `specs.run_note` on temp-directory specs without `--dir` while `cwd` is the main repo. | `tests/test_specs_verbs.py::NoteTests`, `tests/test_artifact_id_lifecycle_readers.py::TestSpecsReaders.test_run_note_appends_to_companion_log_for_both_formats`, `tests/test_record_owner_root.py::test_specs_note_history_lands_in_project_records`, `tests/test_companion_record_owner_root.py::test_specs_note_history_lands_in_companion_records_root` | `selectors.resolve_path_selector` checks `cand.is_absolute()` and `cand.is_file()` before scanning `repo_root`, and `specs._repo_root_of(path)` resolves the spec's own owner root (including `AW_HOME` and companion roots). | Routing through `selectors.resolve(repo_root, "specs", target)` and keeping `_meta.legacy_context(_repo_root_of(path))` preserves every existing direct-path and companion-root caller with zero regressions. |

## Proposed changes (ordered, validatable)

### 1. Resolve spec selectors in `agent_workflows/specs.py::run_note` (`E-01`)

Update `agent_workflows/specs.py::run_note` to follow the same resolution and refusal structure as `agent_workflows/backlog.py::run_note` while preserving all spec-specific guards and deduplication:

1. Extract and validate the selector token before touching disk (trimming only ASCII spaces and horizontal tabs so newline/carriage-return-bearing tokens fail closed instead of being silently stripped, matching `artifact_core.normalize_artifact_id_lookup`, `selectors.resolve`, and `status_set.match_selector`):
   ```python
   raw_target = getattr(args, "path", None)
   if raw_target is None or not str(raw_target).strip():
       raw_target = getattr(args, "selector", None)
   target = str(raw_target).strip(" \t") if raw_target is not None else ""
   if not target or not target.strip():
       sys.stderr.write(
           "aw specs note: a selector (id6, filename, or path) is required\n"
       )
       return 2
   if "\n" in target or "\r" in target:
       sys.stderr.write(f"aw specs note: no such spec: {target!r}\n")
       return 2
   ```
2. Validate `--message` before resolving or reading files:
   - Check `_refuse_unsafe_descriptive("aw specs note", "--message", raw_msg, bound_length=False)` on the raw unstripped `raw_msg = getattr(args, "message", None)` when `raw_msg is not None` so newline and control-character injections still produce the descriptive-safety refusal at exit `2` (never masked as empty).
   - Strip `msg = (raw_msg or "").strip()` and, if `not msg`, write `"aw specs note: --message is required (the note to record)\n"` to stderr and return `2`.
3. Resolve the target spec via `selectors.resolve`:
   - Import `selectors as _sel` and `project_context.resolve_verb_repo_root`.
   - Compute `repo_root = resolve_verb_repo_root(getattr(args, "dir", None))`.
   - Call `res = _sel.resolve(repo_root, "specs", target)`.
   - If `res.rejected_kind is not None`: write `f"aw specs note: this verb does not accept a {res.rejected_kind} selector: {target}\n"` to stderr and return `2`.
   - If `not res.paths`: write `f"aw specs note: no such spec: {target}\n"` to stderr and return `2`.
   - If `len(res.paths) > 1`: format `cand = "\n  ".join(str(p) for p in res.paths)`, write `f"aw specs note: selector '{target}' is ambiguous ({res.kind}); candidates:\n  {cand}\n"` to stderr, and return `2`.
   - Set `path = res.paths[0]`.
4. Read `path` and append the note event with existing behavior preserved:
   - Read `text = path.read_text(encoding="utf-8")`, catching `OSError` to write `f"aw specs note: cannot read {path}: {exc}\n"` and return `2`.
   - Keep `date = getattr(args, "date", None) or core.utc_history_date()`, `raw_id = _meta.read_text(text, record_type="spec").id6`, `id6 = raw_id if (raw_id and core.is_valid_artifact_id(raw_id)) else None`, and `meta_ctx = _meta.legacy_context(_repo_root_of(path))`. Wrap `target_id6 = _meta.file_id6(path, id6)` in `try/except ValueError as exc:` (writing `f"aw specs note: {exc}\n"` to stderr and returning `2`) so an ID-less or unmigrated direct path fails closed at exit `2` instead of raising an uncaught traceback. Keep `_meta.history(...)`, `same_status_message_is_duplicate(..., message=msg, history_events=_log_history)`, `_meta.append(target_id6, [{"op": "note", "message": msg}], project_context=meta_ctx, actor={"tool": "aw specs"})`, `ValueError` exit `2`, uncommitted exit `1`, and stdout `f"aw specs note: appended a note event to {path}\n"` exit `0`.
5. Add a docstring on `run_note` summarizing accepted selector forms, `--dir` resolution, fail-closed exit-`2` refusals, and non-transition semantics.

```mermaid
flowchart TD
    A["Caller invokes aw specs note or specs.run_note"] --> B{"Valid single-line non-empty selector?"}
    B -->|No| C["Write selector error to stderr; exit 2"]
    B -->|Yes| D{"Raw --message passes _refuse_unsafe_descriptive?"}
    D -->|No| E["Write descriptive-safety refusal to stderr; exit 2"]
    D -->|Yes| F{"Stripped --message non-empty?"}
    F -->|No| G["Write --message-required error to stderr; exit 2"]
    F -->|Yes| H["Compute repo_root via resolve_verb_repo_root and call selectors.resolve"]
    H --> I{"Resolution outcome"}
    I -->|rejected_kind set| J["Write rejected-kind error to stderr; exit 2"]
    I -->|0 paths| K["Write no such spec error to stderr; exit 2"]
    I -->|More than 1 path| L["Write ambiguous selector and candidates to stderr; exit 2"]
    I -->|Exactly 1 path| M["Read resolved spec file and extract target_id6; catch OSError or ValueError as exit 2"]
    M --> N{"Duplicate note for date and message?"}
    N -->|Yes| O["Skip append; print confirmation; exit 0"]
    N -->|No| P["Append op note via artifact_meta.append using _repo_root_of(path)"]
    P --> Q{"Append result"}
    Q -->|ValueError| R["Write error to stderr; exit 2"]
    Q -->|committed is False| S["Write error to stderr; exit 1"]
    Q -->|committed is True| O
```

### 2. Align CLI parser and documentation (`E-02`)

1. In `agent_workflows/cli.py::_build_parser_impl`:
   - On `p_specs_note`, update `add_argument("path", ...)` help to `"Spec selector: an id6, a filename, a stem, or a path."` and add `p_specs_note.add_argument("--dir", default=None, help="Repo root (default: current directory).")`.
   - On `p_specs` epilog, update `'  aw specs note <id6> "Reviewed with team"  # append history note\n'` to `'  aw specs note <id6> --message "Reviewed with team"  # append history note\n'`.
2. In `.aw/records/specs/README.md`:
   - Update the `aw specs note` bullet to `- \`aw specs note <selector> --message <text>\`: append a \`note\` event to the spec's metadata log without changing status (accepts an id6, filename, stem, or path).`.
3. In `docs/artifact-lifecycles.md`:
   - Update `aw specs note <path> -m "..."` to `aw specs note <id6|path> --message "..."`.

### 3. Add behavioral regression tests in `tests/test_specs_verbs.py` (`E-03`)

Add behavioral tests in `tests/test_specs_verbs.py` (using `RecordBuilder`, `cli.main`, `specs.run_note`, `_chdir`, `assert_field`, and `artifact_meta.history`) covering:

1. **Identifier resolution (`aw specs note` and `aw spec note`)**:
   - Create specs with a canonical `id10` (`12com-duv52`) and a legacy 6-character `id6` (`sp3001`).
   - Run `cli.main(["specs", "note", "12com-duv52", "--message", "by id10", "--dir", str(root)])`, uppercase `"12COM-DUV52"`, compact hyphen-less `"12COMDUV52"`, `cli.main(["spec", "note", "sp3001", "--message", "via singular alias", "--dir", str(root)])`, and cwd-based calls without `--dir` from both `root` and a subdirectory `root / "nested"`. Assert exit `0`, status unchanged, and matching `op == "note"` events in `artifact_meta.history`.
2. **Non-id selectors and direct path forms**:
   - Verify exact `setid`, unique filename, bare filename stem, unique filename substring, repo-relative path (`.aw/records/specs/draft/...`), records-relative path (`specs/draft/...`), and direct absolute path (without `--dir` from another working directory) each exit `0` and record the note on the expected spec.
3. **Legacy `.agents/docs/specs/` spec by id6**:
   - Seed a spec under `.agents/docs/specs/` together with its initialized companion metadata log under `.aw/records/meta/<id6>.jsonl`, run `cli.main(["specs", "note", "<id6>", "--message", "legacy note", "--dir", str(legacy_repo)])`, and assert exit `0` and the recorded `note` event.
4. **Unmatched selector fail-closed**:
   - Pass an unknown id6 (`99zzz-zzz99`) and a non-existent path (`missing.spec.md`) with `--dir`; assert exit `2`, `"no such spec"` in stderr, and unchanged history event counts on existing specs.
5. **Ambiguous selector fail-closed**:
   - Seed two draft specs sharing a setid (`sharedset`) and substring (`shared-slug`); pass `"sharedset"`, `"draft"`, and `"shared-slug"`; assert exit `2`, `"is ambiguous"` and both candidate filenames in stderr, and zero new events written to either spec.
6. **Empty/newline selector, ID-less direct path, empty `--message`, and unsafe `--message` guards**:
   - Call `specs.run_note` with empty/whitespace `path` (`""`, `"   "`), a newline-bearing selector (`"12com-duv52\n"`), a direct path to a file without an artifact ID, and empty/whitespace `message` (`""`, `"   "`); assert exit `2` with clear stderr diagnostics (`"a selector"`, `"no such spec"`, ID-less refusal, `"--message is required"`) and no events written.
   - Confirm newline (`"ok\n- Status: approved"`) and control-character (`"ok\x07bad"`) `--message` values still fail at exit `2` with `"newline"` / `"control"` on stderr and leave the spec and metadata log unchanged.
7. **CLI `--help` contract**:
   - Capture `cli.main(["specs", "note", "--help"])` and `cli.main(["specs", "--help"])` (catching `SystemExit(0)`); assert `--dir` and `"Spec selector:"` appear in `specs note --help` and `aw specs note <id6> --message` appears in `specs --help`.

### 4. Verification pass (`E-04`)

Run `ruff`, `mypy`, targeted pytest suites, bare `python3 -m pytest` (with `aw suite` corroboration if host-load wall-time budget triggers), `aw check meta`, `aw check release-gates`, `aw specs check`, and `aw sanitize --agent`.

## Deferred / out of scope (with reason)

- None.

## Scope check

- Over-scope: none. Every declared path in `Scope-Paths` (`agent_workflows/specs.py`, `agent_workflows/cli.py`, `.aw/records/specs/README.md`, `docs/artifact-lifecycles.md`, `tests/test_specs_verbs.py`) is directly required to route `aw specs note` through `selectors.resolve`, add `--dir` and accurate help/docs, and verify every selector and refusal path behaviorally.
- Under-scope: none. A repository-wide check of `specs note` call sites and `agent_workflows/command_surface.py` confirmed that `aw spec note` shares `p_specs_note` and `specs.run_note` via the `aliases=["spec"]` declaration, `CommandDeclaration("specs note")` already matches `CommandDeclaration("backlog note")` without needing flag changes, and `selectors.resolve(repo_root, "specs", target)` already scans `.aw/records/specs/`, companion/`AW_HOME` project records trees, and legacy `.agents/docs/specs/`.

## Required tests / validation

- Lint check on modified Python files: `python3 -m ruff check --select F agent_workflows/specs.py agent_workflows/cli.py tests/test_specs_verbs.py` (expect exit `0`, `All checks passed!`).
- Static type check on modified source modules: `python3 -m mypy agent_workflows/specs.py agent_workflows/cli.py` (expect exit `0`).
- Targeted behavioral test suites: `python3 -m pytest tests/test_specs_verbs.py tests/test_record_owner_root.py tests/test_companion_record_owner_root.py tests/test_specs_releases_descriptive_safety.py tests/test_history_write_order.py tests/test_artifact_id_lifecycle_readers.py tests/test_history_block_bounding.py tests/test_specs_date_containment.py tests/test_history_provenance.py tests/test_conformance_matrix_structure.py` (expect exit `0`).
- Full repository test suite (bare invocation): `python3 -m pytest` (expect exit `0`; if exit `1` occurs solely from `conftest.py`'s core-tier wall-time budget under host load, corroborate with `aw suite` exit `0` and paste both summaries).
- Metadata, release-gate, spec, and leak checks: `aw check meta` (expect exit `0`), `aw check release-gates` (expect exit `0`), `aw specs check` (expect exit `0`), and `aw sanitize --agent` (expect exit `0`, `findings: 0`).

## Spec / documentation sync

- `.aw/records/specs/README.md` and `docs/artifact-lifecycles.md` are updated in `E-02` to document selector support and the `--message` flag on `aw specs note`. No specification under `.aw/records/specs/` requires amendment: specification `73wub-pof77` (`implemented`) defines `aw specs note` as appending one history record without changing status, and specification `12com-duv52` (`implemented`) excludes only `--date` options from selector changes.

## Open questions

### OQ-01: Should `aw specs note` accept the full `selectors.resolve(repo_root, "specs", target)` vocabulary (path, id6, setid, status, stem, substring) and fail closed on zero or multiple matches, matching `aw backlog note` and `aw specs set`?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Yes. Backlog item `98kuc-mah15` explicitly cites parity with `aw specs set` and `aw backlog note` through `selectors.resolve`. Both `agent_workflows/backlog.py::run_note` and `agent_workflows/status_set.py::match_selector` (backing `aw specs set`) call `selectors.resolve(repo_root, record_type, target)` with no `allow`/`deny` restriction, preserving `MATCH_PATH` first precedence and refusing zero-match, rejected-kind, and multi-match ambiguous selectors at exit `2`. Recommendation strength: very strong.

### OQ-02: Should `p_specs_note` add `--dir` and fix the `aw specs` epilog and lifecycle docs alongside the resolver fix?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Yes. Every other repo-scoped specs verb (`specs new`, `specs set`, `specs check`) and `backlog note` accept `--dir` (`default=None`) and pass it to `project_context.resolve_verb_repo_root`. Adding `--dir` to `p_specs_note` lets operators and tests resolve spec selectors from outside the target checkout, while fixing the `aw specs` epilog (`--message`) and docs (`.aw/records/specs/README.md`, `docs/artifact-lifecycles.md`) removes two directly observed contradictions without altering any existing flags or `command_surface.py` declarations. Recommendation strength: strong.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff agent_workflows/specs.py` showing `run_note` extracting and validating the selector with space/tab-only trimming and newline/carriage-return refusal, validating `--message`, deriving `repo_root` via `resolve_verb_repo_root`, calling `selectors.resolve(repo_root, "specs", target)`, handling rejected/empty/ambiguous results and `_meta.file_id6` `ValueError` at exit `2`, and preserving existing read/dedup/append logic, together with passing outputs (exit `0`) of `python3 -m ruff check --select F agent_workflows/specs.py` and `python3 -m mypy agent_workflows/specs.py`.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/specs.py b/agent_workflows/specs.py
    index 890d6801e..a126c73ba 100644
    --- a/agent_workflows/specs.py
    +++ b/agent_workflows/specs.py
    @@ -1478,22 +1478,74 @@ def run_migrate(args) -> int:


     def run_note(args) -> int:
    -    path = Path(args.path)
    -    try:
    -        text = path.read_text(encoding="utf-8")
    -    except OSError as exc:
    -        sys.stderr.write(f"aw specs note: cannot read {path}: {exc}\n")
    +    """Append a note event to a spec metadata log without changing its status.
    +
    +    Resolves the target spec from ``args.path`` (falling back to ``args.selector`` when
    +    ``args.path`` is ``None`` or whitespace-only) through ``selectors.resolve(repo_root, "specs", target)``
    +    using ``project_context.resolve_verb_repo_root(getattr(args, "dir", None))``. Accepts canonical
    +    10-character identifiers (including uppercase and compact hyphen-less forms), legacy 6-character
    +    identifiers, setids, filenames, bare stems, unique filename substrings, and direct absolute,
    +    repo-relative, or records-relative paths. Refuses empty or newline-bearing selectors, empty or
    +    unsafe ``--message`` values, rejected selector kinds, unmatched or ambiguous selectors,
    +    unreadable files, and ID-less direct paths at exit ``2`` without modifying any file or metadata
    +    log. Preserves note deduplication for identical date and message values and exits ``0`` without
    +    changing status or moving files.
    +    """
    +    raw_target = getattr(args, "path", None)
    +    if raw_target is None or not str(raw_target).strip():
    +        raw_target = getattr(args, "selector", None)
    +    target = str(raw_target).strip(" \t") if raw_target is not None else ""
    +    if not target or not target.strip():
    +        sys.stderr.write(
    +            "aw specs note: a selector (id6, filename, or path) is required\n"
    +        )
    +        return 2
    +    if "\n" in target or "\r" in target:
    +        sys.stderr.write(f"aw specs note: no such spec: {target!r}\n")
             return 2

         # E-03 (IPD 61map-sum98): Line-integrity guard for --message
    -    msg = getattr(args, "message", None)
    -    if msg is not None:
    +    raw_msg = getattr(args, "message", None)
    +    if raw_msg is not None:
             _msg_err = _refuse_unsafe_descriptive(
    -            "aw specs note", "--message", msg, bound_length=False
    +            "aw specs note", "--message", raw_msg, bound_length=False
             )
             if _msg_err:
                 sys.stderr.write(f"{_msg_err}\n")
                 return 2
    +    msg = (raw_msg or "").strip()
    +    if not msg:
    +        sys.stderr.write(
    +            "aw specs note: --message is required (the note to record)\n"
    +        )
    +        return 2
    +
    +    from agent_workflows import selectors as _sel
    +    from agent_workflows.project_context import resolve_verb_repo_root
    +
    +    repo_root = resolve_verb_repo_root(getattr(args, "dir", None))
    +    res = _sel.resolve(repo_root, "specs", target)
    +    if res.rejected_kind is not None:
    +        sys.stderr.write(
    +            f"aw specs note: this verb does not accept a {res.rejected_kind} selector: {target}\n"
    +        )
    +        return 2
    +    if not res.paths:
    +        sys.stderr.write(f"aw specs note: no such spec: {target}\n")
    +        return 2
    +    if len(res.paths) > 1:
    +        cand = "\n  ".join(str(p) for p in res.paths)
    +        sys.stderr.write(
    +            f"aw specs note: selector '{target}' is ambiguous ({res.kind}); candidates:\n  {cand}\n"
    +        )
    +        return 2
    +
    +    path = res.paths[0]
    +    try:
    +        text = path.read_text(encoding="utf-8")
    +    except OSError as exc:
    +        sys.stderr.write(f"aw specs note: cannot read {path}: {exc}\n")
    +        return 2

         date = getattr(args, "date", None) or core.utc_history_date()
         from agent_workflows import artifact_meta as _meta
    @@ -1502,7 +1554,11 @@ def run_note(args) -> int:
         raw_id = _meta.read_text(text, record_type="spec").id6
         id6 = raw_id if (raw_id and core.is_valid_artifact_id(raw_id)) else None
         meta_ctx = _meta.legacy_context(_repo_root_of(path))
    -    target_id6 = _meta.file_id6(path, id6)
    +    try:
    +        target_id6 = _meta.file_id6(path, id6)
    +    except ValueError as exc:
    +        sys.stderr.write(f"aw specs note: {exc}\n")
    +        return 2
         _log_history: Optional[List[Dict[str, object]]] = None
         try:
             _log_history = _meta.history(target_id6, project_context=meta_ctx)
    @@ -1513,13 +1569,13 @@ def run_note(args) -> int:
             text,
             status="note",
             date=date,
    -        message=args.message,
    +        message=msg,
             history_events=_log_history,
         ):
             try:
                 note_res = _meta.append(
                     target_id6,
    -                [{"op": "note", "message": args.message}],
    +                [{"op": "note", "message": msg}],
                     project_context=meta_ctx,
                     actor={"tool": "aw specs"},
                 )
    ```
    Static checks:
    - `python3 -m ruff check --select F agent_workflows/specs.py` -> exit `0`: `All checks passed!`
    - `python3 -m mypy agent_workflows/specs.py` -> exit `0`: `Success: no issues found in 1 source file`
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `git diff agent_workflows/cli.py .aw/records/specs/README.md docs/artifact-lifecycles.md` showing `--dir` and updated `path` help on `p_specs_note`, updated `p_specs` epilog example with `--message`, and updated documentation lines, together with passing outputs (exit `0`) of `python3 -m ruff check --select F agent_workflows/cli.py` and `python3 -m mypy agent_workflows/cli.py`.
  - Observed evidence:
    ~~~diff
    diff --git a/.aw/records/specs/README.md b/.aw/records/specs/README.md
    index 96595f172..49a5f8bb7 100644
    --- a/.aw/records/specs/README.md
    +++ b/.aw/records/specs/README.md
    @@ -97,8 +97,8 @@ log, update the mirror, and relocate the file):
     - `aw spec set <status> <id6|setid|fname>...` (or `aw specs set <path> --status <enum> [--message <text>]`):
       transition status; an agent records human approval with `--by-human` as an explicit attested speed
       bump, and may not set `implemented` without a resolvable `--evidence <path>` citation.
    -- `aw specs note <path> --message <text>`: append a `note` event to the spec's metadata log without
    -  changing status.
    +- `aw specs note <selector> --message <text>`: append a `note` event to the spec's metadata log
    +  without changing status (accepts an id6, filename, stem, or path).
     - `aw specs check [path|id6]`: validate one spec by file path or id6 selector, or validate all specs fail-closed.
     - `aw check meta` / `aw meta repair <id6>`: detect and repair log-to-mirror drift.

    diff --git a/agent_workflows/cli.py b/agent_workflows/cli.py
    index 4fa76bbf5..3dd7f4e0c 100644
    --- a/agent_workflows/cli.py
    +++ b/agent_workflows/cli.py
    @@ -9885,7 +9885,7 @@ def _build_parser_impl(_only_cmd: Optional[str] = None) -> argparse.ArgumentPars
                 "EXAMPLES\n"
                 "  aw specs check [path|id6]    # validate one spec or all specs against contract\n"
                 "  aw specs set reviewed <id6>  # advance spec status to reviewed\n"
    -            '  aw specs note <id6> "Reviewed with team"  # append history note\n'
    +            '  aw specs note <id6> --message "Reviewed with team"  # append history note\n'
                 "\n"
                 "SAFETY & DEFAULTS\n"
                 "  Enforces legal transition table and anti-self-approval floor.\n"
    @@ -10099,10 +10099,15 @@ def _build_parser_impl(_only_cmd: Optional[str] = None) -> argparse.ArgumentPars
             parents=[common],
             help="Append a history record to a spec (no status change).",
         )
    -    p_specs_note.add_argument("path", help="Spec file to annotate.")
    +    p_specs_note.add_argument(
    +        "path", help="Spec selector: an id6, a filename, a stem, or a path."
    +    )
         p_specs_note.add_argument(
             "--message", required=True, help="History record message."
         )
    +    p_specs_note.add_argument(
    +        "--dir", default=None, help="Repo root (default: current directory)."
    +    )
         p_specs_note.add_argument(
             "--date", default=None, help="Override the history date (YYYY-MM-DD)."
         )
    diff --git a/docs/artifact-lifecycles.md b/docs/artifact-lifecycles.md
    index 53871df85..6f6acd541 100644
    --- a/docs/artifact-lifecycles.md
    +++ b/docs/artifact-lifecycles.md
    @@ -279,7 +279,7 @@ stateDiagram-v2
     aw spec set approved <id6> --by-human -m "maintainer approved in chat"
     aw spec set implementing <id6> --graduated-to <setid>
     aw specs set <path> --status implemented --evidence .aw/records/plans/executed/<plan>.ipd.md
    -aw specs note <path> -m "..."       # append a note event to the metadata log without changing status
    +aw specs note <id6|path> --message "..."       # append a note event to the metadata log without changing status
     ```

     The logged boolean field `canonical` marks a spec as authoritative. It is separate from status, so a
    ~~~
    Static checks:
    - `python3 -m ruff check --select F agent_workflows/cli.py` -> exit `0`: `All checks passed!`
    - `python3 -m mypy agent_workflows/cli.py` -> exit `0`: `Success: no issues found in 1 source file`
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste `git diff --stat tests/test_specs_verbs.py`, list the new test methods covering scenarios (a) through (g), and paste passing outputs (exit `0`) of `python3 -m pytest tests/test_specs_verbs.py` and `python3 -m ruff check --select F tests/test_specs_verbs.py`.
  - Observed evidence:
    `git diff --stat tests/test_specs_verbs.py`:
    ```text
     tests/test_specs_verbs.py | 412 ++++++++++++++++++++++++++++++++++++++++++++++
     1 file changed, 412 insertions(+)
    ```
    New `NoteSelectorTests` methods covering scenarios (a) through (g):
    - (a) `NoteSelectorTests.test_note_resolves_id10_variants_and_legacy_id6_with_dir_and_cwd`
    - (b) `NoteSelectorTests.test_note_resolves_non_id_selectors_and_direct_path_forms`
    - (c) `NoteSelectorTests.test_note_resolves_legacy_agents_docs_spec_by_id6`
    - (d) `NoteSelectorTests.test_note_refuses_unmatched_selector_at_exit_2`
    - (e) `NoteSelectorTests.test_note_refuses_ambiguous_selector_at_exit_2`
    - (f) `NoteSelectorTests.test_note_refuses_empty_newline_selector_idless_path_and_invalid_message`
    - (g) `NoteSelectorTests.test_cli_help_documents_dir_selector_and_message_flag`

    Verification outputs:
    - `python3 -m pytest tests/test_specs_verbs.py` -> exit `0`: `34 passed in 1.89s` (`0 unlisted slow tests`)
    - `python3 -m ruff check --select F tests/test_specs_verbs.py` -> exit `0`: `All checks passed!`
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste the exit code and summary output of every verification command from `## Required tests / validation`: (1) `python3 -m ruff check --select F agent_workflows/specs.py agent_workflows/cli.py tests/test_specs_verbs.py`; (2) `python3 -m mypy agent_workflows/specs.py agent_workflows/cli.py`; (3) the targeted pytest run across all ten test files; (4) bare `python3 -m pytest` (plus `aw suite` if core-tier wall-time budget triggers under host load); and (5) `aw check meta`, `aw check release-gates`, `aw specs check`, and `aw sanitize --agent`.
  - Observed evidence:
    1. `python3 -m ruff check --select F agent_workflows/specs.py agent_workflows/cli.py tests/test_specs_verbs.py`: exit `0`, `All checks passed!`
    2. `python3 -m mypy agent_workflows/specs.py agent_workflows/cli.py`: exit `0`, `Success: no issues found in 2 source files`
    3. `python3 -m pytest tests/test_specs_verbs.py tests/test_record_owner_root.py tests/test_companion_record_owner_root.py tests/test_specs_releases_descriptive_safety.py tests/test_history_write_order.py tests/test_artifact_id_lifecycle_readers.py tests/test_history_block_bounding.py tests/test_specs_date_containment.py tests/test_history_provenance.py tests/test_conformance_matrix_structure.py`: exit `0`, `177 passed in 17.08s` (`0 unlisted slow tests`)
    4. Full test suite:
       - `python3 -m pytest`: exit `1` solely due to host-load core-tier wall-time budget (`Core tier wall time: 85.65s exceeded budget of 30.00s. Host 1-minute load average: 5.95 on 12 CPUs`), zero test failures: `4321 passed, 1 skipped, 11 warnings in 85.65s (0:01:25)`
       - Corroboration via `aw suite`: exit `0`, `4321 passed, 1 skipped, 11 warnings in 69.91s (0:01:09)`
    5. Repository integrity gates:
       - `aw check meta`: exit `0`, `0 metadata drift findings across 3908 record(s)`
       - `aw check release-gates`: exit `0`, `CONFORMS 81 release-gates checked (backlog 54, specs 14, plans 12, releases 1; errors 0, warnings 0, info 0)`
       - `aw specs check`: exit `0`, `aw specs check: 54 specs checked.`
       - `aw sanitize --agent`: exit `0`, `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11806,"findings":0,"evidence":["leak-scan"],"next":null}`
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved`). EXECUTION CONTRACT:
1. Open questions: `OQ-01` and `OQ-02` are resolved and non-blocking; no open questions remain.
2. Scope fence: restrict edits to the declared `scope_paths` (`agent_workflows/specs.py`, `agent_workflows/cli.py`, `.aw/records/specs/README.md`, `docs/artifact-lifecycles.md`, `tests/test_specs_verbs.py`). Do not expand scope casually; if execution genuinely requires editing a file outside the fence, document it in the two-way scope reconciliation at finalize.
3. Honesty rule: every `E-*` and `V-*` item must be performed and validated with pasted command output before finalization. Never claim a test or static check passed without running it on the final code and pasting its output.
4. Commit discipline: commit all changes inside an isolated worktree using `aw commit 86yuv-bon73 -- <paths>`. Never use `git add -A`, bare `git add`, `git commit -a`, or raw `git commit`, and never push without an explicit human request.
5. Lifecycle transition: never perform a manual `git mv` to `.aw/records/plans/executed/`. Under runner-driven execution (`aw oc run` or `aw agy run`), the runner owns the begin receipt and finalization, so leave the plan in `.aw/records/plans/pending/` after recording all `E-*` and `V-*` evidence. Under standalone execution, run `aw ipd begin 86yuv-bon73 --actor <agent/model>` before editing, then run `aw ipd lint --phase pre-transition` followed by `aw ipd finalize 86yuv-bon73 --actor <agent/model> --message "<summary>" --apply` on completion.
