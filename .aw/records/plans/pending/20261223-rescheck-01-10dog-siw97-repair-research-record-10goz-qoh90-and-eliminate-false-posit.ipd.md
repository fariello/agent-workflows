---
id: 10dog-siw97
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/10dog-siw97.jsonl; use `aw show 10dog-siw97`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Repair research record 10goz-qoh90 and eliminate false-positive research citation drift

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Restore a clean exit code (`0`) on `aw research index --check` and `aw check research --all` by repairing the single `error`-severity finding in the repository (malformed filename on research record `10goz-qoh90`) through `aw research mv`, and eliminate the two real false-positive classes in `dangling-citation` (`example-ids` fenced blocks per specification `37jip-mej96` `OQ-17`, and `.aw/records/roadmaps/...roadmap.md` paths misclassified as research citations). This unblocks plans validating against `aw research index --check` without editing immutable historical records or weakening existing `info`-severity drift rules, graduating open backlog item `54hih-zom95`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Enable owner-verb repair of log-backed `name-invalid` research records

- [x] E-01 Update `agent_workflows/research_archive.py` and `agent_workflows/research_refs.py` so `aw research mv` can repair a log-backed `name-invalid` research record inside `research_root` without rewriting historical diagnostic quotes of its malformed filename.
  1. In `agent_workflows/research_archive.py::_resolve_research_for_mutation` and `agent_workflows/research_archive.py::_resolve_one_research`, add a keyword-only parameter `allow_name_invalid: bool = False`.
     - Keep `allow_name_invalid=False` for all callers except `research_refs.plan_mv` (`archive`, `promote`, and `set-assign` keep strict `parse_name` confinement).
     - When `allow_name_invalid=True` and `R.parse_name(p.name)` returns `None`, retain `p` only if `p` lies inside `research_root`, `artifact_meta` returns a log-backed state for `p` with `type == "research"` and valid non-empty `id6`, `set`, `research_kind`, and integer `order` (`order is not None`, not a boolean, `0 <= int(order) <= 999`), AND the log-backed state's stored `path` resolves to `p.resolve()` via `artifact_meta.source_path` (so a stray or forged duplicate copy carrying another record's front-matter `id:` is refused). Continue dropping non-research files such as `README.md`, unindexed templates, and files outside `research_root`.
  2. In `agent_workflows/research_refs.py::_find_by_id6`, pass through an optional keyword-only `allow_name_invalid: bool = False` to `research_archive._resolve_one_research`.
  3. In `agent_workflows/research_refs.py::plan_mv`, resolve `src` with `allow_name_invalid=True`. When `R.parse_name(src.name)` returns `None`, reconstruct the base `ResearchName` from the record's log-backed `artifact_meta` state and filename prefix:
     - Read `id6`, `set_id` (`fields["set"]`), zero-padded `order` (`f"{int(order_val):02d}"`, checking `order_val is not None` and `not isinstance(order_val, bool)` with `0 <= int(order_val) <= 999` so Order `00` prompts are accepted), `kind` (`fields["research_kind"]`), optional `model` (`fields.get("model")`), and optional `ace` (`fields.get("ace")`) from the log-backed state. Refuse with an error if any required field (`id6`, `set`, `order`, `research_kind`) is missing or invalid.
     - Derive `date` from a leading `YYYYMMDD-` filename prefix when present, otherwise from `created_day` (stripping hyphens). Unless an explicit `--date` override is passed, validate the derived `date` as an 8-digit calendar date via `_rcmd._refuse_unsafe_date("aw rename research", derived_date)` and refuse if missing or invalid.
     - Derive `slug` from the filename text immediately following `{date}-{set_id}-{order}-{id6}-` up to the first `.` character (normalized with `R.kebab`), falling back to `R.kebab(fields.get("title", ""))`. Refuse if `slug` is empty.
     - Apply any explicit Command-Line Interface (CLI) overrides (`--slug`, `--kind`, `--model`, `--ace`, `--set`, `--order`, `--date`), validate through `R.format_name` and `R.parse_name`, and return the `RenamePlan`.
  4. In `agent_workflows/research_refs.py::_apply_renames`, exclude any `RenamePlan` whose `old_path.name` fails `R.parse_name` from the `renames` map passed to `plan_reference_rewrites_with_warnings`. Append an informational note to `warnings` stating that reference rewrites were skipped for the malformed source filename because it is not a valid research citation and occurrences in historical records are diagnostic quotes.
  - Depends on: none
  - Expected outcome: `aw research mv <id6> ...` can preview and repair a log-backed `name-invalid` research record inside `.aw/records/research/` via `artifact_meta.append` (`rename` + `set` events and tracked `git mv`) without rewriting historical quotes in executed plans or reviews, while continuing to refuse `README.md`, unindexed files, and non-`mv` verbs on malformed names.
  - Execution state: performed

### Task group 2: Eliminate false-positive `dangling-citation` findings

