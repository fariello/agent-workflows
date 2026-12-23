"""Behavioral tests for companion-repository spec roots and executed-IPD evidence (plan 56bik-muh48).

Verifies:
- ``specs._spec_repo_root`` resolves sibling ``<target>.aw`` companion specs via
  ``project_context.record_owner_root`` and custom non-sibling companion specs via explicit ``repo_root``.
- ``aw specs set implemented`` (positional, ``--status``, and sibling without ``--dir``) accepts
  flat and sharded executed IPDs stored in companion repositories and commits only touched paths
  in the companion repository without advancing target-repository ``HEAD``.
- ``specs._evidence_resolvable`` and ``aw specs set implemented`` fail closed on invalid,
  non-executed, directory, prefix-spoofed, path-traversing, physical-absolute, and escaping
  symlink evidence paths with zero repository mutations or commits.
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import Iterator

from agent_workflows import artifact_meta, cli, project_context, specs, storage
from tests import support
from tests.record_builder import RecordBuilder
from tests.test_companion_runner_integration import (
    _make_env,
    _patched_env,
    _provision_companion_repos,
)


def _git(repo: Path, *args: str, env: dict[str, str] | None = None) -> str:
    proc = subprocess.run(
        ["git", *args],
        cwd=str(repo),
        env=env,
        check=True,
        capture_output=True,
        text=True,
    )
    return proc.stdout.strip()


def _commit_all(repo: Path, message: str, env: dict[str, str] | None = None) -> str:
    _git(repo, "add", "-A", env=env)
    _git(repo, "commit", "-qm", message, env=env)
    return _git(repo, "rev-parse", "HEAD", env=env)


@contextlib.contextmanager
def _chdir(path: Path) -> Iterator[None]:
    prev = Path.cwd()
    os.chdir(path)
    try:
        yield
    finally:
        os.chdir(prev)


def _provision_sibling_companion_repos(
    td_path: Path,
) -> tuple[Path, Path, dict[str, str]]:
    """Provision target repo and default sibling ``<target>.aw`` companion repository."""
    target = td_path / "target_repo"
    companion = td_path / "target_repo.aw"
    support.clone_template_git_repo(target, with_commit=False)
    (target / "app.py").write_text("VALUE = 1\n", encoding="utf-8")

    companion.mkdir(parents=True, exist_ok=True)
    support.clone_template_git_repo(companion, with_commit=False)

    env = _make_env(td_path)
    (target / ".aw" / "config").mkdir(parents=True, exist_ok=True)
    (target / ".aw" / "system").mkdir(parents=True, exist_ok=True)
    for sub in ("pending", "executed", "superseded"):
        (companion / "records" / "plans" / sub).mkdir(parents=True, exist_ok=True)
    for sub in ("implementing", "implemented", "approved"):
        (companion / "records" / "specs" / sub).mkdir(parents=True, exist_ok=True)
    (companion / "records" / "reviews").mkdir(parents=True, exist_ok=True)

    proj_data = {
        "schema_version": 2,
        "metadata_schema": 2,
        "preset": "public-target-private-companion",
        "delivery_mode": "tracked",
        "records_backend": "companion",
        "git_policies": {"records": "companion-git"},
        "cutovers": {
            "durable_carrier": "2026-01-01",
            "carrier_obligations": "2026-01-01",
        },
    }
    (target / ".aw" / "config" / "project.json").write_text(
        json.dumps(proj_data, indent=2) + "\n", encoding="utf-8"
    )
    (target / ".aw" / "config" / "local.json").write_text(
        json.dumps({"companion_dir": companion.resolve().as_posix()}, indent=2) + "\n",
        encoding="utf-8",
    )
    storage.write_local_attachment_record(
        target, companion, "sibling-proj", ["config", "durable_state", "records"]
    )
    (target / ".aw" / ".gitignore").write_text(
        "/config/local.json\n/state/\n/records/\n", encoding="utf-8"
    )
    _git(
        target,
        "add",
        "-f",
        "app.py",
        ".aw/.gitignore",
        ".aw/config/project.json",
        env=env,
    )
    _git(target, "commit", "-qm", "initial target commit", env=env)

    (companion / "records" / "README.md").write_text(
        "# Companion records\n", encoding="utf-8"
    )
    _git(companion, "add", "--", "records/README.md", env=env)
    _git(companion, "commit", "-qm", "initial companion records", env=env)
    return target, companion, env


def _seed_spec(
    target_repo: Path,
    *,
    id6: str,
    status: str = "implementing",
    set_id: str = "setcmp",
    slug: str = "comp-spec",
) -> Path:
    out = RecordBuilder(target_repo).spec(
        id6=id6,
        set=set_id,
        order=1,
        slug=slug,
        title=f"Companion Spec {id6}",
        status=status,
        when="2026-12-10",
        history=[f"- 2026-12-10 {status} (author): initial spec {status}."],
        body="## Goal\n\nCompanion specification.\n",
    )
    assert isinstance(out, Path)
    return out


def _seed_plan(
    target_repo: Path,
    *,
    id6: str,
    disposition: str = "executed",
    status: str | None = None,
    set_id: str = "setcmp",
    order: int = 1,
    slug: str = "comp-plan",
) -> Path:
    eff_status = status or (
        disposition
        if disposition in ("executed", "superseded", "not-executed")
        else "approved"
    )
    out = RecordBuilder(target_repo).plan(
        id6=id6,
        title=f"Companion Plan {id6}",
        slug=slug,
        when="2026-12-10",
        plan_role="child",
        set=set_id,
        order=order,
        status=eff_status,
        disposition=disposition,
        priority="medium",
        work_kind="chore",
        history=[f"- 2026-12-10 {eff_status} (author): plan {eff_status}."],
        body="## Goal\n\nCompanion plan.\n",
    )
    assert isinstance(out, Path)
    return out


def _meta_status(target_repo: Path, id6: str) -> str:
    artifact_meta.drop_scan_freshness()
    ctx = project_context.resolve_project_context(target_repo=str(target_repo))
    st = artifact_meta.read(id6, project_context=ctx)
    assert st is not None
    return str(st.status)


def _run_cli(argv: list[str]) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        rc = cli.main(argv)
    return rc, out.getvalue(), err.getvalue()


class CompanionSpecEvidenceTests(unittest.TestCase):
    """Behavioral tests for companion spec root and executed-IPD evidence resolution."""

    def test_spec_repo_root_resolves_sibling_and_explicit_custom_companion(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            outside_cwd = root / "elsewhere"
            outside_cwd.mkdir()

            sib_target, _sib_comp, sib_env = _provision_sibling_companion_repos(
                root / "sib"
            )
            with _patched_env(sib_env):
                sib_spec = _seed_spec(sib_target, id6="sp1000", status="implementing")
                with _chdir(outside_cwd):
                    resolved_owner = specs._spec_repo_root(sib_spec)
                self.assertEqual(resolved_owner, sib_target.resolve())

            cust_target, _cust_comp, cust_env = _provision_companion_repos(
                root / "cust"
            )
            with _patched_env(cust_env):
                cust_spec = _seed_spec(cust_target, id6="sp1001", status="implementing")
                with _chdir(outside_cwd):
                    resolved_explicit = specs._spec_repo_root(
                        cust_spec, repo_root=cust_target
                    )
                self.assertEqual(resolved_explicit, cust_target.resolve())

    def test_aw_specs_set_implemented_positional_custom_companion_commits_only_companion(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            outside_cwd = root / "elsewhere"
            outside_cwd.mkdir()
            target_repo, comp_repo, env = _provision_companion_repos(root)

            with _patched_env(env):
                target_head_before = _git(target_repo, "rev-parse", "HEAD", env=env)
                spec_path = _seed_spec(target_repo, id6="sp1010", status="implementing")
                plan_path = _seed_plan(
                    target_repo, id6="ex1010", disposition="executed"
                )
                comp_head_before = _commit_all(
                    comp_repo, "seed companion spec and executed plan", env=env
                )
                unrelated = comp_repo / "unrelated-peer.txt"
                unrelated.write_text("peer work\n", encoding="utf-8")

                evidence = f".aw/records/plans/executed/{plan_path.name}"
                with _chdir(outside_cwd):
                    rc, out, err = _run_cli(
                        [
                            "specs",
                            "set",
                            "implemented",
                            "sp1010",
                            "--evidence",
                            evidence,
                            "--dir",
                            str(target_repo),
                            "--yes",
                        ]
                    )

                self.assertEqual(rc, 0, f"stdout:\n{out}\nstderr:\n{err}")
                relocated = (
                    comp_repo / "records" / "specs" / "implemented" / spec_path.name
                )
                self.assertTrue(relocated.is_file())
                self.assertFalse(spec_path.exists())
                self.assertEqual(_meta_status(target_repo, "sp1010"), "implemented")

                self.assertEqual(
                    _git(target_repo, "rev-parse", "HEAD", env=env), target_head_before
                )
                self.assertNotEqual(
                    _git(comp_repo, "rev-parse", "HEAD", env=env), comp_head_before
                )
                committed = _git(
                    comp_repo,
                    "show",
                    "--name-only",
                    "--pretty=format:",
                    "HEAD",
                    env=env,
                ).splitlines()
                self.assertTrue(committed)
                self.assertNotIn("unrelated-peer.txt", committed)
                self.assertTrue(
                    any("sp1010" in p and p.endswith(".spec.md") for p in committed)
                )
                self.assertTrue(
                    any(p.endswith("records/meta/sp1010.jsonl") for p in committed)
                )
                self.assertTrue(
                    all("sp1010" in p for p in committed),
                    f"Unexpected paths committed in companion repo: {committed}",
                )
                self.assertEqual(
                    _git(comp_repo, "status", "--porcelain", env=env),
                    "?? unrelated-peer.txt",
                )

    def test_aw_specs_set_implemented_status_flag_custom_companion_commits_only_companion(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            outside_cwd = root / "elsewhere"
            outside_cwd.mkdir()
            target_repo, comp_repo, env = _provision_companion_repos(root)

            with _patched_env(env):
                target_head_before = _git(target_repo, "rev-parse", "HEAD", env=env)
                spec_path = _seed_spec(target_repo, id6="sp1020", status="implementing")
                plan_path = _seed_plan(
                    target_repo, id6="ex1020", disposition="executed"
                )
                comp_head_before = _commit_all(
                    comp_repo, "seed companion spec and executed plan", env=env
                )
                unrelated = comp_repo / "unrelated-peer.txt"
                unrelated.write_text("peer work\n", encoding="utf-8")

                evidence = f".aw/records/plans/executed/{plan_path.name}"
                with _chdir(outside_cwd):
                    rc, out, err = _run_cli(
                        [
                            "specs",
                            "set",
                            str(spec_path),
                            "--status",
                            "implemented",
                            "--evidence",
                            evidence,
                            "--dir",
                            str(target_repo),
                            "--yes",
                        ]
                    )

                self.assertEqual(rc, 0, f"stdout:\n{out}\nstderr:\n{err}")
                relocated = (
                    comp_repo / "records" / "specs" / "implemented" / spec_path.name
                )
                self.assertTrue(relocated.is_file())
                self.assertFalse(spec_path.exists())
                self.assertEqual(_meta_status(target_repo, "sp1020"), "implemented")

                self.assertEqual(
                    _git(target_repo, "rev-parse", "HEAD", env=env), target_head_before
                )
                self.assertNotEqual(
                    _git(comp_repo, "rev-parse", "HEAD", env=env), comp_head_before
                )
                committed = _git(
                    comp_repo,
                    "show",
                    "--name-only",
                    "--pretty=format:",
                    "HEAD",
                    env=env,
                ).splitlines()
                self.assertTrue(committed)
                self.assertNotIn("unrelated-peer.txt", committed)
                self.assertTrue(
                    any("sp1020" in p and p.endswith(".spec.md") for p in committed)
                )
                self.assertTrue(
                    any(p.endswith("records/meta/sp1020.jsonl") for p in committed)
                )
                self.assertTrue(
                    all("sp1020" in p for p in committed),
                    f"Unexpected paths committed in companion repo: {committed}",
                )
                self.assertEqual(
                    _git(comp_repo, "status", "--porcelain", env=env),
                    "?? unrelated-peer.txt",
                )

    def test_aw_specs_set_implemented_sibling_companion_no_dir_and_sharded_evidence(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            outside_cwd = root / "elsewhere"
            outside_cwd.mkdir()
            target_repo, comp_repo, env = _provision_sibling_companion_repos(root)

            with _patched_env(env):
                target_head_before = _git(target_repo, "rev-parse", "HEAD", env=env)
                spec_path = _seed_spec(target_repo, id6="sp1030", status="implementing")
                flat_plan = _seed_plan(
                    target_repo, id6="ex1030", disposition="executed"
                )
                shard_dir = comp_repo / "records" / "plans" / "executed" / "202612"
                shard_dir.mkdir(parents=True, exist_ok=True)
                sharded_plan = shard_dir / flat_plan.name
                flat_plan.rename(sharded_plan)

                comp_head_before = _commit_all(
                    comp_repo, "seed sibling companion spec and sharded plan", env=env
                )
                unrelated = comp_repo / "unrelated-peer.txt"
                unrelated.write_text("peer work\n", encoding="utf-8")

                sharded_evidence = (
                    f".aw/records/plans/executed/202612/{sharded_plan.name}"
                )
                with _chdir(target_repo):
                    rc, out, err = _run_cli(
                        [
                            "specs",
                            "set",
                            "implemented",
                            "sp1030",
                            "--evidence",
                            sharded_evidence,
                            "--yes",
                        ]
                    )

                self.assertEqual(rc, 0, f"stdout:\n{out}\nstderr:\n{err}")
                relocated = (
                    comp_repo / "records" / "specs" / "implemented" / spec_path.name
                )
                self.assertTrue(relocated.is_file())
                self.assertFalse(spec_path.exists())
                self.assertEqual(_meta_status(target_repo, "sp1030"), "implemented")

                with _chdir(outside_cwd):
                    self.assertTrue(
                        specs._evidence_resolvable(relocated, sharded_evidence)
                    )

                self.assertEqual(
                    _git(target_repo, "rev-parse", "HEAD", env=env), target_head_before
                )
                self.assertNotEqual(
                    _git(comp_repo, "rev-parse", "HEAD", env=env), comp_head_before
                )
                committed = _git(
                    comp_repo,
                    "show",
                    "--name-only",
                    "--pretty=format:",
                    "HEAD",
                    env=env,
                ).splitlines()
                self.assertTrue(committed)
                self.assertNotIn("unrelated-peer.txt", committed)
                self.assertTrue(
                    any("sp1030" in p and p.endswith(".spec.md") for p in committed)
                )
                self.assertTrue(
                    any(p.endswith("records/meta/sp1030.jsonl") for p in committed)
                )
                self.assertTrue(
                    all("sp1030" in p for p in committed),
                    f"Unexpected paths committed in companion repo: {committed}",
                )
                self.assertEqual(
                    _git(comp_repo, "status", "--porcelain", env=env),
                    "?? unrelated-peer.txt",
                )

    def test_fail_closed_invalid_evidence_rejected_by_helper_and_cli(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            outside_cwd = root / "elsewhere"
            outside_cwd.mkdir()
            target_repo, comp_repo, env = _provision_companion_repos(root)

            with _patched_env(env):
                spec_path = _seed_spec(target_repo, id6="sp2001", status="implementing")
                exec_plan = _seed_plan(
                    target_repo, id6="ex2001", disposition="executed", order=1
                )
                pending_plan = _seed_plan(
                    target_repo, id6="pn2001", disposition="pending", order=2
                )
                superseded_plan = _seed_plan(
                    target_repo, id6="su2001", disposition="superseded", order=3
                )

                fake_exec_dir = comp_repo / "records" / "plans" / "executed-fake"
                fake_exec_dir.mkdir(parents=True, exist_ok=True)
                fake_exec_file = fake_exec_dir / "20261210-setcmp-04-fk2001-fake.ipd.md"
                fake_exec_file.write_text("# Fake executed IPD\n", encoding="utf-8")

                outside_file = root / "outside.ipd.md"
                outside_file.write_text("# Outside IPD\n", encoding="utf-8")

                sym_pending = (
                    comp_repo / "records" / "plans" / "executed" / "sym-pending.ipd.md"
                )
                sym_pending.symlink_to(pending_plan)
                sym_outside = (
                    comp_repo / "records" / "plans" / "executed" / "sym-outside.ipd.md"
                )
                sym_outside.symlink_to(outside_file)

                _commit_all(comp_repo, "seed negative evidence fixtures", env=env)
                target_head_before = _git(target_repo, "rev-parse", "HEAD", env=env)
                comp_head_before = _git(comp_repo, "rev-parse", "HEAD", env=env)
                orig_spec_bytes = spec_path.read_bytes()

                invalid_cases = [
                    (
                        "nonexistent executed IPD",
                        ".aw/records/plans/executed/20261210-setcmp-99-no9999-missing.ipd.md",
                    ),
                    (
                        "pending plan path",
                        f".aw/records/plans/pending/{pending_plan.name}",
                    ),
                    (
                        "superseded plan path",
                        f".aw/records/plans/superseded/{superseded_plan.name}",
                    ),
                    (
                        "spec path",
                        f".aw/records/specs/implementing/{spec_path.name}",
                    ),
                    (
                        "executed directory path",
                        ".aw/records/plans/executed",
                    ),
                    (
                        "prefix-spoofed executed-fake directory",
                        f".aw/records/plans/executed-fake/{fake_exec_file.name}",
                    ),
                    (
                        "dotdot traversal to pending",
                        f".aw/records/plans/executed/../pending/{pending_plan.name}",
                    ),
                    (
                        "dotdot traversal back to executed",
                        f".aw/records/plans/executed/../executed/{exec_plan.name}",
                    ),
                    (
                        "relative escape outside repo",
                        "../../outside.ipd.md",
                    ),
                    (
                        "physical absolute companion path",
                        str(exec_plan),
                    ),
                    (
                        "symlink from executed to pending",
                        ".aw/records/plans/executed/sym-pending.ipd.md",
                    ),
                    (
                        "symlink from executed outside records",
                        ".aw/records/plans/executed/sym-outside.ipd.md",
                    ),
                ]

                with _chdir(outside_cwd):
                    # Sanity check: the real executed IPD resolves with repo_root.
                    self.assertTrue(
                        specs._evidence_resolvable(
                            spec_path,
                            f".aw/records/plans/executed/{exec_plan.name}",
                            repo_root=target_repo,
                        )
                    )

                    for label, bad_evidence in invalid_cases:
                        with self.subTest(case=label):
                            self.assertFalse(
                                specs._evidence_resolvable(
                                    spec_path, bad_evidence, repo_root=target_repo
                                ),
                                f"Expected _evidence_resolvable False for {label}: {bad_evidence!r}",
                            )
                            rc, out, err = _run_cli(
                                [
                                    "specs",
                                    "set",
                                    "implemented",
                                    "sp2001",
                                    "--evidence",
                                    bad_evidence,
                                    "--dir",
                                    str(target_repo),
                                    "--yes",
                                ]
                            )
                            self.assertEqual(
                                rc,
                                1,
                                f"Expected rc=1 for {label} ({bad_evidence!r}); stdout:\n{out}\nstderr:\n{err}",
                            )
                            self.assertTrue(spec_path.is_file())
                            self.assertEqual(spec_path.read_bytes(), orig_spec_bytes)

                    self.assertEqual(
                        _meta_status(target_repo, "sp2001"), "implementing"
                    )
                    self.assertEqual(
                        _git(target_repo, "rev-parse", "HEAD", env=env),
                        target_head_before,
                    )
                    self.assertEqual(
                        _git(comp_repo, "rev-parse", "HEAD", env=env),
                        comp_head_before,
                    )


if __name__ == "__main__":
    unittest.main()
