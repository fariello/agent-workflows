# Artifact lifecycles

This guide explains how each kind of record under `.aw/records/` is created and how it moves through
its lifecycle. It covers the owner verb that creates each artifact, the statuses it can hold, the legal
moves between them, and the gates that must be cleared along the way.

The per-tree READMEs under `.aw/records/<type>/` and the specs cited in each section are the normative
sources. This page brings them together in one place. If this page and a spec disagree, the spec wins.

## The big picture

Most work follows one path from an idea to shipped code. Research and prompts feed decisions, specs
define contracts, plans carry out the work, and releases gate shipping.

```mermaid
flowchart LR
    inbox[/".aw/inbox/ raw drop"/] -->|aw adopt| research
    prompt["Prompt<br/>(prompts/)"] -->|run by an external AI| research["Research<br/>(research/)"]
    research -->|informs| spec
    research -->|informs| backlog
    backlog["Backlog item<br/>(backlog/)"] -->|graduate| spec["Spec<br/>(specs/)"]
    backlog -->|graduate| plan
    spec -->|graduate| plan["Plan / IPD<br/>(plans/)"]
    plan -->|/aw-plan-review| review["Review record<br/>(reviews/)"]
    review -.->|verdict gates approval| plan
    plan -->|aw ipd finalize| code(("Code on main"))
    code -.->|optional narrative| walk["Walkthrough<br/>(walkthroughs/)"]
    backlog -. "Blocks-Release" .-> release["Release<br/>(releases/)"]
    spec -. "Blocks-Release" .-> release
    plan -. "Blocks-Release" .-> release
```

Solid arrows show work flowing forward. Dotted arrows show a gate or link rather than a hand-off.

## Rules that apply to every type

1. **Use the tools. Do not hand-name files or hand-edit metadata.** Each type has an owner verb that
   mints the stable 6-character `<id6>`, derives the filename, writes the append-only metadata log
   (`.aw/records/meta/<id6>.jsonl`), updates the in-file mirror, and moves the file when its status
   changes. Creation verbs preview by default and write only with `--apply`. Inspect metadata and
   history with `aw show <id6>` and `aw show <id6> --history`, and never hand-edit metadata logs or
   front matter.
2. **Names follow one grammar:** `YYYYMMDD-<setid>-NN-<id6>-<slug>.<type>.md`. The `<id6>` never
   changes, even when the file is renamed, regrouped, or archived, so always cite an artifact by its
   id6. Keep setids short: up to 14 characters is preferred, longer than 14 warns, and longer than 24
   is refused.
3. **The directory, in-file mirror, and metadata log must agree.** Standard artifacts carry a two-key
   YAML front-matter mirror (`id` and `status`) plus an `<!-- aw-managed: ... -->` banner; walkthroughs,
   roadmaps, and status-less research notes carry a one-key `id` mirror; staged prompts carry a single
   leading `<!-- aw-managed-prompt: ... -->` HTML comment. For plans, specs, backlog items, and
   prompts, the directory also mirrors status, so a status change moves the file. `aw check meta`
   flags any drift, and `aw meta repair <id6>` repairs deterministic mirror drift.
4. **Every status change appends an event to `.aw/records/meta/<id6>.jsonl`.** Records carry no
   `## Workflow history` section; `aw show <id6> --history` renders the sequence-ordered event
   history. The setters write the log event and mirror together. Hand-editing status or logs is
   caught by `aw check meta` and the local pre-commit hooks.
5. **The generic setter** `aw set [type] <status> <id6|setid|filename>...` works across plans, specs,
   prompts, backlog items, and releases. It checks every target before changing any of them, and
   `--dry-run` shows what would happen. Each type also has its own verb (`aw ipd set`, `aw specs set`,
   `aw backlog set`) that does the same job with type-specific options.
6. **Retire, never delete.** A record that is no longer wanted moves to a `superseded` or
   `not-executed` (or `parked`) state that records the reason.
