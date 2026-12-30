"""Tests for research index name-vs-frontmatter mismatch detection (IPD 79baq-hic27).

Verifies that `aw research index --check` catches mismatches between filename facets
and front matter for:
- order (two-digit NN mismatch)
- kind (semantic mismatch, while accepting normalized kind aliases)
- model (mismatch or empty front matter on a filename with a model facet,
  while accepting front-matter model on a filename without a model facet).
"""

from __future__ import annotations

import os
import shutil
import tempfile
import unittest
from pathlib import Path

from agent_workflows import artifact_meta as _meta
from agent_workflows import research_contract as R
from tests import support

_RESEARCH_MISMATCH_TEMPLATE: Path | None = None


def _reset_research_mismatch_template() -> None:
    global _RESEARCH_MISMATCH_TEMPLATE
    _RESEARCH_MISMATCH_TEMPLATE = None


def _get_research_mismatch_template() -> Path:
    """Build one worker-cached installed-and-seeded repo template in an isolated env."""
    global _RESEARCH_MISMATCH_TEMPLATE
    if _RESEARCH_MISMATCH_TEMPLATE is not None and _RESEARCH_MISMATCH_TEMPLATE.is_dir():
        return _RESEARCH_MISMATCH_TEMPLATE

    tpl_root = Path(tempfile.mkdtemp(prefix="aw_test_rfm_tpl_")).resolve()
    support.register_process_tempdir(tpl_root, reset=_reset_research_mismatch_template)
    tpl_repo = tpl_root / "repo"
    support.init_repo(tpl_repo)

    tpl_env = {
        **os.environ,
        "HOME": str(tpl_root),
        "XDG_CONFIG_HOME": str(tpl_root / ".config"),
        "AW_NO_REEXEC": "1",
    }
    tpl_env.pop("AW_HOME", None)

    for cmd in (
        ["install", ".", "-y", "--preset", "private-target"],
        [
            "research",
            "new",
            "--set",
            "tst",
            "--slug",
            "plaindoc",
            "--kind",
            "research-report",
            "--apply",
        ],
        [
            "research",
            "new",
            "--set",
            "tst",
            "--slug",
            "modeldoc",
            "--kind",
            "research-report",
            "--model",
            "gpt56",
            "--apply",
        ],
        ["research", "index"],
    ):
        proc = support.run_cli_inproc(cmd, cwd=tpl_repo, env=tpl_env)
        if proc.returncode != 0:
            raise RuntimeError(
                f"template setup command {cmd!r} failed (exit {proc.returncode}):\n"
                f"stdout:\n{proc.stdout}\nstderr:\n{proc.stderr}"
            )

    _RESEARCH_MISMATCH_TEMPLATE = tpl_repo
    return tpl_repo


