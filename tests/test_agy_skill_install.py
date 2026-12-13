"""Antigravity skill install coverage, and pruning of the retired `aw` router skill.

DECISIONS.md D178 removed the `/aw` dispatcher, including its `.agents/skills/aw/` router skill
package. Every manifest workflow keeps its own `.agents/skills/<verb>/SKILL.md`, and non-catalog
workflows trigger on `/aw-<verb>`.
"""

from __future__ import annotations

import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from agent_workflows import engine, host_adapters, manifest
from agent_workflows.host_capability_registry import HostCapabilityRegistry
from tests.support import SOURCE_WORKFLOWS, init_repo

# The retired router package as a pre-2.0.0 install wrote it (only the shape matters to prune).
_LEGACY_ROUTER_FILES = {
    ".agents/skills/aw/SKILL.md": (
        "---\n"
        "name: aw\n"
        "description: Use when the user invokes the aw slash command or asks to run any "
        "repository workflow. Do not use for unrelated requests or when no workflow action "
        "was requested.\n"
        "---\n\n"
        "# Skill: aw\n\n"
        "Read the workflow manifest @.aw/system/workflows/index.md.\n"
    ),
    ".agents/skills/aw/reference/canonical-body.md": "# canonical body of the aw router\n",
}


def _install(repo: Path, *, yes: bool) -> tuple[dict, str]:
    buf = io.StringIO()
    with redirect_stdout(buf):
        result = engine.install_into_repo(
            repo, SOURCE_WORKFLOWS, yes=yes, no_color=True
        )
    return result, buf.getvalue()


class AgySkillInstallTests(unittest.TestCase):
    """Skill packages emitted by a real install, with no `aw` router package."""

    def test_install_emits_no_aw_router_skill(self) -> None:
        """A real install writes no .agents/skills/aw/ package and records none in the manifest."""
        with tempfile.TemporaryDirectory() as td:
            repo = init_repo(Path(td))
            _install(repo, yes=True)

            self.assertFalse((repo / ".agents" / "skills" / "aw").exists())
            self.assertTrue(
                (repo / ".agents" / "skills" / "verify" / "SKILL.md").is_file()
            )

            mf = manifest.load(manifest.resolve_manifest_path(repo))
            self.assertEqual(
                [k for k in mf.files if k.startswith(".agents/skills/aw/")], []
            )

    def test_install_idempotence(self) -> None:
        """A second install leaves every installed skill package byte-identical."""
        with tempfile.TemporaryDirectory() as td:
            repo = init_repo(Path(td))
            _install(repo, yes=True)
            skills = repo / ".agents" / "skills"
            before = {
                p.relative_to(skills).as_posix(): p.read_bytes()
                for p in skills.rglob("*")
                if p.is_file()
            }
            _install(repo, yes=True)
            after = {
                p.relative_to(skills).as_posix(): p.read_bytes()
                for p in skills.rglob("*")
                if p.is_file()
            }
            self.assertEqual(before, after)

    def test_bundle_has_one_package_per_workflow_and_no_router(self) -> None:
        """The adapter bundle emits exactly one package per manifest row, none named `aw`."""
        workflows = engine.parse_manifest(SOURCE_WORKFLOWS)
        bundle = host_adapters.generate_adapter_bundle(
            workflows, SOURCE_WORKFLOWS, HostCapabilityRegistry()
        )
        names = [pkg.name for pkg in bundle.skill_packages]
        self.assertEqual(len(names), len(workflows))
        self.assertEqual(sorted(names), sorted(w.command for w in workflows))
        self.assertNotIn("aw", names)
        self.assertFalse(
            any(path.startswith(".agents/skills/aw/") for path in bundle.skill_files())
        )

    def test_non_catalog_skills_trigger_on_aw_verb(self) -> None:
        """Non-catalog skills name their `/aw-<verb>` command; catalog rows keep their wording."""
        workflows = engine.parse_manifest(SOURCE_WORKFLOWS)
        for w in workflows:
            pkg = host_adapters.build_skill_package(w)
            with self.subTest(command=w.command):
                if engine.is_concern_catalog_row(w):
                    self.assertNotIn("/aw-", pkg.trigger_description)
                    self.assertTrue(
                        pkg.trigger_description.startswith(
                            f"Use when the user asks to {w.command} "
                        )
                    )
                else:
                    self.assertTrue(
                        pkg.trigger_description.startswith(
                            f"Use when the user invokes /aw-{w.command} "
                        ),
                        pkg.trigger_description,
                    )
                self.assertIn("Do not use", pkg.trigger_description)
                self.assertEqual(host_adapters.validate_skill_package(pkg), [])

    def test_skill_package_uniqueness_guard(self) -> None:
        """The package-name uniqueness guard rejects a duplicate package name."""
        workflows = engine.parse_manifest(SOURCE_WORKFLOWS)
        packages = [
            host_adapters.build_skill_package(w)
            for w in workflows
            if host_adapters.classify_discovery_policy(w)
            == host_adapters.POLICY_SKILL_ENTRY_POINT
        ]
        host_adapters.guard_skill_package_collision(packages)

        with self.assertRaises(host_adapters.AdapterGenerationError) as ctx:
            host_adapters.guard_skill_package_collision(packages + [packages[0]])
        self.assertIn(packages[0].name, str(ctx.exception))

    def test_install_emits_skill_for_every_manifest_workflow(self) -> None:
        """Install emits .agents/skills/<cmd>/SKILL.md for every workflow (including setup-repo)."""
        with tempfile.TemporaryDirectory() as td:
            repo = init_repo(Path(td))
            _install(repo, yes=True)

            workflows = engine.parse_manifest(SOURCE_WORKFLOWS)
            expected_core = {
                "setup-repo",
                "verify",
                "plan-review",
                "spec",
                "release-review",
                "scaffold",
            }
            for cmd in expected_core:
                skill_md = repo / ".agents" / "skills" / cmd / "SKILL.md"
                self.assertTrue(
                    skill_md.is_file(), f"Expected skill package missing: {skill_md}"
                )

            bundle = host_adapters.generate_adapter_bundle(
                workflows, SOURCE_WORKFLOWS, HostCapabilityRegistry()
            )
            host_adapters.guard_skill_package_collision(bundle.skill_packages)
            emitted_names = {pkg.name for pkg in bundle.skill_packages}
            for w in workflows:
                self.assertIn(w.command, emitted_names)
                skill_md = repo / ".agents" / "skills" / w.command / "SKILL.md"
                self.assertTrue(
                    skill_md.is_file(), f"Missing installed skill for {w.command}"
                )
            for pkg in bundle.skill_packages:
                self.assertEqual(
                    host_adapters.validate_skill_package(pkg),
                    [],
                    f"Skill package {pkg.name} failed validation",
                )
                self.assertTrue(pkg.within_budget(), f"{pkg.name} exceeded budget")

    def test_antigravity_host_mapping(self) -> None:
        """Unit test: verify E-04 antigravity mapping to router and v1 hosts."""
        registry = HostCapabilityRegistry()
        adapter = host_adapters.build_host_adapter("antigravity", registry, "1.0.0")
        d = adapter.to_dict()

        self.assertEqual(d["role_map"].get("skill"), "router")
        self.assertTrue(d["is_v1"])
        self.assertIn("skill", d["unverified_features"])
        self.assertNotIn("skill", d["supported_features"])


