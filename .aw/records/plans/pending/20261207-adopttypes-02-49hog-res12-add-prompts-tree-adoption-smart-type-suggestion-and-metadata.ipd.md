---
id: 49hog-res12
status: auto-approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/49hog-res12.jsonl; use `aw show 49hog-res12`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add prompts tree adoption, smart type suggestion, and metadata-log provenance to aw adopt

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

This Implementation Plan Document (IPD) adds `prompts` destination support, non-blind type suggestion with explicit ambiguity reporting, and metadata-log provenance to `aw adopt` for graduated backlog item `56set-xes12` (`.aw/records/backlog/graduated/20261106-adopttypes-01-56set-xes12-adopt-supports-prompts-not-just-research.backlog.md`). It delegates prompt naming and metadata field planning to `agent_workflows/prompts.py::plan_new` (extracted by `98xuv-how20`), preserves prompt purity under metadata-v2 (`<!-- aw-managed-prompt: ... -->` line 1 plus verbatim dropped bytes, with provenance and leak-override records stored in `.aw/records/meta/<id6>.jsonl`), keeps every existing safety guarantee intact, and updates Command-Line Interface (CLI) flags and command-surface declarations.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Expand type suggestion, body-identity scanning, and duplicate detection

- [x] E-01 Update `agent_workflows/artifact_adopt.py` supported types, type and kind suggestion heuristics, body-identity scanning, and cross-tree already-adopted detection.
  1. Set `SUPPORTED_TYPES: Tuple[str, ...] = ("research", "prompts")` and update the module docstring and unsupported-type refusal message to name `"research, prompts"` while continuing to refuse any other type (such as `specs`, `plans`, or `backlog`) with a clear reason before any write.
  2. Extend `Suggestion` (preserving existing positional fields `type`, `kind`, `slug`, `set_id`, `model`, `suggested_fields` and appending defaulted fields `type_ambiguous: bool = False`, `type_alternatives: Tuple[str, ...] = ()`, `type_signal: str = ""`) and update `suggest_metadata` (adding optional keyword arguments `concerns: Optional[str] = None`, `targets: Optional[str] = None`, `author: Optional[str] = None`, `status: Optional[str] = None`, `topic: Optional[Sequence[str]] = None`):
     - When `type_` is explicitly supplied, keep `type_ambiguous=False` and do not mark `"type"` as suggested.
     - When `type_` is `None` and the caller explicitly supplies a type-unique `kind` (any research-only kind in `research_contract.KINDS` or `KIND_NORMALIZATIONS` other than `"research"`, such as `"research-prompt"` or `"findings"`, infers `"research"`; `"run-once"` or `"session-handoff"` infers `"prompts"`) or non-conflicting type-unique options (`concerns`, `targets`, `author`, or `status` infer `"prompts"`; non-empty `topic` or explicit `model` infer `"research"`), infer that type with `type_ambiguous=False` and record the signal in `type_signal`.
     - Otherwise inspect filename and body signals:
       (a) Filename ends with `.prompt.md` (case-insensitive), or core stem contains `"prompt"` or `"handoff"`, suggests `"prompts"` (`type_ambiguous=False`).
       (b) Filename contains a research-only hint (`research-report`, `reconciliation`, `findings`, `requirements`, `advisory`, `howto`, `survey`, `assessment`, `roadmap`, `report`, `research`) without `"prompt"`, or carries a recognized model facet via `research_contract.normalize_model` without `"prompt"`, suggests `"research"` (`type_ambiguous=False`).
       (c) When filename signals are absent, inspect the drop body (after stripping any leading front matter) for AI-directed prompt structure: at least one target-AI addressing directive (such as opening or section text addressing the model with `"You are "`, `"Act as "`, `"Your task"`, `"Your goal"`, `"Read and execute"`, `"Return your answer"`) combined with at least one prompt-deliverable/instruction heading (`## Deliverable`, `## Deliverables`, `## Output`, `## Required output`, `## Instructions`, `## Task`) suggests `"prompts"` (`type_ambiguous=False`).
       (d) When no clear signal matches (or filename and body signals conflict), set `s_type = "research"`, `type_ambiguous = True`, `type_alternatives = ("prompts", "research")`, and a concise `type_signal` stating that no decisive type signal was found (or that signals conflicted) so the preview presents the choice as unsettled and names both alternatives.
     - Suggest `kind` using the chosen type's vocabulary: for `"prompts"`, map `"handoff"` -> `"session-handoff"`, `"research"` -> `"research"`, `"implementation"` / `"run-once"` -> `"run-once"`, default `"run-once"`; for `"research"`, keep `_KIND_FILENAME_HINTS` and `DEFAULT_KIND = "research-report"` (preserving `model` facet suggestion for research and omitting `model` suggestion for prompts).
     - Derive default `set_id` with `artifact_naming.derive_mnemonic_set_id(s_slug, default="prompt" if s_type == "prompts" else "research")`.
  3. Extend `BodyIdentities` (appending defaulted `prompt_comment_declared: Tuple[str, ...] = ()` and including `self.prompt_comment_declared` in `BodyIdentities.declared`), `scan_body_identities`, `scan_declared_identities`, and `describe_body_identities` to detect and report an id6 declared in a leading `<!-- aw-managed-prompt: ... -->` or `<!-- aw-prompt: ... -->` comment as `PRESENT BUT NOT ADOPTED`.
  4. Update `_body_after_frontmatter` to also strip a leading `<!-- aw-managed-prompt: ... -->` or `<!-- aw-prompt: ... -->` line, and extend `find_already_adopted` to scan both `research_contract.resolve_research_root(repo_root)` (parsed via `research_contract.parse_name`, skipping companion files) and `prompts.prompts_root(repo_root)` (excluding `local/`, `untracked/`, and `README.md`, parsed via `artifact_naming.parse_clustered` with fallback to `artifact_meta.read_text(first_line, record_type="prompt").id6` for legacy pre-id6 prompts) when `search_root` is `None`, so an already-adopted prompt triggers the same `AlreadyAdopted` warning as an already-adopted research doc.
  - Depends on: none
  - Expected outcome: `suggest_metadata` suggests `prompts` for `.prompt.md`, `*prompt*`, and AI-addressed bodies, suggests `research` for research filenames and explicit research-only kinds (preserving `kind="research-prompt"` inference), flags ambiguous drops explicitly with `type_ambiguous=True` and alternatives `("prompts", "research")`, and `find_already_adopted` and `scan_body_identities` cover both trees.
  - Execution state: performed

