# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Tests for pre-flight sweep of pre-existing open questions (spec 21bis-mex58 R1, qchan-07 21deb-ney65 E-01..E-05).

Guards that:
1. Collector scope (A1): collects open questions from queued artifacts; excludes deferred/resolved;
   --blocking-only filters to Blocking: yes.
2. Timeout without waiting (A2): prompt_for_free_text returns None on timeout under a patched clock/select
   without calling input().
3. Distinct timeout and free text (A16): PREFLIGHT_QUESTION_TIMEOUT != GATE_PROMPT_TIMEOUT (300.0 vs 180.0);
   captures free text.
4. Stream handling and two-chunk pipe: Non-TTY streams return None and print nothing to stderr;
   a two-chunk pipe returns the combined answer.
5. Sweep interruption (A18): An interrupted sitting retains already-answered questions durably in artifacts
   with commits, and routes remaining questions to the inbox.
6. Behavioral bounded read (A27): Driver sweep completes with input() and readline() patched to raise.
7. Event ordering (A28): Sweep events precede run-created and any ipd-started in events.jsonl.
8. Durable write-back (A40): Answers land durably in the artifact (Status: resolved, rationale with user and date,
   Blocking: unchanged) and persist after run_dir is deleted.
9. Presence predicate (A41): --unattended and --full-auto yield no prompt even with a TTY present.
10. Unattended routing and checkpoint consumption (A47): Unattended run writes inbox; blocking item is held
    awaiting-human (preflight_parked: true, no lane); answering the question resolves it via record_oq_answer
    and commit, and re-queues as attempt 1.
