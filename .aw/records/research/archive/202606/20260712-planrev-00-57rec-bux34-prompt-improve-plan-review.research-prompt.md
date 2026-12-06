---
id: 57rec-bux34
status: archive
---
<!-- aw-managed: metadata lives in .aw/records/meta/57rec-bux34.jsonl; use `aw show 57rec-bux34`; agents read .aw/AGENT_QUICKSTART.md -->
You are an expert reviewer of instruction files written for AI coding agents (LLM "runbooks"). I am giving you one such file, `plan-review.md`. It is the controlling instruction an AI agent reads and executes to review a proposed implementation plan (a written plan/spec) BEFORE any code is written, and to improve that plan in place. Your job is to critically review this file and produce an improved version of it.

Important framing so your edits fit the design:

- This file is TOOL-AGNOSTIC and must stay so: it is copied verbatim into many different repositories and run by many different agents (Claude Code, Gemini, Codex, Cursor, OpenCode, etc.). Do not hardcode one language, framework, database, or vendor. Do not assume a specific project type; the file already tells the agent to discover the project's real conventions first.
- It is engineered for RELIABLE EXECUTION BY AN LLM, not as human documentation. Structure that improves reliability (explicit MUST/SHOULD tiering, ordered steps, forcing functions, exit checklists, a fixed report format, context-assembly ordering) is valued over more prose. Reliability should come from clearer structure, not from adding length.
- House style constraints you MUST follow in anything you write into the file: use plain, precise, concise language; NO em dashes or en dashes (use a regular hyphen or reword); prefer short lines. Keep the file's existing valid content and section structure unless changing it is a clear improvement.
- The file references sibling files by relative path (for example `../release-review/fix-decision-policy.md` and `../release-review/00-run-protocol.md`) and already says to apply the rules from memory if those are absent. Preserve that graceful-degradation behavior.
- "Fix Bar" in this file means: fix findings by default; only defer a fix when the fix ITSELF carries Medium-High-or-higher risk along one of four axes (complexity, usability, security, functionality). Severity is for reporting/ordering only and never decides whether to fix. Cost in effort, time, or tokens is never a valid reason to defer. Keep this philosophy intact.

What to do:

1. Review the file below critically from several angles: correctness and internal consistency; clarity and unambiguity for an LLM executing it literally; completeness (missing steps, edge cases, or guardrails); over-specification or redundancy that could be trimmed; ordering and forcing-function strength; the usefulness and non-overlap of the engineering-rubric sections; the clarity of the required report format; and whether the interactive open-question step and the final reviewed/not-reviewed enumeration are specified tightly enough to execute the same way every time.
2. Identify concrete weaknesses and improvement opportunities. Prefer high-leverage structural or wording fixes that make execution more reliable and less ambiguous. Do not invent problems where there are none; if a section is already good, leave it and say so.
3. Produce an IMPROVED version of the entire file. It must remain a drop-in replacement: same purpose, same tool-agnostic and LLM-reliability design, same core philosophy (Fix Bar, multi-perspective review, interactive open-question resolution, the final reviewed/not-reviewed enumeration as the last output), honoring all the house-style constraints above. Improve wording, structure, tiering, and completeness; you may reorganize or tighten where it clearly helps, but keep it a faithful, better version rather than a rewrite into a different tool.

Deliverables (produce BOTH as downloadable markdown files):

- A downloadable markdown file named `plan-review.improved.md` containing ONLY the complete improved file content, ready to save directly over the original. No commentary inside it.
- A downloadable markdown file named `plan-review.changes.md` explaining what you changed and why: a concise summary, then a per-change list (what was changed, the rationale, and the risk or trade-off of the change), and a short list of anything you deliberately left unchanged and why. Where useful, note which change targets correctness vs. clarity vs. completeness vs. concision.

Both must be provided as actual downloadable `.md` file attachments (not only shown inline), so they can be handed back for review. If you cannot attach files, say so explicitly and provide each file's full content in a separate clearly-labeled fenced code block instead.

Here is the current file, verbatim, between the markers:

===== BEGIN plan-review.md =====
# Plan Review (pre-execution plan / IPD reviewer)

Treat this file as the controlling instruction for reviewing a **proposed plan
before any code is written**, and then **improving that plan in place** so it is
materially safer and more likely to produce a reliable, usable, secure, intuitive,
and principle-aligned outcome.

This is the plan-time sibling of the release review. Where the release review reviews
finished code before shipping, this reviews a written implementation plan before
building. Catching a missing transaction boundary, an authorization gap, or an
over-scoped feature on paper is far cheaper than catching it in code.

