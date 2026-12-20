"""Behavioral tests for normalized artifact selectors, date/time expressions,
batched git/stat timestamps, and filter_records (spec 12com-duv52 R-01..R-04, IPD 97dup-pot89)."""

from __future__ import annotations

import argparse
import io
import json
import os
import re
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

from agent_workflows import attention as att
from agent_workflows import attention_contract as A
from agent_workflows import selectors as sel


def _build_parser(
    *, include_types: bool = True, allow_set_alias: bool = True
) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="aw test", allow_abbrev=False)
    sel.add_selector_args(
        parser, include_types=include_types, allow_set_alias=allow_set_alias
    )
    return parser


def _git(
    repo: Path, args: list[str], *, env_extra: dict[str, str] | None = None
) -> None:
    from tests.support import clean_git_env

    # Strip local git repo/index overrides while preserving session-level guards such as
    # GIT_CONFIG_NOSYSTEM so git add/commit and selectors.py's git status share identical config.
    env = clean_git_env()
    for key in (
        "GIT_AUTHOR_DATE",
        "GIT_COMMITTER_DATE",
        "GIT_AUTHOR_NAME",
        "GIT_AUTHOR_EMAIL",
        "GIT_COMMITTER_NAME",
        "GIT_COMMITTER_EMAIL",
    ):
        env.pop(key, None)
    if env_extra:
        env.update(env_extra)
    subprocess.run(
        ["git", *args],
        cwd=str(repo),
        env=env,
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )


def _init_git_repo(repo: Path) -> None:
    _git(repo, ["init"])
    _git(repo, ["config", "user.email", "test@example.com"])
    _git(repo, ["config", "user.name", "Test User"])
    _git(repo, ["config", "commit.gpgsign", "false"])
    _git(repo, ["config", "core.autocrlf", "false"])


def _commit_at(repo: Path, iso_utc: str, message: str) -> None:
    _git(
        repo,
        ["commit", "-m", message],
        env_extra={"GIT_AUTHOR_DATE": iso_utc, "GIT_COMMITTER_DATE": iso_utc},
    )


@pytest.mark.core
class SelectorArgBuilderAndNamespaceTests(unittest.TestCase):
    """Covers E-01 / V-01: full 12com-duv52 R-02 spelling matrix, help hiding, allow_set_alias,
    include_types, comma/repeat splitting, is_empty, and attention delegate parity."""

    def test_every_r02_spelling_and_equivalence(self) -> None:
        equivalence_groups: list[tuple[str, list[list[str]]]] = [
            (
                "types",
                [
                    ["-t", "ipd"],
                    ["--type", "plan"],
                    ["--tree", "plans"],
                ],
            ),
            (
                "not_types",
                [
                    ["-T", "backlog"],
                    ["--not-type", "bk"],
                    ["--type-not", "backlog"],
                ],
            ),
            (
                "statuses",
                [
                    ["-s", "to-review"],
                    ["--status", "to_review"],
                    ["-sto-review"],
                ],
            ),
            (
                "not_statuses",
                [
                    ["-S", "executed"],
                    ["--not-status", "executed"],
                    ["--status-not", "executed"],
                ],
            ),
            (
                "priorities",
                [
                    ["-p", "med"],
                    ["--priority", "medium"],
                ],
            ),
            (
                "not_priorities",
                [
                    ["-P", "low"],
                    ["--not-priority", "low"],
                    ["--priority-not", "low"],
                ],
            ),
            (
                "readiness",
                [
                    ["-r", "go_pending_approval"],
                    ["--readiness", "go-pending-approval"],
                ],
            ),
            (
                "not_readiness",
                [
                    ["-R", "no-go"],
                    ["--not-readiness", "no_go"],
                    ["--readiness-not", "no-go"],
                ],
            ),
            (
                "set_ids",
                [
                    ["--set-id", "selectors"],
                    ["--sid", "selectors"],
                    ["-sid", "selectors"],
                    ["--set", "selectors"],
                ],
            ),
            (
                "not_set_ids",
                [
                    ["--not-set-id", "legacy"],
                    ["--nsid", "legacy"],
                    ["-nsid", "legacy"],
                    ["--set-id-not", "legacy"],
                ],
            ),
            (
                "dates",
                [
                    ["-d", "20261122"],
                    ["--date", "20261122"],
                ],
            ),
            (
                "not_dates",
                [
                    ["-D", "202610"],
                    ["--not-date", "202610"],
                    ["--date-not", "202610"],
                ],
            ),
            (
                "mtimes",
                [
                    ["--modified-time", "7d"],
                    ["--mtime", "7d"],
                    ["-mtime", "7d"],
                ],
            ),
            (
                "not_mtimes",
                [
                    ["--not-modified-time", "24h"],
                    ["--not-mtime", "24h"],
                    ["--mtime-not", "24h"],
                    ["-nmtime", "24h"],
                ],
            ),
            (
                "ctimes",
                [
                    ["--created-time", "..20261101"],
                    ["--ctime", "..20261101"],
                    ["-ctime", "..20261101"],
                ],
            ),
            (
                "not_ctimes",
                [
                    ["--not-created-time", "30m"],
                    ["--not-ctime", "30m"],
                    ["--ctime-not", "30m"],
                    ["-nctime", "30m"],
                ],
            ),
        ]

        parser = _build_parser(include_types=True, allow_set_alias=True)
        for label, argv_variants in equivalence_groups:
            specs = [
                sel.parse_selector_namespace(parser.parse_args(argv))
                for argv in argv_variants
            ]
            self.assertFalse(specs[0].is_empty, label)
            for idx, other in enumerate(specs[1:], start=1):
                self.assertEqual(
                    specs[0],
                    other,
                    f"Mismatch for {label}: {argv_variants[0]} vs {argv_variants[idx]}",
                )

    def test_combined_single_dash_and_attached_short_flags(self) -> None:
        parser = _build_parser()
        ns = parser.parse_args(
            [
                "-sid",
                "alpha",
                "-s",
                "done",
                "-nsid",
                "beta",
                "-sdraft",
                "-nmtime",
                "24h",
                "-mtime",
                "7d",
                "-ctime",
                "..20261101",
                "-S",
                "parked",
                "--status-not",
                "superseded",
            ]
        )
        self.assertEqual(ns.set_id, ["alpha"])
        self.assertEqual(ns.not_set_id, ["beta"])
        self.assertEqual(ns.status, ["done", "draft"])
        self.assertEqual(ns.not_status, ["parked", "superseded"])
        self.assertEqual(ns.mtime, ["7d"])
        self.assertEqual(ns.not_mtime, ["24h"])
        self.assertEqual(ns.ctime, ["..20261101"])

        spec = sel.parse_selector_namespace(ns)
        self.assertEqual(spec.set_ids, frozenset({"alpha"}))
        self.assertEqual(spec.not_set_ids, frozenset({"beta"}))
        self.assertIn("done", spec.statuses)
        self.assertIn("draft", spec.statuses)
        self.assertIn("parked", spec.not_statuses)
        self.assertIn("superseded", spec.not_statuses)
        self.assertEqual(spec.mtimes, (sel.parse_time_expr("7d"),))
        self.assertEqual(spec.not_mtimes, (sel.parse_time_expr("24h"),))
        self.assertEqual(spec.ctimes, (sel.parse_time_expr("..20261101"),))

    def test_comma_and_repeat_splitting_across_dimensions(self) -> None:
        parser = _build_parser()
        ns = parser.parse_args(
            [
                "-t",
                "ipd,spec",
                "--tree",
                "bk",
                "--sid",
                "setA, setB",
                "-sid",
                "setC",
                "-d",
                "20261101, 20261105..20261110",
                "-d",
                "202612",
                "--mtime",
                "7d, 20261101..",
                "--not-ctime",
                "24h,30m",
            ]
        )
        spec = sel.parse_selector_namespace(ns)
        self.assertEqual(spec.types, frozenset({"plans", "specs", "backlog"}))
        self.assertEqual(spec.set_ids, frozenset({"seta", "setb", "setc"}))
        self.assertEqual(
            spec.dates,
            (
                sel.parse_date_expr("20261101"),
                sel.parse_date_expr("20261105..20261110"),
                sel.parse_date_expr("202612"),
            ),
        )
        self.assertEqual(
            spec.mtimes,
            (sel.parse_time_expr("7d"), sel.parse_time_expr("20261101..")),
        )
        self.assertEqual(
            spec.not_ctimes,
            (sel.parse_time_expr("24h"), sel.parse_time_expr("30m")),
        )

    def test_allow_set_alias_gate(self) -> None:
        p_with = _build_parser(allow_set_alias=True)
        ns = p_with.parse_args(["--set", "demo"])
        self.assertEqual(sel.parse_selector_namespace(ns).set_ids, frozenset({"demo"}))
        self.assertIn("--set", p_with.format_help())

        p_without = _build_parser(allow_set_alias=False)
        with self.assertRaises(SystemExit) as cm:
            with redirect_stderr(io.StringIO()):
                p_without.parse_args(["--set", "demo"])
        self.assertEqual(cm.exception.code, 2)
        # --set-id and --sid remain available even when --set is disabled.
        ns2 = p_without.parse_args(["--set-id", "demo"])
        self.assertEqual(sel.parse_selector_namespace(ns2).set_ids, frozenset({"demo"}))

    def test_hidden_aliases_absent_from_help_and_visible_spellings_present(
        self,
    ) -> None:
        parser = _build_parser(include_types=True, allow_set_alias=True)
        help_text = parser.format_help()

        hidden_spellings = [
            "-sid",
            "-nsid",
            "-mtime",
            "-ctime",
            "-nmtime",
            "-nctime",
            "--type-not",
            "--status-not",
            "--priority-not",
            "--readiness-not",
            "--set-id-not",
            "--date-not",
            "--mtime-not",
            "--ctime-not",
        ]
        for hidden in hidden_spellings:
            self.assertIsNone(
                re.search(
                    rf"(?<![A-Za-z0-9_-]){re.escape(hidden)}(?![A-Za-z0-9_-])",
                    help_text,
                ),
                f"Hidden alias {hidden!r} must not appear in format_help()",
            )

        visible_spellings = [
            "-t",
            "--type",
            "--tree",
            "-T",
            "--not-type",
            "-s",
            "--status",
            "-S",
            "--not-status",
            "-p",
            "--priority",
            "-P",
            "--not-priority",
            "-r",
            "--readiness",
            "-R",
            "--not-readiness",
            "--set-id",
            "--sid",
            "--set",
            "--not-set-id",
            "--nsid",
            "-d",
            "--date",
            "-D",
            "--not-date",
            "--modified-time",
            "--mtime",
            "--not-modified-time",
            "--not-mtime",
            "--created-time",
            "--ctime",
            "--not-created-time",
            "--not-ctime",
        ]
        for visible in visible_spellings:
            self.assertIn(
                visible,
                help_text,
                f"Visible spelling {visible!r} must appear in format_help()",
            )

        # Help text must clarify that `m` means minutes for relative time windows.
        self.assertIn("m is minutes", help_text)

    def test_include_types_false_ignores_preexisting_args_types_and_is_empty(
        self,
    ) -> None:
        parser = _build_parser(include_types=False)
        for flag in ("-t", "--type", "--tree", "-T", "--not-type", "--type-not"):
            with self.assertRaises(SystemExit) as cm:
                with redirect_stderr(io.StringIO()):
                    parser.parse_args([flag, "plans"])
            self.assertEqual(cm.exception.code, 2, flag)

        ns = argparse.Namespace(types=["ipd", "spec"], not_types=["backlog"])
        spec_ignored = sel.parse_selector_namespace(ns, include_types=False)
        self.assertTrue(spec_ignored.is_empty)
        self.assertEqual(spec_ignored.types, frozenset())
        self.assertEqual(spec_ignored.not_types, frozenset())

        spec_empty = sel.parse_selector_namespace(argparse.Namespace())
        self.assertTrue(spec_empty.is_empty)

    def test_attention_parser_delegates_match_selectors(self) -> None:
        self.assertIs(att.TYPE_ALIASES, sel.TYPE_ALIASES)
        self.assertEqual(
            att.parse_type_filters(["ipd,survey", "bk"]),
            sel.parse_type_filters(["ipd,survey", "bk"]),
        )
        self.assertEqual(
            att.parse_filter_tokens(["Foo, Bar"]),
            sel.parse_filter_tokens(["Foo, Bar"]),
        )
        self.assertEqual(
            att.parse_status_filters(["to_review"]),
            sel.parse_status_filters(["to_review"]),
        )
        self.assertEqual(
            att.parse_priority_filters(["med,high"]),
            sel.parse_priority_filters(["med,high"]),
        )
        self.assertEqual(
            att.parse_readiness_filters(["go_pending_approval"]),
            sel.parse_readiness_filters(["go_pending_approval"]),
        )


