"""Behavioral tests for the lifecycle automation policy predicate (plan 31dov-jij72, spec 96neb-muh63)."""

from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from agent_workflows import attention_contract as A
from agent_workflows import config
from agent_workflows import ipd_schema
from agent_workflows import lifecycle_policy as lp

REPO_ROOT = Path(__file__).resolve().parent.parent
BOT = "aw oc run model=test-model"
HUMAN = "maintainer"


def _auto(**kw):
    return lp.ConditionState(is_automated=True, **kw)


def _human(**kw):
    return lp.ConditionState(is_automated=False, **kw)


def _policy(transitions=None, conditions=None, errors=()):
    return config.LifecyclePolicyConfigResult(
        transitions=dict(transitions or {}),
        conditions=dict(conditions or {}),
        errors=tuple(errors),
        configured=True,
    )


def _boom():
    raise RuntimeError("helper exploded")


def _legal_sources(kind, target):
    return sorted(
        s
        for s in A.ARTIFACT_STATUS_VOCABULARY[kind]
        if A.transition_legal(kind, s, target)
    )


class VerdictTests(unittest.TestCase):
    """(a) every verdict, and exact-over-wildcard precedence."""

    def test_human_ordinary_transition_is_permit(self) -> None:
        v = lp.evaluate_transition("ipd", "draft", "to-review", _human(), actor=HUMAN)
        self.assertEqual(v.verdict, lp.PERMIT)
        self.assertIsNone(v.closure_kind)
        self.assertEqual(v.effective_target_status, "to-review")
        self.assertEqual(v.attested_actor, HUMAN)
        self.assertEqual(v.effective_overrides, ())

    def test_automated_permitted_transition_is_permit_with_attestation(self) -> None:
        v = lp.evaluate_transition(
            "ipd", "reviewed", "auto-approved", _auto(), actor=BOT
        )
        self.assertEqual(v.verdict, lp.PERMIT_WITH_ATTESTATION)
        self.assertEqual(v.effective_target_status, "auto-approved")
        self.assertEqual(v.attested_actor, BOT)
        self.assertEqual(v.effective_overrides, ())

    def test_policy_closed_transition_is_refuse_with_remedy(self) -> None:
        policy = _policy({"ipd:reviewed->auto-approved": "deny"})
        v = lp.evaluate_transition(
            "ipd", "reviewed", "auto-approved", _auto(), policy, actor=BOT
        )
        self.assertEqual(v.verdict, lp.REFUSE)
        self.assertEqual(v.closure_kind, "policy-closed")
        self.assertEqual(v.remedy_flag, "--policy-allow ipd:reviewed->auto-approved")
        self.assertFalse(v.permitted)

    def test_exact_rule_beats_wildcard_in_both_directions(self) -> None:
        open_exact = _policy(
            {"backlog:*->done": "deny", "backlog:graduated->done": "allow"}
        )
        self.assertEqual(
            lp.evaluate_transition(
                "backlog", "graduated", "done", _auto(), open_exact, actor=BOT
            ).verdict,
            lp.PERMIT_WITH_ATTESTATION,
        )
        self.assertEqual(
            lp.evaluate_transition(
                "backlog", "open", "done", _auto(), open_exact, actor=BOT
            ).verdict,
            lp.REFUSE,
        )
        closed_exact = _policy(
            {"backlog:*->done": "allow", "backlog:open->done": "deny"}
        )
        self.assertEqual(
            lp.evaluate_transition(
                "backlog", "open", "done", _auto(), closed_exact, actor=BOT
            ).closure_kind,
            "policy-closed",
        )
        self.assertEqual(
            lp.evaluate_transition(
                "backlog", "blocked", "done", _auto(), closed_exact, actor=BOT
            ).verdict,
            lp.PERMIT_WITH_ATTESTATION,
        )

    def test_policy_closure_does_not_bind_a_human(self) -> None:
        policy = _policy({"backlog:*->done": "deny"})
        v = lp.evaluate_transition(
            "backlog", "open", "done", _human(), policy, actor=HUMAN
        )
        self.assertEqual(v.verdict, lp.PERMIT)

    def test_unspecified_condition_state_is_treated_as_automated(self) -> None:
        v = lp.evaluate_transition("ipd", "reviewed", "approved", actor=BOT)
        self.assertEqual(v.closure_kind, "contract-closed")

    def test_plural_resolver_type_is_accepted(self) -> None:
        v = lp.evaluate_transition("plans", "draft", "to-review", _human(), actor=HUMAN)
        self.assertEqual(v.verdict, lp.PERMIT)
        self.assertEqual(v.transition_key, "ipd:draft->to-review")

    def test_invalid_inputs_refuse_without_raising(self) -> None:
        for args in (
            ("nonsense", "a", "b"),
            ("ipd", "draft", "bogus"),
            ("ipd", "draft", ""),
        ):
            v = lp.evaluate_transition(*args, _human(), actor=HUMAN)
            self.assertEqual(v.verdict, lp.REFUSE, args)
            self.assertEqual(v.closure_kind, "invalid-input", args)