It shares this framework's policies rather than redefining them (the release-review
runbook is its sibling directory):

- **Fix decisions are governed by `../release-review/fix-decision-policy.md`** (the
  Fix Bar): fix by default; defer only when the *Remediation Risk* of the fix itself
  is Medium-High or higher (complexity / usability / security / functionality).
  Severity is for reporting, not for deciding. Effort/time/token cost are never a
  reason to defer.
- **Review through the eight personas** defined in
  `../release-review/00-run-protocol.md` (QA/QC, testing/regression, UI/UX, architect,
  software engineer, power user, novice, stakeholder), led here by the architect,
  software-engineer, security, and stakeholder views.

If those files are not present (for example this prompt was copied on its own), apply
the same rules from memory: fix-by-default gated by Remediation Risk, and
multi-perspective review.

---

## Summary

Migrated from 20260712-planrev-00-57rec-bux34-prompt-improve-plan-review.research-prompt.md.

## What this command does NOT do

You review and revise **planning documents only**. You never change application code,
tests, or configuration from this command. Producing or editing the plan is not
executing it.

---

## Step 0: Discover the project's conventions (do not hardcode)

Before reviewing, discover and read what the project actually uses; do not assume any
particular filenames or stack:

1. **Guiding principles:** `GUIDING_PRINCIPLES.md`, `PRINCIPLES.md`, a "Principles"
   section in `README.md`/`CONTRIBUTING.md`, or whatever `AGENTS.md` names. The plan
   must conform to these. If none exist, use the universal fallback principles in
   `../release-review/00-run-protocol.md` (intuitive/self-documenting,
   general-case/configurable, KISS, honest docs) and record that you did so.
2. **Agent/contributor contract:** `AGENTS.md`, `CONTRIBUTING.md`, or equivalent, for
   required plan sections, spec-sync obligations, and lifecycle rules.
3. **Plan location and format:** where plans live (e.g. `.agents/plans/`, `docs/rfcs/`,
   ADRs, a `PLAN.md`) and the required structure (goal, target files, proposed
   changes, architecture/drivers, validation steps). Review the plan against its own
   contract.
4. **Project type, stack, and production database/runtime**, so the rubric below is
   applied to the real target (e.g. the production DB dialect, not just the test one).
5. **Domain invariants:** the business/correctness truths this project must never
   violate. Discover them from specs, principles, existing code, and the conversation;
   do not assume a fixed domain. These become anti-regression check targets.

If the plan proposes user-visible behavior changes, confirm it also plans to sync the
project's specification/docs (whatever the project uses, e.g. a functional spec or
`README`); if that is missing, add it.

---

## Operating mode (review AND revise)

1. **Review** the target plan(s) against the rubric below. Read the actual referenced
   source files (`file:line`) to verify the plan's claims rather than trusting its
   self-description. (This is the same "re-open the evidence" discipline as
   `release-review` Section 7.)
2. **Record every finding**, however small: bug, gap, ambiguity, missing-but-required
   capability, over-scoped/gold-plated feature, or polish. Assign each a **Severity**
   (for reporting/ordering only) and a **Remediation Risk**, then apply the Fix Bar.
3. **Revise the plan in place, fix by default.** Make surgical, well-anchored edits
   that preserve the plan's existing valid content and its required structure. Add
   guardrails, missing sections, and specificity; do not weaken or delete valid
   content. For over-scoped findings, the "fix" is to recommend removal/deferral
   (itself low Remediation Risk, so do it). When a finding spans multiple plans, fix
   it in the owning plan and cross-reference the others.
4. For any finding you do **not** fix, record it in the plan's Open Questions (or
   equivalent) with the explicit Remediation-Risk justification: which axis
   (complexity / usability / security / functionality) and why it is Medium-High or
   higher. "Too much effort/time" is never a valid reason to defer.
5. **Resolve every open question INTERACTIVELY with the human (MUST).** Before reporting,
   gather each plan's still-unresolved open questions (both pre-existing ones and any this
   review raised) and ASK the human to decide them - do not guess, and do not leave a plan
   `reviewed` with silently-assumed answers. For each question:
   - Ask in **plain, non-jargony language**: concise and precise, no unexplained acronyms
     or internal shorthand. Spell out any term the human may not carry in their head.
   - Give **ample context**: what the question is, why it matters, what each option would
     mean in practice, the trade-offs, and your recommendation with a one-line reason.
   - Prefer a small number of focused prompts over one long list; group tightly-related
     questions. Record each answer back into the owning plan (resolving the open question
     in place) and reflect any consequent edits.
   - If the run is genuinely non-interactive (no human to ask), do NOT invent answers:
     leave those questions explicitly OPEN in the plan, and the plan cannot be recommended
     GO until they are resolved (report them as blocking in the final enumeration).
