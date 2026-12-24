# Multi-participant specification and research synthesis (`aw synth`)

`aw synth` runs isolated multi-model specification and research synthesis (approved specification `37jip-mej96`). It freezes one brief and repository snapshot, dispatches independent participants in detached git worktrees, runs bounded refinement loops, merges blind-labeled outputs into one working record with deterministic provenance checks, stops for human decisions when required, and finalizes records through crash-safe owner-verb transitions.

## Quick start

Configure user-local preferences once from your existing runner profiles, preview the run plan, execute, and finalize:

```bash
aw synth config init --apply
aw synth config show
aw synth spec brief.md
aw synth spec brief.md --apply
aw synth finalize last --apply
```

Start and mutating verbs preview by default and write nothing until you pass `--apply`. The only exceptions are `aw synth accept` and `aw synth decide --choose`, which record a single attested event and require `--by-human` whenever human judgment applies.

## User-facing lifecycle

```mermaid
flowchart TD
    Start["Brief file, stdin, or --brief-text"] --> Preview["Preview plan (no --apply)"]
    Preview --> Mode{"--prepare-only?"}
    Mode -->|Yes| Prep["prepared: prompts rendered in brief companion"]
    Prep --> Ext["External execution + aw synth import --returns --apply"]
    Ext --> Resume["aw synth resume --apply"]
    Resume --> Ref
    Mode -->|No| Gen["generate: isolated worktrees per participant"]
    Gen --> Ref{"thorough and N >= 2?"}
    Ref -->|Yes| CandRef["refine: bounded review-revise per candidate"]
    Ref -->|No| Gate1{"--gates each?"}
    CandRef --> Gate1
    Gate1 -->|Yes| SG1["waiting-for-human (stage-gate): accept each candidate"]
    SG1 --> Synth
    Gate1 -->|No| Synth{"2+ sources?"}
    Synth -->|Yes| Merge["synthesize: blind-labeled merge + provenance check"]
    Synth -->|No| WorkDoc["working record from single survivor"]
    Merge --> Conf{"needs: maintainer conflict?"}
    Conf -->|Yes| Dec["waiting-for-human (decision-needed): aw synth decide"]
    Dec --> SRef
    Conf -->|No| SRef["synth-refine: bounded review-revise on working doc"]
    WorkDoc --> SRef
    SRef --> Ver{"thorough mode?"}
    Ver -->|Yes| Verify["verify: coverage, attribution, citations"]
    Ver -->|No| Gate2{"--gates each?"}
    Verify --> Gate2
    Gate2 -->|Yes| SG2["waiting-for-human (stage-gate): accept working doc"]
    SG2 --> Ready["ready-to-finalize"]
    Gate2 -->|No| Ready
    Ready --> Fin["aw synth finalize --apply"]
    Fin --> Term["finalized-clean (exit 0) or finalized-with-limitations (exit 1)"]
```

## Modes and syntax

Two independent axes control how you invoke a run and how much work the engine performs.

### Concise versus explicit syntax

Concise syntax reads your default roster and mode from `<config_dir>/synth-preferences.json`:

```bash
aw synth spec brief.md --apply
```

Explicit syntax spells every resolved setting on the command line and reads only your user-local `runner-profiles.json`:

```bash
aw synth spec brief.md --set cachelyr --slug cache-layer --mode thorough \
  --with opus=opus-high:opus55high --with gem=agy-gem:gemini38flashhigh \
  --with sol=sol-med:gpt61solmedium --role synthesize=opus \
  --budget gem:task_size=small --budget gem:max_input_tokens=60000 \
  --refine-cap 3 --synth-refine-cap 3 --max-dispatches 40 --retry-budget 2 \
  --concurrency 3 --gates exceptions --no-allow-reduced --no-commit \
  --no-interactive --agent --apply
```

### Quick versus thorough modes

`--mode quick` and `--mode thorough` (default) control loop depth and verification scope without relaxing deterministic checks, isolation rules, provenance checks, or finalization gates.

