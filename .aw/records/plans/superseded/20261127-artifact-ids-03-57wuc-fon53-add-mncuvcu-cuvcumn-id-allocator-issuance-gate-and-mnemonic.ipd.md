---
id: 57wuc-fon53
status: superseded
---
<!-- aw-managed: metadata lives in .aw/records/meta/57wuc-fon53.jsonl; use `aw show 57wuc-fon53`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add MNCuVCu-CuVCuMN ID allocator, issuance gate, and mnemonic set ID enforcement

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

New artifacts still mint six-character base36 IDs (`[0-9a-z]{6}`) without a repository-scoped lock spanning candidate selection and record creation, and `aw specs new` and `aw backlog new` (when `--set` is omitted) still repeat the minted artifact ID inside the `<setid>` filename and metadata slot instead of emitting a letter-first mnemonic set ID (spec `76yeh-wib20` R2, R3). The current artifact ID format is `MNCuVCu-CuVCuMN`, where `M` is an ASCII digit in `1-9`, `N` is an ASCII digit in `0-9`, `Cu` is a lowercase ASCII consonant excluding `l` (`bcdfghjkmnpqrstvwxyz`), and `V` is a lowercase ASCII vowel (`aeiou`), for example `43bim-tox82` (spec `76yeh-wib20` R1).

## Scope

Implement uniform cryptographically secure pseudorandom number generator (CSPRNG) `MNCuVCu-CuVCuMN` generation and cross-worktree lock-guarded allocation plus creation in `agent_workflows/artifact_core.py`, add the per-repository `.aw/config/project.json` issuance mode policy (`artifact_ids.issuance_mode`: `id6` default, `id10` opt-in), `"mnemonic_setid"` cutover registration, and shared authoring set-ID guard in `agent_workflows/config.py`, and enforce the letter-first mnemonic `<setid>` contract across `agent_workflows/artifact_naming.py`, `agent_workflows/specs.py`, `agent_workflows/backlog.py`, `agent_workflows/ipd_authoring.py`, and `agent_workflows/cli.py`, with behavioral core tests in `tests/test_artifact_id_issuance_and_setids.py` (and aligned updates to existing `aw specs new` filename assertions in `tests/test_spec_id6_filenames.py` and `tests/test_specs_date_containment.py`). EXCLUDES core grammar/readers (`93day-tot39`), dual-format checks/lint/runners/consumer modules (`12cub-gaj65` replanning `02a`..`02e` replacing `25gob-ceh80`), the remaining five minting modules (`releases.py`, `prompts.py`, `research_cmd.py`, `set_records.py`, `artifact_rename.py`, owned by upcoming Order `03b` under `12cub-gaj65`), and migration enablement/rehearsal/docs sync (`62tim-vaj20`). See `OQ-01` for the unresolved human decision on splitting `57wuc-fon53` and assigning ownership of the missing `agent_workflows/check_engine.py` post-cutover mnemonic `<setid>` check (`spec 76yeh-wib20` R2.3, R2.6, AC-4).

## Goal

Add cryptographically random, cross-worktree lock-guarded `MNCuVCu-CuVCuMN` ID allocation behind an explicit per-repository issuance toggle in `.aw/config/project.json`, and enforce human-readable letter-first mnemonic `<setid>` naming on all newly created specs, backlog items, and plans while keeping `id6` as the default mode and preserving grandfathering for pre-cutover legacy records (spec `76yeh-wib20` R2, R3, R4.2).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Allocator, issuance gate, and mnemonic set IDs

