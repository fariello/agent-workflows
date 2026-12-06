"""Derived-identity (`derive_id6`) determinism and collision tests for `m0001_metadata_v2`.

Multi-shape legacy migration coverage lives in `tests/test_m0001_any_repo.py`; phase-B legacy
cache-scanning and legacy-writer tests were retired per spec `45xew-rij49` C10a and Sections 5.2
and 5.3 (IPD `52kox-dux51`).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from agent_workflows import artifact_core, artifact_meta
from tools.migrations import m0001_metadata_v2
from tests import migration_corpus as mc

pytestmark = pytest.mark.core


@pytest.mark.parametrize("shape", ["idless_prose", "legacy_agents_layout"])
def test_derive_id6_deterministic_and_valid_across_idless_shapes(
    shape: str, tmp_path: Path
) -> None:
    """`m0001_metadata_v2.derive_id6` returns deterministic, valid, non-colliding id6s."""
    dest = tmp_path / f"shape_{shape}"
    dest.mkdir()
    root = mc.SHAPES[shape](dest)
    declared_ids = set(artifact_core.global_id6s(root))

    idless_stored_paths = sorted(
        p.relative_to(root).as_posix()
        for p in root.rglob("*.md")
        if p.name != "README.md"
        and artifact_meta.read_text(p.read_text(encoding="utf-8")).loose_id is None
    )
    assert idless_stored_paths

    first_pass = {}
    taken = set(declared_ids)
    for stored in idless_stored_paths:
        derived = m0001_metadata_v2.derive_id6(stored, taken)
        assert artifact_core.ID6_RE.fullmatch(derived)
        artifact_meta.validate_id6(derived)
        assert derived not in taken
        first_pass[stored] = derived
        taken.add(derived)

    # Repeating with the same taken set produces the exact same derived id6s
    second_pass = {}
    taken_again = set(declared_ids)
    for stored in idless_stored_paths:
        derived = m0001_metadata_v2.derive_id6(stored, taken_again)
        second_pass[stored] = derived
        taken_again.add(derived)

    assert second_pass == first_pass


def test_derive_id6_declared_id_collision_rederives_distinct_id6(
    tmp_path: Path,
) -> None:
    """When the k=0 derived id6 is already taken, `derive_id6` re-derives a distinct valid id6."""
    dest = tmp_path / "shape_idless_prose"
    dest.mkdir()
    root = mc.SHAPES["idless_prose"](dest)
    declared_ids = set(artifact_core.global_id6s(root))

    target_stored = next(
        p.relative_to(root).as_posix()
        for p in sorted(root.rglob("*.md"))
        if "prose-migration-ipd.md" in p.name
    )

    k0 = m0001_metadata_v2.derive_id6(target_stored, declared_ids)
    assert artifact_core.ID6_RE.fullmatch(k0)
    artifact_meta.validate_id6(k0)
    assert k0 not in declared_ids

    k1 = m0001_metadata_v2.derive_id6(target_stored, declared_ids | {k0})
    assert artifact_core.ID6_RE.fullmatch(k1)
    artifact_meta.validate_id6(k1)
    assert k1 != k0
    assert k1 not in declared_ids

    k2 = m0001_metadata_v2.derive_id6(target_stored, declared_ids | {k0, k1})
    assert artifact_core.ID6_RE.fullmatch(k2)
    artifact_meta.validate_id6(k2)
    assert k2 not in {k0, k1}
    assert k2 not in declared_ids

    # Stable across repeated calls with the same collision set
    assert m0001_metadata_v2.derive_id6(target_stored, declared_ids | {k0}) == k1