- [x] E-02 Update `agent_workflows/artifact_core.py::find_dangling_citations_counted` to skip `example-ids` fenced code blocks (`37jip-mej96` `OQ-17`), and update `agent_workflows/research_contract.py::iter_id6_citations` to exclude non-research record paths such as `roadmaps/...roadmap.md`.
  1. In `agent_workflows/artifact_core.py::find_dangling_citations_counted`, track all Markdown fenced code blocks per CommonMark Section 4.5 (0 to 3 leading spaces followed by at least 3 backticks `` ``` `` or tildes `~~~`; for a backtick opening fence, reject any line whose info string contains another backtick `` ` `` so inline code spans like ```` ```example-ids` ```` never open an unclosed fence; track the active fence character, opening length, and skip flag so inner fences inside another fence do not toggle state; close only on a line with 0 to 3 leading spaces followed by at least the opening length of the same fence character and optional trailing whitespace) while iterating `text.splitlines()` with 1-based line numbers:
     - When an opening fence's info string has first whitespace-delimited token `example-ids` (case-insensitive), skip calling `cite_matcher(line)` for lines inside that block while still incrementing line numbers so every subsequent finding reports its exact 1-based line number.
     - Keep scanning ordinary fenced blocks (for example ```` ```text ```` or bare ```` ``` ````) unchanged so existing tests such as `tests/test_research_index.py::CheckDriftTests.test_example_id6_dang01_is_not_flagged_as_dangling_citation` remain intact.
  2. In `agent_workflows/research_contract.py::iter_id6_citations`, iterate matches with `_CITE_FILENAME_TOKEN_RE.finditer(text)` instead of `findall`:
     - Extract the contiguous path prefix immediately preceding each match by scanning backward from `m.start()` until whitespace or a delimiter (such as `` ` ``, `(`, `)`, `"`, `'`, `[`, `]`, `<`, `>`, `,`, `;`), normalizing `\` to `/`.
     - If the match is preceded by `/` and any directory segment in that contiguous path prefix names a non-research record tree (`roadmaps`, `plans`, `specs`, `backlog`, `prompts`, `reviews`, `releases`, `walkthroughs`, or a plan/spec/backlog disposition bucket such as `pending`, `executed`, `superseded`, `not-executed`, `reusable`, `open`, `done`, `graduated`, `draft`, `to-review`, `reviewed`, `approved`, `implementing`, `implemented`), skip that match instead of parsing it as a research filename (covering both direct paths like `roadmaps/...roadmap.md` and monthly-sharded paths like `roadmaps/202607/...roadmap.md`).
     - Continue matching bare research filenames (no `/` prefix), `research/...` paths, and research shard paths (`reference/YYYYMM/...`, `archive/YYYYMM/...`).
  - Depends on: none
  - Expected outcome: `find_dangling_citations_counted` reports zero dangling citations from `example-ids` fenced blocks (removing all 12 findings in live specification `37jip-mej96` with accurate line numbers outside fences), and `iter_id6_citations` stops misclassifying `.aw/records/roadmaps/...roadmap.md` paths (removing the `12fun-yit98` and roadmap fixture false positives).
  - Execution state: performed

### Task group 3: Repair research record `10goz-qoh90`

- [x] E-03 Repair research record `10goz-qoh90` using `aw research mv` so it adopts its valid Decision D177 two-facet filename and records `ace: agy` in `.aw/records/meta/10goz-qoh90.jsonl`.
  1. Run dry-run preview:
     `aw research mv 10goz-qoh90 --ace agy --model gemini38flashhigh`
     Confirm the preview plans renaming `.aw/records/research/20261024-specflow-17-10goz-qoh90-spec-synthesis-section-comparison.agy.gemini-3.8-flash-high.assessment.md` to `20261024-specflow-17-10goz-qoh90-spec-synthesis-section-comparison.agy.gemini38flashhigh.assessment.md`, plans setting metadata `ace`, and plans zero reference rewrites in `.aw/records/plans/executed/` or `.aw/records/reviews/`.
  2. Apply the rename through the owner verb (do not edit `.aw/records/meta/10goz-qoh90.jsonl` by hand):
     `aw research mv 10goz-qoh90 --ace agy --model gemini38flashhigh --apply --no-commit`
  3. Rebuild the local cache with `aw index rebuild` and confirm via `aw show 10goz-qoh90 --history`, `aw check meta`, `aw check research --all`, and `aw research index --check` that `10goz-qoh90` parses cleanly, carries `ace=agy` and `model=gemini38flashhigh`, and that `aw research index --check` and `aw check research --all` both exit `0` with `0` errors and `0` warnings.
  - Depends on: E-01, E-02
  - Expected outcome: `10goz-qoh90` lives at `.aw/records/research/20261024-specflow-17-10goz-qoh90-spec-synthesis-section-comparison.agy.gemini38flashhigh.assessment.md`, `.aw/records/meta/10goz-qoh90.jsonl` records the `rename` and `set` (`ace=agy`) events, zero historical executed plans or reviews are modified, and both `aw research index --check` and `aw check research --all` exit `0`.
  - Execution state: performed

### Task group 4: Add behavioral tests, validate, and commit

- [x] E-04 Add behavioral tests in `tests/test_research_archive.py` and `tests/test_research_index.py` covering every behavior added in `E-01` and `E-02` (assert observable outputs, exit codes, and side effects only; do not inspect source code with `inspect`, `ast`, regex, or line counting).
  1. In `tests/test_research_archive.py`, add tests covering:
     - Previewing and applying `aw research mv <id6> --ace agy --model gemini38flashhigh --apply --no-commit` on a temporary repository containing a log-backed `name-invalid` research record (for example `.agy.gemini-3.8-flash-high.assessment.md` whose metadata log has `id`, `set`, `order`, `model`, and `research_kind`) plus an executed plan quoting the old malformed name: assert exit code `0`, tracked rename to `.agy.gemini38flashhigh.assessment.md`, appended `rename` and `set` (`ace=agy`) events in `.aw/records/meta/<id6>.jsonl`, zero edits to the executed plan quote, and clean `research_index.check_drift` exit code `0`.
     - Refusal when `aw research mv` targets a non-research file (`README.md`), an unindexed malformed file under `.aw/records/research/` lacking valid research metadata, or a duplicate file whose front matter borrows an existing record's `id:` while the log's stored `path` points elsewhere; plus refusal when `aw research archive` or `aw research promote` targets a `name-invalid` record (`allow_name_invalid=False`).
  2. In `tests/test_research_index.py` (keeping all new tests fast in-process unit tests without git subprocesses, since the file carries module-level `pytestmark = pytest.mark.core`), add tests covering:
     - `artifact_core.find_dangling_citations_counted` and `research_index.check_drift` skip citations inside ```` ```example-ids ```` and `~~~example-ids` fenced blocks while still flagging citations inside ordinary fenced blocks (such as ```` ```text ````), after an inline prose code span like ```` ```example-ids` ````, and outside fences with accurate 1-based line numbers.
     - `research_contract.iter_id6_citations` skips `.aw/records/roadmaps/20260712-demo-01-<id6>-plan.roadmap.md` and sharded `.aw/records/roadmaps/202607/20260712-demo-01-<id6>-plan.roadmap.md` (and other non-research record tree paths, using a valid synthetic 6-character or 10-character ID in the test fixture) while continuing to extract bare `20260712-demo-01-<id6>-plan.roadmap.md` and `.aw/records/research/20260712-demo-01-<id6>-plan.roadmap.md` citations.
  - Depends on: E-01, E-02
  - Expected outcome: All new and existing tests in `tests/test_research_archive.py` and `tests/test_research_index.py` pass with zero failures or skips.
  - Execution state: performed