class PermissiveDefaultTests(unittest.TestCase):
    """(b) Criterion 3: an unlisted pair is permitted, by an automated actor, under default config."""

    def test_unlisted_pairs_are_permitted_to_automation(self) -> None:
        for kind, old, new in (
            ("ipd", "reviewed", "auto-approved"),
            ("ipd", "to-review", "reviewed"),
            ("ipd", "approved", "executed"),
            ("ipd", "reviewed", "superseded"),
            ("backlog", "open", "graduated"),
            ("backlog", "graduated", "done"),
            ("spec", "approved", "implementing"),
            ("prompt", "pending", "executed"),
        ):
            with self.subTest(pair=f"{kind}:{old}->{new}"):
                v = lp.evaluate_transition(kind, old, new, _auto(), None, actor=BOT)
                self.assertTrue(v.permitted)
                self.assertEqual(v.verdict, lp.PERMIT_WITH_ATTESTATION)


class DefaultClosesContractClosedTests(unittest.TestCase):
    """(c) Criterion 13: with no project.json, every 6.4 row is closed and named contract-closed."""

    def test_default_policy_from_an_empty_repo_closes_every_6_4_row(self) -> None:
        with TemporaryDirectory() as tmp:
            policy = config.read_lifecycle_automation_policy(tmp)
        self.assertEqual(policy.errors, ())
        self.assertEqual(
            lp.CONTRACT_CLOSED_TRANSITIONS,
            ("ipd:*->approved", "spec:*->approved"),
        )
        self.assertEqual(
            set(lp.DEFAULT_CLOSED_TRANSITIONS), set(lp.CONTRACT_CLOSED_TRANSITIONS)
        )
        for row in lp.CONTRACT_CLOSED_TRANSITIONS:
            kind, _, target = lp.parse_transition_key(row)
            sources = _legal_sources(kind, target)
            self.assertTrue(sources, row)
            for src in sources:
                with self.subTest(row=row, src=src):
                    v = lp.evaluate_transition(
                        kind, src, target, _auto(), policy, actor=BOT
                    )
                    self.assertEqual(v.verdict, lp.REFUSE)
                    self.assertEqual(v.closure_kind, "contract-closed")
                    self.assertIn("CONTRACT-CLOSED", v.reason)

    def test_automated_approved_refusal_names_the_auto_approved_sibling(self) -> None:
        v = lp.evaluate_transition("ipd", "reviewed", "approved", _auto(), actor=BOT)
        self.assertIn("ipd:reviewed->auto-approved", v.reason)

    def test_human_may_still_perform_contract_closed_transitions(self) -> None:
        v = lp.evaluate_transition(
            "ipd", "reviewed", "approved", _human(by_human=True), actor=HUMAN
        )
        self.assertEqual(v.verdict, lp.PERMIT)
        v = lp.evaluate_transition(
            "spec", "reviewed", "approved", _human(by_human=True), actor=HUMAN
        )
        self.assertEqual(v.verdict, lp.PERMIT)


