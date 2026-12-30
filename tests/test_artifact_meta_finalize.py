"""Tests for op: finalize schema, R-12 validation, replay, and SQLite cache tables.

Implements verification for IPD 42buh-dik66 (spec 34yef-mak44 R-01, R-02, R-07, R-10, R-12).
"""

from __future__ import annotations

import hashlib
import json
import os
import socket
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional

import pytest

from agent_workflows import artifact_meta as meta
from agent_workflows import leak_sanitizer as leak_mod


pytestmark = pytest.mark.core


_VALID_DIGEST_A = hashlib.sha256(
    b"pytest output line 1\npytest output line 2"
).hexdigest()
_VALID_DIGEST_B = hashlib.sha256(b"second evidence block").hexdigest()
_SYNTH_SESSION_LEAK = "ses_" + "9876543210abcdef"
_SYNTH_HOME_LEAK = "/home/" + "realperson/secret/file.py"
_SYNTH_VC_LEAK = "~/" + "VC/private-repo/file.py"


def _make_ctx(repo: Path) -> Any:
    records_root = repo / ".aw" / "records"
    state_root = repo / ".aw" / "state"
    (repo / ".aw" / "config").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "config" / "project.json").write_text(
        '{"metadata_schema": 2}\n', encoding="utf-8"
    )
    (records_root / "meta").mkdir(parents=True, exist_ok=True)
    (records_root / "plans" / "pending").mkdir(parents=True, exist_ok=True)
    (records_root / "plans" / "executed").mkdir(parents=True, exist_ok=True)
    state_root.mkdir(parents=True, exist_ok=True)
    return meta.legacy_context(repo)


def _sample_items(*, digest: str = _VALID_DIGEST_A) -> List[Dict[str, Any]]:
    return [
        {
            "item_id": "E-01",
            "item_kind": "execution",
            "execution_state": "performed",
        },
        {
            "item_id": "V-01",
            "item_kind": "validation",
            "validates": ["E-01"],
            "result": "pass",
            "verification": {
                "evidence_present": True,
                "evidence_digest": digest,
                "verifier_verdict": "agrees",
                "decided_by": "verifier",
                "decision": "verified",
            },
        },
    ]