### Task group 2: Implement prompts planning, metadata-log provenance, and verbatim apply

- [x] E-02 Implement `type == "prompts"` planning, metadata-log provenance, leak-override recording, preview rendering, and verbatim execution in `agent_workflows/artifact_adopt.py`.
  1. Add optional fields with backward-compatible defaults to `AdoptionPlan`: `meta_message: Optional[str] = None`, `meta_notes: Tuple[str, ...] = ()`, and `status: Optional[str] = None`.
  2. Extend `plan_adoption` with keyword arguments `concerns: Optional[str] = None`, `targets: Optional[str] = None`, `author: Optional[str] = None`, `status: Optional[str] = None`, and pass `repo_root=repo_root` plus those arguments into `suggest_metadata`. Before minting an id6, refuse incompatible flag combinations cleanly: mixed research-only (`--topic` or `--model`) and prompt-only (`--concerns`, `--targets`, `--author`, or `--status`) options regardless of `--type`, `--type prompts` (or resolved `prompts`) combined with non-empty `--topic` or `--model`, and `--type research` (or resolved `research`) combined with `--concerns`, `--targets`, `--author`, or `--status`.
  3. Keep the existing pre-write gates identical for both types: inbox containment, `.md` suffix, `scan_drop_for_leaks` via `leak_sanitizer.scan_text`, and colliding bullet `- Id:` refusal against `repository_id6s(repo_root)`.
  4. When `suggestion.type == "prompts"`:
     - When `"set" in suggestion.suggested_fields` and `suggestion.set_id in existing`, re-derive `set_id` via `artifact_naming.derive_mnemonic_set_id(suggestion.slug, default="prompt", forbidden_ids=existing)`.
     - Delegate naming and field assembly to `agent_workflows/prompts.py::plan_new` (from `98xuv-how20`), passing keyword arguments `repo_root=repo_root`, `slug=suggestion.slug`, `kind=suggestion.kind`, `status=status or prompts.DEFAULT_STATUS`, `set_id=suggestion.set_id`, `author=author`, `targets=targets`, `concerns=concerns`, `summary=summary or None`, `date_str=date_str`, `order=order`, and `existing_ids=existing` (repository-wide collision set). Refuse if `plan_new` returns an error or if the minted `id6` is in `identities.declared`.
     - Set `provenance = ""` so NO `<!-- aw-adopt: provenance -->` or `<!-- aw-adopt: leak-gate override -->` blockquote is ever inserted into the prompt file body (preserving prompt purity, spec `45xew-rij49` OQ-25).
     - Build a concise, leak-free `meta_message` recording adoption provenance in `.aw/records/meta/<id6>.jsonl`: original filename (`resolved.name`), adoption date (`adopted_on`), leak-scan seam (`leaks.scan_function`) and counts (`fail=N warn=M`), plus redacted warn rule names (`safe_rule_name`) when present.
     - When `leaks.has_fail and allow_leaks`, build a redacted `meta_notes` entry naming `override_actor or "unrecorded-actor"`, `leaks.scan_function`, `safe_rule_name`-redacted fail and warn rule names, and `leaks.fail_locations` (relative path or basename, never an absolute path), explicitly reproducing NO matched leak text.
  5. Update `apply_adoption`:
     - Select `artifact_type = "prompt"` when `plan.suggestion.type == "prompts"` else `"research"`, resolve `records_root` from `prompts.prompts_root(repo_root).resolve().parent` for prompts or `_R.resolve_research_root(repo_root).resolve().parent` for research, and call `_meta.create(plan.id6, artifact_type, fields, plan.provenance + plan.body, destination=plan.destination, dry_run=False, overwrite=overwrite, migration_import=plan.leaks.has_fail, message=plan.meta_message, verbatim=True, project_context=ctx, actor={"tool": "aw adopt"})`.
     - For any entries in `plan.meta_notes`, append `{"op": "note", "message": note_text}` to `.aw/records/meta/<id6>.jsonl` via `_meta.append(..., migration_import=plan.leaks.has_fail, project_context=ctx, actor={"tool": "aw adopt"})` inside step 1 and check `if not note_res.get("committed"): raise RuntimeError(...)` (before step 2 and step 3, with full rollback removing both `plan.destination` and any newly created `log_path` if step 1 note append or step 2 `refresh_index` fails, while preserving a pre-existing log on `overwrite=True`).
     - Keep step 3 (unlinking `plan.source`) strictly LAST.
  6. Update `_preview_lines` and `run_adopt`:
     - Show type ambiguity explicitly in human preview (for example `type: research (suggested; AMBIGUOUS -- alternatives: prompts, research; pass --type prompts or --type research to confirm)`) and in `--agent`/`--json` `data` (`type_ambiguous`, `type_alternatives`, `type_signal`) plus an `adopt.type-ambiguous` warning diagnostic when `suggestion.type_ambiguous` is `True`.
     - For `type == "prompts"`, print `status`, `author`, `targets`, and `concerns` (omitting `model`), state that provenance is recorded in `.aw/records/meta/<id6>.jsonl` with zero blockquote in the prompt body, and include `status` in `--agent`/`--json` `data`.
  - Depends on: E-01
  - Expected outcome: `aw adopt .aw/inbox/x.prompt.md --apply` writes a pure `.prompt.md` file whose line 1 is `<!-- aw-managed-prompt: ... -->`, whose remaining bytes match the drop byte-for-byte, whose provenance and any `--allow-leaks` override live in `.aw/records/meta/<id6>.jsonl`, and that passes `aw check prompts`.
  - Execution state: performed

