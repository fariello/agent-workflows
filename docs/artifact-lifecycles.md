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
7. **Only a human approves plans and specifications.** Moving a plan or specification to
   `approved` (`ipd:*->approved`, `spec:*->approved`) requires human attestation (`--by-human`); an
   agent may pass `--by-human` only to record an instruction a human actually gave. Marking a
   specification `implemented` (`spec:*->implemented`) is governed under policy condition `C-7` for
   deterministic tool-owned closeout with resolvable `--evidence`, and remains barred for managed
   workers (`AW_EXECUTION_ROLE=worker`, invariant `C-8`; see Section 9).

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
- **Quick-pipeline authoring (Part 1, spec `96kuv-bif43`).** For small, low-risk edits, create a
  child plan directly without a backlog item or backlog graduation turn:

  ```sh
  aw ipd quick --title "..." --set <setid> --work-kind <kind> --priority <prio> \
      --author <name> --scope "path/to/file.py" --apply
  ```

  `aw ipd scaffold --quick` is an alias on the same implementation. Both commands omit `--order` by
  default and assign the lowest unused child Order (`>= 1`) in `<setid>`, record `pipeline: quick`
  and `status: draft` in `.aw/records/meta/<id6>.jsonl`, and refuse at creation time (exit 2, no
  file written) if `--scope` violates any mechanical admission limit (1 to 3 literal repo-relative
  paths, no `.spec.md` files, no paths matching `quickpipe.excluded_paths` in
  `.aw/config/project.json`, and no globs or leading `:` pathspec magic). For bug work kinds,
  `blocks_release` defaults through `backlog.decide_gate_default` (`next` when a single planned
  release exists; pass `--blocks-release -` to opt out). A Part 1 quick plan keeps the full IPD
  file, metadata log, `/aw-plan-review` (`readiness` and `review_depth`), approval, `E-*`/`V-*`
  evidence, and `aw ipd finalize` gates; it appears directly in `aw attention` with no backlog item.
  If later edits exceed any Section 3.2 limit, `aw ipd lint` prints a non-blocking `IPD-M114`
  advisory and the plan continues along the standard path.
- **Pending bug release-gate check.** `aw check` and `aw check release-gates` enforce
  `check.live-plan-bug-ungated` (`error` severity) across all plans under `.aw/records/plans/pending/`
  regardless of `pipeline`. Any pending plan whose `work_kind` is in `release_gate_work_kinds`
  (default `bug`) must carry `blocks_release` (or a valid typed release exemption). Plans in
  `executed/`, `superseded/`, `not-executed/`, and `reusable/` are never flagged.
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
4. **Execute.** Perform each `E-*` step, record a concrete `- Action receipt:` (for example
   `commit:<sha>`, a repository-relative path, or `cmd:...`) on each child `E-*` row, and mark it
   `performed`. Then verify each `V-*` step, pasting real concrete `Observed evidence:` (command,
   exit status, test output, diff, or artifact locator; optionally accompanied by
   `- Evidence binding:`, `- Evidence ID:`, or `- Evidence ref:`) and marking it `pass`. Commit
   product changes as you go with `aw commit <plan> -- <paths>`.
