# Normative CLI Output Mode Contract and Token-Efficient Agent Protocol

awcliux Order 01 (`47sun-bap46`) E-03 / V-03, Order 03 (`38duj-qih87`) E-01 / E-02 / E-03.

This document defines the normative contract governing audience selection, output modes,
stream conventions, exit code semantics, the `aw.agent/v1` machine protocol, evidence receipts,
anti-greenwashing outcome invariants, token-control budgets, and reconciliation with legacy
formats across the `agent-workflows` (`aw`) CLI surface.

---

## 1. Audience Modes and Precedence

Every invocation of an `aw` command resolves its output destination and formatting through a
single deterministic precedence rule:

```text
explicit (--json / --format <fmt>)  >  --agent  >  human
```

1. **Explicit format flags** (`--json`, `--format json`, `--format <fmt>`):
   Selects the specified explicit serialization mode (`OutputMode.JSON`). Overrides `--agent`.
   Color is disabled (`color=False`).
2. **Agent flag**:
   If `--agent` is passed, `OutputMode.AGENT` is selected. Output is emitted as compact,
   ANSI-free `aw.agent/v1` JSONL records. Color is disabled (`color=False`).
3. **Human (the default, TTY or not)**:
   With no agent/explicit format flag, `OutputMode.HUMAN` is selected. THE TTY-NESS OF STDOUT
   DOES NOT AFFECT THE MODE: a piped, redirected or captured invocation still emits
   human-readable text, and `--agent` is the only way to obtain `aw.agent/v1` JSONL. TTY-ness
   affects COLOR only (see section 1.1).
   *Note*: `stdin.isatty()` controls interactive prompting (such as confirmation dialogs or
   wizards), NOT the output audience or mode. See section 9 for why those two axes stay separate.
4. **Color and Styling Flags**:
   `--color`, `--no-color`, `NO_COLOR`, and `FORCE_COLOR` control ANSI styling within human mode
   only. They never alter the audience mode itself (i.e. `--no-color` on a TTY emits monochrome
   human text, never machine JSONL; `--color` on a pipe emits colored human text, never JSONL).

### 1.1 Color Precedence: flag beats env beats detection

The styling decision is a separate, single chain, resolved once in `term.should_color`. Highest
precedence first:

```text
--color / --no-color  >  NO_COLOR / FORCE_COLOR  >  TERM capability  >  stdout.isatty()
```

| # | Layer | Rule |
| --- | --- | --- |
| 1 | Flag | `--color` forces ANSI on; `--no-color` forces it off. Passing BOTH is a usage error (exit 2), never a silent winner, so a scripted invocation never depends on argument order. |
| 2 | Env | `NO_COLOR` (any value, including empty) disables, unless `FORCE_COLOR` is set to a forcing value. `FORCE_COLOR` enables when set to a forcing value. A falsey value (empty, `0`, `false`, `no`, `off`, case-insensitive and whitespace-stripped) neither forces nor suppresses, so detection proceeds normally. Both `FORCE_COLOR` readings route through `term._force_color_is_forcing`. |
| 3 | Capability | `TERM=dumb` or an unset `TERM` disables. |
| 4 | Detection | Otherwise ANSI is on only when the target stream is a real TTY. |

Worked cases, each pinned by a test in `tests/test_term.py`:

| Invocation | Result |
| --- | --- |
| `NO_COLOR=1 aw <cmd> --color` | colored (flag beats env) |
| `FORCE_COLOR=1 aw <cmd> --no-color` | monochrome (flag beats env) |
| `FORCE_COLOR=1 aw <cmd> \| cat` | colored (env beats detection) |
| `aw <cmd> \| cat` | monochrome (detection alone) |
| `aw <cmd> --color \| cat` | colored (flag beats detection) |
| `FORCE_COLOR=0 aw <cmd> \| cat` | monochrome (falsey value does not force) |
| `FORCE_COLOR=off aw <cmd> \| cat` | monochrome (falsey value does not force) |
| `FORCE_COLOR=false aw <cmd> \| cat` | monochrome (falsey value does not force) |
| `NO_COLOR=1 FORCE_COLOR=0 aw <cmd> \| cat` | monochrome (falsey value does not cancel NO_COLOR) |
| `NO_COLOR=1 FORCE_COLOR=0 aw <cmd>` | monochrome (falsey value does not cancel NO_COLOR) |
| `FORCE_COLOR=0 aw <cmd>` | colored (falsey value does not suppress; detection proceeds) |

Two invariants hold across all of it. FIRST, a flag NEVER reaches the engine by mutating
`os.environ`: the override is passed as an argument, because this package spawns nested `aw`
processes and an environment variable would be inherited, silently restyling a child's output.
SECOND, the flags are STYLING ONLY: `--agent` and `--json` payloads are byte-identical under
every combination of them and contain no ANSI escapes (section 6).

### 1.2 Interactivity Precedence: asymmetric safety ladder

The interactivity decision (may this process prompt a human?) is resolved once in `term.is_interactive`.
Unlike the color ladder, interactivity follows an ASYMMETRIC ladder: a wrong refusal is recoverable,
an unbounded wait is not. Highest precedence first:

```text
--no-interactive  >  AW_NONINTERACTIVE / CI  >  --interactive  >  stdin_is_interactive  >  output_stream.isatty()
```

| # | Layer | Rule |
| --- | --- | --- |
| 1 | Negative Flag | `--no-interactive` (or `override=False`) disables interactive prompting immediately, beating all other rungs. Passing BOTH `--interactive` and `--no-interactive` is a usage error (exit 2), never a silent winner. |
| 2 | Env | `AW_NONINTERACTIVE` or `CI` set to a truthy value (any value not in `("", "0", "false", "no")`) forces non-interactive (`False`). This takes precedence over `--interactive` to ensure automated CI pipelines and runner signal handlers holding locks never hang on an unattended prompt. |
| 3 | Positive Flag | `--interactive` (or `override=True` passed to `term.is_interactive`) forces interactive mode on when not in a forced non-interactive environment, beating stream detection rungs. |
| 4 | Stdin | `stdin` must be interactive per `term.stdin_is_interactive()` (validates terminal and Windows console handle). |
| 5 | Output | Target output stream (defaults to `sys.stdout`, or `sys.stderr` when specified) must also be a TTY. |

Fail-safe invariant: when the process is non-interactive, commands fail closed (auto-decline or take documented safe non-interactive defaults), never hanging waiting for human input.

Programmatic arguments vs. flags: the ladder above governs `term.is_interactive` and the CLI flag pair. A module-local predicate holding a direct programmatic argument (such as `git_commit_helper._is_interactive`) may honor an explicit boolean ahead of the environment rung, because a programmatic caller that already knows its channel is not an operator's ambient flag wish that CI must be allowed to veto.

Worked cases, each pinned by tests in `tests/test_interactivity_resolver.py`:

| Invocation / Context | Result |
| --- | --- |
| `aw <cmd> --no-interactive` on real TTY | non-interactive (negative flag beats detection) |
| `CI=1 aw <cmd> --interactive` | non-interactive (env beats positive flag for safety) |
| `AW_NONINTERACTIVE=1 aw <cmd> --interactive` | non-interactive (env beats positive flag for safety) |
| `CI=0 aw <cmd> --interactive \| cat` | interactive (positive flag beats detection when env is not forcing) |
| `aw <cmd> --no-interactive --interactive` | usage error (exit 2) |
| `AW_NONINTERACTIVE=1` with TTY streams | non-interactive (env beats detection) |
| `CI=1` with TTY streams | non-interactive (env beats detection) |
| `CI=0` or `CI=false` with TTY streams | interactive (CI truthiness parsed) |
| `stdin` TTY + `stdout` pipe | non-interactive (rung 5 prevents pipe hang) |
| `is_interactive(override=True)` on non-TTY | interactive (positive override beats detection) |
| `is_interactive(override=False)` on TTY | non-interactive (negative override beats all) |
| `git_commit_helper._is_interactive(True)` under CI | interactive (direct programmatic argument beats environment rung) |

### 1.3 Flag Availability: uniform across every subcommand

`--color`/`--no-color` and `--interactive`/`--no-interactive` work on EVERY subcommand, nested ones included.
That uniformity is the contract: a flag that works on one verb and is a usage error on another cannot be
scripted around. It is reached two ways, and the difference is visible only in `--help`:

1. **By declaration.** `--color`, `--no-color`, `--interactive`, `--no-interactive`, `--agent`, and `--json`
   are declared ONCE on shared argparse parents (`presentation` and `common`) and inherited by every subcommand
   that `aw` itself handles.
2. **By consumption.** The host-driver leaves that forward their argv VERBATIM to another program
   (`aw oc run`, `aw oc prompt`, `aw agy run`, `aw agy prompt`, `aw kiro prompt`, `aw codex prompt`,
   the `review`/`integrate` aliases, `aw run as`, `aw run ipd`, `aw review`/`rev`, `aw exec`,
   `aw plan`/`grad`/`graduate`, `aw validate`, `aw agy sessions|view|exec`) deliberately declare NO flags of their own,
   so that the downstream parser owns every flag and its `--help` and the two spellings cannot drift. `aw` therefore
   CONSUMES `--color`/`--no-color` and `--interactive`/`--no-interactive` from the raw argv before forwarding it.
   The flags work; they are simply absent from that leaf's own `--help`, which renders the driver's help rather
   than `aw`'s.

`--agent` and `--json` are NOT provided on the forwarded leaves, by either route. `aw` does not
render their output, and on `aw oc run start` a downstream `--agent` is an OpenCode AGENT NAME rather
than a machine-output flag, so honoring it at the `aw` layer would change what the operator asked
for. Use the driver's own flags there.

`tests/test_flag_surface_uniformity.py` enforces both pairs across the CLI surface: it tests observable command
execution and behavioral dispatch, verifying flag acceptance on parsed commands, pre-dispatch consumption on
forwarded driver commands without unrecognized argument errors, exit 2 mutual exclusion on both operator and
parser backstop paths, and `--` token passthrough.
`tests/test_shared_flag_honored.py` asserts every leaf declaring `--json`/`--fields` honors them observably and pins the forwarded-leaf exemption.

---

## 2. Standard Result Types and Renderer Boundary

Command logic and presentation are strictly decoupled. Domain handlers compute a single typed
`CommandResult` containing standard stdlib outcome facts:

- `CommandResult`: `command`, `status` (`clean`, `findings`, `fail`, `preview`, `stale`, `error`, `skipped`, `partial`, `unverified`),
  `exit_code` (`0`, `1`, `2`), `summary`, `diagnostics`, `changes`, `evidence`, `next_actions`, `target`, `applied`, `data`.
- `Diagnostic`: `location`, `rule`, `detail`, `severity` (`error`, `warning`, `info`), `fix`.
- `Change`: `path`, `kind` (`modify`, `create`, `delete`, `rename`), `detail`, `applied`.
- `Evidence`: `key`, `value`, `status` (`verified`, `unverified`, `pass`, `fail`, `clean`), `detail`.
- `NextAction`: `command`, `description`.

