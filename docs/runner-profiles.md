# Runner profiles: short aliases for a model choice

A RUNNER PROFILE lets you type `gem` instead of repeating
`--model google/gemini-3.7-flash --variant high` on every run. This page is the complete user
contract: every way to create a profile, every way to run with one, the exact override
precedence, where the file lives, what it will never contain, and what happens when something
is wrong.

This is about WHICH MODEL A RUN LAUNCHES. It is unrelated to
[model profiles](model-profiles.md), which are evidence-backed transport and reasoning-tier
defaults for a workflow. Different concept, similar word. Likewise, `aw profile` (launch profiles)
is unrelated to the separate `aw-profile` console script (`agent_workflows/aw_profile.py`, a
run-trace profiling tool).

## The short version

```bash
aw oc profile add                 # interactive: pick a model, name it, confirm
aw run as gem 10kok-jaw79              # run an IPD with that profile
aw profile list                   # see profiles across all hosts, defaults, state bindings, and role bindings
aw profile set-state review gem   # bind a workflow state to a profile
aw profile set-role verify strong # bind a work role to a profile
```

No profile is created or made default behind your back, and `--dry-run` lets you preview any
direct `add` or `remove` command before writing. If you have no profiles, every command behaves
exactly as it did before this feature existed.

## Creating a profile

### Interactively

```bash
aw oc profile add                 # asks for the name too
aw oc profile add gem             # name given, asks for the rest
```

The interview asks for a name, a model, a variant, and an optional OpenCode agent, shows you
the exact profile and the equivalent `opencode run` command line, and then asks whether to save
it. Save defaults to NO.

The model list comes from your own installation, read only:

- If `opencode models` answers, you get that list, with case-insensitive substring filtering
  (`/flash`) and paging for long catalogs.
- If it cannot answer, the exact reason is printed and you are asked to type an exact
  `provider/model` identifier instead. Discovery failure never blocks you, and it is never
  reported as an empty catalog.
- You can always type an exact identifier with `m`, including a private model that no catalog
  lists.

Reading the catalog never refreshes it, never edits your OpenCode configuration, and never
touches your providers or credentials. Refreshing OpenCode's own model list remains the job of
`aw oc update-models`.

`q`, `quit`, `cancel`, `abort`, an empty required answer, EOF, and Ctrl-C all abandon the
interview, and an abandoned interview writes nothing at all.

### Direct flags (interactive or scripts)

```bash
aw oc profile add sol --model openai/gpt-5.6-sol --variant medium
aw oc profile add sol --model openai/gpt-5.6-sol --variant medium --dry-run
```

When you pass `--model`, `add` writes directly without requiring a redundant `--yes` confirmation
(existing scripts that pass `--yes` keep working as a no-op). Use `--dry-run` to validate and
preview the change without writing `runner-profiles.json`.

Passing `--model` does not force an interactive session to become noninteractive: on a TTY,
omitting `NAME` prompts only for the profile name, whereas without a TTY an incomplete invocation
refuses (exit 2) instead of blocking on a prompt no one can answer.

Optional flags: `--variant`, `--oc-agent` (spelled that way because `--agent` selects
machine-readable output), `--replace` to overwrite an existing name, `--set-default`, and
`--dry-run`.

### During `aw setup`

Interactive `aw setup` offers this once, after your repositories are installed, with a question
that DEFAULTS TO NO. It is offered once per `aw setup` invocation, not once per repository,
because profiles are per-user rather than per-project.

These runs create no profile and change no default, by design:

- `aw setup --yes`. `--yes` preauthorizes install mutations; it does not consent to a model
  choice, which is a cost and behavior decision that stays yours.
- Any noninteractive run (piped, redirected, or in CI).
- Answering `n`, answering nothing, or hitting EOF or Ctrl-C at the question.

`aw install` never offers it: installing into one more repository is not a moment to reconsider
your model. Use `aw oc profile add` whenever you want it.

## Running with a profile

Four canonical forms, all equivalent in how they resolve a launch:

```bash
aw run as gem 10kok-jaw79          # host-neutral, named profile: the PROFILE picks the host
aw run ipd 10kok-jaw79             # host-neutral, unqualified: default_runner picks the host
aw oc run as gem 10kok-jaw79       # OpenCode explicitly, named profile
aw oc run 10kok-jaw79              # OpenCode explicitly, its default profile if you set one
```

Direct flags keep working, with or without a profile:

```bash
aw oc run 10kok-jaw79 --model openai/gpt-5.6-sol --variant medium
aw run as gem 10kok-jaw79 --variant max     # profile fields, with the variant overridden
```

`as` and `ipd` are FIXED grammar. The profile name is read only from the position immediately
after the literal `as`, so the command position is decided before any configuration file is
read. Two consequences worth knowing:

- A profile may be named `status`, `report`, `run`, `show`, or `evidence` without shadowing any
  command.
- No profile ever becomes a command. For a profile named `gem`, none of the spellings `gem`,
  `gemrun`, `rungem`, `run gem`, `run-gem`, or `run:gem` exist as an `aw` command, and none will
  be added. The only way a profile name is read is after `as`.

`as` and `default` are the only names a profile cannot take, because `aw run as default` would
be ambiguous in the grammar itself.

Everything after the profile or selector belongs to the host runner and is forwarded verbatim,
so `aw run as gem X --flag` behaves identically to `aw oc run as gem X --flag`. For the real
flag set, see `aw oc run --help`.

## Precedence: exactly what wins

Per FIELD (`model`, `variant`, `effort`, `agent`), highest first:

