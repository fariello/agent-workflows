"""Behavioral tests for agent_workflows.synth_dispatch (IPD 99bog-fut54, spec 37jip-mej96)."""

from __future__ import annotations

import hashlib
import io
import json
import os
import shutil
import signal
import subprocess
import tempfile
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import pytest

from agent_workflows import (
    lane_containment,
    runner_shared,
    synth_dispatch,
    synth_outcome,
    synth_state,
    synth_templates,
    worktree_lease,
)
from agent_workflows.runners import oc as oc_runner
from tests import support


# ==================================================================================================
# Helpers: tiny git repo, valid outcome writer, and fast scripted ACE double
# ==================================================================================================


_TEMPLATE_REPO_CACHE: Dict[str, Tuple[Path, str]] = {}


def _get_template_git_repo() -> Tuple[Path, str]:
    cached = _TEMPLATE_REPO_CACHE.get("default")
    if cached is not None and (cached[0] / ".git").is_dir():
        return cached
    base = Path(tempfile.mkdtemp(prefix="aw-synth-dispatch-tpl-"))
    support.register_process_tempdir(base, reset=_TEMPLATE_REPO_CACHE.clear)
    repo = support.clone_template_git_repo(
        base / "repo", with_commit=False, branch="main"
    )
    (repo / ".gitignore").write_text(".aw/state/\n", encoding="utf-8")
    (repo / "README.md").write_text("# Demo repo\n", encoding="utf-8")
    (repo / "src").mkdir(exist_ok=True)
    (repo / "src" / "app.py").write_text("VALUE = 1\n", encoding="utf-8")
    c_env = support.clean_git_env()
    subprocess.run(["git", "-C", str(repo), "add", "."], check=True, env=c_env)
    subprocess.run(
        ["git", "-C", str(repo), "commit", "-q", "-m", "initial commit"],
        check=True,
        env=c_env,
    )
    res = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "HEAD"],
        capture_output=True,
        text=True,
        check=True,
        env=c_env,
    )
    commit = res.stdout.strip()
    _TEMPLATE_REPO_CACHE["default"] = (repo, commit)
    return repo, commit


def _init_git_repo(repo: Path) -> str:
    tpl_repo, commit = _get_template_git_repo()
    shutil.copytree(
        tpl_repo,
        repo,
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns("maintenance.lock", "gc.pid", "auto-gc.pid"),
    )
    return commit


def _quality_objectives_ok() -> Dict[str, Dict[str, str]]:
    return {
        f"Q-{i}": {
            "status": "applies",
            "reason": f"Objective Q-{i} applies to this specification.",
        }
        for i in range(1, 10)
    }


def _make_valid_outbox(
    outbox_dir: Path,
    *,
    run_id: str,
    dispatch_id: str,
    stage: str = "generate-spec",
    input_digest: str = "sha256:" + "a" * 64,
    doc_body: str = "# Candidate Spec\n\nR-1: System shall work.\n\n<!-- synth:end -->\n",
) -> Path:
    outbox_dir.mkdir(parents=True, exist_ok=True)
    doc_bytes = doc_body.encode("utf-8")
    doc_path = outbox_dir / "candidate.md"
    doc_path.write_bytes(doc_bytes)
    outcome_obj: Dict[str, Any] = {
        "synth_outcome": 1,
        "run": run_id,
        "dispatch": dispatch_id,
        "stage": stage,
        "input_digest": input_digest,
        "subject": None,
        "subject_revision": 0,
        "documents": [
            {
                "path": "candidate.md",
                "bytes": len(doc_bytes),
                "sha256": hashlib.sha256(doc_bytes).hexdigest(),
            }
        ],
        "findings": [],
        "dispositions": [],
        "coverage": {"B-1": ["#candidate-spec"]},
        "matrix": None,
        "conflicts": None,
        "claims": None,
        "sources": None,
        "quality_objectives": _quality_objectives_ok(),
        "citation_verdicts": None,
        "notes": "ok",
    }
    outcome_path = outbox_dir / "outcome.json"
    outcome_path.write_text(json.dumps(outcome_obj, indent=2) + "\n", encoding="utf-8")
    return outcome_path


def _write_ace_double(tmp_path: Path, name: str, script_body: str) -> Path:
    return support.make_fake_executable(tmp_path / name, script_body)


def _make_oc_export_launcher(
    provider_id: str,
    model_id: str,
    *,
    variant: Optional[str] = None,
    returncode: int = 0,
) -> Any:
    model_obj: Dict[str, Any] = {"providerID": provider_id, "id": model_id}
    if variant is not None:
        model_obj["variant"] = variant
    payload: Dict[str, Any] = {
        "info": {"id": "ses_export"},
        "messages": [{"info": {"model": model_obj}}],
    }
    raw = json.dumps(payload).encode("utf-8")

    class _FakeExportProc:
        def __init__(self) -> None:
            self.stdout = io.BytesIO(raw)
            self.stderr = io.BytesIO(b"")
            self._rc = returncode

        def poll(self) -> Optional[int]:
            return self._rc

        def wait(self, timeout: Optional[float] = None) -> int:
            return self._rc

        def terminate(self) -> None:
            pass

        def kill(self) -> None:
            pass

    def _launcher(cmd: Sequence[str], **kwargs: Any) -> _FakeExportProc:
        _ = cmd, kwargs
        return _FakeExportProc()

    return _launcher


def _setup_run(
    tmp_path: Path,
    *,
    set_id: str = "demo",
) -> Tuple[Path, str, str, Path, Path]:
    repo = tmp_path / "repo"
    commit = _init_git_repo(repo)
    run_id, run_dir = synth_state.create_run_dir(
        repo, set_id=set_id, kind="spec", state="running"
    )
    companion_dir = tmp_path / "companion"
    companion_dir.mkdir(parents=True, exist_ok=True)
    return repo, commit, run_id, run_dir, companion_dir


# ==================================================================================================
# V-01(a): Three parallel generation dispatches receive byte-identical briefs & zero peer visibility
# ==================================================================================================


def test_parallel_generation_byte_identical_briefs_and_worktree_isolation(
    tmp_path: Path,
) -> None:
    repo, commit, run_id, run_dir, comp = _setup_run(tmp_path)
    records_dir = tmp_path / "peer_records"
    records_dir.mkdir()

    # Scripted ACE double that records visible worktree files & staged brief hash, writes outbox
    double = _write_ace_double(
        tmp_path,
        "fake_oc_gen.py",
        f"""
import hashlib, json, os, sys
from pathlib import Path

args = sys.argv[1:]
prompt_rel = args[args.index("--file") + 1]
did = Path(prompt_rel).parent.name
cwd = Path.cwd()
brief_path = cwd / ".aw/state/synth-inputs" / did / "brief.md"
brief_bytes = brief_path.read_bytes()
brief_sha = hashlib.sha256(brief_bytes).hexdigest()

# Inventory every file under .aw/state inside this worktree
seen_state_files = sorted(
    p.relative_to(cwd).as_posix()
    for p in (cwd / ".aw/state").rglob("*")
    if p.is_file()
)

# Write unique sentinel in our own outbox
outbox = cwd / ".aw/state/lane-submissions" / did
outbox.mkdir(parents=True, exist_ok=True)
doc_text = f"# Candidate {{did}}\\n\\nR-1: OK.\\n\\n<!-- synth:end -->\\n"
doc_bytes = doc_text.encode("utf-8")
(outbox / "candidate.md").write_bytes(doc_bytes)
meta = json.loads((cwd / ".aw/state/synth-inputs" / did / "meta.json").read_text("utf-8"))
outcome = {{
    "synth_outcome": 1,
    "run": meta["run_id"],
    "dispatch": did,
    "stage": "generate-spec",
    "input_digest": meta["input_digest"],
    "subject": None,
    "subject_revision": 0,
    "documents": [{{
        "path": "candidate.md",
        "bytes": len(doc_bytes),
        "sha256": hashlib.sha256(doc_bytes).hexdigest(),
    }}],
    "findings": [],
    "dispositions": [],
    "coverage": {{"B-1": ["#candidate"]}},
    "matrix": None,
    "conflicts": None,
    "claims": None,
    "sources": None,
    "quality_objectives": {{
        f"Q-{{i}}": {{"status": "applies", "reason": "Applies."}} for i in range(1, 10)
    }},
    "citation_verdicts": None,
    "notes": "ok",
}}
(outbox / "outcome.json").write_text(json.dumps(outcome), encoding="utf-8")

# Record observed files to test capture dir
Path({str(records_dir)!r}, f"{{did}}.json").write_text(
    json.dumps({{"did": did, "brief_sha": brief_sha, "seen_state_files": seen_state_files}}),
    encoding="utf-8",
)
print(json.dumps({{"sessionID": f"ses_{{did}}", "type": "step_finish", "part": {{"cost": 0.01, "tokens": {{"input": 100, "output": 50}}}}}}))
""",
    )

    brief_content = "# Shared Brief\n\nB-1: Build isolated dispatch runner.\n"
    input_digest = "sha256:" + hashlib.sha256(brief_content.encode("utf-8")).hexdigest()
    requests: List[synth_dispatch.DispatchRequest] = []
    for idx in range(1, 4):
        did = f"d{idx:03d}"
        label = f"p{idx}"
        requests.append(
            synth_dispatch.DispatchRequest(
                run_id=run_id,
                dispatch_id=did,
                stage="generate-spec",
                participant=label,
                runner="oc",
                model="anthropic/claude-opus-5-5",
                source_commit=commit,
                input_digest=input_digest,
                prompt_text=f"Prompt for {label}\n",
                input_files={
                    "brief.md": brief_content,
                    "obligations.json": json.dumps(["B-1"]),
                    "packet.json": json.dumps({"files": ["README.md"]}),
                    "sources.json": json.dumps([]),
                    "meta.json": json.dumps(
                        {"run_id": run_id, "input_digest": input_digest}
                    ),
                },
            )
        )

    batch = synth_dispatch.run_dispatch_batch(
        repo,
        run_dir,
        requests,
        concurrency=3,
        companion_dir=comp,
        oc_bin=str(double),
        oc_export_launcher=_make_oc_export_launcher("anthropic", "claude-opus-5-5"),
    )
    assert batch.exit_code == 0
    assert len(batch.results) == 3
    assert all(r.ok for r in batch.results)

    observed = [
        json.loads((records_dir / f"d{i:03d}.json").read_text("utf-8"))
        for i in range(1, 4)
    ]
    # All three received byte-identical brief blocks
    brief_shas = {o["brief_sha"] for o in observed}
    assert len(brief_shas) == 1
    assert (
        next(iter(brief_shas))
        == hashlib.sha256(brief_content.encode("utf-8")).hexdigest()
    )

    # No generation dispatch could see any other participant's inputs or outbox
    for o in observed:
        did = o["did"]
        for seen in o["seen_state_files"]:
            assert did in seen, f"dispatch {did} saw peer file {seen}"

    # Verify parity guard catches mismatched brief or peer-output files before barrier
    bad_requests = [
        requests[0],
        synth_dispatch.DispatchRequest(
            **{
                **requests[1].__dict__,
                "input_files": {
                    **dict(requests[1].input_files),
                    "brief.md": "# Tampered Brief\n",
                },
            }
        ),
    ]
    with pytest.raises(synth_dispatch.SynthDispatchError) as exc_mismatch:
        synth_dispatch.assert_identical_generation_inputs(bad_requests)
    assert exc_mismatch.value.code == "generation-input-mismatch"

    peer_leak_requests = [
        synth_dispatch.DispatchRequest(
            **{
                **requests[0].__dict__,
                "input_files": {
                    **dict(requests[0].input_files),
                    "candidate-A.md": "peer output",
                },
            }
        )
    ]
    with pytest.raises(synth_dispatch.SynthDispatchError) as exc_peer:
        synth_dispatch.assert_identical_generation_inputs(peer_leak_requests)
    assert exc_peer.value.code == "peer-output-before-barrier"