class LegacyRouterSkillPruneTests(unittest.TestCase):
    """Upgrading a pre-2.0.0 install removes the retired `aw` router skill package completely."""

    def _upgrade(self, repo: Path, *, record_in_manifest: bool) -> tuple[dict, str]:
        _install(repo, yes=True)
        for rel, content in _LEGACY_ROUTER_FILES.items():
            path = repo / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
        mf_path = manifest.resolve_manifest_path(repo)
        if record_in_manifest:
            mf = manifest.load(mf_path)
            for rel, content in _LEGACY_ROUTER_FILES.items():
                mf.record(rel, content, kind="skill", host="antigravity")
            manifest.save(mf, mf_path)
        return _install(repo, yes=False)

    def _assert_router_gone(self, repo: Path, result: dict, output: str) -> None:
        for rel in _LEGACY_ROUTER_FILES:
            self.assertFalse((repo / rel).exists(), rel)
            self.assertTrue(
                any(p.startswith(rel + " [") for p in result["pruned"]), rel
            )
        self.assertFalse((repo / ".agents" / "skills" / "aw").exists())
        self.assertTrue((repo / ".agents" / "skills").is_dir())
        self.assertTrue((repo / ".agents" / "skills" / "verify" / "SKILL.md").is_file())
        self.assertNotIn("has manual modifications", output)
        mf = manifest.load(manifest.resolve_manifest_path(repo))
        self.assertEqual(
            [k for k in mf.files if k.startswith(".agents/skills/aw/")], []
        )

    def test_git_repo_upgrade_prunes_router_package_and_manifest_entries(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = init_repo(Path(td) / "target")
            result, output = self._upgrade(repo, record_in_manifest=True)
            self.assertTrue(result["use_git"])
            self._assert_router_gone(repo, result, output)

    def test_non_git_repo_upgrade_prunes_router_package_without_manifest_record(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td) / "target"
            repo.mkdir()
            result, output = self._upgrade(repo, record_in_manifest=False)
            self.assertFalse(result["use_git"])
            self._assert_router_gone(repo, result, output)


if __name__ == "__main__":
    unittest.main()
