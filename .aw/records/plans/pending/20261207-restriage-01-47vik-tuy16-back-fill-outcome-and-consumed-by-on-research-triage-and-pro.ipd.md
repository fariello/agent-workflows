---
id: 47vik-tuy16
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/47vik-tuy16.jsonl; use `aw show 47vik-tuy16`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Back-fill outcome and consumed-by on research triage and propose uncited dead ends

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Complete specification `10naf-vim64` Acceptance Criterion 5 (AC-5) and graduate backlog item `26yij-fig15` by extending `aw research promote --suggest` so that it back-fills `outcome` and `consumed-by` from executed citers on `--apply`, displays both fields in preview output, and proposes uncited dead-end research documents for `archive` both inside and outside run sets. This implementation plan document (IPD) keeps preview non-mutating and restricts back-filled `consumed-by` entries to executed artifacts (`executed` plans, `implemented` specs, and `done` backlog items) so every written consumer identifier resolves without introducing provenance drift.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Executed-citer reverse map and consumer status lookup

- [ ] E-01 Extend `agent_workflows/artifact_meta.py` and `agent_workflows/research_index.py` to return executed citer identifiers per research document and identify executed consumer identifiers:
  1. Add `query_research_citers(candidate_ids=None, *, project_context=None) -> Dict[str, List[str]]` in `agent_workflows/artifact_meta.py` adjacent to `query_research_citations`. Join `research_citations` (`rc`) to `artifacts` (`a`) on `a.path = rc.citer_path`, filtering to `a.valid = 1`, non-empty `a.id6`, `COALESCE(a.id_derived, 0) = 0`, and the same executed-artifact predicate as `query_research_citations` (`ipd` with `disposition = 'executed'` or path under `plans/executed/`; `spec` with `status = 'implemented'`; `backlog` with `status = 'done'` or path under `backlog/done/`). Return `{target_id6: sorted(unique_citer_id6s)}`, returning `{}` immediately when `candidate_ids` is supplied and empty, and chunking `IN (...)` filters by `_SQLITE_IN_CHUNK_SIZE`. Keep the SQLite schema and `query_research_citations` unchanged.
  2. Add `cited_by_executed_map(repo_root, research_root, *, candidate_ids=None) -> Dict[str, List[str]]` in `agent_workflows/research_index.py`. On metadata-v2 repositories (`(records_root / "meta").is_dir()`), delegate to `artifact_meta.query_research_citers(candidate_ids=remaining, project_context=ctx)` inside `scan_once()` and `ephemeral_if_uninitialized()`. On legacy pre-cutover fixtures without `meta/`, scan `_EXEC_SCAN_ROOTS` excluding `research_root`, reuse `_plan_is_executed`, `_spec_is_implemented`, `_backlog_is_done`, and `research_contract.iter_id6_citations`, extract each executed citer's non-derived `id6`, and return `{target_id6: sorted(unique_citer_id6s)}`. Keep `cited_by_executed_ids` unchanged in signature and behavior.
  3. Add `executed_consumer_ids(repo_root, *, candidate_ids=None) -> set[str]` in `agent_workflows/research_index.py` returning the non-derived `id6`s of executed `ipd`, `spec`, and `backlog` artifacts (filtered to `candidate_ids` when supplied, returning `set()` immediately when `candidate_ids` is supplied and empty), using `artifact_meta.query` on metadata-v2 repositories and the same `_EXEC_SCAN_ROOTS` fallback on legacy fixtures without `meta/`.
  - Depends on: none
  - Expected outcome: Both metadata-v2 and legacy repositories resolve `{research_id6: [executed_citer_id6, ...]}` and `executed_consumer_ids` accurately without schema changes, while excluding draft, pending, open, and non-record citers.
  - Execution state: pending

### Task group 2: Triage classification, provenance back-fill, and atomic move application

