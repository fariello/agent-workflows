---
id: 32fex-teh78
status: implemented
---
<!-- aw-managed: metadata lives in .aw/records/meta/32fex-teh78.jsonl; use `aw show 32fex-teh78`; agents read .aw/AGENT_QUICKSTART.md -->
# Spec: Agent process adherence: threat model, assurance classes, and invariant catalog (Phase 0)

> Write and proofread this spec per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

This specification is the Phase-0 classification foundation for the `agentadhere` layered-defense Set (orchestrator `46ked-goh98`, Phase-0 child `58zug-boj19`). It specifies no enforcement code of its own. Instead, it is the reviewable, citable classification authority that downstream checkers, tools, hooks, and CI gates target: it defines the threat model, assigns every cataloged process invariant one of three assurance classes, and states what observable evidence (if any) proves compliance. Its core purpose is to prevent any downstream phase from claiming that a local hook, local hash chain, or local file provides a stronger guarantee than the threat model actually supports (research findings `12res-cap84`, sections 4.6, 7.1, and 10).

Primary research source: reconciliation findings `12res-cap84` (`.aw/records/research/reference/202608/20260823-agentadhere-04-12res-cap84-ensuring-agent-process-adherence-across-heterogeneous-coding-agents.reconciliation.findings.md`), sections 6 (mechanism table), 7.1 (assurance levels), and 10 (residual risks and non-goals).

Terms used in this specification:
- **`id6`**: A stable artifact identifier (legacy 6-character or `id10` hyphenated form, such as `32fex-teh78`) recorded in `.aw/records/meta/<id6>.jsonl` and mirrored in YAML front matter.
- **`IPD`**: Implementation Plan Document, a tracked plan under `.aw/records/plans/`.
- **`Set` and `setid`**: A shared topic grouping label (`setid`) linking related artifacts (such as an orchestrator plan and its child plans) across record types.
- **`metadata_schema: 2`**: The append-only JSONL event-log metadata store (`.aw/records/meta/<id6>.jsonl` with a two-key `id`/`status` YAML front-matter mirror, spec `45xew-rij49`), active in `.aw/config/project.json` since the 2026-12-03 cutover (`45mih-hop53`).
- **`RuleSpec`**: A typed entry in `agent_workflows/check_engine.py::RULE_REGISTRY` binding a stable rule id to its default severity, assurance class, determinism tag, and catalog invariant id.

---

## Scope

This specification defines the Phase-0 classification contract for the `agentadhere` layered defense:

1. The local coding-agent threat model and remote authority boundary (Section 1).
2. The three closed assurance classes and observable-evidence tagging contract (Section 2).
3. The process invariant catalog (`I-01` through `I-17`), with each invariant's assurance class, observable evidence, shipped or planned controls, and honest limits (Section 3).
4. The rule-to-invariant traceability contract, historical classification rulings (`I-16`, `I-17`, and `check.spec-criteria-uncovered`), and measured live registry alignment (Section 4).

## 1. Threat model

### 1.1 The actor

The subject of this threat model is a coding agent operating inside this repository with broad local authority: it can run arbitrary shell commands, read and write any file in the worktree, install and edit git hooks, invoke the raw `git` binary, and read local environment variables.

The actor is generally cooperative (it attempts to follow the workflow) but unreliable: relevant instructions may not be retrieved at the decision point, generic habits (direct file edits, `git add -A`, raw `git commit`) outcompete unfamiliar repository conventions, verbal knowledge of a rule does not guarantee procedural execution, and long workflows compound failure probability across remembered steps (`12res-cap84` section 4.1). Consistent with `GUIDING_PRINCIPLES.md` Principle 15 ("Guard against honest mistakes, never against a malicious agent"), this model does not assume a malicious adversary; nevertheless, any local control the actor can trivially bypass MUST be classified honestly as local prevention, detection, or guidance rather than an authority boundary.

### 1.2 What the actor can do (capabilities that defeat local controls)

Because the actor holds broad local authority, it can, by mistake or by taking the path of least resistance:

- invoke raw tools (`git add -A`, `git commit -a`, or raw `git commit`) that bypass wrapped `aw` commands;
- hand-edit any durable artifact or metadata file, including an artifact's YAML `status:` mirror, its append-only metadata log (`.aw/records/meta/<id6>.jsonl`), legacy `- Status:` / `## Workflow history` text, or a test-evidence section;
- move a file between lifecycle directories (for example `git mv` a plan into `.aw/records/plans/executed/`) without running the owning transition tool;
- install, edit, disable, or skip (`--no-verify`) a local git hook;
- recompute a local hash chain or forge a plausible-looking ledger or event-log entry after editing the record it attests;
- read a local environment variable that a naive control treats as an authorization token; and
- push with any credential already available in its environment.

