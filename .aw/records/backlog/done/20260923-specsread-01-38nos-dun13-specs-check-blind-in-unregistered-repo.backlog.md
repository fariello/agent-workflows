---
id: 38nos-dun13
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/38nos-dun13.jsonl; use `aw show 38nos-dun13`; agents read .aw/AGENT_QUICKSTART.md -->
MEASURED 2026-09-23 while executing IPD `46vec-hon61`, in a throwaway git repo with NO `.aw/config/project.json` and ONE nonconforming spec at the FLAT root `.aw/records/specs/`: `aw specs check` printed `all specs conform` with unpiped exit 0, `--json` reported `{'checked': 0, 'violations': 0}`, and `check_engine._iter_type_files` returned 1 on the same tree.

THIS IS A SECOND, INDEPENDENT DEFECT from the one `46vec-hon61` fixed, and it survives that fix. `46vec-hon61` made `specs._spec_files` recursive and ignored-path-aware, which cures a spec hidden by a SUBDIRECTORY. This one needs no subdirectory at all: the root itself is wrong. `_spec_files` resolves its roots through `record_producers.resolve_record_read_paths('specs', target_repo=...)`, and for an UNREGISTERED repo that returns a path under the machine's `AW_HOME` (observed: `<AW_HOME>/projects/<name>-<hash>/records/specs`) rather than the repo's own `.aw/records/specs`. So the reader walks a directory belonging to another project, finds nothing, and the verb reports conformance over zero files.

WHY IT MATTERS BEYOND THE FIXTURE: this is the same fail-in-the-dangerous-direction shape as `46vec-hon61`, where a clean verdict is indistinguishable from a genuinely clean tree, and it hits precisely the repos least likely to notice (a fresh clone, a target repo before `aw setup-repo`, any CI checkout that does not carry `.aw/config/`). It also silently weakened `46vec-hon61`'s OWN test fixtures until diagnosed: a fixture missing `project.json` returned 0 even WITH the recursive fix, which reads as the fix having failed.

THE CONTRAST POINTS AT THE FIX: `check_engine._type_dirs` adds the LITERAL `.aw/records/<type>` (plus the legacy `.agents/<type>`) alongside whatever the resolver returns, which is exactly why it is correct here. The specs reader should do the same, i.e. include the in-repo literal root unconditionally and keep de-duplicating by resolved path, rather than trusting the resolver alone.

DO NOT FIX THIS BY WIDENING `46vec-hon61`: that plan declares `agent_workflows/specs.py` for a READER-RECURSION change and its scope check explicitly forbids opportunistic additions. A cross-reader root-resolution fix needs its own before/after evidence on an unregistered fixture.

## Summary

aw specs check sees ZERO specs in an UNREGISTERED repo, even a flat one, and reports conformance
