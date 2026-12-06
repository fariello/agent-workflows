"""Behavioral tests for the legacy Kind CLI option renames and --kind aliases.

IPD 95jip-sef30 / E-02, V-02 (spec 45xew-rij49 section 5.4):
  - `aw ipd scaffold`: `--plan-role` (alias `--kind`)
  - `aw research new`: `--research-kind` (alias `--kind`)
  - `aw research mv`: `--research-kind` (alias `--kind`)
  - `aw prompts new`: `--prompt-kind` (alias `--kind`)
"""

from __future__ import annotations

import argparse
import io
import shutil
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import pytest

from agent_workflows import artifact_meta as _meta
from agent_workflows import cli, command_surface
from agent_workflows.migrations import chain as _chain

pytestmark = pytest.mark.core


def _run_cli(argv: list[str]) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        try:
            rc = cli.main(argv)
        except SystemExit as exc:
            rc = exc.code if isinstance(exc.code, int) else 2
    return rc, out.getvalue(), err.getvalue()


def _make_schema2_repo(prefix: str) -> Path:
    root = Path(tempfile.mkdtemp(prefix=prefix))
    _chain.write_metadata_schema(root, 2)
    (root / ".aw" / "records" / "plans" / "pending").mkdir(parents=True, exist_ok=True)
    (root / ".aw" / "records" / "research" / "working").mkdir(
        parents=True, exist_ok=True
    )
    (root / ".aw" / "records" / "prompts" / "pending").mkdir(
        parents=True, exist_ok=True
    )
    return root


def _read_single_meta(repo_root: Path) -> _meta.State:
    logs = sorted((repo_root / ".aw" / "records" / "meta").glob("*.jsonl"))
    if len(logs) != 1:
        raise AssertionError(f"Expected 1 meta log in {repo_root}, found {logs!r}")
    return _meta.read(logs[0].stem, project_context=_meta.legacy_context(repo_root))


def _parser_for(
    root_parser: argparse.ArgumentParser, tokens: list[str]
) -> argparse.ArgumentParser:
    curr = root_parser
    for tok in tokens:
        found = None
        for action in curr._actions:
            if isinstance(action, argparse._SubParsersAction) and tok in action.choices:
                found = action.choices[tok]
                break
        if found is None:
            raise AssertionError(f"Subparser not found for {tokens!r} at {tok!r}")
        curr = found
    return curr