@pytest.mark.core
class DateAndTimeExpressionTests(unittest.TestCase):
    """Covers E-02 / V-02 expression grammar: exact, prefix, ranges, comparators with local
    day boundaries, relative windows (d/h/m=minutes), and verbatim-token ValueErrors."""

    def test_parse_date_expr_forms(self) -> None:
        exact_compact = sel.parse_date_expr("20261122")
        exact_iso = sel.parse_date_expr("2026-11-22")
        self.assertTrue(exact_compact.matches(date(2026, 11, 22)))
        self.assertFalse(exact_compact.matches(date(2026, 11, 21)))
        self.assertFalse(exact_compact.matches(date(2026, 11, 23)))
        self.assertTrue(exact_iso.matches(date(2026, 11, 22)))

        year_prefix = sel.parse_date_expr("2026")
        self.assertTrue(year_prefix.matches(date(2026, 1, 1)))
        self.assertTrue(year_prefix.matches(date(2026, 12, 31)))
        self.assertFalse(year_prefix.matches(date(2025, 12, 31)))
        self.assertFalse(year_prefix.matches(date(2027, 1, 1)))

        month_prefix = sel.parse_date_expr("202611")
        self.assertTrue(month_prefix.matches(date(2026, 11, 1)))
        self.assertTrue(month_prefix.matches(date(2026, 11, 30)))
        self.assertFalse(month_prefix.matches(date(2026, 10, 31)))
        self.assertFalse(month_prefix.matches(date(2026, 12, 1)))

        closed = sel.parse_date_expr("20261101..20261115")
        self.assertTrue(closed.matches(date(2026, 11, 1)))
        self.assertTrue(closed.matches(date(2026, 11, 15)))
        self.assertFalse(closed.matches(date(2026, 10, 31)))
        self.assertFalse(closed.matches(date(2026, 11, 16)))

        open_end = sel.parse_date_expr("20261101..")
        self.assertTrue(open_end.matches(date(2026, 11, 1)))
        self.assertTrue(open_end.matches(date(2030, 1, 1)))
        self.assertFalse(open_end.matches(date(2026, 10, 31)))

        open_start = sel.parse_date_expr("..20261115")
        self.assertTrue(open_start.matches(date(2020, 1, 1)))
        self.assertTrue(open_start.matches(date(2026, 11, 15)))
        self.assertFalse(open_start.matches(date(2026, 11, 16)))

        self.assertTrue(sel.parse_date_expr(">=20261122").matches(date(2026, 11, 22)))
        self.assertFalse(sel.parse_date_expr(">=20261122").matches(date(2026, 11, 21)))
        self.assertTrue(sel.parse_date_expr("<=20261122").matches(date(2026, 11, 22)))
        self.assertFalse(sel.parse_date_expr("<=20261122").matches(date(2026, 11, 23)))
        self.assertTrue(sel.parse_date_expr(">20261122").matches(date(2026, 11, 23)))
        self.assertFalse(sel.parse_date_expr(">20261122").matches(date(2026, 11, 22)))
        self.assertTrue(sel.parse_date_expr("<20261122").matches(date(2026, 11, 21)))
        self.assertFalse(sel.parse_date_expr("<20261122").matches(date(2026, 11, 22)))

    def test_parse_time_expr_local_day_boundaries(self) -> None:
        day_before_end = datetime(2026, 11, 21, 23, 59, 59).astimezone()
        day_start = datetime(2026, 11, 22, 0, 0, 0).astimezone()
        day_midday = datetime(2026, 11, 22, 12, 30, 0).astimezone()
        day_end = datetime(2026, 11, 22, 23, 59, 59).astimezone()
        next_day_start = datetime(2026, 11, 23, 0, 0, 0).astimezone()

        exact = sel.parse_time_expr("20261122")
        self.assertFalse(exact.matches(day_before_end))
        self.assertTrue(exact.matches(day_start))
        self.assertTrue(exact.matches(day_midday))
        self.assertTrue(exact.matches(day_end))
        self.assertFalse(exact.matches(next_day_start))

        # <=YYYYMMDD includes the entire local day (strictly before 00:00:00 of next day).
        le = sel.parse_time_expr("<=20261122")
        self.assertTrue(le.matches(day_before_end))
        self.assertTrue(le.matches(day_start))
        self.assertTrue(le.matches(day_midday))
        self.assertTrue(le.matches(day_end))
        self.assertFalse(le.matches(next_day_start))

        # >YYYYMMDD excludes the entire local day (from 00:00:00 of next day onward).
        gt = sel.parse_time_expr(">20261122")
        self.assertFalse(gt.matches(day_start))
        self.assertFalse(gt.matches(day_midday))
        self.assertFalse(gt.matches(day_end))
        self.assertTrue(gt.matches(next_day_start))

        # >=YYYYMMDD matches from 00:00:00 of that day onward.
        ge = sel.parse_time_expr(">=20261122")
        self.assertFalse(ge.matches(day_before_end))
        self.assertTrue(ge.matches(day_start))
        self.assertTrue(ge.matches(day_midday))

        # <YYYYMMDD matches strictly before 00:00:00 of that day.
        lt = sel.parse_time_expr("<20261122")
        self.assertTrue(lt.matches(day_before_end))
        self.assertFalse(lt.matches(day_start))
        self.assertFalse(lt.matches(day_midday))

        # Also check UTC-converted equivalents produce identical answers.
        self.assertTrue(le.matches(day_midday.astimezone(timezone.utc)))
        self.assertFalse(gt.matches(day_midday.astimezone(timezone.utc)))

        # Prefix and ranges on timestamps.
        self.assertTrue(sel.parse_time_expr("202611").matches(day_midday))
        self.assertTrue(sel.parse_time_expr("20261120..20261122").matches(day_midday))
        self.assertFalse(
            sel.parse_time_expr("20261120..20261122").matches(next_day_start)
        )
        self.assertTrue(sel.parse_time_expr("20261122..").matches(day_start))
        self.assertTrue(sel.parse_time_expr("..20261122").matches(day_end))

    def test_parse_time_expr_relative_windows_days_hours_minutes(self) -> None:
        fixed_now = datetime(2026, 11, 22, 15, 0, 0, tzinfo=timezone.utc)

        expr_7d = sel.parse_time_expr("7d")
        self.assertTrue(expr_7d.matches(fixed_now - timedelta(days=7), now=fixed_now))
        self.assertTrue(expr_7d.matches(fixed_now - timedelta(days=3), now=fixed_now))
        self.assertFalse(
            expr_7d.matches(fixed_now - timedelta(days=7, seconds=1), now=fixed_now)
        )

        expr_24h = sel.parse_time_expr("24h")
        self.assertTrue(
            expr_24h.matches(fixed_now - timedelta(hours=23), now=fixed_now)
        )
        self.assertFalse(
            expr_24h.matches(fixed_now - timedelta(hours=24, seconds=1), now=fixed_now)
        )

        # `m` means MINUTES (not months).
        expr_30m = sel.parse_time_expr("30m")
        self.assertTrue(
            expr_30m.matches(fixed_now - timedelta(minutes=29), now=fixed_now)
        )
        self.assertTrue(
            expr_30m.matches(fixed_now - timedelta(minutes=30), now=fixed_now)
        )
        self.assertFalse(
            expr_30m.matches(fixed_now - timedelta(minutes=31), now=fixed_now)
        )

    def test_invalid_expressions_raise_value_error_quoting_verbatim_token(self) -> None:
        bad_date_tokens = [
            "2026-13-40",
            "2026-02-29",
            "7d",
            "24h",
            "30m",
            "0d",
            "-7d",
            "..",
            "20261115..20261101",
            "NotADate",
            "",
        ]
        for tok in bad_date_tokens:
            with self.assertRaises(ValueError, msg=f"date token {tok!r}") as cm:
                sel.parse_date_expr(tok)
            self.assertIn(tok, str(cm.exception))

        bad_time_tokens = [
            "0d",
            "0h",
            "0m",
            "-7d",
            "-24h",
            "7w",
            "7M",
            "7x",
            "..",
            "20261115..20261101",
            "2026-13-40",
            "BadToken",
            "",
        ]
        for tok in bad_time_tokens:
            with self.assertRaises(ValueError, msg=f"time token {tok!r}") as cm:
                sel.parse_time_expr(tok)
            self.assertIn(tok, str(cm.exception))

        # parse_selector_namespace preserves case of invalid tokens verbatim.
        ns = argparse.Namespace(date=["BadDateToken"])
        with self.assertRaises(ValueError) as cm_ns:
            sel.parse_selector_namespace(ns)
        self.assertIn("BadDateToken", str(cm_ns.exception))


