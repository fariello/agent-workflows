#!/usr/bin/env python3
"""Behavioral tests for `local_inputs` lane staging, teardown accounting, and runner wiring.

Covers fixisolrunner Order 02 (`32gob-zos43`):
- Two-phase atomic staging in `lane_containment.stage_local_inputs` (`0444`, link-independent,
  `.aw/state/local-inputs-staged.json` SHA-256 manifest, zero-write refusal on partial missing
  or invalid entries, git-tracked/unexplained-file refusal, symlink/traversal refusal).
- `driver_written_lane_paths` and `inventory_lane` teardown accounting: clean teardown when
  staged inputs are untouched vs preservation (and no clobber on re-staging) when modified.
- End-to-end isolated `execute_item` wiring across both `oc` and `agy` runners: staging into
  `.aw/worktrees/<id6>`, `## Staged local inputs` prompt notice, and fail-closed
  `local-input-missing` refusal with clean empty-lane teardown and zero agent turns.
"""

from __future__ import annotations

import hashlib
import json
import os
import stat
import subprocess
from pathlib import Path
from typing import Any
from unittest import mock

import pytest

from agent_workflows import lane_containment, runner_shared, worktree_lease
from agent_workflows.runners import agy as agy_runipd, oc as oc_runipd
from tests import support
from tests.record_builder import RecordBuilder
from tests.support import coordinator_role


def _init_git_repo(tmp_path: Path) -> Path:
    from tests.test_freeze_time_refusal import _init_repo

    repo = _init_repo(tmp_path)
    gitignore = repo / ".gitignore"
    gitignore.write_text(
        gitignore.read_text(encoding="utf-8") + ".aw/records/history.jsonl\n",
        encoding="utf-8",
    )
    subprocess.run(["git", "add", ".gitignore"], cwd=repo, check=True)
    subprocess.run(
        ["git", "commit", "-qm", "ignore history sidecar"], cwd=repo, check=True
    )
    return repo


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# --- stage_local_inputs and validate_local_inputs_sources ---------------------------------------------


def test_stage_local_inputs_happy_path_atomic_0444_and_manifest(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path)
    hist_rel = ".aw/records/history.jsonl"
    desc_rel = ".aw/state/durable/migrations/m0001/descriptions.jsonl"

    hist_src = repo / hist_rel
    hist_src.parent.mkdir(parents=True, exist_ok=True)
    hist_bytes = b'{"event":"a"}\n'
    hist_src.write_bytes(hist_bytes)

    desc_src = repo / desc_rel
    desc_src.parent.mkdir(parents=True, exist_ok=True)
    desc_bytes = b'{"id":"1","summary":"desc"}\n'
    desc_src.write_bytes(desc_bytes)

    handle = worktree_lease.allocate_worktree(repo, "li1001")
    lane = Path(handle.path)

    res = lane_containment.stage_local_inputs(lane, repo, [hist_rel, desc_rel])
    assert res.staged == (hist_rel, desc_rel)
    assert res.missing == ()
    assert res.invalid == ()
    assert (
        res.manifest_path == lane.resolve() / lane_containment.LOCAL_INPUTS_MANIFEST_REL
    )
    assert res.manifest_path.is_file()

    for rel, src, expected in (
        (hist_rel, hist_src, hist_bytes),
        (desc_rel, desc_src, desc_bytes),
    ):
        dst = lane / rel
        assert dst.is_file()
        assert not dst.is_symlink()
        assert dst.read_bytes() == expected
        assert stat.S_IMODE(dst.stat().st_mode) == 0o444
        # Link-independent copy (not a hardlink).
        assert dst.stat().st_ino != src.stat().st_ino
        assert res.digests[rel] == _sha256_bytes(expected)

    manifest = lane_containment.read_local_inputs_manifest(lane)
    assert manifest == {
        hist_rel: _sha256_bytes(hist_bytes),
        desc_rel: _sha256_bytes(desc_bytes),
    }