1. An explicit `--model` / `--variant` / `--effort` / `--agent` (or `--kiro-agent`) on the command line.
2. The profile you named with `as <profile>`.
3. The per-runner default profile (`aw oc profile default gem`, `aw codex profile default codex-fast`, or `aw kiro profile default kiro-fast`).
4. The host's own default (no argument is passed at all).

Resolution is PER FIELD, which is the part people get wrong: `aw run as gem --variant max` uses
`gem`'s model and agent and only replaces its variant, and `aw run as kiro-fast --effort high` keeps
`kiro-fast`'s model and agent while overriding its effort. An explicit flag never discards the rest
of the profile, and a stored value never overrides an explicit flag.

For `validate` (whether an independent verifier turn runs) the chain is a TRI-STATE, and an
absent level falls through rather than reading as false:

1. An explicit `--validate` / `--no-validate`.
2. The profile's own `validate`.
3. The store's `defaults.validate`.
4. The shipped default for the host that is running, which is off on OpenCode (`oc`) and on on
   Antigravity (`agy`), OpenAI Codex CLI (`codex`), and Kiro (`kiro`).

Tier 4 is PER HOST because shipped hosts have different verification postures: `aw oc run` does not
verify unless you ask, while `aw agy run`, `aw codex run`, and `aw kiro run` verify unless you decline. Nothing you
configure changes that floor; it only applies when no flag, no profile, and no `defaults.validate`
said anything.

This exists because verification is worth different amounts on different models. A profile whose
model rarely benefits can record `validate: false` while a cheaper one records `true`, instead of
your having to remember a flag on every invocation.

BOTH HOSTS HONOR THIS CHAIN. `aw oc run` and `aw agy run` resolve it the same way, so a stored
per-model choice decides either one. The two hosts accept different sets of spellings: opencode
accepts `--validate` / `--no-validate` (with `--verify` and `--audit` as aliases), and antigravity
accepts `--validate` / `--no-validate` plus its long standing `--no-verify` (alias `--no-audit`),
which means exactly `--no-validate`. On Antigravity, passing a contradictory pair such as
`--no-verify --validate` is refused before the run starts rather than resolved by precedence,
because either winner would be a verification decision you did not make. On OpenCode, the same
pair is resolved by argument order (last-wins).

The `resume` subcommand is asymmetric between hosts. `aw oc run resume` accepts all six spellings,
and an explicit flag passed there overrides the frozen decision for the rest of the run. `aw agy run resume`
registers none of the six, so passing any verification flag exits 2 with `unrecognized arguments`.
In practice, an Antigravity run's verification posture is fixed when the run is created and cannot
be changed on resume. This lands hardest on Antigravity because it verifies by default: an operator
resuming a long Antigravity run who wants to skip the verifier turn has no flag to do so and must
start a new run instead.

### Setting the verification default on antigravity

Manage Antigravity launch profiles with `aw agy profile add ... --set-default` and set the host-neutral verification default with `aw agy profile validate-default` (or `aw oc profile validate-default`).

Profile names share one flat namespace across all runners. A profile name is unique across runners, and runner-scoped profile verbs refuse to read, retarget, or delete a profile owned by a different runner.

Antigravity accepts no `--profile` flag and has no `as <profile>` clause on `aw agy run`, and `aw agy run` ignores `execution_profile`. Today `aw agy run` launches its own built-in default model, so a profile's `model` field does not change the model launched by `aw agy run`; a profile reaches `aw agy run` only as that host's default profile, where its `validate` field sets the verification posture:

```bash
aw agy profile add agy-quiet --model google/gemini-3-pro --no-validate --set-default
```

Antigravity profiles also support two additive fields used by `aw synth` (specification `37jip-mej96` `R-11`) without changing `schema_version` (`3`, preserving schema versions `1` and `2` unchanged):

- **Closed `variant` vocabulary**: `aw agy profile add` accepts `--variant` with one of `low`, `medium`, `high`, `xhigh`, or `max` (enforced by both profile loading and resolution; unlisted values are refused with `ProfileSchemaError`). `aw synth` forwards a profile's `variant` to Antigravity as `--effort <variant>`, while `aw agy run` behavior remains unchanged.
- **Single-segment model IDs**: Antigravity profiles accept flat native model identifiers matching `^[a-z0-9][a-z0-9.-]*$` (such as `gemini-3.8-flash-high`) alongside `/`-separated identifiers, while OpenCode (`oc`) keeps its strict `provider/model` requirement.

```bash
aw agy profile add agy-gem --model gemini-3.8-flash-high --variant high
```

The equivalent stored JSON form:

```json
{
  "schema_version": 3,
  "profiles": {
    "agy-quiet": {"runner": "agy", "model": "google/gemini-3-pro", "validate": false}
  },
  "defaults": {
    "profiles": {"agy": "agy-quiet"}
  }
}
```

With that store, `aw agy run <selector>` skips the verifier turn, and `aw agy run --validate <selector>` still runs it, because an explicit flag always wins.

To set one host-neutral default for every host and profile that does not state its own, use `validate-default`:

```bash
aw agy profile validate-default off
aw agy profile validate-default unset
```

The equivalent stored JSON form uses `defaults.validate`:

```json
{
  "schema_version": 3,
  "defaults": {"validate": true}
}
```

That tier sits below a profile's own `validate` and above each host's shipped posture, so it is the way to turn verification on or off everywhere without naming a profile.

### Kiro CLI V3 profiles (capability-gated)

Manage Kiro CLI V3 launch profiles with `aw kiro profile` (`add`, `list`, `show`, `remove`, `default`, `validate-default`) or host-neutral `aw profile add <name> --host kiro ...`.

