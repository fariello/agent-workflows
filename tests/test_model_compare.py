"""Behavioral tests for `aw-model-compare` (`agent_workflows.model_compare`)."""

from __future__ import annotations

import io
import json
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import textwrap
import unittest
from contextlib import redirect_stderr, redirect_stdout

from agent_workflows import model_compare as mc
from agent_workflows import runner_profiles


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
    """Create an executable stub `aw` that simulates a real runner inside a clone."""
    body = textwrap.dedent(
        f"""\
        #!{sys.executable}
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
            print(f"SAFETY FAIL: remotes present: {{remotes}}", file=sys.stderr)
            sys.exit(99)

        # Record observed snapshot files and argv into the run dir.
        safe_model = model.replace("/", "_").replace(":", "_")
        run_id = f"run-20261218T000000Z-{{host}}-{{safe_model}}"
        run_dir = cwd / ".aw" / "records" / "runs" / run_id
        (run_dir / "sessions").mkdir(parents=True, exist_ok=True)
        (run_dir / "outcomes").mkdir(parents=True, exist_ok=True)
        (run_dir / "agent-user-config").mkdir(parents=True, exist_ok=True)
        (run_dir / "agent-aw-home").mkdir(parents=True, exist_ok=True)

        observed = {{
            "host": host,
            "model": model,
            "level": level,
            "argv": argv,
            "base_txt": (cwd / "base.txt").read_text(encoding="utf-8") if (cwd / "base.txt").exists() else None,
            "staged_txt": (cwd / "staged.txt").read_text(encoding="utf-8") if (cwd / "staged.txt").exists() else None,
            "extra_txt": (cwd / "extra.txt").read_text(encoding="utf-8") if (cwd / "extra.txt").exists() else None,
            "ignored_log_exists": (cwd / "ignored.log").exists(),
            "prior_model_file_exists": (cwd / "model_output.txt").exists(),
        }}
        (run_dir / "state.json").write_text(json.dumps(observed, indent=2), encoding="utf-8")
        (run_dir / "outcomes" / "01-item.json").write_text(json.dumps({{"model": model}}), encoding="utf-8")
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
            ["git", "worktree", "add", "-b", f"lane-{{safe_model}}", str(wt_path), "HEAD"],
            cwd=cwd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )

        # Simulate a parked branch.
        subprocess.run(
            ["git", "checkout", "-b", f"aw/parked/{{safe_model}}"],
            cwd=cwd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        (cwd / "parked_note.txt").write_text(f"parked from {{model}}\\n", encoding="utf-8")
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
        (cwd / "model_output.txt").write_text(f"output from {{host}}:{{model}} ({{level}})\\n", encoding="utf-8")
        subprocess.run(["git", "add", "model_output.txt"], cwd=cwd, check=True)
        subprocess.run(
            ["git", "-c", "user.name=T", "-c", "user.email=t@e.invalid", "commit", "-m", f"work by {{model}}"],
            cwd=cwd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        print(f"fake-aw completed {{host}} {{model}} {{level}}")
        """
    )
    script_path.write_text(body, encoding="utf-8")
    script_path.chmod(
        script_path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH
    )
    return script_path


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


if __name__ == "__main__":
    unittest.main()
