# .aw/records/plans/

Your Implementation Plan Documents (IPDs), organized by lifecycle state. Plan files use the uniform
clustering grammar `YYYYMMDD-<set-id>-<NN>-<id6>-<slug>.ipd.md` (the creating machine's local date;
`<set-id>` is the Set identifier; `<NN>` is a two-digit order within the Set, with `00` reserved for
an orchestrator plan and `01+` for child plans; `<id6>` is the stable 6-character base36 identifier;
`<slug>` is lowercase kebab-case).

**Before creating or editing a plan, read this README.** Use `aw ipd scaffold`, `aw ipd quick`,
`aw ipd set`, `aw group plans`, `aw rename plans`, `aw meta log-review`, and `aw ipd finalize` rather
than hand-naming files or hand-editing `.aw/records/meta/<id6>.jsonl` or YAML front matter. When a
plan cites repository code or documentation, use durable anchors (`path::Symbol`, `path#Heading`, or
`path` "text"; line numbers are hints only) and verify citations with `aw check citations`.

The lifecycle directories:

- **`pending/`** - new, under review, or approved for execution.
- **`executed/`** - implemented, verified, and finalized (terminal; `done/` is an accepted alias).
- **`superseded/`** - replaced by a later plan; kept for the record (terminal).
- **`not-executed/`** - deliberately decided against, with no replacement (terminal).
- **`reusable/`** - recurring plans run repeatedly (not a terminal state).

**Never file an un-run plan in `executed/`** (that falsely claims it was implemented). Retire a plan
with `aw ipd set superseded <id6> -m "<reason>"` or `aw ipd set not-executed <id6> -m "<reason>"`
(which record the transition in the metadata log, update the front-matter `status` mirror, and move
the file into `superseded/` or `not-executed/`). For `superseded` transitions, `aw ipd set superseded`
automatically inserts a `> RETIRED YYYY-MM-DD: <reason>` banner directly below the `# IPD:` heading
(falling back to `> RETIRED YYYY-MM-DD: superseded` when `-m` is omitted, and skipping insertion if a
`RETIRED` banner is already present). **Never silently delete a plan** - retiring preserves the record
and the reason.

**Private/brain-dir plans MUST be mirrored here.** If an agent keeps a plan/IPD in a private, hidden,
or tool-internal "brain", memory, or scratch directory (for example Antigravity/Gemini), it MUST also
keep an exact, conventions-compliant copy under `.aw/records/plans/` and move THAT copy through the
lifecycle with `aw` commands; the tracked copy is the source of truth and the private copy is
disposable. (Also stated in the always-loaded `AGENTS.md` managed block.)

## Metadata log, front-matter mirror, and status

All `aw`-owned metadata and event history for a plan live in its tracked, append-only JSONL event
log at `.aw/records/meta/<id6>.jsonl` (spec `45xew-rij49` 4.1-4.2). Inspect a plan's current metadata and
full sequence-ordered history with:

```sh
aw show <id6>
aw show <id6> --history
aw show <id6> --format json
```

The `.ipd.md` file itself carries a compact two-key YAML front-matter mirror (`id` and `status`) and
a single `<!-- aw-managed: ... -->` banner pointing to `.aw/records/meta/<id6>.jsonl`. Plans carry
no metadata bullet block and no `## Workflow history` section; never hand-edit `.aw/records/meta/<id6>.jsonl`
or the front-matter mirror. Check mirror and log integrity with `aw check meta`, and repair
deterministic drift with `aw meta repair <id6>`.

The DIRECTORY records a plan's disposition (above); the logged `status` (mirrored in front matter)
records its lifecycle stage:

- `draft` - a stub or partial; not ready to review or execute.
- `to-review` - complete enough to critique; ready for `/aw-plan-review` or a human. A normally-drafted
  plan is born here; use `draft` only for an explicit "capture now, finish later" stub.
- `reviewed` - `/aw-plan-review` done and revisions applied; awaiting human sign-off.
- `approved` - a human signed off via `aw ipd set approved <id6> --by-human`; ready to execute.
  `ipd:*->approved` is `contract-closed` to automated actors (`96neb-muh63` Section 6.4); no
  `lifecycle_automation_policy` entry or `--policy-allow` flag can open it.
