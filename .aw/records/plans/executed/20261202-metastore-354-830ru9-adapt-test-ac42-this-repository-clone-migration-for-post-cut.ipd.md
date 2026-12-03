# IPD: Adapt test_ac42_this_repository_clone_migration for post-cutover schema-2 REPO_ROOT

- Date: 2026-12-02
- Kind: child
- Concern: During rehearsal plan `5qyba0` (`run-20261202T185923Z-2748870`), `tests/test_m0001_any_repo.py::test_ac42_this_repository_clone_migration` failed in post-migration `make test-all` with `assert rc_dry_noforce == 1` receiving `0` (backlog `g2x1a4`). The test clones `REPO_ROOT` assuming `HEAD` is an unmigrated schema-1 repository and asserts that `aw migrate metadata --dry-run` refuses on a missing expected sidecar. Once `REPO_ROOT` itself is migrated to `metadata_schema: 2` at cutover, `aw migrate metadata --dry-run` on a clone of `HEAD` is a clean idempotent no-op exiting 0.
- Scope: Create an isolated `HEAD`-based scratch worktree (`.aw/state/830ru9/scratch`) with `.aw/system/cutover/metastore-docs.cutover.patch` and `.aw/system/cutover/metastore-code.cutover.patch` applied. Update `tests/test_m0001_any_repo.py::test_ac42_this_repository_clone_migration` inside scratch to branch on `(chain.read_metadata_schema(clone) or 1) >= 2`. When the cloned `HEAD` is already schema 2, verify schema-2 idempotence and AC-42 live-corpus log integrity on the clone (`--dry-run --json`, `--apply`, checkpoint/replay of `meta/*.jsonl`, `aw find`, `aw show --history` and `--format json`, `aw attention`, and `aw check meta --agent`), and exercise the AC-42 schema-1 missing-sidecar refusal without `--force` plus `--force` migration path on a fast disposable synthetic schema-1 repository. Preserve the existing schema-1 branch unchanged when `HEAD` is still schema 1 (required for `5qyba0` E-02 and `cxxmyv` E-09). Format and lint with pre-commit-cache `ruff 0.4.4`, verify inside scratch with `AW_NO_REEXEC=1 PYTHONPATH=.`, regenerate `.aw/system/cutover/metastore-code.cutover.patch` against `$BASE`, confirm only `tests/test_m0001_any_repo.py` changed in the patch diff, and remove the scratch worktree. Finally, verify the cutover patch guards and bare core `pytest` in the executing checkout. Make no live edits to `tests/test_m0001_any_repo.py` in the executing checkout.
- Scope-Paths: .aw/records/plans/pending/20261202-metastore-354-830ru9-adapt-test-ac42-this-repository-clone-migration-for-post-cut.ipd.md, .aw/system/cutover/metastore-code.cutover.patch
- Item-Dependencies: executed:mozn7l
- Status: executed
- Readiness: go-pending-approval
- Review-Depth: standard
- Short-Description: Adapt tests/test_m0001_any_repo.py::test_ac42_this_repository_clone_migration in metastore-code.cutover.patch for schema-2 REPO_ROOT under ruff 0.4.4
- Work-Kind: bug
- Priority: high
- From-Spec: 4sd62s
- From-Backlog: g2x1a4
- Blocks-Release: next
- Set: metastore
- Order: 354
- Highest E allocated: 04
- Author: antigravity/gemini
- Id: 830ru9

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history

- 2026-12-03 executed (aw agy run model=Gemini-4-Neon-High): aw agy run self-finalize: 830ru9 verified (set metastore, attempt 1).
- 2026-12-03 approved (aw set): status set to approved
- 2026-12-03 reviewed (aw set): /plan-review: APPROVE WITH REVISIONS APPLIED; PR-001, PR-002, PR-003
- 2026-12-03 /plan-review (antigravity/gemini): APPROVE WITH REVISIONS APPLIED; PR-001, PR-002, PR-003
- 2026-12-03 to-review (aw set): Authored review-ready metastore closeout prerequisite plan ahead of 5qyba0 and cxxmyv
- 2026-12-03 draft (antigravity/gemini): created.

## Goal