Renderers (`HumanRenderer`, `AgentRenderer`, `JsonRenderer`) consume the same `CommandResult`.
All three renderers expose identical domain facts (counts, paths, evidence, exit code) with zero domain drift; across both machine surfaces (`--agent` and `--json`), path-valued and free-text envelope fields share the same home-path redaction posture.

---

## 3. Exit Code Semantics

The CLI enforces a three-state exit classification across the vast majority of verbs:

- `0` (**Clean / Success**): Command completed cleanly with no negative domain findings or violations.
- `1` (**Domain Findings / Negative Result**): Command completed execution, but detected actionable
  findings, policy violations, contract drift, uncommitted conflicts, or failed assertions.
- `2` (**Usage Error / Cannot-Run / Fatal**): Invalid arguments, conflicting flags, missing required
  environment dependencies, or fatal execution errors preventing domain inspection.

A condition is classified by its nature and not by its audience, so every audience surface of one condition returns the same code. In particular, "no AW project found at the working directory or any ancestor" is classified as cannot-run and returns exit 2 on the human, `--agent`, and `--json` surfaces alike.

The boundary governing this three-state classification is defined strictly by the record format a verb emits:

- **Verbs emitting `aw.agent/v1` records**: Strictly bound to `{0, 1, 2}`. Mechanically enforced by `agent_schema.validate_agent_record`, which rejects any `exit` value outside `{0, 1, 2}` with a validation error, and by `agent_schema.render_jsonl_record`, which refuses to render non-conforming records. The exit parity rule in Section 4 requires the embedded `exit` field to equal the process exit code, confining any condition reachable on an agent machine surface to these three states.
- **Verbs emitting bare JSON or non-agent payloads**: Verbs that do not emit `aw.agent/v1` records are not bound by the three-state rule. Under `--agent`, every `aw run`/`aw runs` ledger leaf answer that exits 0 or 1 is an `aw.agent/v1` `kind: "result"` record (`outcome` `ok` for 0, `findings` for 1) that keeps the leaf's existing payload keys and honors `--fields`. `aw run`/`aw runs` refusals under `--agent` are `aw.agent/v1` records for exit 2 (`kind: "error"`) and exit 1 (`kind: "result"`, `outcome: "fail"`), both also carrying `ok` and `exit_code` and honoring `--fields`; refusals exiting 3 to 7 are deliberately bare JSON because `aw.agent/v1` cannot carry those codes without renumbering them (spec `76hik-sih74` 5.6 row 4) or giving up exit parity and the {0, 1, 2} bound (Section 4), and either change would be an `aw.agent/v2` change under Section 8. In the command-surface inventory (`agent_workflows/command_surface.py`), every declaration that admits exit codes outside `{0, 1, 2}` belongs to one of two non-`aw.agent/v1` groups (pinned by `tests/test_exit_vocabulary_boundary.py::OUT_OF_RANGE_DECLARATION_ALLOWLIST`): the run-execution and lifecycle family (`aw run`, `aw runs`, `aw oc runipd`, `aw agy runipd`, `aw kiro runipd`, `aw codex runipd`, and `aw ipd execute-set`) and the ad-hoc host prompt leaves (`aw oc prompt`, `aw agy prompt`, `aw kiro prompt`, and `aw codex prompt`). These commands carry separate exit vocabularies documented in Section 3.1 below rather than unifying into the three-state `aw.agent/v1` schema.

Readers can inspect `artifact_types.EXIT_CANNOT_RUN` for the shared cannot-run constant and `command_surface.CommandDeclaration.exit_contract` for each command's normative declaration. That declaration enumerates codes the command returns on its own path and deliberately does not enumerate signal-derived codes; an interrupted command exits 130 (or is killed by its signal) without that code appearing in any declaration. The interrupt path emits no `aw.agent/v1` record at all, so Section 4's exit-parity requirement has nothing to pair a signal code with.

### 3.1 Run-Execution Exit Vocabulary

Commands in the run-execution family (`aw run`, `aw runs`, `aw oc runipd`, `aw agy runipd`, `aw kiro runipd`, `aw codex runipd`, and `aw ipd execute-set`) manage and inspect multi-step orchestration runs, ledgers, and execution queues. Under `--agent`, every `aw run`/`aw runs` ledger leaf answer that exits 0 or 1 is an `aw.agent/v1` `kind: "result"` record (`outcome` `ok` for 0, `findings` for 1) that keeps the leaf's existing payload keys and honors `--fields`. `aw run`/`aw runs` refusals under `--agent` are `aw.agent/v1` records for exit 2 (`kind: "error"`) and exit 1 (`kind: "result"`, `outcome: "fail"`), both also carrying `ok` and `exit_code` and honoring `--fields`; refusals exiting 3 to 7 are deliberately bare JSON because `aw.agent/v1` cannot carry those codes without renumbering them (spec `76hik-sih74` 5.6 row 4) or giving up exit parity and the {0, 1, 2} bound (Section 4), and either change would be an `aw.agent/v2` change under Section 8. Execution manifests and every `--json` payload keep the bare shape. These commands use a wider exit code vocabulary to distinguish operational, corruption, and workflow states.

The `aw runs` viewer's read paths (bare `aw runs` and its identical leaf `aw runs list`) return exit `0` or `2`, and its opt-in mutating `aw runs repair` may also return `1`, so the viewer stays inside the three-state vocabulary and is not part of either wider table below. The tracked turn subcommands `aw runs turns` and `aw runs import-turns` likewise stay strictly inside the three-state `(0, 1, 2)` vocabulary; their `--json`, `--agent`, and exit contracts are defined in Section 19. Under `--agent`, `aw runs` and `aw runs list` emit `aw.agent/v1` `kind: "item"` records followed by a terminal `kind: "summary"` record carrying `total`, `emitted`, `omitted`, `findings`, `filters`, and optional `excluded_runs` (or a single `kind: "summary"` record when zero items match), and emit `kind: "error"` (`outcome: "cannot-run"`, `exit: 2`) records on target, flag-conflict, and `--since` refusals. The `findings` field on the terminal summary reports the count of issue records and does not alter `outcome: "clean"` or `exit: 0`. Under `--json`, `aw runs` preserves the bare `{"runs": [...]}` success payload (with repo-relative `artifact_discrepancies[*].actual_path` and `collisions` strings) and emits the pretty-printed `kind: "error"` record on refusals.

Two distinct live exit tables govern these verbs and disagree on the meaning of codes `3` and `4`. They are not reconciled into a single table:

1. **The `aw runs` inspection and step lifecycle table** (defined by constants `run_cli.EXIT_OK` through `run_cli.EXIT_NOT_A_LEDGER` in `agent_workflows/run_cli.py`):
   - `0`: Clean / success. Run completed cleanly or inspection succeeded (`run verify`).
   - `1`: Incomplete run. Run finished with unsatisfied predicates or pending steps (`runs status`, `run finalize`).
   - `2`: Invalid invocation or usage error. Missing ledger, invalid flags, workflow digest mismatch, or command syntax error (`run init`, `run start`, `runs next`, `run record`, `runs resume`, `run cancel`, `runs status`, `run finalize`, `run verify`).
   - `3`: Blocked. Run execution cannot proceed due to an unknown outcome, exhausted retry budget, or non-runnable state (`run start`, `runs next`, `run record`, `runs resume`, `runs status`, `run verify`).
   - `4`: Invalid evidence. Captured step evidence is invalid or rejected by completion checks (`run finalize`).
   - `5`: Ledger corruption. Hash chain break, schema mismatch, or torn record in ledger (`run start`, `runs next`, `run record`, `runs resume`, `run cancel`, `runs status`, `run verify`).
   - `6`: Operational failure. Process lock contention, illegal lifecycle transition, or unauthorized state mutation (`run init`, `run start`, `run record`, `run cancel`, `run finalize`, `run verify`).
   - `7`: Not a ledger. Target path exists and contains valid JSONL, but lacks mandatory ledger envelope fields (`runs next`, `runs resume`, `runs status`).

   Under `--agent`, every `aw run`/`aw runs` ledger leaf answer that exits 0 or 1 is an `aw.agent/v1` `kind: "result"` record (`outcome` `ok` for 0, `findings` for 1) that keeps the leaf's existing payload keys and honors `--fields`. In addition, `aw runs answer` emits `aw.agent/v1` result records under `--agent` and stays within exits 0-2 (0 for recorded or listed, 1 for nothing open or writer refusal, 2 for usage error or malformed question id). `aw run`/`aw runs` refusals under `--agent` are `aw.agent/v1` records for exit 2 (`kind: "error"`) and exit 1 (`kind: "result"`, `outcome: "fail"`), both also carrying `ok` and `exit_code` and honoring `--fields`; refusals exiting 3 to 7 are deliberately bare JSON because `aw.agent/v1` cannot carry those codes without renumbering them (spec `76hik-sih74` 5.6 row 4) or giving up exit parity and the {0, 1, 2} bound (Section 4), and either change would be an `aw.agent/v2` change under Section 8. `--json` payloads keep the bare shape.

2. **The host driver and queue aggregate table** (defined by spec `76hik-sih74` Section 5.6 and implemented by `run_evidence.aggregate_run_exit` and `runner_shared.run_exit_code` for `oc runipd`, `agy runipd`, `kiro runipd`, `codex runipd`, and `ipd execute-set`):
   - `0`: Clean. Every actionable item in the queue verified cleanly; remaining items were benign skips.
   - `1`: Queue findings or stranded work. At least one item failed, ended with unsatisfied dependencies, or finished with unintegrated work.
   - `2`: Invalid invocation, invalid selector, or unknown action type.
   - `3`: Human input required (`AGGREGATE_NEEDS_INPUT`). A human approval gate or review gate stopped execution, requiring operator action.
   - `4`: Run-wide abort class. Enumerated in spec `76hik-sih74` 5.6 for run-wide integrity failures; the drivers do not return `4`: a corrupt or unreadable run state (`state.json`) is reported as exit `2` in every output mode, with a message naming the file and how to recover.

#### Disagreement on Codes 3 and 4

Callers and scripts must note the divergence between these two tables:
- **Code 3**: In `run_cli`, code 3 means execution is blocked (`EXIT_BLOCKED`, unknown outcome or exhausted retries). In `oc runipd` and `agy runipd`, code 3 means human input or approval is required (`AGGREGATE_NEEDS_INPUT`).
- **Code 4**: In `run_cli`, code 4 means invalid evidence (`EXIT_INVALID_EVIDENCE`). In spec `76hik-sih74` 5.6, code 4 represents run-wide abort classes; the drivers do not return code 4, reporting a corrupt run state as exit 2 in every output mode with recovery guidance.

A third internal table exists as `compat_migration.EXIT_CODES` in `agent_workflows/compat_migration.py` (which maps `gate_failed` to 3 and `compatibility_break` to 4), but it is an unconsumed internal constant with zero callers across the repository and does not represent an observable CLI exit surface.

#### Transport-Only Host Prompt Exit Contract (`aw {oc,agy,kiro,codex} prompt`)

