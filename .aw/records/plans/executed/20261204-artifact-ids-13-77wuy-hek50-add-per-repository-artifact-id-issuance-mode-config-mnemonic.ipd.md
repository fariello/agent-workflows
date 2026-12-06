---
id: 77wuy-hek50
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/77wuy-hek50.jsonl; use `aw show 77wuy-hek50`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add per-repository artifact ID issuance mode config, mnemonic cutover, and lock-guarded allocator

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

New artifacts still mint six-character base36 IDs (`[0-9a-z]{6}`) without a repository-scoped lock spanning candidate selection and record creation, `.aw/config/project.json` has no issuance mode policy or `mnemonic_setid` cutover boundary to gate the current `MNCuVCu-CuVCuMN` artifact ID format (where `M` is an ASCII digit in `1-9`, `N` is an ASCII digit in `0-9`, `Cu` is a lowercase ASCII consonant excluding `l` (`bcdfghjkmnpqrstvwxyz`), and `V` is a lowercase ASCII vowel (`aeiou`), for example `43bim-tox82`, spec `76yeh-wib20` R1), and `artifact_naming.py` has no pure mnemonic `<setid>` validator or deterministic derivation helper (spec `76yeh-wib20` R2, R3, R4.2).

## Scope

Implement the committed `.aw/config/project.json` issuance mode policy (`artifact_ids.issuance_mode`: `id6` default, `id10` opt-in), `"mnemonic_setid"` cutover registration, and repo-aware `validate_setid_for_authoring` wrapper in `agent_workflows/config.py`; uniform cryptographically secure pseudorandom number generator (CSPRNG) `generate_id10`, checkout control-root `artifact_allocation_lock`, `allocate_artifact_id`, and lock-spanning `allocate_and_create` in `agent_workflows/artifact_core.py`; and pure mnemonic `<setid>` syntax validation, conflict checking, deterministic derivation, and pre-cutover grandfathering helpers in `agent_workflows/artifact_naming.py`, with behavioral core tests in `tests/test_artifact_id_allocator.py` (4 work files). Replaces the config/allocator/helper half of superseded `57wuc-fon53` (`03a1`). EXCLUDES spec/backlog/IPD-scaffold creator wiring (`51sup-roz29`), remaining five minting modules and `check.setid-mnemonic` (`70xom-bav38`), and opt-in migration/docs sync (`79soz-mad25`).

## Goal

Provide the portable per-repository issuance gate (defaulting safely to `id6`), cross-worktree lock-guarded `MNCuVCu-CuVCuMN` allocator without TOCTOU races or orphaned reservations, and pure mnemonic `<setid>` validation/derivation helpers needed by all artifact creators (spec `76yeh-wib20` R2.1-R2.6, R3.1-R3.5, R4.2, AC-4, AC-5).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Issuance gate config, lock-guarded allocator, and pure mnemonic set-ID helpers

