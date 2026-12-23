"""Behavioral tests for agent_workflows/synth_research.py (IPD 46cap-zar80, V-01..V-04).

Covers specification 37jip-mej96 research evidence requirements:
- R-111 / AC-57: --partition same|split question assignment, single-source labeling, and
  single-source matrix agreement/consensus rejection;
- R-110 / R-112 / R-88: candidate claims and sources ledger validation, safe URL/repo locator
  checks, and after-as-of source tagging without dropping sources (leaving 'unknown' untagged);
- R-113 / AC-54 / AC-94: canonical URL/repo/origin corroboration counting across direct primary
  and secondary citations, repo path+commit canonicalization, non-verified/contradicting
  exclusions, and atomic <C>/claims.json persistence passing synth_outcome.validate_companion_files;
- R-114..R-114f / AC-54 / AC-55 / AC-80: quick/thorough citation-check selection, no-web-access
  URL defaults to not-checked, closed-enum verdict validation, confidence caps, contradictions,
  idempotent finalize re-application with zero extra dispatches, and post-citation-check
  synth-refine diffs (text edit, source addition, confidence raise, introduced-by: synthesis);
- R-115 / AC-56: final research report structure checks (separated facts, inferences,
  recommendations; ## Contradictions and open evidence rules; explicit unverified source listing);
- R-117a / AC-94: verified inconclusive-answer completeness and uninvestigated question detection;
- R-74 / R-97 / R-118 / AC-56c / AC-56d: research findings working-document staging via
  synth_state.publish_research_record with D177 single- vs multi-author facets, <C>/working.md
  staging, <C>/revisions/ history, and research_index.derive_pipeline_positions.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

import pytest

from agent_workflows import (
    research_contract,
    research_index,
    synth_freeze,
    synth_outcome,
    synth_research,
    synth_state,
)


# ==================================================================================================
# Helpers
# ==================================================================================================


def _init_repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("AW_HOME", str(tmp_path / "aw_home"))
    repo = tmp_path / "repo"
    (repo / ".git").mkdir(parents=True)
    (repo / ".aw" / "records" / "meta").mkdir(parents=True)
    (repo / ".aw" / "records" / "research").mkdir(parents=True)
    (repo / ".aw" / "records" / "specs" / "draft").mkdir(parents=True)
    cfg = repo / ".aw" / "config"
    cfg.mkdir(parents=True)
    (cfg / "project.json").write_text(
        json.dumps({"metadata_schema": 2}) + "\n", encoding="utf-8"
    )
    return repo


def _seed_frozen_companion(comp: Path, *, run_id: str, set_id: str) -> None:
    """Write minimal valid required companion files so validate_companion_files checks claims.json."""
    comp.mkdir(parents=True, exist_ok=True)
    synth_state.atomic_write_json(
        comp / "run.json",
        {
            "synth_schema": 1,
            "run_id": run_id,
            "state": "running",
            "kind": "research",
            "set_id": set_id,
            "slug": "research-brief",
            "date": "20261215",
            "as_of": "2026-12-15",
            "created_at": "2026-12-15T00:00:00Z",
            "source_commit": "0123456789abcdef0123456789abcdef01234567",
            "request_digest": "sha256:" + ("a" * 64),
            "config_digest": "sha256:" + ("b" * 64),
            "engine_version": "1",
            "brief": {
                "id6": "abc12-def34",
                "path": ".aw/records/research/20261215-rescheck-00-abc12-def34-brief.research-prompt.md",
                "sha256": "c" * 64,
                "bytes": 64,
            },
            "resolved_config": {"mode": "thorough"},
        },
    )
    synth_state.atomic_write_json(
        comp / "packet.json",
        {
            "synth_schema": 1,
            "source_commit": "0123456789abcdef0123456789abcdef01234567",
            "source_scope": [],
            "repo_files": [],
            "external_sources": [],
        },
    )
    synth_state.atomic_write_json(
        comp / "obligations.json",
        {
            "synth_schema": 1,
            "kind": "research",
            "obligations": [
                {"id": "B-1", "section": "Questions", "text": "Is X safe?", "line": 3}
            ],
        },
    )


def _source(
    sid: str,
    locator: str = "https://example.org/primary",
    *,
    title: str = "Primary Source",
    publisher: str = "Example Org",
    published: str = "2026-11-01",
    accessed: str = "2026-12-15",
    origin: Optional[str] = None,
    verdict: Optional[str] = None,
) -> Dict[str, Any]:
    out: Dict[str, Any] = {
        "id": sid,
        "locator": locator,
        "title": title,
        "publisher": publisher,
        "published": published,
        "accessed": accessed,
    }
    if origin is not None:
        out["origin"] = origin
    if verdict is not None:
        out["verdict"] = verdict
    return out


def _claim(
    cid: str,
    *,
    text: str = "System enforces strict memory bounds.",
    ctype: str = "fact",
    sources: Optional[List[str]] = None,
    quotes: Optional[Dict[str, str]] = None,
    confidence: str = "high",
    basis: str = "Direct measurement from primary specification.",
    impact: str = "high",
    contradicting_sources: Optional[List[str]] = None,
) -> Dict[str, Any]:
    src_list = list(sources) if sources is not None else ["S-1"]
    quote_map = (
        dict(quotes)
        if quotes is not None
        else {sid: f"Verbatim quote supporting {cid} from {sid}." for sid in src_list}
    )
    out: Dict[str, Any] = {
        "id": cid,
        "text": text,
        "type": ctype,
        "sources": src_list,
        "quotes": quote_map,
        "confidence": confidence,
        "basis": basis,
        "impact": impact,
    }
    if contradicting_sources is not None:
        out["contradicting_sources"] = list(contradicting_sources)
    return out


# ==================================================================================================
# V-01: Question partitioning, claims/sources validation, as-of tagging, origin corroboration
# ==================================================================================================


@pytest.mark.core
def test_partition_questions_split_and_same_and_single_source_matrix_validation() -> (
    None
):
    """R-111 / AC-57: split assigns 2 each for 4 questions over 2 participants, marks single-source,
    and rejects matrix rows claiming agreement or consensus on single-source questions."""
    obligations = [
        synth_freeze.BriefObligation(
            id=f"B-{i}", section="Questions", text=f"Q{i}?", line=i
        )
        for i in range(1, 5)
    ]

    # --partition split: 4 questions over 2 participants -> 2 each, round-robin
    split_plan = synth_research.partition_questions(
        obligations, ["opus", "gem"], mode="split"
    )
    assert split_plan.mode == "split"
    assert split_plan.participant_to_questions["opus"] == ("B-1", "B-3")
    assert split_plan.participant_to_questions["gem"] == ("B-2", "B-4")
    assert split_plan.question_to_participants == {
        "B-1": ("opus",),
        "B-2": ("gem",),
        "B-3": ("opus",),
        "B-4": ("gem",),
    }
    assert split_plan.single_source_questions == frozenset({"B-1", "B-2", "B-3", "B-4"})

    # Extra participants receive empty assignments when len(participants) > len(obligations)
    extra_plan = synth_research.partition_questions(
        ["B-1", "B-2"], ["opus", "gem", "sol"], mode="split"
    )
    assert extra_plan.participant_to_questions["opus"] == ("B-1",)
    assert extra_plan.participant_to_questions["gem"] == ("B-2",)
    assert extra_plan.participant_to_questions["sol"] == ()

    # --partition same: all questions go to every participant
    same_plan = synth_research.partition_questions(
        obligations, ["opus", "gem"], mode="same"
    )
    assert same_plan.participant_to_questions["opus"] == ("B-1", "B-2", "B-3", "B-4")
    assert same_plan.participant_to_questions["gem"] == ("B-1", "B-2", "B-3", "B-4")
    assert same_plan.single_source_questions == frozenset()
    # Reduced participation leaving 1 survivor marks all questions single-source
    assert same_plan.single_source_for_survivors(["opus"]) == frozenset(
        {"B-1", "B-2", "B-3", "B-4"}
    )

    # 1-participant same mode marks every question single-source
    solo_same = synth_research.partition_questions(obligations, ["opus"], mode="same")
    assert solo_same.single_source_questions == frozenset({"B-1", "B-2", "B-3", "B-4"})

    # Invalid mode or empty inputs fail clearly
    with pytest.raises(synth_research.SynthResearchError) as exc_mode:
        synth_research.partition_questions(obligations, ["opus"], mode="random")
    assert exc_mode.value.code == "invalid-partition-mode"

    with pytest.raises(synth_research.SynthResearchError) as exc_empty_obs:
        synth_research.partition_questions([], ["opus"], mode="same")
    assert exc_empty_obs.value.code == "invalid-obligations"

    with pytest.raises(synth_research.SynthResearchError) as exc_empty_parts:
        synth_research.partition_questions(obligations, [], mode="same")
    assert exc_empty_parts.value.code == "invalid-participants"

    # Matrix validation for single-source questions: valid marked unique row passes
    good_rows = [
        {
            "id": "M-1",
            "topic": "B-1 safety bounds",
            "question_id": "B-1",
            "relation": "unique",
            "disposition": "adopted",
            "single_source": True,
            "tags": ["single-source"],
            "rationale": "Single-source investigation; no cross-candidate agreement claimed.",
        }
    ]
    ok_res = synth_research.validate_single_source_matrix(
        good_rows, split_plan.single_source_questions
    )
    assert ok_res.valid is True
    assert ok_res.defects == ()

    # Rejects agreement via relation='same', consensus text, or missing single-source label
    bad_rows = [
        {
            "id": "M-1",
            "topic": "B-1 safety bounds",
            "relation": "same",
            "disposition": "adopted",
            "rationale": "Both candidates agreed with strong consensus.",
        },
        {
            "id": "M-2",
            "topic": "B-2 latency",
            "relation": "unique",
            "disposition": "deduplicated",
            "single_source": True,
            "rationale": "Single-source finding.",
        },
    ]
    bad_res = synth_research.validate_single_source_matrix(
        bad_rows, split_plan.single_source_questions
    )
    assert bad_res.valid is False
    codes = {d.code for d in bad_res.defects}
    assert "missing-single-source-label" in codes
    assert "single-source-agreement" in codes

    with pytest.raises(synth_research.SynthResearchError) as exc_mat:
        synth_research.validate_single_source_matrix(
            bad_rows, split_plan.single_source_questions, raise_on_error=True
        )
    assert exc_mat.value.code == "single-source-agreement"


@pytest.mark.core
def test_candidate_claims_sources_validation_and_after_as_of_tagging() -> None:
    """R-110 / R-112 / R-88: rejects malformed claims/sources/locators, tags published > as_of
    as after-as-of without dropping, and never falsely tags 'unknown'."""
    sources = [
        _source(
            "S-1",
            "https://example.org/early",
            published="2026-12-01",
            accessed="2026-12-15",
        ),
        _source(
            "S-2",
            "https://example.org/future",
            published="2026-12-20",
            accessed="2026-12-21",
        ),
        _source(
            "S-3",
            "agent_workflows/synth_state.py@ABCDEF12",
            published="unknown",
            accessed="2026-12-15",
        ),
    ]
    # Add a false pre-existing after-as-of tag on S-3 to verify it gets stripped for 'unknown'
    sources[2]["tags"] = ["after-as-of", "repo-file"]

    claims = [
        _claim(
            "C-1",
            sources=["S-1", "S-2", "S-3"],
            quotes={
                "S-1": "Early quote.",
                "S-2": "Post-as-of quote.",
                "S-3": "Repo code quote.",
            },
        )
    ]

    validated = synth_research.validate_candidate_ledger(
        claims, sources, as_of="2026-12-15", candidate_label="opus"
    )
    assert len(validated.sources) == 3  # after-as-of source is NEVER dropped
    assert validated.after_as_of_source_ids == ("S-2",)
    by_id = {s["id"]: s for s in validated.sources}
    assert by_id["S-1"]["after_as_of"] is False
    assert "after-as-of" not in by_id["S-1"]["tags"]
    assert by_id["S-2"]["after_as_of"] is True
    assert "after-as-of" in by_id["S-2"]["tags"]
    assert by_id["S-3"]["after_as_of"] is False
    assert "after-as-of" not in by_id["S-3"]["tags"]
    assert "repo-file" in by_id["S-3"]["tags"]
    assert (
        by_id["S-3"]["canonical_locator"] == "agent_workflows/synth_state.py@abcdef12"
    )

    # Reject dangling source ID
    with pytest.raises(synth_research.SynthResearchError) as exc_dangle:
        synth_research.validate_candidate_ledger(
            [_claim("C-1", sources=["S-999"])], sources, as_of="2026-12-15"
        )
    assert exc_dangle.value.code == "malformed"
    assert "S-999" in exc_dangle.value.message

    # Reject missing quote for referenced source
    with pytest.raises(synth_research.SynthResearchError) as exc_quote:
        synth_research.validate_candidate_ledger(
            [_claim("C-1", sources=["S-1", "S-2"], quotes={"S-1": "Only one quote."})],
            sources,
            as_of="2026-12-15",
        )
    assert exc_quote.value.code == "malformed"
    assert "S-2" in exc_quote.value.message

    # Reject unreferenced extra quote key
    with pytest.raises(synth_research.SynthResearchError) as exc_extra_q:
        synth_research.validate_candidate_ledger(
            [
                _claim(
                    "C-1", sources=["S-1"], quotes={"S-1": "Q1", "S-2": "Unreferenced"}
                )
            ],
            sources,
            as_of="2026-12-15",
        )
    assert exc_extra_q.value.code == "malformed"

    # Reject missing required claim fields (empty basis, bad type, bad confidence, bad impact)
    for bad_claim in (
        _claim("C-1", basis="   "),
        _claim("C-1", ctype="opinion"),
        _claim("C-1", confidence="certain"),
        _claim("C-1", impact="critical"),
        _claim("C-1", text=""),
    ):
        with pytest.raises(synth_research.SynthResearchError) as exc_c:
            synth_research.validate_candidate_ledger(
                [bad_claim], sources, as_of="2026-12-15"
            )
        assert exc_c.value.code == "malformed"

    # Reject invalid calendar dates and 'unknown' accessed date
    for bad_src in (
        _source("S-bad", published="2026-02-30"),
        _source("S-bad", accessed="unknown"),
        _source("S-bad", accessed="2026-13-01"),
        _source("S-bad", title=""),
        _source("S-bad", publisher=""),
    ):
        with pytest.raises(synth_research.SynthResearchError) as exc_d:
            synth_research.validate_candidate_ledger(
                [_claim("C-1", sources=["S-bad"])], [bad_src], as_of="2026-12-15"
            )
        assert exc_d.value.code == "malformed"

    # Reject unsafe locators: file://, javascript:, data:, ../ traversal, absolute path, no commit, control char
    unsafe_locators = [
        "file:///etc/passwd",
        "javascript:alert(1)",
        "data:text/plain;base64,SGVsbG8=",
        "../outside.py@abcdef12",
        "a/../b.py@abcdef12",
        "/etc/passwd@abcdef12",
        "agent_workflows/cli.py",  # missing commit
        "agent_workflows/cli.py@12345",  # commit < 7 hex chars
        "https://example.org/bad\x00path",
        "https:///missing-host",
    ]
    for bad_loc in unsafe_locators:
        with pytest.raises(synth_research.SynthResearchError) as exc_loc:
            synth_research.validate_source_locator(bad_loc)
        assert exc_loc.value.code == "malformed", f"expected malformed for {bad_loc!r}"


def test_origin_corroboration_canonicalization_and_claims_json_companion_schema(
    tmp_path: Path,
) -> None:
    """R-113 / AC-54 / AC-94: origin deduplication across secondary pages, direct+secondary URL
    pairs, 3 candidates citing one URL with no origin, repo locators, non-verified/contradicting
    exclusions, and atomic <C>/claims.json passing validate_companion_files."""
    # Case 1 (AC-54): two candidates cite the same primary origin via different secondary pages
    cand_a = {
        "sources": [
            _source(
                "S-A1",
                "https://blog-one.example.net/summary",
                origin="https://Primary.ORG:443/docs/./paper/?b=2&a=1#intro",
            ),
            _source(
                "S-A2",
                "https://Example.ORG/article/?z=9&y=8#top",
                origin=None,
            ),
            _source(
                "S-A3",
                "./docs//architecture.md@ABCDEF12",
                origin=None,
            ),
            _source(
                "S-A4",
                "https://counter.example.org/rebuttal",
                origin="https://counter.example.org/rebuttal",
            ),
            _source(
                "S-A5",
                "https://unverified.example.org/post",
                origin="https://unverified.example.org/post",
            ),
        ],
        "claims": [
            _claim("C-1", sources=["S-A1"], confidence="high"),
            _claim("C-2", sources=["S-A2"], confidence="medium"),
            _claim("C-3", sources=["S-A3"], confidence="high"),
            _claim(
                "C-4",
                sources=["S-A1", "S-A5"],
                contradicting_sources=["S-A4"],
                confidence="high",
            ),
        ],
    }
    # Candidate B cites direct primary URL (with differing case/port/slash/fragment) and same URL/repo
    cand_b = {
        "sources": [
            _source(
                "S-B1",
                "https://primary.org/docs/paper/?a=1&b=2",
                origin=None,
            ),
            _source(
                "S-B2",
                "https://example.org:443/article?y=8&z=9",
                origin=None,
            ),
            _source(
                "S-B3",
                "docs/architecture.md:abcdef12",
                origin=None,
            ),
        ],
        "claims": [
            _claim("C-1", sources=["S-B1"], confidence="high"),
            _claim("C-2", sources=["S-B2"], confidence="medium"),
            _claim("C-3", sources=["S-B3"], confidence="high"),
        ],
    }
    # Candidate C also cites the same article URL with no origin (AC-94: 3 candidates -> count 1)
    cand_c = {
        "sources": [
            _source(
                "S-C2",
                "https://EXAMPLE.ORG/article/#section-3?y=8&z=9".replace(
                    "#section-3?y=8&z=9", "?y=8&z=9#section-3"
                ),
                origin=None,
            ),
        ],
        "claims": [
            _claim("C-2", sources=["S-C2"], confidence="high"),
        ],
    }

    verdicts = {
        "S-A1": "verified",
        "S-B1": "verified",
        "S-A2": "verified",
        "S-B2": "verified",
        "S-C2": "verified",
        "S-A3": "verified",
        "S-B3": "verified",
        "S-A4": "verified",  # contradicting source: must NEVER increment corroboration
        "S-A5": "unsupported",  # non-verified source: must NEVER increment corroboration
    }

    merged = synth_research.merge_claims_ledger(
        {"opus": cand_a, "gem": cand_b, "sol": cand_c},
        as_of="2026-12-15",
        citation_verdicts=verdicts,
        run_id="run-20261219T120000Z-10001",
    )
    by_cid = {c["id"]: c for c in merged["claims"]}

    # C-1: secondary page with origin + direct primary URL -> corroboration count 1, lists both candidates
    assert by_cid["C-1"]["corroboration_count"] == 1
    assert set(by_cid["C-1"]["candidates"]) == {"opus", "gem"}
    assert {e["candidate"] for e in by_cid["C-1"]["supporting_sources"]} == {
        "opus",
        "gem",
    }

    # C-2: three candidates citing one normalized URL with no origin -> corroboration count 1
    assert by_cid["C-2"]["corroboration_count"] == 1
    assert set(by_cid["C-2"]["candidates"]) == {"opus", "gem", "sol"}

    # C-3: repo path+commit canonicalization -> corroboration count 1
    assert by_cid["C-3"]["corroboration_count"] == 1
    assert set(by_cid["C-3"]["candidates"]) == {"opus", "gem"}

    # C-4: 1 verified supporting origin + 1 unsupported supporting + 1 verified contradicting -> count 1
    assert by_cid["C-4"]["corroboration_count"] == 1
    assert len(by_cid["C-4"]["contradicting_sources"]) == 1
    assert by_cid["C-4"]["contradicting_sources"][0]["source_id"] == "S-A4"

    # Two distinct secondary pages pointing to same primary origin also count 1
    two_sec_merged = synth_research.merge_claims_ledger(
        {
            "opus": {
                "sources": [
                    _source(
                        "S-1",
                        "https://mirror1.example.com/a",
                        origin="https://primary.org/report",
                    )
                ],
                "claims": [_claim("C-sec", sources=["S-1"])],
            },
            "gem": {
                "sources": [
                    _source(
                        "S-2",
                        "https://mirror2.example.com/b",
                        origin="https://PRIMARY.ORG:443/report/#abstract",
                    )
                ],
                "claims": [_claim("C-sec", sources=["S-2"])],
            },
        },
        as_of="2026-12-15",
        citation_verdicts={"S-1": "verified", "S-2": "verified"},
    )
    c_sec = two_sec_merged["claims"][0]
    assert c_sec["corroboration_count"] == 1
    assert set(c_sec["candidates"]) == {"opus", "gem"}

    # Atomic persistence of <C>/claims.json passing synth_outcome.validate_companion_files
    comp = tmp_path / "brief.data"
    _seed_frozen_companion(comp, run_id="run-20261219T120000Z-10001", set_id="rescheck")
    written_path = synth_research.write_claims_ledger(comp, merged)
    assert written_path == comp / "claims.json"
    assert written_path.is_file()

    comp_res = synth_outcome.validate_companion_files(comp)
    assert comp_res.valid is True, f"companion diagnostics: {comp_res.diagnostics}"
    assert "claims.json" in comp_res.checked_files


# ==================================================================================================
# V-02: Citation-check selection, verdict validation, confidence caps (R-114..R-114f)
# ==================================================================================================


def test_citation_check_selection_verdict_validation_and_web_access_defaults() -> None:
    """R-114 / Section 7.5: quick selects high impact, thorough selects >= medium confidence,
    unselected and no-web-access URL sources default to not-checked, invalid verdicts fail."""
    sources = [
        _source("S-url-hi", "https://example.org/high"),
        _source("S-repo-hi", "agent_workflows/cli.py@1234567"),
        _source("S-url-med", "https://example.org/med"),
        _source("S-url-low", "https://example.org/low"),
    ]
    claims = [
        _claim(
            "C-hi", sources=["S-url-hi", "S-repo-hi"], confidence="low", impact="high"
        ),
        _claim("C-med", sources=["S-url-med"], confidence="medium", impact="normal"),
        _claim("C-low", sources=["S-url-low"], confidence="low", impact="normal"),
    ]

    # Quick mode with web access -> only C-hi sources selected
    quick_web = synth_research.select_citation_check_sources(
        claims, sources, mode="quick", has_web_access=True, phase="pre-reconciliation"
    )
    assert quick_web.selected_claim_ids == ("C-hi",)
    assert set(quick_web.sources_to_check) == {"S-url-hi", "S-repo-hi"}
    assert set(quick_web.unselected_sources) == {"S-url-med", "S-url-low"}
    assert quick_web.default_verdicts == {
        "S-url-med": "not-checked",
        "S-url-low": "not-checked",
    }

    # Quick mode WITHOUT web access -> URL source defaults to not-checked; repo source still checked
    quick_noweb = synth_research.select_citation_check_sources(
        claims, sources, mode="quick", has_web_access=False, phase="post-reconciliation"
    )
    assert quick_noweb.sources_to_check == ("S-repo-hi",)
    assert quick_noweb.skipped_url_sources == ("S-url-hi",)
    assert quick_noweb.default_verdicts["S-url-hi"] == "not-checked"
    assert quick_noweb.default_verdicts["S-url-med"] == "not-checked"
    assert quick_noweb.default_verdicts["S-url-low"] == "not-checked"

    # Thorough mode -> C-med selected (confidence medium); C-hi (low) and C-low (low) unselected
    thorough_web = synth_research.select_citation_check_sources(
        claims, sources, mode="thorough", has_web_access=True
    )
    assert thorough_web.selected_claim_ids == ("C-med",)
    assert thorough_web.sources_to_check == ("S-url-med",)
    assert thorough_web.default_verdicts["S-url-low"] == "not-checked"

    # Merge incoming verdicts preserves not-checked defaults
    merged_v = synth_research.merge_citation_verdicts(
        quick_noweb, {"S-repo-hi": "verified"}
    )
    assert merged_v == {
        "S-repo-hi": "verified",
        "S-url-hi": "not-checked",
        "S-url-med": "not-checked",
        "S-url-low": "not-checked",
    }

    # Unknown verdict string fails as malformed
    with pytest.raises(synth_research.SynthResearchError) as exc_bad_v:
        synth_research.validate_citation_verdicts({"S-repo-hi": "confirmed"})
    assert exc_bad_v.value.code == "malformed"

    # Unknown source ID fails as malformed when known_source_ids given
    with pytest.raises(synth_research.SynthResearchError) as exc_bad_sid:
        synth_research.validate_citation_verdicts(
            {"S-ghost": "verified"}, known_source_ids={"S-repo-hi"}
        )
    assert exc_bad_sid.value.code == "malformed"


def test_confidence_caps_contradictions_candidate_max_and_idempotency() -> None:
    """R-114a..R-114d / AC-54 / AC-55: unsupported-only high claim caps at low, verified
    contradicting source enters contradictions, candidate max caps confidence, finalize is idempotent."""
    cand_a = {
        "sources": [
            _source("S-1", "https://example.org/unsupported"),
            _source("S-2", "https://example.org/support"),
            _source("S-3", "https://example.org/contradict"),
            _source("S-4", "https://example.org/origin-two"),
        ],
        "claims": [
            _claim("C-unsup", sources=["S-1"], confidence="high"),
            _claim(
                "C-contra",
                sources=["S-2"],
                contradicting_sources=["S-3"],
                confidence="medium",
            ),
            _claim("C-capmax", sources=["S-2", "S-4"], confidence="medium"),
        ],
    }
    ledger = synth_research.merge_claims_ledger(
        {"opus": cand_a},
        as_of="2026-12-15",
    )
    # Simulate synthesis trying to raise C-capmax above candidate maximum ('medium') to 'high'
    for claim in ledger["claims"]:
        if claim["id"] == "C-capmax":
            claim["confidence"] = "high"

    verdicts = {
        "S-1": "unsupported",
        "S-2": "verified",
        "S-3": "verified",
        "S-4": "verified",
    }
    cand_max = {"C-unsup": "high", "C-contra": "medium", "C-capmax": "medium"}

    res1 = synth_research.enforce_confidence_caps(
        ledger,
        citation_verdicts=verdicts,
        candidate_max_confidence=cand_max,
    )
    assert res1.dispatches_added == 0
    claims1 = {c["id"]: c for c in res1.claims_ledger["claims"]}
    assert claims1["C-unsup"]["confidence"] == "low"  # R-114a / AC-55
    assert claims1["C-contra"]["confidence"] == "medium"
    assert claims1["C-capmax"]["confidence"] == "medium"  # R-114c / AC-54
    assert claims1["C-capmax"]["corroboration_count"] == 2
    assert len(res1.contradictions) == 1  # R-114b / AC-54
    assert res1.contradictions[0]["claim_id"] == "C-contra"

    # R-114d: finalize re-application is strictly idempotent with zero extra dispatches
    res2 = synth_research.reapply_confidence_caps_at_finalize(
        res1.claims_ledger,
        citation_verdicts=verdicts,
        candidate_max_confidence=cand_max,
    )
    assert res2.dispatches_added == 0
    assert res2.claims_ledger == res1.claims_ledger
    assert res2.contradictions == res1.contradictions
    assert res2.capped_claims == res1.capped_claims


def test_post_citation_check_synth_refine_caps_text_and_source_diffs() -> None:
    """R-114e / R-114f / AC-80: post-check confidence raise and synthesis-introduced claim both
    cap at low and enter capped_claims; text edit invalidates all sources; adding a new source
    to an unchanged claim preserving a verified source keeps the claim uncapped."""
    base_ledger = synth_research.merge_claims_ledger(
        {
            "opus": {
                "sources": [
                    _source("S-1", "https://example.org/unverified-low"),
                    _source("S-2", "https://example.org/verified-text"),
                    _source("S-3", "https://example.org/verified-keep"),
                ],
                "claims": [
                    _claim(
                        "C-raise", sources=["S-1"], confidence="low", impact="normal"
                    ),
                    _claim(
                        "C-textedit", sources=["S-2"], confidence="high", impact="high"
                    ),
                    _claim(
                        "C-addsrc", sources=["S-3"], confidence="high", impact="high"
                    ),
                ],
            }
        },
        as_of="2026-12-15",
    )
    checked_verdicts = {
        "S-1": "not-checked",
        "S-2": "verified",
        "S-3": "verified",
    }
    snapshot = synth_research.capture_last_checked_snapshot(
        base_ledger, checked_verdicts
    )
    cand_max = {"C-raise": "low", "C-textedit": "high", "C-addsrc": "high"}

    # Simulate post-citation-check synth-refine edits:
    edited = copy.deepcopy(base_ledger)
    edited["last_checked_snapshot"] = snapshot
    edited["sources"].extend(
        [
            _source("S-new-claim", "https://example.org/new-claim-src"),
            _source("S-extra", "https://example.org/extra-unverified"),
        ]
    )
    for claim in edited["claims"]:
        if claim["id"] == "C-raise":
            # Raise claim confidence from low to high after citation check
            claim["confidence"] = "high"
        elif claim["id"] == "C-textedit":
            # Modify claim text -> all sources become not-checked -> capped at low
            claim["text"] = "Modified factual statement after citation check."
        elif claim["id"] == "C-addsrc":
            # Keep text unchanged, add a new source while S-3 remains verified
            claim["sources"].append("S-extra")
            claim["supporting_sources"].append(
                {
                    "source_id": "S-extra",
                    "candidate": "opus",
                    "canonical_locator": "https://example.org/extra-unverified",
                    "canonical_origin": "https://example.org/extra-unverified",
                    "verdict": "verified",  # even if falsely claimed verified, must be not-checked
                }
            )
            claim["quotes"]["S-extra"] = "Extra quote."

    # Add a brand-new claim with a new source and NO candidate of origin (AC-80)
    edited["claims"].append(
        {
            "id": "C-synth-new",
            "text": "New claim added during synth-refine without candidate origin.",
            "type": "fact",
            "sources": ["S-new-claim"],
            "supporting_sources": [
                {
                    "source_id": "S-new-claim",
                    "candidate": None,
                    "canonical_locator": "https://example.org/new-claim-src",
                    "canonical_origin": "https://example.org/new-claim-src",
                    "verdict": None,
                }
            ],
            "contradicting_sources": [],
            "candidates": [],
            "quotes": {"S-new-claim": "New quote."},
            "confidence": "high",
            "basis": "Added in synth-refine.",
            "impact": "high",
        }
    )

    cap_res = synth_research.enforce_confidence_caps(
        edited,
        citation_verdicts=checked_verdicts,
        candidate_max_confidence=cand_max,
        last_checked_snapshot=snapshot,
    )
    assert cap_res.dispatches_added == 0

    claims_out = {c["id"]: c for c in cap_res.claims_ledger["claims"]}
    capped_ids = {c["claim_id"] for c in cap_res.capped_claims}

    # C-raise: capped back to low and listed in capped_claims (AC-80)
    assert claims_out["C-raise"]["confidence"] == "low"
    assert "C-raise" in capped_ids

    # C-synth-new: capped to low, tagged introduced-by: synthesis, listed in capped_claims (AC-80)
    assert claims_out["C-synth-new"]["confidence"] == "low"
    assert claims_out["C-synth-new"]["introduced-by"] == "synthesis"
    assert claims_out["C-synth-new"]["introduced_by"] == "synthesis"
    assert "C-synth-new" in capped_ids

    # C-textedit: text changed -> all sources marked not-checked, corroboration 0, capped to low
    assert claims_out["C-textedit"]["confidence"] == "low"
    assert claims_out["C-textedit"]["corroboration_count"] == 0
    assert all(
        s["verdict"] == "not-checked"
        for s in claims_out["C-textedit"]["supporting_sources"]
    )
    assert "C-textedit" in capped_ids

    # C-addsrc: unchanged text + existing verified S-3 -> stays high, S-extra is not-checked,
    # corroboration stays 1, NOT capped
    assert claims_out["C-addsrc"]["confidence"] == "high"
    assert claims_out["C-addsrc"]["corroboration_count"] == 1
    sup_by_id = {
        s["source_id"]: s for s in claims_out["C-addsrc"]["supporting_sources"]
    }
    assert sup_by_id["S-3"]["verdict"] == "verified"
    assert sup_by_id["S-extra"]["verdict"] == "not-checked"
    assert "C-addsrc" not in capped_ids

    # Re-applying at finalize is idempotent and retains C-raise, C-synth-new, C-textedit in capped_claims
    reapplied = synth_research.reapply_confidence_caps_at_finalize(
        cap_res.claims_ledger,
        citation_verdicts=checked_verdicts,
        candidate_max_confidence=cand_max,
        last_checked_snapshot=snapshot,
    )
    assert reapplied.dispatches_added == 0
    assert reapplied.claims_ledger == cap_res.claims_ledger
    assert {c["claim_id"] for c in reapplied.capped_claims} == capped_ids

    # Rendered ## Contradictions and open evidence lists both C-raise and C-synth-new
    section_md = synth_research.format_contradictions_and_open_evidence_section(
        reapplied.claims_ledger
    )
    assert "C-raise" in section_md
    assert "C-synth-new" in section_md
    assert "introduced-by: synthesis" in section_md

    # Synthesis-origin claim (no candidate of origin) is capped at low EVEN with a verified source
    synth_only_ledger = {
        "synth_schema": 1,
        "as_of": "2026-12-15",
        "sources": [_source("S-v", "https://example.org/verified", verdict="verified")],
        "claims": [
            {
                "id": "C-orig-synth",
                "text": "Claim introduced directly in synthesis without candidate origin.",
                "type": "inference",
                "sources": ["S-v"],
                "supporting_sources": [
                    {
                        "source_id": "S-v",
                        "candidate": None,
                        "canonical_locator": "https://example.org/verified",
                        "canonical_origin": "https://example.org/verified",
                        "verdict": "verified",
                    }
                ],
                "contradicting_sources": [],
                "candidates": [],
                "quotes": {"S-v": "Quote."},
                "confidence": "high",
                "basis": "Synthesizer inference.",
                "impact": "high",
            }
        ],
    }
    synth_cap = synth_research.enforce_confidence_caps(
        synth_only_ledger, citation_verdicts={"S-v": "verified"}
    )
    c_so = synth_cap.claims_ledger["claims"][0]
    assert c_so["confidence"] == "low"
    assert c_so["introduced-by"] == "synthesis"
    assert any(c["claim_id"] == "C-orig-synth" for c in synth_cap.capped_claims)

    # Combined deterministic working-document check combines R-114d..f, R-115, and R-117a
    det_report = (
        "# Report\n\n"
        "## Facts\n\nFact [S-v].\n\n"
        "## Inferences\n\nInf.\n\n"
        "## Recommendations\n\nRec.\n\n"
        + synth_research.format_contradictions_and_open_evidence_section(
            synth_cap.claims_ledger
        )
    )
    det_res = synth_research.check_research_working_deterministic(
        det_report,
        synth_cap.claims_ledger,
        frozen_obligations=["B-1"],
        investigated_questions={"B-1": ["opus"]},
    )
    assert det_res["valid"] is True
    assert det_res["defects"] == []


# ==================================================================================================
# V-03: Report structure (R-115), completeness (R-117a), and findings staging (R-74, R-97, R-118)
# ==================================================================================================


@pytest.mark.core
def test_research_report_structure_validation_r115() -> None:
    """R-115 / AC-56: accepts separated facts/inferences/recommendations, strict 'none' rule,
    and explicit unverified/capped listings; rejects missing sections, false 'none', or omissions."""
    # Clean ledger with zero contradictions, zero capped claims, all sources verified
    clean_ledger = {
        "synth_schema": 1,
        "claims": [],
        "sources": [
            _source("S-1", "https://example.org/v1", verdict="verified"),
        ],
        "contradictions": [],
        "capped_claims": [],
    }
    clean_report = (
        "# Research Report\n\n"
        "## Facts\n\n- Fact A [S-1].\n\n"
        "## Inferences\n\n- Inference B.\n\n"
        "## Recommendations\n\n- Recommendation C.\n\n"
        "## Contradictions and open evidence\n\nnone\n"
    )
    ok = synth_research.validate_research_report_structure(clean_report, clean_ledger)
    assert ok.valid is True
    assert ok.defects == ()

    # Ledger with contradiction, R-114e capped claim, and inaccessible/unsupported/not-checked sources
    open_ledger = {
        "synth_schema": 1,
        "claims": [],
        "sources": [
            _source("S-1", "https://example.org/verified", verdict="verified"),
            _source("S-2", "https://example.org/inaccessible", verdict="inaccessible"),
            _source("S-3", "https://example.org/unsupported", verdict="unsupported"),
            _source("S-4", "https://example.org/not-checked", verdict="not-checked"),
        ],
        "contradictions": [
            {"claim_id": "C-contra", "text": "Conflicting measurement."}
        ],
        "capped_claims": [
            {
                "claim_id": "C-cap",
                "confidence": "low",
                "reasons": ["introduced-by: synthesis"],
            }
        ],
    }

    # False 'none' when contradictions/capped claims exist fails, plus omitted sources fail
    false_none = synth_research.validate_research_report_structure(
        clean_report, open_ledger
    )
    assert false_none.valid is False
    codes = {d.code for d in false_none.defects}
    assert "false-none-contradictions" in codes
    assert "missing-contradiction-claim" in codes
    assert "missing-capped-claim" in codes
    assert "missing-unverified-source" in codes
    assert set(false_none.missing_sources) == {"S-2", "S-3", "S-4"}

    # Complete report listing all contradictions, capped claims, and unverified sources passes
    full_report = (
        "# Research Report\n\n"
        "## Facts\n\n- Fact A [S-1].\n\n"
        "## Inferences\n\n- Inference B.\n\n"
        "## Recommendations\n\n- Recommendation C.\n\n"
        + synth_research.format_contradictions_and_open_evidence_section(open_ledger)
    )
    full_ok = synth_research.validate_research_report_structure(
        full_report, open_ledger
    )
    assert full_ok.valid is True, f"unexpected defects: {full_ok.defects}"

    # Combined heading '## Facts and Inferences' fails separation check
    merged_heading_report = (
        "# Research Report\n\n"
        "## Facts and Inferences\n\nCombined.\n\n"
        "## Recommendations\n\nRec.\n\n"
        "## Contradictions and open evidence\n\nnone\n"
    )
    sep_fail = synth_research.validate_research_report_structure(
        merged_heading_report, clean_ledger
    )
    assert sep_fail.valid is False
    sep_codes = {d.code for d in sep_fail.defects}
    assert "missing-facts-section" in sep_codes
    assert "missing-inferences-section" in sep_codes

    # Missing contradictions section fails
    no_contra = (
        "# Research Report\n\n"
        "## Facts\n\nF.\n\n## Inferences\n\nI.\n\n## Recommendations\n\nR.\n"
    )
    nc_res = synth_research.validate_research_report_structure(no_contra, clean_ledger)
    assert nc_res.valid is False
    assert any(d.code == "missing-contradictions-section" for d in nc_res.defects)


def test_question_completeness_r117a_verified_inconclusive_and_uninvestigated() -> None:
    """R-117a / AC-94: verified evidence-backed 'cannot be decided' answer is complete;
    unsupported inconclusive answer or uninvestigated question yields limitations_required."""
    obligations = ["B-1", "B-2"]
    ledger = {
        "synth_schema": 1,
        "sources": [
            _source("S-ver", "https://example.org/verified", verdict="verified"),
            _source(
                "S-unsup", "https://example.org/unsupported", verdict="unsupported"
            ),
        ],
        "claims": [
            {
                "id": "C-inc-ok",
                "text": "Available measurements are tied within noise; question cannot be decided.",
                "supporting_sources": [{"source_id": "S-ver", "verdict": "verified"}],
                "sources": ["S-ver"],
                "question_id": "B-2",
            },
            {
                "id": "C-inc-bad",
                "text": "Cannot be decided based on unverified blog.",
                "supporting_sources": [
                    {"source_id": "S-unsup", "verdict": "unsupported"}
                ],
                "sources": ["S-unsup"],
            },
        ],
    }

    # Verified inconclusive answer for B-2 + answered B-1 -> complete, zero limitations
    res_ok = synth_research.check_question_completeness(
        obligations,
        {"B-1": ["opus"], "B-2": ["gem"]},
        answers={
            "B-1": {"status": "answered", "text": "Decided yes."},
            "B-2": {
                "status": "inconclusive",
                "text": "Cannot be decided from available evidence.",
                "claim_ids": ["C-inc-ok"],
            },
        },
        claims_ledger=ledger,
    )
    assert res_ok.complete is True
    assert res_ok.limitations_required is False
    assert res_ok.inconclusive_verified_questions == ("B-2",)
    assert res_ok.unanswered_questions == ()

    # Unsupported inconclusive answer (zero verified sources) -> incomplete, limitations_required
    res_bad_inc = synth_research.check_question_completeness(
        obligations,
        {"B-1": ["opus"], "B-2": ["gem"]},
        answers={
            "B-1": {"status": "answered"},
            "B-2": {
                "status": "inconclusive",
                "text": "Cannot be decided.",
                "claim_ids": ["C-inc-bad"],
            },
        },
        claims_ledger=ledger,
    )
    assert res_bad_inc.complete is False
    assert res_bad_inc.limitations_required is True
    assert res_bad_inc.unsupported_inconclusive_questions == ("B-2",)
    assert "B-2" in res_bad_inc.unanswered_questions

    # Dropped --partition split participant leaves B-2 uninvestigated -> limitations_required
    res_uninv = synth_research.check_question_completeness(
        obligations,
        {"B-1": ["opus"], "B-2": []},
        answers={"B-1": {"status": "answered"}},
        claims_ledger=ledger,
    )
    assert res_uninv.complete is False
    assert res_uninv.limitations_required is True
    assert res_uninv.uninvestigated_questions == ("B-2",)
    assert "B-2" in res_uninv.unanswered_questions


def test_stage_research_findings_d177_facets_working_md_and_pipeline_positions(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """R-74 / R-97 / R-118 / AC-56c / AC-56d: multi-contributor uses .reconciliation.findings.md,
    N == 1 and single-survivor use author D177 facets (never .reconciliation.), live body sits
    in <C>/working.md with r00 in <C>/revisions/, and derive_pipeline_positions reports partial."""
    repo = _init_repo(tmp_path, monkeypatch)
    rroot = repo / ".aw" / "records" / "research"

    # 1. N >= 2 synthesize path (.reconciliation.findings.md, no ACE facet)
    run_id_m, run_dir_m = synth_state.create_run_dir(
        repo, set_id="resmulti", kind="research", state="running"
    )
    brief_m = synth_state.publish_research_record(
        repo,
        run_dir_m,
        set_id="resmulti",
        kind="research-prompt",
        slug="multi-brief",
        summary="Multi-participant research brief",
        body="# Research Brief\n\n## Questions\n- B-1: Is approach X viable?\n",
        run_role="brief",
        run_kind="research",
    )
    comp_m = brief_m.companion_dir
    assert comp_m is not None

    # Publish an active candidate so the Set represents a live N >= 2 run
    synth_state.publish_research_record(
        repo,
        run_dir_m,
        set_id="resmulti",
        kind="source-draft",
        slug="multi-cand",
        summary="Candidate A",
        body="# Candidate A\n\n## Facts\n- Fact A.\n",
        run_role="candidate",
        run_kind="research",
        participant="opus",
        ace="opencode",
        model="opus55high",
        companion_dir=comp_m,
    )

    # Multi-contributor findings refuses ACE facet
    with pytest.raises(synth_research.SynthResearchError) as exc_ace:
        synth_research.stage_research_findings(
            repo,
            run_dir_m,
            set_id="resmulti",
            slug="multi-findings",
            summary="Multi findings",
            body="# Findings\n\nBody.\n",
            companion_dir=comp_m,
            stage="synthesize",
            participant_count=2,
            ace="opencode",
        )
    assert exc_ace.value.code == "invalid-facet"

    findings_m = synth_research.stage_research_findings(
        repo,
        run_dir_m,
        set_id="resmulti",
        slug="multi-findings",
        summary="Synthesized findings",
        body="# Working Findings\n\n## Facts\n- Verified fact 1.\n",
        companion_dir=comp_m,
        stage="synthesize",
        participant_count=2,
        assurance="thorough",
    )
    assert findings_m.path.name.endswith(".reconciliation.findings.md")
    assert ".opencode." not in findings_m.path.name
    assert findings_m.deferred_body is True
    assert "Verified fact 1." not in findings_m.path.read_text(encoding="utf-8")
    assert "status: active" in findings_m.path.read_text(encoding="utf-8")
    assert (comp_m / "working.md").is_file()
    assert "Verified fact 1." in (comp_m / "working.md").read_text(encoding="utf-8")
    assert (comp_m / "revisions" / f"{findings_m.id6}-r00.md").is_file()

    # Revision update keeps tracked .findings.md front-matter-only and updates <C>/working.md + r01
    rev1 = synth_research.update_research_findings_revision(
        repo,
        run_dir_m,
        id6=findings_m.id6,
        new_body="# Working Findings\n\n## Facts\n- Revised fact 2.\n",
        companion_dir=comp_m,
    )
    assert rev1.revision == 1
    assert rev1.deferred_body is True
    assert "Revised fact 2." not in findings_m.path.read_text(encoding="utf-8")
    assert "Revised fact 2." in (comp_m / "working.md").read_text(encoding="utf-8")
    assert (comp_m / "revisions" / f"{findings_m.id6}-r01.md").is_file()

    # derive_pipeline_positions reports 'partial' while live
    entries_m, _ = research_index._scan_docs(rroot, repo_root=repo)
    assert (
        research_index.derive_pipeline_positions(entries_m).get("resmulti") == "partial"
    )

    # Verify zero drift in research_index.check_drift across staged multi-contributor records
    drifts = research_index.check_drift(repo, rroot)
    assert drifts == [], f"unexpected research_index drift: {drifts}"


def test_stage_research_findings_solo_generate_d177_facets(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """R-74 / R-97 / R-118 / AC-56c / AC-56d: N == 1 generate uses author ACE+model facets,
    never .reconciliation., stages body in <C>/working.md, and yields 'partial'."""
    repo = _init_repo(tmp_path, monkeypatch)
    rroot = repo / ".aw" / "records" / "research"

    _run_id_1, run_dir_1 = synth_state.create_run_dir(
        repo, set_id="ressolo", kind="research", state="running"
    )
    brief_1 = synth_state.publish_research_record(
        repo,
        run_dir_1,
        set_id="ressolo",
        kind="research-prompt",
        slug="solo-brief",
        summary="Solo research brief",
        body="# Research Brief\n\n## Questions\n- B-1: Question?\n",
        run_role="brief",
        run_kind="research",
    )
    comp_1 = brief_1.companion_dir
    assert comp_1 is not None

    with pytest.raises(synth_research.SynthResearchError) as exc_rec:
        synth_research.stage_research_findings(
            repo,
            run_dir_1,
            set_id="ressolo",
            slug="solo-findings",
            summary="Bad solo",
            body="# Solo\n\nFact.\n",
            companion_dir=comp_1,
            stage="generate",
            participant_count=1,
            model="reconciliation",
        )
    assert exc_rec.value.code == "invalid-facet"

    findings_1 = synth_research.stage_research_findings(
        repo,
        run_dir_1,
        set_id="ressolo",
        slug="solo-findings",
        summary="Solo findings with ACE+model",
        body="# Solo Findings\n\nSolo fact.\n",
        companion_dir=comp_1,
        stage="generate",
        participant_count=1,
        participant="opus",
        ace="opencode",
        model="opus55high",
        assurance="quick",
    )
    assert findings_1.path.name.endswith(".opencode.opus55high.findings.md")
    assert ".reconciliation." not in findings_1.path.name
    assert findings_1.deferred_body is True
    assert "Solo fact." not in findings_1.path.read_text(encoding="utf-8")
    assert "Solo fact." in (comp_1 / "working.md").read_text(encoding="utf-8")
    assert (comp_1 / "revisions" / f"{findings_1.id6}-r00.md").is_file()

    synth_state.publish_research_record(
        repo,
        run_dir_1,
        set_id="ressolo",
        kind="assessment",
        slug="solo-review",
        summary="Solo review assessment",
        body="# Assessment\n\nNo material findings.\n",
        run_role="assessment",
        run_kind="research",
        participant="opus",
        ace="opencode",
        model="opus55high",
        assessment_subject=findings_1.id6,
        companion_dir=comp_1,
    )
    entries, _ = research_index._scan_docs(rroot, repo_root=repo)
    assert research_index.derive_pipeline_positions(entries).get("ressolo") == "partial"
    assert research_index.check_drift(repo, rroot) == []


def test_stage_research_findings_single_survivor_model_only_and_unattributed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """R-74 / R-61 / AC-56c: single-survivor fallback emits model-only (unknown ACE) or
    unattributed (unknown identity) facets, never .reconciliation., and yields 'partial'."""
    repo = _init_repo(tmp_path, monkeypatch)
    rroot = repo / ".aw" / "records" / "research"

    _run_id_s1, run_dir_s1 = synth_state.create_run_dir(
        repo, set_id="ressurv1", kind="research", state="running"
    )
    brief_s1 = synth_state.publish_research_record(
        repo,
        run_dir_s1,
        set_id="ressurv1",
        kind="research-prompt",
        slug="surv1-brief",
        summary="Surv1 brief",
        body="# Brief\n\n## Questions\n- B-1: Q?\n",
        run_role="brief",
        run_kind="research",
    )
    comp_s1 = brief_s1.companion_dir
    assert comp_s1 is not None
    synth_state.publish_research_record(
        repo,
        run_dir_s1,
        set_id="ressurv1",
        kind="source-draft",
        slug="surv1-cand",
        summary="Sole survivor",
        body="# Survivor\n\nBody.\n",
        run_role="candidate",
        run_kind="research",
        participant="gem",
        model="opus55high",
        companion_dir=comp_s1,
    )
    findings_model_only = synth_research.stage_research_findings(
        repo,
        run_dir_s1,
        set_id="ressurv1",
        slug="surv1-findings",
        summary="Model-only findings",
        body="# Model-only Findings\n\nContent.\n",
        companion_dir=comp_s1,
        stage="single-survivor",
        participant_count=3,
        participant="gem",
        ace=None,
        model="opus55high",
    )
    assert findings_model_only.path.name.endswith(".opus55high.findings.md")
    assert ".reconciliation." not in findings_model_only.path.name
    parsed_mo, err_mo = research_contract.parse_name(
        findings_model_only.path.name, repo_root=repo
    )
    assert err_mo is None and parsed_mo is not None
    assert parsed_mo.ace is None and parsed_mo.model == "opus55high"

    # Unattributed single-survivor (unknown identity -> no facets, never .reconciliation.)
    findings_unattr = synth_research.stage_research_findings(
        repo,
        run_dir_s1,
        set_id="ressurv1",
        slug="surv2-findings",
        summary="Unattributed findings",
        body="# Unattributed Findings\n\nContent.\n",
        companion_dir=comp_s1,
        stage="single-survivor",
        participant_count=2,
        ace=None,
        model=None,
    )
    assert findings_unattr.path.name.endswith("-surv2-findings.findings.md")
    assert ".reconciliation." not in findings_unattr.path.name
    parsed_u, err_u = research_contract.parse_name(
        findings_unattr.path.name, repo_root=repo
    )
    assert err_u is None and parsed_u is not None
    assert parsed_u.ace is None and parsed_u.model is None

    entries, _ = research_index._scan_docs(rroot, repo_root=repo)
    assert (
        research_index.derive_pipeline_positions(entries).get("ressurv1") == "partial"
    )
    assert research_index.check_drift(repo, rroot) == []


def test_verifier_edge_cases_quote_invalidation_origin_collision_and_unknown_verified_id() -> (
    None
):
    """Verify hardening fixes:
    1) post-check quote edit on unchanged claim text invalidates top-level source verdict and
       renders in format_contradictions_and_open_evidence_section (passing R-115 validation);
    2) source verified on one claim and invalidated on another still renders in open evidence;
    3) same source ID with same locator but differing explicit origins namespaces cleanly;
    4) nonexistent verified_source_ids are not trusted when claims_ledger is provided."""
    # 1 & 2: shared verified source S-shared across C-keep and C-edit, plus quote-edited S-quote
    base = synth_research.merge_claims_ledger(
        {
            "opus": {
                "sources": [
                    _source("S-shared", "https://example.org/shared"),
                    _source("S-quote", "https://example.org/quote-src"),
                ],
                "claims": [
                    _claim("C-keep", sources=["S-shared"], confidence="high"),
                    _claim("C-edit", sources=["S-shared"], confidence="high"),
                    _claim("C-qedit", sources=["S-quote"], confidence="high"),
                ],
            }
        },
        as_of="2026-12-15",
    )
    verdicts = {"S-shared": "verified", "S-quote": "verified"}
    snap = synth_research.capture_last_checked_snapshot(base, verdicts)

    edited = copy.deepcopy(base)
    edited["last_checked_snapshot"] = snap
    for claim in edited["claims"]:
        if claim["id"] == "C-edit":
            claim["text"] = "Edited claim text invalidating S-shared on C-edit only."
        elif claim["id"] == "C-qedit":
            claim["quotes"]["S-quote"] = "Modified quote after citation check."

    cap = synth_research.enforce_confidence_caps(
        edited, citation_verdicts=verdicts, last_checked_snapshot=snap
    )
    src_by_id = {s["id"]: s for s in cap.claims_ledger["sources"]}
    assert src_by_id["S-quote"]["verdict"] == "not-checked"
    assert src_by_id["S-shared"]["verdict"] == "verified"

    report = (
        "# Report\n\n"
        "## Facts\n\n- Kept fact [S-shared].\n\n"
        "## Inferences\n\n- Inf.\n\n"
        "## Recommendations\n\n- Rec.\n\n"
        + synth_research.format_contradictions_and_open_evidence_section(
            cap.claims_ledger
        )
    )
    struct = synth_research.validate_research_report_structure(
        report, cap.claims_ledger
    )
    assert struct.valid is True, f"unexpected defects: {struct.defects}"

    # 3: same source ID + same locator with different origins preserves both origins
    merged_diff_origin = synth_research.merge_claims_ledger(
        {
            "opus": {
                "sources": [
                    _source("S-1", "https://mirror.example.org/page", origin=None)
                ],
                "claims": [_claim("C-1", sources=["S-1"])],
            },
            "gem": {
                "sources": [
                    _source(
                        "S-1",
                        "https://mirror.example.org/page",
                        origin="https://primary.example.org/original",
                    )
                ],
                "claims": [_claim("C-1", sources=["S-1"])],
            },
        },
        as_of="2026-12-15",
        citation_verdicts={"opus:S-1": "verified", "gem:S-1": "verified"},
    )
    assert {s["id"] for s in merged_diff_origin["sources"]} == {"opus:S-1", "gem:S-1"}
    assert merged_diff_origin["claims"][0]["corroboration_count"] == 2

    # 4: nonexistent verified_source_ids rejected when claims_ledger is supplied
    comp = synth_research.check_question_completeness(
        ["B-1"],
        {"B-1": ["opus"]},
        answers={
            "B-1": {
                "status": "inconclusive",
                "text": "Cannot be decided.",
                "verified_source_ids": ["S-does-not-exist"],
            }
        },
        claims_ledger={"synth_schema": 1, "sources": [], "claims": []},
    )
    assert comp.complete is False
    assert comp.unsupported_inconclusive_questions == ("B-1",)
