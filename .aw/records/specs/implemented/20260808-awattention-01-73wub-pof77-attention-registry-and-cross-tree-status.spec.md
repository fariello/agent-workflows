---
id: 73wub-pof77
status: implemented
---
<!-- aw-managed: metadata lives in .aw/records/meta/73wub-pof77.jsonl; use `aw show 73wub-pof77`; agents read .aw/AGENT_QUICKSTART.md -->
# Spec: attention view and cross-tree status model (`aw attention`)

## Grounding

research survey `58fac-soz84` and the review set `attention-registry-spec-review` (`gpt56`/`gemini31pro`/`sonnet5` assessments + the `reconciliation` report `89xic-yij45`), all under `.agents/docs/research/`.

## Relation to prior specs

builds on the artifact-organization line (`20260730-30dir-bok93-01`, D123; `20260808-94sey-nek58-01`, D124) and reuses `agent_workflows/artifact_core.py`. It does NOT replace the per-tree lifecycles (plans, research, prompts, comms); it adds a cross-tree ATTENTION VIEW above them.

## 0. Revision note (what changed after the external review)

The first draft proposed a COMMITTED registry (`.agents/ATTENTION.*`) that `aw attention` both wrote and validated, with `aw attention set` writing across all trees. All three external reviews (and their reconciliation, `89xic-yij45`) converged on material corrections, which this revision adopts:

1. The aggregate is a PROJECTION, not a source of truth. Compute it ON DEMAND; do NOT commit `.agents/ATTENTION.*` in v1 (avoids a materialized-view anti-pattern: stale snapshots, cross-branch merge conflicts, false CI drift, and a false promise of multi-file atomicity).
2. FIVE attention classes (`ready`, `active`, `blocked`, `done`, `parked`), not four. `blocked` is operationally distinct from `ready` (adopted from the gpt56 assessment and the `89xic-yij45` reconciliation; the Gemini assessment kept four, and the reconciliation resolved in favour of five).
3. `aw attention` is READ-ONLY. Writes belong to DOMAIN OWNERS: add `aw specs set`/`note`/`check`; for plans/research, `aw attention` points at the owner command. No generic cross-tree write router in v1.
4. The mapping is PURE and EXHAUSTIVE and must not INFER activity or gate state from prose, mtime, or context. If a tree needs to distinguish (e.g.) approved-from-executing, its OWNER adds a native state; the scanner never guesses.
5. Gates are STRUCTURED typed fields (`Gate-Kind`/`Gate-Ref`/optional `Gate-Summary`), required only for `deferred`.
6. Spec lifecycle is `draft -> reviewed -> approved -> implementing -> implemented` plus `deferred`/`parked`/`superseded`. `canonical` is NOT a lifecycle state; authority is a separate `Canonical: true` field.
7. Fail CLOSED: a full scan collects ALL violations and returns nonzero; `/whatnext` STOPS normal prioritization on an invalid view rather than silently rescanning.
8. A tree POLICY INVENTORY: every tree is either `tracked` (owner + mapping) or `excluded` (rationale); a newly discovered unclassified tree is a violation.
9. Contracts and fixtures come FIRST (a Phase 0), before any scanner code.

The renamed noun reflects the change: this is an attention VIEW (ephemeral, computed), not a persisted registry.

## 1. One-line summary

A deterministic, stdlib-only, READ-ONLY tool (`aw attention`) that scans the standardized `.agents/` artifact trees on demand, validates each artifact against its tree contract, maps each native status onto a five-value cross-tree attention class (`ready`, `active`, `blocked`, `done`, `parked`), and renders the result to stdout as JSON or a human board (never a committed file); with `--check` failing closed on any contract violation; while status/history WRITES are owned by per-tree domain verbs (starting with a new `aw specs`), so `/whatnext` and CI consume one deterministic command instead of re-deriving state at runtime.

## 2. Problem / motivation

The repo has a mature, machine-legible state model applied UNEVENLY, and `/whatnext` re-derives "what needs attention?" at runtime by having the LLM read raw files, dirs, git, and TODO.md every invocation (survey `58fac-soz84` Sections 1-2):

- **Uneven state.** `plans/`, `prompts/`, `comms/`, and `research/` have machine-legible state (disposition and/or a tool-owned status enum + a committed INDEX). `specs/`, `walkthroughs/`, and `roadmaps/` do NOT: specs carry a free-form prose `- Status:` bullet, no history, no manifest. Specs are the worst offender that matters, because specs routinely describe UNBUILT or DEFERRED work (external-delivery, clean-delta, pip/PyPI). A deferred spec is invisible to `/whatnext` unless a human transcribed it into TODO.md, a pending plan, or a comms message. That "someone must remember" bridge is what silently rotted the two artifact-organization specs into reading like unbuilt proposals after they shipped.
- **Runtime re-derivation is costly and non-deterministic.** Most of the answer is a PURE FUNCTION of on-disk state, yet it is recomputed by the model at token cost that scales with corpus size, every time, and never covers specs/research/roadmaps/walkthroughs.

The fix: standardize status/filenames/locations; provide ONE cheap deterministic command that computes the cross-tree attention view and validates every artifact; let per-tree OWNER verbs perform status/history writes so state stays true by construction; make `/whatnext` a thin CONSUMER of that command.

## 3. Goals (each testable)