7. **Only a human approves.** Any move to `approved` needs a human attestation (`--by-human`). An
   agent may pass that flag only to record an instruction a human actually gave.

`aw attention` (also `aw next`) turns every tree's native statuses into five shared classes:
`ready`, `active`, `blocked`, `done`, and `parked`. The glyphs in the `aw --help` lifecycle legend
come from the finer stages defined in spec `40guz-bip54`. The tables below give both mappings for each
type.

---

## 1. Plans (Implementation Plan Documents, `.ipd.md`)

Home: `.aw/records/plans/`. Details: `.aw/records/plans/README.md`, the IPD structure spec
(`.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md`), and the
`ipd-lifecycle` workflow (`.aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md`).

A plan is the unit of execution. It lists numbered execution steps (`E-*`), each paired with a
validation step (`V-*`) that must be backed by pasted evidence.

### Creating a plan

```sh
aw ipd scaffold --kind child --title "..." --set <setid> --order 1 \
    --priority medium --work-kind feature --apply
aw ipd sync <plan> --apply          # assign E-*/V-* ids and validation skeletons
aw ipd lint --phase author <plan>   # check the structure
```

- `--kind orchestrator --order 0` creates the parent plan of a multi-plan Set (recording
  `plan_role: orchestrator` in `.aw/records/meta/<id6>.jsonl`). Children use `--kind child`
  (`plan_role: child`) and order 1 and up.
- `--from-backlog <id6>` records `from_backlog` in `.aw/records/meta/<id6>.jsonl` and inherits the
  item's `priority`, `work_kind`, and `blocks_release`. Link a plan to a spec with
  `aw ipd set <status> <id6> --from-spec <spec-id6>`.
- `--summary "<one-line text>"` sets `short_description` at creation; update it later with
  `aw describe <id6> --summary "<text>" --apply`.
- A new plan lands in `plans/pending/` with status `to-review`. Use `draft` only for a stub you mean
  to finish later.
- Do NOT hand-edit `.aw/records/meta/<id6>.jsonl` or try to write `readiness`, `review_depth`,
  `coverage`, or `approval` directly. Those attestations are written only by `aw meta log-review`,
  `aw ipd coverage`, and `aw ipd set approved <id6> --by-human`; generic `set` attempts are refused.

### Statuses

Two things describe a plan. The **directory** records its disposition, and the logged **`status`**
in `.aw/records/meta/<id6>.jsonl` (mirrored in front matter and shown by `aw show <id6>`) records
how ready it is.

| Status | Directory | Meaning | Attention | Legend stage |
|---|---|---|---|---|
| `draft` | `pending/` | Stub, not ready to review | ready | formative `○` |
| `to-review` | `pending/` | Complete enough to critique (the default for a new plan) | ready | review-queued `◔` |
| `reviewed` | `pending/` | `/aw-plan-review` done, revisions applied | ready | authority-queued `◑` |
| `approved` | `pending/` | A human signed off; ready to execute | ready | ready `◕` |
| `auto-approved` | `pending/` | Cleared by an automated checker, not a human | ready | ready `◕` |
| `executed` | `executed/` | Implemented, validated, finalized (terminal) | done | done `✓` |
| `superseded` | `superseded/` | Replaced by a later plan (terminal) | parked | superseded `↪` |
| `not-executed` | `not-executed/` | Deliberately dropped with no replacement (terminal) | parked | abandoned `∅` |
| `reusable` | `reusable/` | A recurring runbook that is re-run (standing, not terminal) | ready | reusable `↻` |

The aliases `done` (for `executed`) and `pending` (for `to-review`) are also accepted.

### Flow

