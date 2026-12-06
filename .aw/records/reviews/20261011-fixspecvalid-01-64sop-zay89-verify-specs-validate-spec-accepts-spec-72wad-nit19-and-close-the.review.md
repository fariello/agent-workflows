---
subject: 64sop-zay89
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/64sop-zay89.jsonl; use aw show 64sop-zay89; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: plan 64sop-zay89

## Round 1

Reviewed at HEAD `66401aeb1` in an isolated review lane; plan committed and unchanged, no snapshot needed.
`aw ipd lint --phase author --agent` clean before semantic review; `--phase review-finalize` clean after.

Re-verified:
- `specs.validate_spec` over 40 `*.spec.md` (recursive): 0 with drift; `72wad-nit19` -> `[]`.
- `aw specs check` -> exit 0, 0 `unsafe-field` lines.
- `72wad-nit19` `- Scope:` line length 367.
- E-02 `-k "LengthClass or Grandfathering or prose"` collects both named guards: `10 passed, 26 deselected`; files unfiltered: `36 passed`.
- `attention_contract.MAX_DESCRIPTIVE_LEN = 300`, `MAX_PROSE_DESCRIPTIVE_LEN = 4300`, `PROSE_DESCRIPTIVE_FIELDS` is a `frozenset`; `specs.validate_spec` uses `is_safe_prose_descriptive` for Scope.
- `b325725d2` is `work(29wej-hij32)`; 29wej-hij32's Scope-Paths include spec `attention-registry-and-cross-tree-status` (Section 8.8 owns the bound).
- Backlog `73cit-yan65`: `bug`, `Blocks-Release: next`, graduated to this plan. Sibling `83mik-guf58` (`Blocks-Release: next`) carried by `22mam-pot96` (to-review).

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|----|----------|-------|------|----------|---------|------------------|----------|------------|
| PR-001 | MEDIUM | IN-SCOPE | G. Execution contract | `## Approval and execution gate` | Missing approval command, `aw ipd begin`, scope-as-declaration with `--scope-ack` (every Scope-Path is expected unmodified, so finalize needs acks), MUST-paste wording, staged-set check, conditional finalize ownership, and the release-gate handoff. "Commit only paths changed under Scope-Paths" also omitted the plan file itself, which always changes. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Gate rewritten. |
| PR-002 | MEDIUM | UNDER-SCOPE | Spec sync | `attention_contract.MAX_PROSE_DESCRIPTIVE_LEN`; 29wej-hij32 Scope-Paths | An E-03 fix-forward that changed a bound or a field's class would change spec Section 8.8, but the spec was not declared and E-03 did not require amending it. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Spec added to Scope-Paths; E-03 requires the same-commit amendment; spec-sync section explains. |
| PR-003 | LOW | IN-SCOPE | E. Testing / baseline | E-03 bare suite | Fix-forward bare-suite run had no baseline. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-03/V-03 compare failing-test names to a pre-edit baseline. |
| PR-004 | LOW | IN-SCOPE | Evidence | F-3 "369"; conventions "tuple" | Measured 367 and `frozenset`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Corrected; F-4 adds the review re-measurement. |
| PR-005 | LOW | IN-SCOPE | Executability | E-01 hard-coded path; unrelated drift | Spec path may move with status; a non-`unsafe-field` drift on another spec had no disposition. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-01 locates by id6, prints counts, and files unrelated drift via `aw backlog new`. |
| PR-006 | MEDIUM | IN-SCOPE | Project rule (`check.ipd-uncarried-obligation`) | `## Deferred / out of scope` rows 1-2 | `aw check` reported an ERROR: both deferral rows named no durable carrier. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Row 1 `- Carrier: 22mam-pot96`; row 2 `- Carrier-Declined` (forbidden shortcut). |