5. **Finalize** (`approved` -> `executed`).
   `aw ipd finalize <plan> --actor <agent/model> -m "<summary>" --apply` checks the receipt, runs
   the `pre-transition` lint (which enforces `IPD-S409` for `E-*` `- Action receipt:` entries and
   `IPD-S410` for concrete, non-placeholder `V-*` `Observed evidence:` on post-cutover child plans),
   computes git `changed_paths` (with `-M` rename `from_path`, excluding
   the plan Markdown file and its metadata log, and failing closed when the begin receipt or base
   commit is missing), verifies candidate-state commit and repository-relative path bindings on
   `E-*` and `V-*` rows (`agent_workflows/ipd_lifecycle.py::verify_candidate_evidence_bindings`,
   refusing unresolved commits, missing paths, or repo-escaping paths with retryable `IPD-S409` and
   `IPD-S410` findings), and reconciles scope in both directions. Every changed path outside
   `scope_paths` needs `--scope-reason path=why`, and every declared path left unchanged needs
   `--scope-ack path`. It also accepts optional verification flags (`--verifier-verdict
   agrees|disagrees|not-checked|unrecognized`, `--decided-by driver|verifier|human`, and
   `--decision verified|refused|accepted-with-override`) that runner drivers populate from attempt
   verdicts. In the same append as the `transition` to `executed`, `aw ipd finalize` writes one
   `op: finalize` event to `.aw/records/meta/<id6>.jsonl` carrying `changed_paths`, body-ordered
   `items` (with LF-normalized `Observed evidence` SHA-256 digests and verification fields),
   `scope_result`, `out_of_scope_paths`, `widened_paths`, and `turns` (`[]` until sibling
   specification `11dih-koc76` ships). `artifact_meta` projects `op: finalize` into the rebuildable
   `changed_paths` (indexed on `path`) and `plan_items` SQLite cache tables in `.aw/state/index.db`,
   enabling clone-safe queries (`aw find plans --changed-path <path>`, `aw find plans
   --item-decision <decision>`, `aw find plans --verifier-verdict <verdict>`, and
   `aw show <id6> --with-runs`) without local `.aw/records/runs/` files. It then updates the
   front-matter `status` mirror, moves the file to `executed/`, makes the lifecycle commit, and runs
   the `post-transition` lint. `aw set executed` simply hands off to this command. The sole
   exception that transitions a plan to `executed` without an `op: finalize` event is orchestrator
   rollup retirement (`agent_workflows/ipd_lifecycle.py::retire_orchestrator`), which writes
   `transition` to `executed` with `path` only when the plan is an orchestrator (`plan_role ==
   "orchestrator"`, or absent with order `00`). The local pre-commit gate
   (`agent_workflows/hooks/executed_transition_gate.py::check`) enforces that every plan commit
   reaching `executed` carries either `op: finalize` evidence or a valid orchestrator rollup
   retirement, and `aw check meta` verifies post-finalize integrity via the
   `evidence-changed-after-finalize` check (flagging post-finalize edits to `Observed evidence` or
   `E-*`/`V-*` items on finalized `executed` plans without rewriting plan bodies). There is no other
   way to reach `executed`.
6. **Retire** (any non-terminal status -> `superseded` or `not-executed`). Transition the plan with
   `aw ipd set superseded <id6> -m "<reason>"` or `aw ipd set not-executed <id6> -m "<reason>"`,
   which append the transition event, update the front-matter mirror, and move the file. Never file
   an un-run plan under `executed/`.

   When you replace a plan by hand, link the replacement with
   `aw ipd set <status> <replacement-id6> --supersedes <original-id6>` (or
   `aw set <status> <replacement-id6> --supersedes <original-id6>`). This command records
   `supersedes` in the replacement metadata log and inherits `blocks_release` from `<original-id6>`
   unless the replacement already sets a release gate or you pass `--blocks-release` explicitly
   (use `--blocks-release -` on the superseded plan when de-gating with no replacement gate).
   `aw check` reports two error rules for orphaned obligations:
   `check.superseded-plan-release-gate-dropped` flags a post-cutover superseded gate-only plan
   (`blocks_release` without `from_backlog`) that has no live or executed successor via `supersedes`
   or `split_from`, and `check.ipd-dependency-retired-target` flags any live plan carrying an
   `executed:` dependency edge to a `superseded` or `not-executed` plan before any run.

**Moving backwards.** A plan may step back only along enumerated legal backward edges (`reviewed` -> `to-review` to re-review after revision; `approved` -> `reviewed` to recover an approval). An operator may also re-review a `reviewed` or `approved` plan with `aw oc review <id6> --yes` (or `aw agy review <id6> --yes`), which withdraws approval, demotes the plan to `to-review` at runner dispatch, and leaves it at `reviewed` awaiting fresh human approval. Any other backward move is refused by `aw check`. Leaving a terminal directory is refused unless `--allow-terminal-reopen` is given. Do not use it to patch finished work; write a new corrective plan instead.