def test_stage_local_inputs_two_phase_writes_zero_files_on_partial_missing(
    tmp_path: Path,
) -> None:
    repo = _init_git_repo(tmp_path)
    present_rel = ".aw/records/history.jsonl"
    missing_rel = ".aw/state/durable/migrations/m0001/descriptions.jsonl"

    present_src = repo / present_rel
    present_src.parent.mkdir(parents=True, exist_ok=True)
    present_src.write_text('{"ok":true}\n', encoding="utf-8")

    handle = worktree_lease.allocate_worktree(repo, "li1002")
    lane = Path(handle.path)

    res = lane_containment.stage_local_inputs(lane, repo, [present_rel, missing_rel])
    assert res.staged == ()
    assert res.missing == (missing_rel,)
    assert res.invalid == ()
    assert res.manifest_path is None
    assert res.digests == {}
    assert not (lane / present_rel).exists()
    assert not (lane / lane_containment.LOCAL_INPUTS_MANIFEST_REL).exists()


def test_stage_local_inputs_refuses_git_tracked_and_unexplained_existing_files(
    tmp_path: Path,
) -> None:
    repo = _init_git_repo(tmp_path)
    handle = worktree_lease.allocate_worktree(repo, "li1003")
    lane = Path(handle.path)

    # Git-tracked README.md must be refused without writing a manifest.
    res_tracked = lane_containment.stage_local_inputs(lane, repo, ["README.md"])
    assert res_tracked.staged == ()
    assert "README.md" in res_tracked.invalid
    assert res_tracked.manifest_path is None
    assert not (lane / lane_containment.LOCAL_INPUTS_MANIFEST_REL).exists()

    # Pre-existing unexplained file in lane must not be overwritten.
    extra_rel = ".aw/state/unexplained.txt"
    (repo / extra_rel).parent.mkdir(parents=True, exist_ok=True)
    (repo / extra_rel).write_text("from-repo\n", encoding="utf-8")
    lane_extra = lane / extra_rel
    lane_extra.parent.mkdir(parents=True, exist_ok=True)
    lane_extra.write_text("preexisting-lane-content\n", encoding="utf-8")

    res_existing = lane_containment.stage_local_inputs(lane, repo, [extra_rel])
    assert res_existing.staged == ()
    assert extra_rel in res_existing.invalid
    assert res_existing.manifest_path is None
    assert lane_extra.read_text(encoding="utf-8") == "preexisting-lane-content\n"


def test_stage_local_inputs_refuses_symlinks_and_unsafe_paths(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path)
    handle = worktree_lease.allocate_worktree(repo, "li1004")
    lane = Path(handle.path)

    outside = tmp_path / "secret.txt"
    outside.write_text("outside-secret\n", encoding="utf-8")

    # Source symlink file pointing outside repo.
    sym_file_rel = ".aw/state/sym-file.txt"
    (repo / sym_file_rel).parent.mkdir(parents=True, exist_ok=True)
    (repo / sym_file_rel).symlink_to(outside)

    # Source symlink directory pointing outside repo.
    outside_dir = tmp_path / "outside_dir"
    outside_dir.mkdir()
    (outside_dir / "nested.txt").write_text("escape\n", encoding="utf-8")
    sym_dir = repo / ".aw" / "state" / "symdir"
    sym_dir.symlink_to(outside_dir)

    # Real directory (not a file).
    real_dir = repo / ".aw" / "state" / "realdir"
    real_dir.mkdir(parents=True, exist_ok=True)

    # Destination symlink inside lane.
    dst_sym_rel = ".aw/state/dst-link.txt"
    (repo / dst_sym_rel).write_text("legit\n", encoding="utf-8")
    (lane / dst_sym_rel).parent.mkdir(parents=True, exist_ok=True)
    (lane / dst_sym_rel).symlink_to(outside)

    bad_paths = [
        sym_file_rel,
        ".aw/state/symdir/nested.txt",
        ".aw/state/realdir",
        ".aw/state/realdir/",
        ".",
        "./",
        "../secret.txt",
        "/etc/passwd",
        "C:foo",
        "C:\\foo",
        ".git/config",
        ".GIT/HEAD",
        ".aw/state/*.jsonl",
        ".aw/state/bad\x00name.txt",
        dst_sym_rel,
    ]
    for bad in bad_paths:
        res = lane_containment.stage_local_inputs(lane, repo, [bad])
        assert res.staged == (), bad
        assert res.invalid, f"expected invalid for {bad!r}, got {res}"
        assert res.manifest_path is None


# --- driver_written_lane_paths, inventory_lane teardown, and re-stage preservation --------------------


