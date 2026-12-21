"""Behavioral tests for the widened `attention_contract.TRANSITION_AUTHORITY` (plan 31dov-jij72, Criterion 10)."""

from __future__ import annotations

import unittest

from agent_workflows import attention_contract as A
from agent_workflows import ipd_schema
from agent_workflows import lifecycle_policy as lp


class LegacyKeyTests(unittest.TestCase):
    def test_every_legacy_spec_key_and_field_survives(self) -> None:
        expected = {
            "->reviewed": {
                "who": "reviewer",
                "by_human": False,
                "human_token": False,
                "evidence": False,
                "review_record": True,
            },
            "->approved": {
                "who": "human",
                "by_human": True,
                "human_token": True,
                "evidence": False,
            },
            "->implementing": {
                "who": "executor",
                "by_human": False,
                "human_token": False,
                "evidence": False,
            },
            "->implemented": {
                "who": "executor",
                "by_human": False,
                "human_token": False,
                "evidence": True,
            },
            "->deferred": {
                "who": "any",
                "by_human": False,
                "human_token": False,
                "evidence": False,
                "requires_gate": True,
            },
        }
        for key, fields in expected.items():
            self.assertIn(key, A.TRANSITION_AUTHORITY)
            entry = A.TRANSITION_AUTHORITY[key]
            self.assertEqual(entry, fields, key)
            self.assertNotIn("contract_closed", entry, key)

    def test_legacy_lookup_shape_still_works(self) -> None:
        self.assertTrue(A.TRANSITION_AUTHORITY.get("->approved", {}).get("by_human"))
        self.assertTrue(A.TRANSITION_AUTHORITY.get("->implemented", {}).get("evidence"))


class PairLookupTests(unittest.TestCase):
    def test_lookup_reads_the_same_table(self) -> None:
        got = A.transition_authority_for("ipd", "reviewed", "approved")
        self.assertEqual(got["matched_keys"], ("ipd:*->approved",))
        self.assertTrue(got["contract_closed"])
        self.assertEqual(got["automated_sibling_status"], "auto-approved")
        self.assertIsNot(got, A.TRANSITION_AUTHORITY["ipd:*->approved"])

    def test_lookup_never_mutates_the_table(self) -> None:
        before = {k: dict(v) for k, v in A.TRANSITION_AUTHORITY.items()}
        got = A.transition_authority_for("spec", "reviewed", "approved")
        got["contract_closed"] = False
        self.assertEqual(
            {k: dict(v) for k, v in A.TRANSITION_AUTHORITY.items()}, before
        )

    def test_spec_lookup_layers_legacy_then_pair(self) -> None:
        got = A.transition_authority_for("specs", "implementing", "implemented")
        self.assertEqual(got["matched_keys"], ("->implemented", "spec:*->implemented"))
        self.assertTrue(got["evidence"])
        self.assertFalse(got["contract_closed"])
        self.assertTrue(got["terminal"])

    def test_contract_closed_set_matches_the_table(self) -> None:
        closed = {
            k for k, v in A.TRANSITION_AUTHORITY.items() if v.get("contract_closed")
        }
        self.assertEqual(closed, set(lp.CONTRACT_CLOSED_TRANSITIONS))
        for row in lp.CONTRACT_CLOSED_TRANSITIONS:
            kind, _, target = lp.parse_transition_key(row)
            for src in sorted(A.ARTIFACT_STATUS_VOCABULARY[kind]):
                if A.transition_legal(kind, src, target):
                    self.assertTrue(
                        A.transition_authority_for(kind, src, target)[
                            "contract_closed"
                        ],
                        (row, src),
                    )

    def test_every_pair_entry_carries_the_policy_fields(self) -> None:
        for key, entry in A.TRANSITION_AUTHORITY.items():
            if key.startswith("->"):
                continue
            self.assertIn("contract_closed", entry, key)
            self.assertIn("automated_sibling_status", entry, key)

    def test_unlisted_and_unknown_lookups_return_defaults(self) -> None:
        got = A.transition_authority_for("ipd", "draft", "to-review")
        self.assertEqual(got["matched_keys"], ())
        self.assertFalse(got["contract_closed"])
        self.assertFalse(got["terminal"])
        self.assertIsNone(got["automated_sibling_status"])
        self.assertEqual(
            A.transition_authority_for("widget", "a", "b")["matched_keys"], ()
        )
        self.assertEqual(A.transition_authority_for(None, "", "")["matched_keys"], ())

    def test_terminal_falls_back_to_the_type_terminal_set(self) -> None:
        self.assertTrue(
            A.transition_authority_for("ipd", "reviewed", "superseded")["terminal"]
        )
        self.assertTrue(
            A.transition_authority_for("prompt", "pending", "not-executed")["terminal"]
        )
        self.assertFalse(
            A.transition_authority_for("backlog", "open", "graduated")["terminal"]
        )


class AutoApprovedReuseTests(unittest.TestCase):
    def test_auto_approved_is_reused_not_redefined(self) -> None:
        self.assertEqual(
            ipd_schema.READY_TO_EXECUTE, frozenset({"approved", "auto-approved"})
        )
        self.assertEqual(ipd_schema.APPROVAL_STATUSES, frozenset({"approved"}))
        sibling = A.transition_authority_for("ipd", "reviewed", "approved")[
            "automated_sibling_status"
        ]
        self.assertIn(sibling, ipd_schema.READY_TO_EXECUTE)
        self.assertNotIn(sibling, ipd_schema.APPROVAL_STATUSES)
        self.assertIn(sibling, A.ARTIFACT_STATUS_VOCABULARY["ipd"])
        self.assertFalse(
            A.transition_authority_for("ipd", "reviewed", "auto-approved")[
                "contract_closed"
            ]
        )


class TypeVocabularyTests(unittest.TestCase):
    def test_canonical_type_normalization(self) -> None:
        for plural, singular in A.RESOLVER_TYPE_TO_ARTIFACT_TYPE.items():
            self.assertEqual(A.canonical_artifact_type(plural), singular)
            self.assertEqual(A.canonical_artifact_type(singular.upper()), singular)
        self.assertIsNone(A.canonical_artifact_type("widget"))
        self.assertIsNone(A.canonical_artifact_type(None))

    def test_transition_legal_follows_each_graph(self) -> None:
        self.assertTrue(A.transition_legal("spec", "reviewed", "approved"))
        self.assertFalse(A.transition_legal("spec", "draft", "implemented"))
        self.assertTrue(A.transition_legal("backlog", "open", "done"))
        self.assertTrue(A.transition_legal("ipd", "reviewed", "to-review"))
        self.assertFalse(A.transition_legal("ipd", "executed", "draft"))
        self.assertFalse(A.transition_legal("prompt", "executed", "pending"))
        self.assertFalse(A.transition_legal("ipd", "draft", "draft"))
        self.assertFalse(A.transition_legal("walkthrough", "a", "b"))


if __name__ == "__main__":
    unittest.main()
