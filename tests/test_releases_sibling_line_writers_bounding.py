"""Outcome tests for bounding the six sibling metadata field writes without altering body text.

Covers IPD 23wuv-mis88 (E-01 through E-08), driven through log-format ``artifact_meta.create`` /
``artifact_meta.append`` for these fields:
- Priority
- Work-Kind
- From-Backlog
- From-Spec
- Item-Dependencies
- Graduated-To

Tests behavioral outcomes and contracts only; no source inspection or AST (P16).
"""

from __future__ import annotations

import subprocess
import tempfile
import unittest
from pathlib import Path
from typing import List, Optional, Tuple

from agent_workflows import artifact_meta, releases
from tests.record_builder import RecordBuilder, assert_field, assert_no_field
from tests.support import run_cli

# (registry_field, legacy_label, old_val, new_val, record_type)
WriterTuple = Tuple[str, str, str, str, str]

WRITERS: List[WriterTuple] = [
    ("priority", "Priority", "low", "high", "ipd"),
    ("work_kind", "Work-Kind", "chore", "feature", "ipd"),
    ("from_backlog", "From-Backlog", "src001", "src002", "ipd"),
    ("from_spec", "From-Spec", "spc001", "spc002", "ipd"),
    (
        "item_dependencies",
        "Item-Dependencies",
        "none",
        "executed:abc123",
        "ipd",
    ),
    ("graduated_to", "Graduated-To", "seta", "setb", "backlog"),
]

RESEARCH_WRITERS: List[Tuple[str, str, str]] = [
    ("priority", "Priority", "high"),
    ("item_dependencies", "Item-Dependencies", "executed:abc123"),
    ("blocks_release", "Blocks-Release", "next"),
]


def _write(
    repo_root: Path, id6: str, key: str, value: Optional[str]
) -> dict[str, object]:
    """Apply one field set (or, for '-'/None, one unset) through ``artifact_meta.append``."""
    event: dict[str, object] = (
        {"op": "unset", "fields": [key]}
        if value in (None, "-")
        else {"op": "set", "fields": {key: value}}
    )
    return artifact_meta.append(
        id6,
        [event],
        dry_run=False,
        project_context=artifact_meta.legacy_context(repo_root),
        actor={"tool": "aw set"},
    )


def _make_fixture(
    repo_root: Path,
    key: str,
    field: str,
    val: Optional[str],
    record_type: str,
    id6: Optional[str] = None,
) -> tuple[Path, str]:
    body_text = (
        "## Description\n"
        "Here is a quoted configuration bullet in the body:\n"
        f"- {field}: {val if val is not None else 'quote_val'}\n"
        "Trailing body text."
    )
    b = RecordBuilder(repo_root)
    if record_type == "backlog":
        eff_id = id6 or "bkl111"
        extra: dict[str, object] = {}
        raw: dict[str, object] = {}
        if val is not None:
            extra[key] = val
        else:
            raw[field] = None
        path = Path(
            b.backlog(
                id6=eff_id,
                status="open",
                set="testset",
                body=body_text,
                raw_fields=raw or None,
                **extra,
            )
        )
        return path, eff_id

    eff_id = id6 or "pln111"
    kwargs: dict[str, object] = {
        "title": "Plan Title",
        "id6": eff_id,
        "status": "draft",
        "scope_paths": "agent_workflows/releases.py",
        "set": "testset",
        "body": body_text,
    }
    raw_fields: dict[str, object] = {}
    if val is not None:
        kwargs[key] = val
    else:
        raw_fields[field] = None
    if raw_fields:
        kwargs["raw_fields"] = raw_fields
    path = Path(b.plan(**kwargs))  # type: ignore[arg-type]
    return path, eff_id