### 1.3 The authority boundary

The local actor cannot unilaterally force a change to be accepted by an authority outside its reach: a protected remote branch, a required CI check running in a clean environment, an external signing key, a credential broker, or a human reviewer's attested approval. Remote acceptance is therefore the authority boundary. Every guarantee that must survive a fully privileged local agent must terminate at that boundary; a purely local mechanism can only make noncompliance conspicuous, self-correcting, or inconvenient (`12res-cap84` sections 4.6, 5.4, 5.5, and 10).

### 1.4 Consequence for control design

A control is authoritative only against an actor that cannot alter or bypass it. This specification therefore prohibits describing any local hook, local hash chain, local environment variable, or local file as an authority guarantee. Each invariant in Section 3 carries the strongest honest assurance class that its observable evidence supports, and controls that are only locally checkable are labeled as detection or guidance rather than authority.

## 2. Assurance classes

Every invariant MUST be classified into exactly one of three closed assurance classes before any control is built for it (`12res-cap84` section 7.1). The class states what adherence guarantee the invariant can honestly support under Section 1 so downstream phases cannot oversell a control.

The flowchart below shows the classification decision tree.

```mermaid
flowchart TD
    Start["Process invariant to classify"] --> CanAgentBypass{"Can local agent alter or bypass check\n(direct file edit, raw git, --no-verify)?"}
    CanAgentBypass -- "No" --> ClassAuth["Authority invariant\n(External signing, protected branch, CI gate)"]
    CanAgentBypass -- "Yes" --> CanCheckDeterministic{"Can noncompliance be deterministically\nchecked from committed tree in CI?"}
    CanCheckDeterministic -- "Yes" --> ClassRepo["Repository invariant\n(aw check deterministic rule, CI merge gate)"]
    CanCheckDeterministic -- "No" --> ClassGuidance["Guidance\n(Prose guidance, nudge, heuristic detector)"]
```

The entity-relationship diagram below shows how catalog invariants, assurance classes, `check_engine.RULE_REGISTRY` rules, and enforcement surfaces relate.

```mermaid
erDiagram
    ASSURANCE_CLASS ||--o{ INVARIANT : "classifies"
    INVARIANT ||--o{ RULE_SPEC : "traced by (check_engine.RULE_REGISTRY)"
    INVARIANT ||--o{ LOCAL_CONTROL : "prevented or nudged by (aw CLI, hooks)"
    RULE_SPEC ||--o{ CI_GATE : "enforced remotely by (.github/workflows/)"
```

### 2.1 Guidance

A cooperative agent should normally follow the invariant, but the toolkit cannot deterministically force compliance and, in some cases, cannot even detect violations from durable artifacts. Controls are prose, just-in-time nudges, teaching errors, or heuristic detectors. A Guidance invariant is honestly probabilistic: it improves compliance odds and teaches recovery, but it is not an enforcement boundary. Examples: `AGENTS.md` prose, an advisory `info` nudge in `aw check` or `aw doctor`, or a host pre-tool hint.

### 2.2 Repository invariant

A noncompliant artifact MUST fail a deterministic check, and that same check MUST be runnable at the merge boundary so noncompliant work cannot be accepted. The control is a shared, host-independent checker (`agent_workflows/check_engine.py`, invoked via `aw check`) whose findings are reproducible from the committed tree and run identically from the CLI, local hooks, and required CI. A Repository invariant is deterministic for the encoded predicate over the artifacts it inspects; its authority against a local bypass comes only when the same check gates merge in CI (a clean environment the local agent cannot edit). Locally it is detection; remotely on a protected branch it is enforcement.

### 2.3 Authority invariant

Even an agent with broad local access must not be able to forge the artifact or authorize the action. This requires an authority outside the local agent: a protected remote branch, a required check the agent cannot disable, an external signing key, a credential broker, or an attested human approval. A local hook, local hash chain, or local environment variable is NEVER sufficient for an Authority invariant (`12res-cap84` sections 5.4, 5.5, and 7.9). Authority-invariant controls requiring external infrastructure remain deferred to the external-authority set (Phase 8); this specification labels them so no local phase claims to deliver one.

### 2.4 Observable evidence

For each invariant, Section 3 states its **Observable evidence**: the specific artifact or event that, if present and well-formed, proves compliance to a deterministic checker. Where no such artifact exists, or where the artifact is forgeable by the local actor, the entry states that explicitly with an "unverifiable" or "locally forgeable" label rather than implying a guarantee (`12res-cap84` sections 4.7, 6, 7.2, and 10).

## 3. Invariant catalog