class ContractClosedOverrideTests(unittest.TestCase):
    """(d) Criterion 6: every 6.4 pair refuses every loosening override, even with malformed config."""

    def test_every_6_4_pair_refuses_every_loosening_path(self) -> None:
        broken = _policy(
            errors=(config.LifecyclePolicyConfigError("x", "bad", "broken"),)
        )
        attempts = {
            "default": None,
            "config-allow": _policy(
                {"ipd:*->approved": "allow", "spec:*->approved": "allow"}
            ),
            "malformed-config": broken,
        }
        for row in lp.CONTRACT_CLOSED_TRANSITIONS:
            kind, _, target = lp.parse_transition_key(row)
            for src in _legal_sources(kind, target):
                exact = f"{kind}:{src}->{target}"
                for label, policy in attempts.items():
                    for allow in ((), (row,), (exact,), ("C-1", "C-7", row)):
                        override = lp.PolicyOverride(allow=allow)
                        for state in (_auto(), _human(by_human=True)):
                            if not allow and not state.is_automated:
                                continue
                            with self.subTest(
                                row=row,
                                src=src,
                                cfg=label,
                                allow=allow,
                                auto=state.is_automated,
                            ):
                                v = lp.evaluate_transition(
                                    kind,
                                    src,
                                    target,
                                    state,
                                    policy,
                                    override,
                                    BOT if state.is_automated else HUMAN,
                                )
                                self.assertEqual(v.verdict, lp.REFUSE)
                                self.assertEqual(v.closure_kind, "contract-closed")

    def test_contract_closed_beats_config_error(self) -> None:
        broken = _policy(
            errors=(config.LifecyclePolicyConfigError("x", "bad", "broken"),)
        )
        v = lp.evaluate_transition(
            "spec", "reviewed", "approved", _auto(), broken, actor=BOT
        )
        self.assertEqual(v.closure_kind, "contract-closed")

    def test_config_error_refuses_everything_else_and_lists_each(self) -> None:
        broken = _policy(
            errors=(
                config.LifecyclePolicyConfigError("loc.one", "bad", "first problem"),
                config.LifecyclePolicyConfigError("loc.two", "bad", "second problem"),
            )
        )
        for state, actor in ((_auto(), BOT), (_human(), HUMAN)):
            v = lp.evaluate_transition(
                "ipd", "draft", "to-review", state, broken, actor=actor
            )
            self.assertEqual(v.closure_kind, "config-error")
            self.assertIn("first problem", v.reason)
            self.assertIn("second problem", v.reason)