```bash
aw kiro profile add kiro-fast --model claude-sonnet-4 --effort medium
aw kiro profile default kiro-fast
aw run as kiro-fast <selector>
aw kiro run as kiro-fast <selector>
aw review --host kiro <selector>
```

Kiro profiles follow four host-specific rules:

- **Model grammar**: Kiro accepts flat native model identifiers such as `claude-sonnet-4` or `auto` (as well as `/`-separated identifiers) without relaxing OpenCode's `provider/model` requirement.
- **Distinct `effort` field**: Kiro profiles support `effort` (validated as a single shell-safe token and passed verbatim to `kiro-cli --effort`, surviving frozen profile replay) and `agent` (custom Kiro agent name). Kiro profiles refuse `variant`, and OpenCode (`oc`) and Antigravity (`agy`) profiles refuse `effort`.
- **Verification default**: Kiro ships with `validate_default=True`, so an independent fresh-session verifier turn runs unless disabled by `--no-validate`, `--no-verify`, a profile's `validate: false`, or `defaults.validate: false`.
- **Capability gate and `PATH` exclusion**: Live Kiro dispatch requires a Kiro CLI V3 installation that has passed an operator-run live V3 qualification probe (`aw host qualify kiro`, which saves the TTL-bounded registry to `~/.config/agent-workflows/kiro-qualification-registry.json`; `AW_KIRO_QUALIFICATION_REGISTRY` overrides the default path). Kiro CLI 2.x and unqualified installations are refused fail-closed before a run is created; inspect current status with `aw host capabilities` or `aw host capabilities kiro`. Authentication accepts either `KIRO_API_KEY` (with full lane-local `HOME`/`XDG_*`/`KIRO_HOME` isolation) or an active `kiro-cli login` session (for example AWS IAM Identity Center verified by `kiro-cli whoami`, keeping `KIRO_HOME` isolated per lane). Kiro (`kiro-cli`) is also excluded from Tier-5 single-host `PATH` auto-detection so machines with Kiro CLI 2.x installed alongside `opencode`, `agy`, or `codex` do not trigger false multi-host refusals. Select Kiro explicitly via `--host kiro`, `--as <kiro-profile>`, `AW_HOST=kiro`, `states`, or `default_runner`.

### OpenAI Codex CLI profiles

Manage OpenAI Codex CLI launch profiles with `aw codex profile` (`add`, `list`, `show`, `remove`, `default`, `validate-default`; namespace alias `aw openai-codex`) or host-neutral `aw profile add <name> --host codex ...`. Run Codex workflows with `aw codex` (`runipd`, `run`, `prompt`, `review`, `integrate`, `profile`), `aw prompt run --host codex`, and `aw research run --with codex:...`.

```bash
aw codex profile add codex-fast --model gpt-5.3-codex --effort medium
aw codex profile default codex-fast
aw run as codex-fast <selector>
aw codex run as codex-fast <selector>
aw review --host codex <selector>
aw prompt run --host codex --text "Summarize open findings"
aw research run <prompt> --with codex:gpt-5.3-codex@high
```

Codex profiles and runs follow five host-specific rules:

- **Model grammar**: Codex accepts flat native model identifiers such as `gpt-5.3-codex` (as well as `/`-separated identifiers) without relaxing OpenCode's `provider/model` requirement.
- **Distinct `effort` field**: Codex profiles support reasoning `effort` (validated as a single shell-safe token and preserved verbatim through frozen profile replay). Codex profiles refuse `variant` and `agent`.
- **Verification default and `verify_with`**: Codex ships with `validate_default=True`, so an independent fresh-session verifier turn runs unless disabled by `--no-validate`, `--no-verify`, a profile's `validate: false`, or `defaults.validate: false`. Codex honors `verify_with` and `roles["verify"]` when selecting the verifier profile.
- **Sandbox defaults**: Execution turns default to `--sandbox workspace-write` with `--approval-policy never` (`-s workspace-write` and `-c approval_policy="never"` on `codex exec`), and verifier turns default to `--sandbox read-only` with `--approval-policy never` (`-s read-only` and `-c approval_policy="never"`). Setting `execution_profile: "hardened"` adds the Linux Landlock OS sandbox on isolated lanes (refusing on unsupported platforms or when combined with `--add-dir` or `--dangerously-bypass-approvals-and-sandbox`).
- **Tier-5 `HOST_BINARIES` participation and capabilities**: Codex (`codex`) participates in Tier-5 single-host `PATH` auto-detection alongside `opencode` (`oc`) and `agy` (`agy`). Inspect Codex's probed capability snapshot at any time with `aw host capabilities` or `aw host capabilities codex`.

## Verifying with a different model

An independent verifier turn is worth most when it is genuinely independent, and a second opinion
from the same model is the one least likely to catch what the first missed. A profile can therefore
name the profile that VERIFIES its work:

```json
{
  "schema_version": 3,
  "profiles": {
    "cheap": {"runner": "oc", "model": "vendor/fast-1", "verify_with": "strong"},
    "strong": {"runner": "oc", "model": "vendor/deep-9", "variant": "high"}
  }
}
```

Now `aw oc run as cheap <selector>` executes with `vendor/fast-1` and, when verification runs,
verifies with `vendor/deep-9`. You can override it for one run, or set a fallback for every
profile that does not name its own:

```bash
aw oc run as cheap <selector> --verify-with strong   # for this run only
```

Precedence, highest first, on the same tri-state rule as `validate`:

1. An explicit `--verify-with <profile>`.
2. The profile's own `verify_with`.
3. The store's `defaults.verify_with`.
4. The top-level `roles["verify"]` binding (provenance `role-map`, distinct from `defaults`).
5. Nothing, which means the verifier uses the EXECUTOR's own launch. That is what every run did
   before these fields existed, so a store without them behaves exactly as it always has.

`roles["verify"]` extends the `verify_with` chain as its bottom tier rather than superseding it.
Every configuration without `roles` resolves byte-identically to before, and `roles["verify"]`
applies only when `--verify-with`, the profile's own `verify_with`, and `defaults.verify_with` are
all absent.

Four things are worth knowing:

- IT IS A PROFILE NAME, not a model. A reference reuses a whole profile that has already been
  validated, including its variant and agent, and there is deliberately no way to write a bare
  model here.
- IT SAYS WHICH, NOT WHETHER. `validate` decides whether a verifier turn runs at all;
  `verify_with` (and `roles["verify"]` at tier 4) decides which profile runs it when one does.
  They are independent, so you can set a verifier profile on a run with verification off, and the
  setting simply waits.
- RESOLUTION IS ONE HOP. If the profile you verify with names a `verify_with` of its own, that
  value is ignored while it is acting as the verifier. There is no chain, so there is no loop.
- HOST REACH IS PER FIELD AND PER TURN KIND. OpenCode honors `verify_with` and `roles["verify"]`
  on both verifier turns and audit turns. Antigravity (`agy`) honors `validate` on every run and
  honors `verify_with` and `roles["verify"]` on audit turns (`_audit_launch_options`), falling back
  cleanly to the `agy` default profile when `defaults.verify_with` or `roles["verify"]` points to a
  profile owned by another runner; execution-turn `verify_with` remains OpenCode-only, and
  Antigravity's registry row supports `variant` (`low`, `medium`, `high`, `xhigh`, `max`, forwarded
  as `--effort` by `aw synth`) while supporting neither `effort` nor `agent`. Verifying under a
  DIFFERENT RUNNER than the one that executed is also not available: this routes the model, not the
  host.

A reference that names a profile which does not exist is refused when the store is read, before a
run has any durable side effect. That refusal is deliberate: falling back to the executor's model
would leave you believing an independent model checked the work when the same model did.

`verify_with` arrived with `schema_version` 2, and top-level `states` (per-state default
profiles) and `roles` writes use `schema_version` 3. Existing version 1 and version 2 stores are
read unchanged and keep their digest without silent migration. A newly created store, or any store
written with a `states` binding via `aw profile set-state` or a `roles` binding via
`aw profile set-role`, is written as `schema_version` 3; clearing a binding via
`aw profile clear-state` or `aw profile clear-role` preserves the existing `cfg.schema_version`. An
older `aw` refuses version 3 with an upgrade message rather than treating the store as empty or
reporting `states` or `roles` as unknown fields.

## Work roles (`roles` map)

A model preference can also attach to a work role (a kind of work, chosen for fitness for task) in
the top-level `roles` map of `runner-profiles.json`.

Multi-participant synthesis stage roles (`synthesize`, `verify`, `refine`, `synth-refine`) do NOT
live in `runner-profiles.json`'s `roles` map (`37jip-mej96` `R-14`). Those stage roles live in
`<config_dir>/synth-preferences.json` and are managed by `aw synth config` (see
[synth.md](synth.md)), leaving the six work-role names below unchanged.

The role vocabulary is closed and contains exactly six names:

| Role | Intended kind of work | Consumer status today |
|---|---|---|
| `verify` | Independent verification and audit | Active: tier 4 of the `verify_with` chain (provenance `role-map`) on OpenCode verifier and audit turns and Antigravity audit turns. |
| `write-prose` | Writing documentation, specs, and prose | Validated schema entry awaiting a consumer; declaring it routes no model yet. |
| `write-code` | General code implementation | Validated schema entry awaiting a consumer; declaring it routes no model yet. |
| `write-code-fast` | Fast code implementation | Validated schema entry awaiting a consumer; declaring it routes no model yet. |
| `research-online` | Online research tasks | Validated schema entry awaiting a consumer; declaring it routes no model yet. |
| `check-content` | Content checking and lightweight inspection | Validated schema entry awaiting a consumer; declaring it routes no model yet. |

Manage role bindings with the host-neutral `aw profile` commands:

```bash
aw profile set-role verify strong       # bind the 'verify' role to saved profile 'strong' (writes schema_version 3)
aw profile set-role write-prose sonnet  # bind 'write-prose' (validated and stored; no consumer routes it yet)
aw profile clear-role verify            # remove the 'verify' role binding (idempotent; preserves schema_version)
aw profile list                         # shows configured role bindings in the footer (and in --json data.roles)
```

Stored JSON shape:

```json
{
  "schema_version": 3,
  "roles": {
    "verify": "strong",
    "write-prose": "sonnet"
  },
  "profiles": {
    "strong": {"runner": "oc", "model": "vendor/deep-9", "variant": "high"},
    "sonnet": {"runner": "oc", "model": "anthropic/claude-sonnet-4-5"}
  }
}
```

Key contract rules for `roles`:

- **Profile reference only**: each value in `roles` must be the string name of an existing profile
  in `profiles`, never an inline `provider/model` string. A dangling role reference is refused at
  load time with exit 2 before any run starts.
- **Closed vocabulary**: any role name outside the six names above is refused at load time and by
  `aw profile set-role` / `aw profile clear-role` with exit 2 and a message listing all six valid
  names.
