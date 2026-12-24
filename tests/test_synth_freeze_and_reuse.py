"""Behavioral tests for agent_workflows/synth_freeze.py (IPD 38cay-zon70 E-02/E-03, V-02/V-03).

Covers specification 37jip-mej96:
- R-01 / AC-1: ambiguous brief sources ('brief-source-ambiguous'), missing brief, TTY stdin
  ('stdin-is-terminal'), >256 KiB cap on all brief sources, invalid UTF-8, fail-level brief leak
  ('leak-detected'), and setid 'last' / >24-char refusal via validate_setid_for_authoring;
- R-04 / AC-4: --prepare-only --apply via injectable prompt_renderer stopping in 'prepared' with
  zero launched processes and verify_prepared_prompts digest verification;
- R-21 / AC-17: structured obligation numbering B-1..B-n (ignoring fenced code blocks, preserving
  nested sub-bullets) and unstructured spec brief B-1 + 'brief-unstructured';
- R-110 / AC-79: research brief without Questions exiting 2 'research-questions-missing',
  --brief-text creating B-1, and --as-of YYYY-MM-DD calendar validation;
- R-24 / R-24a / AC-63 / AC-103: packet.json hashes matching git show <commit>:<path>, leak-scanned
  <C>/sources/ copies with companion-relative paths, --source-scope docs/ accepting docs/a.md and
  refusing docs2/a.md and agent_workflows/cli.py with 'source-out-of-scope', and dirty worktree
  warning vs --freeze-worktree refusal;
- R-04a / R-95 / AC-51b / AC-90: --request-id reuse ('request_id_reused: true' even while first
  run is active), 'request-id-conflict' on altered config, fresh run when omitted, and 'set-busy'
  refusal and release;
- R-25 / R-25b / AC-16 / AC-16b / AC-29 / AC-77: verify_resume_digests ('brief-changed',
  'config-changed'), commit inheritance and 'commit-mismatch-under-reuse', --from-run on capped
  and running and terminal runs, superseding old run/spec/intermediates, copying candidates with
  new id6s/reused_from and open findings with 'was:' links, and never copying working docs/matrices.
"""

from __future__ import annotations

import datetime
import hashlib
import io
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Dict, List

import pytest

from agent_workflows import (
    artifact_meta,
    research_contract,
    runner_shared,
    synth_freeze,
    synth_state,
)
from tests import support


def _git(repo: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", *args],
        cwd=str(repo),
        capture_output=True,
        text=True,
        check=False,
        env=support.clean_git_env(),
    )
    assert proc.returncode == 0, f"git {' '.join(args)} failed: {proc.stderr}"
    return proc.stdout.strip()


_TEMPLATE_REPO_CACHE: Dict[str, Path] = {}


