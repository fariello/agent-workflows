---
id: 12vif-had28
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/12vif-had28.jsonl; use `aw show 12vif-had28`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Deliver the Kiro CLI V3 runner

## Goal

Coordinate the Kiro CLI (command-line interface) V3 runner Set (`kirorunner`, implementing spec `72zaw-gop28`, `Spec: Kiro CLI V3 runner host`) so capability qualification, the shared queue-driver seam, the Kiro driver, and public integration complete in a safe dependency order without creating a third orchestration fork.

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

- [ ] E-02 CONFIRM 34qek-kuy17 REACHED executed
  - Depends on: none
  - Expected outcome: Child `34qek-kuy17` establishes the Kiro V3 qualification probes, reusable fake-CLI fixture, fail-closed V2 refusal, and spec `72zaw-gop28` contract updates (`72zaw-gop28` R-01, `72zaw-gop28` R-04, `72zaw-gop28` R-05), so a Kiro runner cannot be approved from static adapter metadata or the local V2 installation alone.
  - Execution state: pending
- [ ] E-03 CONFIRM 91nus-hir44 REACHED executed
  - Depends on: E-02
  - Expected outcome: Child `91nus-hir44` extracts the host-neutral queue-driver binding in `agent_workflows/runner_shared.py` and migrates existing OpenCode and Antigravity drivers onto it (`72zaw-gop28` R-06), so Kiro does not create a third queue-orchestration fork.
  - Execution state: pending
- [ ] E-04 CONFIRM 92tab-hes52 REACHED executed
  - Depends on: E-03
  - Expected outcome: Child `92tab-hes52` implements `agent_workflows/runners/kiro.py` with `KIRO_HOST_LABELS`, structured JSON Lines completion, fresh verifier sessions, fail-closed lane containment, repeatable `--add-dir` lane allowlisting, and `aw kiro prompt` Turn-2 audit parity (`72zaw-gop28` R-01, `72zaw-gop28` R-02, `72zaw-gop28` R-03, `72zaw-gop28` R-04, `72zaw-gop28` R-05, `72zaw-gop28` R-06), so public Kiro dispatch is not available before execution and safety behavior is tested.
  - Execution state: pending
- [ ] E-05 CONFIRM 36gad-muc32 REACHED executed
  - Depends on: E-04
  - Expected outcome: Child `36gad-muc32` registers Kiro runner profiles, CLI routes, completion, dashboards, run viewers, analytics, commit attribution, and accurate user documentation (`72zaw-gop28` R-07), so every operator and observability surface identifies the completed Kiro host.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | Purpose | Depends on |
|---|---|---|---|---|
| 01 | `34qek-kuy17` | `20261204-kirorunner-01-34qek-kuy17-qualify-the-kiro-cli-v3-host-contract-and-capability-probes.ipd.md` | Qualifies V3 capability, stream, permissions, and spec contract (`72zaw-gop28` R-01, R-04, R-05, AC-01). | none |
| 02 | `91nus-hir44` | `20261204-kirorunner-02-91nus-hir44-extract-the-host-neutral-queue-driver-adapter-seam.ipd.md` | Extracts shared queue-driver bindings (`72zaw-gop28` R-06). | 01 |
| 03 | `92tab-hes52` | `20261204-kirorunner-03-92tab-hes52-implement-the-kiro-cli-v3-queue-driver-and-lane-containment.ipd.md` | Adds Kiro execution, verification, and containment (`72zaw-gop28` R-01..R-06, AC-02..AC-04). | 01, 02 |
| 04 | `36gad-muc32` | `20261204-kirorunner-04-36gad-muc32-integrate-kiro-profiles-commands-analytics-and-documentation.ipd.md` | Registers public, profile, analytics, and documentation surfaces (`72zaw-gop28` R-07, AC-05). | 03 |

External prerequisites declared on children: `executed:12cip-got28` and `executed:15ceh-vom86` on child `91nus-hir44` (Set `runnerspkg`: creates `agent_workflows/runners/{oc,agy}.py` and shared `--add-dir`/Turn-2 prompt audit helpers so Kiro lands directly at `agent_workflows/runners/kiro.py` with runner parity), and `executed:38xan-quv61` and `executed:28fod-toq58` on child `36gad-muc32` (Set `cliverbs` profile routing and host-neutral dispatch foundations; both are already `executed` on `main`). Spec prerequisite: `state:spec:approved:72zaw-gop28` (per resolved `OQ-03`, spec `72zaw-gop28` is approved first; all four children execute and test offline against the fake Kiro CLI fixture while live Kiro dispatch stays gated on a separate operator-run live V3 probe).