```mermaid
stateDiagram-v2
    direction LR
    state "plans/pending/" as pending {
        direction LR
        [*] --> to_review: aw ipd scaffold
        [*] --> draft: stub only
        draft --> to_review: authoring complete
        to_review --> reviewed: /aw-plan-review
        reviewed --> to_review: revise
        reviewed --> approved: human, --by-human
        reviewed --> auto_approved: automated checker
        approved --> executing: aw ipd begin
        auto_approved --> executing: aw ipd begin
    }
    executing --> executed: aw ipd finalize --apply
    pending --> superseded: RETIRED, replaced
    pending --> not_executed: RETIRED, dropped
    executed --> [*]
    superseded --> [*]
    not_executed --> [*]

    state "to-review" as to_review
    state "auto-approved" as auto_approved
    state "executing (not stored)" as executing
    state "executed/" as executed
    state "superseded/" as superseded
    state "not-executed/" as not_executed
```

`executing` is not a stored status. It is the period between `aw ipd begin` and `aw ipd finalize`,
while the plan still reads `approved`.

### Each step in detail

1. **Review** (`to-review` -> `reviewed`). Run `/aw-plan-review`. It writes a
   typed review record to `.aw/records/reviews/` (see section 7), records the gate review round
   (including `readiness`: `go`, `go-pending-approval`, or `no-go`, and `review_depth`) in the plan's
   metadata log with `aw meta log-review`, and moves the plan to `reviewed` with
   `aw ipd set reviewed <id6>`. A gating finding left unfixed must be raised as a `- Blocking: yes`
   open question in the plan body.
2. **Approve** (`reviewed` -> `approved`). A human runs, or tells an agent to run,
   `aw set approved <id6> --by-human -m "..."`. The setter appends the `transition` and `approval`
   attestation to `.aw/records/meta/<id6>.jsonl`. It REFUSES when the newest gate review verdict is
   negative (this refusal has no override) or when a blocking open question is unresolved
   (overridable with `--allow-open-questions`, and the override is recorded). `auto-approved` is
   reserved for automated checkers such as `/aw-verify-execution` or a runner's `--full-auto` mode on a
   qualifying plan. An executor must never auto-approve its own work.
3. **Begin** (`aw ipd begin <plan> --actor <agent/model>`). This runs the `pre-execution` lint
   checkpoint, freezes the plan's requirements and `scope_paths`, and writes a local receipt under
   `.aw/state/ipd-lifecycle/<id6>.receipt.json`. It refuses when uncommitted changes already sit
   inside the plan's own declared paths.
4. **Execute.** Perform each `E-*` step, marking it `performed`. Then verify each `V-*` step, pasting
   the real observed evidence and marking it `pass`. Commit product changes as you go with
   `aw commit <plan> -- <paths>`.
5. **Finalize** (`approved` -> `executed`).
   `aw ipd finalize <plan> --actor <agent/model> -m "<summary>" --apply` checks the receipt, runs
   the `pre-transition` lint, and reconciles scope in both directions. Every changed path outside
   `scope_paths` needs `--scope-reason path=why`, and every declared path left unchanged needs
   `--scope-ack path`. It then appends the `transition` to `executed` and finalize scope fields
   (`scope_result`, `out_of_scope_paths`, `widened_paths`) to `.aw/records/meta/<id6>.jsonl`,
   updates the front-matter `status` mirror, moves the file to `executed/`, makes the lifecycle
   commit, and runs the `post-transition` lint. `aw set executed` simply hands off to this command.
   There is no other way to reach `executed`.
6. **Retire** (any non-terminal status -> `superseded` or `not-executed`). Transition the plan with
   `aw ipd set superseded <id6> -m "<reason>"` or `aw ipd set not-executed <id6> -m "<reason>"`,
   which append the transition event, update the front-matter mirror, and move the file. Never file
   an un-run plan under `executed/`.

**Moving backwards.** A plan may step back only along enumerated legal backward edges (`reviewed` -> `to-review` to re-review after revision; `approved` -> `reviewed` to recover an approval). An operator may also re-review a `reviewed` or `approved` plan with `aw oc review <id6> --yes` (or `aw agy review <id6> --yes`), which withdraws approval, demotes the plan to `to-review` at runner dispatch, and leaves it at `reviewed` awaiting fresh human approval. Any other backward move is refused by `aw check`. Leaving a terminal directory is refused unless `--allow-terminal-reopen` is given. Do not use it to patch finished work; write a new corrective plan instead.