- [x] E-01 Add pure mnemonic `<setid>` syntax validation, conflict checking, deterministic derivation, and pre-cutover grandfathering helpers in `agent_workflows/artifact_naming.py` (spec `76yeh-wib20` R2.1-R2.6, AC-4):
  - Keep `agent_workflows/artifact_naming.py` pure (importing only `artifact_core`, never `config` or filesystem loaders).
  - Define `MNEMONIC_SETID_RE = re.compile(r"\A[a-z](?:[a-z0-9]|-(?=[a-z0-9]))*\Z", re.ASCII)` and `is_valid_mnemonic_set_id(set_id: str) -> bool` (requiring `isinstance(set_id, str)`, `MNEMONIC_SETID_RE.match(set_id)`, and `not _core.is_valid_id10(set_id)`). Preserve acceptance of valid short letter-first set IDs (including single-character legacy test tokens like `"s"`), while enforcing length thresholds (`<= warn_len` preferred, `warn_len+1..max_len` warn, `> max_len` refuse with zero-margin `> 24` matching `SetidPolicy`).
  - Implement `validate_mnemonic_set_id(set_id: str, *, own_id: Optional[str] = None, existing_artifact_ids: Optional[Iterable[str]] = None, warn_len: int = 14, max_len: int = 24, verb: str = "") -> Tuple[Optional[str], Optional[str]]`: do NOT `.strip()` `set_id` before validation so leading/trailing whitespace and newlines are refused; return `(error, None)` when `set_id` fails `MNEMONIC_SETID_RE` (for example digit-leading, uppercase, leading/trailing/doubled hyphens, control characters, non-ASCII, trailing newline), exceeds `max_len`, matches `_core.is_valid_id10`, equals `own_id` (compared against normalized lowercase `own_id`), or appears in `existing_artifact_ids`; return `(None, warning)` when `warn_len < len(set_id) <= max_len`; otherwise return `(None, None)`. Prefix non-empty messages with `f"{verb}: "` when `verb` is provided.
  - Implement deterministic `derive_mnemonic_set_id(slug_or_title: str, *, max_len: int = 14, default: str = "set", forbidden_ids: Optional[Iterable[str]] = None) -> str`: normalize via `artifact_core.kebab`, strip leading non-`[a-z]` characters (`re.sub(r"\A[^a-z]+", "", kebab_val)` so both `"2026-migration"` and `"2026migration"` become letter-first `"migration"`), fit within `max_len` preferring whole hyphen-separated words when the leading word fits and trimming trailing hyphens, fall back to `default` whenever fewer than 2 characters remain (targeting 2 to 14 characters per spec `76yeh-wib20` R2.2), and disambiguate ANY candidate (derived or `default`) that appears in lowercase-normalized `forbidden_ids` or matches `_core.is_valid_id10` by appending `-1`, `-2`, ... with the base clamped to `max_len - len(suffix)` and `.rstrip("-")` so the return value always satisfies `MNEMONIC_SETID_RE`, stays `<= max_len`, and never matches `forbidden_ids` or `is_valid_id10`.
  - Provide pure `is_grandfathered_legacy_setid(set_id: str, artifact_date: Optional[str], cutover_date: Optional[str]) -> bool`: reject non-kebab/unsafe strings (`\A[a-z0-9]+(?:-[a-z0-9]+)*\Z`, `re.ASCII`) as `False`; normalize ISO (`YYYY-MM-DD`) and compact (`YYYYMMDD`) dates to compact 8-digit `YYYYMMDD`; fail open (`True`) when `cutover_date` is `None` or `artifact_date` is `None`/unparseable (matching `config.SetidPolicy.applies_to_artifact_date`); and return `True` when `artifact_date < cutover_date` for pre-cutover legacy six-character ID-shaped (`_core.is_valid_id6`) or digit-leading (`set_id[0].isdigit()`) kebab `<setid>` values (spec `76yeh-wib20` R2.6).
  - Depends on: none
  - Expected outcome: `artifact_naming.py` enforces letter-first mnemonic syntax syntactically disjoint from `MNCuVCu-CuVCuMN` IDs, deterministically derives 2-to-14-char mnemonics even from digit-leading or colliding titles, and grandfathers pre-cutover legacy six-character and digit-leading kebab set IDs without exempting unsafe strings.
  - Execution state: performed