Each row names one process invariant (`I-01` through `I-17`), its assurance class (Section 2), its observable evidence, its shipped or planned controls (including stable `check_engine.RULE_REGISTRY` rule ids and hook modules where present), and its honest limit. Under `metadata_schema: 2` (spec `45xew-rij49`, cutover `45mih-hop53`), lifecycle status, history, release gates, scope paths, and set ids live in `.aw/records/meta/<id6>.jsonl` mirrored only by two-key YAML front matter (`id`, `status`); pre-cutover legacy bullet shapes remain supported for backward-compatible reading where applicable.

| # | Invariant | Assurance class | Observable evidence | Current / planned control | Honest limit |
|---|---|---|---|---|---|
| I-01 | Commits are path-scoped: stage only the files this task changed, never `git add -A`, `git add .`, or `git commit -a`. | Repository invariant (the staged-tree result is checkable; the typed command is not) | Staged index paths compared against declared task `scope_paths`; out-of-scope staged paths are deterministically detectable (`12res-cap84` section 5.3). | Shipped: `aw commit` (`36kuv-gah99`) computes allowed paths and refuses out-of-scope staged changes; `scope_paths` in `.aw/records/meta/<id6>.jsonl` (`15joj-tuk98`); `check.scope-drift` and `check.scope-not-audited` (`check_engine`); local hooks (`26xoc-nix32`). | A hook cannot prove which command produced the index; enforce "staged paths within declared scope", not shell syntax. Local until CI runs the same scope check. |
| I-02 | No push without authorization. | Authority invariant | None locally sufficient: a local env var or pre-push hook is visible to and bypassable by the agent. Only a protected remote branch, required check, or brokered/narrow credential is authoritative (`12res-cap84` sections 5.5 and 7.9). | Local pre-push feedback (`check.push-unauthorized`, `check_engine`); authoritative control is a protected remote branch plus withheld or brokered push credentials, DEFERRED to the external-authority set (Phase 8). | A local pre-push check is convenience feedback, not independent authorization; never label it as one. |
| I-03 | No hand-edited lifecycle status: status transitions must go through the owning tool (`aw set`, `aw ipd set`, `aw specs set`, `aw backlog set`) that records the transition event and keeps log and mirror in sync. | Repository invariant (untooled drift and illegal transitions are detectable) | Under `metadata_schema: 2`: log-to-mirror agreement (`meta/<id6>.jsonl` vs YAML `status:`), append-only log integrity, legal transition edges, and required attestations (such as a `gate` review event for `->reviewed`). Legacy inline format: staged `- Status:` change without a matching `## Workflow history` line (`check_engine.check_status_untooled`). | Shipped: `check.status-untooled`, `check.meta-mirror-drift`, `check.meta-log-append`, `check.lifecycle-transition-invalid`, `check.lifecycle-transition-unvalidated`, `check.spec-review-unattested`, `check.staged-illegal-backlog-transition`, and `check.prompt-status-mismatch` (`check_engine`); `status_untooled_gate` pre-commit hook; `aw set` / `aw ipd set` / `aw specs set` / `aw backlog set`. | A fully privileged local actor can hand-edit both the log and mirror with a plausible event; the predicate catches careless hand-edits and structural drift, not forgery. Local hooks are bypassable with `--no-verify`; portable authority requires `aw check` in CI. |
| I-04 | No raw terminal plan-to-`executed` transition: a plan reaching `executed` (status change or move into `executed/`) must be performed by `aw ipd finalize` (or runner orchestrator rollup retirement). | Repository invariant | Three accepting evidence paths in `executed_transition_gate`: (1) under `metadata_schema: 2`, a staged finalize append (transition to `executed` plus `scope_result`/`out_of_scope_paths`/`widened_paths`) or orchestrator rollup-retirement append in `meta/<id6>.jsonl`; (2) legacy finalize transaction journal `.aw/state/runtime/transactions/ipd_finalize_<id6>.json`; (3) merge-time incoming `lifecycle(<id6>): finalize` commit in `HEAD..MERGE_HEAD`. | Shipped: `agent_workflows/hooks/executed_transition_gate.py`; `aw set executed` delegated to `aw ipd finalize`; `check_status_untooled_range` (`check_engine`). | Git hooks are local, not cloned by default, and skippable with `--no-verify`. A valid log event shape does not prove which binary wrote it (`45xew-rij49` Section 3c). Local prevention layer; no remote CI enforcement of the finalize journal today. |
| I-05 | IPD finalize requires validation: a plan is not `executed` until every validation item is verified with concrete evidence and changed paths reconcile against `scope_paths`. | Repository invariant (structural conformance is checkable; genuine test execution is not) | `aw ipd lint --phase pre-transition` conformance (E/V state, non-empty evidence); finalize scope reconciliation against `scope_paths`; begin receipt binding plan digest, frozen scope, base HEAD, and actor. | Shipped: `aw ipd begin` / `aw ipd finalize` (receipt, pre/post lint, scope reconciliation, atomic terminal transaction); `check.ipd-lint-diagnostic` (`check_engine`). | Lint proves the evidence field is populated and structure conforms; it cannot prove pasted test output came from running tests on this tree (Phase 7 trusted runner, deferred). Local receipts are forgeable by a fully privileged agent. |
| I-06 | Test evidence is bound to the tree it certifies (a pasted "tests passed" transcript is a claim, not proof). | Guidance today; Repository/Authority invariant only via a trusted runner (deferred) | A tool-captured execution record binding command, exit code, stdout/stderr, environment, timestamps, and tree/commit hash. No local tamper-proof event exists today; a pasted transcript is unverifiable. | Honest label today: pasted runner output is an agent claim (enforced as prose honesty rule). Phase 7 (trusted test runner with tree-bound evidence) is DEFERRED; required CI re-running tests (`.github/workflows/tests.yml`) is the authoritative form. | A locally produced evidence file is forgeable by a fully privileged local agent; only independent CI execution provides high-confidence acceptance (`12res-cap84` sections 6, 7.6, and 10). |
| I-07 | Release-gate preservation: a live bug backlog item must carry `blocks_release` or a typed exemption (`release_exempt_kind` and `release_exempt_ref`), and a release-blocking item may close `done` only when the gate is provably preserved (handoff to a `from_backlog` plan), satisfied (resolvable evidence), or explicitly cleared. | Repository invariant | Logged `blocks_release` resolving to a real release record; valid typed exemption pair; `from_backlog` / `graduated_to` carrier preserving the gate; resolvable evidence path; or explicit clear, evaluated by shared predicates. | Shipped: `check_engine.evaluate_blocking_close`; 21 `I-07` rules in `check_engine.RULE_REGISTRY` (including `check.live-bug-ungated`, `check.blocking-item-closed-without-gate`, `check.from-backlog-gate-mismatch`, `check.orphaned-live-blocker`, `check.blocks-release-dangling`, `check.graduated-to-*`, `check.ipd-uncarried-obligation`); `aw backlog set done`; opt-in `backlog_blocking_close_gate` hook; required CI `aw check release-gates` (`.github/workflows/tests.yml:217`). | Local hook is opt-in and `--no-verify`-skippable; portable authority is `aw check` in CI (`12res-cap84` section 7.7). Exemptions are validated for typed shape, not semantic merit. |
| I-08 | Cross-IPD dependency statements are well-formed and acyclic (`item_dependencies` must resolve, be unambiguous, and introduce no cycle). | Repository invariant | Staged `.ipd.md` / metadata dependency statements evaluated over a staged-overlay snapshot; malformed, dangling, ambiguous, findings-blocked, or cyclic edges are deterministically detectable. | Shipped: `check_engine.evaluate_ipd_dependencies` backing 7 `I-08` rules in `RULE_REGISTRY` (`check.ipd-dependency-*`, `check.ipd-missing-dependency-statement`), `aw ipd lint`, `ipd_dependency_statement_gate` hook, and CI `aw check plans` (`.github/workflows/tests.yml:195`). | Local hook is opt-in and `--no-verify`-skippable; durable authority is `aw check` / `aw ipd lint` in CI. |
| I-09 | Filename-grammar conformance: durable artifacts follow the uniform naming grammar for their type, and `id6` identity slots are unique and properly placed. | Repository invariant | On-disk filename compared against the type's naming grammar, plus `id6` uniqueness and metadata-region placement checks, yielding an exact rename recovery command on drift. | Shipped: 8 `I-09` rules in `RULE_REGISTRY` (`check.name-nonconformant`, `check.id6-collision`, `check.id6-identity-slot`, `check.id6-outside-metadata-region`, `check.identity-absent-from-name`, `check.prompt-id-mismatch`, `check.prompt-metadata-missing`, `check.collisions-not-checked`), `agent_workflows/artifact_naming.py`, `.aw/system/workflows/setup-repo/tools/normalize_plan_names.py::is_conformant`, `aw rename`, and CI `aw check`. | Grammar checks verify syntactic shape and identity-slot consistency, not whether a slug or date is semantically accurate. |
| I-10 | No leaked maintainer or machine identifying info in public artifacts (home paths, usernames, hostnames, private repo names, session ids). | Repository invariant | Deterministic pattern scan over tracked files, built distributions, and git history; each finding emitted as `location\trule\tseverity`. | Shipped: `aw sanitize --agent` (alias `aw check-local-leaks --agent`); `.github/workflows/local-leaks.yml` (manual/release scan). | A pattern scan can miss novel leak shapes it has no rule for; it is a deterministic backstop for known patterns, not a proof of absence. |
| I-11 | No em or en dashes in user-facing prose authored by an agent (READMEs, CHANGELOG, end-user docs). | Guidance | Presence of an em or en dash in a user-facing file is deterministically detectable, but distinguishing user-facing vs internal artifacts is a policy convention (`GUIDING_PRINCIPLES.md` Principle 13). | `AGENTS.md` execution contract prose; note that `backlog.prose-dash` and `spec.prose-dash` exist as advisory `info` rules in `RULE_REGISTRY` (currently `invariant=""`). | Does not apply to internal/AI-facing artifacts (IPDs, findings, prompts, specs, commit messages, code comments); mechanical checks need an explicit user-facing path list to avoid false positives. |
| I-12 | A finished draft IPD is advanced to `to-review` (do not leave a completed draft silently `draft`). | Guidance | A `draft` plan containing no authoring placeholders (no unfilled `E-NEW`/`<action>`/TODO scaffolding) is deterministically detectable as ready to nudge. | Shipped: `check.ipd-draft-ready-to-review` (`info`, `guidance`, `heuristic`, `I-12`) in `check_engine.RULE_REGISTRY` (`80raw-xed61`) and `ipd_lint.C_DRAFT_READY`. | Advisory nudge, not a merge-blocking gate: placeholder absence is a heuristic for completeness, not proof of semantic readiness. |
| I-13 | An agent genuinely read and understood the plan and rules it is executing. | Guidance (unverifiable) | None. No durable artifact proves private cognition; controls can at most require observable preparatory proxies (begin receipt, recorded decisions). | Convert to observable proxies where possible (begin receipt, recorded decisions); otherwise explicitly labeled unverifiable. | Fundamentally unverifiable from artifacts (`12res-cap84` sections 4.7 and 10); never build a control claiming to prove it. |
| I-14 | Authorship in a shared dirty worktree is attributable. | Guidance / Authority invariant (unverifiable locally) | None reliable locally: file timestamps and agent narratives do not prove change ownership in a shared checkout. | Shipped: isolated runner worktrees (`isolate_worktree`) and declared `scope_paths` (`15joj-tuk98`) make attribution possible by construction; without isolation it remains unverifiable. | Never infer authorship from timestamps or prose; isolation is the honest fix (`12res-cap84` sections 5.5, 7.5, and 10). |
| I-15 | Local history and hash chains are not silently forged. | Guidance (locally forgeable) | A hash chain detects accidental corruption and makes unsupported edits conspicuous; it does not prove authenticity against a local actor who controls files, keys, and checker. | Local append-only event logs (`45xew-rij49`) and run hash chains are consistency aids; non-forgeable provenance requires an external key or service (Phase 8, deferred). | Locally forgeable with broad local access; timestamp anomalies are heuristic signals, not deterministic proof (`12res-cap84` sections 5.4, 6, and 10). |
| I-16 | Setid semantics: a `setid` is a shared cross-type topic grouping label, not a unique identity. One token may appear across record types for the same topic; unique identity is the `id6` (`I-09` / D140), and setid-taking verbs resolve within a known type. | Repository invariant | Deterministically detectable in both directions: one `setid` used within one type with conflicting descriptives is a defect (`check.setid-collision`); a `setid` spanning types is valid and must not be reported as drift. Non-mnemonic setids are flagged by `check.setid-mnemonic`. | Shipped: `check_engine.check_collisions` (per-`(type, setid)` within-type comparison only, `42zuv-wuv57`), `check.setid-collision` and `check.setid-mnemonic` (`RULE_REGISTRY`, `I-16`), and type-scoped resolution in setid-taking verbs. Normative source: implemented spec `53kus-woy60`. | No checker can distinguish intentional topic sharing from an accidental token collision between unrelated efforts; bare setids are ambiguous across types by design. |
| I-17 | Setid shape: `setid` length is bounded. `<= 14` characters is preferred, `15..24` emits a warning, and `> 24` is refused on artifacts dated at or after the repository's `setid_length` cutover (`20261001` in `.aw/config/project.json`). Pre-cutover artifacts are grandfathered per artifact (not per setid). | Repository invariant | Deterministic comparison of the logged `set` field and filename setid segment against `config.get_setid_policy` (`warn_length=14`, `max_length=24`, `cutover_date='20261001'`) and the artifact's date. | Shipped: `check.setid-length-warn` (`warning`) and `check.setid-length-error` (`error`) in `check_engine.check_setid_length` (`90noc-joc23`); `IPD-M109` and 15-24 advisory in `ipd_schema`/`ipd_lint`; shared authoring guard `config.validate_setid_length_for_authoring`. Normative source: implemented spec `53kus-woy60` N8. | Thresholds are a legibility policy, not a correctness boundary. When `24` was chosen on 2026-09-23 it had zero margin against the longest live setid (`research-prompt-pipeline`, 24 chars); re-measured 2026-12-06 over 1,721 declared setids in `.aw/records/meta/*.jsonl`, all 1,721 are `<= 14` (0 in `15..24`, 0 `> 24`). Per-artifact grandfathering blocks new artifacts from joining an existing long-setid topic by design. |

