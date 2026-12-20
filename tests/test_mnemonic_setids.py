"""Core behavioral tests for mnemonic set ID rules and lock-guarded allocation across specs, backlog, and IPD scaffold creators (spec 76yeh-wib20 R2.1-R2.5, R3.1-R3.5, R4.2, AC-4, AC-5; IPD 51sup-roz29)."""

from __future__ import annotations

import io
import json
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

import pytest

from agent_workflows import artifact_core as core
from agent_workflows import artifact_meta as meta
from agent_workflows import artifact_naming as naming
from agent_workflows import cli
from tests.record_builder import RecordBuilder


def _init_repo(base: Path, *, issuance_mode: str = "id6") -> Path:
    """Create a fast in-process repository fixture with optional issuance_mode config."""
    repo = base / f"repo_{issuance_mode}"
    for rel in (
        ".aw/config",
        ".aw/records/specs/draft",
        ".aw/records/backlog/open",
        ".aw/records/plans/pending",
    ):
        (repo / rel).mkdir(parents=True, exist_ok=True)
    cfg = {"metadata_schema": 2}
    if issuance_mode != "id6":
        cfg["artifact_ids"] = {"issuance_mode": issuance_mode}
    (repo / ".aw" / "config" / "project.json").write_text(
        json.dumps(cfg) + "\n", encoding="utf-8"
    )
    return repo


def _run_cli(repo: Path, argv: list[str]) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        try:
            rc = cli.main(argv + ["--dir", str(repo)])
        except SystemExit as exc:
            rc = int(exc.code or 0)
    return rc, out.getvalue(), err.getvalue()


def _all_record_files(repo: Path) -> list[Path]:
    records_dir = repo / ".aw" / "records"
    return sorted(p for p in records_dir.rglob("*") if p.is_file())


def _lock_files(repo: Path) -> list[Path]:
    locks_dir = repo / ".aw" / "state" / "runtime" / "locks"
    if not locks_dir.exists():
        return []
    return sorted(p for p in locks_dir.rglob("*") if p.is_file())


def _check_id_format(artifact_id: str, mode: str) -> None:
    if mode == "id10":
        assert core.is_valid_id10(artifact_id), f"expected id10, got {artifact_id!r}"
    else:
        assert core.is_valid_id6(artifact_id), f"expected id6, got {artifact_id!r}"


class TestSpecsNewMnemonicAndAllocator:
    """aw specs new: mnemonic set IDs, --set flag, digit-leading titles, and id6/id10 issuance."""

    @pytest.mark.parametrize("mode", ["id6", "id10"])
    def test_specs_new_derived_and_explicit_set(
        self, tmp_path: Path, mode: str
    ) -> None:
        repo = _init_repo(tmp_path, issuance_mode=mode)

        # Derived mnemonic from --slug/--title
        rc, out, err = _run_cli(
            repo,
            [
                "specs",
                "new",
                "--title",
                "Payment Gateway Contract",
                "--slug",
                "payment-gateway",
                "--date",
                "2026-12-04",
                "--apply",
            ],
        )
        assert rc == 0, f"stdout={out} stderr={err}"
        files = sorted((repo / ".aw/records/specs/draft").glob("*.spec.md"))
        assert len(files) == 1
        parsed = naming.parse_clustered(files[0].name)
        assert parsed is not None
        assert parsed["set"] == "payment"
        _check_id_format(parsed["id6"], mode)
        assert parsed["set"] != parsed["id6"]
        st = meta.read(parsed["id6"], project_context=meta.legacy_context(repo))
        assert st.set_id == "payment"

        # Explicit --set <mnemonic>
        rc2, out2, err2 = _run_cli(
            repo,
            [
                "specs",
                "new",
                "--title",
                "Another Spec",
                "--slug",
                "another-spec",
                "--set",
                "billing",
                "--date",
                "2026-12-04",
                "--apply",
            ],
        )
        assert rc2 == 0, f"stdout={out2} stderr={err2}"
        explicit_files = sorted(
            (repo / ".aw/records/specs/draft").glob("20261204-billing-01-*.spec.md")
        )
        assert len(explicit_files) == 1
        parsed2 = naming.parse_clustered(explicit_files[0].name)
        assert parsed2 is not None
        assert parsed2["set"] == "billing"
        _check_id_format(parsed2["id6"], mode)
        st2 = meta.read(parsed2["id6"], project_context=meta.legacy_context(repo))
        assert st2.set_id == "billing"

    @pytest.mark.parametrize(
        ("title", "expected_set"),
        [
            ("2026 Migration Plan", "migration-plan"),
            ("20260101", "spec"),
        ],
    )
    def test_specs_new_digit_leading_titles_derive_letter_first_set(
        self, tmp_path: Path, title: str, expected_set: str
    ) -> None:
        repo = _init_repo(tmp_path, issuance_mode="id10")
        rc, out, err = _run_cli(
            repo,
            ["specs", "new", "--title", title, "--date", "2026-12-04", "--apply"],
        )
        assert rc == 0, f"stdout={out} stderr={err}"
        files = sorted((repo / ".aw/records/specs/draft").glob("*.spec.md"))
        assert len(files) == 1
        parsed = naming.parse_clustered(files[0].name)
        assert parsed is not None
        assert parsed["set"] == expected_set
        assert naming.is_valid_mnemonic_set_id(parsed["set"])
        assert core.is_valid_id10(parsed["id6"])


