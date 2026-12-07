"""Behavioral tests for agent_workflows._cli_vocab and agent_workflows._lazy."""

from __future__ import annotations

import importlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import pytest

from agent_workflows import (
    _cli_vocab,
    _lazy,
    backlog,
    completion,
    lifecycle_dirs,
    run_viewer,
)

pytestmark = pytest.mark.core

_REPO_ROOT = Path(__file__).resolve().parents[1]


class CliVocabTests(unittest.TestCase):
    """Pin re-export parity and zero-heavy-import isolation for _cli_vocab."""

    def test_reexport_parity_with_runtime_modules(self) -> None:
        self.assertIs(
            run_viewer.RUNS_VIEWER_LEAF_NAMES, _cli_vocab.RUNS_VIEWER_LEAF_NAMES
        )
        self.assertEqual(
            _cli_vocab.RUNS_VIEWER_LEAF_NAMES,
            (
                "decisions",
                "evidence",
                "list",
                "next",
                "questions",
                "resume",
                "show",
                "status",
                "verify-ledger",
            ),
        )

        self.assertIs(completion.SUPPORTED_SHELLS, _cli_vocab.SUPPORTED_SHELLS)
        self.assertEqual(_cli_vocab.SUPPORTED_SHELLS, ("bash", "zsh", "fish"))

        self.assertEqual(
            _cli_vocab.BACKLOG_STATUS_DIRS,
            lifecycle_dirs.LIFECYCLE_SUBDIRS["backlog"],
        )
        self.assertIs(backlog.STATUS_DIRS, _cli_vocab.BACKLOG_STATUS_DIRS)
        self.assertIs(backlog.STATUSES, _cli_vocab.BACKLOG_STATUSES)
        self.assertIs(backlog.PRIORITIES, _cli_vocab.BACKLOG_PRIORITIES)
        self.assertIs(backlog.KINDS, _cli_vocab.BACKLOG_KINDS)

        self.assertEqual(
            _cli_vocab.BACKLOG_STATUSES, frozenset(_cli_vocab.BACKLOG_STATUS_DIRS)
        )
        self.assertEqual(
            _cli_vocab.BACKLOG_PRIORITIES, frozenset(("high", "medium", "low"))
        )
        self.assertEqual(
            _cli_vocab.BACKLOG_KINDS,
            frozenset(("bug", "feature", "chore", "security", "followup")),
        )

    def test_fresh_import_avoids_heavy_transitive_modules(self) -> None:
        env = dict(os.environ)
        existing_pp = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = (
            f"{_REPO_ROOT}{os.pathsep}{existing_pp}" if existing_pp else str(_REPO_ROOT)
        )
        probe = (
            "import json, sys, agent_workflows._cli_vocab; "
            "print(json.dumps(sorted(sys.modules)))"
        )
        proc = subprocess.run(
            [sys.executable, "-c", probe],
            cwd=str(_REPO_ROOT),
            env=env,
            capture_output=True,
            text=True,
            check=True,
        )
        loaded = set(json.loads(proc.stdout))
        self.assertIn("agent_workflows._cli_vocab", loaded)
        self.assertIn("agent_workflows.lifecycle_dirs", loaded)

        forbidden = {
            "agent_workflows.runner_shared",
            "agent_workflows.platform_lock",
            "agent_workflows.check_engine",
            "agent_workflows.run_viewer",
            "agent_workflows.backlog",
            "agent_workflows.completion",
            "filelock",
        }
        leaked = sorted(forbidden & loaded)
        self.assertEqual(
            leaked,
            [],
            f"Importing agent_workflows._cli_vocab pulled heavy modules: {leaked}",
        )