- **No object-valued producing-plus-validating pairs**: assigning an object (for example, naming
  both a producing model and a validating model under one role) is intentionally refused by name
  with exit 2. This design question remains open (`43hub-hab25` `OQ-01`; the runtime error cites
  originating plan `20jej-fom75` `OQ-05`) until the maintainer decides how pairing interacts with
  `validate`, `verify_with`, and the one-hop rule.
- **Referential integrity on profile removal**: `aw profile remove` (and `runner_profiles.remove_profile`)
  refuses to delete a profile referenced by any entry in `roles` so a store can never be left with
  a dangling role binding. Unlike per-runner defaults and `states` bindings, `--clear-default` and
  `--replacement` do not clear `roles` entries; run `aw profile clear-role <role>` first, then
  remove the profile.
- **Listing output**: `aw profile list` prints a `role bindings:` footer block (`  <role> -> <profile> (<runner>)`)
  in human output when any role is bound and exposes `"roles"` in `--json` (`data.roles`). In
  `--agent` mode, `aw profile list`, `set-role`, and `clear-role` emit the standard compact
  `aw.agent/v1` result envelope.

### Launch-time model unavailability on OpenCode (fallback behavior)

The pre-run validation refusals in "When something is wrong" below catch broken configuration
before a run starts. A different failure happens after a run has already started: a valid profile
(including one resolved through `roles["verify"]` or `verify_with`) names a model that the OpenCode
host cannot provide at launch time (for example, a structured `ProviderModelNotFoundError`,
`ModelNotFoundError`, or `ModelUnavailableError`, or a plain-text CLI startup error before any
completed tool call or finished assistant step).

```mermaid
flowchart TD
    L1["Launch OpenCode turn with requested_model"] --> OK{"Exit 0 or no requested_model?"}
    OK -->|Yes| DONE["Return launch result"]
    OK -->|No| CLASS{"Launch-time model unavailable and no turn_bound_expiry?"}
    CLASS -->|No| FAIL["Return original nonzero result (no retry)"]
    CLASS -->|Yes| SAVE["Preserve failed log with -model-unavailable suffix"]
    SAVE --> PICK{"Verifier turn with distinct executor model?"}
    PICK -->|Yes| EXEC["Fallback: executor launch (fallback_source=executor-launch)"]
    PICK -->|No| HOST["Fallback: host default, no --model or --variant (fallback_source=host-default)"]
    EXEC --> REC["Warn on stderr + append events.jsonl + save state.json model_fallbacks"]
    HOST --> REC
    REC --> L2["Retry once with fallback launch (state.options unchanged)"]
    L2 --> DONE2["Return fallback result (no second retry)"]
```

When OpenCode hits that launch-time model-unavailable failure:

1. **Preserved diagnostic log**: the failed initial turn log is renamed to
   `<stem>-model-unavailable<suffix>` so the original error output is never overwritten.
2. **Loud warning**: `aw` writes a warning to stderr naming the item `id6`, the turn role
   (`verify` or `execute`), the unavailable `requested_model`, the fallback target
   (`fallback_model` or `host-default`), and the error `reason`.
3. **Durable run-state record**: `aw` appends a `model-unavailable-fallback` event (recording `at`,
   `event`, `id6`, `attempt`, `role`, `requested_model`, `fallback_model`, `fallback_source`,
   `reason`, and `initial_log`) to `events.jsonl` and persists the same record in `state.json`
   under both `state["model_fallbacks"]` and the active attempt's `model_fallbacks` list.
4. **Single bounded fallback without mutating frozen options**:
   - On a verifier turn (`use_verifier_launch=True`) with a separate verifier profile and a
     distinct executor model in `state["options"]["model"]`, `aw` retries once with the executor's
     launch (`fallback_source="executor-launch"`).
   - Otherwise (for executor turns, or verifier turns with no distinct executor model), `aw` retries
     once with the host default (`fallback_source="host-default"`), omitting both `--model` and
     `--variant` (even on review turns with `review_effort`) and not exporting the unavailable
     model to `AW_AGENT_MODEL`, telemetry, or the statusline.
   - Frozen `state["options"]` is never mutated.
5. **Completion and strict non-retry boundaries**: if the fallback launch exits 0, the turn
   completes without failing the run. If the fallback launch also fails, `aw` stops after that
   single retry (at most two spawns total) and returns the fallback's nonzero exit code. Ordinary
   nonzero exits, mid-turn failures after substantive tool or step work completed, and
   `turn_bound_expiry` timeouts never trigger a model fallback. This launch-time fallback applies
   to OpenCode (`aw oc run`) only.

## Per-state default profiles and verb-first host precedence

Different workflow states can default to different hosts and models through the top-level `states`
map in `runner-profiles.json`. The valid state names are closed: `graduate` (CLI and API input
alias: `plan`), `review`, `execute`, and `validate`. Stored documents record canonical names only
(`graduate`, never `plan`), so one state cannot carry two bindings.

```bash
aw profile set-state graduate opus   # alias: aw profile set-state plan opus
aw profile set-state review sonnet
aw profile set-state execute gem
aw profile clear-state review
```

```json
{
  "schema_version": 3,
  "default_runner": "oc",
  "states": {
    "graduate": "opus",
    "review": "sonnet",
    "execute": "gem"
  },
  "profiles": {
    "gem": {"runner": "oc", "model": "google/gemini-3.7-flash", "variant": "high"},
    "sonnet": {"runner": "oc", "model": "anthropic/claude-sonnet-4-5"},
    "opus": {"runner": "agy", "model": "claude-opus-5-5-medium"}
  }
}
```

Verb-first commands resolve the host runner and profile name with this precedence (highest first):