- [x] E-05 Run targeted tests, core-tier pytest correctness gate, static typing, and repository health checks, then commit modified declared scope paths through `aw commit 10dog-siw97`.
  1. Run targeted suites:
     `python3 -m pytest tests/test_research_index.py tests/test_research_archive.py tests/test_drift_rule_registration.py tests/test_index_aliases.py tests/test_artifact_id_checks_and_lint.py tests/test_research_date_containment.py`
  2. Run the core test suite correctness gate `AW_CORE_BUDGET_ENFORCE=0 python3 -m pytest` (without `-n0`, extra `-q`, or `-p no:randomly`; per `CONTRIBUTING.md` "load-immune cached correctness gate", budget enforcement is disabled here because this plan does not depend on Set `core-tier` / backlog `15gez-jaw54`).
  3. Run `python3 -m mypy agent_workflows`, `aw check meta`, `aw check all`, `aw check research`, `aw check research --all`, `aw research index --check`, `aw check citations .aw/records/plans/pending/20261223-rescheck-01-10dog-siw97-repair-research-record-10goz-qoh90-and-eliminate-false-posit.ipd.md`, and `aw sanitize --agent`.
  4. Verify `git diff --cached --name-only` contains zero unrelated staged paths, then commit only this plan's modified declared scope paths through `aw commit 10dog-siw97 -- <modified scope paths>`.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: All targeted suites, `AW_CORE_BUDGET_ENFORCE=0 python3 -m pytest`, `mypy`, `aw check meta`, `aw check all`, `aw check research`, `aw check research --all`, `aw research index --check`, `aw check citations` on this plan, and `aw sanitize --agent` exit `0`, and only declared scope paths are committed cleanly.
  - Execution state: performed

## Project conventions discovered (Step 0)

- **Why `aw research index --check` exits `1` today:** `agent_workflows/meta_cli.py::_index_alias_check` delegates to `agent_workflows/research_index.py::check_drift` and computes exit status via `agent_workflows/artifact_core.py::drift_exit_code`, which returns `1` only when at least one finding has `severity != "info"`.
- **Severity registration already settled four of the five classes at `info`:** `agent_workflows/check_engine.py` (`RULE_REGISTRY`, shipped by Set `sevreg` Order 01 plan `95xec-tik61` and Set `modelvocab` Order 01 plan `59gar-sov59`, pinned by `tests/test_drift_rule_registration.py` and `tests/test_model_vocab.py`) already registers `dangling-citation`, `stale-state-to-promote`, `adopted-without-consumer`, and `unrecognized-model` at `info` severity, and `agent_workflows/research_index.py::check_drift` stamps them via `check_engine.enrich_drift`.
- **Single blocking error (`name-invalid` on `10goz-qoh90`):** Measured against live repository state on 2026-12-23, `aw research index --check --json` emits 512 diagnostics: 1 `error` (`name-invalid` on `.aw/records/research/20261024-specflow-17-10goz-qoh90-spec-synthesis-section-comparison.agy.gemini-3.8-flash-high.assessment.md`), 436 `info` `dangling-citation`, 37 `info` `stale-state-to-promote` (36 when backlog `54hih-zom95` was filed), 34 `info` `adopted-without-consumer`, 3 `info` `unrecognized-model`, and 1 `info` `index-alias`. `10goz-qoh90` is the sole finding causing exit code `1` on both `aw research index --check` and `aw check research --all`.
- **Decision D177 and `10goz-qoh90` provenance:** `.aw/records/meta/10goz-qoh90.jsonl` already records `id: "10goz-qoh90"`, `set: "specflow"`, `order: 17`, `model: "gemini38flashhigh"` (recognized in `agent_workflows/data/research-models.toml`), and `research_kind: "assessment"`, and Section 1 ("Identity and independence") of `10goz-qoh90` records Agent Coding Environment (ACE) `agy` and model `gemini38flashhigh`. After Decision D177 (`58xac-woj13`), `research_contract.parse_name("20261024-specflow-17-10goz-qoh90-spec-synthesis-section-comparison.agy.gemini38flashhigh.assessment.md")` parses cleanly with `ace="agy"` and `model="gemini38flashhigh"`.
- **`aw research mv` confinement gap and historical-quote hazard:** `selectors.resolve(repo, "research", "10goz-qoh90")` finds `10goz-qoh90`, but `agent_workflows/research_archive.py::_resolve_research_for_mutation` drops every path where `research_contract.parse_name` fails and `agent_workflows/research_refs.py::plan_mv` also requires `parse_name` to succeed. Additionally, `research_refs.plan_reference_rewrites_with_warnings` matches diagnostic quotes of the old malformed filename inside executed plan `58xac-woj13` and review `58xac-woj13`, which must not be rewritten (`AGENTS.md` and `.aw/system/workflows/technical-writing/technical-writing.md` Rule 3).
- **`dangling-citation` breakdown:** Of the 436 `dangling-citation` findings, 424 reside in terminal records (347 in `.aw/records/plans/executed/`, 62 in `.aw/records/specs/superseded/`, 12 in `.aw/records/backlog/done/`, 3 in `.aw/records/plans/superseded/`), 12 reside in live specification `37jip-mej96` Sections `6.7.5` and `6.7.6` inside ```` ```example-ids ```` fenced blocks explicitly called out by `37jip-mej96` `OQ-17`, and 0 reside in pending plans, open backlog items, or `docs/`. In addition, 24 matches are `.aw/records/roadmaps/...roadmap.md` paths (17 on `12fun-yit98` and 7 on roadmap fixtures) misclassified as research filenames because `roadmap` is also in `research_contract.KINDS`.
- **Pinned test contracts:** `tests/test_research_index.py::CheckDriftTests.test_example_id6_dang01_is_not_flagged_as_dangling_citation` pins that `research_index.check_drift` continues scanning `.aw/records/plans/executed/` for non-allowlisted citations, and `tests/test_artifact_id_checks_and_lint.py::TestResearchContractDualFormatIds.test_iter_id6_citations_extracts_id10_and_legacy_filters_examples_and_extended` pins that `tests/test_artifact_id_checks_and_lint.py::ID10_PRIMARY` is returned by `research_contract.iter_id6_citations` (not added to `EXAMPLE_ID6S`).
- **Behavioral test rule (`GEMINI.md` Rule 6):** Tests must assert observable outputs, exit codes, and side effects rather than inspecting Python source files with `inspect`, `ast`, regex, or line counting.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | High | Low | Repository Hygiene / Gate | Research record `10goz-qoh90` has a dotted model segment (`.agy.gemini-3.8-flash-high.assessment.md`, 5 dotted segments) triggering the sole `error`-severity `name-invalid` finding that causes `aw research index --check` and `aw check research --all` to exit `1`. |
| F-02 | Medium | Low | CLI / Tooling | `agent_workflows/research_archive.py::_resolve_research_for_mutation` and `agent_workflows/research_refs.py::plan_mv` refuse log-backed `name-invalid` research records, leaving no owner-verb path to repair `10goz-qoh90`, while `research_refs._apply_renames` would otherwise rewrite historical diagnostic quotes of malformed filenames in executed plans and reviews. |
| F-03 | Medium | Low | Spec / Citation Checker | `agent_workflows/artifact_core.py::find_dangling_citations_counted` scans inside ```` ```example-ids ```` fenced blocks, causing all 12 live-corpus `dangling-citation` findings on specification `37jip-mej96` (`OQ-17`). |
| F-04 | Medium | Low | Citation Checker | `agent_workflows/research_contract.py::iter_id6_citations` matches `.aw/records/roadmaps/...roadmap.md` tokens as research citations because it ignores directory prefixes before `_CITE_FILENAME_TOKEN_RE`, producing 24 false positives including 17 on real roadmap `12fun-yit98`. |
| F-05 | Low | Low | Corpus Policy | The remaining 400+ historical terminal-record `dangling-citation`, 37 `stale-state-to-promote`, 34 `adopted-without-consumer`, and 3 `unrecognized-model` findings are already `info` severity (non-blocking for `aw research index --check`), governed by prior shipped rulings (`95xec-tik61`, `59gar-sov59`, `AGENTS.md`, and `agent_workflows/data/research-models.toml`). |