class TestBacklogNewMnemonicAndAllocator:
    """aw backlog new: mnemonic set IDs, digit-leading summaries, and id6/id10 issuance."""

    @pytest.mark.parametrize("mode", ["id6", "id10"])
    def test_backlog_new_derived_and_explicit_set(
        self, tmp_path: Path, mode: str
    ) -> None:
        repo = _init_repo(tmp_path, issuance_mode=mode)

        # Derived mnemonic when --set is omitted
        rc, out, err = _run_cli(
            repo,
            [
                "backlog",
                "new",
                "--summary",
                "Fix cache invalidation race",
                "--priority",
                "high",
                "--work-kind",
                "bug",
                "--apply",
            ],
        )
        assert rc == 0, f"stdout={out} stderr={err}"
        files = sorted((repo / ".aw/records/backlog/open").glob("*.backlog.md"))
        assert len(files) == 1
        parsed = naming.parse_clustered(files[0].name)
        assert parsed is not None
        assert parsed["set"] == "fix-cache"
        _check_id_format(parsed["id6"], mode)
        assert parsed["set"] != parsed["id6"]
        st = meta.read(parsed["id6"], project_context=meta.legacy_context(repo))
        assert st.set_id == "fix-cache"

        # Explicit --set <mnemonic>
        rc2, out2, err2 = _run_cli(
            repo,
            [
                "backlog",
                "new",
                "--summary",
                "Second backlog task",
                "--set",
                "cache-ops",
                "--priority",
                "medium",
                "--work-kind",
                "chore",
                "--apply",
            ],
        )
        assert rc2 == 0, f"stdout={out2} stderr={err2}"
        explicit_files = sorted(
            (repo / ".aw/records/backlog/open").glob("*-cache-ops-01-*.backlog.md")
        )
        assert len(explicit_files) == 1
        parsed2 = naming.parse_clustered(explicit_files[0].name)
        assert parsed2 is not None
        assert parsed2["set"] == "cache-ops"
        _check_id_format(parsed2["id6"], mode)
        st2 = meta.read(parsed2["id6"], project_context=meta.legacy_context(repo))
        assert st2.set_id == "cache-ops"

    @pytest.mark.parametrize(
        ("summary", "expected_set"),
        [
            ("2026-01 Fix login flow", "fix-login-flow"),
            ("12345", "item"),
        ],
    )
    def test_backlog_new_digit_leading_summaries_derive_letter_first_set(
        self, tmp_path: Path, summary: str, expected_set: str
    ) -> None:
        repo = _init_repo(tmp_path, issuance_mode="id10")
        rc, out, err = _run_cli(
            repo,
            [
                "backlog",
                "new",
                "--summary",
                summary,
                "--priority",
                "low",
                "--work-kind",
                "chore",
                "--apply",
            ],
        )
        assert rc == 0, f"stdout={out} stderr={err}"
        files = sorted((repo / ".aw/records/backlog/open").glob("*.backlog.md"))
        assert len(files) == 1
        parsed = naming.parse_clustered(files[0].name)
        assert parsed is not None
        assert parsed["set"] == expected_set
        assert naming.is_valid_mnemonic_set_id(parsed["set"])
        assert core.is_valid_id10(parsed["id6"])