| Setting | `quick` | `thorough` |
| --- | --- | --- |
| Participants used for generation | Whole resolved roster | Whole resolved roster |
| Per-candidate refinement cap (`N >= 2` only) | `0` | `3` |
| Candidate reviewer | Author in a fresh session | Rotation across participants |
| Synthesis stage | Runs when 2 or more sources exist | Runs when 2 or more sources exist |
| Working-document `synth-refine` cap | `1` | `3` |
| `verify` dispatch | Skipped (deterministic checks only) | Runs after `synth-refine` |
| Research citation check scope | High-impact claims only | All claims with confidence `medium` or higher |
| Default `--max-dispatches` | `12` | `40` |
| Recorded `assurance` field | `quick` | `thorough` |

In `quick` mode, if the single `synth-refine` review finds a material issue and revises it without a confirming re-review, the loop ends `capped-unverified` (`fixes-unverified`). Finalization treats `capped-unverified` as a soft limitation unless a human first runs `aw synth accept <run> <doc-id6> --by-human --message "<why>"`.

## Configuration, rosters, and `aw synth config`

`aw synth` separates launch credentials and model identifiers from synthesis preferences and repository policy:

| Layer | File | Scope | Owner |
| --- | --- | --- | --- |
| Runner profiles | `<config_dir>/runner-profiles.json` | User-local | `aw oc profile`, `aw agy profile`, `aw profile` |
| Synth preferences | `<config_dir>/synth-preferences.json` | User-local | `aw synth config` |
| Project policy | `.aw/config/project.json` (`synth` key) | Tracked in repo | Repository maintainer |
| Model vocabulary | Package data and `.aw/config/research-models.toml` | Layered | `aw research add-model` |

`<config_dir>` is `${XDG_CONFIG_HOME:-~/.config}/agent-workflows/`. Synth stage roles (`synthesize`, `select`, `verify`, `refine`, `synth-refine`) live in `synth-preferences.json`, never in `runner-profiles.json`'s `roles` map (see [runner-profiles.md](runner-profiles.md)). Assigning `--role generate=<label>` is refused with exit 2 because every roster participant generates unless narrowed with `--only`.

Manage synth preferences without touching `runner-profiles.json` or repository files:

```bash
aw synth config show
aw synth config init --apply
aw synth config set mode thorough --apply
aw synth config set modes.thorough.max_dispatches 40 --apply
aw synth config unset defaults.gates --apply
aw synth config roster set trio \
  --participant opus=opus-high:opus55high \
  --participant gem=agy-gem:gemini38flashhigh \
  --participant sol=sol-med:gpt61solmedium \
  --role synthesize=opus --default --apply
aw synth config roster rm trio --apply
```

Value resolution follows strict precedence (highest first): explicit CLI flags, named roster (`--roster`) or explicit roster (`--with`, mutually exclusive with `--roster`), `defaults` in `synth-preferences.json`, `modes.<mode>` in `synth-preferences.json`, repository project policy ceilings, and built-in defaults. A project policy under `.aw/config/project.json` (`synth`) can enforce ceilings such as `max_participants`, `max_dispatches_ceiling`, `allowed_providers`, and `template_dir`; any resolved value above a ceiling fails at preview with exit 2 (`policy-ceiling` or `provider-not-allowed`).

At preview, `aw synth` probes each participant against `aw host capabilities` (`read_only` action class) and the host catalog:

- `ok` (displayed as `confirmable` when the host confirms the launched model): ready to run.
- `requested-unconfirmable`: proceeds, but the host cannot confirm a requested setting (for example Antigravity effort).
- `catalog-missing`: refused at preview unless you pass `--allow-uncataloged <label>`.
- `refused`: host capability refuses `read_only` or the runner is unsupported in release 1 (exit 2).

## Reproducible exports and run reuse

Every run freezes its resolved configuration, brief digest, obligations (`B-1..B-n`), and source-commit packet before any dispatch launches.

- `aw synth status <run> --explicit` prints an equivalent explicit `aw synth` start command.
- `aw synth status <run> --export-config` writes the frozen configuration as JSON to stdout.
- `aw synth spec brief.md --config exported.json --apply` (or `aw synth research ... --config exported.json`) starts a new run from that frozen configuration and reproduces the same frozen request digest.
- `--request-id <token>` makes start and `--prepare-only` idempotent: repeating the same request returns the existing run (`request_id_reused: true`), while reusing the token with changed settings exits 2 (`request-id-conflict`).
- `--from-run <run> --reuse generate|refine|none` supersedes an earlier non-terminal or finished run on the same setid without hitting `set-busy`, reuses validated candidate revisions by digest (`reused_from: <id6>@r<k>`), and locks `--source-commit` to the earlier run's commit (a mismatched `--source-commit` exits 2 `commit-mismatch-under-reuse`).
- `--source-scope <path>` (repeatable) restricts repository files included in the frozen source packet; an out-of-scope file exits 2 (`source-out-of-scope`).

