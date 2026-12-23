"""Behavioral tests for D177 ACE facet grammar, research --ace verbs, ace drift, and R-97 pipeline positions.

Covers specification 37jip-mej96 requirements R-90, R-91 (research --ace), R-92, R-94, and R-97
(acceptance criteria AC-50, AC-52, AC-70, AC-75, AC-101).
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional

import pytest

from agent_workflows import (
    artifact_meta,
    artifact_naming,
    check_engine,
    cli,
    model_vocab,
    research_cmd,
    research_contract as R,
    research_index as I,
)
from tests import support

REPO_ROOT = Path(__file__).resolve().parent.parent

# Worked-inventory research .md filenames from specification 37jip-mej96 Sections 6.7.5 and 6.7.6
# (excluding .spec.md and .data/ companion entries).
WORKED_INVENTORY_RESEARCH_NAMES: List[str] = [
    # Section 6.7.5
    "20261102-cachelyr-00-k2m9qa-cache-layer-brief.research-prompt.md",
    "20261102-cachelyr-01-b3xq8n-cache-layer.opencode.opus55high.source-draft.md",
    "20261102-cachelyr-02-w1ppz4-cache-layer.opencode.gpt61solmedium.source-draft.md",
    "20261102-cachelyr-03-r7tc0d-cache-layer.agy.gemini38flashhigh.source-draft.md",
    "20261102-cachelyr-04-a6gz3m-cache-layer-review.agy.gemini38flashhigh.assessment.md",
    "20261102-cachelyr-05-u5ea2c-cache-layer-review.agy.gemini38flashhigh.assessment.md",
    "20261102-cachelyr-06-p0lk3v-cache-layer-review.opencode.gpt61solmedium.assessment.md",
    "20261102-cachelyr-07-y8de2r-cache-layer-review.opencode.opus55high.assessment.md",
    "20261102-cachelyr-08-f6nb1x-cache-layer-matrix.reconciliation.reconciliation-report.md",
    "20261102-cachelyr-10-c9vq7s-cache-layer-synth-review.opencode.gpt61solmedium.assessment.md",
    # Section 6.7.6
    "20261105-retrypol-00-q3rw8e-retry-policy-brief.research-prompt.md",
    "20261105-retrypol-02-t6yh2j-retry-policy-review.opencode.opus55high.assessment.md",
]

SPECFLOW_PROMPT_NAMES: List[str] = [
    "20261024-specflow-01-65sec-cuc50-spec-generation.agy.gemini38flashhigh.prompt.md",
    "20261024-specflow-02-58qag-feq88-spec-generation.codex.gpt61solmedium.prompt.md",
    "20261024-specflow-03-48qan-jeb24-spec-generation.opencode.opus55high.prompt.md",
    "20261024-specflow-04-24nid-mem63-spec-refinement.agy.gemini38flashhigh.prompt.md",
    "20261024-specflow-05-59pac-yiq48-spec-refinement.codex.gpt61solmedium.prompt.md",
    "20261024-specflow-06-89deg-nec40-spec-refinement.opencode.opus55high.prompt.md",
]


def _init_v2_repo(tmp_path: Path, name: str = "repo") -> Path:
    repo = tmp_path / name
    support.clone_template_git_repo(repo)
    cfg = repo / ".aw" / "config"
    cfg.mkdir(parents=True, exist_ok=True)
    (cfg / "project.json").write_text(
        json.dumps({"metadata_schema": 2, "records_backend": "repository"}) + "\n",
        encoding="utf-8",
    )
    (repo / ".aw" / "records" / "research").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "meta").mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "add", ".aw/config/project.json"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", "v2 config"], cwd=repo, check=True)
    return repo


def _write_v2_research_record(
    repo: Path,
    *,
    set_id: str,
    order: int,
    id6: str,
    slug: str,
    kind: str,
    status: Optional[str],
    date: str = "20261102",
    model: Optional[str] = None,
    ace: Optional[str] = None,
    outcome: str = "none-yet",
    body: str = "",
    tier: str = "root",
    shard_month: str = "202611",
) -> Path:
    rroot = repo / ".aw" / "records" / "research"
    fname = R.format_name(
        R.ResearchName(
            date=date,
            set_id=set_id,
            order=f"{order:02d}",
            id6=id6,
            slug=slug,
            model=model,
            kind=kind,
            ace=ace,
        )
    )
    if tier == "root":
        target = rroot / fname
        rel_rec = f"research/{fname}"
    else:
        target = rroot / tier / shard_month / fname
        rel_rec = f"research/{tier}/{shard_month}/{fname}"
    target.parent.mkdir(parents=True, exist_ok=True)
    mirror = artifact_meta.render_in_file_mirror(id6, "research", status)
    target.write_text(mirror + body, encoding="utf-8")

    fields: Dict[str, Any] = {
        "id": id6,
        "type": "research",
        "created": date,
        "set": set_id,
        "order": order,
        "topic": ["synth"],
        "model": model,
        "research_kind": kind,
        "outcome": outcome,
        "summary": f"summary for {id6}",
        "consumed_by": [],
    }
    if status is not None:
        fields["status"] = status
    if ace is not None:
        fields["ace"] = ace

    meta_dir = repo / ".aw" / "records" / "meta"
    meta_dir.mkdir(parents=True, exist_ok=True)
    (meta_dir / f"{id6}.jsonl").write_text(
        artifact_meta.encode_event(
            {
                "v": 1,
                "seq": 1,
                "append": 1,
                "at": "2026-11-02T00:00:00Z",
                "actor": {"tool": "test"},
                "op": "create",
                "path": rel_rec,
                "fields": fields,
            }
        ),
        encoding="utf-8",
    )
    return target


# --------------------------------------------------------------------------------------
# E-01 / V-01: Closed ACES tuple, parse_attributed, and check_names (37jip-mej96 R-94, AC-52)
# --------------------------------------------------------------------------------------


@pytest.mark.core
def test_aces_tuple_and_parse_attributed_enforcement() -> None:
    assert artifact_naming.ACES == ("opencode", "agy", "codex", "claude")
    assert R.ACES == artifact_naming.ACES

    # 0, 1, 2 facets remain supported
    p0 = artifact_naming.parse_attributed("20261102-cachelyr-01-b3xq8n-cache-layer.md")
    assert p0 is not None
    assert (p0.ace, p0.model, p0.type) == (None, None, None)

    p1 = artifact_naming.parse_attributed(
        "20261102-cachelyr-01-b3xq8n-cache-layer.prompt.md"
    )
    assert p1 is not None
    assert (p1.ace, p1.model, p1.type) == (None, None, "prompt")

    p2 = artifact_naming.parse_attributed(
        "20261102-cachelyr-01-b3xq8n-cache-layer.opus55high.prompt.md"
    )
    assert p2 is not None
    assert (p2.ace, p2.model, p2.type) == (None, "opus55high", "prompt")

    # 3 facets: every closed ACE member parses (including open type slot)
    for ace in artifact_naming.ACES:
        p3 = artifact_naming.parse_attributed(
            f"20261102-cachelyr-01-b3xq8n-cache-layer.{ace}.opus55high.prompt.md"
        )
        assert p3 is not None
        assert (p3.ace, p3.model, p3.type) == (ace, "opus55high", "prompt")

    p3_open = artifact_naming.parse_attributed(
        "20261102-cachelyr-01-b3xq8n-cache-layer.agy.gemini.findings.md"
    )
    assert p3_open is not None
    assert (p3_open.ace, p3_open.model, p3_open.type) == ("agy", "gemini", "findings")

    # 3 facets with unknown ACE token -> refused (None)
    assert (
        artifact_naming.parse_attributed(
            "20261102-cachelyr-01-b3xq8n-cache-layer.foo.opus55high.prompt.md"
        )
        is None
    )
    assert (
        artifact_naming.parse_attributed(
            "20261102-cachelyr-01-b3xq8n-cache-layer.unknownace.opus55high.prompt.md"
        )
        is None
    )

    # 4 facets -> refused (None)
    assert (
        artifact_naming.parse_attributed(
            "20261102-cachelyr-01-b3xq8n-cache-layer.opencode.extra.opus55high.prompt.md"
        )
        is None
    )

    # Unattributed dotted slugs remain rejected by strict clustered conformance
    assert not artifact_naming.is_plan_name_conformant(
        "20261025-specflow-03-88bad-dot11-bad.stray.spec.md", expected_type="spec"
    )
    assert not artifact_naming.is_plan_name_conformant(
        "20261025-specflow-03-88bad-dot11-bad.stray.dots.spec.md", expected_type="spec"
    )


def test_check_names_specflow_prompts_and_unknown_ace_refusal(tmp_path: Path) -> None:
    # 1. Live repository: zero check.name-nonconformant findings on all six specflow prompts
    live_findings = check_engine.check_names(REPO_ROOT, "prompts", include_retired=True)
    live_bad = {
        Path(d.location).name
        for d in live_findings
        if d.rule == "check.name-nonconformant"
    }
    for name in SPECFLOW_PROMPT_NAMES:
        assert name not in live_bad, f"specflow prompt flagged nonconformant: {name}"

    # 2. Isolated v2 repo: unlisted ACE token is refused EVEN WHEN metadata log declares it;
    # valid ACE conforms; unattributed stray dots remain rejected.
    repo = _init_v2_repo(tmp_path)
    meta_dir = repo / ".aw" / "records" / "meta"
    prompts_dir = repo / ".aw" / "records" / "prompts" / "pending"
    prompts_dir.mkdir(parents=True, exist_ok=True)

    def _add_prompt(fname: str, id6: str, fields: Dict[str, Any]) -> Path:
        p = prompts_dir / fname
        p.write_text(
            f"<!-- aw-prompt: id={id6} kind=research -->\n# Prompt\n",
            encoding="utf-8",
        )
        (meta_dir / f"{id6}.jsonl").write_text(
            artifact_meta.encode_event(
                {
                    "v": 1,
                    "seq": 1,
                    "append": 1,
                    "at": "2026-11-02T00:00:00Z",
                    "actor": {"tool": "test"},
                    "op": "create",
                    "path": f"prompts/pending/{fname}",
                    "fields": {
                        "id": id6,
                        "type": "prompt",
                        "status": "pending",
                        **fields,
                    },
                }
            ),
            encoding="utf-8",
        )
        return p

    good_p = _add_prompt(
        "20261102-specflow-01-11bak-fip22-valid.opencode.opus55high.prompt.md",
        "11bak-fip22",
        {"set": "specflow", "order": 1, "ace": "opencode", "model": "opus55high"},
    )
    bad_ace_p = _add_prompt(
        "20261102-specflow-02-22bad-fop33-invalid.unknownace.opus55high.prompt.md",
        "22bad-fop33",
        {"set": "specflow", "order": 2, "ace": "unknownace", "model": "opus55high"},
    )
    stray_dot_p = _add_prompt(
        "20261102-specflow-03-33dak-kiv44-bad.stray.prompt.md",
        "33dak-kiv44",
        {"set": "specflow", "order": 3},
    )

    findings = check_engine.check_names(repo, "prompts")
    bad_locs = {
        Path(d.location).name for d in findings if d.rule == "check.name-nonconformant"
    }
    assert good_p.name not in bad_locs
    assert bad_ace_p.name in bad_locs
    assert stray_dot_p.name in bad_locs


# --------------------------------------------------------------------------------------
# E-02 / V-02: research_contract two-facet grammar & add-model refusal (37jip-mej96 R-90, AC-50)
# --------------------------------------------------------------------------------------


def test_research_contract_worked_inventories_and_live_corpus_round_trip() -> None:
    # 1. Every research .md filename in spec 37jip-mej96 Sections 6.7.5 and 6.7.6 round-trips
    for fname in WORKED_INVENTORY_RESEARCH_NAMES:
        parsed, err = R.parse_name(fname, repo_root=REPO_ROOT)
        assert err is None, f"failed to parse worked inventory {fname}: {err}"
        assert parsed is not None
        assert R.format_name(parsed) == fname

    # Explicit AC-50 two-facet check
    two_facet = (
        "20261102-cachelyr-01-b3xq8n-cache-layer.opencode.opus55high.source-draft.md"
    )
    parsed_two, err_two = R.parse_name(two_facet, repo_root=REPO_ROOT)
    assert err_two is None
    assert parsed_two is not None
    assert parsed_two.ace == "opencode"
    assert parsed_two.model == "opus55high"
    assert parsed_two.kind == "source-draft"
    assert R.format_name(parsed_two) == two_facet

    # 2. Every conformant indexed research file under live .aw/records/research/ round-trips
    rroot = REPO_ROOT / ".aw" / "records" / "research"
    entries, _drifts = I._scan_docs(rroot, repo_root=REPO_ROOT)
    assert len(entries) >= 150
    for e in entries:
        fname = Path(e.path).name
        parsed, err = R.parse_name(fname, repo_root=REPO_ROOT)
        assert err is None, f"corpus file failed parse_name: {fname}: {err}"
        assert parsed is not None
        assert R.format_name(parsed) == fname


@pytest.mark.core
def test_research_contract_refusals_and_frontmatter_ace_validation() -> None:
    # Four facets (5 dotted segments before .md) refused
    p4, e4 = R.parse_name(
        "20261102-cachelyr-01-b3xq8n-cache-layer.opencode.extra.opus55high.source-draft.md"
    )
    assert p4 is None and e4 is not None

    # Unknown ACE token refused
    p_unk, e_unk = R.parse_name(
        "20261102-cachelyr-01-b3xq8n-cache-layer.unknownace.opus55high.source-draft.md"
    )
    assert p_unk is None and e_unk is not None
    assert "unknown ace" in e_unk.message

    # format_name refuses unknown ace
    with pytest.raises(ValueError, match="unknown ace"):
        R.format_name(
            R.ResearchName(
                date="20261102",
                set_id="cachelyr",
                order="01",
                id6="b3xq8n",
                slug="cache-layer",
                model="opus55high",
                kind="source-draft",
                ace="unknownace",
            )
        )

    # format_name refuses ace set without model
    with pytest.raises(ValueError, match="no model"):
        R.format_name(
            R.ResearchName(
                date="20261102",
                set_id="cachelyr",
                order="01",
                id6="b3xq8n",
                slug="cache-layer",
                model=None,
                kind="source-draft",
                ace="opencode",
            )
        )

    # validate_frontmatter checks optional ace
    base_fm: Dict[str, object] = {
        "id": "b3xq8n",
        "created": "20261102",
        "set": "cachelyr",
        "order": "01",
        "topic": ["synth"],
        "model": "opus55high",
        "kind": "source-draft",
        "status": "active",
        "outcome": "none-yet",
        "summary": "summary",
        "consumed-by": [],
    }
    assert R.validate_frontmatter(base_fm) == []
    assert R.validate_frontmatter({**base_fm, "ace": "opencode"}) == []
    assert R.validate_frontmatter({**base_fm, "ace": ""}) == []
    bad_errs = R.validate_frontmatter({**base_fm, "ace": "unknownace"})
    assert len(bad_errs) == 1
    assert bad_errs[0].field == "ace"


@pytest.mark.core
def test_add_model_refuses_ace_tokens(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = _init_v2_repo(tmp_path)
    cfg_file = repo / model_vocab.REPO_CONFIG_REL

    for ace in artifact_naming.ACES:
        rc1 = cli.main(["research", "add-model", ace, "--dir", str(repo), "--apply"])
        out1 = capsys.readouterr().out
        assert rc1 == 2, f"expected exit 2 for add-model {ace}, got {rc1}: {out1}"
        assert not cfg_file.exists()

        rc2 = cli.main(
            [
                "research",
                "add-model",
                "custom-model-1",
                "--normalize-from",
                ace,
                "--dir",
                str(repo),
                "--apply",
            ]
        )
        out2 = capsys.readouterr().out
        assert (
            rc2 == 2
        ), f"expected exit 2 for --normalize-from {ace}, got {rc2}: {out2}"
        assert not cfg_file.exists()


# --------------------------------------------------------------------------------------
# E-03 / V-03: aw research new/mv --ace and set-assign preservation (37jip-mej96 R-91, AC-75)
# --------------------------------------------------------------------------------------


def test_research_new_mv_set_assign_ace_verbs(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = _init_v2_repo(tmp_path)
    rroot = repo / ".aw" / "records" / "research"
    ctx = artifact_meta.legacy_context(repo)

    # 1. aw research new --ace without --model exits 2 and writes nothing
    rc_nomodel = cli.main(
        [
            "research",
            "new",
            str(repo),
            "--research-kind",
            "source-draft",
            "--set",
            "cachelyr",
            "--slug",
            "cache-layer",
            "--ace",
            "opencode",
            "--apply",
        ]
    )
    capsys.readouterr()
    assert rc_nomodel == 2
    assert list(rroot.glob("*.md")) == []

    # 2. aw research new with invalid --ace exits 2 and writes nothing
    rc_bad = cli.main(
        [
            "research",
            "new",
            str(repo),
            "--research-kind",
            "source-draft",
            "--set",
            "cachelyr",
            "--slug",
            "cache-layer",
            "--ace",
            "notanace",
            "--model",
            "opus55high",
            "--apply",
        ]
    )
    capsys.readouterr()
    assert rc_bad == 2
    assert list(rroot.glob("*.md")) == []

    # 3. aw research new --ace opencode --model opus55high --apply creates two-facet file + metadata ace
    rc_new = cli.main(
        [
            "research",
            "new",
            str(repo),
            "--research-kind",
            "source-draft",
            "--set",
            "cachelyr",
            "--slug",
            "cache-layer",
            "--ace",
            "opencode",
            "--model",
            "opus55high",
            "--summary",
            "Candidate draft",
            "--apply",
        ]
    )
    out_new = capsys.readouterr().out
    assert rc_new == 0, out_new
    created = list(rroot.glob("*.opencode.opus55high.source-draft.md"))
    assert len(created) == 1
    parsed_created, err_c = R.parse_name(created[0].name, repo_root=repo)
    assert err_c is None and parsed_created is not None
    id6 = parsed_created.id6
    assert parsed_created.ace == "opencode"
    assert parsed_created.model == "opus55high"
    st_new = artifact_meta.read(id6, project_context=ctx)
    assert st_new.fields.get("ace") == "opencode"
    assert st_new.fields.get("model") == "opus55high"

    # Also verify build_frontmatter emits ace only when provided
    fm_with = research_cmd.build_frontmatter(
        id6=id6,
        created="20261102",
        set_id="cachelyr",
        order="01",
        topic=[],
        model="opus55high",
        kind="source-draft",
        status="todo",
        outcome="none-yet",
        summary="Candidate draft",
        ace="opencode",
    )
    assert "ace: opencode\n" in fm_with
    fm_without = research_cmd.build_frontmatter(
        id6=id6,
        created="20261102",
        set_id="cachelyr",
        order="01",
        topic=[],
        model="opus55high",
        kind="source-draft",
        status="todo",
        outcome="none-yet",
        summary="Candidate draft",
    )
    assert "ace:" not in fm_without

    # 4. aw research set-assign preserves .opencode. facet
    rc_sa = cli.main(
        [
            "research",
            "set-assign",
            id6,
            "--set",
            "newset",
            "--date",
            "20261103",
            "--dir",
            str(repo),
            "--apply",
            "--no-commit",
        ]
    )
    out_sa = capsys.readouterr().out
    assert rc_sa == 0, out_sa
    after_sa = list(rroot.glob(f"*{id6}*.md"))
    assert len(after_sa) == 1
    assert after_sa[0].name.endswith(".opencode.opus55high.source-draft.md")
    assert artifact_meta.read(id6, project_context=ctx).fields.get("ace") == "opencode"

    # 5. aw research mv with invalid --ace exits 2 without writing
    rc_mv_bad = cli.main(
        [
            "research",
            "mv",
            id6,
            "--ace",
            "bogusace",
            "--dir",
            str(repo),
            "--apply",
            "--no-commit",
        ]
    )
    capsys.readouterr()
    assert rc_mv_bad == 2
    assert list(rroot.glob(f"*{id6}*.opencode.opus55high.source-draft.md"))

    # 6. aw research mv --ace agy updates filename and metadata log
    rc_mv_agy = cli.main(
        [
            "research",
            "mv",
            id6,
            "--ace",
            "agy",
            "--dir",
            str(repo),
            "--apply",
            "--no-commit",
        ]
    )
    out_mv_agy = capsys.readouterr().out
    assert rc_mv_agy == 0, out_mv_agy
    after_agy = list(rroot.glob(f"*{id6}*.md"))
    assert len(after_agy) == 1
    assert after_agy[0].name.endswith(".agy.opus55high.source-draft.md")
    assert artifact_meta.read(id6, project_context=ctx).fields.get("ace") == "agy"

    # 7. aw research mv --ace - clears ACE facet from both filename and metadata log
    rc_mv_clear = cli.main(
        [
            "research",
            "mv",
            id6,
            "--ace",
            "-",
            "--dir",
            str(repo),
            "--apply",
            "--no-commit",
        ]
    )
    out_mv_clear = capsys.readouterr().out
    assert rc_mv_clear == 0, out_mv_clear
    after_clear = list(rroot.glob(f"*{id6}*.md"))
    assert len(after_clear) == 1
    assert after_clear[0].name.endswith(".opus55high.source-draft.md")
    assert ".agy." not in after_clear[0].name
    assert artifact_meta.read(id6, project_context=ctx).fields.get("ace") is None

    # 8. aw research mv --ace - also clears metadata drift when filename already omits .ace.
    res_drift = artifact_meta.append(
        id6,
        [{"op": "set", "fields": {"ace": "codex"}}],
        dry_run=False,
        project_context=ctx,
        actor={"tool": "test"},
    )
    assert res_drift.get("committed")
    assert artifact_meta.read(id6, project_context=ctx).fields.get("ace") == "codex"
    rc_clear_drift = cli.main(
        [
            "research",
            "mv",
            id6,
            "--ace",
            "-",
            "--dir",
            str(repo),
            "--apply",
            "--no-commit",
        ]
    )
    capsys.readouterr()
    assert rc_clear_drift == 0
    assert artifact_meta.read(id6, project_context=ctx).fields.get("ace") is None

    # 9. aw research mv --ace on a record with no model exits 2 without writing
    plain_path = _write_v2_research_record(
        repo,
        set_id="plainset",
        order=1,
        id6="pln901",
        slug="no-model-doc",
        kind="notes",
        status="todo",
        model=None,
        ace=None,
        body="Body.\n",
    )
    rc_mv_nomodel = cli.main(
        [
            "research",
            "mv",
            "pln901",
            "--ace",
            "opencode",
            "--dir",
            str(repo),
            "--apply",
            "--no-commit",
        ]
    )
    capsys.readouterr()
    assert rc_mv_nomodel == 2
    assert plain_path.exists()
    assert artifact_meta.read("pln901", project_context=ctx).fields.get("ace") is None


# --------------------------------------------------------------------------------------
# E-04 / V-04: ace drift checks and R-97 status-aware pipeline positions (AC-75, AC-101, AC-70)
# --------------------------------------------------------------------------------------


def test_research_index_ace_drift_both_directions_and_doc_entry_parity(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = _init_v2_repo(tmp_path)
    rroot = repo / ".aw" / "records" / "research"
    ctx = artifact_meta.legacy_context(repo)

    # Create clean two-facet doc and clean unattributed doc
    _write_v2_research_record(
        repo,
        set_id="acest",
        order=1,
        id6="ace001",
        slug="two-facet",
        kind="source-draft",
        status="todo",
        model="opus55high",
        ace="opencode",
        body="## Draft\nContent.\n",
    )
    _write_v2_research_record(
        repo,
        set_id="acest",
        order=2,
        id6="ace002",
        slug="unattributed",
        kind="research-report",
        status="todo",
        model="gpt56",
        ace=None,
        body="## Report\nContent.\n",
    )

    # Clean check + verify DocEntry.ace parity across all three construction sites
    entries, scan_drift = I._scan_docs(rroot, repo_root=repo)
    assert scan_drift == []
    by_id_scan = {e.id6: e for e in entries}
    assert by_id_scan["ace001"].ace == "opencode"
    assert by_id_scan["ace002"].ace == ""

    by_id_scoped, _, _ = I.scoped_pipeline_state(repo, rroot, set_ids=["acest"])
    assert by_id_scoped["ace001"].ace == "opencode"
    assert by_id_scoped["ace002"].ace == ""

    db_entries = I._query_research_db_first(repo, rroot, set_id="acest")
    assert db_entries is not None
    by_id_db = {e.id6: e for e in db_entries}
    assert by_id_db["ace001"].ace == "opencode"
    assert by_id_db["ace002"].ace == ""

    # 1. Hand-edit metadata ace on two-facet doc -> disagrees with filename
    artifact_meta.append(
        "ace001",
        [{"op": "set", "fields": {"ace": "agy"}}],
        dry_run=False,
        project_context=ctx,
        actor={"tool": "test"},
    )
    rc1 = cli.main(["research", "index", "--check", "--dir", str(repo)])
    out1 = capsys.readouterr().out
    assert rc1 != 0
    assert "name-frontmatter-mismatch" in out1
    assert "ace agy != name opencode" in out1

    # 2. Unset metadata ace on two-facet doc -> empty != name opencode
    artifact_meta.append(
        "ace001",
        [{"op": "unset", "fields": ["ace"]}],
        dry_run=False,
        project_context=ctx,
        actor={"tool": "test"},
    )
    rc2 = cli.main(["research", "index", "--check", "--dir", str(repo)])
    out2 = capsys.readouterr().out
    assert rc2 != 0
    assert "name-frontmatter-mismatch" in out2
    assert "ace (empty) != name opencode" in out2

    # Restore ace001, then add stray metadata ace on unattributed ace002 -> ace opencode != name (none)
    artifact_meta.append(
        "ace001",
        [{"op": "set", "fields": {"ace": "opencode"}}],
        dry_run=False,
        project_context=ctx,
        actor={"tool": "test"},
    )
    artifact_meta.append(
        "ace002",
        [{"op": "set", "fields": {"ace": "opencode"}}],
        dry_run=False,
        project_context=ctx,
        actor={"tool": "test"},
    )
    rc3 = cli.main(["research", "index", "--check", "--dir", str(repo)])
    out3 = capsys.readouterr().out
    assert rc3 != 0
    assert "name-frontmatter-mismatch" in out3
    assert "ace opencode != name (none)" in out3


def test_r97_pipeline_positions_and_trigger_a_stale_state(tmp_path: Path) -> None:
    repo = _init_v2_repo(tmp_path)
    rroot = repo / ".aw" / "records" / "research"
    ctx = artifact_meta.legacy_context(repo)

    # Set 1 (reused setid with finalized reference synthesis + live active candidate):
    # - derive_pipeline_positions -> "partial"
    # - check_drift -> ZERO stale-state-to-promote on live active candidate (AC-70, AC-101)
    _write_v2_research_record(
        repo,
        set_id="reused",
        order=0,
        id6="reu000",
        slug="brief",
        kind="research-prompt",
        status=None,
        body="Brief body.\n",
    )
    _write_v2_research_record(
        repo,
        set_id="reused",
        order=1,
        id6="reu001",
        slug="matrix",
        kind="reconciliation-report",
        status="reference",
        model="reconciliation",
        outcome="informational",
        body="## Matrix\nEarlier finalized run.\n",
        tier="reference",
    )
    _write_v2_research_record(
        repo,
        set_id="reused",
        order=2,
        id6="reu002",
        slug="candidate",
        kind="source-draft",
        status="active",
        ace="opencode",
        model="opus55high",
        outcome="none-yet",
        body="## Candidate\nLive new run.\n",
        tier="root",
    )

    entries, _ = I._scan_docs(rroot, repo_root=repo)
    assert I.derive_pipeline_positions(entries).get("reused") == "partial"
    drifts = I.check_drift(repo, rroot)
    stale = [d for d in drifts if d.rule == I.STALE_STATE_RULE]
    assert (
        stale == []
    ), f"expected zero stale-state-to-promote for live active candidate, got {stale}"

    # Finalize the new run's candidate to reference (in reference/202611/) -> position advances to synthesized
    old_cand = (
        rroot
        / "20261102-reused-02-reu002-candidate.opencode.opus55high.source-draft.md"
    )
    new_cand = rroot / "reference" / "202611" / old_cand.name
    new_cand.parent.mkdir(parents=True, exist_ok=True)
    artifact_meta.append(
        "reu002",
        [
            {"op": "transition", "from": "active", "to": "reference"},
            {
                "op": "rename",
                "verb": "archive",
                "path": f"research/reference/202611/{old_cand.name}",
            },
        ],
        dry_run=False,
        project_context=ctx,
        actor={"tool": "test"},
    )
    entries2, _ = I._scan_docs(rroot, repo_root=repo)
    assert I.derive_pipeline_positions(entries2).get("reused") == "synthesized"

    # Set 2: finalized reference synthesis + todo sibling -> position "partial" AND Trigger A flags todo doc
    _write_v2_research_record(
        repo,
        set_id="staleset",
        order=0,
        id6="stl000",
        slug="brief",
        kind="research-prompt",
        status=None,
        body="Brief.\n",
    )
    _write_v2_research_record(
        repo,
        set_id="staleset",
        order=1,
        id6="stl001",
        slug="findings",
        kind="findings",
        status="reference",
        model="reconciliation",
        outcome="informational",
        body="## Findings\nFinalized synthesis.\n",
        tier="reference",
    )
    _write_v2_research_record(
        repo,
        set_id="staleset",
        order=2,
        id6="stl002",
        slug="report",
        kind="research-report",
        status="todo",
        model="gpt56",
        outcome="none-yet",
        body="## Report\nStale todo report.\n",
        tier="root",
    )

    entries3, _ = I._scan_docs(rroot, repo_root=repo)
    assert I.derive_pipeline_positions(entries3).get("staleset") == "partial"
    drifts3 = I.check_drift(repo, rroot)
    stale3 = [d for d in drifts3 if d.rule == I.STALE_STATE_RULE]
    assert any(
        "stl002" in d.location for d in stale3
    ), f"expected Trigger A to flag todo doc stl002 in ref-synthesized set, got {stale3}"

    # Set 3: unpromoted todo reconciliation-report (no reference synthesis) -> position "partial" and NO Trigger A
    _write_v2_research_record(
        repo,
        set_id="todorecon",
        order=0,
        id6="tdr000",
        slug="brief",
        kind="research-prompt",
        status=None,
        body="Brief.\n",
    )
    _write_v2_research_record(
        repo,
        set_id="todorecon",
        order=1,
        id6="tdr001",
        slug="recon",
        kind="reconciliation-report",
        status="todo",
        model="reconciliation",
        outcome="none-yet",
        body="## Recon\nDraft reconciliation.\n",
        tier="root",
    )
    entries4, _ = I._scan_docs(rroot, repo_root=repo)
    assert I.derive_pipeline_positions(entries4).get("todorecon") == "partial"
    drifts4 = I.check_drift(repo, rroot)
    stale_tdr = [
        d for d in drifts4 if d.rule == I.STALE_STATE_RULE and "tdr001" in d.location
    ]
    assert stale_tdr == []