class TestIpdScaffoldMnemonicAndAllocator:
    """aw ipd scaffold: all three path/mint branches, --from-backlog, and id6/id10 issuance."""

    @pytest.mark.parametrize("mode", ["id6", "id10"])
    def test_scaffold_omitted_path_and_legacy_name_branches(
        self, tmp_path: Path, mode: str
    ) -> None:
        repo = _init_repo(tmp_path, issuance_mode=mode)

        # Branch (3): omitted --path
        rc, out, err = _run_cli(
            repo,
            [
                "ipd",
                "scaffold",
                "--kind",
                "child",
                "--title",
                "Clustered Plan",
                "--set",
                "auth-flow",
                "--order",
                "1",
                "--author",
                "tester",
                "--priority",
                "medium",
                "--work-kind",
                "feature",
                "--apply",
            ],
        )
        assert rc == 0, f"stdout={out} stderr={err}"
        clustered = sorted(
            (repo / ".aw/records/plans/pending").glob("*-auth-flow-01-*.ipd.md")
        )
        assert len(clustered) == 1
        parsed = naming.parse_clustered(clustered[0].name)
        assert parsed is not None
        _check_id_format(parsed["id6"], mode)
        st = meta.read(parsed["id6"], project_context=meta.legacy_context(repo))
        assert st.set_id == "auth-flow"

        # Branch (2): explicit non-clustered --path --legacy-name
        legacy_path = repo / ".aw/records/plans/pending/legacy-plan.md"
        rc2, out2, err2 = _run_cli(
            repo,
            [
                "ipd",
                "scaffold",
                "--kind",
                "child",
                "--title",
                "Legacy Named Plan",
                "--path",
                str(legacy_path),
                "--legacy-name",
                "--set",
                "legacy-set",
                "--order",
                "2",
                "--author",
                "tester",
                "--priority",
                "low",
                "--work-kind",
                "chore",
                "--apply",
            ],
        )
        assert rc2 == 0, f"stdout={out2} stderr={err2}"
        assert legacy_path.exists()
        legacy_id = meta.read_mirror_id6(legacy_path.read_text(encoding="utf-8"))
        assert legacy_id is not None
        _check_id_format(legacy_id, mode)
        st2 = meta.read(legacy_id, project_context=meta.legacy_context(repo))
        assert st2.set_id == "legacy-set"

    @pytest.mark.core
    @pytest.mark.parametrize(
        ("explicit_id", "filename"),
        [
            ("ab12cd", "20261204-demo-01-ab12cd-explicit-id6.ipd.md"),
            ("43bim-tox82", "20261204-demo-01-43bim-tox82-explicit-id10.ipd.md"),
        ],
    )
    def test_scaffold_explicit_clustered_path_does_not_allocate_and_refuses_own_id_set(
        self, tmp_path: Path, explicit_id: str, filename: str
    ) -> None:
        repo = _init_repo(tmp_path, issuance_mode="id10")
        target = repo / ".aw/records/plans/pending" / filename

        # Branch (1) with valid mnemonic --set must NOT invoke allocate_and_create
        with patch(
            "agent_workflows.ipd_authoring._core.allocate_and_create",
            side_effect=AssertionError("allocate_and_create must not be called"),
        ):
            rc, out, err = _run_cli(
                repo,
                [
                    "ipd",
                    "scaffold",
                    "--kind",
                    "child",
                    "--title",
                    "Explicit Clustered Plan",
                    "--path",
                    str(target),
                    "--set",
                    "demo",
                    "--order",
                    "1",
                    "--author",
                    "tester",
                    "--priority",
                    "high",
                    "--work-kind",
                    "feature",
                    "--apply",
                ],
            )
        assert rc == 0, f"stdout={out} stderr={err}"
        assert target.exists()
        assert meta.read_mirror_id6(target.read_text(encoding="utf-8")) == explicit_id

        # Explicit clustered --path with --set == plan_id must be refused at exit 2
        bad_target = (
            repo
            / ".aw/records/plans/pending"
            / "20261204-abcdef-01-abcdef-own-id.ipd.md"
        )
        rc_bad, out_bad, err_bad = _run_cli(
            repo,
            [
                "ipd",
                "scaffold",
                "--kind",
                "child",
                "--title",
                "Own Id Set Refusal",
                "--path",
                str(bad_target),
                "--set",
                "abcdef",
                "--order",
                "1",
                "--author",
                "tester",
                "--priority",
                "high",
                "--work-kind",
                "feature",
                "--apply",
            ],
        )
        assert rc_bad == 2, f"stdout={out_bad} stderr={err_bad}"
        assert not bad_target.exists()

    @pytest.mark.parametrize("mode", ["id6", "id10"])
    def test_scaffold_from_backlog_refuses_backlog_id_as_set_and_succeeds_with_mnemonic(
        self, tmp_path: Path, mode: str
    ) -> None:
        repo = _init_repo(tmp_path, issuance_mode=mode)
        bk_id = "bkitem" if mode == "id6" else "43bim-tox82"
        RecordBuilder(repo).backlog(
            id6=bk_id,
            set="intake",
            order=1,
            status="open",
            priority="high",
            work_kind="bug",
            summary="Graduating backlog item",
        )

        # Refuses copying the backlog item's artifact ID as the plan's --set
        rc_bad, out_bad, err_bad = _run_cli(
            repo,
            [
                "ipd",
                "scaffold",
                "--kind",
                "child",
                "--title",
                "Graduated Plan",
                "--set",
                bk_id,
                "--order",
                "1",
                "--author",
                "tester",
                "--from-backlog",
                bk_id,
                "--apply",
            ],
        )
        assert rc_bad == 2, f"stdout={out_bad} stderr={err_bad}"
        assert list((repo / ".aw/records/plans/pending").glob("*.md")) == []

        # Succeeds with a valid mnemonic --set and allocates according to mode
        rc_ok, out_ok, err_ok = _run_cli(
            repo,
            [
                "ipd",
                "scaffold",
                "--kind",
                "child",
                "--title",
                "Graduated Plan",
                "--set",
                "grad-work",
                "--order",
                "1",
                "--author",
                "tester",
                "--from-backlog",
                bk_id,
                "--apply",
            ],
        )
        assert rc_ok == 0, f"stdout={out_ok} stderr={err_ok}"
        plans = sorted((repo / ".aw/records/plans/pending").glob("*.ipd.md"))
        assert len(plans) == 1
        parsed = naming.parse_clustered(plans[0].name)
        assert parsed is not None
        assert parsed["set"] == "grad-work"
        _check_id_format(parsed["id6"], mode)
        st = meta.read(parsed["id6"], project_context=meta.legacy_context(repo))
        assert st.fields["from_backlog"] == bk_id
        assert st.fields["priority"] == "high"
        assert st.fields["work_kind"] == "bug"


