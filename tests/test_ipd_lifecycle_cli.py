"""Tests for `aw ipd begin` fail-closed execution-start receipt (ipdgates Order 03, 44xay-vis40).

Stdlib unittest, git-backed throwaway repos (the receipt binds a real base HEAD and refuses a dirty
tree). Verifies: the happy path writes exactly one atomic receipt binding plan Id / content digest /
frozen requirement+scope digest / exact Scope-Paths / base HEAD / actor / timestamp; a resume re-reads
the same receipt deterministically; a plan-digest change invalidates a prior receipt; and every
fail-closed path (non-conforming lint = exit 1, dirty/ambiguous baseline / missing actor / unresolved
selector / interrupted write = no valid receipt) leaves NO execution authority.
"""

from __future__ import annotations

import argparse
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from dataclasses import replace as _dc_replace
from pathlib import Path
from unittest import mock

from agent_workflows import artifact_meta as AM
from agent_workflows import cli
from agent_workflows import ipd_authoring as A
from agent_workflows import ipd_lifecycle as LC
from agent_workflows import ipd_lint as L
from agent_workflows import ipd_schema as S
from tests import support
from tests.record_builder import RecordBuilder, assert_field


class _PlanText(str):
    """Rendered plan body carrying log-creation parameters for ``_write_plan``."""

    plan_id: str
    scope_paths: str
    status: str

    def __new__(cls, text: str, *, plan_id: str, scope_paths: str, status: str):
        obj = super().__new__(cls, text)
        obj.plan_id = plan_id
        obj.scope_paths = scope_paths
        obj.status = status
        return obj


def _strip_leading_mirror(text: str) -> str:
    lines = text.splitlines(keepends=True)
    idx = 0
    if lines and lines[0].strip() == "---":
        idx = 1
        while idx < len(lines) and lines[idx].strip() != "---":
            idx += 1
        if idx < len(lines):
            idx += 1
    while idx < len(lines) and (
        not lines[idx].strip() or lines[idx].lstrip().startswith("<!-- aw-managed:")
    ):
        idx += 1
    return "".join(lines[idx:])


def _set_plan_scope_paths(root: Path, plan_id: str, scope_paths: str) -> None:
    res = AM.append(
        plan_id,
        [{"op": "set", "fields": {"scope_paths": scope_paths}}],
        dry_run=False,
        project_context=AM.legacy_context(root),
        actor={"tool": "test"},
    )
    if not res.get("committed"):
        raise AssertionError(f"failed to set scope_paths: {res!r}")


def _set_plan_status_in_log(
    root: Path, plan_id: str, old_status: str, new_status: str
) -> None:
    events: list[dict[str, object]] = [
        {"op": "transition", "from": old_status, "to": new_status}
    ]
    if new_status != "approved":
        events.append({"op": "unset", "fields": ["approval", "readiness"]})
    res = AM.append(
        plan_id,
        events,
        dry_run=False,
        project_context=AM.legacy_context(root),
        actor={"tool": "test"},
    )
    if not res.get("committed"):
        raise AssertionError(f"failed to transition status: {res!r}")


def _history_dump(root: Path, plan_id: str) -> str:
    return json.dumps(
        AM.history(plan_id, project_context=AM.legacy_context(root)),
        sort_keys=True,
    )


def _init_git(root: Path) -> None:
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    subprocess.run(["git", "config", "user.email", "t@e.com"], cwd=root, check=True)
    subprocess.run(["git", "config", "user.name", "T"], cwd=root, check=True)
    # Mirror the real repo: the begin receipt lives in the gitignored .aw/state/ tree, so writing it
    # never dirties the worktree (a second begin on a clean base must still succeed).
    (root / ".gitignore").write_text(".aw/state/\n", encoding="utf-8")


def _commit_all(root: Path, message: str) -> None:
    subprocess.run(["git", "add", "-A"], cwd=root, check=True)
    subprocess.run(["git", "commit", "-q", "-m", message], cwd=root, check=True)


def _ready_plan_text(
    *,
    plan_id: str = "abc123",
    scope_paths: str = "agent_workflows/demo.py, tests/test_demo.py",
    status: str = "approved",
) -> str:
    """A conforming child IPD that lints CONFORMING at the pre-execution checkpoint.

    DELEGATES to the ONE shared fixture builder (`tests/support.ready_plan_text`). This file used to
    carry its own copy, and twenty-one such copies is why `planprio` (`17mox-xoc89`) making `Priority` and
    `Work-Kind` required at the ready-to-execute gate broke 175 tests across 21 files at once. See that
    function's note for why it resolves real vocabulary values rather than the `grandfathered` sentinel.
    """

    text = support.ready_plan_text(
        plan_id=plan_id, scope_paths=scope_paths, status=status
    )
    return _PlanText(text, plan_id=plan_id, scope_paths=scope_paths, status=status)


def _completed_plan_text(
    *,
    plan_id: str = "abc123",
    scope_paths: str = "agent_workflows/demo.py, tests/test_demo.py",
    status: str = "approved",
) -> str:
    """A ready-plan whose single E-01/V-01 is marked performed/pass so it lints CONFORMING at
    the pre-transition checkpoint (finalize requires this)."""
    t = _ready_plan_text(plan_id=plan_id, scope_paths=scope_paths, status=status)
    t = t.replace("- [ ] E-01 ", "- [x] E-01 ", 1).replace(
        "  - Execution state: pending", "  - Execution state: performed", 1
    )
    t = (
        t.replace("- [ ] V-01 validates E-01", "- [x] V-01 validates E-01", 1)
        .replace(
            "  - Observed evidence:\n", "  - Observed evidence: done, verified.\n", 1
        )
        .replace("  - Result: pending", "  - Result: pass", 1)
    )
    return _PlanText(t, plan_id=plan_id, scope_paths=scope_paths, status=status)


def _write_plan(root: Path, text: str, name: str) -> Path:
    if isinstance(text, _PlanText):
        plan_id = text.plan_id
        scope_paths = text.scope_paths
        status = text.status
    else:
        st = AM.read_text(text, record_type="ipd")
        plan_id = st.id6 or "abc123"
        scope_paths = str(
            st.fields.get("scope_paths")
            or "agent_workflows/demo.py, tests/test_demo.py"
        )
        status = st.status or "approved"
    fields: dict[str, object] = {
        "status": status,
        "plan_role": "child",
        "title": "demo",
        "author": "tester",
        "set": "demo",
        "order": 1,
        "scope_paths": scope_paths,
        "item_dependencies": "none",
        "priority": "medium",
        "work_kind": "chore",
        "highest_e_allocated": "01",
    }
    if status == "approved":
        fields["approval"] = "2026-08-24, human: approved"
    events: list[dict[str, object]] | None = None
    if status in ("reviewed", "approved", "executed"):
        events = [
            {
                "op": "review",
                "round": 1,
                "review_kind": "gate",
                "verdict": "APPROVE",
                "readiness": "go-pending-approval",
                "observed_day": "2026-08-24",
                "reviewer": "tester",
                "message": "APPROVE",
            }
        ]
    return RecordBuilder(root).materialize(
        "ipd",
        id6=plan_id,
        destination=f"plans/pending/{name}",
        fields=fields,
        body=_strip_leading_mirror(text),
        events=events,
        overwrite=True,
    )


class BeginHappyPathTests(unittest.TestCase):
    def setUp(self) -> None:
        support.declare_execution_role(self)
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        _init_git(self.root)
        self.plan = _write_plan(
            self.root,
            _ready_plan_text(),
            "20260824-demo-01-abc123-demo.ipd.md",
        )
        _commit_all(self.root, "init")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_happy_path_writes_and_resumes_bound_untracked_receipt(self):
        # 1. Sanity: the fixture is genuinely ready-to-execute.
        res = L.lint_file(self.plan, checkpoint="pre-execution")
        self.assertEqual(
            res.disposition,
            S.DISPOSITION_CONFORMING,
            [d.message for d in res.diagnostics],
        )

        # 2. Happy path writes bound receipt
        result = LC.begin(
            self.root, self.plan, "opencode/test", timestamp="2026-08-24T00:00:00Z"
        )
        self.assertEqual(result.exit_code, LC.EXIT_OK, result.message)
        rcpt_path = LC.receipt_path_for(self.root, "abc123")
        self.assertTrue(rcpt_path.is_file())
        r = result.receipt
        assert r is not None
        self.assertEqual(r["plan_id"], "abc123")
        self.assertEqual(
            r["plan_content_digest"],
            LC.plan_content_digest(self.plan.read_text(encoding="utf-8")),
        )
        self.assertTrue(r["requirement_digest"])
        self.assertEqual(
            r["scope_paths"], ["agent_workflows/demo.py", "tests/test_demo.py"]
        )
        self.assertEqual(r["actor"], "opencode/test")
        self.assertEqual(r["timestamp"], "2026-08-24T00:00:00Z")
        self.assertNotEqual(r["base_head"], "unversioned")
        self.assertEqual(r["pre_execution"]["disposition"], S.DISPOSITION_CONFORMING)

        # 3. Receipt is gitignored and untracked
        rel = ".aw/state/ipd-lifecycle/abc123.receipt.json"
        proc = subprocess.run(
            ["git", "status", "--porcelain", rel],
            cwd=self.root,
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertNotIn(" M ", proc.stdout)
        self.assertNotIn("A  ", proc.stdout)

        # 4. Resume re-reads same receipt deterministically
        r2 = LC.begin(self.root, self.plan, "opencode/test", timestamp="t2").receipt
        assert r2 is not None
        self.assertEqual(r["plan_content_digest"], r2["plan_content_digest"])
        self.assertEqual(r["requirement_digest"], r2["requirement_digest"])
        self.assertEqual(r["base_head"], r2["base_head"])
        self.assertEqual(r["scope_paths"], r2["scope_paths"])
        stored = LC.read_receipt(self.root, "abc123")
        assert stored is not None
        self.assertEqual(stored["requirement_digest"], r2["requirement_digest"])
        cur_state = AM.read("abc123", project_context=AM.legacy_context(self.root))
        self.assertTrue(
            LC.receipt_is_current(
                stored, self.plan.read_text(encoding="utf-8"), state=cur_state
            )
        )

    def test_receipt_invalidation_and_persistence(self):
        """A change to the plan's frozen contract invalidates receipt; non-contract edits & disjoint commits persist."""
        LC.begin(self.root, self.plan, "opencode/test", timestamp="t")
        stored = LC.read_receipt(self.root, "abc123")
        assert stored is not None
        cur_state = AM.read("abc123", project_context=AM.legacy_context(self.root))
        self.assertTrue(
            LC.receipt_is_current(
                stored, self.plan.read_text(encoding="utf-8"), state=cur_state
            )
        )

        # Scope addition invalidates
        rescoped_state = _dc_replace(
            cur_state,
            fields={
                **cur_state.fields,
                "scope_paths": "agent_workflows/demo.py, tests/test_demo.py, agent_workflows/extra.py",
            },
        )
        self.assertFalse(
            LC.receipt_is_current(
                stored, self.plan.read_text(encoding="utf-8"), state=rescoped_state
            )
        )

        # E-item rewrite invalidates
        retasked = self.plan.read_text(encoding="utf-8").replace(
            "- [ ] E-01 ", "- [ ] E-01 REWRITTEN ", 1
        )
        self.assertFalse(LC.receipt_is_current(stored, retasked, state=cur_state))

        # Non-contract edit (trailing prose) preserves validity
        commented = (
            self.plan.read_text(encoding="utf-8") + "\n<!-- a non-contract edit -->\n"
        )
        self.assertTrue(LC.receipt_is_current(stored, commented, state=cur_state))

        # Disjoint commit preserves validity
        (self.root / "unrelated.txt").write_text("hello", encoding="utf-8")
        _commit_all(self.root, "unrelated change on a disjoint path")
        self.assertTrue(
            LC.receipt_is_current(
                stored, self.plan.read_text(encoding="utf-8"), state=cur_state
            )
        )

    def test_receipt_invalidation_on_e_item_continuation_rewrite(self):
        """Rewriting an E-item's continuation line invalidates begin receipt (67vev-yaj13 57mod-vak74 pin a)."""
        text = self.plan.read_text(encoding="utf-8").replace(
            "- [ ] E-01 TODO one observable action.\n",
            "- [ ] E-01 TODO one observable action.\n  with original execution continuation prose.\n",
            1,
        )
        self.plan.write_text(text, encoding="utf-8")
        _commit_all(self.root, "add continuation lines")
        LC.begin(self.root, self.plan, "opencode/test", timestamp="t")
        stored = LC.read_receipt(self.root, "abc123")
        assert stored is not None
        cur_state = AM.read("abc123", project_context=AM.legacy_context(self.root))
        self.assertTrue(
            LC.receipt_is_current(
                stored, self.plan.read_text(encoding="utf-8"), state=cur_state
            )
        )

        # Rewriting E-01 continuation line makes receipt_is_current False
        rewritten = self.plan.read_text(encoding="utf-8").replace(
            "with original execution continuation prose.",
            "with REWRITTEN execution continuation prose.",
            1,
        )
        self.assertFalse(LC.receipt_is_current(stored, rewritten, state=cur_state))

    def test_receipt_invalidation_on_v_item_continuation_rewrite(self):
        """Rewriting a V-item's continuation line invalidates begin receipt (67vev-yaj13 57mod-vak74 pin b)."""
        text = self.plan.read_text(encoding="utf-8").replace(
            "- [ ] V-01 validates E-01\n",
            "- [ ] V-01 validates E-01\n  with original validation continuation prose.\n",
            1,
        )
        self.plan.write_text(text, encoding="utf-8")
        _commit_all(self.root, "add continuation lines")
        LC.begin(self.root, self.plan, "opencode/test", timestamp="t")
        stored = LC.read_receipt(self.root, "abc123")
        assert stored is not None
        cur_state = AM.read("abc123", project_context=AM.legacy_context(self.root))
        self.assertTrue(
            LC.receipt_is_current(
                stored, self.plan.read_text(encoding="utf-8"), state=cur_state
            )
        )

        # Rewriting V-01 continuation line makes receipt_is_current False
        rewritten = self.plan.read_text(encoding="utf-8").replace(
            "with original validation continuation prose.",
            "with REWRITTEN validation continuation prose.",
            1,
        )
        self.assertFalse(LC.receipt_is_current(stored, rewritten, state=cur_state))

    def test_receipt_persistence_on_conforming_self_execution(self):
        """Full conforming self-execution preserves receipt currency (91dud-zak19 invariant, 67vev-yaj13 57mod-vak74 pin c)."""
        text = (
            self.plan.read_text(encoding="utf-8")
            .replace(
                "- [ ] E-01 TODO one observable action.\n",
                "- [ ] E-01 TODO one observable action.\n  with execution continuation prose.\n",
                1,
            )
            .replace(
                "- [ ] V-01 validates E-01\n",
                "- [ ] V-01 validates E-01\n  with validation continuation prose.\n",
                1,
            )
        )
        self.plan.write_text(text, encoding="utf-8")
        _commit_all(self.root, "add continuation lines")
        LC.begin(self.root, self.plan, "opencode/test", timestamp="t")
        stored = LC.read_receipt(self.root, "abc123")
        assert stored is not None
        cur_state = AM.read("abc123", project_context=AM.legacy_context(self.root))
        self.assertTrue(
            LC.receipt_is_current(
                stored, self.plan.read_text(encoding="utf-8"), state=cur_state
            )
        )

        # Conforming self-execution edits: tick checkboxes, set performed/pass, fill evidence, append log note
        executed = (
            self.plan.read_text(encoding="utf-8")
            .replace("- [ ] E-01 ", "- [x] E-01 ", 1)
            .replace(
                "  - Execution state: pending", "  - Execution state: performed", 1
            )
            .replace("- [ ] V-01 validates E-01", "- [x] V-01 validates E-01", 1)
            .replace(
                "  - Observed evidence:\n",
                "  - Observed evidence: done, verified.\n",
                1,
            )
            .replace("  - Result: pending", "  - Result: pass", 1)
        )
        AM.append(
            "abc123",
            [{"op": "note", "message": "finished."}],
            dry_run=False,
            project_context=AM.legacy_context(self.root),
            actor={"tool": "tester"},
        )
        after_note_state = AM.read(
            "abc123", project_context=AM.legacy_context(self.root)
        )
        self.assertTrue(LC.receipt_is_current(stored, executed, state=after_note_state))

    def test_receipt_persistence_on_trailing_prose_edit(self):
        """Trailing prose edit outside any item preserves receipt currency (67vev-yaj13 57mod-vak74 pin d)."""
        text = (
            self.plan.read_text(encoding="utf-8")
            .replace(
                "- [ ] E-01 TODO one observable action.\n",
                "- [ ] E-01 TODO one observable action.\n  with execution continuation prose.\n",
                1,
            )
            .replace(
                "- [ ] V-01 validates E-01\n",
                "- [ ] V-01 validates E-01\n  with validation continuation prose.\n",
                1,
            )
        )
        self.plan.write_text(text, encoding="utf-8")
        _commit_all(self.root, "add continuation lines")
        LC.begin(self.root, self.plan, "opencode/test", timestamp="t")
        stored = LC.read_receipt(self.root, "abc123")
        assert stored is not None
        cur_state = AM.read("abc123", project_context=AM.legacy_context(self.root))
        self.assertTrue(
            LC.receipt_is_current(
                stored, self.plan.read_text(encoding="utf-8"), state=cur_state
            )
        )

        prose_edit = (
            self.plan.read_text(encoding="utf-8")
            + "\n<!-- non-contract trailing prose edit -->\n"
        )
        self.assertTrue(LC.receipt_is_current(stored, prose_edit, state=cur_state))


class BeginFailClosedTests(unittest.TestCase):
    def setUp(self) -> None:
        support.declare_execution_role(self)
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        _init_git(self.root)
        self.plan = _write_plan(
            self.root, _ready_plan_text(), "20260824-demo-01-abc123-demo.ipd.md"
        )
        _commit_all(self.root, "init")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _no_receipt(self):
        self.assertFalse(LC.receipt_path_for(self.root, "abc123").exists())

    def test_dirty_paths_and_scope_refusal(self):
        """Disjoint dirty work does not block begin; in-scope dirty work is refused."""
        # 1. Disjoint dirty path does not block
        (self.root / "dirty.txt").write_text("x", encoding="utf-8")
        (self.root / "some_other_module.py").write_text("y = 1\n", encoding="utf-8")
        result = LC.begin(self.root, self.plan, "opencode/test", timestamp="t")
        self.assertEqual(result.exit_code, LC.EXIT_OK)
        self.assertTrue(LC.receipt_path_for(self.root, "abc123").exists())

        # Clean receipt for subsequent failure tests
        LC.receipt_path_for(self.root, "abc123").unlink()

        # 2. In-scope dirty file refused
        demo = self.root / "agent_workflows" / "demo.py"
        demo.parent.mkdir(parents=True, exist_ok=True)
        demo.write_text("in_scope_change = True\n", encoding="utf-8")
        res2 = LC.begin(self.root, self.plan, "opencode/test", timestamp="t")
        self.assertEqual(res2.exit_code, LC.EXIT_CANNOT_RUN)
        self.assertIn("Scope-Paths", res2.message)
        self.assertIn("agent_workflows/demo.py", res2.message)
        self._no_receipt()
        demo.unlink()

        # 3. In-scope dirty under directory refused
        f = self.root / "tests" / "test_demo.py"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("def test_x():\n    assert True\n", encoding="utf-8")
        res3 = LC.begin(self.root, self.plan, "opencode/test", timestamp="t")
        self.assertEqual(res3.exit_code, LC.EXIT_CANNOT_RUN)
        self.assertIn("tests/test_demo.py", res3.message)
        self._no_receipt()

    def test_invalid_preconditions_fail_closed(self):
        """Missing actor, missing id, or non-conforming lint fails closed and writes nothing."""
        # Missing actor
        res1 = LC.begin(self.root, self.plan, "", timestamp="t")
        self.assertEqual(res1.exit_code, LC.EXIT_CANNOT_RUN)
        self._no_receipt()

        # Non-conforming lint (draft status)
        _set_plan_status_in_log(self.root, "abc123", "approved", "draft")
        _commit_all(self.root, "make plan draft")
        res2 = LC.begin(self.root, self.plan, "opencode/test", timestamp="t")
        self.assertEqual(res2.exit_code, LC.EXIT_FINDINGS)
        self.assertTrue(res2.findings)
        self._no_receipt()

        # Missing id
        meta_log = self.root / ".aw" / "records" / "meta" / "abc123.jsonl"
        if meta_log.exists():
            meta_log.unlink()
        noid = str(
            RecordBuilder().plan(
                plan_id="abc123",
                status="draft",
                scope_paths="agent_workflows/demo.py, tests/test_demo.py",
                raw_fields={"Id": None},
                text_only=True,
            )
        )
        self.plan.write_text(noid, encoding="utf-8")
        _commit_all(self.root, "strip id")
        res3 = LC.begin(self.root, self.plan, "opencode/test", timestamp="t")
        self.assertEqual(res3.exit_code, LC.EXIT_CANNOT_RUN)

    def test_interrupted_write_leaves_no_valid_receipt(self):
        # Simulate a crash during atomic write: os.replace raises AFTER temp file is written.
        with mock.patch.object(LC.os, "replace", side_effect=OSError("boom")):
            with self.assertRaises(OSError):
                LC.begin(self.root, self.plan, "opencode/test", timestamp="t")
        self._no_receipt()
        rdir = LC.receipt_dir(self.root)
        leftovers = list(rdir.glob(".receipt-*.tmp")) if rdir.exists() else []
        self.assertEqual(
            leftovers, [], "atomic write must not leave a temp file behind"
        )


class BeginCliTests(unittest.TestCase):
    def setUp(self) -> None:
        support.declare_execution_role(self)
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        _init_git(self.root)
        self.plan = _write_plan(
            self.root, _ready_plan_text(), "20260824-demo-01-abc123-demo.ipd.md"
        )
        _commit_all(self.root, "init")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _ns(self, **kw) -> argparse.Namespace:
        base = dict(
            plan="abc123",
            actor="opencode/test",
            dir=str(self.root),
            agent=False,
            json=False,
            no_color=True,
        )
        base.update(kw)
        return argparse.Namespace(**base)

    def test_cli_happy_path_and_untracked_receipt(self):
        """CLI happy path exits 0, writes receipt, and mutates no tracked file."""
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = LC.run_begin(self._ns())
        self.assertEqual(rc, LC.EXIT_OK, buf.getvalue())
        self.assertTrue(LC.receipt_path_for(self.root, "abc123").is_file())

        proc = subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=self.root,
            capture_output=True,
            text=True,
            check=True,
        )
        for line in proc.stdout.splitlines():
            self.assertNotIn(".aw/records/plans", line)
            self.assertFalse(line.startswith("M "), line)
            self.assertFalse(line.startswith("A "), line)

    def test_cli_refusal_exit_codes(self):
        """CLI returns exit 2 on unresolved selector and exit 1 on non-conforming lint."""
        # Unresolved selector -> 2
        buf1 = io.StringIO()
        with redirect_stdout(buf1):
            rc1 = LC.run_begin(self._ns(plan="nosuchplan"))
        self.assertEqual(rc1, LC.EXIT_CANNOT_RUN)

        # Non-conforming lint -> 1
        _set_plan_status_in_log(self.root, "abc123", "approved", "draft")
        _commit_all(self.root, "draft")
        buf2 = io.StringIO()
        with redirect_stdout(buf2):
            rc2 = LC.run_begin(self._ns())
        self.assertEqual(rc2, LC.EXIT_FINDINGS)