- [ ] E-02 Update `Move`, `apply_moves`, and `suggest_triage` in `agent_workflows/research_archive.py` to compute, pre-validate, and atomically write `outcome` and `consumed_by`, and to propose uncited dead ends outside run sets:
  1. Add two optional defaulted trailing fields to `Move(NamedTuple)`: `new_outcome: Optional[str] = None` and `new_consumed_by: Optional[Tuple[str, ...]] = None`, keeping the four leading fields `(id6, old_path, new_path, new_status)` backward-compatible.
  2. In `apply_moves(repo_root, research_root, moves)`:
     - Before the first `artifact_meta.append` call, pre-validate every `Move`: raise `RuntimeError` if `m.new_outcome is not None` and `m.new_outcome not in R.OUTCOMES`, or if `m.new_consumed_by is not None` and any entry is empty or fails `attention_contract.refuse_unsafe_descriptive`.
     - For each `Move`, build `events = [transition_event]` and, when `m.new_outcome is not None` or `m.new_consumed_by is not None`, append `{"op": "set", "fields": set_fields}` (setting `"outcome"` and/or `"consumed_by": list(m.new_consumed_by)`) to `events` so the status transition, file move, `outcome`, and `consumed_by` commit atomically in one `artifact_meta.append` call. Leave callers that pass `None` for both fields unchanged.
  3. Update `suggest_triage(repo_root, research_root, *, older_than_days=14.0, today=None) -> List[Move]`:
     - Scan hot documents (`R.normalize_status(e.status).value in R.HOT_STATUSES`), compute `run_sets = RI.run_prompt_set_ids(entries)`, `cited_exec_map = RI.cited_by_executed_map(repo_root, research_root, candidate_ids={e.id6 for e in hot})`, `all_cited = _collect_all_citations(repo_root, research_root)`, and `exec_consumers = RI.executed_consumer_ids(repo_root, candidate_ids=existing_consumers)` (when any hot document carries non-empty `consumed_by`).
     - Compute `aged_set_keys` over all scanned `entries` using the same set-cohesion rule as `sweep_candidates`: group by `f"set:{e.set_id}"` (or `f"doc:{e.id6}"` if `set_id` is empty) and mark a set aged when `min(member_ages) >= older_than_days` using `_age_days(e.created or e.date, today)`.
     - Classify each hot document `e` in sorted `id6` order:
       - If `cited_exec_map.get(e.id6)` is non-empty or any entry in `e.consumed_by` is in `exec_consumers`: plan a move to `"reference"` with `new_consumed_by = tuple(dict.fromkeys([*e.consumed_by, *exec_citers]))` and `new_outcome` preserving `e.outcome` when it is `"adopted"`, `"informational"`, or `"rejected"` (falling back to `"informational"` if `e.outcome == "adopted"` with empty `new_consumed_by`), otherwise `"adopted"` when `new_consumed_by` is non-empty or `"informational"` if empty.
       - Else if `e` has no citation (`not exec_citers`, `e.id6 not in all_cited`, and `not e.consumed_by`) and (`e.set_id in run_sets` or `set_key in aged_set_keys` or `e.outcome == "rejected"`): plan a move to `"archive"` with `new_outcome` preserving `e.outcome` when it is `"rejected"` or `"informational"`, otherwise `"rejected"`, and `new_consumed_by = ()`.
       - Otherwise (recent uncited document outside a run set, or document cited only by non-executed artifacts) skip the document.
  - Depends on: E-01
  - Expected outcome: `suggest_triage` produces deterministic `Move` objects with valid `new_outcome` and `new_consumed_by` restricted to executed citers, proposes uncited dead ends both inside and outside run sets while protecting recent and draft-cited documents, and `apply_moves` commits all fields atomically after pre-validation.
  - Execution state: pending

### Task group 3: Preview and apply output parity and command-line interface (CLI) help update

