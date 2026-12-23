"""Behavioral verification of managed install, upgrade, ownership, uninstall, and non-bloat.

Covers Set ``instrdiscovery`` Order 11 (IPD ``96goy-cit76``) and backlog ``40web-nos22``
requirements R3 and A4:

- Eight managed-block lifecycle transitions driven in-process against temporary Git
  repositories with ``register=False`` and isolated ``AW_HOME`` / ``HOME``:
  (a) fresh install with compact ``aw:block`` (<= 8,192 UTF-8 bytes) and zero dangling refs,
  (b) upgrade from the frozen overweight baseline block in ``baseline_control.json`` with
      byte-identical user-owned regions before and after ``aw:block``,
  (c) repeat unchanged install producing zero file byte diffs and zero warnings,
  (d) dry-run preview making zero filesystem writes,
  (e) local modification to ``aw:pointer`` or ``aw:reporting`` preserving the edited section
      with a section-keyed warning while still upgrading the untouched sibling,
  (f) missing ``aw:pointer`` or ``aw:reporting`` section with no decline tombstone restoring
      only the absent section while preserving user-owned bytes,
  (g) prior opt-out via ``Manifest.mark_declined`` honored across upgrades while updating
      the non-declined sibling, and
  (h) native instruction files (``CLAUDE.md``, ``GEMINI.md``) mirrored only when present and
      ``engine.uninstall_repo`` stripping only the AW-managed block while leaving user-owned
      bytes byte-identical.
- Zero hidden cost restoration into generated command shims, runner prompts, or IPD
  scaffolds.
"""

from __future__ import annotations

import io
import json
import os
import re
import shutil
import tempfile
from contextlib import redirect_stdout
from pathlib import Path
from typing import Any

import pytest

from agent_workflows import (
    doctor,
    engine,
    ipd_authoring,
    manifest as manifest_mod,
    reporting_contract,
    runner_shared,
    walktest_baseline,
)
from tests import support

REPO_ROOT = Path(__file__).resolve().parent.parent
BASELINE_CONTROL_PATH = (
    REPO_ROOT / "tests" / "fixtures" / "instrdiscovery" / "baseline_control.json"
)
AW_BLOCK_BUDGET_BYTES = 8192

USER_BEFORE_PROSE = (
    "# Project Instructions\n\n"
    "User-owned preface before aw:block: keep these exact bytes.\n"
)
USER_AFTER_PROSE = (
    "## Local Project Rules\n\n"
    "- Run `./scripts/verify_local.sh --strict` before every commit.\n"
    "- Never move or reflow these user-owned lines during AW upgrades.\n"
)

# Relocated prose essays that existed in the pre-reduction 37,865-byte baseline aw:pointer
# and must not be silently restored into command shims, runner prompts, or IPD scaffolds.
RELOCATED_POINTER_ESSAYS: tuple[tuple[str, str], ...] = (
    (
        "runner-ordering-and-orchestrator-retirement-essay",
        "The runners own ordering, isolation, and orchestrators (do NOT re-derive this)",
    ),
    (
        "runner-recurring-failure-rationale",
        "The recurring failure this paragraph exists to stop",
    ),
    (
        "shared-checkout-essay-heading",
        "Shared checkout: you are not alone in this repo",
    ),
    (
        "integration-lock-essay-heading",
        "Before you publish to main by hand, hold the integration lock",
    ),
    (
        "integration-lock-incident-rationale",
        "That is not hypothetical: it was measured on 2026-09-22",
    ),
    (
        "duplicate-askme-heading",
        "### Ask self-contained questions",
    ),
    (
        "duplicate-askme-single-authority-prose",
        "`.aw/system/workflows/askme/askme.md` is the single authority whenever you ask the human",
    ),
    (
        "ipd-spec-amendment-essay",
        "MAY AMEND A SPEC, AND MUST DECLARE IT",
    ),
    (
        "backlog-graduation-essay-heading",
        "### Acting on a backlog item (graduate / implement / execute)",
    ),
)

_BASELINE_CACHE: dict[str, Any] | None = None
_INSTALLED_TEMPLATE_CACHE: dict[bool, Path] = {}
_GIT_TRANSIENT_IGNORE = shutil.ignore_patterns(
    "maintenance.lock", "gc.pid", "auto-gc.pid"
)


def _reset_installed_template_cache() -> None:
    _INSTALLED_TEMPLATE_CACHE.clear()


def _get_installed_template(*, committed: bool) -> Path:
    """Return a worker-cached repo produced by ``engine.install_into_repo(..., register=False)``."""
    cached = _INSTALLED_TEMPLATE_CACHE.get(committed)
    if cached is not None and cached.is_dir():
        return cached

    tmp_root = Path(
        tempfile.mkdtemp(
            prefix=f"aw-instrdisc-tpl-{'committed' if committed else 'staged'}-"
        )
    )
    support.register_process_tempdir(tmp_root, reset=_reset_installed_template_cache)

    tpl = support.clone_template_git_repo(tmp_root / "repo", with_commit=False)
    iso_aw_home = tmp_root / "aw_home"
    iso_home = tmp_root / "home"
    iso_aw_home.mkdir(parents=True, exist_ok=True)
    iso_home.mkdir(parents=True, exist_ok=True)

    old_aw_home = os.environ.get("AW_HOME")
    old_home = os.environ.get("HOME")
    os.environ["AW_HOME"] = str(iso_aw_home)
    os.environ["HOME"] = str(iso_home)
    try:
        with redirect_stdout(io.StringIO()):
            result = engine.install_into_repo(
                tpl,
                support.SOURCE_WORKFLOWS,
                dry_run=False,
                backup=False,
                prune=False,
                yes=True,
                no_color=True,
                target_layout="aw",
                register=False,
            )
        assert not result.get("errors"), result
        assert not (iso_aw_home / "config" / "registry.json").exists()
    finally:
        if old_aw_home is None:
            os.environ.pop("AW_HOME", None)
        else:
            os.environ["AW_HOME"] = old_aw_home
        if old_home is None:
            os.environ.pop("HOME", None)
        else:
            os.environ["HOME"] = old_home

    if committed:
        c_env = support.clean_git_env()
        support.git(tpl, "add", "-A", env=c_env)
        support.git(tpl, "commit", "-q", "-m", "install template", env=c_env)

    _INSTALLED_TEMPLATE_CACHE[committed] = tpl
    return tpl