- `auto-approved` - ready to execute, cleared by an automated checker (for example `/aw-verify-execution`
  or a runner's opt-in `--full-auto`) rather than a human; used for low-complexity mechanical
  correctives (D65) and governed by `.aw/config/project.json` `lifecycle_automation_policy`. NOT
  human approval, and it never carries a human `approval` attestation; set only by an automated
  checker, never by an executor fast-tracking its own work. Every automated advance remains
  distinguishable via `auto-approved` (where applicable), an automated `actor` string, and recorded
  effective loosening overrides in `.aw/records/meta/<id6>.jsonl`.
- Terminal (`executed`, `superseded`, `not-executed`) mirrors the directory; `reusable` is standing.

### Review attestations (`readiness` and `review_depth`)

A plan's structured `readiness` (`go`, `go-pending-approval`, or `no-go`) and `review_depth`
(`simple`, `standard`, `complex`, or `orchestrator`) are event-owned attestations in
`.aw/records/meta/<id6>.jsonl`. They are written ONLY by a gate `review` event via
`aw meta log-review` (during `/aw-plan-review` or `aw ipd recheck-readiness`), replacing the legacy
hand-written `- Readiness:` and `- Review-Depth:` bullets and `## Workflow history` review lines. A
generic `set` of `readiness` or `review_depth` is refused by the writer and loader (spec `45xew-rij49`
4.2, 4.4).

- `readiness` states what the review concluded; `status` states where the plan is in the lifecycle.
  They are independent, and `readiness: go-pending-approval` is never by itself permission to execute.
- Absence means no gate review verdict has been recorded (which is expected at `draft` or
  `to-review`, and after `/aw-plan-review`'s R6 exhaustion path when a review declines to conclude).
  `IPD-M113` requires a valid recorded `readiness` once a plan reaches `reviewed`, `approved`, or
  `auto-approved`.
- Leaving `approved` clears `approval` in the same append, and stepping backward to `draft` or
  `to-review` clears `readiness` in the same append.
- Never forge another role's attestation field; use `aw meta log-review` for review verdicts,
  `aw ipd coverage` for orchestrator coverage events, and `aw ipd set approved <id6> --by-human` for
  human approval.

`priority` and `work_kind` are decided where the work is first recorded (the shipped maintainer
ruling of 2026-09-24 that `backlog.run_new` and `ipd_authoring` enforce). Pass `--priority` and
`--work-kind` (or inherit them with `--from-backlog <id6>`) to `aw ipd scaffold`, or update them
with `aw ipd set`. Once a plan is terminal its fields are not backfilled, because
`attention.release_blockers` excludes terminal artifacts before reading `blocks_release` and because
`AGENTS.md` states the release-gate rule governs live items only (decided in backlog `76bem-vay58`).

### Transitioning status and updating fields

To transition a plan's status, update logged fields, and move the file between disposition
directories, use `aw ipd set` or `aw set`:

```sh
aw ipd set <status> <id6|setid|fname>...
aw set approved <id6|setid|fname>... --by-human -m "<message>"
aw describe <id6> --summary "<one-line description>" --apply
```

Type-specific flags on `aw ipd set` include `--from-backlog <id6>`, `--from-spec <id6>`,
`--blocks-release <release-id6|next|->`, `--priority <low|medium|high|->`,
`--work-kind <bug|feature|chore|security|followup|->`, `--attended <required|->`,
`--main-checkout <required|->`, and `--local-inputs <paths|->` (comma-separated repo-relative file
paths). `aw set` accepts `--attended`, `--main-checkout`, and `--local-inputs` when targeting plans,
and `aw ipd scaffold` accepts `--attended required`, `--main-checkout required`, and
`--local-inputs <paths>` when creating a plan. For a single plan selector, `aw ipd set` allows
omitting the status when updating execution metadata (for example,
`aw ipd set --attended required <id6>`, `aw ipd set --main-checkout required <id6>`, or
`aw ipd set --local-inputs <paths> <id6>`). Setting `--main-checkout required` requires
`attended: required`, and clearing `--attended -` while `main_checkout: required` is active is
refused unless `--main-checkout -` is passed in the same command. To add a note without changing
status, run a same-status `aw ipd set <current-status> <id6> -m "<note>"`.

Choose `local_inputs` over `main_checkout: required` whenever a plan only needs specific gitignored
files from the main checkout (such as local history or durable state files). Plans declaring
`local_inputs` (whether attended or unattended) remain in isolated lane worktrees: the runner or
`aw work begin` validates every declared path, stages read-only (`0444`) copies with a SHA-256
manifest (`.aw/state/local-inputs-staged.json`) before prompt build and launch, and fails closed if
any declared file is missing, tracked, or invalid. Use `main_checkout: required` (paired with
`attended: required`) only when the plan itself must execute directly in the main checkout (for
example, a cutover or branch operation that cannot run in a lane worktree). It disables worktree
isolation in `aw agy run`, `aw oc run`, and `aw work begin`, and fails closed before launch unless
the tracked base is clean (even under `--no-self-finalize`), no active or unprobeable peer driver is
running, and (in runners) the execution profile is not `hardened`. Ordinary `attended: required`
plans without `main_checkout: required` remain isolated in their own lane worktrees.

Status transitions also consult `.aw/config/project.json` `lifecycle_automation_policy` through the
shared predicate (`agent_workflows/lifecycle_policy.py::evaluate_transition`, spec `96neb-muh63`).
All plan transition verbs (`aw ipd set`, `aw set`, `aw approve`, and `aw ipd finalize`) accept
repeatable `--policy-allow KEY` (loosening a `policy-closed` transition or POLICY condition
`C-1`/`C-2`/`C-3`/`C-5`/`C-6`/`C-7` for that call) and `--policy-deny KEY` (tightening, applying to
every caller and winning over `--policy-allow` on conflict). Only an effective `--policy-allow` that
actually opened a closed rule is recorded in `.aw/records/meta/<id6>.jsonl` (folded into the `actor`
string, noted in the transition message, and listed as `"policy-allow"` in `overrides` /
`event_overrides`, inspected via `aw show <id6> --history`); `--policy-deny` is never recorded in
history and is preserved by suggested retry commands. Contract-closed transitions (`ipd:*->approved`)
and Section 4.1 invariants (such as the `C-3` unfixed review-finding floor, `C-4` stale begin
receipts, `C-5` out-of-scope reason demand, `C-8` role/holder containment, `C-9` actor validity, and
automated distinguishability) cannot be opened by configuration or CLI overrides. See
`docs/artifact-lifecycles.md` Section 9 and `docs/cli-output-contract.md` Section 18 for the full
policy configuration, refusal wording, and `check.lifecycle-policy-config-invalid` diagnostics.

Status transitions share confirmation and commit semantics across all setter spellings: (1) a
flagless call writes the log event, updates the front-matter mirror, and relocates the file, then
offers to commit on a TTY (a no-op when non-interactive); (2) `--yes` on a human-mode call writes
and commits without asking, while `--yes` alongside `--agent` or `--json` confirms only and commits
nothing; (3) `--no-commit` writes and commits nothing; (4) `--dry-run` previews and writes nothing;
(5) an `--agent` or `--json` caller refuses at exit 2 with
`confirmation required (--yes needed to execute mutation)` and changes nothing until passed `--yes`
or `--dry-run`. An earlier validation gate preempts confirmation, exiting 1 naming the gate so
`--yes` cannot bypass it.

### Quick-pipeline authoring (Part 1)

For small, low-risk edits, you may create a child plan directly without filing a backlog item or
running a backlog graduation turn (spec `96kuv-bif43`, Part 1):

```sh
aw ipd quick --title "Fix typo in CLI help" --set clihelp \
    --work-kind bug --priority low --author <agent-or-name> \
    --scope "agent_workflows/cli.py" --apply
```

`aw ipd scaffold --quick` is an alias backed by the same implementation (accepting `--scope` as an
alias for `--scope-paths` and omitting `--kind` and `--order` in quick mode). Both commands:

- Create a `pending/` child plan (`plan_role: child`, `status: draft`, `pipeline: quick`) with the
  full conformant IPD skeleton (`E-*`/`V-*` checklists and approval gate) and no `from_backlog`
  field.
- Assign the lowest unused child Order (`>= 1`) across all disposition directories in `--set` when
  `--order` is omitted, preventing duplicate Orders in a Set.
- Decide `blocks_release` through `backlog.decide_gate_default`: a work kind in
  `release_gate_work_kinds` (default `bug`) receives `blocks_release: next` when a single planned
  release exists, or writes ungated with the default notice when no planned release exists. Pass an
  explicit `--blocks-release <release-id6|next>` to set a specific gate, or pass
  `--blocks-release -` to file ungated intentionally.
- Refuse at creation time (exit 2, zero files written, never falling back to `standard`) if the
  request violates any creation-time admission rule (orchestrator role, `--attended required`,
  `--main-checkout required`, or any `--scope` violation).

#### The `pipeline` metadata field and Section 3.2 admission limits

`pipeline` is an optional recognized metadata field in `.aw/records/meta/<id6>.jsonl` with closed
values `standard` and `quick` (absent defaults to `standard`). Any present value outside
`{"standard", "quick"}` fails `aw ipd lint` with an `IPD-M104` error.

The quick pipeline enforces eight mechanical admission rules from spec `96kuv-bif43` Section 3.2
(`agent_workflows/quick_pipeline.py`):

1. **Child role only:** `plan_role` must be `child` (never `orchestrator`).
2. **No open blocking questions:** no unresolved `Blocking: yes` question (Markdown or structured
   `v2`).
3. **Unattended execution:** `attended` must not be `required` (and `main_checkout` must not be
   `required`).
4. **No specification edits:** no entry in `scope_paths` may end with `.spec.md`.
5. **No guarded modules:** no entry in `scope_paths` may match `quickpipe.excluded_paths` in
   `.aw/config/project.json`. Entries are normalized repo-relative POSIX paths; an entry ending in
   `/` matches every path under that directory, and any other entry matches that exact path. The
   package default is empty (`[]`); this repository seeds it with the seven guarded modules
   (`agent_workflows/leak_sanitizer.py`, `agent_workflows/local_leaks.py`,
   `agent_workflows/git_commit_helper.py`, `agent_workflows/commit_lock.py`,
   `agent_workflows/lane_containment.py`, `agent_workflows/egress_policy.py`, and
   `agent_workflows/host_sandbox_profile.py`).
6. **Explicit scope:** `scope_paths` must be non-empty, not the scaffold `TODO` placeholder, and
   not `grandfathered`.
7. **Strict item count:** at most 2 `E-*` items and at most 1 `### Task group` heading.
8. **Strict path count and literal paths:** at most 3 distinct entries in `scope_paths`, and every
   entry must be a literal repo-relative path without `*`, `?`, `[`, `]`, or a leading `:` (no
   globs, no git pathspec magic, no absolute paths, no Windows drive prefixes, and no `..` parent
   traversal).

`pipeline: quick` records author intent and bypasses no review, approval, or finalize gate. If a
`pipeline: quick` plan is edited after creation so that it violates any Section 3.2 rule,
`aw ipd lint` reports a visible, non-blocking `IPD-M114` advisory naming the rule and noting that
the plan will take the standard pipeline; pre-existing lint errors (such as `IPD-Q501` for an open
blocking question) remain unchanged.

#### Plan-side bug release-gate check (`check.live-plan-bug-ungated`)

`aw check` and `aw check release-gates` enforce `check.live-plan-bug-ungated` (`error` severity,
invariant `I-07`) across every plan under `.aw/records/plans/pending/`, whether `pipeline` is
`quick` or `standard`. Any pending plan whose `work_kind` is in `release_gate_work_kinds` (default
`bug`) and which carries neither `blocks_release` nor a valid typed release exemption is flagged
with recovery guidance (`aw ipd set <status> <id6> --blocks-release next`). Plans in `executed/`,
`superseded/`, `not-executed/`, and `reusable/` are never flagged.

### Set-shared baselines across isolated lanes

When an earlier child plan in a Set captures comparison baselines that later child plans in the same
Set must read, store those files under `.aw/state/set-baselines/<set_id>/` inside the lane worktree
(for example, `.aw/state/set-baselines/<set_id>/<producer-id6>/baseline.json`). Do NOT store
cross-plan comparison baselines under unshared `.aw/state/<id6>/` paths: `.aw/state/` is gitignored
and local to each isolated lane worktree, so files written under `.aw/state/<id6>/` are absent from
later lanes and force later plans to rebuild them.

The Set-shared baseline lifecycle is automatic for isolated lanes (spec `50wuq-buw14` R5.8,
`DECISIONS.md` D179):

1. **Pre-launch staging:** Before an isolated execute turn launches in `aw oc run`, `aw agy run`, or
   `aw work begin`, the driver copies every existing regular baseline file from the Set's shared
   control-state store (`ipd_lifecycle.control_state_dir(repo, "set-baselines", set_id)`) into the
   lane at `.aw/state/set-baselines/<set_id>/` as link-independent read-only (`0444`) files and
   writes `.aw/state/set-baselines-staged.json` with SHA-256 digests. Invalid shared-store entries
   (such as symlinks, non-regular files, or git-tracked destination collisions) fail closed before
   launch and tear down a freshly created empty lane.
2. **Write-once promotion on clean integration:** When an isolated execute lane integrates cleanly
   to `main` (direct integration in `execute_item_core`, deferred retry in
   `retry_deferred_integrations`, or manual reintegration in `reintegrate_lane`), the driver
   promotes newly created regular files under `.aw/state/set-baselines/<set_id>/` write-once
   (`0644`) into the Set's shared store under a per-Set lock and writes
   `.aw/state/set-baselines-promoted.json`. An existing shared file with the same SHA-256 succeeds
   idempotently. A modified pre-staged file or an existing shared file with a different SHA-256 is
   never overwritten; the driver records a conflict and preserves the lane on disk for inspection
   under R5.5. Failed, interrupted, or unintegrated lanes never promote baselines.
3. **Main-checkout opt-in:** Plans using `main_checkout: required` (paired with `attended: required`)
   disable worktree isolation and therefore skip Set baseline lane staging.

```mermaid
flowchart LR
    Store["Shared Set store (control_state_dir)"] --> Stage["Stage read-only (0444) into lane"]
    Stage --> Work["Worker reads baselines and writes new regular files"]
    Work --> Gate{"Lane integrates cleanly to main?"}
    Gate -- "No" --> Preserve["No promotion; preserve unpromoted files"]
    Gate -- "Yes" --> Promote["Write-once promotion (0644) under per-Set lock"]
    Promote --> Conflict{"Conflict or invalid file?"}
    Conflict -- "Yes" --> KeepLane["Keep shared store intact; preserve lane"]
    Conflict -- "No" --> Teardown["Clean R5.5 lane teardown"]
```

Choose the right input mechanism for your plan:

- Use **`.aw/state/set-baselines/<set_id>/`** for producer-to-consumer comparison baselines created
  and consumed by plans within the same Set. No plan metadata flag is required.
- Use **`local_inputs`** when an isolated plan needs specific pre-existing gitignored files from the
  main checkout outside the Set baseline store (for example, local history or durable state files).

## Structured open questions (`aw.question/v2`)

Record open questions that require a human decision as structured `aw.question/v2` records in the
plan's metadata log (`.aw/records/meta/<id6>.jsonl`), authored per `/aw-askme` (plain language,
verified evidence, concrete options, and a recommendation). Manage open questions with the `aw oq`
command family:

- `aw oq add <id6> --from-json <FILE|->`: add a structured `aw.question/v2` open question.
- `aw oq revise`: revise an existing open question in the plan's metadata log.
- `aw oq list` and `aw oq show`: list indexed open questions or display full details for a plan.
- `aw oq resolve` and `aw oq defer`: record a resolution or defer a non-blocking question with a
  revisit trigger.
- `aw oq check`: validate structured open questions across the repository or for one artifact.

Post-cutover plans must leave `## Open questions` as `None.` when there are no human decisions, and
must not write legacy Markdown `### OQ-*` blocks or non-human (`Owner: executor` or `Owner: agent`)
items (`IPD-Q503`).

## Durable carrier vocabulary for obligations

Every outstanding obligation in an IPD (an item in `## Deferred / out of scope (with reason)` or an
open or deferred question under `## Open questions`) must name a durable carrier before the plan
reaches terminal execution. These indented subfields live in the Markdown body prose (retained in
Markdown per spec `45xew-rij49` N3). Once a plan reaches `executed`, it classes `done` in `aw attention`,
so uncarried items would vanish from operational attention with no record.

The carrier gate recognizes three escapes:

1. **Handoff**: `- Carrier: <id6>`
   Names an open backlog item (file one with `aw backlog new`) or a pending plan. The referenced
   `id6` must resolve to a live, non-terminal record; a dangling `id6` or a terminal record
   (executed plan, completed backlog) is refused because nothing revisits it.
2. **Satisfied by evidence**: `- Carrier-Evidence: <in-tree artifact path>`
   Cites an in-tree artifact demonstrating the obligation is already addressed (for example, a prior
   executed plan). The path must resolve to a valid in-tree artifact. Walkthrough paths are
   explicitly refused because walkthroughs carry no lifecycle status (`tracked=False`) and are never
   scanned by `aw attention`.
3. **Explicitly declined**: `- Carrier-Declined: <reason>`
   Declines the obligation explicitly with a non-empty rationale explaining why it requires no
   carrier. The merit of the reason is judged by the reviewer during plan review.

### Discharged carriers and the Carrier-Evidence remedy

A carrier that reaches `done` (backlog) or `executed` (plans) before your plan finishes turns the
row into a refusal on purpose. A reader pointed at a closed item would assume the work is still
pending elsewhere rather than finished. This commonly arises in an ordered Set where a later sibling
plan declares an earlier sibling as a dependency and names it as a carrier.

When a carrier resolves to finished work, the pre-transition gate prints the exact
`- Carrier-Evidence: <path>` line to paste in place of `- Carrier:`. You may optionally explain the
context in the row's own prose; do not write an unparsed custom field for this note.

Do not use `Carrier-Declined` for work that has shipped. `Carrier-Declined` records an obligation as
needing no carrier, whereas finished work shipped and should cite evidence instead.

### Carrier records durable ownership, not a dispatch gate

`Carrier` records durable ownership and is NOT a dispatch gate. Nothing in the lifecycle makes a
plan wait for a carried question's answer: the pre-execution checkpoint refuses an open question
only when it carries `Blocking: yes`. An approved plan with an open, non-blocking carried question
can execute and reach `executed/` without waiting for the carrier.

To make a plan wait for a carried decision, declare the dependency explicitly with an edge:

```sh
aw ipd dependencies set <plan> state:backlog:<status>:<carrier>
```

`aw check plans` reports carried open questions that declare no dependency edge on their carrier
advisorily (`check.ipd-carrier-ungated` at `info` severity).

Beware the exact-status trap: `state:backlog:<status>:<carrier>` requires the carrier status to
match EXACTLY. An edge written against `done` refuses while the carrier is `graduated` (handed off
to a plan or spec, but code not yet written). Check the carrier's actual status with `aw attention`
or `aw show <carrier>` before setting the edge, so the plan does not block on a decision that has
already been handed off.

## Identity, sets, and the clustering filename grammar

Every plan carries a stable `id6` (a 6-character base36 citation handle that never changes across
renames or regrouping) and a Set grouping (`set` and `order`) stored in `.aw/records/meta/<id6>.jsonl`.
Cite a plan by its `id6`; the tooling resolves it through the metadata cache, so a plan can be
re-slugged or regrouped without breaking citations (plans-adopter, DECISIONS D124).

- `id` - the stable handle, minted by `aw ipd scaffold` (and mirrored in front matter).
- `set` - the terse Set identifier (a singleton is a Set of one, with no special-casing).
- `order` - the integer position within the Set (`0` for an orchestrator, `>= 1` for a child).

The plan FILENAME clusters by Set so members are adjacent in a name-sorted tree:
`YYYYMMDD-<set-id>-<NN>-<id6>-<slug>.ipd.md`. Do NOT hand-name plans or hand-edit metadata logs; use
`aw ipd scaffold`, `aw group plans`, `aw rename plans`, and `aw archive plans`.

KEEP A SETID SHORT. A setid of 14 characters or fewer is strongly preferred, a setid over 14
characters is a WARNING, and a setid over 24 characters is REFUSED: `aw ipd scaffold`, `aw backlog
new`, `aw research new`, and `aw group` all reject an over-length `--set`, and `aw check` reports
`check.setid-length-warn` / `check.setid-length-error`. A long setid hurts filename legibility,
breaks terminal formatting, and obscures the topic grouping the setid exists to express.
GRANDFATHERING IS PER ARTIFACT, against the `cutovers.setid_length` boundary stamped into
`.aw/config/project.json` when the toolkit is installed or updated. An artifact older than that
boundary keeps its long setid and reports nothing; a NEW artifact is judged. The intended
consequence, which is a real cost worth knowing before you hit it: a new artifact may NOT join an
existing long-setid topic after the cutover, so regroup the topic under a shorter setid instead.
Thresholds are configurable per repository under the optional `setids` key
(`warn_length`/`max_length`/`strict`), and `aw check --strict-setid-length` judges history too. Set
membership and order changes on a plan already in a terminal directory are a deliberate,
tool-driven, citation-safe act (the plan body and recorded execution history stay immutable;
`aw group plans` / `aw rename plans` append a `rename` event and update filename mirrors).

## The plans cache and monthly shards

- `aw index rebuild` rebuilds the local metadata cache `.aw/state/index.db` from the tracked event
  logs (`.aw/records/meta/*.jsonl`), including the `changed_paths` (indexed on `path`) and
  `plan_items` tables projected from `op: finalize` events. `aw index plans` is an alias of
  `aw index rebuild` (with no `--check` flag and no generated `INDEX` files) and prints one notice
  saying so. The cache is gitignored and disposable: deleting it changes no command output, because
  the next read rebuilds it from the logs. Query plans with `aw find plans` (including clone-safe
  `--changed-path <repo-relative-path>`, `--item-decision <verified|refused|accepted-with-override>`,
  and `--verifier-verdict <agrees|disagrees|not-checked|unrecognized>` filters that work on a
  `git clone --depth 1` without local `.aw/records/runs/` files), inspect tracked execution rows
  with `aw show <id6> --with-runs`, and inspect the board with `aw ipd board`.
- No command writes INDEX.json, INDEX.md, or STATUS.md; all generated index files and
  STATUS.md were retired at the metadata cutover. Run `aw check plans` to validate plan rules and
  `aw check meta` to verify log-to-mirror alignment and post-finalize evidence integrity
  (`evidence-changed-after-finalize`, which flags edits to `Observed evidence` or `E-*`/`V-*` items
  on finalized `executed` plans without rewriting plan bodies).
- `aw group plans` and `aw rename plans` assign a plan's Set/Order or rename it to the clustering
  grammar, appending a `rename` event to `.aw/records/meta/<id6>.jsonl`, keeping the `id6`, and
  rewriting citations.
- `aw archive plans` deep-shelves aged terminal plans into monthly `YYYYMM/` shards INSIDE their
  disposition directory (`executed/`, `superseded/`, `not-executed/`); `pending/` and `reusable/`
  stay flat. Each move appends an `op: rename` event (`verb: archive`) to the plan's metadata log.
  Shards are created on demand by this deliberate verb (never a background side effect); the cache
  scan is recursive so sharded plans stay visible.

## Declaring records in `scope_paths`

When declaring a `.aw/records/` artifact in a plan's declared `scope_paths` (set via `aw ipd scaffold`
or `aw ipd set`), use the status-agnostic glob form:

```text
.aw/records/backlog/**/<id6>-<slug>.backlog.md
```

instead of a literal status path like `.aw/records/backlog/open/<id6>-<slug>.backlog.md`. The glob
form survives status moves between disposition directories and is recommended but optional. Adding a
glob entry mid-execution is not widening-eligible under an active receipt, so declare globs at
authoring. A mistyped glob is not caught by `aw check` or the runner's dispatch refusal, surfacing
only at finalize reconciliation. This spelling applies only to `.aw/records/` artifacts, never to
source paths, where literal entries keep the scope fence tight. See Section 4.5 of the IPD structure
spec.

## Cross-repository project federation

A plan in one repository may depend on artifacts or Sets in declared sibling AW repositories without
merging repositories into a monorepo or writing into peer repositories. Each repository keeps its
own Sets, plans, scope fences, isolated lanes, and commits. First-version federation supports
`records_backend: repository` projects only; unsupported backends (`companion`, `home`,
`repository-untracked`) are refused by `aw install --name` and `aw config`, flagged by `aw check` as
`federation-unsupported-backend:<backend>`, and resolve as `unavailable` with that reason when
referenced as a peer (Decision D8(b)).

### Project-qualified `Item-Dependencies` and Set targets

Qualify a peer target by placing `<name>/` immediately after the condition:

- Artifact targets: `executed:<name>/<id6>`, `exists:<type>:<name>/<id6>`, and
  `state:<type>:<status>:<name>/<id6>`.
- Set targets (resolved `OQ-02`): `executed:<name>/set/<setid>` (and local `executed:set/<setid>`),
  satisfied when the Set's Order-00 orchestrator resides in `plans/executed/` at the peer integration
  ref or when every child plan is executed if no orchestrator exists; and
  `exists:set:<name>/set/<setid>` (and local `exists:set:set/<setid>`). `state:set:...` is rejected
  as malformed.

Every peer name `<name>` must be declared in tracked `.aw/config/project.json` under
`federation.peers` (configured via `aw config add <peer> to federation.peers` or
`aw config set federation.peers ...`). Manage edges with `aw ipd dependencies set`:

- An edge naming an undeclared peer fails as `undeclared-peer` ALWAYS, even with `--allow-dangling`.
- An edge naming a declared peer whose repository is absent on this machine is accepted under
  `--allow-dangling`, reported as a warning in `aw check` and a visible advisory (exit `0`) in
  `aw ipd lint`, and promoted to an error (exit `1`) when `--require-peers` is passed to `aw check`
  or `aw ipd lint`.
- Multiple distinct repositories matching one peer name fail as `ambiguous-peer` (remedy: pin one
  checkout in machine-local `.aw/config/local.json` with
  `aw config set federation.paths.<name> /abs/path`). Linked worktrees of one repository collapse
  automatically and do not trigger `ambiguous-peer`.