- [ ] E-03 Update `agent_workflows/research_archive.py::run_promote` and `agent_workflows/cli.py::_build_parser_impl` so `--suggest` previews and `--suggest --apply` confirmations surface `outcome` and `consumed-by` across human, JavaScript Object Notation (`--json`), and `--agent` outputs:
  1. In `agent_workflows/research_archive.py::run_promote` under `if getattr(args, "suggest", False)`:
     - In preview mode (`not apply`): include `outcome=<new_outcome>` and `consumed-by=[<ids>]` on each human preview line (preserving companion-directory preview lines and the preview-only trailer), and include `"outcome": m.new_outcome` and `"consumed_by": list(m.new_consumed_by)` in each move entry of `data["moves"]` for `--json` and `--agent` output.
     - In apply mode (`apply` is True): include `outcome=<new_outcome>` and `consumed-by=[<ids>]` in each human confirmation line, and include `data={"moves": applied_moves}` (with `id6`, `status`, `outcome`, `consumed_by`, `source`, `destination`) in the `--json` / `--agent` `CommandResult`.
  2. Update the `--suggest` option help string on `p_research_promote` in `agent_workflows/cli.py::_build_parser_impl` to describe `outcome` and `consumed-by` back-fill and uncited dead-end archive classification.
  - Depends on: E-02
  - Expected outcome: `aw research promote --suggest` clearly shows proposed `status`, `outcome`, and `consumed-by` in human, `--json`, and `--agent` modes without modifying disk, and `--suggest --apply` reports the applied fields accurately.
  - Execution state: pending

### Task group 4: Behavioral tests for spec 10naf-vim64 AC-5

- [ ] E-04 Add behavioral tests in `tests/test_research_index.py` and `tests/test_research_archive.py` covering executed-citer lookup, AC-5 triage classification, provenance back-fill, preview-only safety, and pre-validation guards:
  1. In `tests/test_research_index.py`, add tests for `cited_by_executed_map` (executed plan, implemented spec, and done backlog citers included; pending plan, draft spec, open backlog, and non-record `README.md` excluded; verified on both metadata-v2 and legacy pre-cutover fixtures) and `executed_consumer_ids`.
  2. In `tests/test_research_archive.py`:
     - Update `SuggestTriageTests.setUp` so `lone01` uses a recent creation date (`date.today().strftime("%Y%m%d")`) to preserve the test asserting a genuinely untriaged recent uncited document is not classified.
     - Add an AC-5 fixture suite asserting: (a) cited hot document -> `reference` with `outcome="adopted"` and `consumed-by` containing executed citers only (excluding co-citing draft spec / `README.md`); (b) uncited dead end in a run set -> `archive` with `outcome="rejected"` and `consumed-by=[]`; (c) uncited aged dead end outside a run set (`>= 14` days) -> `archive` with `outcome="rejected"`, while set cohesion holds an aged document sharing a set with a recent sibling; (d) uncited hot document with explicit `outcome="rejected"` outside a run set -> `archive`; (e) hot document cited only by a draft spec or pending plan (even when aged) -> untouched; (f) existing `outcome="informational"`/`"rejected"` preserved and existing `consumed-by` merged without duplicates, plus hot document whose existing `consumed-by` names an executed plan promoted to `reference`; (g) `--suggest` preview in human and `--json`/`--agent` modes displays `status`, `outcome`, and `consumed-by` with zero file or metadata-log mutation; (h) `--suggest --apply` writes `status`, `outcome`, and `consumed-by`, moves files to shards, passes `research_index.check_drift` with zero provenance, stale-state, or tier findings, and is idempotent on a second `suggest_triage` call; (i) `apply_moves` raises `RuntimeError` on invalid `new_outcome` or unsafe `new_consumed_by` before mutating any file or metadata log.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: Both targeted test modules and the full repository test suite pass with concrete behavioral coverage of every AC-5 requirement and edge case.
  - Execution state: pending

## Project conventions discovered (Step 0)

