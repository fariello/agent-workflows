---
id: 24pec-jum74
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/24pec-jum74.jsonl; use `aw show 24pec-jum74`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Use argv_tokens[-1] for single-token CLI host resolution

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Fix `agent_workflows/runner_shared.py::resolve_cli_host` and `agent_workflows/runner_shared.py::execute_item_core` so a `HostLabels` descriptor with a single command-line interface (CLI) token in `argv_tokens` resolves to `argv_tokens[-1]` instead of falling back to `host_labels.id`. This Implementation Plan Document (IPD) implements graduated backlog item `82kik-nej39` so capability detection, per-state profile inference, and `RUN-HOST-CAPABILITY` recovery messages receive the real CLI host noun (`'opencode'`, `'antigravity'`, `'kiro'`, `'codex'`, or a custom single-token noun) instead of a driver identifier (`'kiro_runipd'`, `'codex_runipd'`, or `'custom_runipd'`). It also adds behavioral regression tests in `tests/test_single_token_cli_host.py`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Update CLI host resolution in runner_shared.py

- [x] E-01 Update `agent_workflows/runner_shared.py::resolve_cli_host` to select `str(effective_labels.argv_tokens[-1]).strip()` whenever `effective_labels` is not `None`, `effective_labels.argv_tokens` is non-empty, and that stripped token is non-empty, falling back to `str(effective_labels.id)` only when `argv_tokens` is empty or yields a blank last token, and falling back to `str(host or "opencode")` when `effective_labels` is `None`. In `agent_workflows/runner_shared.py::execute_item_core`, replace the inline `len(host_labels.argv_tokens) > 1` ternary in the host-capability preflight block with `cli_host = resolve_cli_host(labels=host_labels)` and update the adjacent comment and `resolve_cli_host` docstring. Leave `agent_workflows/host_sandbox_profile.py` and all other `argv_tokens` call sites unchanged.
  - Depends on: none
  - Expected outcome: `resolve_cli_host` returns `'opencode'` for `OC_HOST_LABELS`, `'antigravity'` for `AGY_HOST_LABELS`, `'kiro'` for `KIRO_HOST_LABELS`, `'codex'` for `CODEX_HOST_LABELS`, and `'custom'` for a single-token custom `HostLabels` descriptor (`id='custom_runipd'`, `argv_tokens=('custom',)`), falling back to `host_labels.id` only when `argv_tokens` is empty or blank. `execute_item_core` delegates `cli_host` computation to `resolve_cli_host(labels=host_labels)`. Both `python3 -m ruff check --select F agent_workflows/runner_shared.py` and `python3 -m mypy agent_workflows/runner_shared.py` exit `0`.
  - Execution state: performed

### Task group 2: Add behavioral regression tests in tests/test_single_token_cli_host.py

- [x] E-02 Create `tests/test_single_token_cli_host.py` marked with `pytestmark = pytest.mark.core` with behavioral regression tests covering the five scenarios specified in `## Proposed changes` Section 2: direct `resolve_cli_host` matrix, `initialize_run_core` capability-detection host argument, `initialize_run_core` unmocked per-state profile resolution for Kiro and Codex, and `execute_item_core` capability-preflight refusal for single-token and multi-token hosts. Assert only on observable return values, captured arguments, persisted `state.json` fields, item refusals, and `events.jsonl` entries, with zero source-inspection assertions.
  - Depends on: E-01
  - Expected outcome: Every test in `tests/test_single_token_cli_host.py` passes via `python3 -m pytest tests/test_single_token_cli_host.py -v`, verifies observable behavior only, and `python3 -m ruff check --select F tests/test_single_token_cli_host.py` exits `0`.
  - Execution state: performed

### Task group 3: Run static checks, test suites, and repository integrity gates

