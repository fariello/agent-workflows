# .aw/records/reviews/

Typed review findings: the machine-readable record of what a review actually found.

A review record (`<...>.review.md`) holds the reviewer's findings table (each row carrying a
Severity and a Decision) and, optionally, the judgement calls the reviewer resolved on its own
authority. It exists so a High or Blocker finding left unfixed is a fact that tooling can read,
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

Without structured review records, a review's severity classifications survive only as prose, so
`aw ipd lint`, `aw check`, and reports cannot inspect them reliably. Scraping them back out of
transcripts is unreliable, because many transcripts contain a verbatim copy of the plan-review
workflow (which itself lists words such as `BLOCKER`, `HIGH`, `Severity`, and `Remediation Risk`),
so a scrape conflates instructions with findings.

## Naming

The uniform artifact-naming grammar with the review facet:

```text
YYYYMMDD-<setid>-NN-<id6>-<slug>.review.md
```

For standard gate reviews, `<id6>` is the reviewed artifact's `id6`, not a fresh identifier. That
keeps the `id6` as the repository's stable cross-tree handle (the same role it plays in
`from_backlog`, `from_spec`, and `item_dependencies`), so the join survives a rename. When a subject
has multiple review files (such as multi-file refinement reviews that carry their own `id6` or
separate gate re-review files), each additional file carries a stable `ref` in its front matter and
a matching `review_ref` on its events in the subject's metadata log.

The grammar is artifact-neutral, so the same filename shape serves a plan review and a spec review.
The artifact type is recorded in the front matter's `subject_type`, not in the filename.

## Layout: flat, and reviews do not move

This tree is flat. A review does not move when the plan it reviewed moves from `plans/pending/` to
`plans/executed/`. That keeps `aw ipd finalize` a single-file transaction instead of one that has to
keep two locations in sync, which avoids drift across coupled lifecycle locations.

Because a review file does not move, the review file alone does not tell you the plan's disposition.
Look the plan up with `aw show <subject-id6>` when you need its current status.

## Rounds

Plans and specs are re-reviewed routinely. Exactly one `## Round <n>` is written per review
invocation, appended in order. Re-review passes within the same invocation are `### Pass <k>`
subsections inside that round, not new rounds. The last round in the file is the current one.

Only the current round's findings are live. A gate reads current findings only, so a High finding
raised in round 1 and fixed in round 2 does not block forever.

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
  pass of the round, whose columns are:
  `ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution`
- `### Decisions` (optional), recording the reviewer's self-resolved judgement calls:
  `ID | Question | Chosen | Alternatives considered | Basis | Reversible`

The review parser reads finding rows only under a heading starting with `Findings`, so the other
subsections do not change gating. A review with no autonomous decisions is valid and simply omits
the `Decisions` section. For backward compatibility with existing review records, the parser also
ignores a `| (none) | | | | | |` placeholder row under `### Decisions` (first cell `(none)`,
case-insensitive, with all five remaining columns empty), while omitting `### Decisions` remains
canonical.

## Decisions: the audit trail for resolving instead of asking

The `plan-review` workflow tells a reviewer to resolve a question from authoritative evidence
rather than asking the maintainer. That rule is deliberate, but it converts questions into silent
choices: a reviewer can make ten judgement calls, get one wrong, and the maintainer discovers it
only by reading the code it produced. The `### Decisions` section removes that silence so a wrong
turn is findable after the fact.

Both `/aw-plan-review` and `/aw-spec-review` require a row for every question resolved from
evidence instead of asked. The columns:

| Column | Meaning |
|---|---|
| `ID` | `D-1`, `D-2`, ... within the round. |
| `Question` | What the reviewer would have asked the human. |
| `Chosen` | What the reviewer decided. |
| `Alternatives considered` | What the reviewer rejected. "None" is a claim, not a default. |
| `Basis` | The durable code anchor (`path::Symbol`, `path#Heading`, or `path` "text") or artifact that authorized it. |
| `Reversible` | `yes` or `no`, judged on the cost of being wrong. |

