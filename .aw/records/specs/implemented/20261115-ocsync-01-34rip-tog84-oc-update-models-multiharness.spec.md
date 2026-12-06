---
id: 34rip-tog84
status: implemented
---
<!-- aw-managed: metadata lives in .aw/records/meta/34rip-tog84.jsonl; use `aw show 34rip-tog84`; agents read .aw/AGENT_QUICKSTART.md -->
# Spec: Multi-harness model discovery and default selection for `aw oc update-models`

## Scope and Delivery Status

This specification defines multi-harness model discovery, OpenCode v1.x and v2.x provider population, and interactive and flag-driven default-model selection for `aw oc update-models` (alias `aw oc sync-models`).

**Delivery status**: Implemented in `agent_workflows/oc_models.py`, `agent_workflows/cli.py`, `tests/test_oc_models.py`, and `docs/runner-profiles.md` across Set `ocsync`:
- `59tey-sor38` (`ocsync`, Order 01, `executed`): baseline config resolution, OpenAI-compatible LiteLLM pricing sync, atomic writes, and credential-safety guardrails.
- `85zog-vuv83` (`ocsync`, Order 02, `executed`): multi-harness discovery (`agy`, `claude`, `codex`, `kiro`), OpenCode v1/v2 schema reconciliation, and default/small model selection (`a5caca24e`), refined by write-by-default (`68f5f6516`), early `--no-interactive` handling (`7703907c8`), and write-before-prompt interactive list/search/cancel selection (`0103bbdee`).

This specification serves as the authoritative behavioral contract for those shipped capabilities.

## Goals and Non-Goals

### Goals
1. Detect installed external AI agent harnesses (`agy`, `claude`, `codex`, `kiro-cli`/`kiro`) on the host system without failing when any harness is absent or returns unparseable output.
2. Reconcile discovered models into `opencode.json` across both OpenCode v1.x (`provider`) and OpenCode v2.x (`providers`) schemas while preserving existing user-customized provider and model entries.
3. Preserve existing OpenAI-compatible LiteLLM gateway pricing synchronization and credential-safety guarantees from `59tey-sor38`.
4. Display OpenCode's configured default model and small model, support non-interactive updates via `--default-model` and `--small-model`, and offer an interactive terminal selector with list, search, and cancel controls.

### Non-Goals
1. **No automatic plugin installation**: The command never installs npm or OpenCode plugins (such as `opencode-kiro` or `opencode-antigravity-auth`).
2. **No mutation of external harness configurations**: External harness files (`~/.codex/models_cache.json`, `~/.codex/config.toml`, `~/.claude/settings.json`) are strictly read-only inputs.
3. **No JSON with Comments (JSONC) editing**: Writing or comment-preserving round-tripping of `.jsonc` configuration files is out of scope; `.jsonc` files are detected and refused cleanly (exit 2).
4. **No live upstream model-reachability verification**: Flagged `--default-model` and `--small-model` values are validated syntactically (`<provider>/<model>`), not probed against `opencode models` or remote inference endpoints.
5. **No byte-for-byte JSON formatting preservation**: Writes preserve top-level key order and detected indentation width (2 or 4 spaces, falling back to 4), not original whitespace or trailing formatting quirks.

## 0. Terms Used in This Spec

This section is informative. It defines each term and acronym once, and the rest of the spec uses the same term for the same concept.