- [x] E-03 Run the static checks (`ruff`, `mypy`), targeted pytest suites, bare `python3 -m pytest` (with `aw suite` corroboration if the core-tier wall-time budget triggers under host load), and repository integrity gates (`aw check meta`, `aw check release-gates`, and `aw sanitize --agent`) listed in `## Required tests / validation`.
  - Depends on: E-01, E-02
  - Expected outcome: Every command listed in `## Required tests / validation` exits `0` with zero failures.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/runner_shared.py::HostLabels` defines the four shipped host descriptors with `argv_tokens` ordered from short alias to canonical CLI noun when multiple tokens exist:
  - `OC_HOST_LABELS`: `id="oc_runipd"`, `argv_tokens=("oc", "opencode")`;
  - `AGY_HOST_LABELS`: `id="agy_runipd"`, `argv_tokens=("agy", "antigravity")`;
  - `KIRO_HOST_LABELS`: `id="kiro_runipd"`, `argv_tokens=("kiro",)`;
  - `CODEX_HOST_LABELS`: `id="codex_runipd"`, `argv_tokens=("codex",)`.
- Across the entire repository, only two sites guard `argv_tokens` with `len(...) > 1` and index `argv_tokens[1]`: `agent_workflows/runner_shared.py::resolve_cli_host` and the host-capability preflight block in `agent_workflows/runner_shared.py::execute_item_core`. All other consumers of `argv_tokens` (`agent_workflows/run_dashboard.py::_run_host`, `agent_workflows/runners_monitor.py`, `agent_workflows/runner_shared.py::detect_driver_command`, and `agent_workflows/runner_shared.py`'s short host-token helpers) intentionally read `argv_tokens[0]` or membership in `argv_tokens` and do not require changes.
- `agent_workflows/runner_shared.py::_initialize_run_core_once` calls `resolve_cli_host(labels=labels, host=host)` and passes the returned `cli_host` to two downstream consumers: `agent_workflows/host_sandbox_profile.py::detect_host_capabilities` and `agent_workflows/runner_profiles.py::state_profile_for_action` (followed by `agent_workflows/runner_profiles.py::canonical_runner`).
- `agent_workflows/runner_shared.py::execute_item_core` guarantees `assert host_labels is not None` before the host-capability preflight block, then passes `cli_host` to `agent_workflows/runner_shared.py::ensure_frozen_host_capabilities` (`ensure_frozen_host_capabilities(state, cli_host, run_dir=run_dir)`) and `agent_workflows/host_sandbox_profile.py::preflight_host_capabilities` (`preflight_host_capabilities(contract_action, caps, host=cli_host, item=item_id)`).
- `agent_workflows/host_sandbox_profile.py::_canonical_capability_host` normalizes `'kiro_runipd'` and `'codex_runipd'` defensively, and `agent_workflows/host_sandbox_profile.py::preflight_host_capabilities` special-cases `'kiro_runipd'` (but not `'codex_runipd'` or any other single-token host). Existing tests in `tests/test_host_sandbox_profile.py::KiroDriverProbeTests.test_unqualified_or_v2_kiro_still_refuses_execute_despite_driver_probes` and `tests/test_host_sandbox_profile.py::CodexDriverProbeTests.test_detect_host_capabilities_for_codex_and_codex_runipd` explicitly require that direct normalization to remain intact.
- `agent_workflows/runner_profiles.py::RUNNER_REGISTRY` registers `'oc'` (alias `'opencode'`), `'agy'` (alias `'antigravity'`), `'kiro'` (alias `'kiro-cli'`), and `'codex'` (alias `'openai-codex'`). It does not register `'kiro_runipd'` or `'codex_runipd'`.
- Bare `python3 -m pytest` selects tests marked `pytest.mark.core` and enforces the repository core-tier wall-time budget. Do not pass `-n0`, an extra `-q`, or `-p no:randomly`. Tests must assert on observable outcomes rather than source inspection.
- Code citations use repository-relative paths and symbol names (`path::Symbol`), without standalone line numbers (`IPD-C801`).

## Findings

| Finding | Location | Evidence | Impact |
| --- | --- | --- | --- |
| `resolve_cli_host` checks `len(effective_labels.argv_tokens) > 1` and falls back to `effective_labels.id` for every single-token `HostLabels`. | `agent_workflows/runner_shared.py::resolve_cli_host` | Reproduced directly at HEAD: `resolve_cli_host(labels=KIRO_HOST_LABELS)` returns `'kiro_runipd'`, `resolve_cli_host(labels=CODEX_HOST_LABELS)` returns `'codex_runipd'`, and `resolve_cli_host(labels=custom)` with `argv_tokens=('custom',)` returns `'custom_runipd'`. | Every caller of `resolve_cli_host` receives the internal driver identifier instead of the CLI host noun for Kiro, Codex, and any future single-token host. |
| `execute_item_core` duplicates the same `len(host_labels.argv_tokens) > 1` ternary instead of calling `resolve_cli_host`. | `agent_workflows/runner_shared.py::execute_item_core` | Reproduced directly at HEAD: `host_sandbox_profile.preflight_host_capabilities(ACTION_EXECUTE, HostSandboxCapabilities(), host='codex_runipd', item='tst001').message` renders `Host codex_runipd cannot enforce ... then run: aw codex_runipd run tst001`, and `'custom_runipd'` renders `aw custom_runipd run tst001`. | Capability detection and `RUN-HOST-CAPABILITY` recovery commands receive driver identifiers instead of runnable CLI host nouns for Codex and any custom single-token host (Kiro avoided broken text only because of a one-off `display_host` special case in `host_sandbox_profile.py`). |
| Per-state profile inference in `_initialize_run_core_once` silently fails for Kiro and Codex when unmocked because `cli_host` is `'kiro_runipd'` or `'codex_runipd'`. | `agent_workflows/runner_shared.py::_initialize_run_core_once`, `agent_workflows/runner_profiles.py::canonical_runner` | Reproduced directly at HEAD: `runner_profiles.canonical_runner('kiro_runipd')` and `canonical_runner('codex_runipd')` both raise `ProfileSchemaError` (`unknown runner ...; version 3 registers: agy, codex, kiro, oc`), whereas `'kiro'` and `'codex'` succeed. The surrounding `except Exception: pass` in `_initialize_run_core_once` swallows the error. `tests/test_codex_observability.py::TestCodexHostLabelsAndStateProfile` missed this defect because it mocked both `state_profile_for_action` and `canonical_runner`. | Fixing `resolve_cli_host` to return `argv_tokens[-1]` restores per-state profile inference for Kiro and Codex in `_initialize_run_core_once` without changing `runner_profiles.py`. |

## Proposed changes (ordered, validatable)

### 1. Use `argv_tokens[-1]` in `resolve_cli_host` and delegate `execute_item_core` to it (`E-01`)

1. In `agent_workflows/runner_shared.py::resolve_cli_host`, replace:
   ```python
   def resolve_cli_host(
       labels: HostLabels | None = None,
       host: str | None = None,
   ) -> str:
       """Derive the CLI host noun (e.g. 'opencode' or 'antigravity')."""
       effective_labels = labels if labels is not None else host_labels_for_driver_id(host)
       if (
           effective_labels is not None
           and effective_labels.argv_tokens
           and len(effective_labels.argv_tokens) > 1
       ):
           return str(effective_labels.argv_tokens[1])
       if effective_labels is not None:
           return str(effective_labels.id)
       return str(host or "opencode")
   ```
   with:
   ```python
   def resolve_cli_host(
       labels: HostLabels | None = None,
       host: str | None = None,
   ) -> str:
       """Derive the CLI host noun (e.g. 'opencode', 'antigravity', 'kiro', or 'codex')."""
       effective_labels = labels if labels is not None else host_labels_for_driver_id(host)
       if effective_labels is not None and effective_labels.argv_tokens:
           token = str(effective_labels.argv_tokens[-1]).strip()
           if token:
               return token
       if effective_labels is not None:
           return str(effective_labels.id)
       return str(host or "opencode")
   ```
2. In `agent_workflows/runner_shared.py::execute_item_core`, inside the host-capability preflight block (`if contract_action is not None:`), replace:
   ```python
   # Pass real CLI noun (host_labels.argv_tokens[1], e.g. 'opencode'/'antigravity')
   # rather than host_labels.id ('oc_runipd'/'agy_runipd') so recovery command runs (F-12).
   cli_host = (
       host_labels.argv_tokens[1]
       if host_labels.argv_tokens and len(host_labels.argv_tokens) > 1
       else host_labels.id
   )
   ```
   with:
   ```python
   # Pass real CLI noun (via resolve_cli_host / argv_tokens[-1], e.g.
   # 'opencode'/'antigravity'/'kiro'/'codex') rather than host_labels.id so capability
   # detection and RUN-HOST-CAPABILITY recovery commands use the CLI noun (F-12).
   cli_host = resolve_cli_host(labels=host_labels)
   ```
3. Leave `agent_workflows/host_sandbox_profile.py` and all other `argv_tokens` readers unchanged.

```mermaid
flowchart TD
    A["Caller (_initialize_run_core_once or execute_item_core) calls resolve_cli_host(labels, host)"] --> B{"labels is not None?"}
    B -->|Yes| C["effective_labels = labels"]
    B -->|No| D["effective_labels = host_labels_for_driver_id(host)"]
    C --> E{"effective_labels is not None and effective_labels.argv_tokens?"}
    D --> E
    E -->|Yes| F["token = str(effective_labels.argv_tokens[-1]).strip()"]
    F --> G{"token is non-empty?"}
    G -->|Yes| H["Return CLI host noun (opencode, antigravity, kiro, codex, or custom)"]
    G -->|No| I["Return str(effective_labels.id)"]
    E -->|No| J{"effective_labels is not None?"}
    J -->|Yes| I
    J -->|No| K["Return str(host or 'opencode')"]
    H --> L["Passed to detect_host_capabilities, state_profile_for_action, ensure_frozen_host_capabilities, and preflight_host_capabilities"]
