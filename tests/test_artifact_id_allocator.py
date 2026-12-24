"""Behavioral tests for artifact ID issuance mode config, mnemonic set IDs, and lock-guarded allocator.

Covers spec 76yeh-wib20 R2.1-R2.6, R3.1-R3.5, R4.2, R6.2, AC-4, and AC-5 (IPD 77wuy-hek50).
"""

from __future__ import annotations

import json
import subprocess
import threading
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest

from agent_workflows import artifact_core as core
from agent_workflows import artifact_meta as ameta
from agent_workflows import artifact_naming as naming
from agent_workflows import config as cfg
from agent_workflows import ipd_lifecycle, project_schema


def _rng_for_id10_sequence(ids: list[str]) -> Callable[[str], str]:
    """Build a deterministic ``_rng(alphabet)`` callable that yields the exact ID10 sequence."""

    chars: list[str] = []
    for token in ids:
        assert core.is_valid_id10(token), f"expected canonical id10, got {token!r}"
        # Strip the literal hyphen at index 5; _draw_id10_candidate inserts it directly.
        chars.extend(token[:5] + token[6:])
    it = iter(chars)

    def _choose(alphabet: str) -> str:
        ch = next(it)
        assert ch in alphabet, f"char {ch!r} not in expected alphabet {alphabet!r}"
        return ch

    return _choose


def _rng_for_id6_sequence(ids: list[str]) -> Callable[[str], str]:
    """Build a deterministic ``_rng(alphabet)`` callable that yields the exact ID6 sequence."""

    chars: list[str] = []
    for token in ids:
        assert core.is_valid_id6(token), f"expected canonical id6, got {token!r}"
        chars.extend(token)
    it = iter(chars)

    def _choose(alphabet: str) -> str:
        ch = next(it)
        assert ch in alphabet, f"char {ch!r} not in expected alphabet {alphabet!r}"
        return ch

    return _choose


def _write_project_json(repo: Path, payload: Any) -> Path:
    cfg_dir = repo / ".aw" / "config"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    p = cfg_dir / "project.json"
    p.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return p


def _init_git_repo(repo: Path) -> None:
    subprocess.run(["git", "init", str(repo)], check=True, capture_output=True)
    subprocess.run(
        ["git", "-C", str(repo), "config", "user.name", "Test User"],
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "-C", str(repo), "config", "user.email", "test@example.com"],
        check=True,
        capture_output=True,
    )


# --------------------------------------------------------------------------------------
# E-01: Pure mnemonic <setid> validation, derivation, and grandfathering (artifact_naming)
# --------------------------------------------------------------------------------------


