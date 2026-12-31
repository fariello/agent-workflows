"""Behavioral spec-pinning, reachability, and carrier-ownership tests for the unified
spec 76hik-sih74 finding-code registry (`SPEC_76HIK_FINDING_CODES`, IPD `77zav-vaf49`).

Obeys GUIDING_PRINCIPLES P16:
- No inspection of production source code (`agent_workflows/*.py`) via `inspect`, `ast`,
  regex, or substring search.
- Parses the contract artifact itself (spec `76hik-sih74` Sections 4.2-4.11 and 6.2) to
  verify exact transcription, binding reachability, live carrier ownership, and Section 6.2
  resolution.
"""

from __future__ import annotations

import importlib
import re
import unittest
from pathlib import Path
from typing import Dict, List, Tuple

from agent_workflows import run_evidence, run_selection_policy

_REPO_ROOT = Path(__file__).resolve().parents[1]
_OWNER_ID_RE = re.compile(r"\b[0-9]{2}[a-z]{3}-[a-z]{3}[0-9]{2}\b")
_LIVE_BACKLOG_DIRS = ("open", "graduated", "blocked")
_LIVE_SPEC_DIRS = ("draft", "to-review", "reviewed", "approved", "implementing")


def _locate_spec_76hik() -> Path:
    specs_dir = _REPO_ROOT / ".aw" / "records" / "specs"
    matches = sorted(specs_dir.rglob("*-76hik-sih74-*.spec.md"))
    if len(matches) != 1:
        raise AssertionError(
            f"Expected exactly 1 spec matching *-76hik-sih74-*.spec.md under {specs_dir}, "
            f"found {len(matches)}: {matches}"
        )
    return matches[0]


def _strip_both_ends_backtick(cell: str) -> str:
    if cell.startswith("`") and cell.endswith("`") and len(cell) >= 2:
        return cell[1:-1]
    return cell


def _parse_spec_sections_4_2_to_4_11(
    spec_path: Path,
) -> Tuple[List[Tuple[str, Dict[str, str]]], Dict[str, List[str]]]:
    """Parse every finding-code table row in spec 76hik-sih74 Sections 4.2 through 4.11."""
    text = spec_path.read_text(encoding="utf-8")
    sections = re.split(r"(?=^### 4\.\d+ )", text, flags=re.MULTILINE)
    ordered_rows: List[Tuple[str, Dict[str, str]]] = []
    by_section: Dict[str, List[str]] = {}
    target_sections = tuple(f"4.{n}" for n in range(2, 12))

    for sec in sections:
        m = re.match(r"^### (4\.\d+) [^\n]+", sec)
        if not m:
            continue
        sec_num = m.group(1)
        if sec_num not in target_sections:
            continue
        sec_body = re.split(r"^## ", sec, maxsplit=1, flags=re.MULTILINE)[0]
        sec_codes: List[str] = []
        for line in sec_body.splitlines():
            stripped = line.strip()
            if not stripped.startswith("| `"):
                continue
            cells = [c.strip() for c in stripped.strip("|").split("|")]
            if len(cells) != 5:
                continue
            code = _strip_both_ends_backtick(cells[0])
            row_dict = {
                "inspects": _strip_both_ends_backtick(cells[1]),
                "pass_criterion": _strip_both_ends_backtick(cells[2]),
                "message": _strip_both_ends_backtick(cells[3]),
                "action": _strip_both_ends_backtick(cells[4]),
            }
            ordered_rows.append((code, row_dict))
            sec_codes.append(code)
        by_section[sec_num] = sec_codes

    return ordered_rows, by_section


def _parse_section_6_2_bullets(spec_path: Path) -> List[str]:
    """Return top-level Markdown bullet lines from spec 76hik-sih74 Section 6.2."""
    text = spec_path.read_text(encoding="utf-8")
    m = re.search(
        r"^### 6\.2 [^\n]+\n(.*?)(?=^## |\Z)",
        text,
        flags=re.MULTILINE | re.DOTALL,
    )
    if not m:
        raise AssertionError(f"Could not locate Section 6.2 in {spec_path}")
    return [
        line.strip()
        for line in m.group(1).splitlines()
        if line.strip().startswith("- ")
    ]