class FinalizeTests(unittest.TestCase):
    """ipdgates Order 93quh-zoq35: the atomic terminal transaction with scope comparison + evidence."""

    def setUp(self) -> None:
        support.declare_execution_role(self)
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        _init_git(self.root)
        (self.root / "agent_workflows").mkdir()
        (self.root / "tests").mkdir()
        self.plan = _write_plan(
            self.root, _completed_plan_text(), "20260824-demo-01-abc123-demo.ipd.md"
        )
        _commit_all(self.root, "init")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _begin(self):
        return LC.begin(self.root, self.plan, "opencode/test", timestamp="t")

    def _do_inscope_work_and_commit(self):
        (self.root / "agent_workflows" / "demo.py").write_text(
            "print('x')\n", encoding="utf-8"
        )
        (self.root / "tests" / "test_demo.py").write_text(
            "def test():\n    pass\n", encoding="utf-8"
        )
        _commit_all(self.root, "in-scope work")

    def test_finalize_happy_path_preview_and_evidence_surfacing(self):
        """Finalize preview leaves tree untouched; apply=True moves plan with evidence and computes in-scope commits."""
        self._begin()
        self._do_inscope_work_and_commit()

        # Preview without apply does not move plan
        prev = LC.finalize(self.root, self.plan, "opencode/test", "m", apply=False)
        self.assertEqual(prev.exit_code, LC.EXIT_OK)
        self.assertIsNone(prev.commit)
        self.assertTrue(self.plan.is_file())

        # Real apply moves plan with evidence
        result = LC.finalize(
            self.root, self.plan, "opencode/test", "did the work", apply=True
        )
        self.assertEqual(
            result.exit_code, LC.EXIT_OK, f"{result.message} / {result.findings}"
        )
        self.assertIsNotNone(result.commit)
        self.assertFalse(self.plan.exists())
        moved = self.root / ".aw" / "records" / "plans" / "executed" / self.plan.name
        self.assertTrue(moved.is_file())
        self.assertIn("opencode/test", _history_dump(self.root, "abc123"))
        assert_field(moved, "status", "executed")
        self.assertEqual(
            result.evidence["pre_transition"]["disposition"], S.DISPOSITION_CONFORMING
        )
        self.assertEqual(
            result.evidence["post_transition"]["disposition"], S.DISPOSITION_CONFORMING
        )

        # Lifecycle commit is path-scoped (plan files + companion metadata log)
        proc = subprocess.run(
            ["git", "show", "--name-only", "--format=", "HEAD"],
            cwd=self.root,
            capture_output=True,
            text=True,
            check=True,
        )
        touched = [ln for ln in proc.stdout.splitlines() if ln.strip()]
        self.assertIn(".aw/records/meta/abc123.jsonl", touched)
        for f in touched:
            self.assertTrue(
                f.startswith(".aw/records/plans/")
                or f == ".aw/records/meta/abc123.jsonl",
                f"touched non-plan/meta path: {f}",
            )

        # Intervening in-scope commits surfaced
        audit = result.evidence["scope_audit"]
        self.assertIn("agent_workflows/demo.py", audit["intervening_in_scope_commits"])
        self.assertIn("tests/test_demo.py", audit["intervening_in_scope_commits"])
        self.assertEqual(audit["out_of_scope_paths"], [])

    def test_scope_boundary_enforcement(self):
        """Undeclared paths are refused; declared paths finalize successfully."""
        # 1. Undeclared path refused
        plan1 = _write_plan(
            self.root,
            _completed_plan_text(
                plan_id="def456", scope_paths="agent_workflows/demo.py"
            ),
            "20260824-demo-02-def456-narrow.ipd.md",
        )
        _commit_all(self.root, "add narrow plan")
        LC.begin(self.root, plan1, "opencode/test", timestamp="t")
        (self.root / "tests" / "test_empty_state_ux.py").write_text(
            "x\n", encoding="utf-8"
        )
        _commit_all(self.root, "out-of-scope edit")
        res1 = LC.finalize(self.root, plan1, "opencode/test", "m", apply=True)
        self.assertEqual(res1.exit_code, LC.EXIT_FINDINGS)
        self.assertTrue(any("tests/test_empty_state_ux.py" in f for f in res1.findings))
        self.assertTrue(plan1.is_file())

        # 2. Declared path succeeds
        plan2 = _write_plan(
            self.root,
            _completed_plan_text(
                plan_id="def789",
                scope_paths="agent_workflows/demo.py, tests/test_empty_state_ux.py",
            ),
            "20260824-demo-02-def789-wide.ipd.md",
        )
        _commit_all(self.root, "add wide plan")
        LC.begin(self.root, plan2, "opencode/test", timestamp="t")
        (self.root / "agent_workflows" / "demo.py").write_text("y\n", encoding="utf-8")
        (self.root / "tests" / "test_empty_state_ux.py").write_text(
            "z\n", encoding="utf-8"
        )
        _commit_all(self.root, "in-scope work incl. declared extra path")
        res2 = LC.finalize(self.root, plan2, "opencode/test", "m", apply=True)
        self.assertEqual(res2.exit_code, LC.EXIT_OK)

    def test_precondition_refusals(self):
        """Absent receipt, missing actor/message, or incomplete checklist fail closed."""
        # Absent receipt
        res_norcpt = LC.finalize(self.root, self.plan, "opencode/test", "m", apply=True)
        self.assertEqual(res_norcpt.exit_code, LC.EXIT_FINDINGS)
        self.assertTrue(self.plan.is_file())

        # Missing actor / message
        self._begin()
        self._do_inscope_work_and_commit()
        self.assertEqual(
            LC.finalize(self.root, self.plan, "", "m", apply=True).exit_code,
            LC.EXIT_CANNOT_RUN,
        )
        self.assertEqual(
            LC.finalize(self.root, self.plan, "a", "", apply=True).exit_code,
            LC.EXIT_CANNOT_RUN,
        )

        # Incomplete checklist (pre-transition non-conforming)
        plan_inc = _write_plan(
            self.root,
            _ready_plan_text(plan_id="inc123"),
            "20260824-demo-02-inc123-incomplete.ipd.md",
        )
        _commit_all(self.root, "add incomplete plan")
        LC.begin(self.root, plan_inc, "opencode/test", timestamp="t")
        res_inc = LC.finalize(self.root, plan_inc, "opencode/test", "m", apply=True)
        self.assertEqual(res_inc.exit_code, LC.EXIT_FINDINGS)
        self.assertTrue(plan_inc.is_file())

    def test_receipt_staleness_and_self_execution_edits(self):
        """Contract rewrites and scope additions refuse; self-execution checklist/evidence edits succeed."""
        self._begin()

        # Contract rewrite refuses as stale
        self.plan.write_text(
            self.plan.read_text(encoding="utf-8").replace(
                "- [x] E-01 ", "- [x] E-01 REWRITTEN REQUIREMENT ", 1
            ),
            encoding="utf-8",
        )
        _commit_all(self.root, "rewrite requirement")
        res_stale = LC.finalize(self.root, self.plan, "opencode/test", "m", apply=True)
        self.assertEqual(res_stale.exit_code, LC.EXIT_FINDINGS)
        self.assertTrue(
            any(
                "stale" in f.lower() or "digest" in f.lower()
                for f in res_stale.findings
            )
        )

        # Scope addition refuses without a reason
        self.tearDown()
        self.setUp()
        self._begin()
        _set_plan_scope_paths(
            self.root,
            "abc123",
            "agent_workflows/demo.py, tests/test_demo.py, agent_workflows/snuck_in.py",
        )
        _commit_all(self.root, "scope edit")
        res_snuck = LC.finalize(self.root, self.plan, "opencode/test", "m", apply=True)
        self.assertEqual(res_snuck.exit_code, LC.EXIT_FINDINGS)
        self.assertTrue(
            any(
                "snuck_in.py" in f and "--scope-reason" in f for f in res_snuck.findings
            )
        )

        # Conforming self-execution edits succeed without stale refusal
        self.tearDown()
        self.setUp()
        self._begin()
        edited = self.plan.read_text(encoding="utf-8")
        edited = edited.replace("- [ ] E-01 ", "- [x] E-01 ", 1).replace(
            "  - Execution state: pending", "  - Execution state: performed", 1
        )
        edited = (
            edited.replace("- [ ] V-01 validates E-01", "- [x] V-01 validates E-01", 1)
            .replace(
                "  - Observed evidence:\n",
                "  - Observed evidence: pasted real command output here.\n",
                1,
            )
            .replace("  - Result: pending", "  - Result: pass", 1)
        )
        edited += "\n- 2026-08-24 executed (opencode/test): all V items verified.\n"
        self.plan.write_text(edited, encoding="utf-8")
        _commit_all(self.root, "execute the plan")
        code, message, _evidence, findings = LC.finalize_precheck(self.root, self.plan)
        self.assertEqual(code, LC.EXIT_OK, f"{message} findings={findings}")
        self.assertFalse(
            [f for f in findings if "stale" in f.lower() or "digest" in f.lower()]
        )

    def test_finalize_writes_no_plans_index_files(self):
        """Finalize completes without creating or rewriting INDEX.json/INDEX.md (spec 45xew-rij49 AC-26)."""
        plans = self.root / ".aw" / "records" / "plans"
        self._begin()
        self._do_inscope_work_and_commit()
        for name in ("INDEX.json", "INDEX.md"):
            self.assertFalse((plans / name).exists(), f"fixture sanity: {name}")
        result = LC.finalize(self.root, self.plan, "opencode/test", "m", apply=True)
        self.assertEqual(
            result.exit_code, LC.EXIT_OK, f"{result.message} / {result.findings}"
        )
        self.assertTrue((plans / "executed" / self.plan.name).is_file())
        for name in ("INDEX.json", "INDEX.md"):
            self.assertFalse((plans / name).exists(), f"finalize created {name}")
        self.assertIsNone(LC.read_finalize_journal(self.root, "abc123"))


class ReconciliationTests(unittest.TestCase):
    """ipdgates Order 62hom-hab21: the finalize two-way scope reconciliation (surface + attribute)."""

    def setUp(self) -> None:
        support.declare_execution_role(self)
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        _init_git(self.root)
        (self.root / "agent_workflows").mkdir()
        (self.root / "tests").mkdir()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _plan(self, scope_paths: str, plan_id: str = "abc123") -> Path:
        plan = _write_plan(
            self.root,
            _completed_plan_text(plan_id=plan_id, scope_paths=scope_paths),
            f"20260824-demo-01-{plan_id}-demo.ipd.md",
        )
        _commit_all(self.root, f"add plan {plan_id}")
        return plan

    def _begin(self, plan: Path):
        return LC.begin(self.root, plan, "opencode/test", timestamp="t")

    def _write(self, rel: str, content: str = "x\n"):
        (self.root / rel).write_text(content, encoding="utf-8")

    def test_headless_reconciliation_with_reasons_and_clean_delta(self):
        """Headless reconciliation accepts reasons/acks in both directions, and clean delta needs no notes."""
        # 1. Clean delta is frictionless
        plan_clean = self._plan("agent_workflows/demo.py, tests/test_demo.py")
        self._begin(plan_clean)
        self._write("agent_workflows/demo.py")
        self._write("tests/test_demo.py")
        _commit_all(self.root, "clean in-scope work")
        res_clean = LC.finalize(
            self.root, plan_clean, "opencode/test", "clean", apply=True
        )
        self.assertEqual(res_clean.exit_code, LC.EXIT_OK)
        self.assertNotIn("Scope reconciliation", _history_dump(self.root, "abc123"))

        # 2. Both directions at once (out-of-scope + in-scope-unmodified)
        self.tearDown()
        self.setUp()
        plan_both = self._plan("agent_workflows/demo.py, tests/declared.py")
        self._begin(plan_both)
        self._write("agent_workflows/demo.py")
        self._write("tests/extra.py")
        _commit_all(self.root, "both directions work")
        res_both = LC.finalize(
            self.root,
            plan_both,
            "opencode/test",
            "m",
            apply=True,
            scope_reasons={"tests/extra.py": "discovered mid-stream"},
            scope_acks={"tests/declared.py": "not-needed"},
        )
        self.assertEqual(res_both.exit_code, LC.EXIT_OK)
        hist_both = _history_dump(self.root, "abc123")
        self.assertIn("out-of-scope tests/extra.py: discovered mid-stream", hist_both)
        self.assertIn("in-scope-unmodified tests/declared.py: not-needed", hist_both)

    def test_headless_reconciliation_refusals(self):
        """Missing or empty reasons/acks fail closed and refuse finalization."""
        # Missing out-of-scope reason fails closed naming command
        plan1 = self._plan("agent_workflows/demo.py")
        self._begin(plan1)
        self._write("agent_workflows/demo.py")
        self._write("tests/extra.py")
        _commit_all(self.root, "work incl. out-of-scope")
        res1 = LC.finalize(self.root, plan1, "opencode/test", "m", apply=True)
        self.assertEqual(res1.exit_code, LC.EXIT_FINDINGS)
        self.assertIn("--scope-reason", res1.message)
        self.assertTrue(plan1.is_file())

        # Empty reason refuses
        res2 = LC.finalize(
            self.root,
            plan1,
            "opencode/test",
            "m",
            apply=True,
            scope_reasons={"tests/extra.py": "   "},
        )
        self.assertEqual(res2.exit_code, LC.EXIT_FINDINGS)

        # Missing in-scope-unmodified ack fails closed
        self.tearDown()
        self.setUp()
        plan2 = self._plan("agent_workflows/demo.py, tests/declared.py")
        self._begin(plan2)
        self._write("agent_workflows/demo.py")
        _commit_all(self.root, "touch only demo.py")
        res3 = LC.finalize(self.root, plan2, "opencode/test", "m", apply=True)
        self.assertEqual(res3.exit_code, LC.EXIT_FINDINGS)
        self.assertTrue(any("tests/declared.py" in f for f in res3.findings))

    def test_tty_interactive_reconciliation(self):
        """Batched prompt collects both directions; empty prompt response refuses."""
        plan = self._plan("agent_workflows/demo.py, tests/declared.py")
        self._begin(plan)
        self._write("agent_workflows/demo.py")
        self._write("tests/extra.py")
        _commit_all(self.root, "both directions")
        calls = {"n": 0}

        def fake_prompt(out_of_scope, in_scope_unmodified):
            calls["n"] += 1
            self.assertIn("tests/extra.py", out_of_scope)
            self.assertIn("tests/declared.py", in_scope_unmodified)
            return {
                "reasons": {p: "prompted reason" for p in out_of_scope},
                "acks": {p: "prompted-ack" for p in in_scope_unmodified},
            }

        res = LC.finalize(
            self.root,
            plan,
            "opencode/test",
            "m",
            apply=True,
            interactive=True,
            prompt=fake_prompt,
        )
        self.assertEqual(res.exit_code, LC.EXIT_OK)
        self.assertEqual(calls["n"], 1)
        hist_prompted = _history_dump(self.root, "abc123")
        self.assertIn("prompted reason", hist_prompted)
        self.assertIn("prompted-ack", hist_prompted)

        # Empty reason from prompt fails closed
        self.tearDown()
        self.setUp()
        plan2 = self._plan("agent_workflows/demo.py")
        self._begin(plan2)
        self._write("tests/extra.py")
        _commit_all(self.root, "out of scope")
        res2 = LC.finalize(
            self.root,
            plan2,
            "opencode/test",
            "m",
            apply=True,
            interactive=True,
            prompt=lambda oos, isu: {"reasons": {p: "" for p in oos}, "acks": {}},
        )
        self.assertEqual(res2.exit_code, LC.EXIT_FINDINGS)
        self.assertTrue(plan2.is_file())

    def test_cli_scope_flag_parsing(self):
        self.assertEqual(
            LC._parse_scope_reason_flags(
                ["a/b.py=why one", "c/d.py=why two", "bad-no-eq"]
            ),
            {"a/b.py": "why one", "c/d.py": "why two"},
        )
        self.assertEqual(
            LC._parse_scope_ack_flags(["tests/", "docs/=not-needed"]),
            {"tests/": "acknowledged", "docs/": "not-needed"},
        )