def test_inventory_lane_teardown_untouched_vs_modified_and_restage_preservation(
    tmp_path: Path,
) -> None:
    repo = _init_git_repo(tmp_path)
    hist_rel = ".aw/records/history.jsonl"
    desc_rel = ".aw/state/durable/migrations/m0001/descriptions.jsonl"

    (repo / hist_rel).parent.mkdir(parents=True, exist_ok=True)
    (repo / hist_rel).write_text('{"h":1}\n', encoding="utf-8")
    (repo / desc_rel).parent.mkdir(parents=True, exist_ok=True)
    (repo / desc_rel).write_text('{"d":1}\n', encoding="utf-8")

    run_dir = runner_shared.state_root(repo) / "run-teardown-li"
    run_dir.mkdir(parents=True, exist_ok=True)
    item = {"id6": "li2001", "position": 1, "attempts": []}

    # Case 1: untouched staged local inputs -> driver_written_lane_paths accounts for all -> clean teardown.
    handle1 = worktree_lease.allocate_worktree(repo, "li2001")
    lane1 = Path(handle1.path)
    res1 = lane_containment.stage_local_inputs(lane1, repo, [hist_rel, desc_rel])
    assert res1.staged == (hist_rel, desc_rel)

    accounted1 = lane_containment.driver_written_lane_paths(lane1)
    assert lane_containment.LOCAL_INPUTS_MANIFEST_REL in accounted1
    assert hist_rel in accounted1
    assert desc_rel in accounted1

    td1 = lane_containment.teardown_lane_if_classified(
        repo=repo, handle=handle1, run_dir=run_dir, item=item, attempt=1
    )
    assert td1.torn_down is True, td1.reason
    assert not lane1.exists()

    # Case 2: worker modifies staged file -> preserved on teardown AND not clobbered on re-stage.
    item2 = {"id6": "li2002", "position": 2, "attempts": []}
    handle2 = worktree_lease.allocate_worktree(repo, "li2002")
    lane2 = Path(handle2.path)
    res2 = lane_containment.stage_local_inputs(lane2, repo, [hist_rel, desc_rel])
    assert res2.staged == (hist_rel, desc_rel)

    modified_desc = lane2 / desc_rel
    os.chmod(modified_desc, 0o644)
    modified_desc.write_text('{"d":"worker-edited"}\n', encoding="utf-8")

    accounted2 = lane_containment.driver_written_lane_paths(lane2)
    assert desc_rel not in accounted2
    assert hist_rel in accounted2

    td2 = lane_containment.teardown_lane_if_classified(
        repo=repo, handle=handle2, run_dir=run_dir, item=item2, attempt=1
    )
    assert td2.torn_down is False
    assert desc_rel in td2.inventory.unknown_untracked

    # Re-staging preserves worker edits (no clobber) and keeps the lane preserved on teardown.
    (repo / desc_rel).write_text('{"d":"newer-main"}\n', encoding="utf-8")
    res2_again = lane_containment.stage_local_inputs(lane2, repo, [hist_rel, desc_rel])
    assert res2_again.staged == (hist_rel, desc_rel)
    assert modified_desc.read_text(encoding="utf-8") == '{"d":"worker-edited"}\n'
    assert desc_rel not in lane_containment.driver_written_lane_paths(lane2)

    td2_after = lane_containment.teardown_lane_if_classified(
        repo=repo, handle=handle2, run_dir=run_dir, item=item2, attempt=1
    )
    assert td2_after.torn_down is False
    assert desc_rel in td2_after.inventory.unknown_untracked

    # Case 3: worker modifies staged `.aw/records/history.jsonl` -> also preserved (not discarded by sidecar rule).
    item3 = {"id6": "li2003", "position": 3, "attempts": []}
    handle3 = worktree_lease.allocate_worktree(repo, "li2003")
    lane3 = Path(handle3.path)
    lane_containment.stage_local_inputs(lane3, repo, [hist_rel])
    modified_hist = lane3 / hist_rel
    os.chmod(modified_hist, 0o644)
    modified_hist.write_text('{"h":"worker-edited-history"}\n', encoding="utf-8")
    td3 = lane_containment.teardown_lane_if_classified(
        repo=repo, handle=handle3, run_dir=run_dir, item=item3, attempt=1
    )
    assert td3.torn_down is False
    assert hist_rel in td3.inventory.unknown_untracked


# --- End-to-end oc and agy execute_item staging and missing-input refusal -----------------------------