def _resolve_live_owner_paths(artifact_id: str) -> List[Path]:
    """Return live (non-terminal) backlog or spec paths matching artifact_id."""
    hits: List[Path] = []
    backlog_root = _REPO_ROOT / ".aw" / "records" / "backlog"
    for sub in _LIVE_BACKLOG_DIRS:
        subdir = backlog_root / sub
        if subdir.is_dir():
            hits.extend(sorted(subdir.glob(f"*{artifact_id}*.backlog.md")))
    spec_root = _REPO_ROOT / ".aw" / "records" / "specs"
    for sub in _LIVE_SPEC_DIRS:
        subdir = spec_root / sub
        if subdir.is_dir():
            hits.extend(sorted(subdir.glob(f"*{artifact_id}*.spec.md")))
    return hits


def _resolve_predicate_symbol(pred: str) -> object:
    base = re.sub(r"\[.*\]$", "", pred.strip())
    if base.startswith("agent_workflows."):
        base = base[len("agent_workflows.") :]
    mod_name, _, attr_path = base.partition(".")
    mod = importlib.import_module(f"agent_workflows.{mod_name}")
    obj: object = mod
    for part in attr_path.split("."):
        obj = getattr(obj, part)
    return obj


class TestAllFindingCodesRegistry(unittest.TestCase):
    """Whole-Set verification of SPEC_76HIK_FINDING_CODES and spec 76hik-sih74."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.spec_path = _locate_spec_76hik()
        cls.spec_rows, cls.spec_by_section = _parse_spec_sections_4_2_to_4_11(
            cls.spec_path
        )
        # Warm the AST reachability cache once per worker so randomized test order
        # does not attribute cold-start graph construction to an individual test call.
        run_evidence.prove_predicate_reachability("ipd_lint.check_checkpoint")

    def test_spec_tables_match_unified_registry_byte_for_byte(self) -> None:
        """All 69 codes across Sections 4.2-4.11 match SPEC_76HIK_FINDING_CODES verbatim."""
        expected_sections = tuple(f"4.{n}" for n in range(2, 12))
        self.assertEqual(
            tuple(
                sorted(self.spec_by_section.keys(), key=lambda s: int(s.split(".")[1]))
            ),
            expected_sections,
        )

        spec_codes = tuple(code for code, _ in self.spec_rows)
        reg_codes = tuple(row.code for row in run_evidence.SPEC_76HIK_FINDING_CODES)
        self.assertEqual(len(spec_codes), 69)
        self.assertEqual(reg_codes, spec_codes)
        self.assertNotIn("RUN-NO-PUSH", spec_codes)
        self.assertNotIn("RUN-COMMIT-GATEWAY", spec_codes)

        for code, spec_cells in self.spec_rows:
            row = run_evidence.SPEC_76HIK_FINDING_CODES_BY_CODE[code]
            for field in ("inspects", "pass_criterion", "message", "action"):
                with self.subTest(code=code, field=field):
                    self.assertEqual(
                        getattr(row, field),
                        spec_cells[field],
                        f"Spec drift on {code}.{field}",
                    )

    def test_validate_all_finding_tables_passes_and_partition_counts_match(
        self,
    ) -> None:
        """validate_all_finding_tables() succeeds with 63 BOUND, 6 UNBOUND-BY-DEPENDENCY, 0 UNBOUND-UNBUILT."""
        res = run_evidence.validate_all_finding_tables()
        self.assertTrue(res.ok, f"Unexpected findings: {res.findings}")
        self.assertEqual(res.findings, ())

        bound_rows = [
            r
            for r in run_evidence.SPEC_76HIK_FINDING_CODES
            if r.binding == run_evidence.BOUND
        ]
        unbound_dep_rows = [
            r
            for r in run_evidence.SPEC_76HIK_FINDING_CODES
            if r.binding == run_evidence.UNBOUND_BY_DEPENDENCY
        ]
        unbound_unbuilt_rows = [
            r
            for r in run_evidence.SPEC_76HIK_FINDING_CODES
            if r.binding == run_evidence.UNBOUND_UNBUILT
        ]
        self.assertEqual(len(bound_rows), 63)
        self.assertEqual(len(unbound_dep_rows), 6)
        self.assertEqual(len(unbound_unbuilt_rows), 0)

    def test_all_eleven_ipd_exec_codes_are_bound_and_reachable(self) -> None:
        """All eleven Section 4.6 IPD-EXEC-* codes are BOUND with resolving, reachable predicates."""
        self.assertEqual(len(run_evidence.IPD_EXEC_FINDING_CODES), 11)
        for row in run_evidence.IPD_EXEC_FINDING_CODES:
            with self.subTest(code=row.code):
                self.assertEqual(row.binding, run_evidence.BOUND)
                self.assertEqual(row.waiting_on, "")
                self.assertTrue(row.predicates)
                verdicts = run_evidence.predicate_verdicts_for(row.code)
                self.assertEqual(set(verdicts.keys()), set(row.predicates))
                for pred in row.predicates:
                    self.assertIsNotNone(_resolve_predicate_symbol(pred))
                    self.assertEqual(
                        verdicts[pred],
                        run_evidence.REACHABLE,
                        f"{row.code} predicate {pred!r} is not reachable: {verdicts}",
                    )

    def test_all_three_ipd_reuse_codes_are_bound_and_reachable(self) -> None:
        """All three Section 4.7 IPD-REUSE-* codes are BOUND with resolving, reachable predicates."""
        expected_codes = (
            "IPD-REUSE-SOURCE-STABLE",
            "IPD-REUSE-INSTANCE",
            "IPD-REUSE-NO-TERMINAL-MOVE",
        )
        self.assertEqual(
            tuple(r.code for r in run_evidence.IPD_REUSE_FINDING_CODES),
            expected_codes,
        )
        for row in run_evidence.IPD_REUSE_FINDING_CODES:
            with self.subTest(code=row.code):
                self.assertEqual(row.binding, run_evidence.BOUND)
                self.assertEqual(row.waiting_on, "")
                self.assertTrue(row.predicates)
                verdicts = run_evidence.predicate_verdicts_for(row.code)
                self.assertEqual(set(verdicts.keys()), set(row.predicates))
                for pred in row.predicates:
                    self.assertIsNotNone(_resolve_predicate_symbol(pred))
                    self.assertEqual(
                        verdicts[pred],
                        run_evidence.REACHABLE,
                        f"{row.code} predicate {pred!r} is not reachable: {verdicts}",
                    )

    def test_predicate_verdicts_for_resolves_all_ten_families_and_symbols(self) -> None:
        """predicate_verdicts_for accepts string codes from all 10 families and every BOUND row resolves."""
        family_samples = (
            "RUN-COMMIT-CONTENTS",
            "IPD-DEP-STATEMENT",
            "IPD-REVIEW-HISTORY",
            "IPD-HUMAN-APPROVAL",
            "IPD-EXEC-READY",
            "IPD-REUSE-INSTANCE",
            "SPEC-REVIEW-COMPLETE",
            "BACKLOG-GRADUATE-COUNT",
            "PROMPT-UNVERIFIABLE",
            "NONRUN-NO-ATTEMPT",
        )
        for code in family_samples:
            with self.subTest(code=code):
                verdicts = run_evidence.predicate_verdicts_for(code)
                row = run_evidence.SPEC_76HIK_FINDING_CODES_BY_CODE[code]
                if row.binding == run_evidence.BOUND:
                    self.assertTrue(verdicts)
                    self.assertTrue(
                        any(v == run_evidence.REACHABLE for v in verdicts.values()),
                        f"{code} has no reachable predicate: {verdicts}",
                    )
                else:
                    self.assertEqual(verdicts, {})

        with self.assertRaises(KeyError):
            run_evidence.predicate_verdicts_for("NO-SUCH-CODE-999")

        for row in run_evidence.SPEC_76HIK_FINDING_CODES:
            if row.binding != run_evidence.BOUND:
                continue
            verdicts = run_evidence.predicate_verdicts_for(row.code)
            self.assertTrue(
                any(v == run_evidence.REACHABLE for v in verdicts.values()),
                f"BOUND row {row.code} has no reachable predicate: {verdicts}",
            )
            for pred in row.predicates:
                with self.subTest(code=row.code, pred=pred):
                    obj = _resolve_predicate_symbol(pred)
                    self.assertIsNotNone(obj)

    def test_every_unbound_by_dependency_row_names_live_non_terminal_owner(
        self,
    ) -> None:
        """Every UNBOUND-BY-DEPENDENCY row cites at least one live backlog or spec on disk."""
        unbound_rows = [
            r
            for r in run_evidence.SPEC_76HIK_FINDING_CODES
            if r.binding == run_evidence.UNBOUND_BY_DEPENDENCY
        ]
        self.assertEqual(len(unbound_rows), 6)
        for row in unbound_rows:
            with self.subTest(code=row.code):
                ids = _OWNER_ID_RE.findall(row.waiting_on)
                self.assertTrue(
                    ids,
                    f"{row.code} waiting_on names no artifact ID: {row.waiting_on!r}",
                )
                live_paths: List[Path] = []
                for oid in ids:
                    live_paths.extend(_resolve_live_owner_paths(oid))
                self.assertTrue(
                    live_paths,
                    f"{row.code} owner IDs {ids} did not resolve to any live non-terminal backlog or spec",
                )

    def test_validate_all_finding_tables_negative_guards(self) -> None:
        """validate_all_finding_tables catches UNBOUND-UNBUILT, missing owner IDs, and registry drift."""
        orig_reuse = run_evidence.IPD_REUSE_FINDING_CODES
        orig_unified = run_evidence.SPEC_76HIK_FINDING_CODES
        try:
            # 1. UNBOUND-UNBUILT is refused
            unbuilt = orig_reuse[0]._replace(
                binding=run_evidence.UNBOUND_UNBUILT,
                predicates=(),
                waiting_on="unbuilt test fixture",
            )
            run_evidence.IPD_REUSE_FINDING_CODES = (unbuilt,) + orig_reuse[1:]
            res_unbuilt = run_evidence.validate_all_finding_tables()
            self.assertFalse(res_unbuilt.ok)
            codes_unbuilt = [f.code for f in res_unbuilt.findings]
            self.assertIn("RC-UNBOUND-UNBUILT", codes_unbuilt)
            self.assertNotIn("RC-BINDING", codes_unbuilt)

            # 2. UNBOUND-BY-DEPENDENCY without owner ID is refused
            no_owner = orig_reuse[0]._replace(
                binding=run_evidence.UNBOUND_BY_DEPENDENCY,
                predicates=(),
                waiting_on="some unowned future work",
            )
            run_evidence.IPD_REUSE_FINDING_CODES = (no_owner,) + orig_reuse[1:]
            res_owner = run_evidence.validate_all_finding_tables()
            self.assertFalse(res_owner.ok)
            codes_owner = [f.code for f in res_owner.findings]
            self.assertIn("RC-OWNER-MISSING", codes_owner)
            self.assertNotIn("RC-BINDING", codes_owner)

            # 3. Registry out of sync with family tables is refused
            run_evidence.IPD_REUSE_FINDING_CODES = orig_reuse
            run_evidence.SPEC_76HIK_FINDING_CODES = orig_unified[:-1]
            res_sync = run_evidence.validate_all_finding_tables()
            self.assertFalse(res_sync.ok)
            codes_sync = [f.code for f in res_sync.findings]
            self.assertIn("RC-COUNT", codes_sync)
            self.assertIn("RC-REGISTRY-SYNC", codes_sync)
        finally:
            run_evidence.IPD_REUSE_FINDING_CODES = orig_reuse
            run_evidence.SPEC_76HIK_FINDING_CODES = orig_unified

    def test_section_6_2_all_eight_bullets_resolved_or_owned(self) -> None:
        """All 8 bullets in spec 76hik-sih74 Section 6.2 carry explicit resolution or durable owner."""
        bullets = _parse_section_6_2_bullets(self.spec_path)
        self.assertEqual(
            len(bullets), 8, f"Expected 8 Section 6.2 bullets, got {len(bullets)}"
        )
        for idx, bullet in enumerate(bullets, start=1):
            with self.subTest(bullet_index=idx):
                self.assertNotIn("still requiring repository-level definition", bullet)
                self.assertRegex(
                    bullet,
                    r"^- \*\*(Resolved|Owned|Resolved / owned)\*\*:",
                    f"Section 6.2 bullet {idx} lacks explicit Resolved/Owned status: {bullet!r}",
                )
                has_id = bool(_OWNER_ID_RE.search(bullet))
                has_repo_anchor = (
                    ".aw/config/project.json" in bullet or "agent_workflows/" in bullet
                )
                self.assertTrue(
                    has_id or has_repo_anchor,
                    f"Section 6.2 bullet {idx} cites neither a durable ID nor a shipped repo anchor: {bullet!r}",
                )

    def test_implementing_spec_runner_action_remains_undetermined(self) -> None:
        """Autoclose handles implementing -> implemented without dispatching an agent turn."""
        self.assertEqual(
            run_selection_policy.runner_action(
                "spec", "implementing", uncited_trace_ids=False
            ),
            "undetermined",
        )


if __name__ == "__main__":
    unittest.main()