## Proposed changes (ordered, validatable)

### Component and record relationships

```mermaid
erDiagram
    RESEARCH_ARCHIVE_PY ||--|| RESEARCH_REFS_PY : "resolves targets for plan_mv"
    RESEARCH_REFS_PY ||--|| RECORD_10GOZ_QOH90 : "renames via git mv"
    RESEARCH_REFS_PY ||--|| META_10GOZ_QOH90 : "appends rename and ace events"
    ARTIFACT_CORE_PY ||--|| RESEARCH_CONTRACT_PY : "calls iter_id6_citations"
    RESEARCH_ARCHIVE_PY ||--o{ TEST_RESEARCH_ARCHIVE_PY : "verified by"
    ARTIFACT_CORE_PY ||--o{ TEST_RESEARCH_INDEX_PY : "verified by"
    RESEARCH_CONTRACT_PY ||--o{ TEST_RESEARCH_INDEX_PY : "verified by"
```

### Research drift evaluation and `name-invalid` repair flow

```mermaid
flowchart TD
    Start["aw research index --check or aw check research --all"] --> Scan["research_index.check_drift"]
    Scan --> NameCheck{"10goz-qoh90 name valid and ace synced?"}
    NameCheck -->|Before E-01 and E-03: No| Err["Emit error name-invalid -> exit 1"]
    NameCheck -->|After E-01 and E-03: Yes| CiteScan["artifact_core.find_dangling_citations_counted"]
    CiteScan --> Fence{"Inside example-ids fence?"}
    Fence -->|Yes| SkipFence["Skip line and preserve line numbers"]
    Fence -->|No| Match["research_contract.iter_id6_citations"]
    Match --> Prefix{"Preceded by non-research tree (roadmaps/, plans/, etc.)?"}
    Prefix -->|Yes| SkipPath["Skip non-research filename token"]
    Prefix -->|No| CheckID{"ID in research tree or EXAMPLE_ID6S?"}
    CheckID -->|No| InfoDiag["Emit info dangling-citation (non-blocking)"]
    CheckID -->|Yes| CleanCite["No finding"]
    InfoDiag --> ExitGate["artifact_core.drift_exit_code: 0 errors, 0 warnings -> exit 0"]
    CleanCite --> ExitGate
    SkipFence --> ExitGate
    SkipPath --> ExitGate
```