- **Metadata-v2 storage and atomic multi-event writes**: `agent_workflows/artifact_meta.py::append` accepts a list of events under a single artifact lock and append sequence. Passing `[transition_event, {"op": "set", "fields": {"outcome": ..., "consumed_by": ...}}]` commits the metadata log, updates the in-file mirror, executes the tracked `git mv`, and refreshes the SQLite cache in one atomic transaction.
- **Indexed citation projection**: `agent_workflows/artifact_meta.py` already maintains the `research_citations(citer_path, citer_id6, target_id6)` SQLite table for every plan, spec, and backlog file, and `artifact_meta.query_research_citations` joins it against `artifacts` (including `id6` and `id_derived`) for executed plans, implemented specs, and done backlog items. No schema migration is required to return citer IDs alongside target IDs.
- **Provenance validation rules**: `agent_workflows/research_index.py::check_drift` enforces `DANGLING_CONSUMED_RULE` (every `consumed-by` ID must resolve in `resolvable_consumer_ids`, covering non-derived `ipd`, `spec`, and `backlog` IDs) and `ADOPTED_NO_CONSUMER_RULE` (`outcome: adopted` requires a non-empty `consumed-by`). Non-record files (`README.md`, walkthroughs, changelogs) have no consumer ID and would cause `dangling-consumed-by` drift if written to `consumed-by`.
- **Aged-uncited sweep threshold and set cohesion**: `agent_workflows/research_archive.py::sweep_candidates` defines aged uncited candidates using `older_than_days=14.0`, `_age_days`, and set cohesion (a set is eligible only when its newest member is at least `older_than_days` old). Reusing this exact threshold and cohesion rule keeps `aw research promote --suggest` consistent with `aw archive`.
- **Test policy**: `GEMINI.md` forbids code-pinning tests (`inspect`, `ast`, regex over production source). All tests must verify observable behavior, command outputs, exit codes, metadata logs, and drift checks in isolated temporary repositories.
- **Human-confirmation invariant (spec `10naf-vim64` Section 4, requirement H2: tool-owned state without blind auto-mutation)**: `aw research promote --suggest` previews by default and never mutates files or metadata logs without explicit `--apply`. This plan builds and verifies the tool on isolated test fixtures and runs read-only preview checks; it does not auto-apply triage to the live `.aw/records/research/` corpus.

## Findings

Measured on this repository at authoring time (2026-12-07) across all 168 indexed research documents (42 hot documents at `todo` or `active`):

| ID | Area | Finding | Impact on this plan |
| --- | --- | --- | --- |
| F-01 | `agent_workflows/research_archive.py::Move`, `apply_moves` | `Move` carries only `(id6, old_path, new_path, new_status)` and `apply_moves` appends only a `transition` event. Nothing writes `outcome` or `consumed_by`. | E-02 adds optional `new_outcome` and `new_consumed_by` fields to `Move` and appends an atomic `set` event in `apply_moves` after pre-validation. |
| F-02 | Live corpus citation audit (42 hot docs) | Of the 31 hot documents currently proposed by `suggest_triage`, 30 have executed citers (`executed` plans or `done` backlog items) in `research_citations`, while 1 (`62kuv-wej72`) is cited only by a `draft` spec (`44hej-nac64`). Two others (`21map-vuz32`, `25der-mom25`) also have an `implementing` spec citer (`62zek-fof27`), and one (`87xez-fut48`) has an `open` backlog passing mention (`41gun-meg27`). Even among executed plans, 13 of 30 hot documents are mentioned in `62pin-xan53` solely through a pasted `INDEX.md` snapshot. | Resolves the backlog item's citation-quality check: restrict `consumed-by` back-fill and `reference` promotion to executed citers (excluding draft/pending/open/non-record mentions), preserve existing curated `consumed-by` entries by merging rather than overwriting, and display every proposed `consumed-by` list in `--suggest` preview for human confirmation before `--apply`. |
| F-03 | Live corpus uncited hot docs (11 currently skipped) | Two skipped hot documents already carry `outcome: adopted` and `consumed-by`: `32vev-nob11` names three executed plans (`60tuh-rat89`, `69cug-tox26`, `71reb-has35`), while `56qac-pep87` names only a `draft` spec (`72das-vif83`). The remaining 9 skipped hot documents (`39gob-yit27`, `35kob-bed16`, `52ces-nad66`, `11qat-kug50`, `16gap-wid56`, `23fes-bax74`, `14tek-feh52`, `65wid-bac36`, `22weq-nix66`) are aged (29 to 54 days old), uncited, and outside any prompt run set. | E-02 checks `executed_consumer_ids` for existing `consumed-by` (so `32vev-nob11` promotes to `reference` while draft-only `56qac-pep87` stays active) and proposes aged (`>= 14` days, set-cohesive) or `outcome: rejected` uncited hot documents outside run sets for `archive`. |
| F-04 | `agent_workflows/research_archive.py::suggest_triage` | `suggest_triage` uses `_collect_all_citations` to classify documents as `reference`, which pulls in draft-cited `62kuv-wej72` and non-record mentions without valid consumer IDs, while missing uncited dead ends outside run sets. | E-02 separates the two roles: `cited_by_executed_map` + `executed_consumer_ids` drive `reference` promotion and `consumed-by` back-fill, while `_collect_all_citations` + `e.consumed_by` act strictly as an uncited guard that prevents archiving live draft-cited or referenced documents. |
| F-05 | `agent_workflows/research_archive.py::run_promote` | `--suggest` preview prints only `status` and destination path in human mode and omits `outcome` and `consumed_by` from `--json`/`--agent` output. | E-03 adds `outcome` and `consumed-by` to both preview and apply outputs across human, `--json`, and `--agent` modes. |
| F-06 | `tests/test_research_archive.py::SuggestTriageTests` | `lone01` uses a hardcoded historical date (`created="20260804"`), which is aged well past 14 days and would now qualify as an aged uncited dead end under the new rule. | E-04 updates `lone01` to a recent date (`date.today().strftime("%Y%m%d")`) to keep the recent-untriaged negative test accurate, and adds explicit aged-outside-run-set dead-end tests. |

