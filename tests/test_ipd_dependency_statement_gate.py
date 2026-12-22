"""Tests for ipddeps Order 50neb-bam59: the opt-in ipd-dependency-statement-gate pre-commit hook.

* V-01 - the hook refuses a staged malformed/dangling/cyclic Item-Dependencies (exit 1, matching
  check.ipd-dependency-* rule ID), passes a valid statement / unrelated commit / a pre-existing
  finding in an UNTOUCHED file (commit-scoping), and its rule IDs match what the shared evaluator
  (aw check) reports for the same fixture (delegation to the one predicate, no divergence).
* V-02 - engine.create_dependency_gate_hook is OPT-IN: default setup does not wire it; install=True
  wires it (create/append); a second install is idempotent; install=False and dry_run write nothing.

Restored under backlog 22xem-raq70, findings 73zom-mat56, from revision 19313eed^.
Nothing deliberately excluded (all tests restored).
"""

from __future__ import annotations

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import pytest

from agent_workflows import artifact_meta
from agent_workflows import check_engine as ce
from agent_workflows import engine
from agent_workflows import ipd_schema as S
from agent_workflows.hooks import ipd_dependency_statement_gate as HOOK
from tests.record_builder import RecordBuilder


def _git(root, *args):
    return subprocess.run(
        ["git", *args], cwd=str(root), capture_output=True, text=True, check=False
    )


def _init_git(root: Path):
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "t@e.com")
    _git(root, "config", "user.name", "T")
    _git(root, "config", "commit.gpgsign", "false")


def _mkrepo() -> Path:
    d = Path(tempfile.mkdtemp(prefix="aw_depgate_"))
    try:
        _init_git(d)
        (d / ".aw" / "records" / "plans" / "pending").mkdir(parents=True)
        (d / ".aw" / "config").mkdir(parents=True)
        # cutover active in the past so dependency mandatoriness applies to these plans
        (d / ".aw" / "config" / "project.json").write_text(
            '{"dependency_schema_cutover": {"date": "2020-01-01"}}', encoding="utf-8"
        )
    except BaseException:
        shutil.rmtree(d, ignore_errors=True)
        raise
    return d


def _stage(repo: Path, *paths: Path):
    rels: list[str] = []
    for p in paths:
        rels.append(str(p.relative_to(repo)))
        if p.name.endswith(".ipd.md") and p.is_file():
            id6 = artifact_meta.read_mirror_id6(p.read_text(encoding="utf-8"))
            if id6:
                meta_p = repo / ".aw" / "records" / "meta" / f"{id6}.jsonl"
                if meta_p.is_file():
                    rels.append(str(meta_p.relative_to(repo)))
    _git(repo, "add", "--", *rels)


def _commit_all(repo: Path, msg="seed"):
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", msg)


# --------------------------------------------------------------------------------------
# V-01: the hook
# --------------------------------------------------------------------------------------