## Gates, spec reconsideration, research inputs, and external runs

### Stage gates (`--gates exceptions|each`)

- `--gates exceptions` (default): pauses only when an exception occurs (`reduced-participation`, `decision-needed`, `unknown-outcome`, `artifact-modified`, `leak-detected`, `identity-mismatch`, `catalog-missing`, `stage-failed`, `context-overflow`, or `stage-rejected-cap`).
- `--gates each`: adds human inspection pauses (`waiting-for-human` with reason `stage-gate`) after every candidate finishes its final check before synthesis, and after `verify` (or `synth-refine` in `quick` mode) before `ready-to-finalize`.

At a `stage-gate`, running bare `aw synth resume <run> --apply` exits 2 (`stage-gate-pending`). Accept each listed document first, then resume:

```bash
aw synth accept <run> <doc-id6> --by-human --message "Reviewed candidate"
aw synth resume <run> --apply
```

A stage-gate acceptance passes the gate without clearing any soft limitation or changing a loop outcome.

### Reconsidering an existing spec (`--from-spec`)

Pass `--from-spec <selector>` on `aw synth spec` to reconsider an existing specification without modifying the original file:

- `--incumbent hidden` (default): candidate generators do not see the existing specification; the synthesizer receives it as an additional source so independent drafts can be compared against the incumbent.
- `--incumbent visible`: generators receive the existing specification directly.
- The working and final specifications carry `from_spec` lineage pointing to the incumbent specification.

### Grounding a spec in research (`--research-from`)

Pass `--research-from <run|id6>` on `aw synth spec` to include a finalized research `findings` report in every generator's frozen source packet.

### Multiple alternative synthesizers (`--synthesizers`)

Pass `--synthesizers <label>,<label>[,...]` on `aw synth spec`, `aw synth research`, or `aw synth import` to produce one independent alternative synthesis per named participant instead of a single synthesis. Each named participant synthesizes the same blind-labeled candidates independently and publishes a tracked research `source-draft` record carrying `run_role: alternative-synthesis`. The run then chooses one alternative synthesis to become the working document and advances into `synth-refine` and `verify`.

```bash
# Automatic blind selector dispatch (3-participant roster: opus and sol synthesize, gem selects)
aw synth spec brief.md --roster trio --synthesizers opus,sol --apply

# Explicit selector role override
aw synth spec brief.md --roster trio --synthesizers opus,sol --role select=gem --apply

# Maintainer selection (pauses in waiting-for-human with reason synthesis-selection-needed)
aw synth research questions.md --roster pair --synthesizers opus,sol --selection-mode human --apply
aw synth decide last selection --choose sol --message "Stronger evidence coverage" --by-human
aw synth resume last --apply
```

```mermaid
flowchart TD
    Cands["2+ synthesis sources"] --> AltSyn["Parallel alternative syntheses (--synthesizers a,b)"]
    AltSyn --> Mode{"Selection mode and selector available?"}
    Mode -->|"auto + non-synthesizer selector (gates=exceptions)"| BlindSel["Blind select-synthesis dispatch (S-A, S-B, ...)"]
    Mode -->|"human, all-synthesizers, or gates=each"| WaitHuman["waiting-for-human (synthesis-selection-needed)"]
    BlindSel --> SelOut{"Selector chooses or escalates?"}
    SelOut -->|"selected: S-A"| Attach["Attach unselected alternatives as matrix-only rejected rows"]
    SelOut -->|"needs: maintainer"| WaitHuman
    WaitHuman --> Decide["aw synth decide <run> selection --choose <alt-id6|label|S-A|recommendation> --message <text> --by-human"]
    Decide --> Resume["aw synth resume <run> --apply"]
    Resume --> Attach
    Attach --> WorkDoc["Selected synthesis becomes working record -> synth-refine -> verify -> finalize"]
```

Selection and validation rules:

