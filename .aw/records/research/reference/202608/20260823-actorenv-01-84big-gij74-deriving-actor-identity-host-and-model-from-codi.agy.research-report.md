---
id: 84big-gij74
status: reference
---
<!-- aw-managed: metadata lives in .aw/records/meta/84big-gij74.jsonl; use `aw show 84big-gij74`; agents read .aw/AGENT_QUICKSTART.md -->

> Produced by `aw research run` (`research-20261229T073334Z-496408`, 2026-12-29)
> - Participant: `agy` | Runner: `agy` | Model: `host-default`
> - Web access: `host-managed` (agy provides built-in web search when host network is enabled)
> - Originating prompt: `63jom-haq87` | Elapsed: 300.6s
# Actor Identity Derivation from the Execution Environment

- **Target Deliverable:** `actor-identity-from-environment-findings.md` (written to `.aw-research-outbox/agy.md`)
- **Date (UTC):** 2026-12-29
- **Scope:** Portable host + model actor auto-derivation for the `agent-workflows` (`aw`) Python CLI
- **Codebase Reference:** Verified against the `agent-workflows` repository (`agent_workflows/status_set.py`, `agent_workflows/attention_contract.py`, `agent_workflows/git_commit_helper.py`, `agent_workflows/ipd_lint.py`, `agent_workflows/runner_shared.py`, `agent_workflows/ipd_lifecycle.py`)

---

## 1. Executive Summary

`agent-workflows` should replace its ad-hoc `getattr(args, "actor", None) or "aw set"` fallbacks with a single, side-effect-free standard-library resolver (`agent_workflows/actor_identity.py`) that applies a deterministic, seven-rung precedence ladder: explicit `--actor` > `AW_ACTOR` environment override > `aw`-runner-injected `AW_RUNNER` + `AW_AGENT_MODEL` > machine-local `.aw/config/local.json` default > host subprocess environment markers (`AI_AGENT` and vendor-specific variables) > optional bounded parent-process ancestry inspection > honest `"aw set"` last-resort fallback. Across major AI coding hosts (OpenCode, Claude Code, OpenAI Codex CLI, Gemini CLI, Google Antigravity, Cursor, Kiro, GitHub Copilot, Windsurf, and Cline), host presence is increasingly detectable from subprocess environment variables, whereas **the active LLM model is almost never exposed to spawned shell subprocesses**. Consequently, when no authoritative model signal exists (no `--actor`, no `AW_ACTOR`, no `AW_AGENT_MODEL`, and no host-specific session-hook export), the resolver MUST emit `model=unknown` rather than guessing from static configuration files that go stale on mid-session `/model` switches. Every resolved actor MUST be treated strictly as **good-faith attribution, never authentication**, and carry a parenthesis-free `source=<provenance>` token (for example `claude-code model=unknown source=env-host`), because `agent_workflows/attention_contract.py::actor_refusal` explicitly rejects parentheses inside `## Workflow history` lines. Unifying actor resolution in one module closes the attribution gap immediately for all `aw <runner> run` sessions (which already export `AW_RUNNER` and `AW_AGENT_MODEL` for `aw commit`) while degrading cleanly and portably for ad-hoc interactive agent sessions across Linux, macOS, and Windows.

---

## 2. Detailed Findings

### 2.1 Per-Host Environment Signals

#### Summary Matrix