class OverrideTests(unittest.TestCase):
    """(e) Criteria 5 and 7: recording, tightening precedence, and the C-3 floor."""

    def test_effective_loosening_override_is_recorded(self) -> None:
        policy = _policy({"backlog:*->done": "deny"})
        v = lp.evaluate_transition(
            "backlog",
            "open",
            "done",
            _auto(),
            policy,
            lp.PolicyOverride(allow=("backlog:*->done",)),
            BOT,
        )
        self.assertEqual(v.verdict, lp.PERMIT_WITH_ATTESTATION)
        self.assertEqual(v.effective_overrides, ("backlog:*->done",))
        self.assertEqual(v.attested_actor, f"{BOT}, --policy-allow backlog:*->done")

    def test_inconsequential_loosening_override_is_not_recorded(self) -> None:
        v = lp.evaluate_transition(
            "backlog",
            "open",
            "done",
            _auto(),
            None,
            lp.PolicyOverride(allow=("backlog:*->done", "C-2")),
            BOT,
        )
        self.assertEqual(v.verdict, lp.PERMIT_WITH_ATTESTATION)
        self.assertEqual(v.effective_overrides, ())
        self.assertEqual(v.attested_actor, BOT)

    def test_condition_loosening_override_is_recorded_when_it_opens_c1(self) -> None:
        state = _auto(blocking_open_questions=("OQ-02",))
        closed = lp.evaluate_transition(
            "ipd", "reviewed", "auto-approved", state, None, actor=BOT
        )
        self.assertEqual(closed.closure_kind, "policy-closed")
        self.assertIn("OQ-02", closed.reason)
        self.assertEqual(closed.remedy_flag, "--policy-allow C-1")
        opened = lp.evaluate_transition(
            "ipd",
            "reviewed",
            "auto-approved",
            state,
            None,
            lp.PolicyOverride(allow=("C-1",)),
            BOT,
        )
        self.assertEqual(opened.verdict, lp.PERMIT_WITH_ATTESTATION)
        self.assertEqual(opened.effective_overrides, ("C-1",))
        self.assertIn("--policy-allow C-1", opened.attested_actor)

    def test_tightening_override_refuses_any_caller_and_is_never_recorded(self) -> None:
        deny = lp.PolicyOverride(deny=("ipd:*->executed",))
        for state, actor in ((_auto(), BOT), (_human(), HUMAN)):
            v = lp.evaluate_transition(
                "ipd", "approved", "executed", state, None, deny, actor
            )
            self.assertEqual(v.closure_kind, "policy-closed")
            self.assertEqual(v.effective_overrides, ())
        unrelated = lp.evaluate_transition(
            "ipd",
            "draft",
            "to-review",
            _auto(),
            None,
            lp.PolicyOverride(deny=("ipd:*->executed", "C-2")),
            BOT,
        )
        self.assertEqual(unrelated.verdict, lp.PERMIT_WITH_ATTESTATION)
        self.assertEqual(unrelated.effective_overrides, ())
        self.assertNotIn("policy-deny", unrelated.attested_actor)

    def test_condition_tightening_override_closes_c2(self) -> None:
        state = _auto(nonblocking_open_questions=("OQ-05",))
        self.assertTrue(
            lp.evaluate_transition(
                "ipd", "reviewed", "auto-approved", state, actor=BOT
            ).permitted
        )
        v = lp.evaluate_transition(
            "ipd",
            "reviewed",
            "auto-approved",
            state,
            None,
            lp.PolicyOverride(deny=("C-2",)),
            BOT,
        )
        self.assertEqual(v.closure_kind, "policy-closed")

    def test_tightening_beats_loosening_on_the_same_rule(self) -> None:
        both = lp.PolicyOverride(allow=("backlog:*->done",), deny=("backlog:*->done",))
        v = lp.evaluate_transition(
            "backlog",
            "open",
            "done",
            _auto(),
            _policy({"backlog:*->done": "deny"}),
            both,
            BOT,
        )
        self.assertEqual(v.verdict, lp.REFUSE)
        self.assertEqual(v.closure_kind, "policy-closed")
        state = _auto(blocking_open_questions=("OQ-01",))
        both_c = lp.PolicyOverride(allow=("C-1",), deny=("C-1",))
        self.assertEqual(
            lp.evaluate_transition(
                "ipd", "reviewed", "auto-approved", state, None, both_c, BOT
            ).verdict,
            lp.REFUSE,
        )

    def test_c3_floor_refuses_every_loosening_override(self) -> None:
        state = _auto(review_findings_at_or_above_threshold=True)
        for allow in (
            (),
            ("C-3",),
            ("ipd:*->auto-approved",),
            ("C-1", "C-2", "C-3", "C-5", "C-6", "C-7"),
        ):
            v = lp.evaluate_transition(
                "ipd",
                "reviewed",
                "auto-approved",
                state,
                None,
                lp.PolicyOverride(allow=allow),
                BOT,
            )
            self.assertEqual(v.closure_kind, "invariant", allow)
        human = lp.evaluate_transition(
            "ipd",
            "reviewed",
            "approved",
            _human(by_human=True, review_findings_at_or_above_threshold=True),
            None,
            lp.PolicyOverride(allow=("C-3",)),
            HUMAN,
        )
        self.assertEqual(human.closure_kind, "invariant")

    def test_c3_below_threshold_is_policy_and_configurable(self) -> None:
        state = _auto(review_findings_below_threshold=2)
        self.assertTrue(
            lp.evaluate_transition(
                "ipd", "reviewed", "auto-approved", state, actor=BOT
            ).permitted
        )
        policy = _policy(conditions={"C-3": "deny"})
        self.assertEqual(
            lp.evaluate_transition(
                "ipd", "reviewed", "auto-approved", state, policy, actor=BOT
            ).closure_kind,
            "policy-closed",
        )

    def test_c7_terminal_condition_closes_automated_terminal_writes_only(self) -> None:
        policy = _policy(conditions={"C-7": "deny"})
        self.assertEqual(
            lp.evaluate_transition(
                "ipd", "approved", "executed", _auto(), policy, actor=BOT
            ).closure_kind,
            "policy-closed",
        )
        self.assertTrue(
            lp.evaluate_transition(
                "ipd", "draft", "to-review", _auto(), policy, actor=BOT
            ).permitted
        )
        self.assertEqual(
            lp.evaluate_transition(
                "ipd", "approved", "executed", _human(), policy, actor=HUMAN
            ).verdict,
            lp.PERMIT,
        )

    def test_spec_implemented_is_policy_governed_under_c7(self) -> None:
        default_v = lp.evaluate_transition(
            "spec", "implementing", "implemented", _auto(), None, actor=BOT
        )
        self.assertEqual(default_v.verdict, lp.PERMIT_WITH_ATTESTATION)
        self.assertIsNone(default_v.closure_kind)

        deny_pair = _policy({"spec:*->implemented": "deny"})
        refused_pair = lp.evaluate_transition(
            "spec", "implementing", "implemented", _auto(), deny_pair, actor=BOT
        )
        self.assertEqual(refused_pair.verdict, lp.REFUSE)
        self.assertEqual(refused_pair.closure_kind, "policy-closed")
        self.assertEqual(
            refused_pair.remedy_flag, "--policy-allow spec:implementing->implemented"
        )
        opened_pair = lp.evaluate_transition(
            "spec",
            "implementing",
            "implemented",
            _auto(),
            deny_pair,
            lp.PolicyOverride(allow=("spec:implementing->implemented",)),
            BOT,
        )
        self.assertEqual(opened_pair.verdict, lp.PERMIT_WITH_ATTESTATION)
        self.assertEqual(
            opened_pair.effective_overrides, ("spec:implementing->implemented",)
        )

        deny_c7 = _policy(conditions={"C-7": "deny"})
        refused_c7 = lp.evaluate_transition(
            "spec", "implementing", "implemented", _auto(), deny_c7, actor=BOT
        )
        self.assertEqual(refused_c7.verdict, lp.REFUSE)
        self.assertEqual(refused_c7.closure_kind, "policy-closed")
        self.assertEqual(refused_c7.remedy_flag, "--policy-allow C-7")
        opened_c7 = lp.evaluate_transition(
            "spec",
            "implementing",
            "implemented",
            _auto(),
            deny_c7,
            lp.PolicyOverride(allow=("C-7",)),
            BOT,
        )
        self.assertEqual(opened_c7.verdict, lp.PERMIT_WITH_ATTESTATION)
        self.assertEqual(opened_c7.effective_overrides, ("C-7",))

    def test_c6_done_gate_is_an_invariant(self) -> None:
        v = lp.evaluate_transition(
            "backlog",
            "graduated",
            "done",
            _auto(release_gate_close_refused=True),
            None,
            lp.PolicyOverride(allow=("C-6", "backlog:*->done")),
            BOT,
        )
        self.assertEqual(v.closure_kind, "invariant")

    def test_overrides_naming_invariants_or_unknown_tokens_are_rejected(self) -> None:
        for token in ("C-4", "C-8", "c-9", "C-10", "C-5-DEMAND", "C-6-done"):
            for direction in ("allow", "deny"):
                override = lp.PolicyOverride(**{direction: (token,)})
                v = lp.evaluate_transition(
                    "ipd", "draft", "to-review", _auto(), None, override, BOT
                )
                self.assertEqual(v.closure_kind, "invalid-override", (direction, token))
                self.assertIn("INVARIANT", v.reason)
        for token in ("C-99", "ipd:executed->draft", "not a key"):
            v = lp.evaluate_transition(
                "ipd",
                "draft",
                "to-review",
                _auto(),
                None,
                lp.PolicyOverride(allow=(token,)),
                BOT,
            )
            self.assertEqual(v.closure_kind, "invalid-override", token)