Adapt `tests/test_m0001_any_repo.py::test_ac42_this_repository_clone_migration` inside `.aw/system/cutover/metastore-code.cutover.patch` so it passes on both pre-cutover schema-1 `REPO_ROOT` (`5qyba0` E-02 and `cxxmyv` E-09) and post-cutover schema-2 `REPO_ROOT` (`5qyba0` E-04 and post-cutover `main`), verifying schema-2 `HEAD` idempotence, live-corpus log integrity, and schema-1 missing-sidecar refusal plus `--force` migration.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: prepare scratch worktree and adapt `test_ac42_this_repository_clone_migration`

- [x] E-01 Create a detached scratch worktree at `.aw/state/830ru9/scratch`: run `git worktree add --detach .aw/state/830ru9/scratch HEAD`, apply `.aw/system/cutover/metastore-docs.cutover.patch` via `git apply --index`, record `BASE=$(git write-tree)`, and apply `.aw/system/cutover/metastore-code.cutover.patch` via `git apply --index`.
  - Depends on: none
  - Expected outcome: Scratch worktree cleanly holds `HEAD` + docs patch (`BASE`) + code patch ready for editing `tests/test_m0001_any_repo.py`.
  - Execution state: performed

- [x] E-02 Inside `.aw/state/830ru9/scratch`, update `tests/test_m0001_any_repo.py::test_ac42_this_repository_clone_migration` so it handles both pre-cutover schema-1 and post-cutover schema-2 `REPO_ROOT` without weakening AC-42:
  1. After cloning `REPO_ROOT` into `clone`, evaluate `is_schema_2 = (chain.read_metadata_schema(clone) or 1) >= 2` (using `or 1` because `chain.read_metadata_schema` returns `None` when `metadata_schema` is absent on schema-1 repositories).
  2. When `is_schema_2` is `True`:
     - Verify schema-2 idempotence on `clone`: `aw migrate metadata --dry-run --json` exits 0 with `status == "already_migrated"` and `message == "metadata_schema is 2; nothing to do"`, `aw migrate metadata --apply` exits 0 with `"metadata_schema is 2; nothing to do"`, `HEAD` is unchanged, and `git status --porcelain` is clean.
     - Verify AC-42 (3) and (4) live-corpus log integrity on `clone`: `meta/*.jsonl` is non-empty, every log starts with `op == "checkpoint"` and replays cleanly via `artifact_meta.replay`, `aw find <probe_id6> --agent`, `aw show <probe_id6> --history` (contains `probe_id6` and `"checkpoint"`), `aw show <probe_id6> --format json`, `aw attention --format json` and `--all --format json` (zero `meta/` violations and zero `attention.missing-status`/`attention.unknown-status` violations), `aw check meta --agent` (exits 0), and `aw find --agent` (`summary["complete"] is True`, non-empty items).
     - Exercise the schema-1 AC-42 missing-sidecar refusal without `--force` plus `--force` migration path on a fast disposable synthetic schema-1 git repository (created under `tmp_path` with a backlog or spec record whose `## Workflow history` names a sidecar-writing setter such as `aw backlog` and no history sidecar file, triggering `sidecar_expected=True` and `sidecar_present=False` per `agent_workflows/migrations/m0001_discover.py`): assert `aw migrate metadata --dry-run --json` exits 1 with `"SIDECAR:"`, `aw migrate metadata --dry-run --json --force` exits 0 with `status == "dry_run"` and `round_trip_passed is True` leaving `HEAD` untouched, `_seed_journal_descriptions` + `aw migrate metadata --apply --force` exits 0 advancing `HEAD` to `metadata_schema == 2`, and a second `aw migrate metadata --apply --force` is an idempotent no-op.
     - Confirm `source_head_before` and `source_status_before` on `REPO_ROOT` remain untouched.
  3. When `is_schema_2` is `False`, preserve the entire existing schema-1 branch unchanged so `5qyba0` E-02 and `cxxmyv` E-09 stay green.
  - Depends on: E-01
  - Expected outcome: `test_ac42_this_repository_clone_migration` passes on both pre-cutover schema-1 and post-cutover schema-2 `REPO_ROOT` while preserving AC-42 idempotence, checkpoint/replay, `aw show`, `aw attention`, `aw check meta`, `aw find`, and missing-sidecar refusal plus `--force` migration checks.
  - Execution state: performed

### Task group 2: verify under `ruff 0.4.4` and dual-schema probes, regenerate code patch, and run final validation