| Host | Host-Identity Signal(s) in Subprocess | Model-Identity Signal in Subprocess | Signal Type | How Obtained |
| :--- | :--- | :--- | :--- | :--- |
| **Claude Code** (Anthropic) | `CLAUDECODE=1` (all spawned subprocesses); `CLAUDE_CODE_CHILD_SESSION=1` (tool calls/hooks vs stdio MCP); `CLAUDE_CODE_ENTRYPOINT` (`cli`, `sdk-ts`, `sdk-py`, `claude-vscode`, `claude-desktop`); `CLAUDE_PROJECT_DIR` (hooks) | **Not exposed to Bash subprocesses.** `ANTHROPIC_MODEL` is an optional user-input override, not a live runtime reflection (does not update on `/model`). Active `model` is exposed ONLY in `SessionStart` hook JSON stdin (and statusline JSON stdin), which a hook can export via `CLAUDE_ENV_FILE`. | `CLAUDECODE`, `CLAUDE_CODE_CHILD_SESSION`, `CLAUDE_ENV_FILE`, `SessionStart` JSON: **documented-and-stable**. `CLAUDE_CODE_ENTRYPOINT`: **observed-undocumented (fragile)**. `ANTHROPIC_MODEL`: **self-asserted / operator input**. | `os.environ.get("CLAUDECODE")`; optional `SessionStart` hook writing `AW_AGENT_MODEL` to `$CLAUDE_ENV_FILE`. |
| **OpenCode** (`anomalyco/opencode` / `sst/opencode`) | `OPENCODE=1` (observed/community-detected marker); `OPENCODE_CLIENT` (e.g., `cli`, `desktop`); `OPENCODE_CONFIG_DIR` / `OPENCODE_CONFIG` / `OPENCODE_CONFIG_CONTENT` (only when configured or injected by wrapper); `OPENCODE_SESSION_ID` (observed in agent detectors). | **Not exposed to Bash subprocesses.** Model is selected via CLI `--model`, `opencode.json`, or in-TUI switching; none of those inject a live model env var into child shells by default. An OpenCode plugin (`shell.env` hook) or `aw oc run` wrapper (`AW_AGENT_MODEL`) can inject it. | `OPENCODE_CONFIG*`, `OPENCODE_CLIENT`: **documented-and-stable** (as config/client inputs). `OPENCODE=1`, `OPENCODE_SESSION_ID`: **observed-undocumented (fragile)**. | `os.environ`; when launched via `aw oc run`, read `AW_RUNNER` + `AW_AGENT_MODEL` (`agent_workflows/runners/oc.py`). |
| **OpenAI Codex CLI** (`openai/codex`) | `CODEX_THREAD_ID` (session UUID, injected into executed shell commands); `CODEX_SANDBOX` (`seatbelt`, `read-only`, `workspace-write`, etc.); `CODEX_SANDBOX_NETWORK_DISABLED=1`; `CODEX_CI=1` (CI/non-interactive); `CODEX_MANAGED_BY_NPM` / `CODEX_MANAGED_BY_BUN` (wrapper markers). | **Not exposed to shell subprocesses.** Active model lives in CLI flags (`-m`), `~/.codex/config.toml`, and session rollout JSONL logs, not in a subprocess env var. | `CODEX_SANDBOX`, `CODEX_SANDBOX_NETWORK_DISABLED`, `CODEX_THREAD_ID`, `CODEX_CI`: **observed-in-source / semi-documented** (present in `openai/codex` execution engine, subject to upstream refactor). | `os.environ`; when launched via `aw codex run`, read `AW_RUNNER` + `AW_AGENT_MODEL`. |
| **Gemini CLI** (`google-gemini/gemini-cli`) | `GEMINI_CLI=1` (injected by `run_shell_command`); in hooks only: `GEMINI_SESSION_ID`, `GEMINI_PROJECT_DIR`, `GEMINI_CWD`, `GEMINI_PLANS_DIR`. | **Not exposed as live runtime var to shell subprocesses.** `GEMINI_MODEL` is an optional input override, not updated on interactive model changes. | `GEMINI_CLI=1` and hook env vars (`GEMINI_SESSION_ID`, etc.): **documented-and-stable**. `GEMINI_MODEL`: **self-asserted / operator input**. | `os.environ.get("GEMINI_CLI")`. |
| **Google Antigravity** (`agy` CLI / Antigravity IDE) | `ANTIGRAVITY_AGENT=1` (verified live in `agy` subprocess); also observed in same subprocess: `ANTIGRAVITY_LS_VERSION`, `ANTIGRAVITY_CONVERSATION_ID`, `ANTIGRAVITY_TRAJECTORY_ID`, `ANTIGRAVITY_APP_DATA_DIR`. | **Not exposed to shell subprocesses.** No `ANTIGRAVITY_MODEL` variable is injected by Antigravity itself (verified empirically in this session). When launched via `aw agy run`, `aw` injects `AW_RUNNER` and `AW_AGENT_MODEL`. | `ANTIGRAVITY_AGENT=1`, `ANTIGRAVITY_LS_VERSION`, `ANTIGRAVITY_CONVERSATION_ID`: **observed-undocumented (fragile)** (live-verified on 2026-12-29; public vendor env-var contract not formally published). | `os.environ.get("ANTIGRAVITY_AGENT")`; when launched via `aw agy run`, read `AW_RUNNER` + `AW_AGENT_MODEL`. |
| **Cursor** (IDE Agent & CLI) | `CURSOR_AGENT` (agent terminal execution); `CURSOR_TRACE_ID` (agent trace/session correlation); in hooks: `CURSOR_PROJECT_DIR`, `CURSOR_VERSION`, `CURSOR_TRANSCRIPT_PATH`. Ambient IDE terminal sets `TERM_PROGRAM=vscode` (ambiguous with VS Code/Windsurf). | **Not exposed to shell subprocesses.** Active `model` is passed in `sessionStart` hook JSON stdin (`.cursor/hooks.json`), not exported as a shell env var unless a hook bridges it. | `CURSOR_PROJECT_DIR` and `sessionStart` hook schema: **documented-and-stable**. `CURSOR_AGENT`, `CURSOR_TRACE_ID`: **observed-undocumented (fragile)**. `TERM_PROGRAM`: **ambiguous ambient signal**. | `os.environ.get("CURSOR_AGENT")` / `CURSOR_TRACE_ID`; optional `.cursor/hooks.json` `sessionStart` bridge. |
| **Kiro** (IDE & `kiro-cli`, successor to Amazon Q Developer CLI) | `TERM_PROGRAM=kiro` (ambient IDE terminal, observed in agent detectors); `KIRO_HOME` / `KIRO_DEFAULT_SETTINGS` (only when operator-configured, not guaranteed injected); legacy `Q_TERM` / `AMAZON_Q` (historical Amazon Q CLI). Subprocess hooks (`PreToolUse`, `SessionStart`) receive sanitized env and JSON stdin. | **Not exposed to shell subprocesses.** Kiro documents no model env var for shell tools or hooks. When launched via `aw kiro run`, `aw` injects `AW_RUNNER` and `AW_AGENT_MODEL`. | `KIRO_HOME`, `KIRO_DEFAULT_SETTINGS`, `.kiro/hooks/` JSON stdin: **documented-and-stable** (config/hook inputs, not host-presence markers). `TERM_PROGRAM=kiro`: **observed-undocumented (fragile)**. | `os.environ` (`TERM_PROGRAM == "kiro"`), parent process name (`kiro-cli` / `kiro`), or `aw kiro run` (`AW_RUNNER` + `AW_AGENT_MODEL`). |
| **GitHub Copilot** (CLI, VS Code Agent, Cloud Agent) | `COPILOT_CLI=1` (observed in CLI agent hooks/traces); `GITHUB_COPILOT_VSCODE_AGENT` / `GITHUB_COPILOT_CLOUD_AGENT` (detected by cross-agent libraries such as `detect-coding-agent` and `AI_AGENT` proposals); `COPILOT_HOME` (config override only). Ambient VS Code sets `TERM_PROGRAM=vscode` (ambiguous). | **Not reliably exposed as live runtime state.** `COPILOT_MODEL` is a documented operator/BYOK input override, not guaranteed to reflect interactive model switching inside Copilot CLI or VS Code. | `COPILOT_MODEL`, `COPILOT_HOME`, `COPILOT_GITHUB_TOKEN`: **documented-and-stable** (input config). `COPILOT_CLI`, `GITHUB_COPILOT_*`: **observed-undocumented (fragile)**. | `os.environ`; avoid inferring Copilot from `TERM_PROGRAM=vscode` alone. |
| **Windsurf** (Codeium / Cascade) | `WINDSURF_CASCADE_TERMINAL=1` (observed in Cascade-spawned terminals); `CODEIUM_EDITOR_APP_ROOT` (observed IDE marker). `TERM_PROGRAM` is typically `vscode` (ambiguous). | **Not exposed to shell subprocesses.** | `WINDSURF_CASCADE_TERMINAL`, `CODEIUM_EDITOR_APP_ROOT`: **observed-undocumented (fragile)**. | `os.environ`. |
| **Cline** (VS Code extension) | `CLINE_ACTIVE` (introduced/tracked for agent-managed terminals). | **Not exposed to shell subprocesses.** | `CLINE_ACTIVE`: **observed-undocumented / community-tracked (fragile)**. | `os.environ.get("CLINE_ACTIVE")`. |
| **Other Notable Hosts & Cross-Vendor Standards** | `AI_AGENT` (emerging cross-vendor convention, e.g., `claude-code_2-1-284_agent`, `github_copilot_vscode_agent`, `devin@1`); `AGENT` (legacy generic convention, e.g., `AGENT=goose`, `AGENT=amp`, `AGENT=codex`); Goose: `GOOSE_PROVIDER` + `GOOSE_MODEL`; Devin: `/opt/.devin`; Replit: `REPL_ID`. | **Rare exceptions expose model:** Goose CLI uses `GOOSE_MODEL` (configured input); most other hosts do not expose model to subprocesses. | `AI_AGENT` / `AGENT`: **self-asserted / emerging convention** (explicitly documented as non-security hint). `GOOSE_MODEL`: **documented input config**. | `os.environ.get("AI_AGENT")`, `os.environ.get("AGENT")`, `os.environ.get("GOOSE_MODEL")`. |

#### Deep-Dive Findings by Signal Class

1. **Subprocess Environment Variables (Primary Runtime Signal)**
   - **Host detection is viable today for most CLI-first agents.** Anthropic's Claude Code formally documents `CLAUDECODE=1` (and `CLAUDE_CODE_CHILD_SESSION=1`) as subprocess indicators (`code.claude.com/docs/en/env-vars`, accessed 2026-12-29). Google's Gemini CLI formally documents `GEMINI_CLI=1` in `run_shell_command` (`geminicli.com`, `github.com/google-gemini/gemini-cli`, accessed 2026-12-29). OpenAI's Codex CLI injects `CODEX_THREAD_ID`, `CODEX_SANDBOX`, and `CODEX_CI` into executed subprocesses (`github.com/openai/codex`, accessed 2026-12-29). Google Antigravity (`agy`) injects `ANTIGRAVITY_AGENT=1` (live-verified in this workspace on 2026-12-29). Cursor (`CURSOR_AGENT`, `CURSOR_TRACE_ID`), OpenCode (`OPENCODE=1`, `OPENCODE_CLIENT`), Windsurf (`WINDSURF_CASCADE_TERMINAL=1`, `CODEIUM_EDITOR_APP_ROOT`), Cline (`CLINE_ACTIVE`), and Copilot (`COPILOT_CLI`, `GITHUB_COPILOT_*`) expose observed markers tracked by ecosystem detection packages such as `sunsided/detect-coding-agent` and `@vercel/detect-agent` (`github.com/sunsided/detect-coding-agent`, `github.com/vercel/detect-agent`, accessed 2026-12-29).
   - **IDE-integrated terminals suffer from severe human-vs-agent ambiguity.** Cursor, Windsurf, VS Code + Copilot, and Kiro IDE are all Electron/VS Code-based or custom IDE shells. Checking `TERM_PROGRAM=vscode` or `TERM_PROGRAM=kiro` cannot distinguish an AI agent tool call from a human developer typing `aw set` in the IDE's own integrated terminal! Only **agent-execution-scoped** variables (`CLAUDECODE=1`, `CLAUDE_CODE_CHILD_SESSION=1`, `CODEX_THREAD_ID`, `GEMINI_CLI=1`, `ANTIGRAVITY_AGENT=1`, `CURSOR_AGENT`, `CURSOR_TRACE_ID`, `WINDSURF_CASCADE_TERMINAL=1`, `CLINE_ACTIVE`, `AI_AGENT`) indicate that an agent actually spawned the command. Ambient IDE variables (`TERM_PROGRAM`, `CODEIUM_EDITOR_APP_ROOT`) must either be ignored or labeled distinctly as ambiguous terminal context (`source=env-terminal`, never claiming autonomous agent execution).
   - **Config-override variables must be distinguished from runtime-injected markers.** Variables like `ANTHROPIC_MODEL`, `GEMINI_MODEL`, `COPILOT_MODEL`, `OPENCODE_CONFIG`, and `KIRO_HOME` are *inputs* an operator may export globally in `~/.zshrc`. Their presence in `os.environ` does NOT prove that host is running right now (a developer using Claude Code may still have `GEMINI_MODEL` or `OPENCODE_CONFIG` exported in their login shell!), nor does `ANTHROPIC_MODEL` reflect a mid-session `/model` switch inside Claude Code. Therefore, **input-only config variables must NEVER be used as primary host-detection signals or authoritative live model truth without provenance qualification.**