class TestSetIdRefusalsAndWarnings:
    """Invalid/ID-shaped/colliding --set refusals and 15-24 char stderr warnings across all 3 creators."""

    @pytest.mark.parametrize(
        "bad_set",
        [
            "43bim-tox82",
            "abcdef",  # seeded as an existing repository artifact ID
            "MySet",
            "1abc",
            "2026-set",
            "a" * 25,
            "demo\n",
            " demo",
            "demo ",
            "   ",
        ],
    )
    def test_invalid_set_refused_across_all_three_creators(
        self, tmp_path: Path, bad_set: str
    ) -> None:
        repo = _init_repo(tmp_path, issuance_mode="id6")
        # Seed an existing 6-letter artifact ID to verify existing-repo-ID refusal
        RecordBuilder(repo).spec(
            id6="abcdef",
            set="existing-set",
            order=1,
            status="draft",
            title="Existing Spec",
            slug="existing-spec",
        )
        before_files = _all_record_files(repo)

        # 1. aw specs new
        rc_s, out_s, err_s = _run_cli(
            repo,
            [
                "specs",
                "new",
                "--title",
                "Bad Set Spec",
                "--set",
                bad_set,
                "--apply",
            ],
        )
        assert rc_s == 2, f"specs bad_set={bad_set!r}: out={out_s} err={err_s}"

        # 2. aw backlog new
        rc_b, out_b, err_b = _run_cli(
            repo,
            [
                "backlog",
                "new",
                "--summary",
                "Bad Set Backlog",
                "--priority",
                "low",
                "--work-kind",
                "chore",
                "--set",
                bad_set,
                "--apply",
            ],
        )
        assert rc_b == 2, f"backlog bad_set={bad_set!r}: out={out_b} err={err_b}"

        # 3. aw ipd scaffold
        rc_p, out_p, err_p = _run_cli(
            repo,
            [
                "ipd",
                "scaffold",
                "--kind",
                "child",
                "--title",
                "Bad Set Plan",
                "--set",
                bad_set,
                "--order",
                "1",
                "--author",
                "tester",
                "--priority",
                "low",
                "--work-kind",
                "chore",
                "--apply",
            ],
        )
        assert rc_p == 2, f"scaffold bad_set={bad_set!r}: out={out_p} err={err_p}"

        assert _all_record_files(repo) == before_files
        assert _lock_files(repo) == []

    @pytest.mark.parametrize("flag", ["--agent", "--json"])
    def test_15_to_24_char_set_warns_to_stderr_and_keeps_structured_stdout_valid_json(
        self, tmp_path: Path, flag: str
    ) -> None:
        repo = _init_repo(tmp_path, issuance_mode="id6")
        warn_set = "long-mnemonic-set"  # 17 chars (in 15..24)

        # 1. aw specs new
        rc_s, out_s, err_s = _run_cli(
            repo,
            [
                "specs",
                "new",
                "--title",
                "Warn Spec",
                "--set",
                warn_set,
                flag,
                "--apply",
            ],
        )
        assert rc_s == 0, f"out={out_s} err={err_s}"
        assert "note:" in err_s
        parsed_s = json.loads(out_s.strip())
        assert isinstance(parsed_s, dict)

        # 2. aw backlog new
        rc_b, out_b, err_b = _run_cli(
            repo,
            [
                "backlog",
                "new",
                "--summary",
                "Warn Backlog",
                "--priority",
                "medium",
                "--work-kind",
                "chore",
                "--set",
                warn_set,
                flag,
                "--apply",
            ],
        )
        assert rc_b == 0, f"out={out_b} err={err_b}"
        assert "note:" in err_b
        parsed_b = json.loads(out_b.strip())
        assert isinstance(parsed_b, dict)

        # 3. aw ipd scaffold
        rc_p, out_p, err_p = _run_cli(
            repo,
            [
                "ipd",
                "scaffold",
                "--kind",
                "child",
                "--title",
                "Warn Plan",
                "--set",
                warn_set,
                "--order",
                "1",
                "--author",
                "tester",
                "--priority",
                "medium",
                "--work-kind",
                "chore",
                flag,
                "--apply",
            ],
        )
        assert rc_p == 0, f"out={out_p} err={err_p}"
        assert "note:" in err_p
        parsed_p = json.loads(out_p.strip())
        assert isinstance(parsed_p, dict)