| Term | Meaning |
|---|---|
| harness | An external AI agent Command-Line Interface (CLI) installed on the host system: `agy` (Google Antigravity), `claude` (Anthropic Claude Code), `codex` (OpenAI Codex), or `kiro-cli` / `kiro` (Kiro). |
| provider | A model service declaration inside OpenCode's configuration file under `provider` (OpenCode v1.x) or `providers` (OpenCode v2.x). |
| OpenCode config | The JavaScript Object Notation (JSON) configuration file that OpenCode loads (`opencode.json`), located by OpenCode precedence rules (`--config`, `$OPENCODE_CONFIG`, `$OPENCODE_CONFIG_DIR`, `$XDG_CONFIG_HOME/opencode`, `~/.config/opencode`). |
| default model | The top-level `model` key in `opencode.json` designating the active primary model (`<provider>/<model>`) for OpenCode turns. |
| small model | The top-level `small_model` key (reading legacy `smallModel` for display) in `opencode.json` designating the secondary model for low-complexity turns. |
| selectable catalog | The sorted, deduplicated list of `<provider>/<model>` entries collected from the reconciled `opencode.json` provider blocks for interactive selection (`_collect_selectable_models`). |
| model sync | The process of reconciling harness-discovered model entries and refreshing LiteLLM gateway `cost` blocks in `opencode.json`. |
| ACP | Agent Client Protocol, used by the `opencode-kiro` OpenCode plugin to expose Kiro models inside OpenCode. |
| TTY | Interactive terminal (teletype) attached to standard input/output, detected via `agent_workflows.term.is_interactive()`. |
| HTTPS | Hypertext Transfer Protocol Secure, required by default before sending bearer API keys to gateway pricing endpoints. |
| JSONC | JavaScript Object Notation with Comments (`.jsonc`), classified as unsupported-for-write so user comments are never silently destroyed. |

## 1. Problem and Objective

`aw oc update-models` originally supported only OpenAI-compatible gateways that expose LiteLLM proxy admin pricing endpoints (`/model/info` and `/model_group/info`). On hosts where other AI agent harnesses (`agy`, `claude`, `codex`, `kiro`) are installed, the command ignored those harnesses, omitted models exposed through them, and offered no way to inspect or update OpenCode's configured `model` and `small_model` entries.

This specification defines the multi-harness discovery, schema-aware reconciliation, and default-selection workflow in `aw oc update-models` so a single command keeps `opencode.json` synchronized across both local harnesses and LiteLLM pricing gateways while remaining safe, idempotent, and scriptable.

## 2. Architecture and Data Flow

The flowchart below shows the exact execution sequence of `aw oc update-models` (`agent_workflows/oc_models.py:run`):

```mermaid
flowchart TD
    Start["Start aw oc update-models"] --> ResolveConfig["Resolve opencode.json path"]
    ResolveConfig --> CheckFound{"Config found and writable?"}
    CheckFound -- No --> RefuseExit2["Report missing or preview-only and exit 2"]
    CheckFound -- Yes --> ProbeHarnesses["Probe installed harnesses (agy, claude, codex, kiro)"]
    ProbeHarnesses --> Reconcile["Reconcile harness models into v1 provider or v2 providers"]
    Reconcile --> SyncGateways["Sync OpenAI-compatible LiteLLM gateway pricing"]
    SyncGateways --> ValidateFlags["Validate and apply --default-model and --small-model syntax"]
    ValidateFlags --> CheckFlagErr{"Flag syntax valid?"}
    CheckFlagErr -- No --> RefuseFlag["Report invalid model format and exit 2"]
    CheckFlagErr -- Yes --> CheckAgent{"--agent or --json mode?"}
    CheckAgent -- Yes --> EmitAgent["Write unless --dry-run or clean, emit CommandResult, exit 0"]
    CheckAgent -- No --> PrintSummary["Print harnesses, pricing diffs, and harness additions"]
    PrintSummary --> WriteInitial{"Changes present and not --dry-run?"}
    WriteInitial -- Yes --> AtomicWrite1["Atomic write opencode.json with optional .bak"]
    WriteInitial -- No --> ShowDefaults["Display default model and small model"]
    AtomicWrite1 --> ShowDefaults
    ShowDefaults --> CheckInteractive{"Interactive TTY, not --no-interactive, no --default-model?"}
    CheckInteractive -- No --> CheckDryNote{"--dry-run with pending changes?"}
    CheckInteractive -- Yes --> PromptDefaults["Prompt default model, then small model, from config catalog"]
    PromptDefaults --> WriteInteractive{"Interactive change and not --dry-run?"}
    WriteInteractive -- Yes --> AtomicWrite2["Atomic write updated defaults without duplicate .bak"]
    WriteInteractive -- No --> CheckDryNote
    AtomicWrite2 --> CheckDryNote
    CheckDryNote -- Yes --> PrintPreview["Print preview-only next action and exit 0"]
    CheckDryNote -- No --> Done["Exit 0"]
```