class DistinguishabilityTests(unittest.TestCase):
    """(f) Criterion 8: an automated advance is never mistakable for a human's."""

    def test_automated_by_human_is_refused(self) -> None:
        v = lp.evaluate_transition(
            "ipd", "reviewed", "auto-approved", _auto(by_human=True), actor=BOT
        )
        self.assertEqual(v.closure_kind, "invariant")
        self.assertIn("--by-human", v.reason)

    def test_automated_approval_field_is_refused(self) -> None:
        v = lp.evaluate_transition(
            "ipd",
            "reviewed",
            "auto-approved",
            _auto(has_approval_field=True),
            actor=BOT,
        )
        self.assertEqual(v.closure_kind, "invariant")

    def test_approval_field_outside_approved_is_refused_even_for_humans(self) -> None:
        v = lp.evaluate_transition(
            "ipd",
            "reviewed",
            "auto-approved",
            _human(has_approval_field=True),
            actor=HUMAN,
        )
        self.assertEqual(v.closure_kind, "invariant")
        ok = lp.evaluate_transition(
            "ipd",
            "reviewed",
            "approved",
            _human(by_human=True, has_approval_field=True),
            actor=HUMAN,
        )
        self.assertEqual(ok.verdict, lp.PERMIT)
        self.assertEqual(ipd_schema.APPROVAL_STATUSES, frozenset({"approved"}))

    def test_bare_human_looking_automated_actor_is_refused(self) -> None:
        for actor in (
            "maintainer",
            "human",
            "Jane Doe",
            "someone@example.org",
            "aw by-human",
        ):
            v = lp.evaluate_transition(
                "ipd", "draft", "to-review", _auto(), actor=actor
            )
            self.assertEqual(v.closure_kind, "invariant", actor)
        for actor in (BOT, "review-split", "aw prompt run runner=oc"):
            self.assertTrue(
                lp.evaluate_transition(
                    "ipd", "draft", "to-review", _auto(), actor=actor
                ).permitted,
                actor,
            )

    def test_invalid_actor_is_refused_via_actor_refusal(self) -> None:
        for actor in ("", "   ", None, "aw oc run (opus)"):
            self.assertIsNotNone(A.actor_refusal(actor), actor)
            for state in (_auto(), _human()):
                v = lp.evaluate_transition(
                    "ipd", "draft", "to-review", state, actor=actor
                )
                self.assertEqual(v.closure_kind, "invariant", actor)
                self.assertIn("C-9", v.reason)


