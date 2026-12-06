---
id: 52vef-hed48
status: reference
---
<!-- aw-managed: metadata lives in .aw/records/meta/52vef-hed48.jsonl; use `aw show 52vef-hed48`; agents read .aw/AGENT_QUICKSTART.md -->
# Kiro CLI V3 runner design evidence

## Scope

This record supports a proposed Kiro CLI V3-only runner for `agent-workflows`. It records repository observations and official Kiro documentation checked on 2026-12-04. It does not claim that the locally installed Kiro CLI can run the proposed host contract.

## Evidence

| ID | Source | Observation | Design consequence |
| --- | --- | --- | --- |
| R-01 | `agent_workflows/runner_shared.py`, `agent_workflows/oc_runipd.py`, `agent_workflows/agy_runipd.py` | The shared layer owns queue selection, lifecycle gating, worktrees, integration, retries, and run records. The two drivers still own process launch, session handling, stream parsing, and host-specific permissions. | A Kiro runner must reuse the shared lifecycle and integration logic. It also needs a declared host-driver launch and event-parsing seam rather than a copy of either driver. |
| R-02 | `tests/test_hostdedup_third_host.py` | A `HostLabels` descriptor can create a run record but cannot execute queue work. The test names the missing execution, launch, argv, and host-label bindings. | Add a real Kiro driver module and extend every consumer of real host identities. Do not describe a descriptor-only registration as runner support. |
| R-03 | `agent_workflows/host_adapters.py`, `agent_workflows/host_capability_registry.py`, `.aw/system/workflows/conformance/tools/host_matrix.json` | Kiro appears as an adapter host with `.kiro/skills`, `skill_uri`, `custom_subagent`, and a `kiro-cli chat --no-interactive` fallback. Its capability evidence remains unverified. The matrix's Kiro command uses `--dir`. | Retain the adapter but add Kiro version detection and live capability evidence. Do not advertise native Kiro support until probe evidence is current. Replace the unsupported working-directory flag with subprocess `cwd` after the live probe confirms the intended launch. |
| R-04 | Observed `kiro-cli 2.21.0` help in this environment | The installed CLI supports `chat`, `--no-interactive`, `--resume-id`, `--agent`, `--model`, `--effort`, `--trust-tools`, and `--output-format stream-json`. Its help does not list `--dir`, `--workdir`, or `--sandbox`. | The local installation is useful for compatibility contrast only. It cannot qualify a V3-only runner or its sandbox contract. |
| R-05 | [Kiro headless mode](https://kiro.dev/docs/cli/headless/) | Kiro documents `kiro-cli chat --v3 --no-interactive`, `--output-format stream-json`, `--resume-id`, `--agent`, `--model`, `--effort`, scoped tool trust, terminal `runError` JSON records, and optional `--sandbox`. | The proposed runner must pin `--v3`, consume JSON Lines, preserve a captured same-lane session ID only where needed, launch verification in a fresh session, and fail a terminal error record. It must not make `--trust-all-tools` the default. |
| R-06 | [Kiro permissions](https://kiro.dev/docs/permissions/) and [custom-agent configuration](https://kiro.dev/docs/custom-agents/configuration-reference/) | A headless prompt denies any action that requires approval. Kiro V3 supports agent-specific tool and capability rules. Parent rules constrain subagents. | The runner must supply a restrictive executor and verifier agent configuration plus an explicit permission policy. Kiro subagents are optional in-turn tools, not the runner's lane-isolation mechanism. |
| R-07 | [Kiro configuration scopes](https://kiro.dev/docs/configuration/) | `KIRO_HOME` changes the global configuration, sessions, sign-ins, and agent state location in V3. Workspace permission files live outside the repository. | The runner must decide and test the authentication and containment policy before using per-run or per-lane `KIRO_HOME`. A clean `KIRO_HOME` may require `KIRO_API_KEY` or pre-seeded authenticated state. |
| R-08 | [Kiro session management](https://kiro.dev/docs/cli/chat/session-management/) and [exit codes](https://kiro.dev/docs/reference/exit-codes/) | Sessions are directory-scoped and locked to one active process. Exit 3 represents required-MCP startup failure. Exit 4 represents a requested agent or mode that is unavailable. | The runner must never resume a session in another worktree, must classify exits 3 and 4 distinctly, and must preserve a recoverable lane rather than treating a launch failure as completion. |
| R-09 | `agent_workflows/runner_profiles.py`, `agent_workflows/run_dispatch.py`, pending plans `38xan-quv61` and `28fod-toq58` | The runner-profile registry currently has `oc` and `agy` rows only. Pending work adds per-state dispatch and Antigravity dispatch support. | Kiro profile and host-neutral dispatch work must depend on the completed `cliverbs` foundations rather than duplicating their pending schema and dispatch changes. |

## Design conclusions

1. The supported surface is `aw kiro run`, using Kiro CLI V3 headless JSON Lines and an explicit V3 version and capability gate.
2. The host runner must use the existing queue, worktree, lifecycle, integration, retry, and evidence gates. It must not create a parallel runner state model.
3. The implementation must introduce a narrow host-driver interface for process argv construction, launch supervision, session extraction, terminal classification, and event rendering. The interface must let existing OpenCode and Antigravity drivers retain their current behavior.
4. Kiro permission policy and `KIRO_HOME` isolation are security-critical. The implementation must reject missing required permission or sandbox capability instead of widening trust automatically.
5. Offline tests must use a fake `kiro-cli` with recorded JSON Lines fixtures. A disposable authenticated V3 qualification run is required before the host reports supported capabilities.

## Limitations

The local Kiro CLI is version 2.21.0. No paid or authenticated Kiro turn ran during this research. Exact V3 JSON event fields, sandbox activation, custom-agent loading, and `KIRO_HOME` credential behavior remain unverified until the qualification child plan runs against the supported Kiro CLI version.
