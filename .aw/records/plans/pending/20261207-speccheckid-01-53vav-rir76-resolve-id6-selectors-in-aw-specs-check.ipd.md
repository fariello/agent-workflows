---
id: 53vav-rir76
status: auto-approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/53vav-rir76.jsonl; use `aw show 53vav-rir76`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Resolve id6 selectors in aw specs check

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Resolve specification artifact ID selectors (legacy 6-character `id6` and canonical 10-character `id10`, including compact and uppercase spellings) in `aw specs check` and its `aw spec check` alias so valid specs checked by ID validate against their actual file instead of failing with a false `attention.unreadable` finding. This Implementation Plan Document (IPD) closes graduated backlog item `46jag-zon90`, brings `aw specs check` into parity with other `aw specs` verbs that accept ID selectors, adds legacy `.agents/docs/specs` read-path parity in `agent_workflows/selectors.py`, and refuses unmatched or colliding IDs fail-closed at exit 2.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Legacy specs read-path parity and `aw specs check` ID resolution

- [x] E-01 Add legacy `.agents/docs/specs` read-path parity for `record_type == "specs"` in `agent_workflows/selectors.py::_compute_record_dirs`.
  1. In `agent_workflows/selectors.py::_compute_record_dirs`, right next to the existing `if record_type == "research":` branch that calls `_add(repo_root / ".agents" / "docs" / "research")`, add an `elif record_type == "specs":` branch that calls `_add(repo_root / ".agents" / "docs" / "specs")`.
  2. Cite `agent_workflows/layout.py::LEGACY_RECORD_SUBPATH_OVERRIDES["specs"]` (`"docs/specs"`) and `agent_workflows/specs.py::_spec_files` in a concise comment explaining why un-migrated legacy repositories without a retention manifest must expose `.agents/docs/specs` to selector resolution.
  3. Preserve fail-closed empty-tree behavior: `_add` checks `os.path.isdir(...)`, so a repository that has neither `.aw/records/specs`, `.agents/specs`, nor `.agents/docs/specs` continues to return `[]` from `selectors.record_dirs(repo_root, "specs")`.
  - Depends on: none
  - Expected outcome: `selectors.resolve(repo_root, "specs", id6, allow=frozenset({selectors.MATCH_ID6}))` finds specs in `.aw/records/specs/` (including status subdirectories), companion `project_records_dir(repo_root) / "specs"`, and legacy `.agents/docs/specs/`, while repositories without any specs directory still return `[]` from `selectors.record_dirs(repo_root, "specs")`.
  - Execution state: performed

