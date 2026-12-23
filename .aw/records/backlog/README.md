# .aw/records/backlog/

The attention-visible BACKLOG TIER (spec `20260813-85bef-zey38-01`). A lightweight, tracked place for
COMMITTED and candidate work, so `aw attention` (which feeds `/aw-whatnext`) is not silently blind to
work that used to live only in the free-prose `TODO.md`.

**Before creating or editing a backlog item, read this README.** Create, update, and transition items
only through `aw backlog new`, `aw backlog set`, `aw backlog note`, and `aw describe`; never
hand-name files or hand-edit `.aw/records/meta/<id6>.jsonl` or YAML front matter. When a backlog item
cites repository code or documentation, use durable anchors (`path::Symbol`, `path#Heading`, or
`path` "text"; line numbers are hints only) and verify citations with `aw check citations`.

SETID LENGTH IS BOUNDED (catalog invariant I-17, spec `53kus-woy60` N8). A setid of 14 characters or
fewer is strongly preferred, a setid over 14 characters is a WARNING, and a setid over 24 characters
is REFUSED: the `--set`-taking verbs (`aw ipd scaffold`, `aw backlog new`, `aw research new`,
`aw group`) reject an over-length value, and `aw check` reports `check.setid-length-warn` /
`check.setid-length-error`. Grandfathering is PER ARTIFACT against the `cutovers.setid_length`
boundary stamped into `.aw/config/project.json` on install or update, so an artifact older than that
boundary keeps its long setid while a NEW artifact is judged. The intended consequence is that a new
artifact may NOT join an existing long-setid topic after the cutover; regroup the topic under a
shorter setid instead.

## Layout (status by directory)

```text
backlog/
  open/       committed, actionable now        -> aw attention class: ready
  graduated/  design handed off to a plan/spec -> active   (code not yet written; still a release blocker)
  blocked/    committed but gated              -> blocked  (requires typed gate_kind and gate_ref)
  parked/     uncommitted "maybes"             -> parked   (hidden from the default board; --all to show)
  done/       completed/closed                 -> done
```

