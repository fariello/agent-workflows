"""Test package initialization.

Test isolation guard: redirect AW_HOME (and XDG_CONFIG_HOME) to a dedicated
throwaway directory for the whole test process UNLESS the caller already set
them. Without this, any test that resolves an AW project context without
injecting an explicit ``aw_home`` (e.g. constructing an ``ActionManager`` on a
temp repo) falls through to the platform default ``~/.aw`` and materializes a
per-project slot in the developer's REAL home that ``tearDown`` never removes,
polluting ``~/.aw/projects/`` with orphan ``myrepo-*``/``tmp*`` directories.

Setting AW_HOME in the environment is honored by the resolver's precedence
(explicit ``aw_home=`` arg > ``AW_HOME`` env > user config > platform default),
so tests that pass an explicit home or patch the environment still win; this
only backstops the ones that would otherwise escape to the real home.
"""

import atexit
import os
import shutil
import sys
import tempfile

# Under pytest the root `conftest.py` has already installed an UNCONDITIONAL sandbox and
# restores it after every test, so this branch is a no-op there. It remains the backstop for
# `python3 -m unittest discover`, which never loads conftest.
if not os.environ.get("AW_HOME"):
    _AW_TEST_HOME = tempfile.mkdtemp(prefix="aw-test-home-")
    os.environ["AW_HOME"] = _AW_TEST_HOME
    # Keep the global user-config lookup inside the sandbox too, so no test can
    # read or write the developer's real ~/.config/agent-workflows.
    os.environ.setdefault("XDG_CONFIG_HOME", os.path.join(_AW_TEST_HOME, "xdg-config"))
    atexit.register(shutil.rmtree, _AW_TEST_HOME, True)

# Suite-slot isolation backstop (backlog `74dod-vaz90`): under pytest, `conftest.py`
# sets `AW_SUITE_LOCK_DIR` before `tests/__init__.py` is imported, so this branch is a
# no-op there. Under `python3 -m unittest discover`, it directs suite slot locks to a
# private `0o700` directory so external host suite runs cannot block unit tests.
if not os.environ.get("AW_SUITE_LOCK_DIR"):
    _AW_TEST_SUITE_LOCK_DIR = tempfile.mkdtemp(prefix="aw-test-suite-locks-")
    if os.name != "nt":
        os.chmod(_AW_TEST_SUITE_LOCK_DIR, 0o700)
    os.environ["AW_SUITE_LOCK_DIR"] = _AW_TEST_SUITE_LOCK_DIR
    atexit.register(shutil.rmtree, _AW_TEST_SUITE_LOCK_DIR, True)

# Test-session guard: ensure runner functions know a test suite is executing,
# preventing unintended external host subprocess spawns (e.g. opencode export)
# when tests drive runner code without an injected launcher double.
os.environ.setdefault("AW_IN_TEST_SESSION", "1")
os.environ.setdefault("AW_PROJECT_CEILING", tempfile.gettempdir())

# Network/credential guard: a test may create a repo with a real remote (e.g. an
# https://github.com/... origin) and then reach code that probes it (git ls-remote /
# fetch). Without this, git blocks on an interactive credential prompt (the editor's
# "log in to github.com" popup) and the test hangs for the connection timeout. Force
# git to fail fast and never prompt. Tests that assert reachability behavior patch
# `_remote_reachable` explicitly; this only backstops the ones that would otherwise
# escape to the network. Set unconditionally so it applies under xdist workers too.
os.environ.setdefault("GIT_TERMINAL_PROMPT", "0")
os.environ.setdefault("GIT_ASKPASS", "/bin/echo")
os.environ.setdefault("SSH_ASKPASS", "/bin/echo")
os.environ.setdefault("GIT_SSH_COMMAND", "ssh -o BatchMode=yes -o ConnectTimeout=5")
os.environ.setdefault("GIT_CONFIG_NOSYSTEM", "1")

# Teardown-race guard: git's auto-gc / auto-maintenance can DETACH a background process that keeps
# writing under a throwaway repo's `.git` after the test's own git call returned, so the
# `TemporaryDirectory` cleanup then fails with "Directory not empty: '.git'" (measured once on the
# ubuntu py3.10 CI runner, test_runner_shared ReintegrationVerbTests). Disable both for every git
# child via the env-config mechanism (git >= 2.31), appending to any count a caller already set.
_git_cfg_n = int(os.environ.get("GIT_CONFIG_COUNT", "0") or 0)
for _k, _v in (
    ("gc.auto", "0"),
    ("gc.autoDetach", "false"),
    ("maintenance.auto", "false"),
):
    os.environ["GIT_CONFIG_KEY_%d" % _git_cfg_n] = _k
    os.environ["GIT_CONFIG_VALUE_%d" % _git_cfg_n] = _v
    _git_cfg_n += 1
os.environ["GIT_CONFIG_COUNT"] = str(_git_cfg_n)

# Interactive-prompt guard: many CLI paths (install wizard, `sanitize --configure`, the
# `config`/`setup` roots interview, exclude guard) call `input()` behind a `sys.stdin.isatty()`
# gate. Under CI or a piped runner `isatty()` is False, so those paths take their non-interactive
# branch and the suite is fast. But when a developer runs `python3 -m unittest discover` (or pytest)
# directly IN A REAL TERMINAL, `sys.stdin.isatty()` is True: any test that exercises such a path
# without itself forcing/mocking stdin then reaches a bare `input()` and BLOCKS FOREVER waiting for
# keystrokes (observed: `test_configure_non_interactive_without_yes_refuses` hung a real-terminal run
# for 40+ minutes). Reopen this process's stdin on /dev/null so `isatty()` is False and any unguarded
# `input()` raises EOFError instead of hanging, regardless of how the suite was launched. Tests that
# need a TTY still force it explicitly (e.g. monkeypatching `sys.stdin`/`builtins.input`), so they win.
try:
    _devnull = os.open(os.devnull, os.O_RDONLY)
    os.dup2(_devnull, 0)
    os.close(_devnull)
    sys.stdin = open(os.devnull, "r")
    if sys.platform == "win32":
        # On Windows `NUL` is a CHARACTER DEVICE, so `open(os.devnull).isatty()` is True and the
        # guard above silently fails: gates keyed on `sys.stdin.isatty()` (the human-only approval
        # floor, the self-commit prompt) then believed a human was present, which let
        # `aw specs set --status approved` through without `--by-human` and printed the commit prompt
        # into `--json` stdout on the Windows CI runner. Wrap it so `isatty()` reports the truth.
        # A TextIOWrapper subclass keeps a per-instance `__dict__`, so tests that
        # `patch("sys.stdin.isatty", ...)` still override this.
        import io as _io

        class _NotATty(_io.TextIOWrapper):
            def isatty(self) -> bool:  # noqa: D401 - a stream predicate
                return False

        _raw = sys.stdin.buffer.detach()
        sys.stdin = _NotATty(_raw, encoding="utf-8")
except OSError:
    # If stdin cannot be redirected (unusual sandbox), leave it as-is; the git guards above
    # and per-test mocks still apply.
    pass