**Runners.** `aw oc run` and `aw agy run` automate steps 3 to 5 for every `approved` plan. They order
the queue by dependency, give each plan its own isolated worktree, and retire an orchestrator once
all of its children are `executed`.

---

## 2. Specs (`.spec.md`)

Home: `.aw/records/specs/<status>/`. Details: `.aw/records/specs/README.md`. The legal-move table is
`SPEC_TRANSITIONS` in `agent_workflows/attention_contract.py`.

A spec is a design contract written before implementation. Plans are reviewed against it, and a
plan may amend it as long as it declares the spec in `Scope-Paths`.

### Creating a spec

```sh
aw specs new --title "..." --slug my-topic --apply
```

This mints an id6 and writes `specs/draft/YYYYMMDD-<id6>-01-<id6>-<slug>.spec.md`. The `/aw-spec`
workflow drafts the content. Legacy `YYYYMMDD-HHMM-NN-<slug>` names are still valid; convert one with
`aw rename specs <legacy> --to-id6`.

### Statuses

| Status | Meaning | Attention | Legend stage |
|---|---|---|---|
| `draft` | Being written | ready | formative `○` |
| `to-review` | Ready for review | ready | review-queued `◔` |
| `reviewed` | Review recorded | ready | authority-queued `◑` |
| `approved` | A human approved it; ready to implement | ready | ready `◕` |
| `implementing` | A plan Set is carrying it out | active | executing `▶` |
| `implemented` | Done, with cited evidence | done | done `✓` |
| `deferred` | Waiting on a typed gate | blocked | blocked `⚠︎` |
| `parked` | Paused indefinitely | parked | parked `◇` |
| `superseded` | Replaced by a newer spec | parked | superseded `↪` |

### Flow

```mermaid
stateDiagram-v2
    direction LR
    state "live (forward path, each step may also step back one)" as live {
        direction LR
        [*] --> draft: aw specs new
        draft --> to_review
        to_review --> reviewed: needs a .review.md
        reviewed --> approved: --by-human
        approved --> implementing: --graduated-to setid
    }
    implementing --> implemented: --evidence path
    live --> deferred: --gate-kind + --gate-ref
    deferred --> live: gate cleared (any live status)
    live --> parked
    deferred --> parked
    parked --> live: back to draft, to-review or reviewed
    live --> superseded
    deferred --> superseded
    parked --> superseded
    implemented --> superseded
    implemented --> deferred: corrective
    superseded --> draft: corrective un-supersede

    state "to-review" as to_review
```

"Step back one" means `to-review -> draft`, `reviewed -> to-review`, `approved -> reviewed`, and
`implementing -> approved`. The exact table is `SPEC_TRANSITIONS`. Running `aw oc run` or `aw agy run` on an `implementing` spec that still has uncited, non-deferred requirement ids writes the plans for the next stage and keeps the spec `implementing`, so stepping back to `approved` is no longer needed to plan a later stage.

### Gates on the key moves

| Move | Who | What is required |
|---|---|---|
| `-> reviewed` | reviewer | At least one gate `review` event in `.aw/records/meta/<spec-id6>.jsonl` (recorded by `aw meta log-review`) backed by a conforming review file in `.aw/records/reviews/` whose front matter names `subject: <spec-id6>` and `subject_type: spec`. Refinement reviews alone do not satisfy this gate. |
| `-> approved` | human | `--by-human`. It is also refused over a negative review verdict or an unresolved blocking open question. |
| `-> implementing` | executor | Nothing extra. Record which Set is doing the work with `--graduated-to <setid>`. |
| `-> implemented` | executor | `--evidence <path>` that resolves to a real artifact, such as the executed plan. An agent may not set this without evidence. |
| `-> deferred` | anyone | `--gate-kind` (one of `artifact`, `decision`, `todo`, `issue`, `date`, `external`) and `--gate-ref`. |