**Runners.** `aw oc run` and `aw agy run` automate steps 3 to 5 for every `approved` plan. They order
the queue by dependency, give each plan its own isolated worktree, and retire an orchestrator once
all of its children are `executed`.

### Standing reusable IPDs

A standing plan under `.aw/records/plans/reusable/` with status `reusable` is not terminal and
never moves to `executed/`. Each run executes the standing plan as an independent instance rather
than finalizing the source record (specification `76hik-sih74` Section 4.7):

- **Source immutability (`IPD-REUSE-SOURCE-STABLE`):** `aw ipd begin` freezes the standing plan's
  raw source bytes and pre-instance dependency state. During and after execution, the standing
  source file must remain in `.aw/records/plans/reusable/` with status `reusable`, dependencies
  satisfied at instance start, and unchanged bytes. Any mutation or move triggers immediate
  containment and fails the item.
- **Frozen instance execution record (`IPD-REUSE-INSTANCE`):** Instead of editing the standing
  source plan, the runner writes a separate gitignored frozen instance execution record keyed by
  `run_id` at `<runs root>/<run-id>/instances/<id6>.json` (via
  `agent_workflows/reusable_ipd.py::write_reusable_instance_record` and
  `agent_workflows/runner_shared.py::complete_reusable_ipd_instance`). Each record captures the
  frozen plan digest, every passing `V-*` result, evidence bindings, scope delta, and commit set.
  An incomplete or invalid record triggers a bounded retry and then fails the item.
- **Non-terminalization (`IPD-REUSE-NO-TERMINAL-MOVE`):** Moving a reusable plan to `executed/` or
  transitioning its status to `executed` is forbidden across `aw ipd finalize`
  (`agent_workflows/ipd_lifecycle.py::finalize`), metadata transition validation
  (`agent_workflows/artifact_meta.py::validate_transition_edge`), and the local pre-commit gate
  (`agent_workflows/hooks/executed_transition_gate.py::check`). Any terminalization attempt
  triggers immediate containment and fails the item.
- **Operator inspection:** Inspect recorded reusable instance results with `aw runs <run-id>` for
  driver runs (`agent_workflows/run_viewer.py`) and `aw runs show <run-id>` for ledger runs
  (`agent_workflows/run_cli.py`).

### Quick-pipeline auto-approval

Specification `96kuv-bif43` Part 2 allows a runner to clear a qualifying small plan from `reviewed`
to `auto-approved` without `--full-auto`, governed by the lifecycle automation policy
(`96neb-muh63`, Section 9). Existing `--full-auto` behavior stays unchanged whether or not the
quick-pipeline opt-in is enabled.

#### Repository opt-in (off by default)

Enable quick-pipeline auto-approval per repository in `.aw/config/project.json` under
`quickpipe.auto_approve_without_full_auto`:

```json
{
  "quickpipe": {
    "auto_approve_without_full_auto": true
  }
}
```

This setting defaults to `false` when the file, the `quickpipe` object, or the key is absent. The
reader (`config.quickpipe_auto_approve_without_full_auto`) returns `true` only for a strict JSON
boolean `true`. Invalid JSON or non-boolean values (such as `"true"` or `1`) emit a warning and
fail closed to `false`.

#### Qualification and policy conditions

When `--full-auto` is not active and `quickpipe.auto_approve_without_full_auto` is `true`, the
runner clears a `reviewed` plan at queue-build or after a review turn only when all of the
following hold on the plan's current text and authoritative metadata log:

1. The plan metadata records `pipeline: quick`.
2. The recorded gate review tier is `review_depth: simple`. The review agent assigns the tier, and
   the runner never infers or alters it.
3. The review readiness is attested and approving (`plan_readiness.is_plan_review_approved` returns
   `true` for `go` or `go-pending-approval`; `no-go` or absent readiness fails closed).
