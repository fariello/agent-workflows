"""Tests for the agent_workflows CLI verbs (IPD-2 Batch D).

Covers AC-4 (install all report + isolation), AC-5 (list/status states), AC-10 (setup
non-interactive), AC-14 (uninstall), AC-15 (NO_COLOR / non-TTY plain output). Runs the CLI
in-process via cli.main(argv), capturing stdout, with XDG_CONFIG_HOME pointed at a temp dir
so no real config is touched. Stdlib unittest only.
"""

from __future__ import annotations

import pytest

import argparse
import io
import json
import os
import re
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from tests.support import clone_template_git_repo, run_cli_inproc
from agent_workflows import cli, config as CFG
from tests.record_builder import RecordBuilder

# Heavy subprocess/install suite; excluded from the fast default run (see pyproject addopts
# `-m "not slow and not livecorpus"`, deselecting `slow` and `livecorpus`). Run with `make test-all`.
pytestmark = pytest.mark.slow

_ANSI = re.compile(r"\033\[[0-9;]*m")


def _run(argv, *, cwd=None):
    """Run the CLI in-process via support.run_cli_inproc; return (exit_code, stdout)."""

    res = run_cli_inproc(
        argv,
        cwd=os.getcwd() if cwd is None else os.fspath(cwd),
        env=dict(os.environ),
        preserve_stdin=True,
    )
    return res.returncode, res.stdout


class CliTestBase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.base = Path(self._tmp.name)
        self._old_xdg = os.environ.get("XDG_CONFIG_HOME")
        os.environ["XDG_CONFIG_HOME"] = str(self.base / "cfg")
        self._old_aw_config_dir = os.environ.get("AW_CONFIG_DIR")
        os.environ.pop("AW_CONFIG_DIR", None)
        # Force plain output for deterministic assertions unless a test overrides.
        self._old_nocolor = os.environ.get("NO_COLOR")
        os.environ["NO_COLOR"] = "1"

    def tearDown(self):
        if self._old_xdg is None:
            os.environ.pop("XDG_CONFIG_HOME", None)
        else:
            os.environ["XDG_CONFIG_HOME"] = self._old_xdg
        if self._old_aw_config_dir is None:
            os.environ.pop("AW_CONFIG_DIR", None)
        else:
            os.environ["AW_CONFIG_DIR"] = self._old_aw_config_dir
        if self._old_nocolor is None:
            os.environ.pop("NO_COLOR", None)
        else:
            os.environ["NO_COLOR"] = self._old_nocolor
        self._tmp.cleanup()

    def _repo(self, name):
        return clone_template_git_repo(self.base / name, with_commit=False)

    def _installed_repo(self, name: str) -> Path:
        from tests.repo_template import copy_installed_template_repo

        repo = self.base / name
        copy_installed_template_repo(repo, preset="private-target")
        return repo


class InstallVerbTests(CliTestBase):
    def test_install_single_repo_yes(self):
        repo = self._repo("solo")
        code, out = _run(["install", str(repo), "--yes"])
        self.assertEqual(code, 0, out)
        self.assertTrue((repo / ".aw/system/VERSION").is_file())
        self.assertFalse((repo / ".agents/workflows").exists())
        self.assertIn("OK", out)

    def test_install_all_reports_and_isolates(self):
        # Two good repos + one config entry that does not exist -> reported, not fatal.
        a = self._repo("a")
        b = self._repo("b")
        cfg = CFG.default_config()
        CFG.set_repo_setting(
            cfg, "installed", [str(a), str(b), str(self.base / "ghost")]
        )
        CFG.save(cfg)
        code, out = _run(["install", "all", "--yes"])
        # a and b install; ghost is skipped (not a directory) -> nothing silent.
        self.assertIn("Summary", out)
        self.assertTrue((a / ".aw/system/VERSION").is_file())
        self.assertTrue((b / ".aw/system/VERSION").is_file())
        self.assertIn("SKIP", out)  # ghost reported

    def test_install_all_empty_config_warns(self):
        code, out = _run(["install", "all", "--yes"])
        self.assertEqual(code, 1)
        self.assertIn("No repos", out)

    def test_install_all_isolates_systemexit(self):
        # F8 (D85): install_into_repo -> install_all can raise SystemExit (BaseException, not
        # Exception). `install all` must isolate it per-repo (R-4): one repo raising SystemExit must
        # NOT abort the batch; the second repo must still be attempted.
        from unittest import mock

        a = self._repo("a")
        b = self._repo("b")
        cfg = CFG.default_config()
        CFG.set_repo_setting(cfg, "installed", [str(a), str(b)])
        CFG.save(cfg)

        calls = []

        def fake_install(repo, *args, **kwargs):
            calls.append(Path(repo).name)
            if Path(repo).name == "a":
                raise SystemExit("simulated dir-conflict in repo a")
            # Full result shape: the shared _install_one shell now runs print_summary +
            # prompt_and_run_commit, which read all these keys (D85 install parity).
            return {
                "installed": [],
                "skipped": [],
                "pruned": [],
                "migrated": [],
                "artifacts": [],
                "agents_status": {},
                "gitignore_status": "",
                "backups_ignore_status": "",
                "use_git": False,
                "version": "test",
            }

        with mock.patch(
            "agent_workflows.engine.install_into_repo", side_effect=fake_install
        ):
            with mock.patch(
                "agent_workflows.engine.run_git_diagnostics", return_value=True
            ):
                code, out = _run(["install", "all", "--yes"])
        # Both repos were attempted despite a raising SystemExit (isolation held).
        self.assertEqual(sorted(calls), ["a", "b"])
        self.assertIn("fail", out.lower())

    def test_install_all_yes_commits_and_leaves_no_dirty(self):
        # D85 root-cause regression: `aw install all --yes` must COMMIT each repo and leave NO
        # staged-but-uncommitted files (the bug left a 30-repo fleet silently dirty).
        from tests.support import git

        a = self._repo("a")
        b = self._repo("b")
        cfg = CFG.default_config()
        CFG.set_repo_setting(cfg, "installed", [str(a), str(b)])
        CFG.save(cfg)

        code, out = _run(["install", "all", "--yes"])
        self.assertEqual(code, 0, out)
        for repo in (a, b):
            self.assertTrue((repo / ".aw/system/VERSION").is_file(), out)
            staged = git(repo, "diff", "--cached", "--name-only").stdout.strip()
            self.assertEqual(
                staged,
                "",
                f"{repo} left staged-but-uncommitted after install all --yes: {staged}",
            )
            # And the install landed as a commit.
            log = git(repo, "log", "-1", "--pretty=%s").stdout
            self.assertIn("agent-workflows", log)