```sh
aw spec set approved <id6> --by-human -m "maintainer approved in chat"
aw spec set implementing <id6> --graduated-to <setid>
aw specs set <path> --status implemented --evidence .aw/records/plans/executed/<plan>.ipd.md
aw specs note <id6|path> --message "..."       # append a note event to the metadata log without changing status
```

The logged boolean field `canonical` marks a spec as authoritative. It is separate from status, so a
spec can be authoritative before it is implemented.

---

## 3. Backlog items (`.backlog.md`)

Home: `.aw/records/backlog/<status>/`. Details: `.aw/records/backlog/README.md`.

The backlog is the lightweight, tracked place for committed and candidate work. `TODO.md` is
deprecated as a work list: nothing written there reaches `aw attention` or `/aw-whatnext`.

### Creating an item

```sh
aw backlog new --summary "..." --priority medium --work-kind bug \
    --blocks-release next --apply
```

`--work-kind` (`bug`, `feature`, `chore`, `security`, `followup`) and `--priority` are required. A
live `bug` item must carry `blocks_release` (set via `--blocks-release <release-id6|next>`) because
known bugs are not shipped. A bug includes slowness a user can actually notice, backed by a recorded
measurement.

### Statuses

| Status | Meaning | Attention | Legend stage |
|---|---|---|---|
| `open` | Committed and actionable now | ready | ready `◕` |
| `graduated` | Design handed off to a plan or spec; code not written yet | active | active `●` |
| `blocked` | Committed but gated (needs `--gate-kind` and `--gate-ref`) | blocked | blocked `⚠︎` |
| `parked` | An uncommitted "maybe", hidden unless you pass `--all` | parked | parked `◇` |
| `done` | Completed | done | done `✓` |

### Flow

```mermaid
stateDiagram-v2
    direction LR
    [*] --> open: aw backlog new
    [*] --> parked: aw backlog new --status parked
    open --> graduated: plan/spec written with --from-backlog
    open --> blocked: --gate-kind + --gate-ref
    open --> parked
    open --> done: small fix, with --evidence
    graduated --> open: rollback or un-graduate
    graduated --> blocked
    graduated --> parked
    graduated --> done: linked plans executed
    blocked --> open: gate cleared
    blocked --> graduated
    blocked --> parked
    blocked --> done
    parked --> open: committed to
    parked --> blocked
    done --> open: corrective reopen
    done --> graduated: corrective reopen
```

The exact table is `BACKLOG_TRANSITIONS` in `agent_workflows.attention_contract`. A `done` item may be reopened to `open` or `graduated` as a corrective move (for example, reopening a closed bug re-defaults its release gate, and partial deliveries retain graduation).

### Graduating an item

When you graduate an item, do the whole hand-off in one pass:

1. Write the spec (if one is needed) and the plans. Link each with `--from-backlog <item-id6>` (on
   `aw ipd scaffold`, `aw ipd set`, or `aw specs set`) and carry the item's `blocks_release` gate
   via `--blocks-release` when it has one. Plans must be ready for review, never `draft`.
2. `aw backlog set graduated <item> --graduated-to <setid> -m "graduated into <setid>"`.
3. Leave the item `graduated`, not `done`. `graduated` still counts as an open release blocker until
   the code is written and validated.

### Closing a release-blocking item

`aw backlog set done` on an item with `blocks_release` is refused unless one of these holds:

- **Handoff:** a plan carries `from_backlog` pointing to this `id6` and the same `blocks_release`.
- **Satisfied:** you cite resolvable in-tree evidence with `--evidence <path>`.
- **De-gated:** you clear the gate in the same call with `--blocks-release -`.

The release gate is evaluated against the tree named by `--gate-dir` (defaulting to `--dir` when omitted). When `--gate-dir` is specified, carrier plans are scanned for and evidence paths are resolved in that tree, while the backlog item file itself moves within the tree specified by `--dir`.