1. Explicit `--as <profile>`: selects that profile and its host runner. An explicit `--host` that
   disagrees with the profile's runner is refused. `AW_HOST` is ignored because the named profile
   fixes its host.
2. Explicit `--host <oc|opencode|agy|antigravity|kiro|kiro-cli|codex|openai-codex>`, then the `AW_HOST` environment variable (an
   empty value counts as unset; an unknown value is refused rather than ignored). If the state's
   configured profile runs on that host, that state profile applies; otherwise that host's
   per-runner default profile applies.
3. The per-state binding in `states[<state>]`: selects that profile and its host runner.
4. `default_runner`: selects that host and its per-runner default profile, if any.
5. Single-host `PATH` detection: checks `HOST_BINARIES` for `opencode` (`oc`), `agy` (`agy`), and
   `codex` (`codex`) on `PATH` (`kiro-cli` is intentionally excluded so unqualified Kiro CLI 2.x
   binaries never break single-host auto-detection). If exactly one binary is present, that host
   is selected (provenance `path-detected`). If more than one or none of those binaries are
   present, the command exits 2 and names the concrete fixes (`--host`, `AW_HOST`,
   `aw profile default-runner <host>`, or `aw profile set-state <state> <profile>`).

Per-field values (`model`, `variant`, `effort`, `agent`, `validate`, `verify_with`, `execution_profile`)
still resolve through the single `runner_profiles.resolve` chain after the runner and profile name
are selected.

The single-host `PATH` fallback applies only to verb-first state routing (`resolve_for_state` /
`dispatch_for_state`):

- `runner_profiles.resolve(cfg, generic=True)` still requires `default_runner` and refuses when it
  is unset.
- `aw run ipd` honors `default_runner` when configured and defaults to `agy` when `default_runner`
  is unset.

## Host-neutral `aw profile` management

Use `aw profile` to inspect and manage profiles across all runners without naming a host prefix:

```bash
aw profile list                                    # all runners, defaults, default_runner, states, roles
aw profile show opus                               # inspect any profile across hosts
aw profile add gem --host oc --model vendor/model  # create a profile (pass --dry-run to preview)
aw profile remove gem --clear-default              # clear or --replacement for defaults/states
aw profile default gem                             # set per-runner default (uses profile's runner)
aw profile default --clear --host oc               # clear one runner's default profile
aw profile default-runner oc                       # set default_runner (or --clear)
aw profile set-state review gem                    # bind workflow state to a profile
aw profile clear-state review                      # clear workflow state binding
aw profile set-role verify strong                  # bind work role to a profile (writes schema_version 3)
aw profile clear-role verify                       # clear work role binding (idempotent)
```

`aw oc profile`, `aw agy profile`, `aw kiro profile`, and `aw codex profile` provide host-scoped profile leaves. Removing a
profile referenced by any `states` entry requires `--clear-default` or `--replacement <profile>`,
following the same explicit-decision rule as a per-runner default. Removing a profile referenced by
any `roles` entry is refused until you clear the role binding with `aw profile clear-role <role>`.
In `aw profile list`, configured role bindings appear under `role bindings:` in human output and
under `data.roles` in `--json` output (while `--agent` emits the compact `aw.agent/v1` result
envelope).

## Asking for the OS sandbox (Linux only, and it refuses elsewhere)

A profile can request the HARDENED execution profile, in which the operating system, not a prompt
and not a git hook, denies the agent any write outside its own lane worktree. THIS ENFORCEMENT IS
LINUX ONLY: it is built on Landlock, so on macOS, on Windows, and on any Linux host where the
sandbox probe cannot actually build a jail, requesting it REFUSES the run rather than running
without protection.

```json
{
  "schema_version": 3,
  "profiles": {
    "jail": {"runner": "oc", "model": "vendor/deep-9", "execution_profile": "hardened"}
  }
}
```

Then `aw oc run as jail <selector>` runs the agent turn inside the sandbox. Omitting the field, or
writing `"default"`, is the normal state and means no OS confinement, which is what every store
written before this field does.

- THE PLATFORM LIMIT AND THE CAPABILITY ARE ONE FACT, not a caveat you read afterwards. What you get
  is a Linux/Landlock write boundary, and nothing at all on a host that cannot enforce it.
- AN UNSUPPORTED HOST REFUSES; it never quietly downgrades. `aw` fails the run with a message naming
  your platform and what the probe found. That is deliberate: if you asked for a jail and silently
  got none, you would proceed believing a boundary existed, which is worse than an error.
- SUPPORT IS DECIDED BY AN EXECUTED PROBE, not by inspecting your kernel version or looking for a
  binary. `aw` actually builds a jail and checks that the kernel actually refused a write outside the
  allowed root. Inspection was measured to report "available" on a host that could not enforce
  anything, and reporting that would have handed out a guarantee that did not exist.
- IT REQUIRES AN ISOLATED LANE, which is the default for `aw oc run`. A turn running directly in your
  main checkout has no lane boundary to enforce, so requesting hardened mode there refuses too.
- IT IS A REQUEST, NOT A SETTING THAT WIDENS ANYTHING. The field chooses between two names; it cannot
  name a path, a root, or a permission. What is writable is derived from the lane `aw` allocated for
  that turn.
- ENFORCED ON OPENCODE AND CODEX; ANTIGRAVITY IGNORES IT RATHER THAN REFUSING. `aw oc run` and
  `aw codex run` enforce `execution_profile: "hardened"` on isolated lanes (refusing when the
  sandbox cannot be built or when incompatible flags such as `--add-dir` are passed). `aw agy run`
  ignores `execution_profile` (it reads `runner-profiles.json` for `model`, `validate`, and
  audit-turn `verify_with` / `roles["verify"]`, never `execution_profile`), so a `jail` profile
  shared with Antigravity runs UNSANDBOXED AND SILENT there. That is
  the one place in this feature where a request is dropped instead of refused, and it is stated here
  because believing in a boundary you do not have is exactly the harm the refusal above prevents. If
  you need the sandbox, run the profile on `oc` or `codex`.