- [x] E-02 Add per-repository issuance mode policy, `mnemonic_setid` cutover registration, and shared authoring validator in `agent_workflows/config.py` (spec `76yeh-wib20` R2.1-R2.6, R4.2, R6.2):
  - Add committed portable project policy helpers for `.aw/config/project.json` under `ARTIFACT_IDS_POLICY_KEY = "artifact_ids"` (`ARTIFACT_ID_ISSUANCE_MODES = ("id6", "id10")`, `ARTIFACT_ID_ISSUANCE_MODE_DEFAULT = "id6"`), exposing `get_artifact_id_issuance_mode(repo_root, *, warn: Any = None) -> str` (matching `config.py::ci_checkup_interval_commits:2601`'s `warn` callback convention, defaulting to `sys.stderr`): read `project_config_dir(repo_root) / "project.json"`; return silent `"id6"` when the file is missing/unreadable or `artifact_ids` / `artifact_ids.issuance_mode` is absent or `None`; emit a warning naming the key, offending value, and project file and fall back to `"id6"` when `artifact_ids` is non-dict or `artifact_ids.issuance_mode` is not in `ARTIFACT_ID_ISSUANCE_MODES` (including uppercase `"ID10"`, booleans, integers, or `"id10\n"`); deliberately do NOT register `artifact_ids` in XDG user `CONFIG_SCHEMA` (it round-trips cleanly through `project_schema.parse_portable_policy`'s `unknown_fields`).
  - Register `"mnemonic_setid"` in `config.py::KNOWN_FEATURE_CUTOVERS:1396` with its ISO `YYYY-MM-DD` feature introduction date (e.g. `"2026-12-04"`) and a block comment matching lines 1400-1450 noting it is the introduction date rather than a hardcoded boundary, so `resolve_cutover_date(repo_root, "mnemonic_setid", compact=True)` and `sync_cutovers_on_install` own the per-repository boundary without adding a second cutover stamper.
  - Add `validate_setid_for_authoring(repo_root, setid: Optional[str], *, verb: str, own_id: Optional[str] = None, forbidden_ids: Optional[Iterable[str]] = None) -> Tuple[Optional[str], Optional[str]]`: return `(None, None)` ONLY when `setid is None or setid == ""` (do NOT `.strip()` `setid`, so `"   "` and `"artifact-ids\n"` are refused); import `artifact_core` and `artifact_naming` function-locally (preserving `config.py`'s stdlib-only module-level imports at lines 46-54); union `artifact_core.global_artifact_ids(repo_root)` with `forbidden_ids`; and delegate to `artifact_naming.validate_mnemonic_set_id(..., warn_len=policy.warn_length, max_len=policy.max_length, verb=verb)` using `get_setid_policy(repo_root)`. Update the stale `config.py::validate_setid_length_for_authoring:2561-2563` docstring note claiming `aw specs new` takes no `--set` flag.
  - Depends on: E-01
  - Expected outcome: `config.get_artifact_id_issuance_mode`, `KNOWN_FEATURE_CUTOVERS["mnemonic_setid"]`, and `config.validate_setid_for_authoring` provide one shared policy seam for all creators and checks while preserving stdlib-only top-level imports in `config.py`.
  - Execution state: performed

- [x] E-03 Implement `generate_id10`, `artifact_allocation_lock`, `allocate_artifact_id`, and lock-spanning `allocate_and_create` in `agent_workflows/artifact_core.py` (spec `76yeh-wib20` R3.1-R3.5, R4.2, AC-5):
  - Implement `ArtifactIdAllocationError(RuntimeError)`, alphabet constants (`ID10_LEADING_DIGITS = "123456789"`, `ID10_DIGITS = "0123456789"`, `ID10_CONSONANTS = "bcdfghjkmnpqrstvwxyz"`, `ID10_VOWELS = "aeiou"`), and pure `generate_id10(existing, _rng=None, *, max_attempts=10000) -> str` drawing uniformly using `_rng or secrets.choice` to emit lowercase canonical `MNCuVCu-CuVCuMN` with the literal hyphen; raise `ValueError` if `max_attempts < 1` and `ArtifactIdAllocationError` if `max_attempts` is exhausted.
  - Implement `@contextlib.contextmanager def artifact_allocation_lock(repo_root, *, timeout: float = 5.0)` resolving `lock_path = ipd_lifecycle.checkout_control_root(Path(repo_root)) / "state" / "runtime" / "locks" / "artifact_id_alloc.lock"` (lazy-imported to preserve `artifact_core` import layering), rejecting `timeout < 0` with `ValueError`, calling `lock_path.parent.mkdir(parents=True, exist_ok=True)` before acquiring (POSIX `filelock` does not create parent dirs), and polling non-blocking `platform_lock.acquire(lock_path)` (never `blocking=True`, catching `platform_lock.LockBusy` with a short bounded sleep) up to `timeout`, raising `ArtifactIdAllocationError` on expiry and releasing the `LockHandle` in `finally`. Document that `platform_lock` is non-re-entrant.
  - Implement an internal `_occupied_artifact_ids(repo_root, existing=None) -> set[str]` helper that unions: (a) `global_artifact_ids(wt)` for `repo_root` and every existing linked worktree returned by `git -C <repo_root> worktree list --porcelain` (run with `GIT_OPTIONAL_LOCKS=0`, falling back gracefully to `[repo_root]` outside git), (b) direct `os.scandir` of `meta/*.jsonl` under each worktree's `project_records_dir(wt) / "meta"` (and `wt / ".aw" / "records" / "meta"` if distinct) collecting stems where `is_valid_artifact_id(stem)` is True so a stale `index.db` in `artifact_adopt.repository_id6s:275` can never hide an uncommitted sibling-worktree creation, and (c) caller-supplied `existing`.
  - Implement `allocate_artifact_id(repo_root, *, mode=None, existing=None, _rng=None, max_attempts=10000, timeout=5.0, hold_lock=True) -> str` (resolving `mode` from `config.get_artifact_id_issuance_mode(repo_root)` when `None`; rejecting invalid explicit `mode` with `ValueError`; acquiring `artifact_allocation_lock` when `hold_lock=True` and skipping re-acquisition when `hold_lock=False` so callers already holding `artifact_allocation_lock` such as `allocate_and_create` and `artifact_rename.run_rename_generic` never self-deadlock on non-re-entrant `platform_lock`).
  - Implement `allocate_and_create(repo_root, create_fn, *, mode=None, existing=None, _rng=None, max_attempts=10000, timeout=5.0, dry_run=False) -> Tuple[str, Any]`: reject invalid explicit `mode` or `max_attempts < 1` with `ValueError`; when `dry_run=True`, do NOT acquire `artifact_allocation_lock` (writing zero lock files on disk) and do NOT invoke `create_fn`, returning `(allocate_artifact_id(..., hold_lock=False), None)`; when `dry_run=False`, hold `artifact_allocation_lock(repo_root, timeout=timeout)` across BOTH `_occupied_artifact_ids` scanning and `create_fn(candidate_id)`, retrying with a fresh candidate within the remaining `max_attempts` budget ONLY on genuine ID-collision errors (`FileExistsError` or `ValueError` containing `"optimistic concurrency failure"` from `artifact_meta.create(..., expect_seq=0)`), propagating non-collision exceptions immediately, raising `ArtifactIdAllocationError` without mutating existing records if retries are exhausted, and returning `(candidate_id, result)` with zero separate reservation ledger.
  - Depends on: E-02
  - Expected outcome: Concurrent threads and linked git worktrees sharing one checkout control-root lock cannot both publish the same candidate ID (even when `index.db` already exists and is stale), retry collisions against archived/terminal IDs cleanly, never self-deadlock on non-re-entrant `platform_lock`, and leave zero files or orphaned reservations on interruption or dry-run.
  - Execution state: performed

- [x] E-04 Add behavioral core tests in `tests/test_artifact_id_allocator.py` (`pytestmark = pytest.mark.core`, fast in-process, zero `inspect`/`ast` checks per `GUIDING_PRINCIPLES.md` P16) covering spec `76yeh-wib20` R2.1-R2.6, R3.1-R3.5, R4.2, AC-4, and AC-5 across `artifact_naming` (`validate_mnemonic_set_id` including unstripped trailing-newline and whitespace rejection, `derive_mnemonic_set_id` on normal, `"2026-migration"`, `"2026migration"`, `< 2`-char fallback, and both derived and default `forbidden_ids` collisions staying `<= max_len`, `is_grandfathered_legacy_setid` for pre-cutover 6-char IDs, digit-leading kebab set IDs, ISO/compact date forms, fail-open `None` cutover/date, and refusal of unsafe strings, plus `"s"` preservation), `config` (`get_artifact_id_issuance_mode` default/opt-in/malformed non-dict and bad-value warning fallback, `project_schema.parse_portable_policy` round-trip of `artifact_ids` via `unknown_fields`, `artifact_ids` absent from XDG `CONFIG_SCHEMA`, `KNOWN_FEATURE_CUTOVERS["mnemonic_setid"]`, `validate_setid_for_authoring` rejecting `"artifact-ids\n"` and `"   "`), and `artifact_core` (`generate_id10`, forced collision against a terminal/archived ID, exhaustion raising `ArtifactIdAllocationError`, `artifact_allocation_lock` timeout expiry and `allocate_artifact_id(..., hold_lock=False)` inside the lock, two concurrent threads and two linked git worktrees with an existing stale `index.db` sharing `artifact_allocation_lock`, `allocate_and_create` retrying `FileExistsError` / optimistic-concurrency `ValueError` while propagating non-collision exceptions immediately, and interrupted pre-commit creation / `dry_run=True` leaving zero files, zero lock files, and zero orphaned reservations).
  - Depends on: E-03
  - Expected outcome: All tests in `tests/test_artifact_id_allocator.py` pass deterministically under the `core` tier.
  - Execution state: performed

- [x] E-05 Run static, leak, targeted pytest, and full core-suite verification across the declared work `scope_paths`: `ruff check` and `ruff format --check` on the 4 work files, `python3 -m mypy agent_workflows`, `aw check-local-leaks`, the targeted pytest suite in `## Required tests / validation`, and bare `python3 -m pytest` (spec `76yeh-wib20` AC-4, AC-5).
  - Depends on: E-04
  - Expected outcome: Static checks, leak checks, targeted allocator/config/naming/lock/global-mint tests, and the core pytest suite pass cleanly.
  - Execution state: performed

## Project conventions discovered (Step 0)

- The dual-format `artifact_core` primitives this plan depends on (`ID10_PATTERN`, `is_valid_id10`, `is_valid_artifact_id`, `global_artifact_ids`) do not exist yet; Order 01 (`93day-tot39`) introduces them, reached transitively through `executed:46guc-fag89` and `executed:81qep-vug20` down to `executed:93day-tot39`.
- `agent_workflows/platform_lock.py::acquire:553` is deliberately non-re-entrant (fresh `FileLock` per call; POSIX `filelock` does not `mkdir` parent dirs) and forbids adding a second `blocking=True` caller: waiting callers poll non-blocking `acquire` with a bounded timeout. Shared cross-worktree lock paths resolve through `agent_workflows/ipd_lifecycle.py::checkout_control_root:583` (`<control_root>/state/runtime/locks/`).
- `agent_workflows/artifact_adopt.py::repository_id6s:275` reads `index.db` when present and skips direct `meta/*.jsonl` scanning in that branch; `artifact_core`'s occupancy collector must therefore scan each worktree's `records/meta/*.jsonl` directly alongside `global_artifact_ids` so stale caches cannot hide concurrent sibling-worktree writes.
- `agent_workflows/artifact_meta.py::create:8241` raises `FileExistsError` on destination collision and `artifact_meta.py::append:8038` raises `ValueError("optimistic concurrency failure: ...")` on `expect_seq=0` log collision.
- `agent_workflows/config.py` keeps module-level imports stdlib-only (lines 46-54), stores committed portable repository policy in `.aw/config/project.json` (round-tripped by `project_schema.py::parse_portable_policy:592`'s `unknown_fields`, separate from XDG user `CONFIG_SCHEMA`), emits malformed-policy warnings via an optional `warn` callback defaulting to `sys.stderr` (`config.py::ci_checkup_interval_commits:2601`), and stamps per-repository cutovers solely through `config.py::KNOWN_FEATURE_CUTOVERS:1396` + `resolve_cutover_date:1567` + `sync_cutovers_on_install:1676`.
- `agent_workflows/artifact_naming.py` is pure and imports only `artifact_core`; `tests/test_backlog.py` uses single-character letter-first `set="s"`, which `MNEMONIC_SETID_RE` permits.
- `tests/test_id6_global_mint.py` pins the conservative superset behavior of `global_id6s` / `mint_id6`, and `tests/test_install_config_trailing_newline.py` `"for k in KNOWN_FEATURE_CUTOVERS"` iterates `KNOWN_FEATURE_CUTOVERS` dynamically; both must stay green.

## Findings

| Finding | Evidence | Impact on this plan |
| --- | --- | --- |
| Releasing lock before `artifact_meta.create` or trusting a stale `index.db` allows cross-worktree TOCTOU duplicate IDs | `agent_workflows/artifact_core.py::mint_id6:172`, `agent_workflows/artifact_adopt.py::repository_id6s:275`, `agent_workflows/platform_lock.py::acquire:553`, `agent_workflows/ipd_lifecycle.py::checkout_control_root:583` | Hold bounded-poll non-blocking checkout control-root lock across BOTH sibling-worktree + direct `meta/*.jsonl` occupancy scan and `create_fn` in `allocate_and_create`, with `hold_lock=False` for callers already inside the non-re-entrant lock (`E-03`) |
| Portable issuance mode belongs in `.aw/config/project.json`, not XDG user config, and cutovers live solely in `KNOWN_FEATURE_CUTOVERS` | `agent_workflows/config.py::KNOWN_FEATURE_CUTOVERS:1396`, `::resolve_cutover_date:1567`, `::ci_checkup_interval_commits:2601`, `agent_workflows/project_schema.py::parse_portable_policy:592` | Store at `artifact_ids.issuance_mode` (default `"id6"`, malformed warning fallback via `warn` callback), register `"mnemonic_setid"` in `KNOWN_FEATURE_CUTOVERS`, and keep `config.py` top-level imports stdlib-only (`E-02`) |
| `artifact_naming.py` must stay pure while covering digit-leading grandfathering, 2-char derived floor, collision disambiguation, and unstripped validation | `agent_workflows/artifact_naming.py` (imports `artifact_core` only), `agent_workflows/config.py::validate_setid_length_for_authoring:2565` (`.strip()`), spec `76yeh-wib20` R2.1-R2.6 | Put pure unstripped `validate_mnemonic_set_id`, 2-to-14-char `derive_mnemonic_set_id`, and legacy/digit-leading `is_grandfathered_legacy_setid` in `artifact_naming.py` (`E-01`), and repo-aware unstripped `validate_setid_for_authoring` in `config.py` (`E-02`) |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    E1["E-01 artifact_naming.py: pure MNEMONIC_SETID_RE, validate_mnemonic_set_id, derive_mnemonic_set_id, grandfathering"] --> E2["E-02 config.py: artifact_ids.issuance_mode, mnemonic_setid cutover, validate_setid_for_authoring"]
    E2 --> E3["E-03 artifact_core.py: generate_id10, artifact_allocation_lock, allocate_artifact_id, allocate_and_create"]
    E3 --> E4["E-04 tests/test_artifact_id_allocator.py: spec 76yeh-wib20 AC-4 & AC-5 behavioral core tests"]
    E4 --> E5["E-05 Validation: ruff, mypy, check-local-leaks, targeted pytest, bare pytest"]
```

1. Add pure mnemonic `<setid>` validation, deterministic 2-to-14-char derivation, and legacy/digit-leading grandfathering helpers in `artifact_naming.py` (`E-01`).
2. Add `.aw/config/project.json` `artifact_ids.issuance_mode`, `KNOWN_FEATURE_CUTOVERS["mnemonic_setid"]`, and `validate_setid_for_authoring` in `config.py` (`E-02`).
3. Implement `generate_id10`, `artifact_allocation_lock`, `allocate_artifact_id` (`hold_lock` support), direct `meta/*.jsonl` + sibling-worktree occupancy scanning, and `allocate_and_create` in `artifact_core.py` (`E-03`).
4. Add `tests/test_artifact_id_allocator.py` (`E-04`) and run static, leak, targeted, and core-suite validation (`E-05`).

## Deferred / out of scope (with reason)

- Dual-format artifact ID grammar, filename parsers, and core readers: owned by Order 01 (`93day-tot39`).
  - Carrier: 93day-tot39
  - Carrier-Evidence: .aw/records/plans/executed/20261127-artifact-ids-01-93day-tot39-add-dual-format-artifact-id-grammar-normalizer-and-core-read.ipd.md
- Remaining dual-format consumer, hook, and diagnostic readers: owned by prerequisite Orders 09-10 (`30zam-viv94`, `46guc-fag89`).
  - Carrier: 46guc-fag89
  - Carrier-Evidence: .aw/records/plans/executed/20261204-artifact-ids-10-46guc-fag89-add-dual-format-artifact-id-support-to-rename-cli-readers-pr.ipd.md
- Dual-format observability readers: owned by Order 12 (`81qep-vug20`).
  - Carrier: 81qep-vug20
  - Carrier-Evidence: .aw/records/plans/executed/20261204-artifact-ids-12-81qep-vug20-add-dual-format-artifact-id-support-to-run-dashboard-viewer.ipd.md
- Wiring `specs.py`, `backlog.py`, `ipd_authoring.py`, and `cli.py` (plus aligned spec tests): owned by Order 14 (`51sup-roz29`).
  - Carrier: 51sup-roz29
- Remaining five minting modules (`releases`, `prompts`, `research_cmd`, `set_records`, `artifact_rename`) and `check.setid-mnemonic`: owned by Order 15 (`70xom-bav38`).
  - Carrier: 70xom-bav38
- Opt-in enablement preflight, mixed-format rehearsal, and docs/spec sync: owned by Order 16 (`79soz-mad25`).
  - Carrier: 79soz-mad25

## Scope check

- Over-scope: none. Bounded to 4 work files (`config.py`, `artifact_core.py`, `artifact_naming.py`, and 1 test file); default issuance mode remains `"id6"`.
- Under-scope: none. All config, cutover, lock-guarded allocator, and pure mnemonic `<setid>` primitives are complete for downstream creators; prerequisite `artifact_core` dual-format validators come from Order 01 (`93day-tot39`), reached transitively via `executed:46guc-fag89` and `executed:81qep-vug20`.

## Required tests / validation

- `python3 -m pytest -v tests/test_artifact_id_allocator.py tests/test_config.py tests/test_id6_global_mint.py tests/test_artifact_naming_round_trip.py tests/test_platform_lock.py tests/test_install_config_trailing_newline.py`
- `ruff check` and `ruff format --check` on `agent_workflows/config.py`, `agent_workflows/artifact_core.py`, `agent_workflows/artifact_naming.py`, and `tests/test_artifact_id_allocator.py`
- `python3 -m mypy agent_workflows`
- `aw check-local-leaks`
- Bare `python3 -m pytest`

## Spec / documentation sync

- Updates the stale `validate_setid_length_for_authoring` docstring in `agent_workflows/config.py`. Standing spec and CLI help updates are owned by Order 16 (`79soz-mad25`).

## Open questions

None blocking.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result (which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste passing output from `python3 -m pytest -v tests/test_artifact_naming_round_trip.py` plus the `E-01` test nodes in `tests/test_artifact_id_allocator.py` proving `artifact_naming.validate_mnemonic_set_id` accepts valid letter-first mnemonics (`artifact-ids`, `metastore`, `"s"`), warns on 15-24 chars, refuses `> 24` chars and invalid/ID-shaped/colliding values (`43bim-tox82`, own ID, existing repo ID, uppercase, digit-leading, leading/trailing spaces, trailing newline); `derive_mnemonic_set_id` deterministically produces 2-to-14-char mnemonics for normal, `"2026-migration"`, `"2026migration"`, `< 2`-char fallback, and both derived and default `forbidden_ids` collisions (staying `<= max_len`); and `is_grandfathered_legacy_setid` grandfathers pre-cutover six-character IDs and digit-leading kebab set IDs across ISO/compact dates and `None` cutover/date while rejecting unsafe strings (spec `76yeh-wib20` R2.1-R2.6, AC-4).
  - Observed evidence:
    ```text
    $ python3 -m pytest -v tests/test_artifact_naming_round_trip.py
    6 workers [6 items]
    ......                                                                   [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 6 passed in 1.63s ===============================

    $ python3 -m pytest -vv tests/test_artifact_id_allocator.py (E-01 TestE01ArtifactNamingMnemonicHelpers nodes, 23/23 PASSED):
    PASSED tests/test_artifact_id_allocator.py::TestE01ArtifactNamingMnemonicHelpers::test_validate_mnemonic_set_id_accepts_valid_and_single_char_s
    PASSED tests/test_artifact_id_allocator.py::TestE01ArtifactNamingMnemonicHelpers::test_validate_mnemonic_set_id_warns_15_to_24_and_refuses_over_24
    PASSED tests/test_artifact_id_allocator.py::TestE01ArtifactNamingMnemonicHelpers::test_validate_mnemonic_set_id_refuses_invalid_and_unstripped_values (17 parametrized cases including 43bim-tox82, 2026-migration, 1abc, Artifact-ids, leading/trailing spaces, trailing newline, control char, non-ASCII)
    PASSED tests/test_artifact_id_allocator.py::TestE01ArtifactNamingMnemonicHelpers::test_validate_mnemonic_set_id_refuses_own_id_and_existing_ids
    PASSED tests/test_artifact_id_allocator.py::TestE01ArtifactNamingMnemonicHelpers::test_derive_mnemonic_set_id_deterministic_and_handles_edge_cases
    PASSED tests/test_artifact_id_allocator.py::TestE01ArtifactNamingMnemonicHelpers::test_derive_mnemonic_set_id_disambiguates_derived_and_default_collisions
    PASSED tests/test_artifact_id_allocator.py::TestE01ArtifactNamingMnemonicHelpers::test_is_grandfathered_legacy_setid_dates_and_unsafe_rejection
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste passing output from `python3 -m pytest -v tests/test_config.py tests/test_install_config_trailing_newline.py` plus the `E-02` test nodes in `tests/test_artifact_id_allocator.py` proving `get_artifact_id_issuance_mode` (`id6` default, `id10` opt-in, malformed non-dict and invalid-value warning fallback), `project_schema.parse_portable_policy` round-tripping `artifact_ids` via `unknown_fields`, `artifact_ids` absent from XDG `CONFIG_SCHEMA`, `KNOWN_FEATURE_CUTOVERS["mnemonic_setid"]` resolution and `sync_cutovers_on_install` stamping, and `config.validate_setid_for_authoring` refusing `"artifact-ids\n"`, `"   "`, ID-shaped, and repo-colliding set IDs (spec `76yeh-wib20` R2.1-R2.6, R4.2, R6.2).
  - Observed evidence:
    ```text
    $ python3 -m pytest -v tests/test_config.py tests/test_install_config_trailing_newline.py
    6 workers [40 items]
    ........................................                                 [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 40 passed in 1.76s ==============================

    $ python3 -m pytest -vv tests/test_artifact_id_allocator.py (E-02 TestE02ConfigIssuanceModeAndCutover nodes, 17/17 PASSED):
    PASSED tests/test_artifact_id_allocator.py::TestE02ConfigIssuanceModeAndCutover::test_get_artifact_id_issuance_mode_defaults_and_opt_in
    PASSED tests/test_artifact_id_allocator.py::TestE02ConfigIssuanceModeAndCutover::test_get_artifact_id_issuance_mode_warns_on_non_dict_section (4 parametrized cases)
    PASSED tests/test_artifact_id_allocator.py::TestE02ConfigIssuanceModeAndCutover::test_get_artifact_id_issuance_mode_warns_on_invalid_mode_and_falls_back (8 parametrized cases)
    PASSED tests/test_artifact_id_allocator.py::TestE02ConfigIssuanceModeAndCutover::test_get_artifact_id_issuance_mode_default_warn_prints_to_stderr
    PASSED tests/test_artifact_id_allocator.py::TestE02ConfigIssuanceModeAndCutover::test_project_schema_round_trips_artifact_ids_and_absent_from_xdg_schema
    PASSED tests/test_artifact_id_allocator.py::TestE02ConfigIssuanceModeAndCutover::test_mnemonic_setid_cutover_registration_resolution_and_install_stamping
    PASSED tests/test_artifact_id_allocator.py::TestE02ConfigIssuanceModeAndCutover::test_validate_setid_for_authoring_rejects_unstripped_id_shaped_and_repo_collisions
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste passing output from `python3 -m pytest -v tests/test_id6_global_mint.py tests/test_platform_lock.py` plus the `E-03` test nodes in `tests/test_artifact_id_allocator.py` proving `generate_id10` uniformity, forced collision retry against a terminal/archived ID, exhaustion and lock-wait expiry raising `ArtifactIdAllocationError`, `allocate_artifact_id(..., hold_lock=False)` succeeding inside `artifact_allocation_lock` without self-deadlock, two concurrent threads and two linked git worktrees (with an existing stale `index.db`) sharing `artifact_allocation_lock` unable to both publish the same candidate, `allocate_and_create` retrying `FileExistsError` / optimistic-concurrency `ValueError` while propagating non-collision errors immediately, and interrupted creation / `dry_run=True` leaving at most one artifact, zero lock files on dry-run, and zero orphaned reservations (spec `76yeh-wib20` R3.1-R3.5, R4.2, AC-5).
  - Observed evidence:
    ```text
    $ python3 -m pytest -v tests/test_id6_global_mint.py tests/test_platform_lock.py
    6 workers [26 items]
    ..........................                                               [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 26 passed in 2.53s ==============================

    $ python3 -m pytest -vv tests/test_artifact_id_allocator.py (E-03 TestE03ArtifactIdAllocator nodes, 7/7 PASSED):
    PASSED tests/test_artifact_id_allocator.py::TestE03ArtifactIdAllocator::test_generate_id10_format_uniformity_and_injectable_rng
    PASSED tests/test_artifact_id_allocator.py::TestE03ArtifactIdAllocator::test_forced_collision_against_terminal_and_archived_ids_and_exhaustion
    PASSED tests/test_artifact_id_allocator.py::TestE03ArtifactIdAllocator::test_allocation_lock_timeout_and_hold_lock_false_no_self_deadlock
    PASSED tests/test_artifact_id_allocator.py::TestE03ArtifactIdAllocator::test_concurrent_threads_sharing_lock_cannot_publish_same_id
    PASSED tests/test_artifact_id_allocator.py::TestE03ArtifactIdAllocator::test_linked_git_worktrees_with_stale_index_db_share_lock_and_avoid_duplicate
    PASSED tests/test_artifact_id_allocator.py::TestE03ArtifactIdAllocator::test_allocate_and_create_retries_collisions_and_propagates_non_collisions
    PASSED tests/test_artifact_id_allocator.py::TestE03ArtifactIdAllocator::test_dry_run_and_interrupted_creation_leave_no_files_or_reservations
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste `python3 -m pytest -v tests/test_artifact_id_allocator.py` showing every test node PASSED (0 failed) under `@pytest.mark.core` (spec `76yeh-wib20` AC-4, AC-5), and `rg -n "^(import|from) (inspect|ast)\b" tests/test_artifact_id_allocator.py` returning exit 1.
  - Observed evidence:
    ```text
    $ python3 -m pytest -v tests/test_artifact_id_allocator.py
    6 workers [47 items]
    ...............................................                          [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 47 passed in 3.19s ==============================

    $ python3 -m pytest -m core -vv tests/test_artifact_id_allocator.py
    6 workers [47 items] -> 47 passed (0 failed, all 47 nodes under @pytest.mark.core) in 1.91s

    $ rg -n "^(import|from) (inspect|ast)\b" tests/test_artifact_id_allocator.py; echo "exit=$?"
    exit=1
    ```
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: paste passing output of `ruff check` and `ruff format --check` on all 4 work files, `python3 -m mypy agent_workflows`, `aw check-local-leaks`, the targeted pytest pass, and the summary line of bare `python3 -m pytest` (spec `76yeh-wib20` AC-4, AC-5).
  - Observed evidence:
    ```text
    $ pre-commit run ruff --files agent_workflows/config.py agent_workflows/artifact_core.py agent_workflows/artifact_naming.py tests/test_artifact_id_allocator.py
    ruff.....................................................................Passed

    $ pre-commit run ruff-format --files agent_workflows/config.py agent_workflows/artifact_core.py agent_workflows/artifact_naming.py tests/test_artifact_id_allocator.py
    ruff-format..............................................................Passed

    $ ruff check --isolated --select E4,E7,E9,F agent_workflows/config.py agent_workflows/artifact_core.py agent_workflows/artifact_naming.py tests/test_artifact_id_allocator.py
    All checks passed!

    $ ruff check tests/test_artifact_id_allocator.py
    All checks passed!

    $ ruff format --check agent_workflows/config.py agent_workflows/artifact_core.py agent_workflows/artifact_naming.py tests/test_artifact_id_allocator.py
    4 files already formatted

    $ python3 -m mypy agent_workflows
    Success: no issues found in 236 source files

    $ aw check-local-leaks
    No local leaks found. 11337 files checked.

    $ python3 -m pytest -v tests/test_artifact_id_allocator.py tests/test_config.py tests/test_id6_global_mint.py tests/test_artifact_naming_round_trip.py tests/test_platform_lock.py tests/test_install_config_trailing_newline.py
    6 workers [119 items]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================= 119 passed in 3.29s ==============================

    $ aw suite (core tier pytest)
    3834 passed, 1 skipped, 11 warnings in 63.84s (0:01:03) (exit 0)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:
1. **Approval & prerequisite gate:** Execute only after human approval (`status: approved`), governing spec `76yeh-wib20` approval, and `executed:46guc-fag89` and `executed:81qep-vug20` reached `executed` on disk (which transitively require Order 01 `93day-tot39`, the source of `is_valid_id10`, `is_valid_artifact_id`, and `global_artifact_ids`, to be `executed`). If any prerequisite helper named in `## Project conventions discovered` is absent from `agent_workflows/artifact_core.py` at execution time, stop and report the missing prerequisite rather than redefining it locally.
2. **Scope fence:** Limit all edits to declared `scope_paths` (recorded in `.aw/records/meta/77wuy-hek50.jsonl`, inspected with `aw show 77wuy-hek50`). Any necessary extra path or omitted declared path must be justified via `--scope-reason` / `--scope-ack` at finalize time.
3. **Validation honesty (hard MUST):** Paste actual post-final-edit command output into every `V-01..V-05` `Observed evidence:` field after re-running every required check. Never mark a `V-*` item `pass` from memory or before the final edit.
4. **Isolation, commit, and push hygiene:** Do all editing, test runs, and commits inside an isolated git worktree (never edit directly on `main`). Commit only modified paths through `aw commit 77wuy-hek50 -- <paths>` (never raw `git commit`, `git add -A`, `-a`, or `--no-verify`), and never push, tag, or release without an explicit human directive.
5. **Lifecycle transition (conditional ownership):** When run under a runner (`aw oc run` / `aw agy run`), the runner owns the terminal transition to `.aw/records/plans/executed/`; do NOT run `aw ipd finalize` or `git mv` into `executed/`. In a standalone (non-runner) execution after all `E-*` are `performed` and all `V-*` are `pass`, finalize via `aw ipd finalize 77wuy-hek50 --apply` (never raw `git mv`).