The component and data relationships implemented in `agent_workflows/oc_models.py` are modeled below:

```mermaid
classDiagram
    class HarnessProbes {
        +probe_installed_harnesses(which_fn, runner, homedir, env) Dict~str, DiscoveredHarness~
        +reconcile_harness_models(config, harnesses, prefer_v2) Dict~str, List~str~~
    }
    class DiscoveredHarness {
        +str name
        +bool installed
        +str executable
        +Tuple~str~ models
        +str target_provider
        +str notes
    }
    class ProviderSync {
        +discover_providers(config) List~str~
        +sync_provider(config, name, fetcher, allow_insecure) SyncOutcome
    }
    class OpenCodeConfig {
        +Path path
        +bool writable
        +str reason
        +dict config_json
        +str model
        +str small_model
        +dict provider_or_providers
    }
    HarnessProbes --> DiscoveredHarness : produces
    HarnessProbes --> OpenCodeConfig : adds missing harness models
    ProviderSync --> OpenCodeConfig : strict-syncs LiteLLM pricing
```

## 3. Normative Requirements

Every requirement in this section (`R-01` through `R-10`) is a **MUST** requirement; there are no optional SHOULD requirements in this specification.

| ID | Requirement | Covered By |
|---|---|---|
| R-01 | **Config resolution and writability gate**: Resolve `opencode.json` using OpenCode precedence (`--config`, `$OPENCODE_CONFIG`, `$OPENCODE_CONFIG_DIR`, `$XDG_CONFIG_HOME/opencode`, `~/.config/opencode`). If no config exists or the resolved file is not writable (including `.jsonc` files), write nothing, emit a clear error (or `CommandResult(status="cannot-run", exit_code=2)` in `--agent`/`--json` mode), and exit 2. | AC-01, AC-07 |
| R-02 | **Safe harness detection**: Check host `$PATH` via `shutil.which` (or an injected lookup function) for `agy`, `claude`, `codex`, and `kiro-cli` (falling back to `kiro`). Absent executables record `installed=False` and skip probing without error. Subprocess probes (`agy`, `kiro`) invoke the resolved binary path directly with `shell=False` and a bounded 10-second timeout, degrading to zero discovered models on `OSError`, timeout, non-zero exit, or unparseable output. Under `PYTEST_CURRENT_TEST`, real host `$PATH` lookup is disabled unless `which_fn` is injected or `AW_TEST_REAL_HARNESS` is set. | AC-02, AC-08 |
| R-03 | **Per-harness extraction and mapping**: (a) `agy`: run `[binary, "models"]`, extract model tokens, normalize to the `antigravity-` prefix, and map to `google`. (b) `codex`: read `~/.codex/models_cache.json` first (`models[].slug` / `id` / `name` or top-level string/list keys) and fall back to `~/.codex/config.toml` (`model = ...`) only when cache yields no models, mapping to `openai`. (c) `claude`: read `~/.claude/settings.json` `env` (`ANTHROPIC_BASE_URL`, `ANTHROPIC_DEFAULT_OPUS_MODEL`, `ANTHROPIC_DEFAULT_SONNET_MODEL`, `ANTHROPIC_DEFAULT_HAIKU_MODEL`, `ANTHROPIC_MODEL`), record `target_provider` as `anthropic` when `ANTHROPIC_BASE_URL` starts with `https://api.anthropic.com` (or another gateway label otherwise), and treat `claude` as report-only during reconciliation (never auto-creating a provider block). (d) `kiro`: run `[binary, "chat", "--list-models", "--format", "json"]`, extract model IDs while excluding `"auto"`, map to `kiro`, and attach a static informational note naming the `opencode-kiro` ACP plugin. | AC-02, AC-03, AC-08 |
| R-04 | **OpenCode v1.x and v2.x reconciliation and preservation**: Populate under existing `"providers"` (v2) or `"provider"` (v1); if neither exists, use `"providers"` when OpenCode v2 is detected (`is_v2()`) and `"provider"` otherwise. For `agy` (`google`) and `codex` (`openai`), create the provider block if absent using the matching schema driver (`@ai-sdk/google` or `@ai-sdk/openai` under `npm` for v1; `@opencode-ai/ai/providers/google` or `@opencode-ai/ai/providers/openai` under `package` for v2) and add only missing model entries with derived human-readable `name` values. For `kiro`, add missing model entries only when `"kiro"` is already declared in the config's provider map. Never overwrite or delete existing user-customized model entries during harness reconciliation. | AC-03 |
| R-05 | **LiteLLM gateway pricing sync and credential safety**: Continue discovering OpenAI-compatible providers (`@ai-sdk/openai-compatible`, `@opencode-ai/ai/providers/openai-compatible`, or entries declaring `options.baseURL` / `settings.baseURL`), probing `<base>/model/info` then `<base>/model_group/info`, and strict-syncing `cost` blocks per `59tey-sor38`. Send bearer credentials only over `https://` (`--allow-insecure` permitted only for loopback hosts), treat gateway responses as untrusted input, and never emit API keys, `Authorization` headers, or resolved key-file contents to stdout, stderr, diffs, JSON payloads, or error messages. | AC-04, AC-08 |
| R-06 | **Write-by-default execution mode and flag compatibility**: Support `--config`, `--dry-run`, `--apply`, `--no-backup`, `--allow-insecure`, `--default-model`, `--small-model`, `--no-interactive`, `--agent`, and `--json`. Write changes by default when changes exist; `--dry-run` previews changes without modifying `opencode.json` and prints a next action (`preview only; re-run without --dry-run to write` in human mode); `--apply` is accepted as a backward-compatible no-op for existing scripts. | AC-01, AC-04, AC-07 |
| R-07 | **Atomic, indent-preserving config writes**: Serialize modified configs preserving detected indentation width (falling back to 4 spaces) and top-level key order. Write atomically via a temporary file in the same directory and `os.replace`, creating a timestamped `.bak` copy of the pre-run content before the first replacement unless `--no-backup` is passed (at most one `.bak` per invocation even when both reconciliation and interactive selection write). | AC-04, AC-06 |
| R-08 | **Default and small model display and flag validation**: Print the current (or updated) default model and small model (`current default model: <val>` / `default model: <old> -> <new>`, and matching lines for `small model`, using `(not set)` when absent and reading legacy `smallModel` when `small_model` is absent). Validate `--default-model` and `--small-model` against `<provider>/<model>` syntax (`^[A-Za-z0-9._-]+/[A-Za-z0-9._:/@-]+$`); reject invalid values with exit 2 and no file write. | AC-05 |
| R-09 | **Interactive selection after model updates**: In human mode, write reconciled model/pricing updates before starting the interactive prompt so canceling or interrupting selection never discards model updates. When running on an interactive TTY (or injected `input_fn`) without `--no-interactive` or `--default-model`, prompt to select `default model` from `_collect_selectable_models(config)` (supporting `l` list, `/<query>` or `s` search, numeric `#` index, direct `<provider>/<model>` ID, and `c`/`q`/empty/EOF cancel, tagging newly added entries `[new]`). If a default model was selected without aborting and `--small-model` was not passed, prompt for `small model` with the same controls. Write interactive changes atomically unless `--dry-run` is set. | AC-06 |
| R-10 | **Machine-readable output contract**: Under `--agent` or `--json`, skip interactive prompting and emit a structured `CommandResult` with `command="oc update-models"` and status `"clean"` (no changes, `applied=False`, `complete=True`, exit 0), `"preview"` (`--dry-run` with changes, `applied=False`, `complete=False`, `next_actions` populated, exit 0), `"ok"` (written, `applied=True`, `complete=True`, exit 0), or `"cannot-run"` (missing/unwritable config or invalid model flag, `exit_code=2`). | AC-07 |