class LazyModuleTests(unittest.TestCase):
    """Pin LazyModule / lazy_module deferred loading, forwarding, caching, and errors."""

    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self._mod_dir = Path(self._tmpdir.name)
        self._created_names: list[str] = []
        sys.path.insert(0, str(self._mod_dir))

    def tearDown(self) -> None:
        if str(self._mod_dir) in sys.path:
            sys.path.remove(str(self._mod_dir))
        for name in self._created_names:
            sys.modules.pop(name, None)
        importlib.invalidate_caches()
        self._tmpdir.cleanup()

    def _write_temp_module(self, name: str, body: str) -> None:
        (self._mod_dir / f"{name}.py").write_text(body, encoding="utf-8")
        self._created_names.append(name)
        sys.modules.pop(name, None)
        importlib.invalidate_caches()

    def test_deferred_import_repr_and_single_load_caching(self) -> None:
        mod_name = "_aw_lazy_test_defer_cache"
        self._write_temp_module(
            mod_name,
            "LOAD_EVENTS = ['loaded']\nVALUE = 42\n",
        )

        proxy = _lazy.lazy_module(mod_name)
        self.assertIsInstance(proxy, _lazy.LazyModule)
        self.assertNotIn(mod_name, sys.modules)
        self.assertEqual(repr(proxy), f"<LazyModule {mod_name!r}>")
        # Calling repr() must not trigger module import.
        self.assertNotIn(mod_name, sys.modules)

        with mock.patch(
            "importlib.import_module", wraps=importlib.import_module
        ) as spy:
            self.assertEqual(proxy.VALUE, 42)
            self.assertIn(mod_name, sys.modules)
            self.assertEqual(proxy.LOAD_EVENTS, ["loaded"])
            self.assertEqual(proxy.VALUE, 42)
            self.assertEqual(spy.call_count, 1)

        self.assertEqual(repr(proxy), repr(sys.modules[mod_name]))

    def test_setattr_delattr_and_dir_forwarding_trigger_load(self) -> None:
        # __setattr__ on an unloaded proxy loads and mutates the real module.
        set_name = "_aw_lazy_test_setattr"
        self._write_temp_module(set_name, "X = 1\n")
        set_proxy = _lazy.LazyModule(set_name)
        self.assertNotIn(set_name, sys.modules)
        set_proxy.X = 99
        self.assertIn(set_name, sys.modules)
        self.assertEqual(sys.modules[set_name].X, 99)
        self.assertEqual(set_proxy.X, 99)

        # __delattr__ on an unloaded proxy loads and deletes the attribute.
        del_name = "_aw_lazy_test_delattr"
        self._write_temp_module(del_name, "TEMP = 'drop-me'\nKEEP = True\n")
        del_proxy = _lazy.LazyModule(del_name)
        self.assertNotIn(del_name, sys.modules)
        del del_proxy.TEMP
        self.assertIn(del_name, sys.modules)
        self.assertFalse(hasattr(sys.modules[del_name], "TEMP"))
        self.assertTrue(del_proxy.KEEP)

        # __dir__ on an unloaded proxy loads and mirrors dir(module).
        dir_name = "_aw_lazy_test_dir"
        self._write_temp_module(dir_name, "ALPHA = 1\nBETA = 2\n")
        dir_proxy = _lazy.lazy_module(dir_name)
        self.assertNotIn(dir_name, sys.modules)
        names = dir(dir_proxy)
        self.assertIn(dir_name, sys.modules)
        self.assertIn("ALPHA", names)
        self.assertIn("BETA", names)
        self.assertEqual(names, sorted(dir(sys.modules[dir_name])))

    def test_missing_module_raises_module_not_found_error(self) -> None:
        missing_name = "_aw_lazy_nonexistent_module_xyz_999"
        proxy = _lazy.lazy_module(missing_name)
        self.assertEqual(repr(proxy), f"<LazyModule {missing_name!r}>")

        with self.assertRaises(ModuleNotFoundError):
            _ = proxy.anything
        with self.assertRaises(ModuleNotFoundError):
            proxy.anything = 1
        with self.assertRaises(ModuleNotFoundError):
            del proxy.anything
        with self.assertRaises(ModuleNotFoundError):
            dir(proxy)

    def test_missing_attribute_raises_attribute_error(self) -> None:
        mod_name = "_aw_lazy_test_missing_attr"
        self._write_temp_module(mod_name, "PRESENT = 'ok'\n")
        proxy = _lazy.lazy_module(mod_name)

        self.assertEqual(proxy.PRESENT, "ok")
        with self.assertRaises(AttributeError):
            _ = proxy.ABSENT
        with self.assertRaises(AttributeError):
            del proxy.ABSENT


if __name__ == "__main__":
    unittest.main()