class FailDirectionTests(unittest.TestCase):
    """(g) Criterion 12: each FAIL_DIRECTIONS branch, driven by a raising helper, returns its verdict."""

    def test_table_documents_both_directions_with_reasons(self) -> None:
        for branch in (
            "contract_closed_lookup",
            "config_policy_read",
            "actor_validity_check",
            "c3_findings_floor_check",
            "release_blocker_check",
        ):
            self.assertEqual(lp.FAIL_DIRECTIONS[branch][0], "closed", branch)
        self.assertEqual(
            lp.FAIL_DIRECTIONS["optional_nonblocking_metadata_check"][0], "open"
        )
        for branch, (direction, why) in lp.FAIL_DIRECTIONS.items():
            self.assertIn(direction, ("open", "closed"), branch)
            self.assertTrue(why.strip(), branch)

    def _assert_closed(self, v, branch, kind):
        self.assertEqual(v.verdict, lp.REFUSE, branch)
        self.assertEqual(v.closure_kind, kind, branch)
        self.assertIn(branch, v.reason)
        self.assertIn("failing closed", v.reason)

    def test_contract_closed_lookup_fails_closed(self) -> None:
        original = A.transition_authority_for
        A.transition_authority_for = lambda *a, **k: _boom()
        try:
            v = lp.evaluate_transition(
                "ipd", "draft", "to-review", _human(), actor=HUMAN
            )
        finally:
            A.transition_authority_for = original
        self._assert_closed(v, "contract_closed_lookup", "contract-closed")

    def test_config_policy_read_fails_closed(self) -> None:
        v = lp.evaluate_transition(
            "ipd", "draft", "to-review", _human(), _boom, actor=HUMAN
        )
        self._assert_closed(v, "config_policy_read", "config-error")

    def test_actor_validity_check_fails_closed(self) -> None:
        for state in (
            lp.ConditionState(is_automated=_boom),
            _human(by_human=_boom),
            _human(has_approval_field=_boom),
        ):
            v = lp.evaluate_transition("ipd", "draft", "to-review", state, actor=HUMAN)
            self._assert_closed(v, "actor_validity_check", "invariant")

    def test_c3_findings_floor_check_fails_closed(self) -> None:
        v = lp.evaluate_transition(
            "ipd",
            "reviewed",
            "approved",
            _human(by_human=True, review_findings_at_or_above_threshold=_boom),
            actor=HUMAN,
        )
        self._assert_closed(v, "c3_findings_floor_check", "invariant")

    def test_release_blocker_check_fails_closed(self) -> None:
        for state in (
            _human(release_gate_close_refused=_boom),
            _human(release_blocker_warned=_boom),
        ):
            v = lp.evaluate_transition("backlog", "open", "done", state, actor=HUMAN)
            self.assertEqual(v.verdict, lp.REFUSE)
            self.assertIn("release_blocker_check", v.reason)
            self.assertIn("failing closed", v.reason)

    def test_policy_condition_check_fails_closed(self) -> None:
        for field in (
            "blocking_open_questions",
            "review_findings_below_threshold",
            "automated_scope_reason",
            "terminal_target",
        ):
            v = lp.evaluate_transition(
                "ipd", "reviewed", "auto-approved", _auto(**{field: _boom}), actor=BOT
            )
            self._assert_closed(v, "policy_condition_check", "policy-closed")

    def test_override_parse_fails_closed(self) -> None:
        class Broken:
            @property
            def allow(self):
                raise RuntimeError("unreadable override")

            deny = ()

        v = lp.evaluate_transition(
            "ipd", "draft", "to-review", _human(), None, Broken(), HUMAN
        )
        self._assert_closed(v, "override_parse", "invalid-override")

    def test_optional_nonblocking_metadata_check_fails_open_when_default_open(
        self,
    ) -> None:
        v = lp.evaluate_transition(
            "ipd",
            "reviewed",
            "auto-approved",
            _auto(nonblocking_open_questions=_boom),
            actor=BOT,
        )
        self.assertEqual(v.verdict, lp.PERMIT_WITH_ATTESTATION)
        self.assertTrue(
            any("optional_nonblocking_metadata_check" in d for d in v.diagnostics)
        )

    def test_optional_nonblocking_metadata_check_fails_closed_once_c2_is_denied(
        self,
    ) -> None:
        v = lp.evaluate_transition(
            "ipd",
            "reviewed",
            "auto-approved",
            _auto(nonblocking_open_questions=_boom),
            _policy(conditions={"C-2": "deny"}),
            actor=BOT,
        )
        self._assert_closed(v, "policy_condition_check", "policy-closed")

    def test_unexpected_internal_failure_never_raises(self) -> None:
        v = lp.evaluate_transition(7, "draft", "to-review", _human(), actor=HUMAN)  # type: ignore[arg-type]
        self.assertEqual(v.verdict, lp.REFUSE)
        self.assertEqual(v.closure_kind, "internal-error")