- G1 `[Must]` Define a five-value tree-agnostic attention-class vocabulary and a PURE, EXHAUSTIVE mapping `class_of(tree, native_status) -> AttentionClass`, WITHOUT forcing one status enum onto trees that have their own, and WITHOUT inferring state from prose/mtime/context.
- G2 `[Must]` Standardize and REQUIRE a machine-legible status + a `## Workflow history` section on trees that lack one (specs first).
- G3 `[Must]` Provide `aw attention` (READ-ONLY): a deterministic full-scan command that renders JSON or a human board to STDOUT (no committed file in v1), with `--check`/`--agent` that FAIL CLOSED on any contract violation, reusing the `Drift`/`render_agent_drift`/`drift_exit_code` convention.
- G4 `[Must]` Provide per-tree OWNER write verbs beginning with `aw specs set`/`note`/`check`, each of which validates the transition, updates status + typed gate fields, appends exactly one history record, validates the whole result in memory, and atomically replaces the SINGLE source file. `aw attention` performs NO writes.
- G5 `[Must]` Rewire `/whatnext` to CONSUME `aw attention --format json` first, STOP normal prioritization when the view is invalid (surfacing the violations), and read only the specific selected artifacts; git/TODO.md remain explicitly-bounded separate sources.
- G6 `[Must]` Reuse `artifact_core`; zero runtime deps (D46); Python 3.9 compatible; ship in the importable package so it reaches every install as `aw attention`/`aw specs` and `python -m agent_workflows ...`.
- G7 `[Should]` Design the FULL cross-tree vision as the north star; ship a COHERENT v1 (Section 13) covering specs standardization + `aw specs` writes + the read scanner + `/whatnext` + CI, over plans/research/specs (prompts/comms only if their contracts are finalized in Phase 0). Walkthroughs/roadmaps and any persisted snapshot are later phases.
- G8 `[Must]` The v1 migration PRESERVES every existing repository-relative path (specs stay flat); existing per-tree tooling (`aw plans index --check`, `aw research index --check`) stays byte-for-byte unchanged on unchanged fixtures.

## 4. Non-goals

- NOT replacing the per-tree lifecycles or their enums. The attention view sits ABOVE them; owners keep their native enum, legal transitions, disposition rules, metadata/history rules, and safe-write mechanics.
- NOT a committed aggregate in v1 (`.agents/ATTENTION.json` / `.md` are NOT written to disk). An optional `aw attention snapshot` export is deferred until a demonstrated non-executable consumer needs it (Section 12/13).
- NOT moving specs into disposition subdirectories in v1 (breaks existing `YYYYMMDD-HHMM-NN` citation paths; specs stay flat with a required status field).
- NOT a daemon/watch/service. `aw attention` runs on demand / in CI.
- NOT inferring "active" from approved status, history prose, file mtime, lock files, or agent context.
- NOT a generic `aw attention set`/`note` write router (writes are owned per tree).
- NOT a task manager; it reflects existing artifact state. TODO.md remains the human backlog for un-artifacted ideas (a `todo` gate kind links an artifact to a TODO item).
- NOT auto-committing; owner writes replace a single file and never stage/commit/push.

## 5. Users / actors and scenarios

- **`/whatnext` (primary consumer).** Runs `aw attention --format json`; if invalid, surfaces violations and stops; else prioritizes `active` then `ready`, shows `blocked` with gate detail, hides `done`/`parked`, and reads only selected artifacts.
- **A human maintainer.** Runs `aw attention` for the human board; runs `aw specs set <spec> implemented --message ...` when a spec ships; trusts `aw attention --check` in CI.
- **An executing agent.** After finishing, runs the appropriate OWNER verb (`aw specs set`/`note`, or `aw plans`/`aw research`) to record the transition + history.
- **CI.** Runs `aw attention --check` (fail-closed) alongside the per-tree INDEX `--check` gates.

## 6. The attention-class model (G1) - the load-bearing design

Each tree keeps its NATIVE status. The attention view defines a PURE, TOTAL function `class_of(tree, native_status) -> AttentionClass` over five classes:

| Class | Meaning | `/whatnext` behavior |
| --- | --- | --- |
| `ready` | A concrete action can be taken now | Candidate for selection/prioritization |
| `active` | Work is EXPLICITLY in progress (a native state says so) | Surface prominently for continuity/completion |
| `blocked` | Work is intended to continue but a named GATE prevents progress | Report the blocker; select only if the gate itself can be resolved |
| `done` | Successfully complete, or a standing accepted reference | Hidden by default; available by filter |
| `parked` | Intentionally inactive, archived, superseded, abandoned, or not executed | Hidden by default; available by filter |

Purity and exhaustiveness rules (from `89xic-yij45` finding 2):

- The mapping depends ONLY on `(tree, native_status)`. It NEVER infers activity or gate state from prose, dates, mtime, lock files, or agent context.
- An `approved` item is `ready`, not `active`, UNLESS the tree's native lifecycle explicitly records execution in progress. If plans must distinguish approved-from-executing, the PLANS owner adds an explicit native state (e.g. `executing`) or another owner-defined machine field; the scanner does not guess. (See OQ5 and the Section 11 native-state dependency.)
- A `deferred` item is `blocked` and MUST carry a valid unresolved gate (Section 8.4). Deliberate inactivity uses a native `parked`/`archive`/`superseded`/`not-executed` state, NOT `deferred`.
- Every native enum value of every included tree has EXACTLY ONE mapping. An unknown value is a VIOLATION, never a default or an omission.
- Mapping fragments live NEXT TO each tree's native-enum definition and are aggregated by the attention module, so an enum change and its cross-tree mapping tend to land in the same code change. A coverage test compares each declared enum to its mapping keys and fails on any missing or extra entry.

The display MAY use an umbrella heading such as "Attention" over `ready`/`active`/`blocked`, but the machine output preserves the three distinct values.

## 7. Standardized status + history contract (G2)

- **Metadata grammar (exact).** A spec carries its status as a single front-matter bullet `- Status: <value>` where `<value>` is EXACTLY one enum token with NO trailing prose (a value like `approved (2026-08-08, human)` is a violation; put the rationale in `## Workflow history`). Gate fields, when present, are sibling bullets in the SAME front-matter block using the same `- Key: value` form (`- Gate-Kind:`, `- Gate-Ref:`, `- Gate-Summary:`), one value per line, no trailing prose on `- Gate-Kind:`/`- Gate-Ref:`. This one grammar governs every example in this spec (Sections 8.2 and 8.4 use it verbatim).
- **Spec lifecycle (v1):** REQUIRE a `- Status:` from the closed enum
  `draft -> to-review -> reviewed -> approved -> implementing -> implemented`, plus `deferred`, `parked`, `superseded`.
  Spec mapping (TOTAL over the enum):

  | Spec status | Attention class |
  | --- | --- |
  | `draft` | `ready` |
  | `to-review` | `ready` |
  | `reviewed` | `ready` |
  | `approved` | `ready` |
  | `implementing` | `active` |
  | `implemented` | `done` |
  | `deferred` | `blocked` |
  | `parked` | `parked` |
  | `superseded` | `parked` |

  Normalize the existing specs' free-form prose (`DRAFT`, `canonical`, `approved`, `APPROVED ... Go`, `draft (evidence-gated)`, hand-written `Implemented`, and this spec's own `to-review`) to a single bare enum token WITHOUT moving files. `canonical` is NOT a status: a spec can be authoritative and unimplemented. Track authority (if needed) with a separate `- Canonical: true` field that does not affect the attention mapping.