### Task group 3: Wire CLI options and command-surface declarations

- [x] E-03 Add prompt adoption flags and updated help descriptions to `agent_workflows/cli.py` and `agent_workflows/command_surface.py`.
  1. In `agent_workflows/cli.py`:
     - Update `_CMD_DESC["adopt"]` and `p_adopt`'s `epilog` and `--type` help to list `research` and `prompts` (removing `"research is the only supported type on day one"` and `"Supports the research tree on day one"`), add a `prompts` example (`aw adopt .aw/inbox/task.prompt.md --apply`), and note prompt purity with metadata-log provenance.
     - Add `--concerns`, `--targets`, `--author`, and `--status` arguments to `p_adopt` (all `default=None`, clearly marked as prompt metadata options).
  2. In `agent_workflows/artifact_adopt.py::run_adopt`, forward `concerns`, `targets`, `author`, and `status` from `args` into `plan_adoption`.
  3. In `agent_workflows/command_surface.py`, update the `"adopt"` `CommandDeclaration.legacy_flags` tuple to include `--order`, `--concerns`, `--targets`, `--author`, and `--status`.
  - Depends on: E-02
  - Expected outcome: `aw adopt --help` documents both `research` and `prompts` plus the new prompt flags, and `tests/test_command_surface_declarations.py` passes with zero drift.
  - Execution state: performed

### Task group 4: Update and expand behavioral tests and run validation