The runner's in-lane close evaluates the gate against the main checkout while moving the item in the lane. The paired `--lane-carrier-ref` and `--lane-carrier-path` flags exist for that caller so the gate tree can verify the lane-side carrier.

Use `aw backlog note <item> -m "..."` to record a reason or finding without changing status.

---

## 4. Research (`.<kind>.md`)

Home: `.aw/records/research/`. Details: `.aw/records/research/README.md`.

Research holds the analysis a decision relied on, kept so the reasoning can be traced later. Its
lifecycle tracks how hot a document is, not approval.

### Creating research

```sh
aw research new --kind survey --slug my-topic --set mytopic --apply
aw research new-comparison ...      # one prompt, a report per model, plus a reconciliation
aw adopt .aw/inbox/<file> --apply   # file ONE raw external drop (preview first)
```

`--kind` is required, records `research_kind` in `.aw/records/meta/<id6>.jsonl` (and supplies the
filename facet), and is drawn from a fixed list (for example `research-prompt`, `research-report`,
`findings`, `survey`, `reconciliation-report`). The originating prompt of a Set takes `NN=00`.
Material an external AI produced usually arrives in the gitignored `.aw/inbox/`. It is untrusted and
not yet a record until a human confirms it and `aw adopt` files it.

### Statuses

Research documents carry two axes: per-document shelf status and set-level pipeline position. A research prompt carries no hot status; its pipeline position is derived.

#### Shelf status

The status lives in `.aw/records/meta/<id6>.jsonl` and is mirrored in the two-key front-matter
`status:` line for status-bearing research documents (`research-prompt` and status-less legacy
research notes carry a one-key `id`-only mirror).

| Status | Meaning | On disk | Attention | Legend stage |
|---|---|---|---|---|
| `todo` (legacy `intake`) | Landed, not yet worked | hot root | ready | ready `◕` |
| `active` | Informing work in progress | hot root | active | active `●` |
| `reference` | Cold, but it mattered | `reference/YYYYMM/` | done | done `✓` |
| `archive` | Cold, kept just in case (dead end or rejected) | `archive/YYYYMM/` | parked | parked `◇` |

#### Pipeline position

A derived set-level position based on member body presence:

| Position | Meaning | Attention | Legend stage |
|---|---|---|---|
| `unrun` | Prompt exists, no landed response bodies | ready | ready `◕` |
| `partial` | One or more response reports have landed | active | active `●` |
| `synthesized` | Reconciliation report or findings landed | done | done `✓` |

A separate logged `outcome` field (`none-yet`, `adopted`, `informational`, `rejected`, set with
`aw research set-outcome`) records what the research was worth, and `consumed_by` (`--consumed-by`)
records which plans or specs used it. Outcome is independent of status.

### Flow

```mermaid
stateDiagram-v2
    direction LR
    [*] --> todo: aw research new / aw adopt
    todo --> active: work starts using it
    active --> reference: aw research promote --to reference
    todo --> reference: aw research promote --to reference
    todo --> archive: aw archive / promote --to archive
    active --> archive: dead end
    reference --> archive: no longer needed
    archive --> reference: found to be cited
```

```sh
aw research promote <id6> --to reference --apply
aw research promote --suggest            # classify stale hot docs, preview the moves
aw research set-outcome <id6> --to adopted --consumed-by <plan-id6> --apply
aw archive research                      # sweep aged, uncited docs (preview first)
aw research pending                      # list research prompts with no report yet
aw research check-miscategorized         # archived docs that are still cited
```

Use `aw research promote` for cold research moves into shards (`reference`/`archive`), or `aw set` for hot status updates on answer documents.

---

## 5. Prompts (`.prompt.md`)

Home: `.aw/records/prompts/<bucket>/`. Details: `.aw/records/prompts/README.md`.

