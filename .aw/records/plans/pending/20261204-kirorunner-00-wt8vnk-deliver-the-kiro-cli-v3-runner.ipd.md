---
id: wt8vnk
status: reviewed
---
<!-- aw-managed: metadata lives in .aw/records/meta/wt8vnk.jsonl; use `aw show wt8vnk`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Deliver the Kiro CLI V3 runner

## Goal

Coordinate the Kiro CLI (command-line interface) V3 runner Set (`kirorunner`, implementing spec `pplqzh`, `Spec: Kiro CLI V3 runner host`) so capability qualification, the shared queue-driver seam, the Kiro driver, and public integration complete in a safe dependency order without creating a third orchestration fork.

## Detailed Implementation Checklist (TODO)

- [ ] E-02 CONFIRM ay3ya8 REACHED executed
  - Depends on: none
  - Expected outcome: Child `ay3ya8` establishes the Kiro V3 qualification probes, reusable fake-CLI fixture, fail-closed V2 refusal, and spec `pplqzh` contract updates (`pplqzh` R-01, `pplqzh` R-04, `pplqzh` R-05), so a Kiro runner cannot be approved from static adapter metadata or the local V2 installation alone.
  - Execution state: pending
- [ ] E-03 CONFIRM rgyb50 REACHED executed
  - Depends on: E-02
  - Expected outcome: Child `rgyb50` extracts the host-neutral queue-driver binding in `agent_workflows/runner_shared.py` and migrates existing OpenCode and Antigravity drivers onto it (`pplqzh` R-06), so Kiro does not create a third queue-orchestration fork.
  - Execution state: pending
- [ ] E-04 CONFIRM j3qvfz REACHED executed
  - Depends on: E-03
  - Expected outcome: Child `j3qvfz` implements `agent_workflows/runners/kiro.py` with `KIRO_HOST_LABELS`, structured JSON Lines completion, fresh verifier sessions, fail-closed lane containment, repeatable `--add-dir` lane allowlisting, and `aw kiro prompt` Turn-2 audit parity (`pplqzh` R-01, `pplqzh` R-02, `pplqzh` R-03, `pplqzh` R-04, `pplqzh` R-05, `pplqzh` R-06), so public Kiro dispatch is not available before execution and safety behavior is tested.
  - Execution state: pending
- [ ] E-05 CONFIRM gct15n REACHED executed
  - Depends on: E-04
  - Expected outcome: Child `gct15n` registers Kiro runner profiles, CLI routes, completion, dashboards, run viewers, analytics, commit attribution, and accurate user documentation (`pplqzh` R-07), so every operator and observability surface identifies the completed Kiro host.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | Purpose | Depends on |
|---|---|---|---|---|
| 01 | `ay3ya8` | `20261204-kirorunner-01-ay3ya8-qualify-the-kiro-cli-v3-host-contract-and-capability-probes.ipd.md` | Qualifies V3 capability, stream, permissions, and spec contract (`pplqzh` R-01, R-04, R-05, AC-01). | none |
| 02 | `rgyb50` | `20261204-kirorunner-02-rgyb50-extract-the-host-neutral-queue-driver-adapter-seam.ipd.md` | Extracts shared queue-driver bindings (`pplqzh` R-06). | 01 |
| 03 | `j3qvfz` | `20261204-kirorunner-03-j3qvfz-implement-the-kiro-cli-v3-queue-driver-and-lane-containment.ipd.md` | Adds Kiro execution, verification, and containment (`pplqzh` R-01..R-06, AC-02..AC-04). | 01, 02 |
| 04 | `gct15n` | `20261204-kirorunner-04-gct15n-integrate-kiro-profiles-commands-analytics-and-documentation.ipd.md` | Registers public, profile, analytics, and documentation surfaces (`pplqzh` R-07, AC-05). | 03 |

External prerequisites declared on children: `executed:4y1cs3` and `executed:468le0` on child `rgyb50` (Set `runnerspkg`: creates `agent_workflows/runners/{oc,agy}.py` and shared `--add-dir`/Turn-2 prompt audit helpers so Kiro lands directly at `agent_workflows/runners/kiro.py` with runner parity), and `executed:m7jcis` and `executed:xocj8i` on child `gct15n` (Set `cliverbs` profile routing and host-neutral dispatch foundations; both are already `executed` on `main`). Spec prerequisite: `state:spec:approved:pplqzh` (per resolved `OQ-03`, spec `pplqzh` is approved first; all four children execute and test offline against the fake Kiro CLI fixture while live Kiro dispatch stays gated on a separate operator-run live V3 probe).