## Proposed changes (ordered, validatable)

### Component relationships and data flow

The four modified production modules form one read-classify-write pipeline. `artifact_meta.py` serves indexed executed citers from SQLite, `research_index.py` exposes repository-level executed-citer and executed-consumer lookups (with legacy fallback), `research_archive.py` classifies hot documents into enriched `Move` records and commits them atomically, and `cli.py` wires `aw research promote --suggest`.

```mermaid
classDiagram
    class artifact_meta {
        +query_research_citers(candidate_ids, project_context) Dict~str, List~str~~
        +append(id6, events, project_context, actor) Dict
    }
    class research_index {
        +cited_by_executed_map(repo_root, research_root, candidate_ids) Dict~str, List~str~~
        +executed_consumer_ids(repo_root, candidate_ids) Set~str~
    }
    class Move {
        +str id6
        +Path old_path
        +Path new_path
        +str new_status
        +Optional~str~ new_outcome
        +Optional~Tuple~str~~ new_consumed_by
    }
    class research_archive {
        +suggest_triage(repo_root, research_root, older_than_days, today) List~Move~
        +apply_moves(repo_root, research_root, moves) List~str~
        +run_promote(args) int
    }
    class cli {
        +_build_parser_impl() ArgumentParser
    }
    cli --> research_archive : dispatches research promote
    research_archive --> research_index : reads executed citers and consumers
    research_archive --> Move : plans and applies
    research_archive --> artifact_meta : appends transition and set events
    research_index --> artifact_meta : queries SQLite projections
```

### Triage classification and preview-to-apply flow

For each hot research document (`todo`, `active`, or legacy `intake`), `suggest_triage` branches as follows before `run_promote` either previews or confirms via `--apply`:

```mermaid
flowchart TD
    S["Scan hot research doc e"] --> E{"Has executed citer OR executed consumed-by?"}
    E -->|Yes| R["Propose status=reference; merge consumed-by with executed citers; set outcome=adopted unless non-none-yet"]
    E -->|No| C{"Has any citation or non-empty consumed-by?"}
    C -->|Yes| K["Skip (active work cited by draft, pending, open, or non-record)"]
    C -->|No| D{"In run set OR set aged >= 14d OR outcome == rejected?"}
    D -->|Yes| A["Propose status=archive; set outcome=rejected unless rejected/informational; consumed-by=[]"]
    D -->|No| K2["Skip (recent untriaged doc)"]
    R --> P{"--apply passed?"}
    A --> P
    P -->|No| PR["Preview status, outcome, consumed-by, and destination; write nothing"]
    P -->|Yes| V["Pre-validate all Move paths, outcomes, and consumed-by tokens"]
    V --> W["Commit transition + set events via artifact_meta.append and move companions"]
```

