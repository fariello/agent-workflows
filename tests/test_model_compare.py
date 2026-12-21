"""Behavioral tests for `aw-model-compare` (`agent_workflows.model_compare`)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import io
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import textwrap
import threading
import time
import unittest
from unittest import mock
from contextlib import redirect_stderr, redirect_stdout

from agent_workflows import model_compare as mc
from agent_workflows import runner_profiles
from tests.support import make_fake_executable


def _git(cwd: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", *args],
        cwd=str(cwd),
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=True,
    )
    return proc.stdout.strip()


def _init_repo(path: Path) -> str:
    path.mkdir(parents=True, exist_ok=True)
    _git(path, "init", "-b", "main")
    _git(path, "config", "user.name", "Test User")
    _git(path, "config", "user.email", "test@example.invalid")
    (path / ".gitignore").write_text("ignored.log\n", encoding="utf-8")
    (path / "base.txt").write_text("original-base\n", encoding="utf-8")
    (path / ".aw").mkdir(parents=True, exist_ok=True)
    (path / ".aw" / ".gitignore").write_text(
        "/workflow-artifacts/\n/worktrees/\n/state/\nrecords/runs/\n",
        encoding="utf-8",
    )
    (path / ".aw" / "config").mkdir(parents=True, exist_ok=True)
    (path / ".aw" / "config" / "project.json").write_text(
        json.dumps(
            {
                "schema_version": 2,
                "preset": "private-target",
                "role": "target",
                "records_backend": "repository",
                "placements": {"records": "target-tracked"},
            }
        ),
        encoding="utf-8",
    )
    _git(path, "add", ".")
    _git(path, "commit", "-m", "initial commit")
    return _git(path, "rev-parse", "HEAD")


def _write_fake_aw(script_path: Path) -> Path:
    """Create a cross-platform executable stub `aw` that simulates a real runner inside a clone."""
    body = textwrap.dedent(
        """\
        import json
        import os
        from pathlib import Path
        import subprocess
        import sys
        import time

        argv = sys.argv[1:]
        cwd = Path.cwd()
        host = argv[0] if argv else "unknown"
        model = "unknown"
        level = None
        for i, tok in enumerate(argv):
            if tok == "--model" and i + 1 < len(argv):
                model = argv[i + 1]
            elif tok in ("--variant", "--effort") and i + 1 < len(argv):
                level = argv[i + 1]

        # Verify clone safety: no git remotes should exist.
        remotes = subprocess.run(
            ["git", "remote"], cwd=cwd, text=True, stdout=subprocess.PIPE, check=True
        ).stdout.strip()
        if remotes:
            print(f"SAFETY FAIL: remotes present: {remotes}", file=sys.stderr)
            sys.exit(99)

        # Record observed snapshot files and argv into the run dir.
        safe_model = model.replace("/", "_").replace(":", "_")
        run_id = f"run-20261218T000000Z-{host}-{safe_model}"
        run_dir = cwd / ".aw" / "records" / "runs" / run_id
        (run_dir / "sessions").mkdir(parents=True, exist_ok=True)
        (run_dir / "outcomes").mkdir(parents=True, exist_ok=True)
        (run_dir / "agent-user-config").mkdir(parents=True, exist_ok=True)
        (run_dir / "agent-aw-home").mkdir(parents=True, exist_ok=True)

        observed = {
            "host": host,
            "model": model,
            "level": level,
            "argv": argv,
            "base_txt": (cwd / "base.txt").read_text(encoding="utf-8") if (cwd / "base.txt").exists() else None,
            "staged_txt": (cwd / "staged.txt").read_text(encoding="utf-8") if (cwd / "staged.txt").exists() else None,
            "extra_txt": (cwd / "extra.txt").read_text(encoding="utf-8") if (cwd / "extra.txt").exists() else None,
            "ignored_log_exists": (cwd / "ignored.log").exists(),
            "prior_model_file_exists": (cwd / "model_output.txt").exists(),
        }
        (run_dir / "state.json").write_text(json.dumps(observed, indent=2), encoding="utf-8")
        (run_dir / "outcomes" / "01-item.json").write_text(json.dumps({"model": model}), encoding="utf-8")
        (run_dir / "sessions" / "transcript.jsonl").write_text("x" * 4096 + "\\n", encoding="utf-8")
        (run_dir / "agent-user-config" / "seed.txt").write_text("seed\\n", encoding="utf-8")
        (run_dir / "agent-aw-home" / "seed.txt").write_text("seed\\n", encoding="utf-8")

        if "SLEEP" in argv:
            time.sleep(0.15)

        if "FAIL_MODEL" in argv and model == "fail-me":
            (cwd / "base.txt").write_text("uncommitted crash edit\\n", encoding="utf-8")
            print("simulated failure on fail-me", file=sys.stderr)
            sys.exit(3)

        # Simulate a leaked isolated worktree under .aw/worktrees/lane-1.
        wt_path = cwd / ".aw" / "worktrees" / "lane-1"
        wt_path.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            ["git", "worktree", "add", "-b", f"lane-{safe_model}", str(wt_path), "HEAD"],
            cwd=cwd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )

        # Simulate a parked branch.
        subprocess.run(
            ["git", "checkout", "-b", f"aw/parked/{safe_model}"],
            cwd=cwd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        (cwd / "parked_note.txt").write_text(f"parked from {model}\\n", encoding="utf-8")
        subprocess.run(["git", "add", "parked_note.txt"], cwd=cwd, check=True)
        subprocess.run(
            ["git", "-c", "user.name=T", "-c", "user.email=t@e.invalid", "commit", "-m", "parked commit"],
            cwd=cwd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        subprocess.run(
            ["git", "checkout", "comparison"],
            cwd=cwd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )

        # Commit model-specific work on the comparison branch.
        (cwd / "model_output.txt").write_text(f"output from {host}:{model} ({level})\\n", encoding="utf-8")
        subprocess.run(["git", "add", "model_output.txt"], cwd=cwd, check=True)
        subprocess.run(
            ["git", "-c", "user.name=T", "-c", "user.email=t@e.invalid", "commit", "-m", f"work by {model}"],
            cwd=cwd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        print(f"fake-aw completed {host} {model} {level}")
        """
    )
    return make_fake_executable(script_path, body)


def _run_cli(argv: list[str]) -> tuple[int, str, str]:
    out_buf = io.StringIO()
    err_buf = io.StringIO()
    with redirect_stdout(out_buf), redirect_stderr(err_buf):
        rc = mc.main(argv)
    return rc, out_buf.getvalue(), err_buf.getvalue()


class TestModelSpecAndCommandBuilding(unittest.TestCase):
    def test_inline_specs_and_host_flag_mapping(self) -> None:
        specs = mc.resolve_model_specs(
            [
                "oc:provider/opus@high",
                "helium=agy:gemini-helium-high@high",
                "kiro:glm-5@medium",
                "codex:gpt-5.4@low",
            ]
        )
        self.assertEqual([s.host for s in specs], ["oc", "agy", "kiro", "codex"])
        self.assertEqual(specs[1].alias, "helium")

        oc_cmd = mc.build_model_command(
            specs[0], ["review", "23qup-qot76"], aw_bin="aw", label="cmp"
        )
        self.assertEqual(
            oc_cmd,
            [
                "aw",
                "oc",
                "review",
                "23qup-qot76",
                "--model",
                "provider/opus",
                "--variant",
                "high",
                "--label",
                "cmp",
            ],
        )

        agy_cmd = mc.build_model_command(
            specs[1], ["review", "23qup-qot76"], aw_bin="aw", label="cmp"
        )
        self.assertEqual(
            agy_cmd,
            [
                "aw",
                "agy",
                "review",
                "23qup-qot76",
                "--model",
                "gemini-helium-high",
                "--effort",
                "high",
                "--label",
                "cmp",
            ],
        )

        # Prompt subcommand must NOT get --label, and flags insert before inner `--`.
        prompt_cmd = mc.build_model_command(
            specs[2], ["prompt", "--", "-literal-prompt"], aw_bin="aw", label="cmp"
        )
        self.assertEqual(
            prompt_cmd,
            [
                "aw",
                "kiro",
                "prompt",
                "--model",
                "glm-5",
                "--effort",
                "medium",
                "--",
                "-literal-prompt",
            ],
        )

    def test_refuses_conflicting_flags_and_host_prefixes(self) -> None:
        with self.assertRaises(mc.CompareError):
            mc.validate_runner_args(["aw", "oc", "run", "all"])
        with self.assertRaises(mc.CompareError):
            mc.validate_runner_args(["agy", "review", "23qup-qot76"])
        with self.assertRaises(mc.CompareError):
            mc.validate_runner_args(["run", "all", "--model", "foo"])
        with self.assertRaises(mc.CompareError):
            mc.validate_runner_args(["review", "23qup-qot76", "--effort=high"])

    def test_models_file_json_text_and_saved_profiles(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            json_file = root / "models.json"
            json_file.write_text(
                json.dumps(
                    {
                        "opus": ["oc", "org/claude-opus", "high"],
                        "helium-high": {
                            "host": "agy",
                            "model": "gemini-helium-high",
                            "effort": "high",
                        },
                        "kglm": "kiro:glm-5@medium",
                    }
                ),
                encoding="utf-8",
            )
            all_specs = mc.resolve_model_specs([], models_file=json_file)
            self.assertEqual(
                [s.alias for s in all_specs], ["opus", "helium-high", "kglm"]
            )

            # Filter subset from models_file by alias.
            filtered = mc.resolve_model_specs(
                ["helium-high,kglm"], models_file=json_file
            )
            self.assertEqual([s.alias for s in filtered], ["helium-high", "kglm"])

            # Line-based text models file.
            txt_file = root / "models.txt"
            txt_file.write_text(
                "# comment\nhel = agy:gemini-helium-medium@medium\noc:org/sonnet@high\n",
                encoding="utf-8",
            )
            txt_specs = mc.resolve_model_specs([], models_file=txt_file)
            self.assertEqual([s.alias for s in txt_specs], ["hel", "oc-sonnet-high"])

            # Saved aw runner profile store.
            store = root / "runner-profiles.json"
            doc = runner_profiles.empty_config()
            doc = runner_profiles.add_profile(
                doc,
                "myoc",
                runner_profiles.LaunchProfile(
                    runner="oc", model="org/my-model", variant="high", agent="build"
                ),
            )
            runner_profiles.save(doc, path=store)
            prof_specs = mc.resolve_model_specs(["myoc"], profile_store=store)
            self.assertEqual(len(prof_specs), 1)
            self.assertEqual(prof_specs[0].host, "oc")
            self.assertEqual(prof_specs[0].model, "org/my-model")
            self.assertEqual(prof_specs[0].level, "high")
            self.assertEqual(prof_specs[0].agent, "build")


class TestModelCompareEndToEnd(unittest.TestCase):
    def test_serial_run_harvests_and_cleans_clones_and_worktrees(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = root / "repo"
            base_sha = _init_repo(repo)
            fake_aw = _write_fake_aw(root / "fake-aw")
            out_root = root / "comparisons"

            rc, stdout, stderr = _run_cli(
                [
                    "run",
                    "--repo",
                    str(repo),
                    "--out",
                    str(out_root),
                    "--aw-bin",
                    str(fake_aw),
                    "--label",
                    "smoke",
                    "--quiet-stream",
                    "-m",
                    "oc-m=oc:org/m1@high",
                    "agy-m=agy:gemini-helium-high@high",
                    "--",
                    "review",
                    "23qup-qot76",
                ]
            )
            self.assertEqual(rc, 0, msg=f"stderr={stderr}\nstdout={stdout}")

            bundles = list(out_root.iterdir())
            self.assertEqual(len(bundles), 1)
            bundle = bundles[0]
            self.assertTrue((bundle / mc.MARKER_NAME).is_file())
            self.assertTrue((bundle / "summary.md").is_file())
            # Zero clones or worktrees left behind.
            self.assertFalse((bundle / mc.WORK_DIR_NAME).exists())

            marker = json.loads((bundle / mc.MARKER_NAME).read_text(encoding="utf-8"))
            self.assertEqual(marker["status"], "ok")
            self.assertEqual(marker["snapshot"]["head_sha"], base_sha)
            self.assertEqual(len(marker["outcomes"]), 2)

            for slug, expected_host in (("oc-m", "oc"), ("agy-m", "agy")):
                mdir = bundle / "models" / slug
                res = json.loads((mdir / "result.json").read_text(encoding="utf-8"))
                self.assertEqual(res["status"], "ok")
                self.assertEqual(len(res["run_ids"]), 1)
                self.assertEqual(len(res["commit_shas"]), 1)
                self.assertTrue((mdir / "changes.diff").is_file())
                self.assertTrue((mdir / "changes.bundle").is_file())
                self.assertTrue((mdir / "console.log").is_file())
                self.assertEqual(len(res["parked_branches"]), 1)
                self.assertTrue(any((mdir / "parked").glob("*.diff")))

                # Verify bundle is valid git bundle against source repo.
                _git(repo, "bundle", "verify", str(mdir / "changes.bundle"))

                # Verify model 2 did NOT see model 1's output (clean snapshot reset).
                state_json = next((mdir / "runs").glob("run-*/state.json"))
                observed = json.loads(state_json.read_text(encoding="utf-8"))
                self.assertEqual(observed["host"], expected_host)
                self.assertFalse(observed["prior_model_file_exists"])

            # Source repository remains clean and unchanged.
            self.assertEqual(_git(repo, "rev-parse", "HEAD"), base_sha)
            self.assertEqual(_git(repo, "status", "--porcelain"), "")

    def test_parallel_jobs_runs_concurrently_and_cleans_up(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = root / "repo"
            _init_repo(repo)
            fake_aw = _write_fake_aw(root / "fake-aw")
            out_root = root / "comparisons"

            rc, stdout, stderr = _run_cli(
                [
                    "run",
                    "--repo",
                    str(repo),
                    "--out",
                    str(out_root),
                    "--aw-bin",
                    str(fake_aw),
                    "-j",
                    "2",
                    "-m",
                    "m1=oc:org/a@high",
                    "m2=agy:helium-a@high",
                    "m3=kiro:glm-5@medium",
                    "--",
                    "run",
                    "SLEEP",
                    "12bab-cac34",
                ]
            )
            self.assertEqual(rc, 0, msg=f"stderr={stderr}\nstdout={stdout}")
            bundle = next(out_root.iterdir())
            self.assertFalse((bundle / mc.WORK_DIR_NAME).exists())
            marker = json.loads((bundle / mc.MARKER_NAME).read_text(encoding="utf-8"))
            self.assertEqual(
                [o["model"]["alias"] for o in marker["outcomes"]], ["m1", "m2", "m3"]
            )
            self.assertTrue(all(o["status"] == "ok" for o in marker["outcomes"]))

    def test_working_tree_snapshots_uncommitted_and_untracked_without_mutating_source(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = root / "repo"
            base_sha = _init_repo(repo)
            fake_aw = _write_fake_aw(root / "fake-aw")

            # Create dirty tracked edit, staged new file, non-ignored untracked file, and ignored file.
            (repo / "base.txt").write_text("modified-working-tree\n", encoding="utf-8")
            (repo / "staged.txt").write_text("staged-new\n", encoding="utf-8")
            _git(repo, "add", "staged.txt")
            (repo / "extra.txt").write_text("untracked-content\n", encoding="utf-8")
            (repo / "ignored.log").write_text("secret-ignored\n", encoding="utf-8")
            status_before = _git(repo, "status", "--porcelain")
            objects_before = sorted(
                p.relative_to(repo / ".git" / "objects")
                for p in (repo / ".git" / "objects").rglob("*")
                if p.is_file()
            )

            # 1) Default (committed HEAD only): none of the dirty/untracked edits appear.
            out1 = root / "out-committed"
            rc, _, err = _run_cli(
                [
                    "run",
                    "--repo",
                    str(repo),
                    "--out",
                    str(out1),
                    "--aw-bin",
                    str(fake_aw),
                    "--quiet-stream",
                    "-m",
                    "m=agy:hel@high",
                    "--",
                    "review",
                    "23qup-qot76",
                ]
            )
            self.assertEqual(rc, 0, msg=err)
            obs1 = json.loads(
                next(out1.glob("*/models/m/runs/run-*/state.json")).read_text(
                    encoding="utf-8"
                )
            )
            self.assertEqual(obs1["base_txt"], "original-base\n")
            self.assertIsNone(obs1["staged_txt"])
            self.assertIsNone(obs1["extra_txt"])
            self.assertFalse(obs1["ignored_log_exists"])

            # 2) --with-uncommitted --exclude-untracked: sees tracked + staged, NOT untracked/ignored.
            out2 = root / "out-uncommitted"
            rc, _, err = _run_cli(
                [
                    "run",
                    "--repo",
                    str(repo),
                    "--out",
                    str(out2),
                    "--aw-bin",
                    str(fake_aw),
                    "--quiet-stream",
                    "--with-uncommitted",
                    "--exclude-untracked",
                    "-m",
                    "m=agy:hel@high",
                    "--",
                    "review",
                    "23qup-qot76",
                ]
            )
            self.assertEqual(rc, 0, msg=err)
            obs2 = json.loads(
                next(out2.glob("*/models/m/runs/run-*/state.json")).read_text(
                    encoding="utf-8"
                )
            )
            self.assertEqual(obs2["base_txt"], "modified-working-tree\n")
            self.assertEqual(obs2["staged_txt"], "staged-new\n")
            self.assertIsNone(obs2["extra_txt"])
            self.assertFalse(obs2["ignored_log_exists"])

            # 3) --with-untracked: sees tracked + staged + non-ignored untracked, still NOT ignored.log.
            out3 = root / "out-untracked"
            rc, _, err = _run_cli(
                [
                    "run",
                    "--repo",
                    str(repo),
                    "--out",
                    str(out3),
                    "--aw-bin",
                    str(fake_aw),
                    "--quiet-stream",
                    "--with-untracked",
                    "-m",
                    "m=agy:hel@high",
                    "--",
                    "review",
                    "23qup-qot76",
                ]
            )
            self.assertEqual(rc, 0, msg=err)
            obs3 = json.loads(
                next(out3.glob("*/models/m/runs/run-*/state.json")).read_text(
                    encoding="utf-8"
                )
            )
            self.assertEqual(obs3["base_txt"], "modified-working-tree\n")
            self.assertEqual(obs3["staged_txt"], "staged-new\n")
            self.assertEqual(obs3["extra_txt"], "untracked-content\n")
            self.assertFalse(obs3["ignored_log_exists"])

            # Model diff contains only model's own commit, NOT the snapshotted dirty edits.
            diff3 = next(out3.glob("*/models/m/changes.diff")).read_text(
                encoding="utf-8"
            )
            self.assertIn("model_output.txt", diff3)
            self.assertNotIn("modified-working-tree", diff3)

            # Source repo HEAD, status, and .git/objects are byte-for-byte untouched!
            self.assertEqual(_git(repo, "rev-parse", "HEAD"), base_sha)
            self.assertEqual(_git(repo, "status", "--porcelain"), status_before)
            objects_after = sorted(
                p.relative_to(repo / ".git" / "objects")
                for p in (repo / ".git" / "objects").rglob("*")
                if p.is_file()
            )
            self.assertEqual(objects_after, objects_before)

    def test_failure_harvests_dirty_diff_and_keep_failed_clones(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = root / "repo"
            _init_repo(repo)
            fake_aw = _write_fake_aw(root / "fake-aw")
            out_root = root / "comparisons"

            rc, _, stderr = _run_cli(
                [
                    "run",
                    "--repo",
                    str(repo),
                    "--out",
                    str(out_root),
                    "--aw-bin",
                    str(fake_aw),
                    "--quiet-stream",
                    "--keep-failed-clones",
                    "-m",
                    "bad=agy:fail-me@high",
                    "good=agy:ok-model@high",
                    "--",
                    "run",
                    "FAIL_MODEL",
                    "12bab-cac34",
                ]
            )
            self.assertEqual(rc, 1, msg=stderr)
            bundle = next(out_root.iterdir())
            # Failed clone kept; successful clone deleted.
            self.assertTrue((bundle / mc.WORK_DIR_NAME / "bad" / "repo").is_dir())
            self.assertFalse((bundle / mc.WORK_DIR_NAME / "good").exists())
            self.assertTrue((bundle / "models" / "bad" / "dirty.diff").is_file())
            self.assertTrue((bundle / "models" / "good" / "changes.diff").is_file())

    def test_refuses_non_repository_records_backend(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = root / "repo"
            _init_repo(repo)
            cfg_dir = repo / ".aw" / "config"
            cfg_dir.mkdir(parents=True, exist_ok=True)
            (cfg_dir / "project.json").write_text(
                json.dumps({"schema_version": 2, "records_backend": "companion"}),
                encoding="utf-8",
            )
            fake_aw = _write_fake_aw(root / "fake-aw")
            rc, _, stderr = _run_cli(
                [
                    "run",
                    "--repo",
                    str(repo),
                    "--out",
                    str(root / "out"),
                    "--aw-bin",
                    str(fake_aw),
                    "-m",
                    "agy:hel@high",
                    "--",
                    "review",
                    "23qup-qot76",
                ]
            )
            self.assertEqual(rc, 2)
            self.assertIn("records_backend", stderr)

    def test_list_and_marker_gated_clean_modes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = root / "repo"
            _init_repo(repo)
            fake_aw = _write_fake_aw(root / "fake-aw")
            out_root = root / "comparisons"

            rc, _, err = _run_cli(
                [
                    "run",
                    "--repo",
                    str(repo),
                    "--out",
                    str(out_root),
                    "--aw-bin",
                    str(fake_aw),
                    "--quiet-stream",
                    "--keep-clones",
                    "-m",
                    "m1=agy:hel@high",
                    "--",
                    "review",
                    "23qup-qot76",
                ]
            )
            self.assertEqual(rc, 0, msg=err)
            bundle = next(out_root.iterdir())
            self.assertTrue((bundle / mc.WORK_DIR_NAME).is_dir())

            # list --json reports the comparison and work dir.
            rc, out, _ = _run_cli(["list", "--out", str(out_root), "--json"])
            self.assertEqual(rc, 0)
            listed = json.loads(out)
            self.assertEqual(len(listed["comparisons"]), 1)
            self.assertTrue(listed["comparisons"][0]["has_work"])

            # clean without --apply is a dry run.
            rc, out, _ = _run_cli(["clean", "--out", str(out_root), "--work-only"])
            self.assertEqual(rc, 0)
            self.assertIn("Dry-run", out)
            self.assertTrue((bundle / mc.WORK_DIR_NAME).is_dir())

            # clean --work-only --apply removes .work/ and preserves results.
            rc, _, _ = _run_cli(
                ["clean", "--out", str(out_root), "--work-only", "--apply"]
            )
            self.assertEqual(rc, 0)
            self.assertFalse((bundle / mc.WORK_DIR_NAME).exists())
            self.assertTrue((bundle / "summary.md").is_file())

            # clean --strip-sessions --apply removes bulk session dirs but keeps state.json/outcomes.
            run_dir = next((bundle / "models" / "m1" / "runs").glob("run-*"))
            self.assertTrue((run_dir / "sessions").is_dir())
            rc, _, _ = _run_cli(
                ["clean", "--out", str(out_root), "--strip-sessions", "--apply"]
            )
            self.assertEqual(rc, 0)
            self.assertFalse((run_dir / "sessions").exists())
            self.assertFalse((run_dir / "agent-user-config").exists())
            self.assertFalse((run_dir / "agent-aw-home").exists())
            self.assertTrue((run_dir / "state.json").is_file())
            self.assertTrue((run_dir / "outcomes" / "01-item.json").is_file())
            marker = json.loads((bundle / mc.MARKER_NAME).read_text(encoding="utf-8"))
            self.assertTrue(marker.get("sessions_stripped"))

            # Marker safety invariant: refuses to delete a non-bundle directory!
            unrelated = root / "precious-dir"
            unrelated.mkdir()
            (unrelated / "keep.txt").write_text("important\n", encoding="utf-8")
            rc, _, stderr = _run_cli(["clean", str(unrelated), "--apply"])
            self.assertEqual(rc, 2)
            self.assertIn(mc.MARKER_NAME, stderr)
            self.assertTrue((unrelated / "keep.txt").is_file())

            # clean --all --apply removes the bundle.
            rc, _, _ = _run_cli(["clean", "--out", str(out_root), "--all", "--apply"])
            self.assertEqual(rc, 0)
            self.assertFalse(bundle.exists())

    def test_dry_run_prints_plan_without_writing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = root / "repo"
            _init_repo(repo)
            fake_aw = _write_fake_aw(root / "fake-aw")
            out_root = root / "comparisons"

            rc, out, stderr = _run_cli(
                [
                    "run",
                    "--repo",
                    str(repo),
                    "--out",
                    str(out_root),
                    "--aw-bin",
                    str(fake_aw),
                    "--dry-run",
                    "--json",
                    "-j",
                    "2",
                    "-m",
                    "oc:org/opus@high",
                    "agy:gemini-helium-high@high",
                    "--",
                    "review",
                    "23qup-qot76",
                ]
            )
            self.assertEqual(rc, 0, msg=stderr)
            payload = json.loads(out)
            self.assertTrue(payload["dry_run"])
            self.assertEqual(payload["jobs"], 2)
            self.assertEqual(len(payload["models"]), 2)
            self.assertFalse(out_root.exists())

    def test_works_from_linked_worktree_and_refuses_rev_with_dirty_flags(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = root / "repo"
            first_sha = _init_repo(repo)
            (repo / "second.txt").write_text("second\n", encoding="utf-8")
            _git(repo, "add", "second.txt")
            _git(repo, "commit", "-m", "second commit")

            wt = root / "linked-wt"
            _git(repo, "worktree", "add", "-b", "wt-branch", str(wt), "HEAD")
            (wt / "base.txt").write_text("wt-edited\n", encoding="utf-8")
            (wt / "extra.txt").write_text("wt-untracked\n", encoding="utf-8")
            fake_aw = _write_fake_aw(root / "fake-aw")
            out_root = root / "comparisons"

            # Refuses --rev pointing at non-HEAD commit when --with-uncommitted is set.
            rc, _, stderr = _run_cli(
                [
                    "run",
                    "--repo",
                    str(wt),
                    "--out",
                    str(out_root),
                    "--aw-bin",
                    str(fake_aw),
                    "--rev",
                    first_sha,
                    "--with-uncommitted",
                    "-m",
                    "m=agy:hel@high",
                    "--",
                    "review",
                    "23qup-qot76",
                ]
            )
            self.assertEqual(rc, 2)
            self.assertIn("--rev", stderr)

            # Succeeds from linked worktree with --with-untracked.
            rc, _, stderr = _run_cli(
                [
                    "run",
                    "--repo",
                    str(wt),
                    "--out",
                    str(out_root),
                    "--aw-bin",
                    str(fake_aw),
                    "--quiet-stream",
                    "--with-untracked",
                    "-m",
                    "m=agy:hel@high",
                    "--",
                    "review",
                    "23qup-qot76",
                ]
            )
            self.assertEqual(rc, 0, msg=stderr)
            obs = json.loads(
                next(out_root.glob("*/models/m/runs/run-*/state.json")).read_text(
                    encoding="utf-8"
                )
            )
            self.assertEqual(obs["base_txt"], "wt-edited\n")
            self.assertEqual(obs["extra_txt"], "wt-untracked\n")


class TestModelCompareBugRegressions(unittest.TestCase):
    """Behavioral regression tests for findings B-01 through B-10."""

    def test_b01_out_inside_non_ignored_repo_subdir_excluded_from_snapshot(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = root / "repo"
            _init_repo(repo)
            (repo / "keep-me.txt").write_text("ordinary-untracked\n", encoding="utf-8")
            # Symlinked repo path to verify symlink resolution of source_repo and exclude_roots.
            repo_link = root / "repo-link"
            try:
                os.symlink(repo, repo_link, target_is_directory=True)
                target_repo = repo_link
            except (OSError, NotImplementedError):
                target_repo = repo
            non_ignored_out = target_repo / "my-comparisons"
            fake_aw = _write_fake_aw(root / "fake-aw")

            rc, _, stderr = _run_cli(
                [
                    "run",
                    "--repo",
                    str(target_repo),
                    "--out",
                    str(non_ignored_out),
                    "--aw-bin",
                    str(fake_aw),
                    "--quiet-stream",
                    "--with-untracked",
                    "-m",
                    "m=agy:hel@high",
                    "--",
                    "review",
                    "23qup-qot76",
                ]
            )
            self.assertEqual(rc, 0, msg=stderr)
            bundle = next((repo / "my-comparisons").iterdir())
            marker = json.loads((bundle / mc.MARKER_NAME).read_text(encoding="utf-8"))
            captured = marker["snapshot"]["captured_untracked_paths"]
            self.assertIn("keep-me.txt", captured)
            self.assertEqual(
                [p for p in captured if p.startswith("my-comparisons/")],
                [],
            )

    def test_b02_check_records_backend_safe_fails_closed_on_bad_config(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = root / "repo"
            _init_repo(repo)
            cfg = repo / ".aw" / "config" / "project.json"
            fake_aw = _write_fake_aw(root / "fake-aw")

            # Unsupported schema_version with companion backend must fail closed.
            cfg.write_text(
                json.dumps({"schema_version": 99, "records_backend": "companion"}),
                encoding="utf-8",
            )
            with self.assertRaises(mc.CompareError):
                mc.check_records_backend_safe(repo)
            rc, _, stderr = _run_cli(
                [
                    "run",
                    "--repo",
                    str(repo),
                    "--out",
                    str(root / "out"),
                    "--aw-bin",
                    str(fake_aw),
                    "-m",
                    "agy:hel@high",
                    "--",
                    "review",
                    "23qup-qot76",
                ]
            )
            self.assertEqual(rc, 2)
            self.assertIn("project context", stderr.lower())

            # Malformed JSON config must also fail closed.
            cfg.write_text("{not valid json", encoding="utf-8")
            with self.assertRaises(mc.CompareError):
                mc.check_records_backend_safe(repo)

    def test_b03_host_aware_agent_flags_and_conflicting_runner_flags(self) -> None:
        oc_spec = mc.ModelSpec(
            alias="oc-a", host="oc", model="org/m1", level="high", agent="build"
        )
        kiro_spec = mc.ModelSpec(
            alias="kiro-a", host="kiro", model="glm-5", level="medium", agent="dev"
        )
        agy_spec = mc.ModelSpec(
            alias="agy-a", host="agy", model="helium", level="high", agent="build"
        )
        codex_spec = mc.ModelSpec(
            alias="codex-a", host="codex", model="gpt-5.4", level="low", agent="build"
        )

        # prompt subcommand: --oc-agent for oc, --kiro-agent for kiro, CompareError for agy/codex.
        self.assertEqual(
            mc.build_model_command(oc_spec, ["prompt", "hi"], aw_bin="aw", label="lbl"),
            [
                "aw",
                "oc",
                "prompt",
                "hi",
                "--model",
                "org/m1",
                "--variant",
                "high",
                "--oc-agent",
                "build",
            ],
        )
        self.assertEqual(
            mc.build_model_command(
                kiro_spec, ["prompt", "--", "-text"], aw_bin="aw", label="lbl"
            ),
            [
                "aw",
                "kiro",
                "prompt",
                "--model",
                "glm-5",
                "--effort",
                "medium",
                "--kiro-agent",
                "dev",
                "--",
                "-text",
            ],
        )
        with self.assertRaises(mc.CompareError):
            mc.build_model_command(agy_spec, ["prompt", "hi"], aw_bin="aw")
        with self.assertRaises(mc.CompareError):
            mc.build_model_command(codex_spec, ["prompt", "hi"], aw_bin="aw")

        # Queue-driver subcommands: --agent only when host supports_agent.
        for subcmd in ("run", "runipd", "review"):
            oc_cmd = mc.build_model_command(oc_spec, [subcmd, "all"], aw_bin="aw")
            self.assertIn("--agent", oc_cmd)
            self.assertEqual(oc_cmd[oc_cmd.index("--agent") + 1], "build")
            kiro_cmd = mc.build_model_command(kiro_spec, [subcmd, "all"], aw_bin="aw")
            self.assertIn("--agent", kiro_cmd)
            self.assertEqual(kiro_cmd[kiro_cmd.index("--agent") + 1], "dev")
            with self.assertRaises(mc.CompareError):
                mc.build_model_command(agy_spec, [subcmd, "all"], aw_bin="aw")
            with self.assertRaises(mc.CompareError):
                mc.build_model_command(codex_spec, [subcmd, "all"], aw_bin="aw")

        # Unsupported subcommands fail closed when spec.agent is set.
        for unsupported in ("resume", "status", "integrate", "report"):
            with self.assertRaises(mc.CompareError):
                mc.build_model_command(oc_spec, [unsupported, "run-1"], aw_bin="aw")

        # validate_runner_args rejects --agent, --oc-agent, and --kiro-agent before `--`.
        for bad_args in (
            ["run", "all", "--agent", "build"],
            ["review", "23qup-qot76", "--agent=build"],
            ["prompt", "--oc-agent", "build", "hi"],
            ["prompt", "--oc-agent=build", "hi"],
            ["prompt", "--kiro-agent", "dev", "hi"],
            ["prompt", "--kiro-agent=dev", "hi"],
        ):
            with self.assertRaises(mc.CompareError):
                mc.validate_runner_args(bad_args)

        # Flags after inner `--` are literal payload, not runner flags.
        self.assertEqual(
            mc.validate_runner_args(["prompt", "--", "--agent", "literal"]),
            ["prompt", "--", "--agent", "literal"],
        )

    def test_b04_run_json_stdout_is_strictly_valid_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = root / "repo"
            _init_repo(repo)
            fake_aw = _write_fake_aw(root / "fake-aw")
            out_root = root / "comparisons"

            # Omit --quiet-stream intentionally: --json must suppress console streaming on stdout.
            rc, stdout, stderr = _run_cli(
                [
                    "run",
                    "--repo",
                    str(repo),
                    "--out",
                    str(out_root),
                    "--aw-bin",
                    str(fake_aw),
                    "--json",
                    "-m",
                    "m1=agy:hel@high",
                    "--",
                    "review",
                    "23qup-qot76",
                ]
            )
            self.assertEqual(rc, 0, msg=f"stderr={stderr}\nstdout={stdout}")
            parsed = json.loads(stdout)
            self.assertEqual(parsed["status"], "ok")
            self.assertEqual(len(parsed["outcomes"]), 1)
            self.assertIn("Comparison:", stderr)
            self.assertIn("[1/1] OK", stderr)

    def test_b05_non_branch_tagged_rev_snapshots_and_runs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = root / "repo"
            _init_repo(repo)
            _git(repo, "checkout", "-b", "temp-tag-branch")
            (repo / "base.txt").write_text(
                "from-tagged-only-commit\n", encoding="utf-8"
            )
            _git(repo, "add", "base.txt")
            _git(repo, "commit", "-m", "tagged commit")
            tagged_sha = _git(repo, "rev-parse", "HEAD")
            _git(repo, "tag", "v0.1")
            _git(repo, "checkout", "main")
            _git(repo, "branch", "-D", "temp-tag-branch")

            fake_aw = _write_fake_aw(root / "fake-aw")
            out_root = root / "comparisons"
            rc, _, stderr = _run_cli(
                [
                    "run",
                    "--repo",
                    str(repo),
                    "--out",
                    str(out_root),
                    "--aw-bin",
                    str(fake_aw),
                    "--quiet-stream",
                    "--rev",
                    "v0.1",
                    "-m",
                    "m=agy:hel@high",
                    "--",
                    "review",
                    "23qup-qot76",
                ]
            )
            self.assertEqual(rc, 0, msg=stderr)
            bundle = next(out_root.iterdir())
            marker = json.loads((bundle / mc.MARKER_NAME).read_text(encoding="utf-8"))
            self.assertEqual(marker["snapshot"]["head_sha"], tagged_sha)
            obs = json.loads(
                next(
                    (bundle / "models" / "m" / "runs").glob("run-*/state.json")
                ).read_text(encoding="utf-8")
            )
            self.assertEqual(obs["base_txt"], "from-tagged-only-commit\n")

    def test_b06_allocate_compare_dir_atomic_exhaustion_and_label_sync(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            alloc_root = root / "alloc"

            # Concurrent allocation yields distinct directories with no collisions.
            results: list[str] = []
            lock = threading.Lock()

            def _worker() -> None:
                cid, cdir = mc.allocate_compare_dir(alloc_root, "cmp")
                self.assertTrue(cdir.is_dir())
                with lock:
                    results.append(cid)

            threads = [threading.Thread(target=_worker) for _ in range(10)]
            for t in threads:
                t.start()
            for t in threads:
                t.join()
            self.assertEqual(len(set(results)), 10)

            # Fill remaining slots through 99, then verify 100th raises CompareError.
            while len(results) < 99:
                cid, _ = mc.allocate_compare_dir(alloc_root, "cmp")
                results.append(cid)
            self.assertEqual(len(set(results)), 99)
            with self.assertRaises(mc.CompareError):
                mc.allocate_compare_dir(alloc_root, "cmp")

            # Collision-suffixed run passes the allocated compare_id as --label.
            repo = root / "repo"
            _init_repo(repo)
            fake_aw = _write_fake_aw(root / "fake-aw")
            out_root = root / "comparisons"
            fixed_dt = datetime(2026, 12, 18, 12, 0, 0, tzinfo=timezone.utc)
            base_id = "compare-20261218T120000Z-review"

            # Dry run creates nothing even when base_id doesn't exist yet.
            with mock.patch.object(mc, "_utc_now", return_value=fixed_dt):
                rc, _, stderr = _run_cli(
                    [
                        "run",
                        "--repo",
                        str(repo),
                        "--out",
                        str(out_root),
                        "--aw-bin",
                        str(fake_aw),
                        "--dry-run",
                        "-m",
                        "m=agy:hel@high",
                        "--",
                        "review",
                        "23qup-qot76",
                    ]
                )
            self.assertEqual(rc, 0, msg=stderr)
            self.assertFalse(out_root.exists())

            # Pre-create base_id so the real run allocates base_id-2.
            (out_root / base_id).mkdir(parents=True)
            with mock.patch.object(mc, "_utc_now", return_value=fixed_dt):
                rc, _, stderr = _run_cli(
                    [
                        "run",
                        "--repo",
                        str(repo),
                        "--out",
                        str(out_root),
                        "--aw-bin",
                        str(fake_aw),
                        "--quiet-stream",
                        "-m",
                        "m=agy:hel@high",
                        "--",
                        "review",
                        "23qup-qot76",
                    ]
                )
            self.assertEqual(rc, 0, msg=stderr)
            allocated_id = f"{base_id}-2"
            allocated_bundle = out_root / allocated_id
            self.assertTrue(allocated_bundle.is_dir())
            obs = json.loads(
                next(
                    (allocated_bundle / "models" / "m" / "runs").glob(
                        "run-*/state.json"
                    )
                ).read_text(encoding="utf-8")
            )
            self.assertIn("--label", obs["argv"])
            self.assertEqual(
                obs["argv"][obs["argv"].index("--label") + 1], allocated_id
            )

    def test_b07_rev_validation_before_dry_run_and_snapshot_failure_cleanup(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = root / "repo"
            first_sha = _init_repo(repo)
            (repo / "second.txt").write_text("2\n", encoding="utf-8")
            _git(repo, "add", "second.txt")
            _git(repo, "commit", "-m", "second")
            fake_aw = _write_fake_aw(root / "fake-aw")
            out_root = root / "comparisons"

            # Invalid --rev fails in --dry-run without creating out_root.
            rc, _, _ = _run_cli(
                [
                    "run",
                    "--repo",
                    str(repo),
                    "--out",
                    str(out_root),
                    "--aw-bin",
                    str(fake_aw),
                    "--dry-run",
                    "--rev",
                    "no-such-revision",
                    "-m",
                    "m=agy:hel@high",
                    "--",
                    "review",
                    "23qup-qot76",
                ]
            )
            self.assertEqual(rc, 2)
            self.assertFalse(out_root.exists())

            # --rev <old> --with-uncommitted fails in --dry-run AND real run with no orphan dirs.
            for extra in (["--dry-run"], []):
                rc, _, stderr = _run_cli(
                    [
                        "run",
                        "--repo",
                        str(repo),
                        "--out",
                        str(out_root),
                        "--aw-bin",
                        str(fake_aw),
                        *extra,
                        "--rev",
                        first_sha,
                        "--with-uncommitted",
                        "-m",
                        "m=agy:hel@high",
                        "--",
                        "review",
                        "23qup-qot76",
                    ]
                )
                self.assertEqual(rc, 2, msg=stderr)
                self.assertFalse(out_root.exists())

            # Snapshot failure during real run removes .work/ and unstarted compare_dir.
            def _boom(
                _source_repo: Path, snapshot_git: Path, **_kwargs: object
            ) -> mc.SnapshotInfo:
                snapshot_git.mkdir(parents=True, exist_ok=True)
                (snapshot_git / "partial").write_text("x", encoding="utf-8")
                raise mc.CompareError("simulated snapshot failure")

            with mock.patch.object(
                mc, "create_point_in_time_snapshot", side_effect=_boom
            ):
                rc, _, stderr = _run_cli(
                    [
                        "run",
                        "--repo",
                        str(repo),
                        "--out",
                        str(out_root),
                        "--aw-bin",
                        str(fake_aw),
                        "-m",
                        "m=agy:hel@high",
                        "--",
                        "review",
                        "23qup-qot76",
                    ]
                )
            self.assertEqual(rc, 2)
            self.assertIn("simulated snapshot failure", stderr)
            remaining = list(out_root.iterdir()) if out_root.exists() else []
            self.assertEqual(remaining, [])

    def test_b08_clean_older_than_explicit_targets_and_validation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = root / "repo"
            _init_repo(repo)
            fake_aw = _write_fake_aw(root / "fake-aw")
            out_root = root / "comparisons"

            rc, _, stderr = _run_cli(
                [
                    "run",
                    "--repo",
                    str(repo),
                    "--out",
                    str(out_root),
                    "--aw-bin",
                    str(fake_aw),
                    "--quiet-stream",
                    "-m",
                    "m=agy:hel@high",
                    "--",
                    "review",
                    "23qup-qot76",
                ]
            )
            self.assertEqual(rc, 0, msg=stderr)
            bundle = next(out_root.iterdir())

            # Explicit target younger than --older-than 999 selects 0 items.
            rc, out, stderr = _run_cli(
                [
                    "clean",
                    bundle.name,
                    "--out",
                    str(out_root),
                    "--older-than",
                    "999",
                    "--json",
                ]
            )
            self.assertEqual(rc, 0, msg=stderr)
            payload = json.loads(out)
            self.assertEqual(payload["action_count"], 0)
            self.assertTrue(bundle.is_dir())

            # Backdated explicit target older than cutoff IS selected and removed.
            marker_path = bundle / mc.MARKER_NAME
            marker_data = json.loads(marker_path.read_text(encoding="utf-8"))
            old_ts = (datetime.now(timezone.utc) - timedelta(days=30)).strftime(
                "%Y-%m-%dT%H:%M:%SZ"
            )
            marker_data["created_at"] = old_ts
            marker_path.write_text(json.dumps(marker_data, indent=2), encoding="utf-8")

            rc, out, stderr = _run_cli(
                [
                    "clean",
                    bundle.name,
                    "--out",
                    str(out_root),
                    "--older-than",
                    "14",
                    "--apply",
                    "--json",
                ]
            )
            self.assertEqual(rc, 0, msg=stderr)
            self.assertEqual(json.loads(out)["action_count"], 1)
            self.assertFalse(bundle.exists())

            # Reject negative, nan, inf, -inf, and timedelta/date-overflowing values.
            for bad in ("-1", "nan", "inf", "-inf", "1e20", "10000000"):
                rc, _, stderr = _run_cli(
                    ["clean", "--out", str(out_root), f"--older-than={bad}"]
                )
                self.assertEqual(rc, 2, msg=f"expected exit 2 for --older-than={bad}")
                self.assertIn("--older-than", stderr)

            rc, _, stderr = _run_cli(
                ["clean", "--out", str(out_root), "--older-than", "-1"]
            )
            self.assertEqual(rc, 2)
            self.assertIn("--older-than", stderr)

            with self.assertRaises(mc.CompareError):
                mc._resolve_clean_targets(
                    out_root, [], clean_all=False, older_than_days=-0.5
                )

    def test_b09_streaming_stringio_fallback_preserves_split_utf8(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = root / "repo"
            _init_repo(repo)
            out_root = root / "comparisons"

            # Fake aw that emits a 4-byte UTF-8 character straddling the 4096-byte chunk boundary.
            utf8_aw = make_fake_executable(
                root / "utf8-aw",
                textwrap.dedent(
                    """\
                    import sys
                    payload = (b"a" * 4094) + "🚀".encode("utf-8") + b"-done\\n"
                    sys.stdout.buffer.write(payload)
                    sys.stdout.buffer.flush()
                    """
                ),
            )

            # _run_cli redirects sys.stdout to io.StringIO (no .buffer); omit --quiet-stream.
            rc, stdout, stderr = _run_cli(
                [
                    "run",
                    "--repo",
                    str(repo),
                    "--out",
                    str(out_root),
                    "--aw-bin",
                    str(utf8_aw),
                    "-m",
                    "m=agy:hel@high",
                    "--",
                    "review",
                    "23qup-qot76",
                ]
            )
            self.assertEqual(rc, 0, msg=stderr)
            self.assertIn("🚀-done", stdout)
            bundle = next(out_root.iterdir())
            console_text = (bundle / "models" / "m" / "console.log").read_text(
                encoding="utf-8"
            )
            self.assertIn("🚀-done", console_text)

    @unittest.skipIf(
        os.name == "nt" or not hasattr(signal, "SIGTERM"),
        "POSIX SIGTERM signal delivery required",
    )
    def test_b09_sigterm_terminates_child_and_cleans_work_dir(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = root / "repo"
            _init_repo(repo)
            out_root = root / "comparisons"
            pid_file = root / "child.pid"

            slow_aw = make_fake_executable(
                root / "slow-aw",
                textwrap.dedent(
                    f"""\
                    import os
                    from pathlib import Path
                    import subprocess
                    import time

                    cwd = Path.cwd()
                    wt = cwd / ".aw" / "worktrees" / "sigterm-lane"
                    wt.parent.mkdir(parents=True, exist_ok=True)
                    subprocess.run(
                        ["git", "worktree", "add", "-b", "sigterm-lane", str(wt), "HEAD"],
                        cwd=cwd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                    )
                    Path({str(pid_file)!r}).write_text(str(os.getpid()), encoding="utf-8")
                    time.sleep(30)
                    """
                ),
            )

            proc = subprocess.Popen(
                [
                    sys.executable,
                    "-m",
                    "agent_workflows.model_compare",
                    "run",
                    "--repo",
                    str(repo),
                    "--out",
                    str(out_root),
                    "--aw-bin",
                    str(slow_aw),
                    "--quiet-stream",
                    "-m",
                    "m=agy:hel@high",
                    "--",
                    "review",
                    "23qup-qot76",
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            try:
                deadline = time.monotonic() + 10.0
                while not pid_file.exists() and time.monotonic() < deadline:
                    if proc.poll() is not None:
                        break
                    time.sleep(0.05)
                if not pid_file.exists():
                    err_text = (
                        proc.stderr.read()
                        if (proc.stderr is not None and proc.poll() is not None)
                        else ""
                    )
                    self.fail(
                        f"child did not start; rc={proc.poll()} stderr={err_text}"
                    )
                child_pid = int(pid_file.read_text(encoding="utf-8").strip())
                proc.send_signal(signal.SIGTERM)
                stdout, stderr = proc.communicate(timeout=15)
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait(timeout=5)

            self.assertEqual(
                proc.returncode, 130, msg=f"stderr={stderr}\nstdout={stdout}"
            )
            # Child process must have been terminated.
            with self.assertRaises(ProcessLookupError):
                os.kill(child_pid, 0)

            bundle = next(out_root.iterdir())
            self.assertFalse((bundle / mc.WORK_DIR_NAME).exists())
            marker = json.loads((bundle / mc.MARKER_NAME).read_text(encoding="utf-8"))
            self.assertEqual(marker["status"], "interrupted")

    def test_b10_dirty_untracked_symlink_safety_parked_dedup_and_saved_bytes(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = root / "repo"
            _init_repo(repo)
            out_root = root / "comparisons"

            secret_file = root / "outside-secret.txt"
            secret_file.write_text("TOP-SECRET-OUTSIDE\n", encoding="utf-8")
            secret_dir = root / "outside-dir"
            secret_dir.mkdir()
            (secret_dir / "nested.txt").write_text("SECRET-DIR\n", encoding="utf-8")

            symlinks_marker = root / "symlinks_created.txt"
            crash_aw = make_fake_executable(
                root / "crash-aw",
                textwrap.dedent(
                    f"""\
                    import os
                    from pathlib import Path
                    import subprocess
                    import sys

                    cwd = Path.cwd()
                    # Create two long parked branches sharing a >64-char prefix, plus literal -2 collision.
                    prefix = "aw/parked/" + ("long-shared-prefix-" * 4)
                    parked_names = [
                        prefix + "alpha",
                        prefix + "beta",
                        "aw/parked/item",
                        "aw/parked/item-2",
                        "aw/parked/item!",
                    ]
                    for idx, bname in enumerate(parked_names):
                        subprocess.run(
                            ["git", "checkout", "-b", bname, "comparison"],
                            cwd=cwd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                        )
                        fname = f"parked_{{idx}}.txt"
                        (cwd / fname).write_text(f"branch {{bname}}\\n", encoding="utf-8")
                        subprocess.run(["git", "add", fname], cwd=cwd, check=True)
                        subprocess.run(
                            ["git", "-c", "user.name=T", "-c", "user.email=t@e.invalid", "commit", "-m", f"p{{idx}}"],
                            cwd=cwd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                        )
                    subprocess.run(
                        ["git", "checkout", "comparison"],
                        cwd=cwd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                    )

                    # Create untracked files: one real file, one internal symlink, two external symlinks.
                    notes = cwd / "crash_notes" / "partial.txt"
                    notes.parent.mkdir(parents=True, exist_ok=True)
                    notes.write_text("untracked crash output\\n", encoding="utf-8")
                    try:
                        os.symlink("base.txt", cwd / "internal_link")
                        os.symlink({str(secret_file)!r}, cwd / "escape_link")
                        os.symlink({str(secret_dir)!r}, cwd / "escape_dir", target_is_directory=True)
                        Path({str(symlinks_marker)!r}).write_text("yes", encoding="utf-8")
                    except (OSError, NotImplementedError):
                        pass
                    sys.exit(4)
                    """
                ),
            )

            rc, _, stderr = _run_cli(
                [
                    "run",
                    "--repo",
                    str(repo),
                    "--out",
                    str(out_root),
                    "--aw-bin",
                    str(crash_aw),
                    "--quiet-stream",
                    "--keep-failed-clones",
                    "-m",
                    "m=agy:hel@high",
                    "--",
                    "run",
                    "12bab-cac34",
                ]
            )
            self.assertEqual(rc, 1, msg=stderr)
            bundle = next(out_root.iterdir())
            mdir = bundle / "models" / "m"
            res = json.loads((mdir / "result.json").read_text(encoding="utf-8"))

            # has_dirty_diff remains strictly for tracked dirty.diff.
            self.assertFalse(res["has_dirty_diff"])
            self.assertFalse((mdir / "dirty.diff").exists())

            # Dirty untracked harvesting + symlink non-exfiltration.
            self.assertIn("crash_notes/partial.txt", res["dirty_untracked_files"])
            self.assertNotIn("escape_link", res["dirty_untracked_files"])
            self.assertNotIn("escape_dir", res["dirty_untracked_files"])
            dirty_manifest = json.loads(
                (mdir / "dirty-untracked.json").read_text(encoding="utf-8")
            )
            self.assertEqual(dirty_manifest, res["dirty_untracked_files"])
            self.assertEqual(
                (mdir / "dirty-untracked" / "crash_notes" / "partial.txt").read_text(
                    encoding="utf-8"
                ),
                "untracked crash output\n",
            )
            if symlinks_marker.exists():
                self.assertIn("internal_link", res["dirty_untracked_files"])
                self.assertTrue(
                    (mdir / "dirty-untracked" / "internal_link").is_symlink()
                )
                self.assertFalse((mdir / "dirty-untracked" / "escape_link").exists())
                self.assertFalse(
                    (mdir / "dirty-untracked" / "escape_link").is_symlink()
                )
                self.assertFalse((mdir / "dirty-untracked" / "escape_dir").exists())
                self.assertFalse((mdir / "dirty-untracked" / "escape_dir").is_symlink())

            # All 5 parked branches produce 5 distinct .diff files without overwriting.
            parked_diffs = sorted((mdir / "parked").glob("*.diff"))
            self.assertEqual(len(parked_diffs), 5)
            combined_parked = "\n".join(
                p.read_text(encoding="utf-8") for p in parked_diffs
            )
            self.assertIn("alpha", combined_parked)
            self.assertIn("beta", combined_parked)
            self.assertIn("parked_2.txt", combined_parked)
            self.assertIn("parked_3.txt", combined_parked)
            self.assertIn("parked_4.txt", combined_parked)

            # saved_bytes matches exact dir_size_bytes(model_out_dir) even after clone_kept update.
            self.assertGreater(res["saved_bytes"], 0)
            self.assertEqual(res["saved_bytes"], mc.dir_size_bytes(mdir))
            self.assertIsNotNone(res["clone_kept"])

            # Missing clone_dir write path (cancelled / failed before clone creation) also matches exact saved_bytes.
            missing_out = root / "missing-clone-out"
            dummy_spec = mc.ModelSpec(
                alias="m-miss", host="agy", model="hel", slug="m-miss"
            )
            dummy_snap = mc.SnapshotInfo(
                source_repo=repo,
                source_branch="main",
                head_sha="0" * 40,
                snapshot_sha="0" * 40,
                with_uncommitted=False,
                with_untracked=False,
            )
            stopped = threading.Event()
            stopped.set()
            mc._execute_one_model(
                index=1,
                total=1,
                spec=dummy_spec,
                command=["aw", "agy", "review", "23qup-qot76"],
                snapshot=dummy_snap,
                snapshot_git=root / "no-snap.git",
                work_dir=root / "no-work",
                models_out_root=missing_out,
                stream_to_console=False,
                keep_clones=False,
                keep_failed_clones=False,
                stop_event=stopped,
                print_lock=threading.Lock(),
                progress_stream=io.StringIO(),
            )
            miss_dir = missing_out / "m-miss"
            miss_res = json.loads(
                (miss_dir / "result.json").read_text(encoding="utf-8")
            )
            self.assertGreater(miss_res["saved_bytes"], 0)
            self.assertEqual(miss_res["saved_bytes"], mc.dir_size_bytes(miss_dir))


if __name__ == "__main__":
    unittest.main()