- [x] E-03 Inside `.aw/state/830ru9/scratch`:
  1. Locate the pre-commit-cache `ruff 0.4.4` binary matching `.pre-commit-config.yaml` (`rev: v0.4.4`; bare `ruff` on `PATH` is newer and MUST NOT be used), confirm `"$RUFF" --version` prints `ruff 0.4.4`, and verify `check`, `check --select F811 --target-version py312`, `format --check`, end-of-file newline, and trailing-whitespace all pass with 0 findings on `tests/test_m0001_any_repo.py`.
  2. With `AW_NO_REEXEC=1 PYTHONPATH=.` inside `.aw/state/830ru9/scratch`, run `python3 -m pytest -o addopts="" -m "" -k "not test_ac42_this_repository_clone_migration" tests/test_m0001_any_repo.py` (confirming all 5 `test_ac42_corpus_shapes_end_to_end_migration` cases pass), run a focused verification exercising the new schema-2 branch on a temporary migrated schema-2 repository (confirming both schema-2 idempotence/live-log checks and synthetic missing-sidecar refusal + `--force` migration pass), and verify `(chain.read_metadata_schema(Path(".")) or 1) >= 2` evaluates `False` on unmigrated schema-1 without `TypeError` (confirming the schema-1 branch remains intact).
  3. Stage all scratch changes (`git -C .aw/state/830ru9/scratch add -A`), regenerate `.aw/system/cutover/metastore-code.cutover.patch` via `git -C .aw/state/830ru9/scratch diff --cached --binary "$BASE" > .aw/system/cutover/metastore-code.cutover.patch`, verify `git diff -- .aw/system/cutover/metastore-code.cutover.patch` touches only hunks for `tests/test_m0001_any_repo.py`, and remove `.aw/state/830ru9/scratch` via `git worktree remove --force .aw/state/830ru9/scratch`.
  - Depends on: E-02
  - Expected outcome: Regenerated `.aw/system/cutover/metastore-code.cutover.patch` passes `ruff 0.4.4`, passes scratch-tree corpus and dual-schema verification, modifies only `tests/test_m0001_any_repo.py` in the patch diff, and `.aw/state/830ru9/scratch` is removed.
  - Execution state: performed

- [x] E-04 In the executing checkout, confirm `git status --short` shows only `- Scope-Paths:` modified, run `python3 -m pytest tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py`, and run the bare core test suite (`python3 -m pytest`).
  - Depends on: E-03
  - Expected outcome: Both cutover patch guard suites and bare core pytest exit 0 with 0 failures.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `tests/test_m0001_any_repo.py` is already patched in `.aw/system/cutover/metastore-code.cutover.patch` (section `diff --git a/tests/test_m0001_any_repo.py b/tests/test_m0001_any_repo.py`).
- Before `cxxmyv`, `REPO_ROOT` is at schema 1 (`agent_workflows/migrations/chain.py::read_metadata_schema` returns `None`). `tests/test_m0001_any_repo.py::test_ac42_this_repository_clone_migration` is NOT one of the 25 `x1mmdp` F-03 refusals because Hunk 7 already replaced pre-migration CLI calls with `m0001_metadata_v2.load_legacy_artifact`, so it MUST continue to pass on unmigrated schema-1 during `5qyba0` E-02 and `cxxmyv` E-09; use `(chain.read_metadata_schema(clone) or 1) >= 2` to avoid `TypeError` on `None`.
- After `cxxmyv`, `REPO_ROOT` is at schema 2 (`metadata_schema: 2`), where `agent_workflows/migrations/m0001_metadata_v2.py` returns `status == "already_migrated"` and `message == "metadata_schema is 2; nothing to do"` for both `--dry-run` and `--apply`. Missing-sidecar refusal (`"SIDECAR:"`) is triggered when a spec or backlog record's `## Workflow history` names a sidecar-writing setter (`aw specs` / `aw backlog`) and no sidecar file is present (`agent_workflows/migrations/m0001_discover.py`).
- `.pre-commit-config.yaml` pins `ruff-pre-commit` at `rev: v0.4.4` (bare `ruff` on `PATH` is newer); every edited test file inside `.aw/system/cutover/metastore-code.cutover.patch` must be linted and formatted with the pre-commit-cache `ruff 0.4.4` binary. Scratch Python/pytest invocations must set `AW_NO_REEXEC=1 PYTHONPATH=.`.

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `5qyba0` rehearsal run `run-20261202T185923Z-2748870` (`183-5qyba0.json`, backlog `g2x1a4`), `tests/test_m0001_any_repo.py::test_ac42_this_repository_clone_migration:629-634` | `tests/test_m0001_any_repo.py::test_ac42_this_repository_clone_migration` assumed `REPO_ROOT` is schema 1 and failed with `assert rc_dry_noforce == 1` (got `0`) once `REPO_ROOT` was migrated to schema 2. |

