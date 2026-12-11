#!/usr/bin/env python3
"""Behavioral regression tests for Set-shared baselines staging, promotion, retention, and wiring.

Covers planfambls Order 01 (`65raf-qok76`):
- `validate_set_baseline_id`, `set_baselines_shared_dir` (standard `.aw/` vs `clean-delta` / `AW_HOME`
  routing via `ipd_lifecycle.control_state_dir`), and `set_baselines_lane_rel`.
- Two-phase atomic staging in `lane_containment.stage_set_baselines`: empty/absent store, `0444`
  link-independent copies (`st_nlink == 1`, distinct inode), SHA-256 manifest, Phase 1 zero-write
  refusal for symlinks / manifest symlinks / git-tracked destinations, and retry preservation for
  both worker-modified pre-staged files (case (a)) and worker-created files absent from the prior
  manifest (case (b)).
- Write-once integration promotion in `lane_containment.promote_set_baselines`: atomic `0644`
  promotion under per-Set lock, skipping unchanged pre-staged files, idempotent re-promotion,
  conflict non-overwrite (existing different content or modified pre-staged file), symlink refusal
  (including ancestor and promoted-manifest symlinks), and `.aw/state/set-baselines-promoted.json`.
- Retention accounting in `driver_written_lane_paths`, `inventory_lane`, and
  `teardown_lane_if_classified`: clean teardown (both with and without `.aw/.gitignore`), rejection
  of tampered manifests, and preservation (`unknown_untracked`) for unpromoted, modified, and
  conflicting Set baselines.
- End-to-end two-plan Set execution across `oc` and `agy` via `execute_item`, no promotion on
  failed turns, fail-closed `set-baselines-stage-failed`, `retry_deferred_integrations`,
  `reintegrate_lane` (with repo-scoped `project_context` and surfaced conflict warning),
  `aw work begin` staging and freshly created worktree cleanup on exit 2, and prompt purity
  (spec `50wuq-buw14` R1.1, R1.3, and pure-ASCII).
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import stat
import subprocess
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest import mock

import pytest

from agent_workflows import (
    cli,
    ipd_lifecycle,
    lane_containment,
    project_context,
    runner_shared,
    term,
    worktree_lease,
)
from agent_workflows.runners import agy as agy_runipd, oc as oc_runipd
from tests import support
from tests.record_builder import RecordBuilder
from tests.support import coordinator_role


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=repo,
        capture_output=True,
        text=True,
        check=True,
    )


def _init_git_repo(tmp_path: Path, *, with_aw_gitignore: bool = True) -> Path:
    from tests.test_freeze_time_refusal import _init_repo

    repo = _init_repo(tmp_path)
    if with_aw_gitignore:
        aw_gi = repo / ".aw" / ".gitignore"
        aw_gi.parent.mkdir(parents=True, exist_ok=True)
        aw_gi.write_text("/state/\n/worktrees/\n/runs/\n", encoding="utf-8")
        _git(repo, "add", ".aw/.gitignore")
        _git(repo, "commit", "-qm", "add .aw/.gitignore")
    else:
        # Remove any .aw/.gitignore and ignore rules for .aw/state/ so baselines appear untracked.
        gi = repo / ".gitignore"
        if gi.is_file():
            kept = [
                line
                for line in gi.read_text(encoding="utf-8").splitlines()
                if ".aw/state" not in line and "/state/" not in line
            ]
            gi.write_text("\n".join(kept) + "\n", encoding="utf-8")
            _git(repo, "add", ".gitignore")
            _git(repo, "commit", "-qm", "drop .aw/state ignore rule")
    return repo


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _write_complete_receipt(
    run_dir: Path, item: dict[str, Any], attempt: int = 1
) -> None:
    receipt_path = lane_containment.collection_receipt_path(run_dir, item, attempt)
    receipt_path.parent.mkdir(parents=True, exist_ok=True)
    receipt_path.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "status": lane_containment.RECEIPT_COMPLETE,
                "submissions": [],
            },
            indent=2,
        ),
        encoding="utf-8",
    )


# --- Validation and path routing ----------------------------------------------------------------------


def test_validate_set_baseline_id_and_lane_rel() -> None:
    assert lane_containment.validate_set_baseline_id("planfambls") == "planfambls"
    assert lane_containment.validate_set_baseline_id("  my-set_01  ") == "my-set_01"
    for bad in (
        None,
        "",
        "   ",
        ".",
        "..",
        ".git",
        ".GIT",
        "a/b",
        "a\\b",
        "C:drive",
        "c:foo",
        "bad\x00id",
        "bad\nid",
        "bad\x7fid",
    ):
        assert lane_containment.validate_set_baseline_id(bad) is None
        if isinstance(bad, str):
            with pytest.raises(ValueError):
                lane_containment.set_baselines_lane_rel(bad)

    assert (
        lane_containment.set_baselines_lane_rel("planfambls")
        == ".aw/state/set-baselines/planfambls"
    )


def test_set_baselines_shared_dir_routes_standard_vs_clean_delta(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Standard .aw/ repo with .aw/.gitignore routes under <repo>/.aw/state/set-baselines/<set_id>.
    std_repo = _init_git_repo(tmp_path / "std", with_aw_gitignore=True)
    std_dir = lane_containment.set_baselines_shared_dir(std_repo, "planfambls")
    assert (
        std_dir.resolve()
        == (std_repo / ".aw" / "state" / "set-baselines" / "planfambls").resolve()
    )

    # Clean-delta repo routes through control_state_dir under <AW_HOME>/projects/<project_id>/state/...
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    monkeypatch.setenv("AW_HOME", str(aw_home))
    cd_repo = tmp_path / "clean_delta_repo"
    cd_repo.mkdir()
    _git(cd_repo, "init", "-q", "-b", "main")
    _git(cd_repo, "config", "user.name", "Test")
    _git(cd_repo, "config", "user.email", "test@example.com")
    (cd_repo / "README.md").write_text("# clean delta\n", encoding="utf-8")
    _git(cd_repo, "add", "README.md")
    _git(cd_repo, "commit", "-qm", "init")

    fake_ctx = SimpleNamespace(
        delivery_mode="clean-delta",
        records_backend="home",
        effective_aw_home=str(aw_home),
        project_id="proj-clean-delta",
        provenance={"records_backend": {"source": "machine_local_binding"}},
    )
    with mock.patch.object(
        project_context, "resolve_project_context", return_value=fake_ctx
    ):
        cd_dir = lane_containment.set_baselines_shared_dir(cd_repo, "planfambls")
        direct_dir = ipd_lifecycle.control_state_dir(
            cd_repo, lane_containment.SET_BASELINES_DIR_NAME, "planfambls"
        )
    expected = (
        aw_home
        / "projects"
        / "proj-clean-delta"
        / "state"
        / "set-baselines"
        / "planfambls"
    )
    assert cd_dir.resolve() == expected.resolve()
    assert cd_dir == direct_dir

    with pytest.raises(ValueError):
        lane_containment.set_baselines_shared_dir(std_repo, "../escape")


# --- stage_set_baselines ------------------------------------------------------------------------------


def test_stage_set_baselines_empty_or_absent_store_returns_clean_empty(
    tmp_path: Path,
) -> None:
    repo = _init_git_repo(tmp_path)
    handle = worktree_lease.allocate_worktree(repo, "sb1001")
    lane = Path(handle.path)

    # Absent shared store -> clean empty result, no manifest written.
    res_absent = lane_containment.stage_set_baselines(lane, repo, "demo")
    assert res_absent.set_id == "demo"
    assert res_absent.staged == ()
    assert res_absent.invalid == ()
    assert res_absent.manifest_path is None
    assert res_absent.digests == {}
    assert not (lane / lane_containment.SET_BASELINES_MANIFEST_REL).exists()

    # Existing empty directory -> clean empty result, no manifest written.
    shared = lane_containment.set_baselines_shared_dir(repo, "demo")
    shared.mkdir(parents=True, exist_ok=True)
    res_empty = lane_containment.stage_set_baselines(lane, repo, "demo")
    assert res_empty.staged == ()
    assert res_empty.invalid == ()
    assert res_empty.manifest_path is None
    assert not (lane / lane_containment.SET_BASELINES_MANIFEST_REL).exists()


def test_stage_set_baselines_copies_0444_link_independent_and_writes_manifest(
    tmp_path: Path,
) -> None:
    repo = _init_git_repo(tmp_path)
    shared = lane_containment.set_baselines_shared_dir(repo, "metaset")
    f1 = shared / "before" / "metrics.json"
    f2 = shared / "summary.txt"
    f1.parent.mkdir(parents=True, exist_ok=True)
    b1 = b'{"latency_ms": 42}\n'
    b2 = b"baseline summary\n"
    f1.write_bytes(b1)
    f2.write_bytes(b2)

    handle = worktree_lease.allocate_worktree(repo, "sb1002")
    lane = Path(handle.path)

    res = lane_containment.stage_set_baselines(lane, repo, "metaset")
    rel1 = ".aw/state/set-baselines/metaset/before/metrics.json"
    rel2 = ".aw/state/set-baselines/metaset/summary.txt"
    assert res.set_id == "metaset"
    assert res.invalid == ()
    assert res.staged == (rel1, rel2)
    assert (
        res.manifest_path
        == lane.resolve() / lane_containment.SET_BASELINES_MANIFEST_REL
    )
    assert res.manifest_path.is_file()

    for rel, src, payload in ((rel1, f1, b1), (rel2, f2, b2)):
        dst = lane / rel
        assert dst.is_file()
        assert not dst.is_symlink()
        assert dst.read_bytes() == payload
        st = dst.stat()
        assert stat.S_IMODE(st.st_mode) == 0o444
        assert st.st_nlink == 1
        assert st.st_ino != src.stat().st_ino
        assert res.digests[rel] == _sha256_bytes(payload)

    manifest = lane_containment.read_set_baselines_manifest(lane)
    assert manifest == {
        rel1: _sha256_bytes(b1),
        rel2: _sha256_bytes(b2),
    }


def test_stage_set_baselines_phase1_refuses_symlinks_manifest_symlink_and_tracked_zero_writes(
    tmp_path: Path,
) -> None:
    repo = _init_git_repo(tmp_path)
    shared = lane_containment.set_baselines_shared_dir(repo, "badset")
    good = shared / "good.txt"
    good.parent.mkdir(parents=True, exist_ok=True)
    good.write_text("good\n", encoding="utf-8")

    outside = tmp_path / "secret.txt"
    outside.write_text("secret\n", encoding="utf-8")
    bad_link = shared / "leak.txt"
    bad_link.symlink_to(outside)

    handle = worktree_lease.allocate_worktree(repo, "sb1003")
    lane = Path(handle.path)

    # 1. Symlink in shared store -> Phase 1 refuses with ZERO files written to lane.
    res_sym = lane_containment.stage_set_baselines(lane, repo, "badset")
    assert res_sym.staged == ()
    assert ".aw/state/set-baselines/badset/leak.txt" in res_sym.invalid
    assert res_sym.manifest_path is None
    assert not (lane / ".aw/state/set-baselines/badset/good.txt").exists()
    assert not (lane / lane_containment.SET_BASELINES_MANIFEST_REL).exists()

    # Remove symlink, test compromised manifest symlink in lane -> ZERO writes.
    bad_link.unlink()
    manifest_dst = lane / lane_containment.SET_BASELINES_MANIFEST_REL
    manifest_dst.parent.mkdir(parents=True, exist_ok=True)
    manifest_dst.symlink_to(outside)
    res_man = lane_containment.stage_set_baselines(lane, repo, "badset")
    assert res_man.staged == ()
    assert lane_containment.SET_BASELINES_MANIFEST_REL in res_man.invalid
    assert not (lane / ".aw/state/set-baselines/badset/good.txt").exists()
    manifest_dst.unlink()

    # 3. Git-tracked destination in lane -> Phase 1 refuses with ZERO writes.
    tracked_rel = ".aw/state/set-baselines/badset/good.txt"
    tracked_path = lane / tracked_rel
    tracked_path.parent.mkdir(parents=True, exist_ok=True)
    tracked_path.write_text("tracked\n", encoding="utf-8")
    _git(lane, "add", "-f", tracked_rel)
    _git(lane, "commit", "-qm", "track baseline destination")
    other = shared / "other.txt"
    other.write_text("other\n", encoding="utf-8")

    res_tr = lane_containment.stage_set_baselines(lane, repo, "badset")
    assert res_tr.staged == ()
    assert tracked_rel in res_tr.invalid
    assert not (lane / ".aw/state/set-baselines/badset/other.txt").exists()
    assert not (lane / lane_containment.SET_BASELINES_MANIFEST_REL).exists()


def test_stage_set_baselines_retry_preserves_modified_and_worker_created_files(
    tmp_path: Path,
) -> None:
    repo = _init_git_repo(tmp_path)
    shared = lane_containment.set_baselines_shared_dir(repo, "retryset")
    (shared / "pre.txt").parent.mkdir(parents=True, exist_ok=True)
    orig_pre = b"original pre-staged\n"
    (shared / "pre.txt").write_bytes(orig_pre)

    handle = worktree_lease.allocate_worktree(repo, "sb1004")
    lane = Path(handle.path)

    # First staging writes pre.txt (0444) and manifest.
    res1 = lane_containment.stage_set_baselines(lane, repo, "retryset")
    pre_rel = ".aw/state/set-baselines/retryset/pre.txt"
    assert res1.staged == (pre_rel,)
    pre_dst = lane / pre_rel

    # Case (a): worker unseals and modifies pre.txt.
    os.chmod(pre_dst, 0o644)
    pre_dst.write_bytes(b"worker-modified pre\n")

    # Case (b): worker creates new.txt in the lane before a sibling also populates new.txt in shared.
    new_rel = ".aw/state/set-baselines/retryset/new.txt"
    new_dst = lane / new_rel
    new_dst.write_bytes(b"worker-created content\n")
    (shared / "new.txt").write_bytes(b"sibling-promoted content\n")

    # Also add a brand-new shared file fresh.txt to verify normal staging still runs.
    fresh_rel = ".aw/state/set-baselines/retryset/fresh.txt"
    (shared / "fresh.txt").write_bytes(b"fresh shared\n")

    # Retry staging:
    res2 = lane_containment.stage_set_baselines(lane, repo, "retryset")
    assert res2.invalid == ()
    # Case (a) preserved on disk, prior manifest digest retained.
    assert pre_dst.read_bytes() == b"worker-modified pre\n"
    assert res2.digests[pre_rel] == _sha256_bytes(orig_pre)
    # Case (b) preserved on disk AND omitted from both staged manifest and result.staged.
    assert new_dst.read_bytes() == b"worker-created content\n"
    assert new_rel not in res2.staged
    assert new_rel not in res2.digests
    assert new_rel not in lane_containment.read_set_baselines_manifest(lane)
    # Fresh shared file staged normally as 0444.
    assert fresh_rel in res2.staged
    assert (lane / fresh_rel).read_bytes() == b"fresh shared\n"
    assert stat.S_IMODE((lane / fresh_rel).stat().st_mode) == 0o444

    # Promotion detects conflicts on both modified pre-staged (case a) and conflicting worker-created (case b)
    # without overwriting either shared file.
    promo = lane_containment.promote_set_baselines(lane, repo, "retryset")
    assert pre_rel in promo.conflicts
    assert new_rel in promo.conflicts
    assert fresh_rel in promo.skipped_unchanged
    assert (shared / "pre.txt").read_bytes() == orig_pre
    assert (shared / "new.txt").read_bytes() == b"sibling-promoted content\n"

    # Case (b)-only retry skips writing an empty staged manifest when no prior manifest exists.
    handle2 = worktree_lease.allocate_worktree(repo, "sb1005")
    lane2 = Path(handle2.path)
    shared_only = lane_containment.set_baselines_shared_dir(repo, "onlyb")
    shared_only.mkdir(parents=True, exist_ok=True)
    (shared_only / "only.txt").write_bytes(b"shared\n")
    lane2_file = lane2 / ".aw/state/set-baselines/onlyb/only.txt"
    lane2_file.parent.mkdir(parents=True, exist_ok=True)
    lane2_file.write_bytes(b"worker-owned\n")
    res_only_b = lane_containment.stage_set_baselines(lane2, repo, "onlyb")
    assert res_only_b.invalid == ()
    assert res_only_b.staged == ()
    assert res_only_b.manifest_path is None
    assert not (lane2 / lane_containment.SET_BASELINES_MANIFEST_REL).exists()
    assert lane2_file.read_bytes() == b"worker-owned\n"


# --- promote_set_baselines ----------------------------------------------------------------------------


def test_promote_set_baselines_write_once_idempotent_conflict_and_symlinks(
    tmp_path: Path,
) -> None:
    repo = _init_git_repo(tmp_path)
    shared = lane_containment.set_baselines_shared_dir(repo, "promoset")
    shared.mkdir(parents=True, exist_ok=True)
    (shared / "prior.txt").write_bytes(b"prior baseline\n")
    (shared / "same.txt").write_bytes(b"identical\n")
    (shared / "conflict.txt").write_bytes(b"existing shared\n")

    handle = worktree_lease.allocate_worktree(repo, "sb2001")
    lane = Path(handle.path)

    # Pre-stage only prior.txt by removing same/conflict temporarily, or stage all then create new.
    # Better: create a separate set for clean staged vs newly created distinction.
    shared2 = lane_containment.set_baselines_shared_dir(repo, "promoset2")
    shared2.mkdir(parents=True, exist_ok=True)
    (shared2 / "unchanged.txt").write_bytes(b"stay same\n")
    (shared2 / "mod_staged.txt").write_bytes(b"original staged\n")

    st_res = lane_containment.stage_set_baselines(lane, repo, "promoset2")
    assert len(st_res.staged) == 2

    # Populate additional shared files after staging to test idempotent + conflict on newly created lane files.
    (shared2 / "idempotent.txt").write_bytes(b"same bytes\n")
    (shared2 / "conflict.txt").write_bytes(b"keep shared bytes\n")

    lane_dir = lane / ".aw/state/set-baselines/promoset2"
    # Worker modifies pre-staged file:
    mod_p = lane_dir / "mod_staged.txt"
    os.chmod(mod_p, 0o644)
    mod_p.write_bytes(b"tampered staged\n")
    # Worker creates new file, identical file, conflicting file, and symlink:
    (lane_dir / "sub").mkdir(parents=True, exist_ok=True)
    (lane_dir / "sub" / "brand_new.txt").write_bytes(b"brand new bytes\n")
    (lane_dir / "idempotent.txt").write_bytes(b"same bytes\n")
    (lane_dir / "conflict.txt").write_bytes(b"different lane bytes\n")
    outside = tmp_path / "ext.txt"
    outside.write_text("ext\n", encoding="utf-8")
    (lane_dir / "bad_link.txt").symlink_to(outside)

    promo = lane_containment.promote_set_baselines(lane, repo, "promoset2")
    assert promo.set_id == "promoset2"
    assert ".aw/state/set-baselines/promoset2/unchanged.txt" in promo.skipped_unchanged
    assert ".aw/state/set-baselines/promoset2/sub/brand_new.txt" in promo.promoted
    assert ".aw/state/set-baselines/promoset2/idempotent.txt" in promo.promoted
    assert ".aw/state/set-baselines/promoset2/mod_staged.txt" in promo.conflicts
    assert ".aw/state/set-baselines/promoset2/conflict.txt" in promo.conflicts
    assert ".aw/state/set-baselines/promoset2/bad_link.txt" in promo.invalid
    assert (
        promo.manifest_path
        == lane.resolve() / lane_containment.SET_BASELINES_PROMOTED_MANIFEST_REL
    )
    assert promo.manifest_path.is_file()

    # Verify shared store state: new file written with 0644, existing files never overwritten.
    promoted_dst = shared2 / "sub" / "brand_new.txt"
    assert promoted_dst.read_bytes() == b"brand new bytes\n"
    if os.name != "nt":
        assert stat.S_IMODE(promoted_dst.stat().st_mode) == 0o644
    else:
        assert bool(stat.S_IMODE(promoted_dst.stat().st_mode) & stat.S_IWUSR)
    assert (shared2 / "mod_staged.txt").read_bytes() == b"original staged\n"
    assert (shared2 / "conflict.txt").read_bytes() == b"keep shared bytes\n"
    assert not (shared2 / "bad_link.txt").exists()

    # Verify ancestor symlink refusal during promotion.
    handle_sym = worktree_lease.allocate_worktree(repo, "sb2002")
    lane_sym = Path(handle_sym.path)
    target_dir = tmp_path / "outside_dir"
    target_dir.mkdir()
    (target_dir / "x.txt").write_text("x\n", encoding="utf-8")
    anc = lane_sym / ".aw/state/set-baselines"
    anc.parent.mkdir(parents=True, exist_ok=True)
    anc.symlink_to(target_dir)
    res_anc = lane_containment.promote_set_baselines(lane_sym, repo, "symset")
    assert res_anc.promoted == ()
    assert ".aw/state/set-baselines/symset" in res_anc.invalid

    # Verify compromised promoted-manifest symlink is refused without writing through it.
    handle_pm = worktree_lease.allocate_worktree(repo, "sb2003")
    lane_pm = Path(handle_pm.path)
    new_f = lane_pm / ".aw/state/set-baselines/pmset/a.txt"
    new_f.parent.mkdir(parents=True, exist_ok=True)
    new_f.write_bytes(b"hello\n")
    pm_link = lane_pm / lane_containment.SET_BASELINES_PROMOTED_MANIFEST_REL
    pm_link.symlink_to(outside)
    res_pm = lane_containment.promote_set_baselines(lane_pm, repo, "pmset")
    assert lane_containment.SET_BASELINES_PROMOTED_MANIFEST_REL in res_pm.invalid
    assert res_pm.manifest_path is None
    assert outside.read_text(encoding="utf-8") == "ext\n"


# --- driver_written_lane_paths, inventory_lane, teardown_lane_if_classified ---------------------------


@pytest.mark.parametrize("with_aw_gitignore", [True, False])
def test_teardown_and_inventory_clean_after_stage_and_promote(
    tmp_path: Path, with_aw_gitignore: bool
) -> None:
    repo = _init_git_repo(tmp_path, with_aw_gitignore=with_aw_gitignore)
    shared = lane_containment.set_baselines_shared_dir(repo, "tdset")
    shared.mkdir(parents=True, exist_ok=True)
    (shared / "prior.txt").write_bytes(b"prior\n")

    handle = worktree_lease.allocate_worktree(repo, "sb3001")
    lane = Path(handle.path)
    run_dir = repo / ".aw" / "runs" / "run-sb-td"
    item = {
        "position": 1,
        "id6": "sb3001",
        "setid": "tdset",
        "attempts": [{"number": 1}],
    }
    _write_complete_receipt(run_dir, item, 1)

    stage_res = lane_containment.stage_set_baselines(lane, repo, "tdset")
    assert stage_res.invalid == ()

    # Worker writes a new baseline and promotes it.
    new_file = lane / ".aw/state/set-baselines/tdset/after.txt"
    new_file.write_bytes(b"after\n")
    promo_res = lane_containment.promote_set_baselines(lane, repo, "tdset")
    assert promo_res.conflicts == ()
    assert promo_res.invalid == ()
    assert ".aw/state/set-baselines/tdset/after.txt" in promo_res.promoted

    accounted = lane_containment.driver_written_lane_paths(lane)
    assert lane_containment.SET_BASELINES_MANIFEST_REL in accounted
    assert lane_containment.SET_BASELINES_PROMOTED_MANIFEST_REL in accounted
    assert ".aw/state/set-baselines/tdset/prior.txt" in accounted
    assert ".aw/state/set-baselines/tdset/after.txt" in accounted

    inv = lane_containment.inventory_lane(
        lane_root=lane, run_dir=run_dir, item=item, attempt=1, branch=handle.branch
    )
    assert inv.classified, inv.reason
    assert inv.unknown_untracked == ()

    td = lane_containment.teardown_lane_if_classified(
        repo=repo, handle=handle, run_dir=run_dir, item=item, attempt=1
    )
    assert td.torn_down, td.reason
    assert not lane.exists()


def test_inventory_and_teardown_preserve_unpromoted_modified_and_conflicting_baselines(
    tmp_path: Path,
) -> None:
    repo = _init_git_repo(tmp_path, with_aw_gitignore=True)
    shared = lane_containment.set_baselines_shared_dir(repo, "preserveset")
    shared.mkdir(parents=True, exist_ok=True)
    (shared / "staged.txt").write_bytes(b"staged v1\n")
    (shared / "shared_conflict.txt").write_bytes(b"shared canonical\n")

    run_dir = repo / ".aw" / "runs" / "run-sb-preserve"

    # 1. Unpromoted new baseline -> preserved as unknown_untracked even though gitignored.
    h1 = worktree_lease.allocate_worktree(repo, "sb3011")
    lane1 = Path(h1.path)
    item1 = {
        "position": 1,
        "id6": "sb3011",
        "setid": "preserveset",
        "attempts": [{"number": 1}],
    }
    _write_complete_receipt(run_dir, item1, 1)
    unpromoted = lane1 / ".aw/state/set-baselines/preserveset/unpromoted.txt"
    unpromoted.parent.mkdir(parents=True, exist_ok=True)
    unpromoted.write_bytes(b"not promoted yet\n")

    td1 = lane_containment.teardown_lane_if_classified(
        repo=repo, handle=h1, run_dir=run_dir, item=item1, attempt=1
    )
    assert not td1.torn_down
    assert (
        ".aw/state/set-baselines/preserveset/unpromoted.txt"
        in td1.inventory.unknown_untracked
    )
    assert lane1.exists()

    # 2. Worker-modified pre-staged baseline -> preserved as unknown_untracked.
    h2 = worktree_lease.allocate_worktree(repo, "sb3012")
    lane2 = Path(h2.path)
    item2 = {
        "position": 2,
        "id6": "sb3012",
        "setid": "preserveset",
        "attempts": [{"number": 1}],
    }
    _write_complete_receipt(run_dir, item2, 1)
    lane_containment.stage_set_baselines(lane2, repo, "preserveset")
    staged_copy = lane2 / ".aw/state/set-baselines/preserveset/staged.txt"
    os.chmod(staged_copy, 0o644)
    staged_copy.write_bytes(b"modified by worker\n")

    td2 = lane_containment.teardown_lane_if_classified(
        repo=repo, handle=h2, run_dir=run_dir, item=item2, attempt=1
    )
    assert not td2.torn_down
    assert (
        ".aw/state/set-baselines/preserveset/staged.txt"
        in td2.inventory.unknown_untracked
    )
    assert lane2.exists()

    # 3. Conflicting promotion -> preserved as unknown_untracked.
    h3 = worktree_lease.allocate_worktree(repo, "sb3013")
    lane3 = Path(h3.path)
    item3 = {
        "position": 3,
        "id6": "sb3013",
        "setid": "preserveset",
        "attempts": [{"number": 1}],
    }
    _write_complete_receipt(run_dir, item3, 1)
    conf_file = lane3 / ".aw/state/set-baselines/preserveset/shared_conflict.txt"
    conf_file.parent.mkdir(parents=True, exist_ok=True)
    conf_file.write_bytes(b"conflicting worker baseline\n")
    promo3 = lane_containment.promote_set_baselines(lane3, repo, "preserveset")
    assert ".aw/state/set-baselines/preserveset/shared_conflict.txt" in promo3.conflicts

    td3 = lane_containment.teardown_lane_if_classified(
        repo=repo, handle=h3, run_dir=run_dir, item=item3, attempt=1
    )
    assert not td3.torn_down
    assert (
        ".aw/state/set-baselines/preserveset/shared_conflict.txt"
        in td3.inventory.unknown_untracked
    )
    assert lane3.exists()

    # 4. Symlink replacing `.aw/state/set-baselines` itself -> promotion returns invalid and
    #    teardown preserves the lane as unknown_untracked instead of dropping it as ignored.
    h4 = worktree_lease.allocate_worktree(repo, "sb3014")
    lane4 = Path(h4.path)
    item4 = {
        "position": 4,
        "id6": "sb3014",
        "setid": "preserveset",
        "attempts": [{"number": 1}],
    }
    _write_complete_receipt(run_dir, item4, 1)
    outside_dir = tmp_path / "outside_sb_dir"
    outside_dir.mkdir()
    (outside_dir / "x.txt").write_bytes(b"external\n")
    sb_root = lane4 / lane_containment.SET_BASELINES_REL_PREFIX
    sb_root.parent.mkdir(parents=True, exist_ok=True)
    sb_root.symlink_to(outside_dir)
    promo4 = lane_containment.promote_set_baselines(lane4, repo, "preserveset")
    assert ".aw/state/set-baselines/preserveset" in promo4.invalid

    td4 = lane_containment.teardown_lane_if_classified(
        repo=repo, handle=h4, run_dir=run_dir, item=item4, attempt=1
    )
    assert not td4.torn_down
    assert lane_containment.SET_BASELINES_REL_PREFIX in td4.inventory.unknown_untracked
    assert lane4.exists()


def test_tampered_manifests_outside_prefix_are_rejected_by_inventory(
    tmp_path: Path,
) -> None:
    repo = _init_git_repo(tmp_path, with_aw_gitignore=True)
    handle = worktree_lease.allocate_worktree(repo, "sb3020")
    lane = Path(handle.path)
    run_dir = repo / ".aw" / "runs" / "run-sb-tamper"
    item = {
        "position": 1,
        "id6": "sb3020",
        "setid": "tamperset",
        "attempts": [{"number": 1}],
    }
    _write_complete_receipt(run_dir, item, 1)

    # Create an unrelated untracked file that a tampered manifest tries to claim as discardable.
    precious = lane / "untracked_work.txt"
    precious_bytes = b"worker code\n"
    precious.write_bytes(precious_bytes)
    precious_sha = _sha256_bytes(precious_bytes)

    other_set_file = lane / ".aw/state/set-baselines/otherset/x.txt"
    other_set_file.parent.mkdir(parents=True, exist_ok=True)
    other_bytes = b"other set\n"
    other_set_file.write_bytes(other_bytes)
    other_sha = _sha256_bytes(other_bytes)

    staged_manifest = lane / lane_containment.SET_BASELINES_MANIFEST_REL
    staged_manifest.parent.mkdir(parents=True, exist_ok=True)
    staged_manifest.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "set_id": "tamperset",
                "files": {
                    "untracked_work.txt": precious_sha,
                    "../escape.txt": precious_sha,
                    ".aw/state/set-baselines/otherset/x.txt": other_sha,
                    ".aw/state/set-baselines/tamperset/.git/config": precious_sha,
                },
            }
        ),
        encoding="utf-8",
    )

    promoted_manifest = lane / lane_containment.SET_BASELINES_PROMOTED_MANIFEST_REL
    promoted_manifest.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "set_id": "tamperset",
                "promoted": {
                    "untracked_work.txt": precious_sha,
                    ".aw/state/set-baselines/otherset/x.txt": other_sha,
                },
                "conflicts": ["untracked_work.txt"],
                "invalid": ["../bad"],
            }
        ),
        encoding="utf-8",
    )

    assert lane_containment.read_set_baselines_manifest(lane) == {}
    assert lane_containment.read_set_baselines_promoted_manifest(lane) == ({}, ())

    accounted = lane_containment.driver_written_lane_paths(lane)
    assert "untracked_work.txt" not in accounted
    assert ".aw/state/set-baselines/otherset/x.txt" not in accounted

    inv = lane_containment.inventory_lane(
        lane_root=lane, run_dir=run_dir, item=item, attempt=1, branch=handle.branch
    )
    assert not inv.classified
    assert "untracked_work.txt" in inv.unknown_untracked
    assert ".aw/state/set-baselines/otherset/x.txt" in inv.unknown_untracked


# --- Runner end-to-end (oc and agy), deferred, reintegrate, prompt purity -----------------------------


def _make_set_plan_repo(
    tmp_path: Path, *, set_id: str, plans: list[tuple[str, int, str]]
) -> tuple[Path, dict[str, Path]]:
    repo = _init_git_repo(tmp_path, with_aw_gitignore=True)
    paths: dict[str, Path] = {}
    rb = RecordBuilder(repo)
    for id6, order, target_file in plans:
        p = rb.plan(
            id6=id6,
            title=f"Plan {id6}",
            when="2026-12-10",
            set=set_id,
            order=order,
            slug=f"step-{order}",
            status="approved",
            readiness="go-pending-approval",
            approval="2026-12-10, test",
            scope_paths=target_file,
            work_kind="feature",
            history=[
                "- 2026-12-10 approved (tester): approved",
                "- 2026-12-10 /plan-review (tester): APPROVE",
            ],
        )
        paths[id6] = p
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", f"add plans for set {set_id}")
    return repo, paths


def _make_fake_set_host(tmp_path: Path, name: str) -> Path:
    """Fake oc/agy host that reads/writes Set baselines, edits scope file, commits, and writes outcome."""
    return support.make_fake_executable(
        tmp_path / name,
        """#!/usr/bin/env python3