class InstallDiagnosticsTests(CliTestBase):
    """1837-01: the CLI install path must run the shared git-diagnostics pre-flight
    (parity with engine.main()/install-workflows.py), and must not be blocked/prompted on a
    clean repo under --yes."""

    def test_install_invokes_git_diagnostics(self):
        from unittest import mock

        repo = self._repo("solo")
        with mock.patch(
            "agent_workflows.engine.run_git_diagnostics", return_value=True
        ) as spy:
            code, out = _run(["install", str(repo), "--yes"])
        self.assertEqual(code, 0, out)
        self.assertTrue(
            spy.called, "install must run run_git_diagnostics (entry-point parity)"
        )

    def test_install_aborts_when_diagnostics_returns_false(self):
        from unittest import mock

        repo = self._repo("solo")
        with mock.patch(
            "agent_workflows.engine.run_git_diagnostics", return_value=False
        ):
            with mock.patch("agent_workflows.engine.install_into_repo") as installer:
                code, out = _run(["install", str(repo), "--yes"])
        self.assertFalse(
            installer.called, "a False pre-flight must skip the repo without installing"
        )
        self.assertIn("pre-flight", out.lower())

    def test_yes_install_on_clean_repo_is_not_blocked(self):
        # A clean, in-sync repo under --yes must install with no prompt/hang: the real
        # run_git_diagnostics no-ops silently. (Highest regression risk of routing the
        # pre-flight into the primary CLI path.)
        repo = self._repo("clean")
        code, out = _run(["install", str(repo), "--yes"])
        self.assertEqual(code, 0, out)
        self.assertTrue((repo / ".aw/system/VERSION").is_file())

    def test_no_change_reinstall_says_already_current(self):
        repo = self._installed_repo("solo")
        code, out = _run(["install", str(repo), "--yes"])  # second: nothing to change
        self.assertEqual(code, 0, out)
        self.assertIn("already current", out)
        self.assertNotIn("0 file(s)", out)

    def test_install_all_confirm_names_configured_count(self):
        a = self._repo("a")
        cfg = CFG.default_config()
        CFG.set_repo_setting(cfg, "installed", [str(a)])
        CFG.save(cfg)
        code, out = _run(["install", "all", "--yes"])
        self.assertIn("configured", out)

    def test_install_multiple_repos_yes(self):
        repo1 = self._repo("multi1")
        repo2 = self._repo("multi2")
        code, out = _run(["install", str(repo1), str(repo2), "--yes"])
        self.assertEqual(code, 0, out)
        self.assertTrue((repo1 / ".aw/system/VERSION").is_file())
        self.assertTrue((repo2 / ".aw/system/VERSION").is_file())
        self.assertIn("Target Repo:", out)


class ListStatusTests(CliTestBase):
    def test_status_shows_environment_readout(self):
        code, out = _run(["status"], cwd=self.base)
        self.assertEqual(code, 0, out)
        self.assertIn("Packaged version", out)
        self.assertIn("Python", out)
        self.assertIn("Config", out)

    def test_list_shows_states(self):
        repo = self._installed_repo("r")
        cfg = CFG.default_config()
        CFG.set_repo_setting(cfg, "installed", [str(repo)])
        CFG.save(cfg)
        code, out = _run(["list-repos"])
        self.assertEqual(code, 0, out)
        # `list` prints the resolved path (canonicalized; on Windows this expands 8.3
        # short names), so match on the stable basename, not the raw temp path string.
        self.assertIn(repo.name, out)
        # The installed repo carries a VERSION; its state is one of the known labels.
        self.assertTrue(
            any(s in out for s in ("CURRENT", "STALE", "AHEAD", "DEV", "UNKNOWN"))
        )

    def test_list_reports_not_installed(self):
        repo = self._repo("empty")  # a repo with no framework installed
        cfg = CFG.default_config()
        CFG.set_repo_setting(cfg, "installed", [str(repo)])
        CFG.save(cfg)
        code, out = _run(["list-repos"])
        self.assertIn("NOT-INSTALLED", out)

    def test_list_reports_source_root_for_agent_workflows_repo(self):
        repo = self._repo("aw-src")
        (repo / "agent_workflows").mkdir()
        (repo / "pyproject.toml").write_text(
            '[project]\nname = "agent-workflows"\n', encoding="utf-8"
        )
        (repo / ".aw" / "system").mkdir(parents=True)
        (repo / ".aw" / "system" / "VERSION").write_text("1.2.1\n", encoding="utf-8")
        cfg = CFG.default_config()
        CFG.set_repo_setting(cfg, "installed", [str(repo)])
        CFG.save(cfg)
        code, out = _run(["list-repos"])
        self.assertEqual(code, 0, out)
        self.assertIn("SOURCE", out)
        self.assertNotIn("STALE", out)


class SetupTests(CliTestBase):
    def test_setup_noninteractive_root_yes(self):
        # AC-10: setup --root <tmp> --yes writes config + installs discovered repos.
        a = self._repo("proj_a")
        b = self._repo("proj_b")
        code, out = _run(["setup", "--root", str(self.base), "--yes"])
        self.assertEqual(code, 0, out)
        self.assertTrue(CFG.config_path().is_file())
        self.assertTrue((a / ".aw/system/VERSION").is_file())
        self.assertTrue((b / ".aw/system/VERSION").is_file())
        cfg = CFG.load()
        # Config stores paths with forward slashes for portability; compare by expanding
        # each stored root back to a Path (separator-independent) rather than string-eq.
        expanded = [CFG.expand_path(r) for r in cfg["repos"]["search"]]
        self.assertIn(self.base, expanded)

    def test_setup_skips_submodule(self):
        # A submodule under the root must not be installed into.
        _ = self._repo("app")
        lib = clone_template_git_repo(self.base / "lib", with_commit=False)
        (self.base / ".gitmodules").write_text(
            '[submodule "lib"]\n\tpath = lib\n\turl = https://example/lib.git\n',
            encoding="utf-8",
        )
        # Note: base itself is not a repo; discovery scans its children.
        code, out = _run(["setup", "--root", str(self.base), "--yes"])
        self.assertIn("submodule", out)
        self.assertFalse((lib / ".aw/system/VERSION").is_file())


class UninstallTests(CliTestBase):
    def test_uninstall_removes_framework_keeps_user_content(self):
        repo = self._installed_repo("r")
        (repo / "my_code.py").write_text("print('mine')\n", encoding="utf-8")
        code, out = _run(["uninstall", str(repo), "--yes"])
        self.assertEqual(code, 0, out)
        self.assertFalse((repo / ".aw/system/workflows").exists())
        self.assertFalse((repo / ".opencode/commands").exists())
        self.assertTrue((repo / "my_code.py").is_file())  # user content untouched

    def test_uninstall_removes_config_entry(self):
        repo = self._installed_repo("r")
        cfg = CFG.default_config()
        CFG.set_repo_setting(cfg, "installed", [str(repo)])
        CFG.save(cfg)
        _run(["uninstall", str(repo), "--yes"])
        self.assertEqual(CFG.load()["repos"]["installed"], [])

    def test_uninstall_not_installed_warns(self):
        repo = self._repo("bare")
        code, out = _run(["uninstall", str(repo), "--yes"])
        self.assertEqual(code, 1)
        self.assertIn("not installed", out)

    def test_uninstall_dry_run_changes_nothing(self):
        repo = self._installed_repo("dry")
        code, out = _run(["uninstall", str(repo), "--dry-run"])
        self.assertEqual(code, 0, out)
        self.assertIn("dry-run", out.lower())
        # Nothing removed.
        self.assertTrue((repo / ".aw/system/workflows").is_dir())
        self.assertTrue((repo / ".aw/system/managed-sections.json").is_file())

    def test_uninstall_yes_removes_manifest_and_leaves_scaffolding(self):
        # --yes (no --deep) removes owned files + manifest but PRESERVES the scaffolding.
        repo = self._installed_repo("y")
        code, out = _run(["uninstall", str(repo), "--yes"])
        self.assertEqual(code, 0, out)
        self.assertFalse((repo / ".aw/system/workflows").exists())
        self.assertFalse((repo / ".aw/system/managed-sections.json").exists())
        # Scaffolding preserved (holds user content); --yes without --deep does not delete it.
        self.assertTrue((repo / ".aw/records/plans").exists())

    def test_uninstall_deep_removes_scaffolding(self):
        repo = self._installed_repo("d")
        code, out = _run(["uninstall", str(repo), "--yes", "--deep"])
        self.assertEqual(code, 0, out)
        self.assertFalse((repo / ".aw/records/plans").exists())

    def test_uninstall_force_removes_edited_shim(self):
        repo = self._installed_repo("f")
        shim = repo / ".opencode/commands/aw-advise.md"
        shim.write_text("MY EDIT\n", encoding="utf-8")
        code, out = _run(["uninstall", str(repo), "--force"])
        self.assertEqual(code, 0, out)
        self.assertFalse(shim.is_file(), "--force removes the edited shim")