class TestReleasesSiblingLineWritersBounding(unittest.TestCase):
    """Behavioral outcome tests for bounding the six sibling metadata writes."""

    def test_setting_value_preserves_body(self) -> None:
        """(a) Setting a value updates log metadata and leaves the body after ## Description byte-identical."""
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            for idx, (key, field, old_val, new_val, rec_type) in enumerate(WRITERS):
                with self.subTest(writer=key, field=field):
                    path, id6 = _make_fixture(
                        repo, key, field, old_val, rec_type, id6=f"set00{idx}"
                    )
                    body_before = path.read_text(encoding="utf-8").partition(
                        "## Description"
                    )[2]
                    _write(repo, id6, key, new_val)
                    body_after = path.read_text(encoding="utf-8").partition(
                        "## Description"
                    )[2]
                    self.assertEqual(body_after, body_before)
                    self.assertIn(f"- {field}: {old_val}\n", body_after)
                    assert_field(path, key, new_val)

    def test_writer_idempotence(self) -> None:
        """(b) Applying the writer twice yields identical file bytes and field state."""
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            for idx, (key, field, old_val, new_val, rec_type) in enumerate(WRITERS):
                with self.subTest(writer=key, field=field):
                    path, id6 = _make_fixture(
                        repo, key, field, old_val, rec_type, id6=f"idp00{idx}"
                    )
                    _write(repo, id6, key, new_val)
                    once_bytes = path.read_bytes()
                    assert_field(path, key, new_val)
                    _write(repo, id6, key, new_val)
                    self.assertEqual(path.read_bytes(), once_bytes)
                    assert_field(path, key, new_val)

    def test_clear_dash_and_none_preserves_body(self) -> None:
        """(c) '-' and None unset the log metadata field only and the body quote survives."""
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            seq = 0
            for key, field, old_val, _, rec_type in WRITERS:
                for clear_val in ("-", None):
                    seq += 1
                    with self.subTest(writer=key, field=field, clear_val=clear_val):
                        path, id6 = _make_fixture(
                            repo, key, field, old_val, rec_type, id6=f"clr0{seq:02d}"
                        )
                        body_before = path.read_text(encoding="utf-8").partition(
                            "## Description"
                        )[2]
                        _write(repo, id6, key, clear_val)
                        body_after = path.read_text(encoding="utf-8").partition(
                            "## Description"
                        )[2]
                        self.assertEqual(body_after, body_before)
                        self.assertIn(f"- {field}: {old_val}\n", body_after)
                        assert_no_field(path, key)

    def test_no_front_matter_line_adds_one_and_preserves_body(self) -> None:
        """(d) On a fixture without the metadata field, setting it adds it in the log and preserves body."""
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            for idx, (key, field, _, new_val, rec_type) in enumerate(WRITERS):
                with self.subTest(writer=key, field=field):
                    path, id6 = _make_fixture(
                        repo, key, field, None, rec_type, id6=f"add00{idx}"
                    )
                    body_before = path.read_text(encoding="utf-8").partition(
                        "## Description"
                    )[2]
                    _write(repo, id6, key, new_val)
                    body_after = path.read_text(encoding="utf-8").partition(
                        "## Description"
                    )[2]
                    self.assertEqual(body_after, body_before)
                    self.assertIn(f"- {field}: quote_val\n", body_after)
                    assert_field(path, key, new_val)

    def test_control_front_matter_line_is_replaced(self) -> None:
        """(e) CONTROL asserting the log field IS replaced with the new value."""
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            for idx, (key, field, old_val, new_val, rec_type) in enumerate(WRITERS):
                with self.subTest(writer=key, field=field):
                    path, id6 = _make_fixture(
                        repo, key, field, old_val, rec_type, id6=f"ctl00{idx}"
                    )
                    assert_field(path, key, old_val)
                    _write(repo, id6, key, new_val)
                    assert_field(path, key, new_val)

    def test_graduated_to_multi_value_replacement_and_body_preservation(self) -> None:
        """(f) Replacing graduated_to='aaa, bbb' with 'ccc' updates log metadata while body quote survives."""
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            path = Path(
                RecordBuilder(repo).backlog(
                    id6="bkl001",
                    status="open",
                    graduated_to="aaa, bbb",
                    set="testset",
                    body="## Description\nBody quoting graduation:\n- Graduated-To: aaa, bbb\nEnd of description.",
                )
            )
            body_orig = path.read_text(encoding="utf-8").partition("## Description")[2]
            _write(repo, "bkl001", "graduated_to", "ccc")
            body_res = path.read_text(encoding="utf-8").partition("## Description")[2]
            self.assertEqual(body_res, body_orig)
            self.assertIn("- Graduated-To: aaa, bbb\n", body_res)
            assert_field(path, "graduated_to", "ccc")

    def test_yaml_fenced_fixture_body_bullet_survives(self) -> None:
        """(g) A YAML-fenced research fixture preserves body bullets across metadata writes."""
        for key, field, new_val in RESEARCH_WRITERS:
            with self.subTest(writer=key, field=field):
                with tempfile.TemporaryDirectory() as td:
                    repo = Path(td)
                    path = Path(
                        RecordBuilder(repo).research(
                            id6="rsc001",
                            status="active",
                            body=f"# Research Document\n\nBody bullet quote:\n- {field}: quote_val\nMore text.\n",
                        )
                    )
                    body_orig = path.read_text(encoding="utf-8").partition(
                        "# Research Document"
                    )[2]
                    _write(repo, "rsc001", key, new_val)
                    body_res = path.read_text(encoding="utf-8").partition(
                        "# Research Document"
                    )[2]
                    self.assertEqual(body_res, body_orig)
                    self.assertIn(f"- {field}: quote_val\n", body_res)
                    assert_field(path, key, new_val)

    def test_cli_backlog_set_work_kind_preserves_body(self) -> None:
        """(h) CLI aw backlog set open <id6> --work-kind feature updates log metadata and preserves body quote."""
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            subprocess.run(["git", "init"], cwd=root, check=True, capture_output=True)
            subprocess.run(
                ["git", "config", "user.name", "Tester"],
                cwd=root,
                check=True,
                capture_output=True,
            )
            subprocess.run(
                ["git", "config", "user.email", "tester@example.com"],
                cwd=root,
                check=True,
                capture_output=True,
            )

            releases.create_release(root, "2.0.0", "planned release")

            item_path = Path(
                RecordBuilder(root).backlog(
                    id6="bkl111",
                    when="2026-10-12",
                    status="open",
                    set="bkl111",
                    order=1,
                    slug="demo",
                    priority="low",
                    work_kind="chore",
                    summary="Demo item",
                    history=["- 2026-10-12 open (tester): created"],
                    body="## Description\nQuoted configuration line in body:\n- Work-Kind: chore\nEnd of description.",
                )
            )
            subprocess.run(
                ["git", "add", ".aw/records"], cwd=root, check=True, capture_output=True
            )
            subprocess.run(
                ["git", "commit", "-m", "init repo"],
                cwd=root,
                check=True,
                capture_output=True,
            )

            proc = run_cli(
                "backlog",
                "set",
                "open",
                "bkl111",
                "--work-kind",
                "feature",
                "--no-commit",
                "--dir",
                str(root),
                cwd=root,
            )
            self.assertEqual(
                proc.returncode, 0, f"stderr: {proc.stderr}\nstdout: {proc.stdout}"
            )
            written = item_path.read_text(encoding="utf-8")
            body = written.partition("## Description")[2]

            assert_field(item_path, "work_kind", "feature")
            self.assertIn("- Work-Kind: chore\n", body)


if __name__ == "__main__":
    unittest.main()