import json, os, re, stat, subprocess, sys
from pathlib import Path

cwd = Path(os.getcwd())
argv = sys.argv[1:]
prompt_text = ""
if "-p" in argv:
    idx = argv.index("-p")
    if idx + 1 < len(argv):
        prompt_text = argv[idx + 1]
elif not sys.stdin.isatty():
    prompt_text = sys.stdin.read()
if not prompt_text:
    for a in reversed(argv):
        if "Required JSON outcome:" in a:
            prompt_text = a
            break
if not prompt_text:
    for a in argv:
        p = Path(a)
        if p.is_file() and p.suffix == ".md":
            txt = p.read_text(encoding="utf-8")
            if "Required JSON outcome:" in txt:
                prompt_text = txt
                break

if "Required JSON outcome:" not in prompt_text:
    print(json.dumps({"info": {"modelID": "fake-model"}}))
    sys.exit(0)

mode = os.environ.get("FAKE_MODE", "plan1")
set_id = os.environ["FAKE_SET_ID"]
baseline_rel = f".aw/state/set-baselines/{set_id}/before/metrics.txt"
read_info = None

if mode == "plan1":
    target = cwd / os.environ["FAKE_SCOPE_FILE"]
    target.write_text("plan 1 output\\n", encoding="utf-8")
    bpath = cwd / baseline_rel
    bpath.parent.mkdir(parents=True, exist_ok=True)
    bpath.write_text("baseline-score=99.5\\n", encoding="utf-8")
    subprocess.run(["git", "add", os.environ["FAKE_SCOPE_FILE"]], cwd=cwd, check=True)
    subprocess.run(["git", "commit", "-qm", "plan 1 work"], cwd=cwd, check=True)