class KindOptionRenamesTests(unittest.TestCase):
    """Verify each renamed option and its --kind alias produce the same result."""

    def _new_repo(self) -> Path:
        root = _make_schema2_repo("aw_test_kind_renames_")
        self.addCleanup(lambda: shutil.rmtree(root, ignore_errors=True))
        return root

    def test_ipd_scaffold_plan_role_and_kind_alias(self) -> None:
        for role, order in (("child", "1"), ("orchestrator", "0")):
            repo_new = self._new_repo()
            repo_alias = self._new_repo()

            common_args = [
                "--title",
                f"Verify {role} plan role alias parity",
                "--set",
                "roletest",
                "--order",
                order,
                "--author",
                "tester",
                "--priority",
                "medium",
                "--work-kind",
                "feature",
                "--apply",
            ]
            rc_new, out_new, err_new = _run_cli(
                [
                    "ipd",
                    "scaffold",
                    "--dir",
                    str(repo_new),
                    "--plan-role",
                    role,
                    *common_args,
                ]
            )
            rc_alias, out_alias, err_alias = _run_cli(
                [
                    "ipd",
                    "scaffold",
                    "--dir",
                    str(repo_alias),
                    "--kind",
                    role,
                    *common_args,
                ]
            )
            self.assertEqual(rc_new, 0, out_new + err_new)
            self.assertEqual(rc_alias, 0, out_alias + err_alias)

            new_files = list(
                (repo_new / ".aw" / "records" / "plans" / "pending").glob("*.ipd.md")
            )
            alias_files = list(
                (repo_alias / ".aw" / "records" / "plans" / "pending").glob("*.ipd.md")
            )
            self.assertEqual(len(new_files), 1)
            self.assertEqual(len(alias_files), 1)

            state_new = _read_single_meta(repo_new)
            state_alias = _read_single_meta(repo_alias)
            self.assertEqual(state_new.fields.get("plan_role"), role)
            self.assertEqual(state_alias.fields.get("plan_role"), role)
            self.assertEqual(state_new.status, state_alias.status)
            self.assertEqual(state_new.set_id, state_alias.set_id)
            self.assertEqual(state_new.order_nn, state_alias.order_nn)
            self.assertEqual(
                new_files[0]
                .read_text(encoding="utf-8")
                .replace(state_new.id6, "<ID6>"),
                alias_files[0]
                .read_text(encoding="utf-8")
                .replace(state_alias.id6, "<ID6>"),
            )

        # Omitting both refuses with exit 2 and names --plan-role.
        repo_miss = self._new_repo()
        rc_miss, out_miss, err_miss = _run_cli(
            [
                "ipd",
                "scaffold",
                "--dir",
                str(repo_miss),
                "--title",
                "Missing role",
                "--set",
                "roletest",
                "--order",
                "1",
            ]
        )
        self.assertEqual(rc_miss, 2)
        self.assertIn("--plan-role", out_miss + err_miss)

    def test_research_new_research_kind_and_kind_alias(self) -> None:
        repo_new = self._new_repo()
        repo_alias = self._new_repo()

        common_args = [
            "--slug",
            "alias-check",
            "--set",
            "rktest",
            "--date",
            "20261130",
            "--summary",
            "Verify research kind alias parity",
            "--apply",
        ]
        rc_new, out_new, err_new = _run_cli(
            [
                "research",
                "new",
                str(repo_new),
                "--research-kind",
                "findings",
                *common_args,
            ]
        )
        rc_alias, out_alias, err_alias = _run_cli(
            ["research", "new", str(repo_alias), "--kind", "findings", *common_args]
        )
        self.assertEqual(rc_new, 0, out_new + err_new)
        self.assertEqual(rc_alias, 0, out_alias + err_alias)

        new_files = list(
            (repo_new / ".aw" / "records" / "research").rglob("*.findings.md")
        )
        alias_files = list(
            (repo_alias / ".aw" / "records" / "research").rglob("*.findings.md")
        )
        self.assertEqual(len(new_files), 1, out_new + err_new)
        self.assertEqual(len(alias_files), 1, out_alias + err_alias)

        state_new = _read_single_meta(repo_new)
        state_alias = _read_single_meta(repo_alias)
        self.assertEqual(state_new.fields.get("research_kind"), "findings")
        self.assertEqual(state_alias.fields.get("research_kind"), "findings")
        self.assertEqual(state_new.set_id, state_alias.set_id)
        self.assertEqual(
            new_files[0].read_text(encoding="utf-8").replace(state_new.id6, "<ID6>"),
            alias_files[0]
            .read_text(encoding="utf-8")
            .replace(state_alias.id6, "<ID6>"),
        )

        # Omitting both refuses with exit 2 and names --research-kind.
        rc_miss, out_miss, err_miss = _run_cli(
            ["research", "new", str(repo_new), "--slug", "missing-kind"]
        )
        self.assertEqual(rc_miss, 2)
        self.assertIn("--research-kind", out_miss + err_miss)

    def test_research_mv_research_kind_and_kind_alias(self) -> None:
        repo_new = self._new_repo()
        repo_alias = self._new_repo()

        for repo in (repo_new, repo_alias):
            rc, out, err = _run_cli(
                [
                    "research",
                    "new",
                    str(repo),
                    "--research-kind",
                    "findings",
                    "--slug",
                    "mv-check",
                    "--set",
                    "mvtest",
                    "--date",
                    "20261130",
                    "--summary",
                    "Move target",
                    "--apply",
                ]
            )
            self.assertEqual(rc, 0, out + err)

        id_new = _read_single_meta(repo_new).id6
        id_alias = _read_single_meta(repo_alias).id6

        rc_new, out_new, err_new = _run_cli(
            [
                "research",
                "mv",
                id_new,
                "--dir",
                str(repo_new),
                "--research-kind",
                "survey",
                "--apply",
            ]
        )
        rc_alias, out_alias, err_alias = _run_cli(
            [
                "research",
                "mv",
                id_alias,
                "--dir",
                str(repo_alias),
                "--kind",
                "survey",
                "--apply",
            ]
        )
        self.assertEqual(rc_new, 0, out_new + err_new)
        self.assertEqual(rc_alias, 0, out_alias + err_alias)

        moved_new = list(
            (repo_new / ".aw" / "records" / "research").rglob("*.survey.md")
        )
        moved_alias = list(
            (repo_alias / ".aw" / "records" / "research").rglob("*.survey.md")
        )
        self.assertEqual(len(moved_new), 1)
        self.assertEqual(len(moved_alias), 1)

        state_new = _read_single_meta(repo_new)
        state_alias = _read_single_meta(repo_alias)
        self.assertEqual(state_new.fields.get("research_kind"), "survey")
        self.assertEqual(state_alias.fields.get("research_kind"), "survey")
        self.assertEqual(
            moved_new[0].name.replace(id_new, "<ID6>"),
            moved_alias[0].name.replace(id_alias, "<ID6>"),
        )

    def test_prompts_new_prompt_kind_and_kind_alias(self) -> None:
        repo_new = self._new_repo()
        repo_alias = self._new_repo()

        common_args = [
            "--slug",
            "prompt-alias",
            "--set",
            "pktest",
            "--date",
            "2026-11-30",
            "--summary",
            "Verify prompt kind alias parity",
            "--apply",
        ]
        rc_new, out_new, err_new = _run_cli(
            [
                "prompts",
                "new",
                "--dir",
                str(repo_new),
                "--prompt-kind",
                "run-once",
                *common_args,
            ]
        )
        rc_alias, out_alias, err_alias = _run_cli(
            [
                "prompts",
                "new",
                "--dir",
                str(repo_alias),
                "--kind",
                "run-once",
                *common_args,
            ]
        )
        self.assertEqual(rc_new, 0, out_new + err_new)
        self.assertEqual(rc_alias, 0, out_alias + err_alias)

        new_files = list(
            (repo_new / ".aw" / "records" / "prompts" / "pending").glob("*.prompt.md")
        )
        alias_files = list(
            (repo_alias / ".aw" / "records" / "prompts" / "pending").glob("*.prompt.md")
        )
        self.assertEqual(len(new_files), 1)
        self.assertEqual(len(alias_files), 1)

        state_new = _read_single_meta(repo_new)
        state_alias = _read_single_meta(repo_alias)
        self.assertEqual(state_new.fields.get("prompt_kind"), "run-once")
        self.assertEqual(state_alias.fields.get("prompt_kind"), "run-once")
        self.assertEqual(
            new_files[0].read_text(encoding="utf-8").replace(state_new.id6, "<ID6>"),
            alias_files[0]
            .read_text(encoding="utf-8")
            .replace(state_alias.id6, "<ID6>"),
        )

        # Default without either flag is "research".
        repo_default = self._new_repo()
        rc_def, out_def, err_def = _run_cli(
            ["prompts", "new", "--dir", str(repo_default), *common_args]
        )
        self.assertEqual(rc_def, 0, out_def + err_def)
        self.assertEqual(
            _read_single_meta(repo_default).fields.get("prompt_kind"), "research"
        )

        # Unrecognized value refuses with exit 2 and names --prompt-kind.
        rc_bad, out_bad, err_bad = _run_cli(
            [
                "prompts",
                "new",
                "--dir",
                str(repo_default),
                "--prompt-kind",
                "bogus",
                "--slug",
                "bad",
            ]
        )
        self.assertEqual(rc_bad, 2)
        self.assertIn("--prompt-kind", out_bad + err_bad)

    def test_help_and_command_surface_for_renamed_kind_options(self) -> None:
        parser = cli._build_parser()
        expected = [
            ("ipd scaffold", ["ipd", "scaffold"], "--plan-role"),
            ("research new", ["research", "new"], "--research-kind"),
            ("research mv", ["research", "mv"], "--research-kind"),
            ("prompts new", ["prompts", "new"], "--prompt-kind"),
        ]
        for cmd_name, tokens, new_flag in expected:
            rc, out, err = _run_cli([*tokens, "--help"])
            self.assertEqual(rc, 0, out + err)
            self.assertIn(new_flag, out, f"{cmd_name} --help missing {new_flag}")
            self.assertIn("--kind", out, f"{cmd_name} --help missing --kind alias")

            decl = command_surface.get_declaration(cmd_name)
            self.assertIsNotNone(decl, f"missing CommandDeclaration for {cmd_name}")
            assert decl is not None
            self.assertIn(new_flag, decl.legacy_flags)
            self.assertIn("--kind", decl.legacy_flags)

            sub_p = _parser_for(parser, tokens)
            accepted = {
                opt
                for action in sub_p._actions
                for opt in getattr(action, "option_strings", ())
            }
            self.assertIn(new_flag, accepted)
            self.assertIn("--kind", accepted)
            self.assertEqual(set(decl.legacy_flags) - accepted, set())