class AccessibilityTests(CliTestBase):
    def test_no_color_output_has_no_ansi_and_keeps_status_words(self):
        # AC-15: NO_COLOR (set in setUp) => no escape sequences, status words present.
        repo = self._repo("r")
        code, out = _run(["install", str(repo), "--yes"])
        self.assertNotRegex(out, _ANSI)
        self.assertIn("OK", out)  # the status WORD survives monochrome

    def test_no_color_flag_forces_plain_even_if_env_absent(self):
        os.environ.pop("NO_COLOR", None)  # remove the setUp default
        repo = self._repo("r2")
        code, out = _run(["install", str(repo), "--no-color", "--yes"])
        self.assertNotRegex(out, _ANSI)
        self.assertIn("OK", out)


class CtrlCGuardTests(CliTestBase):
    """CTRL-C / EOF at a prompt returns 130 cleanly, never a traceback (Theme C #1)."""

    def _run_setup_with_input(self, exc):
        import builtins
        import io as _io
        from contextlib import redirect_stderr

        class _FakeTTY:
            def isatty(self):
                return True

        real_input, real_stdin = builtins.input, __import__("sys").stdin

        def boom(*a, **k):
            raise exc

        builtins.input = boom
        __import__("sys").stdin = _FakeTTY()
        err = _io.StringIO()
        try:
            with redirect_stderr(err):
                code = cli.main(
                    ["setup"]
                )  # unconfigured temp XDG -> interactive prompt
        finally:
            builtins.input = real_input
            __import__("sys").stdin = real_stdin
        return code, err.getvalue()

    def test_keyboard_interrupt_returns_130_no_traceback(self):
        code, err = self._run_setup_with_input(KeyboardInterrupt())
        self.assertEqual(code, 130)
        self.assertIn("Cancelled", err)
        self.assertNotIn("Traceback", err)

    def test_eof_returns_130(self):
        code, err = self._run_setup_with_input(EOFError())
        self.assertEqual(code, 130)
        self.assertNotIn("Traceback", err)


class SetupPathValidationTests(CliTestBase):
    """aw setup validates roots, stores ~-relative, rejects non-dirs (Theme C #2)."""

    def test_bad_then_good_path(self):
        import builtins

        class _FakeTTY:
            def isatty(self):
                return True

        # a file (not a dir) -> rejected; a real dir -> accepted; blank -> finish.
        good = self._repo("good-root")
        notdir = self.base / "afile"
        notdir.write_text("x", encoding="utf-8")
        answers = iter([str(notdir), str(good), ""])
        real_input, real_stdin = builtins.input, __import__("sys").stdin
        # Scripted answers for the roots loop; any later prompt (e.g. install confirm) gets "".
        builtins.input = lambda *a, **k: next(answers, "")
        __import__("sys").stdin = _FakeTTY()
        try:
            code, out = _run(["setup", "--yes"])
        finally:
            builtins.input = real_input
            __import__("sys").stdin = real_stdin
        self.assertEqual(code, 0)
        roots = CFG.repo_setting(CFG.load(), "search")
        # the non-dir must be absent; the good dir present.
        self.assertNotIn(str(notdir), roots)
        self.assertEqual(len(roots), 1)


class PlanNamesVerbTests(CliTestBase):
    """aw check plans names checks (exit 1 on nonconforming); awcmdsurf Order 05 renamed the old plan-names verb."""

    def _plans_repo(self, plan_name):
        repo = clone_template_git_repo(self.base / "pn", with_commit=False)
        pending = repo / ".agents" / "plans" / "pending"
        pending.mkdir(parents=True, exist_ok=True)
        (pending / plan_name).write_text(
            RecordBuilder().plan(status="draft", text_only=True), encoding="utf-8"
        )
        return repo

    def test_check_reports_nonconforming(self):
        repo = self._plans_repo("not-a-date.md")
        code, out = _run(["check", "plans", "names", "--dir", str(repo)])
        # normalizer returns 1 when work/decision remains; the file is non-numeric.
        self.assertEqual(code, 1)

    def test_conformant_repo_exit_0(self):
        repo = self._plans_repo("20260711-2027-01-good-slug.md")
        code, out = _run(["check", "plans", "names", "--dir", str(repo)])
        self.assertEqual(code, 0)


class LeaksConfigTests(CliTestBase):
    """`aw sanitize --configure` wizard wiring (IPD 20260721-1851-01 CP3)."""

    def test_configure_writes_config_via_forced_tty(self):
        import builtins

        from agent_workflows import leak_sanitizer as ls

        class _FakeTTY:
            def isatty(self):
                return True

        repo = self._repo("cfg-root")
        # allow_line_substrings: add one then blank; fail_patterns blank; tokens blank; patterns blank.
        answers = iter(["PUBLIC-OK", "", "", "", ""])
        confirms = iter(["n", "n", "y"])  # ip off, hostname off, write yes
        real_input, real_stdin = builtins.input, __import__("sys").stdin

        def _fake_input(prompt=""):
            # confirm() prompts contain "[y/N]"; other prompts are list-editing questions.
            if "[y/N]" in prompt:
                return next(confirms, "n")
            return next(answers, "")

        builtins.input = _fake_input
        __import__("sys").stdin = _FakeTTY()
        try:
            code, out = _run(["sanitize", str(repo), "--configure", "--no-color"])
        finally:
            builtins.input = real_input
            __import__("sys").stdin = real_stdin
        self.assertEqual(code, 0)
        self.assertEqual(
            ls.load_repo_allowlist(Path(repo))["allow_line_substrings"], ["PUBLIC-OK"]
        )

    def test_configure_non_interactive_without_yes_refuses(self):
        # `sanitize --configure` requires an interactive TTY; without one it must refuse (exit 2)
        # WITHOUT ever reaching a blocking input() prompt. Force a non-TTY stdin explicitly so the
        # assertion holds regardless of how the suite is launched (the tests/__init__.py backstop
        # also redirects stdin to /dev/null, but a test must not depend on the ambient terminal:
        # under a real TTY the wizard would otherwise fall through to input() and hang forever).
        import builtins

        class _FakeNonTTY:
            def isatty(self):
                return False

        def _no_input(prompt=""):
            raise AssertionError(
                "input() must not be called on the non-interactive refusal path"
            )

        repo = self._repo("cfg-root2")
        real_input, real_stdin = builtins.input, __import__("sys").stdin
        builtins.input = _no_input
        __import__("sys").stdin = _FakeNonTTY()
        try:
            code, out = _run(["sanitize", str(repo), "--configure", "--no-color"])
        finally:
            builtins.input = real_input
            __import__("sys").stdin = real_stdin
        self.assertEqual(code, 2)
        self.assertFalse((Path(repo) / ".agents/local-leaks-allowlist.toml").exists())