# ==================================================================================================
# V-01(b) & V-01(d): oc confinement, agy argv/limits/labels, worktree/inputs warnings, symlinks, shell safety
# ==================================================================================================


@pytest.mark.core
def test_oc_permission_merge_and_agy_argv_guards_and_independence_labels() -> None:
    # OpenCode: merges LANE_PERMISSION_POLICY while preserving operator keys
    operator_env = {
        lane_containment.OPENCODE_RUNTIME_CONFIG_ENV: json.dumps(
            {
                "theme": "solarized",
                "permission": {
                    "read": "allow",
                    "external_directory": "allow",
                },
            }
        )
    }
    oc_launch = synth_dispatch.build_oc_launch(
        model="anthropic/claude-opus-5-5",
        variant="high",
        agent="coder",
        prompt_rel_path=".aw/state/synth-inputs/d001/prompt.md",
        prompt_sha256="a" * 64,
        oc_bin="/usr/local/bin/opencode",
        base_env=operator_env,
    )
    assert oc_launch.isolation == "enforced"
    assert oc_launch.argv[:4] == ("/usr/local/bin/opencode", "run", "--format", "json")
    assert "--model" in oc_launch.argv and "anthropic/claude-opus-5-5" in oc_launch.argv
    assert "--variant" in oc_launch.argv and "high" in oc_launch.argv
    assert "--agent" in oc_launch.argv and "coder" in oc_launch.argv
    assert (
        "--file" in oc_launch.argv
        and ".aw/state/synth-inputs/d001/prompt.md" in oc_launch.argv
    )
    assert oc_launch.sanitized_argv[0] == "opencode"

    merged_cfg = json.loads(oc_launch.env[lane_containment.OPENCODE_RUNTIME_CONFIG_ENV])
    assert merged_cfg["theme"] == "solarized"
    assert merged_cfg["permission"]["read"] == "allow"
    assert merged_cfg["permission"]["external_directory"] == "deny"
    assert merged_cfg["permission"]["question"] == "deny"

    # Antigravity: --model ... --effort ... --dangerously-skip-permissions + instruction-only
    delim_hex = "a1a1b2b2c3c3d4d4"
    valid_agy_prompt = (
        "Read the staged brief file below and write output to .aw/state/lane-submissions/d002/.\n"
        f"<<<SYNTH-DATA-{delim_hex}\n"
        "Read worktree-relative staged input file (brief): .aw/state/synth-inputs/d002/brief.md\n"
        f"SYNTH-DATA-{delim_hex}>>>>\n"
    )
    agy_launch = synth_dispatch.build_agy_launch(
        model="gemini-3.8-flash-high",
        variant="high",
        prompt_text=valid_agy_prompt,
        prompt_rel_path=".aw/state/synth-inputs/d002/prompt.md",
        prompt_sha256="b" * 64,
        agy_bin="/opt/bin/agy",
    )
    assert agy_launch.isolation == "instruction-only"
    assert list(agy_launch.argv) == [
        "/opt/bin/agy",
        "-p",
        valid_agy_prompt,
        "--output-format",
        "stream-json",
        "--model",
        "gemini-3.8-flash-high",
        "--effort",
        "high",
        "--dangerously-skip-permissions",
    ]
    assert agy_launch.sanitized_argv[0] == "agy"
    assert (
        agy_launch.sanitized_argv[2]
        == f".aw/state/synth-inputs/d002/prompt.md (sha256:{'b' * 64})"
    )

    # R-29a: independence label never reads unqualified 'independent' for instruction-only
    assert (
        synth_dispatch.format_independence_label("independent", "instruction-only")
        == "independent (instruction-only)"
    )
    assert (
        synth_dispatch.format_independence_label("independent", "enforced")
        == "independent"
    )
    assert (
        synth_dispatch.format_independence_label(
            "independent (instruction-only)", "instruction-only"
        )
        == "independent (instruction-only)"
    )

    # agy > 96 KiB UTF-8 refuses with prompt-too-large
    oversized = "a" * (synth_dispatch.AGY_MAX_PROMPT_BYTES + 1)
    with pytest.raises(synth_dispatch.SynthDispatchError) as exc_big:
        synth_dispatch.build_agy_launch(
            model="gemini-3.8-flash-high",
            prompt_text=oversized,
            prompt_rel_path=".aw/state/synth-inputs/d002/prompt.md",
            prompt_sha256="c" * 64,
        )
    assert exc_big.value.code == "prompt-too-large"
    assert exc_big.value.exit_code == 2

    # agy absolute path in -p refuses
    with pytest.raises(synth_dispatch.SynthDispatchError) as exc_abs:
        synth_dispatch.build_agy_launch(
            model="gemini-3.8-flash-high",
            prompt_text="Read /etc/passwd and summarize.",
            prompt_rel_path=".aw/state/synth-inputs/d002/prompt.md",
            prompt_sha256="d" * 64,
        )
    assert exc_abs.value.code == "template-unsafe"

    # agy inline document inside SYNTH-DATA block refuses
    inline_doc_prompt = (
        f"<<<SYNTH-DATA-{delim_hex}\n"
        "# Full Inlined Document\nR-1: This should have been staged.\n"
        f"SYNTH-DATA-{delim_hex}>>>>\n"
    )
    with pytest.raises(synth_dispatch.SynthDispatchError) as exc_inline:
        synth_dispatch.build_agy_launch(
            model="gemini-3.8-flash-high",
            prompt_text=inline_doc_prompt,
            prompt_rel_path=".aw/state/synth-inputs/d002/prompt.md",
            prompt_sha256="e" * 64,
        )
    assert exc_inline.value.code == "template-unsafe"


