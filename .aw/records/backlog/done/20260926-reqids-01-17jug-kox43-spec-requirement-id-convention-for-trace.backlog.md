---
id: 17jug-kox43
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/17jug-kox43.jsonl; use `aw show 17jug-kox43`; agents read .aw/AGENT_QUICKSTART.md -->
WHY THIS EXISTS. Spec 76hik-sih74 4.8 declares SPEC-PLAN-TRACE: after the runner authors plans from an approved spec, verify every mandatory spec requirement maps to at least one E item and every acceptance criterion to at least one V item. Spec 52zoy-zeg35 OQ-02 (ruled 2026-09-16) put it in scope; its 2026-09-26 spec review found it cannot be built deterministically because specs carry no consistent machine-readable requirement id. Research 11juz-gor77 (2026-09-20) measured three incompatible forms across 36 specs (letter-prefixed ids, bare dotted paragraph numbers such as 52zoy-zeg35's own 1.1, and section headings) and recommended against a parser; the maintainer ruled on 2026-09-26 that the convention and parser should be decided as a SEPARATE spec rather than inside 52zoy-zeg35, with TRACE waiting on it.

WHAT GRADUATING THIS NEEDS. A spec that defines: the requirement-id convention for new specs, whether live specs are retrofitted (11juz-gor77 counts 6 live specs needing ids or reconciliation), the parser, and SPEC-PLAN-TRACE's severity. Honest limit to carry: a trace check proves a plan step CITES a requirement, not that it implements it. Related: backlog 11kiv-koz61 (plans omit the From-Spec edge), research 11juz-gor77, spec 52zoy-zeg35 OQ-02, spec 76hik-sih74 4.8.

## Summary

Specs have no machine-readable requirement-ID convention, so SPEC-PLAN-TRACE (every spec requirement covered by a plan E item, every acceptance criterion by a V item) cannot be built: specify a convention and parser