Committed (`open`, `graduated`, `blocked`) items show in `aw attention`; uncommitted `parked` maybes
are tracked but hidden until `aw attention --all`. This is the three-tier model: committed work
needs attention; maybes stay quiet; pure context or notes are NOT backlog items (they stay in
`TODO.md`'s Notes).

`graduated` is the honest middle state for an item whose DESIGN is finished and handed off (a plan
or spec linked to this item via `from_backlog`, set with `--from-backlog <id6>`) but whose code is
not yet written. Without it the lifecycle is effectively binary: such an item would either sit at
`open`, indistinguishable from work nobody has touched, or be closed `done`, which falsely claims
implementation and drops any release gate. A `graduated` item deliberately still counts as an
outstanding release blocker, and reaching `done` still requires a handoff, cited evidence, or an
explicit de-gate.

## Item format and metadata log

All `aw`-owned metadata and event history for a backlog item live in its tracked, append-only JSONL
event log at `.aw/records/meta/<id6>.jsonl` (spec `45xew-rij49` 4.1-4.2). Inspect current fields and full
history with `aw show <id6>` and `aw show <id6> --history` (never hand-edit the log or the
front-matter mirror).

The `.backlog.md` file carries a compact two-key YAML front-matter mirror (`id` and `status`), the
`<!-- aw-managed: ... -->` banner, an H1 title, and the free-prose body (no metadata bullet block
and no `## Workflow history` section):

```markdown
---
id: <id6>
status: open
---
<!-- aw-managed: metadata lives in .aw/records/meta/<id6>.jsonl; use `aw show <id6>`; agents read .aw/AGENT_QUICKSTART.md -->
# <Title>

<free prose body>
```

The logged fields stored in `.aw/records/meta/<id6>.jsonl` are: `id`, `status` (`open`, `graduated`,
`blocked`, `parked`, `done`), `set`, `order`, `priority` (`high`, `medium`, `low`), `work_kind`
(`bug`, `feature`, `chore`, `security`, `followup`), `short_description` (one line, at most 300
characters), `gate_kind` and `gate_ref` (plus optional `gate_summary`, when `blocked`),
`graduated_to` (optional, multi-valued), `blocks_release`, `release_exempt_kind` and
`release_exempt_ref` (optional exemption pair), and `close_evidence` (written by the setter on an
evidence-satisfied `done` close).

Status is mirrored by both the disposition directory and the front-matter `status` line, and both
must agree with the replayed state of `.aw/records/meta/<id6>.jsonl` (checked by `aw check meta` and
`aw backlog check`; deterministic mirror drift is repaired by `aw meta repair <id6>`).

The work-nature field is `work_kind` (passed via `--work-kind`; in the legacy pre-cutover bullet
format it was spelled `- Work-Kind:`, after replacing an even earlier `- Kind:` spelling). Unlike
plans and specs, where `work_kind` is optional at drafting, backlog REQUIRES it at creation:
`aw backlog new` requires both `--priority` and `--work-kind`, and an invalid value is a
`backlog.kind-invalid` error.

Choosing `--work-kind bug` also sets a RELEASE GATE: a live `bug` item must carry `blocks_release`
(set via `--blocks-release <release-id6|next>`) or record a typed exemption via
`--release-exempt-kind` and `--release-exempt-ref`, because we do not ship known bugs. The rule,
what counts as a bug (including when a slow-but-correct path does), and its two limits are stated in
`AGENTS.md` under "Every live bug gates the next release"; read it there rather than here, so the
policy has one home.

The logged `close_evidence` field records the in-tree artifact path cited with `--evidence <path>`
to satisfy a release gate on a `done` close. Five properties define its contract:

1. Written by the tool, never by hand: it is an attestation that a specific citation was resolved
   and accepted by the close predicate, so hand-editing it would forge the acceptance (the same rule
   `AGENTS.md` states for review `readiness`).
2. Retained in the item's log forever, since the close it records is permanent.
3. Not a blocked-by gate field, so it is never cleared by a status transition.
4. Stored as a repo-relative path, because the record is read from other checkouts and because an
   absolute path would carry a machine path into a tracked file.
5. Written by both setter spellings (`aw backlog set <path> --status done` and
   `aw backlog set done <selector>`), so the field's presence is a fact about the close and not
   about which command a caller happened to type.

It is named `close_evidence` rather than `gate_evidence` because the `gate_*` fields (`gate_kind`,
`gate_ref`, and `gate_summary`) belong to the `blocked` state and are cleared when an item leaves
`blocked`.

### Citing maintainer rulings (answer to backlog `37pax-yod28`)

A maintainer ruling is cited by passing `--gate-kind decision --gate-ref D<n>` (or additive-suffixed
`D<n>[a-z]*`, for example `D22b`) pointing to an existing heading in `DECISIONS.md`. The ref is both
shape-validated (`attention_contract.validate_gate_ref`) and resolved against actual headings
(`check.decision-ref-dangling` in `check_engine`).

Backlog `37pax-yod28` asked how maintainer rulings should be tracked and offered three options, each
evaluated and decided as follows:

- Option (a) (a new `decisions/` records tree with its own lifecycle, checker, CLI surface, and
  `aw attention` mapping): REFUSED. Adding a whole new record class creates a large permanent
  maintenance surface for a reference that `gate_kind: decision` already expresses in one field.
- Option (b) (a convention that a ruling must be written onto the governed artifact's fields
  immediately): ADOPTED WHERE APPLICABLE, but INSUFFICIENT AS A GENERAL MECHANISM. This is already
  the shipped convention for `priority` and `work_kind` (decided where work is first recorded,
  enforced in code at `backlog.run_new` and `ipd_authoring`). However, it cannot cover rulings on
  artifacts whose fields have no dedicated slot for the decision.
- Option (c) (a backlog item per decided artifact): REFUSED AS A GENERAL MECHANISM. Creating a
  separate backlog item per decided artifact multiplies records per decision (for example 15 items
  for one ruling) and does not scale. While a blocked backlog item can carry `gate_kind: decision`
  when work is genuinely blocked, it is not the general carrier for rulings.

Scope boundary: this mechanism makes a ruling CITABLE and its citation RESOLVABLE. It does NOT
verify that a ruling was APPLIED to the artifacts it names.

Portability limit: `DECISIONS.md` is this repository's own local log and is NOT installed into
managed target repositories. Consequently, `gate_kind: decision` RESOLVES only in this repository.
In a managed target repository, citing a ruling gets shape validation only and no resolution,
because the resolution sweep is suppressed entirely when `DECISIONS.md` is absent to prevent false
positives.

## Verbs

- `aw backlog new --summary ... --priority ... --work-kind ... [--status --set --slug --gate-kind --gate-ref --blocks-release --body] [--apply]`
  create a conformant item (dry-run by default; owns the clustering filename, two-key front-matter
  mirror, and `.aw/records/meta/<id6>.jsonl` creation event).
- `aw backlog set <status> <id6|setid|fname>...` (or `aw backlog set <path> --status <status>`)
  transition status (appends a `transition` event to `.aw/records/meta/<id6>.jsonl`, updates the
  front-matter `status` mirror, and moves the file between disposition directories); moving to
  `blocked` requires `--gate-kind` and `--gate-ref`. Confirmation and commit semantics are shared
  across every setter and documented in `.aw/records/plans/README.md`; read them there rather than
  here, so the policy has one home.
- `aw backlog note <id6|fname|path> --message "..."` append a `note` event to the item's metadata
  log WITHOUT changing the item's status and without moving its file. Use this whenever the intent
  is to record a reason, a decision, or a finding on an item. Reach for `set` only when the status
  actually changes: a same-status `set` is a transition call doing an annotation's job.
- `aw describe <id6> (--summary "<text>" | --clear) [--apply]` set or clear the item's
  `short_description` without changing status.
- `aw show <id6>` and `aw show <id6> --history` inspect the item's replayed metadata and full
  sequence-ordered event history.
- `aw backlog check [--agent]` validate the backlog tree fail-closed (valid enums, status mirrors
  directory, gate present-and-valid iff blocked, unique `id6`, nonempty summary, `gate_summary`
  present only when blocked and within safe bounds). Run `aw check meta` to verify log-to-mirror
  alignment and `aw meta repair <id6>` to repair deterministic drift.

Event history is stored in `.aw/records/meta/<id6>.jsonl`, which is tracked in git and therefore
survives every clone. The legacy gitignored history.jsonl sidecar under `.aw/records/` was imported into
the per-artifact logs and retired at the metadata cutover.

## Legal status transitions

Status moves are validated against an enumerated transition table, with `BACKLOG_TRANSITIONS` in
`agent_workflows.attention_contract` as its single authority. Both setter spellings
(`aw backlog set <status> <selector>` and `aw backlog set <path> --status <status>`) enforce this
table and fail closed with exit code 1 on an unenumerated move.

Permitted moves:

- `open` -> `graduated`, `blocked`, `parked`, `done`
- `graduated` -> `open`, `blocked`, `parked`, `done`
- `blocked` -> `open`, `graduated`, `parked`, `done`
- `parked` -> `open`, `blocked`
- `done` -> `open`, `graduated`

Refused moves:

- `parked -> done` and `parked -> graduated`: parked items are deliberate set-asides and must be
  reopened to `open` before design handoff or completion, recording the activation in the log.
- `done -> blocked` and `done -> parked`: a completed item cannot be directly re-blocked or
  re-parked in place without reopening.

### Reopen policy and transition authority

A `done` item may be reopened to `open` or `graduated` as a corrective move. This is deliberate
policy rather than an oversight. Reopening to `open` is required by the release gate contract
(reopening a closed bug re-defaults its release gate) and is pinned by tests in
`tests/test_backlog_gate_follows_status.py`. Reopening to `graduated` supports situations where
partial deliverables landed and active plan handoff continues.

Backlog transitions carry no authority attestation requirement (such as `--by-human`). This is
deliberate and measured rather than an omission: automation legitimately performs three of the five
backlog target statuses (`->graduated`, `->open`, `->done`), so an attestation requirement would
obstruct the runner's own prescribed path. The `--allow-terminal-reopen` flag is accepted on
`aw backlog set` for CLI consistency but is inert for backlog items; terminal reopens require no
override flag.

The real controls on backlog transitions are:

1. The release-gate close predicate on `->done` (`check_engine.evaluate_blocking_close`), which
   requires an executed carrier handoff, satisfied evidence citation (where a cited plan must be
   executed and a cited spec must be implemented; non-executed plans and non-implemented specs are
   refused), or explicit de-gating (`--blocks-release -`).
2. The typed gate pair (`--gate-kind` and `--gate-ref`) required when transitioning into `blocked`.
3. The enumerated `BACKLOG_TRANSITIONS` legality table described above.
4. The append-only event record in `.aw/records/meta/<id6>.jsonl` (which records the structured
   `actor` object and transition message).

For the full ruling, rationale, and limits, see `DECISIONS.md` entry D161.

## Promotion to a plan

When a backlog item becomes committed execution work, author an IPD with
`aw ipd scaffold --from-backlog <item-id6> ... --apply` (which links `from_backlog` and inherits
`priority`, `work_kind`, and `blocks_release`), then transition the item to `graduated` via
`aw backlog set graduated <item> --graduated-to <setid> --message "graduated into <setid>"`. Once
the plan executes (or, for a multi-carrier item, once every `from_backlog` carrier, gated or not,
executes), close the item as `done` via `aw backlog set done <item>`. The backlog captured the
intent; the plan owns execution.

Record what the item became with `--graduated-to <setid>`, the FORWARD half of the graduation link:

```sh
aw backlog set graduated <item> --graduated-to <setid> --message "graduated into <setid>"
```

The two halves point in opposite directions and both are worth having. The plan records
`from_backlog` (set via `--from-backlog <id6>` on `aw ipd scaffold` or `aw ipd set`) naming the ONE
item it came from; a value naming more than one source is refused by `check.from-backlog-malformed`
rather than silently ignored, and `-` clears the field. The backlog item records `graduated_to`
naming the whole plan Set it became, so either end answers "what is the other end of this handoff?"
without scanning the corpus. The asymmetry is deliberate: a child plan has exactly one source, while
a source generates a whole Set (an orchestrator plus its children), which a single plan `id6` could
not name.

The `graduated_to` field is OPTIONAL and MULTI-VALUED. Several setids are separated by commas,
because a source may graduate more than once over its life; `-` clears the field. `aw check all`
reports an entry naming no real plan Set (`check.graduated-to-dangling`), a value that is not a
valid setid at all (`check.graduated-to-malformed`), and a setid listed twice
(`check.graduated-to-duplicate`, a warning). A setid resolves if ANY plan carries it in ANY
lifecycle directory, terminal ones included, so a link keeps resolving after the work it names is
finished.

The same field and the same flag exist on specs, since a spec is an equally valid graduation source.

Do NOT hand-name backlog files or hand-edit metadata logs or front matter; use the verbs.