class BatchedArtifactTimestampsTests(unittest.TestCase):
    """Covers E-02 / V-02 timestamp resolution: git commits surviving os.utime, git mv
    rename chains keeping original created time, dirty tracked files, untracked/non-git
    stat fallback, missing paths omitted, and single-vs-batch consistency."""

    @pytest.mark.core
    def test_git_commits_utime_rename_dirty_untracked_and_missing(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            _init_git_repo(repo)
            pending = repo / ".aw" / "records" / "plans" / "pending"
            executed = repo / ".aw" / "records" / "plans" / "executed"
            pending.mkdir(parents=True)
            executed.mkdir(parents=True)

            t1 = datetime(2026, 1, 10, 12, 0, 0, tzinfo=timezone.utc)
            t3 = datetime(2026, 3, 20, 9, 45, 0, tzinfo=timezone.utc)

            # File A: created at t1, modified in Feb, then git mv to executed at t3.
            a_pending = pending / "20260110-demo-01-aaa111-alpha.ipd.md"
            a_executed = executed / "20260110-demo-01-aaa111-alpha.ipd.md"
            a_pending.write_text(
                "# IPD: Alpha\n\nInitial content for rename tracking.\n",
                encoding="utf-8",
            )
            _git(repo, ["add", str(a_pending.relative_to(repo))])
            _commit_at(repo, "2026-01-10T12:00:00Z", "add alpha")

            a_pending.write_text(
                "# IPD: Alpha\n\nInitial content for rename tracking.\nUpdated line.\n",
                encoding="utf-8",
            )
            _git(repo, ["add", str(a_pending.relative_to(repo))])
            _commit_at(repo, "2026-02-15T14:30:00Z", "modify alpha")

            _git(
                repo,
                [
                    "mv",
                    str(a_pending.relative_to(repo)),
                    str(a_executed.relative_to(repo)),
                ],
            )
            _commit_at(repo, "2026-03-20T09:45:00Z", "finalize alpha")

            # File B: created at t1, later dirty on disk without commit.
            b_path = pending / "20260110-demo-02-bbb222-beta.ipd.md"
            b_path.write_text("# IPD: Beta\n", encoding="utf-8")
            _git(repo, ["add", str(b_path.relative_to(repo))])
            _commit_at(repo, "2026-01-10T12:00:00Z", "add beta")

            # Scramble disk mtime on clean tracked file A; git times must win.
            utime_decoy = datetime(2020, 5, 5, 0, 0, 0, tzinfo=timezone.utc).timestamp()
            os.utime(a_executed, (utime_decoy, utime_decoy))

            # Modify tracked file B on disk and pin its disk mtime.
            b_path.write_text("# IPD: Beta\nUncommitted edit.\n", encoding="utf-8")
            dirty_mtime = datetime(2026, 6, 1, 8, 0, 0, tzinfo=timezone.utc)
            os.utime(b_path, (dirty_mtime.timestamp(), dirty_mtime.timestamp()))

            # File C: untracked file inside git repo -> stat fallback.
            c_path = pending / "20260401-demo-03-ccc333-gamma.ipd.md"
            c_path.write_text("# IPD: Gamma untracked\n", encoding="utf-8")
            c_mtime = datetime(2026, 4, 2, 10, 0, 0, tzinfo=timezone.utc)
            os.utime(c_path, (c_mtime.timestamp(), c_mtime.timestamp()))

            rel_a = a_executed.relative_to(repo).as_posix()
            rel_b = b_path.relative_to(repo).as_posix()
            rel_c = c_path.relative_to(repo).as_posix()
            rel_missing = ".aw/records/plans/pending/does-not-exist.ipd.md"
            rel_lane = "lane:aw/lane/synthetic"

            times = sel.batched_artifact_timestamps(
                repo, [rel_a, rel_b, rel_c, rel_missing, rel_lane]
            )

            # A: git mv kept original created time t1 and updated modified time to t3.
            self.assertIn(rel_a, times)
            self.assertEqual(times[rel_a].source, "git")
            self.assertEqual(times[rel_a].created, t1)
            self.assertEqual(times[rel_a].modified, t3)

            # B: dirty tracked file keeps git created time t1, uses stat mtime for modified.
            self.assertIn(rel_b, times)
            self.assertEqual(times[rel_b].source, "git")
            self.assertEqual(times[rel_b].created, t1)
            self.assertEqual(
                int(times[rel_b].modified.timestamp()), int(dirty_mtime.timestamp())
            )

            # C: untracked uses stat fallback.
            self.assertIn(rel_c, times)
            self.assertEqual(times[rel_c].source, "stat")
            self.assertEqual(
                int(times[rel_c].modified.timestamp()), int(c_mtime.timestamp())
            )

            # Missing and synthetic paths omitted cleanly.
            self.assertNotIn(rel_missing, times)
            self.assertNotIn(rel_lane, times)

    @pytest.mark.core
    def test_non_git_directory_uses_stat_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            f = (
                root
                / ".aw"
                / "records"
                / "plans"
                / "pending"
                / "20260501-s-01-aaa111-a.ipd.md"
            )
            f.parent.mkdir(parents=True)
            f.write_text("# IPD: No git\n", encoding="utf-8")
            ts = datetime(2026, 5, 2, 12, 0, 0, tzinfo=timezone.utc)
            os.utime(f, (ts.timestamp(), ts.timestamp()))

            rel = f.relative_to(root).as_posix()
            times = sel.batched_artifact_timestamps(root, [rel, "missing.md"])
            self.assertEqual(set(times.keys()), {rel})
            self.assertEqual(times[rel].source, "stat")
            self.assertEqual(int(times[rel].modified.timestamp()), int(ts.timestamp()))

    def test_single_path_matches_50_path_batch(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            _init_git_repo(repo)
            plans = repo / ".aw" / "records" / "plans" / "pending"
            plans.mkdir(parents=True)

            rels: list[str] = []
            for idx in range(50):
                p = plans / f"20260101-bulk-{idx:02d}-a{idx:05d}-item-{idx}.ipd.md"
                p.write_text(f"# IPD: Item {idx}\n", encoding="utf-8")
                rels.append(p.relative_to(repo).as_posix())
            _git(repo, ["add", "."])
            _commit_at(repo, "2026-01-15T10:00:00Z", "add 50 items")

            # Rename item 17 in a second commit to verify rename tracking inside a 50-path batch.
            old_17 = plans / "20260101-bulk-17-a00017-item-17.ipd.md"
            exec_dir = repo / ".aw" / "records" / "plans" / "executed"
            exec_dir.mkdir(parents=True)
            new_17 = exec_dir / "20260101-bulk-17-a00017-item-17.ipd.md"
            _git(
                repo,
                ["mv", str(old_17.relative_to(repo)), str(new_17.relative_to(repo))],
            )
            _commit_at(repo, "2026-02-20T16:00:00Z", "move item 17")
            rels[17] = new_17.relative_to(repo).as_posix()

            batch = sel.batched_artifact_timestamps(repo, rels)
            self.assertEqual(len(batch), 50)

            for check_rel in (rels[0], rels[17], rels[49]):
                alone = sel.batched_artifact_timestamps(repo, [check_rel])
                self.assertEqual(alone[check_rel], batch[check_rel])

    @pytest.mark.core
    def test_companion_records_git_root_maps_back_to_caller_rel_paths(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            project = base / "myproj"
            companion = base / "myproj.aw"
            records = companion / "records"
            pending = records / "plans" / "pending"
            project.mkdir(parents=True)
            pending.mkdir(parents=True)

            # Configure companion records placement via project.json + local.json.
            cfg_dir = project / ".aw" / "config"
            cfg_dir.mkdir(parents=True)
            (cfg_dir / "project.json").write_text(
                json.dumps(
                    {
                        "schema_version": 2,
                        "preset": "public-target-private-companion",
                        "delivery_mode": "tracked",
                        "records_backend": "companion",
                        "git_policies": {"records": "companion-git"},
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            (cfg_dir / "local.json").write_text(
                json.dumps({"companion_dir": companion.resolve().as_posix()}) + "\n",
                encoding="utf-8",
            )

            _init_git_repo(companion)
            plan = pending / "20260701-comp-01-aaa111-companion.ipd.md"
            plan.write_text("# IPD: Companion\n", encoding="utf-8")
            _git(companion, ["add", str(plan.relative_to(companion))])
            _commit_at(companion, "2026-07-01T15:00:00Z", "add companion plan")
            os.utime(plan, (1600000000, 1600000000))

            caller_rel = (
                ".aw/records/plans/pending/20260701-comp-01-aaa111-companion.ipd.md"
            )
            times = sel.batched_artifact_timestamps(project, [caller_rel])
            self.assertIn(caller_rel, times)
            self.assertEqual(times[caller_rel].source, "git")
            self.assertEqual(
                times[caller_rel].created,
                datetime(2026, 7, 1, 15, 0, 0, tzinfo=timezone.utc),
            )
            self.assertEqual(
                times[caller_rel].modified,
                datetime(2026, 7, 1, 15, 0, 0, tzinfo=timezone.utc),
            )


@pytest.mark.core
class FilterRecordsParityAndSemanticsTests(unittest.TestCase):
    """Covers E-03 / V-03: filter_records parity with attention.matches_* and combined
    include/exclude semantics including non-clustered dates and absent timestamps."""

    def _sample_items(self) -> list[att.Item]:
        return [
            att.Item(
                id="aaa111",
                path=".aw/records/plans/pending/20261120-alpha-01-aaa111-first.ipd.md",
                tree="plans",
                native_status="to-review",
                attention_class=A.READY,
                gate=None,
                last_history_at="2026-11-20",
                priority="high",
                readiness="go-pending-approval",
            ),
            att.Item(
                id="bbb222",
                path=".aw/records/plans/executed/20261110-beta-01-bbb222-second.ipd.md",
                tree="plans",
                native_status="executed",
                attention_class=A.DONE,
                gate=None,
                last_history_at="2026-11-12",
                priority="medium",
                readiness="go",
            ),
            att.Item(
                id="ccc333",
                path=".aw/records/backlog/open/20261122-legacy-nonclustered.md",
                tree="backlog",
                native_status="open",
                attention_class=A.READY,
                gate=None,
                last_history_at="2026-11-22",
                priority=None,
                readiness=None,
            ),
            att.Item(
                id="ddd444",
                path=".aw/records/specs/draft/undated-spec.spec.md",
                tree="specs",
                native_status="draft",
                attention_class=A.READY,
                gate=None,
                last_history_at=None,
                priority="-",
                readiness="-",
            ),
            att.Item(
                id="eee555",
                path=".aw/records/plans/pending/20261005-alpha-02-eee555-third.ipd.md",
                tree="plans",
                native_status="approved",
                attention_class=A.READY,
                gate=None,
                last_history_at="2026-10-06",
                priority="low",
                readiness="no-go",
            ),
        ]

    def test_parity_with_attention_matchers(self) -> None:
        items = self._sample_items()

        for raw_status in (["to_review"], ["done"], ["ready"], ["draft,approved"]):
            att_filters = att.parse_status_filters(raw_status)
            expected = [it for it in items if att.matches_status(it, att_filters)]
            spec = sel.SelectorSpec(
                statuses=frozenset(sel.parse_status_filters(raw_status))
            )
            self.assertEqual(sel.filter_records(items, spec), expected, raw_status)

        for raw_prio in (["med"], ["high,low"], ["none"], ["-"]):
            att_filters = att.parse_priority_filters(raw_prio)
            expected = [it for it in items if att.matches_priority(it, att_filters)]
            spec = sel.SelectorSpec(
                priorities=frozenset(sel.parse_priority_filters(raw_prio))
            )
            self.assertEqual(sel.filter_records(items, spec), expected, raw_prio)

        for raw_rd in (["go_pending_approval"], ["go"], ["none"], ["-"], ["no-go"]):
            att_filters = att.parse_readiness_filters(raw_rd)
            expected = [it for it in items if att.matches_readiness(it, att_filters)]
            spec = sel.SelectorSpec(
                readiness=frozenset(sel.parse_readiness_filters(raw_rd))
            )
            self.assertEqual(sel.filter_records(items, spec), expected, raw_rd)

    def test_combined_include_exclude_nonclustered_date_and_absent_values(self) -> None:
        items = self._sample_items()
        parser = _build_parser()

        # Non-clustered 20261122-legacy-nonclustered.md matches -d 20261122; undated spec does not.
        spec_date = sel.parse_selector_namespace(parser.parse_args(["-d", "20261122"]))
        self.assertEqual(
            [it.id for it in sel.filter_records(items, spec_date)], ["ccc333"]
        )

        # Exclude -D 202611 removes Nov items but does NOT exclude undated-spec.spec.md.
        spec_not_date = sel.parse_selector_namespace(
            parser.parse_args(["-D", "202611"])
        )
        self.assertEqual(
            [it.id for it in sel.filter_records(items, spec_not_date)],
            ["ddd444", "eee555"],
        )

        # AND across dimensions + OR within dimension + exclusion wins.
        spec_combo = sel.parse_selector_namespace(
            parser.parse_args(["-t", "plans", "--sid", "alpha", "-P", "low"])
        )
        self.assertEqual(
            [it.id for it in sel.filter_records(items, spec_combo)], ["aaa111"]
        )

        # Precomputed times map: absent item (ddd444) does not match include and is not excluded by exclude.
        fixed_now = datetime(2026, 11, 22, 12, 0, 0, tzinfo=timezone.utc)
        times_map = {
            items[0].path: sel.ArtifactTimes(
                created=fixed_now - timedelta(days=5),
                modified=fixed_now - timedelta(hours=2),
                source="git",
            ),
            items[1].path: sel.ArtifactTimes(
                created=fixed_now - timedelta(days=20),
                modified=fixed_now - timedelta(days=10),
                source="git",
            ),
            items[2].path: sel.ArtifactTimes(
                created=fixed_now - timedelta(days=1),
                modified=fixed_now - timedelta(minutes=15),
                source="stat",
            ),
            # items[3] (ddd444) deliberately absent from times_map
            items[4].path: sel.ArtifactTimes(
                created=fixed_now - timedelta(days=40),
                modified=fixed_now - timedelta(days=30),
                source="git",
            ),
        }

        spec_recent = sel.parse_selector_namespace(
            parser.parse_args(["--mtime", "24h"])
        )
        self.assertEqual(
            [
                it.id
                for it in sel.filter_records(
                    items, spec_recent, now=fixed_now, times=times_map
                )
            ],
            ["aaa111", "ccc333"],
        )

        spec_not_recent = sel.parse_selector_namespace(
            parser.parse_args(["--not-mtime", "24h"])
        )
        self.assertEqual(
            [
                it.id
                for it in sel.filter_records(
                    items, spec_not_recent, now=fixed_now, times=times_map
                )
            ],
            ["bbb222", "ddd444", "eee555"],
        )

        spec_ctime_inc = sel.parse_selector_namespace(
            parser.parse_args(["--ctime", "7d"])
        )
        self.assertEqual(
            [
                it.id
                for it in sel.filter_records(
                    items, spec_ctime_inc, now=fixed_now, times=times_map
                )
            ],
            ["aaa111", "ccc333"],
        )

        spec_ctime_exc = sel.parse_selector_namespace(
            parser.parse_args(["--not-ctime", "7d"])
        )
        self.assertEqual(
            [
                it.id
                for it in sel.filter_records(
                    items, spec_ctime_exc, now=fixed_now, times=times_map
                )
            ],
            ["bbb222", "ddd444", "eee555"],
        )


@pytest.mark.core
class DestPrefixAndSelectorRecordsTests(unittest.TestCase):
    """Covers 13nor-yaz62 E-05 / V-05: dest_prefix isolation, legacy status_not fallback,
    include_types=False, and metadata_schema: 2 + legacy selector_records adapter."""

    def test_dest_prefix_isolates_selector_dests(self) -> None:
        parser = argparse.ArgumentParser(prog="aw set", allow_abbrev=False)
        parser.add_argument("--priority-write", dest="priority", default=None)
        parser.add_argument("--status-write", dest="status", default=None)
        sel.add_selector_args(
            parser, include_types=True, allow_set_alias=False, dest_prefix="sel_"
        )

        ns = parser.parse_args(["-p", "high", "-s", "draft", "--sid", "alpha"])
        self.assertIsNone(ns.priority)
        self.assertIsNone(ns.status)
        self.assertEqual(ns.sel_priority, ["high"])
        self.assertEqual(ns.sel_status, ["draft"])
        self.assertEqual(ns.sel_set_id, ["alpha"])

        spec = sel.parse_selector_namespace(ns, dest_prefix="sel_")
        self.assertEqual(spec.priorities, frozenset({"high"}))
        self.assertEqual(spec.statuses, frozenset({"draft"}))
        self.assertEqual(spec.set_ids, frozenset({"alpha"}))

        # Unprefixed parse must NOT see sel_* attributes.
        unprefixed = sel.parse_selector_namespace(ns)
        self.assertTrue(unprefixed.is_empty)

        # Canonical CLI formatter emits canonical long flags.
        self.assertEqual(
            sel.selector_cli_args(ns, dest_prefix="sel_"),
            ["--status", "draft", "--priority", "high", "--set-id", "alpha"],
        )

    def test_default_prefix_and_legacy_status_not_fallback(self) -> None:
        parser = _build_parser()
        ns = parser.parse_args(["-s", "approved", "-S", "done", "-p", "med"])
        self.assertEqual(ns.status, ["approved"])
        self.assertEqual(ns.not_status, ["done"])
        self.assertEqual(ns.priority, ["med"])

        # Hand-constructed namespace with legacy status_not (and no not_status) works when dest_prefix=="".
        legacy_ns = argparse.Namespace(
            types=["plans"], status=["open"], status_not=["done"]
        )
        spec_default = sel.parse_selector_namespace(legacy_ns)
        self.assertEqual(spec_default.types, frozenset({"plans"}))
        self.assertEqual(spec_default.statuses, frozenset({"open"}))
        self.assertEqual(spec_default.not_statuses, frozenset({"done"}))

        # include_types=False ignores args.types.
        spec_no_types = sel.parse_selector_namespace(legacy_ns, include_types=False)
        self.assertEqual(spec_no_types.types, frozenset())
        self.assertEqual(spec_no_types.not_statuses, frozenset({"done"}))

        # Prefixed parse does NOT inherit unprefixed legacy status_not.
        spec_prefixed = sel.parse_selector_namespace(legacy_ns, dest_prefix="sel_")
        self.assertTrue(spec_prefixed.is_empty)

    def test_selector_records_schema2_log_and_legacy_inline(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            (repo / ".aw" / "config").mkdir(parents=True)
            (repo / ".aw" / "config" / "project.json").write_text(
                json.dumps({"schema_version": 2, "metadata_schema": 2}) + "\n",
                encoding="utf-8",
            )
            records = repo / ".aw" / "records"
            meta_dir = records / "meta"
            (records / "plans" / "pending").mkdir(parents=True)
            (records / "specs" / "to-review").mkdir(parents=True)
            (records / "backlog" / "open").mkdir(parents=True)
            meta_dir.mkdir(parents=True)

            # Schema 2 plan: body has ONLY id + status; priority, readiness, set live in meta/<id6>.jsonl.
            plan_s2 = (
                records
                / "plans"
                / "pending"
                / "20261122-selset-01-aaa111-schema2-plan.ipd.md"
            )
            plan_s2.write_text(
                "---\nid: aaa111\nstatus: reviewed\n---\n# IPD: Schema2 plan\n",
                encoding="utf-8",
            )
            (meta_dir / "aaa111.jsonl").write_text(
                json.dumps(
                    {
                        "v": 1,
                        "seq": 0,
                        "append": 0,
                        "op": "checkpoint",
                        "at": "2026-11-22T00:00:00Z",
                        "actor": {"tool": "test"},
                        "path": "plans/pending/20261122-selset-01-aaa111-schema2-plan.ipd.md",
                        "fields": {
                            "id": "aaa111",
                            "type": "ipd",
                            "status": "reviewed",
                            "priority": "high",
                            "readiness": "go-pending-approval",
                            "set": "selset",
                        },
                    }
                )
                + "\n",
                encoding="utf-8",
            )

            # Schema 2 spec: body has ONLY id + status; priority lives in meta/<id6>.jsonl.
            spec_s2 = (
                records
                / "specs"
                / "to-review"
                / "20261122-bbb222-01-bbb222-schema2-spec.spec.md"
            )
            spec_s2.write_text(
                "---\nid: bbb222\nstatus: to-review\n---\n# Spec: Schema2 spec\n",
                encoding="utf-8",
            )
            (meta_dir / "bbb222.jsonl").write_text(
                json.dumps(
                    {
                        "v": 1,
                        "seq": 0,
                        "append": 0,
                        "op": "checkpoint",
                        "at": "2026-11-22T00:00:00Z",
                        "actor": {"tool": "test"},
                        "path": "specs/to-review/20261122-bbb222-01-bbb222-schema2-spec.spec.md",
                        "fields": {
                            "id": "bbb222",
                            "type": "spec",
                            "status": "to-review",
                            "priority": "medium",
                        },
                    }
                )
                + "\n",
                encoding="utf-8",
            )

            # Schema 2 backlog item: body has ONLY id + status; priority in meta/<id6>.jsonl.
            bk_s2 = (
                records
                / "backlog"
                / "open"
                / "20261122-ccc333-01-ccc333-schema2-item.backlog.md"
            )
            bk_s2.write_text(
                "---\nid: ccc333\nstatus: open\n---\n# Backlog: Schema2 item\n",
                encoding="utf-8",
            )
            (meta_dir / "ccc333.jsonl").write_text(
                json.dumps(
                    {
                        "v": 1,
                        "seq": 0,
                        "append": 0,
                        "op": "checkpoint",
                        "at": "2026-11-22T00:00:00Z",
                        "actor": {"tool": "test"},
                        "path": "backlog/open/20261122-ccc333-01-ccc333-schema2-item.backlog.md",
                        "fields": {
                            "id": "ccc333",
                            "type": "backlog",
                            "status": "open",
                            "priority": "low",
                        },
                    }
                )
                + "\n",
                encoding="utf-8",
            )

            recs = sel.selector_records(repo, [plan_s2, spec_s2, bk_s2])
            by_id = {r.id: r for r in recs}

            self.assertEqual(set(by_id.keys()), {"aaa111", "bbb222", "ccc333"})
            self.assertEqual(by_id["aaa111"].tree, "plans")
            self.assertEqual(by_id["aaa111"].native_status, "reviewed")
            self.assertEqual(by_id["aaa111"].attention_class, A.READY)
            self.assertEqual(by_id["aaa111"].priority, "high")
            self.assertEqual(by_id["aaa111"].readiness, "go-pending-approval")

            self.assertEqual(by_id["bbb222"].tree, "specs")
            self.assertEqual(by_id["bbb222"].native_status, "to-review")
            self.assertEqual(by_id["bbb222"].attention_class, A.READY)
            self.assertEqual(by_id["bbb222"].priority, "medium")
            self.assertIsNone(by_id["bbb222"].readiness)

            self.assertEqual(by_id["ccc333"].tree, "backlog")
            self.assertEqual(by_id["ccc333"].native_status, "open")
            self.assertEqual(by_id["ccc333"].attention_class, A.READY)
            self.assertEqual(by_id["ccc333"].priority, "low")
            self.assertIsNone(by_id["ccc333"].readiness)

            # Filtering works seamlessly over the returned SelectorRecord list.
            high_plans = sel.filter_records(
                recs,
                sel.SelectorSpec(
                    types=frozenset({"plans"}),
                    priorities=frozenset({"high"}),
                    readiness=frozenset({"go-pending-approval"}),
                ),
                repo_root=repo,
            )
            self.assertEqual([r.id for r in high_plans], ["aaa111"])

        # Legacy inline-metadata repo (no metadata log).
        with tempfile.TemporaryDirectory() as td_leg:
            leg_repo = Path(td_leg)
            leg_plans = leg_repo / ".aw" / "records" / "plans" / "pending"
            leg_plans.mkdir(parents=True)
            plan_legacy = leg_plans / "20261015-legset-01-ddd444-legacy-plan.ipd.md"
            plan_legacy.write_text(
                "# IPD: Legacy plan\n"
                "- Id: ddd444\n"
                "- Status: approved\n"
                "- Priority: high\n"
                "- Readiness: go\n"
                "- Set: legset\n",
                encoding="utf-8",
            )
            leg_recs = sel.selector_records(leg_repo, [plan_legacy])
            self.assertEqual(len(leg_recs), 1)
            rec = leg_recs[0]
            self.assertEqual(rec.id, "ddd444")
            self.assertEqual(rec.tree, "plans")
            self.assertEqual(rec.native_status, "approved")
            self.assertEqual(rec.attention_class, A.READY)
            self.assertEqual(rec.priority, "high")
            self.assertEqual(rec.readiness, "go")


class WholeSetSelectorParityTests(unittest.TestCase):
    """45qob-cuk24 E-05 / V-05: whole-Set cross-command parity across aw att, aw find plans,
    aw search, aw partition, aw show, aw ipd board, and oc_runipd, plus exempt runs/runners flags."""

    _td: tempfile.TemporaryDirectory[str]
    _repo: Path

    @classmethod
    def setUpClass(cls) -> None:
        from tests.record_builder import RecordBuilder
        from tests.repo_template import copy_template_repo

        cls._td = tempfile.TemporaryDirectory(prefix="aw_sel_parity_")
        repo = copy_template_repo(Path(cls._td.name) / "repo")
        (repo / ".gitignore").write_text(
            ".aw/state/\n.aw/worktrees/\n.aw/records/runs/\n", encoding="utf-8"
        )
        cfg_dir = repo / ".aw" / "config"
        cfg_dir.mkdir(parents=True, exist_ok=True)
        (cfg_dir / "project.json").write_text(
            json.dumps({"metadata_schema": 2}, indent=2) + "\n", encoding="utf-8"
        )
        rb = RecordBuilder(repo)
        rb.plan(
            id6="hi2601",
            title="PARITY_NEEDLE High Demo 2026",
            when="2026-11-22",
            set_name="demo",
            order=1,
            status="approved",
            priority="high",
            readiness="go-pending-approval",
            approval="2026-11-22, recorded via aw ipd set: status set to approved",
        )
        rb.plan(
            id6="lo2602",
            title="PARITY_NEEDLE Low Other 2026",
            when="2026-11-22",
            set_name="other",
            order=1,
            status="approved",
            priority="low",
            readiness="go-pending-approval",
            approval="2026-11-22, recorded via aw ipd set: status set to approved",
        )
        rb.plan(
            id6="me2503",
            title="PARITY_NEEDLE Medium Demo 2025",
            when="2025-10-15",
            set_name="demo",
            order=2,
            status="approved",
            priority="medium",
            readiness="go-pending-approval",
            approval="2025-10-15, recorded via aw ipd set: status set to approved",
        )
        rb.plan(
            id6="hi2504",
            title="PARITY_NEEDLE High Other 2025",
            when="2025-10-15",
            set_name="other",
            order=2,
            status="approved",
            priority="high",
            readiness="go-pending-approval",
            approval="2025-10-15, recorded via aw ipd set: status set to approved",
        )
        _git(repo, ["add", "-A"])
        _git(repo, ["commit", "-m", "seed parity fixture"])
        cls._repo = repo

    @classmethod
    def tearDownClass(cls) -> None:
        cls._td.cleanup()

    def _id6_from_path(self, path_str: str) -> str:
        from agent_workflows import artifact_naming

        m = artifact_naming.parse_clustered(Path(path_str).name)
        self.assertIsNotNone(m, f"unparseable artifact path: {path_str}")
        assert m is not None
        return m.group("id6")

    def _assert_seven_surface_parity(
        self, cases: list[tuple[str, list[str], set[str]]]
    ) -> None:
        import contextlib

        from agent_workflows import cli
        from agent_workflows.runners import oc as oc_runipd

        repo = self._repo

        def _run_cli(argv: list[str]) -> tuple[int, str, str]:
            out, err = io.StringIO(), io.StringIO()
            with (
                contextlib.redirect_stdout(out),
                contextlib.redirect_stderr(err),
            ):
                rc = cli.main(argv)
            return rc, out.getvalue(), err.getvalue()

        for slug, flags, expected in cases:
            with self.subTest(filter=slug):
                rc, out, err = _run_cli(
                    ["att", "--dir", str(repo), "--format", "json", *flags]
                )
                self.assertEqual(rc, 0, f"att {slug}: {err}")
                att_ids = {it["id"] for it in json.loads(out)["items"]}

                rc, out, err = _run_cli(
                    [
                        "find",
                        "plans",
                        "--dir",
                        str(repo),
                        "--agent",
                        *flags,
                    ]
                )
                self.assertEqual(rc, 0, f"find {slug}: {err}")
                find_recs = [
                    json.loads(line) for line in out.splitlines() if line.strip()
                ]
                find_ids = {
                    rec["id6"]
                    for rec in find_recs
                    if rec.get("kind") == "item" and rec.get("id6")
                }

                rc, out, err = _run_cli(
                    [
                        "search",
                        "PARITY_NEEDLE",
                        "--dir",
                        str(repo),
                        "--json",
                        *flags,
                    ]
                )
                self.assertEqual(rc, 0, f"search {slug}: {err}")
                search_ids = {
                    self._id6_from_path(p) for p in json.loads(out)["data"]["files"]
                }

                rc, out, err = _run_cli(
                    [
                        "partition",
                        "-t",
                        "plans",
                        "--allow-partial-sets",
                        "--dir",
                        str(repo),
                        "--json",
                        *flags,
                    ]
                )
                self.assertEqual(rc, 0, f"partition {slug}: {err}")
                part_ids = {id6 for shard in json.loads(out)["shards"] for id6 in shard}

                rc, out, err = _run_cli(
                    ["show", "approved", "--dir", str(repo), "--json", *flags]
                )
                self.assertEqual(rc, 0, f"show {slug}: {err}")
                show_ids = {
                    self._id6_from_path(p) for p in json.loads(out)["data"]["matches"]
                }

                rc, out, err = _run_cli(
                    ["ipd", "board", "--dir", str(repo), "--json", *flags]
                )
                self.assertEqual(rc, 0, f"board {slug}: {err}")
                board_ids = {
                    self._id6_from_path(row["path"])
                    for row in json.loads(out)["data"]["plans"]
                }

                run_id = f"run-parity-{slug}"
                out_r, err_r = io.StringIO(), io.StringIO()
                with (
                    contextlib.redirect_stdout(out_r),
                    contextlib.redirect_stderr(err_r),
                ):
                    rc_r = oc_runipd.main(
                        [
                            "all",
                            *flags,
                            "--repo",
                            str(repo),
                            "--run-id",
                            run_id,
                            "--prepare-only",
                        ]
                    )
                self.assertEqual(rc_r, 0, f"oc_runipd {slug}: {err_r.getvalue()}")
                state = json.loads(
                    (
                        repo / ".aw" / "records" / "runs" / run_id / "state.json"
                    ).read_text(encoding="utf-8")
                )
                runner_ids = {item["id6"] for item in state["queue"]}

                for cmd_name, got in (
                    ("att", att_ids),
                    ("find plans", find_ids),
                    ("search", search_ids),
                    ("partition", part_ids),
                    ("show", show_ids),
                    ("ipd board", board_ids),
                    ("oc_runipd", runner_ids),
                ):
                    self.assertEqual(
                        got,
                        expected,
                        f"{cmd_name} with {flags} returned {got}, expected {expected}",
                    )

    def test_cross_command_selector_parity_priority_and_date(self) -> None:
        self._assert_seven_surface_parity(
            [
                ("p-high", ["-p", "high"], {"hi2601", "hi2504"}),
                ("not-p-high", ["-P", "high"], {"lo2602", "me2503"}),
                ("d-2026", ["-d", "2026"], {"hi2601", "lo2602"}),
            ]
        )

    def test_cross_command_selector_parity_set_id(self) -> None:
        self._assert_seven_surface_parity(
            [
                ("sid-demo", ["--sid", "demo"], {"hi2601", "me2503"}),
                ("nsid-demo", ["--nsid", "demo"], {"lo2602", "hi2504"}),
            ]
        )

    @pytest.mark.core
    def test_exempt_operational_commands_runs_and_runners_unchanged(self) -> None:
        from agent_workflows import cli

        parser = cli._build_parser()
        sub = next(
            a.choices
            for a in parser._actions
            if isinstance(a, argparse._SubParsersAction)
        )

        runs_opts = {
            opt: act.dest for act in sub["runs"]._actions for opt in act.option_strings
        }
        self.assertEqual(runs_opts.get("-s"), "short")
        self.assertEqual(runs_opts.get("-S"), "summary_only")
        runs_ns = parser.parse_args(["runs", "-s", "-S"])
        self.assertTrue(runs_ns.short)
        self.assertTrue(runs_ns.summary_only)

        runners_opts = {
            opt: act.dest
            for act in sub["runners"]._actions
            for opt in act.option_strings
        }
        self.assertEqual(runners_opts.get("-t"), "tree")
        runners_ns = parser.parse_args(["runners", "-t"])
        self.assertTrue(runners_ns.tree)


class ApprovedAutoApprovedParityTests(unittest.TestCase):
    """Unit and cross-command CLI parity tests for approved / auto-approved plans (IPD 52peq-maz16)."""

    @pytest.mark.core
    def test_matches_status_and_filter_records_approved_expansion(self) -> None:
        plan_approved = att.Item(
            id="plap01",
            path=".aw/records/plans/pending/20261201-demo-01-plap01-human.ipd.md",
            tree="plans",
            native_status="approved",
            attention_class=A.READY,
            gate=None,
            last_history_at="2026-12-01",
        )
        plan_auto = att.Item(
            id="plau02",
            path=".aw/records/plans/pending/20261202-demo-02-plau02-auto.ipd.md",
            tree="plans",
            native_status="auto-approved",
            attention_class=A.READY,
            gate=None,
            last_history_at="2026-12-02",
        )
        plan_reviewed = att.Item(
            id="plrv03",
            path=".aw/records/plans/pending/20261203-demo-03-plrv03-rev.ipd.md",
            tree="plans",
            native_status="reviewed",
            attention_class=A.READY,
            gate=None,
            last_history_at="2026-12-03",
        )
        spec_approved = att.Item(
            id="spap04",
            path=".aw/records/specs/approved/20261204-demo-01-spap04-spec.spec.md",
            tree="specs",
            native_status="approved",
            attention_class=A.READY,
            gate=None,
            last_history_at="2026-12-04",
        )
        spec_non_approved = att.Item(
            id="spau05",
            path=".aw/records/specs/reviewed/20261205-demo-02-spau05-spec.spec.md",
            tree="specs",
            native_status="auto-approved",
            attention_class=A.READY,
            gate=None,
            last_history_at="2026-12-05",
        )

        self.assertTrue(sel.matches_status(plan_approved, {"approved"}))
        self.assertTrue(sel.matches_status(plan_auto, {"approved"}))
        self.assertFalse(sel.matches_status(plan_reviewed, {"approved"}))
        self.assertFalse(sel.matches_status(plan_approved, {"auto-approved"}))
        self.assertTrue(sel.matches_status(plan_auto, {"auto-approved"}))
        self.assertTrue(sel.matches_status(spec_approved, {"approved"}))
        self.assertFalse(sel.matches_status(spec_non_approved, {"approved"}))

        plans = [plan_approved, plan_auto, plan_reviewed]
        self.assertEqual(
            [
                r.id
                for r in sel.filter_records(
                    plans, sel.SelectorSpec(statuses=frozenset({"approved"}))
                )
            ],
            ["plap01", "plau02"],
        )
        self.assertEqual(
            [
                r.id
                for r in sel.filter_records(
                    plans, sel.SelectorSpec(statuses=frozenset({"auto-approved"}))
                )
            ],
            ["plau02"],
        )
        self.assertEqual(
            [
                r.id
                for r in sel.filter_records(
                    plans,
                    sel.SelectorSpec(
                        statuses=frozenset({"approved"}),
                        not_statuses=frozenset({"auto-approved"}),
                    ),
                )
            ],
            ["plap01"],
        )
        self.assertEqual(
            [
                r.id
                for r in sel.filter_records(
                    plans, sel.SelectorSpec(not_statuses=frozenset({"approved"}))
                )
            ],
            ["plrv03"],
        )

    def test_cross_command_approved_auto_approved_cli_parity(self) -> None:
        import contextlib

        from agent_workflows import artifact_naming, cli
        from tests.record_builder import RecordBuilder
        from tests.repo_template import copy_template_repo

        with tempfile.TemporaryDirectory(prefix="aw_approved_parity_") as td:
            repo = copy_template_repo(Path(td) / "repo")
            cfg_dir = repo / ".aw" / "config"
            cfg_dir.mkdir(parents=True, exist_ok=True)
            (cfg_dir / "project.json").write_text(
                json.dumps({"metadata_schema": 2}, indent=2) + "\n", encoding="utf-8"
            )
            rb = RecordBuilder(repo)
            rb.plan(
                id6="ap0001",
                title="Approved Plan",
                when="2026-12-01",
                set_name="apprset",
                order=1,
                status="approved",
                approval='2026-12-01, human ("approved"): approved',
            )
            rb.plan(
                id6="au0002",
                title="Auto Approved Plan",
                when="2026-12-02",
                set_name="apprset",
                order=2,
                status="auto-approved",
            )
            rb.plan(
                id6="rv0003",
                title="Reviewed Plan",
                when="2026-12-03",
                set_name="apprset",
                order=3,
                status="reviewed",
            )

            def _run_cli(argv: list[str]) -> tuple[int, str, str]:
                out, err = io.StringIO(), io.StringIO()
                with (
                    contextlib.redirect_stdout(out),
                    contextlib.redirect_stderr(err),
                ):
                    rc = cli.main(argv)
                return rc, out.getvalue(), err.getvalue()

            def _id6_from_path(path_str: str) -> str:
                m = artifact_naming.parse_clustered(Path(path_str).name)
                self.assertIsNotNone(m, f"unparseable path: {path_str}")
                assert m is not None
                return m.group("id6")

            cases = [
                ("approved", ["-s", "approved"], {"ap0001", "au0002"}),
                ("auto-approved", ["-s", "auto-approved"], {"au0002"}),
                (
                    "human-only",
                    ["-s", "approved", "-S", "auto-approved"],
                    {"ap0001"},
                ),
                ("not-approved", ["-S", "approved"], {"rv0003"}),
            ]
            for label, flags, expected in cases:
                with self.subTest(case=label):
                    rc, out, err = _run_cli(
                        ["att", "--dir", str(repo), "-t", "plan", "--id6-only", *flags]
                    )
                    self.assertEqual(rc, 0, f"att {label}: {err}")
                    att_ids = {ln.strip() for ln in out.splitlines() if ln.strip()}

                    rc, out, err = _run_cli(
                        ["find", "plans", "--dir", str(repo), "--agent", *flags]
                    )
                    self.assertEqual(rc, 0, f"find {label}: {err}")
                    find_ids = {
                        json.loads(line)["id6"]
                        for line in out.splitlines()
                        if line.strip() and json.loads(line).get("kind") == "item"
                    }

                    rc, out, err = _run_cli(
                        ["ipd", "board", "--dir", str(repo), "--json", *flags]
                    )
                    self.assertEqual(rc, 0, f"board {label}: {err}")
                    board_ids = {
                        _id6_from_path(row["path"])
                        for row in json.loads(out)["data"]["plans"]
                    }

                    self.assertEqual(att_ids, expected, f"att {label}")
                    self.assertEqual(find_ids, expected, f"find {label}")
                    self.assertEqual(board_ids, expected, f"board {label}")


if __name__ == "__main__":
    unittest.main()
