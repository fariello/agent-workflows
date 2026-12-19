---
id: 58xac-woj13
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/58xac-woj13.jsonl; use `aw show 58xac-woj13`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add D177 ACE facet grammar, research ace verbs, drift checks, and R-97 pipeline position

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Extend the repository filename grammar and research owner verbs to support Decision D177 Agent Coding Environment (ACE) attribution facets (`[.<ace>][.<model>]`), enforce ACE drift checks in the research index, and update `research_index.derive_pipeline_positions` to the status-aware rule of specification `37jip-mej96`. This plan establishes the shared naming and research-index foundation for Set `awsynth` before runner profiles, state persistence, and the `aw synth` engine build on top of it.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Shared D177 ACE facet grammar

- [ ] E-01 Define the closed `ACES` tuple and tighten `parse_attributed` and clustered-name checks in `agent_workflows/artifact_naming.py` (`37jip-mej96 R-94`).
  1. Export `ACES = ("opencode", "agy", "codex", "claude")` as the single closed tuple of permitted ACE filename facets in `agent_workflows/artifact_naming.py`.
  2. Tighten `parse_attributed` so that when three post-core facets (`<ace>.<model>.<type>`) are present, `<ace>` must belong to `ACES`; otherwise return `None`. Keep two post-core facets (`<model>.<type>`) parsing as `(ace=None, model=<model>, type=<type>)`, one facet (`<type>`) as `(ace=None, model=None, type=<type>)`, and four or more facets returning `None`.
  3. Extend `_CLUSTERED_RE` and `is_plan_name_conformant` (or route them through `parse_attributed` as the single parser) so D177-attributed names carrying `[.<ace>][.<model>]` before an allowed type token parse through `parse_attributed`, while refusing any ACE token outside `ACES` so `check.name-nonconformant` never accepts an unlisted ACE token.
  - Depends on: none
  - Expected outcome: `artifact_naming.ACES` is the single closed ACE tuple, `parse_attributed` rejects unknown ACE tokens (for example `.foo.opus55high.prompt.md`), and the six existing `specflow` prompts remain conformant under `aw check prompts --all`.
  - Execution state: pending

- [ ] E-02 Extend `agent_workflows/research_contract.py` and `agent_workflows/model_vocab.py` to parse, format, and validate `[.<ace>][.<model>].<kind>.md` (`37jip-mej96 R-90`).
  1. Import `ACES` from `agent_workflows.artifact_naming` (re-exporting it on `research_contract`) and add an optional `ace: Optional[str] = None` field to `ResearchName` (defaulting to `None` so callers that construct `ResearchName` without `ace` keep working).
  2. Update `research_contract.parse_name` to accept 2, 3, or 4 dotted segments before `.md`: `<core>.<kind>.md` (`ace=None, model=None`), `<core>.<model>.<kind>.md` (`ace=None, model=<model>`), and `<core>.<ace>.<model>.<kind>.md` (`ace=<ace>, model=<model>`). Validate `<ace>` against `ACES`, validate `<model>` with `normalize_model`, and refuse 5 or more segments (four facets).
  3. Update `research_contract.format_name` to emit `.<ace>` before `.<model>` when `ace` is set, refusing an `ace` outside `ACES` or an `ace` without a `model` when malformed. Ensure `format_name(parse_name(x)[0]) == x` for every valid two-facet, one-facet, and unattributed research filename.
  4. Update `agent_workflows/model_vocab.py` (`run_add_model` and validation helper) so `aw research add-model <token>` refuses any token equal to a member of `ACES` with a clear exit-2 message.
  - Depends on: E-01
  - Expected outcome: `research_contract.parse_name` and `format_name` round-trip all existing research filenames and all two-facet D177 names, refuse four-facet names and unknown ACE tokens, and `aw research add-model` refuses tokens in `ACES`.
  - Execution state: pending

### Task group 2: Research owner verbs and ACE drift check

