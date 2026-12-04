---
id: ffuujj
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/ffuujj.jsonl; use `aw show ffuujj`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add per-repository artifact ID issuance mode config, mnemonic cutover, and lock-guarded allocator

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

New artifacts still mint six-character base36 IDs (`[0-9a-z]{6}`) without a repository-scoped lock spanning candidate selection and record creation, `.aw/config/project.json` has no issuance mode policy or `mnemonic_setid` cutover boundary to gate the current `MNCuVCu-CuVCuMN` artifact ID format (where `M` is an ASCII digit in `1-9`, `N` is an ASCII digit in `0-9`, `Cu` is a lowercase ASCII consonant excluding `l` (`bcdfghjkmnpqrstvwxyz`), and `V` is a lowercase ASCII vowel (`aeiou`), for example `43bim-tox82`, spec `2aqq1c` R1), and `artifact_naming.py` has no pure mnemonic `<setid>` validator or deterministic derivation helper (spec `2aqq1c` R2, R3, R4.2).

## Scope

Implement the committed `.aw/config/project.json` issuance mode policy (`artifact_ids.issuance_mode`: `id6` default, `id10` opt-in), `"mnemonic_setid"` cutover registration, and repo-aware `validate_setid_for_authoring` wrapper in `agent_workflows/config.py`; uniform cryptographically secure pseudorandom number generator (CSPRNG) `generate_id10`, checkout control-root `artifact_allocation_lock`, `allocate_artifact_id`, and lock-spanning `allocate_and_create` in `agent_workflows/artifact_core.py`; and pure mnemonic `<setid>` syntax validation, conflict checking, deterministic derivation, and pre-cutover grandfathering helpers in `agent_workflows/artifact_naming.py`, with behavioral core tests in `tests/test_artifact_id_allocator.py` (4 work files). Replaces the config/allocator/helper half of superseded `k6s16e` (`03a1`). EXCLUDES spec/backlog/IPD-scaffold creator wiring (`rk33e8`), remaining five minting modules and `check.setid-mnemonic` (`s2hrcv`), and opt-in migration/docs sync (`lgh4yc`).

## Goal

Provide the portable per-repository issuance gate (defaulting safely to `id6`), cross-worktree lock-guarded `MNCuVCu-CuVCuMN` allocator without TOCTOU races or orphaned reservations, and pure mnemonic `<setid>` validation/derivation helpers needed by all artifact creators (spec `2aqq1c` R2.1-R2.6, R3.1-R3.5, R4.2, AC-4, AC-5).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Issuance gate config, lock-guarded allocator, and pure mnemonic set-ID helpers

- [ ] E-01 Add pure mnemonic `<setid>` syntax validation, conflict checking, deterministic derivation, and pre-cutover grandfathering helpers in `agent_workflows/artifact_naming.py` (spec `2aqq1c` R2.1-R2.6, AC-4):
  - Keep `agent_workflows/artifact_naming.py` pure (importing only `artifact_core`, never `config` or filesystem loaders).
  - Define `MNEMONIC_SETID_RE = re.compile(r"\A[a-z](?:[a-z0-9]|-(?=[a-z0-9]))*\Z", re.ASCII)` and `is_valid_mnemonic_set_id(set_id: str) -> bool` (requiring `isinstance(set_id, str)`, `MNEMONIC_SETID_RE.match(set_id)`, and `not _core.is_valid_id10(set_id)`). Preserve acceptance of valid short letter-first set IDs (including single-character legacy test tokens like `"s"`), while enforcing length thresholds (`<= warn_len` preferred, `warn_len+1..max_len` warn, `> max_len` refuse with zero-margin `> 24` matching `SetidPolicy`).
  - Implement `validate_mnemonic_set_id(set_id: str, *, own_id=None, existing_artifact_ids=None, warn_len=14, max_len=24, verb="") -> Tuple[Optional[str], Optional[str]]` refusing any new `<setid>` that fails `MNEMONIC_SETID_RE` (for example digit-leading, uppercase, leading/trailing/doubled hyphens, control characters, non-ASCII, trailing newline), exceeds `max_len`, matches `_core.is_valid_id10`, equals `own_id`, or appears in `existing_artifact_ids`; returning a warning string for `warn_len < len(set_id) <= max_len`.
  - Implement deterministic `derive_mnemonic_set_id(slug_or_title: str, *, max_len: int = 14, default: str = "set", forbidden_ids=None) -> str`: normalize via `artifact_core.kebab`, skip leading non-letter-starting segments (or strip leading non-`[a-z]` characters so digit-leading inputs such as `"2026-migration"` become letter-first), fit within `max_len` preferring whole hyphen-separated words when the leading word fits and trimming trailing hyphens, and fall back to `default` (disambiguated with `-1`, `-2`, ... if in `forbidden_ids`) so the return value always satisfies `MNEMONIC_SETID_RE` and never matches `forbidden_ids` or `is_valid_id10`.
  - Provide pure `is_grandfathered_legacy_setid(set_id: str, artifact_date: Optional[str], cutover_date: Optional[str]) -> bool` returning `True` for legacy six-character ID-shaped `<setid>` values predating `cutover_date` (or when `cutover_date` is `None`, fail-open matching `SetidPolicy.applies_to_artifact_date`).
  - Depends on: none
  - Expected outcome: `artifact_naming.py` enforces letter-first mnemonic syntax syntactically disjoint from `MNCuVCu-CuVCuMN` IDs, deterministically derives mnemonics even from digit-leading titles, and grandfathers pre-cutover legacy six-character set IDs.
  - Execution state: pending