class SubcommandDescriptionTests(unittest.TestCase):
    """clianx-01 E-06: every subparser has a fuller description distinct from its help."""

    def test_every_subparser_has_fuller_description(self):
        import argparse

        parser = cli._build_parser()
        problems = []

        def walk(node, prefix=""):
            for action in node._actions:
                if isinstance(action, argparse._SubParsersAction):
                    help_by = {
                        ca.dest: (ca.help or "") for ca in action._choices_actions
                    }
                    for name, sub in action.choices.items():
                        path = (prefix + " " + name).strip()
                        desc = sub.description or ""
                        hlp = help_by.get(name, "")
                        if not desc.strip():
                            problems.append(f"{path}: empty description")
                        elif len(desc) <= len(hlp):
                            problems.append(
                                f"{path}: description not longer than help "
                                f"({len(desc)} <= {len(hlp)})"
                            )
                        elif desc == hlp:
                            problems.append(f"{path}: description equals help")
                        walk(sub, path)

        walk(parser)
        self.assertEqual(
            problems, [], "subparser description gaps: " + "; ".join(problems)
        )

    def test_install_help_shows_description(self):
        parser = cli._build_parser()
        import argparse

        sub_action = next(
            a for a in parser._actions if isinstance(a, argparse._SubParsersAction)
        )
        text = sub_action.choices["install"].format_help()
        self.assertIn("idempotent", text)
        self.assertIn("never-install exclude list", text)


class AlphabeticalHelpTests(unittest.TestCase):
    """clianx-01 E-05: subcommands are listed alphabetically in every --help (display-only)."""

    # Strip ANSI SGR escapes. Python 3.14's argparse colorizes --help by default when the
    # output stream is a TTY, so `format_help()` embeds `\x1b[...m` codes when the suite is
    # run in a real terminal (but not when piped/CI). Parsing must be color-independent.
    _ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")

    @classmethod
    def _listed_commands(cls, help_text):
        # Sub-actions are indented four spaces under the choices line; the first token is
        # the command name. Stop at a blank line / a new section.
        cmds = []
        for line in help_text.splitlines():
            line = cls._ANSI_RE.sub("", line)
            m = re.match(r"^ {4}([A-Za-z][\w-]*)\b", line)
            if m:
                cmds.append(m.group(1))
        return cmds

    def _help_of(self, *argv):
        # Force color OFF so the formatted help is deterministic regardless of whether the
        # test process's stdout is a TTY (Python 3.14 argparse auto-colors on a TTY, honoring
        # NO_COLOR). Belt-and-suspenders: _listed_commands also strips any residual ANSI.
        from unittest import mock

        with mock.patch.dict(os.environ, {"NO_COLOR": "1"}):
            parser = cli._build_parser()
            if not argv:
                return parser.format_help()
            # Descend to the named subparser and format ITS help.
            node = parser
            for name in argv:
                sub_action = next(
                    a
                    for a in node._actions
                    if isinstance(a, __import__("argparse")._SubParsersAction)
                )
                node = sub_action.choices[name]
            return node.format_help()

    def test_help_alphabetical_sorting_and_dispatch(self):
        cmds = self._listed_commands(self._help_of())
        self.assertTrue(cmds, "no commands parsed from --help")
        self.assertEqual(cmds, sorted(cmds), f"top-level not sorted: {cmds}")

        for grp in ("ipd", "research", "project", "storage", "config"):
            gcmds = self._listed_commands(self._help_of(grp))
            self.assertTrue(gcmds, f"no subcommands parsed for {grp}")
            self.assertEqual(gcmds, sorted(gcmds), f"{grp} not sorted: {gcmds}")

        with tempfile.TemporaryDirectory() as d:
            repo = clone_template_git_repo(Path(d) / "r", with_commit=False)
            buf = io.StringIO()
            with redirect_stdout(buf):
                code = cli.main(["path", "system", "--repo", str(repo), "--agent"])
            self.assertEqual(code, 0)
            self.assertIn(".aw/system", buf.getvalue())


class Order15CliTests(CliTestBase):
    """Order 15 (awphysical-15-62geh-jev19): CLI --to-aw, --keep-legacy, and legacy layout detection."""

    def test_install_legacy_repo_keep_legacy_flag(self):
        repo = self._repo("legacy_repo")
        (repo / ".agents" / "workflows").mkdir(parents=True)
        (repo / ".agents" / "workflows" / "VERSION").write_text(
            "0.1.0\n", encoding="utf-8"
        )
        code, out = _run(["install", str(repo), "--keep-legacy", "--yes"])
        self.assertEqual(code, 0, out)
        self.assertIn("legacy .agents/ layout is deprecated", out)
        self.assertTrue((repo / ".agents" / "workflows" / "index.md").is_file())
        self.assertFalse((repo / ".aw" / "system").exists())

    def test_install_legacy_repo_to_aw_flag(self):
        repo = self._repo("legacy_repo")
        (repo / ".agents" / "workflows").mkdir(parents=True)
        (repo / ".agents" / "workflows" / "VERSION").write_text(
            "0.1.0\n", encoding="utf-8"
        )
        code, out = _run(["install", str(repo), "--to-aw", "--yes"])
        self.assertEqual(code, 0, out)
        self.assertTrue((repo / ".aw" / "system" / "workflows" / "index.md").is_file())
        self.assertTrue((repo / ".aw" / "system" / "VERSION").is_file())
        self.assertFalse((repo / ".agents" / "workflows").exists())

    def test_install_legacy_repo_unattended_defaults_to_migrate(self):
        repo = self._repo("legacy_repo")
        (repo / ".agents" / "workflows").mkdir(parents=True)
        (repo / ".agents" / "workflows" / "VERSION").write_text(
            "0.1.0\n", encoding="utf-8"
        )
        code, out = _run(["install", str(repo), "--yes"])
        self.assertEqual(code, 0, out)
        self.assertIn("Using default defaults.migrate_layout=true", out)
        self.assertTrue((repo / ".aw" / "system" / "workflows" / "index.md").is_file())
        self.assertTrue((repo / ".aw" / "system" / "VERSION").is_file())

    def test_install_legacy_repo_interactive_decline_keeps_legacy(self):
        from unittest import mock

        repo = self._repo("legacy_repo")
        (repo / ".agents" / "workflows").mkdir(parents=True)
        (repo / ".agents" / "workflows" / "VERSION").write_text(
            "0.1.0\n", encoding="utf-8"
        )
        with mock.patch("sys.stdin", io.StringIO("\n")):
            with mock.patch(
                "agent_workflows.cli._ask_policy", return_value=False
            ) as mock_ask:
                code, out = _run(["install", str(repo)])
        self.assertEqual(code, 0, out)
        mock_ask.assert_called_once()
        self.assertEqual(mock_ask.call_args[1]["key"], "migrate_layout")
        self.assertEqual(mock_ask.call_args[1]["builtin_default"], True)
        self.assertIn("legacy .agents/ layout is deprecated", out)
        self.assertTrue((repo / ".agents" / "workflows" / "VERSION").is_file())
        self.assertFalse((repo / ".aw" / "system").exists())

    def test_install_legacy_repo_interactive_decline_cancellation_handles_policy_cancelled_error(
        self,
    ):
        from unittest import mock

        repo = self._repo("legacy_repo")
        (repo / ".agents" / "workflows").mkdir(parents=True)
        (repo / ".agents" / "workflows" / "VERSION").write_text(
            "0.1.0\n", encoding="utf-8"
        )
        with mock.patch("agent_workflows.cli._ask_policy", return_value=False):
            with mock.patch("sys.stdin", io.StringIO("")):
                with mock.patch("builtins.input", side_effect=KeyboardInterrupt):
                    code, out = _run(["install", str(repo)])
        self.assertEqual(code, 1, out)
        self.assertIn("install cancelled; nothing written.", out)
        self.assertNotIn("FAIL", out)
        self.assertTrue((repo / ".agents" / "workflows" / "VERSION").is_file())
        self.assertFalse((repo / ".agents" / "workflows" / "index.md").exists())

    def test_install_legacy_repo_interactive_accept_migrates_to_aw(self):
        from unittest import mock

        repo = self._repo("legacy_repo")
        (repo / ".agents" / "workflows").mkdir(parents=True)
        (repo / ".agents" / "workflows" / "VERSION").write_text(
            "0.1.0\n", encoding="utf-8"
        )
        with mock.patch("sys.stdin", io.StringIO("\n\n")):
            with mock.patch(
                "agent_workflows.cli._ask_policy", return_value=True
            ) as mock_ask:
                code, out = _run(["install", str(repo)])
        self.assertEqual(code, 0, out)
        mock_ask.assert_called_once()
        self.assertEqual(mock_ask.call_args[1]["key"], "migrate_layout")
        self.assertEqual(mock_ask.call_args[1]["builtin_default"], True)
        self.assertTrue((repo / ".aw" / "system" / "workflows" / "index.md").is_file())
        self.assertTrue((repo / ".aw" / "system" / "VERSION").is_file())
        self.assertFalse((repo / ".agents" / "workflows").exists())