class HookRefusalTests(unittest.TestCase):
    def setUp(self):
        self.repo = _mkrepo()
        self.addCleanup(shutil.rmtree, self.repo, True)
        self.builder = RecordBuilder(self.repo)

    @pytest.mark.core
    def test_refuses_staged_malformed(self):
        import json as _json

        p = self.builder.plan(
            title="aaaaaa",
            when="2026-08-27",
            plan_role="child",
            scope_paths="x.py",
            item_dependencies="none",
            status="draft",
            set="demo",
            order=1,
            id6="aaaaaa",
            slug="p",
            history=["- 2026-08-27 draft (t): x"],
            body="## Goal\ng",
        )
        assert isinstance(p, Path)
        log_path = self.repo / ".aw" / "records" / "meta" / "aaaaaa.jsonl"
        lines = log_path.read_text(encoding="utf-8").splitlines()
        ev = _json.loads(lines[0])
        ev["fields"]["item_dependencies"] = "executed:aaaaaa, executed:aaaaaa"
        lines[0] = _json.dumps(ev)
        log_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        _stage(self.repo, p)
        rc, msgs = HOOK.check(self.repo)
        self.assertEqual(rc, 1)
        self.assertTrue(any(S.RULE_IPD_DEP_MALFORMED in m for m in msgs), msgs)

    def test_refuses_staged_dangling(self):
        p = self.builder.plan(
            title="aaaaaa",
            when="2026-08-27",
            plan_role="child",
            scope_paths="x.py",
            item_dependencies="executed:zzzzzz",
            status="draft",
            set="demo",
            order=1,
            id6="aaaaaa",
            slug="p",
            history=["- 2026-08-27 draft (t): x"],
            body="## Goal\ng",
        )
        assert isinstance(p, Path)
        _stage(self.repo, p)
        rc, msgs = HOOK.check(self.repo)
        self.assertEqual(rc, 1)
        self.assertTrue(any(S.RULE_IPD_DEP_DANGLING in m for m in msgs), msgs)

    def test_refuses_staged_cycle(self):
        a = self.builder.plan(
            title="aaaaaa",
            when="2026-08-27",
            plan_role="child",
            scope_paths="x.py",
            item_dependencies="executed:bbbbbb",
            status="draft",
            set="demo",
            order=1,
            id6="aaaaaa",
            slug="p",
            history=["- 2026-08-27 draft (t): x"],
            body="## Goal\ng",
        )
        b = self.builder.plan(
            title="bbbbbb",
            when="2026-08-27",
            plan_role="child",
            scope_paths="x.py",
            item_dependencies="executed:aaaaaa",
            status="draft",
            set="demo",
            order=2,
            id6="bbbbbb",
            slug="p",
            history=["- 2026-08-27 draft (t): x"],
            body="## Goal\ng",
        )
        assert isinstance(a, Path) and isinstance(b, Path)
        _stage(self.repo, a, b)
        rc, msgs = HOOK.check(self.repo)
        self.assertEqual(rc, 1)
        self.assertTrue(any(S.RULE_IPD_DEP_CYCLE in m for m in msgs), msgs)

    def test_passes_valid_statement(self):
        p = self.builder.plan(
            title="aaaaaa",
            when="2026-08-27",
            plan_role="child",
            scope_paths="x.py",
            item_dependencies="none",
            status="draft",
            set="demo",
            order=1,
            id6="aaaaaa",
            slug="p",
            history=["- 2026-08-27 draft (t): x"],
            body="## Goal\ng",
        )
        assert isinstance(p, Path)
        _stage(self.repo, p)
        rc, msgs = HOOK.check(self.repo)
        self.assertEqual(rc, 0, msgs)

    @pytest.mark.core
    def test_no_op_when_nothing_staged(self):
        rc, msgs = HOOK.check(self.repo)
        self.assertEqual(rc, 0)
        self.assertEqual(msgs, [])

    @pytest.mark.core
    def test_unrelated_commit_passes(self):
        # stage a non-IPD file only
        (self.repo / "src.txt").write_text("hi\n", encoding="utf-8")
        _stage(self.repo, self.repo / "src.txt")
        rc, msgs = HOOK.check(self.repo)
        self.assertEqual(rc, 0, msgs)

    @pytest.mark.core
    def test_non_plans_tree_ipd_fixture_ignored(self):
        # A staged .ipd.md test fixture outside any plans tree (e.g. tests/fixtures/review-pilot/plans/)
        # is not a repository plan and must not trigger metadata reads or refusals.
        fixture = (
            self.repo
            / "tests"
            / "fixtures"
            / "review-pilot"
            / "plans"
            / "20261011-demo-01-fx0001-fixture.ipd.md"
        )
        fixture.parent.mkdir(parents=True, exist_ok=True)
        fixture.write_text(
            "---\nid: fx0001\nstatus: approved\n---\n\n# Fixture plan\n",
            encoding="utf-8",
        )
        _git(self.repo, "add", "--", str(fixture.relative_to(self.repo)))
        rc, msgs = HOOK.check(self.repo)
        self.assertEqual((rc, msgs), (0, []))

    @pytest.mark.core
    def test_commit_scoping_untouched_file_not_blocked(self):
        # A dangling IPD is COMMITTED (pre-existing, untouched by the next commit); then an unrelated
        # file is staged. The hook must NOT block on the pre-existing dangling finding.
        self.builder.plan(
            title="aaaaaa",
            when="2026-08-27",
            plan_role="child",
            scope_paths="x.py",
            item_dependencies="executed:zzzzzz",
            status="draft",
            set="demo",
            order=1,
            id6="aaaaaa",
            slug="p",
            history=["- 2026-08-27 draft (t): x"],
            body="## Goal\ng",
        )
        _commit_all(self.repo, "seed with a pre-existing dangling plan")
        (self.repo / "unrelated.txt").write_text("x\n", encoding="utf-8")
        _stage(self.repo, self.repo / "unrelated.txt")
        rc, msgs = HOOK.check(self.repo)
        self.assertEqual(
            rc, 0, f"pre-existing untouched dangling must not block: {msgs}"
        )

    def test_draft_unresolved_is_committable(self):
        # OQ-01: a plain draft carrying `unresolved` is a legitimate stub -> not blocked.
        p = self.builder.plan(
            title="aaaaaa",
            when="2026-08-27",
            plan_role="child",
            scope_paths="x.py",
            item_dependencies="unresolved",
            status="draft",
            set="demo",
            order=1,
            id6="aaaaaa",
            slug="p",
            history=["- 2026-08-27 draft (t): x"],
            body="## Goal\ng",
        )
        assert isinstance(p, Path)
        _stage(self.repo, p)
        rc, msgs = HOOK.check(self.repo)
        self.assertEqual(rc, 0, msgs)

    def test_unresolved_blocks_when_advancing(self):
        # OQ-01: `unresolved` blocks when the staged plan is advancing to a blocking phase.
        p = self.builder.plan(
            title="aaaaaa",
            when="2026-08-27",
            plan_role="child",
            scope_paths="x.py",
            item_dependencies="unresolved",
            status="approved",
            set="demo",
            order=1,
            id6="aaaaaa",
            slug="p",
            history=["- 2026-08-27 draft (t): x"],
            body="## Goal\ng",
        )
        assert isinstance(p, Path)
        _stage(self.repo, p)
        rc, msgs = HOOK.check(self.repo)
        self.assertEqual(rc, 1)
        self.assertTrue(any(S.RULE_IPD_DEP_UNRESOLVED in m for m in msgs), msgs)

    def test_rule_ids_match_aw_check(self):
        # Delegation to the one shared evaluator: the hook's rule IDs equal what the evaluator (aw
        # check) reports for the same dangling fixture.
        p = self.builder.plan(
            title="aaaaaa",
            when="2026-08-27",
            plan_role="child",
            scope_paths="x.py",
            item_dependencies="executed:zzzzzz",
            status="draft",
            set="demo",
            order=1,
            id6="aaaaaa",
            slug="p",
            history=["- 2026-08-27 draft (t): x"],
            body="## Goal\ng",
        )
        assert isinstance(p, Path)
        _stage(self.repo, p)
        _rc, hook_msgs = HOOK.check(self.repo)
        hook_rules = {m.split(": ")[1] for m in hook_msgs}
        # committing so the evaluator (which reads on-disk) sees the same content
        _commit_all(self.repo, "commit dangling for check parity")
        check_rules = {
            d.rule
            for d in ce.check_ipd_dependencies(self.repo)
            if "aaaaaa" in d.location
        }
        self.assertTrue(
            hook_rules.issubset(check_rules) or check_rules.issubset(hook_rules)
        )
        self.assertIn(S.RULE_IPD_DEP_DANGLING, hook_rules)
        self.assertIn(S.RULE_IPD_DEP_DANGLING, check_rules)

    def test_a_cycle_finding_on_an_unstaged_plan_does_not_block(self):
        self.builder.plan(
            title="aaaaaa",
            when="2026-08-27",
            plan_role="child",
            scope_paths="x.py",
            item_dependencies="executed:bbbbbb",
            status="draft",
            set="demo",
            order=1,
            id6="aaaaaa",
            slug="p",
            history=["- 2026-08-27 draft (t): x"],
            body="## Goal\ng",
        )
        p2 = self.builder.plan(
            title="bbbbbb",
            when="2026-08-27",
            plan_role="child",
            scope_paths="x.py",
            item_dependencies="none",
            status="draft",
            set="demo",
            order=2,
            id6="bbbbbb",
            slug="p",
            history=["- 2026-08-27 draft (t): x"],
            body="## Goal\ng",
        )
        assert isinstance(p2, Path)
        _commit_all(self.repo, "seed")
        artifact_meta.append(
            "bbbbbb",
            [{"op": "set", "fields": {"item_dependencies": "executed:aaaaaa"}}],
            actor={"tool": "test"},
            project_context=artifact_meta.legacy_context(self.repo),
        )
        _stage(self.repo, p2)
        rc, msgs = HOOK.check(self.repo)
        self.assertEqual((rc, msgs), (0, []))

    @pytest.mark.core
    def test_main_entry_exit_codes(self):
        # no-op repo -> 0
        self.assertEqual(HOOK.main([]), 0)