- Self-qualified edges (`<self>/<id6>`) are normalized to unqualified form by
  `aw ipd dependencies set` and reported as a non-blocking warning by `aw check` and `aw ipd lint`
  (Decision D9).

### Read-only integration-ref authority (resolved `OQ-01`)

Peer artifact state is always read through read-only git plumbing at the peer's integration ref,
never from the peer's working tree and never by running `git fetch` (there is no `--fetch-peers`
flag in v1). The integration ref resolves in four steps:

1. Tracked `federation.ref` in the peer's `.aw/config/project.json`, when set.
2. `origin/HEAD`, falling back to `origin/main` or `origin/master` when remote `origin` exists
   (never silently falling back to local `main`; an unfetched `origin` yields `peer-ref-not-found`).
3. The sole non-`origin` remote's `HEAD` when `origin` does not exist and one remote is configured.
4. Local `refs/heads/main` or `refs/heads/master` when the peer has zero remotes.

When a remote-tracking integration ref is behind local `main` or `master`, resolution attaches a
read-only `local_ahead_hint` so operators see that local peer commits are not yet pushed or fetched.

### Qualified orchestrator rows, `IPD-S408`, board, and runners

Sets remain per repository (Decision D3). An orchestrator tracks a child plan in a declared peer by
writing a qualified row (`- [ ] E-NN CONFIRM <name>/<id6> REACHED <status>`) and a matching
qualified ID cell (`` `<name>/<id6>` ``) in `## Child IPDs`:

- `IPD-S408` resolves qualified children through the federated resolver. An `unavailable` peer child
  emits a visible `info` note (exit `0`) instead of `child-unauthored`; an `undeclared-peer` or
  `ambiguous-peer` child fails closed.
- The orchestrator coverage gate counts work assigned to qualified children declared in
  `## Child IPDs`, matching the rule for local children.
- `aw ipd board` and `aw ipd execute-set` display peer children read-only with their peer status and
  never execute or open worktree lanes in a peer repository.
- Across all host runners (`aw oc run`, `aw agy run`, `aw codex run`, and `aw kiro run`), preflight
  fails closed on `undeclared-peer` and `ambiguous-peer` and prints a run-start report of qualified
  dependencies with peer status, ref, commit hash, and `local_ahead_hint`. At dispatch, an
  unavailable peer holds only dependent items as `peer-unavailable:<name>`. Orchestrator retirement
  refuses with `peer-children-unfinished` or `peer-unavailable` until every qualified peer child
  reaches its required status at the peer integration ref. Pass
  `--allow-unavailable-peers '<why>'` (non-empty justification required; recorded in `aw runs`) to
  release items held on unavailable peers for a single run without waiving `undeclared-peer` or
  `ambiguous-peer`.

For multi-project terminal usage (`aw install --name`, `aw project list`, `aw project peers`, and
`aw attention --federation`), see `docs/cli-human-guide.md`.