## 4. Verification and Acceptance Criteria

Every acceptance criterion below is verified by automated tests in `tests/test_oc_models.py` with zero live network calls and zero host `$PATH` leakage.

| ID | Criterion | Covers |
|---|---|---|
| AC-01 | Missing `opencode.json` and `.jsonc` configs exit 2 with no file created or modified in both human mode (`--dry-run` and default write mode) and `--agent`/`--json` mode. | R-01, R-06 |
| AC-02 | Mocked harness probes verify that absent binaries record `installed=False` without invoking subprocesses; `agy` runs `[binary, "models"]` and prefixes `antigravity-`; `codex` reads `models_cache.json` and falls back to `config.toml`; `claude` parses `~/.claude/settings.json` without mutating config; `kiro` parses `kiro-cli chat --list-models --format json`, skips `"auto"`, and attaches the `opencode-kiro` note; subprocess timeouts, `OSError`, and malformed JSON degrade cleanly to zero models without failing the run. | R-02, R-03 |
| AC-03 | Reconciliation tests on both OpenCode v1 (`provider` / `npm`) and OpenCode v2 (`providers` / `package`) fixtures confirm `google` and `openai` blocks are created or updated with missing models, existing customized model settings are preserved intact, `claude` never mutates `opencode.json`, and `kiro` populates models only when a `kiro` provider block already exists. | R-03, R-04 |
| AC-04 | Running `aw oc update-models --dry-run` prints discovered harnesses and proposed additions while leaving `opencode.json` byte-identical; running bare `aw oc update-models` (and `aw oc update-models --apply`) writes valid JSON preserving detected indentation and key order via temp file + `os.replace`, writes a pre-change `.bak` (suppressed by `--no-backup`), leaves the original file intact on simulated `os.replace` failure, and preserves `ocsync-01` HTTPS-only LiteLLM pricing sync with zero credential leakage. | R-05, R-06, R-07 |
| AC-05 | Passing valid `--default-model <provider>/<model>` and `--small-model <provider>/<model>` updates `"model"` and `"small_model"` in `opencode.json` and reports the before/after transition; passing an invalid identifier (missing `/` or illegal characters) exits 2 and leaves `opencode.json` unchanged. | R-08 |
| AC-06 | Interactive tests verify list (`l`), search (`/<query>` and `s`), numeric index, direct `<provider>/<model>` entry, small-model follow-up prompting, and clean cancellation (`c`, `q`, empty input, EOF) that preserves the current default while keeping already-written harness/pricing updates and creating at most one `.bak` per run; `--no-interactive` suppresses prompting even on an interactive TTY. | R-07, R-09 |
| AC-07 | Running with `--agent` or `--json` never prompts, emits valid structured output for `"clean"`, `"preview"`, `"ok"`, and `"cannot-run"` states, and leaves `opencode.json` unchanged on `"clean"`, `"preview"`, and `"cannot-run"`. | R-01, R-06, R-10 |
| AC-08 | Automated suite (`python3 -m pytest tests/test_oc_models.py`) passes with zero real network calls and zero dependence on harnesses installed on the test runner host (`PYTEST_CURRENT_TEST` guard active). | R-02, R-03, R-05 |

