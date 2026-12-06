---
id: 12gaf-buw77
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/12gaf-buw77.jsonl; use `aw show 12gaf-buw77`; agents read .aw/AGENT_QUICKSTART.md -->
MEASURED at HEAD 1171f7b2, and PRE-EXISTING (not introduced by plan 28har-haj56; the same code is at HEAD, line 2734 there).

WHERE: agent_workflows/runner_shared.py, in the retry-reset path, the branch taken when there is NO lane:

    status_out = _run_git(repo, ["status", "--porcelain"])
    holds_work = bool(status_out.strip())

WHAT IS WRONG: _run_git returns a 3-tuple (returncode, stdout, stderr), not a string. tuple has no .strip(), so this raises AttributeError the moment the non-lane branch is reached; a type checker flags it as 'Cannot access attribute strip for class tuple[int, str, str]'. The lane branch just above it (holds_work = bool(lane['holds_work'])) is the one normally taken, which is presumably why this has survived.

CORRECT SHAPE: unpack it, e.g. rc, out, _err = _run_git(repo, ['status', '--porcelain']) then holds_work = rc == 0 and bool(out.strip()).

WHY IT MATTERS: the branch decides whether an interrupted item is reset to queued as if it never ran, i.e. whether work is discarded. A crash there is safer than a wrong answer, but neither is acceptable on a work-preservation path.

FOUND BY: plan 28har-haj56 (lanestrand-01) while adding the stranded-lane predicate to the same module; reported rather than fixed, since it is outside that plan's Scope-Paths intent and its own contract forbids opportunistic scope.

## Summary

runner_shared._reset_item_for_retry treats _run_git's 3-tuple as a string, so the non-lane holds_work branch is always truthy