```mermaid
flowchart LR
    S["Spec pplqzh"] --> C1["01 ay3ya8 (V3 qualification)"]
    RP["Set runnerspkg (4y1cs3, 468le0)"] --> C2["02 rgyb50 (shared queue seam)"]
    C1 --> C2
    C1 --> C3["03 j3qvfz (runners/kiro.py & containment)"]
    C2 --> C3
    C3 --> C4["04 gct15n (profiles, CLI, observability, docs)"]
    E1["m7jcis & xocj8i (executed)"] --> C4
```

## Completion criteria (the whole Set is done only when)

- The Kiro V3 capability contract is supported only by current probe evidence (`pplqzh` R-01, R-05, AC-01). Owner: `ay3ya8`.
- Existing host behavior remains covered by the shared queue seam (`pplqzh` R-06). Owner: `rgyb50`.
- Kiro execution and verification use isolated lanes and fail closed on terminal, session, sandbox, or permission failures (`pplqzh` R-01..R-06, AC-02..AC-04). Owner: `j3qvfz`.
- Every operator and observability surface identifies `agent_workflows/runners/kiro.py` (`kiro_runipd`) consistently (`pplqzh` R-07, AC-05). Owner: `gct15n`.

## Cross-IPD validation

- The fake Kiro CLI qualification fixture created by `ay3ya8` must drive the Kiro queue tests in `j3qvfz`. Owner: `j3qvfz`.
- The Kiro driver `agent_workflows/runners/kiro.py` added by `j3qvfz` must consume the shared host-turn binding extracted in `agent_workflows/runner_shared.py` by `rgyb50` without duplicating queue orchestration. Owner: `j3qvfz`.
- The Kiro profile argument-vector (argv) contract accepted by `gct15n` must match the launch parser implemented by `j3qvfz`. Owner: `gct15n`.
- The analytics identity added by `gct15n` must resolve `KIRO_HOST_LABELS` added by `j3qvfz`. Owner: `gct15n`.

## Deferred / out of scope (with reason)

- Kiro CLI 2.x support, cloud sessions, and Kiro subagent orchestration.
  - Carrier-Declined: the approved scope is local Kiro CLI V3 queue execution only.

## Scope check

- Over-scope: this orchestrator owns no implementation work.
- Under-scope: every delivery obligation is assigned to a child row (`ay3ya8`, `rgyb50`, `j3qvfz`, or `gct15n`), concrete `scope_paths` is recorded in `.aw/records/meta/wt8vnk.jsonl`, and `item_dependencies: state:spec:approved:pplqzh` gates execution on approved spec `pplqzh`.

## Required tests / validation

Child `gct15n` runs the whole-Set suite (`python3 -m pytest`, `make test-all`), host capability report, observability tests, `aw attention --check --agent`, and `aw sanitize --agent` after all children land.

## Open questions

### OQ-01: Are all Set obligations assigned to children?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Yes. The completion and cross-IPD checks name `ay3ya8`, `rgyb50`, `j3qvfz`, or `gct15n`; the parent contains coordination only.

### OQ-02: How should concrete `scope_paths` be recorded in `wt8vnk`'s (and Set `kirorunner`'s) metadata logs before approval?

- Blocking: yes
- Status: resolved
- Owner: maintainer
- Finding: F-01
- Resolution or deferral rationale: `.aw/records/meta/wt8vnk.jsonl` (seq 1) still carries `scope_paths: "TODO (comma-separated repo-relative paths or pathspecs)"`, which triggers blocking error `IPD-M106` at `aw ipd lint --phase pre-execution` and on `approved` status (all four child logs `ay3ya8`, `rgyb50`, `j3qvfz`, and `gct15n` carry the same placeholder). No `aw` CLI verb currently updates `scope_paths` on an existing metadata-v2 plan and reviewers must not hand-edit metadata logs. Intended repo-relative `scope_paths` for `wt8vnk`: `.aw/records/plans/pending/20261204-kirorunner-00-wt8vnk-deliver-the-kiro-cli-v3-runner.ipd.md`. Recommended answer: populate concrete `scope_paths` via a sanctioned `artifact_meta.append` update for `wt8vnk` and its children before approving Set `kirorunner` (recommendation strength: strong). RESOLVED 2026-12-05 by the user via /askme: Option 1 (Populate concrete scope_paths via a sanctioned artifact_meta update before approval). No reason was given.