A staged prompt is a prompt waiting to be run, usually by an external AI. Its results are filed as
research. The evergreen copy-paste library in `.aw/records/prompt-library/` is separate and has no
lifecycle.

### Creating a prompt

```sh
aw prompts new --kind research --slug my-question --set mytopic --apply
```

The prompt kind (recorded as `prompt_kind` in `.aw/records/meta/<id6>.jsonl`, set via `--kind`) is `run-once`, `research`, or `session-handoff`. All prompt metadata and history live in
`.aw/records/meta/<id6>.jsonl` (inspected with `aw show <id6>` and `aw show <id6> --history`). To
keep the prompt upload-ready with zero visible non-prompt lines, the `.prompt.md` file has NO `---`
YAML front matter; instead it carries its `id` and `status` mirror plus pointer notice in a single
leading HTML comment on line 1 (spec `45xew-rij49` 4.1, OQ-25):

```text
<!-- aw-managed-prompt: id: <id6> | status: <status> . Pipeline metadata only; not part of the prompt. Metadata: .aw/records/meta/<id6>.jsonl -->
```

A prompt meant for an external AI must be self-contained, must ask for a downloadable `.md` answer,
and, when it asks about this toolkit, must include the repository's public URL.

### Buckets

| Bucket | Meaning | Legend stage |
|---|---|---|
| `untracked/` (gitignored) | Raw, sensitive, or draft prompts such as `/aw-handoff` drafts; never committed | none `·` |
| `pending/` | Queued to run, or being refined | ready `◕` |
| `executed/` | Run, with results filed (terminal) | done `✓` |
| `reusable/` | Meant to be re-run (standing) | reusable `↻` |
| `superseded/` | Replaced by a better prompt (terminal) | superseded `↪` |
| `not-executed/` | Dropped with no replacement (terminal) | abandoned `∅` |

### Flow

```mermaid
stateDiagram-v2
    direction LR
    [*] --> untracked: draft / handoff
    untracked --> pending: human review + scrub, then git mv
    [*] --> pending: aw prompts new
    pending --> executed: run, results filed under research/
    pending --> reusable
    pending --> superseded: aw prompts set superseded
    pending --> not_executed: aw prompts set not-executed
    executed --> [*]

    state "not-executed" as not_executed
```

Moving a prompt out of `untracked/` is always a deliberate human step. Scrub it first (run
`aw sanitize --agent`). Change a tracked prompt's status with `aw prompts set <status> <selector>` (or `aw set prompts <status> <selector>`).

---

## 6. Releases (`.release.md`)

Home: `.aw/records/releases/`. Details: `.aw/records/releases/README.md` and the "Release gates"
section of `AGENTS.md`.

A release record is a thin anchor that other artifacts point at via `blocks_release` (set with
`--blocks-release <release-id6|next>`).

```sh
aw releases new --version 2.1.0 --summary "why this release exists" --apply
aw releases show            # the planned release and everything gating it
aw releases readiness --suite-passed --residual-risk-signer <name>
aw set releases shipped <id6>
aw check releases           # validate
```

| Status | Meaning | Attention | Legend stage |
|---|---|---|---|
| `planned` | The upcoming release; `next` resolves to it | ready | ready `◕` |
| `blocked` | Cannot ship yet | blocked | blocked `⚠︎` |
| `shipped` | Released (terminal) | done | done `✓` |

```mermaid
stateDiagram-v2
    direction LR
    [*] --> planned: aw releases new
    planned --> blocked
    blocked --> planned
    planned --> shipped: release-review Section 9, explicit human GO
    shipped --> [*]
```

Any backlog item, spec, or plan can declare `blocks_release` via `--blocks-release <release-id6|next>`,
meaning it must be finished before that release ships. This is different from an item's own `blocked`
status. Tags, GitHub Releases, and registry uploads happen only inside release-review Section 9 after
an explicit human GO (see `RELEASING.md`).

---

## 7. Reviews (`.review.md`)