## 5. Compatibility and Dependencies

- **OpenCode schema versions**: Supports OpenCode v1.x (`provider`, `npm`, `options`) and OpenCode v2.x (`providers`, `package`, `settings`). Schema detection prefers existing keys in `opencode.json` before falling back to `is_v2()`.
- **CLI compatibility**: Preserves alias `aw oc sync-models` and retains `--apply` as a backward-compatible no-op alongside `--dry-run`.
- **Internal dependencies**: Relies on `agent_workflows.oc_models` (reusing `ocsync-01` config resolution, LiteLLM pricing sync, and atomic serialization), `agent_workflows.term.is_interactive()`, and `agent_workflows.output` (`CommandResult`, `NextAction`, `get_renderer`).
- **External dependencies**: Standard library only (`json`, `os`, `pathlib`, `re`, `shutil`, `subprocess`, `tempfile`, `urllib`); optional read-only invocation of host `agy` and `kiro-cli`/`kiro` CLIs and read-only inspection of `~/.codex/*` and `~/.claude/settings.json`.

## 6. Security Boundaries and Honest Limits

### Security Boundaries
- **Subprocess execution**: Harness CLI probes resolve executables via `shutil.which`, invoke fixed argument lists with `shell=False`, and enforce a 10-second timeout; untrusted stdout/stderr is parsed defensively and never evaluated.
- **Credential protection**: LiteLLM gateway bearer tokens are sent only over `https://` (`--allow-insecure` is restricted to loopback hosts) and are never printed to stdout, stderr, diffs, JSON responses, or error messages.
- **Read-only external inputs**: `~/.codex/models_cache.json`, `~/.codex/config.toml`, and `~/.claude/settings.json` are never written or modified.
- **Crash-safe local writes**: `opencode.json` is written via same-directory temporary file + `os.replace` with a pre-write `.bak` backup (unless `--no-backup`).