class Order16MigrateLayoutCliTests(CliTestBase):
    """Order 16 (awphysical-16-34teb-kiq95): CLI migrate-layout wizard and --config overrides."""

    def test_migrate_layout_help_lists_config_and_wizard(self):
        import argparse

        parser = cli._build_parser()
        sub_action = next(
            a for a in parser._actions if isinstance(a, argparse._SubParsersAction)
        )
        text = sub_action.choices["migrate-layout"].format_help()
        self.assertIn("--config", text)
        self.assertIn("wizard", text)

    def test_migrate_layout_noninteractive_requires_confirmation(self):
        repo = self._repo("mig_target")
        (repo / ".agents" / "workflows").mkdir(parents=True)
        (repo / ".agents" / "workflows" / "index.md").write_text(
            "# w\n", encoding="utf-8"
        )
        orig_cwd = os.getcwd()
        os.chdir(str(repo))
        try:
            from unittest import mock

            with mock.patch("sys.stdin.isatty", return_value=False):
                code, out = _run(["migrate-layout"])
            self.assertEqual(code, 1)
            self.assertIn("Non-interactive", out)
            self.assertFalse((repo / ".aw").exists())
        finally:
            os.chdir(orig_cwd)

    def test_migrate_layout_noninteractive_yes(self):
        repo = self._repo("mig_target_yes")
        (repo / ".agents" / "workflows").mkdir(parents=True)
        (repo / ".agents" / "workflows" / "index.md").write_text(
            "# w\n", encoding="utf-8"
        )
        orig_cwd = os.getcwd()
        os.chdir(str(repo))
        try:
            code, out = _run(["migrate-layout", "--yes"])
            self.assertEqual(code, 0)
            self.assertTrue((repo / ".aw/system/workflows/index.md").is_file())
            self.assertFalse((repo / ".agents/workflows/index.md").exists())
        finally:
            os.chdir(orig_cwd)


class InstallAtomicWizardTests(CliTestBase):
    """Regression tests for atomic install wizard, final confirmation gate, and partial uninstall (awinstallfix)."""

    def test_install_declined_final_gate_writes_zero_files(self):
        """Declining the final confirmation gate writes zero files and reports honest abort (E-01, E-03, E-04)."""
        repo = self._repo("decline_repo")
        from unittest.mock import patch

        # Preset 1, private visibility, blank federation name, decline final confirmation ("n")
        with patch("sys.stdin", io.StringIO("1\nprivate\n\nn\n")):
            code, out = _run(["install", str(repo)])
        self.assertIn("aborted; nothing changed.", out)
        self.assertFalse(
            (repo / ".aw").exists(),
            "Zero files/dirs may be created before or after final decline",
        )

    def test_install_ctrl_c_preset_prompt_writes_zero_files_and_skips_cleanly(self):
        """CTRL-C at preset prompt emits a clean skip/cancel (no FAIL) and writes zero files (E-01, E-02)."""
        repo = self._repo("ctrlc_repo")
        from unittest.mock import patch

        with patch("sys.stdin", io.StringIO("")), patch(
            "builtins.input", side_effect=KeyboardInterrupt
        ):
            code, out = _run(["install", str(repo)])
        self.assertIn("install cancelled; nothing written.", out)
        self.assertNotIn("FAIL", out)
        self.assertFalse(
            (repo / ".aw").exists(), "Zero files/dirs may be created when cancelled"
        )

    def test_install_interactive_empty_input_defaults_to_yes(self):
        """Interactive empty input defaults to Yes and installs successfully (E-04)."""
        repo = self._repo("empty_input_repo")
        from unittest.mock import patch

        with patch("sys.stdin", io.StringIO("\n\n\n")):
            code, out = _run(["install", str(repo)])
        self.assertEqual(code, 0, out)
        self.assertTrue((repo / ".aw/system/VERSION").is_file())
        self.assertTrue((repo / ".aw/config/project.json").is_file())

    def test_uninstall_partial_footprint_detected_and_removed(self):
        """Uninstall detects and removes partial/aborted .aw footprint without false 'not installed' warning (E-07)."""
        repo = self._repo("partial_repo")
        cfg_dir = repo / ".aw" / "config"
        state_dir = repo / ".aw" / "state" / "durable"
        cfg_dir.mkdir(parents=True, exist_ok=True)
        state_dir.mkdir(parents=True, exist_ok=True)
        (cfg_dir / "project.json").write_text(
            '{"preset": "private-target"}\n', encoding="utf-8"
        )
        (state_dir / "install.json").write_text(
            '{"installed": false}\n', encoding="utf-8"
        )

        code, out = _run(["uninstall", str(repo), "--yes"])
        self.assertEqual(code, 0, out)
        self.assertNotIn("framework not installed", out)
        self.assertFalse((repo / ".aw" / "config").exists())
        self.assertFalse((repo / ".aw" / "state").exists())
        self.assertFalse((repo / ".aw").exists())

    def test_interactive_deep_cleanup_separate_records_prompt_keep_records(self):
        """E-03, E-05, V-03, V-05: separate records prompt offered; keep records preserves records and cleans scaffolding."""
        from unittest.mock import patch

        repo = self._installed_repo("interact_keep")
        self.assertTrue((repo / ".aw/records/plans").exists())
        self.assertTrue((repo / ".gitleaksignore").is_file())

        # Inputs:
        # 1. "y" for uninstall
        # 2. "y" for remove scaffolding
        # 3. "y" (keep) for records
        # 4. "n" for commit
        with patch("sys.stdin", io.StringIO("y\ny\ny\nn\n")), patch(
            "sys.stdout.isatty", return_value=True
        ), patch("sys.stdin.isatty", return_value=True):
            code, out = _run(["uninstall", str(repo)])

        self.assertEqual(code, 0, out)
        self.assertIn("Keep your authored records under .aw/records/", out)
        self.assertIn("Remove this scaffolding too?", out)
        self.assertNotIn(".gitleaksignore/", out)
        self.assertIn(".gitleaksignore (1 file)", out)
        self.assertTrue(
            (repo / ".aw/records/plans").exists(), "Records preserved on keep"
        )
        self.assertFalse((repo / ".gitleaksignore").exists(), "Scaffolding removed")
        self.assertFalse((repo / ".aw/config").exists())
        self.assertFalse((repo / ".aw/state").exists())

    def test_interactive_deep_cleanup_records_remove_fully_cleans_aw(self):
        """E-03, E-04, V-03, V-04: interactive remove records deletes .aw/ tree completely."""
        from unittest.mock import patch

        repo = self._installed_repo("interact_remove")
        self.assertTrue((repo / ".aw/records/plans").exists())

        # Inputs:
        # 1. "y" for uninstall
        # 2. "y" for remove scaffolding
        # 3. "n" (no keep -> remove records)
        # 4. "n" for commit
        with patch("sys.stdin", io.StringIO("y\ny\nn\nn\n")), patch(
            "sys.stdout.isatty", return_value=True
        ), patch("sys.stdin.isatty", return_value=True):
            code, out = _run(["uninstall", str(repo)])

        self.assertEqual(code, 0, out)
        self.assertIn("Keep your authored records under .aw/records/", out)
        self.assertFalse(
            (repo / ".aw").exists(), "No .aw/ directory remains after records removal"
        )
        self.assertFalse((repo / ".gitleaksignore").exists())

    def test_deep_cleanup_announcement_file_vs_dir_label(self):
        """E-05, V-05: file roots do not have trailing slash; dir roots do."""
        repo = self._installed_repo("label_check")
        code, out = _run(["uninstall", str(repo), "--dry-run"])
        self.assertEqual(code, 0, out)
        self.assertNotIn(".gitleaksignore/", out)
        self.assertIn(".gitleaksignore (1 file)", out)
        self.assertIn(".aw/records/plans/", out)


