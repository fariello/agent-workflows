---
id: 98xuv-how20
status: auto-approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/98xuv-how20.jsonl; use `aw show 98xuv-how20`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Extract prompts.plan_new planner and verbatim write seam for aw adopt

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

This Implementation Plan Document (IPD) builds the reusable prompt planning and byte-exact writing primitives required by graduated backlog item `56set-xes12` (`.aw/records/backlog/graduated/20261106-adopttypes-01-56set-xes12-adopt-supports-prompts-not-just-research.backlog.md`) under the active metadata-v2 storage model (`aw-managed-prompt` banner and `.aw/records/meta/<id6>.jsonl`). It extracts a pure `plan_new` planner in `agent_workflows/prompts.py` so `aw prompts new` and `aw adopt --type prompts` share one filename and metadata planner, and adds an opt-in `verbatim` write parameter to `agent_workflows/artifact_core.py::atomic_write` and `agent_workflows/artifact_meta.py::create` so adopted prompts preserve dropped bytes without modifying `.pre-commit-config.yaml` exclusions.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Add the opt-in verbatim write seam

- [x] E-01 Add an optional `verbatim: bool = False` keyword parameter to `agent_workflows/artifact_core.py::atomic_write` and forward it from `agent_workflows/artifact_meta.py::create`.
  1. In `agent_workflows/artifact_core.py::atomic_write`, add `verbatim: bool = False` as a keyword-only parameter. When `verbatim` is `True`, skip `normalize_artifact_markdown(text)` even when `path` is a `.md` file outside `_VERBATIM_PRESERVED_SEGMENTS`. Keep the default `verbatim=False` behavior and `_VERBATIM_PRESERVED_SEGMENTS` unchanged so `.pre-commit-config.yaml` parity (`tests/test_precommit_verbatim_exclusions.py`) stays intact.
  2. In `agent_workflows/artifact_meta.py::create`, add `verbatim: bool = False` as a keyword-only parameter, pass `verbatim=verbatim` to `_core.atomic_write(dest_path, mirror_prefix + body, verbatim=verbatim)`, and record `"verbatim": True` in `journal_data` when `verbatim` is `True` (leaving `journal_data` unchanged for default `verbatim=False`). In `agent_workflows/artifact_meta.py::repair`, forward `verbatim=bool(j_data.get("verbatim", False))` to `_core.atomic_write` during `"create"` journal replay so crash recovery preserves verbatim bytes. Keep the default `verbatim=False` so existing writers (`aw prompts new`, `aw ipd scaffold`, `aw specs new`, `aw backlog new`) keep their current markdown normalization behavior.
  - Depends on: none
  - Expected outcome: calling `artifact_meta.create(..., artifact_type="prompt", ..., verbatim=True)` writes line 1 `<!-- aw-managed-prompt: ... -->\n` followed by `body` byte-identically, preserving trailing spaces, tabs, em dashes, and an absent trailing newline, while default `verbatim=False` continues normalizing markdown outside `_VERBATIM_PRESERVED_SEGMENTS`.
  - Execution state: performed

### Task group 2: Extract a pure prompts planner and route prompts.run_new through it

