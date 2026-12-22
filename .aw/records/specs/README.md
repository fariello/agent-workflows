# .aw/records/specs/

Design specifications and RFC-style documents. This is the `spec` workflow's home for detailed
proposals that are larger than an IPD and describe a design or contract before implementation.

**Before creating or editing a spec, read this README.** Create new specs with
`aw specs new --title "..." --slug <slug> [--summary "<one-line summary>"] --apply`, which mints a
unique `id6`, writes `YYYYMMDD-<id6>-01-<id6>-<slug>.spec.md` with its two-key YAML front-matter
mirror (`id` and `status`) and `<!-- aw-managed: ... -->` banner, and initializes its append-only
metadata log at `.aw/records/meta/<id6>.jsonl`. Change status or metadata only through
`aw specs set`, `aw specs note`, and `aw describe` (never hand-name files or hand-edit
`.aw/records/meta/<id6>.jsonl` or YAML front matter). Any pre-cutover legacy
`YYYYMMDD-HHMM-NN-<slug>.spec.md` names are migrated to the clustered grammar by `aw migrate metadata`
(or converted individually with `aw rename specs <legacy> --to-id6`). When a spec cites repository
code or documentation, use durable anchors (`path::Symbol`, `path#Heading`, or `path` "text";
line numbers are hints only) and verify citations with `aw check citations`.

Specs describe intended design and rationale. When a spec is implemented, the implementation plan
(IPD) and its walkthrough carry the execution record; the spec remains as the design reference.

## Status subdirectories and layout

Specs are partitioned into status subdirectories reflecting their lifecycle state. The directory
location always agrees with the spec's logged `status` in `.aw/records/meta/<id6>.jsonl` and its
two-key front-matter mirror (`id` and `status`):

- `draft/`: Initial spec draft in progress.
- `to-review/`: Ready for peer or maintainer review.
- `reviewed/`: Review completed and signed off.
- `approved/`: Approved by human attestation (ready for implementation).
- `implementing/`: Currently being implemented by an active plan Set.
- `implemented/`: Terminal state; implementation verified and completed.
- `deferred/`: Blocked on a decision or external condition (requires typed `gate_kind` and `gate_ref`,
  set via `--gate-kind` and `--gate-ref`).
- `parked/`: Inactive or paused indefinitely.
- `superseded/`: Terminal state; superseded by a successor design specification.

Location agrees with status. The status setters (`aw spec set <status> <id6|setid|fname>...`,
`aw specs set <path> --status <enum>`, and `aw set <status> <selector>`) append the `transition`
event to `.aw/records/meta/<id6>.jsonl`, update the front-matter `status` mirror, and relocate the
file to the matching directory. Confirmation and commit semantics are shared across every `set`
spelling; see `.aw/records/plans/README.md` for the full contract. Note that transitioning a
`to-review` spec to `reviewed` requires at least one gate `review` event in the spec's metadata log
(recorded by `aw meta log-review` alongside a conforming review file in `.aw/records/reviews/` whose
front matter names `subject: <spec-id6>` and `subject_type: spec`). That validation gate exits 1
before confirmation, so passing `--yes` will not bypass it.

SETID LENGTH IS BOUNDED (catalog invariant I-17, spec `53kus-woy60` N8). A setid of 14 characters or
fewer is strongly preferred, a setid over 14 characters is a WARNING, and a setid over 24 characters
is REFUSED: the `--set`-taking verbs (`aw ipd scaffold`, `aw backlog new`, `aw research new`,
`aw group`) reject an over-length value, and `aw check` reports `check.setid-length-warn` /
`check.setid-length-error`. Grandfathering is PER ARTIFACT against the `cutovers.setid_length`
boundary stamped into `.aw/config/project.json` on install or update, so an artifact older than that
boundary keeps its long setid while a NEW artifact is judged. The intended consequence is that a new
artifact may NOT join an existing long-setid topic after the cutover; regroup the topic under a
shorter setid instead.

## Status and history (owned by `aw specs` and `.aw/records/meta/`)

A spec's authoritative metadata and sequence-ordered event history live in its tracked log at
`.aw/records/meta/<id6>.jsonl` (spec `45xew-rij49` 4.1-4.2). The `.spec.md` file carries only the two-key
YAML front-matter mirror (`id` and `status`) and the `<!-- aw-managed: ... -->` banner; it carries
no metadata bullet block and no `## Workflow history` section. Inspect current metadata and full
history with `aw show <id6>` and `aw show <id6> --history`, and update the one-line description with
`aw describe <id6> --summary "<text>" --apply`.

The closed status enum and its cross-tree attention class (see `aw attention`):

`draft` (ready) -> `to-review` (ready) -> `reviewed` (ready) -> `approved` (ready) -> `implementing`
(active) -> `implemented` (done); plus `deferred` (blocked, MUST carry typed `gate_kind` and
`gate_ref` set via `--gate-kind` and `--gate-ref`), `parked` (parked), and `superseded` (parked).
Authority is tracked separately with the optional logged boolean field `canonical` (a spec can be
authoritative and unimplemented); `canonical` is NOT a status.

## What a spec graduated into (`graduated_to`)

A spec may carry an optional logged `graduated_to` list naming the plan Set or Sets it became, so a
spec-first graduation is machine-readable from the spec end as well as from the plan end. Write it
with the setter rather than by hand:

```sh
aw spec set implementing <id6> --graduated-to <setid>
```

It is the FORWARD half of the same link a plan records backwards as `from_spec` (set on the plan via
`aw ipd set <status> <plan-id6> --from-spec <spec-id6>`). The two directions are shaped differently
on purpose: a plan names the ONE spec it came from, while a spec names the whole Set it generated
(an orchestrator plus its children), which no single plan `id6` could name.

The field is OPTIONAL and MULTI-VALUED, because a spec may spawn more than one plan Set over its
life: separate setids with commas, and pass `-` to clear. `aw check all` reports an entry naming no
real plan Set (`check.graduated-to-dangling`), a value that is not a valid setid
(`check.graduated-to-malformed`), and a repeated setid (`check.graduated-to-duplicate`, a warning).
A setid resolves if any plan carries it in any lifecycle directory, terminal ones included, so the
link keeps resolving once the work is done. Backlog items carry the same field; see
`.aw/records/backlog/README.md`.

Do NOT hand-edit `.aw/records/meta/<id6>.jsonl` or the front-matter mirror. Use the owner verbs
(they validate the transition, the anti-self-approval floor, and typed gates, then write the event
log, update the mirror, and relocate the file):

- `aw spec set <status> <id6|setid|fname>...` (or `aw specs set <path> --status <enum> [--message <text>]`):
  transition status; an agent records human approval with `--by-human` as an explicit attested speed
  bump. `aw` deterministically advances completed specifications to `implemented` with cited
  executed-IPD evidence when their final linked plan or orchestrator finishes (governed by policy
  condition `C-7`), while managed worker lanes (`AW_EXECUTION_ROLE=worker`, invariant `C-8`) remain
  barred from setting `implemented` directly even with `--evidence`.
- `aw specs note <selector> --message <text>`: append a `note` event to the spec's metadata log
  without changing status (accepts an id6, filename, stem, or path).
- `aw specs check [path|id6]`: validate one spec by file path or id6 selector, or validate all specs fail-closed.
- `aw check meta` / `aw meta repair <id6>`: detect and repair log-to-mirror drift.

`aw attention` surfaces every spec's attention class across the repo. See `aw specs --help`,
`aw show --help`, and `aw attention --help`.