- [x] E-04 Update day-one assertions and add comprehensive behavioral tests for prompts adoption, type suggestion, and metadata-log provenance in `tests/test_artifact_adopt.py`.
  1. Update the two day-one assertions in `tests/test_artifact_adopt.py`:
     - Update `ModuleContractTests::test_only_research_is_supported_on_day_one` (rename to `test_supported_types_include_research_and_prompts`) to assert `adopt.SUPPORTED_TYPES == ("research", "prompts")`.
     - Update `SuggestionTests::test_an_implementation_prompt_is_suggested_as_a_prompt_kind` to assert that `run-analytics-spa-implementation-prompt.md` now suggests `type == "prompts"` and `kind == "run-once"`, and add a sibling test asserting that passing explicit `type_="research"` on the same filename still suggests `kind == "research-prompt"`.
  2. Add behavioral tests in `tests/test_artifact_adopt.py` covering:
     - `aw adopt .aw/inbox/x.prompt.md` previews `type: prompts` and `.aw/records/prompts/pending/<date>-<set>-NN-<id6>-<slug>.prompt.md` without writing;
     - `--apply` creates the prompt file and `.aw/records/meta/<id6>.jsonl`, passes `aw check prompts`, opens on line 1 with `<!-- aw-managed-prompt: ... -->`, preserves every remaining byte identical to the dropped file (including trailing spaces, em dashes, tabs, and no trailing newline), contains zero `<!-- aw-adopt:` blockquote in the prompt body, and removes the inbox copy;
     - `--kind`, `--set`, `--slug`, `--concerns`, `--targets`, `--author`, `--status`, `--order`, and `--summary` populate `.aw/records/meta/<id6>.jsonl` (verified via `artifact_meta.read`), and incompatible flag-vs-type combinations exit 2 without writing;
     - prompt provenance (original filename, adoption date, leak-scan seam/counts) and `--allow-leaks` override (actor, redacted `safe_rule_name` fail rules, fail locations, zero leaked text anywhere in the prompt header or metadata log) are recorded in `.aw/records/meta/<id6>.jsonl`;
     - smart type suggestion: `.prompt.md`, `*prompt*`, and an AI-addressed body with a neutral filename (`drop.md`) suggest `prompts`; research filenames and explicit `kind="research-prompt"` suggest `research`; an ambiguous neutral drop (`notes-drop.md` with generic body) previews explicit ambiguity naming alternatives `prompts` and `research` in both human output and `--json`/`--agent` output;
     - prompt-comment body identity (`<!-- aw-managed-prompt: id: abc123 ... -->` in a drop) is reported as `NOT ADOPTED` and a fresh id6 is minted; already-adopted prompt content triggers `may already be adopted` warning;
     - rollback on injected `refresh_index` failure for a prompt removes both the destination `.prompt.md` and the newly created `.aw/records/meta/<id6>.jsonl` while keeping the inbox copy intact;
     - unsupported `--type specs` still exits 2 with a reason and writes nothing, and `--type research` regression tests continue to pass.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: every updated and new test in `tests/test_artifact_adopt.py` exercises real CLI and library calls in temporary repositories and passes.
  - Execution state: performed