The four ad-hoc host prompt leaves (`aw oc prompt`, `aw agy prompt`, `aw kiro prompt`, and `aw codex prompt`) declare `exit_contract=(0, 1, 2, 10)` in `agent_workflows/command_surface.py`:

- `10` (`agent_workflows/runner_shared.py::EXIT_PROMPT_TRANSPORT_OK`): Unverified host transport completion. The host CLI turn exited `0`, `verification_status` is recorded as `"unavailable"` (never `"verified"`), and the command performed zero repository lifecycle transitions.
- `0`: Returned only for `--help`, never for a completed prompt turn.
- `1`: Host turn failure (including collision remapping when a failing child process itself exits `10`, so a failing child cannot spoof transport success).
- `2`: Usage error, conflicting input flags, or driver error before or during launch.

Exit `10` is deliberately distinct from the run-and-verify success code `0` (spec `76hik-sih74` Section 1.3) so callers and scripts cannot mistake an unverified ad-hoc prompt turn for a verified `aw <host> run` execution. Because these four leaves forward argv verbatim to host-driver parsers and never emit `aw.agent/v1` records (Section 1.3), they sit outside the `{0, 1, 2}` `aw.agent/v1` bound and are explicitly allowlisted in `tests/test_exit_vocabulary_boundary.py::OUT_OF_RANGE_DECLARATION_ALLOWLIST`. Internal tracked-prompt and research orchestrators (`aw prompts run`, `aw drain`, and `aw research run`) translate `EXIT_PROMPT_TRANSPORT_OK` (`10`) back into their own `{0, 1, 2}` contracts.

### 3.2 Severity Tier Contract and Gate Semantics

The `Diagnostic` type defines three severity levels: `error`, `warning`, and `info` (Section 2). While this vocabulary suggests a three-level scale of seriousness, its effect on process exit codes is strictly two-level.

#### The Exit-Code Contract (Findings Gates)

For `--check` invocations, CI checks, and finding reports, `info` is the ONLY severity tier that does not contribute to exit 1. The authority governing this mapping is `artifact_core.drift_exit_code`, together with rule declarations in `check_engine.RULE_REGISTRY`:

- `info`: Evaluates to clean (`0`). A lone `info` finding or an empty finding list returns exit code `0`.
- `warning`: Evaluates to failing (`1`). A `warning` finding fails the exit-code gate exactly as an `error` does.
- `error`: Evaluates to failing (`1`).
- Absent, empty, or unrecognized severity: Evaluates to failing (`1`). The check engine fails closed. If a diagnostic carries an empty severity string `""`, an unknown label such as `"advisory"` or `"warn"`, or wrong casing like `"INFO"`, `artifact_core.drift_exit_code` treats it as failing.
- Unregistered rules: Stamped with severity `error` by `check_engine._DEFAULT_RULESPEC`. Forgetting to register a rule in `check_engine.RULE_REGISTRY` yields the strictest behavior rather than the laxest.

#### The Second Contract: Per-Gate Lifecycle Behavior

The exit-code rule above is not uniform across all repository gates. Two distinct lifecycle gates apply narrower contracts, and they must be understood individually rather than merged:

1. **Commit and work-begin gates (`aw commit` and `aw work begin`)**:
   Enforced in `work_cmd._validate_plan_via_engine`. Here, `error` findings refuse the operation, `warning` findings print as non-blocking advisories, and `info` findings are dropped silently.

   *Rule-ID override*: At this gate, severity is not the only decision input. `work_cmd._validate_plan_via_engine` routes `check_engine._SCOPE_DRIFT_RULE` (`check.scope-drift`) to the advisory list by rule ID even though it is registered as `error`. This override is intentional: lowering the registered severity of `check.scope-drift` would weaken `aw check`, CI, and pre-commit hooks, while the commit gate handles path validation through its own staged-path check and defers execution-wide scope reconciliation to `aw ipd finalize`.

2. **Durable-carrier merge gate (`aw ipd lint`)**:
   At `aw ipd lint`'s durable-carrier merge, only `info` is advisory. A `warning` blocks the gate, adhering to the exit-code contract rather than the commit-gate contract.

#### Summary for Rule Authors

In summary, `info` is advisory everywhere, whereas `warning` is advisory at exactly two gates (`aw commit` and `aw work begin`) and failing everywhere else (including `aw check`, CI, and `aw ipd lint`).

Practical consequence: to author a rule that reports diagnostics without ever failing any gate or check, register the rule with severity `info`.

A worked example of this decision is `check.plan-date-filename-mismatch`. The rule reports when a clustered plan's leading filename date disagrees with its own `- Date:` metadata. Because the violating population was measured empty across the existing corpus, registering the rule as `warning` or `error` would risk failing CI on an unrelated future change before any true positive was evaluated. Registering it as `info` ships the check as an advisory tripwire that surfaces diagnostics during `aw check plans` without contributing to exit code 1 or blocking any gate.

---

## 4. The `aw.agent/v1` JSONL Protocol and Closed Record Kinds

All agent output conforms to the `aw.agent/v1` newline-terminated JSONL protocol.
Every record belongs to a closed set of record kinds:

### Record Kinds

1. `result`: Bounded single command execution record.
2. `summary`: Summary record terminating a stream of items under pagination or token limits.
3. `item`: An individual item in a multi-item stream sequence.
4. `error`: A fatal or cannot-run execution diagnostic (exit code 2).

### Protocol Invariants and Anti-Greenwashing Rules

Agents (GPT, Gemini, Opus, GLM, etc.) and CI runners must **consume structured records and never infer completion from prose**.

- **Anti-Greenwashing Invariant**: A record MUST NEVER report a positive outcome (`clean`, `ok`, `conforms`) for work that was `skipped`, `partial`, `unverified`, or `cannot-run`.
- **Completeness and Verification**:
  - If `verified=False`, the outcome is `unverified` and exit code is `1`.
  - If `complete=False` (and not a non-destructive preview), the outcome is `partial` or `skipped`.
  - If `exit=2`, kind is `error` and outcome is `cannot-run` or `error`.
- **Exit Code Parity**: The embedded `exit` field in every record MUST equal the process exit code (`0`, `1`, `2`).
- **Path Sanitization and Leak Posture**: On both machine surfaces (`--agent` and `--json`), all path-valued and free-text envelope fields (`target`, `location`, `path`, `detail`, `fix`, `summary`, `next`), as well as command-specific fields of hand-built records and any field carrying an inbound user-supplied token (such as `unresolved_selectors`, `unresolved_targets`, `error`, or `commands`), MUST be repo-relative, normalized (forward slashes, no leading `./`), or home-path-redacted to `~` (POSIX `/home/<user>`, macOS `/Users/<user>`, Windows `<drive>:\Users\<user>`). Any record field carrying a user-supplied token or a command-composed path is sanitized by the producer before the record is built, with the validator acting as a backstop rather than the mechanism. All records pass `aw sanitize --agent` with zero findings. The `data` dictionary on `--json` is explicitly exempt: it is an unredacted passthrough of command-specific facts where an approved spec (such as spec `69pev-qin86` Section 2.4 for `data.logical_roots`) requires absolute paths. The `data` exemption is an exemption from downstream redaction and not a licence for a producer to put an absolute path there: a command-specific payload must itself carry repo-relative text unless an approved spec requires otherwise (as spec `69pev-qin86` Section 2.4 does for `data.logical_roots`). Similarly, a field that a producer composes from multiple paths is not reached by `normalize_repo_path`, which takes a whole path value, so relativizing every path component during composition is the producer's responsibility.
- **ANSI-Free**: Agent records never contain ANSI escape codes or terminal control characters.

---

## 5. Record Examples

### Clean Bounded Result (`exit: 0`)
```json
{"schema":"aw.agent/v1","kind":"result","cmd":"check plans","outcome":"clean","exit":0,"checked":17,"findings":0,"verified":true,"complete":true,"evidence":["ipd-lint:author"],"next":null}
```

### Mutation Preview Result (`exit: 0`)
```json
{"schema":"aw.agent/v1","kind":"result","cmd":"rename plans","outcome":"preview","exit":0,"applied":false,"complete":true,"verified":true,"changes":[{"kind":"rename","path":"plans/old-slug.ipd.md"}],"target":"plans/83kug-ret31","next":"aw rename plans 83kug-ret31 --slug new-slug --apply"}
```

### Domain Findings Result (`exit: 1`)

`findings_by_severity` is an optional, additive object present only when the record carries diagnostics, with keys `error`, `warning`, `info` summing to `findings`.

```json
{"schema":"aw.agent/v1","kind":"result","cmd":"check specs","outcome":"findings","exit":1,"verified":true,"complete":true,"findings":2,"findings_by_severity":{"error":2,"warning":0,"info":0},"diagnostics":[{"location":"specs/01.md","rule":"spec.draft"},{"location":"specs/02.md","rule":"spec.title"}],"next":"aw check specs --fix"}
```

### Stream Summary with Truncation (`exit: 0`)
```json
{"schema":"aw.agent/v1","kind":"summary","cmd":"runs query","outcome":"partial","exit":0,"total":4,"emitted":2,"omitted":2,"complete":false,"next":"aw runs query findings --limit 4"}
```

### Cannot-Run Error (`exit: 2`)
```json
{"schema":"aw.agent/v1","kind":"error","cmd":"check","outcome":"cannot-run","exit":2,"verified":false,"complete":false,"next":"aw check --help"}
```

---

## 6. Token Control and Escape Hatches

To minimize token usage during agent orchestration while preserving complete decision facts:

- **Compact Defaults**: By default, agent records emit concise identifiers (check names in evidence receipts, count of changes when large, minimal diagnostic fields) rather than verbose text paragraphs.
- **`--fields <list>`**: Projects records down to explicitly requested fields while preserving mandatory envelope metadata (`schema`, `kind`, `cmd`, `exit`, `outcome`, `complete`, `verified`). Projections additionally retain whatever the record kind requires to remain valid, including a summary's `total`, `emitted`, and `omitted` counts and a preview result's `applied` flag. Projections also preserve `next` whenever present: a continuation or recovery command cannot be reconstructed by the caller, so retaining it ensures the MUST requirements in Section 11.1 (broadening or fallback commands on empty results) and Section 11.4 (recovery commands on cannot-run error records) hold under `--fields` too. A projection never yields a record that fails validation, so `--fields` is safe to pass on any command.
- **`--limit <N>`**: Bounds payload emission to at most `N` items. For streaming commands (such as `runs query`), it bounds item emission and includes total counts, omitted counts, and a continuation command in the terminating `summary` record; for single-record commands (`check`, `search`), it bounds the in-record payload (`diagnostics`, `matches`) with total, emitted, and omitted counts, setting `complete: false` when truncated; on the index verbs (`index`, `research index`), it is ignored: INDEX files are no longer generated, `aw index rebuild` rebuilds the local cache, and `aw index <type>` is an alias.
- **`--verbose` / `--json`**:
  - `--verbose` in agent mode includes full nested diagnostics, change details, and evidence dicts.
  - `--json` provides pretty-printed full `CommandResult` JSON dictionaries for machine ingestion and debugging. Its envelope fields (`summary`, `diagnostics`, `changes`, `evidence`, `next_actions`) are home-path redacted, while `data` is an unredacted passthrough (exempt per spec `69pev-qin86` Section 2.4).

