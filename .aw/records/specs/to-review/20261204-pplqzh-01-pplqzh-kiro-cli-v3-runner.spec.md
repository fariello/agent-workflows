---
id: pplqzh
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/pplqzh.jsonl; use `aw show pplqzh`; agents read .aw/AGENT_QUICKSTART.md -->
# Spec: Kiro CLI V3 runner host

> Write and proofread this spec per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Scope

This specification defines `aw kiro run`, a Kiro CLI V3-only queue runner. It extends the existing runner lifecycle with a capability-gated Kiro host, isolated worktree lanes, structured event handling, and explicit permission containment.

## 1. Terms

- **Kiro host**: the `kiro-cli` process launched by `aw`.
- **Kiro runner**: the `aw kiro run` queue driver.
- **Lane**: the isolated git worktree allocated for one execution item.
- **Qualification**: an executed, disposable V3 probe that records the command, version, stream facts, and capability result.

## 2. Goals and non-goals

The Kiro runner must reuse the existing queue, lifecycle, worktree, integration-lock, retry, and evidence rules. It must not create a new run-state or terminal-transition model.

The first release supports only Kiro CLI V3 headless operation. It does not support CLI 2.x, cloud sessions, a Kiro-owned merge path, or Kiro subagents as a replacement for lane isolation.

## 3. Required behavior

### R-01: Admission and launch

The driver must refuse before creating a run when Kiro CLI lacks the qualified V3 contract. Every worker argv must use `kiro-cli chat --v3 --no-interactive --output-format stream-json`, pass the prompt as one argv element, use `shell=False`, and set the worktree through the subprocess working directory. It must not pass undocumented `--dir` or `--workdir` flags.

### R-02: Structured completion

The driver must parse JSON Lines to record the session identifier, agent text, tool progress, and terminal result. A `runError`, interruption, malformed terminal stream, nonzero exit, or missing completion evidence must never become a successful item.

### R-03: Session and lane isolation

A turn in an isolated lane must start a fresh Kiro session. The driver may resume a captured session only when it belongs to the same lane. The verifier must always use a fresh session. The driver must reject a cross-worktree session reuse.

### R-04: Permissions and secrets

The runner must use an explicit least-privilege Kiro V3 policy. It must not add `--trust-all-tools` by default. The runner must obtain credentials only from the environment, must not write credentials to argv, prompts, Kiro agent configuration, logs, run state, or evidence, and must pass captured evidence through the existing redaction boundary.

### R-05: KIRO_HOME and sandboxing

Before selecting a separate `KIRO_HOME`, the qualification must establish its authentication behavior. A mode requiring isolated Kiro state must refuse without documented usable authentication. When a requested Kiro sandbox or existing hardened lane profile cannot activate, the runner must refuse rather than silently weaken containment.

### R-06: Host parity

The Kiro driver must use the same shared dependency, lifecycle, integration, retry, stop, review, audit, and reporting mechanisms as the OpenCode and Antigravity drivers. Host-specific code may only define Kiro argv, stream interpretation, session handling, and capability facts.

### R-07: Operator integration

The runner must expose `aw kiro run`, `aw kiro review`, `aw kiro runipd`, and the host-neutral profile dispatch that existing runner profiles provide. It must register Kiro in runner profiles, host capabilities, completion, dashboards, viewers, analytics, and commit attribution. The documented validation default and `--effort` mapping must be explicit per host.

## 4. Qualification flow

```mermaid
flowchart TD
    A[Detect kiro-cli version and V3 flags] --> B{V3 headless contract available?}
    B -->|No| C[Record unsupported and refuse Kiro run]
    B -->|Yes| D[Run isolated fixture probe]
    D --> E{Stream, resume, permissions, and sandbox evidence pass?}
    E -->|No| C
    E -->|Yes| F[Record current capability evidence]
    F --> G[Permit Kiro runner dispatch]
```

The probe must use a disposable repository, a fake CLI in tests, and a separately authorized V3 installation for live qualification. Capability evidence expires under the existing registry policy.

## 5. Acceptance criteria

| ID | Requirement | Evidence |
| --- | --- | --- |
| AC-01 | An unsupported or unqualified Kiro installation cannot start a Kiro queue. | Exit code and capability report from a fake V2 or missing-contract CLI. |
| AC-02 | A qualified Kiro worker runs in its assigned worktree with a fresh session and a JSON Lines log. | End-to-end fake CLI queue test with two lanes. |
| AC-03 | A terminal `runError`, exit 3, exit 4, timeout, or missing terminal record cannot finalize an item. | Behavioral tests of saved item status and recovery facts. |
| AC-04 | Executor and verifier cannot share a session or write outside the declared lane policy. | Captured argv and environment tests plus lane diff assertions. |
| AC-05 | `aw kiro`, profiles, host capabilities, analytics, run viewers, and completion identify the Kiro driver consistently. | CLI, profile, dashboard, viewer, and completion tests. |

## 6. Dependencies and implementation

The implementation Set is `kirorunner`. It depends on the per-state profile and host-neutral dispatch work in plans `m7jcis` and `xocj8i` when those plans remain unexecuted. It amends no approved specification. It is governed by runner spec `25kzda` and lane-containment spec `7ckptx`.

## 7. Evidence

Research record `ne7vef` contains the repository observations, local CLI contrast, and official Kiro documentation used for this design.