class ResearchIndexNameFmMismatchTests(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = Path(tempfile.mkdtemp(prefix="aw_test_rfm_")).resolve()
        self.addCleanup(shutil.rmtree, self.tmp_dir, ignore_errors=True)

        tpl_repo = _get_research_mismatch_template()
        self.repo_dir = self.tmp_dir / "repo"
        shutil.copytree(
            tpl_repo,
            self.repo_dir,
            symlinks=True,
            copy_function=shutil.copy,
            ignore=shutil.ignore_patterns("maintenance.lock", "gc.pid", "auto-gc.pid"),
        )

        self.env = {
            **os.environ,
            "HOME": str(self.tmp_dir),
            "XDG_CONFIG_HOME": str(self.tmp_dir / ".config"),
            "AW_NO_REEXEC": "1",
        }
        self.env.pop("AW_HOME", None)

        rroot = self.repo_dir / ".aw" / "records" / "research"
        plain_files = list(rroot.glob("*plaindoc.research-report.md"))
        self.assertEqual(len(plain_files), 1)
        self.plain_file = plain_files[0]
        self.assertIn("-01-", self.plain_file.name)

        model_files = list(rroot.glob("*modeldoc.gpt56.research-report.md"))
        self.assertEqual(len(model_files), 1)
        self.model_file = model_files[0]

    def _check(self):
        return support.run_cli_inproc(
            ["research", "index", "--check"], cwd=self.repo_dir, env=self.env
        )

    def _mutate_meta(self, path: Path, fields: dict) -> None:
        parsed, err = R.parse_name(path.name)
        self.assertIsNone(err)
        assert parsed is not None
        log_path = self.repo_dir / ".aw" / "records" / "meta" / f"{parsed.id6}.jsonl"
        orig_log = log_path.read_text(encoding="utf-8")
        self.addCleanup(log_path.write_text, orig_log, encoding="utf-8")
        ctx = _meta.legacy_context(self.repo_dir)
        res = _meta.append(
            parsed.id6,
            [{"op": "set", "fields": fields}],
            dry_run=False,
            project_context=ctx,
        )
        self.assertTrue(res.get("committed"), res)

    # Flagged cases

    def test_flagged_order_mismatch(self):
        self._mutate_meta(self.plain_file, {"order": 5})

        proc = self._check()
        output = proc.stdout + proc.stderr
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("name-frontmatter-mismatch", output)
        self.assertIn("order 05 != name 01", output)

    def test_flagged_kind_mismatch(self):
        self._mutate_meta(self.plain_file, {"research_kind": "findings"})

        proc = self._check()
        output = proc.stdout + proc.stderr
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("name-frontmatter-mismatch", output)
        self.assertIn("kind findings != name research-report", output)

    def test_flagged_model_mismatch(self):
        self._mutate_meta(self.model_file, {"model": "sonnet5"})

        proc = self._check()
        output = proc.stdout + proc.stderr
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("name-frontmatter-mismatch", output)
        self.assertIn("model sonnet5 != name gpt56", output)

    def test_flagged_model_empty_on_model_name(self):
        self._mutate_meta(self.model_file, {"model": ""})

        proc = self._check()
        output = proc.stdout + proc.stderr
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("name-frontmatter-mismatch", output)
        self.assertIn("model (empty) != name gpt56", output)

    # Clean cases

    def test_clean_untouched_files(self):
        proc = self._check()
        output = proc.stdout + proc.stderr
        self.assertEqual(proc.returncode, 0, f"expected clean check, got: {output}")
        self.assertNotIn("name-frontmatter-mismatch", output)
        self.assertIn("index --check: clean", output)

        # Retain one real subprocess CLI smoke check for end-to-end wiring
        sub_proc = support.run_cli(
            "research", "index", "--check", cwd=self.repo_dir, env=self.env
        )
        sub_output = sub_proc.stdout + sub_proc.stderr
        self.assertEqual(
            sub_proc.returncode,
            0,
            f"expected clean subprocess check, got: {sub_output}",
        )
        self.assertNotIn("name-frontmatter-mismatch", sub_output)
        self.assertIn("index --check: clean", sub_output)

    def test_clean_kind_alias(self):
        # Legacy kind alias 'research' normalizes to 'research-report'
        self._mutate_meta(self.plain_file, {"research_kind": "research"})

        proc = self._check()
        output = proc.stdout + proc.stderr
        self.assertEqual(proc.returncode, 0, f"expected clean check, got: {output}")
        self.assertNotIn("name-frontmatter-mismatch", output)
        self.assertIn("index --check: clean", output)

    def test_clean_model_on_name_without_model_facet(self):
        # Spec Section 4.4: front matter model without filename model facet is legal
        self._mutate_meta(self.plain_file, {"model": "gpt56"})
        idx = support.run_cli_inproc(
            ["research", "index"], cwd=self.repo_dir, env=self.env
        )
        self.assertEqual(idx.returncode, 0, f"index failed: {idx.stderr}")

        proc = self._check()
        output = proc.stdout + proc.stderr
        self.assertEqual(proc.returncode, 0, f"expected clean check, got: {output}")
        self.assertNotIn("name-frontmatter-mismatch", output)
        self.assertIn("index --check: clean", output)