```mermaid
flowchart LR
    S["Spec 72zaw-gop28"] --> C1["01 34qek-kuy17 (V3 qualification)"]
    RP["Set runnerspkg (12cip-got28, 15ceh-vom86)"] --> C2["02 91nus-hir44 (shared queue seam)"]
    C1 --> C2
    C1 --> C3["03 92tab-hes52 (runners/kiro.py & containment)"]
    C2 --> C3
    C3 --> C4["04 36gad-muc32 (profiles, CLI, observability, docs)"]
    E1["38xan-quv61 & 28fod-toq58 (executed)"] --> C4
```

## Completion criteria (the whole Set is done only when)

- The Kiro V3 capability contract is supported only by current probe evidence (`72zaw-gop28` R-01, R-05, AC-01). Owner: `34qek-kuy17`.
- Existing host behavior remains covered by the shared queue seam (`72zaw-gop28` R-06). Owner: `91nus-hir44`.
- Kiro execution and verification use isolated lanes and fail closed on terminal, session, sandbox, or permission failures (`72zaw-gop28` R-01..R-06, AC-02..AC-04). Owner: `92tab-hes52`.
- Every operator and observability surface identifies `agent_workflows/runners/kiro.py` (`kiro_runipd`) consistently (`72zaw-gop28` R-07, AC-05). Owner: `36gad-muc32`.

## Cross-IPD validation

- The fake Kiro CLI qualification fixture created by `34qek-kuy17` must drive the Kiro queue tests in `92tab-hes52`. Owner: `92tab-hes52`.
- The Kiro driver `agent_workflows/runners/kiro.py` added by `92tab-hes52` must consume the shared host-turn binding extracted in `agent_workflows/runner_shared.py` by `91nus-hir44` without duplicating queue orchestration. Owner: `92tab-hes52`.
- The Kiro profile argument-vector (argv) contract accepted by `36gad-muc32` must match the launch parser implemented by `92tab-hes52`. Owner: `36gad-muc32`.
- The analytics identity added by `36gad-muc32` must resolve `KIRO_HOST_LABELS` added by `92tab-hes52`. Owner: `36gad-muc32`.

## Deferred / out of scope (with reason)

- Kiro CLI 2.x support, cloud sessions, and Kiro subagent orchestration.
  - Carrier-Declined: the approved scope is local Kiro CLI V3 queue execution only.

## Scope check

- Over-scope: this orchestrator owns no implementation work.
- Under-scope: every delivery obligation is assigned to a child row (`34qek-kuy17`, `91nus-hir44`, `92tab-hes52`, or `36gad-muc32`), concrete `scope_paths` is recorded in `.aw/records/meta/12vif-had28.jsonl`, and `item_dependencies: state:spec:approved:72zaw-gop28` gates execution on approved spec `72zaw-gop28`.

## Required tests / validation

Child `36gad-muc32` runs the whole-Set suite (`python3 -m pytest`, `make test-all`), host capability report, observability tests, `aw attention --check --agent`, and `aw sanitize --agent` after all children land.

## Open questions

### OQ-01: Are all Set obligations assigned to children?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Yes. The completion and cross-IPD checks name `34qek-kuy17`, `91nus-hir44`, `92tab-hes52`, or `36gad-muc32`; the parent contains coordination only.

### OQ-02: How should concrete `scope_paths` be recorded in `12vif-had28`'s (and Set `kirorunner`'s) metadata logs before approval?

- Blocking: yes
- Status: resolved
- Owner: maintainer
- Finding: F-01
- Resolution or deferral rationale: `.aw/records/meta/12vif-had28.jsonl` (seq 1) still carries `scope_paths: "TODO (comma-separated repo-relative paths or pathspecs)"`, which triggers blocking error `IPD-M106` at `aw ipd lint --phase pre-execution` and on `approved` status (all four child logs `34qek-kuy17`, `91nus-hir44`, `92tab-hes52`, and `36gad-muc32` carry the same placeholder). No `aw` CLI verb currently updates `scope_paths` on an existing metadata-v2 plan and reviewers must not hand-edit metadata logs. Intended repo-relative `scope_paths` for `12vif-had28`: `.aw/records/plans/pending/20261204-kirorunner-00-12vif-had28-deliver-the-kiro-cli-v3-runner.ipd.md`. Recommended answer: populate concrete `scope_paths` via a sanctioned `artifact_meta.append` update for `12vif-had28` and its children before approving Set `kirorunner` (recommendation strength: strong). RESOLVED 2026-12-05 by the user via /askme: Option 1 (Populate concrete scope_paths via a sanctioned artifact_meta update before approval). No reason was given.

