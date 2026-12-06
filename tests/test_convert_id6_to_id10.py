"""Behavioral tests for standalone tools/migrations/convert_id6_to_id10.py."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT = REPO_ROOT / "tools" / "migrations" / "convert_id6_to_id10.py"


def _run_git(repo: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        capture_output=True,
        text=True,
    )


def _init_sample_repo(tmp: Path) -> Path:
    repo = tmp / "sample"
    repo.mkdir()
    _run_git(repo, "init", "-b", "main")
    _run_git(repo, "config", "user.email", "test@example.com")
    _run_git(repo, "config", "user.name", "Test User")

    (repo / ".aw" / "config").mkdir(parents=True)
    (repo / ".aw" / "records" / "meta").mkdir(parents=True)
    (repo / ".aw" / "records" / "specs" / "approved").mkdir(parents=True)
    (repo / ".aw" / "records" / "plans" / "pending").mkdir(parents=True)
    (repo / ".aw" / "records" / "reviews").mkdir(parents=True)
    (repo / "src").mkdir(parents=True)

    (repo / ".aw" / "config" / "project.json").write_text(
        json.dumps({"schema_version": 2, "metadata_schema": 2}, indent=2) + "\n",
        encoding="utf-8",
    )

    spec_id = "ab12cd"
    plan_id = "ef34gh"
    existing_id10 = "43bim-tox82"

    (repo / ".aw" / "records" / "meta" / f"{spec_id}.jsonl").write_text(
        json.dumps({"seq": 0, "op": "checkpoint", "id": spec_id, "type": "spec"})
        + "\n",
        encoding="utf-8",
    )
    (repo / ".aw" / "records" / "meta" / f"{plan_id}.jsonl").write_text(
        json.dumps(
            {
                "seq": 0,
                "op": "checkpoint",
                "id": plan_id,
                "type": "ipd",
                "from_spec": spec_id,
            }
        )
        + "\n",
        encoding="utf-8",
    )
    (repo / ".aw" / "records" / "meta" / f"{existing_id10}.jsonl").write_text(
        json.dumps(
            {"seq": 0, "op": "checkpoint", "id": existing_id10, "type": "backlog"}
        )
        + "\n",
        encoding="utf-8",
    )

    # Filename with `-319-budget-` inside the slug must NOT cause `budget` to be detected as an id6.
    (
        repo
        / ".aw"
        / "records"
        / "specs"
        / "approved"
        / f"20261201-demo-01-{spec_id}-handle-319-budget-limit.spec.md"
    ).write_text(
        f"---\nid: {spec_id}\nstatus: approved\n---\n# Spec {spec_id}\nSee budget rules.\n",
        encoding="utf-8",
    )
    (
        repo
        / ".aw"
        / "records"
        / "plans"
        / "pending"
        / f"20261202-demo-01-{plan_id}-implement-spec.ipd.md"
    ).write_text(
        f"---\nid: {plan_id}\nstatus: pending\n---\nImplements spec `{spec_id}` and {existing_id10}.\n",
        encoding="utf-8",
    )
    (
        repo
        / ".aw"
        / "records"
        / "reviews"
        / f"20261202-demo-01-{plan_id}-implement-spec.review.md"
    ).write_text(
        f"---\nsubject: {plan_id}\nsubject_type: ipd\n---\nReviewed {plan_id} for spec {spec_id}.\n",
        encoding="utf-8",
    )
    (repo / "src" / "app.py").write_text(
        f"# Implements spec {spec_id}; budget must stay untouched.\n"
        f"def helper_{plan_id}():\n"
        f'    return "{spec_id}"\n',
        encoding="utf-8",
    )

    _run_git(repo, "add", ".")
    _run_git(repo, "commit", "-m", "initial fixture")
    return repo


def _run_script(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        check=False,
    )


class TestConvertId6ToId10(unittest.TestCase):
    def test_dry_run_makes_no_modifications_and_writes_map(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            repo = _init_sample_repo(tmp)
            map_path = tmp / "map.json"

            proc = _run_script(str(repo), "--seed", "7", "--map-out", str(map_path))
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("[DRY-RUN]", proc.stdout)
            self.assertIn("id6 discovered:     2 (existing id10: 1)", proc.stdout)

            # Working tree must remain completely untouched in dry-run mode.
            status = subprocess.run(
                ["git", "-C", str(repo), "status", "--porcelain"],
                capture_output=True,
                text=True,
                check=True,
            ).stdout
            self.assertEqual(status, "")

            mapping = json.loads(map_path.read_text(encoding="utf-8"))
            self.assertEqual(set(mapping.keys()), {"ab12cd", "ef34gh"})
            self.assertNotIn("budget", mapping)
            self.assertNotIn("43bim-tox82", mapping.values())

    def test_apply_rekeys_files_contents_config_and_preserves_python_identifiers(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            repo = _init_sample_repo(tmp)
            map_path = tmp / "map.json"

            proc = _run_script(
                str(repo), "--apply", "--seed", "7", "--map-out", str(map_path)
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("[APPLIED]", proc.stdout)

            mapping = json.loads(map_path.read_text(encoding="utf-8"))
            new_spec = mapping["ab12cd"]
            new_plan = mapping["ef34gh"]

            # Meta logs renamed and updated.
            self.assertFalse((repo / ".aw/records/meta/ab12cd.jsonl").exists())
            self.assertFalse((repo / ".aw/records/meta/ef34gh.jsonl").exists())
            self.assertTrue((repo / f".aw/records/meta/{new_spec}.jsonl").is_file())
            plan_meta = (repo / f".aw/records/meta/{new_plan}.jsonl").read_text(
                encoding="utf-8"
            )
            self.assertIn(f'"id": "{new_plan}"', plan_meta)
            self.assertIn(f'"from_spec": "{new_spec}"', plan_meta)

            # Record files renamed and contents rewritten; existing id10 untouched.
            new_plan_file = (
                repo
                / f".aw/records/plans/pending/20261202-demo-01-{new_plan}-implement-spec.ipd.md"
            )
            self.assertTrue(new_plan_file.is_file())
            plan_text = new_plan_file.read_text(encoding="utf-8")
            self.assertIn(new_spec, plan_text)
            self.assertIn("43bim-tox82", plan_text)
            self.assertNotIn("ab12cd", plan_text)
            self.assertNotIn("ef34gh", plan_text)

            # Underscore-joined Python identifier `helper_ef34gh` must NOT be corrupted.
            app_py = (repo / "src/app.py").read_text(encoding="utf-8")
            self.assertIn("def helper_ef34gh():", app_py)
            self.assertIn(f'return "{new_spec}"', app_py)
            self.assertIn("budget must stay untouched", app_py)

            # project.json issuance_mode updated to id10.
            cfg = json.loads(
                (repo / ".aw/config/project.json").read_text(encoding="utf-8")
            )
            self.assertEqual(cfg["artifact_ids"]["issuance_mode"], "id10")

            # Re-running after apply is a clean no-op (0 legacy id6 values found).
            rerun = _run_script(str(repo), "--allow-dirty")
            self.assertEqual(rerun.returncode, 0, rerun.stderr)
            self.assertIn("0 legacy id6 values found", rerun.stdout)

    def test_records_only_leaves_code_untouched_and_dirty_repo_refuses_apply(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            repo = _init_sample_repo(tmp)

            # Dirty tree refuses --apply unless --allow-dirty is passed.
            (repo / "src" / "app.py").write_text("# dirty\n", encoding="utf-8")
            refused = _run_script(str(repo), "--apply")
            self.assertNotEqual(refused.returncode, 0)
            self.assertIn("dirty", refused.stderr)

            # Reset and run --records-only --apply with --map-in.
            _run_git(repo, "checkout", "--", "src/app.py")
            preset = tmp / "preset.json"
            preset.write_text(
                json.dumps({"ab12cd": "12bim-tox34", "ef34gh": "56pev-diw78"}),
                encoding="utf-8",
            )
            proc = _run_script(
                str(repo),
                "--apply",
                "--records-only",
                "--map-in",
                str(preset),
                "--no-update-config",
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertTrue((repo / ".aw/records/meta/12bim-tox34.jsonl").is_file())
            self.assertTrue((repo / ".aw/records/meta/56pev-diw78.jsonl").is_file())
            # Code file and project.json remain unchanged.
            self.assertIn("ab12cd", (repo / "src/app.py").read_text(encoding="utf-8"))
            cfg = json.loads(
                (repo / ".aw/config/project.json").read_text(encoding="utf-8")
            )
            self.assertNotIn("artifact_ids", cfg)

    def test_companion_records_layout_and_target_map_in(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            comp = tmp / "demo.aw"
            comp.mkdir()
            _run_git(comp, "init", "-b", "main")
            _run_git(comp, "config", "user.email", "test@example.com")
            _run_git(comp, "config", "user.name", "Test User")
            (comp / "records" / "meta").mkdir(parents=True)
            (comp / "records" / "plans" / "pending").mkdir(parents=True)
            (comp / "records" / "meta" / "ab12cd.jsonl").write_text(
                json.dumps(
                    {"seq": 0, "op": "checkpoint", "id": "ab12cd", "type": "ipd"}
                )
                + "\n",
                encoding="utf-8",
            )
            (
                comp
                / "records"
                / "plans"
                / "pending"
                / "20261201-demo-01-ab12cd-plan.ipd.md"
            ).write_text(
                "---\nid: ab12cd\nstatus: pending\n---\nPlan.\n", encoding="utf-8"
            )
            _run_git(comp, "add", ".")
            _run_git(comp, "commit", "-m", "companion seed")

            target = tmp / "demo"
            target.mkdir()
            _run_git(target, "init", "-b", "main")
            _run_git(target, "config", "user.email", "test@example.com")
            _run_git(target, "config", "user.name", "Test User")
            (target / ".aw" / "config").mkdir(parents=True)
            (target / ".aw" / "config" / "project.json").write_text(
                json.dumps(
                    {
                        "schema_version": 2,
                        "metadata_schema": 2,
                        "records_backend": "companion",
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            (target / "README.md").write_text(
                "Implemented under plan ab12cd.\n", encoding="utf-8"
            )
            _run_git(target, "add", ".")
            _run_git(target, "commit", "-m", "target seed")

            map_path = tmp / "demo-map.json"
            p_comp = _run_script(
                str(comp), "--apply", "--seed", "11", "--map-out", str(map_path)
            )
            self.assertEqual(p_comp.returncode, 0, p_comp.stderr)
            mapping = json.loads(map_path.read_text(encoding="utf-8"))
            self.assertEqual(set(mapping.keys()), {"ab12cd"})
            new_id = mapping["ab12cd"]
            self.assertTrue((comp / f"records/meta/{new_id}.jsonl").is_file())

            p_tgt = _run_script(str(target), "--apply", "--map-in", str(map_path))
            self.assertEqual(p_tgt.returncode, 0, p_tgt.stderr)
            self.assertIn(new_id, (target / "README.md").read_text(encoding="utf-8"))
            cfg = json.loads(
                (target / ".aw/config/project.json").read_text(encoding="utf-8")
            )
            self.assertEqual(cfg["artifact_ids"]["issuance_mode"], "id10")

    def test_refreshes_current_coverage_fingerprint_but_leaves_stale_fingerprint_untouched(
        self,
    ) -> None:
        from agent_workflows.runner_shared import probe_cache_digest

        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            repo = tmp / "covrepo"
            repo.mkdir()
            _run_git(repo, "init", "-b", "main")
            _run_git(repo, "config", "user.email", "test@example.com")
            _run_git(repo, "config", "user.name", "Test User")
            (repo / ".aw" / "records" / "meta").mkdir(parents=True)
            (repo / ".aw" / "records" / "plans" / "pending").mkdir(parents=True)

            cur_plan_text = (
                "---\nid: ab12cd\nstatus: approved\n---\n"
                "# Orchestrator\n\nSee child ef34gh.\n"
            )
            stale_plan_text = (
                "---\nid: xy56zw\nstatus: approved\n---\n"
                "# Stale Orchestrator\n\nSee child ef34gh.\n"
            )
            cur_fp = probe_cache_digest(cur_plan_text)

            (
                repo
                / ".aw/records/plans/pending/20261201-demo-00-ab12cd-current.ipd.md"
            ).write_text(cur_plan_text, encoding="utf-8")
            (repo / ".aw/records/meta/ab12cd.jsonl").write_text(
                json.dumps(
                    {
                        "seq": 0,
                        "op": "checkpoint",
                        "fields": {
                            "id": "ab12cd",
                            "type": "ipd",
                            "coverage": "pass",
                            "coverage_fingerprint": cur_fp,
                        },
                    }
                )
                + "\n"
                + json.dumps(
                    {
                        "seq": 1,
                        "op": "legacy",
                        "line": f"- 2026-12-01 coverage pass (aw oc run): fingerprint {cur_fp[:12]}, model by host-default",
                    }
                )
                + "\n",
                encoding="utf-8",
            )

            (
                repo / ".aw/records/plans/pending/20261201-stale-00-xy56zw-stale.ipd.md"
            ).write_text(stale_plan_text, encoding="utf-8")
            (repo / ".aw/records/meta/xy56zw.jsonl").write_text(
                json.dumps(
                    {
                        "seq": 0,
                        "op": "checkpoint",
                        "fields": {
                            "id": "xy56zw",
                            "type": "ipd",
                            "coverage": "pass",
                            "coverage_fingerprint": "0" * 64,
                        },
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            (repo / ".aw/records/meta/ef34gh.jsonl").write_text(
                json.dumps(
                    {
                        "seq": 0,
                        "op": "checkpoint",
                        "fields": {"id": "ef34gh", "type": "ipd"},
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            _run_git(repo, "add", ".")
            _run_git(repo, "commit", "-m", "seed orchestrators")

            map_path = tmp / "cov-map.json"
            proc = _run_script(
                str(repo), "--apply", "--seed", "19", "--map-out", str(map_path)
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            mapping = json.loads(map_path.read_text(encoding="utf-8"))

            new_cur_id = mapping["ab12cd"]
            new_cur_text = (
                repo
                / f".aw/records/plans/pending/20261201-demo-00-{new_cur_id}-current.ipd.md"
            ).read_text(encoding="utf-8")
            new_cur_lines = [
                json.loads(ln)
                for ln in (repo / f".aw/records/meta/{new_cur_id}.jsonl")
                .read_text(encoding="utf-8")
                .splitlines()
                if ln.strip()
            ]
            new_cur_fp = probe_cache_digest(new_cur_text)
            self.assertEqual(
                new_cur_lines[0]["fields"]["coverage_fingerprint"],
                new_cur_fp,
            )
            self.assertIn(new_cur_fp[:12], new_cur_lines[1]["line"])

            new_stale_id = mapping["xy56zw"]
            new_stale_meta = json.loads(
                (repo / f".aw/records/meta/{new_stale_id}.jsonl").read_text(
                    encoding="utf-8"
                )
            )
            self.assertEqual(new_stale_meta["fields"]["coverage_fingerprint"], "0" * 64)

    def test_renames_research_companion_data_directories_and_updates_contents(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            repo = _init_sample_repo(tmp)
            research_dir = repo / ".aw" / "records" / "research"
            research_dir.mkdir(parents=True, exist_ok=True)
            doc_stem = "20261203-nlp-langid-01-qdu8fz-classical-nlp-equiv.findings"
            doc_path = research_dir / f"{doc_stem}.md"
            data_dir = research_dir / f"{doc_stem}.data"
            data_dir.mkdir(parents=True)
            (repo / ".aw" / "records" / "meta" / "qdu8fz.jsonl").write_text(
                json.dumps(
                    {
                        "seq": 0,
                        "op": "checkpoint",
                        "id": "qdu8fz",
                        "type": "research",
                        "fields": {"status": "active", "set": "nlp-langid"},
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            doc_path.write_text(
                "---\nid: qdu8fz\nstatus: active\n---\n"
                f"See {doc_stem}.data/results.json.\n",
                encoding="utf-8",
            )
            (data_dir / "results.json").write_text(
                json.dumps({"owner": "qdu8fz", "ok": True}) + "\n",
                encoding="utf-8",
            )
            _run_git(repo, "add", ".")
            _run_git(repo, "commit", "-m", "seed research with companion data dir")

            map_path = tmp / "res-map.json"
            proc = _run_script(
                str(repo), "--apply", "--seed", "23", "--map-out", str(map_path)
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("dirs renamed:       1", proc.stdout)

            mapping = json.loads(map_path.read_text(encoding="utf-8"))
            new_id = mapping["qdu8fz"]
            new_stem = f"20261203-nlp-langid-01-{new_id}-classical-nlp-equiv.findings"
            new_doc = research_dir / f"{new_stem}.md"
            new_data_dir = research_dir / f"{new_stem}.data"

            self.assertFalse(data_dir.exists())
            self.assertTrue(new_doc.is_file())
            self.assertTrue(new_data_dir.is_dir())
            self.assertIn(
                f"{new_stem}.data/results.json", new_doc.read_text(encoding="utf-8")
            )
            payload = json.loads(
                (new_data_dir / "results.json").read_text(encoding="utf-8")
            )
            self.assertEqual(payload["owner"], new_id)


if __name__ == "__main__":
    unittest.main()