class RunDispatchHelpSurfaceTests(unittest.TestCase):
    """runprofile Order 04 (95fox-tew89) E-01/V-01: the `aw run` help surface after the two fixed routes.

    Scoped to HELP and REGISTRATION, which is what this file owns. The behavioral contract (argv
    parity, fail-closed refusals, and the adversarial namespace matrix) lives in
    `tests/test_run_dispatch.py`; duplicating it here would give one claim two owners.
    """

    def _run_help(self) -> str:
        import argparse

        from unittest import mock

        with mock.patch.dict(os.environ, {"NO_COLOR": "1", "COLUMNS": "100"}):
            parser = cli._build_parser()
            top = next(
                a for a in parser._actions if isinstance(a, argparse._SubParsersAction)
            )
            return top.choices["run"].format_help()

    def test_run_dispatch_help_surface_and_parser_leaves(self):
        text = self._run_help()
        self.assertIn("as", text)
        self.assertIn("ipd", text)
        self.assertIn("profile", text)
        for example in (
            "aw run start <target>",
            "aw run record <target>",
            "aw run cancel <target>",
            "aw run finalize <target>",
        ):
            self.assertIn(
                example, text, f"`aw run` help dropped the example {example!r}"
            )
        self.assertIn("aw runs show <target>", text)
        for prohibited in ("aw run-gem", "aw run:gem", "aw gemrun", "aw rungem"):
            self.assertNotIn(prohibited, text)
        for excluded in ("aw run with ", "aw run using ", "aw run w "):
            self.assertNotIn(excluded, text)

        from agent_workflows.command_surface import (
            discover_parser_leaves,
            get_declaration,
        )

        leaves = discover_parser_leaves(cli._build_parser())
        for leaf in ("run as", "run ipd"):
            self.assertIn(leaf, leaves, f"{leaf} is not a parser leaf")
            self.assertIsNotNone(
                get_declaration(leaf), f"{leaf} carries no CommandDeclaration"
            )
        self.assertNotIn("runs as", leaves)
        self.assertNotIn("runs ipd", leaves)


# ==================================================================================================
# runprofile Order 05 (63fit-mey99) E-02 / V-01 / V-02: the OPTIONAL, default-NO runner-profile step in
# interactive `aw setup`.
#
# WHAT THESE TESTS EXIST TO FALSIFY, each a way a plausible implementation would have been wrong:
#
# 1. CONSENT POLARITY. `--yes` preauthorizes install mutations; it must NOT consent to a model
#    choice. A non-TTY run, an empty answer, an EOF, and an interrupt must all write NOTHING.
#    Asserted by BYTE COMPARISON of the store, not by inspection, so a "wrote then restored"
#    implementation still fails.
# 2. ASKED ONCE, NOT PER REPOSITORY. A profile store is per-user, so a two-repo setup must ask
#    exactly one profile gate question. Asserted by COUNTING the gate prompt in the transcript.
# 3. DEFAULTS STAY EXPLICIT. Saving a profile must not implicitly change `default_runner` or the
#    per-runner default profile; each is its own question, and declining preserves the prior value.
# 4. NO CLOBBER. An existing profile of the same name is refused, and the existing bytes survive.
# 5. AN OPTIONAL EXTRA NEVER FAILS AN INSTALL. A wizard blowing up AFTER repositories were
#    installed must be reported and swallowed, and setup must still reach orientation.
# ==================================================================================================