def _copy_installed_template(dest: Path, *, committed: bool = False) -> Path:
    """Clone the worker-cached freshly installed repository into ``dest``."""
    tpl = _get_installed_template(committed=committed)
    dest_path = Path(dest)
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(
        tpl,
        dest_path,
        symlinks=True,
        dirs_exist_ok=True,
        ignore=_GIT_TRANSIENT_IGNORE,
    )
    return dest_path


def _load_baseline_aw_entry() -> dict[str, Any]:
    global _BASELINE_CACHE
    if _BASELINE_CACHE is None:
        data = json.loads(BASELINE_CONTROL_PATH.read_text(encoding="utf-8"))
        _BASELINE_CACHE = data["managed_blocks"]["aw"]
    return _BASELINE_CACHE


def _configure_target_tracked_project_json(repo: Path) -> None:
    """Persist repository-tracked records placement in project.json while keeping cutovers."""
    cfg_path = repo / ".aw" / "config" / "project.json"
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    data: dict[str, Any] = {}
    if cfg_path.is_file():
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
    data.setdefault("schema_version", 2)
    data["preset"] = "private-target"
    data["role"] = "target"
    data["placements"] = {"records": "target-tracked"}
    data["records_backend"] = "repository"
    cfg_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def _snapshot_tree_bytes(repo: Path) -> dict[str, bytes]:
    """Return a repo-relative map of file bytes for every file outside .git."""
    snap: dict[str, bytes] = {}
    for path in sorted(repo.rglob("*")):
        if not path.is_file():
            continue
        rel_parts = path.relative_to(repo).parts
        if ".git" in rel_parts:
            continue
        snap[path.relative_to(repo).as_posix()] = path.read_bytes()
    return snap


def _extract_concrete_aw_paths(aw_block_text: str) -> list[str]:
    """Return sorted concrete backticked .aw/... paths referenced inside aw:block."""
    found = set(re.findall(r"`(\.aw/[^`\s]+)`", aw_block_text))
    return sorted(p for p in found if "<" not in p and ">" not in p)


def _measure_aw_block_bytes(agents_path: Path) -> int:
    measured = walktest_baseline.measure_instruction_bytes(agents_path.read_bytes())
    assert measured["status"] == "ok", f"Invalid aw:block in {agents_path}: {measured}"
    assert measured["aw_block_bytes"] is not None
    return int(measured["aw_block_bytes"])


def _extract_raw_outside_aw_block(raw_bytes: bytes) -> tuple[bytes, bytes]:
    """Return exact raw UTF-8 bytes before and after the standalone aw:block region."""
    measured = walktest_baseline.measure_instruction_bytes(raw_bytes)
    assert measured["status"] == "ok", f"Invalid aw:block: {measured}"
    start_b = int(measured["block_start_byte"])
    end_b = int(measured["block_end_byte"])
    return raw_bytes[:start_b], raw_bytes[end_b:]


def _run_install_inproc(
    repo: Path,
    *,
    dry_run: bool = False,
    backup: bool = False,
    prune: bool = False,
    yes: bool = True,
) -> tuple[dict[str, Any], str]:
    buf = io.StringIO()
    with redirect_stdout(buf):
        result = engine.install_into_repo(
            repo,
            support.SOURCE_WORKFLOWS,
            dry_run=dry_run,
            backup=backup,
            prune=prune,
            yes=yes,
            no_color=True,
            target_layout="aw",
            register=False,
        )
    return result, buf.getvalue()


def _run_update_pointer_inproc(
    repo: Path,
    *,
    dry_run: bool = False,
    use_git: bool = False,
) -> tuple[dict[str, str], str]:
    """Drive engine.update_agents_pointer + manifest persistence directly in-process."""
    manifest_path = manifest_mod.resolve_manifest_path(repo)
    manifest = manifest_mod.load(manifest_path)
    plan = engine.InstallPlan(
        source_root=support.SOURCE_WORKFLOWS,
        repo_root=repo,
        yes=True,
        no_color=True,
        dry_run=dry_run,
        backup=False,
        prune=False,
        manifest=manifest,
    )
    buf = io.StringIO()
    with redirect_stdout(buf):
        results = engine.update_agents_pointer(
            plan, use_git=use_git, timestamp="20261223", target_layout="aw"
        )
    if not dry_run:
        manifest_mod.save(manifest, manifest_path)
    return results, buf.getvalue()