### 1. `agent_workflows/artifact_meta.py` and `agent_workflows/research_index.py` (E-01)

1. **`artifact_meta.query_research_citers`**: Mirror `query_research_citations` (`_open_for_read`, `_maybe_check_freshness`, `_SQLITE_IN_CHUNK_SIZE` chunking) and select `DISTINCT rc.target_id6, a.id6` with `a.valid = 1 AND a.id6 IS NOT NULL AND a.id6 != '' AND COALESCE(a.id_derived, 0) = 0` and the identical executed-artifact `WHERE` clause. Collect into `Dict[str, List[str]]` with sorted unique citer IDs per target.
2. **`research_index.cited_by_executed_map`**: On metadata-v2 repositories (`(records_root / "meta").is_dir()`), call `artifact_meta.query_research_citers`. On legacy fixtures without `meta/`, scan `_EXEC_SCAN_ROOTS` excluding `research_root`, reuse `_plan_is_executed`, `_spec_is_implemented`, and `_backlog_is_done`, derive the citer's non-derived `id6` (skipping files without a valid artifact ID), collect `R.iter_id6_citations(text)` filtered by `candidate_ids` if given, and return sorted unique citer IDs per target.
3. **`research_index.executed_consumer_ids`**: Return the set of non-derived `ipd`, `spec`, and `backlog` IDs that are executed (`executed` plan, `implemented` spec, `done` backlog), optionally restricted to `candidate_ids`. On metadata-v2 repositories, query `artifact_meta.query` per type inside `scan_once()` and `ephemeral_if_uninitialized()`. On legacy fixtures without `meta/`, reuse `_EXEC_SCAN_ROOTS` and the same executed predicates.

### 2. `agent_workflows/research_archive.py` (E-02, E-03)

1. **Extend `Move`**: Add `new_outcome: Optional[str] = None` and `new_consumed_by: Optional[Tuple[str, ...]] = None`.
2. **Pre-validation and atomic write in `apply_moves`**:
   - Pre-validate `m.new_outcome` against `R.OUTCOMES` and each `m.new_consumed_by` token via `attention_contract.refuse_unsafe_descriptive` (plus non-empty string check) before any `artifact_meta.append` call, raising `RuntimeError` on violation.
   - Construct `events = [transition_event]` and append `{"op": "set", "fields": set_fields}` only when `set_fields` is non-empty. Pass `events` to the existing `artifact_meta.append` call.
3. **Classification in `suggest_triage`**:
   - Accept keyword-only `older_than_days: float = 14.0` and `today: Optional[date] = None`.
   - Use `plan_transition_for_path(research_root, research_root / e.path, new_status)` and `mv._replace(new_outcome=..., new_consumed_by=...)`.
   - Apply the three-branch rule shown in the flowchart above: executed-cited or executed-consumed -> `reference` with merged `consumed-by` and preserved/adopted `outcome`; uncited and (in `run_sets` or in an aged cohesive set or `outcome == "rejected"`) -> `archive` with preserved/rejected `outcome` and empty `consumed-by`; otherwise skip.
4. **Preview and apply rendering in `run_promote`**:
   - Format `outcome` and `consumed-by` on human preview and confirmation lines.
   - Emit `"outcome"` and `"consumed_by"` in `data["moves"]` for both preview and apply in `--json` / `--agent` modes.

### 3. `agent_workflows/cli.py` (E-03)

- Update the `--suggest` help string on `p_research_promote` in `agent_workflows/cli.py::_build_parser_impl` to describe `outcome` and `consumed-by` back-fill and uncited dead-end archive classification.

### 4. `tests/test_research_index.py` and `tests/test_research_archive.py` (E-04)