class TestId6CollisionAvoidance:
    """In id6 mode, derived and explicit set IDs never equal the allocated artifact ID."""

    def test_derived_set_disambiguates_when_allocated_id6_matches_title(
        self, tmp_path: Path
    ) -> None:
        repo = _init_repo(tmp_path, issuance_mode="id6")
        orig_aac = core.allocate_and_create

        # Specs: force allocated_id == "myitem" while title/slug == "myitem"
        seq_spec = iter("myitem")

        def _spec_aac(repo_root, create_fn, **kwargs):
            return orig_aac(
                repo_root, create_fn, _rng=lambda _a: next(seq_spec), **kwargs
            )

        with patch(
            "agent_workflows.specs.core.allocate_and_create", side_effect=_spec_aac
        ):
            rc, out, err = _run_cli(
                repo,
                [
                    "specs",
                    "new",
                    "--title",
                    "Myitem",
                    "--slug",
                    "myitem",
                    "--apply",
                ],
            )
        assert rc == 0, f"out={out} err={err}"
        st_spec = meta.read("myitem", project_context=meta.legacy_context(repo))
        assert st_spec.set_id == "myitem-1"
        assert st_spec.set_id != st_spec.id6

        # Backlog: force allocated_id == "bktask" while summary/slug == "bktask"
        seq_bk = iter("bktask")

        def _bk_aac(repo_root, create_fn, **kwargs):
            return orig_aac(
                repo_root, create_fn, _rng=lambda _a: next(seq_bk), **kwargs
            )

        with patch(
            "agent_workflows.backlog.core.allocate_and_create", side_effect=_bk_aac
        ):
            rc2, out2, err2 = _run_cli(
                repo,
                [
                    "backlog",
                    "new",
                    "--summary",
                    "Bktask",
                    "--slug",
                    "bktask",
                    "--priority",
                    "low",
                    "--work-kind",
                    "chore",
                    "--apply",
                ],
            )
        assert rc2 == 0, f"out={out2} err={err2}"
        st_bk = meta.read("bktask", project_context=meta.legacy_context(repo))
        assert st_bk.set_id == "bktask-1"
        assert st_bk.set_id != st_bk.id6

    def test_explicit_set_never_collides_with_allocated_id6(
        self, tmp_path: Path
    ) -> None:
        repo = _init_repo(tmp_path, issuance_mode="id6")
        orig_aac = core.allocate_and_create

        # 1. specs new: RNG yields "abcdef" (same as --set), then "sp1111"
        seq_s = iter("abcdefsp1111")
        with patch(
            "agent_workflows.specs.core.allocate_and_create",
            side_effect=lambda r, fn, **kw: orig_aac(
                r, fn, _rng=lambda _a: next(seq_s), **kw
            ),
        ):
            rc, out, err = _run_cli(
                repo,
                [
                    "specs",
                    "new",
                    "--title",
                    "Explicit Set Spec",
                    "--set",
                    "abcdef",
                    "--apply",
                ],
            )
        assert rc == 0, f"out={out} err={err}"
        st_s = meta.read("sp1111", project_context=meta.legacy_context(repo))
        assert st_s.set_id == "abcdef"
        assert st_s.id6 == "sp1111"

        # 2. backlog new: RNG yields "ghijkl" (same as --set), then "bk2222"
        seq_b = iter("ghijklbk2222")
        with patch(
            "agent_workflows.backlog.core.allocate_and_create",
            side_effect=lambda r, fn, **kw: orig_aac(
                r, fn, _rng=lambda _a: next(seq_b), **kw
            ),
        ):
            rc2, out2, err2 = _run_cli(
                repo,
                [
                    "backlog",
                    "new",
                    "--summary",
                    "Explicit Set Backlog",
                    "--set",
                    "ghijkl",
                    "--priority",
                    "low",
                    "--work-kind",
                    "chore",
                    "--apply",
                ],
            )
        assert rc2 == 0, f"out={out2} err={err2}"
        st_b = meta.read("bk2222", project_context=meta.legacy_context(repo))
        assert st_b.set_id == "ghijkl"
        assert st_b.id6 == "bk2222"

        # 3. ipd scaffold: RNG yields "mnopqr" (same as --set), then "ip3333"
        seq_p = iter("mnopqrip3333")
        with patch(
            "agent_workflows.ipd_authoring._core.allocate_and_create",
            side_effect=lambda r, fn, **kw: orig_aac(
                r, fn, _rng=lambda _a: next(seq_p), **kw
            ),
        ):
            rc3, out3, err3 = _run_cli(
                repo,
                [
                    "ipd",
                    "scaffold",
                    "--kind",
                    "child",
                    "--title",
                    "Explicit Set Plan",
                    "--set",
                    "mnopqr",
                    "--order",
                    "1",
                    "--author",
                    "tester",
                    "--priority",
                    "low",
                    "--work-kind",
                    "chore",
                    "--apply",
                ],
            )
        assert rc3 == 0, f"out={out3} err={err3}"
        st_p = meta.read("ip3333", project_context=meta.legacy_context(repo))
        assert st_p.set_id == "mnopqr"
        assert st_p.id6 == "ip3333"


