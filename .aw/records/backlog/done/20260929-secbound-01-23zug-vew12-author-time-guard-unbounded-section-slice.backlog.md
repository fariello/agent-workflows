---
id: 23zug-vew12
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/23zug-vew12.jsonl; use `aw show 23zug-vew12`; agents read .aw/AGENT_QUICKSTART.md -->
## Summary

No author-time guard refuses a new marker-located unbounded section slice in tests, so the bounded extractor can be bypassed silently

## Why this is filed separately

Set `secbound` fixes the measured instances of this defect class. It does not stop a new one.

The class: a test locates a section by a marker and then takes everything after it, so it asserts
over text it was never written to judge. Measured at authoring HEAD `20d389df`, an AST census of
`tests/` found 44 marker-located section extractions, of which 8 take an unbounded tail and 12 take
a `split(MARKER)[0]` head whose fallback is the whole text. Two were provably wrong against real
producers (`tests/test_backlog.py` counted 4 history bullets where it asserts 2 when an item carries
a `## Suggested work` body; `tests/test_research_index.py` counts 3 where it asserts 2 the moment a
section is appended after `## Most recent`).

## Suggested work

- Add an author-time guard that refuses a NEW marker-located unbounded slice under `tests/`,
  modelled on `tests/test_carrier_scan_single_item_contract.py`, which is this repository's
  established shape for an AST guard shipped as a test (NamedTuple violation record, module
  docstring stating SCOPE and KNOWN HOLE, positive and negative fixtures over source strings).
- Sequence it AFTER `structpin` Order 02 (`27cuy-jam48`), which adds an AST guard over `tests/` for
  production-source reads. Two guards walking `tests/` should share a shape rather than race.
- Sequence it AFTER `secbound` Order 02 (`31get-ruc20`), or the guard is red on arrival against the
  sites that plan converts.

## The design problem to solve first

`x[start:]` is not by itself a defect: a legitimate tail slice looks identical. What makes it one is
that `start` came from a marker search (`.find`, `.index`, an `enumerate`/`startswith` walk) and no
upper bound was established. Detecting that needs the binding tracked from the search to the
subscript, which the authoring census did within a single function but not across functions. State
the bound in the guard's docstring rather than overclaiming, exactly as
`tests/test_carrier_scan_single_item_contract.py` records its own KNOWN HOLE.

## Sites that must NOT be flagged

- `tests/test_defect_report.py`'s `prompt[start:]` compares the tail EQUAL to
  `reporting_contract.contract_text()` to prove nothing follows the contract. The unboundedness IS
  the assertion. Plan `31get-ruc20` E-07 leaves a comment at the site saying so.
- The 9 `split(SEP)` sites whose separator is a field delimiter (`":"`, `"."`, `"="`, `"---"`).
  Those are field parses whose failure mode is an immediate `IndexError`, not a widened assertion.
