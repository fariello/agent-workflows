"""Behavioral tests for startup instruction baseline measurement and synthetic cutoff fixtures.

Validates ``agent_workflows/walktest_baseline.py``, the frozen control snapshot
``tests/fixtures/instrdiscovery/baseline_control.json``, and the four R1 synthetic
control repository shapes (backlog ``40web-nos22`` R1/A1, IPD ``80hup-nib34``).
"""

from __future__ import annotations

import hashlib
import json
import os
import stat
from pathlib import Path
from typing import Any

import pytest

from agent_workflows import engine, reporting_contract, walktest_baseline as wb
from tests import support

REPO_ROOT = Path(__file__).resolve().parent.parent
BASELINE_CONTROL_PATH = (
    REPO_ROOT / "tests" / "fixtures" / "instrdiscovery" / "baseline_control.json"
)
BASELINE_REPORT_PATH = (
    REPO_ROOT / "tests" / "fixtures" / "instrdiscovery" / "baseline_report.md"
)


def _load_frozen_control() -> dict[str, Any]:
    return json.loads(BASELINE_CONTROL_PATH.read_text(encoding="utf-8"))


def _make_fake_cli(bin_dir: Path, name: str, script_body: str) -> Path:
    bin_dir.mkdir(parents=True, exist_ok=True)
    script = bin_dir / name
    script.write_text("#!/bin/sh\n" + script_body + "\n", encoding="utf-8")
    script.chmod(script.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return script


@pytest.mark.core
def test_frozen_baseline_control_schema_and_overweight_blocks() -> None:
    """Frozen baseline blocks exceed 32,768 bytes and have valid section hashes and subsections."""
    control = _load_frozen_control()
    required_keys = {
        "schema_version",
        "git_commit",
        "aw_version",
        "host_versions",
        "install_options",
        "instruction_paths",
        "host_config_paths",
        "agents_md_measurements",
        "installed_fresh_measurements",
        "managed_blocks",
        "synthetic_profiles",
        "cutoff_measurements",
    }
    assert required_keys.issubset(control.keys())
    assert control["schema_version"] == wb.SCHEMA_VERSION

    for layout_key, expected_subs in (("aw", 17), ("aw_companion", 18), ("legacy", 16)):
        record = control["managed_blocks"][layout_key]
        block_text = record["block"]
        assert not block_text.endswith("\n")
        block_bytes = block_text.encode("utf-8")
        assert record["block_bytes"] == len(block_bytes)
        assert record["block_bytes"] > wb.DEFAULT_CODEX_LIMIT_BYTES
        assert record["block_bytes_crlf"] > record["block_bytes"]
        assert record["block_sha256"] == hashlib.sha256(block_bytes).hexdigest()
        assert record["subsection_count"] == expected_subs
        assert len(record["pointer_subsections"]) == expected_subs

        measured = wb.measure_instruction_bytes(block_bytes)
        assert measured["status"] == "ok"
        assert measured["aw_block_bytes"] == record["block_bytes"]
        assert measured["marker_overhead_bytes"] == record["marker_overhead_bytes"]
        assert measured["pointer_subsection_count"] == expected_subs

        pointer_sec = record["sections"]["pointer"]
        reporting_sec = record["sections"]["reporting"]
        assert (
            pointer_sec["sha256"]
            == hashlib.sha256(pointer_sec["body"].encode("utf-8")).hexdigest()
        )
        assert (
            reporting_sec["sha256"]
            == hashlib.sha256(reporting_sec["body"].encode("utf-8")).hexdigest()
        )
        assert reporting_sec["body"] + "\n" == reporting_contract.contract_text()
        assert (
            record["pointer_preamble"]["bytes"]
            + sum(s["bytes"] for s in record["pointer_subsections"])
            == pointer_sec["bytes"]
        )


@pytest.mark.core
def test_frozen_baseline_cutoff_lf_and_crlf_shift() -> None:
    """32,768-byte cutoff truncates inside aw:block before aw:reporting and shifts earlier on CRLF."""
    control = _load_frozen_control()
    aw_block = control["managed_blocks"]["aw"]["block"]
    sample_lf = (
        f"# AGENTS\n\n{aw_block}\n\n"
        "## Project verification rules\n\n"
        "Run `python3 -m pytest tests/custom`.\n"
    ).encode("utf-8")
    sample_crlf = wb.to_crlf_bytes(sample_lf)

    cut_lf = wb.measure_cutoff(sample_lf, limit_bytes=wb.DEFAULT_CODEX_LIMIT_BYTES)
    cut_crlf = wb.measure_cutoff(sample_crlf, limit_bytes=wb.DEFAULT_CODEX_LIMIT_BYTES)

    assert cut_lf["truncated"] is True
    assert cut_lf["truncated_inside_aw_block"] is True
    assert cut_lf["first_omitted_marker"] == "<!-- aw:reporting -->"
    assert cut_lf["first_omitted_heading"] == "## Communication and concise reporting"
    assert cut_lf["first_omitted_project_heading"] == "## Project verification rules"
    assert "reporting" in cut_lf["omitted_sections"]

    assert cut_crlf["truncated"] is True
    assert cut_crlf["truncated_inside_aw_block"] is True
    assert cut_crlf["first_omitted_marker"] == "<!-- aw:reporting -->"
    assert cut_crlf["first_omitted_project_heading"] == "## Project verification rules"

    # Every LF before the cutoff line gains one '\r' byte under CRLF, shifting the cutoff
    # earlier by that exact newline count.
    lf_newlines_before_cutoff = sample_lf[: wb.DEFAULT_CODEX_LIMIT_BYTES].count(b"\n")
    crlf_newlines_before_cutoff = sample_crlf[: wb.DEFAULT_CODEX_LIMIT_BYTES].count(
        b"\r\n"
    )
    assert crlf_newlines_before_cutoff == lf_newlines_before_cutoff
    assert (
        len(cut_lf["last_visible_line"]) - len(cut_crlf["last_visible_line"])
        == crlf_newlines_before_cutoff
    )


@pytest.mark.core
def test_multibyte_utf8_boundary_slicing() -> None:
    """Slicing across 2-byte, 3-byte, and 4-byte UTF-8 characters never raises UnicodeDecodeError."""
    # Place 2-byte ('é'), 3-byte ('—'), and 4-byte ('🚀') characters around the limit.
    prefix_ascii = b"a" * 32766
    for char, char_len in (("é", 2), ("—", 3), ("🚀", 4)):
        char_bytes = char.encode("utf-8")
        assert len(char_bytes) == char_len
        payload = prefix_ascii + char_bytes + b"\n## Late heading\n"
        # Cut at 32767 (inside every char of length >= 2): must step back to 32766.
        sliced, split_flag = wb.slice_utf8_prefix(payload, limit_bytes=32767)
        assert split_flag is True
        assert sliced == prefix_ascii
        assert sliced.decode("utf-8") == "a" * 32766

        cutoff = wb.measure_cutoff(payload, limit_bytes=32767)
        assert cutoff["split_multibyte_char"] is True
        assert cutoff["visible_bytes"] == 32766
        assert cutoff["omitted_bytes"] == len(payload) - 32766
        assert cutoff["first_omitted_heading"] == "## Late heading"

        # Cut right after the full character: no split.
        exact_limit = len(prefix_ascii) + char_len
        sliced_exact, split_exact = wb.slice_utf8_prefix(
            payload, limit_bytes=exact_limit
        )
        assert split_exact is False
        assert sliced_exact.decode("utf-8") == ("a" * 32766) + char


@pytest.mark.core
def test_marker_edge_cases_missing_unclosed_inline_and_ambiguous() -> None:
    """Missing, unclosed, inline-prose, and ambiguous aw:block markers return explicit statuses."""
    missing = wb.measure_instruction_bytes(b"# AGENTS\n\nPlain project instructions.\n")
    assert missing["status"] == "missing"
    assert missing["found"] is False
    assert missing["unclosed"] is False
    assert missing["ambiguous"] is False
    assert missing["aw_block_bytes"] is None

    unclosed = wb.measure_instruction_bytes(
        b"# AGENTS\n\n<!-- aw:block -->\n<!-- aw:pointer -->\n## Agent workflows\nNo close marker.\n"
    )
    assert unclosed["status"] == "unclosed"
    assert unclosed["found"] is True
    assert unclosed["unclosed"] is True
    assert unclosed["ambiguous"] is False
    assert unclosed["aw_block_bytes"] is None

    inline_prose = (
        b"# AGENTS\n\n"
        b"<!-- aw:block -->\n"
        b"<!-- aw:pointer -->\n"
        b"## Agent workflows\n"
        b"Prose mention of <!-- /aw:block --> inside a sentence must not end the block.\n"
        b"<!-- aw:reporting -->\n"
        b"## Communication\nKeep it concise.\n"
        b"<!-- /aw:block -->\n\n"
        b"Repo-local prose mentioning <!-- /aw:block --> after the real closing marker.\n"
    )
    inline_res = wb.measure_instruction_bytes(inline_prose)
    assert inline_res["status"] == "ok"
    assert inline_res["found"] is True
    assert inline_res["ambiguous"] is False
    assert inline_res["open_marker_count"] == 1
    assert inline_res["close_marker_count"] == 1
    assert set(inline_res["sections"].keys()) == {"pointer", "reporting"}
    assert (
        b"Prose mention of <!-- /aw:block -->"
        in inline_prose[
            inline_res["sections"]["pointer"]["start_byte"] : inline_res["sections"][
                "pointer"
            ]["end_byte"]
        ]
    )

    dup_open = wb.measure_instruction_bytes(
        b"<!-- aw:block -->\n<!-- aw:block -->\n<!-- /aw:block -->\n"
    )
    assert dup_open["status"] == "ambiguous"
    assert dup_open["ambiguous"] is True
    assert dup_open["open_marker_count"] == 2

    dup_close = wb.measure_instruction_bytes(
        b"<!-- aw:block -->\n<!-- /aw:block -->\n<!-- /aw:block -->\n"
    )
    assert dup_close["status"] == "ambiguous"
    assert dup_close["ambiguous"] is True
    assert dup_close["close_marker_count"] == 2

    reversed_markers = wb.measure_instruction_bytes(
        b"<!-- /aw:block -->\n<!-- aw:block -->\n"
    )
    assert reversed_markers["status"] == "ambiguous"
    assert reversed_markers["ambiguous"] is True

    stray_close = wb.measure_instruction_bytes(b"# AGENTS\n<!-- /aw:block -->\n")
    assert stray_close["status"] == "ambiguous"
    assert stray_close["found"] is False
    assert stray_close["ambiguous"] is True


@pytest.mark.core
def test_four_synthetic_control_fixtures(tmp_path: Path) -> None:
    """All four synthetic control shapes materialize cleanly and reproduce expected cutoff behavior."""
    control = _load_frozen_control()
    aw_block = control["managed_blocks"]["aw"]["block"]
    fixtures = wb.materialize_all_synthetic_fixtures(
        tmp_path, aw_block=aw_block, line_ending="\n"
    )

    assert set(fixtures.keys()) == {
        "normal_small",
        "rules_after_block",
        "rules_before_block",
        "nested_subproject",
    }

    # (a) normal_small: minimal user text after block
    small = fixtures["normal_small"]
    assert (tmp_path / "normal_small" / "AGENTS.md").is_file()
    assert small["agents_md_measurements"]["user_bytes_outside_block"] < 200
    assert small["cutoff"]["truncated_inside_aw_block"] is True
    assert small["cutoff"]["first_omitted_project_heading"] == "## Project commands"

    # (b) rules_after_block: ~2,213 user bytes after frozen block are omitted by 32,768-byte cutoff
    after_path = tmp_path / "rules_after_block" / "AGENTS.md"
    after_raw = after_path.read_bytes()
    after = fixtures["rules_after_block"]
    assert (
        after["agents_md_measurements"]["user_bytes_outside_block"]
        == wb.VERACLAVIS_SURROUNDING_BYTES
    )
    assert after["cutoff"]["truncated_inside_aw_block"] is True
    assert (
        after["cutoff"]["first_omitted_project_heading"] == "## Repository test suites"
    )
    after_prefix, _ = wb.slice_utf8_prefix(after_raw, wb.DEFAULT_CODEX_LIMIT_BYTES)
    assert b"## Repository test suites" not in after_prefix
    assert b"tests/unit tests/integration --strict-markers" not in after_prefix

    # (c) rules_before_block: same rules placed before block survive the 32,768-byte prefix
    before_path = tmp_path / "rules_before_block" / "AGENTS.md"
    before_raw = before_path.read_bytes()
    before = fixtures["rules_before_block"]
    assert (
        before["agents_md_measurements"]["user_bytes_outside_block"]
        == wb.VERACLAVIS_SURROUNDING_BYTES
    )
    assert before["cutoff"]["first_omitted_project_heading"] is None
    before_prefix, _ = wb.slice_utf8_prefix(before_raw, wb.DEFAULT_CODEX_LIMIT_BYTES)
    assert b"## Repository test suites" in before_prefix
    assert b"tests/unit tests/integration --strict-markers" in before_prefix

    # (d) nested_subproject: distinct root and subproject AGENTS.md files
    nested = fixtures["nested_subproject"]
    root_nested = tmp_path / "nested_subproject" / "AGENTS.md"
    sub_nested = tmp_path / "nested_subproject" / nested["subproject_agents_file"]
    assert root_nested.is_file()
    assert sub_nested.is_file()
    assert root_nested.read_text(encoding="utf-8") != sub_nested.read_text(
        encoding="utf-8"
    )
    assert "tests/root" in root_nested.read_text(encoding="utf-8")
    assert "subprojects/service_a/tests" in sub_nested.read_text(encoding="utf-8")


@pytest.mark.core
def test_capture_baseline_snapshot_read_only_sanitized_and_isolated(
    tmp_path: Path,
) -> None:
    """capture_baseline_snapshot never mutates repo_root, isolates siblings, sanitizes home_dir, and tolerates missing CLIs."""
    # Create an isolated repo alongside a sibling private directory containing a secret sentinel.
    target_repo = tmp_path / "target_repo"
    sibling_private = tmp_path / "private_sibling_repo"
    fake_home = tmp_path / "custom_user_home"
    fake_bin = tmp_path / "fake_bin"

    target_repo.mkdir()
    sibling_private.mkdir()
    (fake_home / ".codex").mkdir(parents=True)
    (fake_home / ".codex" / "config.toml").write_text(
        "SECRET_CONFIG_TOKEN_MUST_NOT_BE_READ = true\n", encoding="utf-8"
    )
    (sibling_private / "AGENTS.md").write_text(
        "# Sibling Secret\nSIBLING_SENTINEL_NEVER_READ\n", encoding="utf-8"
    )

    aw_block = engine.agents_managed_block(target_layout="aw").rstrip("\n")
    (target_repo / "AGENTS.md").write_text(
        f"# AGENTS\n\n{aw_block}\n\n## Local notes\nStay isolated.\n",
        encoding="utf-8",
    )
    (target_repo / "nested").mkdir()
    (target_repo / "nested" / "AGENTS.md").write_text("# Nested\n", encoding="utf-8")

    # Fake codex binary that prints a path containing fake_home to prove sanitization.
    fake_bin.mkdir(parents=True, exist_ok=True)
    codex_line = f"codex-cli 0.99.0 (loaded from {fake_home}/.codex/bin)"
    support.make_fake_executable(
        fake_bin / "codex",
        f"print({codex_line!r})\n",
    )
    # Fake opencode binary that exits non-zero to prove graceful error handling.
    support.make_fake_executable(
        fake_bin / "opencode",
        "import sys\nprint('boom', file=sys.stderr)\nraise SystemExit(1)\n",
    )

    before_state = {
        p.relative_to(target_repo).as_posix(): p.read_bytes()
        for p in sorted(target_repo.rglob("*"))
        if p.is_file()
    }

    # 1. With fake PATH containing codex (ok with home path) and opencode (error), others absent.
    probe_env = {"PATH": str(fake_bin), "HOME": str(fake_home)}
    if os.name == "nt":
        for key in ("SYSTEMROOT", "WINDIR", "TEMP", "TMP"):
            if key in os.environ:
                probe_env[key] = os.environ[key]
    snap_probed = wb.capture_baseline_snapshot(
        target_repo,
        probe_hosts=True,
        env=probe_env,
        home_dir=fake_home,
    )
    serialized = json.dumps(snap_probed)
    assert str(fake_home) not in serialized
    assert str(target_repo) not in serialized
    assert "SECRET_CONFIG_TOKEN_MUST_NOT_BE_READ" not in serialized
    assert "SIBLING_SENTINEL_NEVER_READ" not in serialized

    assert snap_probed["host_versions"]["codex"]["status"] == "ok"
    assert snap_probed["host_versions"]["codex"]["version"] == (
        "codex-cli 0.99.0 (loaded from $HOME/.codex/bin)"
    )
    assert snap_probed["host_versions"]["opencode"]["status"] == "error"
    assert snap_probed["host_versions"]["opencode"]["exit_code"] == 1
    assert snap_probed["host_versions"]["agy"]["status"] == "not_found"
    assert snap_probed["host_versions"]["claude"]["status"] == "not_found"
    assert snap_probed["instruction_paths"]["nested_files"] == ["nested/AGENTS.md"]

    codex_cfg = next(
        entry
        for entry in snap_probed["host_config_paths"]["home_config_paths"]
        if entry["path"] == "$HOME/.codex/config.toml"
    )
    assert codex_cfg["exists"] is True
    assert codex_cfg["contents_read"] is False

    # Inspected checkout is completely unmodified.
    after_state = {
        p.relative_to(target_repo).as_posix(): p.read_bytes()
        for p in sorted(target_repo.rglob("*"))
        if p.is_file()
    }
    assert after_state == before_state


def test_capture_baseline_snapshot_empty_path(tmp_path: Path) -> None:
    """capture_baseline_snapshot succeeds when optional host CLIs are absent from an empty PATH."""
    target_repo = tmp_path / "repo"
    target_repo.mkdir()
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    aw_block = engine.agents_managed_block(target_layout="aw").rstrip("\n")
    (target_repo / "AGENTS.md").write_text(
        f"# AGENTS\n\n{aw_block}\n", encoding="utf-8"
    )

    snap_empty_path = wb.capture_baseline_snapshot(
        target_repo,
        probe_hosts=True,
        env={"PATH": "", "HOME": str(fake_home)},
        home_dir=fake_home,
    )
    assert all(
        info["status"] == "not_found"
        for info in snap_empty_path["host_versions"].values()
    )


def test_capture_baseline_snapshot_probe_hosts_false(tmp_path: Path) -> None:
    """capture_baseline_snapshot succeeds with probe_hosts=False and marks hosts skipped."""
    target_repo = tmp_path / "repo"
    target_repo.mkdir()
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    aw_block = engine.agents_managed_block(target_layout="aw").rstrip("\n")
    (target_repo / "AGENTS.md").write_text(
        f"# AGENTS\n\n{aw_block}\n", encoding="utf-8"
    )

    snap_no_probe = wb.capture_baseline_snapshot(
        target_repo,
        probe_hosts=False,
        env={"PATH": os.environ.get("PATH", ""), "HOME": str(fake_home)},
        home_dir=fake_home,
    )
    assert all(
        info["status"] == "skipped" for info in snap_no_probe["host_versions"].values()
    )


@pytest.mark.core
def test_baseline_report_exists_and_matches_frozen_control_metrics() -> None:
    """baseline_report.md exists and documents the required R1 baseline sections and metrics."""
    assert BASELINE_REPORT_PATH.is_file()
    report_text = BASELINE_REPORT_PATH.read_text(encoding="utf-8")
    control = _load_frozen_control()

    assert control["git_commit"] in report_text
    assert control["aw_version"] in report_text
    assert "37,865" in report_text
    assert "56,756" in report_text
    assert "32,768" in report_text
    assert "12ced-top60" in report_text
    assert "engine.agents_pointer_prose" in report_text
    assert "tools/regen_agents_block.py::reconcile" in report_text
    assert "uninstall_repo" in report_text