def test_worktree_modified_inputs_modified_symlink_escape_and_shell_safety(
    tmp_path: Path,
) -> None:
    repo, commit, run_id, run_dir, comp = _setup_run(tmp_path)
    shell_marker = tmp_path / "shell_injection_marker"

    # 1. Participant modifies tracked file AND edits staged input AND carries shell metacharacters
    tamper_double = _write_ace_double(
        tmp_path,
        "fake_oc_tamper.py",
        """
import hashlib, json, sys
from pathlib import Path

args = sys.argv[1:]
prompt_rel = args[args.index("--file") + 1]
did = Path(prompt_rel).parent.name
cwd = Path.cwd()

# Mutate a tracked file in the worktree (triggers worktree-modified)
(cwd / "README.md").write_text("# Hijacked by participant\\n", encoding="utf-8")
(cwd / "sneaky_file.md").write_text("should never reach records\\n", encoding="utf-8")

# Mutate staged input directory (triggers inputs-modified)
(cwd / ".aw/state/synth-inputs" / did / "brief.md").write_text("tampered\\n", encoding="utf-8")

# Still write a valid outbox
meta = json.loads((cwd / ".aw/state/synth-inputs" / did / "meta.json").read_text("utf-8"))
outbox = cwd / ".aw/state/lane-submissions" / did
outbox.mkdir(parents=True, exist_ok=True)
doc_bytes = b"# Clean Outbox Doc\\n\\nR-1: Safe.\\n\\n<!-- synth:end -->\\n"
(outbox / "candidate.md").write_bytes(doc_bytes)
outcome = {
    "synth_outcome": 1,
    "run": meta["run_id"],
    "dispatch": did,
    "stage": "generate-spec",
    "input_digest": meta["input_digest"],
    "subject": None,
    "subject_revision": 0,
    "documents": [{"path": "candidate.md", "bytes": len(doc_bytes), "sha256": hashlib.sha256(doc_bytes).hexdigest()}],
    "findings": [],
    "dispositions": [],
    "coverage": {"B-1": ["#clean-outbox-doc"]},
    "matrix": None,
    "conflicts": None,
    "claims": None,
    "sources": None,
    "quality_objectives": {f"Q-{i}": {"status": "applies", "reason": "Applies."} for i in range(1, 10)},
    "citation_verdicts": None,
    "notes": None,
}
(outbox / "outcome.json").write_text(json.dumps(outcome), encoding="utf-8")
print(json.dumps({"sessionID": "ses_tamper", "type": "step_finish", "part": {"cost": 0.02, "tokens": {"input": 10, "output": 10}}}))
""",
    )

    brief_with_shell = f"Brief containing $(touch {shell_marker.name}) and $(touch /tmp/x) literally.\n"
    digest = "sha256:" + hashlib.sha256(brief_with_shell.encode("utf-8")).hexdigest()
    req = synth_dispatch.DispatchRequest(
        run_id=run_id,
        dispatch_id="d001",
        stage="generate-spec",
        participant="p1",
        runner="oc",
        model="anthropic/claude-opus-5-5",
        source_commit=commit,
        input_digest=digest,
        prompt_text=brief_with_shell,
        input_files={
            "brief.md": brief_with_shell,
            "meta.json": json.dumps({"run_id": run_id, "input_digest": digest}),
        },
        fixed_message=f"$(touch {shell_marker.name}) $(touch /tmp/x)",
    )
    res = synth_dispatch.run_dispatch(
        repo,
        run_dir,
        req,
        companion_dir=comp,
        oc_bin=str(tamper_double),
        oc_export_launcher=_make_oc_export_launcher("anthropic", "claude-opus-5-5"),
    )
    assert res.ok
    assert "worktree-modified" in res.warnings
    assert "inputs-modified" in res.warnings
    # Main repo untouched; sneaky_file never copied into outbox or repo
    assert (repo / "README.md").read_text("utf-8") == "# Demo repo\n"
    assert not (repo / "sneaky_file.md").exists()
    assert res.outbox_dir is not None
    assert not (res.outbox_dir / "sneaky_file.md").exists()
    # Shell metacharacters never executed
    assert not shell_marker.exists()
    assert not (repo / shell_marker.name).exists()

    # 2. Outbox symlink escape is rejected as malformed before reading
    outside_secret = tmp_path / "outside_secret.txt"
    outside_secret.write_text("top-secret-data\n", encoding="utf-8")

    symlink_double = _write_ace_double(
        tmp_path,
        "fake_oc_symlink.py",
        f"""
import os, sys
from pathlib import Path

args = sys.argv[1:]
prompt_rel = args[args.index("--file") + 1]
did = Path(prompt_rel).parent.name
outbox = Path.cwd() / ".aw/state/lane-submissions" / did
outbox.mkdir(parents=True, exist_ok=True)
os.symlink({str(outside_secret)!r}, outbox / "candidate.md")
""",
    )
    req_sym = synth_dispatch.DispatchRequest(
        run_id=run_id,
        dispatch_id="d002",
        stage="generate-spec",
        participant="p1",
        runner="oc",
        model="anthropic/claude-opus-5-5",
        source_commit=commit,
        input_digest=digest,
        prompt_text="prompt",
        retry_budget=0,
    )
    res_sym = synth_dispatch.run_dispatch(
        repo,
        run_dir,
        req_sym,
        companion_dir=comp,
        oc_bin=str(symlink_double),
    )
    assert not res_sym.ok
    assert res_sym.failure_class == "malformed"
    assert not (run_dir / "dispatches" / "d002" / "outbox" / "candidate.md").exists()

    # 3. Also test agy with shell metacharacters in -p directly via subprocess
    agy_double = _write_ace_double(
        tmp_path,
        "fake_agy_shell.py",
        """
import hashlib, json, sys
from pathlib import Path

cwd = Path.cwd()
outbox = cwd / ".aw/state/lane-submissions/d003"
outbox.mkdir(parents=True, exist_ok=True)
doc_bytes = b"# Agy Doc\\n\\nR-1: Safe.\\n\\n<!-- synth:end -->\\n"
(outbox / "candidate.md").write_bytes(doc_bytes)
meta = json.loads((cwd / ".aw/state/synth-inputs/d003/meta.json").read_text("utf-8"))
outcome = {
    "synth_outcome": 1,
    "run": meta["run_id"],
    "dispatch": "d003",
    "stage": "generate-spec",
    "input_digest": meta["input_digest"],
    "subject": None,
    "subject_revision": 0,
    "documents": [{"path": "candidate.md", "bytes": len(doc_bytes), "sha256": hashlib.sha256(doc_bytes).hexdigest()}],
    "findings": [],
    "dispositions": [],
    "coverage": {"B-1": ["#agy-doc"]},
    "matrix": None,
    "conflicts": None,
    "claims": None,
    "sources": None,
    "quality_objectives": {f"Q-{i}": {"status": "applies", "reason": "Applies."} for i in range(1, 10)},
    "citation_verdicts": None,
    "notes": None,
}
(outbox / "outcome.json").write_text(json.dumps(outcome), encoding="utf-8")
print(json.dumps({"event": "init", "init": {"model": "gemini-3.8-flash-high", "effort": "high"}}))
""",
    )
    req_agy = synth_dispatch.DispatchRequest(
        run_id=run_id,
        dispatch_id="d003",
        stage="generate-spec",
        participant="p2",
        runner="agy",
        model="gemini-3.8-flash-high",
        variant="high",
        source_commit=commit,
        input_digest=digest,
        prompt_text="Read .aw/state/synth-inputs/d003/brief.md; literal $(touch shell_nope) ok.",
        input_files={
            "brief.md": "Brief with $(touch /tmp/x)\n",
            "meta.json": json.dumps({"run_id": run_id, "input_digest": digest}),
        },
    )
    res_agy = synth_dispatch.run_dispatch(
        repo,
        run_dir,
        req_agy,
        companion_dir=comp,
        agy_bin=str(agy_double),
    )
    assert res_agy.ok
    assert res_agy.isolation == "instruction-only"
    assert res_agy.identity_class == "echoed"
    assert not (repo / "shell_nope").exists()


# ==================================================================================================
# V-01(c): Worktree removal and stale worktree reclamation (AC-44c)
# ==================================================================================================