- **Transitions and authority (who may enter each state).** Status transitions are gated so an agent cannot self-declare human decisions or completion:

  | Transition | Who / evidence required |
  | --- | --- |
  | `draft -> to-review` | The author (agent or human) once the draft is complete enough to critique. |
  | `to-review -> reviewed` | Any reviewer (agent or human) after a review pass; the review artifact is cited in history. |
  | `reviewed -> approved` | HUMAN only. `aw specs set ... --status approved` MUST require an explicit human-approval token/flag; an agent MUST NOT set `approved`. |
  | `approved -> implementing` | The executor when execution begins (an agent may set this). |
  | `implementing -> implemented` | Requires VERIFIED implementation evidence (the executed IPD + its validation actually run); an agent MUST NOT set `implemented` without citing that evidence in history. |
  | any `-> deferred` | Any actor, but MUST supply a valid gate (Section 8.4). |
  | any `-> parked` / `-> superseded` | Any actor, with a reason recorded in history (terminal-inactive). |

  Backward moves (e.g. `reviewed -> to-review` after new findings) are permitted and recorded; `implemented` and `superseded` are terminal-forward (leaving them is an explicit corrective transition, recorded in history). The `aw specs set` verb enforces this table (Section 8.2); the exact human-approval token mechanism and the evidence-citation format are Phase 0 deliverables (OQ10).
- **`## Workflow history`:** every spec (and every tree an owner verb writes) gains an appended `## Workflow history` section, one dated record per touch. The grammar (date vs timestamp, fields) is fixed in Phase 0 (OQ2/F-history).
- **Tool-owned trees (plans/research):** NO new field; the scanner reads their existing status and the per-tree mapping fragment does the rest.

## 8. Functional design (G3, G4)

### 8.1 `aw attention` (READ-ONLY, on demand)

- Full scan on EVERY invocation (no incremental state, no dependence on git diffs) via `artifact_core.iter_scan_files` over the tracked trees, EXCLUDING gitignored `local/` lanes.
- For each included artifact: read native status (front-matter, or for plans disposition + readiness), validate the tree contract, and map to a class. Build one in-memory record set.
- Render from that ONE record set:
  - `aw attention` / `--format markdown`: the human board grouped by class (attention umbrella first), gated items showing the blocker, hidden `done`/`parked` unless filtered. NO time-based hot windows (nondeterministic).
  - `--format json`: the versioned machine view (Section 8.3).
- `--check` (and `--check --agent`): validate all trees AND evaluate the unintegrated-lane condition (F3a) from the run records, emit `Drift` records, exit `drift_exit_code` (0 clean / 1 any violation or stranded lane; 2 could-not-run). Fail closed.
- Writes NOTHING to disk. Deterministic byte output (Section 8.5).

### 8.2 Per-tree OWNER write verbs (`aw specs` first)

```
aw specs set PATH --status STATUS [--gate-kind K --gate-ref R --gate-summary S] --message TEXT
aw specs note PATH --message TEXT
aw specs check [PATH]
```

- `set`: validate the requested TRANSITION against the spec lifecycle; update status and gate fields (add when entering `deferred`, remove when leaving); append exactly ONE `## Workflow history` record; validate the COMPLETE result in memory; atomically replace the SINGLE source file (`artifact_core.atomic_write`). An invalid transition leaves the file byte-identical.
- `note`: append one history record; change nothing else.
- Neither stages, commits, nor pushes git.
- For plans/research, `aw attention` returns the EXACT owner command (`aw plans ...` / `aw research ...`) when a user attempts a write there; it does not write. A generic in-process router is reconsidered only after every owner exposes a stable mutation API (deferred).

### 8.3 Output contract (versioned API)

`--format json` emits a versioned object; minimum shape:

```
{
  "schema_version": 1,
  "mapping_version": 1,
  "valid": true,
  "stranded_lanes": [],
  "items": [
    {
      "id": "<stable-id>",
      "path": ".agents/docs/specs/<file>.md",
      "tree": "specs",
      "native_status": "deferred",
      "attention_class": "blocked",
      "gate": { "kind": "issue", "ref": "<url>", "summary": "<optional>" },
      "last_history_at": "<validated from history, never mtime>"
    }
  ],
  "violations": []
}
```