- [x] E-05 Run targeted adopt, metadata, command-surface, and core regression test suites.
  1. Run `python3 -m pytest tests/test_artifact_adopt.py tests/test_cutover_log_readiness_status_refs_adopt.py tests/test_command_surface_declarations.py tests/test_model_vocab.py tests/test_writers_create_summary.py tests/test_home_isolation.py -v` (under default `addopts`, preserving `-n auto --dist=worksteal`).
  2. Run bare `python3 -m pytest` (no `-n0`, no extra `-q`, no `-p no:randomly`).
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: all targeted test modules and the bare core pytest suite pass with zero failures.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `tests/test_cutover_log_readiness_status_refs_adopt.py::test_artifact_adopt_persists_complete_metadata_and_rolls_back_log` calls `adopt.plan_adoption(repo_root=repo, source=drop_prompt, kind="research-prompt", ...)` on `cache-prompt.md` without passing `type_`. Inferring `type="research"` whenever an explicit research-only `kind` is supplied preserves that caller and avoids contradicting an explicit `--kind`.
- `tests/test_model_vocab.py::ModelVocabTests::test_07_artifact_adopt_detector_regression` calls `adopt.suggest_metadata` directly with `(filename, "")` and asserts `.model` recognition on `some-report.gemini31prohigh.agy.md` and `some-report.research-report.md`. Preserving `suggest_metadata`'s positional signature and research model-facet behavior keeps it green.
- `tests/test_artifact_adopt.py` enforces two day-one pins (`test_only_research_is_supported_on_day_one` and `test_an_implementation_prompt_is_suggested_as_a_prompt_kind`) that must be updated in place for the new supported set and prompt suggestion contract.
- `tests/test_command_surface_declarations.py` and `tests/test_writers_create_summary.py` inspect `command_surface.get_declaration("adopt").legacy_flags`, so new CLI flags on `aw adopt` must be declared in `agent_workflows/command_surface.py`.
- `artifact_meta.validate_new_events` relaxes `_check_string_safety` (length/control-character limits) when `migration_import=True`, while `_check_no_absolute_paths_in_text` and `_check_leak_sanitizer` still run on every `message` string (`append`/`create` pass `skip_leak_check=False`). Together with `artifact_adopt.safe_rule_name` (which redacts `derived:<token>` and `hostname:<token>` rule names), this requires `meta_message` and `meta_notes` to carry only relative paths and redacted rule names with zero raw leaked text.
- Cite code by path and symbol (`module.py::symbol`), never bare line numbers (`IPD-C801`). Commit only through `aw commit 49hog-res12 -- <paths>`.

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `agent_workflows/artifact_adopt.py::SUPPORTED_TYPES`, `suggest_metadata` | `SUPPORTED_TYPES` is hardcoded to `("research",)` and `suggest_metadata` defaults `s_type = type_ or "research"` unconditionally, mis-filing staged prompt drops into `.aw/records/research/`. |
| F-02 | `agent_workflows/artifact_adopt.py::plan_adoption`, `apply_adoption` | `plan_adoption` calls only `research_cmd.plan_new`, injects `render_provenance_note` into the file body (which violates prompt purity under spec `45xew-rij49` OQ-25), and `apply_adoption` hardcodes `artifact_type = "research"`. |
| F-03 | `agent_workflows/artifact_adopt.py::scan_body_identities`, `find_already_adopted` | `scan_body_identities` checks bullet and YAML declarations but not leading `<!-- aw-managed-prompt: ... -->` / `<!-- aw-prompt: ... -->` comments, and `find_already_adopted` scans only the research root, missing already-adopted prompts. |
| F-04 | `agent_workflows/cli.py` (`_CMD_DESC["adopt"]`, `p_adopt`), `agent_workflows/command_surface.py` (`command="adopt"`) | CLI help text states research is the only supported type on day one, and prompt-specific options (`--concerns`, `--targets`, `--author`, `--status`) are absent from both `p_adopt` and `command_surface.py`. |

### Adoption type-selection and routing flow

The flowchart below shows how `aw adopt` selects the destination type, reports ambiguity, enforces safety gates, and routes writes without violating prompt purity. The text in `E-01` through `E-03` is normative.

```mermaid
flowchart TD
    A["Inbox drop (.aw/inbox/*.md)"] --> B["Leak gate + colliding - Id: guard"]
    B -->|Fail without override| X["Refuse (exit 2, no writes)"]
    B -->|Pass or attested override| C{"Explicit --type or type-unique --kind / flag?"}
    C -->|Yes| D["Use explicit or inferred type"]
    C -->|No| E{"Filename or AI-addressed body signal?"}
    E -->|Prompt signal| F["Suggest prompts"]
    E -->|Research signal| G["Suggest research"]
    E -->|None or conflict| H["Suggest research + flag AMBIGUOUS with alternatives"]
    D --> I{"Destination type"}
    F --> I
    G --> I
    H --> I
    I -->|prompts| J["prompts.plan_new -> aw-managed-prompt + verbatim body + meta log provenance"]
    I -->|research| K["research_cmd.plan_new -> YAML mirror + provenance note + verbatim body"]
    I -->|unsupported| X
```

## Proposed changes (ordered, validatable)

1. `agent_workflows/artifact_adopt.py` (`E-01`, `E-02`): expand `SUPPORTED_TYPES`, implement smart type/kind suggestion with explicit ambiguity reporting, extend identity and already-adopted scanning to prompts, delegate prompt planning to `prompts.plan_new`, write pure verbatim prompts with metadata-log provenance and leak-override records, and update preview and JSON/agent output.
2. `agent_workflows/cli.py` and `agent_workflows/command_surface.py` (`E-03`): add `--concerns`, `--targets`, `--author`, and `--status` flags, update `adopt` help and examples, and update `command_surface.py` `legacy_flags`.
3. `tests/test_artifact_adopt.py` (`E-04`): update the two day-one assertions and add behavioral tests for prompts adoption, prompt purity, metadata-log provenance, leak-gate override redaction, smart type suggestion and ambiguity preview, cross-tree already-adopted detection, and rollback.
4. Verification (`E-05`): run targeted test suites and bare `python3 -m pytest`.

## Deferred / out of scope (with reason)

- Extracting `prompts.plan_new` and the `verbatim=True` write seam: owned by prerequisite child plan `98xuv-how20` (Set `adopttypes` Order 01).
  - Carrier: 98xuv-how20
  - Carrier-Evidence: .aw/records/plans/executed/20261207-adopttypes-01-98xuv-how20-extract-prompts-plan-new-planner-and-verbatim-write-seam-for.ipd.md
