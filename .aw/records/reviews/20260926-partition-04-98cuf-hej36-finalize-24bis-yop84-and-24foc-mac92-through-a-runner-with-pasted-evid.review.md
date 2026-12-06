---
subject: 98cuf-hej36
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/98cuf-hej36.jsonl; use aw show 98cuf-hej36; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: plan 98cuf-hej36

## Round 1

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | -------- | ----- | ---- | -------- | ------- | ---------------- | -------- | ---------- |
| PR-001 | low | IN-SCOPE | Hygiene / Secrets | `98cuf-hej36` E-02; `.aw/records/plans/pending/...24bis-yop84...` | E-02 did not instruct the executor to sanitize machine-local home paths in pasted pytest output, risking `local-leaks` hook rejection during commit. | C:Low;U:Low;S:Low;F:Low;Overall:Low | fixed | E-02 updated to explicitly require sanitizing machine-local paths to `<worktree-root>`. |
| PR-002 | low | UNDER-SCOPE | Lifecycle / Execution | `98cuf-hej36` E-03; `agent_workflows/ipd_lifecycle.py:is_managed_lane` | In `.aw/worktrees/feat-partition`, `AW-LIFECYCLE-ROLE-001` gates hand-invoked begin/finalize unless driven by a runner, and `aw ipd finalize` requires a matching `aw ipd begin` receipt. | C:Low;U:Low;S:Low;F:Low;Overall:Low | fixed | E-03 updated to note runner-ownership constraints under `AW-LIFECYCLE-ROLE-001` and receipt precedence. |
| PR-003 | low | UNDER-SCOPE | Verification / Structure | `98cuf-hej36` V-02 required evidence | V-02 checked `grep -c '```'` showing "at least six fenced blocks", but each block contains opening and closing fences (2 lines), so 6 blocks produce at least 12 lines. | C:Low;U:Low;S:Low;F:Low;Overall:Low | fixed | V-02 updated to specify at least 12 fence lines for 6 fenced blocks. |
| PR-004 | low | UNDER-SCOPE | Metadata / Lifecycle | `plan-review.md` Step 4; `98cuf-hej36` front matter | Plan retained `to-review` status and lacked the required machine-readable `- Readiness:` field. | C:Low;U:Low;S:Low;F:Low;Overall:Low | fixed | Added `- Readiness: go-pending-approval` and set `- Status: reviewed`. |
| PR-005 | low | IN-SCOPE | Schema / Obligations | `98cuf-hej36:77`; `check_engine.py:_deferred_section_obligations` | `- none` under `## Deferred / out of scope` was parsed as an uncarried obligation row by `check.ipd-uncarried-obligation`. | C:Low;U:Low;S:Low;F:Low;Overall:Low | fixed | Replaced bullet with prose statement to satisfy check_engine. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | -------- | ------ | ----------------------- | ----- | ---------- |
| D-1 | How should pasted evidence in 24bis-yop84 be sanitized? | Sanitize absolute home/repo paths to `<worktree-root>` | Leave verbatim; edit manually on hook failure | Pre-commit hook `local-leaks` rejects user home paths | yes |
| D-2 | How should the lifecycle transition in E-03 be gated? | Note runner ownership via `aw oc run` / `aw agy run` and `aw ipd begin` receipt requirement | Ignore `AW-LIFECYCLE-ROLE-001`; hand `git mv` | Preserves fail-closed lifecycle role invariants in managed lanes | yes |
| D-3 | How should fence count in V-02 be verified? | Check for at least 12 delimiter lines for 6 blocks | Ambiguous "six fenced blocks" count | Markdown code fences require opening and closing ``` markers | yes |
