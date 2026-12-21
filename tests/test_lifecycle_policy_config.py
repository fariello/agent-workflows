"""Behavioral tests for `config.read_lifecycle_automation_policy` (plan 31dov-jij72, spec 96neb-muh63 6.1)."""

from __future__ import annotations

import json
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from agent_workflows import config
from agent_workflows.project_schema import parse_portable_policy

KEY = config.LIFECYCLE_AUTOMATION_POLICY_KEY


def _write(tmp: str, payload) -> Path:
    cfg = Path(tmp) / ".aw" / "config"
    cfg.mkdir(parents=True, exist_ok=True)
    path = cfg / "project.json"
    path.write_text(
        payload if isinstance(payload, str) else json.dumps(payload), encoding="utf-8"
    )
    return path


def _read(payload):
    with TemporaryDirectory() as tmp:
        _write(tmp, payload)
        return config.read_lifecycle_automation_policy(tmp)


class AbsentConfigTests(unittest.TestCase):
    def test_key_name(self) -> None:
        self.assertEqual(KEY, "lifecycle_automation_policy")

    def test_absent_file_is_default_with_zero_errors(self) -> None:
        with TemporaryDirectory() as tmp:
            result = config.read_lifecycle_automation_policy(tmp)
        self.assertEqual(result.errors, ())
        self.assertTrue(result.ok)
        self.assertEqual((result.transitions, result.conditions), ({}, {}))
        self.assertFalse(result.configured)

    def test_absent_key_is_default_with_zero_errors(self) -> None:
        result = _read({"role": "target"})
        self.assertEqual(result.errors, ())
        self.assertFalse(result.configured)


class ValidConfigTests(unittest.TestCase):
    def test_valid_entries_load_and_normalize(self) -> None:
        result = _read(
            {
                KEY: {
                    "transitions": {
                        "ipd:reviewed->auto-approved": "deny",
                        "plans:*->executed": "DENY",
                        "backlog:*->done": "allow",
                        "ipd:*->approved": "deny",
                    },
                    "conditions": {"C-1": "allow", "c-2": "deny", "C-7": "deny"},
                }
            }
        )
        self.assertEqual(result.errors, ())
        self.assertTrue(result.configured)
        self.assertEqual(
            result.transitions,
            {
                "ipd:reviewed->auto-approved": "deny",
                "ipd:*->executed": "deny",
                "backlog:*->done": "allow",
                "ipd:*->approved": "deny",
            },
        )
        self.assertEqual(
            result.conditions, {"C-1": "allow", "C-2": "deny", "C-7": "deny"}
        )

    def test_empty_policy_object_is_valid(self) -> None:
        result = _read({KEY: {}})
        self.assertEqual(result.errors, ())
        self.assertTrue(result.configured)


