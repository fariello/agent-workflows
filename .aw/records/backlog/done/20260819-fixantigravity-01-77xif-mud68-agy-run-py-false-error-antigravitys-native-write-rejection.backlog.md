---
id: 77xif-mud68
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/77xif-mud68.jsonl; use `aw show 77xif-mud68`; agents read .aw/AGENT_QUICKSTART.md -->
## Summary

agy_run.py reports a false ERROR when Gemini writes a repo file, because Antigravity rejects the write_to_file it attempts alongside the run_command that already succeeded, so a completed committed turn exits ERROR and agy status is untrustworthy as a success signal

## Detail (moved verbatim out of the Summary field 2026-09-03)

This item originally carried its whole description in the `- Summary:` field, at 748 characters
against the 300-character bound the contract sets for a descriptive field
(`attention_contract.MAX_DESCRIPTIVE_LEN`), which is why `aw backlog check` reported
`backlog.summary-unsafe`. The Summary is now a single bounded line and the ORIGINAL TEXT IS PRESERVED
HERE UNCHANGED, so shortening the field cost no information:

> agy_run.py false-ERROR: Antigravity's native write_to_file tool is sandboxed to its brain dir and
> rejects target-repo paths, so when Gemini creates a new repo file it (correctly) uses run_command but
> ALSO attempts write_to_file on the same path, which Antigravity rejects -> the turn ends status ERROR
> (exit 0) even though the work succeeded + committed. Fix: steer Gemini in the exec/audit prompt to
> write repo files via run_command ONLY (never write_to_file for target paths), or have agy_run.py treat
> a write_to_file-artifact-path rejection as non-fatal when the intended write already landed via
> run_command. Observed executing backlog-medhigh-260819 Orders 01 + 07 (both ERROR-but-complete). Makes
> agy status untrustworthy as a success signal.

The identical text also survives in this item's `created` history record, which is immutable and was
not touched.