- [x] E-02 Resolve artifact ID selectors in `agent_workflows/specs.py::run_check` with fail-closed exit-2 refusals for unmatched, colliding, or nonsurveyable ID lookups.
  1. Extract a small helper in `agent_workflows/specs.py` (for example `_emit_check_cannot_run(args, summary, *, human_message=None, diagnostics=None, next_actions=None)`) so every `EXIT_CANNOT_RUN` (exit 2) refusal in `run_check` emits consistent human stderr output and machine-readable `--agent`/`--json` `CommandResult(command="specs check", status="cannot-run", exit_code=EXIT_CANNOT_RUN, summary=summary, diagnostics=list(diagnostics or ()), next_actions=list(next_actions or ()), verified=False, complete=False)` records via `get_renderer(ctx).emit(res, ctx)` (matching `renderers.py::emit_usage_refusal` so neither `--agent` nor `--json` reports `verified=True`/`complete=True` on a refusal).
  2. In the `target is None` (no positional argument) branch, preserve existing behavior by evaluating `nonsurveyable_root_refusal("specs check", repo_root, explicit_dir=bool(getattr(args, "dir", None)))`, routing `not refusal.may_proceed` through `_emit_check_cannot_run` (with `diagnostics=None`, preserving existing human stderr and `--agent` record shape while setting `verified=False, complete=False` in `--json`), and otherwise checking `_spec_files(repo_root)`.
  3. When `target = getattr(args, "path", None)` is truthy, resolve `target` in strict precedence order via a dedicated helper (for example `_resolve_check_target`):
     a. **Existing direct file path (`MATCH_PATH` precedence, single-file carve-out)**: test whether `Path(target).is_file()` (catching `OSError` and `ValueError`), else call `selectors.resolve_path_selector(repo_root, target)` (catching `ValueError`). When either yields an existing file, validate `[resolved_path]` without calling `nonsurveyable_root_refusal`. This preserves `aw specs check <existing-file> --dir <subdir>`, supports repo-relative and records-relative paths under `--dir`, and preserves `attention.unreadable` (exit 1) when an existing file cannot be read or decoded as UTF-8.
     b. **Artifact ID selector (`MATCH_ID6`)**: when no existing file matched, compute `norm_id = core.normalize_artifact_id_lookup(target)`. When `norm_id` is not `None`:
        - Check `nonsurveyable_root_refusal("specs check", repo_root, explicit_dir=bool(getattr(args, "dir", None)))`; if `not refusal.may_proceed`, refuse at exit 2 via `_emit_check_cannot_run` (with `diagnostics=None`).
        - Inside `selectors.scan_once()`, `_meta.scan_once()`, and `_meta.ephemeral_if_uninitialized()`, call `res = selectors.resolve(repo_root, "specs", norm_id, allow=frozenset({selectors.MATCH_ID6}))`.
        - If `len(res.paths) == 1`: set `paths = list(res.paths)` and run the existing validation loop (`validate_spec`, `_check_spec_v2_open_questions`, `prose_dash_advisories`), reporting `checked=1` and repo-relative locations via `drift_location(p)` (exit 0 clean, exit 1 findings).
        - If `len(res.paths) == 0`: refuse fail-closed at exit 2 (`status="cannot-run"`) via `_emit_check_cannot_run` with summary `f"no spec matched id6 '{norm_id}'"`, human stderr `f"aw specs check: no spec matched id6 '{norm_id}'.\n"`, and diagnostic `[Diagnostic(location=norm_id, rule="specs.id-not-found", detail=summary, severity="error")]` (so compact `--agent` output carries the typed rule and selector without leaking paths). Do not fall through to `Path(target)` and do not report `attention.unreadable`.
        - If `len(res.paths) > 1`: refuse fail-closed at exit 2 (`status="cannot-run"`) via `_emit_check_cannot_run` as an ID collision (`selectors.UNIQUE_KINDS`), formatting every conflicting path with `drift_location(p)` so no machine-local absolute path leaks: summary `f"id6 '{norm_id}' matched multiple specs (collision): {', '.join(drift_location(p) for p in res.paths)}"`, matching human stderr `f"aw specs check: {summary}.\n"`, and diagnostics `[Diagnostic(location=drift_location(p), rule="specs.id-collision", detail=summary, severity="error") for p in res.paths]`.
     c. **Non-existent non-ID path fallback**: when neither an existing file nor a valid artifact ID matched (for example `missing.spec.md` or `/tmp/does-not-exist.md`), keep `paths = [Path(target)]` so missing explicit file paths keep reporting `attention.unreadable: cannot read/decode spec` at exit 1.
  - Depends on: E-01
  - Expected outcome: `aw specs check <id6>` (and `aw spec check <id6>`) resolves valid spec IDs across canonical `id10`, compact/uppercase `id10`, and legacy 6-character `id6` forms; reports real contract violations at exit 1 for non-conforming specs; refuses unmatched, foreign-type, colliding, or nonsurveyable ID lookups at exit 2 (`cannot-run`, `verified=false`, `complete=false`, with typed diagnostics for unmatched and colliding IDs) in human, `--agent`, and `--json` modes; and preserves direct-path and single-file carve-out behavior.
  - Execution state: performed

### Task group 2: Command-line interface (CLI) help, specs README, and changelog synchronization

- [x] E-03 Update CLI help strings in `agent_workflows/cli.py`, the command bullet in `.aw/records/specs/README.md`, and `CHANGELOG.md` using plain prose with zero em or en dashes.
  1. In `agent_workflows/cli.py`, keep the positional argument destination `"path"` on `p_specs_check` unchanged (preserving compatibility with Python callers passing `argparse.Namespace(path=...)`), and update its help text from `"A spec file (omit to check all)."` to `"Spec file path or id6 selector (omit to check all)."`.
  2. In `agent_workflows/cli.py`, update the `p_specs` epilog line `"  aw specs check               # validate all specs against contract\n"` (for example to `"  aw specs check [path|id6]    # validate one spec or all specs against contract\n"`) and update the `"specs check"` and `"spec check"` descriptions in `COMMAND_HELP` so they state that `aw specs check` accepts an optional file path or `id6` selector (or omits the target to check all specs).
  3. In `.aw/records/specs/README.md`, update `- \`aw specs check [path]\`: validate spec rules fail-closed.` to `- \`aw specs check [path|id6]\`: validate one spec by file path or id6 selector, or validate all specs fail-closed.`.
  4. In `CHANGELOG.md`, add one `- Fixed:` bullet under `## 2.0.0 (pending)` (plain language, zero em or en dashes) stating that `aw specs check` and `aw spec check` now resolve spec `id6` and canonical `id10` selectors instead of falsely reporting `attention.unreadable`, and refuse unmatched or colliding IDs at exit 2.
  - Depends on: E-02
  - Expected outcome: `aw specs check --help`, `aw specs --help`, `.aw/records/specs/README.md`, and `CHANGELOG.md` accurately document path and `id6` selector support with zero em or en dashes and unchanged `args.path` destination.
  - Execution state: performed

### Task group 3: Behavioral tests and validation