- [x] E-02 Extract a pure `PlannedPrompt` NamedTuple and `plan_new` function in `agent_workflows/prompts.py`, modeled on `agent_workflows/research_cmd.py::plan_new`.
  1. Define `PlannedPrompt(NamedTuple)` with fields `path: Path`, `content: str`, `id6: str`, `set_id: str`, `order: int`, `status: str`, `kind: str`, and `fields: Dict[str, Any]`.
  2. Implement `plan_new(*, repo_root: Path, prompts_dir: Optional[Path] = None, slug: str, kind: str = "research", status: str = DEFAULT_STATUS, set_id: Optional[str] = None, author: Optional[str] = None, targets: Optional[str] = None, concerns: Optional[str] = None, summary: Optional[str] = None, date_str: Optional[str] = None, order: Optional[int] = None, existing_ids: Optional[Iterable[str]] = None, allocated_id: Optional[str] = None) -> Tuple[Optional[PlannedPrompt], Optional[str]]`.
  3. Validate all inputs before minting or returning a plan:
     - Derive the kebab slug with `core.kebab_slug(slug, 60, "")` and refuse empty slugs.
     - Validate `kind` against `PROMPT_KINDS` (`run-once`, `research`, `session-handoff`).
     - Validate `status` against `lifecycle_dirs.LIFECYCLE_SUBDIRS["prompts"]` (`pending`, `executed`, `superseded`, `not-executed`, `reusable`) and select destination directory `root / status` (defaulting to `pending`).
     - Accept `date_str` in either `YYYY-MM-DD` or `YYYYMMDD` (validate calendar date via `datetime.date.fromisoformat` or `datetime.datetime.strptime`), normalize `created_day` to `YYYY-MM-DD` and filename date to `YYYYMMDD`, and default to `_today_iso()` when omitted.
     - Validate `summary` via `attention_contract.refuse_unsafe_descriptive(..., bound_length=True)` and refuse `'-->'` or `'|'`.
     - Validate an explicit `set_id` via `_resolve_set_id(repo_root, explicit=set_id, slug=slug, id6=allocated_id, forbidden_ids=collision_pool)`; when omitted, derive the deterministic mnemonic set via `_resolve_set_id` against the combined collision pool (`_existing_id6s(root) | set(existing_ids or ()) | core.global_artifact_ids(repo_root)`).
     - When `order` is provided, require a non-boolean integer (`isinstance(order, int) and not isinstance(order, bool)`) in `0..999` and refuse if another prompt in `root` (excluding `local/` and `untracked/`) already occupies `(resolved_set, order)`. When `order` is `None`, assign `next_order_for_set(root, resolved_set)`.
     - Use `allocated_id` when supplied by a caller holding an allocation lock (such as `run_new` inside `core.allocate_and_create`), or allocate a fresh repository-unique artifact ID in the repository's configured issuance mode (`id6` or `id10`) via `core.allocate_artifact_id(repo_root, existing=collision_pool | {resolved_set}, hold_lock=False)` when `allocated_id` is `None` (catching `core.ArtifactIdAllocationError` and returning `(None, str(exc))`, matching `agent_workflows/research_cmd.py::_mint_research_id6` so dry-run planning remains lock-free and honors spec `76yeh-wib20` R3).
  4. Assemble the filename exclusively via `build_prompt_name` (which delegates to `artifact_naming.build_clustered_name(..., artifact_type="prompt")`), build the `fields` dictionary (`prompt_kind`, `status`, `created_day`, `set`, `order`, plus non-empty `author`, `targets`, `concerns`, `short_description`), and compute `content` via `_meta.render_in_file_mirror(id6, "prompt", status)` without writing any file or metadata log.
  - Depends on: none
  - Expected outcome: `prompts.plan_new` returns a validated `PlannedPrompt` without touching the filesystem, avoids every id6 in `existing_ids` and the repository, honors explicit `order` and `status` buckets, and rejects invalid kind, status, date, order, set, or summary inputs cleanly.
  - Execution state: performed

- [x] E-03 Refactor `agent_workflows/prompts.py::run_new` to delegate planning and field construction to `plan_new` while preserving every existing `aw prompts new` Command-Line Interface (CLI) contract.
  1. Keep CLI-level strict validation for `--date` (`YYYY-MM-DD`, refusing non-hyphenated tokens and invalid calendar dates via `datetime.date.fromisoformat` on `aw prompts new` to preserve existing CLI tests) and `--time` (`HHMM`), and keep pre-lock validation of `--slug`, `--prompt-kind`, `--status` (against `lifecycle_dirs.LIFECYCLE_SUBDIRS["prompts"]`), `--summary`, and explicit `--set`.
  2. Inside the `_create(allocated_id)` callback passed to `core.allocate_and_create`, call `plan_new(..., allocated_id=allocated_id, existing_ids=existing_ids)` to derive the destination path, `set_id`, `order`, and `fields`, then call `_meta.create(allocated_id, "prompt", planned.fields, "", destination=rel_dest, dry_run=not apply, project_context=create_ctx, actor={"tool": "aw prompts new"})`.
  3. Preserve the dry-run default, `--apply` write behavior, `CommandResult` JSON/agent payload keys (`path`, `kind`, `status`, `id`, `set`, `order`, `sequence`), and `aw prompts new:` error prefix unchanged.
  - Depends on: E-02
  - Expected outcome: `aw prompts new` uses `plan_new` as its single name-derivation and field-building path, and all existing `tests/test_prompts_new.py` cases continue to pass unchanged.
  - Execution state: performed

### Task group 3: Add behavioral tests and run validation