def _seed_baseline_repo(
    repo: Path,
    *,
    pointer_body: str | None = None,
    reporting_body: str | None = None,
    recorded_pointer_body: str | None = None,
    recorded_reporting_body: str | None = None,
    user_before: str = USER_BEFORE_PROSE,
    user_after: str = USER_AFTER_PROSE,
) -> tuple[str, str]:
    """Seed a repo with the frozen overweight baseline aw:block and matching manifest hashes."""
    baseline = _load_baseline_aw_entry()
    base_ptr = baseline["sections"]["pointer"]["body"]
    base_rep = baseline["sections"]["reporting"]["body"]

    disk_ptr = base_ptr if pointer_body is None else pointer_body
    disk_rep = base_rep if reporting_body is None else reporting_body
    rec_ptr = base_ptr if recorded_pointer_body is None else recorded_pointer_body
    rec_rep = base_rep if recorded_reporting_body is None else recorded_reporting_body

    rendered_block = engine.render_aw_block(
        [
            engine.AwSection(engine.AW_POINTER_SLUG, disk_ptr.splitlines()),
            engine.AwSection(engine.AW_REPORTING_SLUG, disk_rep.splitlines()),
        ]
    ).rstrip("\n")
    agents_text = f"{user_before}\n{rendered_block}\n\n{user_after}"
    (repo / "AGENTS.md").write_text(agents_text, encoding="utf-8")

    manifest = manifest_mod.Manifest()
    manifest.record(
        "AGENTS.md#aw:pointer",
        rec_ptr,
        kind="section",
        host="",
        logical_id=engine.AW_POINTER_SLUG,
    )
    manifest.record(
        "AGENTS.md#aw:reporting",
        rec_rep,
        kind="section",
        host="",
        logical_id=engine.AW_REPORTING_SLUG,
    )
    manifest_path = manifest_mod.resolve_manifest_path(repo)
    manifest_mod.save(manifest, manifest_path)
    _configure_target_tracked_project_json(repo)
    return base_ptr, base_rep