- Add deterministic, isolated behavioral tests covering `cited_by_executed_map`, `executed_consumer_ids`, all AC-5 triage classification branches, preview non-mutation, `--apply` persistence and `check_drift` cleanliness, idempotency, and `apply_moves` pre-validation.

## Deferred / out of scope (with reason)

- **Running `aw research promote --suggest --apply` on the live `.aw/records/research/` corpus**: Deliberately out of scope for autonomous execution. Spec `10naf-vim64` Section 4 and H2 require human review and confirmation before mutating the repository's research shelf (especially because 13 hot documents are listed in `62pin-xan53`'s pasted `INDEX.md` evidence and should be reviewed by the maintainer during preview).
  - Carrier-Declined: human-confirmed operational pass per spec `10naf-vim64` Section 4 (H2), not unbuilt code.
- **Transitioning spec `10naf-vim64` from `approved` to `implemented`**: `aw specs set implemented 10naf-vim64 --evidence <path>` requires a resolvable existing `.aw/records/plans/executed/` path, which does not exist until after this plan finalizes into `executed/`. Transitioning `10naf-vim64` happens immediately after this plan executes and lands in `executed/`, citing the executed plan path.
  - Carrier-Declined: post-finalization spec transition blocked by circular evidence path during execution; perform after this plan moves to `executed/`.