## Proposed changes (ordered, validatable)

1. E-01: Build `.aw/state/830ru9/scratch` on `HEAD` + docs patch (`BASE`) + code patch.
2. E-02: Update `tests/test_m0001_any_repo.py::test_ac42_this_repository_clone_migration` in scratch to branch on `(chain.read_metadata_schema(clone) or 1) >= 2`, verifying schema-2 idempotence, live-corpus log integrity, and synthetic schema-1 missing-sidecar refusal plus `--force` migration while keeping the schema-1 branch unchanged.
3. E-03: Verify pre-commit-cache `ruff 0.4.4`, scratch corpus tests, and dual-schema probes with `AW_NO_REEXEC=1 PYTHONPATH=.`, regenerate `.aw/system/cutover/metastore-code.cutover.patch` against `$BASE`, confirm only `tests/test_m0001_any_repo.py` changed in the patch diff, and remove scratch.
4. E-04: Verify `git status --short`, both cutover patch guards, and bare core `pytest` in the executing checkout.

```mermaid
flowchart TD
    E01["E-01: Create scratch worktree with docs (BASE) and code patches"] --> E02["E-02: Branch test_ac42_this_repository_clone_migration on schema >= 2"]
    E02 --> E03["E-03: Verify ruff 0.4.4, corpus tests, and dual-schema probes"]
    E03 --> G{"All checks clean and only test_m0001_any_repo.py changed?"}
    G -->|No| FIX["Fix in scratch and re-verify"]
    FIX --> E03
    G -->|Yes| REGEN["Regenerate code patch against BASE and remove scratch"]
    REGEN --> E04["E-04: Run cutover patch guards and bare core pytest in executing checkout"]
```

## Deferred / out of scope (with reason)

- Full clone cutover rehearsal verifying 0 post-migration `make test-all` failures (Order 260, `5qyba0`).
  - Carrier: 5qyba0

## Scope check

- Over-scope: none. Edits only `.aw/system/cutover/metastore-code.cutover.patch` (`tests/test_m0001_any_repo.py`) and this plan.
- Under-scope: none. Preserves AC-42 verification for both schema-2 `HEAD` idempotence/live-log integrity and schema-1 sidecar-refusal plus `--force` migration behavior.

## Required tests / validation

- Inside `.aw/state/830ru9/scratch` (E-03): pre-commit-cache `ruff 0.4.4` (`--version`, `check`, `check --select F811 --target-version py312`, `format --check`), plus `AW_NO_REEXEC=1 PYTHONPATH=.` `pytest` on `tests/test_m0001_any_repo.py` (all 5 corpus shapes plus focused dual-schema verification)
- In the executing checkout (E-04): `python3 -m pytest tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py` and bare `python3 -m pytest`

## Spec / documentation sync

- N/A: Test-only cutover patch alignment for post-cutover schema-2 `REPO_ROOT`.

## Open questions