@pytest.mark.core
class TestE01ArtifactNamingMnemonicHelpers:
    """Validate pure mnemonic set ID rules, derivation, and legacy grandfathering."""

    def test_validate_mnemonic_set_id_accepts_valid_and_single_char_s(self) -> None:
        for token in ("artifact-ids", "metastore", "s", "a1", "foo-2-bar", "a" * 14):
            assert naming.is_valid_mnemonic_set_id(token) is True
            err, warn = naming.validate_mnemonic_set_id(token, verb="aw ipd scaffold")
            assert err is None
            assert warn is None

    def test_validate_mnemonic_set_id_warns_15_to_24_and_refuses_over_24(self) -> None:
        err15, warn15 = naming.validate_mnemonic_set_id(
            "a" * 15, verb="aw ipd scaffold"
        )
        assert err15 is None
        assert warn15 is not None
        assert warn15.startswith("aw ipd scaffold: ")

        err24, warn24 = naming.validate_mnemonic_set_id("a" * 24, verb="aw specs new")
        assert err24 is None
        assert warn24 is not None
        assert warn24.startswith("aw specs new: ")

        err25, warn25 = naming.validate_mnemonic_set_id("a" * 25, verb="aw specs new")
        assert err25 is not None
        assert err25.startswith("aw specs new: ")
        assert warn25 is None

        # Empty verb omits prefix.
        err_no_verb, _ = naming.validate_mnemonic_set_id("a" * 25)
        assert err_no_verb is not None
        assert not err_no_verb.startswith(": ")

    @pytest.mark.parametrize(
        "bad_token",
        [
            "",
            "43bim-tox82",
            "2026-migration",
            "1abc",
            "Artifact-ids",
            "-leading",
            "trailing-",
            "double--hyphen",
            " leading-space",
            "trailing-space ",
            "   ",
            "artifact-ids\n",
            "foo\nbar",
            "foo\x00bar",
            "café",
            "foo_bar",
            "foo/bar",
        ],
    )
    def test_validate_mnemonic_set_id_refuses_invalid_and_unstripped_values(
        self, bad_token: str
    ) -> None:
        assert naming.is_valid_mnemonic_set_id(bad_token) is False
        err, warn = naming.validate_mnemonic_set_id(bad_token, verb="aw backlog new")
        assert err is not None
        assert err.startswith("aw backlog new: ")
        assert warn is None

    def test_validate_mnemonic_set_id_refuses_own_id_and_existing_ids(self) -> None:
        err_own, warn_own = naming.validate_mnemonic_set_id(
            "abcdef", own_id="ABCDEF", verb="aw specs new"
        )
        assert err_own is not None
        assert "own id" in err_own.lower()
        assert warn_own is None

        err_existing, warn_existing = naming.validate_mnemonic_set_id(
            "k4c3jb",
            existing_artifact_ids={"K4C3JB", "43bim-tox82"},
            verb="aw backlog new",
        )
        assert err_existing is not None
        assert "existing" in err_existing.lower()
        assert warn_existing is None

    def test_derive_mnemonic_set_id_deterministic_and_handles_edge_cases(self) -> None:
        assert naming.derive_mnemonic_set_id("my-spec") == "my-spec"
        assert naming.derive_mnemonic_set_id("Human Scannable") == "human"
        assert naming.derive_mnemonic_set_id("conforming-spec") == "conforming"
        assert naming.derive_mnemonic_set_id("artifact-id-allocator") == "artifact-id"
        assert naming.derive_mnemonic_set_id("abcdefghijklmnop") == "abcdefghijklmn"

        # Digit-leading inputs strip leading non-letters cleanly.
        assert naming.derive_mnemonic_set_id("2026-migration") == "migration"
        assert naming.derive_mnemonic_set_id("2026migration") == "migration"

        # Inputs leaving fewer than 2 characters fall back to default.
        for short_or_empty in ("", "12345", "---", "a", "1a"):
            assert naming.derive_mnemonic_set_id(short_or_empty) == "set"
            assert (
                naming.derive_mnemonic_set_id(short_or_empty, default="spec") == "spec"
            )

    def test_derive_mnemonic_set_id_disambiguates_derived_and_default_collisions(
        self,
    ) -> None:
        # Derived candidate collision.
        derived = naming.derive_mnemonic_set_id(
            "abcdef", forbidden_ids={"ABCDEF", "abcdef-1"}
        )
        assert derived == "abcdef-2"
        assert naming.is_valid_mnemonic_set_id(derived)

        # Max-length derived collision clamps cleanly to <= max_len.
        clamped = naming.derive_mnemonic_set_id(
            "abcdefghijklmn", max_len=14, forbidden_ids={"abcdefghijklmn"}
        )
        assert clamped == "abcdefghijkl-1"
        assert len(clamped) <= 14
        assert naming.is_valid_mnemonic_set_id(clamped)

        # Clamping on a hyphen boundary strips trailing hyphen so no doubled hyphen forms.
        no_double = naming.derive_mnemonic_set_id(
            "abcdefghijk-mn", max_len=14, forbidden_ids={"abcdefghijk-mn"}
        )
        assert no_double == "abcdefghijk-1"
        assert "--" not in no_double
        assert len(no_double) <= 14
        assert naming.is_valid_mnemonic_set_id(no_double)

        # Default fallback collision disambiguates too.
        default_disambig = naming.derive_mnemonic_set_id(
            "12345", default="set", forbidden_ids={"set", "SET-1"}
        )
        assert default_disambig == "set-2"
        assert len(default_disambig) <= 14
        assert naming.is_valid_mnemonic_set_id(default_disambig)

    def test_is_grandfathered_legacy_setid_dates_and_unsafe_rejection(self) -> None:
        # Pre-cutover legacy 6-char IDs and digit-leading kebab set IDs (ISO & compact).
        assert naming.is_grandfathered_legacy_setid(
            "99mu2h", "2026-12-03", "2026-12-04"
        )
        assert naming.is_grandfathered_legacy_setid("abcdef", "20261203", "2026-12-04")
        assert naming.is_grandfathered_legacy_setid(
            "2026-foo", "2026-12-03", "20261204"
        )
        assert naming.is_grandfathered_legacy_setid("0-legacy", "20261203", "20261204")

        # On or after cutover: NOT grandfathered.
        assert not naming.is_grandfathered_legacy_setid(
            "99mu2h", "2026-12-04", "2026-12-04"
        )
        assert not naming.is_grandfathered_legacy_setid(
            "2026-foo", "20261205", "20261204"
        )

        # Fail open when cutover_date is None or artifact_date is None/unparseable.
        assert naming.is_grandfathered_legacy_setid("99mu2h", "2026-12-05", None)
        assert naming.is_grandfathered_legacy_setid("2026-foo", None, "2026-12-04")
        assert naming.is_grandfathered_legacy_setid(
            "99mu2h", "not-a-date", "2026-12-04"
        )

        # Non-legacy mnemonic is not a legacy set ID.
        assert not naming.is_grandfathered_legacy_setid(
            "artifact-ids", "2026-12-03", "2026-12-04"
        )

        # Unsafe or non-kebab strings are ALWAYS rejected, even with cutover_date=None.
        for unsafe in (
            "../evil",
            "123456\n",
            "ABC123",
            "12--34",
            "123 456",
            "",
            "café",
            "-12345",
            "12345-",
        ):
            assert not naming.is_grandfathered_legacy_setid(unsafe, "2026-01-01", None)
            assert not naming.is_grandfathered_legacy_setid(
                unsafe, "2026-01-01", "2026-12-04"
            )