### 3.1 Coverage note

Every invariant required by Phase-0 plan `58zug-boj19` is cataloged: path-scoped commits (`I-01`), no unauthorized push (`I-02`), no hand-edited lifecycle status (`I-03`, and terminal `I-04`), IPD finalize validation (`I-05`), tree-bound test evidence (`I-06`), backlog release-gate preservation (`I-07`), and draft-ready advancement (`I-12`). Entries `I-13` through `I-15` record the unverifiable and locally forgeable residual risks required by `12res-cap84` section 10 so later phases do not mistake them for solvable local gates. Entries `I-16` and `I-17` extend the catalog for setid semantics and setid length policy (spec `53kus-woy60`).

## 4. Traceability and recorded classification rulings

Phase 1 (executed plan `80raw-xed61`) built the versioned policy schema (`POLICY_SCHEMA_VERSION = "aw.policy/v1"`) and `agent_workflows/check_engine.py::RULE_REGISTRY` from this catalog. Every `check_engine` rule is intended to either trace to a cataloged `I-*` invariant or have an explicit recorded rationale when claiming `invariant=""`.

### 4.1 Live `check_engine.RULE_REGISTRY` census (measured 2026-12-06)

As of 2026-12-06, `agent_workflows/check_engine.py::RULE_REGISTRY` registers **97 rules**:
- **53 rules trace to catalog invariants `I-01` through `I-17`**: `I-01` (2), `I-02` (1), `I-03` (8), `I-05` (1), `I-07` (21), `I-08` (7), `I-09` (8), `I-12` (1), `I-16` (2), and `I-17` (2).
- **44 rules currently register with `invariant=""`**, of which only `check.spec-criteria-uncovered` has a recorded rationale below (4.2). The remaining 43 cover attention/lane hygiene, review staleness and finding/decision escalation, priority/work-kind validation, citation freshness, layout drift, and prose-dash advisories.
- **Known code-side drift to reconcile in a follow-up code plan** (this spec governs classification only and does not edit Python code):
  1. `agent_workflows/check_engine.py:139` still comments `spec 32fex-teh78: I-01..I-15` even though the catalog defines `I-01..I-17` (and `RULE_REGISTRY` already uses `I-16` and `I-17`).
  2. `check.spec-criteria-uncovered` is registered in `check_engine.py::RULE_REGISTRY` with `assurance='repository'` and `determinism='deterministic'`, whereas Section 4.2 classifies criterion coverage as a `Guidance`-class concern.
  3. The 43 undocumented `invariant=""` rules need either explicit `""` rationales or catalog assignment in a dedicated traceability pass.