def _make_fake_headless_host(tmp_path: Path, name: str) -> Path:
    """Fake oc/agy CLI that reads the prompt, inspects staged local inputs in cwd, and writes an outcome."""
    return support.make_fake_executable(
        tmp_path / name,
        """#!/usr/bin/env python3
import json, os, re, stat, sys
from pathlib import Path

cwd = Path(os.getcwd())
argv = sys.argv[1:]
prompt_text = ""
# OpenCode passes prompt as positional or stdin; agy passes `-p <prompt>` or positional.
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
    # Fallback: read latest prompt file if passed via --file or similar.
    for a in argv:
        p = Path(a)
        if p.is_file() and p.suffix == ".md":
            txt = p.read_text(encoding="utf-8")
            if "Required JSON outcome:" in txt:
                prompt_text = txt
                break

staged_reads = {}
for rel in json.loads(os.environ.get("FAKE_CHECK_RELS", "[]")):
    p = cwd / rel
    if p.is_file():
        staged_reads[rel] = {
            "text": p.read_text(encoding="utf-8"),
            "mode": oct(stat.S_IMODE(p.stat().st_mode)),
        }

out_m = re.search(r"Required JSON outcome:\\s*(\\S+)", prompt_text)
if out_m:
    out_p = Path(out_m.group(1))
    if not out_p.is_absolute():
        out_p = cwd / out_p
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(os.environ.get("FAKE_PAYLOAD_JSON", "{}"), encoding="utf-8")

rec = {
    "cwd": str(cwd),
    "prompt": prompt_text,
    "staged_reads": staged_reads,
}
Path(os.environ["FAKE_RECORD"]).write_text(json.dumps(rec), encoding="utf-8")
print(json.dumps({"type": "text", "part": {"text": "done"}}))
sys.exit(0)
""",
    )


def _repo_with_local_inputs_plan(
    tmp_path: Path, *, id6: str, local_inputs: list[str]
) -> tuple[Path, Path]:
    repo = _init_git_repo(tmp_path)
    plan_path = RecordBuilder(repo).plan(
        id6=id6,
        title=f"Plan {id6}",
        when="2026-12-09",
        set="demo",
        order=1,
        slug="local-inputs",
        status="approved",
        readiness="go-pending-approval",
        approval="2026-12-09, test",
        scope_paths="README.md",
        work_kind="feature",
        local_inputs=local_inputs,
        history=[
            "- 2026-12-09 approved (tester): approved",
            "- 2026-12-09 /plan-review (tester): APPROVE",
        ],
    )
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(
        ["git", "commit", "-qm", "plan with local inputs"], cwd=repo, check=True
    )
    return repo, plan_path