- [ ] E-03 Add `--ace` support to `aw research new` and `aw research mv` across `agent_workflows/research_cmd.py` and `agent_workflows/cli.py` (`37jip-mej96 R-91`).
  1. Extend `research_cmd.plan_new`, `research_cmd.run_new`, and `research_cmd.build_frontmatter` to accept optional `ace` (validated against `ACES`), emit the `.<ace>.<model>.<kind>.md` filename when `ace` and `model` are provided, and persist the `ace` field through the metadata log (`artifact_meta`).
  2. Extend `aw research new` and `aw research mv` in `agent_workflows/cli.py` and the research move handler so `aw research new --ace <ace> --model <token>` creates a two-facet research record, `aw research mv <id6> --ace <ace>` sets or updates the ACE facet and metadata log field, and `aw research mv <id6> --ace -` clears the ACE facet from both the filename and metadata log.
  3. Refuse an `--ace` value outside `ACES` (other than `-` on `mv`) with exit 2 before writing any file.
  - Depends on: E-02
  - Expected outcome: `aw research new --ace` and `aw research mv --ace` (including `--ace -`) preview and apply cleanly while keeping filename facets and metadata logs synchronized.
  - Execution state: pending

- [ ] E-04 Add `ace` drift detection and the status-aware R-97 pipeline position rule in `agent_workflows/research_index.py` (`37jip-mej96 R-92`, `37jip-mej96 R-97`).
  1. Add `ace: Optional[str] = None` to `research_index.DocEntry`, populate it from the metadata store and parsed filename during scanning, and extend `research_index.check_drift` so a mismatch between the filename `ace` facet and the recorded metadata/front-matter `ace` emits a structured drift finding matching the existing `model` drift check.
  2. Update `research_index.derive_pipeline_positions` to apply the status-aware rule: a Set with at least one `research-prompt` member has position `synthesized` only when at least one landed member (non-prompt with `has_body=True`) has kind in `SYNTHESIS_KINDS` (`reconciliation-report`, `findings`) with normalized status `reference`, AND no landed member has a hot status (`todo`, `active`, or legacy `intake`). Otherwise, if `landed` is non-empty, the position is `partial`. Keep the `unrun` and absent branches unchanged.
  3. Update affected fixtures in `tests/test_research_index.py` (such as `test_bodied_reconciliation_is_synthesized`) so tests that expect `synthesized` place the synthesis record at status `reference` with no hot bodied members, and measure the before-and-after pipeline positions across the live repository research tree to record every moving Set (such as `awclia`, whose synthesis record `37vic-puw82` and reports are at status `todo`).
  - Depends on: E-03
  - Expected outcome: `research_index.check_drift` flags `ace` facet drift, `derive_pipeline_positions` implements the R-97 status-aware rule, and existing `tests/test_research_index.py` tests pass.
  - Execution state: pending

### Task group 3: Behavioral tests and verification