- [ ] E-02 Add per-repository issuance mode policy, `mnemonic_setid` cutover registration, and shared authoring validator in `agent_workflows/config.py` (spec `2aqq1c` R2.1-R2.6, R4.2, R6.2):
  - Add committed portable project policy helpers for `.aw/config/project.json` under `ARTIFACT_IDS_POLICY_KEY = "artifact_ids"` (`ARTIFACT_ID_ISSUANCE_MODES = ("id6", "id10")`, `ARTIFACT_ID_ISSUANCE_MODE_DEFAULT = "id6"`), exposing `get_artifact_id_issuance_mode(repo_root) -> str` (reads `artifact_ids.issuance_mode`; defaults safely to `"id6"` when absent or unreadable; warns to stderr and falls back to `"id6"` if malformed; deliberately NOT registered in XDG user `CONFIG_SCHEMA`, round-tripping cleanly through `project_schema.parse_portable_policy`'s `unknown_fields`).
  - Register `"mnemonic_setid"` in `KNOWN_FEATURE_CUTOVERS` so `resolve_cutover_date(repo_root, "mnemonic_setid", compact=True)` and `sync_cutovers_on_install` own the per-repository boundary without adding a second cutover stamper.
  - Add `validate_setid_for_authoring(repo_root, setid, *, verb, own_id=None, forbidden_ids=None)` combining `get_setid_policy(repo_root)`, `artifact_core.global_artifact_ids(repo_root)`, and `artifact_naming.validate_mnemonic_set_id` (and update the stale `validate_setid_length_for_authoring` docstring note that claimed `aw specs new` takes no `--set` flag).
  - Depends on: E-01
  - Expected outcome: `config.get_artifact_id_issuance_mode`, `KNOWN_FEATURE_CUTOVERS["mnemonic_setid"]`, and `config.validate_setid_for_authoring` provide one shared policy seam for all creators and checks.
  - Execution state: pending

- [ ] E-03 Implement `generate_id10`, `artifact_allocation_lock`, `allocate_artifact_id`, and lock-spanning `allocate_and_create` in `agent_workflows/artifact_core.py` (spec `2aqq1c` R3.1-R3.5, R4.2, AC-5):
  - Implement `ArtifactIdAllocationError(RuntimeError)` and pure `generate_id10(existing, _rng=None, *, max_attempts=10000) -> str` drawing uniformly across `M` (`1-9`), `N` (`0-9`), `Cu` (`bcdfghjkmnpqrstvwxyz`), and `V` (`aeiou`) using `secrets.choice` (with injectable `_rng` for deterministic tests), emitting lowercase canonical `MNCuVCu-CuVCuMN` with the literal hyphen.
  - Implement `artifact_allocation_lock(repo_root, *, timeout=5.0)` resolving the shared lock path through `ipd_lifecycle.checkout_control_root(repo_root) / "state" / "runtime" / "locks" / "artifact_id_alloc.lock"` (lazy-imported to preserve `artifact_core` import layering) and polling non-blocking `platform_lock.acquire` up to `timeout` (never `blocking=True`, honoring `platform_lock` policy), raising `ArtifactIdAllocationError` on lock-wait expiry.
  - Implement `allocate_artifact_id(repo_root, *, mode=None, existing=None, _rng=None, max_attempts=10000)` and `allocate_and_create(repo_root, create_fn, *, mode=None, existing=None, _rng=None, max_attempts=10000, dry_run=False)` holding `artifact_allocation_lock(repo_root)` across BOTH occupied-ID scanning and record materialization (`artifact_meta.create(..., expect_seq=0)`), unioning `global_artifact_ids(repo_root)` (live, terminal, superseded, parked, archived), caller-supplied `existing`, and on-disk records in sibling linked git worktrees (when inside git via `git worktree list --porcelain`, with zero separate reservation ledger). Reject invalid explicit `mode` with `ValueError`; retry on collision up to `max_attempts`; raise `ArtifactIdAllocationError` without mutating existing records if exhausted; on dry-run or pre-commit failure, leave zero files and zero orphaned reservations.
  - Depends on: E-02
  - Expected outcome: Concurrent threads and linked git worktrees sharing one checkout control-root lock cannot both publish the same candidate ID, retry collisions against archived/terminal IDs cleanly, and leave zero orphaned reservations on interruption or dry-run.
  - Execution state: pending

- [ ] E-04 Add behavioral core tests in `tests/test_artifact_id_allocator.py` (`pytestmark = pytest.mark.core`, fast in-process, zero `inspect`/`ast` checks per `GUIDING_PRINCIPLES.md` P16) covering spec `2aqq1c` R2.1-R2.6, R3.1-R3.5, R4.2, AC-4, and AC-5 across `artifact_naming` (`validate_mnemonic_set_id`, `derive_mnemonic_set_id` on normal/digit-leading/colliding inputs, `is_grandfathered_legacy_setid`, `"s"` preservation), `config` (`get_artifact_id_issuance_mode` default/opt-in/malformed fallback, `KNOWN_FEATURE_CUTOVERS["mnemonic_setid"]`, `validate_setid_for_authoring`), and `artifact_core` (`generate_id10`, forced collision against a terminal/archived ID, exhaustion raising `ArtifactIdAllocationError`, two concurrent threads and two linked git worktrees sharing `artifact_allocation_lock`, and interrupted pre-commit creation / dry-run leaving zero orphaned reservations).
  - Depends on: E-03
  - Expected outcome: All tests in `tests/test_artifact_id_allocator.py` pass deterministically under the `core` tier.
  - Execution state: pending

- [ ] E-05 Run static, leak, targeted pytest, and full core-suite verification across the declared work `scope_paths`: `ruff check` and `ruff format --check` on the 4 work files, `python3 -m mypy agent_workflows`, `aw check-local-leaks`, the targeted pytest suite in `## Required tests / validation`, and bare `python3 -m pytest` (spec `2aqq1c` AC-4, AC-5).
  - Depends on: E-04
  - Expected outcome: Static checks, leak checks, targeted allocator/config/global-mint tests, and the core pytest suite pass cleanly.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/platform_lock.py` exposes `acquire`, `held`, `LockBusy`, `LockHandle`, and `probe_free` and forbids adding a second `blocking=True` caller: waiting callers poll non-blocking `acquire` with a bounded timeout. Shared cross-worktree lock paths resolve through `agent_workflows/ipd_lifecycle.py::checkout_control_root` (`<control_root>/state/runtime/locks/`).
- `agent_workflows/config.py` keeps committed portable repository policy in `.aw/config/project.json` (round-tripped by `project_schema.parse_portable_policy`'s `unknown_fields`, separate from XDG user `CONFIG_SCHEMA`) and stamps per-repository cutovers solely through `KNOWN_FEATURE_CUTOVERS` + `resolve_cutover_date` + `sync_cutovers_on_install`.
- `agent_workflows/artifact_naming.py` is pure and imports only `artifact_core`; `tests/test_backlog.py` uses single-character letter-first `set="s"`, which `MNEMONIC_SETID_RE` permits.
- `tests/test_id6_global_mint.py` pins the conservative superset behavior of `global_id6s` / `mint_id6` and must stay green.

## Findings

| Finding | Evidence | Impact on this plan |
| --- | --- | --- |
| Releasing lock before `artifact_meta.create` creates a TOCTOU duplicate-ID race | `artifact_core.mint_id6`, `platform_lock.acquire`, `ipd_lifecycle.checkout_control_root` | Hold bounded-poll checkout control-root lock across BOTH sibling-worktree occupancy scan and `artifact_meta.create` in `allocate_and_create` without reservation files |
| Portable issuance mode belongs in `.aw/config/project.json`, not XDG user config | `config.KNOWN_FEATURE_CUTOVERS`, `config.resolve_cutover_date`, `project_schema.parse_portable_policy` | Store at `artifact_ids.issuance_mode` (default `"id6"`, malformed warning fallback) and register `"mnemonic_setid"` in `KNOWN_FEATURE_CUTOVERS` |
| `artifact_naming.py` must stay pure (importing only `artifact_core`) | `artifact_naming` imports (`artifact_core` only) and `tests/test_backlog.py` (`set="s"`) | Put pure `validate_mnemonic_set_id`/`derive_mnemonic_set_id` in `artifact_naming.py` and repo-aware `validate_setid_for_authoring` in `config.py` |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    A["artifact_naming.py: pure MNEMONIC_SETID_RE, validate_mnemonic_set_id, derive_mnemonic_set_id, grandfathering"] --> B["config.py: artifact_ids.issuance_mode, mnemonic_setid cutover, validate_setid_for_authoring"]
    B --> C["artifact_core.py: generate_id10, artifact_allocation_lock, allocate_artifact_id, allocate_and_create"]
    C --> D["tests/test_artifact_id_allocator.py: spec 2aqq1c AC-4 & AC-5 core tests + validation"]
```

1. Add pure mnemonic `<setid>` validation, deterministic derivation, and grandfathering helpers in `artifact_naming.py`.
2. Add `.aw/config/project.json` `artifact_ids.issuance_mode`, `KNOWN_FEATURE_CUTOVERS["mnemonic_setid"]`, and `validate_setid_for_authoring` in `config.py`.
3. Implement `generate_id10`, `artifact_allocation_lock`, `allocate_artifact_id`, and `allocate_and_create` in `artifact_core.py`.
4. Add `tests/test_artifact_id_allocator.py` and run static, leak, targeted, and core-suite validation.

## Deferred / out of scope (with reason)

- Wiring `specs.py`, `backlog.py`, `ipd_authoring.py`, and `cli.py` (plus aligned spec tests): owned by Order 14 (`rk33e8`).
  - Carrier: rk33e8
- Remaining five minting modules (`releases`, `prompts`, `research_cmd`, `set_records`, `artifact_rename`) and `check.setid-mnemonic`: owned by Order 15 (`s2hrcv`).
  - Carrier: s2hrcv
- Opt-in enablement preflight, mixed-format rehearsal, and docs/spec sync: owned by Order 16 (`lgh4yc`).
  - Carrier: lgh4yc

## Scope check

- Over-scope: none. Bounded to 4 work files (`config.py`, `artifact_core.py`, `artifact_naming.py`, and 1 test file); default issuance mode remains `"id6"`.
- Under-scope: none. All config, cutover, lock-guarded allocator, and pure mnemonic `<setid>` primitives are complete for downstream creators.

## Required tests / validation

- `python3 -m pytest -v tests/test_artifact_id_allocator.py tests/test_config.py tests/test_id6_global_mint.py`
- `ruff check` and `ruff format --check` on `agent_workflows/config.py`, `agent_workflows/artifact_core.py`, `agent_workflows/artifact_naming.py`, and `tests/test_artifact_id_allocator.py`
- `python3 -m mypy agent_workflows`
- `aw check-local-leaks`
- Bare `python3 -m pytest`

## Spec / documentation sync

- Updates the stale `validate_setid_length_for_authoring` docstring in `agent_workflows/config.py`. Standing spec and CLI help updates are owned by Order 16 (`lgh4yc`).

## Open questions

None blocking.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result (which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste test output from `tests/test_artifact_id_allocator.py` proving `artifact_naming.validate_mnemonic_set_id` accepts valid letter-first mnemonics (`artifact-ids`, `metastore`, `"s"`), warns on 15-24 chars, refuses `> 24` chars and invalid/ID-shaped/colliding values (`43bim-tox82`, own ID, existing repo ID, uppercase, digit-leading, trailing newline), `derive_mnemonic_set_id` handles normal, digit-leading, and `forbidden_ids` inputs deterministically, and `is_grandfathered_legacy_setid` grandfathers pre-cutover six-character set IDs (spec `2aqq1c` R2.1-R2.6, AC-4).
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste passing output from `python3 -m pytest -v tests/test_config.py` plus test nodes in `tests/test_artifact_id_allocator.py` proving `get_artifact_id_issuance_mode` (`id6` default, `id10` opt-in, malformed-value stderr warning fallback), `KNOWN_FEATURE_CUTOVERS["mnemonic_setid"]` resolution, and `config.validate_setid_for_authoring` (spec `2aqq1c` R2.1-R2.6, R4.2, R6.2).
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste passing output from `python3 -m pytest -v tests/test_id6_global_mint.py` plus test nodes in `tests/test_artifact_id_allocator.py` proving `generate_id10` uniformity, forced collision retry against a terminal/archived ID, exhaustion raising `ArtifactIdAllocationError`, two concurrent threads and two linked git worktrees sharing `artifact_allocation_lock` unable to both publish the same candidate, and interrupted creation / dry-run leaving at most one artifact and zero orphaned reservations (spec `2aqq1c` R3.1-R3.5, R4.2, AC-5).
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste `python3 -m pytest -v tests/test_artifact_id_allocator.py` showing every test node PASSED (0 failed) under `@pytest.mark.core` (spec `2aqq1c` AC-4, AC-5), and `rg -n "^(import|from) (inspect|ast)\b" tests/test_artifact_id_allocator.py` returning exit 1.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: paste passing output of `ruff check` and `ruff format --check` on all 4 work files, `python3 -m mypy agent_workflows`, `aw check-local-leaks`, the targeted pytest pass, and the summary line of bare `python3 -m pytest` (spec `2aqq1c` AC-4, AC-5).
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:
1. **Approval & prerequisite gate:** Execute only after human approval (`status: approved`), governing spec `2aqq1c` approval, and `executed:cwo5ru` and `executed:2rijnq` reached `executed` on disk.
2. **Scope fence:** Limit all edits to declared `scope_paths` (recorded in `.aw/records/meta/ffuujj.jsonl`, inspected with `aw show ffuujj`). Any necessary extra path or omitted declared path must be justified via `--scope-reason` / `--scope-ack` at finalize time.
3. **Validation honesty (hard MUST):** Paste actual post-final-edit command output into every `V-01..V-05` `Observed evidence:` field after re-running every required check. Never mark a `V-*` item `pass` from memory or before the final edit.
4. **Isolation, commit, and push hygiene:** Do all editing, test runs, and commits inside an isolated git worktree (never edit directly on `main`). Commit only modified paths through `aw commit ffuujj -- <paths>` (never raw `git commit`, `git add -A`, `-a`, or `--no-verify`), and never push, tag, or release without an explicit human directive.
5. **Lifecycle transition (conditional ownership):** When run under a runner (`aw oc run` / `aw agy run`), the runner owns the terminal transition to `.aw/records/plans/executed/`; do NOT run `aw ipd finalize` or `git mv` into `executed/`. In a standalone (non-runner) execution after all `E-*` are `performed` and all `V-*` are `pass`, finalize via `aw ipd finalize ffuujj --apply` (never raw `git mv`).