### OQ-03: Does Set `kirorunner` wait for spec `72zaw-gop28` approval first with offline qualification in `34qek-kuy17`, or does `34qek-kuy17` run attended with a live Kiro CLI V3 binary before `72zaw-gop28` is approved?

- Blocking: yes
- Status: resolved
- Owner: maintainer
- Finding: F-04
- Resolution or deferral rationale: Spec `72zaw-gop28` is currently `to-review` and `12vif-had28` has `item_dependencies: none`. Across the Set, child `34qek-kuy17` both gates execution on `72zaw-gop28` being approved and instructs E-04 to complete and review `72zaw-gop28`; meanwhile local `kiro-cli` is version `2.21.0` and `34qek-kuy17` E-03 forbids paid host calls, yet `52vef-hed48` Limitations and child `92tab-hes52` OQ-01 expect `34qek-kuy17` to prove live V3 stream, sandbox, and `KIRO_HOME`/`KIRO_API_KEY` authentication behavior. Recommended answer: review and approve `72zaw-gop28` first, keep `34qek-kuy17` offline (V3 probe harness, fake-CLI tests, observed local V2.21.0 refusal, and spec amendment with the operator live-probe recipe), allow `91nus-hir44`/`92tab-hes52`/`36gad-muc32` to build and test offline against the fake CLI, and keep live Kiro dispatch refused until an operator runs the live probe against a separately authorized Kiro CLI V3 installation (recommendation strength: strong). RESOLVED 2026-12-05 by the user via /askme: Option 1 (Approve spec 72zaw-gop28 first; keep set offline on fake CLI and gate live dispatch on operator probe). No reason was given.

## Validation and cross-check (verify before reporting the Set complete)
- [ ] V-02 validates E-02
  - Required evidence: Covers `72zaw-gop28` AC-01. Paste `aw show 34qek-kuy17` (or `aw ipd board --set kirorunner`) confirming child `34qek-kuy17` reached `executed` under `.aw/records/plans/executed/` with its V-02..V-04 fake-Kiro capability and V2-refusal evidence recorded.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Paste `aw show 91nus-hir44` (or `aw ipd board --set kirorunner`) confirming child `91nus-hir44` reached `executed` under `.aw/records/plans/executed/` with its V-02..V-04 shared-driver and existing-host parity test evidence recorded.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Covers `72zaw-gop28` AC-02, `72zaw-gop28` AC-03, `72zaw-gop28` AC-04. Paste `aw show 92tab-hes52` (or `aw ipd board --set kirorunner`) confirming child `92tab-hes52` reached `executed` under `.aw/records/plans/executed/` with its V-02..V-05 end-to-end fake-Kiro queue, terminal-failure, session-isolation, and containment evidence recorded.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: Covers `72zaw-gop28` AC-05. Paste `aw show 36gad-muc32` (or `aw ipd board --set kirorunner`) confirming child `36gad-muc32` reached `executed` under `.aw/records/plans/executed/` with its V-02..V-05 profile, CLI, observability, completion, leak-scan, and whole-Set test evidence recorded.
  - Observed evidence:
  - Result: pending



## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: orchestration only.

Execute only after human approval, after spec `72zaw-gop28` reaches `approved` (`item_dependencies: state:spec:approved:72zaw-gop28`, per resolved `OQ-03`), and after `aw ipd coverage 12vif-had28` records that every parent obligation is child-covered. All open questions (`OQ-01`..`OQ-03`) are resolved. Scope fence (declared in `.aw/records/meta/12vif-had28.jsonl`): `.aw/records/plans/pending/20261204-kirorunner-00-12vif-had28-deliver-the-kiro-cli-v3-runner.ipd.md`; do not expand scope casually, and justify any required edit outside the declared paths with `--scope-reason` at finalize. Hard-MUST honesty rule: paste the actual command output for any verification claimed in `V-02`..`V-05`; never claim child execution or test success without verifying it on disk. Commit only scoped changes with `aw commit 12vif-had28 -- <paths>`. Do not push. Under a managed runner, the runner retires this orchestrator automatically once every child in `## Child IPDs, sequence, and dependencies` is `executed` on disk; outside a managed runner lane, finalize only through `aw ipd finalize 12vif-had28 --actor <agent/model> --message <summary> --apply` after every child plan is `executed` and every validation item passes.
