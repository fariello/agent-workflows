"""Behavioral verification of packaged wheel distribution and alternate install layouts.

Covers Set ``instrdiscovery`` Order 12 (IPD ``60rub-foq30``) and backlog ``40web-nos22``
requirements R3 and A4:

- Packaged wheel distribution verification (E-01): builds the wheel once in
  ``setUpClass`` via ``python3 -m build --wheel``, extracts
  ``agent_workflows/_data/.aw/system/`` into an isolated temporary directory separate from
  the AW development checkout, installs into a fresh temporary target repository using ONLY
  the extracted packaged ``.aw/system/workflows`` tree as ``source_root`` with
  ``register=False`` and isolated ``AW_HOME`` / ``HOME``, and verifies ``aw:block`` fits
  within 8,192 UTF-8 bytes, every referenced destination resolves on disk and ships in the
  wheel, and ``doctor.probe_installed_doc_references`` returns zero findings.
- Alternate layout and storage modes (E-02):
  1. Legacy ``.agents/`` layout (``target_layout="legacy"``, ``register=False``):
     ``aw:block`` <= 8,192 UTF-8 bytes, ``.agents/workflows/...`` paths with zero
     ``.aw/`` path leaks, every referenced path resolves, and zero dangling references.
  2. Companion records storage (``public-target-private-companion``,
     ``records_backend="companion"``, ``register=False``): retains the companion storage
     rule (``aw path records``, no target-local ``.aw/records/`` writes), stays compact
     with exact UTF-8 byte count including the conditional companion section and wide
     32,768-byte headroom, writes zero target-local ``.aw/records/`` directory, and passes
     ``doctor.probe_installed_doc_references`` with zero findings.
  3. Clean-delta mode (``aw install <target> --preset completely-clean-target -y
     --no-interactive``): zero files or bytes created or modified inside the target
     repository (verified via complete file-tree byte snapshot and
     ``git status --porcelain --ignored``) while the framework bundle (``VERSION``,
     ``managed-sections.json``, ``layout.json``, ``workflows/index.md``, and relocated
     workflow bodies) lands cleanly under ``$AW_HOME/projects/<project_id>/system/``.
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
import zipfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from agent_workflows import (
    doctor,
    engine,
    project_context,
    walktest_baseline,
)
from tests import support
from tests.support import REPO_ROOT

AW_BLOCK_BUDGET_BYTES = 8192
CODEX_DEFAULT_LIMIT_BYTES = 32768
WHEEL_SYSTEM_PREFIX = "agent_workflows/_data/.aw/system/"

# Relocated workflow bodies referenced by the shortened aw:block (relative to workflows/).
RELOCATED_WORKFLOW_RELPATHS: tuple[str, ...] = (
    "index.md",
    "askme/askme.md",
    "technical-writing/technical-writing.md",
    "research-prompt/research-prompt.md",
    "whatnext/whatnext.md",
    "exec-set/exec-set.md",
    "ipd-lifecycle/ipd-lifecycle.md",
    "release-review/09-release-execution.md",
    "assess/lenses/local-leaks.md",
)

# Shipped README templates under workflows/templates/ backing referenced records and inbox READMEs.
SHIPPED_TEMPLATE_RELPATHS: tuple[str, ...] = (
    "templates/agents-README.md",
    "templates/agents-legacy-README.md",
    "templates/plans-README.md",
    "templates/agents-docs-research-README.md",
    "templates/agents-docs-walkthroughs-README.md",
    "templates/aw-inbox-README.md",
)


def _build_wheel(outdir: Path) -> Path:
    """Build a wheel into outdir; return its path."""
    subprocess.run(
        [sys.executable, "-m", "build", "--wheel", "--outdir", str(outdir)],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        check=True,
    )
    wheels = list(outdir.glob("*.whl"))
    if not wheels:
        raise RuntimeError("no wheel produced")
    return wheels[0]


def _extract_packaged_system_tree(wheel_path: Path, dest_dir: Path) -> Path:
    """Extract agent_workflows/_data/.aw/system/ from wheel_path into dest_dir/.aw/system/."""
    extracted_system = dest_dir / ".aw" / "system"
    extracted_system.mkdir(parents=True, exist_ok=True)
    extracted_count = 0
    with zipfile.ZipFile(wheel_path) as zf:
        for member in zf.infolist():
            if not member.filename.startswith(WHEEL_SYSTEM_PREFIX):
                continue
            rel = member.filename[len(WHEEL_SYSTEM_PREFIX) :]
            if not rel or member.is_dir():
                continue
            rel_path = Path(rel)
            if rel_path.is_absolute() or ".." in rel_path.parts:
                raise AssertionError(f"Unsafe wheel member path: {member.filename}")
            target_file = extracted_system / rel_path
            target_file.parent.mkdir(parents=True, exist_ok=True)
            target_file.write_bytes(zf.read(member.filename))
            extracted_count += 1
    if extracted_count == 0:
        raise AssertionError(
            f"No files extracted under {WHEEL_SYSTEM_PREFIX} from wheel {wheel_path}"
        )
    return extracted_system


@contextlib.contextmanager
def _isolated_home_env(tmp_root: Path) -> Iterator[dict[str, Path]]:
    """Temporarily isolate AW_HOME, HOME, XDG_CONFIG_HOME, and AW_CONFIG_DIR."""
    aw_home = tmp_root / "isolated_aw_home"
    home_dir = tmp_root / "isolated_home"
    aw_home.mkdir(parents=True, exist_ok=True)
    home_dir.mkdir(parents=True, exist_ok=True)

    updates = {
        "AW_HOME": str(aw_home),
        "HOME": str(home_dir),
        "XDG_CONFIG_HOME": str(home_dir / ".config"),
        "AW_CONFIG_DIR": str(home_dir / ".config" / "agent-workflows"),
    }
    saved = {k: os.environ.get(k) for k in updates}
    for k, v in updates.items():
        os.environ[k] = v
    project_context._RESOLVE_CTX_CACHE.clear()
    project_context._resolve_stored_physical_classes_cached.cache_clear()
    try:
        yield {"aw_home": aw_home, "home": home_dir}
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        project_context._RESOLVE_CTX_CACHE.clear()
        project_context._resolve_stored_physical_classes_cached.cache_clear()


def _measure_aw_block_bytes(agents_path: Path) -> int:
    measured = walktest_baseline.measure_instruction_bytes(agents_path.read_bytes())
    assert measured["status"] == "ok", f"Invalid aw:block in {agents_path}: {measured}"
    assert measured["aw_block_bytes"] is not None
    return int(measured["aw_block_bytes"])


def _extract_concrete_paths(text: str, prefix_regex: str) -> list[str]:
    """Return sorted concrete backticked paths matching prefix_regex (excluding placeholders)."""
    found = set(re.findall(rf"`({prefix_regex}[^`\s]+)`", text))
    return sorted(p for p in found if "<" not in p and ">" not in p)


def _snapshot_tree_outside_git(repo: Path) -> tuple[dict[str, bytes], list[str]]:
    """Return (file_bytes_map, sorted_dir_relpaths) for every entry outside .git."""
    files: dict[str, bytes] = {}
    dirs: list[str] = []
    for path in sorted(repo.rglob("*")):
        rel_parts = path.relative_to(repo).parts
        if ".git" in rel_parts:
            continue
        rel_posix = path.relative_to(repo).as_posix()
        if path.is_dir():
            dirs.append(rel_posix)
        elif path.is_file():
            files[rel_posix] = path.read_bytes()
    return files, dirs


def _run_aw_subprocess(
    args: list[str],
    *,
    cwd: Path,
    home: Path,
    aw_home: Path,
) -> subprocess.CompletedProcess[str]:
    """Invoke `python3 -m agent_workflows` with isolated HOME/AW_HOME."""
    run_env = os.environ.copy()
    run_env["HOME"] = str(home)
    run_env["AW_HOME"] = str(aw_home)
    run_env["XDG_CONFIG_HOME"] = str(home / ".config")
    run_env.pop("AW_CONFIG_DIR", None)
    run_env["AW_NO_REEXEC"] = "1"
    existing_pp = run_env.get("PYTHONPATH", "")
    run_env["PYTHONPATH"] = (
        f"{REPO_ROOT}:{existing_pp}" if existing_pp else str(REPO_ROOT)
    )
    return subprocess.run(
        [sys.executable, "-m", "agent_workflows", *args],
        cwd=str(cwd),
        env=run_env,
        capture_output=True,
        text=True,
        check=False,
    )


def _configure_target_tracked_project_json(repo: Path) -> None:
    """Persist repository-tracked records placement in project.json."""
    cfg_path = repo / ".aw" / "config" / "project.json"
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    data: dict[str, Any] = {}
    if cfg_path.is_file():
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
    data.setdefault("schema_version", 2)
    data["preset"] = "private-target"
    data["role"] = "target"
    data["placements"] = {"records": "target-tracked"}
    data["records_backend"] = "repository"
    cfg_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------
# E-01: Packaged wheel distribution resource resolution
# (Deliberately unmarked by @pytest.mark.slow per tests/test_packaging.py OQ-01;
# marked @pytest.mark.core so packaging regressions block bare pytest and CI.)
# ---------------------------------------------------------------------------


@pytest.mark.core
class PackagedWheelResolutionTests(unittest.TestCase):
    """Verify every relocated destination ships in the built wheel and resolves without the dev checkout."""

    _tmp: tempfile.TemporaryDirectory[str]
    wheel: Path
    wheel_names: set[str]
    extracted_system: Path
    extracted_workflows: Path

    @classmethod
    def setUpClass(cls) -> None:
        try:
            import build  # noqa: F401
        except ImportError:
            raise unittest.SkipTest("the 'build' package is not installed")
        cls._tmp = tempfile.TemporaryDirectory(prefix="aw-wheel-instrdisc-")
        tmp_path = Path(cls._tmp.name)
        wheel_out = tmp_path / "dist"
        wheel_out.mkdir(parents=True, exist_ok=True)
        try:
            cls.wheel = _build_wheel(wheel_out)
        except OSError as exc:
            cls._tmp.cleanup()
            raise unittest.SkipTest(
                f"wheel build unavailable in this environment: {exc}"
            )
        except (subprocess.CalledProcessError, RuntimeError) as exc:
            cls._tmp.cleanup()
            detail = getattr(exc, "stderr", "") or getattr(exc, "stdout", "") or ""
            raise AssertionError(
                "wheel build FAILED though the 'build' backend is installed; this is a "
                f"packaging defect, not an environment skip:\n{detail}\n{exc}"
            )

        with zipfile.ZipFile(cls.wheel) as zf:
            cls.wheel_names = set(zf.namelist())

        extracted_root = tmp_path / "extracted_pkg"
        cls.extracted_system = _extract_packaged_system_tree(cls.wheel, extracted_root)
        cls.extracted_workflows = cls.extracted_system / "workflows"

    @classmethod
    def tearDownClass(cls) -> None:
        if hasattr(cls, "_tmp"):
            cls._tmp.cleanup()

    def setUp(self) -> None:
        support.declare_execution_role(self)

    def test_wheel_extracted_install_meets_budget_resolves_all_references_and_zero_dangles(
        self,
    ) -> None:
        """Install from ONLY the extracted wheel bundle and verify budget, resolution, wheel membership, and 0 dangles."""
        # Confirm extracted packaged tree is completely separate from the AW development checkout.
        self.assertFalse(
            self.extracted_workflows.resolve().is_relative_to(REPO_ROOT.resolve()),
            f"Extracted workflows {self.extracted_workflows} must be isolated from {REPO_ROOT}",
        )
        self.assertTrue((self.extracted_system / "VERSION").is_file())
        self.assertIn(f"{WHEEL_SYSTEM_PREFIX}VERSION", self.wheel_names)
        self.assertIn("agent_workflows/engine.py", self.wheel_names)

        with tempfile.TemporaryDirectory(prefix="aw-wheel-target-") as td:
            td_path = Path(td)
            target = support.clone_template_git_repo(
                td_path / "target_repo", with_commit=False
            )
            with _isolated_home_env(td_path) as env_dirs:
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    result = engine.install_into_repo(
                        target,
                        self.extracted_workflows,
                        dry_run=False,
                        backup=False,
                        prune=False,
                        yes=True,
                        no_color=True,
                        target_layout="aw",
                        register=False,
                    )
                self.assertFalse(result.get("errors"), f"Install errors: {result}")
                # register=False + isolated AW_HOME must never create a host registry file.
                self.assertFalse(
                    (env_dirs["aw_home"] / "config" / "registry.json").exists(),
                    "register=False must not mutate $AW_HOME/config/registry.json",
                )

                # (a) aw:block byte budget (<= 8,192 UTF-8 bytes excluding trailing newline per R1)
                agents_path = target / "AGENTS.md"
                self.assertTrue(agents_path.is_file())
                aw_block_bytes = _measure_aw_block_bytes(agents_path)
                self.assertLessEqual(
                    aw_block_bytes,
                    AW_BLOCK_BUDGET_BYTES,
                    f"Packaged install aw:block is {aw_block_bytes} B (> {AW_BLOCK_BUDGET_BYTES} B)",
                )

                # (b) Every workflow, template, and quickstart path referenced inside aw:block
                # resolves to an existing non-empty file in the installed target repo and ships in the wheel.
                agents_text = agents_path.read_text(encoding="utf-8")
                parsed = engine.parse_aw_block(agents_text)
                self.assertTrue(parsed.found and not parsed.ambiguous)
                block_body = "\n".join(s.body for s in parsed.sections)

                concrete_paths = _extract_concrete_paths(block_body, r"\.aw/")
                self.assertGreaterEqual(len(concrete_paths), 10)
                with zipfile.ZipFile(self.wheel) as zf:
                    for rel in concrete_paths:
                        dest = target / rel
                        self.assertTrue(
                            dest.exists(),
                            f"Referenced path missing after wheel-only install: {rel}",
                        )
                        if not rel.endswith("/"):
                            self.assertTrue(
                                dest.is_file(),
                                f"Referenced path is not a regular file: {rel}",
                            )
                            self.assertGreater(
                                dest.stat().st_size,
                                0,
                                f"Referenced file is empty: {rel}",
                            )
                        if rel.startswith(".aw/system/workflows/") and not rel.endswith(
                            "/"
                        ):
                            wheel_member = f"agent_workflows/_data/{rel}"
                            self.assertIn(
                                wheel_member,
                                self.wheel_names,
                                f"Workflow path referenced in aw:block missing from wheel: {wheel_member}",
                            )
                            self.assertGreater(
                                len(zf.read(wheel_member)),
                                0,
                                f"Wheel member is empty: {wheel_member}",
                            )

                    # Verify every relocated workflow body and backing README template ships non-empty in the wheel
                    # and resolves cleanly inside the installed target repo.
                    for rel_wf in RELOCATED_WORKFLOW_RELPATHS:
                        wheel_member = f"{WHEEL_SYSTEM_PREFIX}workflows/{rel_wf}"
                        self.assertIn(wheel_member, self.wheel_names)
                        self.assertGreater(len(zf.read(wheel_member)), 0)
                        installed_wf = target / ".aw" / "system" / "workflows" / rel_wf
                        self.assertTrue(installed_wf.is_file())
                        self.assertGreater(installed_wf.stat().st_size, 0)

                    for rel_tmpl in SHIPPED_TEMPLATE_RELPATHS:
                        wheel_member = f"{WHEEL_SYSTEM_PREFIX}workflows/{rel_tmpl}"
                        self.assertIn(wheel_member, self.wheel_names)
                        self.assertGreater(len(zf.read(wheel_member)), 0)
                        installed_tmpl = (
                            target / ".aw" / "system" / "workflows" / rel_tmpl
                        )
                        self.assertTrue(installed_tmpl.is_file())
                        self.assertGreater(installed_tmpl.stat().st_size, 0)

                # Quickstart referenced in aw:block must exist and be non-empty.
                quickstart = target / ".aw" / "AGENT_QUICKSTART.md"
                self.assertTrue(quickstart.is_file())
                self.assertGreater(quickstart.stat().st_size, 0)

                # (c) Zero dangling doc references reported by doctor.probe_installed_doc_references.
                _configure_target_tracked_project_json(target)
                dangles = doctor.probe_installed_doc_references(target)
                self.assertEqual(
                    dangles,
                    [],
                    f"Unexpected dangling doc references from wheel-only install: {dangles}",
                )

    def test_wheel_extracted_legacy_install_resolves_without_dev_checkout(self) -> None:
        """Install from ONLY the extracted wheel bundle into a legacy .agents/ target repo."""
        with tempfile.TemporaryDirectory(prefix="aw-wheel-legacy-") as td:
            td_path = Path(td)
            target = support.clone_template_git_repo(
                td_path / "legacy_target", with_commit=False
            )
            wf_dir = target / ".agents" / "workflows"
            wf_dir.mkdir(parents=True)
            (wf_dir / "index.md").write_text("# Workflows\n", encoding="utf-8")

            with _isolated_home_env(td_path) as env_dirs:
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    result = engine.install_into_repo(
                        target,
                        self.extracted_workflows,
                        dry_run=False,
                        backup=False,
                        prune=False,
                        yes=True,
                        no_color=True,
                        target_layout="legacy",
                        register=False,
                    )
                self.assertFalse(result.get("errors"), f"Install errors: {result}")
                self.assertFalse(
                    (env_dirs["aw_home"] / "config" / "registry.json").exists()
                )

                agents_path = target / "AGENTS.md"
                aw_block_bytes = _measure_aw_block_bytes(agents_path)
                self.assertLessEqual(aw_block_bytes, AW_BLOCK_BUDGET_BYTES)

                parsed = engine.parse_aw_block(agents_path.read_text(encoding="utf-8"))
                self.assertTrue(parsed.found and not parsed.ambiguous)
                block_body = "\n".join(s.body for s in parsed.sections)
                self.assertNotIn(".aw/", block_body)
                for rel_wf in RELOCATED_WORKFLOW_RELPATHS:
                    installed_wf = target / ".agents" / "workflows" / rel_wf
                    self.assertTrue(installed_wf.is_file(), f"Missing {installed_wf}")
                    self.assertGreater(installed_wf.stat().st_size, 0)

                dangles = doctor.probe_installed_doc_references(target)
                self.assertEqual(dangles, [])


# ---------------------------------------------------------------------------
# E-02: Alternate layouts and storage modes (legacy, companion, clean-delta)
# ---------------------------------------------------------------------------


@pytest.mark.core
def test_legacy_layout_install_meets_budget_zero_aw_leaks_and_zero_dangles(
    tmp_path: Path,
) -> None:
    """E-02.1: Legacy .agents/ layout stays <= 8,192 B, leaks zero .aw/ paths, resolves all refs, and has 0 dangles."""
    repo = support.clone_template_git_repo(tmp_path / "legacy_repo", with_commit=False)
    wf_dir = repo / ".agents" / "workflows"
    wf_dir.mkdir(parents=True)
    (wf_dir / "index.md").write_text("# Workflows\n", encoding="utf-8")

    with _isolated_home_env(tmp_path) as env_dirs:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            result = engine.install_into_repo(
                repo,
                support.SOURCE_WORKFLOWS,
                dry_run=False,
                backup=False,
                prune=False,
                yes=True,
                no_color=True,
                target_layout="legacy",
                register=False,
            )
        assert not result.get("errors"), result
        assert not (env_dirs["aw_home"] / "config" / "registry.json").exists()

        agents_path = repo / "AGENTS.md"
        assert agents_path.is_file()
        aw_block_bytes = _measure_aw_block_bytes(agents_path)
        assert (
            aw_block_bytes <= AW_BLOCK_BUDGET_BYTES
        ), f"Legacy layout aw:block is {aw_block_bytes} B (> {AW_BLOCK_BUDGET_BYTES} B)"

        agents_text = agents_path.read_text(encoding="utf-8")
        parsed = engine.parse_aw_block(agents_text)
        assert parsed.found and not parsed.ambiguous
        block_body = "\n".join(s.body for s in parsed.sections)

        # Must use .agents/workflows/... paths with zero .aw/ path leaks.
        assert ".agents/workflows/" in block_body
        assert ".aw/" not in block_body

        concrete_paths = _extract_concrete_paths(block_body, r"\.agents/")
        assert len(concrete_paths) >= 15
        for rel in concrete_paths:
            dest = repo / rel
            assert dest.exists(), f"Legacy referenced path missing on disk: {rel}"
            if not rel.endswith("/"):
                assert dest.is_file(), f"Expected file for {rel}"
                assert dest.stat().st_size > 0, f"Empty file for {rel}"

        for rel_wf in RELOCATED_WORKFLOW_RELPATHS:
            wf_path = repo / ".agents" / "workflows" / rel_wf
            assert wf_path.is_file() and wf_path.stat().st_size > 0

        dangles = doctor.probe_installed_doc_references(repo)
        assert dangles == [], f"Unexpected legacy dangling references: {dangles}"


@pytest.mark.core
def test_companion_records_mode_preserves_rule_compact_budget_and_no_local_records(
    tmp_path: Path,
) -> None:
    """E-02.2: Companion records mode retains storage rule, stays compact, writes no target .aw/records/, and has 0 dangles."""
    target = support.clone_template_git_repo(
        tmp_path / "companion_target", with_commit=False
    )
    companion = support.clone_template_git_repo(
        tmp_path / "companion_repo", with_commit=False
    )

    cfg_dir = target / ".aw" / "config"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    (cfg_dir / "project.json").write_text(
        json.dumps(
            {
                "schema_version": 2,
                "preset": "public-target-private-companion",
                "role": "target",
                "placements": {
                    "system": "target-tracked",
                    "config_project": "target-tracked",
                    "config_local": "home-untracked",
                    "state_durable": "companion-tracked",
                    "state_runtime": "home-untracked",
                    "records": "companion-tracked",
                },
                "git_policies": {
                    "system": "target-git",
                    "config_project": "target-git",
                    "config_local": "untracked",
                    "state_durable": "companion-git",
                    "state_runtime": "untracked",
                    "records": "companion-git",
                },
                "delivery_mode": "tracked",
                "records_backend": "companion",
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    (cfg_dir / "local.json").write_text(
        json.dumps(
            {
                "schema_version": 2,
                "companion_dir": str(companion),
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    with _isolated_home_env(tmp_path) as env_dirs:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            result = engine.install_into_repo(
                target,
                support.SOURCE_WORKFLOWS,
                dry_run=False,
                backup=False,
                prune=False,
                yes=True,
                no_color=True,
                target_layout="aw",
                register=False,
            )
        assert not result.get("errors"), result
        assert not (env_dirs["aw_home"] / "config" / "registry.json").exists()

        # Target must have NO target-local .aw/records/ directory; records live in companion.
        assert not (
            target / ".aw" / "records"
        ).exists(), "Companion install must not create target-local .aw/records/"
        resolved_records = project_context.project_records_dir(target)
        assert resolved_records.resolve() == (companion / "records").resolve()
        assert (companion / "records" / "README.md").is_file()
        assert (companion / "records" / "plans" / "README.md").is_file()
        assert (companion / "records" / "research" / "README.md").is_file()

        # Target .aw/.gitignore must anchor-ignore /records/.
        aw_gi = (target / ".aw" / ".gitignore").read_text(encoding="utf-8")
        assert "/records/" in aw_gi

        # Target AGENTS.md must retain the companion storage rule and stay compact.
        agents_path = target / "AGENTS.md"
        assert agents_path.is_file()
        agents_text = agents_path.read_text(encoding="utf-8")
        parsed = engine.parse_aw_block(agents_text)
        assert parsed.found and not parsed.ambiguous
        block_body = "\n".join(s.body for s in parsed.sections)

        assert "public-target-private-companion" in block_body
        assert "aw path records" in block_body
        assert "do NOT write to target-local `.aw/records/`" in block_body
        assert "Never stage or commit `.aw/records/`" in block_body

        # Measure exact UTF-8 byte count including the conditional companion section
        # and verify comfortable 32,768-byte headroom.
        companion_aw_block_bytes = _measure_aw_block_bytes(agents_path)
        standard_aw_block_bytes = int(
            walktest_baseline.measure_instruction_bytes(
                engine.agents_managed_block(target_layout="aw").encode("utf-8")
            )["aw_block_bytes"]
        )
        companion_section_delta = companion_aw_block_bytes - standard_aw_block_bytes
        assert 550 <= companion_section_delta <= 750, (
            f"Expected ~636-byte conditional companion section delta, got "
            f"{companion_section_delta} B (companion={companion_aw_block_bytes} B, "
            f"standard={standard_aw_block_bytes} B)"
        )
        assert companion_aw_block_bytes <= AW_BLOCK_BUDGET_BYTES + 750
        headroom = CODEX_DEFAULT_LIMIT_BYTES - companion_aw_block_bytes
        assert headroom >= 20000, (
            f"Expected comfortable 32,768-byte headroom (>= 20,000 B), got {headroom} B "
            f"(aw:block={companion_aw_block_bytes} B)"
        )

        # All non-records paths referenced in aw:block resolve in target; all records paths resolve in companion.
        for rel in _extract_concrete_paths(block_body, r"\.aw/"):
            if rel == ".aw/records/":
                assert resolved_records.is_dir()
            elif rel.startswith(".aw/records/"):
                sub = rel[len(".aw/records/") :]
                comp_dest = resolved_records / sub
                assert (
                    comp_dest.exists()
                ), f"Companion records destination missing: {rel} -> {comp_dest}"
            else:
                target_dest = target / rel
                assert (
                    target_dest.exists()
                ), f"Target destination missing in companion install: {rel}"

        dangles = doctor.probe_installed_doc_references(target)
        assert dangles == [], f"Unexpected dangling refs in companion mode: {dangles}"


@pytest.mark.core
def test_clean_delta_install_zero_target_writes_and_complete_home_bundle(
    tmp_path: Path,
) -> None:
    """E-02.3: --preset completely-clean-target writes zero bytes to target and lands full bundle in AW_HOME."""
    target = support.clone_template_git_repo(
        tmp_path / "clean_target", with_commit=True
    )
    home = tmp_path / "clean_home"
    aw_home = home / ".aw"
    home.mkdir(parents=True, exist_ok=True)
    aw_home.mkdir(parents=True, exist_ok=True)

    # Capture complete pre-install snapshot of the target repository.
    files_before, dirs_before = _snapshot_tree_outside_git(target)
    exclude_path = target / ".git" / "info" / "exclude"
    exclude_before = exclude_path.read_bytes() if exclude_path.is_file() else None
    status_before = subprocess.run(
        ["git", "status", "--porcelain", "--ignored"],
        cwd=str(target),
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    ls_files_before = subprocess.run(
        ["git", "ls-files"],
        cwd=str(target),
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    head_before = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=str(target),
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()

    res = _run_aw_subprocess(
        [
            "install",
            str(target),
            "--preset",
            "completely-clean-target",
            "-y",
            "--no-interactive",
        ],
        cwd=target,
        home=home,
        aw_home=aw_home,
    )
    assert res.returncode == 0, (
        f"clean-delta install failed (rc={res.returncode}):\n"
        f"STDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}"
    )

    # Assert ZERO files, directories, or bytes created or modified inside the target repository.
    files_after, dirs_after = _snapshot_tree_outside_git(target)
    exclude_after = exclude_path.read_bytes() if exclude_path.is_file() else None
    status_after = subprocess.run(
        ["git", "status", "--porcelain", "--ignored"],
        cwd=str(target),
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    ls_files_after = subprocess.run(
        ["git", "ls-files"],
        cwd=str(target),
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    head_after = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=str(target),
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()

    assert files_after == files_before
    assert dirs_after == dirs_before
    assert exclude_after == exclude_before
    assert status_after == status_before == ""
    assert ls_files_after == ls_files_before
    assert head_after == head_before
    assert not (target / ".aw").exists()
    assert not (target / "AGENTS.md").exists()

    # Assert the framework bundle landed cleanly under $AW_HOME/projects/<project_id>/system/.
    project_id = project_context._derive_project_id(str(target.resolve()))
    home_sys = aw_home / "projects" / project_id / "system"
    assert home_sys.is_dir(), f"Expected clean-delta system bundle at {home_sys}"

    for core_file in (
        "VERSION",
        "managed-sections.json",
        "layout.json",
        "layout.schema.json",
        "workflows/index.md",
    ):
        fp = home_sys / core_file
        assert fp.is_file(), f"Missing clean-delta bundle file: {fp}"
        assert fp.stat().st_size > 0, f"Empty clean-delta bundle file: {fp}"

    # Verify JSON bundle metadata parses cleanly.
    json.loads((home_sys / "managed-sections.json").read_text(encoding="utf-8"))
    json.loads((home_sys / "layout.json").read_text(encoding="utf-8"))

    # Verify every relocated workflow body and shipped README template landed in the home bundle.
    for rel_wf in RELOCATED_WORKFLOW_RELPATHS:
        wf_path = home_sys / "workflows" / rel_wf
        assert (
            wf_path.is_file()
        ), f"Missing relocated workflow in clean-delta bundle: {rel_wf}"
        assert wf_path.stat().st_size > 0

    for rel_tmpl in SHIPPED_TEMPLATE_RELPATHS:
        tmpl_path = home_sys / "workflows" / rel_tmpl
        assert (
            tmpl_path.is_file()
        ), f"Missing template in clean-delta bundle: {rel_tmpl}"
        assert tmpl_path.stat().st_size > 0


if __name__ == "__main__":
    unittest.main()