# --------------------------------------------------------------------------------------
# V-02: opt-in install writer
# --------------------------------------------------------------------------------------


@pytest.mark.core
class InstallWriterTests(unittest.TestCase):
    def setUp(self):
        self.repo = Path(tempfile.mkdtemp(prefix="aw_depgate_inst_"))
        self.addCleanup(shutil.rmtree, self.repo, True)
        _init_git(self.repo)

    def _config_text(self) -> str:
        pc = self.repo / ".pre-commit-config.yaml"
        return pc.read_text(encoding="utf-8") if pc.exists() else ""

    def test_default_setup_does_not_wire_hook(self):
        # install=False (the default posture) writes nothing.
        res = engine.create_dependency_gate_hook(
            self.repo, use_git=False, install=False
        )
        self.assertEqual(res["created"], [])
        self.assertNotIn("ipd-dependency-statement-gate", self._config_text())

    def test_optin_wires_hook_fresh_config(self):
        res = engine.create_dependency_gate_hook(self.repo, use_git=False, install=True)
        self.assertTrue(res["created"])
        self.assertIn("ipd-dependency-statement-gate", self._config_text())

    def test_reinstall_is_idempotent(self):
        engine.create_dependency_gate_hook(self.repo, use_git=False, install=True)
        res = engine.create_dependency_gate_hook(self.repo, use_git=False, install=True)
        self.assertEqual(res["created"], [])
        self.assertTrue(res["skipped"])
        # exactly one occurrence of the hook id
        self.assertEqual(
            self._config_text().count("id: ipd-dependency-statement-gate"), 1
        )

    def test_appends_to_existing_config_without_clobber(self):
        pc = self.repo / ".pre-commit-config.yaml"
        pc.write_text(
            "repos:\n  - repo: local\n    hooks:\n      - id: my-existing-hook\n"
            "        name: mine\n        entry: echo\n        language: system\n",
            encoding="utf-8",
        )
        res = engine.create_dependency_gate_hook(self.repo, use_git=False, install=True)
        text = self._config_text()
        self.assertIn("my-existing-hook", text)  # not clobbered
        self.assertIn("ipd-dependency-statement-gate", text)  # appended
        self.assertTrue(res["notes"])

    def test_dry_run_writes_nothing(self):
        res = engine.create_dependency_gate_hook(
            self.repo, use_git=False, install=True, dry_run=True
        )
        self.assertEqual(res["created"], [])
        self.assertNotIn("ipd-dependency-statement-gate", self._config_text())
        self.assertTrue(res["notes"])


if __name__ == "__main__":
    unittest.main()