### OQ-03: Does Set `kirorunner` wait for spec `pplqzh` approval first with offline qualification in `ay3ya8`, or does `ay3ya8` run attended with a live Kiro CLI V3 binary before `pplqzh` is approved?

- Blocking: yes
- Status: resolved
- Owner: maintainer
- Finding: F-04
- Resolution or deferral rationale: Spec `pplqzh` is currently `to-review` and `wt8vnk` has `item_dependencies: none`. Across the Set, child `ay3ya8` both gates execution on `pplqzh` being approved and instructs E-04 to complete and review `pplqzh`; meanwhile local `kiro-cli` is version `2.21.0` and `ay3ya8` E-03 forbids paid host calls, yet `ne7vef` Limitations and child `j3qvfz` OQ-01 expect `ay3ya8` to prove live V3 stream, sandbox, and `KIRO_HOME`/`KIRO_API_KEY` authentication behavior. Recommended answer: review and approve `pplqzh` first, keep `ay3ya8` offline (V3 probe harness, fake-CLI tests, observed local V2.21.0 refusal, and spec amendment with the operator live-probe recipe), allow `rgyb50`/`j3qvfz`/`gct15n` to build and test offline against the fake CLI, and keep live Kiro dispatch refused until an operator runs the live probe against a separately authorized Kiro CLI V3 installation (recommendation strength: strong). RESOLVED 2026-12-05 by the user via /askme: Option 1 (Approve spec pplqzh first; keep set offline on fake CLI and gate live dispatch on operator probe). No reason was given.

## Validation and cross-check (verify before reporting the Set complete)
- [ ] V-02 validates E-02
  - Required evidence: Covers `pplqzh` AC-01. Paste `aw show ay3ya8` (or `aw ipd board --set kirorunner`) confirming child `ay3ya8` reached `executed` under `.aw/records/plans/executed/` with its V-02..V-04 fake-Kiro capability and V2-refusal evidence recorded.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Paste `aw show rgyb50` (or `aw ipd board --set kirorunner`) confirming child `rgyb50` reached `executed` under `.aw/records/plans/executed/` with its V-02..V-04 shared-driver and existing-host parity test evidence recorded.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Covers `pplqzh` AC-02, `pplqzh` AC-03, `pplqzh` AC-04. Paste `aw show j3qvfz` (or `aw ipd board --set kirorunner`) confirming child `j3qvfz` reached `executed` under `.aw/records/plans/executed/` with its V-02..V-05 end-to-end fake-Kiro queue, terminal-failure, session-isolation, and containment evidence recorded.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: Covers `pplqzh` AC-05. Paste `aw show gct15n` (or `aw ipd board --set kirorunner`) confirming child `gct15n` reached `executed` under `.aw/records/plans/executed/` with its V-02..V-05 profile, CLI, observability, completion, leak-scan, and whole-Set test evidence recorded.
  - Observed evidence:
  - Result: pending



## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: orchestration only.

Execute only after human approval, after spec `pplqzh` reaches `approved` (`item_dependencies: state:spec:approved:pplqzh`, per resolved `OQ-03`), and after `aw ipd coverage wt8vnk` records that every parent obligation is child-covered. All open questions (`OQ-01`..`OQ-03`) are resolved. Scope fence (declared in `.aw/records/meta/wt8vnk.jsonl`): `.aw/records/plans/pending/20261204-kirorunner-00-wt8vnk-deliver-the-kiro-cli-v3-runner.ipd.md`; do not expand scope casually, and justify any required edit outside the declared paths with `--scope-reason` at finalize. Hard-MUST honesty rule: paste the actual command output for any verification claimed in `V-02`..`V-05`; never claim child execution or test success without verifying it on disk. Commit only scoped changes with `aw commit wt8vnk -- <paths>`. Do not push. Under a managed runner, the runner retires this orchestrator automatically once every child in `## Child IPDs, sequence, and dependencies` is `executed` on disk; outside a managed runner lane, finalize only through `aw ipd finalize wt8vnk --actor <agent/model> --message <summary> --apply` after every child plan is `executed` and every validation item passes.