- **Flag constraints**: `--synthesizers` requires at least 2 distinct active roster labels and at least 2 synthesis sources (2 or more active participants, or 1 participant plus a hidden `--from-spec` incumbent). Combining `--synthesizers` with explicit `--role synthesize=<label>` exits 2 (`conflicting-synthesizer-flags`). Combining `--selection-mode human` with explicit `--role select=<label>` exits 2 (`conflicting-selection-flags`).
- **Selection mode (`--selection-mode auto|human`)**: Under `auto` (default), `aw synth` assigns the `select` role from `--role select=<label>`, the roster's saved `select` role, or the first active roster participant not listed in `--synthesizers`. When every active participant is a synthesizer (for example a 2-participant roster with `--synthesizers opus,sol`) or when `--gates each` is active, `aw synth` skips automatic selection and pauses in `waiting-for-human` (`synthesis-selection-needed`). Under `human`, the run always pauses in `waiting-for-human` (`synthesis-selection-needed`).
- **Blind selector isolation**: The `select-synthesis` dispatch runs inside an isolated worktree and receives only the frozen brief, obligations, and blind-labeled alternative syntheses (`S-A`, `S-B`, ...) without synthesizer identities or metadata. The selector writes a tracked `assessment` record and either selects one blind label or sets `"selected": null` with `"needs": "maintainer"` (optionally naming a recommended blind label) so the maintainer decides.
- **Maintainer selection (`aw synth decide`)**: When paused in `synthesis-selection-needed`, running bare `aw synth resume <run> --apply` exits 2 (`selection-pending`). Resolve selection with `aw synth decide <run> selection --choose <alt-id6|label|S-A|recommendation> --message "<text>" --by-human` (where `S-A` and `recommendation` are accepted when a blind selector ran and recorded them), then continue with `aw synth resume <run> --apply`.
- **Candidate-level matrix provenance only**: The engine never merges text from an unselected alternative synthesis into the working document body and never feeds any synthesis into a later synthesis (`--from-run --reuse refine` excludes `alternative-synthesis` records). Instead, every unselected alternative synthesis is attached deterministically to the selected synthesis's reconciliation matrix as a candidate-level source row with `origin: alternative-synthesis`, `relation: conflict`, `disposition: rejected`, and `target: null`. At finalization, non-rejected unselected syntheses move to `reference/YYYYMM/` with `outcome: informational` (`consumed-by` naming the final spec ID on spec runs, or empty on research runs), `<brief-stem>.data/alternatives/` is leak-scanned, and `## Synthesis provenance` lists all alternative syntheses and the selection mode.
- **Dispatch and `NN` planning impact**: With `K` alternative synthesizers (`K >= 2`), both quality dispatches (`Q`) and minimum dispatches (`M`) count `K` synthesis dispatches instead of `1`, plus `1` additional dispatch when an automatic blind selector is resolved (and `0` extra dispatches when maintainer selection applies). Worst-case dispatches remain `W = Q * (1 + retry_budget)`. For `N >= 2` participants, the `NN` record upper bound increases from `6 * N + 7` to `6 * N + 7 + 3 * K + 3` to reserve space for the alternative syntheses, selector assessment, and up to two synthesis redos.

### Prepare-only runs and external imports (`--prepare-only`, `import`)

`aw synth` supports two import workflows:

1. **Prepared external dispatches (`--prepare-only` and `import --returns`)**: freeze inputs and render every prompt into the brief companion directory without launching any Agent Coding Environment (ACE), run those prompts in any external tool (such as Codex or Claude Code), validate and adopt the returned outcome envelopes, and resume synthesis without launching generation dispatches:

   ```bash
   aw synth spec brief.md --prepare-only --apply
   aw synth import <run> --returns returns.json --apply
   aw synth resume <run> --apply
   ```

   Every returned outcome is validated against its dispatch `input_digest`, schema, end marker (`<!-- synth:end -->`), and SHA-256 document hashes. A manifest with mixed valid and stale entries adopts the valid ones, reports the refused entries, and exits 1.
2. **Pre-authored candidate documents (`aw synth import`)**: adopt existing candidate files directly into a new run starting at `refine` or `synthesize` (running the leak scanner first unless `--allow-leaks --by-human` is passed):

   ```bash
   aw synth import --kind spec --brief brief.md \
     --candidate a=cand-a.md@opencode/opus55high \
     --candidate b=cand-b.md@agy/gemini38flashhigh \
     --from-stage synthesize --apply
   ```

