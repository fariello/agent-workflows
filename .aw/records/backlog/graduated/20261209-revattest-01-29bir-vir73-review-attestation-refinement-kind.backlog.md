---
id: 29bir-vir73
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/29bir-vir73.jsonl; use `aw show 29bir-vir73`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

In companion-records mode, `agent_workflows/runner_shared.py::_review_attestation_missing_in_tree` scans staged review files under `source/.aw/records/reviews/*.review.md` and tries to determine whether each review is a gate review or a refinement review. It calls `artifact_meta.read_text(rev_p.read_text(encoding='utf-8'), record_type='review')` inside a `try ... except Exception: r_kind = 'gate'` block and then inspects `getattr(r_state, 'review_kind', None) or 'gate'`.

Two defects cause `r_kind` to evaluate to `'gate'` for every review file:
1. `'review'` is not a supported `artifact_meta.read_text` record type (it raises `ValueError`), so the `except Exception` handler always sets `r_kind = 'gate'`.
2. `artifact_meta.State` has no `review_kind` attribute, so even without an exception `getattr(r_state, 'review_kind', None)` always returns `None`.

As a result, an uncommitted refinement review file staged in companion-records mode satisfies the gate review attestation check. Determine `review_kind` using `artifact_meta.review_kind_of_file(rev_p.name)` (matching `agent_workflows/review_findings.py::_attestation_review_kinds`) and add a regression test covering a staged refinement review file in companion-records mode.