Read recorded decisions back with one command:

```bash
aw show review-decisions                  # every recorded decision
aw show review-decisions --irreversible   # only the ones that cannot be undone
aw show review-decisions <id6>            # one reviewed artifact
```

That verb is read-only and exits 0 even when nothing is recorded, because an empty audit trail is a
valid answer rather than a failure. It reports all rounds, not just the current one: a gate asks
whether a plan blocks today, so a superseded finding must stop counting, while an audit asks what
the agents decided, and a decision made in round 1 was still made.

### `Reversible`, and why it changes the obligation

`Reversible` is judged on the cost of being wrong, not on the reviewer's confidence:

- `yes`: a later maintainer can undo it by editing the plan or the code. Being wrong costs a rewrite.
- `no`: it cannot be cleanly undone. Published interfaces, data or file migrations, deletions, a
  released artifact, or anything another party may already depend on.

Recording alone is enough for a reversible decision. It is not enough for an irreversible one, which
must also be surfaced: either raised in the reviewed plan as an open question carrying
`- Blocking: yes` (so the pre-execution gate stops the run), or reported to the maintainer directly
with that noted on the row. Resolving-instead-of-asking must never silently authorize a change
nobody can undo.

`check.review-decision-unescalated` reports an unescalated `Reversible: no` row as a warning. It is
a backstop for a reviewer who skipped the escalation step, not a substitute for doing it: the
preventive control is escalation at decision time. An empty or unrecognized `Reversible` cell is
treated as unjudged (never silently as "reversible"), is visible in the listing, and is reported by
the same rule, because a blank is not a judgement.

A `warning` contributes to a nonzero `aw check` findings exit; only `info` severity is exempt from
the exit code. This rule adds no lifecycle gate: unlike `check.review-finding-unescalated`, it is
not wired into any `aw ipd lint` checkpoint, cannot refuse `aw ipd begin` or `aw ipd finalize`, and
does not block a dependency edge.

### This tree is the source of truth for review-time decisions

The tracked `.review.md` `### Decisions` section is the record of what a reviewer decided on its own
authority. It is tracked deliberately: a decision that survives only in a session transcript or an
untracked scratch file is not auditable.

Do not confuse this tree with `/aw-exec-set` Set coordination records, which form a separate
register. Set coordination writes local working files under `.aw/workflow-artifacts/` and promotes
recorded decisions into tracked walkthroughs under `.aw/records/walkthroughs/` before releasing
another lane so a crash never loses a recorded decision. Both registers keep a tracked source of
truth for different purposes; do not merge one into the other.

## Enums

Severity, least to most severe:

```text
low | medium | high | blocker
```

Decision, what the reviewer decided to do about the finding:

```text
fixed | deferred | open | replan
```

Only `fixed` counts as resolved. `deferred` is a deliberate decision not to fix, so it is unresolved
for gating purposes, as are `open` and `replan`.

## Front matter and subject-log events

A review record has no event log of its own and no `id:` key in its front matter. Its `.review.md`
file begins with a compact YAML front-matter block naming its subject and the `aw-managed` review
banner, followed by the `## Round <n>` sections:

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
`review_depth`) is stored as an `op: review` event in the subject's log at
`.aw/records/meta/<subject>.jsonl`, written by `aw meta log-review` (replacing the legacy bullet
block `- Subject-Id:`, `- Subject-Type:`, `- Reviewed-At:`, `- Reviewer:`, `- Verdict:`):

```sh
aw meta log-review <subject-id6> --round <n> --kind gate|refinement --verdict "<verdict>" \
    [--readiness <go|go-pending-approval|no-go>] \
    [--review-depth <simple|standard|complex|orchestrator>] \
    [--reviewer "<agent/model>"] [--review-ref <ref>] [--findings-summary "<summary>"]
```

Inspect recorded review rounds with `aw show <subject-id6> --history`. `aw check meta` verifies a
one-to-one match between each review file's `## Round <n>` headings and the `op: review` events in
the subject's log.

