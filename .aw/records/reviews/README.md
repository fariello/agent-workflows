# .aw/records/reviews/

Typed review findings: the machine-readable record of what a review actually found.

A review record (`<...>.review.md`) holds the reviewer's findings table (each row carrying a
Severity and a Decision) and, optionally, the judgement calls the reviewer resolved on its own
authority. It exists so a High or Blocker finding left unfixed is a FACT that tooling can read,
rather than prose buried in a session transcript or a free-text note.

The record names its subject with an artifact-neutral pair, `subject` plus `subject_type`, so it can
describe a review of a plan (`ipd`) or of a spec (`spec`). Both `/aw-plan-review` and `/aw-spec-review`
produce review records here and record each review round as an `op: review` event in the subject's
metadata log via `aw meta log-review`.

**Before creating or editing a review record, read this README.** Author review records through
`/aw-plan-review` or `/aw-spec-review` and record each round in the subject's metadata log with
`aw meta log-review` rather than hand-editing `.aw/records/meta/<subject>.jsonl`. When review
findings or decisions cite repository code or documentation, use durable anchors (`path::Symbol`,
`path#Heading`, or `path` "text"; line numbers are hints only) and verify citations with
`aw check citations`.

## Why this tree exists

Before it, a review's severity classifications survived only as prose. The words `BLOCKER`, `HIGH`,
`Severity`, and `Remediation Risk` appeared zero times in `agent_workflows/ipd_lint.py` and `agent_workflows/check_engine.py`, so no
gate, check, or report could see them. Scraping them back out of transcripts is unreliable, because
many transcripts contain a verbatim copy of the plan-review workflow (which itself lists those
words), so a scrape conflates instructions with findings.

## Naming

The uniform artifact-naming grammar with the review facet:

```text
YYYYMMDD-<setid>-NN-<id6>-<slug>.review.md
```

For standard gate reviews, `<id6>` is the REVIEWED ARTIFACT's `id6`, not a fresh identifier. That is
the load-bearing choice: the `id6` is the repo's stable cross-tree handle (the same role it plays in
`from_backlog`, `from_spec`, and `item_dependencies`), so the join survives a rename. When a subject
has multiple review files (such as multi-file refinement reviews that carry their own `id6` or
separate gate re-review files), each additional file carries a stable `ref` in its front matter and
matching `review_ref` on its events in the subject's metadata log (spec `45xew-rij49` 4.1a point K4).

The grammar is artifact-neutral, so the same filename shape serves a plan review and a spec review.
The artifact TYPE is recorded in the front matter's `subject_type`, not in the filename.

## Layout: flat, and reviews do not move

This tree is FLAT. A review does NOT move when the plan it reviewed moves from `plans/pending/` to
`plans/executed/`. That keeps `aw ipd finalize` a single-file transaction instead of one that has to
keep two locations in sync, which is a known class of bug in lifecycle state that is coupled across
locations.

A consequence worth stating plainly: the review file alone does not tell you the plan's disposition.
Look the plan up with `aw show <subject-id6>` when you need that.

## Rounds

Plans and specs are re-reviewed routinely. Exactly one `## Round <n>` is written per review
invocation, appended in order. Re-review passes within the same invocation are `### Pass <k>`
subsections inside that round, not new rounds. The LAST round in the file is the CURRENT one.

Only the current round's findings are live. A gate must read current findings only, or a High raised
in round 1 and fixed in round 2 would block forever.

## Sections

Each `## Round <n>` contains:

- `### Proofreading` (two tables):
  - Changes: `Location | Old text summary | New text summary | Reason`
  - Issues: `ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength`
- `### Step <check>`: one subsection per check that ran (for example `### Step R4`), with the
  check's notes and evidence. No finding rows belong here; the subsection begins with one
  `- Checked: <what was examined>` line.
- `### Pass <k>`: one subsection per re-review pass, listing which checks were re-run.
- `### Findings` (required): the round's single findings table carrying every finding raised in any
  pass of the round, whose columns are exactly the ones the plan-review workflow already emits:
  `ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution`