- [ ] E-01 Add per-repository issuance mode policy and `mnemonic_setid` cutover registration in `agent_workflows/config.py`, and implement `generate_id10` plus cross-worktree lock-guarded allocation/creation in `agent_workflows/artifact_core.py` (spec `76yeh-wib20` R2.6, R3.1-R3.5, R4.2, AC-5):
  - `agent_workflows/config.py`: add committed portable project policy helpers for `.aw/config/project.json` under `ARTIFACT_IDS_POLICY_KEY = "artifact_ids"` (`ARTIFACT_ID_ISSUANCE_MODES = ("id6", "id10")`, `ARTIFACT_ID_ISSUANCE_MODE_DEFAULT = "id6"`), exposing `get_artifact_id_issuance_mode(repo_root) -> str` (reads `artifact_ids.issuance_mode`; defaults safely to `"id6"` when absent or unreadable; warns to stderr and falls back to `"id6"` if malformed; deliberately NOT registered in XDG user `CONFIG_SCHEMA`, round-tripping cleanly through `project_schema.parse_portable_policy`'s `unknown_fields`). Register `"mnemonic_setid"` in `KNOWN_FEATURE_CUTOVERS` so `resolve_cutover_date(repo_root, "mnemonic_setid", compact=True)` and `sync_cutovers_on_install` own the per-repository boundary without adding a second cutover stamper. Add `validate_setid_for_authoring(repo_root, setid, *, verb, own_id=None, forbidden_ids=None)` combining `get_setid_policy(repo_root)`, `artifact_core.global_artifact_ids(repo_root)`, and `artifact_naming.validate_mnemonic_set_id` (and update the stale `validate_setid_length_for_authoring` docstring note that claimed `aw specs new` takes no `--set` flag).
  - `agent_workflows/artifact_core.py`: implement `ArtifactIdAllocationError(RuntimeError)` and pure `generate_id10(existing, _rng=None, *, max_attempts=10000) -> str` drawing uniformly across `M` (`1-9`), `N` (`0-9`), `Cu` (`bcdfghjkmnpqrstvwxyz`), and `V` (`aeiou`) using `secrets.choice` (with injectable `_rng` for deterministic tests), emitting lowercase canonical `MNCuVCu-CuVCuMN` with the literal hyphen.
  - `agent_workflows/artifact_core.py`: implement `artifact_allocation_lock(repo_root, *, timeout=5.0)` resolving the shared lock path through `ipd_lifecycle.checkout_control_root(repo_root) / "state" / "runtime" / "locks" / "artifact_id_alloc.lock"` (lazy-imported to preserve `artifact_core` import layering) and polling non-blocking `platform_lock.acquire` up to `timeout` (never `blocking=True`, honoring `platform_lock` policy), raising `ArtifactIdAllocationError` on lock-wait expiry.
  - `agent_workflows/artifact_core.py`: implement `allocate_artifact_id(repo_root, *, mode=None, existing=None, _rng=None, max_attempts=10000)` and a lock-spanning helper (for example `allocate_and_create(repo_root, create_fn, *, mode=None, existing=None, _rng=None, max_attempts=10000, dry_run=False)`) that holds `artifact_allocation_lock(repo_root)` across BOTH occupied-ID scanning and record materialization (`artifact_meta.create(..., expect_seq=0)`), unioning `global_artifact_ids(repo_root)` (live, terminal, superseded, parked, archived), caller-supplied `existing`, and on-disk records in sibling linked git worktrees (when inside git via `git worktree list --porcelain`, with zero separate reservation ledger). Reject invalid explicit `mode` with `ValueError`; retry on collision up to `max_attempts`; raise `ArtifactIdAllocationError` without mutating existing records if exhausted; on dry-run or pre-commit failure, leave zero files and zero orphaned reservations.
  - Depends on: none
  - Expected outcome: Repositories with `artifact_ids.issuance_mode == "id10"` allocate unique `MNCuVCu-CuVCuMN` IDs under a cross-worktree checkout lock held across creation without TOCTOU races or orphaned reservations, while repositories with issuance unset or `"id6"` continue emitting legacy `id6`.
  - Execution state: pending

- [ ] E-02 Add pure mnemonic `<setid>` syntax validation, conflict checking, and deterministic derivation helpers in `agent_workflows/artifact_naming.py` (spec `76yeh-wib20` R2.1-R2.6, AC-4):
  - Keep `agent_workflows/artifact_naming.py` pure (importing only `artifact_core`, never `config` or filesystem loaders).
  - Define `MNEMONIC_SETID_RE = re.compile(r"\A[a-z](?:[a-z0-9]|-(?=[a-z0-9]))*\Z", re.ASCII)` and `is_valid_mnemonic_set_id(set_id: str) -> bool` (requiring `isinstance(set_id, str)`, `MNEMONIC_SETID_RE.match(set_id)`, and `not _core.is_valid_id10(set_id)`). Preserve acceptance of valid short letter-first set IDs (including single-character legacy test tokens like `"s"`), while enforcing length thresholds (`<= warn_len` preferred, `warn_len+1..max_len` warn, `> max_len` refuse with zero-margin `> 24` matching `SetidPolicy`).
  - Implement `validate_mnemonic_set_id(set_id: str, *, own_id=None, existing_artifact_ids=None, warn_len=14, max_len=24, verb="") -> Tuple[Optional[str], Optional[str]]` refusing any new `<setid>` that fails `MNEMONIC_SETID_RE` (for example digit-leading, uppercase, leading/trailing/doubled hyphens, control characters, non-ASCII), exceeds `max_len`, matches `_core.is_valid_id10`, equals `own_id`, or appears in `existing_artifact_ids`; returning a warning string for `warn_len < len(set_id) <= max_len`.
  - Implement deterministic `derive_mnemonic_set_id(slug_or_title: str, *, max_len: int = 14, default: str = "set", forbidden_ids=None) -> str`: normalize via `artifact_core.kebab`, skip leading non-letter-starting segments (or strip leading non-`[a-z]` characters so digit-leading inputs such as `"2026-migration"` become letter-first), fit within `max_len` preferring whole hyphen-separated words when the leading word fits and trimming trailing hyphens, and fall back to `default` (disambiguated with `-1`, `-2`, ... if in `forbidden_ids`) so the return value always satisfies `MNEMONIC_SETID_RE` and never matches `forbidden_ids` or `is_valid_id10`.
  - Provide a pure pre-cutover grandfathering predicate (for example `is_grandfathered_legacy_setid(set_id: str, artifact_date: Optional[str], cutover_date: Optional[str]) -> bool`) returning `True` for legacy six-character ID-shaped `<setid>` values predating `cutover_date` (or when `cutover_date` is `None`, fail-open matching `SetidPolicy.applies_to_artifact_date`).
  - Depends on: E-01
  - Expected outcome: `agent_workflows/artifact_naming.py` enforces letter-first mnemonic syntax syntactically disjoint from `MNCuVCu-CuVCuMN` IDs, rejects ID-shaped and colliding new `<setid>` values, deterministically derives clean mnemonics even from digit-leading titles, and grandfathers pre-cutover legacy six-character set IDs.
  - Execution state: pending

- [ ] E-03 Update `agent_workflows/specs.py`, `agent_workflows/backlog.py`, `agent_workflows/ipd_authoring.py`, and `agent_workflows/cli.py` to allocate IDs through the lock-guarded issuance gate and enforce mnemonic `<setid>` naming (spec `76yeh-wib20` R2.1-R2.5, R3.1-R3.5, R4.2, AC-4, AC-5):
  - `agent_workflows/specs.py` & `agent_workflows/cli.py`: add `--set <mnemonic>` to `p_specs_new` in `cli.py` and update `p_specs_new`'s help description (zero em/en dashes) to describe `YYYYMMDD-<mnemonic>-01-<id>-<slug>.spec.md`. In `specs.py::_existing_spec_ids`, switch `core.is_valid_id6` to `core.is_valid_artifact_id`. In `specs.py::run_new`, validate all inputs (including explicit `--set` via `config.validate_setid_for_authoring`, emitting a warning note on 15-24 chars and refusing invalid/ID-shaped `--set` with exit 2) BEFORE locking/allocating; when `--set` is omitted, derive a mnemonic via `artifact_naming.derive_mnemonic_set_id(slug_arg or title, default="spec", forbidden_ids=...)`; run ID allocation and `artifact_meta.create` inside `artifact_core.allocate_and_create` (skipping writes on dry-run) and write the mnemonic `set_id` to BOTH `build_clustered_name(set_id=...)` AND `spec_fields["set"]` (never `id6`).
  - `agent_workflows/backlog.py`: in `backlog.run_new`, move lock-guarded ID allocation and `artifact_meta.create` AFTER all input validations; validate explicit `--set` via `config.validate_setid_for_authoring`; when `--set` is omitted, derive a mnemonic via `artifact_naming.derive_mnemonic_set_id(slug or item.summary, default="item", forbidden_ids=...)` instead of `item.set = _setid_arg or item.id`; assemble the filename via `artifact_naming.build_clustered_name(..., artifact_type="backlog")`; run allocation and `artifact_meta.create` under `artifact_core.allocate_and_create` (skipping writes on dry-run).
  - `agent_workflows/ipd_authoring.py`: in `_declared_plan_id`, switch `_core.ID6_RE.fullmatch` to `_core.is_valid_artifact_id`; in `run_scaffold`, validate `--set` through `config.validate_setid_for_authoring` (also passing `from_backlog` in `forbidden_ids` so graduating a backlog item refuses copying the backlog item's artifact ID as the new plan's `<setid>`, and checking `plan_id` when `--path` supplies one); route BOTH mint sites (default path and `--legacy-name` fallback) plus `artifact_meta.create` through `artifact_core.allocate_and_create` (skipping writes on dry-run).
  - Depends on: E-02
  - Expected outcome: `aw specs new`, `aw backlog new`, and `aw ipd scaffold` (including `--from-backlog` graduation) mint IDs through the lock-guarded repository issuance gate and always write letter-first mnemonic `<setid>` values instead of repeating an artifact ID.
  - Execution state: pending

- [ ] E-04 Add behavioral core tests in `tests/test_artifact_id_issuance_and_setids.py` (`pytestmark = pytest.mark.core`, fast in-process, zero `inspect`/`ast` source-pinning checks per `GUIDING_PRINCIPLES.md` P16) and update the two existing `aw specs new` filename-pinning tests (`tests/test_spec_id6_filenames.py`, `tests/test_specs_date_containment.py`, subject to `OQ-01` scope confirmation or justified via `--scope-reason` at finalize) covering spec `76yeh-wib20` R2, R3, R4.2, AC-4, and AC-5:
  - Uniform format validation of generated `MNCuVCu-CuVCuMN` IDs, forced collision retry against a terminal/archived artifact ID, and explicit `ArtifactIdAllocationError` on retry-budget exhaustion without mutating existing records.
  - Two concurrent writers (both two threads on one repo and two linked git worktrees sharing one checkout control-root lock) seeded with the same initial candidate cannot both publish that candidate.
  - Interrupted creation before commit and subsequent retry leaves at most one committed artifact and zero orphaned reservation files; dry-run (`--apply` omitted) leaves zero files and zero claims.
  - Per-repository `.aw/config/project.json` issuance mode disabled (`id6` default, plus malformed-value warning fallback to `id6`) vs. enabled (`id10`), and invalid explicit `mode=` refusal.
  - `aw specs new` (with and without `--set`, including digit-leading titles), `aw backlog new` (with and without `--set`), and `aw ipd scaffold` (including `--from-backlog <id>`) produce letter-first mnemonic `<setid>` values (never repeating the spec ID, backlog ID, or plan ID), refuse ID-shaped, own-ID, existing-ID, uppercase, digit-leading, and newline-bearing `--set` arguments, warn on 15-24 chars and refuse `> 24` chars, and verify `mnemonic_setid` cutover resolution and pre-cutover legacy six-character set-ID grandfathering.
  - Depends on: E-03
  - Expected outcome: All tests in `tests/test_artifact_id_issuance_and_setids.py` and the aligned existing spec tests pass deterministically under the `core` tier.
  - Execution state: pending

- [ ] E-05 Run static, leak, targeted authoring/config/minting pytest, and full core-suite verification across all modified and new files: `ruff check` and `ruff format --check` on the modified/new files, `python3 -m mypy agent_workflows`, `aw check-local-leaks`, the targeted pytest command in `## Required tests / validation`, and bare `python3 -m pytest` (spec `76yeh-wib20` AC-4, AC-5).
  - Depends on: E-04
  - Expected outcome: Static checks, leak checks, targeted spec/backlog/ipd-authoring/config/global-mint tests, and the core pytest suite pass cleanly.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/specs.py::run_new` currently writes `YYYYMMDD-<id6>-01-<id6>-<slug>.spec.md` and `spec_fields["set"] = id6`, and `agent_workflows/specs.py::_existing_spec_ids` still checks `core.is_valid_id6`. Two existing tests (`tests/test_spec_id6_filenames.py::TestSpecProducer.test_new_preview_then_apply_conformant` and `tests/test_specs_date_containment.py`) assert that old `setid == id6` filename shape and patch `specs.core.mint_id6`.
- `agent_workflows/backlog.py::run_new` currently calls `core.mint_id6` before input validation and defaults `item.set = _setid_arg or item.id` when `--set` is omitted; backlog graduation status transitions (`backlog.run_set`) delegate to `status_set.run_set_command`, while graduated plan creation lives in `agent_workflows/ipd_authoring.py::run_scaffold` (`--from-backlog`).
- `agent_workflows/artifact_core.py::generate_id6` already takes an injectable `_rng` parameter and collision set so forced-collision tests stay pure and deterministic; `tests/test_id6_global_mint.py` pins the conservative superset behavior of `global_id6s` / `mint_id6`.
- `agent_workflows/platform_lock.py` exposes `acquire`, `held`, `LockBusy`, `LockHandle`, and `probe_free` (wrapping `filelock` internally) and forbids adding a second `blocking=True` caller: waiting callers poll non-blocking `acquire` with a bounded timeout. Shared cross-worktree lock paths resolve through `agent_workflows/ipd_lifecycle.py::checkout_control_root` (`<control_root>/state/runtime/locks/`).
- `agent_workflows/config.py` keeps committed portable repository policy in `.aw/config/project.json` (round-tripped by `project_schema.parse_portable_policy`'s `unknown_fields`, separate from XDG user `CONFIG_SCHEMA`) and stamps per-repository cutovers solely through `KNOWN_FEATURE_CUTOVERS` + `resolve_cutover_date` + `sync_cutovers_on_install`.
- `agent_workflows/artifact_naming.py` is pure and imports only `artifact_core` (import direction flows toward core); `tests/test_backlog.py` uses single-character letter-first `set="s"`, which `MNEMONIC_SETID_RE` permits.

## Findings

| Finding | Evidence | Impact on this plan |
| --- | --- | --- |
| `aw specs new` and `aw backlog new` repeat artifact IDs as `<setid>` | `agent_workflows/specs.py::run_new`, `agent_workflows/cli.py` `p_specs_new`, `agent_workflows/backlog.py::run_new` (`item.set = _setid_arg or item.id`) | Add `--set` to `aw specs new`, derive deterministic mnemonics when `--set` is omitted in both `specs.py` and `backlog.py`, and update `tests/test_spec_id6_filenames.py` and `tests/test_specs_date_containment.py` |
| Current `mint_id6` scan and `artifact_meta.create` are unlocked and separate | `agent_workflows/artifact_core.py::mint_id6`, `agent_workflows/ipd_lifecycle.py::checkout_control_root`, `agent_workflows/platform_lock.py::acquire` | Hold a bounded-poll checkout control-root lock across BOTH occupied-ID scan (including sibling linked worktrees) and `artifact_meta.create` without creating an orphanable reservation file |
| Letter-first mnemonic `<setid>` is syntactically disjoint from `MNCuVCu-CuVCuMN` | Spec `76yeh-wib20` R1/R2 (`[1-9][0-9]...` vs. letter-first `MNEMONIC_SETID_RE` with `re.ASCII`) | Eliminates new ID vs. set ID collisions while preserving valid short letter-first set IDs (such as `"s"`) and zero-margin `> 24` length rules |
| Prerequisite `25gob-ceh80` is `REJECT - NEEDS REPLAN` and `check_engine.py` `check.setid-mnemonic` has no Set owner | `.aw/records/reviews/20261127-artifact-ids-00-12cub-gaj65-...review.md` Round 2, `.aw/records/reviews/20261127-artifact-ids-02-25gob-ceh80-...review.md` Round 2, `agent_workflows/check_engine.py::check_setid_length` | Escalated as blocking `OQ-01` (`F-06`) for human decision on splitting `57wuc-fon53`, assigning `check_engine.py` mnemonic-setid enforcement, and re-gating onto `02d`/`02e` |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    A["config.py & artifact_core.py: project.json issuance gate, mnemonic_setid cutover, cross-worktree lock-guarded allocate_and_create"] --> B["artifact_naming.py: pure MNEMONIC_SETID_RE validator, derive_mnemonic_set_id, grandfathering predicate"]
    B --> C["specs.py, backlog.py, ipd_authoring.py, cli.py: wire lock-guarded allocator and mnemonic setid rules"]
    C --> D["tests/test_artifact_id_issuance_and_setids.py + aligned spec tests: spec 76yeh-wib20 AC-4 & AC-5 verification"]
```

1. Add committed `.aw/config/project.json` issuance mode policy (`artifact_ids.issuance_mode`), `KNOWN_FEATURE_CUTOVERS["mnemonic_setid"]`, and `validate_setid_for_authoring` in `config.py`, plus `generate_id10`, `artifact_allocation_lock`, `allocate_artifact_id`, and `allocate_and_create` in `artifact_core.py`.
2. Add pure mnemonic `<setid>` syntax validation, conflict checking, deterministic derivation, and pre-cutover grandfathering helpers in `artifact_naming.py`.
3. Update `specs.py`, `backlog.py`, `ipd_authoring.py`, and `cli.py` to allocate IDs and create records under the lock-guarded issuance gate and enforce/derive mnemonic `<setid>` values.
4. Add `tests/test_artifact_id_issuance_and_setids.py`, align the two existing `aw specs new` filename tests, and run full verification.

## Deferred / out of scope (with reason)

- Core dual-format grammar and readers: owned by Order 01 (`93day-tot39`).
  - Carrier: 93day-tot39
- Dual-format checks, lint, runners, and ~28 consumer modules (`02a`..`02e` replacing superseded `25gob-ceh80`), plus remaining five minting modules (`releases.py`, `prompts.py`, `research_cmd.py`, `set_records.py`, `artifact_rename.py`, upcoming Order `03b`): tracked under orchestrator `12cub-gaj65` replanning.
  - Carrier: 12cub-gaj65
- Opt-in enablement preflight, pause flow, mixed-format repo rehearsal, and standing spec/migration docs sync: owned by Order 04 (`62tim-vaj20`).
  - Carrier: 62tim-vaj20

## Scope check

- Over-scope: none. This plan keeps the default issuance mode at legacy `id6` until explicitly enabled via Order 04 (`62tim-vaj20`) or `.aw/config/project.json` configuration.
- Under-scope: REPLAN (`OQ-01` resolved 2026-12-04 as Option 1; finding `F-06` `REPLAN`). Adding the two existing spec tests that break when `aw specs new` stops repeating `id6` in `<setid>` (`tests/test_spec_id6_filenames.py`, `tests/test_specs_date_containment.py`) brings `57wuc-fon53` to 10 work files across two separable subsystems; `agent_workflows/check_engine.py`'s post-cutover `aw check` mnemonic `<setid>` enforcement (`spec 76yeh-wib20` R2.3, R2.6, AC-4) currently has no owner in Set `artifact-ids`; and `57wuc-fon53`'s `item_dependencies` still points at superseded `executed:25gob-ceh80`. Per the maintainer's Option 1 decision, `57wuc-fon53` is rejected for replanning: split `57wuc-fon53` into two smaller child plans (`03a1` config/issuance gate + cross-worktree lock-guarded allocator, and `03a2` mnemonic `<setid>` helpers, `specs`/`backlog`/`ipd_authoring`/`cli` wiring, the 2 spec tests, and `check_engine.py` post-cutover mnemonic `<setid>` enforcement) cleanly gated on `02d`/`02e`, update orchestrator `12cub-gaj65`, and supersede `57wuc-fon53` (see review record Round 2 breakdown).

## Required tests / validation

- `python3 -m pytest -v tests/test_artifact_id_issuance_and_setids.py tests/test_spec_id6_filenames.py tests/test_specs_date_containment.py tests/test_specs_verbs.py tests/test_specs_from_backlog.py tests/test_backlog.py tests/test_ipd_authoring.py tests/test_id6_global_mint.py tests/test_config.py`
- `ruff check` and `ruff format --check` on `agent_workflows/config.py`, `agent_workflows/artifact_core.py`, `agent_workflows/artifact_naming.py`, `agent_workflows/specs.py`, `agent_workflows/backlog.py`, `agent_workflows/ipd_authoring.py`, `agent_workflows/cli.py`, `tests/test_artifact_id_issuance_and_setids.py`, `tests/test_spec_id6_filenames.py`, and `tests/test_specs_date_containment.py`
- `python3 -m mypy agent_workflows`
- `aw check-local-leaks`
- Bare `python3 -m pytest`

## Spec / documentation sync

- Updates `aw specs new --help` in `agent_workflows/cli.py` (with zero em/en dashes) and the stale `validate_setid_length_for_authoring` docstring in `agent_workflows/config.py`. Updating existing naming, organization, and metadata specs and migration workflow docs is owned by Order 04 (`62tim-vaj20`).

## Open questions

### OQ-01: Should `57wuc-fon53` be split into two smaller plans (alongside Set `artifact-ids` replanning), and which plan should own the `check_engine.py` post-cutover mnemonic `<setid>` check?

- Blocking: yes
- Status: resolved
- Finding: F-06
- Owner: maintainer
- Resolution or deferral rationale: Static code and Set-consistency audit during Round 1 review found three coupled scope/dependency issues: (1) updating `aw specs new` to emit mnemonic `<setid>` values breaks two existing spec tests (`tests/test_spec_id6_filenames.py::TestSpecProducer.test_new_preview_then_apply_conformant` and `tests/test_specs_date_containment.py`), expanding `57wuc-fon53` to 10 work files across two distinct subsystems (config/issuance gate + cross-worktree lock-guarded allocator vs. mnemonic `<setid>` helpers + `specs`/`backlog`/`ipd_authoring`/`cli` wiring); (2) spec `76yeh-wib20` R2.3, R2.6, and AC-4 require `aw check` (`agent_workflows/check_engine.py`) to reject post-cutover non-mnemonic/ID-shaped `<setid>` values while grandfathering pre-cutover legacy six-character set IDs using `cutovers.mnemonic_setid`, yet zero plans in Set `artifact-ids` currently own adding this check rule to `check_engine.py`; and (3) `57wuc-fon53`'s `item_dependencies` still points at `executed:25gob-ceh80`, which was marked `REJECT - NEEDS REPLAN` / `no-go` on 2026-12-04 to be split into `02a`..`02e` and superseded. Recommended answer (strength: medium): split `57wuc-fon53` (`REJECT - NEEDS REPLAN` / `no-go`) into two right-sized child plans inside the ongoing `12cub-gaj65` Set replanning, Order `03a1` (per-repo issuance gate, `mnemonic_setid` cutover, and cross-worktree lock-guarded `MNCuVCu-CuVCuMN` allocator in `config.py` and `artifact_core.py`) and Order `03a2` (pure mnemonic `<setid>` helpers in `artifact_naming.py`, `specs.py`/`backlog.py`/`ipd_authoring.py`/`cli.py` wiring, the two existing spec tests, and the `check_engine.py` post-cutover mnemonic `<setid>` check, or place the `check_engine.py` check in upcoming Order `03b`), so both replacement plans start cleanly gated on `02d`/`02e` and stay well within the 8-work-file guideline. RESOLVED 2026-12-04 by the user via /askme: Option 1 (split 57wuc-fon53 into 03a1 for config/issuance gate and cross-worktree lock-guarded allocator, and 03a2 for mnemonic set-ID helpers, specs/backlog/ipd_authoring/cli wiring, the 2 spec tests, and the check_engine.py post-cutover mnemonic set-ID check, cleanly gated on 02d/02e inside Set artifact-ids replanning). No reason was given.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result (which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste test output from `tests/test_artifact_id_issuance_and_setids.py` proving `config.get_artifact_id_issuance_mode` (`id6` default, `id10` opt-in, malformed-value warning fallback), `KNOWN_FEATURE_CUTOVERS["mnemonic_setid"]` resolution, `generate_id10` uniformity/forced collision against a terminal/archived ID/exhaustion raising `ArtifactIdAllocationError`, two concurrent threads and two linked git worktrees sharing one checkout control-root lock (`artifact_allocation_lock`) seeded with the same candidate unable to both publish it, and interrupted pre-commit creation / dry-run leaving at most one artifact and zero orphaned reservations (spec `76yeh-wib20` R2.6, R3.1-R3.5, R4.2, AC-5).
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste `python3 -c` and test output from `tests/test_artifact_id_issuance_and_setids.py` proving `artifact_naming.validate_mnemonic_set_id` accepts valid letter-first mnemonics (`artifact-ids`, `metastore`, `"s"`), warns on 15-24 chars, refuses `> 24` chars and invalid/ID-shaped/colliding values (`43bim-tox82`, own ID, existing repo ID, uppercase, digit-leading, trailing newline), `derive_mnemonic_set_id` handles normal and digit-leading titles plus `forbidden_ids` collisions deterministically, and `is_grandfathered_legacy_setid` with `resolve_cutover_date(..., "mnemonic_setid")` grandfathers pre-cutover legacy six-character set IDs (spec `76yeh-wib20` R2.1-R2.6, AC-4).
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `aw specs new --help` showing `--set` (with zero em/en dashes), plus test output from `tests/test_artifact_id_issuance_and_setids.py`, `tests/test_spec_id6_filenames.py`, `tests/test_specs_date_containment.py`, `tests/test_backlog.py`, and `tests/test_ipd_authoring.py` proving `aw specs new` (with and without `--set`), `aw backlog new` (with and without `--set`), and `aw ipd scaffold` (including `--from-backlog`) write `YYYYMMDD-<mnemonic>-01-<id>-<slug>` filenames and metadata under both `id6` and `id10` issuance modes while refusing ID-shaped or backlog-ID `<setid>` values (spec `76yeh-wib20` R2.1-R2.5, R3.1-R3.5, R4.2, AC-4, AC-5).
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste `python3 -m pytest -v tests/test_artifact_id_issuance_and_setids.py tests/test_spec_id6_filenames.py tests/test_specs_date_containment.py` showing every test node for `config`, `artifact_core`, `artifact_naming`, `specs`, `backlog`, `ipd_authoring`, and `cli` PASSED (0 failed) under `@pytest.mark.core` (spec `76yeh-wib20` AC-4, AC-5), and `rg -n "^(import|from) (inspect|ast)\b" tests/test_artifact_id_issuance_and_setids.py` returning exit 1.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: paste passing output of `ruff check` and `ruff format --check` on `agent_workflows/config.py`, `agent_workflows/artifact_core.py`, `agent_workflows/artifact_naming.py`, `agent_workflows/specs.py`, `agent_workflows/backlog.py`, `agent_workflows/ipd_authoring.py`, `agent_workflows/cli.py`, `tests/test_artifact_id_issuance_and_setids.py`, `tests/test_spec_id6_filenames.py`, and `tests/test_specs_date_containment.py`, `python3 -m mypy agent_workflows`, `aw check-local-leaks`, the targeted pytest pass over `tests/test_artifact_id_issuance_and_setids.py`, `tests/test_spec_id6_filenames.py`, `tests/test_specs_date_containment.py`, `tests/test_specs_verbs.py`, `tests/test_specs_from_backlog.py`, `tests/test_backlog.py`, `tests/test_ipd_authoring.py`, `tests/test_id6_global_mint.py`, and `tests/test_config.py`, and the summary line of bare `python3 -m pytest` (spec `76yeh-wib20` AC-4, AC-5).
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:
1. **Approval & prerequisite gate (REPLAN / NO-GO):** Per the maintainer's 2026-12-04 Option 1 decision on `OQ-01` (finding `F-06` `REPLAN`), do NOT approve or execute `57wuc-fon53` directly as a single 10-file plan. Replace it during Set `artifact-ids` replanning with two focused child plans (`03a1` for `.aw/config/project.json` issuance gate, `mnemonic_setid` cutover, and cross-worktree lock-guarded allocator; `03a2` for pure mnemonic `<setid>` helpers, `specs`/`backlog`/`ipd_authoring`/`cli` wiring, the 2 existing spec tests, and the `check_engine.py` post-cutover mnemonic `<setid>` check), update orchestrator `12cub-gaj65`, and supersede `57wuc-fon53`. Replacement children execute only after human approval (`status: approved`), governing spec `76yeh-wib20` approval, and `executed:<02d>` / `executed:<02e>`.
2. **Scope fence:** Limit all edits to declared `scope_paths` (recorded in `.aw/records/meta/57wuc-fon53.jsonl`, inspected with `aw show 57wuc-fon53`). Any necessary extra path (such as `tests/test_spec_id6_filenames.py` and `tests/test_specs_date_containment.py` if not added to `scope_paths` during `OQ-01` resolution) or omitted declared path must be justified via `--scope-reason` / `--scope-ack` at finalize time.
3. **Validation honesty (hard MUST):** Paste actual post-final-edit command output into every `V-01..V-05` `Observed evidence:` field after re-running every required check. Never mark a `V-*` item `pass` from memory or before the final edit.
4. **Isolation, commit, and push hygiene:** Do all editing, test runs, and commits inside an isolated git worktree (never edit directly on `main`). Commit only modified paths through `aw commit 57wuc-fon53 -- <paths>` (never raw `git commit`, `git add -A`, `-a`, or `--no-verify`), and never push, tag, or release without an explicit human directive.
5. **Lifecycle transition (conditional ownership):** When run under a runner (`aw oc run` / `aw agy run`), the runner owns the terminal transition to `.aw/records/plans/executed/`; do NOT run `aw ipd finalize` or `git mv` into `executed/`. In a standalone (non-runner) execution after all `E-*` are `performed` and all `V-*` are `pass`, finalize via `aw ipd finalize 57wuc-fon53 --apply` (never raw `git mv`).