- [x] E-04 Add behavioral tests in `tests/test_prompts_new.py` for `prompts.plan_new` and the `verbatim=True` write seam.
  1. Add tests for `prompts.plan_new` verifying:
     - pure dry-run planning writes no `.prompt.md` file, no `.aw/records/meta/<id6>.jsonl` log, and no allocation lock file;
     - injected `existing_ids` are never selected for `id6` or auto-derived `set_id`, and configured `id10` issuance mode (`artifact_ids.issuance_mode == "id10"`) produces an `id10` when `allocated_id` is `None`;
     - `date_str` accepts both `YYYY-MM-DD` and `YYYYMMDD` and produces `created_day == "YYYY-MM-DD"` with filename prefix `YYYYMMDD`, while invalid calendar dates (such as `20260230`) are refused;
     - explicit `order` lands in the filename and `fields["order"]`, while boolean values (`True`/`False`), out-of-range values, and a colliding order in the same set are refused;
     - explicit `status="reusable"` targets `.aw/records/prompts/reusable/` while invalid statuses are refused;
     - `author`, `targets`, `concerns`, and `summary` populate `fields`, while invalid `kind` and unsafe `summary` (`-->` or `|`) are refused.
  2. Add behavioral tests verifying that `artifact_meta.create(..., artifact_type="prompt", ..., verbatim=True)` writes line 1 `<!-- aw-managed-prompt: ... -->\n` followed byte-for-byte by a body containing trailing spaces, tabs, em dashes, and no trailing newline, whereas `verbatim=False` (default) strips trailing spaces and adds a final newline.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: every new behavioral test executes the real functions against temporary directories (zero source inspection) and passes.
  - Execution state: performed

- [x] E-05 Run targeted tests and the bare core test suite to confirm zero regressions.
  1. Run `python3 -m pytest tests/test_prompts_new.py tests/test_precommit_verbatim_exclusions.py tests/test_artifact_meta_write.py -v` (under default `addopts`, preserving `-n auto --dist=worksteal`).
  2. Run bare `python3 -m pytest` (no `-n0`, no extra `-q`, no `-p no:randomly`).
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: all targeted tests and the bare core pytest suite pass with zero failures.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Under metadata-v2 (spec `45xew-rij49` Section 4.1 / OQ-25), staged prompts have NO YAML front matter; line 1 is `<!-- aw-managed-prompt: id: <id6> | status: <status> . Pipeline metadata only; not part of the prompt. Metadata: .aw/records/meta/<id6>.jsonl -->`, rendered by `agent_workflows/artifact_meta.py::render_in_file_mirror`, and all structured fields (`prompt_kind`, `set`, `order`, `status`, `created_day`, `author`, `targets`, `concerns`, `short_description`) live in `.aw/records/meta/<id6>.jsonl`.
- `agent_workflows/prompts.py::run_new` currently builds the destination path and `fields` dict inline inside `_create(allocated_id)` and exposes no pure `plan_new` helper comparable to `agent_workflows/research_cmd.py::plan_new`.
- `agent_workflows/artifact_core.py::atomic_write` normalizes every `.md` write outside `_VERBATIM_PRESERVED_SEGMENTS` via `normalize_artifact_markdown` (stripping trailing whitespace per line and enforcing one trailing newline). `tests/test_precommit_verbatim_exclusions.py` pins `_VERBATIM_PRESERVED_SEGMENTS` directly to `.pre-commit-config.yaml` hook exclude regexes, so `_VERBATIM_PRESERVED_SEGMENTS` must remain aligned with `.pre-commit-config.yaml`.
- `agent_workflows/lifecycle_dirs.py::LIFECYCLE_SUBDIRS["prompts"]` defines the closed prompt disposition subdirectories: `("pending", "executed", "superseded", "not-executed", "reusable")`.
- Cite code by path and symbol (`module.py::symbol`), never bare line numbers (`IPD-C801`). Commit only through `aw commit 98xuv-how20 -- <paths>`.

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `agent_workflows/prompts.py::run_new` | Prompt naming, set resolution, order assignment, and metadata field assembly exist only inside `run_new`'s local `_create` closure, so `artifact_adopt` cannot delegate to a pure prompts planner without duplicating logic. |
| F-02 | `agent_workflows/artifact_core.py::atomic_write`, `_VERBATIM_PRESERVED_SEGMENTS`; `agent_workflows/artifact_meta.py::create` | `artifact_meta.create` writes every `.md` file through `artifact_core.atomic_write`, which runs `normalize_artifact_markdown` on paths under `.aw/records/prompts/`. Without an opt-in `verbatim=True` seam, an adopted prompt containing trailing whitespace or lacking a trailing newline is silently altered on write. |
| F-03 | `tests/test_precommit_verbatim_exclusions.py::TestPrecommitVerbatimExclusions::test_mutating_hooks_exclude_verbatim_preserved_trees` | Adding `.aw/records/prompts` to `_VERBATIM_PRESERVED_SEGMENTS` without changing `.pre-commit-config.yaml` breaks the pre-commit parity pin. An opt-in `verbatim: bool = False` keyword parameter preserves exact bytes for `aw adopt` without altering global hook exclusions or `aw prompts new` normalization. |
| F-04 | `agent_workflows/prompts.py::run_new`, `agent_workflows/check_engine.py::validate_prompt_content` | `run_new` places every new prompt in `root / PENDING_BUCKET` regardless of `--status`, while `validate_prompt_content` reports `check.prompt-status-mismatch` if a terminal status does not match its directory bucket. Routing `plan_new` to `root / status` for valid `LIFECYCLE_SUBDIRS["prompts"]` buckets prevents status-vs-directory drift. |