class ImportBoundaryTests(unittest.TestCase):
    """(h) Criterion 1: importing the predicate loads no runner and no status_set."""

    def test_fresh_interpreter_import_loads_no_runner_or_status_set(self) -> None:
        code = (
            "import json, sys\n"
            "import agent_workflows.lifecycle_policy\n"
            "print(json.dumps(sorted(m for m in sys.modules if m.startswith('agent_workflows'))))\n"
        )
        proc = subprocess.run(
            [sys.executable, "-c", code],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=True,
        )
        loaded = json.loads(proc.stdout.strip().splitlines()[-1])
        self.assertIn("agent_workflows.lifecycle_policy", loaded)
        offenders = [
            m
            for m in loaded
            if m == "agent_workflows.status_set"
            or m == "agent_workflows.runner_shared"
            or m == "agent_workflows.runners"
            or m.startswith("agent_workflows.runners.")
            or m.split(".")[-1].startswith("run_")
        ]
        self.assertEqual(offenders, [])


class VocabularyAndInventoryTests(unittest.TestCase):
    """(i) Criteria 4 and 14: type parity and the inventory rows."""

    EXPECTED_SITES = {
        "full_auto.set_plan_approved": {"ipd:reviewed->auto-approved"},
        "runner.driver_finalize": {"ipd:*->executed"},
        "runner.retire_orchestrator": {"ipd:*->executed"},
        "runner.close_backlog_item": {
            "backlog:open->done",
            "backlog:blocked->done",
            "backlog:graduated->done",
        },
        "runner.spec_implementing": {"spec:approved->implementing"},
        "runner.backlog_graduated": {"backlog:open->graduated"},
        "runner.backlog_rollback_open": {"backlog:graduated->open"},
        "runner.review_orchestrator_demote": {"ipd:reviewed->to-review"},
        "runner.promote_reviewed_plan": {"ipd:to-review->reviewed"},
        "runner.rereview_demote": {
            "ipd:reviewed->to-review",
            "ipd:approved->to-review",
            "ipd:auto-approved->to-review",
        },
        "review_split.retire_original": {"ipd:*->superseded"},
        "prompt_run.mark_executed": {"prompt:pending->executed"},
        "oc.finalize_orchestrator_legacy": {"ipd:*->executed"},
        "autoclose.close_backlog_item": {
            "backlog:open->done",
            "backlog:graduated->done",
        },
        "autoclose.spec_implementing": {"spec:approved->implementing"},
        "autoclose.spec_implemented": {"spec:implementing->implemented"},
    }

    def test_resolver_mapping_matches_run_selection_policy(self) -> None:
        from agent_workflows import run_selection_policy as rsp

        expected = {
            k: v for k, v in rsp.SPEC_TYPE_BY_RESOLVER_TYPE.items() if v is not None
        }
        self.assertEqual(dict(A.RESOLVER_TYPE_TO_ARTIFACT_TYPE), expected)
        self.assertEqual(set(A.CANONICAL_ARTIFACT_TYPES), set(expected.values()))

    def test_inventory_has_every_expected_site_with_its_transitions(self) -> None:
        got = {s.site_id: set(s.transitions) for s in lp.AUTOMATED_TRANSITION_INVENTORY}
        self.assertEqual(got, self.EXPECTED_SITES)
        self.assertEqual(
            len(lp.AUTOMATED_TRANSITION_INVENTORY), len(got), "duplicate site_id"
        )

    def test_every_inventory_transition_is_a_legal_parseable_key(self) -> None:
        for site in lp.AUTOMATED_TRANSITION_INVENTORY:
            self.assertIn(site.artifact_type, A.CANONICAL_ARTIFACT_TYPES)
            for key in site.transitions:
                parsed = lp.parse_transition_key(key)
                self.assertIsNotNone(parsed, (site.site_id, key))
                self.assertEqual(parsed[0], site.artifact_type)
                self.assertIs(lp.inventory_site(site.site_id), site)
        self.assertIsNone(lp.inventory_site("no.such_site"))

    def test_no_live_inventory_site_performs_a_contract_closed_transition(self) -> None:
        for site in lp.AUTOMATED_TRANSITION_INVENTORY:
            for key in site.transitions:
                kind, old, new = lp.parse_transition_key(key)
                sources = _legal_sources(kind, new) if old == "*" else [old]
                for src in sources:
                    v = lp.evaluate_transition(kind, src, new, _auto(), None, actor=BOT)
                    self.assertTrue(v.permitted, (site.site_id, src, v.reason))

    def test_inventory_resolves_to_real_symbols(self) -> None:
        import importlib

        for row in (
            *lp.AUTOMATED_TRANSITION_INVENTORY,
            *lp.INVENTORY_EXCLUDED_OPERATIONS,
        ):
            module = importlib.import_module(row.module)
            self.assertTrue(
                callable(getattr(module, row.symbol, None)),
                f"{row.module}.{row.symbol}",
            )

    def test_excluded_operations_carry_reasons_and_do_not_collide(self) -> None:
        names = {o.operation_id for o in lp.INVENTORY_EXCLUDED_OPERATIONS}
        self.assertEqual(len(names), len(lp.INVENTORY_EXCLUDED_OPERATIONS))
        self.assertFalse(names & set(self.EXPECTED_SITES))
        symbols = {o.symbol for o in lp.INVENTORY_EXCLUDED_OPERATIONS}
        for expected in (
            "driver_begin",
            "perform_coordinator_proposal_file",
            "run_finish",
            "_finalize_transaction",
            "gate_leak_scan",
            "gate_ipd_lint",
            "run_install",
        ):
            self.assertIn(expected, symbols)
        for op in lp.INVENTORY_EXCLUDED_OPERATIONS:
            self.assertTrue(op.reason.strip(), op.operation_id)

    def test_policy_conditions_exclude_every_invariant(self) -> None:
        self.assertEqual(
            set(lp.POLICY_CONDITIONS), {"C-1", "C-2", "C-3", "C-5", "C-6", "C-7"}
        )
        self.assertFalse(set(lp.POLICY_CONDITIONS) & set(lp.INVARIANT_CONDITION_KEYS))
        for inv in ("C-4", "C-8", "C-9", "C-10"):
            self.assertIn(inv, lp.INVARIANT_CONDITION_KEYS)
        self.assertEqual(set(lp.DEFAULT_CONDITION_RULES), set(lp.POLICY_CONDITIONS))