class AdditiveScopeWideningTests(unittest.TestCase):
    """rcptwiden `89tiv-pec73` E-04: an ADDITIVE `Scope-Paths` widening finalizes with a recorded reason.

    THE DEFECT THIS CLOSES IS AN INCENTIVE INVERSION, not an inconvenience. An agent that discovered
    mid-execution that it must touch an undeclared file had two options and the system punished the
    honest one: DECLARING the path changed the plan's frozen region, so `receipt_is_current` returned
    False and finalize refused as STALE, while editing the file WITHOUT declaring it finalized (and, if
    the edit was merely uncommitted, was DISREGARDED and demanded no reason at all). Measured three
    times in run `run-20260917T023628Z-4108757` on `83seh-wew76`, `10mey-yew84` and `27map-vos14`: $95.71 and 3h10m of
    a $212.60 run, three lanes stranded, one orchestrator left `dependency-blocked`.

    BOTH VARIANTS ARE ASSERTED THROUGHOUT, and that is the point rather than thoroughness for its own
    sake. The reason requirement CANNOT ride on the existing out-of-scope reconciliation, because that
    is computed against the RECEIPT's OLD fence: for an UNCOMMITTED added path `out_of_scope_paths` is
    EMPTY, so a requirement expressed that way would be silently vacuous in the commonest case. The
    uncommitted variant is therefore where a fake implementation would hide, and every test below that
    can run in both runs in both.
    """

    def setUp(self) -> None:
        support.declare_execution_role(self)
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        _init_git(self.root)
        (self.root / "agent_workflows").mkdir()
        (self.root / "tests").mkdir()
        self.plan = _write_plan(
            self.root, _completed_plan_text(), "20260824-demo-01-abc123-demo.ipd.md"
        )
        (self.root / "agent_workflows" / "demo.py").write_text("x\n", encoding="utf-8")
        (self.root / "tests" / "test_demo.py").write_text("x\n", encoding="utf-8")
        _commit_all(self.root, "init")
        res = LC.begin(self.root, self.plan, "opencode/test", timestamp="t")
        self.assertEqual(res.exit_code, LC.EXIT_OK, res.message)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _do_the_work_and_widen(self, *, commit: bool, added="tests/test_extra.py"):
        """Do in-scope work, ALSO touch an undeclared file, and DECLARE it (the honest act)."""
        (self.root / "agent_workflows" / "demo.py").write_text("y\n", encoding="utf-8")
        (self.root / "tests" / "test_demo.py").write_text("y\n", encoding="utf-8")
        (self.root / added).write_text("z\n", encoding="utf-8")
        _set_plan_scope_paths(
            self.root,
            "abc123",
            f"agent_workflows/demo.py, tests/test_demo.py, {added}",
        )
        st = AM.read("abc123", project_context=AM.legacy_context(self.root))
        self.assertIn(
            added, str(st.fields.get("scope_paths") or ""), "the widening did not apply"
        )
        if commit:
            _commit_all(self.root, "in-scope work plus the newly declared path")
        else:
            # The plan metadata edit itself must be committed for the UNCOMMITTED variant to be about
            # the ADDED FILE being uncommitted rather than about the plan being dirty.
            subprocess.run(
                [
                    "git",
                    "add",
                    "--",
                    str(self.plan.relative_to(self.root)),
                    ".aw/records/meta/abc123.jsonl",
                ],
                cwd=self.root,
                check=True,
            )
            subprocess.run(
                ["git", "commit", "-q", "-m", "declare the newly needed path"],
                cwd=self.root,
                check=True,
            )

    def test_widening_finalizes_when_each_added_path_carries_a_reason(self):
        """THE FIX, in both variants: the honest declaration now completes."""
        for commit in (True, False):
            with self.subTest(committed=commit):
                self.setUp()
                self._do_the_work_and_widen(commit=commit)
                result = LC.finalize(
                    self.root,
                    self.plan,
                    "opencode/test",
                    "did the work",
                    apply=True,
                    scope_reasons={
                        "tests/test_extra.py": "the approved work needed this test file"
                    },
                )
                self.assertEqual(
                    result.exit_code,
                    LC.EXIT_OK,
                    f"{result.message} / {result.findings}",
                )
                moved = (
                    self.root
                    / ".aw"
                    / "records"
                    / "plans"
                    / "executed"
                    / self.plan.name
                )
                self.assertTrue(moved.is_file(), "the plan did not reach executed/")
                hist_text = _history_dump(self.root, "abc123")
                # THE ACCEPTED WIDENING IS ON THE PERMANENT RECORD, labelled as a widening rather
                # than as an out-of-scope edit, and named exactly ONCE.
                self.assertIn("widened-scope tests/test_extra.py", hist_text)
                self.assertIn("the approved work needed this test file", hist_text)
                self.assertEqual(
                    hist_text.count("tests/test_extra.py:"),
                    1,
                    "the path must be recorded once, not once per demand",
                )
                self.assertNotIn("out-of-scope tests/test_extra.py", hist_text)
                # And the evidence records the accept explicitly.
                widening = result.evidence.get("frozen_region_widening", {})
                self.assertTrue(widening.get("accepted"))
                self.assertEqual(widening.get("added_paths"), ["tests/test_extra.py"])
                self.assertEqual(
                    result.evidence["scope_audit"]["widened_paths"],
                    ["tests/test_extra.py"],
                )
                self.tearDown()

    def test_a_widening_WITH_a_changed_requirement_finalizes_after_a_refreeze(self):
        """Maintainer ruling 2026-09-27: justify-or-undo, not a hard stop (measured `33jam-xug87`).

        The agent widened Scope-Paths AND appended to an E-item's text as its instructions said to.
        Finalize still refuses that as STALE (so the change is surfaced, never silent), the runner
        hands it back, and after the driver's `refreeze_receipt` the same plan finalizes. The
        re-freeze keeps `base_head`, so the lane's own work is still attributed to this execution.
        """
        import json as _json

        self._do_the_work_and_widen(commit=True)
        text = self.plan.read_text(encoding="utf-8")
        marker = next(
            line for line in text.splitlines() if line.startswith("- [x] E-01 ")
        )
        self.plan.write_text(
            text.replace(marker, marker + " (`92gec-jaj71`)", 1), encoding="utf-8"
        )
        _commit_all(self.root, "record the id the item told me to record")
        receipt_path = LC.receipt_path_for(self.root, "abc123")
        base_before = _json.loads(receipt_path.read_text(encoding="utf-8"))["base_head"]

        refused = LC.finalize(
            self.root,
            self.plan,
            "opencode/test",
            "did the work",
            apply=True,
            scope_reasons={"tests/test_extra.py": "needed"},
        )
        self.assertNotEqual(refused.exit_code, LC.EXIT_OK)
        self.assertIn(LC.FINDING_CONTRACT_REWRITE, "\n".join(refused.findings))

        ok, detail = LC.refreeze_receipt(
            self.root,
            self.plan,
            actor="opencode/test",
            reason="agent justified it",
            timestamp="t2",
        )
        self.assertTrue(ok, detail)
        receipt = _json.loads(receipt_path.read_text(encoding="utf-8"))
        self.assertEqual(
            receipt["base_head"], base_before, "a re-freeze must keep base_head"
        )
        self.assertEqual(receipt["refrozen"][-1]["reason"], "agent justified it")
        self.assertIn("frozen_region_digest", receipt["refrozen"][-1]["previous"])

        done = LC.finalize(
            self.root,
            self.plan,
            "opencode/test",
            "did the work",
            apply=True,
            scope_reasons={"tests/test_extra.py": "needed"},
        )
        self.assertEqual(
            done.exit_code, LC.EXIT_OK, f"{done.message} / {done.findings}"
        )

    def test_refreeze_refuses_without_a_receipt(self):
        receipt_path = LC.receipt_path_for(self.root, "abc123")
        receipt_path.unlink()
        ok, detail = LC.refreeze_receipt(
            self.root, self.plan, actor="opencode/test", reason="x", timestamp="t"
        )
        self.assertFalse(ok)
        self.assertIn("no readable begin receipt", detail)

    def test_widening_audit_and_deduplication(self):
        """Audits widened paths and verifies one reason satisfies both out-of-scope and widened demands."""
        # Uncommitted added path: in widened_paths, not out_of_scope_paths
        self._do_the_work_and_widen(commit=False)
        rc, _msg, evidence, _f = LC.finalize_precheck(self.root, self.plan)
        self.assertEqual(rc, LC.EXIT_OK)
        audit = evidence["scope_audit"]
        self.assertEqual(audit["out_of_scope_paths"], [])
        self.assertIn("tests/test_extra.py", audit["disregarded_unowned_paths"])
        self.assertEqual(audit["widened_paths"], ["tests/test_extra.py"])

        # Committed added path: present in both, one reason satisfies both
        self.tearDown()
        self.setUp()
        self._do_the_work_and_widen(commit=True)
        rc2, _msg2, evidence2, _f2 = LC.finalize_precheck(self.root, self.plan)
        self.assertEqual(rc2, LC.EXIT_OK)
        audit2 = evidence2["scope_audit"]
        self.assertIn("tests/test_extra.py", audit2["out_of_scope_paths"])
        self.assertIn("tests/test_extra.py", audit2["widened_paths"])

        result = LC.finalize(
            self.root,
            self.plan,
            "opencode/test",
            "did the work",
            apply=True,
            scope_reasons={"tests/test_extra.py": "one reason, both demands"},
        )
        self.assertEqual(result.exit_code, LC.EXIT_OK, result.message)
        self.assertEqual(
            _history_dump(self.root, "abc123").count("tests/test_extra.py:"),
            1,
            "one supplied reason must produce ONE record, not one per demand",
        )

    def test_widening_refusals_and_failure_modes(self):
        """Widening is refused on missing reason, empty reason, requirement rewrite, path removal, or directory addition."""
        # 1. Missing reason refuses (both committed and uncommitted)
        for commit in (True, False):
            with self.subTest(case="missing_reason", committed=commit):
                self.setUp()
                self._do_the_work_and_widen(commit=commit)
                res = LC.finalize(
                    self.root, self.plan, "opencode/test", "m", apply=True
                )
                self.assertEqual(res.exit_code, LC.EXIT_FINDINGS)
                self.assertTrue(self.plan.is_file())
                self.tearDown()

        # 2. Empty reason refuses
        self.setUp()
        self._do_the_work_and_widen(commit=False)
        res_empty = LC.finalize(
            self.root,
            self.plan,
            "opencode/test",
            "m",
            apply=True,
            scope_reasons={"tests/test_extra.py": "   "},
        )
        self.assertEqual(res_empty.exit_code, LC.EXIT_FINDINGS)
        self.assertTrue(self.plan.is_file())
        self.tearDown()

        # 3. Requirement rewrite still refuses as STALE
        self.setUp()
        self._do_the_work_and_widen(commit=True)
        self.plan.write_text(
            self.plan.read_text(encoding="utf-8").replace(
                "- [x] E-01 ", "- [x] E-01 REWRITTEN REQUIREMENT ", 1
            ),
            encoding="utf-8",
        )
        _commit_all(self.root, "also rewrite a frozen requirement")
        res_rewrite = LC.finalize(
            self.root,
            self.plan,
            "opencode/test",
            "m",
            apply=True,
            scope_reasons={"tests/test_extra.py": "needed it"},
        )
        self.assertEqual(res_rewrite.exit_code, LC.EXIT_FINDINGS)
        self.assertIn("STALE", res_rewrite.message)
        self.tearDown()

        # 4. Scope removal refuses and names removed path
        self.setUp()
        (self.root / "agent_workflows" / "demo.py").write_text("y\n", encoding="utf-8")
        _set_plan_scope_paths(self.root, "abc123", "agent_workflows/demo.py")
        _commit_all(self.root, "narrow the fence after begin")
        res_rem = LC.finalize(self.root, self.plan, "opencode/test", "m", apply=True)
        self.assertEqual(res_rem.exit_code, LC.EXIT_FINDINGS)
        self.assertIn("STALE", res_rem.message)
        self.assertTrue(
            any("REMOVED" in f and "tests/test_demo.py" in f for f in res_rem.findings)
        )
        self.tearDown()

        # 5. Directory addition refuses and names offending entry
        self.setUp()
        self._do_the_work_and_widen(commit=True, added="tests/test_extra.py")
        _set_plan_scope_paths(
            self.root, "abc123", "agent_workflows/demo.py, tests/test_demo.py, tests/"
        )
        _commit_all(self.root, "widen to a whole directory")
        res_dir = LC.finalize(
            self.root,
            self.plan,
            "opencode/test",
            "m",
            apply=True,
            scope_reasons={"tests/": "I would like the whole tree please"},
        )
        self.assertEqual(res_dir.exit_code, LC.EXIT_FINDINGS)
        self.assertIn("STALE", res_dir.message)
        self.assertTrue(
            any("tests/" in f and "DIRECTORY or GLOB" in f for f in res_dir.findings)
        )
        self.assertTrue(self.plan.is_file())