### Honest Limits
- **Syntax-only validation of model flags**: `--default-model` and `--small-model` validate `<provider>/<model>` syntax, not whether the provider is authenticated or the model is reachable upstream. Users can intentionally set a model before its provider responds, at the cost of typos not being caught against a live catalog.
- **No live `opencode models` probing**: Interactive selection enumerates models present in the reconciled `opencode.json` provider blocks (`_collect_selectable_models`), not a live `opencode models` query. Models exposed solely by OpenCode built-ins without a provider entry in `opencode.json` can still be entered directly by ID.
- **Report-only Claude and opt-in Kiro**: `claude` discovery is report-only and never auto-creates a provider block; `kiro` adds models only when a `"kiro"` provider block is already configured, and its `opencode-kiro` note is static rather than inspecting installed OpenCode plugins.
- **Current Claude gateway provider label**: `_probe_claude` currently labels non-`https://api.anthropic.com` `ANTHROPIC_BASE_URL` gateways with `target_provider="uri"` (historical internal default); because `claude` is report-only, this does not mutate `opencode.json`, and generalizing that label is a minor follow-up if needed.
- **Harness CLI output drift**: Because `agy models` and `kiro-cli chat --list-models --format json` are third-party CLI formats, upstream output changes degrade gracefully to zero discovered models for that harness rather than failing the command.
- **JSON formatting normalization**: Rewrites preserve indent width and key order, not custom formatting or JSONC comments (`.jsonc` is refused with exit 2).

## 7. Decisions and Rationale

| ID | Decision | Rationale | Reversible |
|---|---|---|---|
| D-1 | Default `aw oc update-models` to writing changes, with `--dry-run` for preview and `--apply` retained as a no-op | Matches shipped behavior in commit `68f5f6516`, `agent_workflows/oc_models.py:1795`, and `docs/runner-profiles.md:575-581`, replacing the earlier draft wording that required `--apply`. | yes |
| D-2 | Populate interactive selection from reconciled `opencode.json` (`_collect_selectable_models`) and validate `--default-model`/`--small-model` syntactically (`_model_re`) rather than calling `opencode models` | Matches shipped `agent_workflows/oc_models.py:1849-1888, 1999` (`85zog-vuv83`), keeps `update-models` fast and usable when `opencode` is absent or offline, and allows direct ID entry for any model. | yes |
| D-3 | Write reconciled model and pricing updates before prompting for default/small model in interactive human mode | Matches commit `0103bbdee` (`agent_workflows/oc_models.py:1968-2048`): canceling or hitting EOF during default selection preserves the synced models instead of discarding the entire run. | yes |
| D-4 | Keep `claude` report-only and `kiro` gated on a pre-declared `"kiro"` provider block | Matches shipped `reconcile_harness_models` (`agent_workflows/oc_models.py:553-589`) and avoids injecting broken gateway or unconfigured ACP plugin provider blocks into `opencode.json`. | yes |

## 8. Open Questions

None blocking. One non-blocking follow-up note is recorded in Section 6 (Honest Limits): `_probe_claude` currently uses `"uri"` as its fallback `target_provider` label for non-Anthropic `ANTHROPIC_BASE_URL` values; because `claude` is report-only, this affects display metadata only and does not gate review or approval.
