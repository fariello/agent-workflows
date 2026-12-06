---
id: 47pen-moc94
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/47pen-moc94.jsonl; use `aw show 47pen-moc94`; agents read .aw/AGENT_QUICKSTART.md -->
ROOT CAUSE, already located by spec 52put-kuc22's review and re-verified here: cli._find_type_records's 'All other types' branch never consults explicit_flags.status, unlike the 'plans' and 'research' branches which each call a query(...) helper. So the defect affects SEVEN record types, not just specs.

WHY THIS IS A BUG AND NOT A CHORE (per the AGENTS.md perceptibility test): the output is WRONG, not merely slow. An operator or agent asking 'which specs await review' gets every spec in the repository at exit 0, with no signal that the filter did nothing, which is a user-perceptible incorrect answer.

WHY IT IS FILED NOW: it has been recorded in spec 52put-kuc22's honest-limits section since 2026-09-13 with the explicit note that it 'is not tracked by any backlog item, which is itself a gap'. Executed plan 27xuw-yag50 deliberately AVOIDED the filter rather than fixing it (its D4, the fix being outside its scope) and used check_engine._iter_spec_records instead; plan 88yeq-jaq70 likewise routed around it via runner_shared.discover_specs. Two plans have now navigated around this defect, so it is filed rather than worked around a third time.

NOTE THE POPULATION FIGURE IN THE SPEC IS ALREADY STALE and should not be trusted: it recorded 32 specs, then 33; re-derive at fix time rather than citing a count.

WHERE: agent_workflows/cli.py, _find_type_records, the 'All other types' branch.

## Summary

aw find specs --status silently ignores its filter, affecting seven record types