## Reduced participation, budgets, limits, and commit safety

### Reduced participation and single-survivor fallback

If one or more participants exhaust retries during generation:

- By default (`--no-allow-reduced`), the run pauses in `waiting-for-human` (`reduced-participation`). Inspect the failure and continue with `aw synth resume <run> --continue-reduced --apply`.
- With `--allow-reduced`, the run continues automatically as long as at least one candidate survives.
- If only one candidate survives out of a multi-participant roster, the engine skips synthesis, builds the working record directly from the survivor's latest revision (recording `participation: 1 of N` and no reconciliation matrix), and leaves the finalized spec at `draft`.
- If all participants fail, the run always pauses in `reduced-participation`, and `resume --continue-reduced` exits 2 (`no-candidates-available`).

### Budgets, dispatch caps, and wall-clock limits

Every dispatch (including retries and post-rejection reruns) decrements one global counter bounded by `--max-dispatches` (1 to 200). Before launching, preview computes:

- `Q`: quality dispatches for the configured roster, unit splits, refinement caps (`--refine-cap`, `--synth-refine-cap`), synthesis, verify, and research citation checks.
- `W = Q * (1 + retry_budget)`: worst-case dispatches including `--retry-budget` (default 2).
- `M`: minimum dispatches required to produce a final record.

If `--max-dispatches` is below `M`, start refuses before writing anything (`ceiling-below-minimum`, exit 2). On an interactive terminal, starting a run with `W > 40` prompts once for confirmation unless `--yes` is passed.

Pass `--max-seconds <N>` to enforce a wall-clock execution budget in seconds. Time spent paused in `waiting-for-human` does not count toward `--max-seconds`. When either `--max-dispatches` or `--max-seconds` expires, the engine launches no new dispatch and enters `capped` (exit 1).

Per-dispatch limits are controlled by `--concurrency` (1 to 8), `--dispatch-timeout` (up to 8 hours; defaults are `90m` for generate and synthesize and `45m` otherwise), and `--stall-timeout` (seconds; default `1800`, `0` disables). Participant context budgets (`task_size`, `max_input_tokens`, `max_output_tokens`, `reserve_fraction`) are discovered from OpenCode where available (falling back to `32000/8000 (fallback)` when undiscoverable) and can be overridden with `--budget <label>:<key>=<value>`. When a packet exceeds a participant's budget, or when a `task_size: small` participant receives more than 12 obligations, generation splits into bounded units, assembles them deterministically, and runs an integration review.

### Commits (`--commit` is off by default)

`--commit` defaults to off (`--no-commit`), so `aw synth` leaves published records uncommitted in the working tree for review. Passing `--commit` (or setting `defaults.commit: true` in `synth-preferences.json`) commits each stage's published records through `aw commit --no-plan`, path-scoped to that stage's files.

## Stage recovery and operational commands

Every run writes durable state to `<runs_root>/run-*/` and mirrors durable provenance (frozen config, hash-chained event log copy, dispatch summaries without session IDs, rendered prompts, findings, claims, revisions, and finalize journal/receipt copies) into the brief's `<brief-stem>.data/` companion directory.