elif mode == "plan1_fail":
    bpath = cwd / baseline_rel
    bpath.parent.mkdir(parents=True, exist_ok=True)
    bpath.write_text("unintegrated-baseline=0\\n", encoding="utf-8")
elif mode == "plan2":
    bpath = cwd / baseline_rel
    if bpath.is_file():
        read_info = {
            "text": bpath.read_text(encoding="utf-8"),
            "mode": oct(stat.S_IMODE(bpath.stat().st_mode)),
        }
    target = cwd / os.environ["FAKE_SCOPE_FILE"]
    target.write_text(f"plan 2 saw: {read_info['text'] if read_info else 'MISSING'}", encoding="utf-8")
    subprocess.run(["git", "add", os.environ["FAKE_SCOPE_FILE"]], cwd=cwd, check=True)
    subprocess.run(["git", "commit", "-qm", "plan 2 work"], cwd=cwd, check=True)

head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=cwd, capture_output=True, text=True, check=True).stdout.strip()
out_m = re.search(r"Required JSON outcome:\\s*(\\S+)", prompt_text)
if out_m:
    out_p = Path(out_m.group(1))
    if not out_p.is_absolute():
        out_p = cwd / out_p
    out_p.parent.mkdir(parents=True, exist_ok=True)
    payload = json.loads(os.environ["FAKE_PAYLOAD_JSON"])
    payload.setdefault("ending_head", head)
    out_p.write_text(json.dumps(payload), encoding="utf-8")