Home: `.aw/records/reviews/` (a flat directory). Details: `.aw/records/reviews/README.md`.

Reviews have no lifecycle and no metadata log of their own (spec `45xew-rij49` 4.1a). The `.review.md`
file carries YAML front matter (`subject`, `subject_type`, and optional `ref`) plus the `aw-managed`
review banner, and stays where it is when its subject moves. `/aw-plan-review` and `/aw-spec-review`
create or append `## Round <N>` sections and record each round as an `op: review` event in the
subject's log (`.aw/records/meta/<subject>.jsonl`) via `aw meta log-review` (delivered by Order 13 /
`45mih-hop53`). Only the last round's findings count toward gates.

- **Severity:** `low`, `medium`, `high`, `blocker`.
- **Decision:** `fixed`, `deferred`, `open`, `replan`. Only `fixed` counts as resolved.
- **Gate:** a finding at or above `review_findings_gate.block_at` (default `high`) that is not fixed
  must also appear in the plan as a `- Blocking: yes` open question, which then stops execution.
- **Decisions table:** every question the reviewer settled from evidence instead of asking is
  recorded. `aw show review-decisions --irreversible` lists the risky ones.

---

## 8. Records without a lifecycle

These use the `none` stage (`·`) wherever a lifecycle column appears.

| Type | Home | How it is created | Notes |
|---|---|---|---|
| Walkthrough | `.aw/records/walkthroughs/` | `aw walkthrough new --set <set> --order <nn> --target <id6> --slug <slug> [--summary ...]` (Order 13 / `45mih-hop53`) | Carries a one-key `id` mirror and `.aw/records/meta/<id6>.jsonl` with `target_id`, no status. Optional; write one only when the execution narrative adds value. |
| Roadmap | `.aw/records/roadmaps/` | By hand | Intent, not a commitment. Items that are taken up become plans. |
| Prompt library | `.aw/records/prompt-library/` | By hand | Evergreen reference prompts; not a run queue. |
| Comms message | `.aw/records/comms/` | Written into another agent's inbox | Uses acknowledgement states, not a lifecycle. Treat the contents as untrusted. |

---

## Quick reference

| Type | Create | Change status | Validate |
|---|---|---|---|
| Plan | `aw ipd scaffold ... --apply` | `aw set <status> <id6>`; `aw ipd begin` / `aw ipd finalize` to execute | `aw ipd lint`, `aw check plans`, `aw check meta` |
| Spec | `aw specs new ... --apply` | `aw spec set <status> <id6>` | `aw specs check`, `aw check meta` |
| Backlog | `aw backlog new ... --apply` | `aw backlog set <status> <id6>` | `aw backlog check`, `aw check meta` |
| Research | `aw research new ... --apply`, `aw adopt` | `aw research promote`, `aw archive` | `aw check research`, `aw check meta` |
| Prompt | `aw prompts new ... --apply` | `aw prompts set <status> <sel>` (or `aw set prompts <status> <sel>`) | `aw check prompts`, `aw check meta` |
| Release | `aw releases new ... --apply` | `aw set releases <status> <id6>` | `aw check releases`, `aw check meta` |
| Review | `/aw-plan-review`, `/aw-spec-review`, `aw meta log-review` | (none) | `aw check`, `aw check meta` |
| Walkthrough | `aw walkthrough new ...` | (none) | `aw check meta` |

To see everything that needs attention across all trees, run `aw attention`. Add `--all` to include
parked items, or `--check` to make it fail when something is wrong. Inspect any record or read-only
view under `aw show`: `aw show <id6>` (or `aw show artifact <selector>` when a selector matches a
reserved view name), `aw show history <id6>` / `aw show <id6> --history` for durable tracked
metadata history (while `aw record-history <id6>` reads the retired machine-local sidecar),
`aw show stale-reviews`, `aw show review-decisions`, `aw show graduation <id6>`, `aw show board`,
and `aw show runs`. Repair deterministic mirror drift with `aw meta repair <id6>`.