11. Stale artifact refusal (R5.6, A12): Refuses write and marks answer stale when artifact hash moved.
12. Host flag parity: --blocking-only and --question-timeout are registered on both runner hosts.
"""

from __future__ import annotations

import argparse
import io
import json
import subprocess
from pathlib import Path
from typing import Any
from unittest import mock

import pytest


from agent_workflows import ipd_lint, question_inbox, runner_shared
from agent_workflows.runners import (
    agy as agy_runipd,
    kiro as kiro_runipd,
    oc as oc_runipd,
)
from agent_workflows.migrations import chain as _chain
from tests.record_builder import RecordBuilder


def _create_test_repo(root: Path) -> Path:
    """Initialize a git repo with required .aw structure and commit."""
    repo = root / "repo"
    repo.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-b", "main", "-q"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.name", "Test User"], cwd=repo, check=True)
    subprocess.run(
        ["git", "config", "user.email", "test@example.com"], cwd=repo, check=True
    )
    subprocess.run(["git", "config", "commit.gpgsign", "false"], cwd=repo, check=True)

    _chain.write_metadata_schema(repo, 2)
    (repo / ".gitignore").write_text(
        ".aw/state/\n.aw/worktrees/\n.aw/runs/\n.aw/records/runs/\n", encoding="utf-8"
    )
    (repo / "README.md").write_text("# Test Repo\n", encoding="utf-8")

    (repo / ".aw" / "records" / "plans" / "pending").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "backlog" / "open").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "releases").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "plans" / "pending" / ".gitkeep").write_text(
        "", encoding="utf-8"
    )

    subprocess.run(["git", "add", "."], cwd=repo, check=True)
    subprocess.run(
        ["git", "commit", "-qm", "initial repo commit"], cwd=repo, check=True
    )
    return repo


def _create_plan_with_oqs(
    repo: Path,
    id6: str,
    *,
    setid: str = "qpfl",
    order: int = 1,
    status: str = "approved",
    when: str = "2026-10-17",
    disposition: str = "pending",
    oqs: list[dict[str, Any]],
    commit: bool = True,
) -> Path:
    """Create a conforming plan file with specified Open Questions."""
    plans_dir = repo / ".aw" / "records" / "plans" / disposition
    plans_dir.mkdir(parents=True, exist_ok=True)

    oq_blocks = []
    for oq in oqs:
        oq_id = oq.get("id", "OQ-01")
        title = oq.get("title", f"Question {oq_id}")
        blocking = "yes" if oq.get("blocking", True) else "no"
        oq_status = oq.get("status", "open")
        rationale = oq.get("rationale", "")
        owner = oq.get("owner", "test author")
        owner_line = f"- Owner: {owner}\n" if owner is not None else ""
        rat_line = (
            f"- Resolution or deferral rationale: {rationale}\n" if rationale else ""
        )
        oq_blocks.append(
            f"### {oq_id}: {title}\n\n"
            f"- Blocking: {blocking}\n"
            f"- Status: {oq_status}\n"
            f"{owner_line}"
            f"{rat_line}"
        )

    plan_path = RecordBuilder(repo).plan(
        title=f"Test Plan {id6}",
        when=when,
        plan_role="child",
        status=status,
        disposition=disposition,
        set=setid,
        order=order,
        id6=id6,
        slug="plan",
        priority="medium",
        work_kind="feature",
        scope_paths="README.md",
        body="## Detailed Implementation Checklist (TODO)\n- [ ] E-01 Perform task\n- [ ] V-01 Verify task",
        open_questions="\n\n".join(oq_blocks) if oq_blocks else None,
    )
    assert isinstance(plan_path, Path)
    if commit:
        meta_path = repo / ".aw" / "records" / "meta" / f"{id6}.jsonl"
        subprocess.run(
            ["git", "add", str(plan_path), str(meta_path)], cwd=repo, check=True
        )
        subprocess.run(
            ["git", "commit", "-qm", f"add plan {id6}"], cwd=repo, check=True
        )
    return plan_path


def test_a1_collector_scope(tmp_path: Path):
    """A1 (R1.1, R1.2): Collector scopes open questions across queued artifacts, filters by blocking_only."""
    repo = _create_test_repo(tmp_path)
    p1 = _create_plan_with_oqs(
        repo,
        "art001",
        order=1,
        oqs=[
            {"id": "OQ-01", "blocking": True, "status": "open"},
            {"id": "OQ-02", "blocking": False, "status": "open"},
        ],
    )
    p2 = _create_plan_with_oqs(
        repo,
        "art002",
        order=2,
        oqs=[
            {"id": "OQ-01", "blocking": True, "status": "open"},
            {
                "id": "OQ-02",
                "blocking": False,
                "status": "deferred",
                "rationale": "later",
            },
        ],
    )
    p3 = _create_plan_with_oqs(
        repo,
        "art003",
        order=3,
        oqs=[
            {"id": "OQ-01", "blocking": False, "status": "open"},
            {
                "id": "OQ-02",
                "blocking": True,
                "status": "resolved",
                "rationale": "done",
            },
        ],
    )

    queue = [
        {"position": 1, "id6": "art001", "configured_file": str(p1.relative_to(repo))},
        {"position": 2, "id6": "art002", "configured_file": str(p2.relative_to(repo))},
        {"position": 3, "id6": "art003", "configured_file": str(p3.relative_to(repo))},
    ]

    default_qs = runner_shared.collect_preflight_questions(repo, queue)
    assert [(q.artifact_id6, q.oq_id) for q in default_qs] == [
        ("art001", "OQ-01"),
        ("art002", "OQ-01"),
    ]

    all_qs = runner_shared.collect_preflight_questions(repo, queue, blocking_only=False)
    assert len(all_qs) == 4
    # Check that deferred and resolved are excluded
    oq_ids = [(q.artifact_id6, q.oq_id) for q in all_qs]
    assert ("art001", "OQ-01") in oq_ids
    assert ("art001", "OQ-02") in oq_ids
    assert ("art002", "OQ-01") in oq_ids
    assert ("art003", "OQ-01") in oq_ids
    assert ("art002", "OQ-02") not in oq_ids
    assert ("art003", "OQ-02") not in oq_ids

    blocking_qs = runner_shared.collect_preflight_questions(
        repo, queue, blocking_only=True
    )
    assert len(blocking_qs) == 2
    b_ids = [(q.artifact_id6, q.oq_id) for q in blocking_qs]
    assert b_ids == [("art001", "OQ-01"), ("art002", "OQ-01")]


def test_a2_prompt_timeout_and_no_input():
    """A2 (R1.3): Prompt returns None on timeout and never calls input()."""

    class MockTTY:
        def isatty(self):
            return True

        def fileno(self):
            return 0

    stdin = MockTTY()
    stderr = io.StringIO()
    setattr(stderr, "isatty", lambda: True)

    fake_now = [100.0]

    def fake_monotonic():
        t = fake_now[0]
        fake_now[0] += 50.0  # Advances 50 seconds on each call
        return t

    def forbidden_input(*_args, **_kwargs):
        raise AssertionError("builtins.input() was forbidden but called!")

    with mock.patch("time.monotonic", side_effect=fake_monotonic), mock.patch(
        "select.select", return_value=([], [], [])
    ), mock.patch("builtins.input", side_effect=forbidden_input):
        res = runner_shared.prompt_for_free_text(
            "What is your preference?",
            timeout=10.0,
            stdin=stdin,
            stderr=stderr,
        )
        assert res is None


def test_a16_distinct_timeout_and_free_text():
    """A16 (R1.3): Timeout constant is distinct from GATE_PROMPT_TIMEOUT and free text is captured."""
    assert runner_shared.PREFLIGHT_QUESTION_TIMEOUT != runner_shared.GATE_PROMPT_TIMEOUT
    assert runner_shared.PREFLIGHT_QUESTION_TIMEOUT == 300.0
    assert runner_shared.GATE_PROMPT_TIMEOUT == 180.0

    class MockTTY:
        def isatty(self):
            return True

        def fileno(self):
            return 0

    stdin = MockTTY()
    stderr = io.StringIO()
    setattr(stderr, "isatty", lambda: True)

    # Free text with custom characters
    free_text_payload = b"Option B with details: use v2 API\n"

    def read_chunk(_stream, _n=4096):
        return free_text_payload

    with mock.patch("select.select", return_value=([stdin], [], [])):
        ans = runner_shared.prompt_for_free_text(
            "Question heading",
            timeout=10.0,
            stdin=stdin,
            stderr=stderr,
            read_chunk=read_chunk,
        )
        assert ans == "Option B with details: use v2 API"


def test_prompt_two_chunk_pipe_and_non_tty():
    """E-02: Pipe fed in two chunks returns combined answer; non-TTY streams return None and write nothing."""

    class MockTTY:
        def isatty(self):
            return True

        def fileno(self):
            return 0

    stdin = MockTTY()
    stderr = io.StringIO()
    setattr(stderr, "isatty", lambda: True)

    chunks = [b"first chunk ", b"second chunk\n"]

    def read_chunk(_stream, _n=4096):
        if chunks:
            return chunks.pop(0)
        return b""

    with mock.patch("select.select", return_value=([stdin], [], [])):
        ans = runner_shared.prompt_for_free_text(
            "Chunk question",
            timeout=10.0,
            stdin=stdin,
            stderr=stderr,
            read_chunk=read_chunk,
        )
        assert ans == "first chunk second chunk"

    # Non-TTY test:
    non_tty_in = io.StringIO("test\n")
    non_tty_err = io.StringIO()
    ans = runner_shared.prompt_for_free_text(
        "Non-TTY question",
        timeout=10.0,
        stdin=non_tty_in,
        stderr=non_tty_err,
    )
    assert ans is None
    assert non_tty_err.getvalue() == ""


def test_a40_durable_artifact_write_back(tmp_path: Path):
    """A40 (R1.5): Answer is recorded durably into artifact and survives run_dir deletion."""
    repo = _create_test_repo(tmp_path)
    plan_path = _create_plan_with_oqs(
        repo,
        "dur001",
        oqs=[
            {
                "id": "OQ-01",
                "title": "Database schema choice",
                "blocking": True,
                "status": "open",
            }
        ],
    )
    orig_hash = runner_shared.sha256_file(plan_path)

    recorded = runner_shared.record_oq_answer(
        repo,
        plan_path.relative_to(repo),
        "OQ-01",
        answer="Use PostgreSQL 16 JSONB",
        who="developer",
        channel="aw oc run pre-flight",
        date="2026-10-17",
        expected_hash=orig_hash,
    )
    assert recorded is True

    text = plan_path.read_text(encoding="utf-8")
    assert "- Status: resolved" in text
    assert (
        "- Resolution or deferral rationale: RESOLVED 2026-10-17 by developer via aw oc run pre-flight: Use PostgreSQL 16 JSONB"
        in text
    )
    assert "- Blocking: yes" in text
    assert "- Owner: test author" in text


def test_stale_artifact_refusal(tmp_path: Path):
    """R5.6 / A12: record_oq_answer refuses if artifact hash does not match expected_hash."""
    repo = _create_test_repo(tmp_path)
    plan_path = _create_plan_with_oqs(
        repo,
        "stl001",
        oqs=[{"id": "OQ-01", "blocking": True, "status": "open"}],
    )

    bad_hash = "0" * 64
    recorded = runner_shared.record_oq_answer(
        repo,
        plan_path.relative_to(repo),
        "OQ-01",
        answer="Answer to stale",
        who="developer",
        channel="aw oc run pre-flight",
        date="2026-10-17",
        expected_hash=bad_hash,
    )
    assert recorded is False

    # Verify content was untouched
    text = plan_path.read_text(encoding="utf-8")
    assert "- Status: open" in text


@pytest.mark.core
def test_record_oq_answer_appends_to_existing_rationale(tmp_path: Path):
    """E-02 / 36zaf-bub46: record_oq_answer appends answer to existing rationale text."""
    repo = _create_test_repo(tmp_path)
    plan_path = _create_plan_with_oqs(
        repo,
        "app001",
        oqs=[
            {
                "id": "OQ-01",
                "title": "Database schema choice",
                "blocking": True,
                "status": "open",
                "rationale": "Original question context: SQLite or Postgres?",
            }
        ],
    )
    orig_hash = runner_shared.sha256_file(plan_path)

    recorded = runner_shared.record_oq_answer(
        repo,
        plan_path.relative_to(repo),
        "OQ-01",
        answer="Use PostgreSQL 16 JSONB",
        who="developer",
        channel="aw oc run pre-flight",
        date="2026-10-17",
        expected_hash=orig_hash,
    )
    assert recorded is True

    text = plan_path.read_text(encoding="utf-8")
    assert "Original question context: SQLite or Postgres?" in text
    assert (
        "- Resolution or deferral rationale: Original question context: SQLite or Postgres? RESOLVED 2026-10-17 by developer via aw oc run pre-flight: Use PostgreSQL 16 JSONB"
        in text
    )
    assert "- Status: resolved" in text
    assert "- Blocking: yes" in text
    assert "- Owner: test author" in text


@pytest.mark.core
def test_record_oq_answer_appends_with_indented_continuation_rationale(tmp_path: Path):
    """E-02 / 36zaf-bub46: record_oq_answer preserves indented continuation lines and appends RESOLVED once."""
    repo = _create_test_repo(tmp_path)
    plan_path = _create_plan_with_oqs(
        repo,
        "app002",
        oqs=[
            {
                "id": "OQ-01",
                "title": "Database schema choice",
                "blocking": True,
                "status": "open",
            }
        ],
    )
    # Write continuation line directly into the fixture file
    content = plan_path.read_text(encoding="utf-8")
    content = content.replace(
        "- Owner: test author\n",
        "- Owner: test author\n- Resolution or deferral rationale: First line context\n    Indented continuation line\n",
    )
    plan_path.write_text(content, encoding="utf-8")
    orig_hash = runner_shared.sha256_file(plan_path)

    recorded = runner_shared.record_oq_answer(
        repo,
        plan_path.relative_to(repo),
        "OQ-01",
        answer="Use PostgreSQL 16 JSONB",
        who="developer",
        channel="aw oc run pre-flight",
        date="2026-10-17",
        expected_hash=orig_hash,
    )
    assert recorded is True

    text = plan_path.read_text(encoding="utf-8")
    assert "First line context" in text
    assert "    Indented continuation line" in text
    assert (
        "- Resolution or deferral rationale: First line context\n    Indented continuation line RESOLVED 2026-10-17 by developer via aw oc run pre-flight: Use PostgreSQL 16 JSONB"
        in text
    )
    assert (
        text.count(
            "RESOLVED 2026-10-17 by developer via aw oc run pre-flight: Use PostgreSQL 16 JSONB"
        )
        == 1
    )
    assert "- Status: resolved" in text
    assert "- Blocking: yes" in text
    assert "- Owner: test author" in text


@pytest.mark.core
def test_record_oq_answer_preserves_backslash_answer_rationale(tmp_path: Path):
    """E-02 / 36zaf-bub46: record_oq_answer handles answers with backslashes without raising re.error."""
    repo = _create_test_repo(tmp_path)
    plan_path = _create_plan_with_oqs(
        repo,
        "app003",
        oqs=[
            {
                "id": "OQ-01",
                "title": "Path choice",
                "blocking": True,
                "status": "open",
                "rationale": "Pending path decision.",
            }
        ],
    )
    orig_hash = runner_shared.sha256_file(plan_path)

    recorded = runner_shared.record_oq_answer(
        repo,
        plan_path.relative_to(repo),
        "OQ-01",
        answer=r"C:\new\1",
        who="developer",
        channel="aw oc run pre-flight",
        date="2026-10-17",
        expected_hash=orig_hash,
    )
    assert recorded is True

    text = plan_path.read_text(encoding="utf-8")
    assert "- Status: resolved" in text
    rationale_lines = [
        line
        for line in text.splitlines()
        if "- Resolution or deferral rationale:" in line
    ]
    assert len(rationale_lines) == 1
    assert rationale_lines[0].endswith(r": C:\new\1")
    assert (
        "- Resolution or deferral rationale: Pending path decision. RESOLVED 2026-10-17 by developer via aw oc run pre-flight: C:\\new\\1"
        in text
    )


@pytest.mark.core
def test_record_oq_answer_empty_field_rationale(tmp_path: Path):
    """E-02 / 36zaf-bub46: record_oq_answer on present-but-empty rationale field emits RESOLVED line cleanly."""
    repo = _create_test_repo(tmp_path)
    plan_path = _create_plan_with_oqs(
        repo,
        "app004",
        oqs=[
            {
                "id": "OQ-01",
                "title": "Empty rationale choice",
                "blocking": True,
                "status": "open",
            }
        ],
    )
    content = plan_path.read_text(encoding="utf-8")
    content = content.replace(
        "- Owner: test author\n",
        "- Owner: test author\n- Resolution or deferral rationale:\n",
    )
    plan_path.write_text(content, encoding="utf-8")
    orig_hash = runner_shared.sha256_file(plan_path)

    recorded = runner_shared.record_oq_answer(
        repo,
        plan_path.relative_to(repo),
        "OQ-01",
        answer="Use PostgreSQL 16 JSONB",
        who="developer",
        channel="aw oc run pre-flight",
        date="2026-10-17",
        expected_hash=orig_hash,
    )
    assert recorded is True

    text = plan_path.read_text(encoding="utf-8")
    assert "- Status: resolved" in text
    assert (
        "- Resolution or deferral rationale: RESOLVED 2026-10-17 by developer via aw oc run pre-flight: Use PostgreSQL 16 JSONB"
        in text
    )


def test_a18_and_a28_sweep_sitting_and_events(tmp_path: Path):
    """A18 / A28: Interrupted sitting retains 4 answered and routes 11; events precede run-created."""
    repo = _create_test_repo(tmp_path)
    # Create 15 questions across 3 plans (5 questions each)
    plans = []
    for p_idx in range(1, 4):
        p_id = f"art0{p_idx:02d}"
        oqs = [
            {
                "id": f"OQ-{q_idx:02d}",
                "title": f"Question {p_idx}-{q_idx}",
                "blocking": True,
                "status": "open",
            }
            for q_idx in range(1, 6)
        ]
        p_file = _create_plan_with_oqs(repo, p_id, order=p_idx, oqs=oqs)
        plans.append((p_id, p_file))

    # Answers count: first 4 answer, 5th raises KeyboardInterrupt
    ans_count = [0]

    def fake_prompt(q, timeout=300.0, **_kwargs):
        ans_count[0] += 1
        if ans_count[0] <= 4:
            return f"Answer for {getattr(q, 'oq_id', '')}"
        raise KeyboardInterrupt()

    args = argparse.Namespace(
        repo=str(repo),
        selectors=["pending"],
        prepare_only=False,
        blocking_only=False,
        question_timeout=300,
        output_mode="clean",
        verbosity=0,
        yes=True,
    )

    with mock.patch(
        "agent_workflows.runner_shared.is_interactive_run", return_value=True
    ), mock.patch(
        "agent_workflows.runner_shared.enforce_freeze_time_refusal", return_value=None
    ), mock.patch(
        "agent_workflows.runner_shared.prompt_for_free_text", side_effect=fake_prompt
    ):
        run_dir = runner_shared.initialize_run_core(
            args,
            host="oc",
            driver_path=None,
            host_options={},
            labels=runner_shared.OC_HOST_LABELS,
            expand_selectors_fn=lambda _m, _s, **_k: [p[0] for p in plans],
            enforce_dependency_preflight_fn=lambda _r, _p: None,
            run_order_rationale_fn=lambda _q, _s: [],
            announce_run_order_fn=lambda _r, _s: None,
            write_report_fn=lambda _r, _s: None,
        )

    # 1. Check events.jsonl ordering (A28)
    events_file = run_dir / "events.jsonl"
    events = [
        json.loads(line)
        for line in events_file.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    event_names = [e["event"] for e in events]

    assert "run-created" in event_names
    run_created_idx = event_names.index("run-created")
    # All preflight events must precede run-created
    for idx, e in enumerate(events):
        if e["event"].startswith("preflight-"):
            assert (
                idx < run_created_idx
            ), f"Preflight event {e['event']} occurred at {idx} >= {run_created_idx}"

    # 2. Check that 4 answers are resolved and committed, 11 are routed (A18)
    answered_events = [e for e in events if e["event"] == "preflight-question-answered"]
    assert len(answered_events) == 4

    questions_dir = run_dir / "questions"
    q_files = list(questions_dir.glob("*.json"))
    assert len(q_files) == 11


def test_a41_presence_predicate_unattended_and_full_auto(tmp_path: Path):
    """A41 (R7.1): --unattended and --full-auto yield no prompt even with a TTY present."""
    repo = _create_test_repo(tmp_path)
    _create_plan_with_oqs(
        repo,
        "prs001",
        oqs=[{"id": "OQ-01", "blocking": True, "status": "open"}],
    )

    for flag in ("unattended", "full_auto"):
        prompt_called = [False]

        def fake_prompt(*_args, **_kwargs):
            prompt_called[0] = True
            return "unexpected"

        kwargs = {
            "repo": str(repo),
            "selectors": ["pending"],
            "prepare_only": False,
            flag: True,
        }
        args = argparse.Namespace(**kwargs)

        with mock.patch(
            "agent_workflows.runner_shared.enforce_freeze_time_refusal",
            return_value=None,
        ), mock.patch(
            "agent_workflows.runner_shared.prompt_for_free_text",
            side_effect=fake_prompt,
        ):
            run_dir = runner_shared.initialize_run_core(
                args,
                host="oc",
                driver_path=None,
                host_options={},
                labels=runner_shared.OC_HOST_LABELS,
                expand_selectors_fn=lambda _m, _s, **_k: ["prs001"],
                enforce_dependency_preflight_fn=lambda _r, _p: None,
                run_order_rationale_fn=lambda _q, _s: [],
                announce_run_order_fn=lambda _r, _s: None,
                write_report_fn=lambda _r, _s: None,
            )

        assert prompt_called[0] is False, f"Prompt was called under {flag}!"
        # Question was routed to inbox
        q_files = list((run_dir / "questions").glob("*.json"))
        assert len(q_files) == 1


def test_a47_unattended_routing_and_checkpoint_consumption(tmp_path: Path):
    """A47 (R9.7): Under --unattended with a TTY: no prompt, inbox written, answer consumed at checkpoint."""
    repo = _create_test_repo(tmp_path)
    # Plan 1 has blocking OQ; Plan 2 has non-blocking OQ
    p1 = _create_plan_with_oqs(
        repo,
        "unt001",
        order=1,
        oqs=[{"id": "OQ-01", "blocking": True, "status": "open"}],
    )
    _create_plan_with_oqs(
        repo,
        "unt002",
        order=2,
        oqs=[{"id": "OQ-01", "blocking": False, "status": "open"}],
    )

    args = argparse.Namespace(
        repo=str(repo),
        selectors=["pending"],
        prepare_only=False,
        unattended=True,
        include_non_blocking=True,
    )

    with mock.patch(
        "agent_workflows.runner_shared.enforce_freeze_time_refusal", return_value=None
    ):
        run_dir = runner_shared.initialize_run_core(
            args,
            host="oc",
            driver_path=None,
            host_options={},
            labels=runner_shared.OC_HOST_LABELS,
            expand_selectors_fn=lambda _m, _s, **_k: ["unt001", "unt002"],
            enforce_dependency_preflight_fn=lambda _r, _p: None,
            run_order_rationale_fn=lambda _q, _s: [],
            announce_run_order_fn=lambda _r, _s: None,
            write_report_fn=lambda _r, _s: None,
        )

    state = runner_shared.load_state(run_dir)
    queue = state["queue"]
    item1 = next(it for it in queue if it["id6"] == "unt001")
    item2 = next(it for it in queue if it["id6"] == "unt002")

    # Item 1 has blocking question -> held awaiting-human, preflight_parked, no lane
    assert item1["status"] == runner_shared.AWAITING_HUMAN_STATUS
    assert item1["preflight_parked"] is True
    assert item1.get("preserved_lane_id") is None

    # Item 2 has only non-blocking question -> remains queued
    assert item2["status"] == "queued"
    assert not item2.get("preflight_parked")

    # Both questions written to questions/
    questions = question_inbox.read_questions(run_dir)
    assert len(questions) == 2

    # Now write answer for item 1's blocking question
    q1_obj = next(q for q in questions if q["artifact_id6"] == "unt001")
    q1_id = q1_obj["question_id"]
    ans_res = question_inbox.write_answer(
        run_dir,
        q1_id,
        answer="Resolved blocking design question",
        actor="human",
        channel="cli",
        sender="tester",
    )
    assert ans_res.recorded is True

    # Run consume_answers
    requeued = runner_shared.consume_answers(run_dir, state)
    assert requeued == ["unt001"]

    # Verify item 1 is now queued without resume_with_answers
    assert item1["status"] == "queued"
    assert item1.get("preflight_parked") is False
    assert "resume_with_answers" not in item1

    # Verify artifact was updated durably and committed
    p1_text = p1.read_text(encoding="utf-8")
    assert "- Status: resolved" in p1_text
    assert "Resolved blocking design question" in p1_text

    # Check git log on plan 1
    log = subprocess.check_output(
        ["git", "log", "-1", "--format=%s", str(p1)], cwd=repo, text=True
    ).strip()
    assert "unt001" in log
    assert "pre-flight sweep answer" in log


def test_a27_behavioral_no_unbounded_read():
    """A27 (R1.3a): Drive the sweep prompt with builtins.input and readline patched to raise."""

    class MockTTY:
        def isatty(self):
            return True

        def fileno(self):
            return 0

    stdin = MockTTY()
    stderr = io.StringIO()
    setattr(stderr, "isatty", lambda: True)

    def forbidden_input(*_a, **_k):
        raise AssertionError("builtins.input() called")

    def forbidden_readline(*_a, **_k):
        raise AssertionError("readline() called")

    with mock.patch("builtins.input", side_effect=forbidden_input), mock.patch(
        "sys.stdin.readline", side_effect=forbidden_readline
    ), mock.patch("select.select", return_value=([stdin], [], [])):
        ans = runner_shared.prompt_for_free_text(
            "Behavioral test",
            timeout=10.0,
            stdin=stdin,
            stderr=stderr,
            read_chunk=lambda _s, _n=4096: b"valid answer\n",
        )
        assert ans == "valid answer"


def test_host_flag_parity():
    """Verify --blocking-only, --include-non-blocking, and --question-timeout exist in RUN_POLICY_FLAGS and across oc, agy, and kiro."""
    flag_names = {row.flag for row in runner_shared.RUN_POLICY_FLAGS}
    assert "--blocking-only" in flag_names
    assert "--include-non-blocking" in flag_names
    assert "--question-timeout" in flag_names

    inc_row = runner_shared.RUN_POLICY_FLAGS_BY_FLAG["--include-non-blocking"]
    assert inc_row.dest == "include_non_blocking"
    assert inc_row.kind == "bool"
    assert inc_row.implemented is True
    assert inc_row.owner == "runner_shared.collect_preflight_questions"
    assert inc_row.resume_rule == runner_shared.RESUME_NONE_DEFAULT

    blk_row = runner_shared.RUN_POLICY_FLAGS_BY_FLAG["--blocking-only"]
    assert "default" in blk_row.help.lower()
    assert "precedence" in blk_row.help.lower()

    # Check real host parsers for oc, agy, and kiro
    for runner_mod in (oc_runipd, agy_runipd, kiro_runipd):
        parser = runner_mod.build_parser()
        ns_default = parser.parse_args(["start", "pending"])
        assert ns_default.include_non_blocking is False
        assert ns_default.blocking_only is False

        ns_inc = parser.parse_args(["start", "pending", "--include-non-blocking"])
        assert ns_inc.include_non_blocking is True
        assert ns_inc.blocking_only is False

        ns_blk = parser.parse_args(["start", "pending", "--blocking-only"])
        assert ns_blk.blocking_only is True
        assert ns_blk.include_non_blocking is False

        ns_both = parser.parse_args(
            ["start", "pending", "--include-non-blocking", "--blocking-only"]
        )
        assert ns_both.include_non_blocking is True
        assert ns_both.blocking_only is True

        run_parser = argparse.ArgumentParser()
        runner_shared.register_run_policy_flags(run_parser)
        opts = run_parser.format_help()
        assert "--blocking-only" in opts
        assert "--include-non-blocking" in opts
        assert "--question-timeout" in opts


def test_preflight_prompt_shows_the_whole_question(tmp_path: Path):
    """The prompt a human answers carries the question's context, options and source, not its title alone.

    Measured 2026-11-12: a run asked "old untracked data under Research/" and nothing else, while the
    plan's OQ held the sizes, three lettered options and a recommendation."""
    repo = _create_test_repo(tmp_path)
    body = (
        "Research/ holds 1.7 GB of old data. Options: (a) move it to tmp/; "
        "(b) archive part in git; (c) leave it. Recommendation: (a)."
    )
    p1 = _create_plan_with_oqs(
        repo,
        "art010",
        oqs=[{"id": "OQ-01", "title": "old data under Research/", "rationale": body}],
    )
    queue = [
        {"position": 1, "id6": "art010", "configured_file": str(p1.relative_to(repo))}
    ]
    (q,) = runner_shared.collect_preflight_questions(repo, queue)

    assert q.heading == "old data under Research/"
    assert body in q.text
    assert (
        "test author" not in q.text
    )  # bookkeeping (Owner) is not part of the question

    groups = question_inbox.group_questions(
        [
            {
                "question_id": q.oq_id,
                "artifact_id6": q.artifact_id6,
                "action": "preflight",
                "text": q.text,
                "options": [],
                "artifact_hash": q.artifact_hash,
            }
        ],
        state={"queue": queue},
    )
    err = io.StringIO()
    fake_tty_in = mock.MagicMock()
    fake_tty_in.isatty.return_value = True
    err.isatty = lambda: True  # type: ignore[method-assign]
    with mock.patch("select.select", return_value=([], [], [])):
        assert (
            runner_shared.prompt_for_free_text(
                groups[0], timeout=0.01, stdin=fake_tty_in, stderr=err
            )
            is None
        )
    shown = err.getvalue()
    assert "Question 1 of 1" in shown
    assert "ID: art010" in shown
    assert "QID: OQ-01" in shown
    assert "[g-" not in shown
    assert "Asked by:" not in shown
    assert "Options: (a) move it to tmp/" in shown
    assert "Recommendation: (a)." in shown
    assert (
        "Type a free-text answer (a decision, a question, or a request for more context)."
        in shown
    )
    assert "\nAnswer: " in shown
    assert (
        shown.count(
            "Question prompt timed out after 0s; the question stays parked. Answer it later with: aw runs answer."
        )
        == 1
    )