@pytest.fixture(autouse=True)
def _isolate_aw_and_home(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> dict[str, Path]:
    """Isolate AW_HOME and HOME for every test so host registries are never touched."""
    aw_home = tmp_path / "isolated_aw_home"
    home_dir = tmp_path / "isolated_home"
    aw_home.mkdir(parents=True, exist_ok=True)
    home_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("AW_HOME", str(aw_home))
    monkeypatch.setenv("HOME", str(home_dir))
    return {"aw_home": aw_home, "home": home_dir}


# ---------------------------------------------------------------------------
# E-01 (a)-(h): Installation, upgrade, local ownership, opt-out, native mirrors, uninstall
# ---------------------------------------------------------------------------


@pytest.mark.core
def test_fresh_install_compact_block_resolves_destinations_and_zero_dangles(
    tmp_path: Path, _isolate_aw_and_home: dict[str, Path]
) -> None:
    """(a) Fresh install writes <= 8,192 B aw:block, resolves all destinations, and leaves zero dangles."""
    repo = support.clone_template_git_repo(tmp_path / "fresh_repo", with_commit=False)
    result, stdout = _run_install_inproc(repo)
    assert not result.get("errors"), result
    assert "has manual modifications" not in stdout

    # register=False + isolated AW_HOME must never create a host registry file.
    registry_path = _isolate_aw_and_home["aw_home"] / "config" / "registry.json"
    assert not registry_path.exists()

    agents_path = repo / "AGENTS.md"
    assert agents_path.is_file()
    aw_block_bytes = _measure_aw_block_bytes(agents_path)
    assert (
        aw_block_bytes <= AW_BLOCK_BUDGET_BYTES
    ), f"Fresh install aw:block is {aw_block_bytes} B (> {AW_BLOCK_BUDGET_BYTES} B)"

    agents_text = agents_path.read_text(encoding="utf-8")
    parsed = engine.parse_aw_block(agents_text)
    assert parsed.found and not parsed.ambiguous
    block_body = "\n".join(s.body for s in parsed.sections)
    concrete_paths = _extract_concrete_aw_paths(block_body)
    assert len(concrete_paths) >= 10
    missing = [rel for rel in concrete_paths if not (repo / rel).exists()]
    assert (
        missing == []
    ), f"Relocated destinations missing after fresh install: {missing}"

    # Verify relocated workflow/template/quickstart destinations explicitly exist on disk.
    for required_dest in (
        ".aw/AGENT_QUICKSTART.md",
        ".aw/system/workflows/index.md",
        ".aw/system/workflows/askme/askme.md",
        ".aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md",
        ".aw/system/workflows/exec-set/exec-set.md",
        ".aw/system/workflows/templates/plans-README.md",
    ):
        assert (
            repo / required_dest
        ).is_file(), f"Missing shipped file: {required_dest}"

    _configure_target_tracked_project_json(repo)
    dangles = doctor.probe_installed_doc_references(repo)
    assert dangles == [], f"Unexpected dangling doc references: {dangles}"


@pytest.mark.core
def test_upgrade_from_frozen_long_baseline_preserves_user_bytes_and_shrinks_block(
    tmp_path: Path, _isolate_aw_and_home: dict[str, Path]
) -> None:
    """(b) Upgrading from the 37,865 B baseline shrinks aw:block <= 8,192 B with byte-identical user prose."""
    baseline = _load_baseline_aw_entry()
    assert len(baseline["block"].encode("utf-8")) > 32768

    repo = support.clone_template_git_repo(tmp_path / "upgrade_repo", with_commit=False)
    _seed_baseline_repo(repo)

    agents_path = repo / "AGENTS.md"
    raw_before = agents_path.read_bytes()
    before_bytes = _measure_aw_block_bytes(agents_path)
    assert before_bytes == int(baseline["block_bytes"])
    parsed_before = engine.parse_aw_block(raw_before.decode("utf-8"))
    assert parsed_before.found and not parsed_before.ambiguous

    # Confirm seeded manifest hashes match baseline_control.json measurements.
    seeded_manifest = manifest_mod.load(manifest_mod.resolve_manifest_path(repo))
    assert (
        seeded_manifest.recorded_hash("AGENTS.md#aw:pointer")
        == baseline["sections"]["pointer"]["manifest_hash"]
    )
    assert (
        seeded_manifest.recorded_hash("AGENTS.md#aw:reporting")
        == baseline["sections"]["reporting"]["manifest_hash"]
    )

    result, stdout = _run_install_inproc(repo)
    assert not result.get("errors"), result
    assert "has manual modifications" not in stdout
    assert not (_isolate_aw_and_home["aw_home"] / "config" / "registry.json").exists()

    raw_after = agents_path.read_bytes()
    after_text = raw_after.decode("utf-8")
    parsed_after = engine.parse_aw_block(after_text)
    assert parsed_after.found and not parsed_after.ambiguous

    # User-owned regions before and after aw:block must remain byte-identical (raw bytes + parsed).
    assert _extract_raw_outside_aw_block(raw_after) == _extract_raw_outside_aw_block(
        raw_before
    )
    assert parsed_after.before.encode("utf-8") == parsed_before.before.encode("utf-8")
    assert parsed_after.after.encode("utf-8") == parsed_before.after.encode("utf-8")
    assert USER_BEFORE_PROSE.rstrip("\n") in parsed_after.before
    assert USER_AFTER_PROSE.rstrip("\n") in parsed_after.after

    after_bytes = _measure_aw_block_bytes(agents_path)
    assert (
        after_bytes <= AW_BLOCK_BUDGET_BYTES
    ), f"Upgraded aw:block is {after_bytes} B (> {AW_BLOCK_BUDGET_BYTES} B)"
    assert after_bytes < before_bytes

    concrete_paths = _extract_concrete_aw_paths(
        "\n".join(s.body for s in parsed_after.sections)
    )
    missing = [rel for rel in concrete_paths if not (repo / rel).exists()]
    assert missing == [], f"Relocated destinations missing after upgrade: {missing}"

    dangles = doctor.probe_installed_doc_references(repo)
    assert dangles == [], f"Unexpected dangling doc references after upgrade: {dangles}"

    upgraded_manifest = manifest_mod.load(manifest_mod.resolve_manifest_path(repo))
    by_slug = {s.slug: s.body for s in parsed_after.sections}
    assert upgraded_manifest.recorded_hash(
        "AGENTS.md#aw:pointer"
    ) == manifest_mod.hash_content(by_slug["pointer"])
    assert upgraded_manifest.recorded_hash(
        "AGENTS.md#aw:reporting"
    ) == manifest_mod.hash_content(by_slug["reporting"])


@pytest.mark.core
def test_repeat_unchanged_install_produces_zero_diffs_and_zero_warnings(
    tmp_path: Path,
) -> None:
    """(c) Repeat install on an unchanged repo yields zero byte diffs and zero preservation warnings."""
    repo = _copy_installed_template(tmp_path / "repeat_repo", committed=False)
    before_snap = _snapshot_tree_bytes(repo)

    second_res, second_out = _run_install_inproc(repo)
    after_snap = _snapshot_tree_bytes(repo)

    assert not second_res.get("errors"), second_res
    assert "Warning:" not in second_out
    assert "has manual modifications" not in second_out
    assert after_snap == before_snap

    # Confirm update_agents_pointer also reports already current with zero diffs.
    ptr_res, ptr_out = _run_update_pointer_inproc(repo)
    assert ptr_res["AGENTS.md"] == "pointer already current"
    assert "Warning:" not in ptr_out
    assert _snapshot_tree_bytes(repo) == before_snap


@pytest.mark.core
def test_dry_run_preview_makes_zero_filesystem_writes(tmp_path: Path) -> None:
    """(d) Running install_into_repo with dry_run=True writes nothing on fresh or upgradeable repos."""
    # Fresh empty repository.
    fresh_repo = support.clone_template_git_repo(
        tmp_path / "dry_fresh", with_commit=False
    )
    fresh_before = _snapshot_tree_bytes(fresh_repo)
    fresh_res, _ = _run_install_inproc(fresh_repo, dry_run=True)
    assert not fresh_res.get("errors"), fresh_res
    assert _snapshot_tree_bytes(fresh_repo) == fresh_before
    assert not (fresh_repo / "AGENTS.md").exists()
    assert not (fresh_repo / ".aw").exists()

    # Seeded long-baseline repository awaiting upgrade.
    upgrade_repo = support.clone_template_git_repo(
        tmp_path / "dry_upgrade", with_commit=False
    )
    _seed_baseline_repo(upgrade_repo)
    upgrade_before = _snapshot_tree_bytes(upgrade_repo)
    upgrade_res, _ = _run_install_inproc(upgrade_repo, dry_run=True)
    assert not upgrade_res.get("errors"), upgrade_res
    assert _snapshot_tree_bytes(upgrade_repo) == upgrade_before


@pytest.mark.core
@pytest.mark.parametrize("modified_slug", ["pointer", "reporting"])
def test_local_modification_preserves_edited_section_and_upgrades_untouched_sibling(
    tmp_path: Path, modified_slug: str
) -> None:
    """(e) Local modification preserves the edited section with a keyed warning while upgrading its sibling."""
    repo = support.clone_template_git_repo(
        tmp_path / f"local_edit_{modified_slug}", with_commit=False
    )
    baseline = _load_baseline_aw_entry()
    base_ptr = baseline["sections"]["pointer"]["body"]
    old_rep = "## Legacy Reporting Baseline\nOld reporting contract awaiting refresh."
    custom_body = (
        f"## Local Custom {modified_slug}\nMaintainer override for {modified_slug}."
    )

    if modified_slug == "pointer":
        _seed_baseline_repo(
            repo,
            pointer_body=custom_body,
            reporting_body=old_rep,
            recorded_pointer_body=base_ptr,
            recorded_reporting_body=old_rep,
        )
        sibling_slug = "reporting"
        expected_sibling_body = reporting_contract.contract_text().rstrip("\n")
    else:
        _seed_baseline_repo(
            repo,
            pointer_body=base_ptr,
            reporting_body=custom_body,
            recorded_pointer_body=base_ptr,
            recorded_reporting_body=old_rep,
        )
        sibling_slug = "pointer"
        expected_sibling_body = engine.agents_pointer_prose(target_layout="aw").rstrip(
            "\n"
        )

    agents_path = repo / "AGENTS.md"
    raw_before = agents_path.read_bytes()
    parsed_before = engine.parse_aw_block(raw_before.decode("utf-8"))
    manifest_before = manifest_mod.load(manifest_mod.resolve_manifest_path(repo))
    orig_modified_hash = manifest_before.recorded_hash(f"AGENTS.md#aw:{modified_slug}")

    _, stdout = _run_update_pointer_inproc(repo)

    expected_key = f"AGENTS.md#aw:{modified_slug}"
    sibling_key = f"AGENTS.md#aw:{sibling_slug}"
    assert f"Warning: {expected_key} has manual modifications;" in stdout
    assert f"Warning: {sibling_key} has manual modifications;" not in stdout

    raw_after = agents_path.read_bytes()
    parsed_after = engine.parse_aw_block(raw_after.decode("utf-8"))
    assert parsed_after.found and not parsed_after.ambiguous
    assert _extract_raw_outside_aw_block(raw_after) == _extract_raw_outside_aw_block(
        raw_before
    )
    assert parsed_after.before.encode("utf-8") == parsed_before.before.encode("utf-8")
    assert parsed_after.after.encode("utf-8") == parsed_before.after.encode("utf-8")

    by_slug = {s.slug: s.body for s in parsed_after.sections}
    assert by_slug[modified_slug] == custom_body
    assert by_slug[sibling_slug] == expected_sibling_body

    manifest_after = manifest_mod.load(manifest_mod.resolve_manifest_path(repo))
    assert manifest_after.recorded_hash(expected_key) == orig_modified_hash
    assert manifest_after.recorded_hash(sibling_key) == manifest_mod.hash_content(
        expected_sibling_body
    )


@pytest.mark.core
@pytest.mark.parametrize("kept_slug", ["pointer", "reporting"])
def test_missing_section_without_tombstone_restores_only_absent_section(
    tmp_path: Path, kept_slug: str
) -> None:
    """(f) Keeping only one section with no decline tombstone restores only the missing section."""
    missing_slug = "reporting" if kept_slug == "pointer" else "pointer"
    repo = support.clone_template_git_repo(
        tmp_path / f"missing_{missing_slug}", with_commit=False
    )
    live_sections = {
        s.slug: s.body for s in engine.agents_managed_sections(target_layout="aw")
    }

    single_block = engine.render_aw_block(
        [engine.AwSection(kept_slug, live_sections[kept_slug].splitlines())]
    ).rstrip("\n")
    agents_text = f"{USER_BEFORE_PROSE}\n{single_block}\n\n{USER_AFTER_PROSE}"
    agents_path = repo / "AGENTS.md"
    agents_path.write_text(agents_text, encoding="utf-8")

    manifest = manifest_mod.Manifest()
    manifest.record(
        f"AGENTS.md#aw:{kept_slug}",
        live_sections[kept_slug],
        kind="section",
        host="",
        logical_id=kept_slug,
    )
    manifest_mod.save(manifest, manifest_mod.resolve_manifest_path(repo))
    _configure_target_tracked_project_json(repo)

    raw_before = agents_path.read_bytes()
    parsed_before = engine.parse_aw_block(raw_before.decode("utf-8"))
    assert [s.slug for s in parsed_before.sections] == [kept_slug]

    _, stdout = _run_update_pointer_inproc(repo)
    assert "has manual modifications" not in stdout

    raw_after = agents_path.read_bytes()
    parsed_after = engine.parse_aw_block(raw_after.decode("utf-8"))
    assert parsed_after.found and not parsed_after.ambiguous
    assert _extract_raw_outside_aw_block(raw_after) == _extract_raw_outside_aw_block(
        raw_before
    )

    by_slug = {s.slug: s.body for s in parsed_after.sections}
    assert set(by_slug.keys()) == {"pointer", "reporting"}
    assert by_slug[kept_slug] == live_sections[kept_slug]
    assert by_slug[missing_slug] == live_sections[missing_slug]

    # Also verify via merge_aw_block directly that a locally customized kept section stays intact
    # while the missing sibling is restored.
    custom_kept = f"## Custom Kept {kept_slug}\nDo not overwrite kept section."
    custom_block = engine.render_aw_block(
        [engine.AwSection(kept_slug, custom_kept.splitlines())]
    ).rstrip("\n")
    custom_doc = f"{USER_BEFORE_PROSE}\n{custom_block}\n\n{USER_AFTER_PROSE}"
    direct_manifest = manifest_mod.Manifest()
    direct_manifest.record(
        f"AGENTS.md#aw:{kept_slug}",
        live_sections[kept_slug],
        kind="section",
        host="",
        logical_id=kept_slug,
    )
    warns: list[str] = []
    merged, action = engine.merge_aw_block(
        custom_doc,
        engine.agents_managed_sections(target_layout="aw"),
        default_header="# AGENTS",
        manifest=direct_manifest,
        file_key="AGENTS.md",
        warnings=warns,
    )
    assert action == "refreshed"
    merged_parsed = engine.parse_aw_block(merged)
    merged_by_slug = {s.slug: s.body for s in merged_parsed.sections}
    assert merged_by_slug[kept_slug] == custom_kept
    assert merged_by_slug[missing_slug] == live_sections[missing_slug]
    assert merged_parsed.before.encode("utf-8") == parsed_before.before.encode("utf-8")
    assert merged_parsed.after.encode("utf-8") == parsed_before.after.encode("utf-8")
    assert len(warns) == 1 and f"AGENTS.md#aw:{kept_slug}" in warns[0]


@pytest.mark.core
@pytest.mark.parametrize("declined_slug", ["pointer", "reporting"])
def test_prior_opt_out_honors_decline_tombstone_across_upgrades(
    tmp_path: Path, declined_slug: str
) -> None:
    """(g) Manifest.mark_declined omits the declined section across upgrades while updating its sibling."""
    kept_slug = "reporting" if declined_slug == "pointer" else "pointer"
    repo = support.clone_template_git_repo(
        tmp_path / f"declined_{declined_slug}", with_commit=False
    )
    old_rep = "## Legacy Reporting Baseline\nOlder reporting contract awaiting refresh."
    baseline = _load_baseline_aw_entry()
    base_ptr = baseline["sections"]["pointer"]["body"]

    _seed_baseline_repo(
        repo,
        pointer_body=base_ptr,
        reporting_body=old_rep,
        recorded_pointer_body=base_ptr,
        recorded_reporting_body=old_rep,
    )
    manifest_path = manifest_mod.resolve_manifest_path(repo)
    manifest = manifest_mod.load(manifest_path)
    declined_key = f"AGENTS.md#aw:{declined_slug}"
    manifest.mark_declined(declined_key)
    manifest_mod.save(manifest, manifest_path)

    agents_path = repo / "AGENTS.md"
    raw_before = agents_path.read_bytes()

    # First upgrade: declined section is omitted, non-declined sibling updates to live compact prose.
    _, out1 = _run_update_pointer_inproc(repo)
    assert "has manual modifications" not in out1

    raw_after = agents_path.read_bytes()
    parsed_after = engine.parse_aw_block(raw_after.decode("utf-8"))
    assert parsed_after.found and not parsed_after.ambiguous
    assert _extract_raw_outside_aw_block(raw_after) == _extract_raw_outside_aw_block(
        raw_before
    )

    by_slug = {s.slug: s.body for s in parsed_after.sections}
    assert declined_slug not in by_slug
    assert list(by_slug.keys()) == [kept_slug]
    expected_kept = (
        engine.agents_pointer_prose(target_layout="aw").rstrip("\n")
        if kept_slug == "pointer"
        else reporting_contract.contract_text().rstrip("\n")
    )
    assert by_slug[kept_slug] == expected_kept

    # Repeat upgrade must continue honoring the tombstone with zero diffs and zero warnings.
    snap_after_first = _snapshot_tree_bytes(repo)
    res2, out2 = _run_update_pointer_inproc(repo)
    assert res2["AGENTS.md"] == "pointer already current"
    assert "Warning:" not in out2
    assert _snapshot_tree_bytes(repo) == snap_after_first

    reloaded = manifest_mod.load(manifest_path)
    assert reloaded.is_declined(declined_key) is True
    assert reloaded.recorded_hash(
        f"AGENTS.md#aw:{kept_slug}"
    ) == manifest_mod.hash_content(expected_kept)


@pytest.mark.core
def test_native_instruction_files_mirror_only_when_present(tmp_path: Path) -> None:
    """(h.1) NATIVE_AGENT_FILES (CLAUDE.md, GEMINI.md) receive mirrored updates only when pre-existing."""
    assert engine.NATIVE_AGENT_FILES == ("CLAUDE.md", "GEMINI.md")
    repo = support.clone_template_git_repo(
        tmp_path / "native_mirrors", with_commit=False
    )
    baseline = _load_baseline_aw_entry()

    claude_before = "# Claude Local Rules\n\nKeep these Claude-specific guidelines.\n"
    claude_after = "## Claude Footer\n\nExact footer bytes.\n"
    claude_seeded = f"{claude_before}\n{baseline['block']}\n\n{claude_after}"
    (repo / "CLAUDE.md").write_text(claude_seeded, encoding="utf-8")

    manifest = manifest_mod.Manifest()
    manifest.record(
        "CLAUDE.md#aw:pointer",
        baseline["sections"]["pointer"]["body"],
        kind="section",
        host="",
        logical_id=engine.AW_POINTER_SLUG,
    )
    manifest.record(
        "CLAUDE.md#aw:reporting",
        baseline["sections"]["reporting"]["body"],
        kind="section",
        host="",
        logical_id=engine.AW_REPORTING_SLUG,
    )
    manifest_mod.save(manifest, manifest_mod.resolve_manifest_path(repo))
    claude_raw_before = (repo / "CLAUDE.md").read_bytes()

    # First pass: CLAUDE.md exists (upgraded in place), GEMINI.md is absent (must NOT be created).
    res1, out1 = _run_update_pointer_inproc(repo)
    assert res1["GEMINI.md"] == "not present (skipped)"
    assert "has manual modifications" not in out1
    assert not (repo / "GEMINI.md").exists(), "Absent GEMINI.md must never be created"
    assert (repo / "CLAUDE.md").is_file()

    claude_raw_after = (repo / "CLAUDE.md").read_bytes()
    assert _extract_raw_outside_aw_block(
        claude_raw_after
    ) == _extract_raw_outside_aw_block(claude_raw_before)
    assert _measure_aw_block_bytes(repo / "CLAUDE.md") <= AW_BLOCK_BUDGET_BYTES

    # Now create GEMINI.md with user prose only and re-run: GEMINI.md receives mirrored block.
    gemini_user = "# Gemini Local Rules\n\nPreserve every byte of these rules.\n"
    (repo / "GEMINI.md").write_text(gemini_user, encoding="utf-8")
    _, out2 = _run_update_pointer_inproc(repo)
    assert "has manual modifications" not in out2

    gemini_parsed = engine.parse_aw_block(
        (repo / "GEMINI.md").read_text(encoding="utf-8")
    )
    assert gemini_parsed.found and not gemini_parsed.ambiguous
    assert gemini_parsed.before.startswith(gemini_user)
    assert _measure_aw_block_bytes(repo / "GEMINI.md") <= AW_BLOCK_BUDGET_BYTES


@pytest.mark.core
def test_uninstall_strips_only_managed_block_and_leaves_user_bytes_identical(
    tmp_path: Path,
) -> None:
    """(h.2) uninstall_repo removes only aw:block from AGENTS.md and existing native files."""
    repo = _copy_installed_template(tmp_path / "uninstall_repo", committed=True)

    agents_user_only = f"{USER_BEFORE_PROSE}\n{USER_AFTER_PROSE}"
    claude_user_only = "# Claude Repo Rules\n\nUser-owned Claude prose.\n"
    gemini_user_only = "# Gemini Repo Rules\n\nUser-owned Gemini prose.\n"

    # Place user prose before & after aw:block in AGENTS.md and seed both native mirrors.
    live_block = engine.agents_managed_block(target_layout="aw").rstrip("\n")
    (repo / "AGENTS.md").write_text(
        f"{USER_BEFORE_PROSE}\n{live_block}\n\n{USER_AFTER_PROSE}",
        encoding="utf-8",
    )
    (repo / "CLAUDE.md").write_text(claude_user_only, encoding="utf-8")
    (repo / "GEMINI.md").write_text(gemini_user_only, encoding="utf-8")
    _run_update_pointer_inproc(repo, use_git=True)
    support.git(repo, "add", "AGENTS.md", "CLAUDE.md", "GEMINI.md")
    support.git(repo, "commit", "-q", "-m", "seed user prose with native mirrors")

    for rel in ("AGENTS.md", "CLAUDE.md", "GEMINI.md"):
        text = (repo / rel).read_text(encoding="utf-8")
        assert "<!-- aw:block -->" in text
        assert "<!-- /aw:block -->" in text

    changed: list[str] = []
    engine.uninstall_repo(repo, use_git=True, force=True, changed_out=changed)

    for rel, expected_bytes in (
        ("AGENTS.md", agents_user_only.encode("utf-8")),
        ("CLAUDE.md", claude_user_only.encode("utf-8")),
        ("GEMINI.md", gemini_user_only.encode("utf-8")),
    ):
        actual = (repo / rel).read_bytes()
        assert b"<!-- aw:block -->" not in actual
        assert b"<!-- /aw:block -->" not in actual
        assert b"<!-- aw:pointer -->" not in actual
        assert b"<!-- aw:reporting -->" not in actual
        assert actual == expected_bytes, f"User bytes altered in {rel} after uninstall"
        assert rel in changed


@pytest.mark.core
def test_uninstall_keeps_absent_native_files_absent_and_preserves_agents_user_bytes(
    tmp_path: Path,
) -> None:
    """(h.3) Absent native files remain absent across install + uninstall while AGENTS.md user bytes stay identical."""
    repo_no_native = support.clone_template_git_repo(
        tmp_path / "uninstall_no_native", with_commit=False
    )
    agents_user_only = f"{USER_BEFORE_PROSE}\n{USER_AFTER_PROSE}"
    (repo_no_native / "AGENTS.md").write_text(agents_user_only, encoding="utf-8")
    _run_update_pointer_inproc(repo_no_native)
    assert "<!-- aw:block -->" in (repo_no_native / "AGENTS.md").read_text(
        encoding="utf-8"
    )
    assert not (repo_no_native / "CLAUDE.md").exists()
    assert not (repo_no_native / "GEMINI.md").exists()

    engine.uninstall_repo(repo_no_native, use_git=False, force=True)
    assert not (repo_no_native / "CLAUDE.md").exists()
    assert not (repo_no_native / "GEMINI.md").exists()
    assert (repo_no_native / "AGENTS.md").read_bytes() == agents_user_only.encode(
        "utf-8"
    )


# ---------------------------------------------------------------------------
# E-02: Zero hidden cost restoration in command shims, runner prompts, and IPD scaffolds
# ---------------------------------------------------------------------------


@pytest.mark.core
def test_command_shims_remain_compact_and_do_not_absorb_relocated_pointer_prose() -> (
    None
):
    """Generated .opencode and .claude command shims end with shim_pointer_line and absorb no moved essays."""
    baseline_pointer = _load_baseline_aw_entry()["sections"]["pointer"]["body"]
    for label, phrase in RELOCATED_POINTER_ESSAYS:
        assert (
            phrase in baseline_pointer
        ), f"Sanity check failed: relocated essay {label!r} not in baseline_control.json"

    repo = _get_installed_template(committed=False)
    expected_pointer_line = reporting_contract.shim_pointer_line()
    full_reporting_contract = reporting_contract.contract_text()

    for shim_dir, host_tool in (
        (".opencode/commands", "opencode"),
        (".claude/commands", "claude"),
    ):
        dir_path = repo / shim_dir
        assert dir_path.is_dir(), f"Missing shim dir: {shim_dir}"
        all_md = sorted(dir_path.glob("*.md"))
        command_shims = [p for p in all_md if p.name.startswith("aw-")]
        assert (
            len(command_shims) >= 20
        ), f"Expected >= 20 command shims in {shim_dir}, found {len(command_shims)}"

        total_bytes = 0
        for md_path in all_md:
            text = md_path.read_text(encoding="utf-8")
            size_bytes = len(text.encode("utf-8"))
            total_bytes += size_bytes

            assert (
                full_reporting_contract not in text
            ), f"{md_path.name} in {shim_dir} copied full reporting contract"
            for label, phrase in RELOCATED_POINTER_ESSAYS:
                assert (
                    phrase not in text
                ), f"{md_path.name} in {shim_dir} absorbed relocated essay {label!r}"

            if md_path in command_shims:
                assert text.endswith(
                    expected_pointer_line
                ), f"{md_path.name} in {shim_dir} must end with reporting_contract.shim_pointer_line()"
                assert engine.validate_shim_grammar(
                    text, host_tool
                ), f"{md_path.name} in {shim_dir} failed {host_tool} shim grammar check"
                assert (
                    size_bytes <= 2500
                ), f"{md_path.name} in {shim_dir} grew to {size_bytes} B (> 2,500 B compact bound)"

        assert (
            total_bytes <= 30000
        ), f"{shim_dir} corpus grew to {total_bytes} B (> 30,000 B compact bound)"


@pytest.mark.core
def test_runner_prompts_and_ipd_scaffolds_do_not_absorb_relocated_pointer_prose(
    tmp_path: Path,
) -> None:
    """build_prompt, build_review_prompt, build_verifier_prompt, and build_skeleton absorb no moved essays."""
    baseline_pointer = _load_baseline_aw_entry()["sections"]["pointer"]["body"]
    live_pointer = engine.agents_pointer_prose(target_layout="aw")
    for label, phrase in RELOCATED_POINTER_ESSAYS:
        assert (
            phrase in baseline_pointer
        ), f"Sanity check failed: relocated essay {label!r} not in baseline_control.json"
        assert (
            phrase not in live_pointer
        ), f"Relocated essay {label!r} still present in live aw:pointer"

    repo = tmp_path / "prompt_repo"
    repo.mkdir()
    run_dir = tmp_path / "run_dir"
    plan_rel = ".aw/records/plans/pending/20261221-demo-01-abcde-fgh12-sample.ipd.md"
    plan_path = repo / plan_rel
    item: dict[str, Any] = {
        "position": 1,
        "id6": "abcde-fgh12",
        "setid": "demo",
        "path": plan_rel,
        "action": "execute",
        "attempts": [],
    }
    state: dict[str, Any] = {
        "run_id": "run-demo-001",
        "repo": str(repo),
        "queue": [item],
    }

    host_labels = (
        ("oc", runner_shared.OC_HOST_LABELS),
        ("agy", runner_shared.AGY_HOST_LABELS),
        ("codex", runner_shared.CODEX_HOST_LABELS),
        ("kiro", runner_shared.KIRO_HOST_LABELS),
    )

    for host_name, labels in host_labels:
        for recovery in (False, True):
            exec_prompt = runner_shared.build_prompt(
                item, state, run_dir, plan_path, recovery, labels=labels
            )
            assert exec_prompt.strip()
            for label, phrase in RELOCATED_POINTER_ESSAYS:
                assert (
                    phrase not in exec_prompt
                ), f"build_prompt({host_name}, recovery={recovery}) absorbed relocated essay {label!r}"

        for audit in (False, True):
            verifier_prompt = runner_shared.build_verifier_prompt(
                item, state, run_dir, plan_path, labels=labels, audit=audit
            )
            assert verifier_prompt.strip()
            for label, phrase in RELOCATED_POINTER_ESSAYS:
                assert (
                    phrase not in verifier_prompt
                ), f"build_verifier_prompt({host_name}, audit={audit}) absorbed relocated essay {label!r}"

    # Review prompt must stay a concise slash-command invocation without appended pointer essays.
    review_prompt = runner_shared.build_review_prompt(
        item, state, run_dir, plan_path, repo
    )
    assert review_prompt == f"/aw-plan-review {plan_rel}"
    assert len(review_prompt.encode("utf-8")) <= 256
    for label, phrase in RELOCATED_POINTER_ESSAYS:
        assert (
            phrase not in review_prompt
        ), f"build_review_prompt absorbed relocated essay {label!r}"

    # IPD scaffolds across child (set + standalone) and orchestrator kinds stay compact and clean.
    for kind, set_name, order in (
        ("child", "demo", 1),
        ("child", None, None),
        ("orchestrator", "demo", 0),
    ):
        skeleton = ipd_authoring.build_skeleton(
            kind=kind,
            title=f"Sample {kind} plan",
            author="tester",
            when="2026-12-23",
            set_name=set_name,
            order=order,
            plan_id="abcde-fgh12",
        )
        assert skeleton.strip()
        assert (
            len(skeleton.encode("utf-8")) <= 6000
        ), f"build_skeleton(kind={kind}) grew unexpectedly to {len(skeleton.encode('utf-8'))} B"
        for label, phrase in RELOCATED_POINTER_ESSAYS:
            assert (
                phrase not in skeleton
            ), f"build_skeleton(kind={kind}) absorbed relocated essay {label!r}"