## Execution contract in every plan's gate

Every IPD's `Approval and execution gate` MUST carry an execution contract so the plan is safe to
hand to any agent from its path alone:

1. All open questions RESOLVED (or explicitly OPEN, in which case the plan is NO-GO).
2. A SCOPE FENCE naming the exact files/areas to touch. Its purpose is DECLARATION, so the runner
   can tell afterwards whether an out-of-scope file was edited or an in-scope file was not: it is
   NOT an instruction to halt. The fence text MUST therefore say "do not expand scope casually; if
   the work genuinely requires a file outside the fence, make the edit and JUSTIFY it in the two-way
   scope reconciliation at finalize" and MUST NOT tell the executor to STOP.
   WHY THE OLD WORDING WAS REMOVED (2026-09-01, maintainer ruling): it read "if it seems to need
   more, STOP and report", which was written to prevent a casual "I'll just edit this file" and got
   misread as "abort the execution". That directly contradicts the work done to stop `aw oc run`
   stranding unfinished turns, and it propagated into 224 executed plans because this contract
   mandated it and `/aw-plan-review` flagged its absence as a finding. The enforcement already exists
   and is the right layer: `aw ipd finalize` refuses to complete until every out-of-scope edited path
   carries a `--scope-reason` and every declared-but-unmodified path carries a `--scope-ack`. So an
   out-of-scope edit is CAUGHT and must be JUSTIFIED; it is not prevented by stopping mid-run. A plan
   MAY still direct a stop for a genuinely unsafe condition (an unresolvable conflict with a
   co-worker's concurrent edit, or a missing prerequisite whose symbols do not exist), which is a
   different thing from a scope question.
3. The HARD MUST honesty rule: when you report tests/validation passed, paste the ACTUAL runner
   output; never claim success you did not run.
4. Commit ONLY the plan's own changed files, path-scoped through `aw commit <plan> -- <paths>`;
   never `git add -A`, bare `git add`, or `git commit -a`; never push without an explicit human
   request or directive to do so.
5. The lifecycle transition on completion: run
   `aw ipd finalize <plan> --actor <agent/model> --message <summary> --apply` (optionally with
   verification flags `--verifier-verdict agrees|disagrees|not-checked|unrecognized`,
   `--decided-by driver|verifier|human`, and `--decision verified|refused|accepted-with-override`),
   which runs the pre/post-transition gates, verifies the changed paths stayed within the reviewed
   `scope_paths` against the `aw ipd begin` receipt's frozen base, appends the `transition` to
   `executed` together with one `op: finalize` event (carrying git-computed `changed_paths` with
   rename `from_path`, body-ordered `items` with LF-normalized `Observed evidence` SHA-256 digests
   and verification fields, `scope_result`, `out_of_scope_paths`, `widened_paths`, and `turns`) to
   `.aw/records/meta/<id6>.jsonl`, projects `changed_paths` and `plan_items` into `.aw/state/index.db`,
   updates the front-matter `status` mirror, moves the plan into `executed/`, and makes the
   path-scoped lifecycle commit (see `.aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md`). There is
   NO ungated bypass: `aw set executed <plan>` / `aw ipd set executed <plan>` (and the `done` alias)
   transparently DELEGATE into `aw ipd finalize` (they require `--actor <agent/model>`), so a plan
   cannot reach `executed` without the gates. Orchestrator rollup retirement
   (`ipd_lifecycle.retire_orchestrator`) is the sole path that transitions an orchestrator plan
   (`plan_role: orchestrator` or order `00`) to `executed` without `op: finalize`, and the local
   `executed_transition_gate` hook enforces that every commit reaching `executed` carries either
   `op: finalize` evidence or a valid orchestrator rollup retirement. Plan RETIREMENT (`superseded`
   or `not-executed`) uses `aw ipd set superseded|not-executed <id6> -m "<reason>"` (finalize does
   not perform retirement).

This restates, at the plan level, the standing `AGENTS.md` execution contract (see the managed block
in `AGENTS.md` and `CONTRIBUTING.md`); `/aw-plan-review` verifies it is present
and adds it if missing.