def test_prompt_for_free_text_timeout_notice_branches_and_non_timeout_silence() -> None:
    """V-03: prompt_for_free_text prints timeout notice once on expiry and never on EOF, poll-wake, or select error."""

    class _MockTTY:
        def __init__(self, chunk: bytes = b"") -> None:
            self._chunk = chunk

        def isatty(self) -> bool:
            return True

        def read(self, _n: int = 4096) -> bytes:
            return self._chunk

    grp = question_inbox.group_questions(
        [
            {
                "schema": "aw.question/v2",
                "qid": "01-pre001-a1-q1",
                "question_id": "01-pre001-a1-q1",
                "artifact_id": "pre001",
                "set_id": "runneroq",
                "question_kind": "choice",
                "subject_and_purpose": "Choose rollout strategy.",
                "evidence": ["deploy.py"],
                "options": [
                    {"label": "Canary", "description": "Roll out to 10% first."},
                    {
                        "label": "All at once",
                        "description": "Update every node together.",
                    },
                ],
                "recommendation": {
                    "option": 1,
                    "reason": "Limits blast radius.",
                    "strength": "strong",
                },
                "uncertainty": None,
                "blocking": True,
                "allow_free_text": True,
            }
        ]
    )[0]

    # 1. Timeout via remaining <= 0.0 branch prints notice once
    err_rem = io.StringIO()
    err_rem.isatty = lambda: True  # type: ignore[method-assign]
    mono = iter([10.0, 25.0])
    with mock.patch("time.monotonic", side_effect=lambda: next(mono, 25.0)):
        res_rem = runner_shared.prompt_for_free_text(
            grp,
            timeout=10.0,
            stdin=_MockTTY(),
            stderr=err_rem,
            position=1,
            total=2,
            run_id="run-pre-1",
        )
    assert res_rem is None
    out_rem = err_rem.getvalue()
    assert "Question 1 of 2" in out_rem
    assert "QID: 01-pre001-a1-q1" in out_rem
    assert "[g-" not in out_rem
    assert (
        out_rem.count(
            "Question prompt timed out after 10s; the question stays parked. Answer it later with: aw runs answer run-pre-1."
        )
        == 1
    )

    # 2. Timeout via not-ready select branch with announce_timeout=False stays silent
    err_suppressed = io.StringIO()
    err_suppressed.isatty = lambda: True  # type: ignore[method-assign]
    with mock.patch("select.select", return_value=([], [], [])):
        res_sup = runner_shared.prompt_for_free_text(
            grp,
            timeout=10.0,
            stdin=_MockTTY(),
            stderr=err_suppressed,
            announce_timeout=False,
        )
    assert res_sup is None
    assert "timed out" not in err_suppressed.getvalue()

    # 3. Poll callback wake prints no timeout notice
    err_poll = io.StringIO()
    err_poll.isatty = lambda: True  # type: ignore[method-assign]
    res_poll = runner_shared.prompt_for_free_text(
        grp,
        timeout=10.0,
        stdin=_MockTTY(),
        stderr=err_poll,
        poll_callback=lambda: True,
    )
    assert res_poll is None
    assert "timed out" not in err_poll.getvalue()

    # 4. EOF prints no timeout notice
    err_eof = io.StringIO()
    err_eof.isatty = lambda: True  # type: ignore[method-assign]
    with mock.patch("select.select", return_value=([True], [], [])):
        res_eof = runner_shared.prompt_for_free_text(
            grp,
            timeout=10.0,
            stdin=_MockTTY(b""),
            stderr=err_eof,
        )
    assert res_eof is None
    assert "timed out" not in err_eof.getvalue()

    # 5. Select error prints no timeout notice
    err_sel = io.StringIO()
    err_sel.isatty = lambda: True  # type: ignore[method-assign]
    with mock.patch("select.select", side_effect=OSError("bad fd")):
        res_sel = runner_shared.prompt_for_free_text(
            grp,
            timeout=10.0,
            stdin=_MockTTY(),
            stderr=err_sel,
        )
    assert res_sel is None
    assert "timed out" not in err_sel.getvalue()