@pytest.mark.parametrize("runner_name", ["oc", "agy"])
def test_execute_item_stages_local_inputs_into_isolated_lane_and_adds_prompt_notice(
    tmp_path: Path, runner_name: str
) -> None:
    hist_rel = ".aw/records/history.jsonl"
    desc_rel = ".aw/state/durable/migrations/m0001/descriptions.jsonl"
    repo, plan_file = _repo_with_local_inputs_plan(
        tmp_path,
        id6="li3001",
        local_inputs=[hist_rel, desc_rel],
    )
    (repo / hist_rel).parent.mkdir(parents=True, exist_ok=True)
    (repo / hist_rel).write_text('{"src":"hist"}\n', encoding="utf-8")
    (repo / desc_rel).parent.mkdir(parents=True, exist_ok=True)
    (repo / desc_rel).write_text('{"src":"desc"}\n', encoding="utf-8")

    fake = _make_fake_headless_host(tmp_path, f"fake_host_{runner_name}")
    record = tmp_path / f"rec_li_{runner_name}.json"
    run_dir = runner_shared.state_root(repo) / f"run-li-ok-{runner_name}"
    for sub in ("outcomes", "prompts"):
        (run_dir / sub).mkdir(parents=True, exist_ok=True)
    item: dict[str, Any] = {
        "id6": "li3001",
        "setid": "demo",
        "position": 1,
        "action": "execute",
        "status": "queued",
        "configured_file": str(plan_file.relative_to(repo)),
        "attempts": [],
        runner_shared.LOCAL_INPUTS_KEY: [hist_rel, desc_rel],
    }
    state: dict[str, Any] = {
        "repo": str(repo),
        "run_id": f"run-li-ok-{runner_name}",
        "queue": [item],
        "options": {
            "no_verify": True,
            "validate": False,
            "self_finalize": True,
            "isolate_execute": True,
            "output_mode": "quiet",
        },
    }
    module = oc_runipd if runner_name == "oc" else agy_runipd
    state["options"]["opencode" if runner_name == "oc" else "agy"] = str(fake)
    payload = {
        "disposition": "partial",
        "summary": "read staged local inputs",
        "defect_report": {"state": "none-found", "findings": []},
        "pushed": False,
    }
    with mock.patch.dict(
        os.environ,
        {
            "FAKE_RECORD": str(record),
            "FAKE_PAYLOAD_JSON": json.dumps(payload),
            "FAKE_CHECK_RELS": json.dumps([hist_rel, desc_rel]),
        },
    ), coordinator_role():
        module.execute_item(run_dir, state, item, recovery=False)

    rec = json.loads(record.read_text(encoding="utf-8"))
    lane = repo / ".aw" / "worktrees" / "li3001"
    assert Path(rec["cwd"]).resolve() == lane.resolve()
    assert rec["staged_reads"][hist_rel]["text"] == '{"src":"hist"}\n'
    assert rec["staged_reads"][hist_rel]["mode"] == "0o444"
    assert rec["staged_reads"][desc_rel]["text"] == '{"src":"desc"}\n'
    assert rec["staged_reads"][desc_rel]["mode"] == "0o444"

    prompt_path = Path(item["attempts"][0]["prompt"])
    prompt_text = prompt_path.read_text(encoding="utf-8")
    assert "## Staged local inputs" in prompt_text
    assert f"`{hist_rel}`" in prompt_text
    assert f"`{desc_rel}`" in prompt_text
    assert lane_containment.absolute_paths_outside_lane(prompt_text, lane) == []

    assert item["attempts"][0]["lane_local_inputs"] == [hist_rel, desc_rel]
    events = (run_dir / "events.jsonl").read_text(encoding="utf-8")
    assert "lane-local-inputs-staged" in events


@pytest.mark.parametrize("runner_name", ["oc", "agy"])
def test_execute_item_missing_local_input_tears_down_lane_and_fails_closed(
    tmp_path: Path, runner_name: str
) -> None:
    missing_rel = ".aw/state/durable/migrations/m0001/descriptions.jsonl"
    repo, plan_file = _repo_with_local_inputs_plan(
        tmp_path,
        id6="li3002",
        local_inputs=[missing_rel],
    )
    fake = _make_fake_headless_host(tmp_path, f"fake_miss_{runner_name}")
    record = tmp_path / f"rec_miss_{runner_name}.json"
    run_dir = runner_shared.state_root(repo) / f"run-li-miss-{runner_name}"
    for sub in ("outcomes", "prompts"):
        (run_dir / sub).mkdir(parents=True, exist_ok=True)
    item: dict[str, Any] = {
        "id6": "li3002",
        "setid": "demo",
        "position": 1,
        "action": "execute",
        "status": "queued",
        "configured_file": str(plan_file.relative_to(repo)),
        "attempts": [],
        runner_shared.LOCAL_INPUTS_KEY: [missing_rel],
    }
    state: dict[str, Any] = {
        "repo": str(repo),
        "run_id": f"run-li-miss-{runner_name}",
        "queue": [item],
        "options": {
            "no_verify": True,
            "validate": False,
            "self_finalize": True,
            "isolate_execute": True,
            "output_mode": "quiet",
        },
    }
    module = oc_runipd if runner_name == "oc" else agy_runipd
    state["options"]["opencode" if runner_name == "oc" else "agy"] = str(fake)
    with mock.patch.dict(os.environ, {"FAKE_RECORD": str(record)}), coordinator_role():
        module.execute_item(run_dir, state, item, recovery=False)

    assert not record.exists()
    assert not (repo / ".aw" / "worktrees" / "li3002").exists()
    assert item["status"] == "fail-gate"
    assert item["refusal"]["code"] == runner_shared.LOCAL_INPUT_MISSING_CODE
    assert missing_rel in item["refusal"]["reason"]
    events = [
        json.loads(line)
        for line in (run_dir / "events.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    miss_events = [e for e in events if e.get("event") == "lane-local-inputs-missing"]
    assert len(miss_events) == 1
    assert miss_events[0]["missing"] == [missing_rel]
    assert miss_events[0]["lane_torn_down"] is True