---

## 7. Stream Separation and Broken-Pipe Policy

- **`stdout`**: Reserved strictly for final structured results (the interactive human view or machine JSONL records).
- **`stderr`**: Reserved for interactive progress indicators, transient status updates, cannot-start errors, and usage diagnostics. Diagnostics are never duplicated across both streams.
- **Broken Pipes**: A top-level guard at the single process entry point `cli.main` catches `BrokenPipeError` when writing or flushing stdout, redirecting stdout to `os.devnull` to ensure the process exits cleanly within Section 3's three-state vocabulary (`0`, `1`, `2`) without dumping Python stack traces or shutdown flush errors (exit 120). When the command completed dispatch and only the final stdout flush failed, the command's computed verdict (`rc`) is preserved and returned unchanged. When the command was interrupted mid-write during dispatch, the guard returns `0`; in that case output is truncated and the exit code describes the closed pipe rather than repository findings, so callers requiring an authoritative domain verdict must consume the full stream or use machine surfaces (`--agent` / `--json`). The guard catches `BrokenPipeError` specifically and never bare `OSError`, ensuring genuine write failures such as `ENOSPC` (no space left on device) are not suppressed.
- **Validation Failure Degradation**: When a record constructed during dispatch fails schema validation during rendering, the agent serializer replaces it with a conforming `kind: error` record carrying `exit: 2` and rule-text diagnostics rather than crashing with a Python traceback on stderr, ensuring the machine stream remains parseable and handlers exit cleanly without dumping Python stack traces.

---

## 8. Schema Versioning

The canonical agent machine format is tagged with:
```json
{"schema":"aw.agent/v1", ...}
```

- **Record Kinds**: `result`, `summary`, `item`, `error`.
- **Evolution Contract**: Additive, optional fields within `aw.agent/v1` are backward compatible.
  Any breaking modification to record schema or field semantics requires a version bump
  (`aw.agent/v2`).

---

## 9. Automatic Non-TTY Migration Policy: RETRACTED 2026-09-19

**This policy is RETRACTED. It is recorded here rather than deleted so a reader can tell that it
was reversed deliberately, and not lost in an edit.**

The retracted text read: "Per maintainer decision OQ-01, non-TTY stdout adopts `aw.agent/v1` JSONL
immediately upon release with no deprecation window. Any external script parsing legacy plain-text
or TSV pipe output must migrate to `aw.agent/v1` or use explicit `--format` flags."

**What is true instead.** Piping or redirecting `aw` emits HUMAN-READABLE TEXT. `--agent` is the
explicit and only way to obtain `aw.agent/v1` JSONL, and `--json` the only way to obtain the full
structured JSON. Non-TTY stdout affects COLOR only (section 1.1).

**Why it was retracted** (maintainer ruling, ttyflags `61qak-miw18` OQ-01, 2026-09-10):

1. **The promise never shipped.** No release ever implemented it. `select_output` has never
   consulted `stdout.isatty()` for mode selection; the only TTY consultation is the color one.
   So this section described behavior that did not exist, in a document published as normative.
2. **Nothing can depend on behavior that never existed**, while an unknown number of consumers
   (external scripts, log captures, CI steps that pipe `aw` and read prose) depend on the actual
   behavior. Implementing the promise would break them, with no compensating gain.
3. **The capability was never missing.** `--agent` already emits the JSONL, and this
   repository's own CI uses the explicit flag rather than relying on an automatic switch, so the
   auto-switch would have been convenience, not capability.

**What this does NOT say.** It does not rule that non-TTY detection is unwanted, and it does not
foreclose a future proposal to make piped output machine-readable. It retracts one AUTO-SWITCH
promise that was never implemented. Any such future change needs its own decision and a migration
story this section never had (it specified a hard cutover with no deprecation window).

### 9.1 Design constraint on a future `--tty` flag and shipped flag pair

No `--tty` flag exists, deliberately. This section records the constraint and the shipped architecture,
so a successor inherits the analysis instead of rediscovering it.

**TTY-ness controls two unrelated things, through two different streams.**

| Axis | Keyed on | Governs | Where |
| --- | --- | --- | --- |
| Presentation | `stdout` | whether ANSI escapes are emitted | `term.should_color` |
| Interactivity | `stdin` + `stdout`/`stderr` | whether the process may PROMPT a human | `term.is_interactive` |

**So a single undifferentiated `--tty` boolean MUST NOT be added.** Conflating the axes would let
a request for color silently re-enable prompting, which would weaken a real fail-safe: today
`cli._confirm`, `git_commit_helper._is_interactive`, and all CLI prompt sites DECLINE rather than prompt when
streams are non-interactive, which is what keeps an unattended runner from wedging forever on a question nobody can
answer. Two requirements follow, both now fulfilled:

1. **Two axes, never one flag.** The two axes are separate flags: `--color/--no-color` for presentation
   and `--interactive/--no-interactive` for interactivity. No combined or undifferentiated `--tty` spelling
   exists.
2. **One resolver for interactivity.** The interactivity override routes through a SINGLE
   originating resolver (`term.is_interactive`) with an asymmetric safety ladder (`--no-interactive` >
   `AW_NONINTERACTIVE`/`CI` > `--interactive` > `term.stdin_is_interactive` > output stream TTY detection)
   and a fail-closed default, rather than per-site flag checks. Every call site consults this resolver,
   so an operator override applies uniformly.

---

## 10. Relationship to Legacy `Drift` Convention and Spec Reconciliation

Spec `20260818-20yub-kis57-01` G6 previously required commands to reuse the TSV `Drift` / `render_agent_drift`
convention from `artifact_core.py:247-266`.

**Normative Decision**:
- `CommandResult` and `aw.agent/v1` **SUBSUMES and REPLACES** the legacy `Drift` TSV wire format.
- The `0`/`1`/`2` exit classification of `drift_exit_code` carries over unchanged.
- `Diagnostic` provides bidirectional helpers (`from_drift()` and `to_drift()`) for internal code
  compatibility.
- This contract formally supersedes the TSV requirement in spec `20260818-20yub-kis57-01` G6. Exactly one
  canonical machine format (`aw.agent/v1`) is active.

---

## 11. Empty, Loading, and Error State UX Convention

highpbacklog0822 Order 04 (`51zic-xuf46`) E-02 / V-02.

This section defines the uniform UX convention governing empty results, transient progress step-cues,
mutation feedback, and error states across all `aw` verbs.

### 11.1 Empty Result Convention (Read and List Verbs)
When a query, find, search, or list verb matches zero records or produces an empty result set:
- **Discriminator (Standing Question vs. Named-Artifact Assertion vs. Excluded-Tree Selector)**:
  The convention distinguishes among three kinds of zero-match requests:
  - **Standing questions about repository state**: A query asking about a category of artifacts (a tree name, an attention class, an artifact status, a priority, a run state, or a bare invocation with no selector at all) is a standing question. A zero-match result indicates the repository currently has zero artifacts in that state; this is a clean empty result and is **not refused**.
  - **Assertions that a named artifact exists**: A query specifying an artifact identifier (an id6, a setid, or a filename fragment) asserts that a specific artifact exists. If that selector matches zero records, the invocation is treated under Section 11.4 as an unresolved selector refusal and exits 2 (`attention.EXIT_UNRESOLVED_SELECTOR`) with `outcome: "cannot-run"`, `verified: false`, and `complete: false`.
  - **Resolving selectors in excluded trees**: A query specifying an artifact selector (an id6, a setid, or a filename fragment) that resolves to an artifact on disk, but whose artifact resides in a tree excluded from the view by policy. Because the selector resolved, this is neither a standing question nor an unresolvable assertion. The class covers every tree marked excluded (`tracked=False`) in the policy inventory `attention_contract.TREE_POLICY`, which serves as the authority (including walkthroughs, roadmaps, comms, docs-prompts, and reviews). The invocation is **not refused** (evaluated via `attention.resolve_excluded_tree_matches` and `attention.SelectorMatchFacts.excluded_tree`). When not accompanied by a refusable selector, it yields a clean outcome with `outcome: "clean"`, `exit: 0`, and `verified: true`, naming the matched tree and quoting that policy's own recorded `reason`. In agent mode (`--agent`), `attention.excluded_tree_agent_record` emits a `kind: "result"` record with `excluded_tree_selectors` and `excluded_artifacts` details. The offered remedy is `aw find <token>` (suggested via `next: "aw find <token>"`), which resolves these artifacts directly. Under `attention._emit_excluded_tree_explanation`, the explanation is emitted to `stdout` for machine surfaces (`--agent`, `--json`/`--format json`, and `--check`), and to `stderr` for the interactive human board and list modes (`-id`, `--paths`, `--filenames`), ensuring list-mode `stdout` remains strictly clean (0 bytes) for pipe safety.
- **Precedent and Scope**:
  Spec `76hik-sih74` Sections 2.3 and 2.4a established the precedent for this distinction, observing that an empty status query such as `reviews` matching nothing is a successful answer rather than an error, while a misspelled id6 exits 2. Spec `76hik-sih74` specifically governs the runner verbs `aw oc run` and `aw agy run` rather than read verbs generally, so its status-selector carve-out serves as precedent rather than a binding contract. The read verbs `aw attention`, `aw find`, `aw show`, `aw show review-decisions`, `aw record-history`, `aw graduation` and `aw ipd recheck-readiness` follow and extend this pattern by deriving their exempt vocabulary (via `attention.selector_vocabulary` and `cli.find_selector_vocabulary`) and evaluating refusable match facts, following the shipped precedent in `run_viewer.emit_unresolvable_target_refusal`. Under the shared predicate (`cli.selector_tokens_naming_no_artifact`), a selector that names a real artifact with nothing to report is a clean empty answer, while one naming no artifact anywhere in the repository is refused with exit 2.
- **Not Refused vs. Exit Codes (Drift Separation)**:
  The exemptions for standing questions and excluded-tree selectors are worded as **not refused** rather than flatly "exits 0". The exemption skips the refusal predicate, after which the verb's ordinary exit classification still applies. In a repository without drift or findings, the exempt query yields `outcome: "clean"` with exit 0. However, if the repository concurrently contains contract drift or policy violations, a concurrent drift finding still reports itself normally and exits 1 through the drift path. Conversely, a selector refusal is a separate condition from a contract finding: it neither appends a drift record nor flips the `--json` `valid` flag, ensuring an operator typo is never misreported as repository damage.
- **List-Mode Stream Rule (Pipe Safety)**:
  For list modes targeting machine ingestion (`-id`, `--paths`, `--filenames`), a selector refusal emits its diagnostic message to `stderr` while `stdout` remains strictly empty (0 bytes). Excluded-tree explanations likewise emit to `stderr` on list modes so `stdout` remains strictly clean (0 bytes) for piping. This prevents error text or non-path explanations from corrupting shell pipes or downstream tool consumers.