4. All eight mechanical admission rules of specification `96kuv-bif43` Section 3.2 pass on the
   plan's current text and metadata (not an orchestrator, no unresolved blocking open questions
   including `format: v2` metadata-log questions, not `Attended: required`, no `.spec.md` scope
   entries, no `quickpipe.excluded_paths` matches, explicit non-placeholder `scope_paths`, at most
   2 `E-*` items and 1 task group, and at most 3 literal scope entries).
5. The lifecycle automation policy (`lifecycle_policy`) permits `ipd:reviewed->auto-approved`.

```mermaid
flowchart TD
    Rev["Plan reaches reviewed"] --> Opt{"--full-auto or repo opt-in?"}
    Opt -->|Neither| Stop1["Stop at reviewed (human approval required)"]
    Opt -->|--full-auto + readiness approved| Pol{"lifecycle_policy permits ipd:reviewed->auto-approved?"}
    Opt -->|Quick opt-in| Qual{"pipeline=quick, review_depth=simple, readiness approved, Section 3.2 passes?"}
    Qual -->|No| Stop2["Fallback to reviewed (tier, history, review record unchanged)"]
    Qual -->|Yes| Pol
    Pol -->|No| Stop3["Stop at reviewed (needs_input=true, ipd-auto-approve-refused)"]
    Pol -->|Yes| Clear["Set auto-approved (actor: aw <host> run quick-pipeline) and emit ipd-auto-approved"]
    Clear --> ReQ["Re-queue action=execute in a separate isolated lane worktree"]
```

#### Clearance, turn isolation, and fallback

- **Honest automated status and attribution:** Quick-pipeline clearance writes `auto-approved`
  exclusively and never writes human `approved`. The runner records the automated actor
  `aw <host> run quick-pipeline` (never `--full-auto`), emits `ipd-auto-approved` in
  `events.jsonl`, and re-queues `action: execute` (unless the run action is `review`).
- **Separate turns and isolated worktrees:** Review and execution remain separate runner turns.
  Execution runs in its own isolated lane worktree (`isolate_worktree`), and the plan file,
  metadata event-log history, review records, and `E-*`/`V-*` evidence stay intact.
- **Standard-path fallback:** When `quickpipe.auto_approve_without_full_auto` is off, `pipeline`
  is not `quick`, `review_depth` is not `simple`, `readiness` is not approved, or any Section 3.2
  rule fails on the current text, the plan stops at `reviewed` awaiting normal approval. No
  quick-pipeline check modifies `review_depth`, workflow history, or review records.
- **Policy denial:** When a qualifying quick plan is denied by `lifecycle_policy`
  (`ipd:reviewed->auto-approved` closed), the plan stays at `reviewed`, the runner does not
  re-dispatch `action: execute`, sets `needs_input: true`, and appends `ipd-auto-approve-refused`
  to `events.jsonl`.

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
| `-> implemented` | human or deterministic `aw` closeout | `--evidence <path>` that resolves to a real artifact, such as the executed plan or orchestrator. Governed under policy condition `C-7` (`96neb-muh63` Section 6.4); managed worker lanes (`AW_EXECUTION_ROLE=worker`, invariant `C-8`) are refused fail-closed even with `--evidence`. |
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

## 9. Lifecycle automation policy

Specification `96neb-muh63` defines one shared, configurable permission surface deciding whether an
actor may perform a lifecycle status transition. Every lifecycle setter and automated runner caller
consults one pure predicate (`agent_workflows/lifecycle_policy.py::evaluate_transition`), and
automated callers execute transitions through one shared driver-agnostic performer
(`agent_workflows/lifecycle_policy.py::perform_policy_transition`) registered against
`AUTOMATED_TRANSITION_INVENTORY`. The policy extends `attention_contract.TRANSITION_AUTHORITY` and
reuses `ipd_schema.READY_TO_EXECUTE` (`approved` and `auto-approved`) rather than defining parallel
tables.

### Configuration in `.aw/config/project.json`

Configure project-wide automation rules under the top-level `lifecycle_automation_policy` key in
`.aw/config/project.json`. Only two subkeys are allowed: `"transitions"` and `"conditions"`.