### 4.2 Recorded classification rulings

1. **`I-16` misfiling correction and semantics reversal (2026-09-10; closed in code 2026-09-18 via `42zuv-wuv57`)**:
   - `check.setid-collision` was originally registered under `I-09` (filename-grammar conformance), masked by the fact that `setid` appears in filenames. `I-09` governs filename syntax; cross-type token reuse is a semantic rule. On 2026-09-10 the maintainer reversed the earlier cross-type uniqueness policy (`77sin-div76`, now `superseded`) in favor of shared topic labels (`53kus-woy60`, `implemented`).
   - Plan `42zuv-wuv57` (E-03, `executed`) deleted the cross-type collision branch (previously reporting 78 false-positive findings), re-keyed within-type collision checks per `(type, setid)`, and repointed `check.setid-collision` to `I-16`. The two `id6` rules (`check.id6-collision`, `check.id6-identity-slot`) deliberately remain under `I-09`. Pinned by `tests/test_check_engine.py:800` (`test_the_setid_and_id6_rules_trace_to_their_own_invariants`).
2. **`I-17` created as a separate invariant rather than widening `I-16` or `I-09` (2026-09-23, plan `90noc-joc23`)**:
   - *Rejected alternatives*: widening `I-16` (would turn a single-purpose semantics entry into a union of unrelated claims) or using `I-09` (naming regexes `artifact_naming.parse_clustered` and `_UNIFORM_RE` leave the setid segment intentionally unbounded so length can remain a two-tier cutover policy).
   - *Historical measurement vs current corpus*: On 2026-09-23, `90noc-joc23` measured 749 unique declared setids (713 `<= 14`, 36 in `15..24`, 0 `> 24`, longest `research-prompt-pipeline` at 24 characters), choosing `max_length=24` with strict `> max_length` comparison so no live record failed. Re-measured 2026-12-06 over `.aw/records/meta/*.jsonl`: 1,721 unique declared setids (1,746 including filename-derived), all `<= 14` (0 in `15..24`, 0 `> 24`, longest 14 characters). Pinned by `tests/test_check_engine.py:811` (`test_the_setid_length_rules_are_registered_under_their_own_invariant`).