- **Filtering passing mentions inside already-executed plans (such as `62pin-xan53`'s pasted `INDEX.md` block) via prose heuristics**: Deliberately out of scope. Backlog item `26yij-fig15` specifies restricting `consumed-by` to executed citers when passing mentions exist; parsing arbitrary Markdown prose to guess semantic adoption would be brittle, and human preview before `--apply` (plus `aw research set-outcome`) handles per-document overrides.
  - Carrier-Declined: deliberate simplicity boundary per `26yij-fig15`; preview-and-override covers edge cases.

## Scope check

- Over-scope: none. Every file in `Scope-Paths` directly implements or tests one deliverable of `26yij-fig15` and spec `10naf-vim64` AC-5.
- Under-scope: none. Every requirement in `26yij-fig15` (citation-quality check, executed-citer `consumed-by` back-fill, `outcome` back-fill, `--suggest` preview display, uncited dead-end archive proposals outside run sets, and AC-5 behavioral tests) is covered by `E-01` through `E-04` with 1:1 `V-01` through `V-04` verification items.

## Required tests / validation

1. Targeted test suites: `python3 -m pytest tests/test_research_index.py tests/test_research_archive.py` must pass with zero failures.
2. Read-only live-repo preview verification: `aw research promote --suggest` and `aw research promote --suggest --json` run read-only in this repository, confirming `outcome` and `consumed-by` appear in preview output, `62kuv-wej72` (draft-only cited) is excluded, `32vev-nob11` (executed `consumed-by`) is proposed as `reference`, aged uncited dead ends outside run sets are proposed as `archive`, and `git status --short` shows zero unintended file mutations.
3. Full test suite: `python3 -m pytest` (bare, per `GEMINI.md`: no `-n0`, no extra `-q`, no `-p no:randomly`) must pass completely.

## Spec / documentation sync

- Satisfies the final unimplemented requirement of `.aw/records/specs/approved/20260824-reliablif-01-10naf-vim64-research-lifecycle-reliability.spec.md` (Section 5, AC-5). Once this plan finalizes into `.aw/records/plans/executed/`, transition `10naf-vim64` through `implementing` to `implemented` citing the executed plan path via `--evidence`.
- Updates CLI help text on `aw research promote --suggest` in `agent_workflows/cli.py`. No `README.md` change is required because `README.md` does not document `aw research promote --suggest` flags.

## Open questions

### OQ-01: Should `consumed-by` back-fill include all citations from `_collect_all_citations` or restrict to executed citers?

- Blocking: no
- Status: resolved
- Owner: author
- Resolution or deferral rationale: RESOLVED from live repository evidence (Finding F-02). Scanning all 42 hot documents showed non-executed citations (`draft` spec `44hej-nac64`, `implementing` spec `62zek-fof27`, `open` backlog `41gun-meg27`) and confirmed that `_collect_all_citations` also scans non-record files (`README.md`, walkthroughs) that have no valid consumer ID and would trigger `dangling-consumed-by`. Per `26yij-fig15` ("if many are mentions, restrict consumed-by to executed citers"), `consumed-by` back-fill and `reference` promotion restrict to executed citers (`executed` plans, `implemented` specs, `done` backlog items), while `_collect_all_citations` serves only as an uncited guard preventing false archival.

### OQ-02: What criterion identifies an uncited dead end outside a run set without archiving newly created hot research?

- Blocking: no
- Status: resolved
- Owner: author
- Resolution or deferral rationale: RESOLVED by reusing the repository's existing archival criterion (`research_archive.sweep_candidates`: `older_than_days=14.0` with set cohesion via `_age_days`, plus explicit `outcome == "rejected"`). On the live corpus (Finding F-03), this cleanly proposes all 9 aged uncited hot documents (29 to 54 days old) for `archive` while leaving recent untriaged hot documents and draft-cited documents untouched.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition; distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: pasted `python3 -m pytest tests/test_research_index.py` output showing passing tests for `cited_by_executed_map` (metadata-v2 and legacy pre-cutover fixtures, executed plans/implemented specs/done backlog included, pending/draft/open/`README.md` excluded) and `executed_consumer_ids`, plus a pasted `python3 -c` invocation against the current repository showing `research_index.cited_by_executed_map` returns executed citer lists for hot research documents and excludes draft-only `62kuv-wej72`.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: pasted `python3 -m pytest tests/test_research_archive.py` output showing passing tests for `suggest_triage` and `apply_moves` covering: executed-citer `consumed-by` back-fill, `outcome` back-fill and preservation of non-`none-yet` outcomes, existing `consumed-by` merge and executed-consumer promotion, uncited dead-end archive proposals both inside and outside run sets (with 14-day threshold, set cohesion, and `outcome="rejected"`), protection of recent and draft-cited documents, atomic log+move persistence passing `research_index.check_drift` cleanly, idempotency, and `apply_moves` pre-validation refusal on invalid `new_outcome` / unsafe `new_consumed_by`.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: pasted output of read-only `aw research promote --suggest`, `aw research promote --suggest --json` (excerpt showing `outcome` and `consumed_by` keys on both `reference` and `archive` entries), and `aw research promote --help` showing the updated `--suggest` help string, plus `git status --short` confirming zero working-tree mutations from preview runs, and passing `tests/test_research_archive.py` tests asserting human and `--json`/`--agent` preview and apply outputs.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: pasted output of bare `python3 -m pytest` (no `-n0`, no extra `-q`, no `-p no:randomly`) showing the full repository test suite passing after all E-01 through E-04 changes, including the new `tests/test_research_index.py` and `tests/test_research_archive.py` AC-5 behavioral tests.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: single cohesive concern (complete spec `10naf-vim64` AC-5 triage back-fill and uncited dead-end classification) across 4 E-items and 6 Scope-Paths.

### Execution contract

1. Open questions RESOLVED: OQ-01 and OQ-02 resolved from repository evidence; zero blocking open questions remain.
2. Scope fence: modify only the six declared `Scope-Paths` (`agent_workflows/artifact_meta.py`, `agent_workflows/research_index.py`, `agent_workflows/research_archive.py`, `agent_workflows/cli.py`, `tests/test_research_archive.py`, `tests/test_research_index.py`). Do not run `aw research promote --suggest --apply` against the live `.aw/records/research/` corpus during execution, and do not modify spec `10naf-vim64` or backlog item `26yij-fig15` during execution.
3. Honesty rule: paste actual command and pytest runner output into every `V-*` Observed evidence field before marking it pass.
4. Commit through `aw commit 47vik-tuy16 -- <paths>` limited strictly to changed files in scope; never push.
5. Lifecycle transition: after every `E-*` is performed and every `V-*` passes with pasted evidence, finalize `47vik-tuy16` to `executed/` through `aw ipd finalize`.