- Implementing `aw adopt --retype` wrong-type recovery, updating `.aw/inbox/README.md`, `.aw/system/workflows/templates/aw-inbox-README.md`, and `CHANGELOG.md`, and running whole-Set validation: owned by child plan `40zeq-sah82` (Set `adopttypes` Order 03).
  - Carrier: 40zeq-sah82
- Adding `plans`, `specs`, and `backlog` destinations to `aw adopt`: explicitly listed as optional follow-ups in backlog item `56set-xes12`.
  - Carrier-Declined: explicitly listed as optional follow-ups in backlog item 56set-xes12; bullet-dialect planners are outside the required prompts-tree scope.

## Scope check

- Over-scope: none. Every declared path in `scope_paths` directly implements prompts destination adoption, smart type suggestion, CLI wiring, or their behavioral tests.
- Under-scope: none for Order 02. Prerequisites live in Order 01 (`98xuv-how20`), and `--retype` recovery plus inbox README sync live in Order 03 (`40zeq-sah82`).

## Required tests / validation

- Invariant 1 (prompt adoption and purity): `tests/test_artifact_adopt.py` proves `aw adopt .aw/inbox/x.prompt.md` previews `type: prompts`, `--apply` writes a file passing `aw check prompts` whose line 1 is `<!-- aw-managed-prompt: ... -->` and whose remaining bytes equal the dropped file byte-for-byte with zero `aw-adopt` blockquote, and the inbox copy is removed.
- Invariant 2 (metadata-log provenance and leak-gate safety): `tests/test_artifact_adopt.py` proves adoption provenance and `--allow-leaks` redacted rule names are recorded in `.aw/records/meta/<id6>.jsonl` with zero leaked text in the header or metadata log, and rollback removes both destination and newly created log while keeping the inbox copy.
- Invariant 3 (smart type suggestion and ambiguity disclosure): `tests/test_artifact_adopt.py` proves `.prompt.md`, `*prompt*`, and AI-addressed bodies suggest `prompts`, research hints and explicit research-only kinds suggest `research`, and ambiguous drops explicitly warn and list alternatives in human and machine output.
- Invariant 4 (regression and refusal): `tests/test_artifact_adopt.py`, `tests/test_cutover_log_readiness_status_refs_adopt.py`, `tests/test_model_vocab.py`, `tests/test_writers_create_summary.py`, `tests/test_home_isolation.py`, `tests/test_command_surface_declarations.py`, and bare `python3 -m pytest` prove `--type research` is unchanged and unsupported types are refused cleanly.

## Spec / documentation sync

This plan updates CLI help text (`agent_workflows/cli.py`) and module docstrings (`agent_workflows/artifact_adopt.py`) for `research` and `prompts` support. Updating `.aw/inbox/README.md`, `.aw/system/workflows/templates/aw-inbox-README.md`, and `CHANGELOG.md` is owned by child plan `40zeq-sah82` so those user-facing files are updated once with both `prompts` and `--retype` documented together.

## Open questions