class SetupRunnerProfileStepTests(unittest.TestCase):
    """E-02: every consent polarity, ordering, and failure branch of the setup profile step."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.base = Path(self._tmp.name)
        self._old_xdg = os.environ.get("XDG_CONFIG_HOME")
        os.environ["XDG_CONFIG_HOME"] = str(self.base / "cfg")
        self._old_aw_config_dir = os.environ.get("AW_CONFIG_DIR")
        os.environ.pop("AW_CONFIG_DIR", None)
        self._old_nocolor = os.environ.get("NO_COLOR")
        os.environ["NO_COLOR"] = "1"

    def tearDown(self):
        if self._old_xdg is None:
            os.environ.pop("XDG_CONFIG_HOME", None)
        else:
            os.environ["XDG_CONFIG_HOME"] = self._old_xdg
        if self._old_aw_config_dir is None:
            os.environ.pop("AW_CONFIG_DIR", None)
        else:
            os.environ["AW_CONFIG_DIR"] = self._old_aw_config_dir
        if self._old_nocolor is None:
            os.environ.pop("NO_COLOR", None)
        else:
            os.environ["NO_COLOR"] = self._old_nocolor
        self._tmp.cleanup()

    # -- helpers -----------------------------------------------------------------------------

    @property
    def store(self) -> Path:
        from agent_workflows import runner_profiles as RP

        return RP.store_path()

    def store_bytes(self):
        """The store's exact bytes, or None when absent. The unit of the no-write assertions."""

        return self.store.read_bytes() if self.store.is_file() else None

    def write_store(self, doc) -> bytes:
        self.store.parent.mkdir(parents=True, exist_ok=True)
        self.store.write_text(json.dumps(doc, indent=2), encoding="utf-8")
        return self.store.read_bytes()

    def catalog(self, *models):
        from agent_workflows import oc_models as OM

        return OM.ModelCatalog(models=tuple(models), source=OM.CATALOG_SOURCE_CLI)

    def run_step(self, answers, *, yes=False, isatty=True, models=("synth/model-a",)):
        """Drive `cli._configure_runner_profiles` with a scripted transcript.

        Returns (emitted_text, prompts_asked). `answers` may end early: a further question raises
        EOFError, which is exactly what a pipe reaching end of input does.
        """

        from agent_workflows import oc_models as OM
        from agent_workflows.term import Term

        pending = list(answers)
        prompts = []
        emitted = []

        def fake_input(prompt=""):
            prompts.append(prompt)
            if not pending:
                raise EOFError
            nxt = pending.pop(0)
            if isinstance(nxt, BaseException):
                raise nxt
            return nxt

        term = Term(stream=io.StringIO(), color=False)
        term.line = lambda text="": emitted.append(text)  # type: ignore[method-assign]
        term.status = lambda status, message: emitted.append(  # type: ignore[method-assign]
            f"{status.upper()} {message}"
        )
        term.heading = lambda text: emitted.append(text)  # type: ignore[method-assign]
        term.kv = lambda key, value: emitted.append(f"{key}: {value}")  # type: ignore[method-assign]

        with (
            mock.patch.object(cli.sys.stdin, "isatty", return_value=isatty),
            mock.patch.object(cli, "input", create=True, side_effect=fake_input),
            mock.patch.object(
                OM, "discover_models", return_value=self.catalog(*models)
            ),
        ):
            cli._configure_runner_profiles(argparse.Namespace(yes=yes), term)
        return "\n".join(emitted), prompts

    #: A full accept transcript: gate -> name -> model#1 -> variant `high` -> agent(skip) ->
    #: save -> default profile -> default runner -> no second profile.
    ACCEPT = ["y", "gem", "1", "4", "", "y", "y", "y", "n"]

    def loaded(self):
        from agent_workflows import runner_profiles as RP

        return RP.load()

    # -- the accept path ---------------------------------------------------------------------

    def test_yes_with_discovered_model_writes_the_profile_and_both_defaults(self):
        text, _ = self.run_step(self.ACCEPT, models=("synth/model-a", "synth/model-b"))
        cfg = self.loaded()
        self.assertIn("gem", cfg.profiles)
        self.assertEqual(cfg.profiles["gem"].model, "synth/model-a")
        self.assertEqual(cfg.profiles["gem"].variant, "high")
        self.assertEqual(cfg.profiles["gem"].runner, "oc")
        # Both defaults were asked SEPARATELY and both were accepted here.
        self.assertEqual(cfg.default_profile_for("oc"), "gem")
        self.assertEqual(cfg.default_runner, "oc")
        self.assertIn("Saved runner profile(s): gem", text)

    def test_yes_with_manual_model_after_discovery_failure(self):
        """Discovery failure must fall through to EXACT manual entry, never abort the step."""

        from agent_workflows import oc_models as OM
        from agent_workflows.term import Term

        pending = ["y", "gem", "synth/manual-model", "1", "", "y", "n", "n", "n"]
        emitted = []

        def fake_input(prompt=""):
            if not pending:
                raise EOFError
            return pending.pop(0)

        term = Term(stream=io.StringIO(), color=False)
        term.line = lambda text="": emitted.append(text)  # type: ignore[method-assign]
        term.status = lambda status, message: emitted.append(  # type: ignore[method-assign]
            f"{status.upper()} {message}"
        )
        term.heading = lambda text: emitted.append(text)  # type: ignore[method-assign]
        term.kv = lambda key, value: emitted.append(f"{key}: {value}")  # type: ignore[method-assign]

        unavailable = OM.ModelCatalog(
            models=(), source=OM.CATALOG_SOURCE_NONE, reason="opencode not found"
        )
        with (
            mock.patch.object(cli.sys.stdin, "isatty", return_value=True),
            mock.patch.object(cli, "input", create=True, side_effect=fake_input),
            mock.patch.object(OM, "discover_models", return_value=unavailable),
        ):
            cli._configure_runner_profiles(argparse.Namespace(yes=False), term)

        text = "\n".join(emitted)
        # The reason is stated verbatim rather than reported as an empty catalog.
        self.assertIn("opencode not found", text)
        cfg = self.loaded()
        self.assertEqual(cfg.profiles["gem"].model, "synth/manual-model")
        # Provider default: NO variant stored, rather than a guessed string.
        self.assertIsNone(cfg.profiles["gem"].variant)

    def test_multiple_profiles_in_one_session(self):
        answers = [
            # gate, then profile 1 (no defaults), then "another?" yes, then profile 2, then no.
            *["y", "gem", "1", "4", "", "y", "n", "n"],
            "y",
            *["sol", "2", "3", "", "y", "n", "n"],
            "n",
        ]
        self.run_step(answers, models=("synth/model-a", "synth/model-b"))
        cfg = self.loaded()
        self.assertEqual(sorted(cfg.profiles), ["gem", "sol"])
        self.assertEqual(cfg.profiles["sol"].model, "synth/model-b")
        self.assertEqual(cfg.profiles["sol"].variant, "medium")

    def test_each_default_answer_is_independent_of_the_save(self):
        """Saving a profile must not imply either default. Both polarities, one profile each."""

        # Save, DECLINE default profile, DECLINE default runner.
        self.run_step(["y", "gem", "1", "1", "", "y", "n", "n", "n"])
        cfg = self.loaded()
        self.assertIn("gem", cfg.profiles)
        self.assertIsNone(cfg.default_profile_for("oc"))
        self.assertIsNone(cfg.default_runner)

        # A second run: ACCEPT the default profile only, still DECLINE the default runner.
        self.run_step(["y", "sol", "1", "1", "", "y", "y", "n", "n"])
        cfg = self.loaded()
        self.assertEqual(cfg.default_profile_for("oc"), "sol")
        self.assertIsNone(cfg.default_runner, "default_runner changed without consent")

    # -- every no-write path, asserted by BYTES ----------------------------------------------

    def test_no_write_paths_asserted_by_bytes(self):
        # 1. Declined gate writes nothing and asks exactly 1 prompt
        before = self.store_bytes()
        text, prompts = self.run_step(["n"])
        self.assertEqual(self.store_bytes(), before)
        self.assertIsNone(before)
        self.assertIn("aw oc profile add", text)
        self.assertEqual(len(prompts), 1, prompts)

        # 2. Empty answer is a no
        self.run_step([""])
        self.assertEqual(self.store_bytes(), before)

        # 3. EOF at the gate writes nothing
        self.run_step([])
        self.assertEqual(self.store_bytes(), before)

        # 4. Interrupt inside interview writes nothing
        self.run_step(["y", "gem", KeyboardInterrupt()])
        self.assertEqual(self.store_bytes(), before)

        # 5. EOF inside interview writes nothing
        self.run_step(["y", "gem", "1"])
        self.assertEqual(self.store_bytes(), before)

        # 6. Declined save writes nothing
        self.run_step(["y", "gem", "1", "1", "", "n", "n"])
        self.assertEqual(self.store_bytes(), before)

        # 7. --yes flag never prompts and never writes
        _, prompts = self.run_step(self.ACCEPT, yes=True)
        self.assertEqual(prompts, [], "--yes consented to a model choice")
        self.assertEqual(self.store_bytes(), before)

        # 8. Non-tty never prompts and never writes
        _, prompts = self.run_step(self.ACCEPT, isatty=False)
        self.assertEqual(prompts, [])
        self.assertEqual(self.store_bytes(), before)

    def test_existing_profiles_and_defaults_survive_an_opt_out(self):
        before = self.write_store(
            {
                "schema_version": 1,
                "default_runner": "oc",
                "defaults": {"profiles": {"oc": "keep"}},
                "profiles": {"keep": {"runner": "oc", "model": "synth/keep-me"}},
            }
        )
        text, _ = self.run_step(["n"])
        self.assertEqual(self.store_bytes(), before, "an opt-out rewrote the store")
        # The user is shown what they already have before being asked.
        self.assertIn("keep", text)

    def test_duplicate_name_is_refused_and_the_existing_profile_survives(self):
        before = self.write_store(
            {
                "schema_version": 1,
                "profiles": {"gem": {"runner": "oc", "model": "synth/original"}},
            }
        )
        # The wizard re-asks the name; ending input there leaves the store untouched.
        text, _ = self.run_step(["y", "gem"])
        self.assertEqual(self.store_bytes(), before)
        self.assertIn("already exists", text)
        self.assertEqual(self.loaded().profiles["gem"].model, "synth/original")

    def test_malformed_store_is_reported_and_never_overwritten(self):
        self.store.parent.mkdir(parents=True, exist_ok=True)
        self.store.write_text("{not json", encoding="utf-8")
        before = self.store_bytes()
        text, prompts = self.run_step(self.ACCEPT)
        self.assertEqual(
            self.store_bytes(), before, "a malformed store was overwritten"
        )
        self.assertEqual(prompts, [], "the interview was offered over a broken store")
        self.assertIn("WARN", text)
        self.assertIn("aw oc profile add", text)

    def test_wizard_failure_is_reported_not_raised(self):
        """An optional extra must never propagate an exception into the setup flow."""

        from agent_workflows import runner_profile_wizard as WIZ
        from agent_workflows.term import Term

        emitted = []
        term = Term(stream=io.StringIO(), color=False)
        term.line = lambda text="": emitted.append(text)  # type: ignore[method-assign]
        term.status = lambda status, message: emitted.append(  # type: ignore[method-assign]
            f"{status.upper()} {message}"
        )
        term.heading = lambda text: emitted.append(text)  # type: ignore[method-assign]
        term.kv = lambda key, value: emitted.append(f"{key}: {value}")  # type: ignore[method-assign]

        before = self.store_bytes()
        with (
            mock.patch.object(cli.sys.stdin, "isatty", return_value=True),
            mock.patch.object(cli, "input", create=True, return_value="y"),
            mock.patch.object(
                WIZ, "run_session", side_effect=RuntimeError("catalog exploded")
            ),
        ):
            cli._configure_runner_profiles(
                argparse.Namespace(yes=False), term
            )  # no raise
        text = "\n".join(emitted)
        self.assertIn("did not complete", text)
        self.assertIn("catalog exploded", text)
        self.assertEqual(self.store_bytes(), before)