- `### Decisions` (optional), recording the reviewer's self-resolved judgement calls:
  `ID | Question | Chosen | Alternatives considered | Basis | Reversible`

`review_findings.parse_review_text` reads finding rows only under a heading starting with
`Findings`, so the new subsections do not change gating. A review with no autonomous decisions is
valid and simply omits the `Decisions` section. For backward compatibility with existing review
records, `agent_workflows/review_findings.py::parse_review_text` also ignores a
`| (none) | | | | | |` placeholder row under `### Decisions` (first cell `(none)`,
case-insensitive, with all five remaining columns empty), while omitting `### Decisions` remains
canonical.

## Decisions: the audit trail for resolving instead of asking

The `plan-review` workflow tells a reviewer to resolve a question from authoritative evidence
rather than asking the maintainer. That rule is deliberate and it is right, but it converts
questions into SILENT CHOICES: a reviewer can make ten judgement calls, get one badly wrong, and the
maintainer discovers it only by reading the code it produced. The `### Decisions` section is what
removes the silence, so a wrong turn is findable AFTER the fact instead of invisible.

Both review variants require a row for EVERY question resolved from evidence instead of asked. The
columns:

| Column | Meaning |
|---|---|
| `ID` | `D-1`, `D-2`, ... within the round. |
| `Question` | What the reviewer would have asked the human. |
| `Chosen` | What it decided. |
| `Alternatives considered` | What it rejected. "None" is a claim, not a default. |
| `Basis` | The durable code anchor (`path::Symbol`, `path#Heading`, or `path` "text") or artifact that authorized it. |
| `Reversible` | `yes` or `no`, judged on the cost of being wrong. |

Read them back with one command:

```bash
aw show review-decisions                  # every recorded decision
aw show review-decisions --irreversible   # only the ones that cannot be undone
aw show review-decisions 68sif-zek41           # one reviewed plan
```

That verb is READ-ONLY and exits 0 even when nothing is recorded, because an empty audit trail is a
valid answer rather than a failure. It reports ALL rounds, not just the current one: a gate asks
"does this plan block today", so a superseded finding must stop counting, but an audit asks "what
did the agents decide", and a decision made in round 1 was still made.

### `Reversible`, and why it changes the obligation

`Reversible` is judged on the COST OF BEING WRONG, not on the reviewer's confidence:

- `yes`: a later maintainer can undo it by editing the plan or the code. Wrong costs a rewrite.
- `no`: it cannot be cleanly undone. Published interfaces, data or file migrations, deletions, a
  released artifact, anything another party may already depend on.

Recording alone is enough for a REVERSIBLE decision. It is NOT enough for an irreversible one, which
must ALSO be surfaced: either raised in the reviewed plan as an open question carrying
`- Blocking: yes` (so the existing pre-execution gate stops the run), or told to the maintainer
directly with that noted on the row. Resolving-instead-of-asking must never silently authorize a
change nobody can undo.

`check.review-decision-unescalated` reports an unescalated `Reversible: no` row as a WARNING. It is
a backstop for a reviewer who skipped the escalation step, not a substitute for doing it: the
preventive control is escalation at decision time. An empty or unrecognized `Reversible` cell is
treated as UNJUDGED (never silently as "reversible"), is visible in the listing, and is reported by
the same rule, because a blank is not a judgement.

Be precise about what that warning does, because "advisory" is easy to overread. A `warning` DOES
contribute to a nonzero `aw check` findings exit; only `info` severity is exempt from the exit code.
What this rule adds is no LIFECYCLE gate: unlike `check.review-finding-unescalated`, it is not wired
into any `aw ipd lint` checkpoint, it cannot refuse a `begin` or `finalize`, and it does not block a
dependency edge. So it can make a check run report findings, and it cannot stop a plan from
executing.

### This tree is the source of truth for review-time decisions

The tracked `.review.md` `### Decisions` section is THE record of what a reviewer decided on its own
authority. It is tracked deliberately: a decision that survives only in a session transcript or an
untracked scratch file is not auditable.