rec = {
    "cwd": str(cwd),
    "prompt": prompt_text,
    "read_info": read_info,
}
Path(os.environ["FAKE_RECORD"]).write_text(json.dumps(rec), encoding="utf-8")
print(json.dumps({"type": "text", "part": {"text": "done"}}))
sys.exit(0)
""",
    )


@pytest.mark.parametrize("runner_name", ["oc", "agy"])
def test_runner_failed_turn_does_not_promote_set_baselines(
    tmp_path: Path, runner_name: str
) -> None:
    set_id = f"fail{runner_name}"
    repo, plan_paths = _make_set_plan_repo(
        tmp_path,
        set_id=set_id,
        plans=[("sb4003", 1, "work3.txt")],
    )
    fake = _make_fake_set_host(tmp_path, f"fake_sbfail_{runner_name}")
    module = oc_runipd if runner_name == "oc" else agy_runipd

    run_id = f"run-sb-fail-{runner_name}"
    run_dir = runner_shared.state_root(repo) / run_id
    for sub in ("outcomes", "prompts"):
        (run_dir / sub).mkdir(parents=True, exist_ok=True)

    item_fail: dict[str, Any] = {
        "id6": "sb4003",
        "setid": set_id,
        "position": 1,
        "action": "execute",
        "status": "queued",
        "configured_file": str(plan_paths["sb4003"].relative_to(repo)),
        "attempts": [],
    }
    state: dict[str, Any] = {
        "repo": str(repo),
        "run_id": run_id,
        "queue": [item_fail],
        "options": {
            "no_verify": True,
            "validate": False,
            "self_finalize": True,
            "isolate_execute": True,
            "output_mode": "quiet",
            "opencode" if runner_name == "oc" else "agy": str(fake),
        },
    }
    rec_fail = tmp_path / f"rec_fail_{runner_name}.json"
    payload_fail = {
        "disposition": "partial",
        "summary": "stopped before completion",
        "defect_report": {"state": "none-found", "findings": []},
        "pushed": False,
    }
    with mock.patch.dict(
        os.environ,
        {
            "FAKE_MODE": "plan1_fail",
            "FAKE_SET_ID": set_id,
            "FAKE_SCOPE_FILE": "work3.txt",
            "FAKE_RECORD": str(rec_fail),
            "FAKE_PAYLOAD_JSON": json.dumps(payload_fail),
        },
    ), mock.patch.object(
        runner_shared, "start_suite_baseline", return_value=(None, None)
    ), coordinator_role():
        module.execute_item(run_dir, state, item_fail, recovery=False)

    shared_dir = lane_containment.set_baselines_shared_dir(repo, set_id)
    assert not (shared_dir / "before" / "metrics.txt").exists()


@pytest.mark.parametrize("runner_name", ["oc", "agy"])
def test_runner_two_plan_set_handoff(tmp_path: Path, runner_name: str) -> None:
    set_id = f"hand{runner_name}"
    repo, plan_paths = _make_set_plan_repo(
        tmp_path,
        set_id=set_id,
        plans=[
            ("sb4001", 1, "work1.txt"),
            ("sb4002", 2, "work2.txt"),
        ],
    )
    fake = _make_fake_set_host(tmp_path, f"fake_sb_{runner_name}")
    module = oc_runipd if runner_name == "oc" else agy_runipd

    run_id = f"run-sb-e2e-{runner_name}"
    run_dir = runner_shared.state_root(repo) / run_id
    for sub in ("outcomes", "prompts"):
        (run_dir / sub).mkdir(parents=True, exist_ok=True)

    def _make_item(id6: str, pos: int) -> dict[str, Any]:
        return {
            "id6": id6,
            "setid": set_id,
            "position": pos,
            "action": "execute",
            "status": "queued",
            "configured_file": str(plan_paths[id6].relative_to(repo)),
            "attempts": [],
        }

    item1 = _make_item("sb4001", 1)
    item2 = _make_item("sb4002", 2)
    state: dict[str, Any] = {
        "repo": str(repo),
        "run_id": run_id,
        "queue": [item1, item2],
        "options": {
            "no_verify": True,
            "validate": False,
            "self_finalize": True,
            "isolate_execute": True,
            "output_mode": "quiet",
            "opencode" if runner_name == "oc" else "agy": str(fake),
        },
    }

    def _fake_driver_finalize(
        lane_repo: Path,
        _plan_path: Path,
        plan_id: str,
        *_args: Any,
        **_kwargs: Any,
    ) -> tuple[int, str]:
        pending = list(
            (lane_repo / ".aw/records/plans/pending").glob(f"*{plan_id}*.ipd.md")
        )
        if not pending:
            return (1, "plan not found")
        dst_dir = lane_repo / ".aw/records/plans/executed"
        dst_dir.mkdir(parents=True, exist_ok=True)
        dst = dst_dir / pending[0].name
        _git(
            lane_repo,
            "mv",
            str(pending[0].relative_to(lane_repo)),
            str(dst.relative_to(lane_repo)),
        )
        _git(lane_repo, "commit", "-qm", f"finalize {plan_id}")
        return (0, "finalized")

    passing_suite = runner_shared.SuiteCheckResult(
        passing=True,
        exit_code=0,
        summary="1 passed",
        reason="ok",
        cwd=str(repo),
        timeout_seconds=60.0,
        elapsed_seconds=0.05,
    )
    shared_dir = lane_containment.set_baselines_shared_dir(repo, set_id)

    # 1. Plan 1 runs in isolated lane, writes baseline, integrates cleanly, promotes, and tears down.
    rec1 = tmp_path / f"rec1_{runner_name}.json"
    payload1 = {
        "disposition": "executed",
        "summary": "wrote baseline",
        "defect_report": {"state": "none-found", "findings": []},
        "pushed": False,
    }
    with mock.patch.dict(
        os.environ,
        {
            "FAKE_MODE": "plan1",
            "FAKE_SET_ID": set_id,
            "FAKE_SCOPE_FILE": "work1.txt",
            "FAKE_RECORD": str(rec1),
            "FAKE_PAYLOAD_JSON": json.dumps(payload1),
        },
    ), mock.patch.object(
        runner_shared, "start_suite_baseline", return_value=(None, None)
    ), mock.patch.object(
        runner_shared, "run_suite_check", return_value=passing_suite
    ), mock.patch.object(
        module, "run_suite_check", return_value=passing_suite
    ), mock.patch.object(
        runner_shared, "driver_finalize", side_effect=_fake_driver_finalize
    ), mock.patch.object(
        module, "driver_finalize", side_effect=_fake_driver_finalize
    ), mock.patch.object(
        runner_shared, "driver_begin", return_value=(0, "ok")
    ), mock.patch.object(
        module, "driver_begin", return_value=(0, "ok")
    ), coordinator_role():
        module.execute_item(run_dir, state, item1, recovery=False)

    assert item1["status"] == "executed", item1
    promoted_file = shared_dir / "before" / "metrics.txt"
    assert promoted_file.is_file()
    assert promoted_file.read_text(encoding="utf-8") == "baseline-score=99.5\n"
    assert not (repo / ".aw" / "worktrees" / "sb4001").exists()
    assert item1["attempts"][0]["lane_set_baselines_promoted"] == [
        f".aw/state/set-baselines/{set_id}/before/metrics.txt"
    ]

    # 2. Plan 2 runs in fresh isolated lane, receives baseline read-only (0444) and prompt notice.
    rec2 = tmp_path / f"rec2_{runner_name}.json"
    payload2 = {
        "disposition": "executed",
        "summary": "consumed baseline",
        "defect_report": {"state": "none-found", "findings": []},
        "pushed": False,
    }
    with mock.patch.dict(
        os.environ,
        {
            "FAKE_MODE": "plan2",
            "FAKE_SET_ID": set_id,
            "FAKE_SCOPE_FILE": "work2.txt",
            "FAKE_RECORD": str(rec2),
            "FAKE_PAYLOAD_JSON": json.dumps(payload2),
        },
    ), mock.patch.object(
        runner_shared, "start_suite_baseline", return_value=(None, None)
    ), mock.patch.object(
        runner_shared, "run_suite_check", return_value=passing_suite
    ), mock.patch.object(
        module, "run_suite_check", return_value=passing_suite
    ), mock.patch.object(
        runner_shared, "driver_finalize", side_effect=_fake_driver_finalize
    ), mock.patch.object(
        module, "driver_finalize", side_effect=_fake_driver_finalize
    ), mock.patch.object(
        runner_shared, "driver_begin", return_value=(0, "ok")
    ), mock.patch.object(
        module, "driver_begin", return_value=(0, "ok")
    ), coordinator_role():
        module.execute_item(run_dir, state, item2, recovery=False)

    assert item2["status"] == "executed", item2
    r2 = json.loads(rec2.read_text(encoding="utf-8"))
    assert r2["read_info"] == {
        "text": "baseline-score=99.5\n",
        "mode": "0o444",
    }
    assert "## Shared Set baselines" in r2["prompt"]
    assert f"`.aw/state/set-baselines/{set_id}/before/metrics.txt`" in r2["prompt"]
    assert (repo / "work2.txt").read_text(
        encoding="utf-8"
    ) == "plan 2 saw: baseline-score=99.5\n"
    assert not (repo / ".aw" / "worktrees" / "sb4002").exists()
    assert item2["attempts"][0]["lane_set_baselines_staged"] == [
        f".aw/state/set-baselines/{set_id}/before/metrics.txt"
    ]

    events = (run_dir / "events.jsonl").read_text(encoding="utf-8")
    assert "lane-set-baselines-promoted" in events
    assert "lane-set-baselines-staged" in events


@pytest.mark.parametrize("runner_name", ["oc", "agy"])
def test_runner_invalid_shared_baseline_fails_closed_and_tears_down_lane(
    tmp_path: Path, runner_name: str
) -> None:
    set_id = f"bad{runner_name}"
    repo, plan_paths = _make_set_plan_repo(
        tmp_path,
        set_id=set_id,
        plans=[("sb4101", 1, "work1.txt")],
    )
    shared = lane_containment.set_baselines_shared_dir(repo, set_id)
    shared.mkdir(parents=True, exist_ok=True)
    ext = tmp_path / "ext_secret.txt"
    ext.write_text("secret\n", encoding="utf-8")
    (shared / "bad.txt").symlink_to(ext)

    fake = _make_fake_set_host(tmp_path, f"fake_bad_{runner_name}")
    rec = tmp_path / f"rec_bad_{runner_name}.json"
    run_id = f"run-sb-bad-{runner_name}"
    run_dir = runner_shared.state_root(repo) / run_id
    for sub in ("outcomes", "prompts"):
        (run_dir / sub).mkdir(parents=True, exist_ok=True)

    item: dict[str, Any] = {
        "id6": "sb4101",
        "setid": set_id,
        "position": 1,
        "action": "execute",
        "status": "queued",
        "configured_file": str(plan_paths["sb4101"].relative_to(repo)),
        "attempts": [],
    }
    state: dict[str, Any] = {
        "repo": str(repo),
        "run_id": run_id,
        "queue": [item],
        "options": {
            "no_verify": True,
            "validate": False,
            "self_finalize": True,
            "isolate_execute": True,
            "output_mode": "quiet",
            "opencode" if runner_name == "oc" else "agy": str(fake),
        },
    }
    module = oc_runipd if runner_name == "oc" else agy_runipd
    with mock.patch.dict(
        os.environ,
        {"FAKE_RECORD": str(rec), "FAKE_SET_ID": set_id, "FAKE_PAYLOAD_JSON": "{}"},
    ), coordinator_role():
        module.execute_item(run_dir, state, item, recovery=False)

    assert not rec.exists()
    assert not (repo / ".aw" / "worktrees" / "sb4101").exists()
    assert item["status"] == "fail-gate"
    assert item["refusal"]["code"] == runner_shared.SET_BASELINES_STAGE_FAILED_CODE
    assert f".aw/state/set-baselines/{set_id}/bad.txt" in item["refusal"]["reason"]
    events = [
        json.loads(line)
        for line in (run_dir / "events.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    bad_ev = [e for e in events if e.get("event") == "lane-set-baselines-stage-failed"]
    assert len(bad_ev) == 1
    assert bad_ev[0]["lane_torn_down"] is True


def test_deferred_integration_promotes_set_baselines_before_teardown(
    tmp_path: Path,
) -> None:
    repo, plan_paths = _make_set_plan_repo(
        tmp_path,
        set_id="defset",
        plans=[("sb5001", 1, "deferred.txt")],
    )
    h = worktree_lease.allocate_worktree(repo, "sb5001")
    lane = Path(h.path)
    (lane / "deferred.txt").write_text("deferred work\n", encoding="utf-8")
    _git(lane, "add", "deferred.txt")
    _git(lane, "commit", "-qm", "deferred work")

    # Worker wrote a baseline in the deferred lane.
    bfile = lane / ".aw/state/set-baselines/defset/before/snap.txt"
    bfile.parent.mkdir(parents=True, exist_ok=True)
    bfile.write_text("deferred-snap=1\n", encoding="utf-8")

    run_dir = runner_shared.state_root(repo) / "run-sb-def"
    run_dir.mkdir(parents=True, exist_ok=True)
    item: dict[str, Any] = {
        "id6": "sb5001",
        "setid": "defset",
        "position": 1,
        "status": runner_shared.INTEGRATION_DEFERRED_STATUS,
        "configured_file": str(plan_paths["sb5001"].relative_to(repo)),
        "preserved_worktree": str(lane),
        "preserved_branch": h.branch,
        "preserved_lane_id": h.lane_id,
        "preserved_base": h.base_commit,
        "integration_attempts": 1,
        "attempts": [
            {
                "number": 1,
                "worktree": str(lane),
                "worktree_branch": h.branch,
                "worktree_lane_id": h.lane_id,
            }
        ],
    }
    state = {
        "run_id": "run-sb-def",
        "repo": str(repo),
        "options": {"unattended": True},
        "queue": [item],
    }
    (run_dir / "state.json").write_text(json.dumps(state, indent=2), encoding="utf-8")
    _write_complete_receipt(run_dir, item, 1)

    def _fake_integrate(
        r: Path, handle: Any, id6: str, _validator: Any
    ) -> tuple[bool, str, str]:
        _git(r, "merge", "--no-ff", "-qm", f"integrate {id6}", handle.branch)
        return (True, "merged", "ok")

    def _fake_save(rd: Path, st: dict[str, Any]) -> None:
        (rd / "state.json").write_text(json.dumps(st, indent=2), encoding="utf-8")

    runner_shared.retry_deferred_integrations(
        run_dir,
        state,
        integrate_lane_branch=_fake_integrate,
        integrate_review_lane_branch=lambda *_a, **_k: (False, "unused", ""),
        make_validation_runner=lambda *_a, **_k: (lambda *_x: True),
        run_suite_check=lambda *_a, **_k: SimpleNamespace(passing=True, reason="ok"),
        process_backlog_close=lambda *_a, **_k: None,
        save_state=_fake_save,
    )

    assert item["status"] == "executed"
    shared = lane_containment.set_baselines_shared_dir(repo, "defset")
    assert (shared / "before" / "snap.txt").read_text(
        encoding="utf-8"
    ) == "deferred-snap=1\n"
    assert not lane.exists()
    assert item["attempts"][-1]["lane_set_baselines_promoted"] == [
        ".aw/state/set-baselines/defset/before/snap.txt"
    ]
    events = (run_dir / "events.jsonl").read_text(encoding="utf-8")
    assert "lane-set-baselines-promoted" in events


def test_reintegrate_lane_promotes_baselines_outside_cwd_and_surfaces_conflict_warning(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, plan_paths = _make_set_plan_repo(
        tmp_path,
        set_id="reintset",
        plans=[
            ("sb6001", 1, "reint1.txt"),
            ("sb6002", 2, "reint2.txt"),
        ],
    )
    outside_cwd = tmp_path / "elsewhere"
    outside_cwd.mkdir()

    # 1. Clean promotion from preserved finalized lane while cwd is OUTSIDE repo.
    h1 = worktree_lease.allocate_worktree(repo, "sb6001")
    lane1 = Path(h1.path)
    (lane1 / "reint1.txt").write_text("reint 1\n", encoding="utf-8")
    _git(lane1, "add", "reint1.txt")
    (lane1 / ".aw/records/plans/executed").mkdir(parents=True, exist_ok=True)
    rel1 = plan_paths["sb6001"].relative_to(repo)
    _git(
        lane1,
        "mv",
        str(rel1),
        f".aw/records/plans/executed/{rel1.name}",
    )
    _git(lane1, "commit", "-qm", "finalize sb6001")
    b1 = lane1 / ".aw/state/set-baselines/reintset/base.txt"
    b1.parent.mkdir(parents=True, exist_ok=True)
    b1.write_text("from-reint-1\n", encoding="utf-8")
    worktree_lease.clear_lane_owner(repo, h1.lane_id)

    cand1 = runner_shared.LaneCandidate(
        run_id="run-reint-1",
        run_dir=tmp_path / "run-reint-1",
        id6="sb6001",
        lane_id=h1.lane_id,
        branch=h1.branch,
        base_commit=h1.base_commit,
        worktree=str(lane1),
        item_status=runner_shared.INTEGRATION_DEFERRED_STATUS,
    )

    def _fake_integrate(
        r: Path, handle: Any, id6: str, validator: Any
    ) -> tuple[bool, str, str]:
        _git(r, "merge", "--no-ff", "-qm", f"reintegrate {id6}", handle.branch)
        assert validator("", []) is True
        return (True, "merged cleanly", "ok")

    monkeypatch.chdir(outside_cwd)
    out1 = runner_shared.reintegrate_lane(
        repo,
        "sb6001",
        integrate=_fake_integrate,
        suite_check=lambda *_a, **_k: SimpleNamespace(passing=True, reason="green"),
        candidate=cand1,
    )
    assert out1.integrated is True
    assert out1.code == runner_shared.REINTEGRATE_OK
    shared = lane_containment.set_baselines_shared_dir(repo, "reintset")
    assert (shared / "base.txt").read_text(encoding="utf-8") == "from-reint-1\n"
    assert "warning:" not in out1.reason

    # 2. Conflicting baseline in a second reintegrated lane surfaces warning in outcome.reason
    #    without overwriting the shared file.
    h2 = worktree_lease.allocate_worktree(repo, "sb6002")
    lane2 = Path(h2.path)
    (lane2 / "reint2.txt").write_text("reint 2\n", encoding="utf-8")
    _git(lane2, "add", "reint2.txt")
    (lane2 / ".aw/records/plans/executed").mkdir(parents=True, exist_ok=True)
    rel2 = plan_paths["sb6002"].relative_to(repo)
    _git(
        lane2,
        "mv",
        str(rel2),
        f".aw/records/plans/executed/{rel2.name}",
    )
    _git(lane2, "commit", "-qm", "finalize sb6002")
    b2 = lane2 / ".aw/state/set-baselines/reintset/base.txt"
    b2.parent.mkdir(parents=True, exist_ok=True)
    b2.write_text("conflicting-reint-2\n", encoding="utf-8")
    worktree_lease.clear_lane_owner(repo, h2.lane_id)

    cand2 = runner_shared.LaneCandidate(
        run_id="run-reint-2",
        run_dir=tmp_path / "run-reint-2",
        id6="sb6002",
        lane_id=h2.lane_id,
        branch=h2.branch,
        base_commit=h2.base_commit,
        worktree=str(lane2),
        item_status=runner_shared.INTEGRATION_DEFERRED_STATUS,
    )
    out2 = runner_shared.reintegrate_lane(
        repo,
        "sb6002",
        integrate=_fake_integrate,
        suite_check=lambda *_a, **_k: SimpleNamespace(passing=True, reason="green"),
        candidate=cand2,
    )
    assert out2.integrated is True
    assert out2.code == runner_shared.REINTEGRATE_OK
    assert "warning:" in out2.reason
    assert ".aw/state/set-baselines/reintset/base.txt" in out2.reason
    assert (shared / "base.txt").read_text(encoding="utf-8") == "from-reint-1\n"


def test_prompt_purity_r11_r13_and_ascii_with_set_baselines(tmp_path: Path) -> None:
    main_repo = tmp_path / "main-checkout"
    lane = main_repo / ".aw" / "worktrees" / "sb7001"
    run_id = "run-20261210T120000Z-111111"
    run_dir = main_repo / ".aw" / "runs" / run_id
    plan_rel = Path(".aw/records/plans/pending/20261210-sbset-01-sb7001-demo.ipd.md")
    lane_plan = lane / plan_rel
    lane_plan.parent.mkdir(parents=True, exist_ok=True)
    lane_plan.write_text(
        "---\nid: sb7001\nstatus: approved\n---\n# Demo\n", encoding="utf-8"
    )
    run_dir.mkdir(parents=True, exist_ok=True)

    state: dict[str, Any] = {
        "run_id": run_id,
        "repo": str(main_repo),
        "options": {"self_finalize": True},
    }
    item: dict[str, Any] = {
        "position": 1,
        "id6": "sb7001",
        "setid": "sbset",
        "action": "execute",
        "configured_file": plan_rel.as_posix(),
        "attempts": [],
    }

    # Isolated prompt with staged baselines and without staged baselines:
    # zero out-of-lane absolute paths (R1.1) and pure ASCII.
    for staged in (
        None,
        (".aw/state/set-baselines/sbset/before/metrics.txt",),
    ):
        prompt = runner_shared.build_prompt(
            item,
            state,
            run_dir,
            lane_plan,
            recovery=False,
            lane_root=lane,
            labels=runner_shared.OC_HOST_LABELS,
            set_baselines_dir=".aw/state/set-baselines/sbset",
            staged_set_baselines=staged,
        )
        assert "## Shared Set baselines" in prompt
        assert "`.aw/state/set-baselines/sbset/`" in prompt
        assert lane_containment.absolute_paths_outside_lane(prompt, lane) == []
        bad_ascii = [c for c in prompt if ord(c) > 127]
        assert bad_ascii == []
        if staged:
            assert f"`{staged[0]}`" in prompt
        else:
            assert "No baseline files from earlier integrated plans" in prompt

    # Non-isolated prompt (`lane_root=None`) stays byte-identical (spec R1.3).
    non_iso_base = runner_shared.build_prompt(
        item,
        state,
        run_dir,
        lane_plan,
        recovery=False,
        lane_root=None,
        labels=runner_shared.OC_HOST_LABELS,
    )
    non_iso_with_sb = runner_shared.build_prompt(
        item,
        state,
        run_dir,
        lane_plan,
        recovery=False,
        lane_root=None,
        labels=runner_shared.OC_HOST_LABELS,
        set_baselines_dir=".aw/state/set-baselines/sbset",
        staged_set_baselines=(".aw/state/set-baselines/sbset/before/metrics.txt",),
    )
    assert non_iso_with_sb == non_iso_base
    assert "## Shared Set baselines" not in non_iso_with_sb


# --- aw work begin parity -----------------------------------------------------------------------------


def _fake_interactive_agent(tmp_path: Path) -> Path:
    return support.make_fake_executable(
        tmp_path / "fake_interactive_host",
        """#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