| Command | Purpose |
| --- | --- |
| `aw synth list [--active] [--set <setid>]` | List synth runs in this repository. |
| `aw synth status [<run>] [--plan] [--explicit] [--export-config]` | Inspect stage progress, loop outcomes, warnings, explicit command, or frozen JSON config (`<run>` defaults to `last`). |
| `aw synth findings <run> [--open] [--doc <id6>] [--severity <min>]` | Inspect recorded findings, dispositions, and affected obligations. |
| `aw synth resume <run> [--continue-reduced] [--defer-decisions] [--retry-stage] --apply` | Continue a `prepared`, `interrupted`, or resolved `waiting-for-human` run from its last durable event. |
| `aw synth accept <run> <doc-id6> [--edit] --by-human --message "<text>"` | Accept a `capped-open`/`oscillating`/`capped-unverified` loop, pass a `stage-gate`, or adopt a hand edit (`--edit`) after `artifact-modified`. |
| `aw synth reject <run> <doc-id6> --reason "<text>" --apply` | Reject an unconsumed candidate or working document and requeue the stage if limits allow (refused after dependent stages start with `candidate-already-synthesized` or `use-from-run`). |
| `aw synth decide <run> <conflict-id> --choose <opt> --message "<text>" --by-human` | Resolve a `needs: maintainer` synthesis conflict (also recorded via `aw specs note`). |
| `aw synth decide <run> selection --choose <alt-id6\|label\|S-A\|recommendation> --message "<text>" --by-human` | Choose one alternative synthesis when a `--synthesizers` run pauses in `synthesis-selection-needed`. |
| `aw synth decide <run> <did> --recover-result <file> --apply` | Adopt a validated output for an `unknown-outcome` dispatch without relaunching. |
| `aw synth decide <run> <did> --abandon-attempt --reason "<text>" --by-human --apply` | Mark an `unknown-outcome` dispatch `abandoned` so `resume` can retry. |
| `aw synth cancel <run> [--reason "<text>"] --apply` | Stop active dispatches, remove worktrees, archive intermediates as `rejected`, and set any working spec to `parked` (refused with `already-published` after a finalize receipt exists). |
| `aw synth prune [--older-than <days>] --apply` | Delete disposable terminal run directories older than `--older-than` days (default 30) and any stale worktrees without touching tracked records or brief companions. |

Pressing `SIGINT` during a live dispatch stops the child cleanly, records `interrupted`, and exits 1; a subsequent `aw synth resume <run> --apply` recovers any valid completed outbox or retries lost dispatches and completes the run.

### Machine output (`--agent`)

Every `aw synth` leaf uses exit codes `0` (clean or preview), `1` (partial, stopped, findings, warnings, or finalized with limitations), and `2` (refusal or error). Under `--agent`, stdout emits exactly one schema-validated `aw.agent/v1` `result` or `error` JSONL line with local paths and session IDs redacted, and stage progress goes to stderr (`--progress jsonl` emits validated `aw.agent/v1` `item` lines on stderr). See [cli-agent-protocol.md](cli-agent-protocol.md).

## Finalization rules

Run `aw synth finalize <run> --apply` once a run reaches `ready-to-finalize` (or pass `--finalize` on start, or finalize from `capped` or `waiting-for-human` when no hard block exists). Finalization executes through an idempotent, crash-safe publication journal: repeating `finalize --apply` after a crash completes only unexecuted steps, and repeating it after success returns the same receipt with no duplicate records.

### Specification finalization (`to-review` versus `draft`)

A finalized specification moves to `to-review` automatically (`auto_advance: multi-model`, exit 0, `Next  /aw-spec-review <id6>`) only when every condition holds:

1. Two or more distinct models contributed to the synthesis (not one participant, not one survivor of a multi-participant run, not two variants of the same model ID, not one participant plus a hidden incumbent, and not imported candidates with `identity_class: unknown`).
2. All deterministic quality checks pass (no `TODO` placeholders, valid `aw specs check`, clean leak scan).
3. No soft limitations remain (no `capped-open`, `capped-unverified`, `oscillating`, open `needs: maintainer` conflicts, reduced participation, or open material findings).
4. `--keep-draft` was not passed.

If checks pass without limitations on a non-multi-model run, finalization leaves the spec at `draft`, exits 0 with `auto_advance: not-multi-model`, and prints `Next  aw specs set to-review <id6>`. Passing `--keep-draft` leaves the spec at `draft` with `auto_advance: kept-draft`.

If soft limitations remain, finalization writes `## Known limitations`, leaves the spec at `draft`, and exits 1 (`finalized-with-limitations`). On a multi-model run where deterministic checks pass, passing `--accept-limitations "<reason>" --by-human` records the human attestation and moves the spec to `to-review` (`auto_advance: limitations`).

`aw synth` never writes review-tree files under `.aw/records/reviews/` and never moves a specification to `reviewed`. Refinement rounds on working specifications write `op: review` events with `review_kind: refinement` referencing tracked research `assessment` records, so `aw check meta` reports zero round-count drift while `aw specs set reviewed <id6>` still requires an independent gate review (`/aw-spec-review`).