Do not confuse it with `agent_workflows/set_records.py`, which is a DIFFERENT and legitimate
register. That module serves `/aw-exec-set` SET COORDINATION, not plan review, and its untracked
projections under `.aw/workflow-artifacts/` are deliberate ("the local authoritative run
convention"), not a location defect. They already have a tracked counterpart: the same module writes
a tracked walkthrough to `.aw/records/walkthroughs/`, and `promote_local_checkpoints` promotes an
untracked decision checkpoint into it before releasing another lane, specifically "so a crash never
loses a recorded decision". Two registers, two surfaces, both with a tracked source of truth. A
later agent should not "fix" either one into the other.

## Enums

Severity, least to most severe:

```text
low | medium | high | blocker
```

Decision, what the reviewer decided to do about the finding:

```text
fixed | deferred | open | replan
```

Only `fixed` counts as resolved. `deferred` is a deliberate decision NOT to fix, so it is unresolved
for gating purposes, as are `open` and `replan`.

## Front matter and subject-log events

A review record has NO event log of its own and NO `id:` key in its front matter (spec `45xew-rij49`
4.1a). Its `.review.md` file begins with a compact YAML front-matter block naming its subject and
the `aw-managed` review banner, followed by the `## Round <n>` sections:

```markdown
---
subject: <id6 of the reviewed artifact>
subject_type: <ipd|spec>
ref: <optional stable review reference when a subject has multiple review files>
---
<!-- aw-managed: review metadata lives in .aw/records/meta/<subject>.jsonl; use aw show <subject>; agents read .aw/AGENT_QUICKSTART.md -->
```

Each review round's metadata (`round`, `review_kind` [`gate` or `refinement`], `verdict`,
`reviewer`, optional `review_ref`, `findings_summary`, and for gate reviews of plans `readiness` and
`review_depth`) is stored as an `op: review` event in the SUBJECT's log at
`.aw/records/meta/<subject>.jsonl`, written by `aw meta log-review` (delivered by Order 13 / `45mih-hop53`;
replaces the legacy bullet block `- Subject-Id:`, `- Subject-Type:`, `- Reviewed-At:`, `- Reviewer:`,
`- Verdict:`):

```sh
aw meta log-review <subject-id6> --round <n> --kind gate|refinement --verdict "<verdict>" \
    [--readiness <go|go-pending-approval|no-go>] \
    [--review-depth <simple|standard|complex|orchestrator>] \
    [--reviewer "<agent/model>"] [--review-ref <ref>] [--findings-summary "<summary>"]
```

Inspect recorded review rounds with `aw show <subject-id6> --history` (which includes each round's
`findings_summary`). Bare `aw show <subject-id6>` and `aw ipd set approved` also display the newest
gate round's `findings_summary` alongside the verdict when present (labeled `STALE` when review
staleness applies; absent summaries are omitted and older rounds are never reused). No automation
infers approval or split authority from `findings_summary`. `aw check meta` verifies a one-to-one
match between each review file's `## Round <n>` headings and the `op: review` events in the subject's log.

Every review file carries BOTH `subject` and `subject_type` in front matter. `subject_type` is a
CLOSED vocabulary, `ipd` or `spec`. A new reviewable type is added by amending the vocabulary in
`review_findings.SUBJECT_TYPES` and the checker's per-type resolution together, never by writing a
novel value into a record. An absent or unrecognized value is a PARSE ERROR (`REV-M101` /
`REV-M102`), never a silent default: a defaulted type would send resolution at the wrong tree, so a
record that lost the field would still pass while a real subject read as dangling.

A review whose `subject` resolves to no artifact of its declared `subject_type` is reported by
`aw check` as `check.review-dangling`. Resolution is TYPE-DIRECTED: an `ipd` subject is resolved
against the plans tree and a `spec` subject against the specs tree, so a record naming the wrong
tree is reported rather than quietly accepted.