Path(os.environ["FAKE_RECORD"]).write_text(
    json.dumps({"cwd": os.getcwd(), "argv": sys.argv[1:]}),
    encoding="utf-8",
)
sys.exit(0)
""",
    )


def test_work_begin_stages_set_baselines_and_cleans_up_fresh_worktree_on_invalid(
    tmp_path: Path,
) -> None:
    repo, _paths = _make_set_plan_repo(
        tmp_path,
        set_id="wbset",
        plans=[("sb8001", 1, "README.md")],
    )
    fake = _fake_interactive_agent(tmp_path)
    record = tmp_path / "rec_wb_sb.json"

    # 1. Invalid shared-store entry (symlink): tears down freshly created worktree and exits 2.
    shared = lane_containment.set_baselines_shared_dir(repo, "wbset")
    shared.mkdir(parents=True, exist_ok=True)
    outside = tmp_path / "outside.txt"
    outside.write_text("outside\n", encoding="utf-8")
    bad_link = shared / "bad_link.txt"
    bad_link.symlink_to(outside)

    buf_bad = io.StringIO()
    with mock.patch.object(term, "is_interactive", return_value=True), mock.patch.dict(
        os.environ, {"FAKE_RECORD": str(record)}
    ), redirect_stdout(buf_bad):
        rc_bad = cli.main(
            [
                "work",
                "begin",
                "sb8001",
                "--dir",
                str(repo),
                "--host",
                "opencode",
                "--host-bin",
                str(fake),
            ]
        )
    assert rc_bad == 2, buf_bad.getvalue()
    assert not record.exists()
    assert not (repo / ".aw" / "worktrees" / "sb8001").exists()
    assert ".aw/state/set-baselines/wbset/bad_link.txt" in buf_bad.getvalue()

    # 2. Valid shared baseline: allocates worktree, stages 0444 copy + manifest, reports count.
    bad_link.unlink()
    good = shared / "before" / "baseline.json"
    good.parent.mkdir(parents=True, exist_ok=True)
    good.write_text('{"ok": true}\n', encoding="utf-8")

    buf_ok = io.StringIO()
    with mock.patch.object(term, "is_interactive", return_value=True), mock.patch.dict(
        os.environ, {"FAKE_RECORD": str(record)}
    ), redirect_stdout(buf_ok):
        rc_ok = cli.main(
            [
                "work",
                "begin",
                "sb8001",
                "--dir",
                str(repo),
                "--host",
                "opencode",
                "--host-bin",
                str(fake),
            ]
        )
    assert rc_ok == 0, buf_ok.getvalue()
    assert "; staged 1 set-baselines file(s)" in buf_ok.getvalue()
    wt = repo / ".aw" / "worktrees" / "sb8001"
    staged = (
        wt / ".aw" / "state" / "set-baselines" / "wbset" / "before" / "baseline.json"
    )
    assert staged.is_file()
    assert not staged.is_symlink()
    assert staged.read_text(encoding="utf-8") == '{"ok": true}\n'
    assert stat.S_IMODE(staged.stat().st_mode) == 0o444
    assert (wt / lane_containment.SET_BASELINES_MANIFEST_REL).is_file()
    rec = json.loads(record.read_text(encoding="utf-8"))
    assert Path(rec["cwd"]).resolve() == wt.resolve()


def test_work_begin_main_checkout_skips_set_baselines_staging(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path, with_aw_gitignore=True)
    RecordBuilder(repo).plan(
        id6="sb8002",
        title="Main checkout plan",
        when="2026-12-10",
        set="wbmcset",
        order=1,
        slug="mc-plan",
        status="approved",
        readiness="go-pending-approval",
        approval="2026-12-10, test",
        scope_paths="README.md",
        work_kind="feature",
        attended="required",
        main_checkout="required",
        history=[
            "- 2026-12-10 approved (tester): approved",
            "- 2026-12-10 /plan-review (tester): APPROVE",
        ],
    )
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "add main checkout plan")

    # Even if shared store has a broken symlink, main-checkout mode returns before worktree allocation
    # and skips Set baseline staging entirely.
    shared = lane_containment.set_baselines_shared_dir(repo, "wbmcset")
    shared.mkdir(parents=True, exist_ok=True)
    (shared / "bad.txt").symlink_to(tmp_path / "missing_target")

    fake = _fake_interactive_agent(tmp_path)
    record = tmp_path / "rec_wb_mc.json"
    buf = io.StringIO()
    with mock.patch.object(term, "is_interactive", return_value=True), mock.patch.dict(
        os.environ, {"FAKE_RECORD": str(record)}
    ), redirect_stdout(buf):
        rc = cli.main(
            [
                "work",
                "begin",
                "sb8002",
                "--dir",
                str(repo),
                "--host",
                "opencode",
                "--host-bin",
                str(fake),
            ]
        )
    assert rc == 0, buf.getvalue()
    assert "non-isolated; main_checkout: required" in buf.getvalue()
    assert not (repo / ".aw" / "worktrees" / "sb8002").exists()
    assert not (repo / lane_containment.SET_BASELINES_MANIFEST_REL).exists()
    rec = json.loads(record.read_text(encoding="utf-8"))
    assert Path(rec["cwd"]).resolve() == repo.resolve()
