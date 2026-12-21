"""Core-tier guard for retired scaffold README hashes in agent_workflows.engine.

Verifies that every key in ``engine.RETIRED_SCAFFOLD_README_HASHES`` maps to a shipped
scaffold README template, classifies every distinct prior committed revision of that
template as ``known-stale``, repairs prior revisions in place through
``ensure_plans_readmes``, ``ensure_docs_readmes``, and ``ensure_prompts_readmes``,
preserves custom user-owned README content, and detects missing retired hashes on both
uncommitted and committed template updates.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import subprocess
import tempfile
import unittest

import pytest

from agent_workflows import engine, manifest
from tests import support

pytestmark = pytest.mark.core

SCAFFOLD_README_SPECS: tuple[tuple[str, str, str, str], ...] = (
    (
        "plans",
        "plans-README.md",
        ".aw/records/plans/README.md",
        "guards the top-level plans README retired hash census and repair path",
    ),
    (
        "plans_pending",
        "plans-pending-README.md",
        ".aw/records/plans/pending/README.md",
        "guards the pending plans bucket README retired hash census and repair path",
    ),
    (
        "plans_not_executed",
        "plans-not-executed-README.md",
        ".aw/records/plans/not-executed/README.md",
        "guards the not-executed plans bucket README retired hash census and repair path",
    ),
    (
        "plans_reusable",
        "plans-reusable-README.md",
        ".aw/records/plans/reusable/README.md",
        "guards the reusable plans bucket README retired hash census and repair path",
    ),
    (
        "plans_superseded",
        "plans-superseded-README.md",
        ".aw/records/plans/superseded/README.md",
        "guards the superseded plans bucket README retired hash census and repair path",
    ),
    (
        "prompt_library",
        "agents-docs-prompts-README.md",
        ".aw/records/prompt-library/README.md",
        "guards the prompt-library README retired hash census and repair path",
    ),
    (
        "walkthroughs",
        "agents-docs-walkthroughs-README.md",
        ".aw/records/walkthroughs/README.md",
        "guards the walkthroughs README retired hash census and repair path",
    ),
    (
        "prompts",
        "prompts-README.md",
        ".aw/records/prompts/README.md",
        "guards the top-level prompts README retired hash census and repair path",
    ),
    (
        "prompts_pending",
        "prompts-pending-README.md",
        ".aw/records/prompts/pending/README.md",
        "guards the pending prompts bucket README retired hash census and repair path",
    ),
    (
        "prompts_executed",
        "prompts-executed-README.md",
        ".aw/records/prompts/executed/README.md",
        "guards the executed prompts bucket README retired hash census and repair path",
    ),
    (
        "prompts_reusable",
        "prompts-reusable-README.md",
        ".aw/records/prompts/reusable/README.md",
        "guards the reusable prompts bucket README retired hash census and repair path",
    ),
    (
        "prompts_not_executed",
        "prompts-not-executed-README.md",
        ".aw/records/prompts/not-executed/README.md",
        "guards the not-executed prompts bucket README retired hash census and repair path",
    ),
    (
        "prompts_superseded",
        "prompts-superseded-README.md",
        ".aw/records/prompts/superseded/README.md",
        "guards the superseded prompts bucket README retired hash census and repair path",
    ),
)

_TEMPLATE_HISTORY_DIRS: tuple[str, ...] = (
    ".aw/system/workflows/templates",
    ".agents/workflows/templates",
)


@dataclass(frozen=True)
class _PriorRevisionsResult:
    """Result of loading prior committed template revisions from git history."""

    git_available: bool
    is_shallow: bool
    unavailable_reason: str
    revisions_by_key: dict[str, list[tuple[str, str]]]


@dataclass(frozen=True)
class _UnretiredRevisionFinding:
    """One prior template revision that did not classify as known-stale."""

    key: str
    template_name: str
    commit_sha: str
    missing_hash: str
    verdict: str
    remediation: str
    why: str

    def format_message(self) -> str:
        return (
            f"[{self.key}] template={self.template_name} commit={self.commit_sha} "
            f"verdict={self.verdict!r} missing_hash={self.missing_hash}; "
            f"{self.remediation}; this row exists because: {self.why}"
        )


def _is_zero_oid(oid: str) -> bool:
    return bool(oid) and set(oid) == {"0"}


def _collect_prior_template_revisions(
    repo_root: Path,
    specs: tuple[tuple[str, str, str, str], ...],
    current_bytes_by_key: dict[str, bytes],
) -> _PriorRevisionsResult:
    """Collect prior committed template revisions in two batched git calls.

    Runs one ``git rev-parse`` preflight to verify work-tree availability and shallow
    status, one ``git log --raw --no-renames --no-abbrev`` across both current and
    legacy template directories, and (when non-empty) one ``git cat-file --batch`` to
    fetch all unique blobs at once.
    """
    empty_map: dict[str, list[tuple[str, str]]] = {row[0]: [] for row in specs}
    git_env = support.clean_git_env()

    try:
        preflight = subprocess.run(
            [
                "git",
                "-C",
                str(repo_root),
                "rev-parse",
                "--is-inside-work-tree",
                "--is-shallow-repository",
            ],
            capture_output=True,
            text=True,
            env=git_env,
            check=False,
        )
    except OSError as exc:
        return _PriorRevisionsResult(
            git_available=False,
            is_shallow=False,
            unavailable_reason=f"git executable unavailable: {exc}",
            revisions_by_key=empty_map,
        )

    if preflight.returncode != 0:
        detail = (
            preflight.stderr.strip()
            or preflight.stdout.strip()
            or "not a git work tree"
        )
        return _PriorRevisionsResult(
            git_available=False,
            is_shallow=False,
            unavailable_reason=f"git work tree unavailable at {repo_root}: {detail}",
            revisions_by_key=empty_map,
        )

    preflight_lines = [
        line.strip().lower() for line in preflight.stdout.splitlines() if line.strip()
    ]
    if len(preflight_lines) < 2 or preflight_lines[0] != "true":
        return _PriorRevisionsResult(
            git_available=False,
            is_shallow=False,
            unavailable_reason=f"unexpected git rev-parse output: {preflight.stdout!r}",
            revisions_by_key=empty_map,
        )
    is_shallow = preflight_lines[1] == "true"

    path_to_key: dict[str, str] = {}
    template_paths: list[str] = []
    for key, template_name, _aw_rel_path, _why in specs:
        for base_dir in _TEMPLATE_HISTORY_DIRS:
            rel_template = f"{base_dir}/{template_name}"
            path_to_key[rel_template] = key
            template_paths.append(rel_template)

    log_proc = subprocess.run(
        [
            "git",
            "-C",
            str(repo_root),
            "-c",
            "core.quotepath=false",
            "log",
            "--format=COMMIT %H",
            "--raw",
            "--no-renames",
            "--no-abbrev",
            "--",
            *template_paths,
        ],
        capture_output=True,
        text=True,
        env=git_env,
        check=False,
    )
    if log_proc.returncode != 0:
        detail = log_proc.stderr.strip() or f"exit {log_proc.returncode}"
        return _PriorRevisionsResult(
            git_available=False,
            is_shallow=is_shallow,
            unavailable_reason=f"git log failed at {repo_root}: {detail}",
            revisions_by_key=empty_map,
        )

    blobs_by_key: dict[str, list[tuple[str, str]]] = {row[0]: [] for row in specs}
    seen_oids_by_key: dict[str, set[str]] = {row[0]: set() for row in specs}
    unique_oids: list[str] = []
    seen_unique_oids: set[str] = set()
    current_commit = ""

    for line in log_proc.stdout.splitlines():
        if line.startswith("COMMIT "):
            current_commit = line[len("COMMIT ") :].strip()
            continue
        if not line.startswith(":") or "\t" not in line:
            continue
        meta, rel_path = line[1:].split("\t", 1)
        key = path_to_key.get(rel_path)
        if key is None:
            continue
        parts = meta.split()
        if len(parts) < 5:
            continue
        new_oid = parts[3]
        if _is_zero_oid(new_oid):
            continue
        if new_oid in seen_oids_by_key[key]:
            continue
        seen_oids_by_key[key].add(new_oid)
        blobs_by_key[key].append((current_commit, new_oid))
        if new_oid not in seen_unique_oids:
            seen_unique_oids.add(new_oid)
            unique_oids.append(new_oid)

    if not unique_oids:
        return _PriorRevisionsResult(
            git_available=True,
            is_shallow=is_shallow,
            unavailable_reason="",
            revisions_by_key=empty_map,
        )

    cat_proc = subprocess.run(
        ["git", "-C", str(repo_root), "cat-file", "--batch"],
        input=("\n".join(unique_oids) + "\n").encode("ascii"),
        capture_output=True,
        env=git_env,
        check=False,
    )
    if cat_proc.returncode != 0:
        detail = cat_proc.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(
            f"git cat-file --batch failed at {repo_root} (exit {cat_proc.returncode}): {detail}"
        )

    blob_texts: dict[str, str] = {}
    raw = cat_proc.stdout
    pos = 0
    raw_len = len(raw)
    while pos < raw_len:
        nl = raw.find(b"\n", pos)
        if nl == -1:
            break
        header = raw[pos:nl].decode("ascii", errors="replace").strip()
        pos = nl + 1
        if not header:
            continue
        header_parts = header.split()
        if len(header_parts) >= 2 and header_parts[1] == "missing":
            continue
        if len(header_parts) < 3:
            raise RuntimeError(f"Unexpected git cat-file --batch header: {header!r}")
        oid = header_parts[0]
        size = int(header_parts[2])
        payload = raw[pos : pos + size]
        pos += size
        if pos < raw_len and raw[pos : pos + 1] == b"\n":
            pos += 1
        blob_texts[oid] = payload.decode("utf-8", errors="replace")

    revisions_by_key: dict[str, list[tuple[str, str]]] = {row[0]: [] for row in specs}
    for key, _template_name, _aw_rel_path, _why in specs:
        current_text = current_bytes_by_key[key].decode("utf-8", errors="replace")
        current_hash = manifest.hash_content(current_text)
        for commit_sha, oid in blobs_by_key[key]:
            prior_text = blob_texts.get(oid)
            if prior_text is None:
                continue
            if manifest.hash_content(prior_text) != current_hash:
                revisions_by_key[key].append((commit_sha, prior_text))

    return _PriorRevisionsResult(
        git_available=True,
        is_shallow=is_shallow,
        unavailable_reason="",
        revisions_by_key=revisions_by_key,
    )


def _find_unretired_template_revisions(
    repo_root: Path,
    specs: tuple[tuple[str, str, str, str], ...],
    current_bytes_by_key: dict[str, bytes],
    retired_hashes_by_key: dict[str, frozenset[str]],
    *,
    prior_revisions_by_key: dict[str, list[tuple[str, str]]] | None = None,
) -> list[_UnretiredRevisionFinding]:
    """Audit prior committed revisions against classify_records_root_readme."""
    if prior_revisions_by_key is None:
        history = _collect_prior_template_revisions(
            repo_root, specs, current_bytes_by_key
        )
        if not history.git_available:
            raise RuntimeError(history.unavailable_reason)
        prior_revisions_by_key = history.revisions_by_key

    findings: list[_UnretiredRevisionFinding] = []
    for key, template_name, _aw_rel_path, why in specs:
        current_text = current_bytes_by_key[key].decode("utf-8", errors="replace")
        retired_hashes = retired_hashes_by_key[key]
        seen_missing_hashes: set[str] = set()
        for commit_sha, prior_text in prior_revisions_by_key[key]:
            verdict = engine.classify_records_root_readme(
                prior_text, current_text, retired_hashes
            )
            if verdict == "known-stale":
                continue
            missing_hash = manifest.hash_content(prior_text)
            if missing_hash in seen_missing_hashes:
                continue
            seen_missing_hashes.add(missing_hash)
            remediation = (
                f'add "{missing_hash}" to '
                f'agent_workflows/engine.py::RETIRED_SCAFFOLD_README_HASHES["{key}"]'
            )
            findings.append(
                _UnretiredRevisionFinding(
                    key=key,
                    template_name=template_name,
                    commit_sha=commit_sha,
                    missing_hash=missing_hash,
                    verdict=verdict,
                    remediation=remediation,
                    why=why,
                )
            )
    return findings


def _load_current_bytes_by_key(
    repo_root: Path,
    source_workflows: Path,
    specs: tuple[tuple[str, str, str, str], ...],
) -> dict[str, bytes]:
    members = engine.collect_scaffold_members(
        repo_root, source_workflows, target_layout="aw"
    )
    return {
        key: members[aw_rel_path]
        for key, _template_name, aw_rel_path, _why in specs
        if aw_rel_path in members
    }


class RetiredScaffoldReadmeHashesTests(unittest.TestCase):
    """Core-tier behavioral guard for RETIRED_SCAFFOLD_README_HASHES."""

    _members: dict[str, bytes]
    _current_bytes_by_key: dict[str, bytes]
    _history: _PriorRevisionsResult | None = None

    @classmethod
    def setUpClass(cls) -> None:
        cls._members = engine.collect_scaffold_members(
            support.REPO_ROOT, support.SOURCE_WORKFLOWS, target_layout="aw"
        )
        cls._current_bytes_by_key = {
            key: cls._members[aw_rel_path]
            for key, _template_name, aw_rel_path, _why in SCAFFOLD_README_SPECS
            if aw_rel_path in cls._members
        }
        cls._history = None

    @classmethod
    def _load_repo_history(cls) -> _PriorRevisionsResult:
        if cls._history is None:
            if len(cls._current_bytes_by_key) == len(SCAFFOLD_README_SPECS):
                cls._history = _collect_prior_template_revisions(
                    support.REPO_ROOT,
                    SCAFFOLD_README_SPECS,
                    cls._current_bytes_by_key,
                )
            else:
                cls._history = _PriorRevisionsResult(
                    git_available=False,
                    is_shallow=False,
                    unavailable_reason="incomplete scaffold member set",
                    revisions_by_key={row[0]: [] for row in SCAFFOLD_README_SPECS},
                )
        return cls._history

    def _require_repo_history(self) -> dict[str, list[tuple[str, str]]]:
        history = self._load_repo_history()
        if not history.git_available:
            self.skipTest(
                f"git history unavailable for retired scaffold README check: {history.unavailable_reason}"
            )
        missing_keys = [
            key
            for key, _template_name, _aw_rel_path, _why in SCAFFOLD_README_SPECS
            if not history.revisions_by_key[key]
        ]
        if missing_keys:
            if history.is_shallow:
                self.skipTest(
                    "shallow clone lacks prior template blobs for keys: "
                    + ", ".join(missing_keys)
                )
            self.fail(
                "full git clone returned zero prior distinct revisions for keys: "
                + ", ".join(missing_keys)
            )
        return history.revisions_by_key

    def test_key_and_scaffold_member_parity(self) -> None:
        spec_keys = {row[0] for row in SCAFFOLD_README_SPECS}
        engine_keys = set(engine.RETIRED_SCAFFOLD_README_HASHES.keys())
        self.assertEqual(
            spec_keys,
            engine_keys,
            "SCAFFOLD_README_SPECS keys must match engine.RETIRED_SCAFFOLD_README_HASHES keys",
        )

        failures: list[str] = []
        for key, template_name, aw_rel_path, why in SCAFFOLD_README_SPECS:
            retired = engine.RETIRED_SCAFFOLD_README_HASHES.get(key)
            if not retired:
                failures.append(
                    f"[{key}] RETIRED_SCAFFOLD_README_HASHES[{key!r}] is empty; "
                    f"this row exists because: {why}"
                )
            shipped = self._members.get(aw_rel_path)
            if not shipped:
                failures.append(
                    f"[{key}] collect_scaffold_members missing or empty bytes at "
                    f"{aw_rel_path} (template {template_name}); "
                    f"this row exists because: {why}"
                )

        if failures:
            self.fail("\n".join(failures))

    def test_all_scaffold_readme_keys_classify_prior_committed_revisions_as_known_stale(
        self,
    ) -> None:
        prior_revisions_by_key = self._require_repo_history()
        findings = _find_unretired_template_revisions(
            support.REPO_ROOT,
            SCAFFOLD_README_SPECS,
            self._current_bytes_by_key,
            engine.RETIRED_SCAFFOLD_README_HASHES,
            prior_revisions_by_key=prior_revisions_by_key,
        )
        if findings:
            self.fail("\n".join(finding.format_message() for finding in findings))

    def test_in_process_ensurers_repair_previous_revision_and_preserve_custom_text_for_every_key(
        self,
    ) -> None:
        prior_revisions_by_key = self._require_repo_history()

        with tempfile.TemporaryDirectory() as repair_td:
            repair_root = Path(repair_td)
            for key, _template_name, aw_rel_path, _why in SCAFFOLD_README_SPECS:
                _commit_sha, previous_text = prior_revisions_by_key[key][0]
                dest = repair_root / aw_rel_path
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(previous_text.encode("utf-8"))

            repair_plan = engine.InstallPlan(
                source_root=support.SOURCE_WORKFLOWS,
                repo_root=repair_root,
                dry_run=False,
                backup=False,
                prune=False,
                no_color=True,
                yes=True,
            )
            repair_installed: list[str] = []
            repair_skipped: list[str] = []
            engine.ensure_plans_readmes(
                repair_plan, False, repair_installed, repair_skipped
            )
            engine.ensure_docs_readmes(
                repair_plan, False, repair_installed, repair_skipped
            )
            engine.ensure_prompts_readmes(
                repair_plan, False, repair_installed, repair_skipped
            )

            repair_failures: list[str] = []
            for key, _template_name, aw_rel_path, why in SCAFFOLD_README_SPECS:
                expected_entry = f"{aw_rel_path} [overwrite]"
                if expected_entry not in repair_installed:
                    repair_failures.append(
                        f"[{key}] missing {expected_entry!r} in installed={repair_installed!r} "
                        f"(skipped={repair_skipped!r}); this row exists because: {why}"
                    )
                actual_bytes = (repair_root / aw_rel_path).read_bytes()
                expected_bytes = self._current_bytes_by_key[key]
                if actual_bytes != expected_bytes:
                    repair_failures.append(
                        f"[{key}] repaired file at {aw_rel_path} does not match current shipped bytes; "
                        f"this row exists because: {why}"
                    )

            if repair_failures:
                self.fail("\n".join(repair_failures))

        with tempfile.TemporaryDirectory() as preserve_td:
            preserve_root = Path(preserve_td)
            custom_bytes_by_key: dict[str, bytes] = {}
            for key, _template_name, aw_rel_path, _why in SCAFFOLD_README_SPECS:
                custom_bytes = (
                    f"# Custom User README for {key}\n\n"
                    f"Maintainer-owned notes for {aw_rel_path} must survive upgrade.\n"
                ).encode("utf-8")
                custom_bytes_by_key[key] = custom_bytes
                dest = preserve_root / aw_rel_path
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(custom_bytes)

            preserve_plan = engine.InstallPlan(
                source_root=support.SOURCE_WORKFLOWS,
                repo_root=preserve_root,
                dry_run=False,
                backup=False,
                prune=False,
                no_color=True,
                yes=True,
            )
            preserve_installed: list[str] = []
            preserve_skipped: list[str] = []
            engine.ensure_plans_readmes(
                preserve_plan, False, preserve_installed, preserve_skipped
            )
            engine.ensure_docs_readmes(
                preserve_plan, False, preserve_installed, preserve_skipped
            )
            engine.ensure_prompts_readmes(
                preserve_plan, False, preserve_installed, preserve_skipped
            )

            preserve_failures: list[str] = []
            for key, _template_name, aw_rel_path, why in SCAFFOLD_README_SPECS:
                expected_entry = f"{aw_rel_path} [preserved]"
                if expected_entry not in preserve_skipped:
                    preserve_failures.append(
                        f"[{key}] missing {expected_entry!r} in skipped={preserve_skipped!r} "
                        f"(installed={preserve_installed!r}); this row exists because: {why}"
                    )
                actual_bytes = (preserve_root / aw_rel_path).read_bytes()
                if actual_bytes != custom_bytes_by_key[key]:
                    preserve_failures.append(
                        f"[{key}] user-owned file at {aw_rel_path} was modified; "
                        f"this row exists because: {why}"
                    )

            if preserve_failures:
                self.fail("\n".join(preserve_failures))

    def test_guard_detects_missing_retired_hash_on_uncommitted_and_committed_template_edits(
        self,
    ) -> None:
        plans_spec = (SCAFFOLD_README_SPECS[0],)
        key, template_name, aw_rel_path, _why = plans_spec[0]

        with tempfile.TemporaryDirectory() as td:
            tmp_repo = Path(td)
            support.init_repo(tmp_repo)
            source_workflows = tmp_repo / ".aw" / "system" / "workflows"
            template_path = source_workflows / "templates" / template_name
            template_path.parent.mkdir(parents=True, exist_ok=True)

            v1_text = "# Plans Template v1\n\nShipped initial plans README.\n"
            v1_hash = manifest.hash_content(v1_text)
            template_path.write_text(v1_text, encoding="utf-8")

            add_v1 = support.git(
                tmp_repo,
                "add",
                f".aw/system/workflows/templates/{template_name}",
            )
            self.assertEqual(add_v1.returncode, 0, add_v1.stderr)
            commit_v1 = support.git(tmp_repo, "commit", "-m", "Add plans README v1")
            self.assertEqual(commit_v1.returncode, 0, commit_v1.stderr)
            v1_sha = support.git(tmp_repo, "rev-parse", "HEAD").stdout.strip()

            v2_text = "# Plans Template v2\n\nUpdated shipped plans README.\n"
            template_path.write_text(v2_text, encoding="utf-8")

            uncommitted_current = _load_current_bytes_by_key(
                tmp_repo, source_workflows, plans_spec
            )
            self.assertEqual(
                uncommitted_current[key],
                v2_text.encode("utf-8"),
                f"expected collect_scaffold_members to read updated working-tree bytes for {aw_rel_path}",
            )

            uncommitted_findings = _find_unretired_template_revisions(
                tmp_repo,
                plans_spec,
                uncommitted_current,
                {key: frozenset()},
            )
            self.assertEqual(len(uncommitted_findings), 1, uncommitted_findings)
            finding = uncommitted_findings[0]
            self.assertEqual(finding.key, key)
            self.assertEqual(finding.template_name, template_name)
            self.assertEqual(finding.commit_sha, v1_sha)
            self.assertEqual(finding.missing_hash, v1_hash)
            self.assertEqual(finding.verdict, "user-owned")
            self.assertIn(
                f'RETIRED_SCAFFOLD_README_HASHES["{key}"]', finding.remediation
            )

            add_v2 = support.git(
                tmp_repo,
                "add",
                f".aw/system/workflows/templates/{template_name}",
            )
            self.assertEqual(add_v2.returncode, 0, add_v2.stderr)
            commit_v2 = support.git(tmp_repo, "commit", "-m", "Update plans README v2")
            self.assertEqual(commit_v2.returncode, 0, commit_v2.stderr)

            committed_current = _load_current_bytes_by_key(
                tmp_repo, source_workflows, plans_spec
            )
            committed_findings = _find_unretired_template_revisions(
                tmp_repo,
                plans_spec,
                committed_current,
                {key: frozenset()},
            )
            self.assertEqual(len(committed_findings), 1, committed_findings)
            self.assertEqual(committed_findings[0].key, key)
            self.assertEqual(committed_findings[0].commit_sha, v1_sha)
            self.assertEqual(committed_findings[0].missing_hash, v1_hash)

            resolved_findings = _find_unretired_template_revisions(
                tmp_repo,
                plans_spec,
                committed_current,
                {key: frozenset({v1_hash})},
            )
            self.assertEqual(resolved_findings, [])


if __name__ == "__main__":
    unittest.main()