- [ ] E-05 Add behavioral tests in `tests/test_synth_grammar_and_pipeline.py`, run full verification, and commit path-scoped (`37jip-mej96 R-90`, `37jip-mej96 R-91`, `37jip-mej96 R-92`, `37jip-mej96 R-94`, `37jip-mej96 R-97`).
  1. Create `tests/test_synth_grammar_and_pipeline.py` (marked `pytestmark = pytest.mark.core`) covering:
     - round-trip `parse_name` / `format_name` over all worked inventory filenames of the merged synth specification and every tracked file under `.aw/records/research/`, plus refusal of four-facet names and unknown ACE tokens;
     - `aw research add-model opencode` refusal;
     - `aw check prompts --all` zero `check.name-nonconformant` on the six `specflow` prompts and nonconformant refusal for an unlisted ACE token (for example `.unknownace.opus55high.prompt.md`);
     - `aw research new --ace opencode --model opus55high --apply`, `aw research mv <id6> --ace - --apply`, and `aw research index --check` detecting a hand-edited `ace` mismatch;
     - `derive_pipeline_positions` on a fixture Set with a finalized `reference` synthesis plus a live `active` candidate returning `partial`, advancing to `synthesized` when the new run finalizes to `reference` and no hot bodied member remains.
  2. Run targeted pytest, `mypy`, bare `python3 -m pytest`, and `aw sanitize --agent`, capture the before-and-after corpus pipeline-position report, verify `git diff --cached --name-only`, and commit via `aw commit 58xac-woj13 -- <paths>`.
  - Depends on: E-04
  - Expected outcome: All targeted tests, full test suite, type checks, and leak sanitizer pass cleanly, and one path-scoped commit lands.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/artifact_naming.py::parse_attributed` already parses `[.<ace>][.<model>].<type>` positionally, and `agent_workflows/check_engine.py` already invokes `parse_attributed` before emitting `check.name-nonconformant`, but `parse_attributed` accepts any `[a-z0-9-]+` token as `<ace>` instead of restricting to `ACES`.
- `agent_workflows/research_contract.py::parse_name` currently rejects more than three dotted segments before `.md`, blocking `[.<ace>][.<model>].<kind>.md`.
- `agent_workflows/research_index.py::derive_pipeline_positions` currently returns `synthesized` whenever any bodied member is in `SYNTHESIS_KINDS`, ignoring status. Measuring the current 172-entry research tree shows one Set (`awclia`, where all four non-prompt records including `37vic-puw82` are at status `todo`) moves from `synthesized` to `partial` under R-97.
- `tests/test_research_index.py::test_bodied_reconciliation_is_synthesized` tests the pre-R-97 behavior and needs updating alongside the status-aware rule.

## Findings

| Id | Evidence | Finding |
| --- | --- | --- |
| F-01 | `artifact_naming.parse_attributed` and `check_engine.py` | `check_engine.py` already consults `artifact_naming.parse_attributed`, so tightening `parse_attributed` to enforce `ACES` automatically rejects unlisted ACE tokens in `check.name-nonconformant` without adding a duplicate parser. |
| F-02 | `research_contract.parse_name` | Rejects four dotted segments (`<core>.<ace>.<model>.<kind>.md`), preventing research owner verbs from emitting D177 two-facet filenames. |
| F-03 | Live corpus scan of `.aw/records/research/` (172 entries, 16 positioned Sets) | Applying R-97 moves Set `awclia` from `synthesized` to `partial` because its synthesis record `37vic-puw82` and all three reports are still at status `todo` (`outcome: none-yet`). No finalized Set moves. |

## Proposed changes (ordered, validatable)

1. `E-01`: Add `ACES` and enforce it inside `artifact_naming.parse_attributed` and clustered naming checks.
2. `E-02`: Add optional `ace` facet parsing, formatting, and `add-model` collision refusal in `research_contract.py` and `model_vocab.py`.
3. `E-03`: Wire `--ace` into `aw research new` and `aw research mv` (including `--ace -`).
4. `E-04`: Add `ace` drift checking and the R-97 status-aware `derive_pipeline_positions` rule in `research_index.py`, updating `tests/test_research_index.py`.
5. `E-05`: Add `tests/test_synth_grammar_and_pipeline.py`, record the corpus measurement, run full verification, and commit path-scoped.

```mermaid
flowchart TD
    Name["Filename stem"] --> Split["Split dotted segments"]
    Split --> Count{"Segment count"}
    Count -->|"2: core.kind"| Plain["ace=None, model=None"]
    Count -->|"3: core.model.kind"| OneFacet["ace=None, validate model"]
    Count -->|"4: core.ace.model.kind"| TwoFacet{"ace in ACES?"}
    Count -->|">=5 or <2"| Reject["Refuse name"]
    TwoFacet -->|No| Reject
    TwoFacet -->|Yes| ValidModel["Validate model token"]
    ValidModel --> Drift["research_index.check_drift compares filename vs log"]