class ErrorTests(unittest.TestCase):
    def _codes(self, result):
        return [e.code for e in result.errors]

    def test_unreadable_existing_file_is_an_error(self) -> None:
        if os.name != "posix" or os.geteuid() == 0:
            self.skipTest("needs a non-root POSIX user to make a file unreadable")
        with TemporaryDirectory() as tmp:
            path = _write(tmp, {KEY: {}})
            path.chmod(0)
            try:
                result = config.read_lifecycle_automation_policy(tmp)
            finally:
                path.chmod(0o644)
        self.assertEqual(self._codes(result), ["unreadable"])

    def test_directory_in_place_of_file_is_an_error(self) -> None:
        with TemporaryDirectory() as tmp:
            (Path(tmp) / ".aw" / "config" / "project.json").mkdir(parents=True)
            result = config.read_lifecycle_automation_policy(tmp)
        self.assertEqual(self._codes(result), ["unreadable"])

    def test_unparseable_json_is_an_error(self) -> None:
        self.assertEqual(self._codes(_read("{not json")), ["unparseable"])

    def test_non_object_root_is_an_error(self) -> None:
        self.assertEqual(self._codes(_read([1, 2])), ["non-object-root"])

    def test_non_object_policy_value_is_an_error(self) -> None:
        for value in ("deny", ["ipd:*->executed"], 3, None):
            result = _read({KEY: value})
            self.assertEqual(self._codes(result), ["non-object-policy"], value)
            self.assertTrue(result.configured)

    def test_unknown_subkey_is_an_error(self) -> None:
        result = _read({KEY: {"transitions": {}, "defaults": {}}})
        self.assertEqual(self._codes(result), ["unknown-subkey"])

    def test_non_object_transitions_or_conditions_is_an_error(self) -> None:
        self.assertEqual(
            self._codes(_read({KEY: {"transitions": ["x"]}})),
            ["non-object-transitions"],
        )
        self.assertEqual(
            self._codes(_read({KEY: {"conditions": "C-1"}})), ["non-object-conditions"]
        )

    def test_malformed_pair_keys_are_errors(self) -> None:
        for bad in (
            "ipd->approved",
            "widget:draft->reviewed",
            "ipd:draft->bogus",
            "ipd:bogus->reviewed",
            "ipd:executed->draft",
            "spec:draft->implemented",
        ):
            result = _read({KEY: {"transitions": {bad: "deny"}}})
            self.assertEqual(self._codes(result), ["malformed-transition-key"], bad)
            self.assertEqual(result.transitions, {})

    def test_out_of_vocabulary_values_are_errors(self) -> None:
        for value in ("denied", "yes", True, None, 1):
            result = _read(
                {
                    KEY: {
                        "transitions": {"ipd:*->executed": value},
                        "conditions": {"C-1": value},
                    }
                }
            )
            self.assertEqual(
                self._codes(result), ["invalid-action", "invalid-action"], value
            )

    def test_contract_closed_allow_is_an_error_from_any_source(self) -> None:
        for key in (
            "ipd:*->approved",
            "ipd:reviewed->approved",
            "ipd:to-review->approved",
            "spec:*->approved",
            "spec:reviewed->approved",
        ):
            result = _read({KEY: {"transitions": {key: "allow"}}})
            self.assertEqual(self._codes(result), ["contract-closed"], key)
            self.assertEqual(result.transitions, {}, key)
        for key in ("spec:*->implemented", "spec:implementing->implemented"):
            for action in ("allow", "deny"):
                result = _read({KEY: {"transitions": {key: action}}})
                self.assertEqual(result.errors, (), (key, action))
                self.assertEqual(result.transitions, {key: action}, (key, action))

    def test_every_invariant_key_is_an_error(self) -> None:
        for inv in ("C-4", "C-5-DEMAND", "C-6-DONE", "C-8", "C-9", "C-10", "c-9"):
            for value in ("allow", "deny"):
                result = _read({KEY: {"conditions": {inv: value}}})
                self.assertEqual(self._codes(result), ["invariant-key"], (inv, value))
                self.assertEqual(result.conditions, {})

    def test_unknown_condition_is_an_error(self) -> None:
        self.assertEqual(
            self._codes(_read({KEY: {"conditions": {"C-42": "deny"}}})),
            ["unknown-condition"],
        )

    def test_valid_remainder_survives_alongside_errors(self) -> None:
        result = _read(
            {
                KEY: {
                    "transitions": {
                        "ipd:*->executed": "deny",
                        "ipd:*->approved": "allow",
                    },
                    "conditions": {"C-9": "deny"},
                }
            }
        )
        self.assertEqual(result.transitions, {"ipd:*->executed": "deny"})
        self.assertEqual(
            sorted(self._codes(result)), ["contract-closed", "invariant-key"]
        )
        self.assertFalse(result.ok)
        for err in result.errors:
            self.assertTrue(err.location.startswith(KEY))
            self.assertTrue(err.message)


class RoundTripTests(unittest.TestCase):
    def test_portable_policy_preserves_the_key(self) -> None:
        value = {
            "transitions": {"ipd:*->executed": "deny"},
            "conditions": {"C-2": "deny"},
        }
        policy = parse_portable_policy(
            {"schema_version": 2, "role": "target", KEY: value}
        )
        self.assertEqual(policy.unknown_fields[KEY], value)
        self.assertEqual(policy.to_dict()[KEY], value)


if __name__ == "__main__":
    unittest.main()