class TestAllocationErrorAndDryRunSafety:
    """ArtifactIdAllocationError handling and lock-free zero-write dry-run safety."""

    @pytest.mark.core
    @pytest.mark.parametrize("mode_flag", [None, "--agent", "--json"])
    def test_allocation_error_exits_2_cleanly_with_zero_files_written(
        self, tmp_path: Path, mode_flag: str | None
    ) -> None:
        repo = _init_repo(tmp_path, issuance_mode="id10")
        extra = [mode_flag] if mode_flag else []
        alloc_exc = core.ArtifactIdAllocationError("simulated lock timeout")

        # 1. aw specs new
        with patch(
            "agent_workflows.specs.core.allocate_and_create", side_effect=alloc_exc
        ):
            rc_s, out_s, err_s = _run_cli(
                repo,
                ["specs", "new", "--title", "Alloc Fail Spec", "--apply"] + extra,
            )
        assert rc_s == 2
        if mode_flag:
            rec_s = json.loads(out_s.strip())
            assert (
                rec_s.get("outcome") == "cannot-run"
                or rec_s.get("status") == "cannot-run"
            )
        else:
            assert "simulated lock timeout" in err_s

        # 2. aw backlog new
        with patch(
            "agent_workflows.backlog.core.allocate_and_create", side_effect=alloc_exc
        ):
            rc_b, out_b, err_b = _run_cli(
                repo,
                [
                    "backlog",
                    "new",
                    "--summary",
                    "Alloc Fail Backlog",
                    "--priority",
                    "high",
                    "--work-kind",
                    "bug",
                    "--apply",
                ]
                + extra,
            )
        assert rc_b == 2
        if mode_flag:
            rec_b = json.loads(out_b.strip())
            assert (
                rec_b.get("outcome") == "cannot-run"
                or rec_b.get("status") == "cannot-run"
            )
        else:
            assert "simulated lock timeout" in err_b

        # 3. aw ipd scaffold (omitted --path and --legacy-name)
        with patch(
            "agent_workflows.ipd_authoring._core.allocate_and_create",
            side_effect=alloc_exc,
        ):
            rc_p, out_p, _err_p = _run_cli(
                repo,
                [
                    "ipd",
                    "scaffold",
                    "--kind",
                    "child",
                    "--title",
                    "Alloc Fail Plan",
                    "--set",
                    "demo",
                    "--order",
                    "1",
                    "--author",
                    "tester",
                    "--priority",
                    "high",
                    "--work-kind",
                    "bug",
                    "--apply",
                ]
                + extra,
            )
            legacy_target = repo / ".aw/records/plans/pending/fail-legacy.md"
            rc_pl, out_pl, _err_pl = _run_cli(
                repo,
                [
                    "ipd",
                    "scaffold",
                    "--kind",
                    "child",
                    "--title",
                    "Alloc Fail Legacy Plan",
                    "--path",
                    str(legacy_target),
                    "--legacy-name",
                    "--set",
                    "demo",
                    "--order",
                    "1",
                    "--author",
                    "tester",
                    "--priority",
                    "high",
                    "--work-kind",
                    "bug",
                    "--apply",
                ]
                + extra,
            )
        assert rc_p == 2
        assert rc_pl == 2
        if mode_flag:
            for raw_out in (out_p, out_pl):
                rec = json.loads(raw_out.strip())
                assert (
                    rec.get("outcome") == "cannot-run"
                    or rec.get("status") == "cannot-run"
                )
        else:
            assert "simulated lock timeout" in out_p
            assert "simulated lock timeout" in out_pl

        assert _all_record_files(repo) == []

    @pytest.mark.parametrize("mode", ["id6", "id10"])
    def test_dry_run_writes_zero_files_zero_locks_and_claims_zero_ids(
        self, tmp_path: Path, mode: str
    ) -> None:
        repo = _init_repo(tmp_path, issuance_mode=mode)

        rc_s, out_s, err_s = _run_cli(
            repo,
            ["specs", "new", "--title", "Dry Run Spec", "--date", "2026-12-04"],
        )
        assert rc_s == 0, f"out={out_s} err={err_s}"
        assert "would write" in out_s

        rc_b, out_b, err_b = _run_cli(
            repo,
            [
                "backlog",
                "new",
                "--summary",
                "Dry Run Backlog",
                "--priority",
                "low",
                "--work-kind",
                "chore",
            ],
        )
        assert rc_b == 0, f"out={out_b} err={err_b}"
        assert "would write" in out_b

        rc_p, out_p, err_p = _run_cli(
            repo,
            [
                "ipd",
                "scaffold",
                "--kind",
                "child",
                "--title",
                "Dry Run Plan",
                "--set",
                "dryrun",
                "--order",
                "1",
                "--author",
                "tester",
                "--priority",
                "low",
                "--work-kind",
                "chore",
            ],
        )
        assert rc_p == 0, f"out={out_p} err={err_p}"
        assert "would write" in out_p

        assert _all_record_files(repo) == []
        assert _lock_files(repo) == []
        assert core.global_artifact_ids(repo) == set()