2. **Process Ancestry Signals (Parent PID / Command Line)**
   - Walking the parent process chain (`os.getppid()` upward to PID 1, bounded to e.g. 8-12 hops) can catch hosts that do not inject a dedicated subprocess env var (for example `kiro-cli`, `opencode`, `codex`, `claude`, `agy`, `copilot`, or `aider` sitting directly above `/bin/bash -c ...` or `zsh -c ...`).
   - **Strengths:** Harder for a stray exported shell variable in `~/.bashrc` to trigger a false positive; accurately catches `kiro-cli` or an `opencode` binary even if the host changes or omits an env var.
   - **Fragilities:**
     - **Wrapper dilution:** Node/Electron/Bun/Python hosts often appear in `comm` as `node`, `bun`, `electron`, `python3`, or `Cursor Helper` rather than a clean brand name, requiring `argv` inspection (which may be restricted by OS permissions or truncated).
     - **Daemon / PTY / tmux detachment:** When a host runs commands through a persistent PTY server, daemon, or `tmux` session, the subprocess's parent PID is `tmux` or a generic shell daemon, severing the process tree back to the host.
     - **Sandboxes and PID namespaces:** Containers and Linux PID namespaces (`bwrap` / Docker) hide host ancestors above the namespace init process.
     - **Human-in-IDE false positives:** A human running `aw` inside an IDE's integrated terminal STILL has `Cursor` or `Kiro` or `Code` as an ancestor process! Process ancestry therefore helps for CLI-only hosts (`opencode`, `claude`, `codex`, `kiro-cli`, `gemini`, `agy`) but is ambiguous for GUI IDEs.

3. **Repository and Home-Directory Filesystem Markers (DO NOT USE for Active Host)**
   - **Critical negative finding:** Presence of `.claude/`, `.opencode/`, `.cursor/`, `.kiro/`, `.gemini/`, `CLAUDE.md`, `AGENTS.md`, or `~/.claude/` / `~/.codex/` / `~/.config/opencode/` **MUST NEVER be used to infer the currently running host.**
   - **Why:** A multi-agent repository like `agent-workflows` simultaneously contains `.agents/`, `.claude/`, `.opencode/`, `.cursor/`, `.kiro/`, and `AGENTS.md` on disk, and a single developer's `$HOME` routinely holds config directories for 4-6 installed coding agents. Reading filesystem markers produces deterministic false attribution (always blaming whichever directory appears first in the check list, even when a human runs `aw` directly in a plain terminal).
   - Filesystem markers are useful only for *static repo/machine capability discovery* (as in `aw doctor` or `aw setup-repo`), never for runtime actor identity.

4. **Model Identity Exposure: The Hard Reality**
   - **Plain statement of fact:** Across the seven primary host families investigated (OpenCode, Claude Code, Codex CLI, Gemini CLI, Google Antigravity, Cursor, Kiro, plus Copilot/Windsurf/Cline), **none reliably injects the live, dynamically-switched model ID into ordinary shell tool subprocess environments by default.**
   - The closest exceptions are:
     1. **`agent-workflows` runners themselves (`aw oc run`, `aw agy run`, `aw kiro run`, `aw codex run`):** Already export `AW_RUNNER` and `AW_AGENT_MODEL` into agent turn subprocesses (`agent_workflows/git_commit_helper.py` lines 76-78; `agent_workflows/runners/oc.py` line 3304; `agent_workflows/runners/agy.py` line 2731).
     2. **Hook stdin JSON payloads (not subprocess env):** Claude Code `SessionStart` hooks (`code.claude.com/docs/en/hooks`) and Cursor `sessionStart` hooks (`cursor.com/docs/agent/hooks`) receive a `"model"` field on `stdin` JSON. In Claude Code specifically, `SessionStart` also receives `CLAUDE_ENV_FILE`, enabling a lightweight hook to bridge `model` into `AW_AGENT_MODEL` for subsequent Bash calls within that session (though mid-session `/model` changes still will not re-fire `SessionStart`).
     3. **Input-override env vars (`ANTHROPIC_MODEL`, `GEMINI_MODEL`, `COPILOT_MODEL`, `GOOSE_MODEL`):** Only present when explicitly set by the operator before launch, and stale if the user switches models interactively.

---

### 2.2 Model-Identity Fallback Analysis ("Record Unknown, Never Fabricate")

Because the active model is absent from most ad-hoc subprocess environments, the toolkit must choose among five fallback mechanisms. Each has a clear honesty boundary:

| Fallback Mechanism | Accuracy & Freshness | Portability | Honesty Assessment | Recommendation |
| :--- | :--- | :--- | :--- | :--- |
| **1. `aw` runner-injected `AW_RUNNER` + `AW_AGENT_MODEL`** | High (reflects exact model configured/resolved by `aw <runner> run` for that turn). | Works for every `aw`-managed runner (`oc`, `agy`, `kiro`, `codex`). | Honest (`source=runner`), though same-user modifiable. | **Use as primary automatic rung** (immediately fixes all runner-driven turns). |
| **2. Operator-set `AW_ACTOR` env var or `.aw/config/local.json` `default_actor`** | High if operator maintains it; can go stale if operator switches models in a long-lived shell. | 100% portable across all hosts and OSes. | Honest when labeled `source=env-actor` or `source=local-config`. | **Support both**, with `AW_ACTOR` (per-session) overriding `.aw/config/local.json` (machine-local, untracked). Never put personal actor defaults in tracked `.aw/config/project.json`. |
| **3. Host session-start hook / plugin bridge (JIT capture)** | High at session start; stale if model changes mid-session (unless hook fires per-turn/per-prompt). | Requires per-host adapter snippet (e.g., Claude Code `SessionStart` -> `$CLAUDE_ENV_FILE`, Cursor `sessionStart`, OpenCode `shell.env` plugin). | Honest if labeled `source=hook` (or exports `AW_AGENT_MODEL` with `AW_ACTOR_SOURCE=hook`). | **Offer as optional opt-in setup** via `aw setup-repo` / docs, never mandatory. |
| **4. Host-only with explicit `model=unknown`** | 100% honest about what is known and what is missing (e.g., `claude-code model=unknown source=env-host`). | 100% portable for any detected host. | **Gold standard of epistemic honesty.** | **Mandatory default whenever host is detected and model is absent.** |
| **5. Reading host static config files (`~/.claude/settings.json`, `opencode.json`, `~/.codex/config.toml`)** | **Low / frequently wrong:** misses CLI `--model` overrides, interactive `/model` switches, multi-profile sessions, and concurrent agents. | Fragile (vendor schemas churn). | **Dishonest if presented as live model**; fabricates certainty from defaults. | **DO NOT DO THIS** in the automatic resolver. Guessing a model from static config files is worse than recording `model=unknown`, because a wrong model in a permanent `## Workflow history` line actively poisons audit trails and regression analysis. |
| **6. Asking the agent to self-report only the model (prompting/failing closed)** | Variable (agents sometimes misreport their own model alias or omit flags). | Portable via CLI error hint. | Acceptable ONLY when explicitly required by a strict gate (`aw ipd begin` / `aw ipd finalize`), labeled `source=explicit`. | Keep fail-closed policy on terminal `executed` transitions if maintainers require model attribution, or allow `host model=unknown source=env-host` on non-terminal transitions while still warning/nudging for model on `finalize`. |