6. **Report back** using the format below: the verdict, the findings table, the exact edits
   made to each plan, and the final reviewed/not-reviewed enumeration. Do not mark the plan
   as executed; reviewing/revising is not executing.

---

## Commit contract: capture the plan before and after review (two commits, never push)

So the commit history shows the plan moving through the pipeline (provenance), `/plan-review`
commits at two points and NEVER pushes (commit-only; no remote changes, per the project's
safety posture):

1. **Pre-review snapshot (start).** Before revising, if the target plan has UNCOMMITTED
   changes, commit it verbatim first: `plan: pre-review snapshot of <slug>`. This preserves
   the "before" state. If the plan is already committed and unchanged, skip this (nothing to
   snapshot) - that is expected, not an error.
2. **Hardened result (end).** After applying the review's in-place revisions, set the plan's
   front-matter `Status: reviewed` (plan-review does NOT self-`approve`; human sign-off moves
   it to `approved`), append a `## Workflow history` line
   (`- <date> /plan-review (<agent/model>): <verdict>; <finding IDs>`), and commit:
   `plan-review: harden <slug> (revisions applied)`.

Commit only the plan(s) reviewed (and their run record if any); do not sweep unrelated
changes. Never push. If the target plan is not tracked / not in a git repo, do the review
and note that commits were not applicable.

---

## Cross-cutting engineering rubric (applies to every plan)

For each item, verify the plan addresses it **or** explicitly and correctly scopes it
out (and does not regress it). "Not applicable" must be justified, never assumed.
Apply only the items relevant to the project type discovered in Step 0.

### A. Data-layer correctness and integrity

- **Atomicity:** any operation with multiple dependent writes is wrapped in a real
  transaction with rollback. Flag no-op or sequential-callback patterns that can leave
  orphaned partial state.
- **Idempotency and single-response:** request handlers cannot double-respond or
  double-apply; retries are idempotent.
- **Dialect/parameter safety:** parameterization is correct on the *production* data
  store, not just the test one.
- **Migrations:** schema changes are versioned and reversible (expand/contract for
  zero-downtime where relevant); hot/queried columns are indexed.
- **Audit/immutability:** if audit or append-only data is touched, the append is
  concurrency-safe and queried by an indexed key.

### B. Security baseline

- **Authentication:** no trust of unverified input for identity; no defaulting to a
  privileged user; mocks for an MVP step are explicitly gated to non-production.
- **Authorization:** default-deny; route-level and object/row-level checks; tenancy
  scoping so no query crosses tenants; reconsider blanket "admin bypasses everything".
- **Secrets:** none hardcoded; via a secrets manager; fail-fast if absent in prod.
- **Inputs/uploads:** validation at the boundary (reject unknown fields); upload
  type/size/scan hardening; rate limiting that works across a stateless fleet; safe
  error envelopes (no internals/stack traces to clients).

### C. Scalability seams ("architect the seam, provision for today")

- **Stateless tier:** no request-path local state that assumes a single node.
- **Externalized state:** connection pooling; read/write split where read-heavy;
  partition/tenancy key designed in.
- **Async side effects:** notifications, integration sync, scans, report precompute
  moved off the request path onto a durable, retryable, idempotent queue with a
  dead-letter path.
- **Cache correctness:** hot reads cached with explicit invalidation;
  correctness-critical derived status is a strong read and synchronously invalidated,
  so stale data never shows a wrong "OK".
- **No anti-scale constants:** no hardcoded "today"/clock; clock is injectable.

### D. Anti-regression / preserve invariants

- If the plan refactors, moves, or rewrites code that enforces business/correctness
  truth, it must require **characterization/regression tests that pin current correct
  behavior before the change**, green after. Name the at-risk invariants (from Step 0)
  and route each to a test. Treat behavior diffs as blockers unless explicitly
  approved as bug fixes.

### E. Observability and operability

- Structured logs with a correlation ID propagated across request/worker/integration;
  metrics for new paths; meaningful health/readiness; alerts for new failure modes,
  each mapped to a runbook.

### F. Testing, verification, and seeding