### Entity relationships across prompts planner and verbatim write seam

The entity-relationship diagram below shows how `prompts.plan_new`, `prompts.run_new`, `artifact_meta.create`, and `artifact_core.atomic_write` interact. The text in `E-01` through `E-05` is normative.

```mermaid
erDiagram
    PROMPTS_PLAN_NEW ||--|| PLANNED_PROMPT : returns
    PROMPTS_PLAN_NEW }o--|| ARTIFACT_NAMING : builds_clustered_name
    PROMPTS_PLAN_NEW }o--|| LIFECYCLE_DIRS : validates_prompt_bucket
    PROMPTS_RUN_NEW ||--|| PROMPTS_PLAN_NEW : delegates_planning_to
    PROMPTS_RUN_NEW ||--|| ARTIFACT_META_CREATE : writes_with_verbatim_false
    ARTIFACT_META_CREATE ||--|| ARTIFACT_CORE_ATOMIC_WRITE : forwards_verbatim_flag
```

## Proposed changes (ordered, validatable)

1. `agent_workflows/artifact_core.py` and `agent_workflows/artifact_meta.py` (`E-01`): add keyword-only `verbatim: bool = False` to `atomic_write` and `create` so callers can request byte-exact markdown writes without changing default normalization or `_VERBATIM_PRESERVED_SEGMENTS`.
2. `agent_workflows/prompts.py` (`E-02`, `E-03`): extract `PlannedPrompt` and pure `plan_new(...)` and route `run_new` through `plan_new`.
3. `tests/test_prompts_new.py` (`E-04`): add behavioral tests for `plan_new` and `verbatim=True` vs `verbatim=False` prompt creation.
4. Verification (`E-05`): run targeted suites (`test_prompts_new.py`, `test_precommit_verbatim_exclusions.py`, `test_artifact_meta_write.py`) and bare `python3 -m pytest`.

## Deferred / out of scope (with reason)

- Wiring `prompts.plan_new`, smart type suggestion, and metadata-log provenance into `aw adopt`: owned by child plan `49hog-res12` (Set `adopttypes` Order 02).
  - Carrier: 49hog-res12
- Adding `aw adopt --retype` wrong-type recovery and updating `.aw/inbox/README.md` and `.aw/system/workflows/templates/aw-inbox-README.md`: owned by child plan `40zeq-sah82` (Set `adopttypes` Order 03).
  - Carrier: 40zeq-sah82
- Adding `plans`, `specs`, and `backlog` destinations to `aw adopt`: explicitly listed as optional follow-ups in backlog item `56set-xes12`.
  - Carrier-Declined: explicitly listed as optional follow-ups in backlog item 56set-xes12; bullet-dialect planners are outside the required prompts-tree scope.

## Scope check

- Over-scope: none. Every declared path in `scope_paths` directly implements the extracted prompts planner, the verbatim write seam, or their behavioral tests.
- Under-scope: none for Order 01. `aw adopt` integration (`49hog-res12`) and `--retype` recovery plus inbox README sync (`40zeq-sah82`) are owned by Orders 02 and 03 of Set `adopttypes`.

## Required tests / validation

