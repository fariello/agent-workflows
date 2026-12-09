---
id: 84con-guv78
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/84con-guv78.jsonl; use `aw show 84con-guv78`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Problem

In `agent_workflows/ipd_lint.py`, `_FENCE_RE` matches only three backticks or three tildes (`^(\s*)(```|~~~)`). When an Implementation Plan Document (IPD) wraps a pasted Markdown diff inside a standard CommonMark four-backtick fence (for example four backticks around a diff that contains a three-backtick line), the fence parser treats both the four-backtick opener and the inner three-backtick line as identical three-backtick markers. The parser closes the fence early on the inner line and then reopens a fence on the actual closing four-backtick line, hiding all following `V-*` validation items and `##` headings from `aw ipd lint`.

## Expected outcome

The fence parser in `agent_workflows/ipd_lint.py` tracks the fence character (backtick or tilde) and fence run length. A fenced block closes only on a line whose leading fence uses the same character with a run length greater than or equal to the opening fence length and no trailing info string. Behavioral tests verify that a four-backtick fenced diff containing a three-backtick line parses cleanly without hiding subsequent `V-*` items or `##` headings.

## Observed during

Execution of IPD `86yuv-bon73`, when recording `git diff docs/artifact-lifecycles.md` (which contains a literal three-backtick line) in `V-02`. Using a tilde fence (`~~~diff` ... `~~~`) avoids the bug as a workaround.