def test_safe_oq_author_strips_local_handle_and_consume_restores_on_commit_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """_safe_oq_author avoids leaking OS usernames, and failed OQ commits restore the file cleanly."""
    import getpass
    from agent_workflows import git_commit_helper as _gch

    os_user = getpass.getuser()
    assert runner_shared._safe_oq_author(os_user) == "maintainer"
    assert runner_shared._safe_oq_author("") == "maintainer"
    assert runner_shared._safe_oq_author("developer") == "developer"

    repo = _create_test_repo(tmp_path)
    p1 = _create_plan_with_oqs(
        repo,
        "rst001",
        oqs=[{"id": "OQ-01", "title": "Choice", "blocking": True, "status": "open"}],
    )
    rel = str(p1.relative_to(repo))
    original_bytes = p1.read_bytes()
    orig_hash = runner_shared.sha256_file(p1)

    run_dir = repo / ".aw" / "records" / "runs" / "run-rst001"
    run_dir.mkdir(parents=True, exist_ok=True)
    qid = "01-rst001-a1-OQ-01"
    state = {
        "repo": str(repo),
        "run_id": "run-rst001",
        "driver": {"id": "agy_runipd"},
        "queue": [
            {
                "id6": "rst001",
                "position": 1,
                "status": "awaiting-human",
                "preflight_parked": True,
                "artifact_path": rel,
                "question_ids": [qid],
                "questions": [
                    {
                        "oq_id": "OQ-01",
                        "question_id": "OQ-01",
                        "artifact_path": rel,
                        "artifact_hash": orig_hash,
                    }
                ],
            }
        ],
    }
    question_inbox.write_question(
        run_dir=run_dir,
        item=state["queue"][0],
        question={
            "question_id": qid,
            "oq_id": "OQ-01",
            "text": "Choice?",
            "artifact_path": rel,
            "artifact_hash": orig_hash,
        },
        attempt=1,
        repo=repo,
    )
    ans_res = question_inbox.write_answer(
        run_dir,
        qid,
        answer="Option A",
        actor="human",
        sender=os_user,
        channel="cli",
    )
    assert ans_res.recorded is True

    monkeypatch.setattr(
        _gch,
        "offer_commit",
        lambda *a, **kw: _gch.CommitOutcome("error", None, (), "hook rejected"),
    )
    requeued = runner_shared.consume_answers(run_dir, state)
    assert requeued == []
    assert p1.read_bytes() == original_bytes
    events = [
        json.loads(line)
        for line in (run_dir / "events.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert any(e.get("event") == "answer-commit-failed" for e in events)


class _FakeTTYInput:
    """Fake TTY stdin stream that feeds scripted byte lines without an OS fd."""

    def __init__(self, lines: list[bytes]) -> None:
        self._lines = list(lines)

    def isatty(self) -> bool:
        return True

    def read(self, _n: int = 4096) -> bytes:
        if self._lines:
            return self._lines.pop(0)
        return b""


class _FakeTTYOutput(io.StringIO):
    """Fake TTY stderr stream capturing rendered box output."""

    def isatty(self) -> bool:
        return True


def _sample_v2_choice_payload(
    artifact_id: str,
    qid: str = "OQ-01",
    *,
    set_id: str = "runneroq",
    blocking: bool = True,
    owner: str | None = "test author",
    subject_and_purpose: str = (
        "Plan adds structured open questions.\n"
        "Choose which storage backend holds the cache."
    ),
    options: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "schema": "aw.question/v2",
        "qid": qid,
        "artifact_id": artifact_id,
        "set_id": set_id,
        "question_kind": "choice",
        "subject_and_purpose": subject_and_purpose,
        "evidence": ["agent_workflows/artifact_meta.py indexes logs in SQLite."],
        "options": options
        or [
            {
                "label": "Keep single SQLite file",
                "description": "Stores open_questions alongside existing index tables with zero new files.",
            },
            {
                "label": "Create separate database",
                "description": "Adds a second cache file and extra file handles on shared storage.",
            },
        ],
        "recommendation": {
            "option": 1,
            "reason": "Avoids extra filesystem metadata RPCs on shared storage.",
            "strength": "strong",
        },
        "uncertainty": None,
        "blocking": blocking,
        "allow_free_text": True,
    }
    if owner is not None:
        payload["owner"] = owner
    return payload


def _sample_v2_free_text_payload(
    artifact_id: str,
    qid: str = "OQ-02",
    *,
    set_id: str = "runneroq",
    blocking: bool = False,
    owner: str | None = "test author",
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "schema": "aw.question/v2",
        "qid": qid,
        "artifact_id": artifact_id,
        "set_id": set_id,
        "question_kind": "free_text",
        "subject_and_purpose": "Name the optional label prefix for audit exports.",
        "evidence": [],
        "evidence_none_reason": "No existing export prefix convention exists in this repository.",
        "options": [],
        "recommendation": None,
        "recommendation_strength": "none",
        "recommendation_absence_reason": "Naming preference is purely up to the operator.",
        "uncertainty": "Changing the prefix later requires updating downstream filters.",
        "blocking": blocking,
        "allow_free_text": True,
    }
    if owner is not None:
        payload["owner"] = owner
    return payload


def _add_and_commit_v2_question(
    repo: Path,
    artifact_id: str,
    payload: dict[str, Any],
) -> Path:
    from agent_workflows import meta_cli, open_questions

    ctx = meta_cli.meta_context(repo)
    open_questions.add_question(
        repo,
        artifact_id,
        payload,
        actor="test-author",
        project_context=ctx,
    )
    log_path = repo / ".aw" / "records" / "meta" / f"{artifact_id}.jsonl"
    subprocess.run(["git", "add", str(log_path)], cwd=repo, check=True)
    subprocess.run(
        ["git", "commit", "-qm", f"add v2 question {artifact_id} {payload['qid']}"],
        cwd=repo,
        check=True,
    )
    return log_path


def test_v2_preflight_collection_precedence_blocking_and_fallback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """V-01 (95cah-bic45 AC-05): collect_preflight_questions reads v2 + legacy, enforces v2 precedence, filters --blocking-only, and falls back to log replay."""
    from agent_workflows import artifact_meta, meta_cli, open_questions

    repo = _create_test_repo(tmp_path)
    p1 = _create_plan_with_oqs(
        repo,
        "v2c001",
        setid="runneroq",
        order=1,
        oqs=[
            # OQ-01 also exists as an open v2 question -> legacy must be skipped
            {
                "id": "OQ-01",
                "title": "Legacy duplicate of open v2 OQ-01",
                "blocking": True,
                "status": "open",
            },
            # OQ-03 exists only as legacy -> must be kept
            {
                "id": "OQ-03",
                "title": "Legacy-only question",
                "blocking": False,
                "status": "open",
                "rationale": "Legacy detail context.",
            },
            # OQ-04 exists as a resolved v2 question -> legacy must be skipped
            {
                "id": "OQ-04",
                "title": "Legacy duplicate of resolved v2 OQ-04",
                "blocking": True,
                "status": "open",
            },
        ],
    )
    p_v2_blocking = _sample_v2_choice_payload("v2c001", "OQ-01", blocking=True)
    p_v2_nonblocking = _sample_v2_free_text_payload("v2c001", "OQ-02", blocking=False)
    p_v2_resolved = _sample_v2_free_text_payload("v2c001", "OQ-04", blocking=True)
    _add_and_commit_v2_question(repo, "v2c001", p_v2_blocking)
    _add_and_commit_v2_question(repo, "v2c001", p_v2_nonblocking)
    log_path = _add_and_commit_v2_question(repo, "v2c001", p_v2_resolved)

    ctx = meta_cli.meta_context(repo)
    open_questions.resolve_question(
        repo,
        "v2c001",
        "OQ-04",
        answer="Already settled",
        reason="Settled before preflight.",
        resolved_by="user",
        resolution_source="cli",
        actor="test-author",
        project_context=ctx,
    )
    subprocess.run(["git", "add", str(log_path)], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", "resolve OQ-04"], cwd=repo, check=True)

    queue = [
        {
            "position": 1,
            "id6": "v2c001",
            "setid": "runneroq",
            "configured_file": str(p1.relative_to(repo)),
        }
    ]
    log_rel = ".aw/records/meta/v2c001.jsonl"
    log_hash = runner_shared.sha256_file(log_path)

    default_qs = runner_shared.collect_preflight_questions(repo, queue)
    assert [(q.oq_id, q.format) for q in default_qs] == [("OQ-01", "v2")]

    all_qs = runner_shared.collect_preflight_questions(repo, queue, blocking_only=False)
    by_qid = {q.oq_id: q for q in all_qs}
    assert set(by_qid.keys()) == {"OQ-01", "OQ-02", "OQ-03"}

    q1 = by_qid["OQ-01"]
    assert q1.format == "v2"
    assert q1.blocking is True
    assert q1.log_path == log_rel
    assert q1.artifact_hash == log_hash
    assert q1.set_id == "runneroq"
    assert q1.line == 0
    assert q1.payload is not None
    assert q1.payload["subject_and_purpose"] == p_v2_blocking["subject_and_purpose"]
    assert q1.text == p_v2_blocking["subject_and_purpose"]
    assert q1.heading == "Plan adds structured open questions."

    q2 = by_qid["OQ-02"]
    assert q2.format == "v2"
    assert q2.blocking is False
    assert q2.log_path == log_rel
    assert q2.artifact_hash == log_hash
    assert q2.payload is not None
    assert (
        q2.payload["evidence_none_reason"] == p_v2_nonblocking["evidence_none_reason"]
    )

    q3 = by_qid["OQ-03"]
    assert q3.format == "legacy"
    assert q3.blocking is False
    assert q3.log_path == ""
    assert q3.payload is None
    assert q3.artifact_hash == runner_shared.sha256_file(p1)

    # --blocking-only filters both v2 and legacy
    blocking_qs = runner_shared.collect_preflight_questions(
        repo, queue, blocking_only=True
    )
    assert [(q.oq_id, q.format) for q in blocking_qs] == [("OQ-01", "v2")]

    # Missing/unreadable SQLite cache falls back cleanly to metadata log replay
    index_db = repo / ".aw" / "state" / "index.db"
    if index_db.exists():
        index_db.unlink()
    monkeypatch.setattr(
        artifact_meta,
        "open_question_rows",
        lambda *_a, **_kw: (_ for _ in ()).throw(
            RuntimeError("sqlite cache unreadable")
        ),
    )
    fallback_qs = runner_shared.collect_preflight_questions(
        repo, queue, blocking_only=False
    )
    fb_by_qid = {q.oq_id: q for q in fallback_qs}
    assert set(fb_by_qid.keys()) == {"OQ-01", "OQ-02", "OQ-03"}
    assert fb_by_qid["OQ-01"].format == "v2"
    assert fb_by_qid["OQ-01"].log_path == log_rel
    assert fb_by_qid["OQ-01"].artifact_hash == log_hash
    assert fb_by_qid["OQ-02"].format == "v2"
    assert fb_by_qid["OQ-03"].format == "legacy"


def test_v2_preflight_display_grouping_and_choice_number_mapping(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """V-02 (95cah-bic45 AC-05): v2 and legacy render in the shared box, identical v2 questions group via question_fingerprint_v2, and '1' maps to option[0].label."""
    from agent_workflows import meta_cli, open_questions

    repo = _create_test_repo(tmp_path)
    _create_plan_with_oqs(
        repo,
        "v2d001",
        setid="runneroq",
        order=1,
        oqs=[
            {
                "id": "OQ-03",
                "title": "Legacy retention window",
                "blocking": False,
                "status": "open",
                "rationale": "Choose retention days for old logs.",
            }
        ],
    )
    _create_plan_with_oqs(
        repo,
        "v2d002",
        setid="runneroq",
        order=2,
        oqs=[],
    )

    shared_subject = "Choose cache storage backend shared by both plans."
    _add_and_commit_v2_question(
        repo,
        "v2d001",
        _sample_v2_choice_payload(
            "v2d001", "OQ-01", blocking=True, subject_and_purpose=shared_subject
        ),
    )
    _add_and_commit_v2_question(
        repo,
        "v2d002",
        _sample_v2_choice_payload(
            "v2d002", "OQ-01", blocking=True, subject_and_purpose=shared_subject
        ),
    )
    _add_and_commit_v2_question(
        repo,
        "v2d001",
        _sample_v2_free_text_payload("v2d001", "OQ-02", blocking=False),
    )

    fake_in = _FakeTTYInput(
        [
            b"1\n",  # Group 1 (grouped v2 choice across v2d001 + v2d002) -> option 1 label
            b"audit-v2\n",  # Group 2 (v2 free_text on v2d001) -> free text
            b"keep 30 days\n",  # Group 3 (legacy on v2d001) -> legacy markdown
        ]
    )
    fake_err = _FakeTTYOutput()
    monkeypatch.setattr("sys.stdin", fake_in)
    monkeypatch.setattr("sys.stderr", fake_err)
    monkeypatch.setattr("select.select", lambda r, _w, _x, _t=None: (r, [], []))

    args = argparse.Namespace(
        repo=str(repo),
        selectors=["pending"],
        prepare_only=False,
        blocking_only=False,
        include_non_blocking=True,
        question_timeout=60,
        output_mode="clean",
        verbosity=0,
        yes=True,
    )
    with mock.patch(
        "agent_workflows.runner_shared.enforce_freeze_time_refusal", return_value=None
    ):
        runner_shared.initialize_run_core(
            args,
            host="oc",
            driver_path=None,
            host_options={},
            labels=runner_shared.OC_HOST_LABELS,
            expand_selectors_fn=lambda _m, _s, **_k: ["v2d001", "v2d002"],
            enforce_dependency_preflight_fn=lambda _r, _p: None,
            run_order_rationale_fn=lambda _q, _s: [],
            announce_run_order_fn=lambda _r, _s: None,
            write_report_fn=lambda _r, _s: None,
        )

    shown = fake_err.getvalue()
    # 4 questions across 2 plans collapse into 3 distinct groups via question_fingerprint_v2
    assert "Question 1 of 3" in shown
    assert "Question 2 of 3" in shown
    assert "Question 3 of 3" in shown
    assert "Affects 2 items:" in shown
    assert "QID: OQ-01" in shown
    assert "QID: OQ-02" in shown
    assert "QID: OQ-03" in shown
    assert "No existing export prefix convention exists in this repository." in shown
    assert "Naming preference is purely up to the operator." in shown
    assert (
        "Enter an option number, or type a free-text answer (a decision, a question, or a request for more context)."
        in shown
    )
    assert (
        "Type a free-text answer (a decision, a question, or a request for more context)."
        in shown
    )
    assert shown.count("\nAnswer: ") == 3

    # Verify typing '1' recorded option[0]['label'] on BOTH artifacts
    ctx = meta_cli.meta_context(repo)
    for aid in ("v2d001", "v2d002"):
        rec = open_questions.load_question_record(
            repo, aid, "OQ-01", project_context=ctx
        )
        assert rec is not None
        assert rec.state["status"] == "resolved"
        assert rec.resolution is not None
        assert rec.resolution["answer"] == "Keep single SQLite file"
        assert rec.resolution["reason"] == "No reason was given."
        assert rec.resolution["resolution_source"] == "runner"

    rec2 = open_questions.load_question_record(
        repo, "v2d001", "OQ-02", project_context=ctx
    )
    assert rec2 is not None and rec2.resolution is not None
    assert rec2.resolution["answer"] == "audit-v2"


def test_v2_preflight_record_persistence_mixed_plan_and_guards(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """V-03 (95cah-bic45 AC-05): v2 answers write oq_resolve without touching .md, mixed plans avoid hash collisions, stale/double-resolve return False, and commit failure rolls back the log."""
    from agent_workflows import artifact_meta, meta_cli, open_questions
    from agent_workflows import git_commit_helper as _gch

    repo = _create_test_repo(tmp_path)

    # 1. v2-only plan: .md bytes stay unchanged and commit touches only the metadata log
    p_v2only = _create_plan_with_oqs(repo, "v2p002", setid="runneroq", order=1, oqs=[])
    _add_and_commit_v2_question(
        repo, "v2p002", _sample_v2_choice_payload("v2p002", "OQ-01", blocking=True)
    )
    v2only_md_before = p_v2only.read_bytes()

    monkeypatch.setattr("sys.stdin", _FakeTTYInput([b"2\n"]))
    monkeypatch.setattr("sys.stderr", _FakeTTYOutput())
    monkeypatch.setattr("select.select", lambda r, _w, _x, _t=None: (r, [], []))

    args = argparse.Namespace(
        repo=str(repo),
        selectors=["pending"],
        prepare_only=False,
        blocking_only=False,
        include_non_blocking=True,
        question_timeout=60,
        output_mode="clean",
        verbosity=0,
        yes=True,
    )
    with mock.patch(
        "agent_workflows.runner_shared.enforce_freeze_time_refusal", return_value=None
    ):
        runner_shared.initialize_run_core(
            args,
            host="oc",
            driver_path=None,
            host_options={},
            labels=runner_shared.OC_HOST_LABELS,
            expand_selectors_fn=lambda _m, _s, **_k: ["v2p002"],
            enforce_dependency_preflight_fn=lambda _r, _p: None,
            run_order_rationale_fn=lambda _q, _s: [],
            announce_run_order_fn=lambda _r, _s: None,
            write_report_fn=lambda _r, _s: None,
        )

    assert p_v2only.read_bytes() == v2only_md_before
    committed_files = subprocess.check_output(
        ["git", "diff-tree", "--no-commit-id", "--name-only", "-r", "HEAD"],
        cwd=repo,
        text=True,
    ).splitlines()
    assert committed_files == [".aw/records/meta/v2p002.jsonl"]

    ctx = meta_cli.meta_context(repo)
    rec_only = open_questions.load_question_record(
        repo, "v2p002", "OQ-01", project_context=ctx
    )
    assert rec_only is not None and rec_only.resolution is not None
    assert rec_only.resolution["answer"] == "Create separate database"
    assert rec_only.resolution["reason"] == "No reason was given."
    assert rec_only.resolution["resolved_by"] == "user"
    assert rec_only.resolution["resolution_source"] == "runner"

    # 2. Mixed plan holding two v2 questions (blocking + non-blocking) and one legacy question
    p_mixed = _create_plan_with_oqs(
        repo,
        "v2p001",
        setid="runneroq",
        order=2,
        oqs=[
            {
                "id": "OQ-03",
                "title": "Legacy formatting mode",
                "blocking": False,
                "status": "open",
            }
        ],
    )
    _add_and_commit_v2_question(
        repo, "v2p001", _sample_v2_choice_payload("v2p001", "OQ-01", blocking=True)
    )
    _add_and_commit_v2_question(
        repo, "v2p001", _sample_v2_free_text_payload("v2p001", "OQ-02", blocking=False)
    )
    head_before_mixed = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=repo, text=True
    ).strip()

    monkeypatch.setattr(
        "sys.stdin",
        _FakeTTYInput([b"1\n", b"pref-x\n", b"legacy answer\n"]),
    )
    monkeypatch.setattr("sys.stderr", _FakeTTYOutput())
    with mock.patch(
        "agent_workflows.runner_shared.enforce_freeze_time_refusal", return_value=None
    ):
        runner_shared.initialize_run_core(
            args,
            host="oc",
            driver_path=None,
            host_options={},
            labels=runner_shared.OC_HOST_LABELS,
            expand_selectors_fn=lambda _m, _s, **_k: ["v2p001"],
            enforce_dependency_preflight_fn=lambda _r, _p: None,
            run_order_rationale_fn=lambda _q, _s: [],
            announce_run_order_fn=lambda _r, _s: None,
            write_report_fn=lambda _r, _s: None,
        )

    r1 = open_questions.load_question_record(
        repo, "v2p001", "OQ-01", project_context=ctx
    )
    r2 = open_questions.load_question_record(
        repo, "v2p001", "OQ-02", project_context=ctx
    )
    assert r1 is not None and r1.state["status"] == "resolved"
    assert (
        r1.resolution is not None
        and r1.resolution["answer"] == "Keep single SQLite file"
    )
    assert r2 is not None and r2.state["status"] == "resolved"
    assert r2.resolution is not None and r2.resolution["answer"] == "pref-x"
    assert "- Status: resolved" in p_mixed.read_text(encoding="utf-8")
    assert "legacy answer" in p_mixed.read_text(encoding="utf-8")

    touched_in_mixed = set(
        subprocess.check_output(
            ["git", "diff", "--name-only", head_before_mixed, "HEAD"],
            cwd=repo,
            text=True,
        ).splitlines()
    )
    assert touched_in_mixed == {
        ".aw/records/meta/v2p001.jsonl",
        p_mixed.relative_to(repo).as_posix(),
    }

    # 3. Stale-hash refusal, double-resolve refusal, and rollback on commit failure
    _create_plan_with_oqs(repo, "v2p003", setid="runneroq", order=3, oqs=[])
    log_p3 = _add_and_commit_v2_question(
        repo, "v2p003", _sample_v2_choice_payload("v2p003", "OQ-01", blocking=True)
    )
    stale_hash = runner_shared.sha256_file(log_p3)
    artifact_meta.append(
        "v2p003",
        [{"op": "note", "message": "concurrent metadata edit"}],
        project_context=ctx,
        actor={"tool": "test"},
    )
    bytes_after_edit = log_p3.read_bytes()

    # Stale hash -> returns False and writes nothing
    assert (
        runner_shared.record_oq_answer(
            repo,
            ".aw/records/meta/v2p003.jsonl",
            "OQ-01",
            answer="Keep single SQLite file",
            who="maintainer",
            channel="aw oc run pre-flight",
            date="2026-12-06",
            expected_hash=stale_hash,
            fmt="v2",
            artifact_id="v2p003",
        )
        is False
    )
    assert log_p3.read_bytes() == bytes_after_edit

    # Valid hash resolves once
    fresh_hash = runner_shared.sha256_file(log_p3)
    assert (
        runner_shared.record_oq_answer(
            repo,
            ".aw/records/meta/v2p003.jsonl",
            "OQ-01",
            answer="Keep single SQLite file",
            who="maintainer",
            channel="aw oc run pre-flight",
            date="2026-12-06",
            expected_hash=fresh_hash,
            fmt="v2",
            artifact_id="v2p003",
        )
        is True
    )
    bytes_after_resolve = log_p3.read_bytes()

    # Double-resolve -> returns False and writes nothing
    assert (
        runner_shared.record_oq_answer(
            repo,
            ".aw/records/meta/v2p003.jsonl",
            "OQ-01",
            answer="Create separate database",
            who="maintainer",
            channel="aw oc run pre-flight",
            date="2026-12-06",
            expected_hash=runner_shared.sha256_file(log_p3),
            fmt="v2",
            artifact_id="v2p003",
        )
        is False
    )
    assert log_p3.read_bytes() == bytes_after_resolve

    # Rollback on commit failure for v2 metadata log
    _create_plan_with_oqs(repo, "v2p004", setid="runneroq", order=4, oqs=[])
    log_p4 = _add_and_commit_v2_question(
        repo, "v2p004", _sample_v2_choice_payload("v2p004", "OQ-01", blocking=True)
    )
    log_p4_before = log_p4.read_bytes()
    monkeypatch.setattr("sys.stdin", _FakeTTYInput([b"1\n"]))
    monkeypatch.setattr("sys.stderr", _FakeTTYOutput())
    with (
        mock.patch(
            "agent_workflows.runner_shared.enforce_freeze_time_refusal",
            return_value=None,
        ),
        mock.patch.object(
            _gch,
            "offer_commit",
            return_value=_gch.CommitOutcome("error", None, (), "hook rejected"),
        ),
    ):
        runner_shared.initialize_run_core(
            args,
            host="oc",
            driver_path=None,
            host_options={},
            labels=runner_shared.OC_HOST_LABELS,
            expand_selectors_fn=lambda _m, _s, **_k: ["v2p004"],
            enforce_dependency_preflight_fn=lambda _r, _p: None,
            run_order_rationale_fn=lambda _q, _s: [],
            announce_run_order_fn=lambda _r, _s: None,
            write_report_fn=lambda _r, _s: None,
        )
    assert log_p4.read_bytes() == log_p4_before


def test_v2_preflight_non_interactive_parks_valid_v2_record(tmp_path: Path) -> None:
    """V-05 (95cah-bic45 AC-05): Non-interactive preflight parks v2 questions as schema-valid aw.question/v2 records pointing at the metadata log."""
    from agent_workflows import question_schema

    repo = _create_test_repo(tmp_path)
    _create_plan_with_oqs(repo, "v2k001", setid="runneroq", order=1, oqs=[])
    log_path = _add_and_commit_v2_question(
        repo, "v2k001", _sample_v2_choice_payload("v2k001", "OQ-01", blocking=True)
    )
    expected_log_hash = runner_shared.sha256_file(log_path)

    args = argparse.Namespace(
        repo=str(repo),
        selectors=["pending"],
        prepare_only=False,
        unattended=True,
    )
    with mock.patch(
        "agent_workflows.runner_shared.enforce_freeze_time_refusal", return_value=None
    ):
        run_dir = runner_shared.initialize_run_core(
            args,
            host="oc",
            driver_path=None,
            host_options={},
            labels=runner_shared.OC_HOST_LABELS,
            expand_selectors_fn=lambda _m, _s, **_k: ["v2k001"],
            enforce_dependency_preflight_fn=lambda _r, _p: None,
            run_order_rationale_fn=lambda _q, _s: [],
            announce_run_order_fn=lambda _r, _s: None,
            write_report_fn=lambda _r, _s: None,
        )

    parked_list = question_inbox.read_questions(run_dir)
    assert len(parked_list) == 1
    parked = parked_list[0]

    verdict = question_schema.validate_question_v2(parked, scope="run")
    assert verdict.ok, f"parked record failed validation: {verdict.violations}"
    assert parked["schema"] == "aw.question/v2"
    assert parked["format"] == "v2"
    assert parked["oq_id"] == "OQ-01"
    assert parked["artifact_path"] == ".aw/records/meta/v2k001.jsonl"
    assert parked["artifact_hash"] == expected_log_hash
    assert parked["options"][0]["label"] == "Keep single SQLite file"

    # Offline answers.md renders the parked v2 question with its structured sections
    state = runner_shared.load_state(run_dir)
    ans_md = question_inbox.write_answers_file(
        run_dir, state, resume_command=f"aw oc resume {run_dir.name}"
    )
    assert ans_md is not None and ans_md.is_file()
    ans_md_text = ans_md.read_text(encoding="utf-8")
    assert "Keep single SQLite file" in ans_md_text
    assert "Recommendation (strong)" in ans_md_text


def test_v2_preflight_partial_answer_then_park_uses_refreshed_log_hash(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Answering one v2 question and skipping a second on the same plan parks the skipped question with the post-commit log hash so resume succeeds."""
    from agent_workflows import meta_cli, open_questions

    repo = _create_test_repo(tmp_path)
    _create_plan_with_oqs(repo, "v2k002", setid="runneroq", order=1, oqs=[])
    _add_and_commit_v2_question(
        repo, "v2k002", _sample_v2_choice_payload("v2k002", "OQ-01", blocking=True)
    )
    log_path = _add_and_commit_v2_question(
        repo, "v2k002", _sample_v2_free_text_payload("v2k002", "OQ-02", blocking=True)
    )
    hash_before_preflight = runner_shared.sha256_file(log_path)

    # Answer OQ-01 with option 1, then skip OQ-02 (empty line) so OQ-02 is parked.
    monkeypatch.setattr("sys.stdin", _FakeTTYInput([b"1\n", b"\n"]))
    monkeypatch.setattr("sys.stderr", _FakeTTYOutput())
    monkeypatch.setattr("select.select", lambda r, _w, _x, _t=None: (r, [], []))

    args = argparse.Namespace(
        repo=str(repo),
        selectors=["pending"],
        prepare_only=False,
        blocking_only=False,
        question_timeout=60,
        output_mode="clean",
        verbosity=0,
        yes=True,
    )
    with mock.patch(
        "agent_workflows.runner_shared.enforce_freeze_time_refusal", return_value=None
    ):
        run_dir = runner_shared.initialize_run_core(
            args,
            host="oc",
            driver_path=None,
            host_options={},
            labels=runner_shared.OC_HOST_LABELS,
            expand_selectors_fn=lambda _m, _s, **_k: ["v2k002"],
            enforce_dependency_preflight_fn=lambda _r, _p: None,
            run_order_rationale_fn=lambda _q, _s: [],
            announce_run_order_fn=lambda _r, _s: None,
            write_report_fn=lambda _r, _s: None,
        )

    hash_after_oq1 = runner_shared.sha256_file(log_path)
    assert hash_after_oq1 != hash_before_preflight

    parked_list = question_inbox.read_questions(run_dir)
    assert len(parked_list) == 1
    parked = parked_list[0]
    assert parked["oq_id"] == "OQ-02"
    assert parked["artifact_path"] == ".aw/records/meta/v2k002.jsonl"
    assert parked["artifact_hash"] == hash_after_oq1

    # Answering the parked OQ-02 and resuming via consume_answers must succeed (not answer-stale).
    assert question_inbox.write_answer(
        run_dir,
        parked["question_id"],
        answer="export-prefix",
        channel="cli",
        sender="tester",
        actor="human",
    ).recorded
    state = runner_shared.load_state(run_dir)
    requeued = runner_shared.consume_answers(run_dir, state)
    assert requeued == ["v2k002"]

    ctx = meta_cli.meta_context(repo)
    rec2 = open_questions.load_question_record(
        repo, "v2k002", "OQ-02", project_context=ctx
    )
    assert rec2 is not None and rec2.state["status"] == "resolved"
    assert rec2.resolution is not None
    assert rec2.resolution["answer"] == "export-prefix"
    assert rec2.resolution["resolution_source"] == "runner"


def _stamp_open_questions_v2_cutover(
    repo: Path, cutover_date: str = "2026-12-31"
) -> None:
    cfg_path = repo / ".aw" / "config" / "project.json"
    cfg_data = json.loads(cfg_path.read_text(encoding="utf-8"))
    cutovers = dict(cfg_data.get("cutovers") or {})
    cutovers["open_questions_v2"] = cutover_date
    cfg_data["cutovers"] = cutovers
    cfg_path.write_text(json.dumps(cfg_data, indent=2) + "\n", encoding="utf-8")
    subprocess.run(["git", "add", str(cfg_path)], cwd=repo, check=True)
    subprocess.run(
        ["git", "commit", "-qm", f"stamp open_questions_v2={cutover_date}"],
        cwd=repo,
        check=True,
    )


def test_preflight_default_blocking_only_and_non_human_owner_filter_all_branches(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """E-01 / V-01: Default preflight skips Blocking: no and non-human owners across SQLite v2, log-replay fallback, and legacy Markdown while keeping human/role owners."""
    from agent_workflows import artifact_meta

    repo = _create_test_repo(tmp_path)

    # Plan 1: legacy Markdown with blocking/non-blocking and human/non-human owners.
    p_leg = _create_plan_with_oqs(
        repo,
        "flt001",
        setid="fltset",
        order=1,
        oqs=[
            {"id": "OQ-01", "blocking": True, "owner": "human"},
            {"id": "OQ-02", "blocking": True, "owner": "maintainer"},
            {"id": "OQ-03", "blocking": True, "owner": "plan author"},
            {"id": "OQ-04", "blocking": True, "owner": "test author"},
            {"id": "OQ-05", "blocking": True, "owner": None},
            {"id": "OQ-06", "blocking": False, "owner": "maintainer"},
            {"id": "OQ-07", "blocking": True, "owner": "executor"},
            {"id": "OQ-08", "blocking": True, "owner": "agent"},
            {"id": "OQ-09", "blocking": False, "owner": "worker"},
            {"id": "OQ-10", "blocking": True, "owner": "runner"},
        ],
    )

    # Plan 2: structured v2 questions (blocking/non-blocking, human/non-human owners).
    p_v2 = _create_plan_with_oqs(
        repo,
        "flt002",
        setid="fltset",
        order=2,
        oqs=[],
    )
    _add_and_commit_v2_question(
        repo,
        "flt002",
        _sample_v2_choice_payload("flt002", "OQ-01", blocking=True, owner="human"),
    )
    _add_and_commit_v2_question(
        repo,
        "flt002",
        _sample_v2_choice_payload(
            "flt002", "OQ-02", blocking=True, owner="plan author"
        ),
    )
    _add_and_commit_v2_question(
        repo,
        "flt002",
        _sample_v2_choice_payload("flt002", "OQ-03", blocking=True, owner=None),
    )
    _add_and_commit_v2_question(
        repo,
        "flt002",
        _sample_v2_free_text_payload(
            "flt002", "OQ-04", blocking=False, owner="maintainer"
        ),
    )
    _add_and_commit_v2_question(
        repo,
        "flt002",
        _sample_v2_choice_payload("flt002", "OQ-05", blocking=True, owner="executor"),
    )
    _add_and_commit_v2_question(
        repo,
        "flt002",
        _sample_v2_choice_payload("flt002", "OQ-06", blocking=True, owner="agent"),
    )
    _add_and_commit_v2_question(
        repo,
        "flt002",
        _sample_v2_free_text_payload("flt002", "OQ-07", blocking=False, owner="worker"),
    )
    _add_and_commit_v2_question(
        repo,
        "flt002",
        _sample_v2_choice_payload("flt002", "OQ-08", blocking=True, owner="runner"),
    )

    queue = [
        {
            "position": 1,
            "id6": "flt001",
            "configured_file": str(p_leg.relative_to(repo)),
        },
        {
            "position": 2,
            "id6": "flt002",
            "configured_file": str(p_v2.relative_to(repo)),
        },
    ]

    expected_default = {
        ("flt001", "OQ-01"),
        ("flt001", "OQ-02"),
        ("flt001", "OQ-03"),
        ("flt001", "OQ-04"),
        ("flt001", "OQ-05"),
        ("flt002", "OQ-01"),
        ("flt002", "OQ-02"),
        ("flt002", "OQ-03"),
    }
    expected_with_non_blocking = expected_default | {
        ("flt001", "OQ-06"),
        ("flt002", "OQ-04"),
    }

    # 1. SQLite v2 + legacy Markdown: default skips non-blocking and non-human owners.
    default_qs = runner_shared.collect_preflight_questions(repo, queue)
    assert {(q.artifact_id6, q.oq_id) for q in default_qs} == expected_default

    # 2. SQLite v2 + legacy Markdown: blocking_only=False includes human non-blocking, still skips non-human.
    all_human_qs = runner_shared.collect_preflight_questions(
        repo, queue, blocking_only=False
    )
    assert {
        (q.artifact_id6, q.oq_id) for q in all_human_qs
    } == expected_with_non_blocking

    # 3. Metadata-log replay fallback branch enforces the exact same default + owner filter.
    with monkeypatch.context() as mp:
        mp.setattr(
            artifact_meta,
            "open_question_rows",
            lambda *_a, **_kw: (_ for _ in ()).throw(
                RuntimeError("sqlite cache unavailable")
            ),
        )
        fb_default = runner_shared.collect_preflight_questions(repo, queue)
        assert {(q.artifact_id6, q.oq_id) for q in fb_default} == expected_default

        fb_all = runner_shared.collect_preflight_questions(
            repo, queue, blocking_only=False
        )
        assert {(q.artifact_id6, q.oq_id) for q in fb_all} == expected_with_non_blocking

    # 4. initialize_run_core flag semantics: default (blocking only), --include-non-blocking, and --blocking-only precedence.
    def _run_unattended(**flag_kwargs: Any) -> set[tuple[str, str]]:
        ns = argparse.Namespace(
            repo=str(repo),
            selectors=["pending"],
            prepare_only=False,
            unattended=True,
            **flag_kwargs,
        )
        with mock.patch(
            "agent_workflows.runner_shared.enforce_freeze_time_refusal",
            return_value=None,
        ):
            rdir = runner_shared.initialize_run_core(
                ns,
                host="oc",
                driver_path=None,
                host_options={},
                labels=runner_shared.OC_HOST_LABELS,
                expand_selectors_fn=lambda _m, _s, **_k: ["flt001", "flt002"],
                enforce_dependency_preflight_fn=lambda _r, _p: None,
                run_order_rationale_fn=lambda _q, _s: [],
                announce_run_order_fn=lambda _r, _s: None,
                write_report_fn=lambda _r, _s: None,
            )
        return {
            (q["artifact_id6"], q["oq_id"]) for q in question_inbox.read_questions(rdir)
        }

    assert _run_unattended() == expected_default
    assert _run_unattended(include_non_blocking=True) == expected_with_non_blocking
    # --blocking-only takes precedence over --include-non-blocking
    assert (
        _run_unattended(include_non_blocking=True, blocking_only=True)
        == expected_default
    )


def test_preflight_refuses_post_cutover_v1_and_non_human_owner_ipd_q503(
    tmp_path: Path,
) -> None:
    """E-02 / V-02: Post-cutover plans violating IPD-Q503 raise DriverError before prompting or run_dir creation, while pre-cutover and unstamped plans pass."""
    repo = _create_test_repo(tmp_path)
    _stamp_open_questions_v2_cutover(repo, "2026-12-31")

    # (a) Post-cutover plan with legacy Markdown ### OQ-* block.
    _create_plan_with_oqs(
        repo,
        "q503l1",
        setid="q503s",
        order=1,
        when="2026-12-31",
        oqs=[
            {
                "id": "OQ-01",
                "title": "Legacy markdown question after cutover",
                "blocking": True,
                "owner": "maintainer",
            }
        ],
    )

    # (b) Post-cutover plan with structured v2 question carrying forbidden non-human owner.
    _create_plan_with_oqs(
        repo,
        "q503v2",
        setid="q503s",
        order=2,
        when="2026-12-31",
        oqs=[],
    )
    _add_and_commit_v2_question(
        repo,
        "q503v2",
        _sample_v2_choice_payload(
            "q503v2", "OQ-01", set_id="q503s", blocking=True, owner="executor"
        ),
    )

    # (c) Pre-cutover plan with legacy Markdown ### OQ-* block (must be allowed).
    _create_plan_with_oqs(
        repo,
        "q503pr",
        setid="q503s",
        order=3,
        when="2026-12-30",
        oqs=[
            {
                "id": "OQ-01",
                "title": "Pre-cutover legacy question",
                "blocking": True,
                "owner": "maintainer",
            }
        ],
    )

    # (d) Post-cutover plan in terminal executed/ directory (must be skipped by enforce_open_questions_v2_preflight).
    p_exec = _create_plan_with_oqs(
        repo,
        "q503ex",
        setid="q503s",
        order=4,
        when="2026-12-31",
        status="executed",
        disposition="executed",
        oqs=[
            {
                "id": "OQ-01",
                "title": "Historical executed legacy question",
                "blocking": False,
                "owner": "executor",
            }
        ],
    )
    runner_shared.enforce_open_questions_v2_preflight(
        repo,
        [
            {
                "id6": "q503ex",
                "artifact_type": "ipd",
                "configured_file": str(p_exec.relative_to(repo)),
            }
        ],
    )

    def _run_dir_count(r: Path) -> int:
        total = 0
        for d in (r / ".aw" / "records" / "runs", r / ".aw" / "runs"):
            if d.is_dir():
                total += len(list(d.iterdir()))
        return total

    prompt_called = [False]

    def _forbidden_prompt(*_a: Any, **_kw: Any) -> str:
        prompt_called[0] = True
        raise AssertionError("preflight prompt must not open when IPD-Q503 refuses")

    def _invoke(ids: list[str], target_repo: Path = repo) -> Path:
        ns = argparse.Namespace(
            repo=str(target_repo),
            selectors=["pending"],
            prepare_only=False,
            question_timeout=60,
            output_mode="clean",
            verbosity=0,
            yes=True,
        )
        with (
            mock.patch(
                "agent_workflows.runner_shared.is_interactive_run", return_value=True
            ),
            mock.patch(
                "agent_workflows.runner_shared.enforce_freeze_time_refusal",
                return_value=None,
            ),
            mock.patch(
                "agent_workflows.runner_shared.prompt_for_free_text",
                side_effect=_forbidden_prompt,
            ),
        ):
            return runner_shared.initialize_run_core(
                ns,
                host="oc",
                driver_path=None,
                host_options={},
                labels=runner_shared.OC_HOST_LABELS,
                expand_selectors_fn=lambda _m, _s, **_k: ids,
                enforce_dependency_preflight_fn=lambda _r, _p: None,
                run_order_rationale_fn=lambda _q, _s: [],
                announce_run_order_fn=lambda _r, _s: None,
                write_report_fn=lambda _r, _s: None,
            )

    # Single post-cutover legacy Markdown violation -> DriverError, no prompt, no run_dir.
    with pytest.raises(runner_shared.DriverError) as exc_leg:
        _invoke(["q503l1"])
    msg_leg = str(exc_leg.value)
    assert ipd_lint.C_OQ_V2_REQUIRED in msg_leg
    assert "q503l1" in msg_leg
    assert "aw oq add q503l1 --from-json <FILE|->" in msg_leg
    assert prompt_called[0] is False
    assert _run_dir_count(repo) == 0

    # Single post-cutover v2 non-human owner violation -> DriverError, no prompt, no run_dir.
    with pytest.raises(runner_shared.DriverError) as exc_v2:
        _invoke(["q503v2"])
    msg_v2 = str(exc_v2.value)
    assert ipd_lint.C_OQ_V2_REQUIRED in msg_v2
    assert "q503v2" in msg_v2
    assert "aw oq add q503v2 --from-json <FILE|->" in msg_v2
    assert prompt_called[0] is False
    assert _run_dir_count(repo) == 0

    # Queue with both violating plans reports ALL offending plans in one DriverError.
    with pytest.raises(runner_shared.DriverError) as exc_both:
        _invoke(["q503l1", "q503pr", "q503v2"])
    msg_both = str(exc_both.value)
    assert "q503l1" in msg_both
    assert "q503v2" in msg_both
    assert "q503pr" not in msg_both
    assert prompt_called[0] is False
    assert _run_dir_count(repo) == 0

    # Pre-cutover legacy plan in the same stamped repo passes preflight cleanly.
    ns_pre = argparse.Namespace(
        repo=str(repo),
        selectors=["pending"],
        prepare_only=False,
        unattended=True,
    )
    with mock.patch(
        "agent_workflows.runner_shared.enforce_freeze_time_refusal", return_value=None
    ):
        run_dir_pre = runner_shared.initialize_run_core(
            ns_pre,
            host="oc",
            driver_path=None,
            host_options={},
            labels=runner_shared.OC_HOST_LABELS,
            expand_selectors_fn=lambda _m, _s, **_k: ["q503pr"],
            enforce_dependency_preflight_fn=lambda _r, _p: None,
            run_order_rationale_fn=lambda _q, _s: [],
            announce_run_order_fn=lambda _r, _s: None,
            write_report_fn=lambda _r, _s: None,
        )
    assert run_dir_pre.is_dir()
    assert len(question_inbox.read_questions(run_dir_pre)) == 1

    # Unstamped repository (no open_questions_v2 cutover) allows post-cutover legacy plans.
    unstamped = _create_test_repo(tmp_path / "unstamped")
    _create_plan_with_oqs(
        unstamped,
        "q503un",
        setid="q503u",
        order=1,
        when="2026-12-31",
        oqs=[
            {
                "id": "OQ-01",
                "title": "Unstamped repo legacy question",
                "blocking": True,
                "owner": "maintainer",
            }
        ],
    )
    ns_un = argparse.Namespace(
        repo=str(unstamped),
        selectors=["pending"],
        prepare_only=False,
        unattended=True,
    )
    with mock.patch(
        "agent_workflows.runner_shared.enforce_freeze_time_refusal", return_value=None
    ):
        run_dir_un = runner_shared.initialize_run_core(
            ns_un,
            host="oc",
            driver_path=None,
            host_options={},
            labels=runner_shared.OC_HOST_LABELS,
            expand_selectors_fn=lambda _m, _s, **_k: ["q503un"],
            enforce_dependency_preflight_fn=lambda _r, _p: None,
            run_order_rationale_fn=lambda _q, _s: [],
            announce_run_order_fn=lambda _r, _s: None,
            write_report_fn=lambda _r, _s: None,
        )
    assert run_dir_un.is_dir()
    assert len(question_inbox.read_questions(run_dir_un)) == 1