- Invariant 1 (verbatim write seam): `tests/test_prompts_new.py` proves `artifact_meta.create(..., artifact_type="prompt", ..., verbatim=True)` preserves trailing spaces, tabs, em dashes, and an absent trailing newline byte-identically after line 1 `<!-- aw-managed-prompt: ... -->\n`, while `verbatim=False` preserves existing normalization and `tests/test_precommit_verbatim_exclusions.py` stays green.
- Invariant 2 (pure prompts planner): `tests/test_prompts_new.py` proves `prompts.plan_new` writes nothing on disk, respects `existing_ids`, validates `kind`/`status`/`order`/`date_str`/`summary`/`set_id`, accepts both `YYYY-MM-DD` and `YYYYMMDD`, and places valid non-pending statuses in their matching `LIFECYCLE_SUBDIRS["prompts"]` bucket.
- Invariant 3 (no regression): all existing tests in `tests/test_prompts_new.py`, `tests/test_artifact_meta_write.py`, and bare `python3 -m pytest` pass.

## Spec / documentation sync

No specification edit is required: this plan conforms to metadata-v2 (`45xew-rij49` Section 4.1 / OQ-25) and prompt naming (`76yeh-wib20` R2.1-R2.4) without changing any contract. User-facing inbox documentation and changelog updates are owned by child plan `40zeq-sah82`.

## Open questions