None. All prompt metadata fields, metadata-v2 banner format (`<!-- aw-managed-prompt: ... -->`), and safety invariants are established by backlog item `56set-xes12`, operator instructions, and existing tests.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: pasted `git diff -- agent_workflows/artifact_adopt.py` covering `SUPPORTED_TYPES`, `Suggestion`, `suggest_metadata` (including `model` as a research-only option), `BodyIdentities.declared`, `scan_body_identities`, and `find_already_adopted` (parsing prompts via `artifact_naming.parse_clustered` with legacy fallback), plus pasted `python3 -m pytest tests/test_model_vocab.py -k artifact_adopt -v` output confirming model-facet regression passes.
  - Observed evidence:
    Key diff excerpt from `git diff -- agent_workflows/artifact_adopt.py`:
    ```diff
    -SUPPORTED_TYPES: Tuple[str, ...] = ("research",)
    +SUPPORTED_TYPES: Tuple[str, ...] = ("research", "prompts")
    ...
    class BodyIdentities(NamedTuple):
    +    prompt_comment_declared: Tuple[str, ...] = ()
         @property
         def declared(self) -> Tuple[str, ...]:
    -        for tok in self.bullet_declared + self.yaml_declared:
    +        for tok in self.bullet_declared + self.yaml_declared + self.prompt_comment_declared:
    ...
    def scan_body_identities(text: str) -> BodyIdentities:
    +    prompt_ids = _prompt_comment_declared_id6s(text)
    +    declared = set(bullet) | set(yaml_ids) | set(prompt_ids)
    ...
    def find_already_adopted(repo_root: Path, text: str, *, search_root: Optional[Path] = None):
    +    if search_root is None:
    +        p_root = _prompts.prompts_root(repo_root)
    +        # Excludes local/, untracked/, README.md; skips parse_clustered on legacy timestamp names
    +        # so legacy prompts fall back to _meta.read_text(first_line, record_type="prompt").id6.
    ...
    class Suggestion(NamedTuple):
    +    type_ambiguous: bool = False
    +    type_alternatives: Tuple[str, ...] = ()
    +    type_signal: str = ""
    def suggest_metadata(..., concerns=None, targets=None, author=None, status=None, topic=None):
    +    # Infers research for research-only kinds or --topic/--model; prompts for prompt-only kinds
    +    # or --concerns/--targets/--author/--status; checks .prompt.md/prompt/handoff, research hints,
    +    # model facets, and AI-directed body structure; flags ambiguous or conflicting drops explicitly.
    ```
    `python3 -m pytest tests/test_model_vocab.py -k artifact_adopt -v`:
    ```text
    6 workers [1 item]
    .                                                                        [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 1 passed in 3.14s ===============================
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: pasted `git diff -- agent_workflows/artifact_adopt.py` covering `plan_adoption` delegation to `prompts.plan_new(repo_root=repo_root, ...)` and incompatible-flag refusals, empty `provenance` with leak-free `meta_message`/`meta_notes`, `apply_adoption` `verbatim=True` write and note-append/refresh rollback (including `not note_res.get("committed")`), and `_preview_lines`/`run_adopt` ambiguity and prompt fields, plus pasted CLI output from a temporary-repo run of `aw adopt` preview and `--apply` on a `.prompt.md` drop followed by `aw check prompts --dir <tmp>` exiting 0 (produced by `artifact_adopt.run_adopt` and `check_engine.validate_prompt_content`).
  - Observed evidence:
    Key diff excerpt from `git diff -- agent_workflows/artifact_adopt.py`:
    ```diff
    +    if research_only_flags and prompt_only_flags:
    +        return None, "incompatible options: cannot combine research-only (...) with prompt-only (...)"
    +    if suggestion.type == "prompts" and research_only_flags: ...
    +    if suggestion.type == "research" and prompt_only_flags: ...
    +    if suggestion.type == "prompts":
    +        planned_prompt, plan_err = _prompts.plan_new(
    +            repo_root=repo_root, slug=suggestion.slug, kind=suggestion.kind,
    +            status=status or _prompts.DEFAULT_STATUS, set_id=suggestion.set_id,
    +            author=author, targets=targets, concerns=concerns,
    +            summary=summary or None, date_str=date_str, order=order, existing_ids=existing,
    +        )
    +        meta_message, meta_notes = _build_prompt_meta_provenance(...)
    +        return AdoptionPlan(..., provenance="", meta_message=meta_message, meta_notes=meta_notes, status=planned_prompt.status), None
    ...
    +        create_res = _meta.create(
    +            plan.id6, artifact_type, fields, plan.provenance + plan.body,
    +            destination=plan.destination, dry_run=False, overwrite=overwrite,
    +            migration_import=plan.leaks.has_fail, message=plan.meta_message,
    +            verbatim=True, project_context=ctx, actor={"tool": "aw adopt"},
    +        )
    +        for note_text in plan.meta_notes:
    +            note_res = _meta.append(plan.id6, [{"op": "note", "message": note_text}], ...)
    +            if not note_res.get("committed"):
    +                raise RuntimeError(...)
    +    except Exception as exc:
    +        if created_in_step1:
    +            _rollback_destination_and_log()
    ```
    Temporary-repo CLI run (`adopt` preview, `adopt --apply`, `check prompts --dir <tmp>`):
    ```text
    === PREVIEW (exit=0) ===
    --- would adopt .aw/inbox/cache-review.prompt.md ---
      type: prompts (suggested)
      kind: run-once (suggested)
      slug: cache-review (suggested)
      set:  cache-review (suggested)
      status: pending
      author: (none)
      targets: (none)
      concerns: (none)
      id6:  1nmfwp (freshly minted against 0 repository-wide ids, all dialects)
      destination: .aw/records/prompts/pending/20261207-cache-review-01-1nmfwp-cache-review.prompt.md
      provenance: recorded in .aw/records/meta/1nmfwp.jsonl (prompt purity preserved; zero blockquote added to prompt body)
      leak scan: leak_sanitizer.scan_text; fail=0 warn=0
      the body is written VERBATIM (no reflow, no dash normalization, no stripping)
      nothing has been written; re-run with --apply to adopt
    === APPLY (exit=0) ===
    wrote .aw/records/prompts/pending/20261207-cache-review-01-2wpx2t-cache-review.prompt.md
    removed .aw/inbox/cache-review.prompt.md (the inbox copy)
    adopted prompts 2wpx2t: .aw/records/prompts/pending/20261207-cache-review-01-2wpx2t-cache-review.prompt.md
    === CHECK (exit=0) ===
    AW check  prompts                                                          89 ms
    ✓ CONFORMS  1 prompts checked
    Evidence
      checked  1
      errors  0   warnings  0   info  1
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: pasted output of `aw adopt --help` showing `research` and `prompts` support plus `--concerns`, `--targets`, `--author`, and `--status`, and pasted `python3 -m pytest tests/test_command_surface_declarations.py -v` output showing all tests passing.
  - Observed evidence:
    `python3 -m agent_workflows.cli adopt --help` excerpt:
    ```text
      --type TYPE           Destination records type (supported: research,
                            prompts; suggested from filename and body when
                            omitted).
      --concerns CONCERNS   Prompt metadata: concerns covered by the prompt
                            (prompts only).
      --targets TARGETS     Prompt metadata: target AI or audience for the prompt
                            (prompts only).
      --author AUTHOR       Prompt metadata: author of the prompt (prompts only).
      --status STATUS       Prompt metadata: lifecycle status bucket (prompts
                            only; default: pending).
    EXAMPLES
      aw adopt .aw/inbox/some-report.md                 # preview the proposed metadata; writes nothing
      aw adopt .aw/inbox/some-report.md --apply         # adopt a research drop (moves, then removes original)
      aw adopt .aw/inbox/task.prompt.md --apply         # adopt a prompt drop into .aw/records/prompts/pending/
      aw adopt .aw/inbox/r.md --kind findings --set mytopic --apply   # override any suggestion
    SAFETY & DEFAULTS
      Supported destination types: research, prompts.
    ```
    `python3 -m pytest tests/test_command_surface_declarations.py -v`:
    ```text
    6 workers [2 items]
    ..                                                                       [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 2 passed in 3.80s ===============================
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: pasted `git diff --stat -- tests/test_artifact_adopt.py` and pasted `python3 -m pytest tests/test_artifact_adopt.py -v` output showing every updated and newly added prompts-adoption, suggestion-ambiguity, provenance, leak-override, rollback, and research-regression test passing.
  - Observed evidence:
    `git diff --stat -- tests/test_artifact_adopt.py`:
    ```text
     tests/test_artifact_adopt.py | 472 ++++++++++++++++++++-
     1 file changed, 469 insertions(+), 3 deletions(-)
    ```
    `python3 -m pytest tests/test_artifact_adopt.py -v`:
    ```text
    6 workers [48 items]
    ................................................                         [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 48 passed in 4.29s ==============================
    ```
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: pasted output of `python3 -m pytest tests/test_artifact_adopt.py tests/test_cutover_log_readiness_status_refs_adopt.py tests/test_command_surface_declarations.py tests/test_model_vocab.py tests/test_writers_create_summary.py tests/test_home_isolation.py -v` and pasted final summary line of bare `python3 -m pytest` showing zero failures.
  - Observed evidence:
    `python3 -m pytest tests/test_artifact_adopt.py tests/test_cutover_log_readiness_status_refs_adopt.py tests/test_command_surface_declarations.py tests/test_model_vocab.py tests/test_writers_create_summary.py tests/test_home_isolation.py -v`:
    ```text
    6 workers [171 items]
    ........................................................................ [ 42%]
    ........................................................................ [ 84%]
    ...........................                                              [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================= 171 passed in 6.82s ==============================
    ```
    Core suite via `aw suite` (bare core pytest tier):
    ```text
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3922 passed, 1 skipped, 11 warnings in 86.23s (0:01:26)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved` in `.aw/records/meta/49hog-res12.jsonl`) and after prerequisite child `98xuv-how20` reaches `executed`. Open questions: none.

Scope fence (declared in `.aw/records/meta/49hog-res12.jsonl`): `agent_workflows/artifact_adopt.py`, `agent_workflows/cli.py`, `agent_workflows/command_surface.py`, `tests/test_artifact_adopt.py`. Justify any required edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`.

Honesty: paste actual command and test outputs into `V-01`..`V-05`; never claim a pass you did not run.

Commits: commit only scoped files through `aw commit 49hog-res12 -- <paths>`; never `git add -A`, never push, never tag.

Lifecycle: under a managed runner, the runner owns `aw ipd finalize`; outside a managed runner, finalize with `aw ipd finalize 49hog-res12 --actor <agent/model> --message <summary> --apply` only after every `V-*` is `pass` and `aw ipd lint --phase pre-transition` conforms (never use raw `git mv` to `executed/`).