def _get_template_repo() -> Path:
    cached = _TEMPLATE_REPO_CACHE.get("default")
    if cached is not None and (cached / ".git").is_dir():
        return cached
    base = Path(tempfile.mkdtemp(prefix="aw-synth-freeze-tpl-"))
    support.register_process_tempdir(base, reset=_TEMPLATE_REPO_CACHE.clear)
    repo = support.clone_template_git_repo(
        base / "repo", with_commit=False, branch="main"
    )
    (repo / ".aw" / "records" / "meta").mkdir(parents=True)
    (repo / ".aw" / "records" / "research").mkdir(parents=True)
    (repo / ".aw" / "records" / "specs" / "draft").mkdir(parents=True)
    cfg = repo / ".aw" / "config"
    cfg.mkdir(parents=True)
    (cfg / "project.json").write_text(
        json.dumps({"metadata_schema": 2}) + "\n", encoding="utf-8"
    )
    (repo / ".gitignore").write_text(".aw/state/\n", encoding="utf-8")
    (repo / "docs").mkdir(parents=True)
    (repo / "docs" / "a.md").write_text(
        "# Doc A\nHello from docs/a.md.\n", encoding="utf-8"
    )
    (repo / "docs2").mkdir(parents=True)
    (repo / "docs2" / "a.md").write_text(
        "# Doc2 A\nOutside docs/ scope.\n", encoding="utf-8"
    )
    (repo / "agent_workflows").mkdir(parents=True)
    (repo / "agent_workflows" / "cli.py").write_text("# CLI stub\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "init")
    _TEMPLATE_REPO_CACHE["default"] = repo
    return repo


def _init_repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("AW_HOME", str(tmp_path / "aw_home"))
    repo = tmp_path / "repo"
    shutil.copytree(
        _get_template_repo(),
        repo,
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns("maintenance.lock", "gc.pid", "auto-gc.pid"),
    )
    return repo


def _sample_config(**overrides: Any) -> Dict[str, Any]:
    base: Dict[str, Any] = {
        "kind": "spec",
        "mode": "thorough",
        "gates": "exceptions",
        "refine_cap": 3,
        "synth_refine_cap": 3,
        "max_dispatches": 40,
        "retry_budget": 2,
        "concurrency": 2,
        "review": "cross",
        "participants": [
            {
                "label": "opus",
                "profile": "opus-high",
                "runner": "oc",
                "ace": "opencode",
                "model": "opus55high",
                "model_id": "anthropic/claude-opus-5.5",
            },
            {
                "label": "gem",
                "profile": "agy-gem",
                "runner": "agy",
                "ace": "agy",
                "model": "gemini38flashhigh",
                "model_id": "gemini-3.8-flash-high",
            },
        ],
    }
    base.update(overrides)
    return base


class _TtyStringIO(io.StringIO):
    def isatty(self) -> bool:
        return True


@pytest.mark.core
def test_brief_source_validation_size_utf8_leaks_and_setid(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """AC-1: brief source ambiguity, missing, TTY stdin, >256 KiB, leaks, and setid checks."""
    repo = _init_repo(tmp_path, monkeypatch)
    brief_file = tmp_path / "brief.md"
    brief_file.write_text(
        "# Cache Layer\n\n## Objectives\n- Add cache\n", encoding="utf-8"
    )

    runs_root = runner_shared.state_root(repo)
    research_root = research_contract.resolve_research_root(repo)

    # Ambiguous brief sources exit 2 writing nothing
    with pytest.raises(synth_freeze.SynthFreezeError) as amb:
        synth_freeze.freeze_run(
            repo_root=repo,
            resolved_config=_sample_config(),
            brief_path=brief_file,
            brief_text="inline text",
        )
    assert amb.value.code == "brief-source-ambiguous"
    assert amb.value.exit_code == 2
    assert not any(runs_root.glob("run-*")) if runs_root.exists() else True
    assert list(research_root.rglob("*.md")) == []

    # Missing brief
    with pytest.raises(synth_freeze.SynthFreezeError) as missing:
        synth_freeze.ingest_brief(repo_root=repo)
    assert missing.value.code == "brief-missing"
    assert missing.value.exit_code == 2

    # TTY stdin refused with stdin-is-terminal
    with pytest.raises(synth_freeze.SynthFreezeError) as tty_exc:
        synth_freeze.ingest_brief(
            repo_root=repo, brief_path="-", stdin_stream=_TtyStringIO("ignored")
        )
    assert tty_exc.value.code == "stdin-is-terminal"
    assert tty_exc.value.exit_code == 2

    # >256 KiB refused across file, stdin, and --brief-text
    oversize_text = "# Big\n\n" + ("a" * (synth_freeze.MAX_BRIEF_BYTES + 10))
    big_file = tmp_path / "big.md"
    big_file.write_text(oversize_text, encoding="utf-8")
    for kwargs in (
        {"brief_path": big_file},
        {"brief_path": "-", "stdin_stream": io.StringIO(oversize_text)},
        {"brief_text": oversize_text},
    ):
        with pytest.raises(synth_freeze.SynthFreezeError) as big_exc:
            synth_freeze.ingest_brief(repo_root=repo, **kwargs)
        assert big_exc.value.exit_code == 2
        assert big_exc.value.code == "brief-too-large"

    # Invalid UTF-8 refused
    bad_utf8 = tmp_path / "bad.bin"
    bad_utf8.write_bytes(b"\xff\xfe\xfd")
    with pytest.raises(synth_freeze.SynthFreezeError) as utf_exc:
        synth_freeze.ingest_brief(repo_root=repo, brief_path=bad_utf8)
    assert utf_exc.value.exit_code == 2

    # Fail-level leak in brief exits 2 'leak-detected' without creating any run
    leaked_home = os.path.expanduser("~")
    with pytest.raises(synth_freeze.SynthFreezeError) as leak_exc:
        synth_freeze.freeze_run(
            repo_root=repo,
            resolved_config=_sample_config(),
            brief_text=f"# Secret\nSee {leaked_home}/credentials.json\n",
        )
    assert leak_exc.value.code == "leak-detected"
    assert leak_exc.value.exit_code == 2
    assert list(research_root.rglob("*.md")) == []

    # Setid 'last' refused
    with pytest.raises(synth_freeze.SynthFreezeError) as last_exc:
        synth_freeze.ingest_brief(repo_root=repo, brief_path=brief_file, set_id="last")
    assert last_exc.value.exit_code == 2

    # Setid >24 chars refused via validate_setid_for_authoring
    with pytest.raises(synth_freeze.SynthFreezeError) as long_exc:
        synth_freeze.ingest_brief(
            repo_root=repo,
            brief_path=brief_file,
            set_id="this-set-identifier-is-way-too-long",
        )
    assert long_exc.value.exit_code == 2

    # Default setid cuts back to last hyphen within first 14 chars
    derived = synth_freeze.ingest_brief(
        repo_root=repo,
        brief_text="# Cache Layer Design Proposal\n\n## Objectives\n- Fast reads\n",
    )
    assert derived.base_slug == "cache-layer-design-proposal"
    assert derived.brief_slug == "cache-layer-design-proposal-brief"
    assert derived.set_id == "cache-layer"
    assert len(derived.set_id) <= 14


@pytest.mark.core
def test_obligation_numbering_and_research_brief_rules(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """AC-17, AC-79: structured B-1..B-n numbering, fenced code blocks, unstructured, research."""
    repo = _init_repo(tmp_path, monkeypatch)

    structured_text = (
        "# Storage Engine\n\n"
        "## Objectives\n"
        "- Support crash recovery\n"
        "  - Must replay hash-chained log\n"
        "  - Must fail closed on corruption\n"
        "- Keep latency low\n\n"
        "```markdown\n"
        "## Objectives\n"
        "- This bullet inside a fenced code block must NOT be numbered\n"
        "```\n\n"
        "## Constraints\n"
        "1. Pure stdlib dependencies\n\n"
        "## Acceptance\n"
        "* All tests pass\n"
    )
    frozen = synth_freeze.freeze_run(
        repo_root=repo,
        resolved_config=_sample_config(),
        brief_text=structured_text,
        set_id="storeng",
        prepare_only=True,
    )
    ob_doc = json.loads(
        (frozen.companion_dir / "obligations.json").read_text(encoding="utf-8")
    )
    assert ob_doc["synth_schema"] == 1
    ids = [o["id"] for o in ob_doc["obligations"]]
    assert ids == ["B-1", "B-2", "B-3", "B-4"]
    assert "Must replay hash-chained log" in ob_doc["obligations"][0]["text"]
    assert "fenced code block" not in json.dumps(ob_doc["obligations"])

    brief_disk = (repo / frozen.brief_path).read_text(encoding="utf-8")
    assert "- B-1: Support crash recovery" in brief_disk
    assert "- B-2: Keep latency low" in brief_disk
    assert "1. B-3: Pure stdlib dependencies" in brief_disk
    assert "* B-4: All tests pass" in brief_disk
    assert "- B-5:" not in brief_disk

    # Unstructured spec brief -> single B-1 + warning 'brief-unstructured'
    unstructured = synth_freeze.ingest_brief(
        repo_root=repo,
        brief_text="Build a retry helper for transient network failures.",
        kind="spec",
        set_id="retryhlp",
    )
    assert [o.id for o in unstructured.obligations.obligations] == ["B-1"]
    assert "brief-unstructured" in unstructured.warnings

    # Research brief without Questions heading exits 2 'research-questions-missing' before freeze
    q_file = tmp_path / "no-questions.md"
    q_file.write_text(
        "# Investigation\n\n## Objectives\n- Read docs\n", encoding="utf-8"
    )
    runs_before = len(synth_state.list_synth_runs(repo))
    with pytest.raises(synth_freeze.SynthFreezeError) as rq_exc:
        synth_freeze.freeze_run(
            repo_root=repo,
            resolved_config=_sample_config(kind="research"),
            brief_path=q_file,
            kind="research",
            set_id="resnoq",
        )
    assert rq_exc.value.code == "research-questions-missing"
    assert rq_exc.value.exit_code == 2
    assert len(synth_state.list_synth_runs(repo)) == runs_before

    # Research --brief-text creates B-1, and --as-of defaults to UTC date / validates calendar date
    with pytest.raises(synth_freeze.SynthFreezeError) as bad_date:
        synth_freeze.ingest_brief(
            repo_root=repo,
            brief_text="Is protocol X safe?",
            kind="research",
            as_of="2026-02-30",
        )
    assert bad_date.value.code == "invalid-as-of"
    assert bad_date.value.exit_code == 2

    fixed_now = datetime.datetime(2026, 11, 2, 15, 30, 0, tzinfo=datetime.timezone.utc)
    res_frozen = synth_freeze.freeze_run(
        repo_root=repo,
        resolved_config=_sample_config(kind="research"),
        brief_text="Is protocol X safe under partition?",
        kind="research",
        set_id="protx",
        prepare_only=True,
        now_utc=fixed_now,
    )
    assert res_frozen.as_of == "2026-11-02"
    res_ob = json.loads(
        (res_frozen.companion_dir / "obligations.json").read_text(encoding="utf-8")
    )
    assert [o["id"] for o in res_ob["obligations"]] == ["B-1"]
    assert "As-Of: 2026-11-02" in (repo / res_frozen.brief_path).read_text(
        encoding="utf-8"
    )
    res_run_json = json.loads(
        (res_frozen.run_dir / "run.json").read_text(encoding="utf-8")
    )
    assert res_run_json["as_of"] == "2026-11-02"


def test_packet_hashes_external_sources_source_scope_and_dirty_worktree(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """AC-63, AC-103: packet hashes match git show, external leak scan, --source-scope, dirty tree."""
    repo = _init_repo(tmp_path, monkeypatch)
    head_sha = _git(repo, "rev-parse", "HEAD")

    # --source-scope docs/ refuses docs2/a.md and agent_workflows/cli.py
    for bad_path in ("docs2/a.md", "agent_workflows/cli.py"):
        with pytest.raises(synth_freeze.SynthFreezeError) as scope_exc:
            synth_freeze.build_source_packet(
                repo,
                source_commit=head_sha,
                repo_paths=[bad_path],
                source_scopes=["docs/"],
            )
        assert scope_exc.value.code == "source-out-of-scope"
        assert scope_exc.value.exit_code == 2

    # Absolute and '..' traversal paths refused
    for bad_rel in ("/etc/passwd", "../outside.md"):
        with pytest.raises(synth_freeze.SynthFreezeError) as rel_exc:
            synth_freeze.build_source_packet(
                repo, source_commit=head_sha, repo_paths=[bad_rel]
            )
        assert rel_exc.value.code == "invalid-source-path"
        assert rel_exc.value.exit_code == 2

    # External source with fail-level leak refused before freeze
    leaked_ext = tmp_path / "ext_leaked.md"
    leaked_ext.write_text(
        f"Private path: {os.path.expanduser('~')}/secret.key\n", encoding="utf-8"
    )
    with pytest.raises(synth_freeze.SynthFreezeError) as ext_leak:
        synth_freeze.freeze_run(
            repo_root=repo,
            resolved_config=_sample_config(),
            brief_text="# Scoped\n\n## Objectives\n- Review docs\n",
            set_id="scopetest",
            external_sources=[leaked_ext],
            prepare_only=True,
        )
    assert ext_leak.value.code == "leak-detected"
    assert ext_leak.value.exit_code == 2

    # Modify docs/a.md in working tree (dirty tree): packet must hash the COMMITTED blob!
    (repo / "docs" / "a.md").write_text(
        "# Doc A\nDIRTY UNCOMMITTED EDIT\n", encoding="utf-8"
    )
    clean_ext = tmp_path / "external_notes.md"
    clean_ext.write_text("External architecture notes.\n", encoding="utf-8")

    # --freeze-worktree refuses dirty working tree
    with pytest.raises(synth_freeze.SynthFreezeError) as dirty_exc:
        synth_freeze.freeze_run(
            repo_root=repo,
            resolved_config=_sample_config(),
            brief_text="# Scoped\n\n## Objectives\n- Review docs\n",
            set_id="scopetest",
            repo_paths=["docs/a.md"],
            source_scopes=["docs/"],
            freeze_worktree=True,
            prepare_only=True,
        )
    assert dirty_exc.value.code == "worktree-dirty"
    assert dirty_exc.value.exit_code == 2

    # Without --freeze-worktree, dirty working tree emits warning and hashes committed git object
    frozen = synth_freeze.freeze_run(
        repo_root=repo,
        resolved_config=_sample_config(),
        brief_text="# Scoped\n\n## Objectives\n- Review docs\n",
        set_id="scopetest",
        repo_paths=["docs/a.md"],
        external_sources=[clean_ext],
        source_scopes=["docs/"],
        prepare_only=True,
    )
    assert "worktree-dirty-not-frozen" in frozen.warnings

    packet_doc = json.loads(
        (frozen.companion_dir / "packet.json").read_text(encoding="utf-8")
    )
    assert packet_doc["synth_schema"] == 1
    assert packet_doc["source_commit"] == head_sha
    assert packet_doc["source_scope"] == ["docs"]
    assert len(packet_doc["repo_files"]) == 1
    git_blob = subprocess.run(
        ["git", "show", f"{head_sha}:docs/a.md"],
        cwd=str(repo),
        capture_output=True,
        check=True,
    ).stdout
    assert packet_doc["repo_files"][0]["path"] == "docs/a.md"
    assert packet_doc["repo_files"][0]["sha256"] == hashlib.sha256(git_blob).hexdigest()

    assert len(packet_doc["external_sources"]) == 1
    ext_entry = packet_doc["external_sources"][0]
    assert ext_entry["path"] == "sources/s01-external-notes.md"
    assert str(tmp_path) not in json.dumps(packet_doc)
    copied_ext = frozen.companion_dir / ext_entry["path"]
    assert copied_ext.is_file()
    assert copied_ext.read_bytes() == clean_ext.read_bytes()
    assert ext_entry["sha256"] == hashlib.sha256(clean_ext.read_bytes()).hexdigest()


@pytest.mark.core
def test_prepare_only_with_prompt_renderer_and_verify_prepared_prompts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """AC-4: --prepare-only writes prompts via injectable callback and stops in 'prepared'."""
    repo = _init_repo(tmp_path, monkeypatch)
    rendered_contexts: List[synth_freeze.PromptRenderContext] = []

    def _fake_renderer(ctx: synth_freeze.PromptRenderContext) -> Dict[str, str]:
        rendered_contexts.append(ctx)
        return {
            "d001-generate-opus.md": f"Prompt for opus on {ctx.brief_id6} ({len(ctx.obligations)} obs)\n",
            "d002-generate-gem.md": f"Prompt for gem on {ctx.brief_id6}\n",
        }

    frozen = synth_freeze.freeze_run(
        repo_root=repo,
        resolved_config=_sample_config(),
        brief_text="# Prep Test\n\n## Objectives\n- Prepare prompts only\n",
        set_id="preptest",
        prepare_only=True,
        prompt_renderer=_fake_renderer,
    )
    assert frozen.state == "prepared"
    assert len(rendered_contexts) == 1
    assert set(frozen.prepared_prompts.keys()) == {
        "d001-generate-opus.md",
        "d002-generate-gem.md",
    }
    assert runner_shared.load_state(frozen.run_dir)["queue"] == []

    # verify_prepared_prompts confirms unchanged digests without re-rendering
    verified = synth_freeze.verify_prepared_prompts(frozen.run_dir, repo_root=repo)
    assert (
        verified["d001-generate-opus.md"]
        == frozen.prepared_prompts["d001-generate-opus.md"]["sha256"]
    )

    # Tampering a stored prompt is detected fail-closed
    (frozen.companion_dir / "prompts" / "d001-generate-opus.md").write_text(
        "tampered prompt\n", encoding="utf-8"
    )
    with pytest.raises(synth_freeze.SynthFreezeError) as changed:
        synth_freeze.verify_prepared_prompts(frozen.run_dir, repo_root=repo)
    assert changed.value.code == "prepared-prompt-changed"
    assert changed.value.exit_code == 2


def test_request_id_idempotency_conflict_and_set_busy(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """AC-90, AC-51b: --request-id reuse/conflict (before set-busy) and set-busy refusal/release."""
    repo = _init_repo(tmp_path, monkeypatch)
    brief = "# Idempotent Run\n\n## Objectives\n- Safe retries\n"

    # Invalid request-id format exits 2
    with pytest.raises(synth_freeze.SynthFreezeError) as bad_req:
        synth_freeze.freeze_run(
            repo_root=repo,
            resolved_config=_sample_config(),
            brief_text=brief,
            set_id="idemp",
            request_id="bad token!",
            prepare_only=True,
        )
    assert bad_req.value.code == "invalid-request-id"
    assert bad_req.value.exit_code == 2

    # First call with --request-id t1 creates run in non-terminal state 'prepared'
    r1 = synth_freeze.freeze_run(
        repo_root=repo,
        resolved_config=_sample_config(refine_cap=3),
        brief_text=brief,
        set_id="idemp",
        request_id="t1",
        prepare_only=True,
    )
    assert r1.request_id == "t1"
    assert r1.request_id_reused is False

    # Identical retry with --request-id t1 returns the SAME run with request_id_reused=True
    # even though r1 is still non-terminal on set 'idemp'!
    r1_dup = synth_freeze.freeze_run(
        repo_root=repo,
        resolved_config=_sample_config(refine_cap=3),
        brief_text=brief,
        set_id="idemp",
        request_id="t1",
        prepare_only=True,
    )
    assert r1_dup.run_id == r1.run_id
    assert r1_dup.request_id_reused is True
    assert len(synth_state.list_synth_runs(repo)) == 1

    # Same --request-id t1 with altered flag (refine_cap=5) exits 2 'request-id-conflict'
    with pytest.raises(synth_freeze.SynthFreezeError) as conflict:
        synth_freeze.freeze_run(
            repo_root=repo,
            resolved_config=_sample_config(refine_cap=5),
            brief_text=brief,
            set_id="idemp",
            request_id="t1",
            prepare_only=True,
        )
    assert conflict.value.code == "request-id-conflict"
    assert conflict.value.exit_code == 2
    assert len(synth_state.list_synth_runs(repo)) == 1

    # Different start on same setid without --request-id exits 2 'set-busy' writing nothing
    with pytest.raises(synth_freeze.SynthFreezeError) as busy:
        synth_freeze.freeze_run(
            repo_root=repo,
            resolved_config=_sample_config(),
            brief_text=brief,
            set_id="idemp",
            prepare_only=True,
        )
    assert busy.value.code == "set-busy"
    assert busy.value.exit_code == 2
    assert len(synth_state.list_synth_runs(repo)) == 1

    # Once first run reaches terminal 'cancelled', same setid is released and omitted token makes new run
    synth_state.update_run_state_status(r1.run_dir, "cancelled")
    r2 = synth_freeze.freeze_run(
        repo_root=repo,
        resolved_config=_sample_config(),
        brief_text=brief,
        set_id="idemp",
        prepare_only=True,
    )
    assert r2.run_id != r1.run_id
    assert r2.request_id_reused is False
    assert len(synth_state.list_synth_runs(repo)) == 2


def test_verify_resume_digests_and_from_run_reuse_generate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """AC-16, AC-16b: brief-changed, config-changed, commit inheritance, and --reuse generate."""
    repo = _init_repo(tmp_path, monkeypatch)
    brief_path = tmp_path / "brief.md"
    brief_path.write_text(
        "# Resume Check\n\n## Objectives\n- Keep digests stable\n", encoding="utf-8"
    )

    cfg1 = _sample_config(refine_cap=3)
    r1 = synth_freeze.freeze_run(
        repo_root=repo,
        resolved_config=cfg1,
        brief_path=brief_path,
        set_id="resdig",
        prepare_only=True,
    )
    old_commit = r1.source_commit

    # Publish a generated candidate (r00) and a revision (r01) in r1
    cand = synth_state.publish_research_record(
        repo,
        r1.run_dir,
        set_id="resdig",
        kind="source-draft",
        slug="resume-check",
        summary="Generated candidate",
        body="# Candidate r00\nOriginal generated body.\n",
        run_role="candidate",
        run_kind="spec",
        participant="opus",
        ace="opencode",
        model="opus55high",
        identity_class="confirmed",
        isolation="enforced",
        assurance="thorough",
        companion_dir=r1.companion_dir,
    )
    synth_state.update_revision(
        repo,
        r1.run_dir,
        id6=cand.id6,
        new_body="# Candidate r01\nRefined body.\n",
        companion_dir=r1.companion_dir,
    )

    # Matching digests succeed
    dig = synth_freeze.verify_resume_digests(
        r1.run_dir, brief_path=brief_path, resolved_config=cfg1
    )
    assert dig["brief_sha256"] == synth_state.sha256_file(brief_path)

    # Edited brief triggers 'brief-changed'
    brief_path.write_text(
        "# Resume Check\n\n## Objectives\n- Edited objective\n", encoding="utf-8"
    )
    with pytest.raises(synth_freeze.SynthFreezeError) as bc:
        synth_freeze.verify_resume_digests(
            r1.run_dir, brief_path=brief_path, resolved_config=cfg1
        )
    assert bc.value.code == "brief-changed"
    assert bc.value.exit_code == 2

    # Altered config triggers 'config-changed'
    with pytest.raises(synth_freeze.SynthFreezeError) as cc:
        synth_freeze.verify_resume_digests(
            r1.run_dir, resolved_config=_sample_config(refine_cap=5)
        )
    assert cc.value.code == "config-changed"
    assert cc.value.exit_code == 2

    # Make a second git commit on HEAD
    (repo / "docs" / "b.md").write_text("# Second commit\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "second")
    new_head = _git(repo, "rev-parse", "HEAD")
    assert new_head != old_commit

    # Explicit mismatched --source-commit under --reuse generate exits 2 BEFORE mutating <old>
    with pytest.raises(synth_freeze.SynthFreezeError) as cm:
        synth_freeze.freeze_run(
            repo_root=repo,
            resolved_config=cfg1,
            brief_path=brief_path,
            set_id="resdig",
            from_run=r1.run_id,
            reuse="generate",
            source_commit=new_head,
            prepare_only=True,
        )
    assert cm.value.code == "commit-mismatch-under-reuse"
    assert cm.value.exit_code == 2
    assert runner_shared.load_state(r1.run_dir)["state"] == "prepared"

    # Without explicit --source-commit, --reuse generate inherits old_commit and copies r00 by digest
    r2 = synth_freeze.freeze_run(
        repo_root=repo,
        resolved_config=cfg1,
        brief_path=brief_path,
        set_id="resdig",
        from_run=r1.run_id,
        reuse="generate",
        prepare_only=True,
    )
    assert r2.source_commit == old_commit
    assert r2.superseded_run_id == r1.run_id
    assert len(r2.reused_candidates) == 1
    rc = r2.reused_candidates[0]
    assert rc.old_id6 == cand.id6
    assert rc.old_revision == 0
    assert rc.reused_from == f"{cand.id6}@r0"
    assert rc.new_record.id6 != cand.id6
    assert (r2.companion_dir / "revisions" / f"{rc.new_record.id6}-r00.md").read_text(
        encoding="utf-8"
    ) == "# Candidate r00\nOriginal generated body.\n"


def test_from_run_on_capped_running_and_terminal_with_reuse_refine(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """AC-29, AC-77: --from-run on running refuses run-locked; on capped supersedes & copies refine."""
    repo = _init_repo(tmp_path, monkeypatch)
    brief = "# Synthesis Reuse\n\n## Objectives\n- Reuse refined drafts\n"
    cfg = _sample_config()

    r_old = synth_freeze.freeze_run(
        repo_root=repo,
        resolved_config=cfg,
        brief_text=brief,
        set_id="reusetop",
        prepare_only=False,
    )
    assert r_old.state == "running"

    # Publish candidate (revised to r01), matrix (reconciliation-report), and working spec in r_old
    cand = synth_state.publish_research_record(
        repo,
        r_old.run_dir,
        set_id="reusetop",
        kind="source-draft",
        slug="synthesis-reuse",
        summary="Candidate A",
        body="# Cand A r00\n",
        run_role="candidate",
        run_kind="spec",
        participant="opus",
        ace="opencode",
        model="opus55high",
        identity_class="confirmed",
        isolation="enforced",
        assurance="thorough",
        companion_dir=r_old.companion_dir,
    )
    synth_state.update_revision(
        repo,
        r_old.run_dir,
        id6=cand.id6,
        new_body="# Cand A r01\nRefined candidate content.\n",
        companion_dir=r_old.companion_dir,
    )
    matrix = synth_state.publish_research_record(
        repo,
        r_old.run_dir,
        set_id="reusetop",
        kind="reconciliation-report",
        slug="synthesis-reuse-matrix",
        summary="Old matrix",
        body="# Old Matrix\nMust NOT be copied.\n",
        run_role="reconciliation",
        run_kind="spec",
        assurance="thorough",
        companion_dir=r_old.companion_dir,
    )
    wspec = synth_state.publish_working_spec(
        repo,
        r_old.run_dir,
        set_id="reusetop",
        slug="synthesis-reuse",
        title="Old Working Spec",
        body="# Old Working Spec\nMust NOT be copied.\n",
        companion_dir=r_old.companion_dir,
        assurance="thorough",
    )

    # Seed open, deferred, fixed, and rejected findings on cand in <C_old>/findings.json + loop outcome
    synth_state.atomic_write_json(
        r_old.companion_dir / "findings.json",
        {
            "synth_schema": 1,
            "run_id": r_old.run_id,
            "findings": [
                {
                    "id": f"{cand.id6}.F01",
                    "doc_id6": cand.id6,
                    "severity": "high",
                    "class": "contract",
                    "disposition": "open",
                    "evidence": "Missing edge case",
                },
                {
                    "id": f"{cand.id6}.F02",
                    "doc_id6": cand.id6,
                    "severity": "medium",
                    "class": "clarity",
                    "disposition": "fixed",
                    "evidence": "Already fixed",
                },
                {
                    "id": f"{cand.id6}.F03",
                    "doc_id6": cand.id6,
                    "severity": "high",
                    "class": "security",
                    "disposition": "rejected",
                    "evidence": "Rejected",
                },
                {
                    "id": f"{cand.id6}.F04",
                    "doc_id6": cand.id6,
                    "severity": "medium",
                    "class": "completeness",
                    "disposition": "deferred",
                    "evidence": "Deferred to next pass",
                },
            ],
        },
    )
    old_run_json = json.loads((r_old.run_dir / "run.json").read_text(encoding="utf-8"))
    old_run_json["loops"] = {cand.id6: {"outcome": "capped-open"}}
    synth_state.atomic_write_json(r_old.run_dir / "run.json", old_run_json)

    # While r_old is 'running', --from-run exits 2 'run-locked' without minting <new> or mutating <old>
    runs_before = len(synth_state.list_synth_runs(repo))
    with pytest.raises(synth_freeze.SynthFreezeError) as locked_exc:
        synth_freeze.freeze_run(
            repo_root=repo,
            resolved_config=cfg,
            brief_text=brief,
            set_id="reusetop",
            from_run=r_old.run_id,
            reuse="refine",
            prepare_only=True,
        )
    assert locked_exc.value.code == "run-locked"
    assert locked_exc.value.exit_code == 2
    assert len(synth_state.list_synth_runs(repo)) == runs_before
    assert runner_shared.load_state(r_old.run_dir)["state"] == "running"

    # Transition r_old to 'capped'
    synth_state.update_run_state_status(
        r_old.run_dir, "capped", reason="max-dispatches"
    )

    # --from-run on capped run bypasses set-busy, supersedes r_old, and copies refined candidates only
    r_new = synth_freeze.freeze_run(
        repo_root=repo,
        resolved_config=cfg,
        brief_text=brief,
        set_id="reusetop",
        from_run=r_old.run_id,
        reuse="refine",
        prepare_only=True,
    )
    assert r_new.run_id != r_old.run_id
    assert r_new.superseded_run_id == r_old.run_id

    # Verify r_old is now terminal 'superseded' with superseded_by pointing to r_new
    old_state_after = runner_shared.load_state(r_old.run_dir)
    assert old_state_after["state"] == "superseded"
    assert old_state_after["superseded_by"] == r_new.run_id
    old_replayed = synth_state.replay_run_state(r_old.run_dir)
    assert old_replayed.state == "superseded"
    assert old_replayed.superseded_by == r_new.run_id

    # Verify r_old's intermediates archived with outcome 'informational' and working spec 'superseded'
    meta_ctx = artifact_meta.legacy_context(repo)
    st_old_cand = artifact_meta.read(cand.id6, project_context=meta_ctx)
    assert st_old_cand.status == "archive"
    assert st_old_cand.fields["outcome"] == "informational"
    st_old_matrix = artifact_meta.read(matrix.id6, project_context=meta_ctx)
    assert st_old_matrix.status == "archive"
    assert st_old_matrix.fields["outcome"] == "informational"
    st_old_spec = artifact_meta.read(wspec.id6, project_context=meta_ctx)
    assert st_old_spec.status == "superseded"

    # Verify ONLY candidate copied (ZERO working spec or matrix copied, AC-29)
    assert len(r_new.reused_candidates) == 1
    rc = r_new.reused_candidates[0]
    assert rc.old_id6 == cand.id6
    assert rc.old_revision == 1
    assert rc.reused_from == f"{cand.id6}@r1"
    assert rc.new_record.id6 != cand.id6
    assert rc.prior_loop_outcome == "capped-open"

    st_new_cand = artifact_meta.read(rc.new_record.id6, project_context=meta_ctx)
    assert st_new_cand.fields["reused_from"] == f"{cand.id6}@r1"
    assert st_new_cand.fields["revision"] == 0
    assert (
        r_new.companion_dir / "revisions" / f"{rc.new_record.id6}-r00.md"
    ).read_text(encoding="utf-8") == "# Cand A r01\nRefined candidate content.\n"

    # Verify findings carried: only open (F01) and deferred (F04), re-minted with 'was:' links
    new_findings_doc = json.loads(
        (r_new.companion_dir / "findings.json").read_text(encoding="utf-8")
    )
    new_findings = new_findings_doc["findings"]
    assert len(new_findings) == 2
    assert [f["id"] for f in new_findings] == [
        f"{rc.new_record.id6}.F01",
        f"{rc.new_record.id6}.F02",
    ]
    assert [f["was"] for f in new_findings] == [
        f"{cand.id6}.F01",
        f"{cand.id6}.F04",
    ]
    # Verify working spec and matrix were NEVER copied into r_new
    new_run_doc = json.loads((r_new.run_dir / "run.json").read_text(encoding="utf-8"))
    for rec_info in new_run_doc["records"].values():
        assert rec_info["record_type"] != "spec"
        assert rec_info["kind"] != "reconciliation-report"

    # Verify terminal <old> run is untouched by --from-run (R-25b (c))
    synth_state.update_run_state_status(r_new.run_dir, "finalized-clean")
    old_events_bytes = (r_new.run_dir / "events.jsonl").read_bytes()
    old_state_bytes = (r_new.run_dir / "state.json").read_bytes()
    r_third = synth_freeze.freeze_run(
        repo_root=repo,
        resolved_config=cfg,
        brief_text=brief,
        set_id="reusetop",
        from_run=r_new.run_id,
        reuse="generate",
        prepare_only=True,
    )
    assert r_third.superseded_run_id is None
    assert (r_new.run_dir / "events.jsonl").read_bytes() == old_events_bytes
    assert (r_new.run_dir / "state.json").read_bytes() == old_state_bytes
    assert len(r_third.reused_candidates) == 1

    # Verify --from-run exempts ONLY <old>, still refusing when another active run holds the setid
    with pytest.raises(synth_freeze.SynthFreezeError) as still_busy:
        synth_freeze.freeze_run(
            repo_root=repo,
            resolved_config=cfg,
            brief_text=brief,
            set_id="reusetop",
            from_run=r_new.run_id,
            reuse="none",
            prepare_only=True,
        )
    assert still_busy.value.code == "set-busy"
    assert still_busy.value.exit_code == 2


def test_multi_synthesizer_config_digest_round_trip_and_reuse_exclusion(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Multi-synthesizer digest binding, AC-59 export->config identity, and alternative-synthesis reuse exclusion."""
    from agent_workflows import host_sandbox_profile as hsp
    from agent_workflows import synth_config as sc

    # 1. Single-synthesizer config digest is byte-identical with or without empty multi-synth fields
    base_single = _sample_config(
        roles={
            "synthesize": "opus",
            "synth-refine": "gem",
            "verify": "gem",
            "refine_reviewers": {"opus": "gem", "gem": "opus"},
            "explicit_refine_role": None,
        }
    )
    with_empty_multi = _sample_config(
        synthesizers=[],
        selection_mode="auto",
        roles={
            "synthesize": "opus",
            "select": None,
            "synth-refine": "gem",
            "verify": "gem",
            "refine_reviewers": {"opus": "gem", "gem": "opus"},
            "explicit_refine_role": None,
        },
    )
    assert synth_freeze.compute_config_digest(
        base_single
    ) == synth_freeze.compute_config_digest(with_empty_multi)

    # 2. Multi-synthesizer digest changes on synthesizers (including order), selection_mode, and roles.select
    cfg_ab_auto_gem = _sample_config(
        synthesizers=["opus", "sol"],
        selection_mode="auto",
        roles={
            "synthesize": None,
            "select": "gem",
            "synth-refine": "gem",
            "verify": "gem",
            "refine_reviewers": {},
            "explicit_refine_role": None,
        },
    )
    cfg_ba_auto_gem = _sample_config(
        synthesizers=["sol", "opus"],
        selection_mode="auto",
        roles={
            "synthesize": None,
            "select": "gem",
            "synth-refine": "gem",
            "verify": "gem",
            "refine_reviewers": {},
            "explicit_refine_role": None,
        },
    )
    cfg_ab_human = _sample_config(
        synthesizers=["opus", "sol"],
        selection_mode="human",
        roles={
            "synthesize": None,
            "select": None,
            "synth-refine": "gem",
            "verify": "gem",
            "refine_reviewers": {},
            "explicit_refine_role": None,
        },
    )
    cfg_ab_auto_opus = _sample_config(
        synthesizers=["opus", "sol"],
        selection_mode="auto",
        roles={
            "synthesize": None,
            "select": "opus",
            "synth-refine": "gem",
            "verify": "gem",
            "refine_reviewers": {},
            "explicit_refine_role": None,
        },
    )
    digests = {
        synth_freeze.compute_config_digest(cfg_ab_auto_gem),
        synth_freeze.compute_config_digest(cfg_ba_auto_gem),
        synth_freeze.compute_config_digest(cfg_ab_human),
        synth_freeze.compute_config_digest(cfg_ab_auto_opus),
        synth_freeze.compute_config_digest(base_single),
    }
    assert len(digests) == 5

    # 3. AC-59: export_frozen_config -> load_frozen_config -> resolve_synth_config yields identical digest
    repo = _init_repo(tmp_path, monkeypatch)
    cfg_dir = tmp_path / "xdg-cfg"
    monkeypatch.setenv("AW_CONFIG_DIR", str(cfg_dir))
    profiles_path = cfg_dir / "runner-profiles.json"
    profiles_path.parent.mkdir(parents=True, exist_ok=True)
    profiles_path.write_text(
        json.dumps(
            {
                "schema_version": 3,
                "profiles": {
                    "opus-high": {
                        "runner": "oc",
                        "model": "anthropic/claude-opus-5.5",
                        "variant": "high",
                    },
                    "agy-gem": {
                        "runner": "agy",
                        "model": "gemini-3.8-flash-high",
                        "variant": "high",
                    },
                    "sol-med": {
                        "runner": "oc",
                        "model": "openai/gpt-6.1-sol",
                        "variant": "medium",
                    },
                },
            }
        )
        + "\n",
        encoding="utf-8",
    )

    def _ok_ro(runner: str) -> hsp.ActionCapabilityVerdict:
        return hsp.ActionCapabilityVerdict(
            host=sc.RUNNER_TO_HOST.get(runner, runner),
            action=hsp.ACTION_READ_ONLY,
            satisfied=True,
            missing=(),
            unrepresented=(),
        )

    for sm_mode in ("auto", "human"):
        res_orig = sc.resolve_synth_config(
            repo_root=repo,
            with_participants=[
                "opus=opus-high:opus55high",
                "gem=agy-gem:gemini38flashhigh",
                "sol=sol-med:gpt61solmedium",
            ],
            synthesizers="opus,sol",
            selection_mode=sm_mode,
            prefs_path=cfg_dir / "synth-preferences.json",
            profiles_path=profiles_path,
            oc_catalog_probe=lambda: (
                "anthropic/claude-opus-5.5",
                "openai/gpt-6.1-sol",
            ),
            agy_catalog_probe=lambda: ("gemini-3.8-flash-high",),
            host_capability_checker=_ok_ro,
        )
        exported = sc.export_frozen_config(res_orig)
        frozen_p = tmp_path / f"frozen-{sm_mode}.json"
        frozen_p.write_text(json.dumps(exported, indent=2) + "\n", encoding="utf-8")
        res_replayed = sc.resolve_synth_config(
            repo_root=repo,
            config_file=frozen_p,
            prefs_path=cfg_dir / "synth-preferences.json",
            profiles_path=profiles_path,
            oc_catalog_probe=lambda: (
                "anthropic/claude-opus-5.5",
                "openai/gpt-6.1-sol",
            ),
            agy_catalog_probe=lambda: ("gemini-3.8-flash-high",),
            host_capability_checker=_ok_ro,
        )
        assert synth_freeze.compute_config_digest(
            res_orig
        ) == synth_freeze.compute_config_digest(res_replayed)

    # 4. request-id-conflict and verify_resume_digests enforce multi-synth digest binding
    brief = "# Multi Synth Freeze\n\n## Objectives\n- Verify digest binding\n"
    r1 = synth_freeze.freeze_run(
        repo_root=repo,
        resolved_config=cfg_ab_auto_gem,
        brief_text=brief,
        set_id="msdig",
        request_id="req-ms-1",
        prepare_only=True,
    )
    with pytest.raises(synth_freeze.SynthFreezeError) as exc_req_conf:
        synth_freeze.freeze_run(
            repo_root=repo,
            resolved_config=cfg_ba_auto_gem,
            brief_text=brief,
            set_id="msdig",
            request_id="req-ms-1",
            prepare_only=True,
        )
    assert exc_req_conf.value.code == "request-id-conflict"
    assert exc_req_conf.value.exit_code == 2

    with pytest.raises(synth_freeze.SynthFreezeError) as exc_cfg_chg:
        synth_freeze.verify_resume_digests(r1.run_dir, resolved_config=cfg_ab_human)
    assert exc_cfg_chg.value.code == "config-changed"
    assert exc_cfg_chg.value.exit_code == 2

    # 5. _copy_reused_candidates excludes run_role == 'alternative-synthesis' under --reuse generate & refine
    cand = synth_state.publish_research_record(
        repo,
        r1.run_dir,
        set_id="msdig",
        kind="source-draft",
        slug="multi-synth-freeze",
        summary="Real candidate",
        body="# Real Candidate r00\n",
        run_role="candidate",
        run_kind="spec",
        participant="opus",
        ace="opencode",
        model="opus55high",
        identity_class="confirmed",
        isolation="enforced",
        assurance="thorough",
        companion_dir=r1.companion_dir,
    )
    alt = synth_state.publish_research_record(
        repo,
        r1.run_dir,
        set_id="msdig",
        kind="source-draft",
        slug="multi-synth-freeze-alt",
        summary="Alternative synthesis",
        body="# Alternative Synthesis r00\nMust NEVER be reused as candidate.\n",
        run_role="alternative-synthesis",
        run_kind="spec",
        participant="sol",
        ace="opencode",
        model="gpt61solmedium",
        identity_class="confirmed",
        isolation="enforced",
        assurance="thorough",
        companion_dir=r1.companion_dir,
    )
    synth_state.atomic_write_json(
        r1.companion_dir / "findings.json",
        {
            "synth_schema": 1,
            "run_id": r1.run_id,
            "findings": [
                {
                    "id": f"{alt.id6}.F01",
                    "doc_id6": alt.id6,
                    "severity": "high",
                    "class": "contract",
                    "disposition": "open",
                    "evidence": "Alt finding that must not copy",
                }
            ],
        },
    )
    synth_state.update_run_state_status(r1.run_dir, "finalized-clean")

    for reuse_mode in ("generate", "refine"):
        r_next = synth_freeze.freeze_run(
            repo_root=repo,
            resolved_config=cfg_ab_auto_gem,
            brief_text=brief,
            set_id=f"ms{reuse_mode[:4]}",
            from_run=r1.run_id,
            reuse=reuse_mode,
            prepare_only=True,
        )
        assert [rc.old_id6 for rc in r_next.reused_candidates] == [cand.id6]
        assert not (r_next.companion_dir / "findings.json").exists()