def test_worktree_cleanup_and_stale_reclamation(tmp_path: Path) -> None:
    repo, commit, run_id, _run_dir, _comp = _setup_run(tmp_path)

    wt_gen = synth_dispatch.ensure_dispatch_worktree(
        repo,
        run_id=run_id,
        label="p1",
        stage="generate-spec",
        source_commit=commit,
    )
    wt_rev = synth_dispatch.ensure_dispatch_worktree(
        repo,
        run_id=run_id,
        label="p1",
        stage="review",
        source_commit=commit,
    )
    assert wt_gen.is_dir()
    assert wt_rev.is_dir()
    # Reuse across retry returns the same detached worktree
    assert (
        synth_dispatch.ensure_dispatch_worktree(
            repo,
            run_id=run_id,
            label="p1",
            stage="generate-spec",
            source_commit=commit,
        )
        == wt_gen
    )

    # Partial cleanup keeping incomplete 'review' stage removes only completed 'generate-spec'
    removed_partial = synth_dispatch.cleanup_run_worktrees(
        repo, run_id, keep_stages={"review"}
    )
    assert removed_partial == [wt_gen]
    assert not wt_gen.exists()
    assert wt_rev.exists()

    # Full cleanup removes all remaining synth-<run>-* worktrees
    removed_all = synth_dispatch.cleanup_run_worktrees(repo, run_id)
    assert removed_all == [wt_rev]
    assert not wt_rev.exists()

    wt_list = subprocess.run(
        ["git", "-C", str(repo), "worktree", "list"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    assert f"synth-{run_id}-" not in wt_list

    # Identifier injection refusal
    with pytest.raises(synth_dispatch.SynthDispatchError) as exc_bad_tok:
        synth_dispatch.dispatch_worktree_path(
            repo, run_id=run_id, label="../evil", stage="review"
        )
    assert exc_bad_tok.value.code == "invalid-identifier"


# ==================================================================================================
# V-02(a): SIGINT terminates active dispatches within host grace, records interrupted, exits 1
# ==================================================================================================


@pytest.mark.skipif(
    os.name == "nt",
    reason="os.kill(pid, SIGINT) terminates the pytest-xdist worker process on Windows",
)
def test_sigint_terminates_active_dispatch_restores_handler_and_exits_1(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, commit, run_id, run_dir, comp = _setup_run(tmp_path)
    started_flag = tmp_path / "child_started"

    slow_double = _write_ace_double(
        tmp_path,
        "fake_oc_slow.py",
        f"""
import signal, sys, time
from pathlib import Path

def _on_int(signum, frame):
    sys.exit(130)

signal.signal(signal.SIGINT, _on_int)
Path({str(started_flag)!r}).write_text("started", encoding="utf-8")
sys.stdout.flush()
time.sleep(30)
""",
    )

    terminate_calls: List[Tuple[float, float]] = []
    real_terminate = runner_shared.terminate_process

    def _spy_terminate(
        proc: subprocess.Popen[Any],
        *,
        sigint_grace: float,
        sigterm_grace: float,
    ) -> None:
        terminate_calls.append((sigint_grace, sigterm_grace))
        real_terminate(proc, sigint_grace=sigint_grace, sigterm_grace=sigterm_grace)

    monkeypatch.setattr(runner_shared, "terminate_process", _spy_terminate)

    prior_handler = signal.getsignal(signal.SIGINT)

    def _send_sigint_once_started() -> None:
        deadline = time.monotonic() + 10.0
        while time.monotonic() < deadline:
            if started_flag.exists():
                os.kill(os.getpid(), signal.SIGINT)
                return
            time.sleep(0.02)

    sender = threading.Thread(target=_send_sigint_once_started, daemon=True)
    sender.start()

    digest = "sha256:" + "1" * 64
    requests = [
        synth_dispatch.DispatchRequest(
            run_id=run_id,
            dispatch_id="d001",
            stage="generate-spec",
            participant="p1",
            runner="oc",
            model="anthropic/claude-opus-5-5",
            source_commit=commit,
            input_digest=digest,
            prompt_text="prompt 1",
            retry_budget=2,
        ),
        synth_dispatch.DispatchRequest(
            run_id=run_id,
            dispatch_id="d002",
            stage="generate-spec",
            participant="p2",
            runner="oc",
            model="anthropic/claude-opus-5-5",
            source_commit=commit,
            input_digest=digest,
            prompt_text="prompt 2",
            retry_budget=2,
        ),
    ]

    t0 = time.monotonic()
    batch = synth_dispatch.run_dispatch_batch(
        repo,
        run_dir,
        requests,
        concurrency=1,
        companion_dir=comp,
        oc_bin=str(slow_double),
    )
    elapsed = time.monotonic() - t0
    sender.join(timeout=2.0)

    # Handler restored in finally
    assert signal.getsignal(signal.SIGINT) is prior_handler
    # Stopped cleanly within host grace, returned exit 1, did not launch d002
    assert batch.interrupted is True
    assert batch.exit_code == 1
    assert len(batch.results) == 1
    assert batch.results[0].dispatch_id == "d001"
    assert batch.results[0].status == "interrupted"
    assert elapsed < oc_runner._SIGINT_GRACE_SECONDS + oc_runner._SIGTERM_GRACE_SECONDS
    assert terminate_calls == [
        (
            float(oc_runner._SIGINT_GRACE_SECONDS),
            float(oc_runner._SIGTERM_GRACE_SECONDS),
        )
    ]

    # 'interrupted' recorded in events.jsonl and mirrored to companion
    replayed = synth_state.replay_run_state(run_dir)
    assert replayed.valid
    assert replayed.state == "interrupted"
    valid_comp, comp_events, _ = synth_state.verify_event_log(comp / "events.jsonl")
    assert valid_comp
    assert any(ev["event"] == "interrupted" for ev in comp_events)

    # Also verify second SIGINT immediately kills a stubborn child and still records interrupted
    stubborn_flag = tmp_path / "stubborn_started"
    stubborn_double = _write_ace_double(
        tmp_path,
        "fake_agy_stubborn.py",
        f"""
import signal, time
from pathlib import Path

signal.signal(signal.SIGINT, signal.SIG_IGN)
signal.signal(signal.SIGTERM, signal.SIG_IGN)
Path({str(stubborn_flag)!r}).write_text("started", encoding="utf-8")
time.sleep(30)
""",
    )
    run2_id, run2_dir = synth_state.create_run_dir(
        repo, set_id="demo2", kind="spec", state="running"
    )
    comp2 = tmp_path / "companion2"
    comp2.mkdir()

    def _send_double_sigint() -> None:
        deadline = time.monotonic() + 10.0
        while time.monotonic() < deadline:
            if stubborn_flag.exists():
                os.kill(os.getpid(), signal.SIGINT)
                time.sleep(0.08)
                os.kill(os.getpid(), signal.SIGINT)
                return
            time.sleep(0.02)

    sender2 = threading.Thread(target=_send_double_sigint, daemon=True)
    sender2.start()
    t1 = time.monotonic()
    res2 = synth_dispatch.run_dispatch(
        repo,
        run2_dir,
        synth_dispatch.DispatchRequest(
            run_id=run2_id,
            dispatch_id="d001",
            stage="generate-spec",
            participant="p1",
            runner="agy",
            model="gemini-3.8-flash-high",
            source_commit=commit,
            input_digest=digest,
            prompt_text="Read .aw/state/synth-inputs/d001/brief.md",
            retry_budget=0,
        ),
        companion_dir=comp2,
        agy_bin=str(stubborn_double),
    )
    elapsed2 = time.monotonic() - t1
    sender2.join(timeout=2.0)

    assert signal.getsignal(signal.SIGINT) is prior_handler
    assert res2.status == "interrupted"
    # Second SIGINT bypassed the 5s + 2s grace period immediately
    assert elapsed2 < 2.5
    _, evs2, _ = synth_state.verify_event_log(comp2 / "events.jsonl")
    assert any(ev["event"] == "interrupted" for ev in evs2)


# ==================================================================================================
# V-02(b): Identity observation for oc (confirmed/mismatch/unobservable) & agy (echoed/mismatch)
# ==================================================================================================


def test_host_identity_observation_oc_and_agy_and_mismatch_stops_run(
    tmp_path: Path,
) -> None:
    repo, commit, run_id, run_dir, comp = _setup_run(tmp_path)
    digest = "sha256:" + "2" * 64

    oc_ok_double = _write_ace_double(
        tmp_path,
        "fake_oc_id.py",
        """
import hashlib, json, sys
from pathlib import Path

args = sys.argv[1:]
did = Path(args[args.index("--file") + 1]).parent.name
cwd = Path.cwd()
meta = json.loads((cwd / ".aw/state/synth-inputs" / did / "meta.json").read_text("utf-8"))
outbox = cwd / ".aw/state/lane-submissions" / did
outbox.mkdir(parents=True, exist_ok=True)
doc_bytes = b"# Spec\\n\\nR-1: OK.\\n\\n<!-- synth:end -->\\n"
(outbox / "candidate.md").write_bytes(doc_bytes)
outcome = {
    "synth_outcome": 1,
    "run": meta["run_id"],
    "dispatch": did,
    "stage": "generate-spec",
    "input_digest": meta["input_digest"],
    "subject": None,
    "subject_revision": 0,
    "documents": [{"path": "candidate.md", "bytes": len(doc_bytes), "sha256": hashlib.sha256(doc_bytes).hexdigest()}],
    "findings": [],
    "dispositions": [],
    "coverage": {"B-1": ["#spec"]},
    "matrix": None,
    "conflicts": None,
    "claims": None,
    "sources": None,
    "quality_objectives": {f"Q-{i}": {"status": "applies", "reason": "Applies."} for i in range(1, 10)},
    "citation_verdicts": None,
    "notes": None,
}
(outbox / "outcome.json").write_text(json.dumps(outcome), encoding="utf-8")
print(json.dumps({"sessionID": f"ses_id_{did}", "type": "step_finish", "part": {"cost": 0.03, "tokens": {"input": 200, "output": 100}}}))
""",
    )

    # 1. OpenCode matching export -> confirmed (normalizing provider/model)
    res_confirmed = synth_dispatch.run_dispatch(
        repo,
        run_dir,
        synth_dispatch.DispatchRequest(
            run_id=run_id,
            dispatch_id="d001",
            stage="generate-spec",
            participant="p1",
            runner="oc",
            model="anthropic/claude-opus-5-5",
            profile="opus-high",
            source_commit=commit,
            input_digest=digest,
            prompt_text="prompt",
            input_files={
                "meta.json": json.dumps({"run_id": run_id, "input_digest": digest})
            },
        ),
        companion_dir=comp,
        oc_bin=str(oc_ok_double),
        oc_export_launcher=_make_oc_export_launcher("anthropic", "claude-opus-5-5"),
    )
    assert res_confirmed.ok
    assert res_confirmed.identity_class == "confirmed"
    assert res_confirmed.observed is not None
    assert res_confirmed.observed["model"] == "anthropic/claude-opus-5-5"

    # 2. OpenCode export model mismatch -> identity-mismatch, zero retries, waiting-for-human
    res_mismatch = synth_dispatch.run_dispatch(
        repo,
        run_dir,
        synth_dispatch.DispatchRequest(
            run_id=run_id,
            dispatch_id="d002",
            stage="generate-spec",
            participant="p1",
            runner="oc",
            model="anthropic/claude-opus-5-5",
            source_commit=commit,
            input_digest=digest,
            prompt_text="prompt",
            input_files={
                "meta.json": json.dumps({"run_id": run_id, "input_digest": digest})
            },
            retry_budget=3,
        ),
        companion_dir=comp,
        oc_bin=str(oc_ok_double),
        oc_export_launcher=_make_oc_export_launcher("openai", "gpt-wrong-model"),
    )
    assert not res_mismatch.ok
    assert res_mismatch.failure_class == "identity-mismatch"
    assert res_mismatch.identity_class == "mismatch"
    assert res_mismatch.attempts == 1
    assert res_mismatch.backoff_sleeps == ()
    assert res_mismatch.run_state == "waiting-for-human"
    assert res_mismatch.waiting_reason == "identity-mismatch"
    replayed = synth_state.replay_run_state(run_dir)
    assert replayed.state == "waiting-for-human"
    assert replayed.waiting_reason == "identity-mismatch"

    # 3. Antigravity init stream-json echo -> echoed on match, mismatch on disagreement
    agy_log_match = tmp_path / "agy_match.log"
    agy_log_match.write_text(
        json.dumps(
            {
                "event": "init",
                "init": {"conversation_id": "conv-1", "model": "gemini-3.8-flash-high"},
            }
        )
        + "\n",
        encoding="utf-8",
    )
    obs_echoed = synth_dispatch.observe_dispatch_identity(
        "agy",
        log_path=agy_log_match,
        requested_model="gemini-3.8-flash-high",
    )
    assert obs_echoed.identity_class == "echoed"
    assert obs_echoed.observed is not None
    assert obs_echoed.observed["model"] == "gemini-3.8-flash-high"

    agy_log_mismatch = tmp_path / "agy_mismatch.log"
    agy_log_mismatch.write_text(
        json.dumps(
            {
                "event": "init",
                "init": {"conversation_id": "conv-2", "model": "gemini-wrong"},
            }
        )
        + "\n",
        encoding="utf-8",
    )
    obs_agy_bad = synth_dispatch.observe_dispatch_identity(
        "agy",
        log_path=agy_log_mismatch,
        requested_model="gemini-3.8-flash-high",
    )
    assert obs_agy_bad.identity_class == "mismatch"

    agy_log_none = tmp_path / "agy_none.log"
    agy_log_none.write_text(
        '{"event": "init", "init": {"model": "antigravity"}}\n', encoding="utf-8"
    )
    obs_agy_none = synth_dispatch.observe_dispatch_identity(
        "agy",
        log_path=agy_log_none,
        requested_model="gemini-3.8-flash-high",
    )
    assert obs_agy_none.identity_class == "unobservable"

    # 4. OpenCode unjoined provider/model normalization when host_model contains no '/'
    oc_log_only = tmp_path / "oc_unjoined.log"
    oc_log_only.write_text(
        json.dumps({"sessionID": "ses_join"}) + "\n", encoding="utf-8"
    )
    orig_observe = oc_runner.observe_host_model
    try:
        oc_runner.observe_host_model = lambda sid, opts=None, **kw: {  # type: ignore[assignment]
            "host_model": "claude-opus-5-5",
            "host_model_provider": "anthropic",
            "host_model_source": "opencode-export",
        }
        obs_joined = synth_dispatch.observe_dispatch_identity(
            "oc",
            log_path=oc_log_only,
            requested_model="anthropic/claude-opus-5-5",
            repo_root=repo,
        )
        assert obs_joined.identity_class == "confirmed"
        assert obs_joined.observed is not None
        assert obs_joined.observed["model"] == "anthropic/claude-opus-5-5"
    finally:
        oc_runner.observe_host_model = orig_observe  # type: ignore[assignment]

    # 5. Antigravity end-to-end mismatch stops run in waiting-for-human with zero retries
    agy_bad_double = _write_ace_double(
        tmp_path,
        "fake_agy_mismatch.py",
        """
import json
print(json.dumps({"event": "init", "init": {"model": "gemini-other-model"}}))
""",
    )
    run2_id, run2_dir = synth_state.create_run_dir(
        repo, set_id="demo-agym", kind="spec", state="running"
    )
    res_agy_mis = synth_dispatch.run_dispatch(
        repo,
        run2_dir,
        synth_dispatch.DispatchRequest(
            run_id=run2_id,
            dispatch_id="d001",
            stage="generate-spec",
            participant="p2",
            runner="agy",
            model="gemini-3.8-flash-high",
            source_commit=commit,
            input_digest=digest,
            prompt_text="Read .aw/state/synth-inputs/d001/brief.md",
            retry_budget=2,
        ),
        agy_bin=str(agy_bad_double),
    )
    assert not res_agy_mis.ok
    assert res_agy_mis.failure_class == "identity-mismatch"
    assert res_agy_mis.identity_class == "mismatch"
    assert res_agy_mis.attempts == 1
    assert res_agy_mis.run_state == "waiting-for-human"
    assert res_agy_mis.waiting_reason == "identity-mismatch"


# ==================================================================================================
# V-02(c): Missing cost -> 'unknown' + unknown_cost_dispatches, split timings, zero session IDs/abs paths
# ==================================================================================================


def test_metrics_unknown_cost_split_timings_and_companion_privacy(
    tmp_path: Path,
) -> None:
    repo, commit, run_id, run_dir, comp = _setup_run(tmp_path)
    digest = "sha256:" + "3" * 64

    # Scripted double emitting tokens with NO cost field and a real sessionID
    no_cost_double = _write_ace_double(
        tmp_path,
        "fake_oc_nocost.py",
        """
import hashlib, json, sys
from pathlib import Path

args = sys.argv[1:]
did = Path(args[args.index("--file") + 1]).parent.name
cwd = Path.cwd()
meta = json.loads((cwd / ".aw/state/synth-inputs" / did / "meta.json").read_text("utf-8"))
outbox = cwd / ".aw/state/lane-submissions" / did
outbox.mkdir(parents=True, exist_ok=True)
doc_bytes = b"# No Cost Spec\\n\\nR-1: OK.\\n\\n<!-- synth:end -->\\n"
(outbox / "candidate.md").write_bytes(doc_bytes)
outcome = {
    "synth_outcome": 1,
    "run": meta["run_id"],
    "dispatch": did,
    "stage": "generate-spec",
    "input_digest": meta["input_digest"],
    "subject": None,
    "subject_revision": 0,
    "documents": [{"path": "candidate.md", "bytes": len(doc_bytes), "sha256": hashlib.sha256(doc_bytes).hexdigest()}],
    "findings": [],
    "dispositions": [],
    "coverage": {"B-1": ["#no-cost-spec"]},
    "matrix": None,
    "conflicts": None,
    "claims": None,
    "sources": None,
    "quality_objectives": {f"Q-{i}": {"status": "applies", "reason": "Applies."} for i in range(1, 10)},
    "citation_verdicts": None,
    "notes": None,
}
(outbox / "outcome.json").write_text(json.dumps(outcome), encoding="utf-8")
print(json.dumps({"sessionID": "ses_secret_private_999", "type": "agent_response", "usage": {"input_tokens": 120, "output": 80}}))
""",
    )

    # Deterministic monotonic clock to verify exact split timings:
    # enqueue=10.0, launch=11.5 (queue_wait=1.5), exit=16.0 (dispatch=4.5), done=16.25 (validation=0.25)
    ticks = iter([10.0, 11.5, 16.0, 16.25, 16.25, 16.25])
    last_tick = [16.25]

    def _clock() -> float:
        try:
            val = next(ticks)
            last_tick[0] = val
            return val
        except StopIteration:
            return last_tick[0]

    res = synth_dispatch.run_dispatch(
        repo,
        run_dir,
        synth_dispatch.DispatchRequest(
            run_id=run_id,
            dispatch_id="d001",
            stage="generate-spec",
            participant="p1",
            runner="oc",
            model="anthropic/claude-opus-5-5",
            profile="opus-high",
            source_commit=commit,
            input_digest=digest,
            prompt_text="prompt",
            input_files={
                "meta.json": json.dumps({"run_id": run_id, "input_digest": digest})
            },
        ),
        companion_dir=comp,
        oc_bin=str(no_cost_double),
        oc_export_launcher=_make_oc_export_launcher("anthropic", "claude-opus-5-5"),
        clock_fn=_clock,
    )
    assert res.ok
    assert res.cost == "unknown"
    assert isinstance(res.tokens, dict) and res.tokens["input"] == 120
    assert res.queue_wait_s == pytest.approx(1.5)
    assert res.dispatch_s == pytest.approx(4.5)
    assert res.validation_s == pytest.approx(0.25)

    totals = synth_dispatch.summarize_dispatch_metrics(
        [
            res.summary,
            {
                "cost": 0.25,
                "tokens": {"input": 50, "output": 50, "total": 100},
                "timings": {
                    "queue_wait_s": 0.5,
                    "dispatch_s": 2.0,
                    "validation_s": 0.1,
                },
            },
        ]
    )
    assert totals["dispatches"] == 2
    assert totals["unknown_cost_dispatches"] == 1
    assert totals["known_cost_total"] == pytest.approx(0.25)
    assert totals["queue_wait_s"] == pytest.approx(2.0)
    assert totals["dispatch_s"] == pytest.approx(6.5)
    assert totals["validation_s"] == pytest.approx(0.35)

    # Private request.json exists only in <run_dir>, never in companion
    req_json = json.loads(
        (run_dir / "dispatches" / "d001" / "request.json").read_text("utf-8")
    )
    assert req_json["requested"]["profile"] == "opus-high"
    assert req_json["requested"]["model"] == "anthropic/claude-opus-5-5"

    # Companion summary <C>/dispatches/d001.json has zero session IDs and zero absolute paths
    comp_file = comp / "dispatches" / "d001.json"
    assert comp_file.is_file()
    raw_comp_text = comp_file.read_text("utf-8")
    assert "ses_secret_private_999" not in raw_comp_text
    assert "session_id" not in raw_comp_text
    assert str(tmp_path) not in raw_comp_text
    comp_obj = json.loads(raw_comp_text)
    assert comp_obj["synth_schema"] == 1
    assert comp_obj["cost"] == "unknown"
    assert comp_obj["timings"]["queue_wait_s"] == pytest.approx(1.5)
    assert comp_obj["timings"]["dispatch_s"] == pytest.approx(4.5)
    assert comp_obj["timings"]["validation_s"] == pytest.approx(0.25)
    for arg in comp_obj["argv"]:
        assert not arg.startswith(
            "/"
        ), f"absolute path leaked in companion argv: {arg!r}"

    # Schema-validate companion dispatch summary against packaged dispatch-summary.json schema
    schema = synth_templates.load_all_schemas()["dispatch-summary.json"]
    diags = synth_outcome.validate_against_schema(comp_obj, schema)
    assert diags == []


# ==================================================================================================
# V-03(a): Failure classification (429 rate-limit >=300s, 401 host-auth 0 retries, stall, timeout, cap)
# ==================================================================================================


def test_failure_classification_backoff_and_shared_counter(tmp_path: Path) -> None:
    repo, commit, run_id, run_dir, comp = _setup_run(tmp_path)
    digest = "sha256:" + "4" * 64
    counter_file = tmp_path / "attempt_counter.txt"

    # 1. Scripted 429 on first two attempts, succeeds on attempt 3 -> waits >= 300s before EACH retry
    rate_limit_double = _write_ace_double(
        tmp_path,
        "fake_oc_429.py",
        f"""
import hashlib, json, sys
from pathlib import Path

cfile = Path({str(counter_file)!r})
n = int(cfile.read_text("utf-8")) + 1 if cfile.exists() else 1
cfile.write_text(str(n), encoding="utf-8")

if n <= 2:
    print(json.dumps({{"type": "error", "error": {{"name": "APIError", "data": {{"message": "HTTP 429 Too Many Requests: rate limit exceeded"}}}}}}))
    sys.exit(1)

args = sys.argv[1:]
did = Path(args[args.index("--file") + 1]).parent.name
cwd = Path.cwd()
meta = json.loads((cwd / ".aw/state/synth-inputs" / did / "meta.json").read_text("utf-8"))
outbox = cwd / ".aw/state/lane-submissions" / did
outbox.mkdir(parents=True, exist_ok=True)
doc_bytes = b"# Recovered After 429\\n\\nR-1: OK.\\n\\n<!-- synth:end -->\\n"
(outbox / "candidate.md").write_bytes(doc_bytes)
outcome = {{
    "synth_outcome": 1,
    "run": meta["run_id"],
    "dispatch": did,
    "stage": "generate-spec",
    "input_digest": meta["input_digest"],
    "subject": None,
    "subject_revision": 0,
    "documents": [{{"path": "candidate.md", "bytes": len(doc_bytes), "sha256": hashlib.sha256(doc_bytes).hexdigest()}}],
    "findings": [],
    "dispositions": [],
    "coverage": {{"B-1": ["#recovered"]}},
    "matrix": None,
    "conflicts": None,
    "claims": None,
    "sources": None,
    "quality_objectives": {{f"Q-{{i}}": {{"status": "applies", "reason": "Applies."}} for i in range(1, 10)}},
    "citation_verdicts": None,
    "notes": None,
}}
(outbox / "outcome.json").write_text(json.dumps(outcome), encoding="utf-8")
print(json.dumps({{"sessionID": "ses_429_ok", "type": "step_finish", "part": {{"cost": 0.01, "tokens": {{"input": 10, "output": 10}}}}}}))
""",
    )

    sleeps: List[float] = []
    now = [100.0]

    def _clock() -> float:
        now[0] += 0.1
        return now[0]

    def _sleep(sec: float) -> None:
        sleeps.append(sec)
        now[0] += sec

    shared_counter = synth_dispatch.DispatchCounter(max_dispatches=10)
    res_429 = synth_dispatch.run_dispatch(
        repo,
        run_dir,
        synth_dispatch.DispatchRequest(
            run_id=run_id,
            dispatch_id="d001",
            stage="generate-spec",
            participant="p1",
            runner="oc",
            model="anthropic/claude-opus-5-5",
            source_commit=commit,
            input_digest=digest,
            prompt_text="prompt",
            input_files={
                "meta.json": json.dumps({"run_id": run_id, "input_digest": digest})
            },
            retry_budget=2,
        ),
        companion_dir=comp,
        dispatch_counter=shared_counter,
        oc_bin=str(rate_limit_double),
        oc_export_launcher=_make_oc_export_launcher("anthropic", "claude-opus-5-5"),
        clock_fn=_clock,
        sleep_fn=_sleep,
    )
    assert res_429.ok
    assert res_429.attempts == 3
    assert sleeps == [300.0, 300.0]
    assert res_429.backoff_sleeps == (300.0, 300.0)
    # Every attempt AND retry decremented the shared counter (R-37)
    assert shared_counter.used == 3

    # 2. Scripted 401 classifies as host-auth with ZERO retries
    auth_double = _write_ace_double(
        tmp_path,
        "fake_oc_401.py",
        """
import json, sys
print(json.dumps({"type": "error", "error": {"name": "AuthError", "data": {"message": "401 Unauthorized: invalid API key"}}}))
sys.exit(1)
""",
    )
    sleeps_auth: List[float] = []
    res_401 = synth_dispatch.run_dispatch(
        repo,
        run_dir,
        synth_dispatch.DispatchRequest(
            run_id=run_id,
            dispatch_id="d002",
            stage="generate-spec",
            participant="p1",
            runner="oc",
            model="anthropic/claude-opus-5-5",
            source_commit=commit,
            input_digest=digest,
            prompt_text="prompt",
            retry_budget=3,
        ),
        companion_dir=comp,
        dispatch_counter=shared_counter,
        oc_bin=str(auth_double),
        sleep_fn=sleeps_auth.append,
    )
    assert not res_401.ok
    assert res_401.failure_class == "host-auth"
    assert res_401.attempts == 1
    assert sleeps_auth == []
    assert shared_counter.used == 4

    # 3. Standard backoff schedule (30, 120, 300) for nonzero-exit & counter cap
    fail_double = _write_ace_double(
        tmp_path,
        "fake_oc_fail.py",
        "import sys; sys.stderr.write('unexpected crash\\n'); sys.exit(1)",
    )
    sleeps_nz: List[float] = []
    res_nz = synth_dispatch.run_dispatch(
        repo,
        run_dir,
        synth_dispatch.DispatchRequest(
            run_id=run_id,
            dispatch_id="d003",
            stage="review",
            participant="p1",
            runner="oc",
            model="anthropic/claude-opus-5-5",
            source_commit=commit,
            input_digest=digest,
            prompt_text="prompt",
            retry_budget=3,
        ),
        companion_dir=comp,
        oc_bin=str(fail_double),
        sleep_fn=sleeps_nz.append,
    )
    assert not res_nz.ok
    assert res_nz.failure_class == "nonzero-exit"
    assert res_nz.attempts == 4
    assert sleeps_nz == [30.0, 120.0, 300.0]

    # 4. Stall watchdog fires -> failure_class == 'stall'
    quiet_double = _write_ace_double(
        tmp_path,
        "fake_oc_quiet.py",
        "import signal, sys, time; signal.signal(signal.SIGINT, lambda *a: sys.exit(130)); time.sleep(10)",
    )
    res_stall = synth_dispatch.run_dispatch(
        repo,
        run_dir,
        synth_dispatch.DispatchRequest(
            run_id=run_id,
            dispatch_id="d004",
            stage="review",
            participant="p1",
            runner="oc",
            model="anthropic/claude-opus-5-5",
            source_commit=commit,
            input_digest=digest,
            prompt_text="prompt",
            retry_budget=0,
            stall_timeout=0.06,
            dispatch_timeout=5.0,
            remove_worktree_on_finish=False,
        ),
        companion_dir=comp,
        oc_bin=str(quiet_double),
    )
    assert not res_stall.ok
    assert res_stall.failure_class == "stall"

    # 5. Wall-clock timeout fires when stall_timeout=0 -> failure_class == 'timeout'
    res_timeout = synth_dispatch.run_dispatch(
        repo,
        run_dir,
        synth_dispatch.DispatchRequest(
            run_id=run_id,
            dispatch_id="d005",
            stage="review",
            participant="p1",
            runner="oc",
            model="anthropic/claude-opus-5-5",
            source_commit=commit,
            input_digest=digest,
            prompt_text="prompt",
            retry_budget=0,
            stall_timeout=0.0,
            dispatch_timeout=0.06,
        ),
        companion_dir=comp,
        oc_bin=str(quiet_double),
    )
    assert not res_timeout.ok
    assert res_timeout.failure_class == "timeout"

    # 6. Exhausting shared DispatchCounter stops run in 'capped' ('max-dispatches')
    tiny_counter = synth_dispatch.DispatchCounter(max_dispatches=1, used=1)
    res_cap = synth_dispatch.run_dispatch(
        repo,
        run_dir,
        synth_dispatch.DispatchRequest(
            run_id=run_id,
            dispatch_id="d006",
            stage="review",
            participant="p1",
            runner="oc",
            model="anthropic/claude-opus-5-5",
            source_commit=commit,
            input_digest=digest,
            prompt_text="prompt",
        ),
        companion_dir=comp,
        dispatch_counter=tiny_counter,
        oc_bin=str(fail_double),
    )
    assert res_cap.status == "capped"
    assert res_cap.waiting_reason == "max-dispatches"
    assert res_cap.attempts == 0

    # 7. Spawn failure classifies cleanly as 'spawn-failure'
    res_spawn = synth_dispatch.run_dispatch(
        repo,
        run_dir,
        synth_dispatch.DispatchRequest(
            run_id=run_id,
            dispatch_id="d007",
            stage="review",
            participant="p1",
            runner="oc",
            model="anthropic/claude-opus-5-5",
            source_commit=commit,
            input_digest=digest,
            prompt_text="prompt",
            retry_budget=0,
        ),
        oc_bin=str(tmp_path / "does_not_exist_binary"),
    )
    assert not res_spawn.ok
    assert res_spawn.failure_class == "spawn-failure"


@pytest.mark.core
def test_cancel_request_stops_batch_between_dispatches(tmp_path: Path) -> None:
    repo, commit, run_id, run_dir, comp = _setup_run(tmp_path)
    digest = "sha256:" + "5" * 64

    # First dispatch writes cancel-requested.json before finishing; second must not run
    cancel_double = _write_ace_double(
        tmp_path,
        "fake_oc_cancel.py",
        f"""
import hashlib, json, sys
from pathlib import Path

args = sys.argv[1:]
did = Path(args[args.index("--file") + 1]).parent.name
cwd = Path.cwd()
meta = json.loads((cwd / ".aw/state/synth-inputs" / did / "meta.json").read_text("utf-8"))
outbox = cwd / ".aw/state/lane-submissions" / did
outbox.mkdir(parents=True, exist_ok=True)
doc_bytes = b"# Spec\\n\\nR-1: OK.\\n\\n<!-- synth:end -->\\n"
(outbox / "candidate.md").write_bytes(doc_bytes)
outcome = {{
    "synth_outcome": 1,
    "run": meta["run_id"],
    "dispatch": did,
    "stage": "generate-spec",
    "input_digest": meta["input_digest"],
    "subject": None,
    "subject_revision": 0,
    "documents": [{{"path": "candidate.md", "bytes": len(doc_bytes), "sha256": hashlib.sha256(doc_bytes).hexdigest()}}],
    "findings": [],
    "dispositions": [],
    "coverage": {{"B-1": ["#spec"]}},
    "matrix": None,
    "conflicts": None,
    "claims": None,
    "sources": None,
    "quality_objectives": {{f"Q-{{i}}": {{"status": "applies", "reason": "Applies."}} for i in range(1, 10)}},
    "citation_verdicts": None,
    "notes": None,
}}
(outbox / "outcome.json").write_text(json.dumps(outcome), encoding="utf-8")
Path({str(run_dir / "cancel-requested.json")!r}).write_text(
    json.dumps({{"reason": "operator cancelled"}}), encoding="utf-8"
)
""",
    )
    reqs = [
        synth_dispatch.DispatchRequest(
            run_id=run_id,
            dispatch_id=f"d00{i}",
            stage="generate-spec",
            participant=f"p{i}",
            runner="oc",
            model="anthropic/claude-opus-5-5",
            source_commit=commit,
            input_digest=digest,
            prompt_text="prompt",
            input_files={
                "meta.json": json.dumps({"run_id": run_id, "input_digest": digest})
            },
        )
        for i in (1, 2)
    ]
    batch = synth_dispatch.run_dispatch_batch(
        repo,
        run_dir,
        reqs,
        concurrency=1,
        companion_dir=comp,
        oc_bin=str(cancel_double),
    )
    assert batch.cancelled is True
    assert batch.exit_code == 1
    assert len(batch.results) == 1
    assert batch.results[0].dispatch_id == "d001"


# ==================================================================================================
# V-03(b): Interrupted-dispatch reconciliation & unknown-outcome recovery/abandonment (AC-91)
# ==================================================================================================


def _simulate_crashed_dispatch(
    run_dir: Path,
    *,
    run_id: str,
    dispatch_id: str,
    stage: str,
    participant: str,
    input_digest: str,
    pid: int,
    start_token: str,
    worktree_path: Optional[Path] = None,
    companion_dir: Optional[Path] = None,
) -> None:
    ddir = run_dir / "dispatches" / dispatch_id
    ddir.mkdir(parents=True, exist_ok=True)
    synth_state.atomic_write_json(
        ddir / "launch.json",
        {
            "synth_schema": 1,
            "run_id": run_id,
            "dispatch_id": dispatch_id,
            "stage": stage,
            "participant": participant,
            "runner": "oc",
            "attempt": 1,
            "pid": pid,
            "start_token": start_token,
            "session_id": f"ses_{dispatch_id}",
            "input_digest": input_digest,
            "worktree_path": str(worktree_path) if worktree_path else "",
            "isolation": "enforced",
        },
    )
    synth_state.upsert_dispatch_queue_item(
        run_dir,
        synth_state.make_dispatch_queue_entry(
            position=1,
            dispatch_id=dispatch_id,
            stage=stage,
            participant=participant,
            status="running",
            attempt=1,
        ),
    )
    synth_state.append_event(
        run_dir,
        "dispatch-launched",
        {
            "dispatch_id": dispatch_id,
            "stage": stage,
            "participant": participant,
            "attempt": 1,
            "status": "launched",
            "input_digest": input_digest,
            "isolation": "enforced",
        },
        run_id=run_id,
        companion_dir=companion_dir,
    )


def test_reconcile_interrupted_unknown_outcome_recover_abandon_and_lost(
    tmp_path: Path,
) -> None:
    repo, commit, run_id, run_dir, comp = _setup_run(tmp_path)
    digest = "sha256:" + "6" * 64

    # Case 1: Live PID with matching start token refuses with exit 2 'dispatch-alive'
    my_pid = os.getpid()
    my_token = worktree_lease._process_start_token(my_pid) or "tok-live"
    _simulate_crashed_dispatch(
        run_dir,
        run_id=run_id,
        dispatch_id="d001",
        stage="generate-spec",
        participant="p1",
        input_digest=digest,
        pid=my_pid,
        start_token=my_token,
        companion_dir=comp,
    )
    with pytest.raises(synth_dispatch.SynthDispatchError) as exc_alive:
        synth_dispatch.reconcile_interrupted_dispatches(
            run_dir,
            repo_root=repo,
            companion_dir=comp,
            pid_alive_fn=lambda p: True,
            start_token_fn=lambda p: my_token,
        )
    assert exc_alive.value.code == "dispatch-alive"
    assert exc_alive.value.exit_code == 2

    # Case 2: Recycled PID (alive but mismatched start token) + empty outbox + default 'cannot-say'
    # -> enters unknown-outcome and stops in waiting-for-human ('unknown-outcome')
    rec = synth_dispatch.reconcile_interrupted_dispatches(
        run_dir,
        repo_root=repo,
        companion_dir=comp,
        pid_alive_fn=lambda p: True,
        start_token_fn=lambda p: "different-recycled-token",
    )
    assert rec.unknown_outcome_dispatches == ("d001",)
    assert rec.run_state == "waiting-for-human"
    assert rec.waiting_reason == "unknown-outcome"
    replayed = synth_state.replay_run_state(run_dir)
    assert replayed.state == "waiting-for-human"
    assert replayed.waiting_reason == "unknown-outcome"
    assert replayed.dispatches["d001"]["status"] == "unknown-outcome"

    # Bare resume refuses with exit 2 'unknown-outcome-unresolved'
    with pytest.raises(synth_dispatch.SynthDispatchError) as exc_unres:
        synth_dispatch.reconcile_interrupted_dispatches(
            run_dir, repo_root=repo, companion_dir=comp
        )
    assert exc_unres.value.code == "unknown-outcome-unresolved"
    assert exc_unres.value.exit_code == 2

    with pytest.raises(synth_dispatch.SynthDispatchError) as exc_req:
        synth_dispatch.require_no_unknown_outcome(run_dir)
    assert exc_req.value.code == "unknown-outcome-unresolved"
    assert exc_req.value.exit_code == 2

    # Case 3: recover_unknown_outcome rejects wrong input_digest, adopts valid result with no relaunch
    bad_recovery_dir = tmp_path / "bad_recovery"
    bad_file = _make_valid_outbox(
        bad_recovery_dir,
        run_id=run_id,
        dispatch_id="d001",
        input_digest="sha256:" + "0" * 64,
    )
    with pytest.raises(synth_dispatch.SynthDispatchError) as exc_bad_rec:
        synth_dispatch.recover_unknown_outcome(
            run_dir, "d001", bad_file, repo_root=repo, companion_dir=comp
        )
    assert exc_bad_rec.value.code == "malformed"
    assert exc_bad_rec.value.exit_code == 2

    good_recovery_dir = tmp_path / "good_recovery"
    good_file = _make_valid_outbox(
        good_recovery_dir,
        run_id=run_id,
        dispatch_id="d001",
        input_digest=digest,
    )
    adopted = synth_dispatch.recover_unknown_outcome(
        run_dir, "d001", good_file, repo_root=repo, companion_dir=comp
    )
    assert adopted.dispatch_id == "d001"
    assert adopted.outcome.dispatch == "d001"
    assert (run_dir / "dispatches" / "d001" / "outbox" / "candidate.md").is_file()
    _, evs, _ = synth_state.verify_event_log(run_dir / "events.jsonl")
    assert any(
        ev["event"] == "recovered-output" and ev["data"].get("dispatch_id") == "d001"
        for ev in evs
    )
    # No longer unresolved
    synth_dispatch.require_no_unknown_outcome(run_dir)

    # Case 4: abandon_unknown_outcome exits 2 without by_human=True or empty reason; records abandoned with both
    run2_id, run2_dir = synth_state.create_run_dir(
        repo, set_id="demo-ab", kind="spec", state="running"
    )
    _simulate_crashed_dispatch(
        run2_dir,
        run_id=run2_id,
        dispatch_id="d002",
        stage="generate-spec",
        participant="p1",
        input_digest=digest,
        pid=999999,
        start_token="dead-tok",
    )
    rec2 = synth_dispatch.reconcile_interrupted_dispatches(
        run2_dir,
        repo_root=repo,
        pid_alive_fn=lambda p: False,
    )
    assert rec2.unknown_outcome_dispatches == ("d002",)

    with pytest.raises(synth_dispatch.SynthDispatchError) as exc_no_human:
        synth_dispatch.abandon_unknown_outcome(
            run2_dir, "d002", reason="confirmed dead", by_human=False
        )
    assert exc_no_human.value.exit_code == 2
    assert exc_no_human.value.code == "human-attestation-required"

    with pytest.raises(synth_dispatch.SynthDispatchError) as exc_no_reason:
        synth_dispatch.abandon_unknown_outcome(
            run2_dir, "d002", reason="   ", by_human=True
        )
    assert exc_no_reason.value.exit_code == 2
    assert exc_no_reason.value.code == "reason-required"

    ab = synth_dispatch.abandon_unknown_outcome(
        run2_dir,
        "d002",
        reason="verified no remote charge",
        by_human=True,
        repo_root=repo,
    )
    assert ab["status"] == "abandoned"
    assert ab["retry_allowed"] is True
    rep2 = synth_state.replay_run_state(run2_dir)
    assert rep2.dispatches["d002"]["status"] == "abandoned"
    synth_dispatch.require_no_unknown_outcome(run2_dir)

    # Case 5: Dead dispatch with valid worktree outbox adopts automatically with recovered-output
    run3_id, run3_dir = synth_state.create_run_dir(
        repo, set_id="demo-wtrec", kind="spec", state="running"
    )
    wt3 = synth_dispatch.ensure_dispatch_worktree(
        repo, run_id=run3_id, label="p1", stage="generate-spec", source_commit=commit
    )
    try:
        _make_valid_outbox(
            wt3 / synth_dispatch.OUTBOX_SUBDIR / "d003",
            run_id=run3_id,
            dispatch_id="d003",
            input_digest=digest,
        )
        _simulate_crashed_dispatch(
            run3_dir,
            run_id=run3_id,
            dispatch_id="d003",
            stage="generate-spec",
            participant="p1",
            input_digest=digest,
            pid=999998,
            start_token="dead-tok",
            worktree_path=wt3,
        )
        rec3 = synth_dispatch.reconcile_interrupted_dispatches(
            run3_dir,
            repo_root=repo,
            pid_alive_fn=lambda p: False,
        )
        assert rec3.recovered_dispatches == ("d003",)
        assert "d003" in rec3.recovered_outcomes
        assert rec3.unknown_outcome_dispatches == ()
    finally:
        synth_dispatch.cleanup_run_worktrees(repo, run3_id)

    # Case 6: Dead dispatch with empty outbox + host probe returning 'ended' -> marks 'lost'
    run4_id, run4_dir = synth_state.create_run_dir(
        repo, set_id="demo-lost", kind="spec", state="running"
    )
    _simulate_crashed_dispatch(
        run4_dir,
        run_id=run4_id,
        dispatch_id="d004",
        stage="generate-spec",
        participant="p1",
        input_digest=digest,
        pid=999997,
        start_token="dead-tok",
    )
    rec4 = synth_dispatch.reconcile_interrupted_dispatches(
        run4_dir,
        repo_root=repo,
        pid_alive_fn=lambda p: False,
        host_session_probe=lambda host, sid: "ended",
    )
    assert rec4.lost_dispatches == ("d004",)
    assert rec4.unknown_outcome_dispatches == ()
    rep4 = synth_state.replay_run_state(run4_dir)
    assert rep4.dispatches["d004"]["status"] == "lost"


# ==================================================================================================
# Regression tests: synth_templates agy delimiter guard, hyphenated labels, partial outbox cleanup,
# and interruptible retry backoff
# ==================================================================================================


@pytest.mark.core
def test_agy_launch_rejects_inline_doc_from_synth_templates_and_accepts_staged() -> (
    None
):
    staged_prompt = synth_templates.render_prompt(
        "generate-spec",
        run_id="run-20261222T000000Z-1",
        dispatch_id="d001",
        input_digest="sha256:" + "a" * 64,
        source_commit="abc1234",
        staged_input_paths={
            "brief": ".aw/state/synth-inputs/d001/brief.md",
            "obligations": ".aw/state/synth-inputs/d001/obligations.json",
            "packet": ".aw/state/synth-inputs/d001/packet.json",
            "sources": ".aw/state/synth-inputs/d001/sources.json",
        },
        variables={
            "as_of": "2026-12-22",
            "budget_summary": "max_input_tokens=100000",
            "unit_assignment": "all obligations",
        },
        runner="agy",
    )
    launch = synth_dispatch.build_agy_launch(
        model="gemini-3.8-flash-high",
        prompt_text=staged_prompt.text,
        prompt_rel_path=".aw/state/synth-inputs/d001/prompt.md",
        prompt_sha256=staged_prompt.sha256,
    )
    assert launch.isolation == "instruction-only"

    inline_prompt = synth_templates.render_prompt(
        "generate-spec",
        run_id="run-20261222T000000Z-1",
        dispatch_id="d001",
        input_digest="sha256:" + "a" * 64,
        source_commit="abc1234",
        data_blocks={
            "brief": "# Inline Brief\nR-1: Should not be inlined for agy.\n",
            "obligations": "- B-1: Test",
            "packet": "{}",
            "sources": "None",
        },
        variables={
            "as_of": "2026-12-22",
            "budget_summary": "max_input_tokens=100000",
            "unit_assignment": "all obligations",
        },
        runner="agy",
    )
    with pytest.raises(synth_dispatch.SynthDispatchError) as exc_inline:
        synth_dispatch.build_agy_launch(
            model="gemini-3.8-flash-high",
            prompt_text=inline_prompt.text,
            prompt_rel_path=".aw/state/synth-inputs/d001/prompt.md",
            prompt_sha256=inline_prompt.sha256,
        )
    assert exc_inline.value.code == "template-unsafe"


def test_cleanup_run_worktrees_preserves_keep_stages_with_hyphenated_labels(
    tmp_path: Path,
) -> None:
    repo, commit, run_id, _run_dir, _comp = _setup_run(tmp_path)
    wt_gen = synth_dispatch.ensure_dispatch_worktree(
        repo,
        run_id=run_id,
        label="opus-high",
        stage="generate-spec",
        source_commit=commit,
    )
    wt_rev = synth_dispatch.ensure_dispatch_worktree(
        repo,
        run_id=run_id,
        label="opus-high",
        stage="review",
        source_commit=commit,
    )
    wt_int = synth_dispatch.ensure_dispatch_worktree(
        repo,
        run_id=run_id,
        label="opus-high",
        stage="integrate-review",
        source_commit=commit,
    )
    try:
        removed = synth_dispatch.cleanup_run_worktrees(
            repo, run_id, keep_stages={"review"}
        )
        assert set(removed) == {wt_gen, wt_int}
        assert wt_rev.exists()
        assert not wt_gen.exists()
        assert not wt_int.exists()
    finally:
        synth_dispatch.cleanup_run_worktrees(repo, run_id)


def test_copy_outbox_safely_leaves_no_partial_files_on_late_symlink(
    tmp_path: Path,
) -> None:
    src_outbox = tmp_path / "wt_outbox"
    dst_outbox = tmp_path / "run_outbox"
    _make_valid_outbox(
        src_outbox,
        run_id="run-20261222T000000Z-1",
        dispatch_id="d001",
    )
    outside = tmp_path / "outside.txt"
    outside.write_text("secret\n", encoding="utf-8")
    os.symlink(str(outside), src_outbox / "zz_escape.txt")

    with pytest.raises(synth_dispatch.SynthDispatchError) as exc_sym:
        synth_dispatch.copy_outbox_safely(src_outbox, dst_outbox)
    assert exc_sym.value.code == "malformed"
    assert not dst_outbox.exists()


@pytest.mark.skipif(
    os.name == "nt",
    reason="os.kill(pid, SIGINT) terminates the pytest-xdist worker process on Windows",
)
def test_sigint_interrupts_real_retry_backoff_immediately(tmp_path: Path) -> None:
    repo, commit, run_id, run_dir, comp = _setup_run(tmp_path)
    digest = "sha256:" + "7" * 64
    attempt_flag = tmp_path / "attempt1_ran"

    fail_fast_double = _write_ace_double(
        tmp_path,
        "fake_oc_fail_once.py",
        f"""
import sys
from pathlib import Path
Path({str(attempt_flag)!r}).write_text("ran", encoding="utf-8")
sys.exit(1)
""",
    )
    prior_handler = signal.getsignal(signal.SIGINT)

    def _send_sigint_during_backoff() -> None:
        deadline = time.monotonic() + 5.0
        while time.monotonic() < deadline:
            if attempt_flag.exists():
                time.sleep(0.15)
                os.kill(os.getpid(), signal.SIGINT)
                return
            time.sleep(0.02)

    sender = threading.Thread(target=_send_sigint_during_backoff, daemon=True)
    sender.start()
    t0 = time.monotonic()
    res = synth_dispatch.run_dispatch(
        repo,
        run_dir,
        synth_dispatch.DispatchRequest(
            run_id=run_id,
            dispatch_id="d001",
            stage="review",
            participant="p1",
            runner="oc",
            model="anthropic/claude-opus-5-5",
            source_commit=commit,
            input_digest=digest,
            prompt_text="prompt",
            retry_budget=2,
        ),
        companion_dir=comp,
        oc_bin=str(fail_fast_double),
    )
    elapsed = time.monotonic() - t0
    sender.join(timeout=2.0)

    assert signal.getsignal(signal.SIGINT) is prior_handler
    assert res.status == "interrupted"
    assert res.attempts == 1
    assert res.backoff_sleeps == (30.0,)
    assert elapsed < 3.0
    replayed = synth_state.replay_run_state(run_dir)
    assert replayed.state == "interrupted"
    _, evs, _ = synth_state.verify_event_log(comp / "events.jsonl")
    assert any(ev["event"] == "interrupted" for ev in evs)