```json
{
  "lifecycle_automation_policy": {
    "transitions": {
      "ipd:reviewed->auto-approved": "deny",
      "backlog:*->done": "allow"
    },
    "conditions": {
      "C-1": "deny",
      "C-2": "deny"
    }
  }
}
```

- **Pair-key syntax (`"transitions"`):** Each key names an artifact type and legal transition as
  `<type>:<old>-><new>` (exact match, such as `ipd:reviewed->auto-approved`) or
  `<type>:*->target` (wildcard source, such as `backlog:*->done`). Each value must be `"allow"` or
  `"deny"`. When both an exact key and a wildcard key match, the exact key takes precedence.
- **Permissive default:** An unlisted `(artifact-type, transition)` pair defaults to permitted for
  automation, subject to every invariant and the contract-closed set below. `DEFAULT_CLOSED_TRANSITIONS`
  closes the two contract-closed wildcard pairs by default so existing automation (including
  `--full-auto` clearing `ipd:reviewed->auto-approved`) continues working unchanged when the policy
  key is absent.
- **Fail-closed `config-error` validation (contrasted with `review_findings_gate`):** An absent
  `.aw/config/project.json` file, or one without `lifecycle_automation_policy`, uses the shipped
  default with zero errors. If `.aw/config/project.json` exists and is unreadable or invalid JSON,
  or if `lifecycle_automation_policy` contains an unknown subkey, a malformed or illegal pair key,
  a value outside `"allow"`/`"deny"`, an `"allow"` entry for a contract-closed transition, an
  unknown condition key, or any Section 4.1 INVARIANT key, the reader records explicit errors and
  every policy-governed transition fails closed with `config-error` (also surfaced by `aw check` as
  `check.lifecycle-policy-config-invalid`). This differs deliberately from
  `review_findings_gate.block_at`: `review_findings_gate` defaults to fail-closed (`high`), so a
  typo falling back to the default stays safe, whereas `lifecycle_automation_policy` defaults to
  permissive, so falling back on a typo in a `"deny"` rule would silently open a closed transition.

### Contract-closed transitions

Two wildcard transitions are `contract-closed` for automated actors (`96neb-muh63` Section 6.4).
No configuration entry in `.aw/config/project.json` and no `--policy-allow` flag can open them; any
automated attempt or `--policy-allow` targeting them is refused with `contract-closed`.

| Wildcard transition | Why automation cannot perform it |
|---|---|
| `ipd:*->approved` | Human `approved` requires `--by-human` and the human `Approval:` attestation. The honest automated sibling status is `auto-approved`. |
| `spec:*->approved` | Spec approval requires human `--by-human` attestation from every legal source status (including `reviewed` and `deferred`). |

By contrast, `ipd:*->executed` (via gated `aw ipd finalize` or orchestrator rollup retirement),
`backlog:*->done`, and `spec:*->implemented` (via deterministic tool-owned closeout with resolvable
`--evidence` and non-human automated actor) are not contract-closed. They are governed by the
configurable policy (`C-7` and pair-key rules), so a maintainer may close them in
`.aw/config/project.json` and open a single call with a recorded `--policy-allow` override. Managed
worker lanes (`AW_EXECUTION_ROLE=worker`) remain barred from setting `spec:*->implemented` under
invariant `C-8`.

### POLICY versus INVARIANT conditions

Only conditions classified as `POLICY` (`96neb-muh63` Section 4.1) may appear under `"conditions"`
or on the CLI. `INVARIANT` conditions are always enforced and cannot be expressed in configuration
(refused as `config-error`) or on the CLI (refused as `invalid-override`).