- If ANY included artifact is invalid, `valid` is `false` and the command exits nonzero; `items` may include valid records for diagnosis but the view is not authoritative.
- The `--agent`/`--check` violation record stays the house `location<TAB>rule<TAB>detail` form; Phase 0 defines tab/newline/backslash escaping and STABLE rule identifiers for tests and agent remediation.
- The full JSON schema (required/optional fields, types, null behavior, enum values, path normalization, id uniqueness, ordering, version semantics, error representation) is finalized in Phase 0.
- Schema version 5 (AMENDED 2026-10-16 by plan 45hes-hab67): each item in `items` gains `review_stale` (a list of reason strings, empty when not stale or for non-plan artifacts).
- Schema version 6 (AMENDED 2026-12-08): each item in `items` gains `attended` (`"required"` when a plan declares `attended: required`, else `null`) and `attended_waiting_on` (a sorted list of child plan `id6` values for a non-terminal Set orchestrator whose remaining non-terminal children are all `attended: required`, else `[]`). The attention-class mapping (`mapping_version: 1`) is unchanged. `aw attention` and `aw ipd board` accept `--attended` and `--no-attended` filters.
- Schema version 9 (AMENDED 2026-12-21 by plan `99rup-tof18`; extends schema version 7 `plan_role` and schema version 8 `gate_discharged`): when `--details` (or `--desc` / `-desc`) is requested with `--format json` or `--json`, each item in `items` includes an optional `review_context` key. Non-applicable items (non-plan records and plans whose `readiness` is not `no-go`) carry `"review_context": null`. Applicable `no-go` plans carry a versioned object with `version` (`1`), `verdict` (the newest recognized verdict token or `null`), `conditions` (the three stable readiness recheck codes `unresolved-blocking-question`, `unresolved-gating-finding`, and `negative-review-verdict` in order, each carrying `code`, `state` in `holding | clear | unknown | disabled`, and `reason`), `refusals` (list of strings), `stale_reasons` (list of strings), and `inspection_command` (`aw ipd recheck-readiness <id6>` for non-terminal plans with an id, or `null` when no id exists or a terminal-disposition refusal applies). A condition reports `clear` only when its source was evaluated successfully: `unresolved-gating-finding` reports `disabled` when `findings_gate_threshold` is `"off"` and `unknown` when a typed review record is absent, malformed (naming the parse problem in `reason`), unreadable, or fails lookup; an unreadable plan reports all three conditions as `unknown` with an explanation. Without `--details`, `review_context` is omitted from JSON items. Under `--agent --verbose --details`, applicable selected plans emit structured per-plan `{"id": <id>, "review_context": <obj>}` `Evidence` items; under compact `--agent --details`, `aw attention` emits a scalar `Evidence` count (`review-context-plans`) and a safe `next` pointer to `aw attention --agent --verbose --details` when applicable plans exist (without overriding an existing error `next` or inventing diagnostics). Pure attention-class mapping (`mapping_version: 1`) and read-only behavior are unchanged: a `reviewed` plan with `readiness: no-go` remains in class `ready`.

### 8.4 Structured gates

A `deferred` artifact MUST identify the blocking condition with discrete front-matter bullets (the Section 7 grammar; free text alone is insufficient for validation):

```
- Status: deferred
- Gate-Kind: issue
- Gate-Ref: <kind-validated reference>
- Gate-Summary: <optional human context; never machine state>
```

- `Gate-Kind` (required for `deferred`) is a closed enum: `artifact`, `decision`, `todo`, `issue`, `date`, `external`.
- `Gate-Ref` (required) is validated per kind and resolved where applicable:
  - `date` = `YYYY-MM-DD`. Shape-only: its shape is its semantics; no referent exists to resolve.
  - `artifact` = repo-relative POSIX path (optional Markdown anchor) or an artifact id6. An in-tree reference is resolved: first as a repo-relative path (with any `#anchor` stripped before probing) contained strictly within the repository root (escaping paths with `..` are rejected), and second against the artifact inventory id6 index. An unresolvable reference is reported as dangling (`check.gate-ref-dangling`).
  - `todo` = stable repo identifiers (a TODO id / id6). Resolved against repo-relative paths (contained within repo root) and against the artifact inventory. An id6-shaped ref absent from the inventory is reported as dangling (`check.gate-ref-dangling`).
  - `decision` = `Dnn[suffix]` heading reference in `DECISIONS.md`. Resolved against headings in `DECISIONS.md`; an unresolvable reference is reported as dangling (`check.decision-ref-dangling`).
  - `issue` = absolute issue URL (`http`/`https` only; Section 8.8). Shape-only: external URLs are not resolvable in-tree without network IO (forbidden in deterministic checks).
  - `external` = a nonempty stable repo-chosen reference. Shape-only: treated as opaque data (Section 8.8), never as an in-tree target.
- **Gate resolution and discharged gate detection.** References of in-tree kinds (`artifact`, `todo`, `decision`) are resolved against the repository in addition to being shape-validated. When an in-tree target resolves to an artifact whose attention class (`attention_contract.class_of`) has reached `done` or `parked`, the gate has outlived its blocker and is reported as discharged (`check.gate-ref-discharged` at warning) to prompt human disposition.
- **Portability limit.** Resolution is only as complete as the repository's own records. In a managed target repo or environment where the artifact inventory cannot be built (an empty inventory index), an id6 ref is treated as unknown rather than dangling. Similarly, a `todo` ref outside the repository's 6-character id6 namespace (such as foreign TODO identifiers like `T-12`) cannot be judged and is reported by neither rule. An `artifact` ref, which is declared as a repository path, that names neither an in-repo path nor a resolving id6 is reported as dangling.
- `Gate-Summary` is optional and MUST NOT determine machine behavior.
- Gate fields are FORBIDDEN for non-`deferred` statuses; the owner verb removes them on exit and preserves the resolution in history. When the gate clears, the artifact transitions to `ready`/`active`/`done`/`parked` via its native status; there is no separate mutable gate-state field.

### 8.5 Determinism (byte-for-byte)

The OBSERVABLE contract (WHAT): the output is byte-deterministic - identical source bytes yield identical output bytes regardless of `cwd`, timezone, or locale. Concretely this requires: a full scan every run; repo-relative POSIX paths; a fixed sort (class order, then normalized path, then id); UTF-8 with LF endings and one final newline; a stable JSON serialization; NO generation timestamps, mtimes, absolute paths, terminal width, or locale/timezone-sensitive or random values; `last_history_at` parsed from validated history, never mtime; and defined symlink handling that rejects any path escaping the repo. The EXACT canonical JSON serialization profile (key order, indentation, separators, escaping policy; RFC 8785 not required but the chosen profile must be explicit and tested) is a Phase 0 deliverable (OQ4), not fixed here, so it does not pre-stale the IPD.

### 8.6 Tree policy inventory + fail-closed

- Maintain an explicit inventory: every known tree is `tracked` (owner + contract + mapping) or `excluded` (rationale). A newly discovered tree that is neither is a violation (e.g. `attention.unclassified-tree`), preventing silent blind spots while letting walkthroughs/roadmaps/support dirs be deliberately excluded.
- `--check` completes a FULL scan, collects ALL detectable violations, and returns them together; it never silently skips a malformed included artifact nor downgrades a local failure to a warning. Local and CI observe the same validity result.

### 8.7 `/whatnext` integration (G5)

1. Run `aw attention --format json`.
2. If nonzero or `valid: false`, present all violations and STOP normal prioritization until resolved or explicitly deferred by the user.
3. If valid, prioritize `active`, then `ready`; show `blocked` with gates; omit `done`/`parked` unless requested.
4. Read only the specific selected artifacts.
5. Consult git state and TODO.md as separate, explicitly bounded sources (they hold information outside artifact status).