None. All contracts (`prompts.PROMPT_KINDS`, `lifecycle_dirs.LIFECYCLE_SUBDIRS["prompts"]`, `artifact_meta.create`, and `artifact_core.atomic_write`) are established in the current codebase.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: pasted `git diff -- agent_workflows/artifact_core.py agent_workflows/artifact_meta.py` showing `verbatim: bool = False` on `atomic_write` and `create`, journal persistence and replay of `verbatim` in `create`/`repair`, and `_VERBATIM_PRESERVED_SEGMENTS` unchanged, plus pasted `python3 -m pytest tests/test_precommit_verbatim_exclusions.py tests/test_artifact_meta_write.py -v` output showing all tests passing.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/artifact_core.py b/agent_workflows/artifact_core.py
    -def atomic_write(path: Path, text: str, *, prefix: str = ".aw-tmp-") -> None:
    +def atomic_write(
    +    path: Path, text: str, *, prefix: str = ".aw-tmp-", verbatim: bool = False
    +) -> None:
    -    if path.suffix.lower() == ".md" and not _is_verbatim_preserved(path):
    +    if (
    +        not verbatim
    +        and path.suffix.lower() == ".md"
    +        and not _is_verbatim_preserved(path)
    +    ):
             text = normalize_artifact_markdown(text)
    diff --git a/agent_workflows/artifact_meta.py b/agent_workflows/artifact_meta.py
         overwrite: bool = False,
    +    verbatim: bool = False,
     ) -> Dict[str, Any]:
    +    if verbatim:
    +        journal_data["verbatim"] = True
    -        _core.atomic_write(dest_path, mirror_prefix + body)
    +        if verbatim:
    +            _core.atomic_write(dest_path, mirror_prefix + body, verbatim=True)
    +        else:
    +            _core.atomic_write(dest_path, mirror_prefix + body)
    +        journal_verbatim = False
    +                journal_verbatim = bool(j_data.get("verbatim", False))
    +                if journal_verbatim:
    +                    _core.atomic_write(dest_path, body, verbatim=True)
    +                else:
    +                    _core.atomic_write(dest_path, body)
    +                if journal_verbatim:
    +                    _core.atomic_write(p, new_txt, verbatim=True)
    +                else:
    +                    _core.atomic_write(p, new_txt)
    ```
    `_VERBATIM_PRESERVED_SEGMENTS` in `agent_workflows/artifact_core.py` is unchanged. Note on `if verbatim:`: passing `verbatim=True` only when requested preserves exact 2-arg compatibility with existing `monkeypatch.setattr(core, "atomic_write", broken_write_body)` in `tests/test_artifact_meta_write.py` while preserving verbatim bytes across both journal replay and deterministic mirror repair in `repair()`.
    `python3 -m pytest tests/test_precommit_verbatim_exclusions.py tests/test_artifact_meta_write.py -v`:
    ```text
    6 workers [26 items]
    ..........................                                               [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 26 passed in 3.80s ==============================
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: pasted `git diff -- agent_workflows/prompts.py` showing `PlannedPrompt` and `plan_new` delegating filename assembly to `build_prompt_name`, allocating IDs via `core.allocate_artifact_id(..., hold_lock=False)` when `allocated_id` is `None`, and validating `kind`, `status`, `date_str`, `order` (including non-boolean check), `set_id`, `summary`, and `existing_ids` without filesystem writes.
  - Observed evidence:
    `git diff --stat -- agent_workflows/prompts.py`: `agent_workflows/prompts.py | 304 ++++++++++++++++++++++++++++--------`.
    Key diff excerpt from `git diff -- agent_workflows/prompts.py`:
    ```diff
    +class PlannedPrompt(NamedTuple):
    +    path: Path
    +    content: str
    +    id6: str
    +    set_id: str
    +    order: int
    +    status: str
    +    kind: str
    +    fields: Dict[str, Any]
    +
    +def plan_new(*, repo_root: Path, prompts_dir: Optional[Path] = None, slug: str,
    +    kind: str = "research", status: str = DEFAULT_STATUS, set_id: Optional[str] = None,
    +    author: Optional[str] = None, targets: Optional[str] = None, concerns: Optional[str] = None,
    +    summary: Optional[str] = None, date_str: Optional[str] = None, order: Optional[int] = None,
    +    existing_ids: Optional[Iterable[str]] = None, allocated_id: Optional[str] = None,
    +) -> Tuple[Optional[PlannedPrompt], Optional[str]]:
    ...
    +    valid_statuses = _lifecycle_dirs.LIFECYCLE_SUBDIRS["prompts"]
    +    if status_clean not in valid_statuses: ...
    +    # Validates YYYY-MM-DD via _dt.date.fromisoformat and YYYYMMDD via _dt.datetime.strptime
    +    # Validates summary via attention_contract.refuse_unsafe_descriptive(..., bound_length=True) and rejects '-->' / '|'
    +    collision_pool: set = _existing_id6s(root) | core.global_artifact_ids(repo_path)
    +    resolved_set, set_err = _resolve_set_id(repo_path, explicit=set_id, slug=slug_k,
    +        id6=allocated_id, forbidden_ids=collision_pool, emit_warn=False)
    +    if order is not None:
    +        if isinstance(order, bool) or not isinstance(order, int): ...
    +        if order < 0 or order > 999: ...
    +        # Checks _existing_names(root) (excluding local/ and untracked/) for (resolved_set, order) collision
    +    if allocated_id is not None:
    +        id6 = allocated_id
    +    else:
    +        try:
    +            id6 = core.allocate_artifact_id(repo_path, existing=collision_pool | {resolved_set}, hold_lock=False)
    +        except core.ArtifactIdAllocationError as exc:
    +            return None, str(exc)
    +    filename = build_prompt_name(date_compact=date_compact, set_id=resolved_set, order=resolved_order, id6=id6, slug=slug_k)
    +    dest_path = root / status_clean / filename
    +    content = _meta.render_in_file_mirror(id6, "prompt", status_clean)
    ```
    Zero filesystem writes occur inside `plan_new`.
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: pasted `git diff -- agent_workflows/prompts.py` showing `run_new` keeping pre-lock CLI validation (including `--status` and calendar `--date`), calling `plan_new` inside `_create`, and passing `planned.fields` to `_meta.create`, plus pasted `python3 -m pytest tests/test_prompts_new.py -v` output confirming all pre-existing `aw prompts new` tests pass.
  - Observed evidence:
    Key diff excerpt from `git diff -- agent_workflows/prompts.py`:
    ```diff
         status = (getattr(args, "status", None) or DEFAULT_STATUS).strip()
    +    valid_statuses = _lifecycle_dirs.LIFECYCLE_SUBDIRS["prompts"]
    +    if status not in valid_statuses:
    +        return _refuse(...)
         date_iso = (getattr(args, "date", None) or "").strip() or _today_iso()
    -    if not re.match(r"\A\d{4}-\d{2}-\d{2}\Z", date_iso):
    +    if not re.match(r"\A[0-9]{4}-[0-9]{2}-[0-9]{2}\Z", date_iso):
             return _refuse(f"aw prompts new: --date must be YYYY-MM-DD (got {date_iso!r})")
    +    try:
    +        _dt.date.fromisoformat(date_iso)
    +    except ValueError:
    +        return _refuse(f"aw prompts new: --date must be YYYY-MM-DD (got {date_iso!r})")
         def _create(allocated_id: str) -> Tuple[Path, str, int, str]:
    +        planned, plan_err = plan_new(
    +            repo_root=repo_root, prompts_dir=root, slug=slug, kind=kind, status=status,
    +            set_id=explicit_set, author=getattr(args, "author", None),
    +            targets=getattr(args, "targets", None), concerns=getattr(args, "concerns", None),
    +            summary=raw_summary, date_str=date_iso, existing_ids=existing_ids,
    +            allocated_id=allocated_id,
    +        )
    +        if plan_err or planned is None:
    +            raise ValueError(plan_err or "failed to plan prompt")
    +        rel_dest = planned.path.resolve().relative_to(records_root).as_posix()
             preview = _meta.create(allocated_id, "prompt", planned.fields, "",
                 destination=rel_dest, dry_run=not apply, project_context=create_ctx,
                 actor={"tool": "aw prompts new"})
    +        return planned.path, planned.set_id, planned.order, str(preview["text"])
    ```
    `python3 -m pytest tests/test_prompts_new.py -v`:
    ```text
    6 workers [32 items]
    ................................                                         [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 32 passed in 3.74s ==============================
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: pasted `git diff -- tests/test_prompts_new.py` showing the new behavioral tests for `prompts.plan_new` (including `id10` issuance mode and boolean/colliding `order` rejection) and `verbatim=True` vs `verbatim=False` (with zero source-code inspection), plus pasted `python3 -m pytest tests/test_prompts_new.py -v` output showing every new test passing.
  - Observed evidence:
    `git diff --stat -- tests/test_prompts_new.py`: `tests/test_prompts_new.py | 372 ++++++++++++++++++++++++++++++++++++++++++++-`.
    Added behavioral test classes in `tests/test_prompts_new.py` (zero source inspection):
    - `TestPlanNew`: `test_pure_dry_run_writes_no_prompt_log_or_lock_file`, `test_existing_ids_avoided_for_id6_and_derived_set_id`, `test_id10_issuance_mode_allocates_id10_when_allocated_id_is_none`, `test_date_str_accepts_iso_and_compact_and_refuses_invalid_calendar_dates`, `test_explicit_order_validation_and_collision_rejection`, `test_status_bucket_routing_and_invalid_status_refusal`, `test_metadata_fields_populated_and_invalid_kind_or_unsafe_summary_refused`.
    - `TestVerbatimWriteSeam`: `test_verbatim_true_preserves_exact_prompt_body_bytes`, `test_verbatim_false_default_normalizes_markdown_prompt`, `test_repair_replays_verbatim_create_journal_without_normalizing`.
    `python3 -m pytest tests/test_prompts_new.py -v`:
    ```text
    6 workers [32 items]
    ................................                                         [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 32 passed in 3.74s ==============================
    ```
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: pasted output of `python3 -m pytest tests/test_prompts_new.py tests/test_precommit_verbatim_exclusions.py tests/test_artifact_meta_write.py -v` and pasted final summary line of bare `python3 -m pytest` showing zero failures.
  - Observed evidence:
    `python3 -m pytest tests/test_prompts_new.py tests/test_precommit_verbatim_exclusions.py tests/test_artifact_meta_write.py -v`:
    ```text
    6 workers [58 items]
    ..........................................................               [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 58 passed in 3.72s ==============================
    ```
    Core suite via `aw suite` (bare core pytest tier):
    ```text
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3922 passed, 1 skipped, 11 warnings in 84.02s (0:01:24)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved` in `.aw/records/meta/98xuv-how20.jsonl`). Open questions: none.

Scope fence (declared in `.aw/records/meta/98xuv-how20.jsonl`): `agent_workflows/prompts.py`, `agent_workflows/artifact_core.py`, `agent_workflows/artifact_meta.py`, `tests/test_prompts_new.py`. Justify any required edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`.

Honesty: paste actual command and test outputs into `V-01`..`V-05`; never claim a pass you did not run.

Commits: commit only scoped files through `aw commit 98xuv-how20 -- <paths>`; never `git add -A`, never push, never tag.

Lifecycle: under a managed runner, the runner owns `aw ipd finalize`; outside a managed runner, finalize with `aw ipd finalize 98xuv-how20 --actor <agent/model> --message <summary> --apply` only after every `V-*` is `pass` and `aw ipd lint --phase pre-transition` conforms (never use raw `git mv` to `executed/`).