- THERE IS NO COMMAND-LINE FLAG, on purpose. A `--hardened` flag on a cross-platform tool reads as a
  cross-platform promise, and this one is Linux only. A field you write into your own local
  configuration says something weaker and true: you asked for it, on this machine.
- THE DEFAULT DOES NOT CHANGE, on any platform. Hardened mode is opt in per profile, and nothing you
  configure makes it the default for runs that did not ask.

### Which host runs it

`aw run as <profile>` asks the PROFILE, which names exactly one runner. `aw run ipd` uses
`default_runner` when configured, and defaults to `agy` when `default_runner` is unset. Verb-first
commands use the per-state precedence chain above (falling back to single-host `PATH` detection
only when exactly one of `opencode`, `agy`, or `codex` is installed, and refusing with exit 2 otherwise).
`runner_profiles.resolve(cfg, generic=True)` continues to require `default_runner` and refuses
when it is unset.

## Defaults are separate, explicit decisions

Saving a profile changes nothing about what an unqualified run does. The two defaults are
independent questions, both defaulting to NO, and declining either preserves its current value:

```bash
aw oc profile default gem        # gem is used when you name no profile
aw oc profile default --clear    # back to the host's own default
```

- The DEFAULT PROFILE (per runner) applies to `aw oc run <selector>` when you name no profile
  and pass no explicit `--model`.
- The DEFAULT RUNNER (`default_runner`, set via `aw profile default-runner <host>`) selects the
  host for `aw run ipd <selector>` and serves as tier 4 in verb-first routing.
- PER-STATE DEFAULTS (`states`, set via `aw profile set-state <state> <profile>`) select both host
  and profile for each workflow state (`graduate`/`plan`, `review`, `execute`, `validate`).

## Managing what you have

```bash
aw oc profile list               # every profile, its model/variant/agent, and the default
aw oc profile show gem           # one profile and the exact OpenCode launch it expands to
aw oc profile remove gem         # removing the current default requires an explicit decision
aw oc profile add gem --replace ...   # there is no silent overwrite
```

`list` and `show` accept `--json` and `--agent` for machine-readable output, like every other
`aw` verb.

## Storage and privacy

The file is `runner-profiles.json` in your user configuration directory
(`${XDG_CONFIG_HOME:-~/.config}/agent-workflows/`).

- It is USER-LOCAL and per-machine. It is never written into your repository and is never
  committed, because a model identifier can be institution-specific and would disclose local
  topology in a public project.
- It is separate from `config.json` on purpose, so this feature is not coupled to that file's
  pending restructuring.
- Writes are ATOMIC: the whole new document is validated first, then replaced in one operation.
  An interrupted or invalid write leaves your previous file byte for byte unchanged.

A profile holds only structured launch fields: `runner`, `model`, `variant`, `effort`, `agent`, `validate`,
`verify_with`, and `execution_profile`. It is NOT a command, an argv fragment, a shell string, an
environment mapping, an executable path, a prompt, a permission set, or a place for a token or an API
key. Every one of those keys is refused by name, and any unrecognized key is refused too.
`execution_profile` is not an exception to the permission rule: it chooses between two fixed names
and cannot express which paths are writable. A raw arguments field
would turn `aw run as gem` into a quoting and injection surface; a credential field would turn a
convenience file into a secret store. There is no field through which a secret could be stored,
so there is none to leak.

Repository-shared profiles do not exist in this version, for the disclosure reason above.
OpenCode (`oc`), Antigravity (`agy`), OpenAI Codex CLI (`codex`), and capability-gated Kiro CLI V3
(`kiro`) are registered dispatch adapters; adding another host requires its own adapter rather than
a widened schema.

## Durability: a running run does not change under you

When a run starts, the RESOLVED launch identity is frozen into that run's `state.json` before
anything is executed: the model, the variant, the agent, which profile was requested, which was
actually applied, the store's path, and a digest of the store's contents, plus per-field
provenance recording whether each value came from an explicit flag, the named profile, the
default profile, or the host default.

Every later turn of that run, including recovery, review, and the independent verifier turn,
uses the frozen values. So editing a profile, repointing it at another model, or deleting it
outright does not change a run already in flight, and `resume` never re-resolves. That
provenance record is also why an operator reading `state.json` months later can tell an explicit
flag from a profile that has since been edited.

When a verifier profile applies, its resolved launch is frozen BESIDE the executor's, with its own
provenance, and the verifier turn uses that one. Because it is frozen too, `--verify-with` is
refused on `resume`: honoring a profile name there would mean re-reading the store, which is the one
thing a resume must never do. Start a new run to verify with a different profile.

You can see the identity before committing to anything:

```bash
aw oc run as gem 10kok-jaw79 --prepare-only    # prints the resolved Launch line, runs nothing
```

## When something is wrong

Every one of these fails BEFORE the run has any durable side effect: no run id, no run
directory, no partial state.

