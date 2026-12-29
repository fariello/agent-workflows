---
id: 79sof-juf79
status: reference
---
<!-- aw-managed: metadata lives in .aw/records/meta/79sof-juf79.jsonl; use `aw show 79sof-juf79`; agents read .aw/AGENT_QUICKSTART.md -->

> Produced by `aw research run` (`research-20261229T073846Z-529439`, 2026-12-29)
> - Participant: `agy` | Runner: `agy` | Model: `host-default`
> - Web access: `host-managed` (agy provides built-in web search when host network is enabled)
> - Originating prompt: `99hob-wam11` | Elapsed: 348.8s
# Design Research Report: Tracking and Surfacing a Human-Owned Checklist in `aw`

- **Date (UTC):** 2026-12-29
- **Runner / Model:** `agy` / `host-default`
- **Web-access posture:** `host-managed` (live web searches verified on 2026-12-29; codebase verified read-only at current `HEAD`)
- **Target output:** `.aw-research-outbox/agy.md`

---

## Executive Summary

### Recommendation (One Paragraph)

Do **not** create a new tracked record type, a new directory tier, a sixth attention class, or a central per-human task database. Instead, track every human-only obligation in the artifact that already owns the work by adding **two small optional facets** to existing schemas -- **`Action-Owner: human[:<role>]`** (default `agent`, paired with a bounded single-line **`Why-Human:`** justification) on `backlog` items, and **`Gate-Kind: human`** in `agent_workflows/attention_contract.py` (`GATE_KINDS`) for `blocked` backlog items and `deferred` specs -- while normalizing open-question `owner` fields (`aw oq` and legacy `### OQ-NN:` blocks) to the same closed `human` actor vocabulary. Surface all human-owed work through **one pure, read-only derived view** (`aw next --human`, extending the existing cross-tree view with `--all-projects` for read-only multi-repo aggregation over `~/.aw/registry.json`), synthesizing six authoritative sources in one deterministic pass: human-owned backlog items, `Gate-Kind: human` artifacts, `reviewed` specs/plans awaiting human approval, `Attended: required` plans, unresolved blocking human-owned open questions, and `STRANDED`/`UNKNOWN` lanes (plus the existing gitignored `.aw/setup-repo-needed.md` marker as a read-only local note). Keep durable, leak-sanitized obligations git-tracked in `.aw/records/`, place only bounded personal **snooze/mute timestamps** in user-local `$XDG_STATE_HOME/aw/human-snooze.json` (never created on read, never weakening `Blocks-Release` or `aw check`), enforce closure via the existing `--by-human` attestation plus the shipped `AW_EXECUTION_ROLE=worker` runtime block, and limit proactive agent push reminders to a single <=15-word line surfaced only at session start or when a human obligation directly blocks the current task.

---

## Detailed Findings

### 0. Codebase Baseline Reconciliation (Brief Snapshot vs. Live `HEAD` on 2026-12-29)

Inspecting the live repository read-only reveals that several capabilities described as absent in the originating prompt have already shipped in `agent-workflows`, while the core gap for standalone human-owned work, `Gate-Kind: human`, and a unified human queue view remains open:

| Area | Stated in Originating Brief | Verified Live Codebase State (2026-12-29) | Design Implication |
| :--- | :--- | :--- | :--- |
| Top-level `aw next` | "`aw next` does not exist at top level; `todo` is an alias of `attention`." | `aw next` is now the canonical top-level command; `attention`, `att`, and `todo` are its aliases (`agent_workflows/cli.py:: _build_parser_impl`, line 7969; `worksequence 80bup-tip78`). | Attach `--human` / `--no-human` and `--all-projects` directly to `aw next`; deprecate the stale `todo` alias. |
| Structured open questions (`OQ-NN`) | "`### OQ-NN` has NO consumer anywhere: nothing validates it and nothing aggregates it." | Structured `aw oq` (`add`, `revise`, `list`, `show`, `resolve`, `defer`, `check`) is shipped in `agent_workflows/open_questions.py`, `agent_workflows/oq_cli.py`, and `agent_workflows/question_schema.py` (`aw.question/v2`), stored in `.aw/records/meta/<id6>.jsonl`, with `aw next --oqs` and `-o oqs`. However, `owner` remains a free-text string (`MAX_OWNER_LENGTH = 120`), not a closed actor token. | Build directly on `aw oq`; normalize `owner` to a closed actor enum (`human[:<role>]` / `agent` / `external`) and fold blocking human OQs into `aw next --human`. |
| Attended plans | Not yet present. | Plans support `attended: required` (`agent_workflows/ipd_schema.py`, `agent_workflows/attended_session.py`), surfaced via `aw next --attended` / `--no-attended` and `attention.py` schema v6 (`attended`, `attended_waiting_on`). | Reuse `attended: required` verbatim as one input to `aw next --human`; do not overload it for non-plan out-of-repo tasks. |
| Metadata storage | Bullet front matter inside `.md` files. | Most records now use append-only `.aw/records/meta/<id6>.jsonl` logs with a minimal `id`/`status` YAML stub and mandatory writer-side leak checks (`agent_workflows/artifact_meta.py::_check_leak_sanitizer`), with dual-read compatibility for legacy bullet front matter. | Define new fields in `artifact_meta` JSONL schema AND bullet front-matter dual-read grammar so both layouts work identically. |
| Cross-repo reads | `~/.aw/` project registry only. | `agent_workflows/project_registry.py` (`~/.aw/registry.json`) AND read-only peer federation (`agent_workflows/federation.py`, `aw next --federation`, `QualifiedId`, `GIT_OPTIONAL_LOCKS=0`) are shipped. | Reuse `federation.py`'s strict read-only git/file reader over `project_registry.py` for `aw next --human --all-projects`. |
| Anti-self-approval | `--by-human` flag without TTY gating. | `agent_workflows/status_set.py::policy_caller_is_automated` now hard-blocks `--by-human` whenever `AW_EXECUTION_ROLE=worker` is set in the runtime environment, while keeping `--by-human` usable in interactive sessions. | Apply the exact same `AW_EXECUTION_ROLE=worker` + `--by-human` rule to human-owned backlog closure, `Gate-Kind: human` clearing, and human-owned `aw oq` resolution. |
| Synthetic attention trees | Only file-backed trees tracked. | `lanes` (`STRANDED`, `UNKNOWN`, `LIVE`, `LANDED`, `EMPTY`, `SUPERSEDED`) is a synthetic non-file tree in `agent_workflows/attention_contract.py::_LANES_MAP`, mapped onto the existing five classes (no 6th class). | Proves derived human obligations need neither a new file tree nor a 6th attention class. |
| Release record interim note | Release record contains an interim prose exception. | `.aw/records/releases/20260820-aw200-01-60zop-sep21-2-0-0.release.md` has already been cleaned up to state that blockers live strictly on per-item `Blocks-Release` fields. | Migration step documents both the verified clean state in this repo and the general procedure for any managed repo carrying an interim prose note. |
| Dead actor code | `DecisionGate` with `requires_human: bool = True` unreachable. | Verified still present in `agent_workflows/run_gates.py` (`DecisionGate`, `GateDecision`, `evaluate_gate`) and unreferenced by the CLI. | Explicitly retire or isolate `run_gates.py` so the codebase does not carry a second competing human-gate abstraction. |

**What is still genuinely missing at live `HEAD`:**
1. No `Action-Owner: human` (or equivalent) facet on `backlog` items for standalone out-of-repo human obligations (hosting UI toggles, credentialed publishes, external vendor requests, manual trials).
2. No `Gate-Kind: human` in `attention_contract.py::GATE_KINDS` (`artifact | decision | todo | issue | date | external`), so a `blocked` backlog item or `deferred` spec still cannot express "waiting on an undecided human".
3. No normalized actor token on open questions (`question_schema.py` still allows arbitrary strings in `owner`).
4. No single unified `aw next --human` (or `--all-projects`) projection combining approvals, attended plans, human OQs, human backlog items, `Gate-Kind: human` items, stranded lanes, and local setup markers, and no local snooze/mute overlay.

---

### 1. Option Comparison (Question 1 / Deliverable 2)

We evaluate all four candidate architectures against build cost, maintenance cost, single-source-of-truth compliance, and immunity to the two recorded failure modes of the deleted operational-action ledger (`agent_workflows/actions.py`: redundancy with `backlog`, and write-on-read stamping `.aw/state/`).