```

## Deferred / out of scope (with reason)

- `aw specs set --from-spec`, `aw specs new --order`, `agy` runner-profile variant support, and `aw runs` dispatch display are assigned to sibling child `67ras-gic15` (Order 02).
  - Carrier: 67ras-gic15
- Metadata store schema amendment (`45xew-rij49` and `artifact_meta.py`) for synth-specific fields is assigned to sibling child `32wis-suh39` (Order 03).
  - Carrier: 32wis-suh39
- Changing `awclia` records or implementing the non-blocking `OQ-19` cancelled-Set rule is out of scope for this plan; `R-97` is implemented as specified and any moving Set is reported verbatim.
  - Carrier-Declined: Explicitly excluded from release 1 by approved specification 37jip-mej96 Section 10.4 (OQ-19 is non-blocking; R-97 is implemented as specified without mutating existing research records).

## Scope check

- Over-scope: none. Every declared path is directly required for D177 ACE facet parsing, `aw research new/mv --ace`, `ace` drift checks, and R-97 pipeline positions.
- Under-scope: none.

## Required tests / validation

- `python3 -m pytest -o addopts="" -q -n auto tests/test_synth_grammar_and_pipeline.py tests/test_research_index.py tests/test_one_filename_parser.py tests/test_research_cmd_create.py tests/test_research_index_name_fm_mismatch.py` (`V-01` through `V-05`).
- `python3 -m mypy agent_workflows/artifact_naming.py agent_workflows/research_contract.py agent_workflows/model_vocab.py agent_workflows/research_cmd.py agent_workflows/research_index.py` (`V-05`).
- Bare `python3 -m pytest`, `aw check prompts --all`, and `aw sanitize --agent` (`V-05`).

## Spec / documentation sync

- Implements specification `37jip-mej96` requirements `R-90`, `R-91` (research `--ace`), `R-92`, `R-94`, and `R-97`. User documentation updates are owned by sibling child `43fuv-pec81` (Order 13).

## Open questions

None. Non-blocking question `OQ-19` in specification `37jip-mej96` explicitly leaves the cancelled-Set pipeline variant deferred so `R-97` lands cleanly without altering unrelated Sets (`planrev`, `occomms`, `awoptimize`).

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste pytest output from `tests/test_synth_grammar_and_pipeline.py` and `aw check prompts --all --agent` confirming zero `check.name-nonconformant` findings on the six `specflow` prompts and confirming that a prompt or artifact filename with an ACE outside `ACES` (for example `.unknownace.opus55high.prompt.md`) is reported nonconformant (`37jip-mej96 AC-52`).
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste pytest output from `tests/test_synth_grammar_and_pipeline.py` confirming `research_contract.parse_name` and `format_name` round-trip every worked-inventory filename and every existing file under `.aw/records/research/`, parse `x.opencode.opus55high.source-draft.md` with `ace="opencode"`, refuse four-facet names, and refuse `aw research add-model opencode` (`37jip-mej96 AC-50`).
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste pytest output from `tests/test_synth_grammar_and_pipeline.py` confirming `aw research new --ace opencode --model opus55high --apply` creates a two-facet filename, `aw research mv <id6> --ace - --apply` removes the ACE facet from filename and metadata log, and invalid `--ace` values exit 2 without writing (`37jip-mej96 AC-75`).
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste pytest output from `tests/test_synth_grammar_and_pipeline.py` and `tests/test_research_index.py` confirming: (a) a hand edit making the `ace` metadata value disagree with the filename is reported by `aw research index --check` (`37jip-mej96 AC-75`); (b) a fixture Set with a finalized `reference` synthesis and a live `active` candidate returns `partial`, and returns `synthesized` after the new run finalizes (`37jip-mej96 AC-101`); and (c) the pasted before-and-after pipeline position table across the live repository research tree naming and explaining every Set that moved (`37jip-mej96 AC-101`).
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: paste final summary lines of the targeted pytest run, `python3 -m mypy`, bare `python3 -m pytest`, `aw sanitize --agent`, and `git diff --cached --name-only` recorded before `aw commit 58xac-woj13`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) or an authorized automated clear (`Status: auto-approved`). Scope fence (declared `scope_paths`, inspect with `aw show 58xac-woj13`): `agent_workflows/artifact_naming.py`, `agent_workflows/research_contract.py`, `agent_workflows/model_vocab.py`, `agent_workflows/research_cmd.py`, `agent_workflows/research_index.py`, `agent_workflows/cli.py`, `tests/test_research_index.py`, `tests/test_synth_grammar_and_pipeline.py`, plus this plan; do not expand scope casually. This plan has no prerequisite plans and no blocking open questions. Paste actual command output for every `V-*` item; never claim that an unrun check passed. Commit only this plan's changed files through `aw commit 58xac-woj13 -- <paths>`; never push without an explicit human instruction. Lifecycle transition: when running as an isolated runner worker (`AW_EXECUTION_ROLE=worker`), fill the `E-*` and `V-*` items, commit, and leave finalization to the runner. When running standalone, after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`, run `aw ipd finalize 58xac-woj13 --actor <agent/model> --message "<summary>" --apply`; never hand-run `git mv` to `executed/`.
