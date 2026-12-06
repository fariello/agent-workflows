"""Behavioral tests for standalone tools/migrations/migrate_repo.py."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DRIVER = REPO_ROOT / "tools" / "migrations" / "migrate_repo.py"


def _git(repo: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        capture_output=True,
        text=True,
    )


def _make_schema1_repo(base: Path) -> Path:
    repo = base / "sample-target"
    repo.mkdir()
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Test User")

    (repo / ".aw" / "config").mkdir(parents=True)
    (repo / ".aw" / "records" / "plans" / "executed").mkdir(parents=True)
    (repo / ".aw" / "config" / "project.json").write_text(
        json.dumps(
            {
                "schema_version": 2,
                "preset": "private-target",
                "role": "target",
                "records_backend": "repository",
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    (
        repo
        / ".aw"
        / "records"
        / "plans"
        / "executed"
        / "20260715-demo-01-ab12cd-demo.ipd.md"
    ).write_text(
        "# IPD: Demo Plan\n\n- Id: ab12cd\n- Status: executed\n- Set: demo\n- Order: 1\n\n## Goal\nBody.\n",
        encoding="utf-8",
    )
    docs_dir = repo / ".aw" / "records" / "docs"
    docs_dir.mkdir(parents=True)
    (docs_dir / "README.md").write_text(
        "# .agents/docs/\n\nLegacy stub.\n", encoding="utf-8"
    )
    res_dir = repo / ".aw" / "records" / "research"
    res_dir.mkdir(parents=True)
    (res_dir / "README.md").write_text(
        "# Research\n\nNo command writes `INDEX.json` or `INDEX.md`.\n",
        encoding="utf-8",
    )
    (res_dir / "20260719-1200-01-legacy-analysis.md").write_text(
        "# Legacy Analysis\n\nUnstructured legacy research without frontmatter.\n",
        encoding="utf-8",
    )
    wa_misplaced = repo / ".aw" / "records" / "assess-architecture" / "20260709-191306"
    wa_misplaced.mkdir(parents=True)
    (wa_misplaced / "report.md").write_text("# Old report\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "initial schema-1 target")
    return repo


class TestMigrateRepoDriver(unittest.TestCase):
    def test_scratch_mode_migrates_without_modifying_live_repo(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            live = _make_schema1_repo(tmp)
            before_head = subprocess.run(
                ["git", "-C", str(live), "rev-parse", "HEAD"],
                capture_output=True,
                text=True,
                check=True,
            ).stdout.strip()
            scratch = tmp / "scratch"

            proc = subprocess.run(
                [
                    sys.executable,
                    str(DRIVER),
                    str(live),
                    "--scratch-dir",
                    str(scratch),
                    "--keep-scratch",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + "\n" + proc.stderr)
            self.assertIn("sample-target", proc.stdout)
            self.assertIn("PASS", proc.stdout)

            # Live repo must remain byte-for-byte untouched.
            after_head = subprocess.run(
                ["git", "-C", str(live), "rev-parse", "HEAD"],
                capture_output=True,
                text=True,
                check=True,
            ).stdout.strip()
            self.assertEqual(before_head, after_head)
            self.assertTrue(
                (
                    live
                    / ".aw/records/plans/executed/20260715-demo-01-ab12cd-demo.ipd.md"
                ).is_file()
            )

            # Scratch clone must be on metadata_schema=2 with id10 issuance and converted ID.
            clone = scratch / "sample-target"
            cfg = json.loads(
                (clone / ".aw/config/project.json").read_text(encoding="utf-8")
            )
            self.assertEqual(cfg["metadata_schema"], 2)
            self.assertEqual(cfg["artifact_ids"]["issuance_mode"], "id10")
            self.assertFalse((clone / ".aw/records/meta/ab12cd.jsonl").exists())
            meta_files = list((clone / ".aw/records/meta").glob("*.jsonl"))
            self.assertEqual(len(meta_files), 2)
            for mf in meta_files:
                self.assertIn("-", mf.stem)
            # Legacy docs stub removed, misplaced workflow-artifacts relocated, bare research normalized,
            # and stale pre-v2 research README refreshed.
            self.assertIn("VALID", proc.stdout)
            self.assertFalse((clone / ".aw/records/docs").exists())
            self.assertFalse((clone / ".aw/records/assess-architecture").exists())
            self.assertTrue(
                (
                    clone
                    / ".aw/workflow-artifacts/assess-architecture/20260709-191306/report.md"
                ).is_file()
            )
            res_findings = list((clone / ".aw/records/research").glob("*.findings.md"))
            self.assertEqual(len(res_findings), 1)
            self.assertIn("status: active", res_findings[0].read_text(encoding="utf-8"))
            refreshed = (clone / ".aw/records/research/README.md").read_text(
                encoding="utf-8"
            )
            self.assertNotIn("`INDEX.json`", refreshed)
            self.assertNotIn("`INDEX.md`", refreshed)


if __name__ == "__main__":
    unittest.main()