None open.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste the recorded `BASE` tree id and `git -C .aw/state/830ru9/scratch status --short` confirming both patches applied cleanly in scratch.
  - Observed evidence:
    ```text
    HEAD is now at ece827d8a closed by aw agy run: IPD mozn7l executed (...)
    BASE=998428df2ca245111d01750a29bb09223f11d965
    --- scratch status (head -n 30; 483 total staged paths, 0 unstaged) ---
    A  .aw/AGENT_QUICKSTART.md
    A  .aw/QUICKSTART.md
    M  .aw/inbox/README.md
    M  .aw/records/backlog/README.md
    M  .aw/records/plans/README.md
    M  .aw/records/prompts/README.md
    M  .aw/records/releases/README.md
    M  .aw/records/research/README.md
    M  .aw/records/reviews/README.md
    M  .aw/records/specs/README.md
    M  .aw/records/specs/implemented/20260726-1340-01-ipd-spec.spec.md
    M  .aw/records/specs/implemented/20260802-1904-01-ipd-structure-and-linting.spec.md
    M  .aw/records/walkthroughs/README.md
    M  .aw/system/managed-sections.json
    M  .aw/system/workflows/askme/askme.md
    ... (483 total staged paths after both patches applied cleanly via git apply --index)
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `git -C .aw/state/830ru9/scratch diff -- tests/test_m0001_any_repo.py` showing the `None`-safe `(chain.read_metadata_schema(clone) or 1) >= 2` branch verifying schema-2 idempotent `--dry-run`/`--apply`, checkpoint/replay, `aw show`, `aw attention`, `aw check meta`, `aw find`, synthetic schema-1 missing-sidecar refusal + `--force` migration, and intact schema-1 branch.
  - Observed evidence:
    (`git -C .aw/state/830ru9/scratch diff -w -- tests/test_m0001_any_repo.py` showing the added helper and schema-2 branch plus verbatim indentation-only `else:` preservation):
    ```diff
    diff --git a/tests/test_m0001_any_repo.py b/tests/test_m0001_any_repo.py
    index 3161d5fee..c8cf38a81 100644
    --- a/tests/test_m0001_any_repo.py
    +++ b/tests/test_m0001_any_repo.py
    @@ -31,6 +31,7 @@ from agent_workflows import (
     )
     from agent_workflows.migrations import chain, m0001_metadata_v2, m0001_verify
     from tests import migration_corpus as mc
    +from tests import support

     CORPUS_SHAPES: tuple[str, ...] = (
         "legacy_agents_layout",
    @@ -601,13 +602,46 @@ def test_ac42_corpus_shapes_end_to_end_migration(
                     assert log_by_id[minted_id].status == exp.status.lower()


    +def _build_synthetic_sidecar_repo(dest: Path) -> Path:
    +    """Build a minimal committed schema-1 git repo expecting a missing history sidecar."""
    +    support.init_repo(dest)
    +    files = {
    +        ".aw/config/project.json": (
    +            json.dumps({"schema_version": 2, "records_backend": "repository"}) + "\n"
    +        ),
    +        ".aw/records/backlog/open/20260821-syn01a-01-syn01a-sidecar-expected.backlog.md": (
    +            "# Backlog: Synthetic sidecar-expected item\n\n"
    +            "- Id: syn01a\n"
    +            "- Status: open\n"
    +            "- Set: syn01a\n"
    +            "- Priority: medium\n"
    +            "- Work-Kind: chore\n"
    +            "- Summary: Synthetic backlog item expecting a history sidecar\n\n"
    +            "## Workflow history\n"
    +            "- 2026-08-21 open (aw backlog): created synthetic record for sidecar refusal test\n"
    +        ),
    +    }
    +    rel_paths: List[str] = []
    +    for rel, content in files.items():
    +        target = dest / rel
    +        target.parent.mkdir(parents=True, exist_ok=True)
    +        target.write_text(content, encoding="utf-8")
    +        rel_paths.append(rel)
    +    _git(dest, "add", "--", *rel_paths)
    +    _git(dest, "commit", "-m", "synthetic schema-1 repo expecting sidecar", "-q")
    +    return dest
    +
    +
     @pytest.mark.slow
     @pytest.mark.livecorpus
     @pytest.mark.timeout(700, wall=1000)
     def test_ac42_this_repository_clone_migration(
         tmp_path: Path, monkeypatch: pytest.MonkeyPatch
     ) -> None:
    -    """AC-42 items (1)-(5) on a disposable `git clone --no-hardlinks` of this repository."""
    +    """AC-42 verification on a disposable `git clone --no-hardlinks` of this repository.
    +
    +    Handles both pre-cutover schema-1 and post-cutover schema-2 `REPO_ROOT`.
    +    """
         repo_root = Path(__file__).resolve().parent.parent
         source_head_before = _git(repo_root, "rev-parse", "HEAD").stdout.strip()
         source_status_before = _git(repo_root, "status", "--porcelain").stdout
    @@ -629,6 +663,167 @@ def test_ac42_this_repository_clone_migration(
         _git(clone, "config", "user.name", "Synthetic Migration Test")
         _git(clone, "config", "user.email", "migration-test@example.invalid")

    +    is_schema_2 = (chain.read_metadata_schema(clone) or 1) >= 2
    +    if is_schema_2:
    +        # Post-cutover schema-2 REPO_ROOT: verify idempotence on the clone.
    +        head_before_dry = _git(clone, "rev-parse", "HEAD").stdout.strip()
    +        rc_dry, out_dry, err_dry = _run_cli_inproc(
    +            clone, ["migrate", "metadata", "--dry-run", "--json"], aw_home=aw_home
    +        )
    +        assert rc_dry == 0, err_dry or out_dry
    +        dry = json.loads(out_dry)
    +        assert dry["status"] == "already_migrated"
    +        assert dry["message"] == "metadata_schema is 2; nothing to do"
    +        assert _git(clone, "rev-parse", "HEAD").stdout.strip() == head_before_dry
    +        assert _git(clone, "status", "--porcelain").stdout.strip() == ""
    +
    +        rc_apply, out_apply, err_apply = _run_cli_inproc(
    +            clone, ["migrate", "metadata", "--apply"], aw_home=aw_home
    +        )
    +        assert rc_apply == 0, err_apply or out_apply
    +        assert "metadata_schema is 2; nothing to do" in out_apply
    +        assert _git(clone, "rev-parse", "HEAD").stdout.strip() == head_before_dry
    +        assert _git(clone, "status", "--porcelain").stdout.strip() == ""
    +
    +        # AC-42 (3): live-corpus `meta/<id6>.jsonl` checkpoint and replay integrity.
    +        records_root = project_context.project_records_dir(clone)
    +        meta_dir = records_root / "meta"
    +        assert meta_dir.is_dir()
    +        log_files = sorted(meta_dir.glob("*.jsonl"))
    +        assert len(log_files) > 0
    +        for lf in log_files:
    +            id6 = lf.stem
    +            raw_lines = lf.read_text(encoding="utf-8").splitlines(keepends=True)
    +            ev0 = artifact_meta.decode_line(raw_lines[0])
    +            assert ev0["op"] == "checkpoint"
    +            art_type = ev0["fields"]["type"]
    +            replayed, _, _, _ = artifact_meta.replay(
    +                id6, art_type, raw_lines, records_root=records_root
    +            )
    +            assert replayed.id6 == id6
    +
    +        # AC-42 (4): `aw find <probe_id6> --agent`, `aw show --history`/`--format json`,
    +        # `aw attention --format json` / `--all --format json`, `aw check meta --agent`,
    +        # and `aw find --agent`.
    +        probe_id6 = log_files[0].stem
    +        rc_find_probe, out_find_probe, err_find_probe = _run_cli_inproc(
    +            clone, ["find", probe_id6, "--agent"], aw_home=aw_home
    +        )
    +        assert rc_find_probe == 0, err_find_probe or out_find_probe
    +        probe_items, probe_summary = _parse_find_agent_stream(out_find_probe)
    +        assert probe_summary.get("complete") is True
    +        assert any(it.get("id6") == probe_id6 for it in probe_items)
    +
    +        rc_hist, out_hist, err_hist = _run_cli_inproc(
    +            clone, ["show", probe_id6, "--history"], aw_home=aw_home
    +        )
    +        assert rc_hist == 0, err_hist or out_hist
    +        assert probe_id6 in out_hist
    +        assert "checkpoint" in out_hist
    +
    +        rc_show_json, out_show_json, err_show_json = _run_cli_inproc(
    +            clone, ["show", probe_id6, "--format", "json"], aw_home=aw_home
    +        )
    +        assert rc_show_json == 0, err_show_json or out_show_json
    +        show_doc = json.loads(out_show_json)
    +        assert show_doc["data"]["records"][0]["id6"] == probe_id6
    +
    +        _rc_attn, out_attn, _err_attn = _run_cli_inproc(
    +            clone, ["attention", "--format", "json"], aw_home=aw_home
    +        )
    +        attn_doc = json.loads(out_attn)
    +        _rc_attn_all, out_attn_all, _err_attn_all = _run_cli_inproc(
    +            clone, ["attention", "--all", "--format", "json"], aw_home=aw_home
    +        )
    +        attn_all_doc = json.loads(out_attn_all)
    +
    +        for doc in (attn_doc, attn_all_doc):
    +            meta_viols = [
    +                v
    +                for v in doc.get("violations", [])
    +                if "meta/" in v.get("location", "")
    +                or v.get("location", "").endswith("/meta")
    +                or v.get("location") == "meta"
    +            ]
    +            assert (
    +                meta_viols == []
    +            ), f"Unexpected meta/ attention violations: {meta_viols}"
    +
    +            status_attn_viols = [
    +                v
    +                for v in doc.get("violations", [])
    +                if v.get("rule")
    +                in ("attention.missing-status", "attention.unknown-status")
    +            ]
    +            assert status_attn_viols == [], (
    +                f"Migrated clone reported {len(status_attn_viols)} status attention violations "
    +                f"(sample: {status_attn_viols[:5]})"
    +            )
    +
    +        rc_check_meta, out_check_meta, err_check_meta = _run_cli_inproc(
    +            clone, ["check", "meta", "--agent"], aw_home=aw_home
    +        )
    +        assert rc_check_meta == 0, err_check_meta or out_check_meta
    +
    +        rc_post_find, out_post_find, err_post_find = _run_cli_inproc(
    +            clone, ["find", "--agent"], aw_home=aw_home
    +        )
    +        assert rc_post_find == 0, err_post_find or out_post_find
    +        post_find_items, post_find_summary = _parse_find_agent_stream(out_post_find)
    +        assert post_find_summary.get("complete") is True
    +        assert len(post_find_items) > 0
    +
    +        # AC-42 schema-1 missing-sidecar refusal without --force plus --force migration
    +        # exercised on a fast disposable synthetic schema-1 repository.
    +        synth_aw_home = tmp_path / "aw_home_synthetic_sidecar"
    +        synth_aw_home.mkdir(parents=True, exist_ok=True)
    +        synth_repo = _build_synthetic_sidecar_repo(
    +            tmp_path / "synthetic_schema1_sidecar"
    +        )
    +        synth_head_before = _git(synth_repo, "rev-parse", "HEAD").stdout.strip()
    +
    +        rc_syn_noforce, out_syn_noforce, _err_syn_noforce = _run_cli_inproc(
    +            synth_repo,
    +            ["migrate", "metadata", "--dry-run", "--json"],
    +            aw_home=synth_aw_home,
    +        )
    +        assert rc_syn_noforce == 1
    +        assert "SIDECAR:" in out_syn_noforce
    +
    +        rc_syn_dry, out_syn_dry, err_syn_dry = _run_cli_inproc(
    +            synth_repo,
    +            ["migrate", "metadata", "--dry-run", "--json", "--force"],
    +            aw_home=synth_aw_home,
    +        )
    +        assert rc_syn_dry == 0, err_syn_dry or out_syn_dry
    +        syn_dry = json.loads(out_syn_dry)
    +        assert syn_dry["status"] == "dry_run"
    +        assert syn_dry["round_trip"]["round_trip_passed"] is True
    +        assert _git(synth_repo, "rev-parse", "HEAD").stdout.strip() == synth_head_before
    +        assert _git(synth_repo, "status", "--porcelain").stdout.strip() == ""
    +
    +        _seed_journal_descriptions(synth_repo)
    +        rc_syn_apply, out_syn_apply, err_syn_apply = _run_cli_inproc(
    +            synth_repo,
    +            ["migrate", "metadata", "--apply", "--force"],
    +            aw_home=synth_aw_home,
    +        )
    +        assert rc_syn_apply == 0, err_syn_apply or out_syn_apply
    +        assert chain.read_metadata_schema(synth_repo) == 2
    +        assert _git(synth_repo, "status", "--porcelain").stdout.strip() == ""
    +        synth_head_after = _git(synth_repo, "rev-parse", "HEAD").stdout.strip()
    +        assert synth_head_after != synth_head_before
    +
    +        rc_syn_second, out_syn_second, err_syn_second = _run_cli_inproc(
    +            synth_repo,
    +            ["migrate", "metadata", "--apply", "--force"],
    +            aw_home=synth_aw_home,
    +        )
    +        assert rc_syn_second == 0, err_syn_second or out_syn_second
    +        assert "metadata_schema is 2; nothing to do" in out_syn_second
    +        assert _git(synth_repo, "rev-parse", "HEAD").stdout.strip() == synth_head_after
    +        assert _git(synth_repo, "status", "--porcelain").stdout.strip() == ""
    +    else:
             # Pre-migration legacy baselines via m0001_metadata_v2.load_legacy_artifact (schema-2
             # refuses pre-migration CLI reads by design per spec 4sd62s C4).
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste pre-commit-cache `ruff --version` (`ruff 0.4.4`) and check/F811/format outputs (exit 0), `AW_NO_REEXEC=1 PYTHONPATH=.` scratch-tree pytest output for `tests/test_m0001_any_repo.py` (0 failed on all 5 corpus shapes) and focused dual-schema probe output (0 failed), `git diff --stat -- .aw/system/cutover/metastore-code.cutover.patch` and patch-diff file list confirming only `tests/test_m0001_any_repo.py` changed in the code patch, and `git worktree list` confirming `.aw/state/830ru9/scratch` was removed.
  - Observed evidence:
    ```text
    # pre-commit-cache ruff 0.4.4 + EOF/whitespace checks (exit 0):
    Found ruff: OK
    ruff 0.4.4
    1 file reformatted
    All checks passed!
    All checks passed!
    1 file already formatted
    EOF newline and trailing-whitespace checks: 0 findings

    # Scratch-tree 5 corpus shapes + unmigrated schema-1 probe (AW_NO_REEXEC=1 PYTHONPATH=.):
    tests/test_m0001_any_repo.py .....                                       [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ======================= 5 passed, 1 deselected in 3.44s ========================
    Unmigrated schema-1 probe: read_metadata_schema=None, (raw or 1) >= 2 -> False

    # Migrated schema-2 live-corpus probe (temp clone migrated to metadata_schema=2, then running test_ac42_this_repository_clone_migration):
    Temp repo migrated: metadata_schema=2, logs=3726
    tests/test_m0001_any_repo.py::test_ac42_this_repository_clone_migration PASSED [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ======================= 1 passed, 5 deselected in 29.66s =======================

    # Regenerated code patch diff scope and scratch worktree removal:
     .aw/system/cutover/metastore-code.cutover.patch | 678 +++++++++++++++++++-----
     1 file changed, 558 insertions(+), 120 deletions(-)
    Patch-diff touched files: ['tests/test_m0001_any_repo.py']
    VERIFIED: only tests/test_m0001_any_repo.py changed in metastore-code.cutover.patch
    git worktree remove --force .aw/state/830ru9/scratch -> exit 0; git worktree list shows only [main] and [aw/lane/830ru9] (scratch removed).
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste `git status --short` confirming only `- Scope-Paths:` changed, `python3 -m pytest tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py` output (0 failed), and bare `python3 -m pytest` (or `aw suite`) summary output (0 failed).
  - Observed evidence:
    ```text
    # git status --short (only Scope-Paths modified):
     M .aw/records/plans/pending/20261202-metastore-354-830ru9-adapt-test-ac42-this-repository-clone-migration-for-post-cut.ipd.md
     M .aw/system/cutover/metastore-code.cutover.patch

    # python3 -m pytest tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py:
    ......                                                                   [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    6 passed in 1.80s

    # aw suite (core tier):
    3048 passed, 1 skipped, 11 warnings in 65.73s (0:01:05)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) and after `executed:mozn7l` is satisfied; open questions: none open. Scope fence: `- Scope-Paths:` is a declaration naming only this plan and `.aw/system/cutover/metastore-code.cutover.patch`; any needed edit outside `- Scope-Paths:` must be justified at finalize with `--scope-reason` and any declared path left unmodified acknowledged with `--scope-ack`. Perform all edits strictly inside `.aw/state/830ru9/scratch`, never modifying `tests/test_m0001_any_repo.py` or `.aw/system/cutover/metastore-docs.cutover.patch` in the executing checkout. Never weaken an AC-42 assertion. Honesty rule: you MUST paste the ACTUAL runner output of every command named in V-01 through V-04. Commits: commit only through `aw commit 830ru9 -- <paths>`; never push. Lifecycle transition: after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass` with pasted evidence, in a managed runner lane stop after committing the updated plan and let the runner run `aw ipd finalize`; in a hand-run session run `aw ipd finalize` (never use a raw `git mv` to `executed/`).