- **Never Fail Silently / Blank**: For non-refused empty results, the handler MUST NOT print blank output or an uninformative raw string.
- **Interactive Human TTY**: For non-refused empty queries, handlers MUST use `Term.empty_result(summary, filters=..., next_action=...)`.
  The render displays:
  1. Outcome line with clean status (e.g. `✓ CLEAN  no matching <type>`).
  2. `Active filters:` section echoing all applied selectors, types, sets, or flags.
  3. `Next` recommendation offering a broadening query (e.g. searching without selectors) or helpful navigation.
- **Agent Protocol (`aw.agent/v1`)**: For non-refused empty queries, when nothing else is wrong, the handler MUST emit a structured `result` (or `summary`) record with:
  - `outcome: "clean"`, `exit: 0`, `findings: 0`, `verified: true`, `complete: true`.
  - Evidence/data carrying the zero count and active filter dictionary.
  - `next`: the suggested broadening or fallback command.

### 11.2 Loading and Step-Cue Convention (Progress State)
- **Transient `stderr` Step-Cues**: Handlers performing synchronous multi-step operations (e.g. `doctor`, `index rebuild`, `check`)
  MUST emit progress step-cues to `stderr` formatted with bracketed info severity labels:
  `[INFO ] <Action>ing...` (via `Term.step_cue()` or `Term.severity_label("info")`).
- **Stream Segregation**: Progress cues MUST NEVER be written to `stdout`.
- **KISS Philosophy**: Synchronous CLI verbs MUST NOT implement spinners, background worker threads, or cursor-hiding ANSI machinery.

### 11.3 Mutation Feedback Convention
- **Consistent Outcome Feedback**: Every mutation verb (`apply`, `create`, `rename`, `archive`, `set`, etc.) MUST report
  its outcome clearly.
- **Human TTY**:
  - Applied mutations display `✓ EXECUTED` (or `✓ OK`), followed by `Changes:` and the modified paths.
  - Dry-run / preview invocations display `! PREVIEW`, followed by `Would change:` and a `Next` command with `--apply`.
- **Agent Mode**:
  - Applied mutations emit `applied: true`, `complete: true`, `changes: [...]`.
  - Previews emit `outcome: "preview"`, `applied: false`, `complete: true`, `changes: [...]`, and a `next` command with `--apply`.

### 11.4 Error States and No-Silent-Failure Rule
- **No Silent Failures**: Handlers MUST NEVER catch and swallow unexpected exceptions or return exit code `0` on fatal failure.
- **Usage / Cannot-Run Errors (`exit: 2`)**:
  - Missing mandatory arguments, unknown subcommands, or invalid selectors MUST exit `2`.
  - Human TTY: prints diagnostic message and usage help to `stderr`.
  - Agent Mode: emits a `kind: "error"` record with `outcome: "cannot-run"` (or `"error"`), `exit: 2`, `verified: false`, `complete: false`, and a `next` recovery command (e.g. `aw <cmd> --help`). If a record constructed by a command fails schema validation during rendering, it is substituted with a conforming `kind: "error"` record carrying `exit: 2` and `outcome: "error"`, naming the violated rules while omitting offending values to prevent secondary leaks. This agent-mode cannot-run record also applies to refusals raised while parsing arguments, before any command runs, while the human stderr text remains unchanged.
- **Domain Findings / Violations (`exit: 1`)**:
  - Verification failures, policy drift, or schema nonconformance MUST exit `1`.
  - Emits diagnostic findings with actionable `Fix:` hints and appropriate follow-up `next` actions.

---

## 12. Path Discovery and Resolution vs. Verification Receipts

Commands whose primary purpose is path discovery and artifact lookup (e.g. `aw find <selector>`, `aw find <type> <selector> --paths`) are strictly distinguished from verification, check, or mutation commands:

- **Token-Efficient Bare Paths**: When an agent searches for an artifact (e.g. by `id6`, Set, status, or slug fragment), the optimal output is pure, newline-delimited, repo-relative file paths (e.g. `.aw/records/plans/pending/...`). Wrapping file paths in multi-field JSON envelopes imposes unnecessary LLM parsing overhead and token consumption.
- **`--paths` (`-p`) Flag**: Query and discovery verbs support `--paths` to emit bare repo-relative file paths on `stdout`, one per line, with no column headers, ANSI formatting, or summary boilerplate. Passing `aw find --limit <N>` bounds every row-printing surface to the first `N` matches: the `--agent` stream reports counts in its `summary`, the human listing prints an omitted notice and continuation, and `--paths` keeps stdout pure and reports the notice on stderr; `--json` remains the full unbounded dictionary.
- **`--agent` Mode for Discovery**: When `--agent` is passed to `aw find`, it emits a canonical `aw.agent/v1` stream: one `item` record per match followed by a terminal `summary` record. This allows token-bounded queries via `--limit` and field projection via `--fields`. While full unconstrained listings cost more than bare paths (measured on this repository at 1329 plans: 158031 bytes for bare paths versus 239238 bytes for path-only items (1.51x) or 329319 bytes for five-field records (2.08x)), bounded queries dramatically reduce token consumption (for example, `--limit 20` requires only 4809 bytes, or 3.0 percent of the bare full listing). Callers requiring bare paths use `--paths`, while callers requiring the full unstreamed dictionary use explicit `--json`.
- **Exit Classification**: If one or more matching paths are found, the command exits `0`. If an empty result set occurs, the exit code follows the Section 11.1 standing-question discriminator (governed by spec `76hik-sih74` Sections 2.3 and 2.4a, with `aw runs`, `aw attention`, and `aw find` conforming): listing an empty unfiltered set or asking a standing vocabulary question exits `0`, while a specific selector asserting a named artifact that matches zero paths is treated as an unresolved selector refusal and exits `2` with `outcome: "cannot-run"`. On `--paths`, a refusal prints diagnostic text to `stderr` while `stdout` remains empty (0 bytes).
- **Clone-Safe Execution-Record Queries on `aw find`**: `aw find` accepts `--changed-path <repo-relative-path>`, `--item-decision <verified|refused|accepted-with-override>`, and `--verifier-verdict <agrees|disagrees|not-checked|unrecognized>` to query the tracked `changed_paths` and `plan_items` SQLite cache tables projected from `op: finalize` events (specification `34yef-mak44` R-11). These queries require zero local `.aw/records/runs/` files and work on shallow clones (`git clone --depth 1`) before `.aw/state/index.db` exists on disk. `--changed-path` normalizes to repository-relative POSIX form (`\` to `/`, stripping leading `./`) and refuses empty, whitespace-only, absolute, Windows-drive, `..`-traversal, or control-character values at exit `2` (`cannot-run`) across human, `--json`, `--agent`, and `--paths` modes. When any execution-record filter is active and no explicit type or `--type` selector is given, `aw find` defaults to `plans` (restricting to non-plan types returns zero matches at exit `0`). Multiple active flags intersect by plan `id6`. Matched items in `--agent` and `--json` (`data.items`) carry `matched_changed_paths` and/or `matched_plan_items` (with `scope_reason` home-path redacted), `--json` `data` also exposes `changed_paths_matches` and `plan_items_matches`, and `--limit` continuation commands preserve all active flags.

## 13. Metadata Reads: `aw show --history`, `aw show --format json`, `aw index rebuild`

These three commands read artifact metadata through the metadata store, a SQLite cache at
`.aw/state/index.db` that is rebuilt from the tracked records. Deleting the cache loses nothing:
the next command rebuilds it.

- **`aw show <selector> --history`**: Prints the metadata history of every record the selector
  names, one row per event in `seq` order from its tracked event log (`.aw/records/meta/<id6>.jsonl`),
  including `create`, `checkpoint`, `transition`, `set`, `unset`, `note`, `rename`, `coverage`,
  `review`, and imported `legacy` events. With `--agent`, it emits one `result` record whose
  `evidence` lists `show-match:<count>`, `<id6>-status:<status>` and `<id6>-events:<count>`. With
  `--json`, the full history is under `data.records[].history`.
- **`aw show <selector> --format json`**: Prints the record's metadata state as JSON (status, path,
  Set, order, every registry field, `valid` and `defect`) under `data.records[]`. Add `--history` to
  include the events. `--format text`, or no `--format` at all, keeps the existing text view.
  `--format json` cannot be combined with `--agent` (exit 2, conflicting output format flags).
- **Exit codes for `aw show`**: `0` when the records were shown. `2` when the selector names no
  artifact (the Section 11.1 refusal) or when a named record is invalid; the invalid record is
  named with its defect and no stale state is printed.
- **`aw index rebuild`**: Deletes and rebuilds the metadata cache from the tracked event logs
  (`.aw/records/meta/*.jsonl`) and reports the counts of artifacts, walkthroughs, review files,
  events, and valid and invalid records. It writes no tracked file. Exit `0` when every record is
  valid, `1` when at least one record is invalid (each is named in a diagnostic), `2` when the cache
  cannot be built.
- **`aw index plans`, `aw index research`, `aw index prompts`, `aw index all`**: Aliases of
  `aw index rebuild`. They rebuild the local cache and print one notice; `INDEX` files and `--check`
  index-drift checks are retired (run `aw check <type>` or `aw check meta` to validate records and
  mirrors).

## 14. Short-Description Setter: `aw describe`

`aw describe <selector> (--summary <text> | --clear) [--apply]` previews, sets, or clears the
`short_description` field on any single existing record across the seven metadata-store trees
(`plans`, `specs`, `backlog`, `releases`, `research`, `prompts`, `walkthroughs`), including terminal
records, without changing record status.

- **Synopsis and flags**:
  - `<selector>`: path, `id6`, filename stem, or unique filename fragment resolved across the seven
    metadata-store trees (`reviews`, `comms`, and `other` excluded; global selector precedence
    `path` > `id6` > `setid` > `status` > `stem` > `substring`, requiring exactly one match at the
    winning tier).
  - `--summary <text>` or `--clear` (mutually exclusive, one required): set a non-empty single-line
    description (at most 300 characters, no newlines or control characters, leak-clean) or remove
    the field.
  - `--apply`: append a `set` or `unset` event for `short_description` to
    `.aw/records/meta/<id6>.jsonl` (default is dry-run preview with zero disk writes).
- **Preview and apply output**:
  - Preview (default): exits `0` with `status: "preview"`, `applied: false`, `changes` marking
    `applied: false`, and a `next_actions` entry carrying `--apply`. Under `--agent`, emits an
    `aw.agent/v1` `result` record with `"outcome": "preview"` and `"applied": false`.
  - Apply (`--apply`): exits `0` with `status: "clean"`, `applied: true`, and `changes` marking
    `applied: true`. Under `--agent`, emits an `aw.agent/v1` `result` record with
    `"outcome": "clean"` and `"applied": true`.
  - `--json` emits the full `CommandResult` dictionary with `status`, `exit_code`, `changes`,
    `next_actions`, and `data`.
- **Exit 2 refusal cases**:
  - Missing `<selector>`, missing `--summary`/`--clear`, or passing both `--summary` and `--clear`.
  - Zero matches or multiple matches at the winning selector precedence tier.
  - Empty, whitespace-only, >300-character, newline-containing, control-character-containing,
    leak-flagged, or prompt-delimiter-breaking (`-->` or `|` on a prompt) `--summary` values.
  - Emits `status: "cannot-run"` (`kind: "error"`, `outcome: "cannot-run"`, `exit: 2`) under
    `--agent` and `--json`, and writes diagnostics to `stderr` (leaving `stdout` empty) in human
    mode, with zero disk writes.
- **Creation-time `--summary <text>` on creating commands**:
  - Alongside `aw describe`, the record-creating commands accept `--summary <text>` to set
    `short_description` at creation: `aw ipd scaffold --summary`, `aw prompts new --summary`,
    `aw specs new --summary`, `aw research new --summary`, `aw research new-comparison --summary`,
    and `aw adopt --summary` (optional), as well as `aw backlog new --summary` and
    `aw releases new --summary` (required).
  - Optional `--summary` inputs are validated before ID minting or disk writes against the same
    single-line, <=300-character, control-character, and leak-sanitizer rules (plus `-->` and `|`
    refusal on `aw prompts new`), exiting `2` on invalid input and omitting `short_description` when
    omitted or whitespace-only.

## 15. Metadata Drift Check, Repair, and Review Events: `aw check meta`, `aw meta repair`, and `aw meta log-review`

These three commands verify and repair artifact metadata mirrors through the metadata store
(`artifact_meta`, backed by `.aw/state/index.db`) and append review events to a reviewed
artifact's metadata log.

- **`aw check meta`**: Checks every spec `45xew-rij49` Section 4.6 metadata mirror and drift rule over
  `artifact_meta.query`: in-file `id` and `status` mirrors, filename facets (`Set`, order `NN`,
  `id6`, date, and D177 `ace`/`model` attribution), research filename facets, disposition directory
  alignment, logged `path` alignment, review round headings against cached review rows, and orphan
  or invalid logs and records. For finalized `executed` plans carrying an `op: finalize` event
  (specification `34yef-mak44` R-08; carrying `changed_paths`, `items`, and `turns` projected into
  the rebuildable `changed_paths` and `plan_items` SQLite cache tables, with
  `ipd_lifecycle.retire_orchestrator` rollup retirements exempt and `executed_transition_gate`
  enforcing commit-time finalize evidence), `aw check meta` also runs the
  `evidence-changed-after-finalize` check. It recomputes LF-normalized `Observed evidence` SHA-256
  digests and `E-*`/`V-*` item sets from the plan body and reports any post-finalize edit, addition,
  deletion, or duplicate as `evidence-changed-after-finalize` without rewriting the plan body. When
  `evidence-changed-after-finalize` is the only finding class (no repairable mirror or log drift),
  `aw check meta` omits `aw meta repair <id6>` from `next_actions`.
  - **Reserved `check` target**: `meta` is a reserved word on `aw check <type>`, dispatched before
    standard artifact-type validation.
  - **Output modes**: Under `--agent`, emits streaming `aw.agent/v1` `item` records carrying
    `location`, `rule`, `detail`, and `severity`, terminated by a `summary` record carrying `total`,
    `emitted`, `omitted`, `complete`, `checked`, `counts_by_rule`, and `not_applicable` (honoring
    `--limit` and `--fields`). Under `--json`, emits the `CommandResult` dictionary with
    `data.counts_by_rule` and `data.not_applicable`. Human mode lists each finding, any
    not-applicable rows, per-rule counts, and a summary line.
  - **Exit codes**: `0` when zero findings occur, `1` when one or more drift findings or invalid
    records occur, `2` when the command cannot run (for example outside an `aw` project or when the
    metadata cache cannot be queried).
- **`aw meta repair <id6> [--apply] [--confirm]`**: Previews or applies metadata repairs for one
  artifact identified by its 6-character base36 `id6`, delegating mutations to
  `artifact_meta.repair`.
  - **Preview and apply**: Runs in dry-run preview mode by default (`status: "preview"`,
    `applied: false`, exit `0`, zero disk writes). Passing `--apply` performs deterministic mirror,
    pending-move, and operation-journal repairs without appending a new log event (the event log
    remains byte-identical, and repeating `--apply` is idempotent and reports `nothing to repair`).
  - **Diverged-tail safety**: When a metadata log contains duplicate `seq` numbers (a diverged
    tail), preview lists every resulting field change and tail note; `--apply` without `--confirm`
    refuses at exit `2` (`diverged-tail-confirm-required`, no files modified) and requires
    `--apply --confirm` to resequence the tail.
  - **Exit codes**: `0` on clean preview, applied repair, or no-op; `2` (`cannot-run`) on invalid
    `id6`, missing project records root, unknown artifact, corrupt log or journal, missing recovery
    source, unreconcilable diverged tail, or diverged tail without `--confirm`.
- **`aw meta log-review <subject-id6> --round <n> --kind gate|refinement --verdict <verdict>`**:
  Appends one schema-2 `op: review` event to the reviewed plan's or spec's metadata log
  (`.aw/records/meta/<subject-id6>.jsonl`). `/aw-plan-review` and `/aw-spec-review` call it for each
  review round. It replaces the removed top-level plural review-record command.
  - **Required flags**: `--round` (the round number, matching the review file's `## Round <n>`
    heading), `--kind` (`gate` decides readiness, `refinement` improves the artifact without
    readiness), and `--verdict` (from the vocabulary of its `--kind`).
  - **Optional flags**: `--readiness` (gate reviews of plans only: `go`, `go-pending-approval`, or
    `no-go`), `--review-depth` (`simple`, `standard`, `complex`, or `orchestrator`), `--reviewer`,
    `--review-ref` (the review file's stable ref when the subject has more than one review file),
    `--findings-summary`, and `--dir` (repo root, default the current directory).
  - **Immediate write**: Writes one appended event at once. There is no preview flag. Before the
    metadata cutover it refuses and names `aw migrate metadata`. It refuses `--readiness` on a
    refinement round or on a spec subject, a verdict outside its kind's vocabulary, and a round
    already recorded for the same review file.
  - **Output modes**: Under `--agent`, emits `aw.agent/v1` JSONL; under `--json`, emits the
    `CommandResult` dictionary. Human mode prints one summary line.
  - **Exit codes**: `0` when the event is recorded, `2` (`cannot-run`) when the command refuses or
    cannot run (nothing is written).

## 16. Artifact Selector Flags

Artifact-selecting commands share one include/exclude filter surface defined in
`agent_workflows/selectors.py` (`add_selector_args`, `parse_selector_namespace`, and
`filter_records`, spec `12com-duv52` Section 1). Every flag is repeatable and accepts comma-separated
values.

### 16.1 Uniform Flag Matrix

| Dimension | Include (canonical) | Include aliases | Exclude (canonical) | Exclude aliases (hidden in `--help`) |
| --- | --- | --- | --- | --- |
| Type / tree | `-t`, `--type`, `--tree` | none | `-T`, `--not-type` | `--type-not` |
| Status / attention class | `-s`, `--status` | none | `-S`, `--not-status` | `--status-not` |
| Priority | `-p`, `--priority` | none | `-P`, `--not-priority` | `--priority-not` |
| Readiness | `-r`, `--readiness` | none | `-R`, `--not-readiness` | `--readiness-not` |
| Set ID | `--set-id`, `--sid` | `--set` (non-authoring commands), `-sid` (hidden) | `--not-set-id`, `--nsid` | `--set-id-not`, `-nsid` |
| Filename date (`YYYYMMDD`) | `-d`, `--date` | none | `-D`, `--not-date` | `--date-not` |
| Modified time | `--modified-time`, `--mtime` | `-mtime` (hidden) | `--not-modified-time`, `--not-mtime` | `--mtime-not`, `-nmtime` |
| Created time | `--created-time`, `--ctime` | `-ctime` (hidden) | `--not-created-time`, `--not-ctime` | `--ctime-not`, `-nctime` |

In `aw attention` (canonical `aw next`, aliases `aw att` and `aw todo`), `-s`/`--status` and `-S`/`--not-status`/`--status-not` validate every token fail-closed against the native statuses and attention classes of the selected tracked trees (`-t`/`-T`). An unrecognized token exits `2`, quotes the invalid token, suggests a close match when one exists, and lists the valid statuses for the selected trees. On `plans`, `-s approved` matches both human `approved` plans and automated `auto-approved` plans (`ipd_schema.READY_TO_EXECUTE`).

### 16.2 Date and Timestamp Expression Grammar

Filename-date filters (`-d`/`--date`, `-D`/`--not-date`) match the leading `YYYYMMDD` date in an
artifact filename. Timestamp filters (`--modified-time`/`--mtime`, `--created-time`/`--ctime`, and
their negations) match durable git history timestamps (following renames in a single batched git
pass) with filesystem `stat()` fallback for uncommitted, untracked, or non-git files. `aw att
--order-by mtime` and `--order-by ctime` use the same timestamp helper.

Accepted expression forms:

| Form | Example | Applies to | Meaning |
| --- | --- | --- | --- |
| Exact date | `20261122` or `2026-11-22` | date, mtime, ctime | Single calendar day |
| Year or month prefix | `2026` or `202611` | date, mtime, ctime | Entire calendar year or month |
| Closed range | `20261101..20261130` | date, mtime, ctime | Inclusive calendar-day range |
| Open range | `20261101..` or `..20261101` | date, mtime, ctime | From start date onward, or up to end date |
| Comparator | `>=20261101`, `<=20261130`, `>20261101`, `<20261130` | date, mtime, ctime | Calendar-day bound (quote `<` and `>` in shells) |
| Relative window | `7d`, `24h`, `30m` | mtime, ctime only | Last `N` days (`d`), hours (`h`), or minutes (`m`; `m` always means minutes) |

An invalid expression or a relative window passed to `--date` exits `2` and names the offending
token verbatim.

### 16.3 Evaluation Semantics

- Filters combine with logical **AND** across dimensions and logical **OR** within one dimension.
- Any matching exclusion removes the artifact even if an include filter also matched it.
- On `plans` records, human `approved` (explicit human sign-off) and automated `auto-approved` (gate-satisfied automatic approval without human sign-off) are distinct native statuses that both belong to `ipd_schema.READY_TO_EXECUTE`:
  - `-s approved` matches both `approved` and `auto-approved` plans so operators selecting runnable plans do not drop `auto-approved` prerequisites.
  - `-s auto-approved` matches only `auto-approved` plans.
  - `-s approved -S auto-approved` matches strictly human `approved` plans.
  - `-S approved` excludes both `approved` and `auto-approved` plans symmetrically.
  - Non-plan trees (such as `specs`) are unchanged and match `approved` only.
- In `aw attention`, unrecognized `-s`/`-S` tokens fail closed with exit code `2` (writing an error to `stderr` with empty `stdout` in human and list modes, or a `cannot-run` record in `--agent`/`--json` mode) instead of silently returning empty or unfiltered output.
- For filename-date, modified-time, and created-time filters, an artifact that lacks a value on
  that dimension does not match an include filter and is not excluded by an exclude filter.
- When no selector flag is supplied, `filter_records` performs no extra metadata reads and no git
  timestamp pass.

### 16.4 Command Coverage, Exceptions, Renamed Flags, and Exemptions

Commands carrying the selector flags: `aw att`/`next`, `aw find`, `aw search`, `aw partition`,
`aw show` (bare `<selector>` plus `aw show artifact`, `aw show stale-reviews`,
`aw show review-decisions`, `aw show graduation`, and `aw show board`), `aw set`, `aw approve`,
`aw group`, `aw rename`, `aw archive`, `aw index`, `aw ipd board`, `aw oc run`/`review`,
`aw agy run`/`review`, and the verb-first runner commands (`aw review`/`rev`, `aw exec`,
`aw plan`/`grad`/`graduate`, `aw validate`).

Unified read-only `aw show` views:

- `aw show stale-reviews [--diff]`: plans with stale reviews (accepts normalized selector flags
  except `-t`/`-T`).
- `aw show review-decisions [<selector>] [--irreversible]`: self-resolved reviewer decisions across
  all rounds (accepts normalized selector flags).
- `aw show graduation <id6> [--kind backlog|spec]`: linked plans and specs for a source (accepts
  normalized selector flags).
- `aw show board`: IPD readiness board (accepts normalized selector flags except `-t`/`-T`).
- `aw show history <id6> [--format json]`: durable git-tracked workflow and metadata history,
  matching `aw show <id6> --history` (the retired machine-local sidecar stays on
  `aw record-history <id6>`).
- `aw show runs [targets...]`: run viewer summary, carrying the exempt `aw runs` viewer flags
  (`-s`/`--short`, `-S`/`--summary-only`, `--failed`, `--last`, `--status`, `--set`).
- `aw show artifact <selector>`: collision escape hatch that resolves `<selector>` strictly as an
  artifact selector even when it matches a reserved view name. Bare `aw show <id6|setid|status>`
  continues to resolve all non-reserved tokens.

Per-command exceptions:

- `aw next` / `aw attention` (and aliases `aw att`, `aw todo`): accept repeatable or
  comma-separated plan-role filters `--kind` (alias `--plan-role`) and `--not-kind` (alias
  `--not-plan-role`). Valid values are `child` and `orchestrator`. `--kind` keeps only plans
  matching the requested role and excludes non-plan trees. `--not-kind` excludes plans matching
  the requested role and keeps all other plans and non-plan items. Unrecognized or empty values
  fail closed with exit code 2 (`cannot-run` in `--agent` and `--json` modes; diagnostic stderr
  and empty stdout in human and list modes). The attention JSON payload uses `schema_version` 9
  (preserving `mapping_version` 1, `plan_role` from schema version 7, and `gate_discharged` from
  schema version 8).
- **Attention class `ready` versus plan review readiness (`aw attention --details`)**:
  The cross-tree attention class (`mapping_version` 1) depends only on artifact tree and native
  status. A `reviewed` plan therefore maps to `ready` even when its review readiness is `no-go`.
  Class `ready` means an operator can act on the artifact now; it is not execution authorization.
  Plan review readiness (`go`, `go-pending-approval`, `no-go`) is separate and records whether a
  review cleared the plan. To inspect why a visible `no-go` plan needs attention without mutating
  records, pass `--details` (or `--desc` / `-desc`):
  - **Human table and Markdown board** (including `## release-blockers` rows): appends bounded,
    Markdown-escaped `review-verdict`, `review-condition`, `review-refusal`, `review-stale`, and
    `review-inspect` lines beneath each visible `no-go` plan.
  - **JSON (`--format json --details` and `--json --details`)**: adds `review_context` to each
    item (`null` for non-applicable items; a `version: 1` object with `verdict`, the three
    ordered `conditions` carrying `code`, `state` in `holding | clear | unknown | disabled`, and
    `reason`, `refusals`, `stale_reasons`, and `inspection_command` for `no-go` plans). Without
    `--details`, `review_context` is omitted.
  - **Agent (`--agent --details` and `--agent --verbose --details`)**: compact mode emits a scalar
    `review-context-plans:<N>` `Evidence` count and sets `next` to
    `aw attention --agent --verbose --details` when applicable plans exist (without overriding an
    existing error `next` or inventing diagnostics). Verbose mode emits structured per-plan
    `{"id": <id>, "review_context": <obj>}` `Evidence` items.
  - **Read-only inspection and next step**: for a non-terminal `no-go` plan with an id,
    `inspection_command` points to `aw ipd recheck-readiness <id6>` (read-only dry run; `null`
    when no id exists or a terminal-disposition refusal applies). When the newest verdict is
    negative (for example `REJECT - NEEDS REPLAN`), revise or replace the plan and run a new
    review rather than applying a recheck as a substitute for review.
- `aw partition`: keeps its single-tree `-t`/`--type`/`--tree` option and offers no `-T` /
  `--not-type` because one partition run schedules one tree.
- `aw ipd board`, `aw show board`, and `aw show stale-reviews`: span plans only and offer no
  `-t`/`--type`/`--tree` or `-T`/`--not-type`.
- `aw show runs`: keeps the exempt `aw runs` viewer flags (`-s`, `-S`, `--status`, `--set`)
  isolated from artifact selector flags; passing `--history`, `--format`, or artifact selector flags
  before `runs` exits 2.
- `aw oc run`/`review` and `aw agy run`/`review`: accept every selector dimension except type,
  keeping the runner's own repeatable `--type` (`ipd`, `spec`, `backlog`, `prompt`, `research`,
  `release`, `walkthrough`, spec `76hik-sih74` Section 2.1) and offering no `-t`, `--tree`, `-T`, or
  `--not-type`. Selector flags narrow the expanded queue selection; `--with-dependencies` may still
  add prerequisites outside the filter. Active filters freeze into `state.json` under
  `options.selector_filter` and are refused on `resume`.
- `aw index`: accepts selector flags and ignores them with an informational notice directing the
  user to `aw find`.

Renamed flags that previously collided with selector short or date flags:

- `aw att` / `aw next`: `-d` moved to `--details` / `--desc` (hidden alias `-desc`).
- `aw find`: `-p` moved to `--paths`.
- `aw search`: `-p` moved to `--paths` and `-S` moved to `--short`.
- `aw specs set` / `aw spec set`: write-override `--date` renamed to `--history-date` (also added
  to top-level `aw set`; both refuse under `metadata_schema: 2`).
- `aw group` and `aw rename`: mutation filename-date flag `--date` renamed to `--new-date`.

Exempt non-artifact operational commands (keep their existing short flags):

- `aw runs` (`-s` for `--short`, `-S` for `--summary-only`).
- `aw runners` (`-t` for `--tree`).
- `pwatch` (`-r`, `-R`, `-d`).

---

## 17. Verb-First Top-Level Commands and Host-Neutral Runner Routing

Five verb-first top-level commands provide natural daily entry points over the normalized
selector layer and per-state runner profile router:

- `aw review` (alias `aw rev`): dispatches AI review (`--action review`) using the `review`
  state binding (`aw profile set-state review <profile>`). With no positional selector, sweeps
  every plan whose next legal action is review (`reviews`), preserving re-review confirmation
  guards (`--yes` or interactive confirmation).
- `aw exec`: dispatches AI execution (`--action execute`) using the `execute` state binding
  (`aw profile set-state execute <profile>`). Accepts approved IPDs and their Set orchestrators,
  refuses `draft`, `to-review`, and non-IPD items with exit 2, and requires an explicit selector
  rather than synthesizing `all`.
- `aw plan` (aliases `aw grad`, `aw graduate`): dispatches graduation and planning
  (`--action plan`) using the `graduate` state binding (`aw profile set-state graduate <profile>`).
  Requires an explicit open backlog or approved spec selector.
- `aw validate`: dispatches standalone AI post-execution verification (`--action validate`,
  running `/aw-verify-execution` on already-executed plans) using the `validate` state binding
  (`aw profile set-state validate <profile>`). Accepts executed IPD selectors and normalized
  selector narrowing (such as `-s executed` on a mixed Set), and refuses bare calls, status
  selectors (`all`, `reviews`), and non-executed or non-IPD items with exit 2 before creating a
  run directory under `.aw/records/runs/`. Fast deterministic local checks remain on `aw check`
  and `aw doctor`.
- `aw approve`: approves or re-affirms plans and specs via `status_set.py` (accepting positional
  targets or selector flags such as `aw approve -s reviewed --sid <set>`). On an interactive
  terminal (not `--agent` or `--json`), human attestation (`--by-human`) is applied automatically
  while preserving plan readiness, bulk-stale (`--accept-stale`), and unreviewed-plan
  (`--allow-unreviewed`) guards. Non-interactive, `--agent`, and `--json` callers must supply
  both `--by-human` and a non-empty `--message` and are refused with exit 2 otherwise. Bare
  `aw approve` and non-plan/non-spec targets (such as backlog items) exit 2 without writing.

Router and profile parity:

- `aw review`, `aw exec`, `aw plan`, and `aw validate` peel only router-owned
  `--host <oc|agy|kiro|codex>` and `--as <profile>` tokens before calling
  `run_dispatch.dispatch_for_state` (precedence:
  `--as` > `--host` > `AW_HOST` > per-state binding > `default_runner` > single-host `PATH`
  detection). All other tokens (selectors, `--model`, `--variant`, `--effort`, `--full-auto`,
  `--yes`, `--prepare-only`) are forwarded verbatim to the resolved host driver, and leading
  `-h`/`--help` prints route help at exit 0 without requiring `default_runner`.
- `aw profile` manages named profiles, per-runner defaults, `default_runner`, and per-state
  bindings (`graduate`/`plan`, `review`, `execute`, `validate`) host-neutrally across OpenCode
  (`oc`) and Antigravity (`agy`).
- Antigravity (`aw agy run as <profile> ...`, `aw run as <agy-profile> ...`, and verb-first
  routes resolving to `agy`) supports positional `as <profile>` natively in
  `agent_workflows/runners/agy.py`,
  resolving both `model` and `validate` through `runner_profiles.resolve` (with CLI `--model`
  taking precedence over profile models) and delegating through `run_dispatch._dispatch_agy`
  without duplicating flag resolution.
- Lower-level commands (`aw run`, `aw oc`, `aw agy`, `aw set`) remain intact and unbroken.
- The former top-level plural review-record command has been removed (backlog `28jiz-mif11`). The
  review-event writer it hosted now lives at `aw meta log-review`, so singular `aw review` is the only
  top-level review command.

---

## 18. Lifecycle Automation Policy Overrides, Refusals, and Diagnostics

Specification `96neb-muh63` governs automated lifecycle transitions through one shared predicate
(`agent_workflows/lifecycle_policy.py::evaluate_transition`) consulted by every status setter,
`aw ipd finalize`, orchestrator rollup retirement, `aw check`, and automated runner transition.

### 18.1 Directional CLI Override Flags

All seven lifecycle transition parsers register repeatable `--policy-allow KEY` and
`--policy-deny KEY`:

- `aw set`
- `aw approve`
- `aw ipd set`
- `aw specs set` (and alias `aw spec set`)
- `aw backlog set`
- `aw prompts set`
- `aw ipd finalize`

Each `KEY` must be a canonical transition pair key (`<type>:<old>-><new>` or `<type>:*->target`,
such as `ipd:reviewed->auto-approved` or `backlog:*->done`) or a `96neb-muh63` Section 4.1 POLICY
condition ID (`C-1`, `C-2`, `C-3`, `C-5`, `C-6`, `C-7`). Zero Section 4.1 INVARIANT keys
(`C-4`, `C-5-DEMAND`, `C-6-DONE`, `C-8`, `C-9`, `C-10`) are expressible on the CLI; passing an
invariant key or a malformed token is refused with `invalid-override`.

- **`--policy-allow KEY` (loosening):** Opens a `policy-closed` transition rule or policy condition
  for that single call. It cannot open a `contract-closed` transition or an invariant. When (and
  only when) a `--policy-allow` token actually opens a closed rule, it is recorded in the
  artifact's metadata log (`.aw/records/meta/<id6>.jsonl`, inspected via `aw show <id6> --history`):
  folded into the `actor` string (`, --policy-allow <KEY>`), noted in the transition message
  (`[lifecycle policy override: --policy-allow <KEY>]`), and recorded as `"policy-allow"` in the
  transition event's `overrides` (`event_overrides`) list. An inconsequential `--policy-allow` flag
  that opened nothing is never recorded in history.
- **`--policy-deny KEY` (tightening):** Refuses matching transitions or policy conditions for any
  caller (human or automated). When `--policy-deny` and `--policy-allow` both name the same rule,
  tightening (`--policy-deny`) wins. Tightening overrides are never recorded in artifact history.
  Suggested retry commands emitted by `status_set` preserve both `--policy-deny` and
  `--policy-allow` tokens so retrying a command never silently loosens a caller's posture.

### 18.2 Refusal Categories and Wording

When `evaluate_transition` returns `REFUSE`, lifecycle commands exit `1` without mutating the
artifact and format the refusal with the closure kind first
(`lifecycle policy refused (<closure_kind>): <reason>`):

- **`contract-closed`:** An automated actor attempted one of the two contract-closed wildcard
  transitions (`ipd:*->approved`, `spec:*->approved`), or `--policy-allow`
  named a contract-closed transition. No configuration setting and no CLI override can open it.
  For `ipd:*->approved`, the refusal notes the honest automated sibling route
  (`ipd:<old>->auto-approved`).
- **`policy-closed`:** The transition or condition is closed by `.aw/config/project.json`
  `lifecycle_automation_policy`, a default-closed rule, a POLICY condition (`C-1`, `C-2`, `C-3`,
  `C-5`, `C-6`, `C-7`), or a `--policy-deny` override. When closed by policy rather than
  `--policy-deny`, the refusal includes the actionable remedy
  `To open it for this call, pass --policy-allow <KEY> (recorded in history).`
- **`config-error`:** `.aw/config/project.json` exists and is unreadable or invalid JSON, or
  `lifecycle_automation_policy` contains an unknown subkey (only `"transitions"` and `"conditions"`
  are allowed), a malformed or illegal transition key, an invalid action outside `"allow"`/`"deny"`,
  an `"allow"` entry for a contract-closed transition, an unknown condition ID, or any Section 4.1
  INVARIANT key. Every policy-governed transition fails closed and lists each offending location
  and error message until the configuration is fixed.
- **`invariant`:** A Section 4.1 invariant or Section 5.4/8.3 distinguishability rule refused the
  transition (for example an invalid `C-9` actor, an automated caller passing `--by-human`, writing
  the human `Approval:` field, or supplying a bare human-looking actor string, an unfixed review
  finding at or above `review_findings_gate.block_at` under the `C-3` floor, or a `C-6`
  `Blocks-Release` `->done` refusal). No policy setting or override reaches these refusals.
- **`invalid-override`:** A `--policy-allow` or `--policy-deny` token was malformed, unknown, or
  named a Section 4.1 invariant.

### 18.3 `aw check` Diagnostics and Automated Distinguishability

- **`check.lifecycle-policy-config-invalid` (`error` severity):** Registered in
  `check_engine.RULE_REGISTRY` at `error` severity (exiting `1` on findings). `aw check` delegates
  to `config.read_lifecycle_automation_policy` (the same reader every setter consults) and emits
  one diagnostic per configuration error with location `<source>: <location>` and detail
  `<code>: <message>`. An absent `project.json` file, a file without `lifecycle_automation_policy`,
  or a valid configuration emits zero findings.
- **`check.lifecycle-policy-closed` (`error` severity):** Emitted when a warned `Blocks-Release`
  transition (`->parked` or priority demotion) is closed by the `C-6` policy condition.
- **Automated distinguishability (`96neb-muh63` Sections 5.4 and 8.3):** Every automated advance
  remains distinguishable from a human action across every lifecycle verb, and no policy setting or
  override relaxes this rule:
  1. Automated IPD approval clears use the sibling `auto-approved` status (never human `approved`,
     and never carrying the human `Approval:` attestation).
  2. Every automated transition records a non-empty, parenthesis-free automated `actor` string in
     `.aw/records/meta/<id6>.jsonl` (never `--by-human`, and never a bare human-looking actor).
  3. Every effective `--policy-allow` override is recorded in the metadata log `actor` string,
     transition message, and `overrides` (`event_overrides`) list so every loosening relaxation is
     auditable via `aw show <id6> --history`.

---

## 19. Tracked Turn Query (`aw runs turns`) and Crash Import (`aw runs import-turns`) Contracts

Specification `11dih-koc76` adds two `aw runs` subcommands (`agent_workflows/turn_cli.py`) that
both conform strictly to the three-state `(0, 1, 2)` exit contract and emit `aw.agent/v1` records
under `--agent` (honoring `--fields`) and structured JSON objects under `--json`.

### 19.1 `aw runs turns` (clone-safe tracked turn and per-item queries)

- **Exit contract `(0, 1, 2)`:**
  - `0`: query succeeded (including zero matching tracked turns).
  - `1`: refused because a required offline exchange rate is missing, currency configuration in
    `.aw/config/` is malformed, or matching rows contain mixed currencies without `--currency`.
  - `2`: usage error (unknown `--role`, invalid `--item-kind`, malformed `--currency` outside
    3-letter uppercase ISO 4217, or conflicting output flags).
- **Structured `--agent` (`aw.agent/v1`) shape:**
  - Exit `0`: single `kind: "result"` record with `cmd: "runs turns"`, `outcome: "ok"`, `exit: 0`,
    `verified: true`, `complete: true`, `next: null`, `filters` (`{id6, role, item_kind, currency}`),
    `turn_summary` (`{count, tokens, wall_seconds, cost}`), `item_summary`
    (`{count, tokens, wall_seconds, cost, attribution: "self-reported"}`), `turns` (each row
    tagged `source: "tracked"` and `display_cost`), and `turn_items` (each row tagged
    `source: "tracked"`, `attribution: "self-reported"`, and `display_cost`).
  - Exit `1`: `kind: "result"`, `cmd: "runs turns"`, `outcome: "fail"`, `exit: 1`,
    `verified: false`, `complete: false`, `error`, and `next`.
  - Exit `2`: `kind: "error"`, `cmd: "runs turns"`, `outcome: "cannot-run"`, `exit: 2`,
    `verified: false`, `complete: false`, `error`, and `next`.
- **Structured `--json` shape:**
  - Exit `0`: `{"cmd": "runs turns", "ok": true, "exit": 0, "filters": ..., "turn_summary": ..., "item_summary": ..., "turns": [...], "turn_items": [...]}`.
  - Exit `1` or `2`: `{"cmd": "runs turns", "ok": false, "exit": 1|2, "error": ..., "next": ...}`.
- **`self-reported` and `converted` labels:**
  - Every per-item summary (`item_summary.attribution`) and every per-item row
    (`turn_items[].attribution`) carries `"self-reported"`, and human output labels every per-item
    metric and row `[self-reported]`.
  - Every non-null cost object (`display_cost`, `cost.total`, `cost.median`) carries exact
    canonical base-10 decimal `amount`, ISO 4217 `currency`, and boolean `converted`. When
    converted offline via `--currency <ISO4217>`, `converted` is `true` and the object includes
    `rate`, `source`, `date` (for single-rate conversion), and `rates_applied`; human output labels
    each converted value `[converted: rate=... source=... date=...]`.

### 19.2 `aw runs import-turns <run-id>` (idempotent crash-recovery importer)

- **Exit contract `(0, 1, 2)`:**
  - `0`: missing turns imported, all turns already present (idempotent repeat), `--dry-run`
    preview completed with zero writes, or untracked `adhoc-prompt` run skipped cleanly.
  - `1`: refused because `driver.lock` is held or unprobeable (live run), the run directory is
    missing, ambiguous, or corrupt, or the repository integration lock could not be acquired.
  - `2`: usage error (missing `<run-id>` argument or conflicting output flags).
- **Structured `--agent` (`aw.agent/v1`) shape:**
  - Exit `0`: single `kind: "result"` record with `cmd: "runs import-turns"`, `exit: 0`,
    `verified: true`, `outcome` (`"ok"` with `applied: true, complete: true` on import or
    idempotent no-op; `"preview"` with `applied: false, complete: false` on `--dry-run`;
    `"skipped"` with `applied: false, complete: true` on `adhoc-prompt`), `next`, `run_id`,
    `imported`, `skipped_existing`, `skipped_adhoc`, `targets`, `dry_run`, and optional
    `skipped_reason` or `skipped_missing_log`.
  - Exit `1`: `kind: "result"`, `cmd: "runs import-turns"`, `outcome: "fail"`, `exit: 1`,
    `verified: false`, `complete: false`, `error`, `next`, `run_id`, plus `refused_live: true`
    when refused due to a live or unprobeable `driver.lock`.
  - Exit `2`: `kind: "error"`, `cmd: "runs import-turns"`, `outcome: "cannot-run"`, `exit: 2`,
    `verified: false`, `complete: false`, `error`, `next`.
- **Structured `--json` shape:**
  - Exit `0`: `{"cmd": "runs import-turns", "ok": true, "exit": 0, "outcome": ..., "applied": ..., "run_id": ..., "imported": ..., "skipped_existing": ..., "skipped_adhoc": ..., "targets": [...], "dry_run": ...}`.
  - Exit `1` or `2`: `{"cmd": "runs import-turns", "ok": false, "exit": 1|2, "error": ..., "next": ...}` (including `run_id` and `refused_live: true` on live-run refusal).