| Condition | Class | Default / rule |
|---|---|---|
| `C-1` | POLICY | Unresolved blocking open question (defaults to `deny`). |
| `C-2` | POLICY | Unresolved non-blocking open question (defaults to `allow`). |
| `C-3` | POLICY + INVARIANT floor | Unfixed review findings below `review_findings_gate.block_at` are POLICY (default `allow`, with threshold configurable via `review_findings_gate.block_at`). Any unfixed finding at or above the effective threshold is an un-overridable INVARIANT floor. |
| `C-4` | INVARIANT | Stale `aw ipd begin` receipt (only the specified additive `Scope-Paths` widening is accepted). |
| `C-5` | INVARIANT demand + POLICY answer | The demand that out-of-scope edits carry `--scope-reason` (`C-5-DEMAND`) is INVARIANT. Whether an automated actor may supply `--scope-reason` unattended (`C-5`) is POLICY (default `allow`). |
| `C-6` | INVARIANT `->done` + POLICY warned | The `Blocks-Release` gate on `backlog:*->done` (`C-6-DONE`) is INVARIANT. Whether warned `Blocks-Release` transitions (`->parked` and priority demotion, `C-6`) refuse is POLICY (default `allow`). |
| `C-7` | POLICY | Whether an automated actor may write a terminal status, including deterministic backlog and specification auto-closeout over `from_backlog`, `from_spec`, and `graduated_to` links (defaults to `allow`; opt out on direct commands with `--no-auto-close`). |
| `C-8` | INVARIANT | Worker/coordinator role containment (including `status_set` worker-role refusal on `spec:*->implemented` under `AW_EXECUTION_ROLE=worker`) and live plan holder lock. |
| `C-9` | INVARIANT | Non-empty, parenthesis-free actor string. |
| `C-10` | INVARIANT | Nested child tool identity verification. |

### Directional CLI overrides and automated distinguishability

All seven lifecycle transition verbs (`aw set`, `aw approve`, `aw ipd set`, `aw specs set`,
`aw backlog set`, `aw prompts set`, and `aw ipd finalize`) accept repeatable `--policy-allow KEY`
(loosening) and `--policy-deny KEY` (tightening), where `KEY` is a transition key or a POLICY
condition ID (`C-1`, `C-2`, `C-3`, `C-5`, `C-6`, `C-7`).

- **Tightening (`--policy-deny`)** applies to every caller (human or automated), beats
  `--policy-allow` when both name the same rule, and is never recorded in artifact history.
- **Loosening (`--policy-allow`)** opens a `policy-closed` transition or condition for that call.
  It is recorded in the metadata log (`actor` string, transition message note, and `overrides`
  list entry `policy-allow`, inspected via `aw show <id6> --history`) only when it actually opened
  a closed rule. It never opens a `contract-closed` transition or an `INVARIANT`.
- **Automated distinguishability (`96neb-muh63` Sections 5.4 and 8.3):** Every automated advance
  must remain distinguishable from a human action, and no policy setting or override relaxes this
  rule. Automated transitions use a distinct sibling status when one exists (`auto-approved`, never
  carrying the human `Approval:` field), always record an automated actor string (never `--by-human`
  and never a bare human-looking actor string), and record any effective `--policy-allow` override
  in the metadata log.

### Three-way verdict flow

```mermaid
flowchart TD
    Start["Inputs: (type, transition), condition_state, resolved_policy, overrides, actor"] --> CC{"Contract-closed transition or<br/>--policy-allow on contract-closed?"}
    CC -->|Yes| R_CC["REFUSE: contract-closed"]
    CC -->|No| Cfg{"Policy config valid?"}
    Cfg -->|No| R_Cfg["REFUSE: config-error"]
    Cfg -->|Yes| Inv{"Invariants (C-3 floor, C-6 ->done, C-9)<br/>and distinguishability satisfied?"}
    Inv -->|No| R_Inv["REFUSE: invariant"]
    Inv -->|Yes| Pol{"Override tokens valid and rule open?<br/>(--policy-deny beats --policy-allow)"}
    Pol -->|"No (policy rule or --policy-deny)"| R_Pol["REFUSE: policy-closed"]
    Pol -->|"No (bad token or invariant key)"| R_Ovr["REFUSE: invalid-override"]
    Pol -->|Yes| Att{"Automated actor or effective<br/>--policy-allow override?"}
    Att -->|Yes| PermitAtt["PERMIT_WITH_ATTESTATION<br/>(automated actor / sibling status / recorded --policy-allow)"]
    Att -->|No| Permit["PERMIT"]
```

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
