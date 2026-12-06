---
id: 99zin-kak53
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/99zin-kak53.jsonl; use `aw show 99zin-kak53`; agents read .aw/AGENT_QUICKSTART.md -->
MEASURED 2026-09-21 during plan 95ney-jux46's bare-suite runs.

WHAT IS WRONG. `tests/test_turn_bounds.py::TestArmedForEveryUnattendedTurn::test_the_permission_policy_by_contrast_IS_isolation_scoped` asserts that a NON-isolated turn's computed environment carries NO `OPENCODE_CONFIG_CONTENT` denial policy. The assertion inspects an environment that INHERITS the ambient one, so when the suite itself runs inside an opencode-driven turn (where that variable is already exported) the key is present and the test fails, having found the harness's own variable rather than anything the code under test added.

EVIDENCE.

    $ env | grep -c OPENCODE_CONFIG_CONTENT
    1
    $ python3 -m pytest tests/test_turn_bounds.py -o addopts="" -q
    1 failed
    $ env -u OPENCODE_CONFIG_CONTENT python3 -m pytest tests/test_turn_bounds.py -o addopts="" -q
    43 passed

The failure message names the leak directly: `assert 'OPENCODE_CONFIG_CONTENT' not in {...}`.

WHY IT IS A BUG. It is a FALSE RED in exactly the situation the repository's own contract makes load-bearing: an agent executing a plan must run the bare suite and compare failing node ids against a baseline. A failure that appears only when an agent runs the suite, and never when a human does, forces every such agent to investigate and then argue the failure is environmental, which is both a recurring cost and an invitation to wave away a real failure as 'probably the known env one'. It also asserts the negative of a condition the test does not control, which is the classic shape of an order- and environment-dependent test.

WHERE. `tests/test_turn_bounds.py:310`, in the non-isolated control branch of `test_the_permission_policy_by_contrast_IS_isolation_scoped`.

LIKELY FIX. Make the control case deterministic rather than ambient: clear the key from the base environment the helper starts from (or patch `os.environ` for the test), so the assertion measures what the code ADDED rather than what the harness already had. The behavior being pinned (R4.1, the policy is isolation-scoped) is correct and worth keeping; only the measurement is contaminated.

NOT CAUSED BY 95ney-jux46, whose change touches `agent_workflows/run_cli.py` only; this node id was failing identically in that plan's before-baseline.

## Summary

test_turn_bounds reads the ambient OPENCODE_CONFIG_CONTENT, so it fails inside an opencode-driven turn