Every review file carries both `subject` and `subject_type` in front matter. `subject_type` is a
closed vocabulary, `ipd` or `spec`. An absent or unrecognized value is a parse error (`REV-M101` /
`REV-M102`), never a silent default: a defaulted type would send resolution to the wrong tree, so a
record that lost the field would still pass while a real subject read as dangling.

A review whose `subject` resolves to no artifact of its declared `subject_type` is reported by
`aw check` as `check.review-dangling`. Resolution is type-directed: an `ipd` subject is resolved
against the plans tree and a `spec` subject against the specs tree, so a record naming the wrong
tree is reported rather than quietly accepted.

That rule is advisory (a warning, not an error): a review left behind by a superseded artifact is
untidy rather than dangerous, so no lifecycle gate consumes it (no `aw ipd lint` checkpoint, no
`begin` or `finalize` refusal, no dependency block). Only `info` severity is exempt from the exit
code, so a `warning` contributes to a nonzero `aw check`.

## The gate threshold

The `review_findings_gate` key in `.aw/config/project.json` sets which severity gates:

```json
{ "review_findings_gate": { "block_at": "high" } }
```

`block_at` accepts `medium`, `high`, `blocker`, or `off`. When the key is absent, the threshold is
`high`, so the gate is active by default; a malformed value also falls back to `high` rather than
silently disabling the gate. Only an explicit `off` disables it.

## Enforcement: unfixed gating findings must be escalated

A finding left `open` or `deferred` whose severity is at or above the gate threshold must also be
raised in the reviewed plan as an open question carrying `- Blocking: yes` and a `- Finding: <ID>`
subfield naming it (open questions stay in Markdown body prose):

```markdown
### OQ-03: F-7 leaves the malformed case fail-open; must it be reported?

- Blocking: yes
- Status: open
- Owner: maintainer
- Finding: F-7
- Resolution or deferral rationale: pending a decision on fail-open vs fail-closed
```

One question may cover several findings (`- Finding: F-3, F-5`). The match is against the typed
`- Finding:` field, never the rationale prose, so an incidental mention of an ID cannot satisfy the
rule.

`aw check` reports a violation as `check.review-finding-unescalated` (an error), and `aw ipd lint`
reports it at the `review-finalize` and `pre-execution` checkpoints. It is deliberately not checked
at `pre-transition`: by the time a plan finalizes, execution has already happened, so a gating
finding must stop execution earlier.

Only pending-lane plans are checked. Terminal plans (`executed/`, `superseded/`, `not-executed/`)
are grandfathered, the same way `check.ipd-draft-ready-to-review` and
`check.lifecycle-transition-invalid` scope themselves, so historical records are not retroactively
litigated.

### Why escalation, and not a direct block on the finding

There is deliberately no second gate that blocks on the finding itself. The escalated open question
is caught by the pre-existing `pre-execution` gate on unresolved blocking questions, so the design
reuses one mechanism instead of keeping two in agreement. Because a blocking question may not be
`deferred` (an independent structural rule), `resolved` is its only legal terminal state.

### What this does and does not catch

The honest claim is narrow: **a recorded unfixed gating finding must be escalated.** It is not a
claim that every unfixed finding is caught automatically.

| Situation | Behavior |
|---|---|
| No `.review.md` for the plan | Silent. Nothing to read, so nothing is enforced. |
| `.review.md` present but malformed or unparseable | Reported. A file that exists but cannot be trusted is an error, not an absence. |
| Threshold `off` | Rule disabled entirely. |

The absent case is the open evasion path: a reviewer who writes no review record is outside
deterministic reach. Closing that hole would require gating review emission itself, which is not
enforced here. This rule also cannot tell whether a severity was classified honestly; a Blocker
mislabeled `medium` passes.

## Tooling

Review records are read and validated by `aw ipd lint`, `aw check`, `aw check meta`,
`aw meta log-review`, and `aw show review-decisions`. The review parser is pure and never raises on
malformed rows: a malformed row yields a diagnostic while the well-formed rows around it still
parse, so one bad row cannot blind a reader to the rest of the table.