- [x] E-04 Add behavioral tests in `tests/test_specs_verbs.py` covering `aw specs check` ID resolution, failure modes, legacy layout parity, and direct-path preservation.
  1. Add a behavioral test class (for example `CheckSelectorResolutionTests`) in `tests/test_specs_verbs.py` that executes `specs.run_check` and `cli.main` against real temporary repositories built with `RecordBuilder` (testing observable outputs, exit codes, and parsed JSON/JSONL records only; never inspecting source code or Abstract Syntax Trees).
  2. Cover all seven behavioral cases:
     a. Valid spec resolved by canonical `id10` (for example `62zek-fof27`), compact/uppercase `id10` (`62ZEKFOF27`), and legacy 6-character `id6` (`sp1020`) exits 0 across human (`all specs conform. 1 specs checked.`), `--agent` (`outcome == "clean"`, `checked == 1`, `findings == 0`), and `--json` (`status == "clean"`, `data["checked"] == 1`, `data["violations"] == 0`) modes, including via the `aw spec check <id6>` alias and when invoked from a subdirectory inside the repository.
     b. Non-conforming spec (for example `Status: frobnicated`) resolved by `id6` exits 1, reports `attention.unknown-status` with a repo-relative location, and does not report `attention.unreadable`.
     c. Unmatched spec ID (both an unknown `id10` and an existing backlog item's `id6` under `.aw/records/backlog/`) exits 2 across human stderr (`no spec matched id6`), `--agent` (`kind == "error"`, `outcome == "cannot-run"`, `verified is False`, `complete is False`, `diagnostics` carrying `rule == "specs.id-not-found"` and `location == <norm_id>`), and `--json` (`status == "cannot-run"`, `verified is False`, `complete is False`, `summary` containing `"no spec matched id6"`), without `"attention.unreadable"`.
     d. Colliding spec ID (two spec files declaring the same `id6`) exits 2 across human stderr (collision message with repo-relative paths and no temporary root prefix), `--agent` (`kind == "error"`, `outcome == "cannot-run"`, `verified is False`, `complete is False`, `diagnostics` carrying `rule == "specs.id-collision"` and repo-relative locations with no temporary root prefix), and `--json` (`status == "cannot-run"`, `verified is False`, `complete is False`, `summary` naming the collision and repo-relative paths with no temporary root prefix).
     e. Nonsurveyable root refusal on ID lookup: `aw specs check <id6> --dir <subdir>` (and inside a directory with no project markers) exits 2 (`cannot-run`, `verified is False`, `complete is False`), while `aw specs check <existing-spec-path> --dir <subdir>` continues to exit 0 (single-file carve-out preserved).
     f. Legacy `.agents/docs/specs/` repository (containing a conformant legacy markdown-bullet spec carrying `- Id: ab12cd`, `- Status: draft`, and `## Workflow history`, with no `.aw/` directory and no retention manifest) resolves the spec by `id6` via `aw specs check ab12cd` at exit 0, while a repository with no specs directory still returns `[]` from `selectors.record_dirs(repo, "specs")`.
     g. Direct path precedence and fallback: an existing file with invalid UTF-8 bytes and a non-existent explicit file path (`missing.spec.md`) still exit 1 with `attention.unreadable`, and an existing file in the current working directory whose name matches a 6-character ID takes precedence over an `id6` lookup.
  - Depends on: E-03
  - Expected outcome: All new and existing tests in `tests/test_specs_verbs.py` pass quickly (well under the 2-second slow-test threshold) across human, `--agent`, and `--json` surfaces.
  - Execution state: performed

- [x] E-05 Run static type checking, live CLI verification against the five specs named in backlog `46jag-zon90`, targeted and full test suites, repository checks, and leak scanning, then commit path-scoped via `aw commit 53vav-rir76 -- <changed paths>`.
  1. Run `python3 -m mypy agent_workflows/selectors.py agent_workflows/specs.py agent_workflows/cli.py`.
  2. Run live CLI verification on current repository specs named in backlog `46jag-zon90`: `aw specs check 62zek-fof27`, `aw specs check 50wuq-buw14`, `aw specs check 52zoy-zeg35`, `aw specs check 76hik-sih74`, `aw specs check 72wad-nit19`, `aw specs check 62zek-fof27 --agent`, `aw spec check 62zek-fof27`, `aw specs check 46jag-zon90`, and `aw specs check 46jag-zon90 --agent` (confirming exit 2 refusal on a backlog ID in both human and `--agent` modes).
  3. Run targeted tests: `python3 -m pytest tests/test_specs_verbs.py tests/test_specs_recursive_read.py tests/test_validator_nonsurveyable_dir.py tests/test_selector_type_containment.py tests/test_agent_checked_count.py tests/test_core_smoke.py`.
  4. Run bare `python3 -m pytest`, `aw check all --agent`, and `aw sanitize --agent`.
  5. Commit all six modified files through `aw commit 53vav-rir76 -- agent_workflows/selectors.py agent_workflows/specs.py agent_workflows/cli.py .aw/records/specs/README.md tests/test_specs_verbs.py CHANGELOG.md`.
  - Depends on: E-04
  - Expected outcome: Static type checks, live CLI checks on all five backlog specs, targeted and full pytest suites, `aw check all --agent`, and `aw sanitize --agent` pass cleanly, and one path-scoped commit lands inside the isolated worktree.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/specs.py::run_check` currently handles any truthy `target = getattr(args, "path", None)` with `paths = [Path(target)]`. Because `Path("62zek-fof27").read_text(encoding="utf-8")` raises `FileNotFoundError` (`OSError`), `run_check` catches it and emits `core.Drift(drift_location(p), "attention.unreadable", "cannot read/decode spec")` at exit 1.
- `agent_workflows/selectors.py::resolve` is the shared selector resolver used by `aw specs set` (via `agent_workflows/status_set.py::match_selector`), `aw find`, `aw show`, and `agent_workflows/ipd_lifecycle.py`. Its `MATCH_ID6` branch normalizes lookups through `agent_workflows/artifact_core.py::normalize_artifact_id_lookup`, which accepts canonical `id10`, compact/case-folded `id10`, and legacy 6-character `id6` tokens while rejecting newlines, non-ASCII characters, malformed hyphens, and paths.
- `agent_workflows/selectors.py::_compute_record_dirs` currently appends `.agents/docs/research` for `record_type == "research"` but omits `.agents/docs/specs` for `record_type == "specs"`, even though `agent_workflows/layout.py::LEGACY_RECORD_SUBPATH_OVERRIDES` declares `"specs": "docs/specs"` and `agent_workflows/specs.py::_spec_files` explicitly reads `.agents/docs/specs`.
- `agent_workflows/command_surface.py` (`CommandDeclaration(command="specs check", ...)`) and `agent_workflows/cli.py` (`p_specs` epilog) already declare `exit_contract=(0, 1, 2)` (0 clean, 1 contract violations, 2 cannot-run/usage error) and `agent_record_kind="result"`.
- `tests/test_validator_nonsurveyable_dir.py::test_control_specs_check_single_file_carve_out` pins that `aw specs check <existing-file-path> --dir <subdir>` checks the file at exit 0 without triggering `nonsurveyable_root_refusal`.
- `tests/test_selector_type_containment.py` pins that `selectors.record_dirs(repo, "specs")` returns `[]` when no specs tree exists in the repository.
- `agent_workflows/specs.py::drift_location` delegates to `agent_workflows/artifact_core.py::repo_relative_posix` so diagnostics never leak machine-local absolute paths (implemented specification `73wub-pof77` Section 8.5).
- `AGENTS.md` prohibits em or en dashes in user-facing prose (`agent_workflows/cli.py` help text, `.aw/records/specs/README.md`, and `CHANGELOG.md`).

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `agent_workflows/specs.py::run_check` and reproduction at HEAD `4c866d63d` (`aw specs check 95mon-hep29` and `--agent`) | Passing a valid spec ID (such as `95mon-hep29`, `62zek-fof27`, `50wuq-buw14`, `52zoy-zeg35`, `76hik-sih74`, or `72wad-nit19`) prints `<id>: attention.unreadable: cannot read/decode spec` at exit 1 because `run_check` wraps `target` in `[Path(target)]` without resolving ID selectors. Checking each of the five backlog specs by full path on HEAD `4c866d63d` exits 0 (`all specs conform. 1 specs checked.`). |
| F-02 | `agent_workflows/selectors.py::_compute_record_dirs` tested on a temporary `.agents/docs/specs` repository | `selectors.record_dirs(repo, "specs")` returns `[]` and `selectors.resolve(repo, "specs", "ab12cd")` returns no matches in an un-migrated `.agents/docs/specs/` repository without a retention manifest, creating a blind spot compared to `agent_workflows/specs.py::_spec_files`. |
| F-03 | `agent_workflows/cli.py` (`p_specs_check`) and `.aw/records/specs/README.md` | Both CLI help (`"A spec file (omit to check all)."`) and `.aw/records/specs/README.md` (`aw specs check [path]`) still describe path-only input. |

## Proposed changes (ordered, validatable)

1. `E-01`: Add `elif record_type == "specs": _add(repo_root / ".agents" / "docs" / "specs")` in `agent_workflows/selectors.py::_compute_record_dirs` for parity with `layout.LEGACY_RECORD_SUBPATH_OVERRIDES["specs"]` and `specs._spec_files`.
2. `E-02`: Update `agent_workflows/specs.py::run_check` to resolve `target` through a helper with precedence `existing file path -> artifact ID (MATCH_ID6) -> non-existent path fallback`, refusing unmatched IDs, colliding IDs, and nonsurveyable ID lookups fail-closed at exit 2 (`cannot-run`) across human, `--agent`, and `--json` modes.
3. `E-03`: Update CLI help in `agent_workflows/cli.py`, the command bullet in `.aw/records/specs/README.md`, and add a `- Fixed:` entry in `CHANGELOG.md` (zero em or en dashes).
4. `E-04`: Add behavioral tests in `tests/test_specs_verbs.py` covering valid IDs (canonical `id10`, compact/uppercase `id10`, legacy 6-character `id6`, `spec` alias, subdirectory invocation), invalid specs by ID, unmatched and foreign-type IDs, colliding IDs, nonsurveyable root refusal vs single-file carve-out, legacy `.agents/docs/specs` parity, and unreadable/missing explicit file paths.
5. `E-05`: Run `mypy`, live CLI verification on the five backlog specs, targeted and full `pytest`, `aw check all --agent`, and `aw sanitize --agent`, then commit path-scoped.

```mermaid
flowchart TD
    START["aw specs check with optional target"] --> HAS_TARGET{"target provided?"}
    HAS_TARGET -->|No| ROOT_ALL{"Surveyable repo root?"}
    ROOT_ALL -->|No| REF_ROOT_ALL["Exit 2: cannot-run (nonsurveyable root)"]
    ROOT_ALL -->|Yes| SCAN_ALL["Validate _spec_files(repo_root)"]
    HAS_TARGET -->|Yes| IS_FILE{"Existing file path (Path or resolve_path_selector)?"}
    IS_FILE -->|Yes| VAL_FILE["Validate resolved_path (single-file carve-out)"]
    IS_FILE -->|No| IS_ID{"Valid artifact ID (normalize_artifact_id_lookup)?"}
    IS_ID -->|No| VAL_MISSING["Validate Path(target) (exit 1 attention.unreadable)"]
    IS_ID -->|Yes| ROOT_ID{"Surveyable repo root?"}
    ROOT_ID -->|No| REF_ROOT_ID["Exit 2: cannot-run (nonsurveyable root)"]
    ROOT_ID -->|Yes| RESOLVE["selectors.resolve(repo_root, specs, norm_id, allow=MATCH_ID6)"]
    RESOLVE -->|"0 matches"| REF_NONE["Exit 2: cannot-run (no spec matched id6)"]
    RESOLVE -->|"1 match"| VAL_MATCH["Validate matched_path (exit 0 clean or exit 1 findings)"]
    RESOLVE -->|">1 matches"| REF_COLL["Exit 2: cannot-run (id6 collision, repo-relative paths)"]
```

## Deferred / out of scope (with reason)

- Expanding `aw specs check` to accept non-ID selector kinds (`setid`, `status`, bare `stem`, or filename `substring`) or multiple positional arguments (`nargs="*"`): backlog item `46jag-zon90` and operator instructions specifically scope this fix to resolving `id6` selectors while preserving single-target or all-specs semantics and keeping `args.path` backward-compatible.
  - Carrier-Declined: Multi-selector or set-wide filtering for `aw specs check` is a distinct feature request not requested by backlog item `46jag-zon90`.
- Adding `id6` selector resolution to `aw specs note` or `aw specs migrate`: neither verb is cited in backlog item `46jag-zon90` (which targets the false `attention.unreadable` failure in `aw specs check`), and changing mutating verbs requires separate mutation-containment tests.
  - Carrier-Declined: Separate scope from backlog item `46jag-zon90`; file a new backlog item if operators request `id6` support on `aw specs note`.
- Updating historical implemented specification `.aw/records/specs/implemented/20260808-awattention-01-73wub-pof77-attention-registry-and-cross-tree-status.spec.md` Section 8.2 (`aw specs check [PATH]`): `73wub-pof77` is already in terminal `implemented` status and documents the original Order 02 CLI signature; keeping it untouched avoids unnecessary edits to an implemented specification.
  - Carrier-Declined: No requirement in `73wub-pof77` forbids `id6` resolution, and user-facing documentation lives in `aw specs check --help` and `.aw/records/specs/README.md`.

## Scope check

- Over-scope: none. Only `agent_workflows/selectors.py`, `agent_workflows/specs.py`, `agent_workflows/cli.py`, `.aw/records/specs/README.md`, `tests/test_specs_verbs.py`, and `CHANGELOG.md` are modified. No changes are made to `aw specs note`, `aw specs migrate`, `agent_workflows/command_surface.py`, or any specification file.
- Under-scope: none for backlog item `46jag-zon90`. Every spec ID format (`id10`, compact/uppercase `id10`, legacy `id6`), output mode (human, `--agent`, `--json`), layout (`.aw/records/specs/`, companion storage, legacy `.agents/docs/specs/`), alias (`aw spec check`), and failure mode (invalid spec, unmatched ID, foreign-type ID, colliding ID, nonsurveyable root, unreadable/missing explicit path) is handled and tested.

## Required tests / validation

- `python3 -m mypy agent_workflows/selectors.py agent_workflows/specs.py agent_workflows/cli.py` (`V-05`).
- Live CLI checks: `aw specs check` on `62zek-fof27`, `50wuq-buw14`, `52zoy-zeg35`, `76hik-sih74`, `72wad-nit19` (human and `--agent`), `aw spec check 62zek-fof27`, and `aw specs check 46jag-zon90` (`V-02`, `V-05`).
- `python3 -m pytest tests/test_specs_verbs.py tests/test_specs_recursive_read.py tests/test_validator_nonsurveyable_dir.py tests/test_selector_type_containment.py tests/test_agent_checked_count.py tests/test_core_smoke.py` (`V-01`, `V-04`, `V-05`).
- Bare `python3 -m pytest`, `aw check all --agent`, and `aw sanitize --agent` (`V-05`).

## Spec / documentation sync

- **Specifications**: none modified (`73wub-pof77` is terminal `implemented`; `46jag-zon90` is a bug-fix backlog item rather than a spec amendment).
- **Documentation sync**: `agent_workflows/cli.py` (`p_specs_check` argument help, `p_specs` epilog, `COMMAND_HELP` entries for `"specs check"` and `"spec check"`), `.aw/records/specs/README.md` (`aw specs check [path|id6]` bullet), and `CHANGELOG.md` (one `- Fixed:` bullet under `## 2.0.0 (pending)`), all with zero em or en dashes.

## Open questions

None open.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff agent_workflows/selectors.py` showing the `elif record_type == "specs":` branch in `_compute_record_dirs` adding `.agents/docs/specs`, plus pasted output of a `python3 -c` verification in a temporary directory confirming `selectors.record_dirs(legacy_repo, "specs")` returns `.agents/docs/specs`, `selectors.resolve(legacy_repo, "specs", "ab12cd", allow=frozenset({selectors.MATCH_ID6}))` returns the legacy spec file, and `selectors.record_dirs(empty_repo, "specs")` returns `[]` (code path: `agent_workflows/selectors.py::_compute_record_dirs` from `E-01`).
  - Observed evidence:
    `git diff agent_workflows/selectors.py`:
    ```diff
    diff --git a/agent_workflows/selectors.py b/agent_workflows/selectors.py
    index a4da8f6f5..15b1fb7d0 100644
    --- a/agent_workflows/selectors.py
    +++ b/agent_workflows/selectors.py
    @@ -395,6 +395,12 @@ def _compute_record_dirs(repo_root_str: str, record_type: str) -> tuple[Path, ..
             # Research-specific legacy nesting: record_producers._LEGACY_RECORD_CLASS_SUBPATHS["research"] == "docs/research"
             # is the authority for the subpath and research_contract.resolve_research_root is the authority that research reads it.
             _add(repo_root / ".agents" / "docs" / "research")
    +    elif record_type == "specs":
    +        # Specs-specific legacy nesting: agent_workflows/layout.py::LEGACY_RECORD_SUBPATH_OVERRIDES["specs"]
    +        # ("docs/specs") is the subpath authority, and agent_workflows/specs.py::_spec_files reads
    +        # .agents/docs/specs so un-migrated legacy repositories without a retention manifest expose
    +        # specs to selector resolution.
    +        _add(repo_root / ".agents" / "docs" / "specs")
         return tuple(out)
    ```
    `python3 -c` temporary-directory verification:
    ```text
    legacy dirs: ['.agents/docs/specs']
    legacy resolve: id6 ['.agents/docs/specs/20260808-legacy-01-ab12cd-sample.spec.md']
    empty dirs: []
    ```
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: paste `git diff agent_workflows/specs.py` confirming `_resolve_check_target` precedence (`existing file path -> MATCH_ID6 -> missing path fallback`), `_emit_check_cannot_run` setting `verified=False, complete=False`, and exit-2 `cannot-run` handling with typed diagnostics (`specs.id-not-found`, `specs.id-collision` using `drift_location`) and nonsurveyable-root refusal; plus pasted actual outputs and exit codes of `aw specs check 62zek-fof27` (`exit 0`, `all specs conform. 1 specs checked.`), `aw specs check 62zek-fof27 --agent` (`exit 0`, `"outcome":"clean"`, `"checked":1`, `"findings":0`), `aw spec check 62zek-fof27` (`exit 0`), `aw specs check 46jag-zon90` (`exit 2`, `no spec matched id6 '46jag-zon90'`, no `attention.unreadable`), and `aw specs check 46jag-zon90 --agent` (`exit 2`, `"outcome":"cannot-run"`, `"verified":false`, `"complete":false`, `"rule":"specs.id-not-found"`) (code path: `agent_workflows/specs.py::run_check` from `E-02`).
  - Observed evidence:
    `git diff agent_workflows/specs.py` (commit `974906d9e0c6b85bdfc4145a54196d9ec944851f`): added `_emit_check_cannot_run` (sets `status="cannot-run"`, `exit_code=EXIT_CANNOT_RUN`, `verified=False`, `complete=False`), `_refuse_if_nonsurveyable`, and `_resolve_check_target` enforcing strict precedence (`Path(target).is_file()` / `selectors.resolve_path_selector` -> `core.normalize_artifact_id_lookup` + `_refuse_if_nonsurveyable` + `selectors.resolve(..., allow=frozenset({selectors.MATCH_ID6}))` with `specs.id-not-found` and `specs.id-collision` diagnostics using `drift_location` -> `[Path(target)]` fallback).
    ```diff
    @@ -971,18 +971,175 @@ def _check_spec_v2_open_questions(
    +def _emit_check_cannot_run(
    +    args: Any,
    +    summary: str,
    +    *,
    +    human_message: Optional[str] = None,
    +    diagnostics: Optional[Sequence[Any]] = None,
    +    next_actions: Optional[Sequence[Any]] = None,
    +) -> int:
    ...
    +        res = CommandResult(
    +            command="specs check",
    +            status="cannot-run",
    +            exit_code=EXIT_CANNOT_RUN,
    +            summary=summary,
    +            diagnostics=list(diagnostics or ()),
    +            next_actions=list(next_actions or ()),
    +            verified=False,
    +            complete=False,
    +        )
    ...
    +def _resolve_check_target(
    +    args: Any, repo_root: Path, target: str
    +) -> tuple[Optional[List[Path]], Optional[int]]:
    ...
    +    if target:
    +        resolved_paths, refusal_rc = _resolve_check_target(args, repo_root, str(target))
    +        if refusal_rc is not None:
    +            return refusal_rc
    +        paths = resolved_paths or []
    +    else:
    +        refusal_rc = _refuse_if_nonsurveyable(args, repo_root)
    +        if refusal_rc is not None:
    +            return refusal_rc
    +        paths = _spec_files(repo_root)
    ```
    Live CLI outputs:
    ```text
    $ aw specs check 62zek-fof27
    aw specs check: all specs conform. 1 specs checked.
    exit=0
    $ aw specs check 62zek-fof27 --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"specs check","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":1,"findings":0,"evidence":["specs"],"next":null}
    exit=0
    $ aw spec check 62zek-fof27
    aw specs check: all specs conform. 1 specs checked.
    exit=0
    $ aw specs check 46jag-zon90
    aw specs check: no spec matched id6 '46jag-zon90'.
    exit=2
    $ aw specs check 46jag-zon90 --agent
    {"schema":"aw.agent/v1","kind":"error","cmd":"specs check","outcome":"cannot-run","exit":2,"verified":false,"complete":false,"findings":1,"findings_by_severity":{"error":1,"warning":0,"info":0},"diagnostics":[{"location":"46jag-zon90","rule":"specs.id-not-found"}],"next":null}
    exit=2
    ```
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: paste `git diff agent_workflows/cli.py .aw/records/specs/README.md CHANGELOG.md` confirming the updated help strings (with positional dest `path` preserved), README bullet, and `- Fixed:` changelog bullet all contain zero em or en dashes, plus pasted output of `aw specs check --help` showing path or `id6` selector wording.
  - Observed evidence:
    `git diff agent_workflows/cli.py .aw/records/specs/README.md CHANGELOG.md`:
    ```diff
    diff --git a/.aw/records/specs/README.md b/.aw/records/specs/README.md
    --- a/.aw/records/specs/README.md
    +++ b/.aw/records/specs/README.md
    @@ -99,7 +99,7 @@
    -- `aw specs check [path]`: validate spec rules fail-closed.
    +- `aw specs check [path|id6]`: validate one spec by file path or id6 selector, or validate all specs fail-closed.
    diff --git a/CHANGELOG.md b/CHANGELOG.md
    --- a/CHANGELOG.md
    +++ b/CHANGELOG.md
    @@ -24,6 +24,7 @@
    +- Fixed: `aw specs check` and `aw spec check` now resolve specification `id6` and canonical `id10` selectors (including compact, uppercase, and legacy `.agents/docs/specs/` layouts) instead of falsely reporting `attention.unreadable`, and refuse unmatched or colliding specification IDs fail-closed at exit 2.
    diff --git a/agent_workflows/cli.py b/agent_workflows/cli.py
    --- a/agent_workflows/cli.py
    +++ b/agent_workflows/cli.py
    @@ -793,8 +793,9 @@ _DESCRIPTIONS = {
         "specs check": (
    -        "Validate one spec (or all specs) against the spec contract (status enum, required "
    -        "sections, gate typing) and fail closed on a violation. CI-friendly."
    +        "Validate one spec (by file path or id6 selector) or all specs (when omitted) "
    +        "against the spec contract (status enum, required sections, gate typing) and fail "
    +        "closed on a violation. CI-friendly."
         ),
    @@ -816,8 +817,9 @@ _DESCRIPTIONS = {
         "spec check": (
    -        "Validate one spec (or all specs) against the spec contract (status enum, required "
    -        "sections, gate typing) and fail closed on a violation. CI-friendly."
    +        "Validate one spec (by file path or id6 selector) or all specs (when omitted) "
    +        "against the spec contract (status enum, required sections, gate typing) and fail "
    +        "closed on a violation. CI-friendly."
         ),
    @@ -9524,7 +9526,7 @@ def _build_parser_impl(_only_cmd: Optional[str] = None) -> argparse.ArgumentPars
    -            "  aw specs check               # validate all specs against contract\n"
    +            "  aw specs check [path|id6]    # validate one spec or all specs against contract\n"
    @@ -9753,7 +9755,10 @@ def _build_parser_impl(_only_cmd: Optional[str] = None) -> argparse.ArgumentPars
         p_specs_check.add_argument(
    -        "path", nargs="?", default=None, help="A spec file (omit to check all)."
    +        "path",
    +        nargs="?",
    +        default=None,
    +        help="Spec file path or id6 selector (omit to check all).",
         )
    ```
    Zero em/en-dash check: `agent_workflows/cli.py: 0 em/en-dash lines`, `.aw/records/specs/README.md: 0 em/en-dash lines`, `CHANGELOG.md: 0 em/en-dash lines`.
    `aw specs check --help`:
    ```text
    usage: agent-workflows specs check [-h] [--no-color | --color]
                                       [--no-interactive | --interactive]
                                       [--no-bell | --bell]
                                       [--title-style {short,medium,long,none}]
                                       [--agent] [--json] [--fields FIELDS]
                                       [--verbose] [--dir DIR]
                                       [path]

    Validate one spec (by file path or id6 selector) or all specs (when omitted)
    against the spec contract (status enum, required sections, gate typing) and
    fail closed on a violation. CI-friendly.

    positional arguments:
      path                  Spec file path or id6 selector (omit to check all).
    ```
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: paste the pass summary of `python3 -m pytest tests/test_specs_verbs.py tests/test_specs_recursive_read.py tests/test_validator_nonsurveyable_dir.py tests/test_selector_type_containment.py tests/test_agent_checked_count.py tests/test_core_smoke.py` (0 failures, 0 unlisted slow tests), proving all new behavioral tests in `tests/test_specs_verbs.py` pass alongside the recursive-read, nonsurveyable-root carve-out, selector containment, checked-count, and smoke test suites.
  - Observed evidence:
    ```text
    ........................................................................ [ 93%]
    .....                                                                    [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    77 passed in 6.79s
    ```
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: paste actual outputs of `python3 -m mypy agent_workflows/selectors.py agent_workflows/specs.py agent_workflows/cli.py` (0 issues), `aw specs check` on all five specs named in backlog `46jag-zon90` (`62zek-fof27`, `50wuq-buw14`, `52zoy-zeg35`, `76hik-sih74`, `72wad-nit19`, each exit 0 and `1 specs checked`), bare `python3 -m pytest` (pass summary), `aw check all --agent` (`"error": 0` and zero findings on `53vav-rir76` or modified files), `aw sanitize --agent` (`outcome: clean`, `findings: 0`), `git status --short`, and the `aw commit 53vav-rir76` commit hash.
  - Observed evidence:
    1. `python3 -m mypy agent_workflows/selectors.py agent_workflows/specs.py agent_workflows/cli.py`:
       `Success: no issues found in 3 source files` (exit 0)
    2. Live CLI checks on all five backlog `46jag-zon90` specs:
       ```text
       $ aw specs check 62zek-fof27 -> aw specs check: all specs conform. 1 specs checked. (exit=0)
       $ aw specs check 50wuq-buw14 -> aw specs check: all specs conform. 1 specs checked. (exit=0)
       $ aw specs check 52zoy-zeg35 -> aw specs check: all specs conform. 1 specs checked. (exit=0)
       $ aw specs check 76hik-sih74 -> aw specs check: all specs conform. 1 specs checked. (exit=0)
       $ aw specs check 72wad-nit19 -> aw specs check: all specs conform. 1 specs checked. (exit=0)
       ```
    3. Full test suite (`aw suite`, running bare `pytest` core tier):
       ```text
       ============================== SLOW TESTS REPORT ===============================
       0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
       3919 passed, 1 skipped, 11 warnings in 78.09s (0:01:18)
       ```
    4. `aw check all --agent`:
       `"findings_by_severity":{"error":0,"warning":1,"info":47}` (zero errors; zero findings on `53vav-rir76` or any of the six modified files; sole pre-existing warning is `.aw/system/layout.json` `check.system-layout-missing`).
    5. `aw sanitize --agent`:
       `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11485,"findings":0,"evidence":["leak-scan"],"next":null}`
    6. `aw commit 53vav-rir76 -- agent_workflows/selectors.py agent_workflows/specs.py agent_workflows/cli.py .aw/records/specs/README.md tests/test_specs_verbs.py CHANGELOG.md`:
       `aw commit: committed 6 path(s): 974906d9e0c6b85bdfc4145a54196d9ec944851f` (`git status --short` clean before recording this evidence).
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`); open questions: none open. Work in an isolated git worktree, never directly on `main`. Scope fence (declared in `.aw/records/meta/53vav-rir76.jsonl`): only the six declared work files (`agent_workflows/selectors.py`, `agent_workflows/specs.py`, `agent_workflows/cli.py`, `.aw/records/specs/README.md`, `tests/test_specs_verbs.py`, `CHANGELOG.md`) plus this plan file; justify any required edit outside `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`. Honesty rule: paste the actual runner output of every command named in `V-01` through `V-05`; never claim a result you did not run. Commit only through `aw commit 53vav-rir76 -- <paths>`; never push. Lifecycle transition: after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass` with pasted evidence, stop in a managed runner lane so the runner runs `aw ipd finalize`; in a hand-run session run `aw ipd finalize 53vav-rir76 --actor <agent/model> --message <summary> --apply` (never use a raw `git mv` to `executed/`).