class PairKeyHelperTests(unittest.TestCase):
    def test_format_parse_and_match(self) -> None:
        self.assertEqual(
            lp.format_transition_key("plans", "Reviewed", "APPROVED"),
            "ipd:reviewed->approved",
        )
        self.assertEqual(
            lp.parse_transition_key(" ipd : * -> approved "), ("ipd", "*", "approved")
        )
        self.assertEqual(
            lp.parse_transition_key("specs:approved->implementing"),
            ("spec", "approved", "implementing"),
        )
        for bad in (
            "",
            "ipd",
            "ipd:->approved",
            "ipd:draft->bogus",
            "nope:draft->reviewed",
            "ipd:executed->draft",
            "spec:draft->implemented",
            7,
            None,
        ):
            self.assertIsNone(lp.parse_transition_key(bad), bad)
        self.assertTrue(
            lp.matches_transition_key(
                "ipd:*->approved", "plans", "reviewed", "approved"
            )
        )
        self.assertTrue(
            lp.matches_transition_key(
                "ipd:reviewed->approved", "ipd", "reviewed", "approved"
            )
        )
        self.assertFalse(
            lp.matches_transition_key(
                "ipd:reviewed->approved", "ipd", "to-review", "approved"
            )
        )
        self.assertFalse(
            lp.matches_transition_key("spec:*->approved", "ipd", "reviewed", "approved")
        )

    def test_automated_sibling_status_is_auto_approved_via_ipd_schema(self) -> None:
        self.assertTrue(lp.is_automated_sibling_status("ipd", "auto-approved"))
        self.assertFalse(lp.is_automated_sibling_status("ipd", "approved"))
        self.assertFalse(lp.is_automated_sibling_status("spec", "auto-approved"))

    def test_policy_read_from_disk_feeds_the_predicate(self) -> None:
        with TemporaryDirectory() as tmp:
            cfg = Path(tmp) / ".aw" / "config"
            cfg.mkdir(parents=True)
            (cfg / "project.json").write_text(
                json.dumps(
                    {
                        config.LIFECYCLE_AUTOMATION_POLICY_KEY: {
                            "transitions": {"ipd:*->executed": "deny"}
                        }
                    }
                ),
                encoding="utf-8",
            )
            policy = config.read_lifecycle_automation_policy(tmp)
        v = lp.evaluate_transition(
            "ipd", "approved", "executed", _auto(), policy, actor=BOT
        )
        self.assertEqual(v.closure_kind, "policy-closed")


if __name__ == "__main__":
    unittest.main()