class RollbackFailureSemanticsTests(unittest.TestCase):
    """ipdgates Order 72vir-voh28: crash-safe two-phase failure semantics for aw ipd finalize."""

    def setUp(self) -> None:
        support.declare_execution_role(self)
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        _init_git(self.root)
        (self.root / "agent_workflows").mkdir()
        (self.root / "tests").mkdir()
        self.plan = _write_plan(
            self.root,
            _completed_plan_text(
                scope_paths="agent_workflows/demo.py, tests/test_demo.py"
            ),
            "20260824-demo-01-abc123-demo.ipd.md",
        )
        _commit_all(self.root, "init")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _begin_and_work(self):
        LC.begin(self.root, self.plan, "opencode/test", timestamp="t")
        (self.root / "agent_workflows" / "demo.py").write_text("x\n", encoding="utf-8")
        (self.root / "tests" / "test_demo.py").write_text("x\n", encoding="utf-8")
        _commit_all(self.root, "in-scope work")

    def _executed_path(self) -> Path:
        return self.root / ".aw" / "records" / "plans" / "executed" / self.plan.name

    def _head(self) -> str:
        return subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=self.root,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()

    # --- E-01: journal + lock ---
    def test_clean_finalize_and_journal_lifecycle(self):
        """Clean transaction completes, clears journal, consumes receipt, and leaves no lock; pre-mutation fault rolls back."""
        # Clean finalize
        self._begin_and_work()
        result = LC.finalize(self.root, self.plan, "opencode/test", "clean", apply=True)
        self.assertEqual(
            result.exit_code, LC.EXIT_OK, f"{result.message} / {result.findings}"
        )
        self.assertTrue(self._executed_path().is_file())
        self.assertIsNone(LC.read_finalize_journal(self.root, "abc123"))
        self.assertFalse(LC.receipt_path_for(self.root, "abc123").exists())
        self.assertFalse(LC.finalize_lock_path(self.root).exists())

        # Reset for fault before mutation
        self.tearDown()
        self.setUp()
        self._begin_and_work()
        head_before = self._head()
        orig_bytes = self.plan.read_text(encoding="utf-8")
        res_fault = LC.finalize(
            self.root,
            self.plan,
            "opencode/test",
            "m",
            apply=True,
            fault_injection="before_mutation",
        )
        self.assertEqual(res_fault.exit_code, LC.EXIT_CANNOT_RUN)
        self.assertTrue(self.plan.is_file())
        self.assertEqual(self.plan.read_text(encoding="utf-8"), orig_bytes)
        self.assertFalse(self._executed_path().exists())
        self.assertEqual(self._head(), head_before)
        self.assertIsNone(LC.read_finalize_journal(self.root, "abc123"))

    def test_lock_contention_and_stale_reclamation(self):
        """Second finalizer is locked out when lock is held; dead PID lock is reclaimed."""
        self._begin_and_work()
        LC.acquire_finalize_lock(self.root, "abc123")
        lock = LC.finalize_lock_path(self.root)
        import json as _json
        import os as _os

        import subprocess as _subprocess
        import sys as _sys

        # A genuinely LIVE pid that is not ours. Not PID 1: that is `init` on POSIX but names no
        # process at all on Windows (whose PIDs are multiples of 4), so it would test nothing there.
        other = _subprocess.Popen(
            [_sys.executable, "-c", "import time; time.sleep(60)"]
        )
        self.addCleanup(other.wait)
        self.addCleanup(other.kill)
        data = _json.loads(lock.read_text(encoding="utf-8"))
        data["pid"] = other.pid
        lock.write_text(_json.dumps(data), encoding="utf-8")
        with self.assertRaises(LC.TransactionLockError):
            LC.acquire_finalize_lock(self.root, "abc123", timeout=0.3)
        self.assertIsNone(
            other.poll(), "the liveness probe must OBSERVE the holder, never kill it"
        )

        # Reclaim stale lock (dead PID 2**31 - 1)
        lock.write_text(
            _json.dumps({"plan_id": "abc123", "pid": 2**31 - 1}), encoding="utf-8"
        )
        LC.acquire_finalize_lock(self.root, "abc123")
        self.assertEqual(
            _json.loads(lock.read_text(encoding="utf-8"))["pid"], _os.getpid()
        )
        LC.release_finalize_lock(self.root)

    def test_finalize_lock_WAITS_for_a_short_lived_live_holder(self):
        """A peer's sub-second hold must not refuse finalize (run-20260927T001634Z-258437)."""
        import json as _json
        import os as _os
        import subprocess as _subprocess
        import sys as _sys
        import time as _time

        lock = LC.finalize_lock_path(self.root)
        lock.parent.mkdir(parents=True, exist_ok=True)
        holder = _subprocess.Popen(
            [_sys.executable, "-c", "import time; time.sleep(60)"]
        )
        self.addCleanup(holder.wait)
        self.addCleanup(holder.kill)
        lock.write_text(
            _json.dumps({"owner": "git_commit_helper.offer_commit", "pid": holder.pid}),
            encoding="utf-8",
        )

        sleep_calls = []
        release_index = None

        def _handshake_sleep(sec):
            nonlocal release_index
            sleep_calls.append(sec)
            if len(sleep_calls) >= 2 and lock.exists():
                lock.unlink()  # the peer's `commit_lock.release`
                release_index = len(sleep_calls)
            _time.sleep(sec)

        LC.acquire_finalize_lock(
            self.root, "abc123", timeout=10, sleep=_handshake_sleep
        )
        self.assertGreaterEqual(
            len(sleep_calls), 2, "it must have WAITED for the live holder"
        )
        self.assertIsNotNone(
            release_index, "the lock must have been released during wait"
        )
        self.assertLessEqual(
            len(sleep_calls),
            release_index + 1,
            "it must take the lock as soon as the holder releases it",
        )
        self.assertEqual(
            _json.loads(lock.read_text(encoding="utf-8"))["pid"], _os.getpid()
        )
        self.assertIsNone(holder.poll(), "waiting must never kill the holder")
        LC.release_finalize_lock(self.root)

    def test_holder_releases_mid_wait_injected_clock(self):
        """A holder that releases mid-wait (injected clock) succeeds."""
        import json as _json
        import os as _os
        import subprocess as _subprocess
        import sys as _sys

        lock = LC.finalize_lock_path(self.root)
        lock.parent.mkdir(parents=True, exist_ok=True)
        holder = _subprocess.Popen(
            [_sys.executable, "-c", "import time; time.sleep(60)"]
        )
        self.addCleanup(holder.wait)
        self.addCleanup(holder.kill)

        lock.write_text(
            _json.dumps({"owner": "git_commit_helper.offer_commit", "pid": holder.pid}),
            encoding="utf-8",
        )

        sim_now = [0.0]
        sleep_calls = []

        def fake_now():
            return sim_now[0]

        def fake_sleep(sec):
            sleep_calls.append(sec)
            sim_now[0] += sec
            if len(sleep_calls) >= 2 and lock.exists():
                lock.unlink()

        LC.acquire_finalize_lock(
            self.root, "abc123", timeout=30.0, sleep=fake_sleep, now=fake_now
        )
        self.assertGreaterEqual(len(sleep_calls), 2)
        self.assertEqual(
            _json.loads(lock.read_text(encoding="utf-8"))["pid"], _os.getpid()
        )
        LC.release_finalize_lock(self.root)

    def test_holder_outlives_budget_injected_clock(self):
        """A holder that outlives budget raises TransactionLockError naming owner and prefix."""
        import json as _json
        import subprocess as _subprocess
        import sys as _sys

        lock = LC.finalize_lock_path(self.root)
        lock.parent.mkdir(parents=True, exist_ok=True)
        holder = _subprocess.Popen(
            [_sys.executable, "-c", "import time; time.sleep(60)"]
        )
        self.addCleanup(holder.wait)
        self.addCleanup(holder.kill)

        lock.write_text(
            _json.dumps({"owner": "git_commit_helper.offer_commit", "pid": holder.pid}),
            encoding="utf-8",
        )

        sim_now = [0.0]

        def fake_now():
            return sim_now[0]

        def fake_sleep(sec):
            sim_now[0] += sec

        with self.assertRaises(LC.TransactionLockError) as cm:
            LC.acquire_finalize_lock(
                self.root, "abc123", timeout=5.0, sleep=fake_sleep, now=fake_now
            )
        err = str(cm.exception)
        self.assertIn(LC.FINALIZE_LOCK_BUSY_SUMMARY, err)
        self.assertIn("owner git_commit_helper.offer_commit", err)
        self.assertIn(str(holder.pid), err)

    def test_stale_lock_reclaims_immediately_without_waiting(self):
        """Stale lock (dead PID) is reclaimed immediately with 0 sleeps."""
        import json as _json
        import os as _os

        lock = LC.finalize_lock_path(self.root)
        lock.parent.mkdir(parents=True, exist_ok=True)
        lock.write_text(
            _json.dumps({"plan_id": "abc123", "pid": 2**31 - 1}), encoding="utf-8"
        )
        sleeps = []

        def fail_sleep(sec):
            sleeps.append(sec)

        LC.acquire_finalize_lock(self.root, "abc123", timeout=120.0, sleep=fail_sleep)
        self.assertEqual(
            0, len(sleeps), "stale lock must be reclaimed immediately without polling"
        )
        self.assertEqual(
            _json.loads(lock.read_text(encoding="utf-8"))["pid"], _os.getpid()
        )
        LC.release_finalize_lock(self.root)

    def test_two_process_lock_wait_succeeds(self):
        """Two real processes: child holds lock until parent sentinel, parent waits and succeeds."""
        import json as _json
        import os as _os
        import subprocess as _subprocess
        import sys as _sys
        import time as _time

        lock = LC.finalize_lock_path(self.root)
        lock.parent.mkdir(parents=True, exist_ok=True)
        sentinel = self.root / "release.sentinel"

        child_code = (
            "import os, sys, time, json\n"
            f"p = {repr(str(lock))}\n"
            f"sentinel = {repr(str(sentinel))}\n"
            "tmp = p + '.child.tmp'\n"
            "with open(tmp, 'w', encoding='utf-8') as f: json.dump({'owner': 'child_worker', 'pid': os.getpid()}, f)\n"
            "os.replace(tmp, p)\n"
            "deadline = time.monotonic() + 30.0\n"
            "while not os.path.exists(sentinel) and time.monotonic() < deadline:\n"
            "    time.sleep(0.01)\n"
            "try: os.unlink(p)\n"
            "except OSError: pass\n"
        )
        child = _subprocess.Popen([_sys.executable, "-c", child_code])
        self.addCleanup(child.wait)
        self.addCleanup(child.kill)

        deadline = _time.monotonic() + 10.0
        while not lock.exists() and _time.monotonic() < deadline:
            _time.sleep(0.02)
        self.assertTrue(lock.exists(), "child should have written the lock")

        sleep_calls = []
        liveness_before_sentinel = []

        def _handshake_sleep(sec):
            if not sentinel.exists():
                liveness_before_sentinel.append(child.poll() is None)
            sleep_calls.append(sec)
            if len(sleep_calls) >= 2 and not sentinel.exists():
                sentinel.touch()
            _time.sleep(sec)

        LC.acquire_finalize_lock(
            self.root, "abc123", timeout=5.0, sleep=_handshake_sleep
        )
        child_rc = child.wait(timeout=5)
        self.assertEqual(child_rc, 0, "child process must exit 0 via handshake")

        self.assertGreaterEqual(
            len(sleep_calls), 2, "acquire must have polled at least twice"
        )
        self.assertTrue(
            all(liveness_before_sentinel),
            "holder must be alive at every poll before release sentinel",
        )
        self.assertGreaterEqual(
            len(liveness_before_sentinel),
            2,
            "must have sampled liveness at least twice before release",
        )
        self.assertEqual(
            _json.loads(lock.read_text(encoding="utf-8"))["pid"], _os.getpid()
        )
        LC.release_finalize_lock(self.root)

    def test_windows_replace_sharing_violation_retries_as_contention(self):
        """Transient Windows os.replace PermissionError (WinError 5) retries cleanly on both locks."""
        import errno as _errno
        import json as _json
        import os as _os
        from unittest import mock as _mock

        from agent_workflows import commit_lock as _commit_lock

        lock = LC.finalize_lock_path(self.root)
        real_replace = _os.replace
        calls = {"n": 0}

        def _flaky_replace(src, dst):
            calls["n"] += 1
            if calls["n"] == 1:
                raise PermissionError(
                    _errno.EACCES, "Access is denied", str(src), None, str(dst)
                )
            return real_replace(src, dst)

        sleeps = []
        with _mock.patch.object(LC.sys, "platform", "win32"), _mock.patch.object(
            LC.os, "replace", side_effect=_flaky_replace
        ):
            LC.acquire_finalize_lock(
                self.root, "abc123", timeout=5.0, sleep=lambda s: sleeps.append(s)
            )
        self.assertEqual(calls["n"], 2)
        self.assertEqual(len(sleeps), 1)
        self.assertEqual(
            _json.loads(lock.read_text(encoding="utf-8"))["pid"], _os.getpid()
        )
        LC.release_finalize_lock(self.root)

        # commit_lock.try_acquire treats Windows os.replace sharing violation as busy (False).
        def _deny_replace(src, dst):
            raise PermissionError(
                _errno.EACCES, "Access is denied", str(src), None, str(dst)
            )

        with _mock.patch.object(
            _commit_lock.sys, "platform", "win32"
        ), _mock.patch.object(_commit_lock.os, "replace", side_effect=_deny_replace):
            self.assertFalse(_commit_lock.try_acquire(self.root, owner="test"))

        # Directory-level PermissionError (filename2=None) still propagates immediately.
        def _deny_dir(*args, **kwargs):
            raise PermissionError(
                _errno.EACCES, "Directory read-only", str(lock.parent)
            )

        with _mock.patch.object(LC.sys, "platform", "win32"), _mock.patch.object(
            LC.tempfile, "mkstemp", side_effect=_deny_dir
        ):
            with self.assertRaises(PermissionError):
                LC.acquire_finalize_lock(
                    self.root, "abc123", timeout=5.0, sleep=lambda s: None
                )

    def test_precommit_fault_rollback_and_recovery(self):
        """Pre-commit faults roll back plan and index, preserve disjoint work, and recover on restart."""
        self._begin_and_work()
        head_before = self._head()

        # Disjoint dirty + staged work that rollback must not touch
        (self.root / "unrelated_dirty.txt").write_text("dirty\n", encoding="utf-8")
        (self.root / "unrelated_staged.txt").write_text("staged\n", encoding="utf-8")
        subprocess.run(
            ["git", "add", "unrelated_staged.txt"], cwd=self.root, check=True
        )

        res = LC.finalize(
            self.root,
            self.plan,
            "opencode/test",
            "m",
            apply=True,
            fault_injection="after_move",
        )
        self.assertEqual(res.exit_code, LC.EXIT_CANNOT_RUN)
        self.assertTrue(self.plan.is_file())
        self.assertFalse(self._executed_path().exists())
        self.assertEqual(self._head(), head_before)
        self.assertEqual(
            (self.root / "unrelated_dirty.txt").read_text(encoding="utf-8"), "dirty\n"
        )
        self.assertEqual(
            (self.root / "unrelated_staged.txt").read_text(encoding="utf-8"), "staged\n"
        )

        # Re-finalize recovers cleanly
        res_rec = LC.finalize(
            self.root, self.plan, "opencode/test", "recovered", apply=True
        )
        self.assertEqual(res_rec.exit_code, LC.EXIT_OK)
        self.assertTrue(self._executed_path().is_file())

    def test_postcommit_committed_incomplete_and_resume(self):
        """Fault after commit lands in committed-incomplete; resume finishes without second commit."""
        self._begin_and_work()
        real_lint = L.lint_file

        def failing_post(path, *, checkpoint="author", legacy=False):
            r = real_lint(path, checkpoint=checkpoint, legacy=legacy)
            if checkpoint == "post-transition":
                from agent_workflows.ipd_lint import Diagnostic, LintResult

                return LintResult(
                    S.DISPOSITION_ERROR, [Diagnostic(0, 0, "IPD-TEST", "sim")], []
                )
            return r

        with mock.patch.object(L, "lint_file", failing_post):
            r1 = LC.finalize(self.root, self.plan, "opencode/test", "m", apply=True)
        self.assertEqual(r1.exit_code, LC.EXIT_FINDINGS)
        self.assertIsNotNone(r1.commit)
        j = LC.read_finalize_journal(self.root, "abc123")
        assert j is not None
        self.assertEqual(j["phase"], LC.PHASE_COMMITTED_INCOMPLETE)
        self.assertTrue(LC.receipt_path_for(self.root, "abc123").exists())
        head_after_commit = self._head()

        # Persistent failure stays incomplete
        with mock.patch.object(L, "lint_file", failing_post):
            r_stay = LC.finalize(
                self.root, self._executed_path(), "opencode/test", "m", apply=True
            )
        self.assertEqual(r_stay.exit_code, LC.EXIT_FINDINGS)

        # Successful resume reruns only post-transition, creates no second commit, consumes receipt
        r2 = LC.finalize(
            self.root, self._executed_path(), "opencode/test", "m", apply=True
        )
        self.assertEqual(r2.exit_code, LC.EXIT_OK)
        self.assertEqual(self._head(), head_after_commit)
        self.assertIsNone(LC.read_finalize_journal(self.root, "abc123"))
        self.assertFalse(LC.receipt_path_for(self.root, "abc123").exists())

    def _wedge_committed_incomplete(self) -> str:
        self._begin_and_work()
        real_lint = L.lint_file

        def failing_post(path, *, checkpoint="author", legacy=False):
            r = real_lint(path, checkpoint=checkpoint, legacy=legacy)
            if checkpoint == "post-transition":
                from agent_workflows.ipd_lint import Diagnostic, LintResult

                return LintResult(
                    S.DISPOSITION_ERROR, [Diagnostic(0, 0, "IPD-TEST", "sim")], []
                )
            return r

        with mock.patch.object(L, "lint_file", failing_post):
            r1 = LC.finalize(self.root, self.plan, "opencode/test", "m", apply=True)
        self.assertEqual(r1.exit_code, LC.EXIT_FINDINGS)
        self.assertIsNotNone(r1.commit)
        j = LC.read_finalize_journal(self.root, "abc123")
        self.assertIsNotNone(j)
        self.assertEqual(j["phase"], LC.PHASE_COMMITTED_INCOMPLETE)
        self.assertTrue(LC.receipt_path_for(self.root, "abc123").exists())
        return self._head()

    def test_finalize_preview_on_committed_incomplete_preserves_journal_and_receipt(
        self,
    ):
        """E-01: finalize(apply=False) on committed-incomplete preserves journal, receipt, and HEAD."""
        head_after_wedge = self._wedge_committed_incomplete()

        # Preconditions
        j_pre = LC.read_finalize_journal(self.root, "abc123")
        self.assertIsNotNone(j_pre)
        self.assertEqual(j_pre["phase"], LC.PHASE_COMMITTED_INCOMPLETE)
        self.assertTrue(LC.receipt_path_for(self.root, "abc123").exists())

        # Finalize preview (apply=False) on executed path
        res = LC.finalize(
            self.root, self._executed_path(), "opencode/test", "preview", apply=False
        )
        self.assertEqual(res.exit_code, LC.EXIT_OK)

        # Journal is still committed-incomplete, receipt still exists, HEAD unmoved
        j_post = LC.read_finalize_journal(self.root, "abc123")
        self.assertIsNotNone(j_post, "journal was cleared by preview")
        self.assertEqual(j_post["phase"], LC.PHASE_COMMITTED_INCOMPLETE)
        self.assertTrue(
            LC.receipt_path_for(self.root, "abc123").exists(),
            "receipt was consumed by preview",
        )
        self.assertEqual(self._head(), head_after_wedge)

    def test_cli_finalize_preview_on_committed_incomplete_preserves_journal_and_receipt(
        self,
    ):
        """E-02: real CLI finalize with no --apply on committed-incomplete preserves journal and receipt."""
        self._wedge_committed_incomplete()

        argv = [
            "ipd",
            "finalize",
            "abc123",
            "--dir",
            str(self.root),
            "--actor",
            "opencode/test",
            "--message",
            "preview message",
        ]
        from contextlib import redirect_stderr, redirect_stdout

        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            try:
                rc = cli.main(argv)
            except SystemExit as e:
                rc = int(e.code or 0)
        output = out.getvalue() + err.getvalue()

        self.assertEqual(rc, 0, f"CLI exited with {rc}: {output}")
        j = LC.read_finalize_journal(self.root, "abc123")
        self.assertIsNotNone(
            j, f"journal was cleared by real CLI preview (output: {output.strip()})"
        )
        self.assertEqual(j["phase"], LC.PHASE_COMMITTED_INCOMPLETE)
        self.assertTrue(
            LC.receipt_path_for(self.root, "abc123").exists(),
            f"receipt was consumed by real CLI preview (output: {output.strip()})",
        )

    def test_cli_set_executed_dry_run_on_committed_incomplete_preserves_journal_and_receipt(
        self,
    ):
        """E-03: aw set executed --dry-run and aw ipd set executed --dry-run preserve journal and receipt."""
        for cmd_prefix in [["set", "executed"], ["ipd", "set", "executed"]]:
            self.tearDown()
            self.setUp()
            self._wedge_committed_incomplete()

            argv = cmd_prefix + [
                "abc123",
                "--dir",
                str(self.root),
                "--actor",
                "opencode/test",
                "--message",
                "dry run message",
                "--dry-run",
            ]
            from contextlib import redirect_stderr, redirect_stdout

            out, err = io.StringIO(), io.StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                try:
                    rc = cli.main(argv)
                except SystemExit as e:
                    rc = int(e.code or 0)
            output = out.getvalue() + err.getvalue()

            self.assertEqual(rc, 0, f"{cmd_prefix} exited with {rc}: {output}")
            j = LC.read_finalize_journal(self.root, "abc123")
            self.assertIsNotNone(
                j,
                f"journal was cleared by {' '.join(cmd_prefix)} --dry-run (output: {output.strip()})",
            )
            self.assertEqual(j["phase"], LC.PHASE_COMMITTED_INCOMPLETE)
            self.assertTrue(
                LC.receipt_path_for(self.root, "abc123").exists(),
                f"receipt was consumed by {' '.join(cmd_prefix)} --dry-run (output: {output.strip()})",
            )

    def _run_cli_capture(self, argv: list[str]) -> tuple[int, str]:
        from contextlib import redirect_stderr, redirect_stdout

        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            try:
                rc = cli.main(argv)
            except SystemExit as e:
                rc = int(e.code or 0)
        return rc, out.getvalue() + err.getvalue()

    def test_cli_finalize_preview_finding_id_visibility_in_all_modes(self):
        """E-05: finding id is visible in human and --json, findings count in --agent, clean in ordinary preview."""
        self._wedge_committed_incomplete()

        # 1. Human mode
        argv_human = [
            "ipd",
            "finalize",
            "abc123",
            "--dir",
            str(self.root),
            "--actor",
            "opencode/test",
            "--message",
            "m",
        ]
        rc, out_human = self._run_cli_capture(argv_human)
        self.assertEqual(rc, 0, f"human preview exited with {rc}: {out_human}")
        self.assertIn("IPD-FINALIZE", out_human)
        self.assertIn(LC.FINDING_FINALIZE_JOURNAL_COMMITTED_INCOMPLETE, out_human)

        # 2. JSON mode
        argv_json = argv_human + ["--json"]
        rc, out_json = self._run_cli_capture(argv_json)
        self.assertEqual(rc, 0, f"json preview exited with {rc}: {out_json}")
        data_json = json.loads(out_json)
        details = [d.get("detail") for d in data_json.get("diagnostics", [])]
        self.assertIn(LC.FINDING_FINALIZE_JOURNAL_COMMITTED_INCOMPLETE, details)
        severities = [d.get("severity") for d in data_json.get("diagnostics", [])]
        self.assertIn("warning", severities)

        # 3. Agent mode
        argv_agent = argv_human + ["--agent"]
        rc, out_agent = self._run_cli_capture(argv_agent)
        self.assertEqual(rc, 0, f"agent preview exited with {rc}: {out_agent}")
        data_agent = json.loads(out_agent)
        self.assertEqual(data_agent.get("outcome"), "clean")
        self.assertEqual(data_agent.get("exit"), 0)
        self.assertEqual(data_agent.get("findings"), 1)
        rules = [d.get("rule") for d in data_agent.get("diagnostics", [])]
        self.assertIn("IPD-FINALIZE", rules)

        # 4. Clean ordinary preview with no journal in agent mode
        self.tearDown()
        self.setUp()
        self._begin_and_work()
        argv_clean_agent = [
            "ipd",
            "finalize",
            "abc123",
            "--dir",
            str(self.root),
            "--actor",
            "opencode/test",
            "--message",
            "m",
            "--agent",
        ]
        rc, out_clean_agent = self._run_cli_capture(argv_clean_agent)
        self.assertEqual(rc, 0, f"clean preview exited with {rc}: {out_clean_agent}")
        data_clean_agent = json.loads(out_clean_agent)
        self.assertEqual(data_clean_agent.get("outcome"), "clean")
        self.assertEqual(data_clean_agent.get("exit"), 0)
        self.assertEqual(data_clean_agent.get("findings"), 0)
        self.assertNotIn("diagnostics", data_clean_agent)

    def test_controls_apply_true_resumes_and_recovery_reachable_after_preview(self):
        """E-06 controls 1 & 2: apply=True still resumes; preview-then-apply succeeds on same fixture."""
        # Control 1: apply=True on committed-incomplete STILL resumes
        head_after_wedge = self._wedge_committed_incomplete()
        res_apply = LC.finalize(
            self.root, self._executed_path(), "opencode/test", "resume", apply=True
        )
        self.assertEqual(res_apply.exit_code, LC.EXIT_OK)
        self.assertEqual(self._head(), head_after_wedge)
        self.assertIsNone(LC.read_finalize_journal(self.root, "abc123"))
        self.assertFalse(LC.receipt_path_for(self.root, "abc123").exists())

        # Control 2: preview (apply=False) then apply=True on the SAME fixture succeeds
        self.tearDown()
        self.setUp()
        head_after_wedge2 = self._wedge_committed_incomplete()
        # Preview first
        res_prev = LC.finalize(
            self.root, self._executed_path(), "opencode/test", "preview", apply=False
        )
        self.assertEqual(res_prev.exit_code, LC.EXIT_OK)
        self.assertIsNotNone(LC.read_finalize_journal(self.root, "abc123"))
        self.assertTrue(LC.receipt_path_for(self.root, "abc123").exists())
        # Now apply
        res_apply2 = LC.finalize(
            self.root, self._executed_path(), "opencode/test", "resume", apply=True
        )
        self.assertEqual(res_apply2.exit_code, LC.EXIT_OK)
        self.assertEqual(self._head(), head_after_wedge2)
        self.assertIsNone(LC.read_finalize_journal(self.root, "abc123"))
        self.assertFalse(LC.receipt_path_for(self.root, "abc123").exists())

    def test_controls_unknown_outcome_and_ordinary_preview_unchanged(self):
        """E-06 controls 3 & 4: unknown-outcome returns EXIT_CANNOT_RUN for both flags; ordinary preview unchanged."""
        # Control 3: PHASE_UNKNOWN_OUTCOME returns EXIT_CANNOT_RUN for BOTH apply=False and apply=True
        self._begin_and_work()
        with mock.patch.object(
            LC,
            "_rollback_precommit",
            return_value=(False, "simulated rollback failure"),
        ):
            res_fault = LC.finalize(
                self.root,
                self.plan,
                "opencode/test",
                "m",
                apply=True,
                fault_injection="after_move",
            )
        self.assertEqual(res_fault.exit_code, LC.EXIT_CANNOT_RUN)
        j = LC.read_finalize_journal(self.root, "abc123")
        self.assertIsNotNone(j)
        self.assertEqual(j["phase"], LC.PHASE_UNKNOWN_OUTCOME)

        # Re-invocation with apply=False fails closed
        res_prev = LC.finalize(
            self.root, self.plan, "opencode/test", "preview", apply=False
        )
        self.assertEqual(res_prev.exit_code, LC.EXIT_CANNOT_RUN)
        self.assertIn("unknown-outcome", res_prev.message)

        # Re-invocation with apply=True fails closed
        res_apply = LC.finalize(
            self.root, self.plan, "opencode/test", "apply", apply=True
        )
        self.assertEqual(res_apply.exit_code, LC.EXIT_CANNOT_RUN)
        self.assertIn("unknown-outcome", res_apply.message)

        # Control 4: Ordinary preview with NO journal returns exactly what it returns today, finding id ABSENT
        self.tearDown()
        self.setUp()
        self._begin_and_work()
        self.assertIsNone(LC.read_finalize_journal(self.root, "abc123"))
        res_ord = LC.finalize(
            self.root, self.plan, "opencode/test", "preview", apply=False
        )
        self.assertEqual(res_ord.exit_code, LC.EXIT_OK)
        self.assertNotIn(
            LC.FINDING_FINALIZE_JOURNAL_COMMITTED_INCOMPLETE, res_ord.findings
        )
        self.assertEqual(res_ord.findings, ())

    def test_unrecoverable_failures_and_unknown_outcome(self):
        """Rollback failure retains journal in unknown outcome; corrupt/unknown-outcome journal fails closed."""
        self._begin_and_work()
        with mock.patch.object(
            LC,
            "_rollback_precommit",
            return_value=(False, "simulated rollback failure"),
        ):
            res = LC.finalize(
                self.root,
                self.plan,
                "opencode/test",
                "m",
                apply=True,
                fault_injection="after_move",
            )
        self.assertEqual(res.exit_code, LC.EXIT_CANNOT_RUN)
        self.assertIn("NOT reported", res.message)
        j = LC.read_finalize_journal(self.root, "abc123")
        assert j is not None
        self.assertEqual(j["phase"], LC.PHASE_UNKNOWN_OUTCOME)

        # Reinvocation with unknown outcome fails closed
        res_reinv = LC.finalize(self.root, self.plan, "opencode/test", "m", apply=True)
        self.assertEqual(res_reinv.exit_code, LC.EXIT_CANNOT_RUN)
        self.assertIn("unknown-outcome", res_reinv.message)

    def test_finalize_precheck_agrees_with_finalize_on_unknown_outcome_journal(self):
        """Precheck and finalize both refuse with EXIT_CANNOT_RUN on unknown-outcome journal (69zed-hin55/26bav-yej17)."""
        self._begin_and_work()
        with mock.patch.object(
            LC,
            "_rollback_precommit",
            return_value=(False, "simulated rollback failure"),
        ):
            res_fault = LC.finalize(
                self.root,
                self.plan,
                "opencode/test",
                "m",
                apply=True,
                fault_injection="after_move",
            )
        self.assertEqual(res_fault.exit_code, LC.EXIT_CANNOT_RUN)

        j = LC.read_finalize_journal(self.root, "abc123")
        assert j is not None
        self.assertEqual(j["phase"], LC.PHASE_UNKNOWN_OUTCOME)

        # Call finalize_precheck and finalize(..., apply=False) on the SAME state
        pre_rc, pre_msg, pre_ev, pre_findings = LC.finalize_precheck(
            self.root, self.plan
        )
        res_fin = LC.finalize(
            self.root, self.plan, "opencode/test", "preview", apply=False
        )

        self.assertNotEqual(res_fin.exit_code, 0)
        self.assertEqual(res_fin.exit_code, LC.EXIT_CANNOT_RUN)
        self.assertNotEqual(
            pre_rc,
            0,
            f"precheck returned exit {pre_rc} while finalize returned {res_fin.exit_code}: {pre_msg}",
        )
        self.assertEqual(pre_rc, res_fin.exit_code)
        self.assertEqual(pre_rc, LC.EXIT_CANNOT_RUN)
        self.assertEqual(pre_msg, res_fin.message)
        self.assertEqual(pre_findings, (LC.FINDING_FINALIZE_JOURNAL_UNKNOWN_OUTCOME,))

    def test_finalize_precheck_non_refusing_journal_phases_control(self):
        """Precheck does not refuse on pre-commit phases, complete phase, or absent journal (69zed-hin55/26bav-yej17)."""
        self._begin_and_work()

        # 1. No journal at all (ordinary path)
        LC._clear_finalize_journal(self.root, "abc123")
        self.assertIsNone(LC.read_finalize_journal(self.root, "abc123"))
        rc, msg, _ev, findings = LC.finalize_precheck(self.root, self.plan)
        self.assertEqual(rc, LC.EXIT_OK, f"precheck refused with no journal: {msg}")
        self.assertEqual(findings, ())

        # 2. Iterate the pre-commit phases from the shipped constant
        for phase in sorted(LC._PRE_COMMIT_PHASES):
            LC._write_finalize_journal(self.root, {"plan_id": "abc123", "phase": phase})
            j = LC.read_finalize_journal(self.root, "abc123")
            assert j is not None
            self.assertEqual(j["phase"], phase)
            rc, msg, _ev, findings = LC.finalize_precheck(self.root, self.plan)
            self.assertEqual(
                rc,
                LC.EXIT_OK,
                f"precheck unexpectedly refused on pre-commit phase {phase}: {msg}",
            )
            self.assertNotIn(LC.FINDING_FINALIZE_JOURNAL_UNKNOWN_OUTCOME, findings)

        # 3. PHASE_COMPLETE (stale complete journal)
        LC._write_finalize_journal(
            self.root, {"plan_id": "abc123", "phase": LC.PHASE_COMPLETE}
        )
        rc, msg, _ev, findings = LC.finalize_precheck(self.root, self.plan)
        self.assertEqual(
            rc,
            LC.EXIT_OK,
            f"precheck unexpectedly refused on phase {LC.PHASE_COMPLETE}: {msg}",
        )
        self.assertNotIn(LC.FINDING_FINALIZE_JOURNAL_UNKNOWN_OUTCOME, findings)

    def test_finalize_precheck_precedence_over_receipt_refusals(self):
        """Precheck journal gate preempts receipt refusals when wedged, and preserves them when journal-free (69zed-hin55/26bav-yej17)."""
        # Case A: Never-issued receipt
        # Fresh plan fixture without calling LC.begin
        raw_plan = _write_plan(
            self.root,
            _completed_plan_text(
                plan_id="def456",
                scope_paths="agent_workflows/demo.py, tests/test_demo.py",
            ),
            "20260824-demo-02-def456-other.ipd.md",
        )
        _commit_all(self.root, "add unbegun plan")
        self.assertIsNone(LC.read_receipt(self.root, "def456"))

        # A1: Without journal -> receipt-never-issued refusal
        LC._clear_finalize_journal(self.root, "def456")
        rc, msg, _ev, findings = LC.finalize_precheck(self.root, raw_plan)
        self.assertEqual(rc, LC.EXIT_FINDINGS)
        self.assertIn(LC.FINDING_RECEIPT_NEVER_ISSUED, findings)
        self.assertNotIn(LC.FINDING_FINALIZE_JOURNAL_UNKNOWN_OUTCOME, findings)

        # A2: With unknown-outcome journal -> journal refusal preempts and matches finalize
        LC._write_finalize_journal(
            self.root, {"plan_id": "def456", "phase": LC.PHASE_UNKNOWN_OUTCOME}
        )
        rc, msg, _ev, findings = LC.finalize_precheck(self.root, raw_plan)
        res_fin = LC.finalize(
            self.root, raw_plan, "opencode/test", "preview", apply=False
        )
        self.assertEqual(rc, LC.EXIT_CANNOT_RUN)
        self.assertEqual(res_fin.exit_code, LC.EXIT_CANNOT_RUN)
        self.assertEqual(findings, (LC.FINDING_FINALIZE_JOURNAL_UNKNOWN_OUTCOME,))
        self.assertEqual(msg, res_fin.message)

        # Case B: Already-finalized plan
        # Must reach this state through a REAL CLEAN finalize (exercising plan_already_finalized)
        self._begin_and_work()
        res_clean = LC.finalize(
            self.root, self.plan, "opencode/test", "clean", apply=True
        )
        self.assertEqual(res_clean.exit_code, LC.EXIT_OK)
        executed_plan = self._executed_path()
        self.assertTrue(executed_plan.is_file())
        self.assertFalse(LC.receipt_path_for(self.root, "abc123").exists())

        # B1: Without journal -> receipt-consumed-already-finalized refusal
        LC._clear_finalize_journal(self.root, "abc123")
        self.assertIsNone(LC.read_finalize_journal(self.root, "abc123"))
        rc, msg, _ev, findings = LC.finalize_precheck(self.root, executed_plan)
        self.assertEqual(rc, LC.EXIT_FINDINGS)
        self.assertIn(LC.FINDING_RECEIPT_ALREADY_FINALIZED, findings)
        self.assertNotIn(LC.FINDING_FINALIZE_JOURNAL_UNKNOWN_OUTCOME, findings)

        # B2: With unknown-outcome journal -> journal refusal preempts and matches finalize
        LC._write_finalize_journal(
            self.root, {"plan_id": "abc123", "phase": LC.PHASE_UNKNOWN_OUTCOME}
        )
        rc, msg, _ev, findings = LC.finalize_precheck(self.root, executed_plan)
        res_fin = LC.finalize(
            self.root, executed_plan, "opencode/test", "preview", apply=False
        )
        self.assertEqual(rc, LC.EXIT_CANNOT_RUN)
        self.assertEqual(res_fin.exit_code, LC.EXIT_CANNOT_RUN)
        self.assertEqual(findings, (LC.FINDING_FINALIZE_JOURNAL_UNKNOWN_OUTCOME,))
        self.assertEqual(msg, res_fin.message)

        # Case C: Stale receipt
        # Begin plan, then rewrite frozen region so digest mismatches
        stale_plan = _write_plan(
            self.root,
            _completed_plan_text(
                plan_id="ghi789",
                scope_paths="agent_workflows/demo.py, tests/test_demo.py",
            ),
            "20260824-demo-03-ghi789-stale.ipd.md",
        )
        _commit_all(self.root, "add plan for stale receipt test")
        LC.begin(self.root, stale_plan, "opencode/test", timestamp="t")
        self.assertTrue(LC.receipt_path_for(self.root, "ghi789").exists())

        # Modify frozen region (narrow Scope-Paths in metadata log)
        _set_plan_scope_paths(self.root, "ghi789", "agent_workflows/demo.py")

        # C1: Without journal -> receipt-stale refusal
        LC._clear_finalize_journal(self.root, "ghi789")
        self.assertIsNone(LC.read_finalize_journal(self.root, "ghi789"))
        rc, msg, _ev, findings = LC.finalize_precheck(self.root, stale_plan)
        self.assertEqual(rc, LC.EXIT_FINDINGS)
        self.assertIn(LC.FINDING_RECEIPT_STALE, findings)
        self.assertNotIn(LC.FINDING_FINALIZE_JOURNAL_UNKNOWN_OUTCOME, findings)

    def test_rollback_restores_recorded_index_entry_not_head(self):
        """Rollback restores the recorded index entry byte-for-byte instead of resetting to HEAD."""
        plan_rel = str(self.plan.relative_to(self.root))
        dest_rel = str(self._executed_path().relative_to(self.root))

        # Stage an edit to the plan file
        staged_text = self.plan.read_text(encoding="utf-8") + "\n# Staged peer edit\n"
        self.plan.write_text(staged_text, encoding="utf-8")
        subprocess.run(["git", "add", plan_rel], cwd=self.root, check=True)

        status_before = subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=self.root,
            capture_output=True,
            text=True,
            check=True,
        ).stdout

        recorded_entries = LC._git_index_entries(self.root, [plan_rel, dest_rel])
        journal = {
            "original_path": plan_rel,
            "dest_path": dest_rel,
            "original_bytes": staged_text,  # current on-disk bytes, so step 2 is a no-op
            "owned_paths": [plan_rel, dest_rel],
            "git_index_entries": recorded_entries,
        }

        ok, msg = LC._rollback_precommit(self.root, journal)
        after_entries = LC._git_index_entries(self.root, [plan_rel, dest_rel])
        status_after = subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=self.root,
            capture_output=True,
            text=True,
            check=True,
        ).stdout

        # (a) ok is True
        self.assertTrue(ok, f"rollback reported failure: {msg}")
        # (b) the PLAN PATH's entry equals the recorded line explicitly
        self.assertEqual(
            after_entries.get(plan_rel),
            recorded_entries.get(plan_rel),
            f"staged blob reset to HEAD (status flipped from {status_before.strip()!r} to {status_after.strip()!r})",
        )
        # (c) _git_index_entries after equals the recorded dict
        self.assertEqual(after_entries, recorded_entries)
        # (d) destination path has no index entry
        self.assertNotIn(dest_rel, after_entries)
        # porcelain status is unchanged
        self.assertEqual(status_after, status_before)