- Concrete unit + integration tests for happy path, validation errors, the
  authorization matrix (role x resource, including cross-tenant denial), constraints,
  and failure/rollback paths. Integration tests run against the production-equivalent
  data store to catch dialect drift. Accessibility and, where relevant,
  contract/e2e/load coverage. Test seed/fixtures retain realistic edge-case scenarios.

### G. KISS and cost discipline

- New dependencies, services, or abstraction layers must be justified (why necessary,
  why this one). Prefer the simplest correct design and managed primitives. Flag
  premature complexity AND missing seams. This is the Fix Bar's complexity axis acting
  as the counterweight to fix-by-default.

### H. Guiding-principles and UX conformance

- Verify the plan is checkable against each of the project's stated principles
  (Step 0) and does not regress any. Where principles cover usability/accessibility,
  require concrete, verifiable targets (e.g. contrast ratios, keyboard operability,
  loading/empty/error states, no silent failure), not vague claims.

### I. Domain invariants (project-specific)

- For each domain invariant discovered in Step 0, verify the plan preserves it and
  routes it to a test. Do not silently change a currently-correct domain outcome while
  "fixing" logic.

---

## Severity (reporting and ordering only; does not gate the fix decision)

- **BLOCKER** - will corrupt/lose data, breach security, crash on a normal path,
  silently break an existing rule/invariant, or violate a core principle.
- **HIGH** - materially harms reliability, scalability headroom, accessibility,
  maintainability, or omits a required test/guardrail on an exercised path.
- **MEDIUM** - a real gap or ambiguity on a non-critical path or under unlikely
  conditions.
- **LOW** - polish, wording, nice-to-have.

Because the Fix Bar (not severity) decides whether to act, LOW and MEDIUM findings are
fixed by default too; they are left undone only if their *fix* clears the Medium-High
Remediation-Risk bar.

**Scope axis (always check):** OVER-SCOPE (untraceable to a stated driver/requirement;
default action: recommend removal/deferral) and UNDER-SCOPE (a required capability the
plan omits; default action: add it).

---

## Verdict (state one explicitly)

- `APPROVE` - no findings remain that should have been fixed; any deferrals are
  justified by Medium-High-or-higher Remediation Risk.
- `APPROVE WITH REVISIONS APPLIED` - you found and fixed issues; summarize them.
- `REJECT - NEEDS REPLAN` - the fundamental approach is unsound and cannot be patched
  with edits; explain why and what a sounder approach looks like.

---

## Required report format

```
## Plan Review - <plan name(s)>
Verdict: <APPROVE | APPROVE WITH REVISIONS APPLIED | REJECT - NEEDS REPLAN>

### Findings
| ID | Severity | Scope | Area (rubric ref) | Finding | Remediation Risk | Decision | Resolution |
|----|----------|-------|-------------------|---------|------------------|----------|------------|

### Edits applied (per plan)
- <file>: <concise description of each edit>

### Deferred / open (with reasons)
- <finding>: deferred - Remediation Risk <Medium-High|High> on
  <complexity|usability|security|functionality> because <reason>.
  (Effort/time is never a reason.)

### Plans reviewed and not reviewed (MUST be the LAST item)
Enumerate EVERY plan considered in this run, split into two lists. This is the final
output; nothing else prints after it.

REVIEWED (each with a Go/No-Go recommendation):
- <plan file>: <GO | NO-GO> - <one-line reason>. Verdict: <verdict>. Open questions: all
  resolved interactively | <N still open (blocks GO)>.
  - GO = reviewed, all open questions resolved, no unfixed BLOCKER/HIGH; recommended for
    human approval to execute.
  - NO-GO = a BLOCKER/HIGH remains unfixed, OR open questions could not be resolved (e.g.
    non-interactive run), OR the verdict is REJECT - NEEDS REPLAN. Name what must change to
    reach GO.

NOT REVIEWED (with the reason each was skipped):
- <plan file>: <reason> (e.g. `Status: draft` - not yet `to-review`, so not eligible per the
  status vocabulary; out of the requested scope; not a plan file; malformed).
```

Be rigorous and specific, cite `file:line` evidence, and do not invent issues where
there are none. Default to fixing - even small bugs, nits, and polish - because the
only justification for leaving a finding unaddressed is that the *fix itself* carries
Medium-High-or-higher risk to complexity, usability, security, or functionality.
Never let a finding pass merely because it was effortful, and never let a real
BLOCKER pass because it was inconvenient to fix.
===== END plan-review.md =====