def _make_finalize_event(
    *,
    seq: int = 3,
    append: int = 2,
    changed_paths: Optional[List[Dict[str, Any]]] = None,
    scope_result: str = "within",
    out_of_scope_paths: Optional[List[Dict[str, Any]]] = None,
    widened_paths: Optional[List[Dict[str, Any]]] = None,
    items: Optional[List[Dict[str, Any]]] = None,
    turns: Optional[List[int]] = None,
    extra: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    ev: Dict[str, Any] = {
        "v": 1,
        "seq": seq,
        "append": append,
        "at": "2026-12-29T12:00:00Z",
        "actor": {"tool": "aw ipd finalize", "model": "test-model"},
        "op": "finalize",
        "changed_paths": (
            changed_paths
            if changed_paths is not None
            else [
                {"path": "agent_workflows/artifact_meta.py", "change": "modified"},
                {
                    "path": "tests/test_new_name.py",
                    "change": "renamed",
                    "from_path": "tests/test_old_name.py",
                },
            ]
        ),
        "scope_result": scope_result,
        "out_of_scope_paths": (
            out_of_scope_paths if out_of_scope_paths is not None else []
        ),
        "widened_paths": widened_paths if widened_paths is not None else [],
        "items": items if items is not None else _sample_items(),
        "turns": turns if turns is not None else [],
    }
    if extra:
        ev.update(extra)
    return ev


def _make_create_event(
    id6: str = "11bab-bob11",
    *,
    artifact_type: str = "ipd",
    status: str = "approved",
    path: str = "plans/pending/20261229-set1-01-11bab-bob11-plan.ipd.md",
    fields_extra: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    fields: Dict[str, Any] = {
        "id": id6,
        "type": artifact_type,
        "status": status,
        "title": "Sample Plan",
    }
    if artifact_type == "ipd":
        fields.update({"plan_role": "child", "set": "set1", "order": 1})
    if fields_extra:
        fields.update(fields_extra)
    return {
        "v": 1,
        "seq": 1,
        "append": 1,
        "at": "2026-12-29T11:00:00Z",
        "actor": {"tool": "aw ipd scaffold"},
        "op": "create",
        "path": path,
        "fields": fields,
    }


def _make_exec_transition(
    *,
    seq: int = 2,
    append: int = 2,
    from_status: str = "approved",
    to_status: str = "executed",
    path: str = "plans/executed/20261229-set1-01-11bab-bob11-plan.ipd.md",
    overrides: Optional[List[str]] = None,
) -> Dict[str, Any]:
    ev: Dict[str, Any] = {
        "v": 1,
        "seq": seq,
        "append": append,
        "at": "2026-12-29T12:00:00Z",
        "actor": {"tool": "aw ipd finalize", "model": "test-model"},
        "op": "transition",
        "from": from_status,
        "to": to_status,
        "path": path,
    }
    if overrides:
        ev["overrides"] = overrides
    return ev


# --------------------------------------------------------------------------------------
# E-01 / V-01: Registration, constants, orchestrator predicate, and item/digest helpers
# --------------------------------------------------------------------------------------


def test_finalize_op_registration_and_constants():
    assert "finalize" in meta.COVERED_OPS
    assert "turn" in meta.COVERED_OPS
    assert "turn" in meta.OP_PAYLOAD_SCHEMAS
    assert meta.RESERVED_OPS == ()
    assert meta.OP_PAYLOAD_SCHEMAS["finalize"] == {
        "changed_paths": (list, True),
        "scope_result": (str, True),
        "out_of_scope_paths": (list, True),
        "widened_paths": (list, True),
        "items": (list, True),
        "turns": (list, True),
    }
    assert meta.FINALIZE_CHANGE_KINDS == frozenset(
        ("added", "modified", "deleted", "renamed")
    )
    assert meta.FINALIZE_VERIFIER_VERDICTS == frozenset(
        ("agrees", "disagrees", "not-checked", "unrecognized")
    )
    assert meta.FINALIZE_DECIDED_BY == frozenset(("driver", "verifier", "human"))
    assert meta.FINALIZE_DECISIONS == frozenset(
        ("verified", "refused", "accepted-with-override")
    )


@pytest.mark.parametrize(
    ("fields", "expected"),
    [
        ({"plan_role": "orchestrator", "order": 1}, True),
        ({"plan_role": "orchestrator"}, True),
        ({"plan_role": "child", "order": 0}, False),
        ({"order": 0}, True),
        ({"plan_role": "", "order": "0"}, True),
        ({"plan_role": None, "order": "00"}, True),
        ({"order": False}, False),
        ({"order": 1}, False),
        ({"order": "01"}, False),
        ({}, False),
    ],
)
def test_is_orchestrator_fields(fields: Dict[str, Any], expected: bool):
    assert meta.is_orchestrator_fields(fields) is expected


def test_observed_evidence_normalization_and_digest():
    lf_text = "```text\n12 passed in 0.4s\n0 failed\n```"
    crlf_trailing = "```text   \r\n12 passed in 0.4s\t \r\n0 failed  \r\n```\t"
    cr_only = "```text\r12 passed in 0.4s\r0 failed\r```"

    assert meta.normalize_observed_evidence(crlf_trailing) == lf_text
    assert meta.normalize_observed_evidence(cr_only) == lf_text

    d_lf = meta.observed_evidence_digest(lf_text)
    assert d_lf is not None and len(d_lf) == 64
    assert meta.observed_evidence_digest(crlf_trailing) == d_lf
    assert meta.observed_evidence_digest(cr_only) == d_lf

    # Sensitive to line breaks and code fences
    joined_single_line = "```text 12 passed in 0.4s 0 failed ```"
    unfenced = "12 passed in 0.4s\n0 failed"
    different_fence = "```bash\n12 passed in 0.4s\n0 failed\n```"
    assert meta.observed_evidence_digest(joined_single_line) != d_lf
    assert meta.observed_evidence_digest(unfenced) != d_lf
    assert meta.observed_evidence_digest(different_fence) != d_lf

    # Blank or whitespace-only yields None
    assert meta.observed_evidence_digest("") is None
    assert meta.observed_evidence_digest("   \t\r\n  ") is None


def test_extract_plan_items_from_text_multiline_fences_and_multi_target_validates():
    plan_lf = """---
id: 11bab-bob11
status: approved
---
# IPD: Sample Plan

## Goal

Test extraction.

## Detailed Implementation Checklist (TODO)

- [x] E-01 First task
  - Depends on: none
  - Expected outcome: First done.
  - Execution state: performed

- [x] E-02 Second task
  - Depends on: E-01
  - Expected outcome: Second done.
  - Execution state: performed

```markdown
- [ ] E-99 Fake fenced task that must be ignored
  - Execution state: pending
```

## Validation and cross-check (verify before reporting done)

- [x] V-01 validates E-01, E-02 (covers both; ignores E-99)
  - Required evidence: Pasted pytest output.
  - Observed evidence:
    ```text
    line one
    line two
    ```
  - Result: pass

- [ ] V-02 validates E-01 and E-02
  - Required evidence: Second check.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-02
  - Required evidence: Fence-only empty evidence must stay absent.
  - Observed evidence:
    ```text
    ```
  - Result: pending

## Approval and execution gate

- Size assessment: standard
"""
    items_lf = meta.extract_plan_items_from_text(plan_lf)
    assert [it["item_id"] for it in items_lf] == [
        "E-01",
        "E-02",
        "V-01",
        "V-02",
        "V-03",
    ]
    assert [it["ordinal"] for it in items_lf] == [1, 2, 3, 4, 5]

    assert items_lf[0] == {
        "item_id": "E-01",
        "item_kind": "execution",
        "ordinal": 1,
        "validates": None,
        "execution_state": "performed",
        "result": None,
        "evidence_present": None,
        "evidence_digest": None,
    }
    assert items_lf[2]["item_kind"] == "validation"
    assert items_lf[2]["validates"] == ["E-01", "E-02"]
    assert items_lf[2]["result"] == "pass"
    assert items_lf[2]["evidence_present"] is True
    expected_v01_raw = "    ```text\n    line one\n    line two\n    ```"
    assert items_lf[2]["evidence_digest"] == meta.observed_evidence_digest(
        expected_v01_raw
    )

    assert items_lf[3]["validates"] == ["E-01", "E-02"]
    assert items_lf[3]["evidence_present"] is False
    assert items_lf[3]["evidence_digest"] is None

    # Fence-only empty evidence matches ipd_lint's evidence_present == False
    assert items_lf[4]["evidence_present"] is False
    assert items_lf[4]["evidence_digest"] is None

    # CRLF + trailing whitespace produces the exact same digest as LF
    plan_crlf_trailing = (
        "\r\n".join(line + "   \t" for line in plan_lf.splitlines()) + "\r\n"
    )
    items_crlf = meta.extract_plan_items_from_text(plan_crlf_trailing)
    assert items_crlf[2]["evidence_digest"] == items_lf[2]["evidence_digest"]

    # Changing a line break or fence inside Observed evidence changes the digest
    plan_joined = plan_lf.replace("    line one\n    line two", "    line one line two")
    plan_changed_fence = plan_lf.replace("```text", "```bash")
    assert (
        meta.extract_plan_items_from_text(plan_joined)[2]["evidence_digest"]
        != items_lf[2]["evidence_digest"]
    )
    assert (
        meta.extract_plan_items_from_text(plan_changed_fence)[2]["evidence_digest"]
        != items_lf[2]["evidence_digest"]
    )


# --------------------------------------------------------------------------------------
# E-02 / V-02: Schema, placement, lifecycle, and R-12 security/privacy validation
# --------------------------------------------------------------------------------------


def test_finalize_valid_payload_passes_writer_and_replay(tmp_path: Path):
    repo = tmp_path / "repo"
    _make_ctx(repo)
    records_root = repo / ".aw" / "records"

    trans_ev = _make_exec_transition()
    fin_ev = _make_finalize_event(
        scope_result="widened",
        out_of_scope_paths=[
            {"path": "agent_workflows/artifact_meta.py", "reason": "extra fix"}
        ],
        widened_paths=[
            {"path": "tests/test_new_name.py", "reason": "renamed test file"}
        ],
        turns=[2, 5],
    )
    meta.validate_new_events("ipd", [trans_ev, fin_ev], records_root=records_root)

    create_ev = _make_create_event()
    state, f_changes, _, proj = meta.replay(
        "11bab-bob11", "ipd", [create_ev, trans_ev, fin_ev], records_root=records_root
    )
    assert state.status == "executed"
    assert state.fields["scope_result"] == "widened"
    assert len(proj["changed_paths"]) == 2
    assert len(proj["plan_items"]) == 2
    assert len(proj["scope_exceptions"]) == 2
    assert any(fc["field"] == "scope_result" and fc["seq"] == 3 for fc in f_changes)


@pytest.mark.parametrize(
    "missing_key",
    [
        "changed_paths",
        "scope_result",
        "out_of_scope_paths",
        "widened_paths",
        "items",
        "turns",
    ],
)
def test_finalize_missing_required_keys_refused(tmp_path: Path, missing_key: str):
    repo = tmp_path / "repo"
    _make_ctx(repo)
    records_root = repo / ".aw" / "records"

    fin_ev = _make_finalize_event()
    del fin_ev[missing_key]
    trans_ev = _make_exec_transition()

    with pytest.raises(ValueError, match="missing required key"):
        meta.validate_new_events("ipd", [trans_ev, fin_ev], records_root=records_root)
    with pytest.raises(ValueError, match="missing required key"):
        meta.replay("11bab-bob11", "ipd", [_make_create_event(), trans_ev, fin_ev])


@pytest.mark.parametrize(
    ("mutator", "match"),
    [
        (
            lambda ev: ev.__setitem__(
                "changed_paths",
                [
                    {"path": "b.py", "change": "modified"},
                    {"path": "a.py", "change": "added"},
                ],
            ),
            "strictly sorted",
        ),
        (
            lambda ev: ev.__setitem__(
                "changed_paths",
                [
                    {"path": "a.py", "change": "modified"},
                    {"path": "a.py", "change": "modified"},
                ],
            ),
            "duplicate path",
        ),
        (
            lambda ev: ev.__setitem__(
                "changed_paths", [{"path": "a.py", "change": "copied"}]
            ),
            "invalid change",
        ),
        (
            lambda ev: ev.__setitem__(
                "changed_paths", [{"path": "a.py", "change": "renamed"}]
            ),
            "requires 'from_path'",
        ),
        (
            lambda ev: ev.__setitem__(
                "changed_paths",
                [{"path": "a.py", "change": "modified", "from_path": "old.py"}],
            ),
            "must not include 'from_path'",
        ),
        (
            lambda ev: ev.__setitem__(
                "changed_paths",
                [{"path": "a.py", "change": "renamed", "from_path": "a.py"}],
            ),
            "must differ",
        ),
        (
            lambda ev: ev.__setitem__("scope_result", "unknown"),
            "invalid scope_result",
        ),
        (
            lambda ev: ev.__setitem__("out_of_scope_paths", [{"path": "a.py"}]),
            "exact keys",
        ),
        (
            lambda ev: ev.__setitem__(
                "items",
                [
                    {
                        "item_id": "E-01",
                        "item_kind": "execution",
                        "execution_state": "performed",
                    },
                    {
                        "item_id": "E-01",
                        "item_kind": "execution",
                        "execution_state": "performed",
                    },
                ],
            ),
            "duplicate item_id",
        ),
        (
            lambda ev: ev.__setitem__(
                "items",
                [
                    {
                        "item_id": "E-01",
                        "item_kind": "execution",
                        "execution_state": "performed",
                        "ordinal": 1,
                    }
                ],
            ),
            "invalid keys",
        ),
        (
            lambda ev: ev.__setitem__(
                "items",
                [
                    {
                        "item_id": "V-01",
                        "item_kind": "validation",
                        "validates": ["E-01"],
                        "result": "pass",
                        "observed_evidence": "prose not allowed",
                        "verification": {
                            "evidence_present": True,
                            "evidence_digest": _VALID_DIGEST_A,
                            "verifier_verdict": "agrees",
                            "decided_by": "verifier",
                            "decision": "verified",
                        },
                    }
                ],
            ),
            "invalid keys",
        ),
        (
            lambda ev: ev.__setitem__(
                "items",
                [
                    {
                        "item_id": "V-01",
                        "item_kind": "validation",
                        "validates": ["E-01"],
                        "result": "pass",
                        "verification": {
                            "evidence_present": True,
                            "evidence_digest": _VALID_DIGEST_A,
                            "evidence_text": "prose not allowed",
                            "verifier_verdict": "agrees",
                            "decided_by": "verifier",
                            "decision": "verified",
                        },
                    }
                ],
            ),
            "invalid keys",
        ),
        (
            lambda ev: ev.__setitem__(
                "items",
                [
                    {
                        "item_id": "V-01",
                        "item_kind": "validation",
                        "validates": ["E-01"],
                        "result": "pass",
                        "verification": {
                            "evidence_present": False,
                            "evidence_digest": _VALID_DIGEST_A,
                            "verifier_verdict": "not-checked",
                            "decided_by": "human",
                            "decision": "verified",
                        },
                    }
                ],
            ),
            "must be null",
        ),
        (
            lambda ev: ev.__setitem__(
                "items",
                [
                    {
                        "item_id": "V-01",
                        "item_kind": "validation",
                        "validates": ["E-01"],
                        "result": "pass",
                        "verification": {
                            "evidence_present": True,
                            "evidence_digest": "NOT-A-SHA256",
                            "verifier_verdict": "agrees",
                            "decided_by": "verifier",
                            "decision": "verified",
                        },
                    }
                ],
            ),
            "64-char lowercase hex",
        ),
        (
            lambda ev: ev.__setitem__(
                "items",
                [
                    {
                        "item_id": "V-01",
                        "item_kind": "validation",
                        "validates": ["E-01"],
                        "result": "pass",
                        "verification": {
                            "evidence_present": 1,
                            "evidence_digest": _VALID_DIGEST_A,
                            "verifier_verdict": "agrees",
                            "decided_by": "verifier",
                            "decision": "verified",
                        },
                    }
                ],
            ),
            "must be bool",
        ),
        (lambda ev: ev.__setitem__("turns", [True]), "integer >= 1"),
        (lambda ev: ev.__setitem__("turns", [0]), "integer >= 1"),
        (lambda ev: ev.__setitem__("turns", [2, 2]), "duplicate seq"),
        (lambda ev: ev.__setitem__("turns", [4, 2]), "strictly sorted"),
    ],
)
def test_finalize_payload_schema_refusals(tmp_path: Path, mutator: Any, match: str):
    repo = tmp_path / "repo"
    _make_ctx(repo)
    records_root = repo / ".aw" / "records"

    fin_ev = _make_finalize_event()
    mutator(fin_ev)
    trans_ev = _make_exec_transition()

    with pytest.raises(ValueError, match=match):
        meta.validate_new_events("ipd", [trans_ev, fin_ev], records_root=records_root)
    with pytest.raises(ValueError, match=match):
        meta.replay("11bab-bob11", "ipd", [_make_create_event(), trans_ev, fin_ev])


def test_finalize_placement_and_terminal_reopen_refusals(tmp_path: Path):
    repo = tmp_path / "repo"
    _make_ctx(repo)
    records_root = repo / ".aw" / "records"

    # 1. Non-IPD artifact refused in writer and replay
    spec_create = _make_create_event(
        artifact_type="spec",
        status="approved",
        path="specs/approved/20261229-set1-01-11bab-bob11-s.spec.md",
    )
    trans_ev = _make_exec_transition()
    fin_ev = _make_finalize_event()
    with pytest.raises(ValueError, match="artifact_type 'ipd'"):
        meta.validate_new_events("spec", [trans_ev, fin_ev], records_root=records_root)
    with pytest.raises(ValueError, match="artifact_type 'ipd'"):
        meta.replay("11bab-bob11", "spec", [spec_create, trans_ev, fin_ev])

    # 2. Standalone op: finalize (without transition -> executed in same append) refused
    standalone_fin = _make_finalize_event(seq=2, append=2)
    with pytest.raises(ValueError, match="paired with a 'transition' to 'executed'"):
        meta.validate_new_events("ipd", [standalone_fin], records_root=records_root)
    with pytest.raises(ValueError, match="paired with a 'transition' to 'executed'"):
        meta.replay("11bab-bob11", "ipd", [_make_create_event(), standalone_fin])

    # 3. Duplicate op: finalize in same append refused
    fin1 = _make_finalize_event(seq=3, append=2)
    fin2 = _make_finalize_event(seq=4, append=2)
    with pytest.raises(ValueError, match="at most one 'finalize'"):
        meta.validate_new_events(
            "ipd", [trans_ev, fin1, fin2], records_root=records_root
        )
    with pytest.raises(ValueError, match="at most one 'finalize'"):
        meta.replay("11bab-bob11", "ipd", [_make_create_event(), trans_ev, fin1, fin2])

    # 4. Already-terminal executed -> executed self-transition refused without prior reopen
    self_trans = _make_exec_transition(
        seq=4,
        append=4,
        from_status="executed",
        to_status="executed",
        overrides=["allow-terminal-reopen"],
    )
    fin_after_exec = _make_finalize_event(seq=5, append=4)
    with pytest.raises(ValueError, match="non-terminal"):
        meta.validate_new_events(
            "ipd", [self_trans, fin_after_exec], records_root=records_root
        )
    with pytest.raises(ValueError, match="already-terminal"):
        meta.replay(
            "11bab-bob11",
            "ipd",
            [_make_create_event(), trans_ev, fin1, self_trans, fin_after_exec],
        )

    # 5. Superseded -> executed without reopen refused
    sup_create = _make_create_event(status="superseded")
    sup_trans = _make_exec_transition(
        from_status="superseded",
        to_status="executed",
        overrides=["allow-terminal-reopen"],
    )
    with pytest.raises(ValueError, match="non-terminal"):
        meta.validate_new_events("ipd", [sup_trans, fin1], records_root=records_root)
    with pytest.raises(ValueError, match="already-terminal"):
        meta.replay("11bab-bob11", "ipd", [sup_create, sup_trans, fin1])


@pytest.mark.parametrize(
    ("bad_path", "match"),
    [
        ("/etc/passwd", "repository-relative"),
        ("\\windows\\system32\\cmd.exe", "repository-relative"),
        ("C:/proj/file.py", "repository-relative"),
        ("C:relative_drive.py", "repository-relative"),
        ("../outside.py", "'..'"),
        ("a/../b.py", "'..'"),
        ("a\\..\\b.py", "'..'"),
        ("bad\x00path.py", "control characters"),
        ("bad\npath.py", "embedded newlines"),
        ("bad\x1bpath.py", "control characters"),
        ("bad\u202epath.py", "control characters"),
        (_SYNTH_SESSION_LEAK + ".py", "leak sanitizer refusal"),
    ],
)
def test_finalize_r12_path_and_leak_refusals_writer_and_replay(
    tmp_path: Path, bad_path: str, match: str
):
    repo = tmp_path / "repo"
    _make_ctx(repo)
    records_root = repo / ".aw" / "records"
    trans_ev = _make_exec_transition()

    # In changed_paths.path
    fin_cp = _make_finalize_event(
        changed_paths=[{"path": bad_path, "change": "modified"}]
    )
    with pytest.raises(ValueError, match=match):
        meta.validate_new_events("ipd", [trans_ev, fin_cp], records_root=records_root)
    with pytest.raises(ValueError, match=match):
        meta.replay("11bab-bob11", "ipd", [_make_create_event(), trans_ev, fin_cp])
    with pytest.raises(ValueError, match=match):
        meta.replay(
            "11bab-bob11",
            "ipd",
            [_make_create_event(), trans_ev, fin_cp],
            records_root=records_root,
        )

    # In changed_paths.from_path
    fin_fp = _make_finalize_event(
        changed_paths=[
            {"path": "safe_dest.py", "change": "renamed", "from_path": bad_path}
        ]
    )
    with pytest.raises(ValueError, match=match):
        meta.validate_new_events("ipd", [trans_ev, fin_fp], records_root=records_root)
    with pytest.raises(ValueError, match=match):
        meta.replay("11bab-bob11", "ipd", [_make_create_event(), trans_ev, fin_fp])

    # In out_of_scope_paths.path
    fin_oos = _make_finalize_event(
        out_of_scope_paths=[{"path": bad_path, "reason": "justified"}]
    )
    with pytest.raises(ValueError, match=match):
        meta.validate_new_events("ipd", [trans_ev, fin_oos], records_root=records_root)
    with pytest.raises(ValueError, match=match):
        meta.replay("11bab-bob11", "ipd", [_make_create_event(), trans_ev, fin_oos])


@pytest.mark.parametrize(
    ("bad_reason", "match"),
    [
        ("contains\x00nul", "control characters"),
        ("contains\rcarriage", "control characters"),
        ("contains\u202ebidi", "control characters"),
        (f"edited {_SYNTH_HOME_LEAK} locally", "absolute multi-segment path"),
        ("edited C:\\proj\\work.py locally", "absolute Windows drive path"),
        (f"session {_SYNTH_SESSION_LEAK} note", "leak sanitizer refusal"),
        (f"from {_SYNTH_VC_LEAK} checkout", "leak sanitizer refusal"),
    ],
)
def test_finalize_r12_reason_string_refusals_writer_and_replay(
    tmp_path: Path, bad_reason: str, match: str
):
    repo = tmp_path / "repo"
    _make_ctx(repo)
    records_root = repo / ".aw" / "records"
    trans_ev = _make_exec_transition()

    fin_ev = _make_finalize_event(
        widened_paths=[
            {"path": "agent_workflows/artifact_meta.py", "reason": bad_reason}
        ]
    )
    with pytest.raises(ValueError, match=match):
        meta.validate_new_events("ipd", [trans_ev, fin_ev], records_root=records_root)
    with pytest.raises(ValueError, match=match):
        meta.replay("11bab-bob11", "ipd", [_make_create_event(), trans_ev, fin_ev])
    with pytest.raises(ValueError, match=match):
        meta.replay(
            "11bab-bob11",
            "ipd",
            [_make_create_event(), trans_ev, fin_ev],
            records_root=records_root,
        )


def test_finalize_r12_symlink_containment_and_replay_portability(tmp_path: Path):
    repo = tmp_path / "repo"
    _make_ctx(repo)
    records_root = repo / ".aw" / "records"

    outside = tmp_path / "outside_secret.txt"
    outside.write_text("secret\n", encoding="utf-8")
    escape_link = repo / "escape_link.txt"
    os.symlink(outside, escape_link)

    trans_ev = _make_exec_transition()
    fin_escape = _make_finalize_event(
        changed_paths=[{"path": "escape_link.txt", "change": "modified"}]
    )
    with pytest.raises(ValueError, match="inside repository root"):
        meta.validate_new_events(
            "ipd", [trans_ev, fin_escape], records_root=records_root
        )
    with pytest.raises(ValueError, match="inside repository root"):
        meta.replay(
            "11bab-bob11",
            "ipd",
            [_make_create_event(), trans_ev, fin_escape],
            records_root=records_root,
        )

    # Writer enforces warn-level tokens, while replay uses portable fail-only ruleset
    # so machine-local hostnames in a committed log never break replay across clones.
    warn_token = "localdevhost99"
    custom_writer_rs = leak_mod.Ruleset(
        fail=dict(leak_mod._FAIL_PATTERNS),
        warn={"derived:localdevhost99": __import__("re").compile(warn_token)},
        allow_line_substrings=leak_mod._ALLOWED_LINE_SUBSTRINGS,
    )
    fin_warn = _make_finalize_event(
        widened_paths=[
            {"path": "agent_workflows/artifact_meta.py", "reason": f"note {warn_token}"}
        ]
    )
    with pytest.raises(ValueError, match="leak sanitizer refusal"):
        meta.validate_new_events(
            "ipd",
            [trans_ev, fin_warn],
            records_root=records_root,
            ruleset=custom_writer_rs,
        )
    # Replay accepts warn-only tokens (portable fail-only ruleset)
    state, _, _, _ = meta.replay(
        "11bab-bob11",
        "ipd",
        [_make_create_event(), trans_ev, fin_warn],
        records_root=records_root,
    )
    assert state.status == "executed"

    # Even if a committed reason happens to contain the local machine hostname, replay succeeds
    local_host = socket.gethostname()
    if (
        local_host
        and "\n" not in local_host
        and not any(pat.search(local_host) for pat in leak_mod._FAIL_PATTERNS.values())
    ):
        fin_host = _make_finalize_event(
            widened_paths=[
                {
                    "path": "agent_workflows/artifact_meta.py",
                    "reason": f"ran on {local_host}",
                }
            ]
        )
        state_h, _, _, _ = meta.replay(
            "11bab-bob11",
            "ipd",
            [_make_create_event(), trans_ev, fin_host],
            records_root=records_root,
        )
        assert state_h.status == "executed"


# --------------------------------------------------------------------------------------
# E-03 / V-03: SQLite cache tables, LOADER_VERSION, projections, rebuild, query helpers
# --------------------------------------------------------------------------------------


def test_schema_log_v11_tables_index_and_log_v10_rebuild(tmp_path: Path):
    assert meta.LOADER_VERSION == "log_v12"
    assert len(meta.CACHE_TABLES_4_5A) == 44
    assert list(meta.CACHE_TABLES_4_5A) == sorted(meta.CACHE_TABLES_4_5A)
    assert "changed_paths" in meta.CACHE_TABLES_4_5A
    assert "plan_items" in meta.CACHE_TABLES_4_5A
    assert "turns" in meta.CACHE_TABLES_4_5A
    assert "turn_items" in meta.CACHE_TABLES_4_5A

    repo = tmp_path / "repo"
    _make_ctx(repo)
    records_root = repo / ".aw" / "records"
    state_root = repo / ".aw" / "state"

    # Compute synthetic log_v10 schema hash and build an old index.db without the 2 new tables
    items = []
    for t in sorted(meta.REGISTRY.keys()):
        field_items = []
        for f in sorted(meta.REGISTRY[t].keys()):
            fdef = meta.REGISTRY[t][f]
            vals = sorted(list(fdef.allowed_values)) if fdef.allowed_values else []
            field_items.append((f, fdef.value_type, fdef.ownership, vals))
        items.append((t, field_items))
    log_v10_hash = hashlib.sha256(
        json.dumps(
            {"version": meta.LAYOUT_VERSION, "loader": "log_v10", "registry": items},
            sort_keys=True,
        ).encode("utf-8")
    ).hexdigest()

    db_path = state_root / "index.db"
    conn1 = sqlite3.connect(str(db_path))
    try:
        conn1.executescript(
            """
            CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT);
            CREATE TABLE artifacts (id6 TEXT PRIMARY KEY);
            """
        )
        conn1.execute(
            "INSERT INTO meta (key, value) VALUES ('schema_hash', ?)",
            (log_v10_hash,),
        )
        conn1.commit()
    finally:
        conn1.close()

    conn2 = meta.open_cache(records_root, state_root)
    try:
        tables = sorted(
            r[0]
            for r in conn2.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
        )
        assert tables == sorted(meta.CACHE_TABLES_4_5A)
        assert len(tables) == 44

        cp_info = conn2.execute("PRAGMA table_info(changed_paths)").fetchall()
        assert [r[1] for r in cp_info] == [
            "id6",
            "finalize_seq",
            "path",
            "change",
            "from_path",
            "in_scope",
            "scope_reason",
        ]
        cp_pk = [r[1] for r in sorted(cp_info, key=lambda r: r[5]) if r[5] > 0]
        assert cp_pk == ["id6", "finalize_seq", "path"]

        pi_info = conn2.execute("PRAGMA table_info(plan_items)").fetchall()
        assert [r[1] for r in pi_info] == [
            "id6",
            "item_id",
            "item_kind",
            "ordinal",
            "validates",
            "execution_state",
            "result",
            "evidence_present",
            "evidence_digest",
            "verifier_verdict",
            "decided_by",
            "decision",
            "source",
            "finalize_seq",
        ]
        pi_pk = [r[1] for r in sorted(pi_info, key=lambda r: r[5]) if r[5] > 0]
        assert pi_pk == ["id6", "item_id"]

        indexes = {
            r[0]
            for r in conn2.execute(
                "SELECT name FROM sqlite_master WHERE type='index'"
            ).fetchall()
        }
        assert "idx_changed_paths_path" in indexes
        idx_cols = [
            r[2]
            for r in conn2.execute(
                "PRAGMA index_info('idx_changed_paths_path')"
            ).fetchall()
        ]
        assert idx_cols == ["path"]
    finally:
        conn2.close()


def test_cache_projection_body_vs_finalize_git_mv_and_reopen_refinalize(tmp_path: Path):
    repo = tmp_path / "repo"
    ctx = _make_ctx(repo)
    records_root = repo / ".aw" / "records"
    state_root = repo / ".aw" / "state"

    plan_id = "22cac-coc22"
    pending_rel = f"plans/pending/20261229-set1-01-{plan_id}-sample.ipd.md"
    executed_rel = f"plans/executed/20261229-set1-01-{plan_id}-sample.ipd.md"
    plan_body = """# IPD: Sample

## Goal

Demo goal.

## Detailed Implementation Checklist (TODO)

- [ ] E-01 Build feature
  - Depends on: none
  - Expected outcome: Built.
  - Execution state: pending

## Validation and cross-check (verify before reporting done)

- [ ] V-01 validates E-01
  - Required evidence: Pytest output.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
"""
    meta.create(
        plan_id,
        "ipd",
        {
            "title": "Sample",
            "status": "approved",
            "plan_role": "child",
            "set": "set1",
            "order": 1,
        },
        plan_body,
        destination=pending_rel,
        project_context=ctx,
    )

    # Before finalize: plan_items comes from body (source='body', finalize_seq=None)
    body_rows = meta.query_plan_items(id6=plan_id, project_context=ctx)
    assert len(body_rows) == 2
    assert [r["item_id"] for r in body_rows] == ["E-01", "V-01"]
    assert all(r["source"] == "body" and r["finalize_seq"] is None for r in body_rows)
    assert body_rows[0]["validates"] is None
    assert body_rows[0]["evidence_present"] is None
    assert body_rows[1]["validates"] == ["E-01"]
    assert body_rows[1]["evidence_present"] is False
    assert meta.query_changed_paths(id6=plan_id, project_context=ctx) == []

    # Simulate git mv of a pending plan (e.g. rename): destination loads then old path removed
    renamed_rel = f"plans/pending/20261229-set1-01-{plan_id}-renamed.ipd.md"
    meta.append(
        plan_id,
        [{"op": "rename", "verb": "rename", "path": renamed_rel}],
        project_context=ctx,
    )
    after_mv_rows = meta.query_plan_items(id6=plan_id, project_context=ctx)
    assert len(after_mv_rows) == 2
    assert all(r["source"] == "body" for r in after_mv_rows)

    # First finalize (seq 3 transition, seq 4 finalize)
    first_items = [
        {"item_id": "E-01", "item_kind": "execution", "execution_state": "performed"},
        {
            "item_id": "V-01",
            "item_kind": "validation",
            "validates": ["E-01"],
            "result": "pass",
            "verification": {
                "evidence_present": True,
                "evidence_digest": _VALID_DIGEST_A,
                "verifier_verdict": "agrees",
                "decided_by": "verifier",
                "decision": "verified",
            },
        },
    ]
    meta.append(
        plan_id,
        [
            {
                "op": "transition",
                "from": "approved",
                "to": "executed",
                "path": executed_rel,
            },
            {
                "op": "finalize",
                "changed_paths": [
                    {"path": "agent_workflows/a.py", "change": "modified"},
                    {
                        "path": "agent_workflows/b.py",
                        "change": "renamed",
                        "from_path": "agent_workflows/b_old.py",
                    },
                ],
                "scope_result": "exceeded",
                "out_of_scope_paths": [
                    {"path": "agent_workflows/a.py", "reason": "urgent fix"}
                ],
                "widened_paths": [
                    {"path": "agent_workflows/b.py", "reason": "renamed helper"}
                ],
                "items": first_items,
                "turns": [],
            },
        ],
        project_context=ctx,
    )

    # Verify changed_paths, plan_items, ipd.scope_result, scope_exceptions
    cp_rows = meta.query_changed_paths(id6=plan_id, project_context=ctx)
    assert cp_rows == [
        {
            "id6": plan_id,
            "finalize_seq": 4,
            "path": "agent_workflows/a.py",
            "change": "modified",
            "from_path": None,
            "in_scope": False,
            "scope_reason": "urgent fix",
        },
        {
            "id6": plan_id,
            "finalize_seq": 4,
            "path": "agent_workflows/b.py",
            "change": "renamed",
            "from_path": "agent_workflows/b_old.py",
            "in_scope": True,
            "scope_reason": "renamed helper",
        },
    ]
    assert meta.query_changed_paths("agent_workflows/a.py", project_context=ctx) == [
        cp_rows[0]
    ]

    pi_rows = meta.query_plan_items(id6=plan_id, project_context=ctx)
    assert len(pi_rows) == 2
    assert all(r["source"] == "finalize" and r["finalize_seq"] == 4 for r in pi_rows)
    assert pi_rows[1]["evidence_present"] is True
    assert pi_rows[1]["evidence_digest"] == _VALID_DIGEST_A
    assert pi_rows[1]["verifier_verdict"] == "agrees"
    assert pi_rows[1]["decided_by"] == "verifier"
    assert pi_rows[1]["decision"] == "verified"

    # Tampering with finalized .md body must NOT overwrite source='finalize' rows
    exec_md = records_root / executed_rel
    exec_md.write_text(
        exec_md.read_text(encoding="utf-8") + "\n<!-- touched -->\n", encoding="utf-8"
    )
    pi_after_edit = meta.query_plan_items(id6=plan_id, project_context=ctx)
    assert all(
        r["source"] == "finalize" and r["finalize_seq"] == 4 for r in pi_after_edit
    )

    # Reopen and re-finalize: changed_paths keeps BOTH finalize_seq sets;
    # plan_items, ipd.scope_result, and scope_exceptions reflect the latest finalize.
    meta.append(
        plan_id,
        [
            {
                "op": "transition",
                "from": "executed",
                "to": "approved",
                "path": pending_rel,
            }
        ],
        overrides=["allow-terminal-reopen"],
        project_context=ctx,
    )
    second_items = [
        {"item_id": "E-01", "item_kind": "execution", "execution_state": "performed"},
        {
            "item_id": "V-01",
            "item_kind": "validation",
            "validates": ["E-01"],
            "result": "failed",
            "verification": {
                "evidence_present": True,
                "evidence_digest": _VALID_DIGEST_B,
                "verifier_verdict": "disagrees",
                "decided_by": "driver",
                "decision": "refused",
            },
        },
    ]
    meta.append(
        plan_id,
        [
            {
                "op": "transition",
                "from": "approved",
                "to": "executed",
                "path": executed_rel,
            },
            {
                "op": "finalize",
                "changed_paths": [
                    {"path": "agent_workflows/c.py", "change": "added"},
                ],
                "scope_result": "within",
                "out_of_scope_paths": [],
                "widened_paths": [],
                "items": second_items,
                "turns": [1],
            },
        ],
        project_context=ctx,
    )

    cp_all = meta.query_changed_paths(id6=plan_id, project_context=ctx)
    assert [(r["finalize_seq"], r["path"], r["change"]) for r in cp_all] == [
        (4, "agent_workflows/a.py", "modified"),
        (4, "agent_workflows/b.py", "renamed"),
        (7, "agent_workflows/c.py", "added"),
    ]

    pi_latest = meta.query_plan_items(id6=plan_id, project_context=ctx)
    assert all(r["source"] == "finalize" and r["finalize_seq"] == 7 for r in pi_latest)
    assert pi_latest[1]["evidence_digest"] == _VALID_DIGEST_B
    assert pi_latest[1]["decision"] == "refused"
    assert pi_latest[1]["verifier_verdict"] == "disagrees"

    # Filtered query_plan_items
    refused = meta.query_plan_items(
        decision="refused",
        verifier_verdict="disagrees",
        item_kind="validation",
        source="finalize",
        project_context=ctx,
    )
    assert len(refused) == 1 and refused[0]["id6"] == plan_id

    conn = sqlite3.connect(str(state_root / "index.db"))
    try:
        sr_row = conn.execute(
            "SELECT scope_result FROM ipd WHERE id6 = ?", (plan_id,)
        ).fetchone()
        assert sr_row == ("within",)
        se_rows = conn.execute(
            "SELECT * FROM scope_exceptions WHERE id6 = ?", (plan_id,)
        ).fetchall()
        assert se_rows == []
    finally:
        conn.close()

    # run_index.query_artifact_runs reads tracked changed_paths and plan_items cleanly
    conn_ri = meta.open_cache(records_root, state_root)
    try:
        ri_res = meta.query_artifact_runs(conn_ri, plan_id, repo, refresh=False)
        assert len(ri_res.tracked_execution["changed_paths"]) == 3
        assert len(ri_res.tracked_execution["plan_items"]) == 2
        assert all(
            r["source"] == "tracked" and r["record_source"] == "finalize"
            for r in ri_res.tracked_execution["plan_items"]
        )
    finally:
        conn_ri.close()


# --------------------------------------------------------------------------------------
# E-02 / E-03 / V-02: R-10 historical replay compatibility
# --------------------------------------------------------------------------------------


def test_r10_historical_checkpoint_op_set_and_orchestrator_rollup_replay(
    tmp_path: Path,
):
    repo = tmp_path / "repo"
    ctx = _make_ctx(repo)
    records_root = repo / ".aw" / "records"
    state_root = repo / ".aw" / "state"

    # 1. Pre-cutover checkpoint (seq 0) with out_of_scope_paths
    cp_id = "33dad-dod33"
    cp_rel = f"plans/executed/20261001-old-01-{cp_id}-legacy.ipd.md"
    (records_root / cp_rel).write_text(
        meta.render_in_file_mirror(cp_id, "ipd", "executed")
        + "\n# IPD: Legacy\n\n## Goal\nOld.\n\n## Detailed Implementation Checklist (TODO)\n\n"
        + "- [x] E-01 Old step\n  - Execution state: performed\n\n"
        + "## Validation and cross-check (verify before reporting done)\n\n"
        + "- [x] V-01 validates E-01\n  - Observed evidence: old ok\n  - Result: pass\n\n"
        + "## Approval and execution gate\n\n- Size assessment: standard\n",
        encoding="utf-8",
    )
    cp_ev = {
        "v": 1,
        "seq": 0,
        "append": 0,
        "at": "2026-10-01T00:00:00Z",
        "actor": {"tool": "m0001"},
        "op": "checkpoint",
        "path": cp_rel,
        "fields": {
            "id": cp_id,
            "type": "ipd",
            "status": "executed",
            "title": "Legacy",
            "scope_result": "exceeded",
            "out_of_scope_paths": [{"path": "legacy/a.py", "reason": "pre-cutover"}],
        },
    }
    (records_root / "meta" / f"{cp_id}.jsonl").write_text(
        meta.encode_event(cp_ev), encoding="utf-8"
    )

    # 2. Post-45xew-rij49 / pre-34yef-mak44 finalize append (op: set scope fields, no op: finalize)
    set_id = "44fub-fab44"
    set_rel = f"plans/executed/20261215-old-02-{set_id}-era45.ipd.md"
    (records_root / set_rel).write_text(
        meta.render_in_file_mirror(set_id, "ipd", "executed")
        + "\n# IPD: Era45\n\n## Goal\nOld.\n\n## Detailed Implementation Checklist (TODO)\n\n"
        + "- [x] E-01 Era45 step\n  - Execution state: performed\n\n"
        + "## Validation and cross-check (verify before reporting done)\n\n"
        + "- [x] V-01 validates E-01\n  - Observed evidence: era45 ok\n  - Result: pass\n\n"
        + "## Approval and execution gate\n\n- Size assessment: standard\n",
        encoding="utf-8",
    )
    era45_events = [
        _make_create_event(
            set_id, path=f"plans/pending/20261215-old-02-{set_id}-era45.ipd.md"
        ),
        _make_exec_transition(seq=2, append=2, path=set_rel),
        {
            "v": 1,
            "seq": 3,
            "append": 2,
            "at": "2026-12-29T12:00:00Z",
            "actor": {"tool": "aw ipd finalize", "model": "test-model"},
            "op": "set",
            "fields": {
                "scope_result": "widened",
                "out_of_scope_paths": [],
                "widened_paths": [{"path": "docs/x.md", "reason": "era45 widen"}],
            },
        },
    ]
    (records_root / "meta" / f"{set_id}.jsonl").write_text(
        "".join(meta.encode_event(e) for e in era45_events), encoding="utf-8"
    )

    # 3. Orchestrator rollup retirement (absent plan_role with order 0, transition with path only)
    orch_id = "55gig-gag55"
    orch_rel = f"plans/executed/20261220-old-00-{orch_id}-orch.ipd.md"
    (records_root / orch_rel).write_text(
        meta.render_in_file_mirror(orch_id, "ipd", "executed") + "\n# IPD: Orch\n",
        encoding="utf-8",
    )
    orch_events = [
        {
            "v": 1,
            "seq": 1,
            "append": 1,
            "at": "2026-12-20T00:00:00Z",
            "actor": {"tool": "aw ipd scaffold"},
            "op": "create",
            "path": f"plans/pending/20261220-old-00-{orch_id}-orch.ipd.md",
            "fields": {
                "id": orch_id,
                "type": "ipd",
                "status": "approved",
                "title": "Orch",
                "set": "old",
                "order": 0,
            },
        },
        _make_exec_transition(seq=2, append=2, path=orch_rel),
    ]
    (records_root / "meta" / f"{orch_id}.jsonl").write_text(
        "".join(meta.encode_event(e) for e in orch_events), encoding="utf-8"
    )

    # All three load cleanly into cache; changed_paths empty; plan_items remain source='body'
    assert meta.query_changed_paths(id6=cp_id, project_context=ctx) == []
    assert meta.query_changed_paths(id6=set_id, project_context=ctx) == []
    assert meta.query_changed_paths(id6=orch_id, project_context=ctx) == []

    cp_pi = meta.query_plan_items(id6=cp_id, project_context=ctx)
    set_pi = meta.query_plan_items(id6=set_id, project_context=ctx)
    assert len(cp_pi) == 2 and all(r["source"] == "body" for r in cp_pi)
    assert len(set_pi) == 2 and all(r["source"] == "body" for r in set_pi)

    conn = sqlite3.connect(str(state_root / "index.db"))
    try:
        assert conn.execute(
            "SELECT scope_result FROM ipd WHERE id6 = ?", (cp_id,)
        ).fetchone() == ("exceeded",)
        assert conn.execute(
            "SELECT scope_result FROM ipd WHERE id6 = ?", (set_id,)
        ).fetchone() == ("widened",)
        assert conn.execute(
            "SELECT path, exception_kind, source FROM scope_exceptions WHERE id6 = ?",
            (cp_id,),
        ).fetchall() == [("legacy/a.py", "out-of-scope", "checkpoint")]
        assert conn.execute(
            "SELECT path, exception_kind, source FROM scope_exceptions WHERE id6 = ?",
            (set_id,),
        ).fetchall() == [("docs/x.md", "widened", "finalize")]
    finally:
        conn.close()


# --------------------------------------------------------------------------------------
# IPD 87mof-biw64 (E-03 / V-03): Strict 34yef-mak44 R-01 replay refusal and R-10 preservation
# --------------------------------------------------------------------------------------


def test_r01_replay_refuses_bare_non_orchestrator_and_pathless_orchestrator_executed(
    tmp_path: Path,
):
    """meta.replay enforces strict 34yef-mak44 R-01/OQ-29 across every executed transition."""
    repo = tmp_path / "repo"
    _make_ctx(repo)
    records_root = repo / ".aw" / "records"

    # 1. Non-orchestrator child (explicit plan_role='child') refused with or without path
    child_create = _make_create_event("66kek-kak66")
    for bare_trans in (
        {
            "v": 1,
            "seq": 2,
            "append": 2,
            "at": "2026-12-29T12:00:00Z",
            "actor": {"tool": "test"},
            "op": "transition",
            "from": "approved",
            "to": "executed",
        },
        _make_exec_transition(
            seq=2,
            append=2,
            path="plans/executed/20261229-set1-01-66kek-kak66-plan.ipd.md",
        ),
        {
            "v": 1,
            "seq": 2,
            "append": 2,
            "at": "2026-12-29T12:00:00Z",
            "actor": {"tool": "test"},
            "op": "transition",
            "from": "approved",
            "to": " executed ",
            "path": "plans/executed/20261229-set1-01-66kek-kak66-plan.ipd.md",
        },
    ):
        with pytest.raises(ValueError, match="op: finalize"):
            meta.replay(
                "66kek-kak66",
                "ipd",
                [child_create, bare_trans],
                records_root=records_root,
            )

    # 2. Non-orchestrator with absent plan_role and order=1 refused even with path
    no_role_create = {
        "v": 1,
        "seq": 1,
        "append": 1,
        "at": "2026-12-29T11:00:00Z",
        "actor": {"tool": "aw ipd scaffold"},
        "op": "create",
        "path": "plans/pending/20261229-set1-01-66kek-kak67-plan.ipd.md",
        "fields": {
            "id": "66kek-kak67",
            "type": "ipd",
            "status": "approved",
            "title": "No Role Child",
            "set": "set1",
            "order": 1,
        },
    }
    with pytest.raises(ValueError, match="op: finalize"):
        meta.replay(
            "66kek-kak67",
            "ipd",
            [
                no_role_create,
                _make_exec_transition(
                    seq=2,
                    append=2,
                    path="plans/executed/20261229-set1-01-66kek-kak67-plan.ipd.md",
                ),
            ],
            records_root=records_root,
        )

    # 3. Multi-transition append group on child (reviewed -> approved then approved -> executed)
    # cannot evade R-01 by having a non-executed transition first in the append group.
    reviewed_child = _make_create_event("66kek-kak68", status="reviewed")
    multi_evs = [
        reviewed_child,
        {
            "v": 1,
            "seq": 2,
            "append": 2,
            "at": "2026-12-29T12:00:00Z",
            "actor": {"tool": "test"},
            "op": "transition",
            "from": "reviewed",
            "to": "approved",
        },
        {
            "v": 1,
            "seq": 3,
            "append": 2,
            "at": "2026-12-29T12:00:00Z",
            "actor": {"tool": "test"},
            "op": "transition",
            "from": "approved",
            "to": "executed",
            "path": "plans/executed/20261229-set1-01-66kek-kak68-plan.ipd.md",
        },
    ]
    with pytest.raises(ValueError, match="op: finalize"):
        meta.replay("66kek-kak68", "ipd", multi_evs, records_root=records_root)

    # 4. Illegal transition edge (draft -> executed) still surfaces illegal-transition: first
    draft_child = _make_create_event("66kek-kak69", status="draft")
    with pytest.raises(ValueError, match="illegal-transition:"):
        meta.replay(
            "66kek-kak69",
            "ipd",
            [
                draft_child,
                {
                    "v": 1,
                    "seq": 2,
                    "append": 2,
                    "at": "2026-12-29T12:00:00Z",
                    "actor": {"tool": "test"},
                    "op": "transition",
                    "from": "draft",
                    "to": "executed",
                },
            ],
            records_root=records_root,
        )

    # 5. Orchestrator (plan_role='orchestrator' AND absent plan_role with order=0)
    # without op: finalize and with missing, empty, whitespace-only, or untrimmed path -> refused
    orch_role_create = _make_create_event(
        "66kek-kak70",
        path="plans/pending/20261229-set1-00-66kek-kak70-orch.ipd.md",
        fields_extra={"plan_role": "orchestrator", "order": 0},
    )
    orch_order0_create = {
        "v": 1,
        "seq": 1,
        "append": 1,
        "at": "2026-12-29T11:00:00Z",
        "actor": {"tool": "aw ipd scaffold"},
        "op": "create",
        "path": "plans/pending/20261229-set1-00-66kek-kak71-orch.ipd.md",
        "fields": {
            "id": "66kek-kak71",
            "type": "ipd",
            "status": "approved",
            "title": "Order Zero Orch",
            "set": "set1",
            "order": 0,
        },
    }
    for oid, ocreate in (
        ("66kek-kak70", orch_role_create),
        ("66kek-kak71", orch_order0_create),
    ):
        bad_transitions: List[Dict[str, Any]] = [
            {
                "v": 1,
                "seq": 2,
                "append": 2,
                "at": "2026-12-29T12:00:00Z",
                "actor": {"tool": "test"},
                "op": "transition",
                "from": "approved",
                "to": "executed",
            },
            {
                "v": 1,
                "seq": 2,
                "append": 2,
                "at": "2026-12-29T12:00:00Z",
                "actor": {"tool": "test"},
                "op": "transition",
                "from": "approved",
                "to": "executed",
                "path": "",
            },
            {
                "v": 1,
                "seq": 2,
                "append": 2,
                "at": "2026-12-29T12:00:00Z",
                "actor": {"tool": "test"},
                "op": "transition",
                "from": "approved",
                "to": "executed",
                "path": "   \t ",
            },
            {
                "v": 1,
                "seq": 2,
                "append": 2,
                "at": "2026-12-29T12:00:00Z",
                "actor": {"tool": "test"},
                "op": "transition",
                "from": "approved",
                "to": "executed",
                "path": f" plans/executed/20261229-set1-00-{oid}-orch.ipd.md ",
            },
        ]
        for bad_t in bad_transitions:
            with pytest.raises(ValueError, match=r"op: finalize.*path"):
                meta.replay(oid, "ipd", [ocreate, bad_t], records_root=records_root)


def test_r01_replay_accepts_finalize_orchestrator_rollup_and_r10_historical_logs(
    tmp_path: Path,
):
    """meta.replay accepts op: finalize (child/orchestrator), orchestrator rollup retirements,
    pre-cutover checkpoints, 45xew-rij49-era op: set scope logs, migration imports, and prompts."""
    repo = tmp_path / "repo"
    _make_ctx(repo)
    records_root = repo / ".aw" / "records"

    # (a) Child and orchestrator op: finalize logs
    child_st, _, _, _ = meta.replay(
        "77mam-mom71",
        "ipd",
        [
            _make_create_event("77mam-mom71"),
            _make_exec_transition(
                seq=2,
                append=2,
                path="plans/executed/20261229-set1-01-77mam-mom71-plan.ipd.md",
            ),
            _make_finalize_event(seq=3, append=2),
        ],
        records_root=records_root,
    )
    assert child_st.status == "executed"

    orch_fin_st, _, _, _ = meta.replay(
        "77mam-mom72",
        "ipd",
        [
            _make_create_event(
                "77mam-mom72",
                path="plans/pending/20261229-set1-00-77mam-mom72-orch.ipd.md",
                fields_extra={"plan_role": "orchestrator", "order": 0},
            ),
            _make_exec_transition(
                seq=2,
                append=2,
                path="plans/executed/20261229-set1-00-77mam-mom72-orch.ipd.md",
            ),
            _make_finalize_event(seq=3, append=2),
        ],
        records_root=records_root,
    )
    assert orch_fin_st.status == "executed"

    # (b) Orchestrator rollup-retirement logs with non-empty trimmed path
    # (plan_role='orchestrator' AND absent plan_role with order=0 / '00')
    for oid, fields in (
        (
            "77mam-mom73",
            {
                "id": "77mam-mom73",
                "type": "ipd",
                "status": "approved",
                "title": "Orch Role",
                "plan_role": "orchestrator",
                "set": "set1",
                "order": 0,
            },
        ),
        (
            "77mam-mom74",
            {
                "id": "77mam-mom74",
                "type": "ipd",
                "status": "approved",
                "title": "Orch Order 0",
                "set": "set1",
                "order": 0,
            },
        ),
        (
            "77mam-mom75",
            {
                "id": "77mam-mom75",
                "type": "ipd",
                "status": "approved",
                "title": "Orch Order 00",
                "set": "set1",
                "order": "00",
            },
        ),
    ):
        st, _, _, _ = meta.replay(
            oid,
            "ipd",
            [
                {
                    "v": 1,
                    "seq": 1,
                    "append": 1,
                    "at": "2026-12-29T11:00:00Z",
                    "actor": {"tool": "aw ipd scaffold"},
                    "op": "create",
                    "path": f"plans/pending/20261229-set1-00-{oid}-orch.ipd.md",
                    "fields": fields,
                },
                _make_exec_transition(
                    seq=2,
                    append=2,
                    path=f"plans/executed/20261229-set1-00-{oid}-orch.ipd.md",
                ),
            ],
            records_root=records_root,
        )
        assert st.status == "executed"

    # (c) Pre-cutover seq 0 checkpoint log
    cp_st, _, _, _ = meta.replay(
        "77mam-mom76",
        "ipd",
        [
            {
                "v": 1,
                "seq": 0,
                "append": 0,
                "at": "2026-10-01T00:00:00Z",
                "actor": {"tool": "m0001"},
                "op": "checkpoint",
                "path": "plans/executed/20261001-old-01-77mam-mom76-legacy.ipd.md",
                "fields": {
                    "id": "77mam-mom76",
                    "type": "ipd",
                    "status": "executed",
                    "title": "Legacy Checkpoint",
                    "plan_role": "child",
                    "order": 1,
                },
            }
        ],
        records_root=records_root,
    )
    assert cp_st.status == "executed"

    # (d) Historical 45xew-rij49-era op: set scope-field log (no op: finalize)
    for oid, scope_payload in (
        ("77mam-mom77", {"scope_result": "within"}),
        (
            "77mam-mom78",
            {"out_of_scope_paths": [{"path": "docs/a.md", "reason": "era45"}]},
        ),
        (
            "77mam-mom79",
            {"widened_paths": [{"path": "docs/b.md", "reason": "era45"}]},
        ),
    ):
        hist_st, _, _, _ = meta.replay(
            oid,
            "ipd",
            [
                _make_create_event(
                    oid, path=f"plans/pending/20261215-old-01-{oid}-hist.ipd.md"
                ),
                _make_exec_transition(
                    seq=2,
                    append=2,
                    path=f"plans/executed/20261215-old-01-{oid}-hist.ipd.md",
                ),
                {
                    "v": 1,
                    "seq": 3,
                    "append": 2,
                    "at": "2026-12-29T12:00:00Z",
                    "actor": {"tool": "aw ipd finalize", "model": "test-model"},
                    "op": "set",
                    "fields": scope_payload,
                },
            ],
            records_root=records_root,
        )
        assert hist_st.status == "executed"

    # (e) migration_import=True accepts bare transition -> executed
    mig_st, _, _, _ = meta.replay(
        "77mam-mom80",
        "ipd",
        [
            _make_create_event("77mam-mom80"),
            _make_exec_transition(
                seq=2,
                append=2,
                path="plans/executed/20261229-set1-01-77mam-mom80-plan.ipd.md",
            ),
        ],
        records_root=records_root,
        migration_import=True,
    )
    assert mig_st.status == "executed"

    # (f) Non-IPD prompt transitioning to executed remains unaffected by IPD R-01 rule
    prompt_st, _, _, _ = meta.replay(
        "77mam-mom81",
        "prompt",
        [
            _make_create_event(
                "77mam-mom81",
                artifact_type="prompt",
                status="pending",
                path="prompts/pending/20261229-set1-01-77mam-mom81-p.prompt.md",
            ),
            {
                "v": 1,
                "seq": 2,
                "append": 2,
                "at": "2026-12-29T12:00:00Z",
                "actor": {"tool": "aw set"},
                "op": "transition",
                "from": "pending",
                "to": "executed",
                "path": "prompts/executed/20261229-set1-01-77mam-mom81-p.prompt.md",
            },
        ],
        records_root=records_root,
    )
    assert prompt_st.status == "executed"