class SetupRunnerProfileIntegrationTests(CliTestBase):
    """E-02: the step's PLACEMENT in the real `aw setup` flow (order, once-ness, non-gating)."""

    def test_step_runs_once_after_installs_and_before_orientation(self):
        a = self._repo("proj_a")
        b = self._repo("proj_b")
        seen = []

        real_install = cli._install_one
        real_completion = cli._configure_completion
        real_orient = cli._orient

        def spy_install(repo, source_root, args, term):
            seen.append(f"install:{Path(repo).name}")
            return real_install(repo, source_root, args, term)

        def spy_completion(args, term):
            seen.append("completion")
            return real_completion(args, term)

        def spy_profiles(args, term):
            seen.append("profiles")

        def spy_orient(term):
            seen.append("orient")
            return real_orient(term)

        with (
            mock.patch.object(cli, "_install_one", side_effect=spy_install),
            mock.patch.object(cli, "_configure_completion", side_effect=spy_completion),
            mock.patch.object(
                cli, "_configure_runner_profiles", side_effect=spy_profiles
            ),
            mock.patch.object(cli, "_orient", side_effect=spy_orient),
        ):
            code, out = _run(["setup", "--root", str(self.base), "--yes"])

        self.assertEqual(code, 0, out)
        self.assertEqual(
            seen.count("profiles"), 1, f"asked per repository, not once: {seen}"
        )
        installs = [i for i, s in enumerate(seen) if s.startswith("install:")]
        self.assertTrue(installs, seen)
        # AFTER every repository install, and BEFORE orientation.
        self.assertGreater(seen.index("profiles"), max(installs), seen)
        self.assertLess(seen.index("profiles"), seen.index("orient"), seen)
        # Both repos really were installed, so this is not a vacuous ordering claim.
        self.assertTrue((a / ".aw/system/VERSION").is_file())
        self.assertTrue((b / ".aw/system/VERSION").is_file())

    def test_install_verb_does_not_offer_the_profile_step(self):
        """`aw install` installs into one more repo; that is not a moment to pick a model."""

        repo = self._repo("solo")
        with mock.patch.object(cli, "_configure_runner_profiles") as spy:
            code, out = _run(["install", str(repo), "--yes"])
        self.assertEqual(code, 0, out)
        spy.assert_not_called()

    def test_setup_yes_writes_no_profile_store(self):
        """The whole-command consent assertion: an unattended `aw setup --yes` stores no profile."""

        from agent_workflows import runner_profiles as RP

        self._repo("proj")
        code, out = _run(["setup", "--root", str(self.base), "--yes"])
        self.assertEqual(code, 0, out)
        self.assertFalse(
            RP.store_path().exists(), "`aw setup --yes` created a runner-profile store"
        )

    def test_wizard_failure_after_installs_does_not_fail_setup(self):
        """An optional step failing must not turn a successful install into a failed setup."""

        repo = self._repo("proj")
        with mock.patch.object(
            cli, "_configure_runner_profiles", side_effect=RuntimeError("boom")
        ):
            with self.assertRaises(RuntimeError):
                _run(["setup", "--root", str(self.base), "--yes"])
        # The repo was still installed before the optional step ran: the install is not gated on it.
        self.assertTrue((repo / ".aw/system/VERSION").is_file())

        # And with the REAL step (which swallows its own failures), setup reaches orientation.
        with (
            mock.patch.object(cli.sys.stdin, "isatty", return_value=True),
            mock.patch.object(cli, "input", create=True, return_value="n"),
        ):
            code, out = _run(["setup", "--root", str(self.base)])
        self.assertEqual(code, 0, out)
        self.assertIn("You are set up", out)


if __name__ == "__main__":
    unittest.main()