After a clean spec finalization, non-rejected intermediate research records move to `reference/YYYYMM/` with `consumed-by` naming the final spec ID, `## Synthesis provenance` links the final spec to its matrix, candidates, revisions, and dispatch summaries, and `aw attention` advances the brief from `active` to `done`.

### Research finalization

Research runs have no spec lifecycle (`--accept-limitations` exits 2 `not-applicable`). Finalization re-applies deterministic confidence caps, writes the final `findings` report body, promotes the `findings` record to `reference`, marks non-rejected intermediates `reference` with outcome `informational` and empty `consumed-by`, and cleans up all dispatch worktrees.

## Isolation honesty and identity classes

`aw synth` runs each dispatch inside a detached git worktree at the frozen `--source-commit`, with a dedicated input directory and outbox directory, and removes worktrees after copying outputs out. It rejects any dispatch that modifies tracked worktree files (`worktree-modified`) or staged inputs (`inputs-modified`).

Because host capabilities differ, preview, dispatch summaries, and `## Synthesis provenance` report isolation and identity honestly per participant:

- **OpenCode (`oc`)**: `isolation: enforced` (passes `OPENCODE_CONFIG_CONTENT` denying `external_directory` and `question`). Identity is verified from `opencode export` and recorded as `confirmed` (or `mismatch` if the host ran a different model, which halts the run without retrying).
- **Antigravity (`agy`)**: `isolation: instruction-only` (the headless `agy` invocation passes `--dangerously-skip-permissions`, so out-of-worktree reads are marked `not-controlled` and the participant is never described as `independent` without the `instruction-only` qualifier). Antigravity echoes only the requested model, so its `identity_class` is `echoed`, never `confirmed`.
- **Network**: marked `not-controlled` for all participants.

## Research evidence options

`aw synth research` requires a brief with a `## Questions` list (or `--brief-text "<question>"`) and enforces evidence rules across every stage:

- `--partition same|split`: under `same` (default), every participant answers all questions; under `split`, questions are partitioned across participants and single-participant questions are marked `single-source` in the reconciliation matrix.
- `--as-of YYYY-MM-DD`: sets the evidence cutoff date (default: UTC run start date); sources dated after the cutoff are preserved and tagged `after-as-of`.
- **Primary-origin corroboration**: sources citing the same URL or primary `origin` count as one independent origin regardless of how many secondary pages quote them.
- **Citation checks and deterministic confidence caps**: citation checks run before reconciliation and (for `N >= 2`) after reconciliation. Claims backed only by `unsupported` sources are capped at `low`. No final claim confidence may exceed the highest confidence any candidate assigned, and any claim raised or newly introduced during `synth-refine` after the last citation check is capped at `low` (tagged `introduced-by: synthesis`) and listed under `## Contradictions and open evidence`.
- **Report structure and inconclusive answers**: final reports separate `## Facts`, `## Inferences`, `## Recommendations`, and `## Contradictions and open evidence`. A question that verified evidence proves cannot be decided is a complete answer (`finalized-clean`, exit 0); a question that no participant investigated produces `finalized-with-limitations` (exit 1).

## Release-1 boundary

Release 1 ships headless dispatch for OpenCode (`oc`) and Antigravity (`agy`) only. Multi-synthesizer alternative selection (`--synthesizers`, `--selection-mode`, `--role select`, and `aw synth decide <run> selection`) is shipped across `aw synth spec`, `aw synth research`, and `aw synth import`. The following features remain deferred outside release 1:

- **Codex (`codex`) and Claude Code (`claude`) ACE adapters**: refused at preview (`ace-unsupported` or `profile-unresolved`). Use `--prepare-only --apply` followed by `aw synth import <run> --returns <manifest.json> --apply` to include outputs produced externally.
- **Token and cost caps (`max_tokens`, `max_cost`)** and **background runs (`--detach`)**: deferred; use `--max-dispatches`, `--max-seconds`, and foreground `SIGINT` + `resume`.
- **Antigravity enforced OS read/write isolation**: Antigravity dispatches remain `instruction-only` in release 1.

## See also

- [runner-profiles.md](runner-profiles.md) for creating `oc` and `agy` profiles (including `agy` `--variant`).
- [cli-agent-protocol.md](cli-agent-protocol.md) for the `aw.agent/v1` JSONL envelope contract.
- [artifact-lifecycles.md](artifact-lifecycles.md) for specification and research lifecycle states.