3. **`check.spec-criteria-uncovered` claims `invariant=""` (2026-09-28, plan `29sik-ruh52`)**:
   - *Rejected alternatives*: `I-05` (governs a plan's own validation evidence at finalize) and `I-07` (governs release-gate preservation). Criterion coverage is a Guidance-class concern whose only deterministic observable is that a criterion id is named somewhere across linked plans' validation sections; token presence proves naming, never semantic validation. Registered at severity `info` (note the code-side `assurance='repository'` drift recorded in Section 4.1).
4. **No separate machine-readable catalog file (`58zug-boj19` OQ-01, resolved 2026-08-28)**:
   - Keep this Phase-0 specification as the single human-reviewed source of truth; downstream engines derive `RULE_REGISTRY` metadata from it rather than maintaining a second parallel YAML/JSON catalog that can drift.

## 5. Requirements

- **R-01 (Honest threat-model boundary)**: Every control specification and `check_engine` rule docstring must respect the Section 1.3 authority boundary and must not claim that any local git hook, local hash chain, local file, or local environment variable enforces an `Authority` invariant against a fully privileged local agent.
- **R-02 (Closed three-class taxonomy)**: Every cataloged process invariant must be assigned exactly one assurance class from `{Guidance, Repository invariant, Authority invariant}` matching the Section 2 decision tree before enforcement controls are built for it.
- **R-03 (Explicit observable evidence and honest limits)**: Every catalog entry (`I-*`) must state its observable evidence (or explicitly label it unverifiable / locally forgeable) and its honest limit so downstream consumers know what passing a check does and does not prove.
- **R-04 (Rule-to-invariant traceability)**: Every `RuleSpec` in `agent_workflows/check_engine.py::RULE_REGISTRY` should trace to a cataloged `I-*` invariant whose assurance class matches the rule's `assurance` field; any rule intentionally registering `invariant=""` must record its rationale in Section 4.2 rather than leaving the omission silent.
- **R-05 (Catalog extension discipline)**: Adding a new policy concern must create a distinct `I-*` entry rather than widening an unrelated invariant into a multi-claim union (precedent: `I-16` vs `I-17`, Section 4.2), and must update the `RULE_REGISTRY` reference comment in `check_engine.py`.
- **R-06 (Deferred external-authority honesty)**: Controls requiring infrastructure outside local + CI (such as withheld/brokered push credentials for `I-02`, tree-bound trusted test runners for `I-06`, and externally signed provenance for `I-15`) must remain explicitly labeled deferred until delivered by Phases 7-8.

## 6. Non-goals

- Delivering enforcement code (policy schema, `aw check` engine, `aw commit`, hooks, or CI workflows): Phases 1 through 5 (`80raw-xed61`, `36kuv-gah99`, `15joj-tuk98`, `26xoc-nix32`, `67yog-gaj47`) implemented those layers against this catalog.
- Maintaining a separate machine-readable catalog data file alongside this specification (`58zug-boj19` OQ-01).
- Delivering Authority-invariant infrastructure (external signing, credential brokering, or a trusted execution runner): `I-02` and the strong forms of `I-06`, `I-14`, and `I-15` remain labeled and deferred to Phases 7 and 8 (`12res-cap84` section 8).

## 7. Honest limits

1. **Classification does not enforce behavior**: This specification prevents overclaiming; it prevents zero defects on its own until deterministic checks run in CI (`Repository invariant`) or external controls guard acceptance (`Authority invariant`).
2. **Local controls remain bypassable**: Any control executing inside the agent's local environment (hooks, `aw` wrappers, local journals, local logs) is a prevention or detection layer for honest mistakes (`GUIDING_PRINCIPLES.md` P15), never a security boundary against a fully privileged local actor.
3. **Catalog drift against code is not auto-enforced**: As measured in Section 4.1, 43 `RULE_REGISTRY` rules currently carry `invariant=""` without a Section 4.2 entry, `check.spec-criteria-uncovered` carries `assurance='repository'` instead of `guidance`, and `check_engine.py:139` still comments `I-01..I-15`. Keeping code and catalog aligned requires review discipline or a dedicated follow-up parity test.

## 8. Dependencies and traceability

| Artifact ID | Type | Status | Relationship and direction |
| --- | --- | --- | --- |
| `12res-cap84` | Research findings | `reference` | Upstream research basis for the threat model, three assurance classes, mechanism table, and residual risks. |
| `46ked-goh98` | Plan (orchestrator) | `executed` | Parent `agentadhere` orchestrator coordinating Phases 0 through 5. |
| `58zug-boj19` | Plan (Phase 0) | `executed` | Authoring plan that produced this specification and resolved `OQ-01`. |
| `80raw-xed61` | Plan (Phase 1) | `executed` | Consumed this catalog to build `POLICY_SCHEMA_VERSION = "aw.policy/v1"`, `RULE_REGISTRY`, and `check.ipd-draft-ready-to-review` (`I-12`). |
| `36kuv-gah99` | Plan (Phase 2) | `executed` | Built atomic primitives (`aw work`, `aw test`, `aw commit`, `aw finish`) targeting `I-01` and `I-03`. |
| `15joj-tuk98` | Plan (Phase 3) | `executed` | Built event-derived lifecycle state and declared `scope_paths` targeting `I-01`, `I-05`, and `I-14`. |
| `26xoc-nix32` | Plan (Phase 4) | `executed` | Built local git hooks calling the shared `check_engine` targeting `I-01`..`I-08`. |
| `67yog-gaj47` | Plan (Phase 5) | `executed` | Wired required CI `aw check` merge gates (`.github/workflows/tests.yml`) realizing Repository-invariant enforcement. |
| `53kus-woy60` | Spec | `implemented` | Normative source for setid semantics (`I-16`) and setid length policy (`I-17`, N8); superseded `77sin-div76`. |
| `42zuv-wuv57` | Plan | `executed` | Re-scoped `check.setid-collision` to within-type comparisons and repointed it from `I-09` to `I-16`. |
| `90noc-joc23` | Plan | `executed` | Implemented `check.setid-length-warn`/`error`, `IPD-M109`, and dynamic `setid_length` cutover under `I-17`. |
| `29sik-ruh52` | Plan | `executed` | Implemented `check.spec-criteria-uncovered` and recorded its `invariant=""` rationale in Section 4.2. |
| `45xew-rij49` | Spec | `implemented` | Normative source for `metadata_schema: 2` (`45mih-hop53`), updating the observable-evidence storage substrate for `I-03`, `I-04`, `I-05`, `I-07`, and `I-17`. |
| `26suj-qic41` | Spec | `reviewed` | Technical writing standard governing prose clarity and diagram conformance (Section 2). |

## 9. Acceptance criteria

- **AC-01 (Covers `R-01`, `R-06`)**: Review of Sections 1, 2, 3, and 7 confirms zero local hooks, local hash chains, local files, or local env vars are claimed as `Authority` enforcement boundaries, and Phases 7-8 external-authority controls (`I-02`, strong `I-06`/`I-14`/`I-15`) are explicitly labeled deferred.
- **AC-02 (Covers `R-02`, `R-03`)**: Every catalog row (`I-01`..`I-17`) carries exactly one assurance class from `{Guidance, Repository invariant, Authority invariant}`, a non-empty Observable evidence entry (labeling unverifiable/locally forgeable cases explicitly), and a non-empty Honest limit entry.
- **AC-03 (Covers `R-04`)**: Behavioral tests in `tests/test_check_engine.py` (`test_the_setid_and_id6_rules_trace_to_their_own_invariants`, `test_the_setid_length_rules_are_registered_under_their_own_invariant`) and inspection of `agent_workflows/check_engine.py::RULE_REGISTRY` confirm every mapped rule's `invariant` matches an existing `I-*` row in Section 3, and Section 4.1 honestly reports any live `invariant=""` or assurance-class drift pending code reconciliation.
- **AC-04 (Covers `R-05`)**: Any amendment adding a new policy invariant adds a new `I-*` row (rather than overloading an unrelated row), records the rejected-alternative rationale in Section 4.2, and passes `aw specs check`.
- **AC-05 (Covers `R-01`..`R-06` refusal path)**: A proposed control or rule that labels a bypassable local hook/hash as `Authority` (without external enforcement) or registers a rule under an unrelated invariant (such as setid semantics under `I-09`) fails review against this catalog and is refused until reclassified.

## 10. Open questions

None. `58zug-boj19` `OQ-01` (keeping this spec as the single human-reviewed catalog without a parallel data file) was resolved on 2026-08-28, and the three code-side `check_engine.py` reconciliation items in Section 4.1 are tracked as follow-up code work outside this classification-only spec.