```

### 2. Add behavioral regression tests in `tests/test_single_token_cli_host.py` (`E-02`)

Create `tests/test_single_token_cli_host.py` with `pytestmark = pytest.mark.core`:

1. **Direct `resolve_cli_host` matrix**:
   - Verify `resolve_cli_host(labels=...)` and `resolve_cli_host(host=...)` return `'opencode'` for `OC_HOST_LABELS` / `'oc_runipd'` / `'oc'`, `'antigravity'` for `AGY_HOST_LABELS` / `'agy_runipd'` / `'agy'`, `'kiro'` for `KIRO_HOST_LABELS` / `'kiro_runipd'` / `'kiro'`, and `'codex'` for `CODEX_HOST_LABELS` / `'codex_runipd'` / `'codex'`.
   - Verify a custom single-token descriptor (`KIRO_HOST_LABELS._replace(id="custom_runipd", argv_tokens=("custom",))`) returns `'custom'`.
   - Verify empty `argv_tokens=()` and whitespace-only `argv_tokens=("   ",)` fall back to `host_labels.id`.
   - Verify `resolve_cli_host(labels=None, host="unregistered_host")` returns `'unregistered_host'` and `resolve_cli_host(labels=None, host=None)` returns `'opencode'`.
2. **`initialize_run_core` capability-detection host argument**:
   - Build a temporary repository with one approved plan using `tests/repo_template.py::copy_template_repo` and `tests/record_builder.py::RecordBuilder`, and patch `agent_workflows/host_sandbox_profile.py::detect_host_capabilities` to capture its `host` argument and return `HostSandboxCapabilities()`.
   - Run `agent_workflows/runner_shared.py::initialize_run_core` with `prepare_only=True` for `KIRO_HOST_LABELS`, `CODEX_HOST_LABELS`, and a custom single-token descriptor (`id="custom_runipd"`, `argv_tokens=("custom",)`).
   - Assert the captured `host` arguments are `'kiro'`, `'codex'`, and `'custom'` respectively, and never `*_runipd`.
3. **`initialize_run_core` unmocked per-state profile resolution for Kiro and Codex**:
   - Construct one real `agent_workflows/runner_profiles.py::ProfileConfig` per host (because `ProfileConfig.states` maps `"execute"` to a single profile name at a time): one for Kiro with `profiles={"kiro-exec": LaunchProfile(runner="kiro", model="kiro-state-model", effort="high")}` and `states={"execute": "kiro-exec"}`, and one for Codex with `profiles={"codex-exec": LaunchProfile(runner="codex", model="codex-state-model", effort="high")}` and `states={"execute": "codex-exec"}`.
   - For each host case, patch only `agent_workflows/runner_profiles.py::load` to return that host's `ProfileConfig`, leaving `agent_workflows/runner_profiles.py::state_profile_for_action`, `agent_workflows/runner_profiles.py::canonical_runner`, and `agent_workflows/runner_profiles.py::resolve` unmocked.
   - Run `agent_workflows/runner_shared.py::initialize_run_core` for `KIRO_HOST_LABELS` and `CODEX_HOST_LABELS` and assert the persisted `state.json` options carry each host's state-profile `model` and `effort`.
4. **`execute_item_core` host-capability preflight refusal for single-token hosts**:
   - Reuse the pattern from `tests/test_host_capability_wiring.py::test_execute_item_core_refuses_when_host_capability_unavailable_and_starts_no_session` using `agent_workflows/host_sandbox_profile.py::forced_runner_safety_verdicts`, `tests/test_host_capability_extension.py::synthetic_gated_action`, and `tests/test_host_capability_wiring.py::bound_contract_action`, while wrapping `agent_workflows/host_sandbox_profile.py::detect_host_capabilities` to record the `host` argument passed through `ensure_frozen_host_capabilities`.
   - Parametrize across single-token hosts: `KIRO_HOST_LABELS` (`'kiro'`), `CODEX_HOST_LABELS` (`'codex'`), and a custom single-token descriptor (`'custom'`, `id='custom_runipd'`).
   - For each case, assert: (i) `detect_host_capabilities` was called with the expected CLI host noun; (ii) `spawn_executor` and `spawn_verifier` were not called; (iii) `item["status"] == "fail-gate"`; (iv) `render_stream.refusal_of_item(item).reason` contains `[RUN-HOST-CAPABILITY] Host <noun> cannot enforce` and `then run: aw <noun> run tst001`, and does not contain `host_labels.id`; and (v) `events.jsonl` records a `host-capability-unavailable` event whose `detail` matches that refusal message.
5. **`execute_item_core` host-capability preflight refusal for multi-token hosts**:
   - Using the same preflight harness as scenario 4, parametrize across multi-token hosts `OC_HOST_LABELS` (`'opencode'`) and `AGY_HOST_LABELS` (`'antigravity'`) and verify assertions (i) through (v) above hold without regression.

### 3. Verification pass (`E-03`)

Run `ruff`, `mypy`, targeted pytest suites, bare `python3 -m pytest` (with `aw suite` corroboration if core-tier wall-time budget triggers under host load), `aw check meta`, `aw check release-gates`, and `aw sanitize --agent`.

## Deferred / out of scope (with reason)

- Removing the defensive `'kiro_runipd'` and `'codex_runipd'` normalization in `agent_workflows/host_sandbox_profile.py::_canonical_capability_host` and `agent_workflows/host_sandbox_profile.py::preflight_host_capabilities`: out of scope for backlog item `82kik-nej39`, and existing direct-caller tests in `tests/test_host_sandbox_profile.py` explicitly require that backward-compatible normalization to remain intact (see `OQ-01`).
  - Carrier-Declined: defensive driver-id normalization in `agent_workflows/host_sandbox_profile.py` is intentionally preserved for direct callers and existing tests, so no follow-up removal is planned.

## Scope check

- Over-scope: none. Only `agent_workflows/runner_shared.py` and `tests/test_single_token_cli_host.py` are declared in `Scope-Paths`. `agent_workflows/host_sandbox_profile.py` is intentionally left unchanged so existing defensive normalization of `'kiro_runipd'` and `'codex_runipd'` for direct callers and existing tests in `tests/test_host_sandbox_profile.py` remains intact.
- Under-scope: none for backlog item `82kik-nej39`. Searching `agent_workflows/` for `len(...argv_tokens)` and `argv_tokens[1]` confirmed that `agent_workflows/runner_shared.py::resolve_cli_host` and `agent_workflows/runner_shared.py::execute_item_core` are the only two sites with the `len(argv_tokens) > 1` fallback defect. Every other `argv_tokens` consumer in `agent_workflows/` (`agent_workflows/run_dashboard.py`, `agent_workflows/runners_monitor.py`, `agent_workflows/runner_shared.py::detect_driver_command`, and short host-token helpers) intentionally indexes `argv_tokens[0]` or checks membership in `argv_tokens`.

## Required tests / validation

- Lint check on modified and added files: `python3 -m ruff check --select F agent_workflows/runner_shared.py tests/test_single_token_cli_host.py` (expect exit `0`, `All checks passed!`).
- Static type check on modified source module: `python3 -m mypy agent_workflows/runner_shared.py` (expect exit `0`).
- Targeted behavioral test suites: `python3 -m pytest tests/test_single_token_cli_host.py tests/test_host_capability_wiring.py tests/test_host_sandbox_profile.py tests/test_hostdedup_third_host.py tests/test_codex_observability.py tests/test_kiro_runipd.py tests/test_codex_runipd.py` (expect exit `0`).
- Full repository test suite (bare invocation): `python3 -m pytest` (expect exit `0`; if exit `1` occurs solely from `conftest.py`'s core-tier wall-time budget under host load, corroborate with `aw suite` exit `0` and paste both summaries).
- Metadata, release-gate, and leak checks: `aw check meta` (expect exit `0`), `aw check release-gates` (expect exit `0`), and `aw sanitize --agent` (expect exit `0`, `findings: 0`).

## Spec / documentation sync

- N/A. No specification under `.aw/records/specs/` or user-facing document prescribes falling back to `host_labels.id` when `len(argv_tokens) == 1`. Updating `agent_workflows/runner_shared.py::resolve_cli_host` and `agent_workflows/runner_shared.py::execute_item_core` to select `argv_tokens[-1]` aligns both call sites with the existing `RUN-HOST-CAPABILITY` recovery-command format (`aw <host> run <selector>`) and `agent_workflows/runner_profiles.py::RUNNER_REGISTRY` runner names without changing any documented interface.

## Open questions

### OQ-01: Should this plan remove the `'kiro_runipd'` and `'codex_runipd'` normalization in `agent_workflows/host_sandbox_profile.py`?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: No. Backlog item `82kik-nej39` scopes the fix to updating `agent_workflows/runner_shared.py::resolve_cli_host` and `agent_workflows/runner_shared.py::execute_item_core` to use `argv_tokens[-1]`. Existing tests in `tests/test_host_sandbox_profile.py` (`tests/test_host_sandbox_profile.py::KiroDriverProbeTests.test_unqualified_or_v2_kiro_still_refuses_execute_despite_driver_probes` and `tests/test_host_sandbox_profile.py::CodexDriverProbeTests.test_detect_host_capabilities_for_codex_and_codex_runipd`) directly invoke `detect_host_capabilities` and `preflight_host_capabilities` with `'kiro_runipd'` and `'codex_runipd'` and require that backward-compatible normalization to continue working. Leaving `agent_workflows/host_sandbox_profile.py` untouched preserves compatibility for direct callers and avoids unnecessary merge contention. Recommendation strength: strong.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff agent_workflows/runner_shared.py` showing `resolve_cli_host` selecting `argv_tokens[-1]` (with fallback to `effective_labels.id` only when `argv_tokens` is empty or blank) and `execute_item_core` delegating `cli_host` to `resolve_cli_host(labels=host_labels)`, together with the passing outputs (exit `0`) of `python3 -m ruff check --select F agent_workflows/runner_shared.py` and `python3 -m mypy agent_workflows/runner_shared.py`.
  - Observed evidence:
    `git diff agent_workflows/runner_shared.py`:
    ```diff
    diff --git a/agent_workflows/runner_shared.py b/agent_workflows/runner_shared.py
    index 8099a45a9..a67dc08b8 100644
    --- a/agent_workflows/runner_shared.py
    +++ b/agent_workflows/runner_shared.py
    @@ -46406,14 +46406,12 @@ def resolve_cli_host(
         labels: HostLabels | None = None,
         host: str | None = None,
     ) -> str:
    -    """Derive the CLI host noun (e.g. 'opencode' or 'antigravity')."""
    +    """Derive the CLI host noun (e.g. 'opencode', 'antigravity', 'kiro', or 'codex')."""
         effective_labels = labels if labels is not None else host_labels_for_driver_id(host)
    -    if (
    -        effective_labels is not None
    -        and effective_labels.argv_tokens
    -        and len(effective_labels.argv_tokens) > 1
    -    ):
    -        return str(effective_labels.argv_tokens[1])
    +    if effective_labels is not None and effective_labels.argv_tokens:
    +        token = str(effective_labels.argv_tokens[-1]).strip()
    +        if token:
    +            return token
         if effective_labels is not None:
             return str(effective_labels.id)
         return str(host or "opencode")
    @@ -53955,13 +53953,10 @@ def execute_item_core(

             contract_action = runner_action_contract_class(action)
             if contract_action is not None:
    -            # Pass real CLI noun (host_labels.argv_tokens[1], e.g. 'opencode'/'antigravity')
    -            # rather than host_labels.id ('oc_runipd'/'agy_runipd') so recovery command runs (F-12).
    -            cli_host = (
    -                host_labels.argv_tokens[1]
    -                if host_labels.argv_tokens and len(host_labels.argv_tokens) > 1
    -                else host_labels.id
    -            )
    +            # Pass real CLI noun (via resolve_cli_host / argv_tokens[-1], e.g.
    +            # 'opencode'/'antigravity'/'kiro'/'codex') rather than host_labels.id so capability
    +            # detection and RUN-HOST-CAPABILITY recovery commands use the CLI noun (F-12).
    +            cli_host = resolve_cli_host(labels=host_labels)
                 caps = ensure_frozen_host_capabilities(state, cli_host, run_dir=run_dir)
                 item_id = str(item.get("id6") or "<unknown>")
                 preflight = _hsp.preflight_host_capabilities(
    ```
    `python3 -m ruff check --select F agent_workflows/runner_shared.py` (exit `0`): `All checks passed!`
    `python3 -m mypy agent_workflows/runner_shared.py` (exit `0`): `Success: no issues found in 1 source file`
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `git diff --stat tests/test_single_token_cli_host.py` (or `git status --short tests/test_single_token_cli_host.py` if untracked before commit) and the passing outputs (exit `0`) of `python3 -m pytest tests/test_single_token_cli_host.py -v` and `python3 -m ruff check --select F tests/test_single_token_cli_host.py`, naming the test methods covering all five scenarios (direct `resolve_cli_host` matrix, `initialize_run_core` capability-detection host argument, `initialize_run_core` unmocked state-profile resolution for Kiro and Codex, `execute_item_core` single-token host preflight refusal, and `execute_item_core` multi-token host preflight refusal).
  - Observed evidence:
    `git status --short tests/test_single_token_cli_host.py`: `?? tests/test_single_token_cli_host.py`
    Test functions covering all five scenarios (all behavioral, zero source inspection, `pytestmark = pytest.mark.core`):
    (1) Direct `resolve_cli_host` matrix: `tests/test_single_token_cli_host.py::test_resolve_cli_host_shipped_hosts` (12 parametrized cases) and `tests/test_single_token_cli_host.py::test_resolve_cli_host_custom_single_token_and_fallbacks`;
    (2) `initialize_run_core` capability-detection host argument: `tests/test_single_token_cli_host.py::test_initialize_run_core_passes_cli_host_noun_to_capability_detection` (3 parametrized cases: Kiro, Codex, custom single-token);
    (3) `initialize_run_core` unmocked state-profile resolution for Kiro and Codex: `tests/test_single_token_cli_host.py::test_initialize_run_core_resolves_unmocked_state_profile_for_single_token_hosts` (2 parametrized cases);
    (4) `execute_item_core` single-token host preflight refusal: `tests/test_single_token_cli_host.py::test_execute_item_core_preflight_refusal_uses_cli_noun_for_single_token_hosts` (3 parametrized cases: Kiro, Codex, custom single-token);
    (5) `execute_item_core` multi-token host preflight refusal: `tests/test_single_token_cli_host.py::test_execute_item_core_preflight_refusal_uses_cli_noun_for_multi_token_hosts` (2 parametrized cases: OpenCode, Antigravity).
    `python3 -m pytest tests/test_single_token_cli_host.py -v` (exit `0`): `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).` / `23 passed in 3.49s`
    `python3 -m ruff check --select F tests/test_single_token_cli_host.py` (exit `0`): `All checks passed!`
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste the exit code and summary output of all verification commands from `## Required tests / validation`: (1) `python3 -m ruff check --select F agent_workflows/runner_shared.py tests/test_single_token_cli_host.py`; (2) `python3 -m mypy agent_workflows/runner_shared.py`; (3) `python3 -m pytest tests/test_single_token_cli_host.py tests/test_host_capability_wiring.py tests/test_host_sandbox_profile.py tests/test_hostdedup_third_host.py tests/test_codex_observability.py tests/test_kiro_runipd.py tests/test_codex_runipd.py`; (4) bare `python3 -m pytest` (plus `aw suite` if the core-tier wall-time budget triggers under host load); (5) `aw check meta` and `aw check release-gates`; and (6) `aw sanitize --agent`.
  - Observed evidence:
    (1) `python3 -m ruff check --select F agent_workflows/runner_shared.py tests/test_single_token_cli_host.py` -> exit `0`: `All checks passed!`
    (2) `python3 -m mypy agent_workflows/runner_shared.py` -> exit `0`: `Success: no issues found in 1 source file`
    (3) `python3 -m pytest tests/test_single_token_cli_host.py tests/test_host_capability_wiring.py tests/test_host_sandbox_profile.py tests/test_hostdedup_third_host.py tests/test_codex_observability.py tests/test_kiro_runipd.py tests/test_codex_runipd.py` -> exit `0`: `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).` / `157 passed in 8.79s`
    (4) Bare `python3 -m pytest` -> exit `1` solely from `CORE TIER BUDGET EXCEEDED` under host load (`Core tier wall time: 88.52s exceeded budget of 30.00s. Host 1-minute load average: 6.72 on 12 CPUs`), `0 unlisted slow tests`, `4359 passed, 1 skipped, 11 warnings in 88.52s (0:01:28)` with zero test failures; corroborated by `aw suite` -> exit `0`: `Core tier budget not enforced: AW_CORE_BUDGET_ENFORCE=0`, `0 unlisted slow tests`, `4359 passed, 1 skipped, 11 warnings in 67.86s (0:01:07)`.
    (5) `aw check meta` -> exit `0`: `0 metadata drift findings across 3913 record(s)`; `aw check release-gates` -> exit `0`: `CONFORMS 76 release-gates checked` (`backlog 50 specs 14 plans 11 releases 1; errors 0 warnings 0 info 0`).
    (6) `aw sanitize --agent` -> exit `0`: `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11823,"findings":0,"evidence":["leak-scan"],"next":null}`.
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved`). EXECUTION CONTRACT:
1. Open questions: `OQ-01` is resolved and non-blocking; no open questions remain.
2. Scope fence: restrict edits to the declared `scope_paths` (`agent_workflows/runner_shared.py`, `tests/test_single_token_cli_host.py`). Do not expand scope casually; if execution genuinely requires editing a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize.
3. Honesty rule: every `E-*` and `V-*` item must be performed and validated with pasted command output before finalization. Never claim a test or static check passed without running it on the final code and pasting its output.
4. Commit discipline: commit all changes inside an isolated worktree using `aw commit 24pec-jum74 -- <paths>`. Never use `git add -A`, bare `git add`, `git commit -a`, or raw `git commit`, and never push without an explicit human request.
5. Lifecycle transition: never perform a manual `git mv` to `.aw/records/plans/executed/`. Under runner-driven execution (`aw oc run` or `aw agy run`), the runner owns the begin receipt and finalization, so leave the plan in `.aw/records/plans/pending/` after recording all `E-*` and `V-*` evidence. Under standalone execution, run `aw ipd begin 24pec-jum74 --actor <agent/model>` before editing, then run `aw ipd lint --phase pre-transition` followed by `aw ipd finalize 24pec-jum74 --actor <agent/model> --message "<summary>" --apply` on completion.