# --------------------------------------------------------------------------------------
# E-02: Per-repo issuance mode policy, mnemonic_setid cutover, and authoring validator
# --------------------------------------------------------------------------------------


class TestE02ConfigIssuanceModeAndCutover:
    """Validate project.json artifact_ids.issuance_mode, cutovers, and validate_setid_for_authoring."""

    @pytest.mark.core
    def test_get_artifact_id_issuance_mode_defaults_and_opt_in(
        self, tmp_path: Path
    ) -> None:
        warnings: list[str] = []

        # Missing project.json -> silent id6.
        assert (
            cfg.get_artifact_id_issuance_mode(tmp_path, warn=warnings.append) == "id6"
        )
        assert warnings == []

        # Absent artifact_ids key -> silent id6.
        _write_project_json(tmp_path, {"schema_version": 2})
        assert (
            cfg.get_artifact_id_issuance_mode(tmp_path, warn=warnings.append) == "id6"
        )
        assert warnings == []

        # Null artifact_ids or null issuance_mode -> silent id6.
        _write_project_json(tmp_path, {"schema_version": 2, "artifact_ids": None})
        assert (
            cfg.get_artifact_id_issuance_mode(tmp_path, warn=warnings.append) == "id6"
        )
        assert warnings == []

        _write_project_json(
            tmp_path, {"schema_version": 2, "artifact_ids": {"issuance_mode": None}}
        )
        assert (
            cfg.get_artifact_id_issuance_mode(tmp_path, warn=warnings.append) == "id6"
        )
        assert warnings == []

        # Explicit id6 and opt-in id10.
        _write_project_json(
            tmp_path, {"schema_version": 2, "artifact_ids": {"issuance_mode": "id6"}}
        )
        assert (
            cfg.get_artifact_id_issuance_mode(tmp_path, warn=warnings.append) == "id6"
        )
        assert warnings == []

        _write_project_json(
            tmp_path, {"schema_version": 2, "artifact_ids": {"issuance_mode": "id10"}}
        )
        assert (
            cfg.get_artifact_id_issuance_mode(tmp_path, warn=warnings.append) == "id10"
        )
        assert warnings == []

    @pytest.mark.core
    @pytest.mark.parametrize(
        "bad_section",
        [
            "id10",
            ["id10"],
            True,
            10,
        ],
    )
    def test_get_artifact_id_issuance_mode_warns_on_non_dict_section(
        self, tmp_path: Path, bad_section: Any
    ) -> None:
        proj = _write_project_json(
            tmp_path, {"schema_version": 2, "artifact_ids": bad_section}
        )
        warnings: list[str] = []
        assert (
            cfg.get_artifact_id_issuance_mode(tmp_path, warn=warnings.append) == "id6"
        )
        assert len(warnings) == 1
        assert "artifact_ids" in warnings[0]
        assert repr(bad_section) in warnings[0]
        assert str(proj) in warnings[0]

    @pytest.mark.core
    @pytest.mark.parametrize(
        "bad_mode",
        [
            "ID10",
            "id10\n",
            "id10 ",
            "id8",
            "",
            True,
            False,
            10,
        ],
    )
    def test_get_artifact_id_issuance_mode_warns_on_invalid_mode_and_falls_back(
        self, tmp_path: Path, bad_mode: Any
    ) -> None:
        proj = _write_project_json(
            tmp_path, {"schema_version": 2, "artifact_ids": {"issuance_mode": bad_mode}}
        )
        warnings: list[str] = []
        assert (
            cfg.get_artifact_id_issuance_mode(tmp_path, warn=warnings.append) == "id6"
        )
        assert len(warnings) == 1
        assert "artifact_ids.issuance_mode" in warnings[0]
        assert repr(bad_mode) in warnings[0]
        assert str(proj) in warnings[0]

    @pytest.mark.core
    def test_get_artifact_id_issuance_mode_default_warn_prints_to_stderr(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        _write_project_json(
            tmp_path, {"schema_version": 2, "artifact_ids": {"issuance_mode": "ID10"}}
        )
        assert cfg.get_artifact_id_issuance_mode(tmp_path) == "id6"
        captured = capsys.readouterr()
        assert captured.out == ""
        assert "artifact_ids.issuance_mode" in captured.err
        assert "'ID10'" in captured.err

    @pytest.mark.core
    def test_project_schema_round_trips_artifact_ids_and_absent_from_xdg_schema(
        self,
    ) -> None:
        raw = {
            "schema_version": 2,
            "preset": "private-target",
            "role": "target",
            "artifact_ids": {"issuance_mode": "id10"},
        }
        parsed = project_schema.parse_portable_policy(raw)
        assert parsed.artifact_ids == {"issuance_mode": "id10"}
        assert "artifact_ids" not in (parsed.unknown_fields or {})
        assert parsed.to_dict()["artifact_ids"] == {"issuance_mode": "id10"}

        # Deliberately absent from XDG user config schema.
        assert "artifact_ids" not in cfg.CONFIG_SCHEMA
        assert "artifact_ids.issuance_mode" not in cfg.CONFIG_SCHEMA
        assert "artifact_ids" not in cfg._ALLOWED_TOP_KEYS

    @pytest.mark.core
    def test_mnemonic_setid_cutover_registration_resolution_and_install_stamping(
        self, tmp_path: Path
    ) -> None:
        assert "mnemonic_setid" in cfg.KNOWN_FEATURE_CUTOVERS
        assert (
            cfg.resolve_cutover_date(tmp_path, "mnemonic_setid", compact=True) is None
        )

        proj = _write_project_json(tmp_path, {"schema_version": 2})
        stamped = cfg.sync_cutovers_on_install(
            tmp_path, install_timestamp="2026-12-05T10:00:00Z"
        )
        assert stamped["mnemonic_setid"] == "2026-12-05"
        assert (
            cfg.resolve_cutover_date(tmp_path, "mnemonic_setid", compact=True)
            == "20261205"
        )

        # Re-running install preserves the stamped boundary.
        cfg.sync_cutovers_on_install(tmp_path, install_timestamp="2026-12-20T10:00:00Z")
        saved = json.loads(proj.read_text(encoding="utf-8"))
        assert saved["cutovers"]["mnemonic_setid"] == "2026-12-05"

    def test_validate_setid_for_authoring_rejects_unstripped_id_shaped_and_repo_collisions(
        self, tmp_path: Path
    ) -> None:
        # Seed a real artifact in tmp_path so global_artifact_ids finds it.
        ctx = ameta.legacy_context(tmp_path)
        ameta.create(
            "abcdef",
            "spec",
            {"title": "Existing", "set": "existing-set", "status": "draft"},
            "# Existing\n",
            destination="specs/draft/20261204-existing-set-01-abcdef-existing.spec.md",
            project_context=ctx,
        )

        # None and "" pass through as unset.
        assert cfg.validate_setid_for_authoring(
            tmp_path, None, verb="aw specs new"
        ) == (
            None,
            None,
        )
        assert cfg.validate_setid_for_authoring(tmp_path, "", verb="aw specs new") == (
            None,
            None,
        )

        # Unstripped whitespace and trailing newline are refused.
        err_nl, _ = cfg.validate_setid_for_authoring(
            tmp_path, "artifact-ids\n", verb="aw specs new"
        )
        assert err_nl is not None
        err_ws, _ = cfg.validate_setid_for_authoring(
            tmp_path, "   ", verb="aw specs new"
        )
        assert err_ws is not None

        # ID10-shaped, own_id, forbidden_ids, and existing repo artifact IDs are refused.
        err_id10, _ = cfg.validate_setid_for_authoring(
            tmp_path, "43bim-tox82", verb="aw specs new"
        )
        assert err_id10 is not None
        err_repo, _ = cfg.validate_setid_for_authoring(
            tmp_path, "abcdef", verb="aw specs new"
        )
        assert err_repo is not None
        err_forbid, _ = cfg.validate_setid_for_authoring(
            tmp_path, "zztop1", verb="aw ipd scaffold", forbidden_ids={"zztop1"}
        )
        assert err_forbid is not None

        # Valid mnemonic succeeds; 15-24 warns; >24 refuses.
        assert cfg.validate_setid_for_authoring(
            tmp_path, "artifact-ids", verb="aw specs new"
        ) == (None, None)
        err_warn, warn_msg = cfg.validate_setid_for_authoring(
            tmp_path, "a" * 16, verb="aw specs new"
        )
        assert err_warn is None
        assert warn_msg is not None
        err_over, warn_over = cfg.validate_setid_for_authoring(
            tmp_path, "a" * 25, verb="aw specs new"
        )
        assert err_over is not None
        assert warn_over is None


# --------------------------------------------------------------------------------------
# E-03: Uniform id10 generation, cross-worktree lock, occupancy scan, and allocate_and_create
# --------------------------------------------------------------------------------------


class TestE03ArtifactIdAllocator:
    """Validate generate_id10, artifact_allocation_lock, allocate_artifact_id, allocate_and_create."""

    @pytest.mark.core
    def test_generate_id10_format_uniformity_and_injectable_rng(self) -> None:
        # Deterministic injectable RNG produces exact canonical ID10.
        rng = _rng_for_id10_sequence(["43bim-tox82"])
        assert core.generate_id10(set(), _rng=rng) == "43bim-tox82"

        # Real CSPRNG generates valid canonical ID10 values spanning all alphabets without 'l'.
        sample = [core.generate_id10(set()) for _ in range(400)]
        assert len(set(sample)) == 400
        seen_m = set()
        seen_n = set()
        seen_cu = set()
        seen_v = set()
        for tok in sample:
            assert core.is_valid_id10(tok)
            assert "l" not in tok
            assert tok[5] == "-"
            seen_m.add(tok[0])
            seen_n.add(tok[1])
            seen_cu.update((tok[2], tok[4], tok[6], tok[8]))
            seen_v.update((tok[3], tok[7]))
        assert seen_m == set(core.ID10_LEADING_DIGITS)
        assert seen_n == set(core.ID10_DIGITS)
        assert seen_v == set(core.ID10_VOWELS)
        assert seen_cu == set(core.ID10_CONSONANTS)

        with pytest.raises(ValueError):
            core.generate_id10(set(), max_attempts=0)

    @pytest.mark.core
    def test_forced_collision_against_terminal_and_archived_ids_and_exhaustion(
        self, tmp_path: Path
    ) -> None:
        _write_project_json(
            tmp_path, {"schema_version": 2, "artifact_ids": {"issuance_mode": "id10"}}
        )
        # Create a terminal executed plan and an archived plan on disk.
        exec_dir = tmp_path / ".aw" / "records" / "plans" / "executed"
        exec_dir.mkdir(parents=True, exist_ok=True)
        (exec_dir / "20261201-sample-01-43bim-tox82-done-plan.ipd.md").write_text(
            "---\nid: 43bim-tox82\nstatus: executed\n---\n# Done\n", encoding="utf-8"
        )

        arch_dir = tmp_path / ".aw" / "records" / "plans" / "archive" / "202611"
        arch_dir.mkdir(parents=True, exist_ok=True)
        (arch_dir / "20261115-sample-02-10pev-diw99-old-plan.ipd.md").write_text(
            "---\nid: 10pev-diw99\nstatus: executed\n---\n# Archived\n",
            encoding="utf-8",
        )

        # Allocator retries past both terminal and archived IDs.
        rng = _rng_for_id10_sequence(["43bim-tox82", "10pev-diw99", "22kam-fop77"])
        allocated = core.allocate_artifact_id(tmp_path, _rng=rng)
        assert allocated == "22kam-fop77"

        # Exhausting max_attempts raises ArtifactIdAllocationError.
        rng_exhaust = _rng_for_id10_sequence(["43bim-tox82", "10pev-diw99"])
        with pytest.raises(core.ArtifactIdAllocationError):
            core.allocate_artifact_id(tmp_path, _rng=rng_exhaust, max_attempts=2)

        # Invalid explicit mode raises ValueError.
        with pytest.raises(ValueError):
            core.allocate_artifact_id(tmp_path, mode="id8")

    def test_allocation_lock_timeout_and_hold_lock_false_no_self_deadlock(
        self, tmp_path: Path
    ) -> None:
        with (
            pytest.raises(ValueError),
            core.artifact_allocation_lock(tmp_path, timeout=-0.1),
        ):
            pass

        # Calling allocate_artifact_id(..., hold_lock=False) inside the non-re-entrant lock works.
        with core.artifact_allocation_lock(tmp_path, timeout=1.0):
            cid = core.allocate_artifact_id(
                tmp_path,
                mode="id10",
                _rng=_rng_for_id10_sequence(["43bim-tox82"]),
                hold_lock=False,
            )
            assert cid == "43bim-tox82"

            # Re-entering the lock while held times out with ArtifactIdAllocationError.
            with (
                pytest.raises(core.ArtifactIdAllocationError),
                core.artifact_allocation_lock(tmp_path, timeout=0.05),
            ):
                pass

    def test_concurrent_threads_sharing_lock_cannot_publish_same_id(
        self, tmp_path: Path
    ) -> None:
        _write_project_json(
            tmp_path, {"schema_version": 2, "artifact_ids": {"issuance_mode": "id10"}}
        )
        barrier = threading.Barrier(2)

        def _worker(fallback_id: str) -> str:
            rng = _rng_for_id10_sequence(["43bim-tox82", fallback_id])

            def _create(cid: str) -> str:
                # Brief sleep inside the lock to force contention between threads.
                time.sleep(0.03)
                ctx = ameta.legacy_context(tmp_path)
                ameta.create(
                    cid,
                    "spec",
                    {"title": f"Spec {cid}", "set": "conc-set", "status": "draft"},
                    f"# Spec {cid}\n",
                    destination=f"specs/draft/20261204-conc-set-01-{cid}-spec.spec.md",
                    project_context=ctx,
                )
                return cid

            barrier.wait(timeout=5.0)
            cid, _ = core.allocate_and_create(tmp_path, _create, _rng=rng, timeout=5.0)
            return cid

        with ThreadPoolExecutor(max_workers=2) as pool:
            f1 = pool.submit(_worker, "10pev-diw99")
            f2 = pool.submit(_worker, "22kam-fop77")
            results = [f1.result(timeout=10.0), f2.result(timeout=10.0)]

        assert len(results) == 2
        assert len(set(results)) == 2
        assert "43bim-tox82" in results
        # Both artifacts exist on disk with matching meta logs.
        meta_dir = tmp_path / ".aw" / "records" / "meta"
        for cid in results:
            assert (meta_dir / f"{cid}.jsonl").is_file()

    def test_linked_git_worktrees_with_stale_index_db_share_lock_and_avoid_duplicate(
        self, tmp_path: Path
    ) -> None:
        main_wt = tmp_path / "main-repo"
        main_wt.mkdir()
        _init_git_repo(main_wt)
        _write_project_json(
            main_wt, {"schema_version": 2, "artifact_ids": {"issuance_mode": "id10"}}
        )
        # Seed one committed baseline artifact and materialize index.db so it exists (and goes stale).
        ameta.create(
            "99mu2h",
            "spec",
            {"title": "Baseline", "set": "base-set", "status": "draft"},
            "# Baseline\n",
            destination="specs/draft/20261204-base-set-01-99mu2h-baseline.spec.md",
            project_context=ameta.legacy_context(main_wt),
        )
        subprocess.run(["git", "-C", str(main_wt), "add", ".aw"], check=True)
        subprocess.run(
            ["git", "-C", str(main_wt), "commit", "-m", "baseline"],
            check=True,
            capture_output=True,
        )

        # Add a linked worktree on a separate branch.
        linked_wt = tmp_path / "linked-wt"
        subprocess.run(
            [
                "git",
                "-C",
                str(main_wt),
                "worktree",
                "add",
                "-b",
                "lane-a",
                str(linked_wt),
                "HEAD",
            ],
            check=True,
            capture_output=True,
        )

        # Materialize index.db in BOTH worktrees before concurrent allocation.
        ameta.query(project_context=ameta.legacy_context(main_wt))
        ameta.query(project_context=ameta.legacy_context(linked_wt))
        assert (main_wt / ".aw" / "state" / "index.db").is_file()
        assert (linked_wt / ".aw" / "state" / "index.db").is_file()

        # Both worktrees resolve to the exact same checkout control root.
        assert (
            ipd_lifecycle.checkout_control_root(main_wt).resolve()
            == ipd_lifecycle.checkout_control_root(linked_wt).resolve()
        )

        barrier = threading.Barrier(2)

        def _wt_writer(wt_root: Path, fallback_id: str) -> str:
            rng = _rng_for_id10_sequence(["43bim-tox82", fallback_id])

            def _create(cid: str) -> Path:
                time.sleep(0.04)
                # Write meta/<cid>.jsonl and file directly without refreshing index.db,
                # leaving index.db stale on disk while the sibling worktree scans.
                rec_meta = wt_root / ".aw" / "records" / "meta"
                rec_meta.mkdir(parents=True, exist_ok=True)
                log_path = rec_meta / f"{cid}.jsonl"
                if log_path.exists():
                    raise FileExistsError(str(log_path))
                log_path.write_text(
                    json.dumps({"op": "create", "seq": 1, "fields": {"id": cid}})
                    + "\n",
                    encoding="utf-8",
                )
                return log_path

            barrier.wait(timeout=5.0)
            cid, _ = core.allocate_and_create(wt_root, _create, _rng=rng, timeout=5.0)
            return cid

        with ThreadPoolExecutor(max_workers=2) as pool:
            f_main = pool.submit(_wt_writer, main_wt, "10pev-diw99")
            f_linked = pool.submit(_wt_writer, linked_wt, "22kam-fop77")
            allocated = [f_main.result(timeout=15.0), f_linked.result(timeout=15.0)]

        assert len(allocated) == 2
        assert len(set(allocated)) == 2
        assert "43bim-tox82" in allocated

    @pytest.mark.core
    def test_allocate_and_create_retries_collisions_and_propagates_non_collisions(
        self, tmp_path: Path
    ) -> None:
        # Retry on FileExistsError and on optimistic concurrency failure ValueError.
        seen: list[str] = []
        rng = _rng_for_id10_sequence(["43bim-tox82", "10pev-diw99", "22kam-fop77"])

        def _create_with_collisions(cid: str) -> str:
            seen.append(cid)
            if len(seen) == 1:
                raise FileExistsError(f"already exists: {cid}")
            if len(seen) == 2:
                raise ValueError(
                    "optimistic concurrency failure: expected seq 0, log is at 1"
                )
            return f"created:{cid}"

        cid, result = core.allocate_and_create(
            tmp_path, _create_with_collisions, mode="id10", _rng=rng, max_attempts=5
        )
        assert seen == ["43bim-tox82", "10pev-diw99", "22kam-fop77"]
        assert cid == "22kam-fop77"
        assert result == "created:22kam-fop77"

        # Non-collision ValueError propagates immediately without retrying.
        non_collision_calls: list[str] = []
        rng2 = _rng_for_id10_sequence(["43bim-tox82", "10pev-diw99"])

        def _create_bad_value(cid: str) -> None:
            non_collision_calls.append(cid)
            raise ValueError("invalid status field")

        with pytest.raises(ValueError, match="invalid status field"):
            core.allocate_and_create(
                tmp_path, _create_bad_value, mode="id10", _rng=rng2, max_attempts=5
            )
        assert non_collision_calls == ["43bim-tox82"]

        # Exhausting max_attempts on collisions raises ArtifactIdAllocationError
        # without mutating existing records.
        existing_meta = tmp_path / ".aw" / "records" / "meta"
        existing_meta.mkdir(parents=True, exist_ok=True)
        sentinel = existing_meta / "99mu2h.jsonl"
        sentinel.write_text('{"op":"create","seq":1}\n', encoding="utf-8")
        before_bytes = sentinel.read_bytes()

        rng3 = _rng_for_id10_sequence(["43bim-tox82", "10pev-diw99"])
        with pytest.raises(core.ArtifactIdAllocationError):
            core.allocate_and_create(
                tmp_path,
                lambda cid: (_ for _ in ()).throw(FileExistsError(cid)),
                mode="id10",
                _rng=rng3,
                max_attempts=2,
            )
        assert sentinel.read_bytes() == before_bytes

        # Invalid mode or max_attempts < 1 raises ValueError.
        with pytest.raises(ValueError):
            core.allocate_and_create(tmp_path, lambda cid: cid, mode="bad")
        with pytest.raises(ValueError):
            core.allocate_and_create(tmp_path, lambda cid: cid, max_attempts=0)

    def test_dry_run_and_interrupted_creation_leave_no_files_or_reservations(
        self, tmp_path: Path
    ) -> None:
        _write_project_json(
            tmp_path, {"schema_version": 2, "artifact_ids": {"issuance_mode": "id10"}}
        )
        invoked = False

        def _should_not_run(cid: str) -> str:
            nonlocal invoked
            invoked = True
            return cid

        cid, res = core.allocate_and_create(
            tmp_path,
            _should_not_run,
            _rng=_rng_for_id10_sequence(["43bim-tox82"]),
            dry_run=True,
        )
        assert cid == "43bim-tox82"
        assert res is None
        assert invoked is False
        # Zero lock files or records created on dry-run.
        lock_file = (
            ipd_lifecycle.checkout_control_root(tmp_path)
            / "state"
            / "runtime"
            / "locks"
            / "artifact_id_alloc.lock"
        )
        assert not lock_file.exists()
        assert not (tmp_path / ".aw" / "records").exists()

        # Interrupted creation propagates cleanly, releases lock, leaves zero records or reservations.
        def _interrupted(candidate: str) -> None:
            raise KeyboardInterrupt("simulated pre-commit abort")

        with pytest.raises(KeyboardInterrupt):
            core.allocate_and_create(
                tmp_path,
                _interrupted,
                _rng=_rng_for_id10_sequence(["43bim-tox82"]),
                dry_run=False,
            )

        # No record or reservation file was created, and the lock was released cleanly.
        assert not (tmp_path / ".aw" / "records").exists()
        with core.artifact_allocation_lock(tmp_path, timeout=0.1):
            pass

        # Default id6 mode also works cleanly through allocate_and_create.
        _write_project_json(tmp_path, {"schema_version": 2})
        cid6, out6 = core.allocate_and_create(
            tmp_path,
            lambda c: f"ok:{c}",
            _rng=_rng_for_id6_sequence(["abc123"]),
            dry_run=False,
        )
        assert cid6 == "abc123"
        assert out6 == "ok:abc123"
