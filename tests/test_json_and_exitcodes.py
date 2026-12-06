"""Tests for awhelp Order 03: --json on read verbs + documented 0/1/2 exit codes on check verbs."""

from __future__ import annotations

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import pytest

from agent_workflows import cli
from tests.record_builder import RecordBuilder

pytestmark = pytest.mark.core


def _run(argv, *, repo_dir: Path | None = None, config_dir: Path | None = None):
    out, err = io.StringIO(), io.StringIO()
    prev_cwd = os.getcwd()
    prev_cfg = os.environ.get("AW_CONFIG_DIR")
    try:
        if config_dir is not None:
            os.environ["AW_CONFIG_DIR"] = str(config_dir)
        if repo_dir is not None:
            os.chdir(repo_dir)
        with redirect_stdout(out), redirect_stderr(err):
            try:
                rc = cli.main(argv)
            except SystemExit as e:
                rc = int(e.code or 0)
    finally:
        if repo_dir is not None:
            os.chdir(prev_cwd)
        if config_dir is not None:
            if prev_cfg is None:
                os.environ.pop("AW_CONFIG_DIR", None)
            else:
                os.environ["AW_CONFIG_DIR"] = prev_cfg
    return rc, out.getvalue(), err.getvalue()


class JsonAndExitCodesTests(unittest.TestCase):
    _td: tempfile.TemporaryDirectory[str]
    _repo: Path
    _config_dir: Path

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cls._td = tempfile.TemporaryDirectory()
        root = Path(cls._td.name)
        cls._repo = root / "repo"
        (cls._repo / ".aw" / "config").mkdir(parents=True, exist_ok=True)
        (cls._repo / ".aw" / "config" / "project.json").write_text(
            json.dumps({"records_backend": "repository"}), encoding="utf-8"
        )
        RecordBuilder(cls._repo).spec(
            id6="sp1001",
            title="Fixture spec",
            slug="fixture-spec",
            status="draft",
            when="2026-09-01",
            history=["- 2026-09-01 draft (test): created."],
            body="## Goal\nFixture specification.\n",
        )
        cls._config_dir = root / "config"
        cls._config_dir.mkdir(parents=True, exist_ok=True)

    @classmethod
    def tearDownClass(cls) -> None:
        cls._td.cleanup()
        super().tearDownClass()

    def _run_cli(self, argv):
        return _run(argv, repo_dir=self._repo, config_dir=self._config_dir)

    def test_status_json_is_valid(self):
        rc, out, err = self._run_cli(["status", "--json"])
        self.assertEqual(rc, 0)
        data = json.loads(out)
        self.assertEqual(data["schema"], "aw.agent/v1")
        self.assertIn("packaged_version", data.get("data", data))
        self.assertIn("currency", data.get("data", data))

    def test_list_repos_json_is_valid(self):
        rc, out, err = self._run_cli(["list-repos", "--json"])
        self.assertEqual(rc, 0)
        data = json.loads(out)
        self.assertEqual(data["schema"], "aw.agent/v1")
        repos = data["data"]["repos"] if "data" in data else data["repos"]
        self.assertIsInstance(repos, list)

    def test_status_human_unchanged(self):
        rc, out, err = self._run_cli(["status"])
        self.assertEqual(rc, 0)
        self.assertIn("agent-workflows status", out)

    def test_check_exit_codes(self):
        # cannot-run (unknown type) -> 2
        rc, _o, _e = self._run_cli(["check", "bogus"])
        self.assertEqual(rc, 2)
        # a supported type runs (0 clean or 1 findings, never crash)
        rc, _o, _e = self._run_cli(["check", "specs"])
        self.assertIn(rc, (0, 1))

    def test_check_help_states_exit_codes(self):
        _rc, h, _err = self._run_cli(["check", "--help"])
        self.assertIn("0", h)
        self.assertIn("cannot-run", h)


if __name__ == "__main__":
    unittest.main()