**Core Rule:** Recording `claude-code model=unknown source=env-host` is strictly superior to guessing `claude-code model=claude-sonnet-4-6`. An unknown value is visibly incomplete and auditable; a fabricated value corrupts permanent records silently.

---

### 2.3 Concrete Derivation Ladder & Composed Actor-String Format

#### Compatibility Constraint Discovered in `agent-workflows`

Inspection of the live `agent-workflows` codebase reveals two hard contracts that directly govern actor formatting:

1. **No parentheses allowed (`agent_workflows/attention_contract.py::actor_refusal`, lines 1055-1085):**
   - History lines follow `- <date> <status> (<actor>): <msg>`.
   - `actor_refusal()` rejects any empty actor AND any actor containing `(` or `)`. Its built-in remedy (`ACTOR_PARENTHESIS_REMEDY`) explicitly directs:
     > Render qualifiers as `key=value`, e.g. `opencode model=its_direct/some-model` rather than `opencode (its_direct/some-model)`.
   - Therefore, provenance tags MUST NOT be written as `(env-derived)` or `(explicit --actor)`. They MUST use parenthesis-free `key=value` tokens (e.g., `source=env-host`, `source=explicit`, `source=runner`).
2. **Existing token normalization and parser alignment:**
   - `agent_workflows/runner_shared.py::_actor_token` (lines 50371-50384) strips `(`, `)`, `:`, and joins whitespace with `-` so every qualifier is a single space-separated `key=value` token.
   - `agent_workflows/git_commit_helper.py::model_from_actor` (lines 313-336) already extracts models via `\bmodel=([^\s;,\]]+)` (as well as `<host>/<model>`).
   - `agent_workflows/ipd_lint.py::_GENERIC_ACTORS` (line 457) currently rejects `frozenset(("aw set", "aw set, --by-human"))` on terminal `executed` transitions.

#### Composed Actor-String Format

Adopt one uniform, parenthesis-free, `actor_refusal`-clean grammar across the toolkit:

```text
<host> model=<model-token> source=<provenance>
```

- **`<host>`:** Normalized lowercase slug (no whitespace, colons, or parentheses): e.g., `opencode`, `claude-code`, `codex`, `gemini-cli`, `antigravity`, `cursor`, `kiro`, `github-copilot`, `windsurf`, `cline`, `aw-oc-run` (or existing `aw oc run` for runner compatibility), or `human` / explicit string.
- **`model=<model-token>`:** Normalized via `_actor_token` (or `unknown` when no verified model signal exists). Preserves compatibility with `git_commit_helper.model_from_actor()`.
- **`source=<provenance>`:** Closed vocabulary of provenance tags:
  - `explicit` - supplied via CLI `--actor` (optionally omitted on legacy/explicit strings if maintainers prefer clean explicit strings, OR always recorded in structured schema-2 metadata logs while kept optional/concise in markdown history; see Trade-offs).
  - `env-actor` - supplied via operator `AW_ACTOR` environment variable.
  - `runner` - supplied by `aw` runner environment (`AW_RUNNER` + `AW_AGENT_MODEL`).
  - `hook` - supplied by a host session-start hook (`AW_ACTOR_SOURCE=hook` + `AW_AGENT_MODEL`).
  - `local-config` - read from machine-local `.aw/config/local.json`.
  - `env-host` - host derived from agent-scoped subprocess environment variable (`CLAUDECODE`, `CODEX_THREAD_ID`, `ANTIGRAVITY_AGENT`, `AI_AGENT`, etc.); model is `unknown` unless accompanied by a verified model signal.
  - `env-host+model-hint` - host derived from subprocess env AND model taken from a matching operator input override (`ANTHROPIC_MODEL` only when host is `claude-code`, `GEMINI_MODEL` only when host is `gemini-cli`, `COPILOT_MODEL` only when host is `github-copilot`, `GOOSE_MODEL` only when host is `goose`) - explicitly tagged `model-hint` because mid-session switches are invisible.
  - `process` - host derived from parent-process ancestry inspection (`model=unknown`).
  - `fallback` - no signal found; yields `"aw set"` (preserving exact backward compatibility with `_GENERIC_ACTORS` in `agent_workflows/ipd_lint.py`).

#### Deterministic Seven-Rung Derivation Ladder (Highest to Lowest Precedence)

| Rung | Input Source | Host Resolution | Model Resolution | Output Example | Portability |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **1** | **Explicit CLI `--actor <val>`** | Caller-supplied string (validated by `actor_refusal`) | Caller-supplied (if present) | `<explicit-val>` (plus structured `actor_source="explicit"` in JSON/event log; optionally append `source=explicit` if uniform tagging is desired) | Portable |
| **2** | **Operator env `AW_ACTOR`** | Value of `AW_ACTOR` (validated/sanitized) | From `AW_ACTOR` (or `AW_AGENT_MODEL` if `AW_ACTOR` has no `model=`) | `claude-code model=claude-opus-4-6 source=env-actor` | Portable |
| **3** | **`aw` runner env (`AW_RUNNER`, `AW_AGENT_MODEL`, `GIT_COMMITTER_NAME`)** | `AW_RUNNER` (validated against `KNOWN_RUNNERS`, e.g., `aw oc run`) | `resolve_agent_model(env=env)` (`AW_AGENT_MODEL` -> `AW Agent (<m>)` -> `unknown`) | `aw oc run model=claude-opus-4-6 source=runner` | Portable across all `aw` runners |
| **4** | **Host-injected subprocess env vars** | Deterministic priority table (see below): specific agent markers (`CLAUDECODE=1`, `CODEX_THREAD_ID`/`CODEX_SANDBOX`, `ANTIGRAVITY_AGENT=1`, `GEMINI_CLI=1`, `OPENCODE=1`/`OPENCODE_CLIENT`, `CURSOR_AGENT`/`CURSOR_TRACE_ID`, `WINDSURF_CASCADE_TERMINAL=1`, `CLINE_ACTIVE`, `COPILOT_CLI`/`GITHUB_COPILOT_*`), then generic `AI_AGENT` / `AGENT`. | `AW_AGENT_MODEL` (if set by a session hook -> `source=hook`), else optional paired input hint (`ANTHROPIC_MODEL` iff `claude-code`, etc., gated behind opt-in or clearly tagged `source=env-host+model-hint`), else **`model=unknown`**. | `claude-code model=unknown source=env-host` or `antigravity model=unknown source=env-host` | Per-host env table (pure dict lookup, zero OS deps) |
| **5** | **Machine-local config (`.aw/config/local.json`)** | `local_cfg.get("default_actor")` (only if non-empty and valid) | From `default_actor` | `human/maintainer source=local-config` | Portable (machine-local, untracked) |
| **6** | **Bounded parent-process ancestry** (opt-in or fallback when Rungs 1-5 miss) | Walk PPID chain (max depth 10) matching known CLI executable basenames (`opencode`, `claude`, `codex`, `kiro-cli`, `gemini`, `agy`, `copilot`, `aider`, `goose`); skip generic IDE shells (`code`, `electron`) unless unambiguously CLI-agent. | **`model=unknown`** | `kiro-cli model=unknown source=process` | OS-specific adapter (Linux `/proc`, macOS `ps`, Windows skipped/best-effort) |
| **7** | **Last-resort fallback** | None detected | None | `aw set` (with structured `actor_source="fallback"`) | Portable |