That rule is ADVISORY (a warning, not an error): a review left behind by a superseded artifact is
untidy rather than dangerous, so no lifecycle gate consumes it (no `aw ipd lint` checkpoint, no
`begin`/`finalize` refusal, no dependency block). Be precise about what that does NOT mean: only
`info` severity is exempt from the exit code, so a `warning` DOES contribute to a nonzero `aw check`.

## The gate threshold

The `review_findings_gate` key in `.aw/config/project.json` sets which severity gates:

```json
{ "review_findings_gate": { "block_at": "high" } }
```

`block_at` accepts `medium`, `high`, `blocker`, or `off`. When the key is ABSENT the threshold is
`high`, so the gate is active by default; a malformed value also falls back to `high` rather than
silently disabling the gate. Only an explicit `off` disables it.

## Enforcement: unfixed gating findings must be escalated

A finding left `open` or `deferred` whose severity is at or above the gate threshold MUST also be
raised in the reviewed plan as an open question carrying `- Blocking: yes` and a `- Finding: <ID>`
subfield naming it (open questions stay in Markdown body prose per spec `45xew-rij49` N3):

```markdown
### OQ-03: F-7 leaves the malformed case fail-open; must it be reported?

- Blocking: yes
- Status: open
- Owner: maintainer
- Finding: F-7
- Resolution or deferral rationale: pending a decision on fail-open vs fail-closed
```

One question may cover several findings (`- Finding: F-3, F-5`). The match is against the typed
`- Finding:` field, never the rationale prose, so an incidental mention of an id cannot satisfy the
rule.

`aw check` reports a violation as `check.review-finding-unescalated` (an error), and `aw ipd lint`
reports it at the `review-finalize` and `pre-execution` checkpoints. It is deliberately NOT checked
at `pre-transition`: by the time a plan finalizes, execution already happened, so a gating finding
needed to stop it earlier.

Only PENDING-lane plans are checked. Terminal plans (`executed/`, `superseded/`, `not-executed/`)
are grandfathered, the same way `check.ipd-draft-ready-to-review` and
`check.lifecycle-transition-invalid` scope themselves, so the existing corpus is never retroactively
litigated.

### Why escalation, and not a direct block on the finding

There is deliberately NO second gate that blocks on the finding itself. The escalated open question
is caught by the pre-existing `pre-execution` gate on unresolved blocking questions, so the design
reuses one mechanism instead of keeping two in agreement.

Stated honestly, because the distinction matters: across this repo's executed plans, 28 of 28
`Blocking: yes` open questions are `resolved`. That is a CONSISTENCY fact, not a measured catch
rate. Part of it is tautological, since a blocking question may not be `deferred` (an independent
structural rule), leaving `resolved` as the only legal terminal state; and nothing records whether
the checkpoint gate ever actually stopped a run. The justification for reuse is fewer moving parts,
not proven infallibility.

### What this does and does not catch

The honest claim is narrow: **a RECORDED unfixed gating finding must be escalated.** It is not
"unfixed gating findings are now caught."

| Situation | Behavior |
|---|---|
| No `.review.md` for the plan | SILENT. Nothing to read, so nothing is enforced. |
| `.review.md` present but malformed/unparseable | REPORTED. A file that exists but cannot be trusted is an error, not an absence. |
| Threshold `off` | Rule disabled entirely. |

The absent case is the open evasion path, and it is the state of most plans: a reviewer who writes
no review record is outside deterministic reach. Fail-closing it would mass-fail the whole existing
corpus, so it stays silent by design. Closing that hole would mean gating EMISSION itself, which is
not implemented. This rule also cannot tell whether a severity was classified honestly; a Blocker
mislabeled `MEDIUM` passes.

## Tooling

The parser and writer live in `agent_workflows/review_findings.py`, reading review front matter and
subject-log review verdicts through `agent_workflows/artifact_meta.py`. The parser is pure and never
raises: a malformed row yields a diagnostic while the well-formed rows around it still parse, so one
bad row cannot blind a reader to the rest of the table.