| Situation | What happens |
|---|---|
| Unknown profile name | Exit 2, names the profile and how to list the real ones. Nothing is created. |
| Malformed or unsupported `runner-profiles.json` | Exit 2 with the parse error. It is NEVER treated as empty, because that would silently launch the host default model instead of the one you configured. |
| A profile belonging to another runner | Refused rather than launched by the wrong host. |
| Verb-first routing with no configured host and more than one or none of `opencode`, `agy`, `codex` on `PATH` | Exit 2, naming `--host`, `AW_HOST`, `aw profile default-runner <host>`, and `aw profile set-state <state> <profile>`. |
| `runner_profiles.resolve(..., generic=True)` with no `default_runner` | Refused with `ProfileResolutionError` naming the command that sets one (`aw run ipd` itself defaults to `agy` when `default_runner` is unset). |
| A dangling state binding (points at a name that no longer exists) | Refused at load, so a broken store surfaces at once. |
| A runner that is valid in the schema but has no adapter in this build | Refused, and reported as unimplemented rather than as a typo. |
| A dangling default profile (points at a name that no longer exists) | Refused at load, so a broken store surfaces at once. |
| A duplicate name without `--replace` | Refused, and the existing profile survives untouched. |
| A `verify_with` naming a profile that does not exist | Refused, because falling back to the executor's model would let you believe an independent model verified the work. |
| An unknown role name in `roles` or `aw profile set-role` / `clear-role` | Exit 2, listing the six valid role names (`write-prose`, `write-code`, `write-code-fast`, `research-online`, `check-content`, `verify`). |
| A dangling role reference in `roles` or `aw profile set-role` (points at a profile that does not exist) | Exit 2 at load or mutation time; the store on disk is left unchanged. |
| An object-valued role entry (attempting to declare a producing-plus-validating pair) | Exit 2 by name, citing the open pairing question (`43hub-hab25` `OQ-01` / `20jej-fom75` `OQ-05`). |
| Removing a profile referenced by a `roles` entry | Exit 2 (`ProfileSchemaError`) refusing to leave a dangling role binding; run `aw profile clear-role <role>` first. |
| `--verify-with` passed to `resume` | Exit 2. The verifier launch is frozen at creation; omit the flag to use it, or start a new run. |
| A verification flag passed to `aw agy run resume` | Exit 2 (unrecognized arguments). The verification posture is frozen at creation; start a new run with the posture you want. |
| A store written by a newer `aw` (a higher `schema_version`) | Refused with the version and the advice to upgrade, never treated as empty. |

If the store is malformed, `aw setup` reports it and does NOT offer the interview, so a file you
can still repair by hand is never written over.

## Quick reference

| You want | Run |
| --- | --- |
| Create a profile interactively | `aw oc profile add` |
| Create one with direct flags | `aw oc profile add gem --model provider/model` (add `--dry-run` to preview) |
| Run an IPD with a profile | `aw run as gem <selector>` |
| Run with your default runner and profile | `aw run ipd <selector>` |
| Run naming OpenCode explicitly | `aw oc run as gem <selector>` |
| Override one field for one run | `aw run as gem <selector> --variant max` |
| Verify with a different model | Add `"verify_with": "strong"` to the profile, pass `--verify-with strong`, or run `aw profile set-role verify strong` |
| Ask for the OS sandbox (Linux only) | Add `"execution_profile": "hardened"` to the profile |
| See the resolved launch without running | `aw oc run as gem <selector> --prepare-only` |
| See what you have | `aw profile list` (all hosts) or `aw oc profile list` |
| Set or clear the default profile | `aw profile default gem` / `aw profile default --clear --host oc` |
| Set or clear the default runner | `aw profile default-runner oc` / `--clear` |
| Set or clear a per-state default | `aw profile set-state review gem` / `aw profile clear-state review` |
| Set or clear a work role binding | `aw profile set-role verify strong` / `aw profile clear-role verify` |
| Remove a profile | `aw profile remove gem` |

## OpenCode model discovery and default selection (`aw oc update-models`)

`aw oc update-models` synchronizes models and pricing into your OpenCode configuration (`opencode.json`). It detects installed AI agent harnesses (`agy`, `claude`, `codex`, `kiro`), reconciles missing model definitions across OpenCode v1.x (`provider`, `npm`, `options`) and v2.x (`providers`, `package`, `settings`) schemas, and allows inspecting or changing OpenCode's default model.

### Key capabilities

- **Multi-harness discovery**: Probes installed CLI tools on PATH (`agy`, `codex`, `claude`, and `kiro-cli`) and maps discovered models to their OpenCode providers (`openai`, `kiro`, and, when explicitly opted in, `google`). Google/Antigravity models from `agy` or similar Antigravity harnesses are omitted by default; pass `--include-google-models` to add them to `opencode.json`.
- **Configuration population**: Populates missing model definitions with appropriate context limits and human-readable names. Existing models and custom user configurations are never overwritten.
- **Default model configuration**: Displays current default model (`model`) and small model (`small_model`) after model updates complete. On interactive terminals, offers prompts to list (`l`), search (`/<query>` or `s`), pick by number (`#`) or identifier, or cancel (`c`, `q`, blank Enter, Ctrl+C/EOF) at any time without changing defaults; also supports non-interactive flags (`--default-model` and `--small-model`).
- **Atomic updates**: Changes are previewed with `--dry-run` or written atomically with a pre-write timestamped `.bak` backup file.

### Examples

```bash
# Preview discovered models and pricing changes without writing (omits Google/Antigravity models)
aw oc update-models --dry-run

# Apply discovered models and prompt for default model selection
aw oc update-models

# Explicitly include Google/Antigravity models from agy
aw oc update-models --include-google-models

# Update models and set default model non-interactively
aw oc update-models --include-google-models --default-model google/antigravity-gemini-4-carbon-medium --small-model uri/its_direct/pt1-qwen3-32b-us --no-interactive
```