1. **Owner-verb repair for log-backed `name-invalid` research records (`E-01`, Remediation Risk: Low):** Add opt-in `allow_name_invalid=True` resolution (gated on valid log-backed `artifact_meta` research state inside `research_root`) in `agent_workflows/research_archive.py` and `agent_workflows/research_refs.py`, reconstruct base `ResearchName` fields in `plan_mv` when `parse_name` fails, and skip reference rewrites in `_apply_renames` for malformed source filenames.
2. **False-positive citation exclusions (`E-02`, Remediation Risk: Low):** Skip `example-ids` fenced code blocks in `agent_workflows/artifact_core.py::find_dangling_citations_counted` while preserving 1-based line numbers, and skip filename tokens preceded by non-research record directories in `agent_workflows/research_contract.py::iter_id6_citations`.
3. **Repair `10goz-qoh90` (`E-03`, Remediation Risk: Low):** Run `aw research mv 10goz-qoh90 --ace agy --model gemini38flashhigh --apply --no-commit` so `10goz-qoh90` moves to its conformant Decision D177 filename with `ace: agy` recorded in `.aw/records/meta/10goz-qoh90.jsonl` and `aw research index --check` exits `0`.
4. **Behavioral test coverage (`E-04`, Remediation Risk: Low):** Add unit and integration tests in `tests/test_research_archive.py` and `tests/test_research_index.py` covering log-backed `name-invalid` repair, refusal of non-research and unindexed files, `example-ids` fence skipping, line-number preservation, and non-research directory prefix exclusion.
5. **Full validation and commit (`E-05`, Remediation Risk: Low):** Run targeted suites, `AW_CORE_BUDGET_ENFORCE=0 python3 -m pytest`, `mypy`, `aw check meta`, `aw check all`, `aw check research`, `aw check research --all`, `aw research index --check`, `aw check citations` on this plan, and `aw sanitize --agent`, then commit declared scope paths through `aw commit 10dog-siw97`.

## Deferred / out of scope (with reason)

- Scrubbing ~400 historical `dangling-citation` findings in terminal artifacts (`.aw/records/plans/executed/`, `.aw/records/plans/superseded/`, `.aw/records/specs/superseded/`, `.aw/records/backlog/done/`): terminal records are immutable historical evidence (`AGENTS.md`, `.aw/system/workflows/technical-writing/technical-writing.md` Rule 3), `dangling-citation` is already `info` severity (`95xec-tik61`) and does not block `aw research index --check`, and `tests/test_research_index.py::CheckDriftTests.test_example_id6_dang01_is_not_flagged_as_dangling_citation` pins that `check_drift` continues inspecting `plans/executed/`.
  - Carrier-Declined: Already non-blocking at info severity per sevreg 95xec-tik61; editing terminal executed/superseded/done records is prohibited and excluding executed plans from check_drift would violate pinned test contracts.
- Retrofitting `consumed-by` onto the 34 historical `adopted-without-consumer` records in `archive/202606..07/` and `reference/202607..08/`: already explicitly ruled in `agent_workflows/check_engine.py` (`sevreg` `95xec-tik61`) as pre-convention historical `info` records that will not be retrofitted.
  - Carrier-Declined: Explicitly settled at info severity by sevreg 95xec-tik61 without retrofitting pre-convention historical archive and reference records.
- Bulk-promoting the 37 `stale-state-to-promote` hot-root research documents: already `info` severity (`95xec-tik61`) housekeeping nudges that do not fail `aw research index --check`; promoting individual records into `reference/` versus `archive/` is per-record routine housekeeping outside unblocking the exit-1 gate.
  - Carrier-Declined: Already non-blocking info-severity housekeeping nudges per sevreg 95xec-tik61; individual record promotion belongs to routine set closeout rather than gate repair.
- Blessing or normalizing the 3 `unrecognized-model` tokens (`claude-opus-5-5` on `57kuj-dop47`, `gpt61med` on `80gep-xeq73`, `gemini4argonmed` on `35rut-buz51`): already `info` severity (`59gar-sov59`), and `agent_workflows/data/research-models.toml` forbids collapsing unverified model tokens onto different model/effort spellings without provenance confirmation.
  - Carrier-Declined: Already non-blocking at info severity per modelvocab 59gar-sov59; collapsing unverified model tokens without author confirmation violates research-models.toml provenance policy.
- Changing standalone `aw research check-refs` (`agent_workflows/research_refs.py::run_check_refs`) exit-code policy for historical terminal records: backlog `54hih-zom95` targets `aw research index --check`; `E-02` eliminates all live-corpus and `roadmaps/` false positives for `aw research check-refs` too, while keeping its standalone `error`-exit contract on remaining historical fixtures unchanged.
  - Carrier-Declined: Outside backlog 54hih-zom95 scope (which targets aw research index --check); changing standalone research check-refs exit semantics is a separate CLI contract change.

## Scope check

- Over-scope: none. Every declared scope path directly implements `E-01` (`agent_workflows/research_archive.py`, `agent_workflows/research_refs.py`), `E-02` (`agent_workflows/artifact_core.py`, `agent_workflows/research_contract.py`), `E-03` (`.aw/records/research/*10goz-qoh90*.md`, `.aw/records/meta/10goz-qoh90.jsonl`), or `E-04` (`tests/test_research_index.py`, `tests/test_research_archive.py`).
- Under-scope: none. Exhaustive inspection of live `aw research index --check --json` output (512 diagnostics), `agent_workflows/meta_cli.py::_index_alias_check`, `agent_workflows/artifact_core.py::drift_exit_code`, `agent_workflows/research_index.py::check_drift`, `agent_workflows/research_archive.py::_resolve_research_for_mutation`, `agent_workflows/research_refs.py::plan_mv`, `agent_workflows/research_refs.py::_apply_renames`, `agent_workflows/artifact_core.py::find_dangling_citations_counted`, and `agent_workflows/research_contract.py::iter_id6_citations` confirms no additional module, CLI surface declaration, or documentation file needs changes.

## Required tests / validation

- Targeted research and drift suites: `python3 -m pytest tests/test_research_index.py tests/test_research_archive.py tests/test_drift_rule_registration.py tests/test_index_aliases.py tests/test_artifact_id_checks_and_lint.py tests/test_research_date_containment.py` (`V-04`, `V-05`).
- Core test suite correctness gate: `AW_CORE_BUDGET_ENFORCE=0 python3 -m pytest` (without `-n0`, extra `-q`, or `-p no:randomly`; per `CONTRIBUTING.md` "load-immune cached correctness gate", budget enforcement is disabled because this plan does not depend on Set `core-tier`) (`V-05`).
- Static typing and repository checks: `python3 -m mypy agent_workflows`, `aw check meta`, `aw check all`, `aw check research`, `aw check research --all`, `aw research index --check`, `aw check citations .aw/records/plans/pending/20261223-rescheck-01-10dog-siw97-repair-research-record-10goz-qoh90-and-eliminate-false-posit.ipd.md`, and `aw sanitize --agent` (`V-03`, `V-05`).