| Criterion | (a) New Tracked Record Type (`.aw/records/human/`) | (b) Actor/Owner Facet + `Gate-Kind: human` + Pure Derived View | (c) Promote Open-Question Blocks (`aw oq`) & Aggregate | (d) Per-Human Cross-Repo Store Outside Git (`~/.aw/human/`) |
| :--- | :--- | :--- | :--- | :--- |
| **Build cost** | **Very High** (40-50 touchpoints: `layout.py`, `artifact_types.py`, `selectors.py`, `attention_contract.py`, `check_engine.py`, `status_set.py`, CLI, installer, README, SSOT tests). | **Low** (~8-12 touchpoints: optional `action_owner`/`why_human` on `backlog`, 7th `GATE_KINDS` entry `human`, read-only `--human` filter/projection in `attention.py`, `--all-projects` scan via `project_registry.py`). | **Low** (already mostly built in `open_questions.py`/`oq_cli.py`; only needs closed `owner` normalization + projection into `aw next --human`). | **Medium-High** (new schema, locking, cross-repo reconciliation, sync/garbage-collection against repo deletes/renames, backup story). |
| **Maintenance cost** | **High.** Permanent parallel lifecycle tier, duplicate verb family, recurring drift in help text, docs, and tests. | **Very Low.** Reuses `backlog`, `specs`, `plans`, `aw check`, `Blocks-Release`, `artifact_meta`, and `aw next`. | **Low.** One schema (`aw.question/v2`) already maintained on `.aw/records/meta/`. | **High.** Two sources of truth to reconcile across ~20 repos; broken references whenever branches rebase or repos move. |
| **Single Source of Truth (SSOT)** | **Violates SSOT.** Spec approvals, plan OQs, and release blockers already live on their owning artifacts; copying them into `human/` creates two states that drift. | **Satisfies SSOT.** Every obligation lives once: approvals on specs/plans, questions on artifacts, standalone tasks on `backlog`. View is pure derivation. | **Partial SSOT.** Satisfies SSOT for in-artifact questions, but **cannot represent** standalone out-of-repo tasks (e.g. "enable GitHub branch protection") or spec approvals without inventing fake parent artifacts. | **Violates SSOT.** Splits repo work across git history and a private home DB invisible to `aw check`, CI, and collaborators. |
| **Deleted-ledger failure #1 (backlog redundancy)** | **Recreates it verbatim.** A human task with status, priority, release gate, and history IS a backlog item with a human assignee. | **Eliminates it.** Standalone human tasks *are* `backlog` items; no second task tier exists. | **Avoids it** for questions, but leaves standalone human tasks homeless (pushing users back to prose or ad-hoc files). | **Recreates it outside git.** Duplicates the backlog tier in `~/.aw/`, invisible to repo checks. |
| **Deleted-ledger failure #2 (write-on-read)** | Avoidable in theory, but historically tempted eager state-dir initialization on scan. | **Structurally impossible.** `aw next --human` is a pure read-only scan (`GIT_OPTIONAL_LOCKS=0`, zero file/dir creation). | **Structurally impossible.** Reads existing meta JSONL logs read-only. | **High risk.** Cross-repo caches/indices routinely stamp `~/.aw/` or repo state on scan unless aggressively guarded. |
| **Multi-repo ergonomics** | Poor without cross-repo scan. | **Strong** when paired with read-only `aw next --human --all-projects` over `~/.aw/registry.json`. | Repo-local unless aggregated by `aw next --all-projects`. | Strong UX for a single person, but catastrophic for repo integrity and portability. |

#### Ranked Verdict

1. **Rank 1 (BUILD): Option (b) composed with Option (c), plus read-only cross-repo projection over `~/.aw/registry.json`.**
   Options (b) and (c) are not competitors; they cover disjoint halves of the exact same SSOT principle:
   - Option (c) (already largely built as `aw oq`) owns **decisions embedded inside an existing plan or spec** (no duplicate backlog item created).
   - Option (b) owns **standalone human-only operational tasks** (via `Action-Owner: human` on `backlog`), **human-blocked existing artifacts** (via `Gate-Kind: human`), and **lifecycle-inherent approvals/attended plans/stranded lanes** (already encoded in native statuses).
   - A **pure read-only view** (`aw next --human`, optionally `--all-projects`) unifies both into one human queue with zero new record types and zero write-on-read.
2. **Rank 2 (Partial / Insufficient alone): Option (c) alone.** Solves the 16 plan OQs, but leaves out-of-repo hosting UI tasks, credentialed publishes, spec approvals, and release-record prose TODOs unsolved.
3. **Rank 3 (Reject as primary store; borrow only for local snooze): Option (d).** A cross-repo `~/.aw/` store is the right home for **ephemeral personal snooze preferences** (`$XDG_STATE_HOME/aw/human-snooze.json`), NOT for authoritative task state. Storing real obligations outside git breaks `aw check`, CI release gating, fresh clones, and collaboration.
4. **Rank 4 (Hard Reject): Option (a).** Directly repeats the architectural mistake that caused `agent_workflows/actions.py` to be deleted. "A new noun does not automatically require a new model or abstraction; compare semantics, not names."

---

### 2. Where State Lives: Git-Tracked vs. Untracked vs. Per-Human Home Store (Question 2)

A clean two-tier separation resolves both the **durability** requirement and the **privacy** requirement without duplicating truth:

| State Category | Location | Git-Tracked? | Durability | Privacy & Sanitization | Participates in `aw check` / `Blocks-Release`? |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Authoritative repo obligations** (spec/plan approvals, blocking OQs, `Gate-Kind: human`, standalone human `backlog` items) | `.aw/records/{backlog,specs,plans}/` + `.aw/records/meta/<id6>.jsonl` | **Yes** | Survives fresh clones, CI, machine loss, and collaborator handoff. | **Mandatory sanitization.** Writer enforces `_check_leak_sanitizer` and `_check_no_absolute_paths_in_text` (`artifact_meta.py`), plus `aw sanitize --agent` pre-publish check. No third-party emails, real names, credentials, or local paths. | **Yes** (fail-closed in `aw check` and `Blocks-Release`). |
| **Local bootstrap reminder** (`.aw/setup-repo-needed.md`) | `.aw/setup-repo-needed.md` | **No** (gitignored) | Recreated by `aw install` if needed on a fresh box; deleted by `/aw-setup-repo`. | Box-local only; never enters git history. | Read-only display note in `aw next --human`; never fails CI. |
| **Personal reminder suppression (snooze)** | `$XDG_STATE_HOME/aw/human-snooze.json` (fallback `~/.aw/state/human-snooze.json`) | **No** (outside all repos) | Machine-local; safe to lose (loss only restores reminders, never loses an obligation). | Strictly private to the user's home directory; may contain personal snooze reasons without leaking to public git history. | **Never suppresses `aw check` or `Blocks-Release`.** Affects push/pull display only. |
| **Private personal tasks that cannot be sanitized** (e.g. naming private third parties, personal credentials, or sensitive business matters) | **Outside `aw`** (user's own personal task manager) OR a private repo using `aw`'s existing non-public `records_backend` | **Never in a public repo** | Owned by the user's personal tool / private backup. | Zero leak risk into public git history. | N/A (if it gates a public release, file a *sanitized* placeholder in tracked `backlog`, e.g. `"Confirm external vendor API quota increase"` without naming individuals). |

**Why untracked in-repo files (like `comms/untracked/QUESTION-QUEUE.md`) are rejected for durable obligations:**
An untracked file inside a working tree vanishes on a fresh clone, disappears in isolated worktrees (`.aw/worktrees/<name>`), is invisible to `aw check` and CI, and silently breaks release gating. The sole justified gitignored marker is `.aw/setup-repo-needed.md`, precisely because setup state is box-local and pre-dates repo record initialization.

**Why a private `~/.aw/human/tasks` store is rejected:**
Moving authoritative obligations out of the repo into `~/.aw/` splits truth across two storage planes. `aw check release-gates` in CI cannot read `~/.aw/`, a collaborator cloning the repo sees a clean queue while a release-blocking human task hides on one laptop, and renaming/deleting repos leaves orphaned tasks. Cross-repo visibility is achieved instead by **read-only federation/registry aggregation** (`aw next --human --all-projects`), where each repo remains the single source of truth for its own obligations.

---

### 3. Exact Data Model, Status Enum, Attention Mapping & Worked Examples (Question 3 / Deliverable 3)

#### 3.1 Minimal Extensions to Existing Vocabularies

We reuse `Id` (`id6`), `Set`, `Priority` (`high | medium | low`), `Work-Kind` (`bug | feature | chore | security | followup`), `Blocks-Release`, `From-Backlog`, `From-Spec`, `Gate-Kind`/`Gate-Ref`, `Attended: required`, `## Workflow history` (and `.aw/records/meta/<id6>.jsonl`), and `aw.question/v2` verbatim.

Only **three** small schema additions are required (every new vocabulary item is explicitly flagged):

1. **On `backlog` items (optional; absent defaults to `agent`):**
   - `- Action-Owner: human` or `human:<role>` or `agent` *(NEW closed-prefix field; regex `^(agent|human(?::[a-z0-9][a-z0-9-]{0,31})?)$`)*.
     - **Why `Action-Owner` instead of bare `Owner`:** Follows the `Work-Kind` precedent (`agent_workflows/backlog.py`, renamed from `Kind` to avoid collisions). Bare `owner` is already used for `Quarantine owner` (`ipd_schema.py`) and OQ owners; `Action-Owner` unambiguously states *who can discharge the work*.
     - **One human or several?** Single-maintainer repos simply write `human`. Teams or multi-role setups may scope with `human:<role>` (e.g. `human:security`, `human:billing`, `human:release-manager`) -- using role slugs rather than personal emails/usernames prevents leak-sanitizer trips and avoids hardcoding individuals into public git history.
   - `- Why-Human: <single-line bounded reason>` *(NEW optional field; REQUIRED whenever `Action-Owner` starts with `human`; validated by `attention_contract.is_safe_descriptive`, max 300 chars, no control/bidi chars, leak-sanitized)*.
     - Recommended prefix convention (advisory, not a rigid enum): `external-ui:`, `credentials:`, `decision:`, `paid-trial:`, `legal-policy:`, `hardware:`. Forces the creator (especially an agent) to state *why* an agent cannot perform the task, deterring lazy offloading.
   - `- Unblocks: <id6>[, <id6>...]` *(NEW optional field; comma-separated repo-local `id6` or `project/id6` `QualifiedId` handles validated for resolvability by `aw check`, matching existing `From-Backlog`/`From-Spec` dangling-ref rules)*.
     - Expresses reverse dependency when a standalone human task unblocks one or more existing specs, plans, or backlog items without forcing every downstream artifact to enter `blocked` status (if a downstream artifact *is* blocked, it also carries `Gate-Kind: artifact` pointing to this backlog item's path/id6).
   - **Provenance:** Reuses existing `## Workflow history` / `.aw/records/meta/<id6>.jsonl` `actor` (`{"tool": "aw backlog", ...}`) and `created` event message, plus optional existing `- From-Backlog:` / `- From-Spec:` or `- Related:` citation naming the raising artifact. No new provenance field is needed.

2. **In `agent_workflows/attention_contract.py::GATE_KINDS`:**
   - Extend the 6-value closed set `artifact | decision | todo | issue | date | external` to **7 values** by adding **`human`** *(NEW enum member)*.
   - `Gate-Kind: human`
   - `Gate-Ref: <actor-token>[/<topic-slug>]` *(NEW per-kind validator in `validate_gate_ref`: matches `^human(?::[a-z0-9-]+)?(?:/[a-z0-9][a-z0-9._-]{0,63})?$` OR `^oq:(?:[0-9a-z]{5}-[0-9a-z]{5}|[0-9a-z]{6})#OQ-\d{2,}$` to point directly at a structured open question)*.
   - Paired with existing `Gate-Summary` (already read by `artifact_meta.gate_summary` per `attention_contract.py:863`) to describe the exact decision/action awaited.

3. **On open questions (`agent_workflows/question_schema.py` and legacy `### OQ-NN:` blocks):**
   - Normalize `owner` *(NEW closed-prefix constraint on an existing field)* to `human | human:<role> | agent | external`.
   - Dual-read normalization maps legacy spellings (`maintainer`, `human maintainer`, `human (maintainer)`, `user`) -> `human` on read, emits an `oq.owner-unnormalized` warning in `aw oq check`, and requires canonical tokens on all new writes.

#### 3.2 Status Enum & Mapping to the Five Existing Attention Classes (NO Sixth Class)

**We explicitly DO NOT add a sixth attention class.** Adding a sixth class would break the frozen five-value contract (`ready | active | blocked | done | parked`), bump `mapping_version`, and force every consumer to learn a new orthogonal axis when "human-ness" is an **actor facet**, not a lifecycle class. A human-owned backlog item in `open/` is genuinely `ready` (actionable now -- by the human); a spec deferred on `Gate-Kind: human` is genuinely `blocked`; a completed human task in `done/` is genuinely `done`.

| Source Artifact / Record | Native Status | Existing Attention Class (Unchanged) | Included in `aw next --human`? | Derived `human_action.kind` (Additive JSON Field) |
| :--- | :--- | :--- | :--- | :--- |
| `backlog` with `Action-Owner: human[:role]` | `open` | `ready` | **Yes** | `human-task` |
| `backlog` with `Action-Owner: human[:role]` | `graduated` | `active` | **No** (work handed off to child plans; those plans surface if they need the human) | `null` |
| `backlog` with `Action-Owner: human[:role]` | `blocked` | `blocked` | **Only if** `Gate-Kind: human` (if blocked on an agent `artifact`, human cannot act yet!) | `human-gate` or `null` |
| `backlog` with `Action-Owner: human[:role]` | `parked` / `done` | `parked` / `done` | **No** (revealed only with `--all`) | `null` |
| Any `backlog` (`blocked`) or `spec` (`deferred`) with `Gate-Kind: human` | `blocked` / `deferred` | `blocked` | **Yes** | `human-gate` |
| `specs` | `reviewed` | `ready` | **Yes** (requires `--by-human` per `TRANSITION_AUTHORITY`) | `approval` |
| `plans` | `reviewed` (not `auto-approved`, readiness `go-pending-approval` or human-gated) | `ready` | **Yes** | `approval` |
| `plans` with `Attended: required` | `approved` / `auto-approved` / `reusable` | `ready` | **Yes** (already filtered by `--attended`) | `attended-plan` |
| Any non-terminal artifact with unresolved `Blocking: yes` OQ where normalized `owner` starts with `human` | Any non-terminal | Unchanged (artifact's own class) | **Yes** (each blocking human OQ rendered as a sub-item / entry) | `blocking-question` |
| Synthetic `lanes` tree | `STRANDED` / `UNKNOWN` | `blocked` | **Yes** | `stranded-lane` |
| `.aw/setup-repo-needed.md` marker | (file present) | Not an attention item | **Yes** (1-line note on human board; `local_markers` in JSON with `--include-local`) | `setup-marker` |

**Schema evolution:** Following the exact additive precedent of `attention.py` schema v6 (which added `attended` and `attended_waiting_on` without altering `mapping_version` or `ATTENTION_CLASSES`), bump `attention.py` JSON `schema_version` additively by adding an optional `human_action` object on each item (`{"required": true, "kind": "...", "owner": "human", "why": "...", "unblocks": [...], "blocking_oqs": [...], "age_days": 12, "staleness": "stale", "snoozed_until": null}`) while keeping `mapping_version` untouched.

**Urgency:** No opaque heuristic polynomial score (which `attention_contract.py` explicitly forbids as unexplainable). Deterministic sort order for `aw next --human` is a transparent, explicit lexicographic tuple:
1. `Blocks-Release` present (release blockers first)
2. Direct blocker of active work (`blocking-question`, `stranded-lane`, `human-gate`, `approval` ahead of standalone `human-task`)
3. `Priority` (`high` > `medium` > `low` > none)
4. `staleness` bucket (`overdue` >= 21d > `stale` >= 7d > `fresh` < 7d, derived strictly from `last_history_at`, never file mtime)
5. Existing deterministic tie-break `(class, path, id)`.

#### 3.3 Three Worked Examples

##### Example 1: Spec Awaiting Human Approval (Zero New Fields Required)

File: `.aw/records/specs/reviewed/20261228-humqueue-01-42kiv-pon18-human-action-queue-view.spec.md`

```markdown
---
id: 42kiv-pon18
status: reviewed
---
<!-- aw-managed: metadata lives in .aw/records/meta/42kiv-pon18.jsonl; use `aw show 42kiv-pon18`; agents read .aw/AGENT_QUICKSTART.md -->
# Spec: Human-Owned Obligation View and Facets

## Summary
Adds `Action-Owner: human`, `Gate-Kind: human`, and the read-only `aw next --human` view.
```

Companion `.aw/records/meta/42kiv-pon18.jsonl` (replayed fields):
```json
{
  "id": "42kiv-pon18",
  "type": "spec",
  "status": "reviewed",
  "priority": "high",
  "blocks_release": "next",
  "last_history_day": "2026-12-28"
}
```
*How `aw next --human` derives it:* `status == "reviewed"` on tree `specs` matches `TRANSITION_AUTHORITY["spec:*->approved"]["by_human"] == True`. Surfaces as `kind: approval`, `owner: human`, `blocks_release: 2.0.0`, resolve command: `aw specs set approved 42kiv-pon18 --by-human --apply`. **Zero duplicated records.**

##### Example 2: Blocking Design Question an Agent Refused to Decide (Stored on Owning Plan via `aw oq` + Normalized `owner`)

Artifact: `.aw/records/plans/pending/20261229-humqueue-01-88rux-maf04-wire-human-queue-projection.ipd.md`
Companion `.aw/records/meta/88rux-maf04.jsonl` (`oq_open` event):

```json
{
  "v": 1,
  "seq": 3,
  "append": 3,
  "at": "2026-12-29T08:15:00Z",
  "actor": {"tool": "aw oq"},
  "op": "oq_open",
  "qid": "OQ-01",
  "question": {
    "schema": "aw.question/v2",
    "scope": "artifact",
    "qid": "OQ-01",
    "kind": "choice",
    "blocking": true,
    "status": "open",
    "owner": "human",
    "subject_and_purpose": "Should `aw next --human --all-projects` skip unreachable/deleted paths in ~/.aw/registry.json with a warning (fail-open) or exit 2 (fail-closed)?",
    "evidence": ["agent_workflows/project_registry.py::RegisteredProjectInfo.any_exists"],
    "options": [
      {"label": "Fail-open with warning", "description": "Skip missing worktrees and print a footer warning; view remains usable when one of 20 repos was moved."},
      {"label": "Fail-closed (exit 2)", "description": "Refuse to render any repo until registry.json is pruned."}
    ],
    "recommendation_strength": "strong",
    "recommendation_reason": "Matches federation.py's unavailable-peer policy (unavailable peers never fail --check)."
  }
}
```
*And if a backlog item or spec is explicitly paused waiting on this undecided question before a plan even exists:*
```markdown
- Id: 51vok-tes12
- Status: blocked
- Set: humqueue
- Priority: high
- Work-Kind: feature
- Summary: Finalize cross-repo missing-path policy for human queue
- Gate-Kind: human
- Gate-Ref: human/missing-path-policy
- Gate-Summary: Maintainer to choose fail-open warning vs fail-closed exit 2 when a registered repo path is absent
- Blocks-Release: next
```
*How `aw next --human` derives it:* Reads `oq_open` (`blocking: true`, `status: open`, `owner: human`) directly from `.aw/records/meta/88rux-maf04.jsonl` (and any `Gate-Kind: human` from `backlog`/`specs`). Resolve command: `aw oq resolve 88rux-maf04 OQ-01 --resolved-by user --by-human --answer "..." --apply`.

##### Example 3: Out-of-Repo Action in a Hosting Provider's Web UI (Tracked `backlog` Item with `Action-Owner: human`)

File: `.aw/records/backlog/open/20261229-relhard-01-63bap-wut91-enable-github-branch-protection.backlog.md`

```markdown
---
id: 63bap-wut91
status: open
---
<!-- aw-managed: metadata lives in .aw/records/meta/63bap-wut91.jsonl; use `aw show 63bap-wut91`; agents read .aw/AGENT_QUICKSTART.md -->
# Backlog: Enable branch protection and required status checks on GitHub

## Summary
Configure main-branch protection rules in GitHub repository settings before 2.0.0 release.

## Context
Host-side repository settings live in the GitHub web UI and cannot be modified from the local git checkout.
Required settings: require `tests.yml` status check, disallow force-push, disallow branch deletion.
```

Equivalent legacy front-matter bullet representation (and replayed `.aw/records/meta/63bap-wut91.jsonl` fields):
```markdown
- Id: 63bap-wut91
- Status: open
- Set: relhard
- Priority: high
- Work-Kind: security
- Action-Owner: human
- Why-Human: external-ui: GitHub branch protection rules require authenticated web UI / org admin access
- Unblocks: 60zop-sep21
- Blocks-Release: next
- Summary: Configure main-branch protection rules in GitHub repository settings before 2.0.0 release

## Workflow history
- 2026-12-29 created (aw backlog): Raised during release readiness check; cannot be automated locally.
```
*How `aw next --human` derives it:* `status == "open"` + `action_owner == "human"` -> `kind: human-task`, sorted first because `blocks_release == "next"` and `priority == "high"`. Across 6 repos with the same slug, `aw next --human --all-projects` displays all 6 under their `QualifiedId` (`repo-a/63bap-wut91`, etc.) and visually groups identical summaries so the human can batch them in one browser session. Resolve command: `aw backlog set done 63bap-wut91 --by-human --blocks-release - --reason "Enabled branch protection ruleset on GitHub main" --apply` (or with `--evidence` if an exported ruleset JSON/check is committed).

---

### 4. Creation and Closure Authority Under `--by-human` (Question 4)

#### Who May Create
- **Any actor** (human, interactive agent, or unattended worker lane) may raise a human obligation without blocking its own execution:
  - `aw backlog new --action-owner human --why-human "<reason>" ... --apply`
  - `aw backlog set blocked <id6> --gate-kind human --gate-ref <ref> ... --apply`
  - `aw specs set deferred <id6> --gate-kind human --gate-ref <ref> ... --apply`
  - `aw oq add <id6> --owner human ... --apply`
- **Anti-flood creation guards:**
  1. `Why-Human` is **mandatory** when `--action-owner human` is set (refuses empty or `< 10`-char placeholder text).
  2. Existing `backlog.find_duplicate_candidates_in_items` runs on creation and warns on near-duplicates across all statuses.
  3. Unattended worker runs (`AW_EXECUTION_ROLE=worker`) are capped (default max 3 newly created `Action-Owner: human` backlog items per run; further questions must attach to the active artifact via `aw oq` or `question_inbox.py`).

#### Who May Close (Mirroring `TRANSITION_AUTHORITY` and Spec `96neb-muh63`)
A human obligation is closed when:
- a `backlog` item with `Action-Owner: human[:role]` transitions to `done` (or its `Action-Owner` is reassigned from `human` to `agent`),
- a `Gate-Kind: human` gate is cleared or replaced on a `blocked` backlog item / `deferred` spec,
- a `human`-owned `aw oq` is resolved (`--resolved-by user`), or
- a `reviewed` spec/plan transitions to `approved`.

**Closure contract:**
1. **Unattended worker hard refusal (runtime invariant, already shipped in `status_set.py::policy_caller_is_automated`):** If `AW_EXECUTION_ROLE=worker` is active in the environment, **every** human-closure operation refuses fail-closed (exit 2) *even if `--by-human` is passed*. A background worker can never self-close a human gate.
2. **Interactive session attestation (no TTY lock):** Outside worker lanes (human terminal OR interactive chat agent acting on explicit maintainer instruction), closure **requires `--by-human` AND `--reason "<short quote or factual outcome>"`**. Calling `aw backlog set done <id6>` or `aw oq resolve` on a human-owned item without `--by-human` refuses (exit 2) with the exact copy-paste command.
3. **Audit trail:** The writer appends `(aw backlog, --by-human)` (or `(aw oq, --by-human)`) plus the verbatim `--reason` to `## Workflow history` and `.aw/records/meta/<id6>.jsonl`.
4. **No bulk wildcard closure:** Human closures refuse `--all` / multi-match globs; each closed `id6` must be explicitly named.
5. **Release-gate preservation:** Closing a `Blocks-Release` human backlog item still runs the single shared `check_engine.evaluate_blocking_close` predicate (requiring valid handoff, `--evidence`, or explicit `--blocks-release -`).
6. **Honest limit:** In an interactive agent session (`AW_EXECUTION_ROLE` unset), `--by-human` is a **conscious speed bump and auditable attestation**, not cryptographic proof of human action. Nothing prevents a buggy interactive agent from fabricating `--by-human --reason "..."` if it violates its instructions; the defense is git diff review + append-only history + `AW_EXECUTION_ROLE=worker` hard enforcement for all unattended automation.

---

### 5. Reminder Policy & Per-Turn Agent Contract (Question 5 / Deliverable 5)

#### Push vs. Pull Distinction

| Channel | Mechanism | What Appears | Frequency | Respects 100-Word Cap? |
| :--- | :--- | :--- | :--- | :--- |
| **PULL (Primary)** | Human runs `aw next --human` (or `--all-projects`) | Full prioritized list of all non-snoozed human obligations, staleness tags (`[stale 9d]`, `[overdue 24d]`), exact resolve/snooze commands, plus footer count of snoozed items. | Strictly on demand. | N/A (human asked for the board). |
| **PUSH (Strict, bounded)** | Agent runs `aw next --human --format json` (or reads cached session check) | **Only:** (a) obligations blocking the current task/Set, (b) `Blocks-Release` human obligations, or (c) `overdue` (>= 21d) items. **Never** low/medium non-blocking items or snoozed items. | **Once per interactive session** (at session start or after completing a milestone), plus immediately if a *new* blocker is raised during the turn. **Never repeated on routine turns.** | **Yes:** hard cap of **one line (<= 15 words)** appended to the reply. |

#### Escalation Clock (Deterministic, Derived Strictly from `last_history_at`)
- **0-6 days (`fresh`):** Pull-only, unless it directly blocks the active task or carries `Blocks-Release`.
- **7-20 days (`stale`):** Tagged `[stale Nd]` on `aw next --human`. Included in once-per-session digest only if `Priority: high` or `blocking`.
- **>= 21 days (`overdue`):** Tagged `[overdue Nd]` on `aw next --human`. Included in once-per-session digest regardless of priority, paired with three explicit choices: **act**, **snooze** (`aw snooze set <id6> --until YYYY-MM-DD --apply`), or **park** (`aw backlog set parked <id6> --by-human --apply`). Never auto-closed.

#### Turning Nagging Down Without Turning the Record Off
- `aw snooze set <id6> --until <YYYY-MM-DD|7d|14d> [--reason "..."] --apply` writes ONLY to `$XDG_STATE_HOME/aw/human-snooze.json` (keyed by `QualifiedId` `<project_id>/<id6>` + `recorded_history_at`).
- **Auto-unsnooze (borrowed from Linear):** If the underlying artifact's `last_history_at` advances or `Blocks-Release` is added/changed after the snooze was recorded, `aw next --human` automatically ignores the stale snooze and re-surfaces the item with `[unsnoozed: artifact updated]`.
- Snooze **never** hides items from `aw check`, `aw check release-gates`, or `aw next --human --include-snoozed`.

#### Always-Loaded Agent Contract Text (Ready to Drop into `AGENTS.md`)

> ### Human-owned obligations
> Check `aw next --human --format json` once at the start of an interactive session (and when finishing a milestone or blocked by a human decision); do NOT poll it on every routine turn. If non-snoozed items block the current work, block a release, or are overdue (>=21d), append at most ONE short line (<=15 words) to your reply naming the count and top item, e.g. `Human queue: 2 blocking (spec 42kiv-pon18 approval, OQ-01 on 88rux-maf04); run aw next --human.` Never repeat the same reminder in the same session unless its state changes. Raise new human-only work via `aw backlog new --action-owner human --why-human "<reason>"`, `Gate-Kind: human`, or `aw oq add --owner human` without stopping unrelated work. Never pass `--by-human` to close, clear, or approve a human obligation unless the human explicitly instructed you to do so in this conversation.

*(Length: 138 words -- compact enough for the always-loaded `AGENTS.md` pointer block, directly parallel to the existing inter-agent comms inbox rule, and strictly subordinate to the 100-word routine reply cap.)*

---

### 6. CLI Surface & Deprecations (Question 6 / Deliverable 4)

All mutating verbs preserve the project's preview-by-default (`--apply` required) contract. `aw next` remains **100% pure read-only** (zero writes anywhere under `aw next`).

| Command / Flag | Mode | One-Line Gloss |
| :--- | :--- | :--- |
| `aw next --human` | Read-only | Show the unified human-owed queue (approvals, attended plans, blocking human OQs, human backlog items, `Gate-Kind: human`, stranded lanes, local setup note), hiding locally snoozed items. |
| `aw next --no-human` | Read-only | Exclude human-owned and human-gated items to show strictly agent-executable work (generalizes shipped `--no-attended`). |
| `aw next --human --all-projects` | Read-only | Aggregate human obligations read-only across all repositories registered in `~/.aw/registry.json`, labeled with `QualifiedId` (`project/id6`) and grouping duplicate summaries. |
| `aw next --human --role <role>` | Read-only | Filter human items to a specific `human:<role>` tag (plus untagged `human` items). |
| `aw next --human --include-snoozed` | Read-only | Reveal locally snoozed items inline with their `snoozed_until` date instead of collapsing them to a footer count. |
| `aw next --human --include-local` | Read-only | Include box-local markers (such as `.aw/setup-repo-needed.md`) in `--format json` / `--agent` output as `local_markers[]`. |
| `aw backlog new --action-owner human\|human:<role>\|agent` | Mutating (preview default) | Declare who can discharge the new backlog item (default `agent`). |
| `aw backlog new --why-human "<reason>"` | Mutating (preview default) | Required bounded single-line explanation of why an agent cannot discharge a human-owned item. |
| `aw backlog new --unblocks <id6[,id6...]>` | Mutating (preview default) | Declare one or more existing artifact IDs (or `project/id6`) unblocked when this item completes. |
| `aw backlog set <status> <sel> [--action-owner ...] [--why-human ...] [--unblocks ...] [--by-human]` | Mutating (preview default) | Update status/owner fields; closing (`done`) or reassigning off `human` requires `--by-human` and `--reason` (refused under `AW_EXECUTION_ROLE=worker`). |
| `aw backlog set blocked <sel> --gate-kind human --gate-ref <ref> [--gate-summary "<text>"]` | Mutating (preview default) | Block an existing backlog item on an undecided human question or external human action. |
| `aw specs set deferred <sel> --gate-kind human --gate-ref <ref> [--gate-summary "<text>"]` | Mutating (preview default) | Defer a spec on an undecided human question or external human action. |
| `aw oq add <id6> --owner human\|human:<role>\|agent\|external` | Mutating (preview default) | Enforce the normalized closed-prefix actor vocabulary on new open questions. |
| `aw oq resolve <id6> <qid> --by-human` | Mutating (preview default) | Require `--by-human` when resolving a `human`-owned open question (refused under `AW_EXECUTION_ROLE=worker`). |
| `aw snooze set <id6> --until <YYYY-MM-DD\|Nd> [--reason "<text>"]` | Mutating (local state, preview default) | Suppress push reminders and collapse `<id6>` from default `aw next --human` until the date (or until the artifact updates); writes only `$XDG_STATE_HOME/aw/human-snooze.json`. |
| `aw snooze clear <id6>` | Mutating (local state, preview default) | Remove local snooze entry for `<id6>` immediately. |
| `aw snooze list` | Read-only | List active local snooze entries across all projects (returns empty without creating files if none exist). |

**Deprecations:**
1. **Deprecate the `todo` alias on `aw next`** (`agent_workflows/cli.py:7969`): emit a stderr deprecation notice pointing to `aw next` (full queue) or `aw next --human` (human checklist), and schedule removal at the next major cutover. The name `todo` is a holdover from the deleted action ledger and misleads users into expecting a mutating personal todo manager.
2. **Deprecate free-text unnormalized `Owner:` spellings in open questions** (`maintainer`, `human maintainer`, `human (maintainer)`): continue dual-reading them as `human` with an `oq.owner-unnormalized` warning in `aw oq check`, and forbid them on new writes.
3. **Retire unreachable `agent_workflows/run_gates.py` (`DecisionGate`, `GateDecision`, `evaluate_gate`)** if no upcoming runner spec adopts it: leaving dead human-gate dataclasses in the tree invites future agents to wire a second incompatible human-authority model.

---

### 7. Concrete Migration Plan for Today's Obligations (Question 7 / Deliverable 6)

| Existing Obligation | Disposition | Concrete Action & Rationale |
| :--- | :--- | :--- |
| **1. The 16 blocking maintainer-owned open questions across 9 pending plans** | **ABSORB into derived view; KEEP stored on owning plans** (do NOT copy to `backlog`). | In live `HEAD`, `aw migrate questions` + `aw oq` already moved structured OQs into `.aw/records/meta/<id6>.jsonl`. Run a one-shot deterministic normalization pass mapping legacy owner variants (`maintainer`, `human maintainer`, `human (maintainer)`) to canonical `human` (with `--apply` and path-scoped `aw commit`). `aw next --human` immediately aggregates all unresolved `Blocking: yes` human OQs without duplicating a single item. |
| **2. Untracked `comms/untracked/QUESTION-QUEUE.md`** | **ABSORB into canonical artifacts & DELETE the file.** | Triage each `OPEN` entry once: (a) if scoped to a specific plan or spec -> `aw oq add <id6> --owner human --blocking yes ... --apply`; (b) if a standalone cross-cutting decision/task -> `aw backlog new --action-owner human --why-human "decision: ..." --apply`; (c) for `ANSWERED` entries that changed design -> verify the decision is recorded in `DECISIONS.md` or artifact history; (d) drop `MOOT` entries and delete `QUESTION-QUEUE.md`. Document in `.aw/records/comms/README.md` that ad-hoc parallel human queues are forbidden. |
| **3. Release record's interim prose note ("Interim: sets that cannot yet carry the field")** | **ABSORB & DELETE prose note** (already completed in live `HEAD` for release `60zop-sep21`). | Verified in `.aw/records/releases/20260820-aw200-01-60zop-sep21-2-0-0.release.md`: the live 2.0.0 release record already carries no prose blocker list. For any managed repo still holding an interim prose note: migrate each listed item onto its own `Blocks-Release: next` field (or, if a human must decide whether to include a Set, file one `backlog` item with `Action-Owner: human` and `Blocks-Release: next`), then delete the prose paragraph. |
| **4. Hand-edit-redo notes inside backlog items ("re-verify/re-set via the tool once this bug is fixed")** | **KEEP IN PLACE; replace prose with typed gate (+ `Action-Owner` only if truly human).** | Distinguish two cases: (a) if an agent can run the tool once the bug lands, it is **NOT** a human obligation -- set `Status: blocked`, `Gate-Kind: artifact`, `Gate-Ref: <bug-item-path>`, `Action-Owner: agent`; (b) if the maintainer must personally re-verify/attest after the bug lands, set `Action-Owner: human`, `Why-Human: "verification: maintainer re-attestation after bug fix"`, `Status: blocked`, `Gate-Kind: artifact`, `Gate-Ref: <bug-item-path>`. Note that while `Status: blocked` on an *agent* artifact, `aw next --human` keeps it quiet until the bug finishes and the item returns to `open`! |
| **5. `.aw/setup-repo-needed.md` marker** | **LEAVE ALONE on disk; SURFACE read-only in `aw next --human`.** | **Do NOT fold into tracked `backlog`.** Setup state is inherently box-local and bootstrap-phase (written by `aw install` before `.aw/records/` exists, and must stay gitignored so installing `aw` never dirties a clean target repo). `aw next --human` calls existing `attention.setup_needed(repo_root)` (pure `Path.exists()`, zero writes) and prints the 1-line note on the human board (and in JSON `local_markers` only when `--include-local` is passed). |

---

### 8. Prior Art Analysis, Citations & Transferability (Question 9 / Deliverable 8)

All external sources below were verified via live web search on **2026-12-29**.

| Category & System | How It Works | What It Proves Works | What Does NOT Transfer to `aw` |
| :--- | :--- | :--- | :--- |
| **Code Review Turn-Tracking: Gerrit Attention Set** ([Gerrit Attention Set Documentation](https://gerrit-review.googlesource.com/Documentation/user-attention-set.html), accessed 2026-12-29) | Maintains an explicit per-change "whose turn is it" set strictly scoped to **human** workflows (bots/service accounts do not enter the attention set). Surfaces a top-of-dashboard "Needs Attention" queue; replying or submitting automatically removes the user from the set. | Explicitly separating **human turn-ownership** from automated actors eliminates "who is supposed to look at this?" ambiguity, and auto-clearing on state transition prevents abandoned queues. | Gerrit has a central stateful server, account identities, and server-side event hooks on comments/votes. `aw` has no server and must derive turn-ownership purely from committed artifact states (`reviewed`, `Action-Owner: human`, `Gate-Kind: human`, blocking OQs). |
| **Issue-Tracker Human Gate: Bugzilla `needinfo` Flag** (Bugzilla Documentation, `bugzilla.readthedocs.io` / Mozilla BMO `needinfo` workflow, accessed 2026-12-29) | A typed per-bug flag (`needinfo?` targeting a specific user) orthogonal to the bug's core lifecycle status. Requires an accompanying comment stating what is missing; dashboards aggregate all open `needinfo` flags per user; stalled requests follow explicit escalation/timeout policies. | Proves that "waiting on a human" works far better as an **orthogonal flag/facet on existing artifacts** than as a separate issue type -- multiple flags can coexist without inventing a new lifecycle tree. | Relies on Bugmail push notifications and multi-user email accounts. Also, Bugzilla's common 30-day auto-close (`INCOMPLETE`) does NOT transfer to a single-maintainer toolkit: silently closing an uncompleted release or security task destroys truth; `aw` escalates for triage instead of auto-closing. |
| **Dependency-Bot Single Checklist: Renovate Dependency Dashboard** (Renovate Docs, `docs.renovatebot.com`, Dependency Dashboard, accessed 2026-12-29) | Consolidates pending, rate-limited, and approval-gated updates (`:dependencyDashboardApproval`) into a single repository issue with interactive Markdown checkboxes. Checking a box grants approval; the bot rewrites the issue body on every run. | Proves that aggregating many small machine-raised human approvals into **one consolidated checklist view** dramatically beats scattering 20 separate pings or PRs across a repo. | Renovate maintains a mutable centralized issue rewritten by a background server bot. In `aw`, committing a regenerated checklist file would cause perpetual git churn, merge conflicts across concurrent worktrees, and duplicate-truth drift; `aw` must compute the consolidated view on demand (`aw next --human`). |
| **Security Advisory Triage: GitHub Dependabot Alerts** (GitHub Docs, `docs.github.com`, Dependabot alerts & auto-triage, accessed 2026-12-29) | Combines automated detection with structured dismissal reasons (audit trail), snoozing until a patch exists, and **auto-reopening** when underlying metadata/scope changes. | Typed dismissal/closure reasons + snoozing + **automatic re-surfacing when metadata changes** directly inspire `aw`'s `--reason` requirement and auto-unsnooze on `last_history_at` change. | Server-hosted alert database, automated advisory feeds, and org-wide push notifications do not exist in `aw`. |
| **CI/CD Approval Gates: GitHub Actions Environments & GitLab CI Manual Jobs** ([GitHub Actions Deployments & Environments](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments); GitLab CI Docs `docs.gitlab.com`, `when: manual` + `allow_failure`, accessed 2026-12-29) | GitHub Environments pause jobs in `Waiting` state until a required reviewer approves (with optional self-review prevention) before unlocking environment secrets. GitLab separates optional manual jobs (`when: manual`, `allow_failure: true`) from blocking approval gates (`allow_failure: false`). | Proves the critical distinction between **blocking human gates** (which halt downstream work and warrant immediate surfacing) and **optional/non-blocking manual tasks** (which stay quiet until pulled). Also proves that separation of duties (preventing the triggerer from self-approving) requires a runtime boundary (`AW_EXECUTION_ROLE=worker` in `aw`). | Both hold live server-side job state, enforce cryptographic RBAC/auth identities, and withhold server-side deployment secrets. In local git + CLI `aw`, enforcement stops at the `AW_EXECUTION_ROLE=worker` boundary and cannot cryptographically gate an interactive shell. |
| **Code Hosting Review Routing: GitHub `CODEOWNERS` & PR Task Lists** (GitHub Docs, `docs.github.com`, CODEOWNERS / Review Requests / PR Task Lists, accessed 2026-12-29) | Declarative path-to-owner routing in git (`.github/CODEOWNERS`) paired with Markdown `- [ ]` progress checklists; draft PRs suppress review requests until marked ready. | Suppressing human requests while an artifact is still `draft` (surfacing specs/plans only once `reviewed`, not `draft`) prevents premature human interruptions. | `CODEOWNERS` relies on GitHub's PR UI and server-side branch protection rulesets for hard enforcement; Markdown PR checkboxes have no machine-checked closure authority. |
| **Agent HITL Frameworks: LangGraph `interrupt()`, Temporal Signals, HumanLayer** (LangChain/LangGraph Docs `docs.langchain.com`; Temporal Docs `docs.temporal.io`; [HumanLayer](https://github.com/humanlayer/humanlayer), accessed 2026-12-29) | LangGraph pauses graph execution via `interrupt(payload)` backed by a persistent checkpointer and resumes with `Command(resume=value)`. Temporal suspends durable workflows via `wait_condition()` until an external `Signal`/`Update` arrives. HumanLayer syncs local coding-agent sessions to a daemon/web approval queue with Slack notifications. | Validates non-blocking pause/resume semantics and structured human-decision payloads (which `aw`'s `question_inbox.py` already adopts for live headless runner turns). | All three require a persistent server/daemon, checkpointer database, or external messaging bridge (Slack/web UI). None fits a serverless, git-file-backed, cross-session obligation tracker whose obligations often outlive any single agent process by weeks (e.g., hosting UI settings or release approvals). |
| **Plain-Text & File-Backed Personal Task Managers: GNU Org-mode, Taskwarrior, `todo.txt`** (Org-mode Manual `orgmode.org`; Taskwarrior Docs `taskwarrior.org`; [`todo.txt`](https://github.com/todotxt/todo.txt), accessed 2026-12-29) | Org-mode embeds `TODO`/`WAITING` keywords and `SCHEDULED`/`DEADLINE` dates directly inside project notes and derives a unified cross-file `org-agenda` view without copying tasks. Taskwarrior uses `wait:` dates to hide deferred tasks from `next` until ready, plus polynomial urgency coefficients. `todo.txt` stores one plain-text line per task with `@context` and `key:value` tags and archives completions to `done.txt`. | **Org-mode's `org-agenda` is the closest structural ancestor to `aw next --human`:** tasks stay inside the documents that own their context, and the agenda is a pure derived read-only view across many files! Taskwarrior's `wait:` directly inspires `aw snooze --until`. | Taskwarrior's opaque polynomial urgency score violates `aw`'s purity/explainability contract (`attention_contract.py`). Single-file `todo.txt` causes constant git merge conflicts under concurrent writers (which `aw`'s one-file-per-item architecture already avoids). |
| **Issue Trackers with Snooze: Linear Inbox & Reminders** (Linear Docs `linear.app/docs`, Inbox Snooze & Due Dates, accessed 2026-12-29) | Separates shared team **Due Dates** (public issue property) from personal **Inbox Snooze** (`H` shortcut, hides notification until time T, **auto-unsnoozes on new activity**). | Cleanly separates **shared artifact truth** (git-tracked status + `Blocks-Release`) from **personal attention throttling** (local `$XDG_STATE_HOME` snooze with auto-unsnooze on state change). | Linear relies on a hosted real-time notification server and per-user accounts. |
| **Compliance Checklists & Manual Attestation: OpenSSF Scorecard + NIST SSDF Attestation** ([OpenSSF Scorecard](https://github.com/ossf/scorecard), `scorecard.dev`, accessed 2026-12-29) | Pairs deterministic automated repository checks (e.g., `Branch-Protection`, `Code-Review`) with structured manual attestation/risk-acceptance records where automated verification cannot reach. | Directly mirrors `aw`'s split between deterministic `aw check` rules and human-attested `--by-human --reason` records for host-side controls (`Branch-Protection`, releases) that local tools cannot verify or execute. | Enterprise compliance pipelines rely on cryptographic signing (`in-toto` / `slsa-verifier`) and external auditors, which would add disproportionate friction to a single-maintainer local CLI workflow. |

---

## Trade-offs & Risks

### 1. Failure Modes, Specific Guards, and Explicit NOT BUILDING List (Question 8 / Deliverable 7)

#### Failure Modes & Concrete Guards

| Failure Mode | How It Happens | Specific Structural Guard |
| :--- | :--- | :--- |
| **1. Duplicate truth** | An agent creates a human backlog item for a spec already at `reviewed` or an `OQ-01` already on a plan; one closes while the other lingers. | Single-source derived view (`aw next --human`) pulls specs, plans, and OQs directly; no new record type; `aw check` flags a human backlog item whose `Gate-Ref` or `From-Spec`/`From-Backlog` duplicates an open blocking OQ or `reviewed` spec approval with an advisory `check.human-obligation-duplicate` rule. |
| **2. Agent-generated noise** | Agents lazily punt ambiguous chores to `Action-Owner: human`, flooding the maintainer's queue. | Mandatory non-empty `Why-Human` justification (>= 10 chars, validated); `backlog.find_duplicate_candidates_in_items` near-duplicate warning on create; per-run cap (default max 3) on human backlog items created under `AW_EXECUTION_ROLE=worker`; push reminders limited to 1 line once per session for blocking/release-gate/overdue items only. |
| **3. Abandoned list that becomes a lie** | A static checklist file stops matching reality, so the human stops reading it. | **No static checklist file exists.** Every row in `aw next --human` is computed live from authoritative artifact status/dirs; `aw check` errors if `Gate-Kind: human` remains on a non-`blocked`/`deferred` or terminal artifact; 21-day overdue prompt offers explicit act/snooze/park triage. |
| **4. Staleness with no owner** | Free-text owners (`none`, `TBD`, `someone`) or missing dates let items rot forever. | Closed-prefix `Action-Owner` / normalized OQ `owner` enum (never `none` or arbitrary prose on open human items); deterministic staleness computed from `last_history_at` (never file mtime); `Blocks-Release` items fail `aw check release-gates` in CI. |
| **5. Privacy leak** | Maintainer writes personal/third-party details or machine paths into a human task committed to a public repo. | Mandatory writer-side `_check_leak_sanitizer` and `_check_no_absolute_paths_in_text` (`artifact_meta.py`) on `Summary`, `Why-Human`, `Gate-Summary`, and `--reason`; `aw sanitize --agent` pre-publish gate; snooze reasons stored strictly outside git in `$XDG_STATE_HOME/aw/human-snooze.json`; explicit policy to sanitize public items or keep private items outside `aw`. |
| **6. Write-on-read (deleted-ledger regression)** | Scanning repos in `aw next --human` or `--all-projects` creates `.aw/state/` or `$XDG_STATE_HOME/aw/` dirs/files. | `aw next` has **zero write code paths**; snooze file is opened read-only only if `Path.is_file()` is true; cross-repo reads pass `GIT_OPTIONAL_LOCKS=0` and `-c core.fsmonitor=false` (reusing `federation.py`); pinned by a dedicated regression test asserting zero filesystem creation/mtime changes across scanned repos and `$XDG_STATE_HOME`. |
| **7. Contention in a shared checkout** | Concurrent agents and the human create/update obligations simultaneously in one worktree. | One-file-per-item layout (`backlog/<status>/<id6>...` + `.aw/records/meta/<id6>.jsonl`) ensures distinct items touch disjoint files; commits remain path-scoped via `aw commit <plan> -- <paths>`; user-local snooze writes use `platform_lock` + `fsync` + atomic `os.replace` outside git (zero worktree dirtiness or merge conflicts). |
| **8. Gaming (agent closing its own human gate)** | An agent decides the human "probably did it" and marks a human backlog item `done` or resolves a human OQ. | Runtime `AW_EXECUTION_ROLE=worker` unconditionally refuses `--by-human` (exit 2); interactive closures require explicit `--by-human --reason "<quote/outcome>"` recorded to append-only history; bulk wildcard closure is refused; `Blocks-Release` closure still passes `check_engine.evaluate_blocking_close`. |

#### Explicit NOT BUILDING List
- **NOT building** a new `.aw/records/human/` or `.aw/records/actions/` record type, directory tree, or owner verb family.
- **NOT building** a sixth attention class in `attention_contract.ATTENTION_CLASSES`.
- **NOT building** a central `~/.aw/human/tasks` personal task database duplicating or shadowing repo records.
- **NOT building** a background daemon, cron scheduler, desktop notification agent, email/Slack bot, or web UI.
- **NOT building** TTY-gating, interactive stdin prompts inside `aw set`, or cryptographic hardware-key signing for `--by-human`.
- **NOT building** an opaque numeric urgency formula (preserving `attention_contract.py`'s explicit anti-heuristic purity contract).
- **NOT building** auto-expiration or auto-closing of stale human obligations after N days.

---

### 2. The Hardest Calls: Runner-Ups and Tie-Break Reasons (Deliverable 9)

1. **Where do genuinely private human tasks live (no `~/.aw/human/private-tasks` vs. adding one)?**
   - *Runner-up:* Allow a small private-only task file `~/.aw/human/private-tasks.jsonl` merged read-only into `aw next --human --all-projects`, so the maintainer could record unsanitizable third-party or personal tasks inside `aw` without risking git leaks.
   - *Tie-break reason:* Rejected because it creates a **second task database** with no `aw check` visibility, no `Blocks-Release` linkage, no backup/clone portability, and a high probability of turning into the exact parallel todo app `aw` already deleted in `actions.py`. A sanitized public backlog item (without PII) covers 95% of real repo-coupled obligations, and truly personal reminders belong in the maintainer's personal task manager rather than turning `aw` into a personal PIM. (Reversible: if practice later shows a real need, a private home-dir overlay can be added cleanly on top of the exact same `aw next --human` projection without changing any repo schema.)

2. **Should `aw snooze` be a separate top-level verb or a subcommand of `aw next` / `aw config`?**
   - *Runner-up:* `aw next snooze <id6> --until ...` (keeps all human-queue ergonomics under one noun) or `aw backlog set parked` (uses zero new verbs).
   - *Tie-break reason:* `aw next` must preserve its absolute invariant as a **pure read-only view** -- putting a mutating subcommand under `aw next` erodes that mental model and invites accidental writes. Meanwhile, `aw backlog set parked` is a *shared, committed lifecycle change* that does not work on `reviewed` specs, blocking OQs, or stranded lanes, and dirties git just to quiet a reminder for 5 days. A tiny dedicated local-state verb `aw snooze set|clear|list` keeps `aw next` 100% read-only while letting the human throttle reminders across *all* six obligation sources without touching git.

3. **Should `Action-Owner: human` also be added to `specs` and `plans`, or kept on `backlog` only?**
   - *Runner-up:* Add `Action-Owner: human|agent` universally across `backlog`, `specs`, `plans`, and `releases`.
   - *Tie-break reason:* Keep `Action-Owner` on **`backlog` only** (for now). `specs` already encode human approval in `Status: reviewed` and can express human-blocked waiting via `Status: deferred` + `Gate-Kind: human`; `plans` already have `Status: reviewed` (approval), `Attended: required` (interactive human session), and `aw oq` (human questions). Putting `Action-Owner: human` on `plans` would immediately collide with `Attended: required` ("does `Action-Owner: human` mean the human writes the code without an agent, or runs an attended session?"). Restricting `Action-Owner: human` to `backlog` keeps every artifact type's semantics crisp and non-overlapping.

4. **Should `aw next --human --all-projects` fail-open or fail-closed when one of ~20 registered repo paths is missing or dirty?**
   - *Runner-up:* Fail closed (exit 2) on any broken entry in `~/.aw/registry.json` so stale registrations get cleaned up immediately.
   - *Tie-break reason:* **Fail-open with a visible footer warning** for missing/unreadable sibling repos (matching `agent_workflows/federation.py`'s shipped policy where unavailable peers never fail `--check`), while still failing closed on contract violations inside the *current* repo. If deleting one scratch clone breaks the maintainer's morning cross-repo human checklist across the other 19 repos, the human will stop running `--all-projects`.

---

### 3. Honest Limits: What This Mechanism Does Not and Cannot Enforce (Deliverable 10)

1. **No cryptographic proof of human agency in interactive sessions:** Outside `AW_EXECUTION_ROLE=worker` lanes, `--by-human` is a conscious speed bump and an audit trail, not an access control boundary. A misaligned interactive agent with shell access can still pass `--by-human --reason "..."` without true human permission.
2. **No verification of out-of-repo actions:** When a human closes `"Enable GitHub branch protection"` with `--by-human --reason "Enabled"`, `aw` has no server or GitHub API token to verify that branch protection was actually enabled. It records the attestation, not external state proof.
3. **No asynchronous push notifications when nobody is at the keyboard:** Because `aw` has no daemon, server, scheduler, or messaging channel, a human obligation can only be surfaced when the human runs `aw next --human` (pull) or starts an interactive agent session (push). An obligation raised by an unattended overnight runner sits silently on disk until the next human check-in.
4. **No protection against a human writing sensitive PII into free-text fields that bypass regex/ruleset patterns:** `_check_leak_sanitizer` catches home paths, usernames, hostnames, private repo names, and known secret shapes, but cannot semantically detect that `"Call Bob about the confidential acquisition"` leaks third-party privacy. Human judgment remains the privacy boundary.
5. **Cross-repo grouping is best-effort lexical matching, not semantic deduplication:** `aw next --human --all-projects` can visually group identical summaries/slugs across 6 repos (e.g., `"enable-github-branch-protection"`), but paraphrased items across repos will appear as separate lines.
6. **Snooze is box-local and non-synchronized:** Snoozing an item on one workstation does not snooze it on another workstation (by design, to keep personal preferences out of git).

---

## Open Questions / Unverified Claims

### Verified vs. Inferred Breakdown
- **Verified repo facts (read-only inspection on 2026-12-29):** Every file path, symbol, status enum, CLI alias, and existing feature cited in Section 0 and throughout this report was directly read from the repository (`agent_workflows/actions.py`, `attention_contract.py`, `artifact_types.py`, `backlog.py`, `specs.py`, `status_set.py`, `cli.py`, `open_questions.py`, `oq_cli.py`, `question_schema.py`, `question_inbox.py`, `attended_session.py`, `federation.py`, `project_registry.py`, `run_gates.py`, `artifact_meta.py`, `.aw/records/releases/20260820-aw200-01-60zop-sep21-2-0-0.release.md`, `.aw/records/comms/README.md`).
- **Verified external prior art (web search on 2026-12-29):** Behavior and documentation of Gerrit Attention Set, Bugzilla `needinfo`, Renovate Dependency Dashboard, GitHub Actions Environments / `CODEOWNERS` / Dependabot alerts, GitLab CI `when: manual` + `allow_failure`, LangGraph `interrupt()`/`Command`, Temporal Signals/Queries, HumanLayer, GNU Org-mode `org-agenda`/`SCHEDULED`/`DEADLINE`, Taskwarrior `wait:`/urgency, `todo.txt`, Linear Inbox snooze, and OpenSSF Scorecard.
- **Unverified / Design Inferences (flagged explicitly):**
  - Exact count of currently remaining legacy unnormalized `Owner:` spellings across *all* ~20 external maintainer repositories is `[unverified - only this single worktree inspected]`.
  - Whether any external consumer or script outside this repository relies on `agent_workflows/run_gates.py` (`DecisionGate`) is `[unverified - only this repo inspected]`.
  - The 7-day (`stale`) and 21-day (`overdue`) escalation thresholds and the 3-item unattended-worker creation cap are engineering judgment calls intended to be configurable in `.aw/config/project.json` rather than empirically measured constants.

### Open Decisions for the Maintainer
1. **Should `aw next --human --all-projects` read only the current checkout working tree of each registered repo, or its git integration ref (as `federation.py` does)?** Recommendation: read the working tree for local registered repos (so uncommitted work-in-progress human tasks appear immediately), falling back to the integration ref only for `--federation` peers.
2. **Should `aw todo` be deprecated with a warning now, or repurposed as an alias of `aw next --human`?** Recommendation: deprecate with a warning pointing to `aw next --human` (avoids re-associating `todo` with the deleted ledger).
3. **Should `run_gates.py` be deleted outright or wired into `question_inbox.py`?** Needs a quick check against any open spec in Set `qchan` (`21bis-mex58`).

---

## Sources & References

### In-Repository Sources (Verified Read-Only, 2026-12-29)
- `agent_workflows/actions.py`: Tombstone documenting the exact two deletion reasons for the prior operational-action ledger (backlog redundancy + write-on-read `.aw/state/actions/*`).
- `agent_workflows/attention_contract.py`: Frozen five-value `ATTENTION_CLASSES`, `TREE_POLICY`, `CLASS_MAPS` (including synthetic `_LANES_MAP`), `TRANSITION_AUTHORITY`, `APPROVAL_FLOOR`, `GATE_KINDS`, `validate_gate_ref`, and `ORDER_KEYS`.
- `agent_workflows/artifact_types.py`: Closed `ARTIFACT_TYPES` and lazy `TYPE_BACKENDS` dispatch contract.
- `agent_workflows/artifact_meta.py`: Append-only `.aw/records/meta/<id6>.jsonl` storage and mandatory writer-side leak/path validation (`_check_leak_sanitizer`, `_validate_oq_new_event`).
- `agent_workflows/backlog.py`: Backlog tier schema (`Work-Kind`, `Priority`, `Gate-Kind`/`Gate-Ref`, directory-encoded statuses) and advisory near-duplicate guard (`find_duplicate_candidates_in_items`).
- `agent_workflows/specs.py`: Spec validation, `drift_location`, and owner verb surface.
- `agent_workflows/status_set.py`: `policy_caller_is_automated` enforcing `AW_EXECUTION_ROLE=worker` refusal of `--by-human`.
- `agent_workflows/cli.py`: Canonical `aw next` parser (`aliases=["attention", "att", "todo"]`), `--federation`, `--attended`/`--no-attended`, `--open-questions`/`--oqs`.
- `agent_workflows/attention.py`: Schema v6 additive `attended`/`attended_waiting_on` fields and read-only `setup_needed`.
- `agent_workflows/ipd_schema.py` & `agent_workflows/attended_session.py`: `attended: required` plan facet and interactive host dispatch.
- `agent_workflows/open_questions.py`, `agent_workflows/oq_cli.py`, `agent_workflows/question_schema.py`: Shipped `aw oq` structured open-question storage (`aw.question/v2`) and CLI.
- `agent_workflows/question_inbox.py`: Per-run headless question/answer inbox (`aw.question/v2`, `aw.answer/v1`).
- `agent_workflows/federation.py` & `agent_workflows/project_registry.py`: `QualifiedId`, `~/.aw/registry.json`, and strictly read-only cross-repo scanning (`GIT_OPTIONAL_LOCKS=0`).
- `agent_workflows/run_gates.py`: Unreachable `DecisionGate` (`requires_human: bool = True`) and `GateDecision`.
- `.aw/records/releases/20260820-aw200-01-60zop-sep21-2-0-0.release.md`: Verified live 2.0.0 release record (interim prose blocker list already removed).
- `.aw/records/comms/README.md`: Untracked vs. shared comms lane rules and untrusted-payload stance.

### External Prior-Art References (Verified via Web Search, Accessed 2026-12-29)
- Gerrit Code Review, *Attention Set Documentation*: `https://gerrit-review.googlesource.com/Documentation/user-attention-set.html`
- GitHub Docs, *Deployments and Environments (Required Reviewers & Deployment Protection Rules)*: `https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments`
- GitHub Docs, *CODEOWNERS, Review Requests, Pull Request Task Lists, and Dependabot Alerts*: `https://docs.github.com/` (search-verified sections on `CODEOWNERS`, Dependabot alerts/snooze/auto-triage, and PR task lists)
- GitLab Docs, *CI/CD Manual Jobs (`when: manual` and `allow_failure`)*: `https://docs.gitlab.com/` (search-verified manual jobs & `rules` default behavior)
- Renovate Docs, *Dependency Dashboard & `:dependencyDashboardApproval`*: `https://docs.renovatebot.com/`
- Bugzilla / Bugzilla@Mozilla (BMO) Docs, *Flags & `needinfo` Workflow*: `https://bugzilla.readthedocs.io/`
- LangChain / LangGraph Docs, *Human-in-the-Loop (`interrupt()` and `Command(resume=...)`)*: `https://docs.langchain.com/`
- Temporal Docs, *Human-in-the-Loop with Signals, Updates, Queries, and Durable Timers*: `https://docs.temporal.io/`
- HumanLayer, *Open-Source Multiplayer Coding Agent Workspace & Approval Queue*: `https://github.com/humanlayer/humanlayer`
- GNU Org-mode Manual, *Deadlines, Scheduling, TODO/WAITING States, and Org Agenda*: `https://orgmode.org/`
- Taskwarrior Docs, *Urgency Coefficients and `wait:` Tasks*: `https://taskwarrior.org/`
- `todo.txt` Format Specification (Gina Trapani): `https://github.com/todotxt/todo.txt`
- Linear Docs, *Inbox Snooze, Auto-Unsnooze, Reminders, Assignees, and Due Dates*: `https://linear.app/docs/`
- OpenSSF Scorecard, *Automated Supply-Chain Checks & Manual Attestation*: `https://scorecard.dev/` and `https://github.com/ossf/scorecard`