class TheORDINARYFinalizeAlsoMutatesOffTheSharedCheckout(unittest.TestCase):
    """plan `64yor-yes38`: the relocation is in the SHARED transaction body, so EVERY plan gets it.

    WHY THIS CLASS EXISTS RATHER THAN LEAVING IT TO THE ROLLUP SUITE. `_finalize_transaction` has
    exactly two callers, `finalize` (every ordinary plan, and `aw set executed`) and
    `retire_orchestrator`. The maintainer resolved the architecture question (OQ-03) to change that
    SHARED body in place rather than fork a rollup-specific one, precisely because a forked copy's
    divergence would be invisible: the test pinning gate parity checks only that a gate's NAME is
    listed. So the blast radius is the ordinary terminal transition, and it must be asserted HERE, on
    the path 500+ plans take, not only on the four-per-corpus rollup path.
    """

    def setUp(self) -> None:
        support.declare_execution_role(self)
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        _init_git(self.root)
        (self.root / "agent_workflows").mkdir()
        (self.root / "tests").mkdir()
        self.plan = _write_plan(
            self.root, _completed_plan_text(), "20260824-demo-01-abc123-demo.ipd.md"
        )
        _commit_all(self.root, "init")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _head(self) -> str:
        return subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=self.root,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()

    def _porcelain(self) -> list:
        out = subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=self.root,
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        return [ln for ln in out.splitlines() if ln.strip()]

    def _begin_and_work(self):
        LC.begin(self.root, self.plan, "opencode/test", timestamp="t")
        (self.root / "agent_workflows" / "demo.py").write_text("x\n", encoding="utf-8")
        (self.root / "tests" / "test_demo.py").write_text("x\n", encoding="utf-8")
        _commit_all(self.root, "in-scope work")

    def test_the_shared_tree_is_never_mid_move_during_an_ordinary_finalize(self):
        """Sampled at the instant before the shared checkout is written at all."""
        self._begin_and_work()
        # A peer's unrelated uncommitted edit, which must be untouched throughout.
        (self.root / "peer.txt").write_text("peer v1\n", encoding="utf-8")
        _commit_all(self.root, "peer base")
        (self.root / "peer.txt").write_text("peer v2 UNCOMMITTED\n", encoding="utf-8")

        samples = {}
        real_land = LC.land_worktree_commit

        def spy(repo_root, landed, *, expected_base=None):
            samples["pre-shared-write"] = self._porcelain()
            return real_land(repo_root, landed, expected_base=expected_base)

        pre = self._head()
        with mock.patch.object(LC, "land_worktree_commit", spy):
            result = LC.finalize(self.root, self.plan, "opencode/test", "m", apply=True)
        self.assertEqual(
            result.exit_code, LC.EXIT_OK, f"{result.message} {result.findings}"
        )

        sampled = samples["pre-shared-write"]
        self.assertEqual(
            [ln for ln in sampled if ln[:1] == "R"],
            [],
            f"the shared checkout holds a staged rename mid-transaction: {sampled}",
        )
        self.assertEqual(
            [ln for ln in sampled if "/executed/" in ln],
            [],
            f"the moved plan is present in the shared tree mid-transaction: {sampled}",
        )
        self.assertEqual(
            [ln for ln in sampled if "peer.txt" not in ln and "/INDEX." not in ln],
            [],
            f"unexpected shared-tree residue mid-transaction: {sampled}",
        )
        # The peer's bytes survive verbatim, and main advanced by exactly one commit.
        self.assertEqual(
            (self.root / "peer.txt").read_text(encoding="utf-8"),
            "peer v2 UNCOMMITTED\n",
        )
        count = subprocess.run(
            ["git", "rev-list", "--count", f"{pre}..HEAD"],
            cwd=self.root,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        self.assertEqual(count, "1")

    def test_shared_tree_stability_and_narrow_edit_release(self):
        """Shared tree is never mid-move during finalize; edit release refuses unsafe cases."""
        self._begin_and_work()
        (self.root / "peer.txt").write_text("peer v1\n", encoding="utf-8")
        _commit_all(self.root, "peer base")
        (self.root / "peer.txt").write_text("peer v2 UNCOMMITTED\n", encoding="utf-8")

        samples = {}
        real_land = LC.land_worktree_commit

        def spy(repo_root, landed, *, expected_base=None):
            samples["pre-shared-write"] = self._porcelain()
            return real_land(repo_root, landed, expected_base=expected_base)

        with mock.patch.object(LC, "land_worktree_commit", spy):
            result = LC.finalize(self.root, self.plan, "opencode/test", "m", apply=True)
        self.assertEqual(
            result.exit_code, LC.EXIT_OK, f"{result.message} {result.findings}"
        )

        sampled = samples["pre-shared-write"]
        self.assertEqual([ln for ln in sampled if ln[:1] == "R"], [])
        self.assertEqual([ln for ln in sampled if "/executed/" in ln], [])
        self.assertEqual(
            [ln for ln in sampled if "peer.txt" not in ln and "/INDEX." not in ln], []
        )
        self.assertEqual(
            (self.root / "peer.txt").read_text(encoding="utf-8"),
            "peer v2 UNCOMMITTED\n",
        )

        # Edit release helper is narrow and lossless
        self.tearDown()
        self.setUp()
        self._begin_and_work()
        original = self.plan.read_text(encoding="utf-8")
        peer_bytes = original + "\nPEER EDIT, not ours\n"
        self.plan.write_text(peer_bytes, encoding="utf-8")
        plan_rel = LC._repo_relative(self.root, self.plan)
        dest_rel = plan_rel.replace("/pending/", "/executed/")
        head = self._head()
        for name, kwargs in {
            "foreign bytes": dict(mirrored_bytes=original, committed_bytes=original),
            "no committed bytes": dict(mirrored_bytes=peer_bytes, committed_bytes=None),
            "commit does not carry them": dict(
                mirrored_bytes=peer_bytes, committed_bytes=peer_bytes
            ),
        }.items():
            with self.subTest(case=name):
                released = LC._release_own_plan_edit_before_landing(
                    self.root,
                    plan_rel,
                    landed=head,
                    dest_rel=dest_rel,
                    **kwargs,
                )
                self.assertIsNone(released)
                self.assertEqual(self.plan.read_text(encoding="utf-8"), peer_bytes)

    def test_coordinator_commit_isolation_and_worktree_cleanup(self):
        """Commit is produced outside shared checkout and no coordinator worktree or branch is left behind."""
        self._begin_and_work()
        real_git = LC._git
        commit_roots = []

        def spy_git(root, args):
            if args and args[0] == "commit":
                commit_roots.append(Path(root).resolve())
            return real_git(root, args)

        with mock.patch.object(LC, "_git", spy_git):
            result = LC.finalize(self.root, self.plan, "opencode/test", "m", apply=True)
        self.assertEqual(result.exit_code, LC.EXIT_OK, result.message)
        self.assertTrue(commit_roots, "no git commit was observed at all")
        for root in commit_roots:
            self.assertNotEqual(root, self.root.resolve())

        worktrees = subprocess.run(
            ["git", "worktree", "list"],
            cwd=self.root,
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        branches = subprocess.run(
            ["git", "branch", "--list"],
            cwd=self.root,
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        self.assertNotIn("aw-coordinator-", worktrees)
        self.assertNotIn("aw/coordinator/", branches)

    def test_uncommitted_plan_edits_and_peer_conflict_refusal(self):
        """Uncommitted plan edits ride the lifecycle commit, while conflicting peer edits roll back cleanly."""
        self._begin_and_work()
        self.plan.write_text(
            self.plan.read_text(encoding="utf-8")
            + "\nUNCOMMITTED EVIDENCE EDIT BY THE EXECUTOR\n",
            encoding="utf-8",
        )
        result = LC.finalize(self.root, self.plan, "opencode/test", "m", apply=True)
        self.assertEqual(
            result.exit_code, LC.EXIT_OK, f"{result.message} {result.findings}"
        )
        moved = self.root / ".aw" / "records" / "plans" / "executed" / self.plan.name
        self.assertIn("UNCOMMITTED EVIDENCE EDIT", moved.read_text(encoding="utf-8"))

        # Conflicting peer edit during commit rolls back and is NOT committed incomplete
        self.tearDown()
        self.setUp()
        self._begin_and_work()
        head = self._head()
        original = self.plan.read_text(encoding="utf-8")
        peer_bytes = original + "\nPEER EDIT IN FLIGHT, uncommitted\n"
        real_git = LC._git

        def spy_git(root, args):
            if (
                args
                and args[0] == "commit"
                and Path(root).resolve() != self.root.resolve()
            ):
                self.plan.write_text(peer_bytes, encoding="utf-8")
            return real_git(root, args)

        with mock.patch.object(LC, "_git", spy_git):
            result2 = LC.finalize(
                self.root, self.plan, "opencode/test", "m", apply=True
            )

        self.assertNotEqual(result2.exit_code, LC.EXIT_OK)
        self.assertIn("would be overwritten", result2.message)
        self.assertEqual(self.plan.read_text(encoding="utf-8"), peer_bytes)
        self.assertEqual(self._head(), head)
        journal = LC.read_finalize_journal(self.root, "abc123")
        if journal is not None:
            self.assertNotEqual(journal.get("phase"), LC.PHASE_COMMITTED_INCOMPLETE)


class TheContendedFastForwardRefusalRollsBackCleanly(unittest.TestCase):
    """E-02: pin the contended fast-forward refusal behavior before fixing it (plan `11mok-mar87`).

    Five cases:
    (1) after a contended refusal, the journal is cleared (None), not wedged in unknown-outcome.
    (2) after the peer commits their edit, re-running the same finalize succeeds (acceptance criterion).
    (3) the refusal message names the objecting path, states it must not be forced, states the bytes
        belong to another party and cannot be committed/stashed by this agent, and prescribes re-running
        once contention clears.
    (4) the peer's bytes are intact byte-for-byte and HEAD is unmoved (preservation).
    (5) the executing agent's own evidence present + peer edit at landing: peer's bytes survive and
        agent evidence is not written over them (discriminator between safe E-03+E-04 and peer-clobber).
    """

    def setUp(self) -> None:
        support.declare_execution_role(self)
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        _init_git(self.root)
        (self.root / "agent_workflows").mkdir()
        (self.root / "tests").mkdir()
        self.plan = _write_plan(
            self.root, _completed_plan_text(), "20260824-demo-01-abc123-demo.ipd.md"
        )
        _commit_all(self.root, "init")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _head(self) -> str:
        return subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=self.root,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()

    def _begin_and_work(self):
        LC.begin(self.root, self.plan, "opencode/test", timestamp="t")
        (self.root / "agent_workflows" / "demo.py").write_text("x\n", encoding="utf-8")
        (self.root / "tests" / "test_demo.py").write_text("x\n", encoding="utf-8")
        _commit_all(self.root, "in-scope work")

    def test_01_contended_refusal_clears_journal_and_preserves_pending(self):
        """Case (1): after a contended refusal, the journal is absent, not unknown-outcome."""
        self._begin_and_work()
        peer_bytes = self.plan.read_text(encoding="utf-8") + "\nPEER EDIT IN FLIGHT\n"
        real_land = LC.land_worktree_commit

        def spy_land(repo_root, landed, *, expected_base=None):
            self.plan.write_text(peer_bytes, encoding="utf-8")
            return real_land(repo_root, landed, expected_base=expected_base)

        with mock.patch.object(LC, "land_worktree_commit", spy_land):
            res = LC.finalize(self.root, self.plan, "opencode/test", "m", apply=True)

        self.assertNotEqual(res.exit_code, LC.EXIT_OK)
        self.assertTrue(self.plan.is_file(), "plan must remain at its pending path")
        exec_path = (
            self.root / ".aw" / "records" / "plans" / "executed" / self.plan.name
        )
        self.assertFalse(exec_path.exists(), "plan must not reach executed path")
        journal = LC.read_finalize_journal(self.root, "abc123")
        self.assertIsNone(journal, f"journal must be cleared, got: {journal}")

    def test_02_retry_after_peer_commits_succeeds(self):
        """Case (2): after the peer commits their edit, re-running the same finalize succeeds."""
        self._begin_and_work()
        peer_bytes = self.plan.read_text(encoding="utf-8") + "\nPEER EDIT IN FLIGHT\n"
        real_land = LC.land_worktree_commit

        def spy_land(repo_root, landed, *, expected_base=None):
            self.plan.write_text(peer_bytes, encoding="utf-8")
            return real_land(repo_root, landed, expected_base=expected_base)

        with mock.patch.object(LC, "land_worktree_commit", spy_land):
            res1 = LC.finalize(self.root, self.plan, "opencode/test", "m", apply=True)
        self.assertNotEqual(res1.exit_code, LC.EXIT_OK)

        # Peer commits their in-flight edit; tree becomes clean
        subprocess.run(["git", "add", "-A"], cwd=self.root, check=True)
        subprocess.run(
            ["git", "commit", "-q", "-m", "peer committed edit"],
            cwd=self.root,
            check=True,
        )
        porcelain = subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=self.root,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        self.assertEqual(porcelain, "", "precondition: shared checkout is clean")

        # Re-run same finalize
        res2 = LC.finalize(self.root, self.plan, "opencode/test", "m", apply=True)
        self.assertEqual(
            res2.exit_code, LC.EXIT_OK, f"retry should succeed, got: {res2.message}"
        )
        exec_path = (
            self.root / ".aw" / "records" / "plans" / "executed" / self.plan.name
        )
        self.assertTrue(exec_path.is_file(), "plan must reach executed path on retry")

    def test_03_refusal_message_names_objecting_path_and_prescribes_rerun(self):
        """Case (3): refusal message names objecting path and states re-run suffices once contention clears."""
        self._begin_and_work()
        plan_rel = LC._repo_relative(self.root, self.plan)
        peer_bytes = self.plan.read_text(encoding="utf-8") + "\nPEER EDIT IN FLIGHT\n"
        real_land = LC.land_worktree_commit

        def spy_land(repo_root, landed, *, expected_base=None):
            self.plan.write_text(peer_bytes, encoding="utf-8")
            return real_land(repo_root, landed, expected_base=expected_base)

        with mock.patch.object(LC, "land_worktree_commit", spy_land):
            res = LC.finalize(self.root, self.plan, "opencode/test", "m", apply=True)

        self.assertNotEqual(res.exit_code, LC.EXIT_OK)
        # Must name objecting path
        self.assertIn(plan_rel, res.message)
        # Must state refusal is correct and must not be forced
        self.assertIn("must not be forced", res.message)
        # Must state that bytes belong to another party / this agent may not commit or stash them
        self.assertTrue(
            "may not commit or stash" in res.message
            or "may not" in res.message
            or "another party" in res.message,
            f"message should state agent may not commit/stash peer bytes: {res.message}",
        )
        # Must state that re-running once contention clears is sufficient
        self.assertTrue(
            "re-run" in res.message and "contention clears" in res.message,
            f"message should prescribe re-running once contention clears: {res.message}",
        )

    def test_04_peer_bytes_and_head_intact_after_refusal(self):
        """Case (4): peer's bytes are intact byte-for-byte and HEAD is unmoved (preservation)."""
        self._begin_and_work()
        head_before = self._head()
        peer_bytes = (
            self.plan.read_text(encoding="utf-8")
            + "\nPEER EDIT IN FLIGHT, uncommitted\n"
        )
        real_land = LC.land_worktree_commit

        def spy_land(repo_root, landed, *, expected_base=None):
            self.plan.write_text(peer_bytes, encoding="utf-8")
            return real_land(repo_root, landed, expected_base=expected_base)

        with mock.patch.object(LC, "land_worktree_commit", spy_land):
            res = LC.finalize(self.root, self.plan, "opencode/test", "m", apply=True)

        self.assertNotEqual(res.exit_code, LC.EXIT_OK)
        self.assertEqual(self.plan.read_text(encoding="utf-8"), peer_bytes)
        self.assertEqual(self._head(), head_before)

    def test_05_composed_pair_agent_evidence_and_peer_edit_preserves_peer(self):
        """Case (5): agent's own evidence present + peer edit at landing -> peer's bytes survive.

        Preservation test: passes on today's code because step 2 refuses, but ensures
        composed E-03+E-04 does not clobber peer's edit (discriminator test).
        """
        self._begin_and_work()
        original = self.plan.read_text(encoding="utf-8")
        # Executing agent leaves uncommitted evidence in the plan
        agent_evidence = original + "\nAGENT UNCOMMITTED EVIDENCE TEXT\n"
        self.plan.write_text(agent_evidence, encoding="utf-8")

        # Peer edit arriving at landing instant does NOT contain the agent's evidence
        peer_bytes = original + "\nPEER EDIT AT LANDING INSTANT\n"
        real_land = LC.land_worktree_commit

        def spy_land(repo_root, landed, *, expected_base=None):
            # Peer writes their in-flight edit at the landing instant
            self.plan.write_text(peer_bytes, encoding="utf-8")
            return real_land(repo_root, landed, expected_base=expected_base)

        with mock.patch.object(LC, "land_worktree_commit", spy_land):
            res = LC.finalize(self.root, self.plan, "opencode/test", "m", apply=True)

        self.assertNotEqual(res.exit_code, LC.EXIT_OK)
        current_text = self.plan.read_text(encoding="utf-8")
        self.assertEqual(
            current_text, peer_bytes, "peer bytes must be intact byte-for-byte"
        )
        self.assertNotIn(
            "AGENT UNCOMMITTED EVIDENCE TEXT",
            current_text,
            "agent evidence must not overwrite peer",
        )

    def test_06_orphaned_zero_byte_index_lock_is_reclaimed_and_finalize_succeeds(self):
        """An orphaned 0-byte index.lock (from a SIGKILLed git status) is reclaimed so finalize lands."""
        self._begin_and_work()
        # Agent leaves uncommitted evidence edit on the plan file (exercises _release_own_plan_edit_before_landing)
        original = self.plan.read_text(encoding="utf-8")
        self.plan.write_text(
            original + "\nAGENT EVIDENCE BEFORE FINALIZE\n", encoding="utf-8"
        )
        lock_path = self.root / ".git" / "index.lock"
        lock_path.write_bytes(b"")
        self.assertTrue(lock_path.exists())

        res = LC.finalize(self.root, self.plan, "opencode/test", "m", apply=True)
        self.assertEqual(
            res.exit_code,
            LC.EXIT_OK,
            f"finalize should reclaim 0-byte index.lock and succeed: {res.message}",
        )
        self.assertFalse(lock_path.exists(), "orphaned 0-byte index.lock must be gone")
        exec_path = (
            self.root / ".aw" / "records" / "plans" / "executed" / self.plan.name
        )
        self.assertTrue(exec_path.is_file())
        self.assertIn(
            "AGENT EVIDENCE BEFORE FINALIZE",
            exec_path.read_text(encoding="utf-8"),
        )

    def test_07_active_nonempty_index_lock_is_classified_as_refused_not_diverged(self):
        """A non-empty index.lock (active writer) refuses with RECONCILED_REFUSED, not DIVERGED."""
        self._begin_and_work()
        lock_path = self.root / ".git" / "index.lock"

        real_land = LC.land_worktree_commit
        seen_landing = {}

        def spy_land(repo_root, landed, *, expected_base=None):
            lock_path.write_bytes(b"DIRC\x00\x00\x00\x02")
            with mock.patch.object(
                LC,
                "_clear_stale_or_wait_index_lock",
                return_value=None,
            ):
                out = real_land(repo_root, landed, expected_base=expected_base)
            seen_landing["landing"] = out
            return out

        try:
            with mock.patch.object(LC, "land_worktree_commit", spy_land):
                res = LC.finalize(
                    self.root, self.plan, "opencode/test", "m", apply=True
                )
        finally:
            lock_path.unlink(missing_ok=True)

        self.assertNotEqual(res.exit_code, LC.EXIT_OK)
        landing = seen_landing["landing"]
        self.assertEqual(landing.status, LC.RECONCILED_REFUSED)
        self.assertIn("index.lock", landing.detail)
        self.assertNotIn("DIVERGED", landing.detail)
        self.assertIsNone(
            LC.read_finalize_journal(self.root, "abc123"),
            "journal must be cleared because shared tree was untouched",
        )


class DelegationAndBypassRemovalTests(unittest.TestCase):
    """ipdgates Order 63mic-roq75: `aw set executed <plan>` delegates into aw ipd finalize (no raw bypass)."""

    def setUp(self) -> None:
        support.declare_execution_role(self)
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        _init_git(self.root)
        (self.root / "agent_workflows").mkdir()
        (self.root / "tests").mkdir()
        self.plan = _write_plan(
            self.root,
            _completed_plan_text(
                scope_paths="agent_workflows/demo.py, tests/test_demo.py"
            ),
            "20260824-demo-01-abc123-demo.ipd.md",
        )
        _commit_all(self.root, "init")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _run_cli(self, argv):
        import io
        from contextlib import redirect_stdout, redirect_stderr

        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            try:
                rc = cli.main(argv + ["--dir", str(self.root)])
            except SystemExit as e:
                rc = int(e.code or 0)
        return rc, out.getvalue() + err.getvalue()

    def _begin_and_work(self):
        LC.begin(self.root, self.plan, "opencode/test", timestamp="t")
        (self.root / "agent_workflows" / "demo.py").write_text("x\n", encoding="utf-8")
        (self.root / "tests" / "test_demo.py").write_text("x\n", encoding="utf-8")
        _commit_all(self.root, "in-scope work")

    def _executed_path(self) -> Path:
        return self.root / ".aw" / "records" / "plans" / "executed" / self.plan.name

    def test_set_executed_delegation_variants(self):
        """aw set executed, aw ipd set executed, and aw set done all delegate into finalize."""
        variants = [
            ["set", "executed", "abc123"],
            ["ipd", "set", "executed", "abc123"],
            ["set", "done", "abc123"],
        ]
        for cmd_prefix in variants:
            with self.subTest(cmd=" ".join(cmd_prefix)):
                self.setUp()
                self._begin_and_work()
                rc, out = self._run_cli(
                    cmd_prefix
                    + [
                        "--actor",
                        "opencode/test",
                        "--message",
                        "did it",
                        "--yes",
                    ]
                )
                self.assertEqual(rc, 0, out)
                exec_path = (
                    self.root
                    / ".aw"
                    / "records"
                    / "plans"
                    / "executed"
                    / self.plan.name
                )
                self.assertTrue(exec_path.is_file())
                assert_field(exec_path, "status", "executed")
                self.assertIn("opencode/test", _history_dump(self.root, "abc123"))
                self.tearDown()

    def test_non_delegated_transitions_preserve_direct_paths(self):
        """Prompt execution, retirement (superseded), and nonterminal transitions do not delegate."""
        # 1. Prompt terminal executed transition keeps raw path
        prompt = Path(
            RecordBuilder(self.root).prompt(
                id6="pr0mp7",
                status="pending",
                set="demoprompt",
                slug="x",
                body="# Prompt\n\nbody\n",
            )
        )
        _commit_all(self.root, "add prompt")
        rc, out = self._run_cli(["set", "executed", "pr0mp7", "--yes"])
        self.assertEqual(rc, 0, out)
        self.assertTrue(
            (
                self.root / ".aw" / "records" / "prompts" / "executed" / prompt.name
            ).is_file()
        )

        # 2. Plan retirement (superseded) keeps raw git-mv path
        retire = _write_plan(
            self.root,
            _completed_plan_text(plan_id="ret123", scope_paths="grandfathered"),
            "20260824-demo-02-ret123-retire.ipd.md",
        )
        _commit_all(self.root, "add retire plan")
        rc, out = self._run_cli(["set", "superseded", "ret123", "--yes"])
        self.assertEqual(rc, 0, out)
        self.assertTrue(
            (
                self.root / ".aw" / "records" / "plans" / "superseded" / retire.name
            ).is_file()
        )

        # 3. Nonterminal plan transition (to approved) keeps raw path
        draft = _write_plan(
            self.root,
            _completed_plan_text(
                plan_id="drf123",
                scope_paths="grandfathered",
                status="reviewed",
            ),
            "20260824-demo-03-drf123-draft.ipd.md",
        )
        _commit_all(self.root, "add draft plan")
        rc, out = self._run_cli(["set", "approved", "drf123", "--by-human", "--yes"])
        self.assertEqual(rc, 0, out)
        assert_field(draft, "status", "approved")

    def test_delegation_refusals(self):
        """Missing actor fails closed (exit 2) and missing receipt refuses (exit 1)."""
        # Missing actor fails closed
        self._begin_and_work()
        rc, out = self._run_cli(["set", "executed", "abc123", "--yes"])
        self.assertEqual(rc, 2)
        self.assertIn("--actor", out)
        self.assertTrue(self.plan.is_file())
        self.assertFalse(self._executed_path().exists())

        # Missing begin receipt refuses (finalize fail-closed)
        plan_noreceipt = _write_plan(
            self.root,
            _completed_plan_text(
                plan_id="norcpt",
                scope_paths="agent_workflows/demo.py, tests/test_demo.py",
            ),
            "20260824-demo-01-norcpt-demo.ipd.md",
        )
        _commit_all(self.root, "add plan norcpt")
        rc, out = self._run_cli(
            [
                "set",
                "executed",
                "norcpt",
                "--actor",
                "opencode/test",
                "--message",
                "m",
                "--yes",
            ]
        )
        self.assertEqual(rc, 1)
        self.assertTrue(plan_noreceipt.is_file())
        self.assertFalse(
            (
                self.root
                / ".aw"
                / "records"
                / "plans"
                / "executed"
                / plan_noreceipt.name
            ).exists()
        )


class ParenthesizedActorIsRefusedBeforeAnyWrite(unittest.TestCase):
    """Plan 58vog-kom81 E-01/E-02/E-07: refuse the unparseable actor at the SETTER, not after the commit.

    The defect this closes: a parenthesized actor made the history line unparseable to the readers,
    IPD-S406 fired as POST-transition validation (i.e. AFTER the lifecycle commit), and finalize landed
    in COMMITTED-INCOMPLETE telling the operator to re-run the same command - which could not succeed,
    because the offending text was now in the file. The only escape was hand-editing a plan already in
    `executed/`, which trips the executed-transition gate too, so one bad character cost two gate
    bypasses. Every refusal below therefore asserts BOTH the nonzero exit AND that nothing was written.
    """

    BAD = "opencode (its_direct/some-model)"
    GOOD = "opencode/its_direct/some-model"

    def setUp(self) -> None:
        support.declare_execution_role(self)
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        _init_git(self.root)
        (self.root / "agent_workflows").mkdir()
        (self.root / "tests").mkdir()
        self.plan = _write_plan(
            self.root,
            _completed_plan_text(
                scope_paths="agent_workflows/demo.py, tests/test_demo.py"
            ),
            "20260824-demo-01-abc123-demo.ipd.md",
        )
        _commit_all(self.root, "init")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _run_cli(self, argv):
        from contextlib import redirect_stderr

        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            try:
                rc = cli.main(argv + ["--dir", str(self.root)])
            except SystemExit as e:
                rc = int(e.code or 0)
        return rc, out.getvalue() + err.getvalue()

    def _head(self) -> str:
        return subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=self.root,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()

    def _assert_nothing_written(self, before_text: str, before_head: str) -> None:
        self.assertEqual(
            self.plan.read_text(encoding="utf-8"),
            before_text,
            "a refused setter must leave the plan file byte-identical",
        )
        self.assertEqual(self._head(), before_head, "a refused setter must not commit")
        self.assertTrue(self.plan.is_file(), "the plan must not be moved")

    def test_actor_validation_and_direct_writer_refusal(self):
        """E-01/E-02: actor validation guard and direct writer fail-closed behavior."""
        from agent_workflows import attention_contract as AC
        from agent_workflows import status_set as SS

        self.assertIsNone(AC.actor_refusal(self.GOOD))
        self.assertIsNotNone(AC.actor_refusal(self.BAD))
        self.assertIsNotNone(AC.actor_refusal(""))
        self.assertIsNotNone(AC.actor_refusal("   "))
        self.assertIsNotNone(AC.actor_refusal(None))
        msg = AC.actor_refusal(self.BAD) or ""
        self.assertIn("key=value", msg)
        self.assertIn("parenthesis", msg)

        # Direct caller of the writer that skipped CLI pre-flight raises ValueError
        rec = SS.read_artifact_record(self.plan, self.root)
        self.assertIsNotNone(rec)
        assert rec is not None
        before, head = self.plan.read_text(encoding="utf-8"), self._head()
        ns = argparse.Namespace(actor=self.BAD, message="m")
        with self.assertRaises(ValueError) as ctx:
            SS.apply_status_change(rec, "reviewed", self.root, ns)
        self.assertIn("parenthesis", str(ctx.exception))
        self._assert_nothing_written(before, head)

        # Finalize refuses the actor BEFORE checking if plan exists
        res = LC.finalize(
            Path("/nonexistent/repo"),
            Path("/nonexistent/repo/p.ipd.md"),
            self.BAD,
            "msg",
            apply=True,
        )
        self.assertEqual(res.exit_code, LC.EXIT_CANNOT_RUN)
        self.assertIn("parenthesis", res.message)

    def test_cli_set_refuses_parenthesized_actor_across_subcommands(self):
        """CLI subcommands (set nonterminal, ipd set, set executed) refuse parenthesized actor."""
        before, head = self.plan.read_text(encoding="utf-8"), self._head()
        subcmds = [
            ["set", "reviewed", "abc123"],
            ["ipd", "set", "reviewed", "abc123"],
            ["set", "executed", "abc123"],
        ]
        for cmd in subcmds:
            with self.subTest(cmd=" ".join(cmd)):
                rc, out = self._run_cli(
                    cmd + ["--actor", self.BAD, "--message", "m", "--yes"]
                )
                self.assertNotEqual(rc, 0, out)
                self.assertIn("parenthesis", out)
                self._assert_nothing_written(before, head)
                self.assertFalse(
                    (
                        self.root
                        / ".aw"
                        / "records"
                        / "plans"
                        / "executed"
                        / self.plan.name
                    ).exists()
                )

    def test_the_slash_form_is_ACCEPTED_so_the_guard_is_not_over_broad(self):
        """A valid slash form is accepted and records the actor verbatim."""
        rc, out = self._run_cli(
            [
                "set",
                "reviewed",
                "abc123",
                "--actor",
                self.GOOD,
                "--message",
                "m",
                "--yes",
            ]
        )
        self.assertEqual(rc, 0, out)
        self.assertIn(self.GOOD, _history_dump(self.root, "abc123"))
        assert_field(self.plan, "status", "reviewed")


class ScaffoldStopsWritingTheShapeItsOwnSetterRefuses(unittest.TestCase):
    """Plan 58vog-kom81 E-05 / V-05: NORMALIZE the author, AND SAY SO."""

    BAD = "opencode (its_direct/some-model)"
    WANT = "opencode model=its_direct/some-model"

    def setUp(self) -> None:
        support.declare_execution_role(self)

    def test_author_normalization_and_contract_acceptance(self):
        from agent_workflows import attention_contract as AC

        self.assertEqual(A.normalize_author(self.BAD), self.WANT)
        for good in ("opencode/its_direct/some-model", "aw set", "human maintainer"):
            with self.subTest(good=good):
                self.assertEqual(A.normalize_author(good), good)
        self.assertIsNone(AC.actor_refusal(A.normalize_author(self.BAD)))
        self.assertIsNotNone(AC.actor_refusal(self.BAD))

    def test_scaffold_output_and_history_line_parsing(self):
        """Scaffold records the normalized author in metadata and never leaks the unnormalized string."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        pending = root / ".aw" / "records" / "plans" / "pending"
        pending.mkdir(parents=True)
        target = pending / "20260909-demo-01-aaa111-t.ipd.md"
        args = argparse.Namespace(
            kind=S.KIND_CHILD,
            title="T",
            author=self.BAD,
            set="demo",
            order=1,
            path=str(target),
            dir=str(root),
            apply=True,
            overwrite=False,
            priority="medium",
            work_kind="chore",
        )
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = A.run_scaffold(args)
        self.assertEqual(rc, 0, buf.getvalue())
        text = target.read_text(encoding="utf-8")
        self.assertNotIn(self.BAD, text)
        st = AM.read("aaa111", project_context=AM.legacy_context(root))
        self.assertEqual(st.fields.get("author"), self.WANT)
        self.assertEqual(st.status, "draft")
        hist = AM.history("aaa111", project_context=AM.legacy_context(root))
        self.assertTrue(hist)
        self.assertEqual(hist[0].get("op"), "create")

    def test_run_scaffold_notice_behavior(self):
        """OQ-02 notice is printed when normalizing, and omitted when author is untouched."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        pending = root / ".aw" / "records" / "plans" / "pending"
        pending.mkdir(parents=True)

        # Case 1: author normalized -> notice printed
        target1 = pending / "20260909-demo-01-aaa111-t.ipd.md"
        args1 = argparse.Namespace(
            kind=S.KIND_CHILD,
            title="T",
            author=self.BAD,
            set="demo",
            order=1,
            path=str(target1),
            dir=str(root),
            apply=True,
            overwrite=False,
            priority="medium",
            work_kind="chore",
        )
        buf1 = io.StringIO()
        with redirect_stdout(buf1):
            rc1 = A.run_scaffold(args1)
        out1 = buf1.getvalue()
        self.assertEqual(rc1, 0, out1)
        self.assertIn("normalized --author", out1)
        self.assertIn(self.WANT, out1)

        # Case 2: clean author -> no notice
        target2 = pending / "20260909-demo-01-aaa112-t.ipd.md"
        args2 = argparse.Namespace(
            kind=S.KIND_CHILD,
            title="T",
            author="opencode/its_direct/some-model",
            set="demo",
            order=1,
            path=str(target2),
            dir=str(root),
            apply=True,
            overwrite=False,
            priority="medium",
            work_kind="chore",
        )
        buf2 = io.StringIO()
        with redirect_stdout(buf2):
            rc2 = A.run_scaffold(args2)
        self.assertEqual(rc2, 0, buf2.getvalue())
        self.assertNotIn("normalized", buf2.getvalue())


class AnAbandonedCoordinatorCommitStaysReachableUnderARetainedRef(unittest.TestCase):
    """E-03: pin reachability, retained-ref recovery reporting and preservation across the three failure arms."""

    def setUp(self) -> None:
        support.declare_execution_role(self)
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        _init_git(self.root)
        (self.root / "agent_workflows").mkdir()
        (self.root / "tests").mkdir()
        self.plan = _write_plan(
            self.root, _completed_plan_text(), "20260824-demo-01-abc123-demo.ipd.md"
        )
        _commit_all(self.root, "init")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _head(self) -> str:
        return subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=self.root,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()

    def _begin_and_work(self):
        LC.begin(self.root, self.plan, "opencode/test", timestamp="t")
        (self.root / "agent_workflows" / "demo.py").write_text("x\n", encoding="utf-8")
        (self.root / "tests" / "test_demo.py").write_text("x\n", encoding="utf-8")
        _commit_all(self.root, "in-scope work")

    def test_01_refused_peer_edit_retains_commit_and_reports_route(self):
        """Case (1): peer edit causes REFUSED landing; coordinator commit is retained and reported."""
        self._begin_and_work()
        head_before = self._head()
        peer_bytes = self.plan.read_text(encoding="utf-8") + "\nPEER EDIT IN FLIGHT\n"
        captured_sha: dict[str, str] = {}
        real_land = LC.land_worktree_commit

        def spy_land(repo_root, landed, *, expected_base=None):
            captured_sha["commit"] = landed
            self.plan.write_text(peer_bytes, encoding="utf-8")
            return real_land(repo_root, landed, expected_base=expected_base)

        with mock.patch.object(LC, "land_worktree_commit", spy_land):
            res = LC.finalize(self.root, self.plan, "opencode/test", "m", apply=True)

        # Preservation checks that must not regress
        self.assertNotEqual(res.exit_code, LC.EXIT_OK)
        self.assertTrue(self.plan.is_file(), "plan must remain at its pending path")
        exec_path = (
            self.root / ".aw" / "records" / "plans" / "executed" / self.plan.name
        )
        self.assertFalse(exec_path.exists(), "plan must not reach executed path")
        self.assertEqual(
            self.plan.read_text(encoding="utf-8"),
            peer_bytes,
            "peer bytes must be byte-identical afterwards",
        )
        self.assertEqual(
            self._head(), head_before, "git rev-parse HEAD must be unmoved"
        )

        # Reachability checks
        from agent_workflows import commit_lock

        sha = captured_sha["commit"]
        ref_name = commit_lock.abandoned_ref_name(sha)

        verify_res = subprocess.run(
            ["git", "rev-parse", "--verify", ref_name],
            cwd=self.root,
            capture_output=True,
            text=True,
        )
        self.assertEqual(
            verify_res.returncode,
            0,
            f"retained ref {ref_name} must exist for abandoned commit {sha}: {verify_res.stderr.strip()}",
        )

        anc_res = subprocess.run(
            ["git", "merge-base", "--is-ancestor", sha, ref_name],
            cwd=self.root,
            capture_output=True,
            text=True,
        )
        self.assertEqual(
            anc_res.returncode, 0, f"commit {sha} must be reachable from {ref_name}"
        )

        fsck_res = subprocess.run(
            ["git", "fsck"], cwd=self.root, capture_output=True, text=True
        )
        self.assertNotIn(f"dangling commit {sha}", fsck_res.stdout)

        subprocess.run(["git", "gc", "--prune=now"], cwd=self.root, check=True)
        cat_res = subprocess.run(
            ["git", "cat-file", "-e", sha],
            cwd=self.root,
            capture_output=True,
            text=True,
        )
        self.assertEqual(
            cat_res.returncode, 0, f"commit {sha} must survive gc --prune=now"
        )

        # Message and evidence checks
        self.assertIn(ref_name, res.message)
        self.assertIn(f"git show {ref_name}", res.message)
        self.assertIn(f"git cherry-pick {ref_name}", res.message)
        self.assertIn("refusal is CORRECT", res.message)
        self.assertIn("must not be forced", res.message)
        self.assertIn("belong to another party", res.message)
        self.assertIsNotNone(res.evidence)
        self.assertEqual(res.evidence.get("abandoned_commit"), sha)
        self.assertEqual(res.evidence.get("retained_ref"), ref_name)

    def test_02_raced_peer_commit_retains_commit_and_reports_route(self):
        """Case (2): peer commit causes RACED landing; coordinator commit is retained and reported."""
        self._begin_and_work()
        captured_sha: dict[str, str] = {}
        peer_commit_sha: dict[str, str] = {}
        real_land = LC.land_worktree_commit

        def spy_land(repo_root, landed, *, expected_base=None):
            captured_sha["commit"] = landed
            (self.root / "peer_work.txt").write_text("peer advance\n", encoding="utf-8")
            subprocess.run(["git", "add", "peer_work.txt"], cwd=self.root, check=True)
            subprocess.run(
                ["git", "commit", "-m", "peer advance"], cwd=self.root, check=True
            )
            peer_commit_sha["head"] = subprocess.run(
                ["git", "rev-parse", "HEAD"],
                cwd=self.root,
                capture_output=True,
                text=True,
                check=True,
            ).stdout.strip()
            return real_land(repo_root, landed, expected_base=expected_base)

        with mock.patch.object(LC, "land_worktree_commit", spy_land):
            res = LC.finalize(self.root, self.plan, "opencode/test", "m", apply=True)

        # Preservation checks that must not regress
        self.assertNotEqual(res.exit_code, LC.EXIT_OK)
        self.assertTrue(self.plan.is_file(), "plan must remain at its pending path")
        exec_path = (
            self.root / ".aw" / "records" / "plans" / "executed" / self.plan.name
        )
        self.assertFalse(exec_path.exists(), "plan must not reach executed path")
        self.assertEqual(
            self._head(), peer_commit_sha["head"], "HEAD must be the peer's commit"
        )
        self.assertNotEqual(
            self._head(),
            captured_sha["commit"],
            "HEAD must NOT be the lifecycle commit",
        )

        # Reachability checks
        from agent_workflows import commit_lock

        sha = captured_sha["commit"]
        ref_name = commit_lock.abandoned_ref_name(sha)

        verify_res = subprocess.run(
            ["git", "rev-parse", "--verify", ref_name],
            cwd=self.root,
            capture_output=True,
            text=True,
        )
        self.assertEqual(
            verify_res.returncode,
            0,
            f"retained ref {ref_name} must exist for abandoned commit {sha}: {verify_res.stderr.strip()}",
        )

        subprocess.run(["git", "gc", "--prune=now"], cwd=self.root, check=True)
        cat_res = subprocess.run(
            ["git", "cat-file", "-e", sha],
            cwd=self.root,
            capture_output=True,
            text=True,
        )
        self.assertEqual(
            cat_res.returncode, 0, f"commit {sha} must survive gc --prune=now"
        )

        # Message and evidence checks
        self.assertIn(ref_name, res.message)
        self.assertIn(f"git cherry-pick {ref_name}", res.message)
        self.assertIsNotNone(res.evidence)
        self.assertEqual(res.evidence.get("abandoned_commit"), sha)
        self.assertEqual(res.evidence.get("retained_ref"), ref_name)

    def test_03_refused_untracked_squatter_retains_commit_and_preserves_unknown_outcome_journal(
        self,
    ):
        """Case (3): squatter causes REFUSED landing with unknown-outcome; commit retained and reported."""
        self._begin_and_work()
        captured_sha: dict[str, str] = {}
        dest_path = (
            self.root / ".aw" / "records" / "plans" / "executed" / self.plan.name
        )
        real_land = LC.land_worktree_commit

        def spy_land(repo_root, landed, *, expected_base=None):
            captured_sha["commit"] = landed
            dest_path.parent.mkdir(parents=True, exist_ok=True)
            dest_path.write_text("SQUATTER BYTES\n", encoding="utf-8")
            return real_land(repo_root, landed, expected_base=expected_base)

        with mock.patch.object(LC, "land_worktree_commit", spy_land):
            res = LC.finalize(self.root, self.plan, "opencode/test", "m", apply=True)

        # Preservation checks that must not regress
        self.assertNotEqual(res.exit_code, LC.EXIT_OK)
        self.assertTrue(self.plan.is_file(), "plan must remain at its pending path")
        self.assertEqual(
            dest_path.read_text(encoding="utf-8"),
            "SQUATTER BYTES\n",
            "squatter bytes intact",
        )
        journal = LC.read_finalize_journal(self.root, "abc123")
        self.assertIsNotNone(
            journal, "journal must be retained on squatter rollback error"
        )
        self.assertEqual(journal.get("phase"), LC.PHASE_UNKNOWN_OUTCOME)

        # Reachability checks
        from agent_workflows import commit_lock

        sha = captured_sha["commit"]
        ref_name = commit_lock.abandoned_ref_name(sha)

        verify_res = subprocess.run(
            ["git", "rev-parse", "--verify", ref_name],
            cwd=self.root,
            capture_output=True,
            text=True,
        )
        self.assertEqual(
            verify_res.returncode,
            0,
            f"retained ref {ref_name} must exist for abandoned commit {sha}: {verify_res.stderr.strip()}",
        )

        subprocess.run(["git", "gc", "--prune=now"], cwd=self.root, check=True)
        cat_res = subprocess.run(
            ["git", "cat-file", "-e", sha],
            cwd=self.root,
            capture_output=True,
            text=True,
        )
        self.assertEqual(
            cat_res.returncode, 0, f"commit {sha} must survive gc --prune=now"
        )

        # Message and evidence checks
        self.assertIn(ref_name, res.message)
        self.assertIsNotNone(res.evidence)
        self.assertEqual(res.evidence.get("abandoned_commit"), sha)
        self.assertEqual(res.evidence.get("retained_ref"), ref_name)

    def test_04_refused_landing_when_retention_fails_reports_honest_absence_and_fsck_route(
        self,
    ):
        """Case (4): when retention fails soft, message honestly reports absence and fsck route."""
        self._begin_and_work()
        peer_bytes = self.plan.read_text(encoding="utf-8") + "\nPEER EDIT IN FLIGHT\n"
        captured_sha: dict[str, str] = {}
        real_land = LC.land_worktree_commit

        def spy_land(repo_root, landed, *, expected_base=None):
            captured_sha["commit"] = landed
            self.plan.write_text(peer_bytes, encoding="utf-8")
            return real_land(repo_root, landed, expected_base=expected_base)

        from agent_workflows import commit_lock

        real_git = commit_lock._git

        def failing_update_ref_git(repo_root, args):
            # Simulate failure when writing the abandoned ref
            if (
                args
                and args[0] == "update-ref"
                and any("refs/aw/abandoned/" in str(a) for a in args)
            ):
                return 1, "", "simulated update-ref failure"
            return real_git(repo_root, args)

        with mock.patch.object(LC, "land_worktree_commit", spy_land):
            with mock.patch("agent_workflows.commit_lock._git", failing_update_ref_git):
                res = LC.finalize(
                    self.root, self.plan, "opencode/test", "m", apply=True
                )

        sha = captured_sha["commit"]
        self.assertNotEqual(res.exit_code, LC.EXIT_OK)
        # Message must honestly report that the commit was NOT retained and name fsck as recovery route
        self.assertIn(
            f"Coordinator commit {sha[:12]} was NOT retained under a ref; git fsck is the only recovery route.",
            res.message,
        )
        self.assertNotIn("retained at refs/aw/abandoned/", res.message)
        self.assertIsNotNone(res.evidence)
        self.assertEqual(res.evidence.get("abandoned_commit"), sha)
        self.assertIsNone(res.evidence.get("retained_ref"))
        self.assertEqual(res.evidence.get("recovery_route"), "fsck-only")


class MachineOutputPurityAndFailLoudDetailTests(unittest.TestCase):
    """IPD 21not-wox78: stdout purity on success path and fail-loud drift detail surfacing."""

    def setUp(self) -> None:
        support.declare_execution_role(self)
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        _init_git(self.root)
        (self.root / "agent_workflows").mkdir()
        (self.root / "tests").mkdir()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _run_cli(self, args: list[str]) -> subprocess.CompletedProcess[str]:
        env = dict(os.environ)
        env.pop("AW_EXECUTION_ROLE", None)
        env["PYTHONPATH"] = (
            f"{support.REPO_ROOT}{os.pathsep}{env.get('PYTHONPATH', '')}".rstrip(
                os.pathsep
            )
        )
        return subprocess.run(
            [sys.executable, "-m", "agent_workflows", *args],
            cwd=self.root,
            capture_output=True,
            text=True,
            env=env,
        )

    def _setup_plan(
        self,
        filename: str = "20260824-demo-01-abc123-demo.ipd.md",
        plan_id: str = "abc123",
    ) -> Path:
        text = _completed_plan_text(plan_id=plan_id)
        plan_path = _write_plan(self.root, text, filename)
        _commit_all(self.root, "init plan")
        return plan_path

    def _do_inscope_work(self) -> None:
        (self.root / "agent_workflows" / "demo.py").write_text(
            "print(1)\n", encoding="utf-8"
        )
        (self.root / "tests" / "test_demo.py").write_text(
            "def test(): pass\n", encoding="utf-8"
        )
        _commit_all(self.root, "in-scope work")

    def test_machine_stdout_is_pure_on_success_path(self) -> None:
        """(a) Machine stdout is pure on success path under --json and --agent."""
        # 1. Test --json
        self._setup_plan()
        res_b = self._run_cli(["ipd", "begin", "abc123", "--actor", "opencode/test"])
        self.assertEqual(res_b.returncode, 0, res_b.stderr)
        self._do_inscope_work()

        res_json = self._run_cli(
            [
                "ipd",
                "finalize",
                "abc123",
                "--actor",
                "opencode/test",
                "-m",
                "done",
                "--apply",
                "--json",
            ]
        )
        self.assertEqual(
            res_json.returncode,
            0,
            f"finalize --json failed (rc={res_json.returncode}):\nstdout: {res_json.stdout}\nstderr: {res_json.stderr}",
        )
        data_json = json.loads(res_json.stdout)
        self.assertEqual(data_json.get("schema"), "aw.agent/v1")
        self.assertEqual(data_json.get("status"), "clean")

        # 2. Test --agent in a clean repo
        self._tmp.cleanup()
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        _init_git(self.root)
        (self.root / "agent_workflows").mkdir()
        (self.root / "tests").mkdir()
        self._setup_plan()
        res_b = self._run_cli(["ipd", "begin", "abc123", "--actor", "opencode/test"])
        self.assertEqual(res_b.returncode, 0, res_b.stderr)
        self._do_inscope_work()

        res_agent = self._run_cli(
            [
                "ipd",
                "finalize",
                "abc123",
                "--actor",
                "opencode/test",
                "-m",
                "done",
                "--apply",
                "--agent",
            ]
        )
        self.assertEqual(
            res_agent.returncode,
            0,
            f"finalize --agent failed (rc={res_agent.returncode}):\nstdout: {res_agent.stdout}\nstderr: {res_agent.stderr}",
        )
        agent_lines = [ln for ln in res_agent.stdout.splitlines() if ln.strip()]
        self.assertTrue(len(agent_lines) > 0, "agent stdout was empty")
        parsed_records = []
        for ln in agent_lines:
            parsed_records.append(json.loads(ln))
        self.assertTrue(
            any(r.get("schema") == "aw.agent/v1" for r in parsed_records),
            "payload record missing from --agent stdout",
        )

    def test_refusal_path_and_begin_do_not_regress(self) -> None:
        """(b) The refusal path and aw ipd begin do not regress under --json and --agent."""
        self._setup_plan()
        # begin --json
        res_b_json = self._run_cli(
            ["ipd", "begin", "abc123", "--actor", "opencode/test", "--json"]
        )
        self.assertEqual(res_b_json.returncode, 0, res_b_json.stderr)
        data_b_json = json.loads(res_b_json.stdout)
        self.assertEqual(data_b_json.get("schema"), "aw.agent/v1")

        # begin with unknown plan -> refusal under --json
        res_b_bad = self._run_cli(
            ["ipd", "begin", "nosuchplan", "--actor", "opencode/test", "--json"]
        )
        self.assertEqual(res_b_bad.returncode, LC.EXIT_CANNOT_RUN)
        data_b_bad = json.loads(res_b_bad.stdout)
        self.assertEqual(data_b_bad.get("schema"), "aw.agent/v1")

        # finalize refusal path (e.g. without begin receipt) under --json
        res_fin_refuse_json = self._run_cli(
            [
                "ipd",
                "finalize",
                "abc123",
                "--actor",
                "opencode/test",
                "-m",
                "m",
                "--apply",
                "--json",
            ]
        )
        self.assertEqual(res_fin_refuse_json.returncode, LC.EXIT_FINDINGS)
        data_fin_refuse = json.loads(res_fin_refuse_json.stdout)
        self.assertEqual(data_fin_refuse.get("schema"), "aw.agent/v1")

        # finalize refusal path under --agent
        res_fin_refuse_agent = self._run_cli(
            [
                "ipd",
                "finalize",
                "abc123",
                "--actor",
                "opencode/test",
                "-m",
                "m",
                "--apply",
                "--agent",
            ]
        )
        self.assertEqual(res_fin_refuse_agent.returncode, LC.EXIT_FINDINGS)
        agent_lines = [
            ln for ln in res_fin_refuse_agent.stdout.splitlines() if ln.strip()
        ]
        self.assertTrue(len(agent_lines) > 0)
        parsed_refuse = [json.loads(ln) for ln in agent_lines]
        self.assertTrue(any(r.get("schema") == "aw.agent/v1" for r in parsed_refuse))

    def test_name_metadata_mismatch_finalizes_and_is_left_to_aw_check(self) -> None:
        """(c) A filename id6 that disagrees with `- Id:` no longer fails finalize (plan `85bek-qan38`).

        Finalize used to catch this through its plans-index refresh (`name-metadata-mismatch`) and
        report COMMITTED-INCOMPLETE. That refresh is gone (spec `45xew-rij49` 4.5 and AC-26), so the
        finalize completes, writes no INDEX file, and the mismatch is still reported by `aw check all`.
        """
        self._setup_plan(
            filename="20260824-demo-01-zzzz99-demo.ipd.md", plan_id="abc123"
        )
        res_b = self._run_cli(["ipd", "begin", "abc123", "--actor", "opencode/test"])
        self.assertEqual(res_b.returncode, 0, res_b.stderr)
        self._do_inscope_work()

        res_f = self._run_cli(
            [
                "ipd",
                "finalize",
                "abc123",
                "--actor",
                "opencode/test",
                "-m",
                "done",
                "--apply",
                "--json",
            ]
        )
        self.assertEqual(res_f.returncode, 0, f"{res_f.stdout}\n{res_f.stderr}")
        self.assertIsNone(LC.read_finalize_journal(self.root, "abc123"))
        plans = self.root / ".aw" / "records" / "plans"
        self.assertTrue(
            (plans / "executed" / "20260824-demo-01-zzzz99-demo.ipd.md").is_file()
        )
        for name in ("INDEX.json", "INDEX.md"):
            self.assertFalse((plans / name).exists(), f"finalize created {name}")
        subject = subprocess.run(
            ["git", "log", "-1", "--format=%s"],
            cwd=self.root,
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        self.assertIn("abc123", subject)

        res_c = self._run_cli(["check", "all", "--json"])
        self.assertNotEqual(res_c.returncode, 0, res_c.stdout)
        data = json.loads(res_c.stdout)
        rules = {d.get("rule") for d in data.get("diagnostics", [])}
        self.assertIn("check.id6-identity-slot", rules, res_c.stdout)


if __name__ == "__main__":
    unittest.main()