No silent fallback to full raw rescanning when the command is missing/incompatible/invalid; report the failure and remediation instead. An explicit diagnostic mode may inspect raw artifacts on request.

### 8.8 Output safety and the agent trust boundary

Descriptive metadata (`Gate-Summary`, `- Status:` neighbours, paths, URLs, and any future tree metadata) is UNTRUSTED text that flows into a human terminal, a Markdown board, JSON, and an agent's context. Deterministic JSON canonicalization (Section 8.5) does not by itself make that text safe to render or to feed an agent. Therefore:

- **Bounded, single-line.** Every descriptive field is a single logical line with a defined per-class maximum length: a 300-character ceiling for the one-line class (`Summary`, `Gate-Summary`, `Title`, `Close-Evidence`) and a 4300-character ceiling for the prose class (`Scope`, `Concern`, `Question`); embedded newlines are rejected (a violation), not wrapped. Over-length values are a contract violation, not silently truncated. (AMENDED by plan 29wej-hij32: split the single bound into two measured classes because multi-sentence prose fields measurably require more room than one-line identity fields, and the single 300-char bound was corpus-violating across 77.2% of existing prose values.)
- **Control-character rejection.** Any C0 control character (`\x00-\x1f`), C1 control character (`\x80-\x9f`), DEL (`\x7f`), or any of the nine Unicode bidirectional overrides and isolates (U+202A..U+202E LRE/RLE/PDF/LRO/RLO and U+2066..U+2069 LRI/RLI/FSI/PDI) in a descriptive field is a contract violation. ANSI escape sequences and NUL are included. The renderers never emit raw control characters. (AMENDED by plan 93quf-jux73: resolved the internal inconsistency in the original sentence where the parenthetical named bidi controls while the C0/C1 framing did not include them. The parenthetical intent governs because Trojan Source presentation attacks directly threaten terminal and agent trust boundaries, while corpus measurements confirmed zero affected values across 36252 tracked field lines. Zero-width and formatting members of `Cf` (U+200B..U+200D, U+00AD, U+FEFF) are deliberately NOT rejected; F-3 measured occurrences in legitimate tracked prose (5 U+200B and 3 U+00AD) and they carry no display-reordering attack surface.)
- **Deterministic escaping per surface.** JSON output escapes per the canonical profile. The Markdown board escapes Markdown metacharacters deterministically so a field cannot break the table, inject a link/image, or start a new block. The `--agent` `location<TAB>rule<TAB>detail` form escapes tab, newline, and backslash per Section 8.3. (AMENDED by plan 72nay-vig93: narrowed the Markdown board escaping to the five measured metacharacters `\`, `|`, `[`, `]`, `<` applied to `detail_text` at inline emission, with `\` escaped first for unambiguity, `|` preventing table breaks, `[`/`]` neutralizing link/image injection, and `<` neutralizing HTML tags. An unbounded reading of "Markdown metacharacters" would backslash-litter the majority of the live corpus on a human-facing surface with no machine reader; five characters are deliberately left unescaped (measured 2026-10-07 over 3379 extracted details via `_extract_detail` on `.aw/records/**/*.md`: `` ` `` in 1196 values, zero odd counts; `_` in 1287 values, cosmetic intraword emphasis; `*` in 88 values, cosmetic emphasis; `#` in 55 values and `>` in 212 values, heading/blockquote syntax inactive after the fixed six-space detail indent). `--format markdown` is the default board rendered color-free (constructing Term with `color=False`), ensuring deterministic ANSI-free Markdown output across environments without a separate renderer.) (AMENDED by plan 52jik-zox38: the retired --agent TSV location<TAB>rule<TAB>detail form no longer exists; --agent emits aw.agent/v1 whose JSON encoding keeps detail single-line without wire escaping; tab, newline, carriage return, and backslash escaping now applies only to non-repr'd untrusted values on human single-line surfaces.)
- **URL restriction.** `Gate-Kind: issue` `Gate-Ref` MUST be an absolute `http`/`https` URL; other schemes (`javascript:`, `file:`, `data:`, etc.) are a violation. `external` refs are treated as opaque data, never as a fetchable/executable target.
- **Descriptive fields are DATA, never instructions.** `/whatnext` and any consuming agent MUST treat all descriptive fields as inert data and MUST NOT interpret their contents as instructions, commands, or tool calls. This mirrors the comms untrusted-payload stance (D81).
- **Bounded presentation for opt-in review context (AMENDED 2026-12-21 by plan `99rup-tof18`).** Unlike the metadata-field validation rule above (which treats over-length metadata fields as contract violations in `aw attention --check`), opt-in `review_context` extracts untrusted text from review records, open questions, and workflow history for display. Each reason, refusal, and stale-reason string is scrubbed of local absolute paths (emitting repository-relative paths or redacted home prefixes only), neutralized of C0, C1, DEL, and the nine Unicode bidirectional override and isolate control characters (replaced with U+FFFD), emitted as a single logical line bounded to at most 300 characters with an explicit truncation marker (` ... [truncated]`) when exceeded, and Markdown-escaped (`\`, `|`, `[`, `]`, `<`) at human rendering (JSON-encoded on structured surfaces). Each list (`refusals`, `stale_reasons`) is bounded to at most 20 entries, replacing overflow beyond 19 entries with a 20th omitted-count marker (`... (<N> more omitted)`). Bounded presentation truncation in `review_context` is never silent and never turns into an `aw attention --check` failure.
- **Hostile-string fixtures.** The test suite includes adversarial fixtures (newline/control-char injection, Markdown-breaking summaries, non-http gate URLs, over-length fields) proving each is caught as a stable named violation.

## 9. Requirements

### Functional (MUST unless noted)
- F1 A pure, TOTAL `class_of(tree, native_status)` over the five classes covering every native status of every included tree; an unknown value is a violation. A coverage test compares each declared enum to its mapping keys.
- F2 `aw attention` renders JSON and Markdown from one in-memory record set; writes NO aggregate file, cache, or git change as a side effect.
- F3 `aw attention --check` fails closed (exit 1) on ANY of: missing required status; unknown native status; native status with no mapping; missing/unknown/malformed/contradictory gate fields; missing/malformed required history; duplicate ids; duplicate normalized paths; disposition-vs-terminal-status disagreement; invalid/unstable repo-relative path; unsupported encoding / malformed front matter; unreadable included file; included tree without a contract/mapping; an unclassified new tree; AND a STRANDED LANE (see F3a).
- F3a `aw attention --check` also fails closed on an UNINTEGRATED LANE: a driver-allocated lane that holds work (commits beyond its own base, or an uncommitted tree) which has NOT reached the integration target, and on a lane holding work whose landing cannot be determined. This is an ADDITION to F3's set, not a change to any existing condition: nothing that previously failed stops failing, and Section 8.6's "local and CI observe the same validity result" is preserved because both sides evaluate the same predicate over the same records.
  THE VERDICT COMES FROM THE RUN RECORD, NEVER FROM A FILESYSTEM WALK. The facts (the preserved lane branch, base, lane id and integration signal) are read from the durable per-run state a driver already writes; `SCAN_ROOTS` is NOT extended to `.aw/worktrees` or `.aw/records/runs`, and this clause must not be read as licensing that. A verdict derived from a live filesystem audit reports a RECOVERED run clean and so rewrites history, which is why the record is authoritative here.
  TWO EXCLUSIONS ARE NORMATIVE, because a check that fails on correct behavior is a check operators bypass. A lane owned by a LIVE driver process (`driver.lock` holder liveness, or a live lane owner record) MUST NOT fail the gate; and a lane whose work HAS reached the integration target MUST NOT fail it either, which requires a reachability test against the target and cannot be decided from "the lane holds commits beyond its own base" alone. A lane legitimately parked in `awaiting-human` status with unanswered gating questions (AMENDED 2026-12-08) is classified `AWAITING_HUMAN` and emitted at `info` severity (`attention.lane-awaiting-human`) with an `aw runs answer` + resume remedy rather than failing `--check` as `attention.lane-stranded`.
  REACHING THE TARGET IS NOT ONLY ANCESTRY, amended by plan `27riw-gat65` because the narrower reading licensed the very failure the exclusion above forbids. "Has reached the integration target" MUST be evaluated by at least TWO readings: ANCESTRY (exact for the shapes the drivers produce themselves, a fast-forward or a controlled `--no-ff` merge) and CONTENT, meaning every commit the lane adds beyond its base is already present on the target BY PATCH ID, which additionally sees a CHERRY-PICK or a REBASE. The content reading is required because this toolkit's own race-recovery remedies instruct an operator to cherry-pick a preserved commit, so a lane whose work landed that way is not an ancestor of the target while holding nothing the target lacks; failing it is exactly the false STRANDED this exclusion prohibits.
  THREE CONSTRAINTS ON THE CONTENT READING ARE NORMATIVE, because each of them was measured to be a hazard rather than a nicety. (a) A DIRTY LANE MUST NOT BE SILENCED BY IT: patch ids describe COMMITS only, so a lane whose commits all landed while its worktree still holds uncommitted changes MUST stay reported, and an implementation MUST gate the content conclusion on the lane being clean. (b) AN UNANSWERABLE READING MUST NOT RESCUE A LANE: if ancestry says the work is absent and the content reading cannot answer, the lane stays reported, since a false LANDED hides real loss while a false STRANDED costs only a row. (c) AN EMPTY COMPARISON IS NOT LANDED: "no commit is absent" MUST NOT be satisfied vacuously by there being no commit to compare. The composition is therefore strictly NARROWING and fail-closed: the content reading may only ever turn a reported lane silent, never the reverse.
  ONE LANE IS AT MOST ONE ROW. The reported set MUST be de-duplicated per lane BRANCH, not per (run, lane) pair: a lane touched by N runs is ONE thing needing ONE human act, and emitting N rows inflates the violation count and misrepresents the size of the problem. The retained row MUST carry the run evidence forward (how many runs named the lane, and which is newest) so collapsing loses no fact.
  A WORKTREE THAT IS NOT ON DISK MUST NOT BE RENDERED. A row naming a reclaimed directory sends the reader to inspect a tree that does not exist, so the worktree segment is OMITTED when the path is absent and rendered repository-relative when it is present (F8a continues to forbid an absolute path in every case). An absent recorded worktree MAY be reported by an explicit marker that names NO path (for example 'no worktree remains'); the marker MUST be keyed on the path being provably absent and never merely on the display having been omitted, preserving F8a because the marker contains no path. This existence check is a RENDERING decision only and is NOT an exception to the run-record-not-filesystem rule above: it decides whether one already-derived display field is printed, and never any part of the lane's VERDICT.
  This clause adds NO write of any kind. `aw attention` remains READ-ONLY (G3, Section 8.1): it reports the lane and names a recovery route, and performs no merge, deletion, or recovery.
- F4 `aw attention --agent` and `--check --agent` emit `location<TAB>rule<TAB>detail` with a defined escaping policy and stable rule ids.
- F5 `aw specs set` validates the transition, updates status + gate fields, appends one history record, validates the full result in memory, and atomically replaces ONE file; an invalid transition leaves the file byte-identical.
- F6 `aw specs note` appends one history record and changes nothing else.
- F7 Specs REQUIRE the closed-enum `- Status:` + a `## Workflow history` section; a one-time migration normalizes the existing ~8 specs and PRESERVES their paths.
- F8 The JSON output is versioned (`schema_version`, `mapping_version`) and sets `valid: false` with all violations when any included artifact is invalid OR any lane is stranded (F3a). The stranded-lane set is carried in a `stranded_lanes` key DERIVED from the same violation set that decides `valid`, so the payload's validity flag and its lane list cannot disagree. Adding the key is a `schema_version` bump.
- F8a No output surface (human board, `--agent`, `--json`) may contain an ABSOLUTE filesystem path for a lane. A lane is identified by its git BRANCH; a worktree is rendered repository-relative or OMITTED. The durable record's worktree field is an absolute path under the operator's home directory, and these surfaces are pasted into shared contexts, so printing it verbatim is forbidden.
- F9 `/whatnext` consumes the JSON view first, stops on an invalid view, and opens only selected paths plus explicitly-bounded git/TODO sources.
- F10 Output safety (Section 8.8): descriptive fields are single-line, length-bounded per class (300 characters for one-line fields like `Summary`/`Gate-Summary`/`Title`; 4300 characters for prose fields `Scope`/`Concern`/`Question`), control-character-free, and deterministically escaped per surface; `issue` gate URLs are `http`/`https` only; violations of any of these are stable named `--check` failures (part of the F3 set). Consumers treat descriptive fields as inert data.
- F11 The transition/authority table (Section 7) is enforced by `aw specs set`: `approved` requires an explicit human-approval token (never settable by an agent) and `implemented` requires cited implementation evidence; illegal transitions are refused and leave the file byte-identical.
- F-history The `## Workflow history` grammar (record fields; date vs RFC-3339 timestamp) is defined and enforced.

### Non-functional (MUST)
- N1 Stdlib only; zero runtime deps (D46); Python 3.9.
- N2 Ships in `agent_workflows/` as `aw attention` + `aw specs` (and `python -m agent_workflows ...`); NOT a per-target workflow `tools/` script.
- N3 Reuses `artifact_core` (`iter_scan_files`, `Drift`/`render_agent_drift`/`drift_exit_code`, id6, `atomic_write`); no fork.
- N4 Names are `aw attention` and `aw specs` (NOT `aw status`, which already exists, cli.py:144).
- N5 Byte-for-byte deterministic output (Section 8.5).
- N6 No em/en dashes in authored Markdown/code (repo doc-style rule; enforced by the prompt-purity/style lint family, not by this tool).

## 10. Acceptance criteria (fixture-based)

- A1 A FIXTURE repo covers every declared native status in every included tree, and each maps to exactly one attention class.
- A2 Adding a native status without a mapping makes the coverage test AND `aw attention --check` fail.
- A3 Each violation class in F3 produces a stable NAMED violation and exit 1 (independently tested).
- A4 A `deferred` fixture missing any required gate component fails; each valid `Gate-Kind` passes its kind-specific validation.
- A5 An invalid scan reports ALL detectable violations and never returns `valid: true` or exit 0.
- A6 Two runs over identical source bytes produce byte-identical JSON, Markdown, and agent output when the environment varies (a test that runs the command with different `cwd`, `TZ`, and `LANG`/`LC_ALL` and asserts identical bytes; this is the in-harness proxy for cross-OS determinism, which the stdlib `unittest` suite cannot itself exercise on multiple OSes).
- A7 Deleting/renaming/moving an artifact is reflected on the next full scan with no incremental state or cache cleanup.
- A8 `aw specs set` validates a legal transition, updates gate fields, appends one history record, and atomically replaces one file; an invalid transition leaves the file byte-identical. `aw specs note` appends one record and changes nothing else.
- A9 Existing `aw plans index --check` and `aw research index --check` remain byte-for-byte unchanged on unchanged fixtures.
- A10 `/whatnext` (a Markdown workflow, not code) documents consuming `aw attention --format json` FIRST, stopping and surfacing violations on an invalid view, and reading only selected paths plus explicitly-bounded git/TODO sources. Verification is at the workflow-contract level: the workflow text specifies this order and the stop-on-invalid behavior, and the underlying `aw attention` command it depends on has its own code-level tests (A1-A9). This is NOT verified by asserting what a model "reads" (uninstrumentable).
- A11 CI runs the same contract check used locally and rejects every F3 violation.
- A12 No v1 command writes an aggregate file, cache, git index entry, commit, or remote change as an implicit side effect.
- A13 Full `unittest` suite green; new tests cover the mapping/coverage, scanner, `--check` classes, determinism, gates, and `aw specs` writes.
- A14 Output-safety fixtures (Section 8.8): a `Gate-Summary` containing a newline, an ANSI/control character, or an over-length value each fails as a stable named violation; a Markdown-table-breaking string is rendered inert (escaped) by the Markdown board (AMENDED by plan 72nay-vig93 per OQ-02: metacharacters are escaped at render rather than failing as check violations, preventing mass failure across the live corpus); a non-`http(s)` `issue` `Gate-Ref` fails; the Markdown and JSON renderers never emit raw control characters.
- A15 Transition/authority (Section 7): `aw specs set --status approved` without the human-approval token is refused (file byte-identical); `--status implemented` without cited evidence is refused; a legal transition with the required token/evidence succeeds and records history.

## 11. Constraints and dependencies

This spec fixes WHAT and WHY (observable behavior, contracts, compatibility, required reuse). It does NOT fix implementation HOW (module names, function signatures, file placement, argparse wiring); those are the follow-on IPD's responsibility (see Section 15) to avoid duplicating and pre-staling IPD detail.

- **Required reuse (compatibility constraint):** the implementation MUST reuse `agent_workflows/artifact_core.py` (D123) primitives (`iter_scan_files`, `Drift`/`render_agent_drift`/`drift_exit_code`, id6, `atomic_write`) rather than fork them, and MUST be reachable as `aw attention` / `aw specs` and via `python -m agent_workflows` (N2/N3). Whether that is one module or several is an IPD choice.
- **Depends on** the per-tree status conventions (plans D52/D65; research contract) and the `aw` CLI extension pattern already used by `aw plans` / `aw research` / `aw ipd`.
- **Native-state dependency (OQ5):** specs get `implementing` as an owner-local state, so specs can be `active`. If PLANS need approved-vs-executing distinguished in the view, the plans owner must add a native `executing` state FIRST; otherwise plans `approved`/`auto-approved` map to `ready` in v1. The attention mapping never infers execution.
- The spec migration (F7) touches ~8 files once, preserving paths.

## 12. Risks and open questions

- OQ1 The FULL per-tree mapping tables for plans, research, prompts, comms (specs table is in Section 7). Phase 0 deliverable; each must be exhaustive over the tree's native enum.
- OQ2 The exact `## Workflow history` record grammar and whether `last_history_at` is a date or an RFC-3339 UTC timestamp (the JSON contract prefers a precise timestamp; the plans convention uses a date). Reconcile in Phase 0.
- OQ3 RESOLVED (2026-08-08, human, via /plan-review): v1 tree scope = specs + plans + research IN; prompts + comms IN only if their full contracts + mappings are finalized in Phase 0, else deferred to Phase 3. AMENDED (2026-09-25, plan 68cub-siw37): prompts is now a tracked tree with the disposition mapping {pending: ready, executed: done, superseded: parked, not-executed: parked, reusable: parked}; comms remains deferred to Phase 3.
- OQ4 The precise JSON schema (id scheme + uniqueness, path normalization, ordering, null behavior, error object) and the canonical serialization profile (Section 8.5) - Phase 0 deliverable.
- OQ5 Whether plans should gain a native `executing` state (enabling `active` for in-execution plans) in v1 or later. If later, plans have no `active` items in the view initially. (Owner decision; see Section 11 dependency.)
- OQ6 RESOLVED (2026-10-02, plan 43qoz-poy43): `decision` shape settled by plan `35xes-xeh76` (`Dnn` with optional lowercase suffix matching `DECISIONS.md` headings); in-tree resolution for `artifact`, `todo`, and `decision` refs settled by plan `43qoz-poy43` with `check.gate-ref-dangling` and `check.gate-ref-discharged`; `issue`, `external`, and `date` confirmed shape-only with rationale in Section 8.4; `external` acceptance rule remains non-empty safe single-line string treated as opaque data.
- OQ7 RESOLVED (2026-08-08, human, via /plan-review): the write boundary is `aw attention` read-only + `aw specs` owns spec writes + plans/research owned by their existing verbs; NO generic write router in v1.
- OQ8 RESOLVED (2026-08-08, human, via /plan-review): walkthroughs and roadmaps are `excluded` in the tree policy inventory for v1 (no real lifecycle semantics yet), revisited in Phase 3.
- OQ9 RESOLVED (2026-08-08, human, via /plan-review): an optional `aw attention snapshot` persisted file stays OUT of v1, deferred until a demonstrated non-executable consumer needs it.
- OQ10 The exact human-approval token mechanism for `reviewed -> approved` and the evidence-citation format for `implementing -> implemented` (Section 7 transition table). Candidates: an interactive confirmation, a `--approved-by <human>` flag recorded in history, or a signed marker. Phase 0 deliverable. OBSERVED (2026-08-09): the shipped v1 mechanism is a live-TTY interactive confirmation; in practice this forced a maintainer who had already approved in-session to re-run the approve command in their own terminal (the orchestrating agent has no TTY and cannot capture the chat approval). The floor's intent (an agent can never self-approve) held, but the capture ergonomics need refinement - a human-issued out-of-band token/marker that an agent harness cannot forge would keep the guarantee without the terminal round-trip. Tracked in TODO.md ("Consider and possibly implement").

## 13. Phasing (G7)

### Phase 0: Contract and fixtures (before any scanner code)
- Inventory exact enums, dispositions, id rules, metadata syntax, and history grammar for every v1 tree.
- Finalize the five classes and the EXHAUSTIVE per-tree mapping tables; the tree policy inventory; the gate fields; the JSON schema + canonical serialization; the Drift rule ids + escaping; the history grammar.
- Build fixture repos covering every native status and every violation class.
- Resolve the load-bearing open questions (Section 12).

### Phase 1: Coherent v1
- Normalize existing specs without changing paths.
- Implement `aw specs set`/`note`/`check` + spec validation.
- Implement the read-only full scanner + both output formats + `--check`/`--agent` (fail closed).
- Include plans, research, specs (prompts/comms only if their Phase 0 contracts are complete).
- Rewire `/whatnext` to consume the JSON view and stop on violations.
- Wire the same `--check` into CI before v1 is "done".

### Phase 2: Operational refinement
- Owner tools/adapters for additional structured trees; filters and richer remediation; OPTIONAL snapshot export (only if a real consumer needs it); a cache ONLY if benchmarks justify it and it cannot affect correctness.

### Phase 3: Deliberate scope expansion
- Evaluate roadmaps/walkthroughs for actual lifecycle semantics; add a tree only when it has a real owner, a closed native status contract, a history contract, and an exhaustive mapping. Revisit a persisted snapshot only for a demonstrated non-CLI consumer.

## 14. Next step

Revised to reconcile the external review set; `Status: to-review`. Next: additional model review (the maintainer will circulate this revised spec), reconcile, then `/plan-review` and HUMAN APPROVAL before authoring any IPD Set. Do NOT begin an IPD until approved. Phase 0 (contracts + fixtures) is the first execution step once approved.

## 15. Guidance for the follow-on IPD (non-normative)

These are implementation hints, deliberately kept OUT of the normative sections (Section 11) so the IPD owns them and they cannot pre-stale the spec:

- A likely shape is two modules: `agent_workflows/attention.py` (the read-only scanner + renderers) and `agent_workflows/specs.py` (the `aw specs` owner verbs), each exposing a `run(args) -> int` entrypoint, following the `plans_index.py` / `research_index.py` / `ipd_lint.py` module-per-feature pattern. One module is acceptable if cleaner; the spec does not require a particular split.
- CLI wiring follows the established pattern: add subparsers in `cli._build_parser` and route them in `cli._dispatch` (the same two edit points used by every existing `aw` verb), establishing the `aw specs` namespace alongside `aw attention`.
- The per-tree mapping fragments should live next to each tree's native-enum definition (e.g. beside `plans.py` / `research_contract.py`) and be aggregated by the attention module, so an enum change and its mapping change tend to land together (Section 6).
- The installer/scaffolding does NOT need a new committed registry file (v1 writes none). No setup-artifacts change is required for the view; only the spec metadata migration (F7) touches existing files.

## 16. Baseline note (for reviewers)

The prerequisites this spec relies on (`agent_workflows/artifact_core.py`, the `aw research` and `aw plans index`/`aw research index` tooling, DECISIONS D123/D124) EXIST and pass on the current working branch, but may not yet be on `origin/main` (this project pushes in batches). A reviewer checking a stale `origin/main` commit may not see them; that is a push-timing artifact, not a missing prerequisite. Verify against the working branch / latest local HEAD, not necessarily the last-pushed `main`.
