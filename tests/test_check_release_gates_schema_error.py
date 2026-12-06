"""Behavioral tests verifying MetadataSchemaError propagation in check_release_gates.

Covers IPD 14kam-dun19 / backlog 31hak-woc41 / spec 45xew-rij49 AC-11:
1. MetadataSchemaError raised by any of the four release-gate sub-checks propagates out of
   ``check_engine.check_release_gates`` instead of being swallowed.
2. Ordinary non-schema RuntimeError exceptions raised by a sub-check are still swallowed
   while the remaining sub-checks continue to run and return their findings.
"""

from __future__ import annotations

from pathlib import Path
from unittest import mock

import pytest

from agent_workflows import artifact_core as _core
from agent_workflows import check_engine, releases
from agent_workflows.migrations.chain import MetadataSchemaError


pytestmark = pytest.mark.core


_SUBCHECKS = (
    ("releases.check_blocks_release", releases, "check_blocks_release"),
    ("releases.check_from_backlog", releases, "check_from_backlog"),
    (
        "check_engine.check_release_gate_consistency",
        check_engine,
        "check_release_gate_consistency",
    ),
    ("check_engine.check_live_bug_gate", check_engine, "check_live_bug_gate"),
)


@pytest.mark.parametrize(
    ("label", "target_module", "attr_name"),
    _SUBCHECKS,
    ids=[item[0] for item in _SUBCHECKS],
)
def test_check_release_gates_propagates_metadata_schema_error_from_each_subcheck(
    tmp_path: Path,
    label: str,
    target_module: object,
    attr_name: str,
) -> None:
    """MetadataSchemaError raised by any sub-check propagates with its original message."""
    sentinel = f"unmigrated schema-1 refusal from {label}; run `aw migrate metadata`"
    with (
        mock.patch.object(releases, "check_blocks_release", return_value=[]),
        mock.patch.object(releases, "check_from_backlog", return_value=[]),
        mock.patch.object(
            check_engine, "check_release_gate_consistency", return_value=[]
        ),
        mock.patch.object(check_engine, "check_live_bug_gate", return_value=[]),
        mock.patch.object(
            target_module, attr_name, side_effect=MetadataSchemaError(sentinel)
        ),
    ):
        with pytest.raises(
            MetadataSchemaError, match="run `aw migrate metadata`"
        ) as exc:
            check_engine.check_release_gates(tmp_path)
    assert str(exc.value) == sentinel


@pytest.mark.parametrize(
    ("failing_label", "failing_module", "failing_attr"),
    _SUBCHECKS,
    ids=[item[0] for item in _SUBCHECKS],
)
def test_check_release_gates_swallows_non_schema_runtime_error_and_runs_others(
    tmp_path: Path,
    failing_label: str,
    failing_module: object,
    failing_attr: str,
) -> None:
    """A non-schema RuntimeError in one sub-check is swallowed while other sub-checks still run."""
    expected_findings = []
    patches = []
    for label, mod, attr in _SUBCHECKS:
        if label == failing_label:
            patches.append(
                mock.patch.object(
                    mod, attr, side_effect=RuntimeError(f"non-schema error in {label}")
                )
            )
        else:
            finding = _core.Drift(
                f"fake/{attr}.md",
                "check.live-bug-ungated",
                f"finding from {label}",
            )
            expected_findings.append(finding)
            patches.append(mock.patch.object(mod, attr, return_value=[finding]))

    with patches[0], patches[1], patches[2], patches[3]:
        result = check_engine.check_release_gates(tmp_path)

    assert result == expected_findings