## Spec / documentation sync

- N/A with reason: `docs/` and `.aw/records/research/README.md` already document Decision D177 `[.<ace>][.<model>].<kind>` naming and `aw research index --check` behavior; specification `37jip-mej96` Sections `6.7.5` and `6.7.6` already use the ```` ```example-ids ```` fence label specified in `37jip-mej96` `OQ-17`, so implementing the checker exemption brings code into alignment with the existing specification text without requiring spec edits.

## Open questions

No open questions. Live diagnostics and prior shipped repository rulings settle every part of backlog item `54hih-zom95`: `10goz-qoh90` is the sole `error`-severity finding driving `aw research index --check` exit `1` and its metadata log plus body supply `ace=agy` and `model=gemini38flashhigh` under Decision D177 (`58xac-woj13`); specification `37jip-mej96` `OQ-17` defines the `example-ids` fence exemption; `.aw/records/roadmaps/...roadmap.md` matching in `research_contract.iter_id6_citations` is a cross-tree misclassification defect; and the four remaining finding classes are already non-blocking `info` diagnostics under `95xec-tik61` and `59gar-sov59`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste (a) `git diff -- agent_workflows/research_archive.py agent_workflows/research_refs.py` showing `allow_name_invalid` confinement gated on log-backed research metadata and matching stored `path`, `plan_mv` reconstruction from metadata state (accepting Order `00` and validating derived dates), and `_apply_renames` skipping reference rewrites for malformed source filenames, and (b) dry-run preview output of `aw research mv 10goz-qoh90 --ace agy --model gemini38flashhigh` confirming exit `0`, destination `20261024-specflow-17-10goz-qoh90-spec-synthesis-section-comparison.agy.gemini38flashhigh.assessment.md`, metadata update `ace`, and zero reference rewrites in `plans/executed/` or `reviews/`.
  - Observed evidence:
    (a) Commit `83e529de5964df81b0eb1fd37786c09e5d1bac6f` diff summary and key changes in `agent_workflows/research_archive.py` (+100/-2) and `agent_workflows/research_refs.py` (+147/-18):
    ```diff
    diff --git a/agent_workflows/research_archive.py b/agent_workflows/research_archive.py
    +def _parse_valid_order(order_val: object) -> Optional[int]:
    +def _log_backed_research_state(repo_root: Path, research_root: Path, path: Path) -> Tuple[Optional[artifact_meta.State], Optional[str]]:
         # Confines to regular non-README non-companion files inside research_root, verifies <records_root>/meta/<id6>.jsonl,
         # validates type == "research", valid id6/set/research_kind/order (0..999, non-bool), and checks
         # artifact_meta.source_path(st.path, records_root, scan_repo or repo_root).resolve() == p_resolved.
     def _resolve_research_for_mutation(..., allow_name_invalid: bool = False):
         # Drops non-parseable paths unless allow_name_invalid=True and _log_backed_research_state succeeds.
     def _resolve_one_research(..., allow_name_invalid: bool = False):
         # Forwards allow_name_invalid to _resolve_research_for_mutation.

    diff --git a/agent_workflows/research_refs.py b/agent_workflows/research_refs.py
     def _find_by_id6(..., allow_name_invalid: bool = False):
    +def _reconstruct_name_from_meta(repo_root: Path, research_root: Path, src: Path, *, explicit_date: Optional[str] = None):
         # Reconstructs ResearchName from log-backed metadata (accepts Order 00, derives date from leading YYYYMMDD-
         # or created_day validated via _rcmd._refuse_unsafe_date unless explicit_date is given, derives slug from
         # filename prefix or title fallback).
     def plan_mv(...):
         # Resolves with allow_name_invalid=True, reconstructs when parse_name returns None, validates via format_name/parse_name.
     def _apply_renames(...):
         # Excludes malformed source filenames failing R.parse_name from renames map and appends informational note to warnings.
    ```
    (b) Dry-run preview output of `aw research mv 10goz-qoh90 --ace agy --model gemini38flashhigh` (local worktree prefix elided to `<worktree>`):
    ```text
    note: skipped reference rewrites for malformed source filename '20261024-specflow-17-10goz-qoh90-spec-synthesis-section-comparison.agy.gemini-3.8-flash-high.assessment.md' because it is not a valid research citation and occurrences in historical records are diagnostic quotes
    --- would rename <worktree>/.aw/records/research/20261024-specflow-17-10goz-qoh90-spec-synthesis-section-comparison.agy.gemini-3.8-flash-high.assessment.md -> 20261024-specflow-17-10goz-qoh90-spec-synthesis-section-comparison.agy.gemini38flashhigh.assessment.md ---
    --- would set metadata set/order/ace/model/kind in <worktree>/.aw/records/research/20261024-specflow-17-10goz-qoh90-spec-synthesis-section-comparison.agy.gemini-3.8-flash-high.assessment.md ---
    MV_DRY_RUN_EXIT=0
    ```
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: Paste (a) `git diff -- agent_workflows/artifact_core.py agent_workflows/research_contract.py` showing CommonMark `example-ids` fence skipping (rejecting backtick info strings containing `` ` ``, tracking all open fences, and preserving line numbers) in `find_dangling_citations_counted` and contiguous path-prefix filtering in `iter_id6_citations`, and (b) output of `aw research index --check --json` summarized by rule/path confirming zero `dangling-citation` findings in `.aw/records/specs/implementing/20261024-specflow-30-37jip-mej96-synth-merged.spec.md` and zero `roadmaps/...roadmap.md` (`12fun-yit98`) false positives (note: if observed before `E-03`, `aw research index --check --json` still exits `1` solely on `10goz-qoh90` `name-invalid`).
  - Observed evidence:
    (a) Commit `83e529de5964df81b0eb1fd37786c09e5d1bac6f` changes in `agent_workflows/artifact_core.py` (+39/-2) and `agent_workflows/research_contract.py` (+46/-4):
    ```diff
    diff --git a/agent_workflows/artifact_core.py b/agent_workflows/artifact_core.py
    +_FENCE_OPEN_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
    +_FENCE_CLOSE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})[ \t]*$")
     def find_dangling_citations_counted(...):
         # Tracks active fence_char, fence_len, skip_block per CommonMark Section 4.5:
         # rejects backtick opening fences whose info string contains another backtick,
         # skips cite_matcher(line) inside example-ids blocks (case-insensitive) while incrementing i,
         # and keeps ordinary fenced blocks scanned normally.

    diff --git a/agent_workflows/research_contract.py b/agent_workflows/research_contract.py
    +_NON_RESEARCH_RECORD_DIRS: FrozenSet[str] = frozenset((
    +    "roadmaps", "plans", "specs", "backlog", "prompts", "reviews", "releases", "walkthroughs",
    +    "pending", "executed", "superseded", "not-executed", "reusable", "open", "done", "graduated",
    +    "draft", "to-review", "reviewed", "approved", "implementing", "implemented",
    +))
    +_PATH_PREFIX_DELIMS: FrozenSet[str] = frozenset(" \t\r\n`()\"'[]<>,;:=")
     def iter_id6_citations(text: str) -> List[str]:
         # Uses _CITE_FILENAME_TOKEN_RE.finditer(text), scans backward to delimiter, normalizes '\' to '/',
         # and skips path-prefixed tokens whose directory segments intersect _NON_RESEARCH_RECORD_DIRS.
    ```
    (b) Summary of `aw research index --check --json` after `E-02` (before `E-03`):
    ```text
    exit_code: 1 status: findings total: 485
    by (severity, rule): {('info', 'index-alias'): 1, ('error', 'name-invalid'): 1, ('info', 'dangling-citation'): 409, ('info', 'stale-state-to-promote'): 37, ('info', 'adopted-without-consumer'): 34, ('info', 'unrecognized-model'): 3}
    37jip-mej96 dangling-citation count: 0
    non-info diagnostics: [{'location': '20261024-specflow-17-10goz-qoh90-spec-synthesis-section-comparison.agy.gemini-3.8-flash-high.assessment.md', 'rule': 'name-invalid', 'detail': 'name has too many dotted segments; expected [.<ace>][.<model>].<kind>', 'severity': 'error'}]
    ```
    All 12 `dangling-citation` findings in `.aw/records/specs/implementing/20261024-specflow-30-37jip-mej96-synth-merged.spec.md` and all 14 path-prefixed `roadmaps/...roadmap.md` (`12fun-yit98`) false positives were eliminated (the 3 remaining `12fun-yit98` hits in executed plans `65nud-kon22:196` and `43zex-wef46:305,306` are bare filenames with no `/` prefix, which remain matched by design).
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: Paste actual command outputs from: (a) `aw research mv 10goz-qoh90 --ace agy --model gemini38flashhigh --apply --no-commit` (exit `0`), (b) `aw show 10goz-qoh90 --history` showing the new `rename` and `set` (`ace=agy`) events, (c) `git status --short` confirming `.aw/records/plans/executed/20261219-awsynth-01-58xac-woj13-*` and `.aw/records/reviews/20261219-awsynth-01-58xac-woj13-*` are unmodified, and (d) `aw check meta` (exit `0`), `aw check research --all --json` (`exit_code: 0`, `status: "conforms"`, and 0 diagnostics with `severity` in `{"error", "warning"}`), and `aw research index --check --json` (`exit_code: 0`, `status: "conforms"`, zero `name-invalid` findings).
  - Observed evidence:
    (a) `aw research mv 10goz-qoh90 --ace agy --model gemini38flashhigh --apply --no-commit` (exit `0`):
    ```text
    renamed .aw/records/research/20261024-specflow-17-10goz-qoh90-spec-synthesis-section-comparison.agy.gemini-3.8-flash-high.assessment.md -> .aw/records/research/20261024-specflow-17-10goz-qoh90-spec-synthesis-section-comparison.agy.gemini38flashhigh.assessment.md
    set metadata set/order/ace/model/kind in .aw/records/research/20261024-specflow-17-10goz-qoh90-spec-synthesis-section-comparison.agy.gemini38flashhigh.assessment.md
    note: skipped reference rewrites for malformed source filename '20261024-specflow-17-10goz-qoh90-spec-synthesis-section-comparison.agy.gemini-3.8-flash-high.assessment.md' because it is not a valid research citation and occurrences in historical records are diagnostic quotes
    ```
    (b) `aw show 10goz-qoh90 --history`:
    ```text
    == research/20261024-specflow-17-10goz-qoh90-spec-synthesis-section-comparison.agy.gemini38flashhigh.assessment.md (10goz-qoh90, status active)
     seq  at                         op          detail
       0  2026-12-03T23:51:24Z       checkpoint  ... id=10goz-qoh90, model=gemini38flashhigh, order=17, research_kind=assessment, set=specflow, status=active ...  aw migrate metadata
       1  2026-12-23T12:33:02.548930+00:00  rename      aw rename
       2  2026-12-23T12:33:02.548930+00:00  set         ace=agy  aw rename
    ```
    (c) `git status --short` immediately after apply (neither `58xac-woj13` executed plan nor review modified):
    ```text
     M .aw/records/meta/10goz-qoh90.jsonl
     D .aw/records/research/20261024-specflow-17-10goz-qoh90-spec-synthesis-section-comparison.agy.gemini-3.8-flash-high.assessment.md
     M agent_workflows/artifact_core.py
     M agent_workflows/research_archive.py
     M agent_workflows/research_contract.py
     M agent_workflows/research_refs.py
    ?? .aw/records/research/20261024-specflow-17-10goz-qoh90-spec-synthesis-section-comparison.agy.gemini38flashhigh.assessment.md
    ```
    (d) Post-repair verification (`aw index rebuild`, `aw check meta`, `aw check research --all --json`, `aw research index --check --json`):
    ```text
    AW index rebuild
    ✓ CONFORMS  rebuilt .aw/state/index.db: 4145 artifacts, 38 walkthroughs, 1987 review files, 27382 events; valid: 4183, invalid: 0; runs: 0 (unknown, runs_root: .aw/records/runs)
    0 metadata drift findings across 4183 record(s)
    check research --all: {'exit_code': 0, 'status': 'conforms', 'total_diags': 480, 'error_or_warning': 0}
    research index --check: {'exit_code': 0, 'status': 'conforms', 'total_diags': 480, 'name_invalid': 0, 'by_rule': {('info', 'index-alias'): 1, ('info', 'dangling-citation'): 405, ('info', 'stale-state-to-promote'): 37, ('info', 'adopted-without-consumer'): 34, ('info', 'unrecognized-model'): 3}}
    ```
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: Paste actual pytest output from `python3 -m pytest tests/test_research_archive.py tests/test_research_index.py` confirming all newly added and existing tests pass with zero failures or skips (covering log-backed `name-invalid` repair via `aw research mv`, refusal of `README.md`, unindexed files, path-mismatched duplicate copies, and non-`mv` verbs, `example-ids` backtick and tilde fence skipping with preserved line numbers, inline ```` ```example-ids` ```` non-suppression, ordinary fence retention, and `roadmaps/` direct and sharded prefix exclusion).
  - Observed evidence:
    `python3 -m pytest tests/test_research_archive.py tests/test_research_index.py` (run against committed `83e529de5964df81b0eb1fd37786c09e5d1bac6f`):
    ```text
    ........................................................................ [ 85%]
    ............                                                             [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    84 passed in 4.78s
    ```
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: Paste actual command outputs from: (a) `python3 -m pytest tests/test_research_index.py tests/test_research_archive.py tests/test_drift_rule_registration.py tests/test_index_aliases.py tests/test_artifact_id_checks_and_lint.py tests/test_research_date_containment.py` (0 failures); (b) `AW_CORE_BUDGET_ENFORCE=0 python3 -m pytest` (exit `0`, 0 failures, with wall time recorded); (c) `python3 -m mypy agent_workflows` (0 issues); (d) `aw check meta` (exit `0`), `aw check all` (exit `0`), `aw check research` (exit `0`), `aw check research --all` (exit `0`), `aw research index --check` (exit `0`), `aw check citations .aw/records/plans/pending/20261223-rescheck-01-10dog-siw97-repair-research-record-10goz-qoh90-and-eliminate-false-posit.ipd.md` (exit `0`, 0 unresolved), and `aw sanitize --agent` (`outcome: clean`, `findings: 0`); and (e) `git show --stat HEAD` and `git status --short` confirming only the declared scope paths were committed through `aw commit 10dog-siw97` with a clean working tree.
  - Observed evidence:
    (a) Targeted pytest:
    ```text
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    214 passed in 6.20s
    ```
    (b) Core test suite correctness gate `AW_CORE_BUDGET_ENFORCE=0 python3 -m pytest` (exit `0`):
    ```text
    Core tier wall time: 59.19s exceeded budget of 30.00s.
    Core tier budget not enforced: AW_CORE_BUDGET_ENFORCE=0
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3985 passed, 1 skipped, 7 warnings in 59.19s
    ```
    (c) `python3 -m mypy agent_workflows` (exit `0`):
    ```text
    Success: no issues found in 264 source files
    ```
    (d) Repository health and leak checks (all exit `0`):
    ```text
    aw check meta: 0 metadata drift findings across 4183 record(s)
    aw check all: ✓ CONFORMS  4451 all checked
    aw check research: ✓ CONFORMS  148 research checked
    aw check research --all: ✓ CONFORMS  180 research checked
    aw research index --check: exit 0 (status: conforms, 0 error/warning diagnostics)
    aw check citations .aw/records/plans/pending/20261223-rescheck-01-10dog-siw97-repair-research-record-10goz-qoh90-and-eliminate-false-posit.ipd.md: 0 unresolved citation(s) across 1 file(s) (150 checked)
    aw sanitize --agent: {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12689,"findings":0,"evidence":["leak-scan"],"next":null}
    ```
    (e) Work commit `83e529de5964df81b0eb1fd37786c09e5d1bac6f` via `aw commit 10dog-siw97` (`git show --stat 83e529de5964df81b0eb1fd37786c09e5d1bac6f` and `git status --short`):
    ```text
    aw commit: committed 9 path(s): 83e529de5964df81b0eb1fd37786c09e5d1bac6f
     .aw/records/meta/10goz-qoh90.jsonl                 |   2 +
     ...comparison.agy.gemini38flashhigh.assessment.md} |   0
     agent_workflows/artifact_core.py                   |  41 ++-
     agent_workflows/research_archive.py                | 102 +++++++-
     agent_workflows/research_contract.py               |  50 +++-
     agent_workflows/research_refs.py                   | 165 ++++++++++--
     tests/test_research_archive.py                     | 281 +++++++++++++++++++++
     tests/test_research_index.py                       | 115 +++++++++
     8 files changed, 728 insertions(+), 28 deletions(-)
    git status --short: (clean)
    ```
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 10dog-siw97 --by-human --message "<reason>"`) are required before execution.

Execution contract:
1. Open questions: none blocking.
2. Scope fence: declared `scope_paths` (inspect with `aw show 10dog-siw97`) are `agent_workflows/research_archive.py`, `agent_workflows/research_refs.py`, `agent_workflows/artifact_core.py`, `agent_workflows/research_contract.py`, `.aw/records/research/*10goz-qoh90*.md`, `.aw/records/meta/10goz-qoh90.jsonl`, `tests/test_research_index.py`, and `tests/test_research_archive.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it with `--scope-reason` at finalize, and acknowledge any declared-but-unmodified path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs for every `V-*` item; never claim tests or checks passed without running them and pasting their output.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, inspect `git diff --cached --name-only` before committing, commit only this plan's modified paths through `aw commit 10dog-siw97 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 10dog-siw97 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