**Why Rung 4 (subprocess env) sits ABOVE Rung 5 (`.aw/config/local.json`):** A developer may configure `default_actor: "human/alice"` in `.aw/config/local.json` for their own manual CLI usage. When Claude Code or Codex runs inside that same checkout, the agent's subprocess env (`CLAUDECODE=1`) MUST win over the human's machine-local default; otherwise every agent action would be falsely attributed to the human! Conversely, `AW_ACTOR` (Rung 2, per-session env) sits ABOVE Rung 4 so an operator can explicitly override detection for a specific terminal or wrapper session.

#### Deterministic Host Tie-Breaking (Nested Agents)

When a user launches one agent from inside another (for example, running `codex` or `claude` inside Cursor's integrated terminal, or `aw agy run` inside VS Code), multiple markers can coexist in `os.environ`. Handle collisions deterministically:

1. **Runner-injected `AW_RUNNER` (Rung 3) beats ambient host env (Rung 4):** If `aw oc run` was started from inside Cursor's terminal, `CURSOR_TRACE_ID` may leak into the child environment, while `AW_RUNNER="aw oc run"` names the actual innermost orchestrator.
2. **Agent-execution markers beat IDE-terminal markers:** Always check CLI/agent markers (`CLAUDECODE`, `CODEX_THREAD_ID`, `CODEX_SANDBOX`, `ANTIGRAVITY_AGENT`, `GEMINI_CLI`, `OPENCODE`, `CURSOR_AGENT`, `WINDSURF_CASCADE_TERMINAL`, `CLINE_ACTIVE`, `COPILOT_CLI`) before generic `AI_AGENT` / `AGENT`, and never let `TERM_PROGRAM=vscode` override any agent marker.
3. **Record ambiguity rather than hiding it:** If two distinct, peer-level agent markers are simultaneously present (e.g., both `CLAUDECODE=1` and `CODEX_THREAD_ID=...` because Claude invoked `codex exec`), pick the more specific/innermost signal deterministically (or inspect immediate parent process to break the tie) and emit a diagnostic / structured metadata field `ambiguous_hosts=["claude-code", "codex"]` in JSON/agent output.

---

### 2.4 Python Standard-Library Implementation Guidance

#### Architecture: Single Centralized Resolver

Create one zero-dependency leaf module, e.g. `agent_workflows/actor_identity.py`, exposing a pure data object and a single entry point:

```python
@dataclass(frozen=True)
class ResolvedActor:
    actor: str                    # History-safe string passing attention_contract.actor_refusal
    host: Optional[str]           # Normalized host slug or None
    model: Optional[str]          # Normalized model token, "unknown", or None
    source: str                   # Closed provenance enum: explicit|env-actor|runner|hook|env-host|local-config|process|fallback
    signals: Tuple[str, ...]      # Env var names / process names consulted (never raw secret values)
    ambiguous_hosts: Tuple[str, ...] = ()

def resolve_actor(
    explicit: Optional[str] = None,
    *,
    env: Optional[Mapping[str, str]] = None,
    local_config: Optional[Mapping[str, Any]] = None,
    fallback: str = "aw set",
    allow_process_probe: bool = True,
    include_source_tag: bool = True,
    proc_ancestors: Optional[Callable[[], Sequence[str]]] = None,
) -> ResolvedActor: ...
```

#### Wiring Points in `agent-workflows`

Reuse `resolve_actor()` across every actor-recording call site (eliminating duplicated `or "aw set"` expressions):
- `agent_workflows/status_set.py` (currently lines 1518, 2632, 4403, 5038, 5567, 6700, plus `_delegate_plan_executed_to_finalize` at line 3737).
- `agent_workflows/ipd_lifecycle.py` (`aw ipd begin`, `aw ipd finalize`, orchestrator rollup) - note the policy choice: `begin`/`finalize` should continue to reject `source == "fallback"` (`"aw set"`), and maintainers can decide via config whether `source == "env-host"` with `model=unknown` is accepted or warned on `finalize`.
- `agent_workflows/artifact_adopt.py` (lines 1645, 2032, 2566 - `--allow-leaks` override actor).
- `agent_workflows/git_commit_helper.py` (consolidate `resolve_agent_model` and `resolve_agent_runner` so `aw commit` and `aw set` share one single source of truth).
- `agent_workflows/runners/{oc,agy,codex,kiro}.py` (keep emitting `AW_RUNNER` and `AW_AGENT_MODEL`; add `AW_ACTOR_SOURCE=runner`).

#### Fast, Side-Effect-Free Standard-Library Techniques

1. **Fast path (Rungs 1-5): Pure `os.environ` + cached JSON read (< 0.1 ms, zero subprocesses).**
   - Always accept an injectable `env: Mapping[str, str]` parameter (defaulting to `os.environ`) so unit tests never mutate global process state and run deterministically under `pytest-randomly`.
   - Never read or store secret-bearing env vars (never inspect `*_API_KEY`, `*_TOKEN`, `*_PASSWORD`, `ANTIGRAVITY_CSRF_TOKEN`, etc.). Only check exact allowlisted variable names!
   - Sanitize every resolved token through the shared parenthesis/colon/control-char sanitizer (`runner_shared._actor_token` / `attention_contract.actor_refusal`) before returning.
2. **Process Ancestry Probe (Rung 6, executed ONLY when Rungs 1-5 find nothing):**
   - **Linux:** Read `/proc/<pid>/stat` (parse `ppid` carefully after the *last* `)` in the `comm` field, because process names can contain spaces or parentheses!) and `/proc/<pid>/comm` (and optionally `/proc/<pid>/cmdline` split on `\x00`, capped at 4096 bytes). Pure file reads in Python stdlib: ~0.3-1.0 ms for 10 hops, zero subprocess spawns.
   - **macOS (Darwin):** `/proc` does not exist. Either run a single bounded `ps -o pid=,ppid=,comm=` or `ps -p <pid> -o ppid=,comm=` call via `subprocess.run(..., timeout=0.5, capture_output=True, text=True)` (one process spawn only on fallback; ~5-15 ms), or call `libproc` via `ctypes` (fragile across macOS SDK versions; `ps` with a short timeout is far more maintainable and fails closed on `TimeoutExpired`/`OSError`).
   - **Windows:** No `/proc` and no POSIX `ps`. Calling `wmic` is deprecated/removed on modern Windows 11, and spawning PowerShell (`Get-CimInstance`) costs 300-800 ms - unacceptable for a CLI invocation. Using `ctypes` (`kernel32.CreateToolhelp32Snapshot` + `Process32FirstW`/`Process32NextW`) works in pure stdlib in ~5 ms, OR simply skip Rung 6 on Windows and rely on Rungs 1-5 (env vars + `local.json`), documenting the limitation cleanly.
   - **Cross-platform rule:** Wrap Rung 6 in a strict `try/except (OSError, ValueError, subprocess.SubprocessError)` and hard hop cap (`max_depth=10`, cycle guard via `visited: set[int]`). Process probing must NEVER crash, hang, or slow down a command.

---

### 2.5 Relationship to Process Adherence and Post-Hoc Detection

Auto-derived actor identity is a force multiplier for two adjacent pillars of `agent-workflows`, provided its limits are kept explicit:

1. **Complementing Agent Process Adherence:**
   - **Cognitive-load reduction:** Every mandatory CLI flag an agent has to remember (`--actor`, `--message`, `--from-backlog`, `--apply`) is a failure mode. Moving attribution from "agent remembers `--actor` on every call" to "CLI derives host/runner automatically from environment" eliminates an entire class of routine compliance failures on `aw set`, `aw backlog set`, `aw specs set`, and `aw ipd set`.
   - **Removing self-reporting drift:** Agents frequently invent inconsistent spellings across turns (`Claude Opus`, `claude-code (opus)`, `Antigravity/Gemini`) that either fail `actor_refusal` (parentheses) or fragment analytics. Auto-derivation normalizes host slugs and key=value syntax centrally.
   - **What it does NOT replace:** Agents still need workflow discipline for substantive fields the environment cannot know (human-meaningful `--message` summaries, scope acknowledgements, test evidence, and explicit approval boundaries).

2. **Complementing Post-Hoc Detection (`ipd_lint.py`, `aw check`, `gate_drop_audit.py`):**
   - **Raising signal-to-noise on generic actors:** Today, `"aw set"` appears on legitimate agent runs whenever `--actor` is omitted, making `"aw set"` a noisy signal. Once auto-derivation populates `source=runner` / `source=env-host` automatically, any remaining `"aw set"` entry (or `source=fallback`) becomes a high-signal indicator of either an unconfigured direct human edit, a stripped/anomalous environment, or a manual bypass.
   - **Making provenance auditable:** Recording `source=<provenance>` in workflow history (and structured schema-2 metadata event logs) lets post-hoc audits distinguish:
     - Runner-orchestrated actions (`source=runner`),
     - Ad-hoc agent actions (`source=env-host`),
     - Explicitly typed or self-declared actions (`source=explicit`),
     - Unattributed fallbacks (`source=fallback`).
   - **Cross-checking anomalies:** Post-hoc detectors can correlate `## Workflow history` actor provenance with Git commit trailers (`AW-Run`, `AW-Runner`, `GIT_COMMITTER_NAME` from `agent_workflows/git_commit_helper.py`). For example, a commit carrying `AW-Runner: aw oc run` whose history line claims `source=explicit` with a completely different host/model is a visible discrepancy worth flagging - still heuristic, not cryptographic proof, but materially harder to miss accidentally.

---

## 3. Trade-offs & Risks (Trust, Spoofability, and Provenance Labeling)

### 3.1 Trust Boundary: Attribution, Never Authentication

An environment-derived or self-reported actor is **advisory attribution** ("which tool/session most likely ran this command in good faith"). It is **NOT authentication, authorization, or non-repudiation**:

- **Same-user process boundary:** Any process running as the same OS user (including an AI agent executing a shell command, a malicious dependency, or a human at a terminal) can execute `CLAUDECODE=1 AW_AGENT_MODEL=fake-model aw set ...` or pass `--actor "human/maintainer"` freely.
- **No cryptographic binding:** Neither `os.environ`, nor `/proc/<pid>/comm`, nor `.aw/config/local.json` is signed or kernel-attested to a remote LLM provider session.
- **Therefore, `agent-workflows` MUST NEVER use derived actor identity to grant privileges:**
  - Never use a derived actor to satisfy `--by-human` or approve a spec/plan.
  - Never use a derived actor to bypass `ipd_lifecycle` gates, leak checks (`--allow-leaks`), or release gates.
  - Never treat `source=runner` or `source=env-host` as proof against a deliberate adversary. (This matches the explicit security disclaimer in the emerging `AI_AGENT` convention and the existing comment in `agent_workflows/git_commit_helper.py` lines 290-292: *"an environment variable is a selector a same-user process can set, so a trailer is a consistency record, not tamper-proof provenance."*)

### 3.2 Signal Trust Classification

| Classification | Signals | Failure / Spoofing Profile | Permitted Use |
| :--- | :--- | :--- | :--- |
| **Documented-and-Stable** | `CLAUDECODE=1`, `CLAUDE_CODE_CHILD_SESSION=1`, `CLAUDE_ENV_FILE` (Claude Code); `GEMINI_CLI=1` (Gemini CLI); `AW_RUNNER` + `AW_AGENT_MODEL` (`agent-workflows` internal contract); `SessionStart` hook JSON stdin (Claude Code, Cursor). | Low breakage risk across host upgrades; trivially spoofable by any same-user shell command. | Primary host-detection & runner-attribution rungs. |
| **Observed-but-Undocumented (Fragile)** | `ANTIGRAVITY_AGENT=1`, `ANTIGRAVITY_LS_VERSION` (Antigravity); `CODEX_THREAD_ID`, `CODEX_SANDBOX`, `CODEX_CI` (Codex CLI); `OPENCODE=1`, `OPENCODE_CLIENT`, `OPENCODE_SESSION_ID` (OpenCode); `CURSOR_AGENT`, `CURSOR_TRACE_ID` (Cursor); `WINDSURF_CASCADE_TERMINAL=1`, `CODEIUM_EDITOR_APP_ROOT` (Windsurf); `CLINE_ACTIVE` (Cline); `COPILOT_CLI`, `GITHUB_COPILOT_*` (Copilot); `TERM_PROGRAM=kiro` (Kiro); parent-process executable names. | Moderate-to-high breakage risk (vendors rename or remove internal env vars without notice); trivially spoofable; IDE markers can misclassify human terminal use. | Secondary/adapter host-detection rungs; isolate in one declarative table so updates are 1-line fixes; always tag `source=env-host` or `source=process`. |
| **Self-Asserted (Spoofable / Stale-Prone)** | CLI `--actor`; `AW_ACTOR`; `AI_AGENT` / `AGENT`; `.aw/config/local.json`; operator input overrides (`ANTHROPIC_MODEL`, `GEMINI_MODEL`, `COPILOT_MODEL`). | Fully caller-controlled; input overrides frequently go stale on mid-session model switches or leak from `~/.zshrc` into unrelated hosts. | Explicit overrides (`source=explicit`, `source=env-actor`, `source=local-config`) or opt-in model hints (`source=env-host+model-hint`), never unlabelled live truth. |

### 3.3 Recommended Provenance Labeling

Label provenance in **both** places `agent-workflows` writes actor data:

1. **In Markdown `## Workflow history` lines (parenthesis-free `key=value`):**
   - Because `agent_workflows/attention_contract.py::actor_refusal` rejects `(` and `)`, render provenance as a trailing `source=<tag>` token:
     - Explicit CLI: `opencode model=claude-opus-4-6 source=explicit` (or bare explicit string if user already passed a custom value, while recording `source: "explicit"` in structured event metadata).
     - `aw` runner turn: `aw oc run model=claude-opus-4-6 source=runner`
     - Session hook bridge: `claude-code model=claude-sonnet-4-6 source=hook`
     - Host env only (model unavailable): `claude-code model=unknown source=env-host`
     - Process ancestry only: `kiro-cli model=unknown source=process`
     - Machine-local default: `human/alice source=local-config`
     - Fallback (no signals): `aw set` (kept exact so `ipd_lint.py::_GENERIC_ACTORS` continues rejecting unattributed terminal executions without regression).
2. **In Schema-2 Structured Event Metadata (`actor` dict in sidecar/metadata logs):**
   - Store structured fields alongside the rendered string:
     ```json
     {
       "tool": "aw set",
       "actor": "claude-code model=unknown source=env-host",
       "host": "claude-code",
       "model": "unknown",
       "source": "env-host",
       "signals": ["CLAUDECODE"]
     }
     ```
   - This keeps human markdown lines readable while giving `aw check`, `aw runs analyze`, and `gate_drop_audit.py` clean machine-parseable fields without regex gymnastics.

### 3.4 Key Operational Risks & Mitigations

| Risk | Mechanism | Mitigation |
| :--- | :--- | :--- |
| **Stale env leakage in long-lived shells / `tmux`** | A user launches a `tmux` server from inside Claude Code or Cursor; later human shells inherit `CLAUDECODE=1` or `CURSOR_TRACE_ID`. | Document clearly; allow `AW_ACTOR=human/<name>` or `AW_ACTOR_AUTO=0` override; prefer `CLAUDE_CODE_CHILD_SESSION=1` where available to narrow scope. |
| **Human inside IDE terminal misattributed as AI agent** | Checking `TERM_PROGRAM=vscode` or `TERM_PROGRAM=kiro` fires when a human manually runs `aw` inside the IDE terminal. | Exclude `TERM_PROGRAM=vscode` entirely from agent detection; only treat agent-execution-scoped markers (`CURSOR_AGENT`, `WINDSURF_CASCADE_TERMINAL`, `CLAUDECODE`, etc.) as `env-host`. |
| **Downstream parser breakage (`actor_refusal`, `model_from_actor`, `_GENERIC_ACTORS`)** | Introducing parentheses `(env-derived)` breaks `actor_refusal` immediately; changing `"aw set"` fallback to `"aw set source=fallback"` would bypass `_GENERIC_ACTORS` exact-match checks in `ipd_lint.py`! | Keep parenthesis-free `key=value` syntax; keep the Rung-7 fallback string literally `"aw set"` (or update `_GENERIC_ACTORS` / check `source == "fallback"` in the same change); keep `model=<token>` matching `git_commit_helper.model_from_actor()`. |
| **Secret leakage via signal logging** | Logging raw values of unknown env vars could accidentally persist session tokens or user paths into repo history. | Allowlist ONLY safe variable names; record only signal *names* (e.g., `["CLAUDECODE"]`) in structured metadata, never raw values of session IDs, trace IDs, paths, or tokens (keeping `aw sanitize --agent` clean). |
| **Vendor marker churn** | Undocumented vars (`ANTIGRAVITY_AGENT`, `CURSOR_TRACE_ID`, `OPENCODE=1`, `WINDSURF_CASCADE_TERMINAL`) can change between minor releases. | Centralize all host rules in one declarative table in `agent_workflows/actor_identity.py` with unit tests per host and support the emerging `AI_AGENT` standard so vendors adopting it work automatically with zero code changes. |

---

## 4. Open Questions / Unverified Claims & Sequenced Recommendations

### 4.1 Open Questions & Unverified / Fast-Moving Claims

1. **Kiro CLI (`kiro-cli`) subprocess env marker (`[partially unverified]`):** Public Kiro documentation (`kiro.dev/docs/cli/...`, accessed 2026-12-29) documents config-input variables (`KIRO_HOME`, `KIRO_DEFAULT_SETTINGS`, `KIRO_API_KEY`) and isolated hook execution, but does **not** document a guaranteed subprocess marker like `KIRO_AGENT=1` or `KIRO_CLI=1`. Whether `kiro-cli` v3+ injects any undocumented marker into shell tool subprocesses should be verified empirically by running `env` inside a live `kiro-cli` turn before hardcoding a Kiro env rule (until verified, Kiro relies on `AW_RUNNER` under `aw kiro run`, `TERM_PROGRAM=kiro` if verified as agent-only, or parent-process `kiro-cli`).
2. **OpenCode bash-tool marker stability (`[partially unverified]`):** Community detectors (`sunsided/detect-coding-agent`) check `OPENCODE=1` and `OPENCODE_SESSION_ID`, and OpenCode docs reference `OPENCODE_CLIENT` (defaulting to `cli`), but OpenCode's official docs do not publish a formal subprocess-marker stability guarantee. Maintainers should verify exact exported vars against the pinned OpenCode version used in CI (`OBSERVED_OPENCODE_VERSION` in `agent_workflows/stall_progress.py`).
3. **Antigravity (`agy`) marker stability:** `ANTIGRAVITY_AGENT=1` was verified empirically in this workspace on 2026-12-29, but is not yet backed by a public stability specification from Google. Treat it as `observed-undocumented` and keep `AW_RUNNER` + `AW_AGENT_MODEL` as the higher-precedence rung for `aw agy run`.
4. **Policy decision for `aw ipd begin` / `aw ipd finalize` on `model=unknown`:** Should terminal plan transitions (`aw ipd begin`, `aw ipd finalize`) accept an auto-derived `claude-code model=unknown source=env-host` (with an advisory warning to pass `--actor` or configure a session hook), OR continue failing closed unless a non-unknown model is present? Accepting `host model=unknown source=env-host` removes friction for ad-hoc agents while still rejecting `"aw set"` (`source=fallback`); failing closed forces higher model completeness at the cost of extra round-trips. Maintainers should decide this explicitly before wiring `ipd_lifecycle.py`.
5. **Whether explicit `--actor` should carry `source=explicit` in markdown history:** Appending `source=explicit` to every user-supplied `--actor` makes every history line uniformly tagged, but alters existing golden tests and makes human-typed strings slightly noisier. A clean compromise is: keep explicit `--actor` text verbatim in the markdown line (recording `"source": "explicit"` in structured schema-2 metadata), and append `source=<tag>` in markdown whenever the actor was **auto-derived** (`source=runner`, `source=env-actor`, `source=hook`, `source=env-host`, `source=local-config`, `source=process`).
6. **`AI_AGENT` standard convergence:** The `AI_AGENT` environment-variable convention (supported by `@vercel/detect-agent` and `sunsided/detect-coding-agent`) is actively evolving. Parsing `AI_AGENT` as a portable fallback slug (`^[A-Za-z0-9_.-]{1,64}$`) future-proofs `aw` without coupling to any single vendor.

### 4.2 Prioritized, Sequenced Implementation Recommendations

Maintainers can turn this research directly into four small, sequential Implementation Plan Documents (IPDs):

- **Phase 1 (Immediate, Highest ROI, Zero Fragility): Single `actor_identity.py` Resolver + `AW_ACTOR` / `AW_RUNNER` / `AW_AGENT_MODEL` Wiring**
  - Create `agent_workflows/actor_identity.py` implementing `ResolvedActor`, `resolve_actor()`, parenthesis-free sanitization (`actor_refusal`-clean), and Rungs 1-3 + 5 + 7 (`--actor` > `AW_ACTOR` > `AW_RUNNER` + `AW_AGENT_MODEL` > `.aw/config/local.json` `default_actor` > `"aw set"`).
  - Wire `status_set.py` (`aw set`, `aw ipd set`, `aw specs set`, `aw backlog set`, `aw prompts set`), `artifact_adopt.py`, and `git_commit_helper.py` to call `resolve_actor()`.
  - Record structured `host`, `model`, `source`, and `signals` in schema-2 metadata event logs.
  - **Outcome:** Every `aw oc run`, `aw agy run`, `aw kiro run`, and `aw codex run` session immediately gets full, honest `host + model` attribution on every `aw` mutation with zero agent effort and zero vendor-env fragility.

- **Phase 2 (Portable Ad-Hoc Agent Detection): Declarative Host Env Table (Rung 4)**
  - Add the declarative host-detection table to `actor_identity.py` covering `CLAUDECODE` / `CLAUDE_CODE_CHILD_SESSION`, `CODEX_THREAD_ID` / `CODEX_SANDBOX` / `CODEX_CI`, `ANTIGRAVITY_AGENT`, `GEMINI_CLI`, `OPENCODE` / `OPENCODE_CLIENT`, `CURSOR_AGENT` / `CURSOR_TRACE_ID`, `WINDSURF_CASCADE_TERMINAL`, `CLINE_ACTIVE`, `COPILOT_CLI` / `GITHUB_COPILOT_*`, plus generic `AI_AGENT` / `AGENT`.
  - Default model to `model=unknown` (`source=env-host`); never read static vendor config files to guess live models.
  - Add deterministic tie-breaking and `ambiguous_hosts` diagnostics for nested agents.
  - Add `aw doctor` / `aw actor` diagnostic command (read-only) so operators can inspect what `aw` currently resolves and which signals fired.

- **Phase 3 (Optional Model-Bridge Adapters & Lifecycle Integration):**
  - Document and optionally scaffold (via `aw setup-repo`) opt-in host hooks that bridge live session model into `AW_AGENT_MODEL` + `AW_ACTOR_SOURCE=hook`:
    - Claude Code `SessionStart` hook reading `.model` from `stdin` JSON and appending `export AW_AGENT_MODEL=...` to `$CLAUDE_ENV_FILE`.
    - Cursor `sessionStart` hook and OpenCode `shell.env` plugin adapter (where supported).
  - Resolve Open Question #4 and wire `ipd_lifecycle.py` (`begin` / `finalize`) and `ipd_lint.py` (`_GENERIC_ACTORS` / IPD-S406) to recognize provenance tags and treat `source=fallback` cleanly.

- **Phase 4 (Bounded Parent-Process Fallback & Post-Hoc Cross-Checks):**
  - Add Rung 6 bounded parent-process ancestry probing (Linux `/proc` first, macOS bounded `ps` fallback, clean no-op on Windows) strictly as a last-chance fallback before `"aw set"`, targeting CLI hosts without env markers (such as `kiro-cli`).
  - Extend post-hoc audit tools (`tools/gate_drop_audit.py`, `aw check`) to report provenance distributions (`source=runner` vs `source=env-host` vs `source=explicit` vs `source=fallback`) and flag cross-channel mismatches between Git trailers (`AW-Runner`) and history actors.

---

## 5. Sources & References

### External Vendor Documentation & Ecosystem References (Accessed 2026-12-29)

1. **Anthropic - Claude Code Environment Variables:** `https://code.claude.com/docs/en/env-vars` (accessed 2026-12-29) - documents `CLAUDECODE=1`, `CLAUDE_CODE_CHILD_SESSION`, `ANTHROPIC_MODEL`, and subprocess env inheritance.
2. **Anthropic - Claude Code Hooks Reference:** `https://code.claude.com/docs/en/hooks` (accessed 2026-12-29) - documents `SessionStart` hook JSON stdin payload (including `model`, `session_id`, `source`) and `CLAUDE_ENV_FILE` persistence into subsequent Bash calls.
3. **Anthropic - Claude Code Status Line:** `https://code.claude.com/docs/en/statusline` (accessed 2026-12-29) - documents JSON stdin delivery of `.model.id` / `.model.display_name` to statusline scripts (confirming model is not an env var).
4. **OpenAI - Codex CLI Repository:** `https://github.com/openai/codex` (accessed 2026-12-29) - source for `CODEX_THREAD_ID`, `CODEX_SANDBOX`, `CODEX_SANDBOX_NETWORK_DISABLED`, `CODEX_CI`, `CODEX_MANAGED_BY_*`, and `shell_environment_policy`.
5. **OpenCode - Official Documentation & Repository:** `https://opencode.ai/docs` and `https://github.com/anomalyco/opencode` (accessed 2026-12-29) - documents `opencode.json`, `OPENCODE_CONFIG*`, `OPENCODE_CLIENT`, plugin discovery (`.opencode/plugins/`), and shell/subprocess configuration.
6. **Google - Gemini CLI Repository & Documentation:** `https://github.com/google-gemini/gemini-cli` and `https://geminicli.com/docs` (accessed 2026-12-29) - documents `GEMINI_CLI=1` in `run_shell_command`, `GEMINI_MODEL`, and hook environment variables (`GEMINI_SESSION_ID`, `GEMINI_PROJECT_DIR`, `GEMINI_CWD`).
7. **Google - Antigravity Documentation:** `https://antigravity.google` (accessed 2026-12-29) and live empirical observation inside an `agy` subprocess on 2026-12-29 (`ANTIGRAVITY_AGENT='1'`, no vendor model env var).
8. **Cursor - Agent Hooks Documentation:** `https://cursor.com/docs/agent/hooks` and `https://cursor.com/docs/hooks` (accessed 2026-12-29) - documents `.cursor/hooks.json`, `sessionStart` JSON stdin, and `CURSOR_PROJECT_DIR`.
9. **Kiro - CLI & Hooks Documentation:** `https://kiro.dev/docs/cli/hooks` and `https://kiro.dev/docs/hooks` (accessed 2026-12-29) - documents `KIRO_HOME`, `KIRO_DEFAULT_SETTINGS`, isolated hook execution, and JSON stdin payloads for `PreToolUse` / `SessionStart` / `agentSpawn`.
10. **GitHub - Copilot CLI Documentation & Ecosystem:** `https://docs.github.com/en/copilot` and `https://github.com/github/copilot-cli` (accessed 2026-12-29) - documents `COPILOT_MODEL`, `COPILOT_HOME`, `COPILOT_GITHUB_TOKEN`, and CLI automation flags.
11. **Cline Repository:** `https://github.com/cline/cline` (accessed 2026-12-29) - community tracking of `CLINE_ACTIVE` terminal detection marker.
12. **Cross-Agent Detection Libraries & `AI_AGENT` Convention:**
    - `https://github.com/sunsided/detect-coding-agent` (accessed 2026-12-29) - Rust detection catalog covering `CLAUDECODE`, `CLAUDE_CODE_CHILD_SESSION`, `OPENCODE`, `OPENCODE_SESSION_ID`, `CODEX_THREAD_ID`, `CODEX_SANDBOX`, `CODEX_CI`, `CURSOR_AGENT`, `CURSOR_TRACE_ID`, `GEMINI_CLI`, `GOOSE_PROVIDER`/`GOOSE_MODEL`, `GITHUB_COPILOT_*`, `AI_AGENT`, and `AGENT`.
    - `https://github.com/vercel/detect-agent` (accessed 2026-12-29) - Vercel utility tracking `AI_AGENT` and vendor-specific agent markers.

### `agent-workflows` Repository Files Verified Directly (2026-12-29)

- `agent_workflows/attention_contract.py` (`actor_refusal`, `ACTOR_PARENTHESIS_REMEDY`) - enforces non-empty, parenthesis-free actor strings in `## Workflow history`.
- `agent_workflows/git_commit_helper.py` (`RUNNER_ENV`, `AGENT_MODEL_ENV`, `resolve_agent_model`, `resolve_agent_runner`, `model_from_actor`, `sanitize_agent_model`) - existing runner/model env contract (`AW_RUNNER`, `AW_AGENT_MODEL`) and honesty statement on env-var non-provenance.
- `agent_workflows/runner_shared.py` (`driver_actor`, `_actor_token`) - existing parenthesis-free `key=value` actor composition for runners.
- `agent_workflows/status_set.py` (actor fallbacks and `_delegate_plan_executed_to_finalize`) - current `"aw set"` fallback sites and typed-adapter actor handling.
- `agent_workflows/ipd_lint.py` (`_HISTORY_ATTRIB_RE`, `_GENERIC_ACTORS`) - post-transition attribution lint rejecting `"aw set"` and `"aw set, --by-human"`.
- `agent_workflows/ipd_lifecycle.py` (`begin`, `finalize`) - fail-closed `--actor` gates for terminal plan execution.
- `agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, `agent_workflows/runners/codex.py`, `agent_workflows/runners/kiro.py` - existing runner env-export and `driver_actor` implementations.
- `agent_workflows/engine.py` and `agent_workflows/run_analytics_wizard.py` - tracked `.aw/config/project.json` vs untracked machine-local `.aw/config/local.json` boundary.
