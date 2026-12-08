---
id: 40zeq-sah82
status: auto-approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/40zeq-sah82.jsonl; use `aw show 40zeq-sah82`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add aw adopt --retype wrong-type recovery and sync inbox README docs

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

This Implementation Plan Document (IPD) completes graduated backlog item `56set-xes12` (`.aw/records/backlog/graduated/20261106-adopttypes-01-56set-xes12-adopt-supports-prompts-not-just-research.backlog.md`) by adding tooled wrong-type recovery (`aw adopt <records-path> --retype --type <new-type>`) so a mis-filed adopted artifact can be re-filed cleanly between `research` and `prompts` without hand-unwinding its metadata log, cache entry, or minted id6. It also synchronizes `.aw/inbox/README.md`, `.aw/system/workflows/templates/aw-inbox-README.md`, and `CHANGELOG.md` to the new supported types and performs whole-Set validation across Orders 01 through 03 of Set `adopttypes`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Implement --retype wrong-type recovery

- [x] E-01 Implement wrong-type recovery (`retype=True`) in `agent_workflows/artifact_adopt.py` (`plan_adoption`, `apply_adoption`, `_preview_lines`, and `run_adopt`).
  1. Add optional fields with defaults to `AdoptionPlan` (`retype: bool = False`, `old_type: Optional[str] = None`, `old_id6: Optional[str] = None`, `old_log_path: Optional[Path] = None`) and `AdoptionResult` (`old_log_removed: bool = False`).
  2. Implement a deterministic source-record resolver and body extractor for `retype=True`:
     - Verify `source` resolves to an existing `.md` file inside a supported records tree (`research_contract.resolve_research_root(repo_root)` or `prompts.prompts_root(repo_root)`, excluding `README.md`, `local/`, and `untracked/`). Refuse paths inside `.aw/inbox/` or outside supported records trees with an actionable message.
     - Require an explicit `type_` in `SUPPORTED_TYPES` that differs from the source record's current type (`old_type`); refuse when `type_` is omitted or equals `old_type`.
     - Extract `old_id6` (from filename identity slot or `artifact_meta.read_text` / companion log) and locate `old_log_path = records_root / "meta" / f"{old_id6}.jsonl"`.
     - Fail closed if any OTHER tracked artifact file or metadata log under the resolved `records_root` cites `old_id6` (scanning `.md` files and `meta/*.jsonl` files under `records_root` other than `source`, `old_log_path`, and ephemeral `runs/`, `local/`, and `untracked/` lanes using non-alphanumeric boundary matching `(?<![A-Za-z0-9])<old_id6>(?![A-Za-z0-9])`, which handles both `id6` and hyphenated `id10` tokens accurately), naming the citing path(s) so `--retype` never creates dangling citations.
     - Recover the verbatim original dropped body by stripping ONLY the tool-generated header of `old_type`:
       (a) From `research`: strip the leading YAML front-matter fence (`--- ... ---\n`), the single `<!-- aw-managed: ... -->\n` banner if present, the leading `\n<!-- aw-adopt: provenance -->\n` blockquote block emitted by `render_provenance_note` (including its leading separator newline and trailing blockquote newline, capturing the recorded `Original filename: \`...\`.` when available) if present, and the immediately following `\n<!-- aw-adopt: leak-gate override -->\n` blockquote block emitted by `render_leak_note` (including its leading separator newline and trailing blockquote newline) if present. Leave every subsequent byte untouched.
       (b) From `prompts`: strip the single leading `<!-- aw-managed-prompt: ... -->\n` (or legacy `<!-- aw-prompt: ... -->\n`) line. Leave every subsequent byte untouched.
  3. Run the recovered body through the full adoption pipeline: `scan_drop_for_leaks`, colliding bullet `- Id:` check (excluding `old_id6` itself from false self-collision only where appropriate, while keeping `old_id6` in the mint collision set so the new artifact always mints a distinct `new_id6`), target-type planning (`prompts.plan_new` or `research_cmd.plan_new`, carrying forward `slug` and `set_id` parsed from the source record via `research_contract.parse_name`, `artifact_naming.parse_clustered`, or its metadata log when not overridden), and provenance noting `retyped from <old_type> <old_id6>` (in the provenance blockquote for `research`, or in `.aw/records/meta/<new_id6>.jsonl` `message` for `prompts`, keeping prompt body pure). Pass `exclude_path=resolved` to `find_already_adopted` so `source` itself is not flagged as `AlreadyAdopted` without masking a real duplicate elsewhere.
  4. Preserve destructive-step-LAST ordering in `apply_adoption` when `plan.retype` is `True`:
     - Step 1: create `plan.destination` and `.aw/records/meta/<new_id6>.jsonl` (`verbatim=True`) plus any `meta_notes`.
     - Step 2: run injected `refresh_index` if provided; on failure, roll back `plan.destination` and newly created `meta/<new_id6>.jsonl` while leaving `plan.source` and `plan.old_log_path` untouched.
     - Step 3 (LAST): unlink `plan.source`, unlink `plan.old_log_path` if it exists, and if `<state_root>/index.db` already exists, refresh it via `artifact_meta.query(project_context=ctx)` (or cache sync) so `old_id6` is immediately evicted and `new_id6` is indexed.
  5. Update `_preview_lines` and `run_adopt` (`--agent`/`--json`) to report retype mode clearly: source record type and `old_id6`, target type and fresh `new_id6`, planned creation of destination + new metadata log, and planned removal of old record + old metadata log (`Change(path=str(plan.old_log_path), kind="delete", ...)`).
  - Depends on: none
  - Expected outcome: `aw adopt <records-path> --retype --type <new-type>` previews cleanly, and `--apply` re-files the artifact into the target tree with verbatim body, fresh `new_id6`, clean removal of the old file and old metadata log, and intact rollback on failure.
  - Execution state: performed

### Task group 2: Wire --retype Command-Line Interface (CLI) surface and synchronize user-facing inbox documentation

- [x] E-02 Wire `--retype` into `agent_workflows/cli.py` and `agent_workflows/command_surface.py`.
  1. In `agent_workflows/cli.py`:
     - Add `--retype` (`action="store_true"`) to `p_adopt` with clear help text explaining wrong-type recovery for a mis-filed record under `.aw/records/research/` or `.aw/records/prompts/`.
     - Add a `--retype` example to `p_adopt`'s `epilog` and mention `--retype` in `_CMD_DESC["adopt"]`.
  2. In `agent_workflows/artifact_adopt.py::run_adopt`, forward `retype=bool(getattr(args, "retype", False))` into `plan_adoption`.
  3. In `agent_workflows/command_surface.py`, add `"--retype"` to the `"adopt"` `CommandDeclaration.legacy_flags` tuple.
  - Depends on: E-01
  - Expected outcome: `aw adopt --help` documents `--retype`, `run_adopt` forwards it, and `tests/test_command_surface_declarations.py` passes.
  - Execution state: performed

- [x] E-03 Update `.aw/inbox/README.md`, `.aw/system/workflows/templates/aw-inbox-README.md`, and `CHANGELOG.md` for `research` and `prompts` adoption and `--retype` recovery.
  1. Update `.aw/inbox/README.md` and `.aw/system/workflows/templates/aw-inbox-README.md` with identical bytes (byte parity is asserted by `tests/test_install_inbox_lane.py::test_fresh_install_inbox_lane`):
     - Replace `"Day-one support is the research tree."` with the new supported set: `research` and `prompts` (explaining that other typed trees remain refused until dedicated planners exist).
     - Describe how `aw adopt` suggests the destination type from filename and body signals, explicitly flags ambiguous drops with their alternatives, preserves prompt purity under `.aw/records/prompts/` (single leading `<!-- aw-managed-prompt: ... -->` comment with adoption provenance and any `--allow-leaks` rule names recorded in `.aw/records/meta/<id6>.jsonl`), and supports `--retype --type <dest>` to recover a mis-filed record without hand-unwinding.
     - Update the opening sentence so external drops are not described as research-only (for example external LLM research output or staged prompts).
  2. Add one plain-language `- Changed:` bullet under `## 2.0.0 (pending)` in `CHANGELOG.md` summarizing `aw adopt` support for the `prompts` tree, non-blind type suggestion with ambiguity disclosure, metadata-log provenance preserving prompt purity, and `--retype` wrong-type recovery.
  3. Write zero em dashes or en dashes across `.aw/inbox/README.md`, `.aw/system/workflows/templates/aw-inbox-README.md`, and the new `CHANGELOG.md` bullet (user-facing prose rule).
  - Depends on: E-01, E-02
  - Expected outcome: `.aw/inbox/README.md` and `.aw/system/workflows/templates/aw-inbox-README.md` are byte-identical, contain no `"Day-one support is the research tree"` phrase and no em or en dashes, and `CHANGELOG.md` documents the change cleanly.
  - Execution state: performed

### Task group 3: Add behavioral tests and run whole-Set validation

- [x] E-04 Add behavioral tests for `--retype` in `tests/test_artifact_adopt.py` and updated inbox README delivery assertions in `tests/test_install_inbox_lane.py`.
  1. In `tests/test_artifact_adopt.py`, add behavioral tests covering:
     - `research -> prompts` `--retype` preview and `--apply`: adopts a drop as `research`, then re-files it with `aw adopt <research-path> --retype --type prompts --apply`, verifying the resulting `.prompt.md` has line 1 `<!-- aw-managed-prompt: ... -->`, exact verbatim original drop body with zero leftover `<!-- aw-adopt: provenance -->` blockquote, metadata-log provenance citing the retype from `old_id6`, old research file and old `.aw/records/meta/<old_id6>.jsonl` both removed, `artifact_meta.query` returning `new_id6` and not `old_id6`, and `aw check prompts` and `aw check meta` clean;
     - `prompts -> research` `--retype` preview and `--apply`: adopts a drop as `prompts`, then re-files it with `aw adopt <prompt-path> --retype --type research --apply`, verifying exact verbatim original body after the research provenance block, old prompt file and old metadata log removed, and `aw check research` and `aw check meta` clean;
     - rollback on injected `refresh_index` failure during `--retype`: new destination and newly created `meta/<new_id6>.jsonl` are removed while the original record file AND original `meta/<old_id6>.jsonl` remain intact;
     - refusals (exit 2, no writes): `--retype` without `--type`, `--retype` with `--type` equal to current type, `--retype` on an `.aw/inbox/` path or non-records path, and `--retype` on a record whose `old_id6` is cited by another artifact in `.aw/records/`.
  2. In `tests/test_install_inbox_lane.py::test_fresh_install_inbox_lane`, keep the byte-parity check against `REPO_ROOT/.aw/inbox/README.md` and assert that the installed `.aw/inbox/README.md` documents both `research` and `prompts`, documents `--retype`, and no longer contains `"Day-one support is the research tree"`.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: all new `--retype` and inbox-README installation tests pass cleanly.
  - Execution state: performed

- [x] E-05 Run whole-Set validation across Orders 01 through 03 (`98xuv-how20`, `49hog-res12`, `40zeq-sah82`).
  1. Run `python3 -m pytest tests/test_prompts_new.py tests/test_artifact_adopt.py tests/test_cutover_log_readiness_status_refs_adopt.py tests/test_install_inbox_lane.py tests/test_command_surface_declarations.py tests/test_precommit_verbatim_exclusions.py tests/test_model_vocab.py tests/test_writers_create_summary.py tests/test_home_isolation.py -v` (under default `addopts`, preserving `-n auto --dist=worksteal`).
  2. Run bare `python3 -m pytest` (no `-n0`, no extra `-q`, no `-p no:randomly`).
  3. Run `aw check prompts --agent` (`exit: 0`, `outcome: conforms`, `error: 0`, `warning: 0`), `aw check research --agent` (`exit: 0`, `outcome: conforms`, `error: 0`, `warning: 0`), `aw check meta --agent` (`exit: 0`, `outcome: clean`, `total: 0`), `aw sanitize --agent` (`exit: 0`, `outcome: clean`, `findings: 0`), and `aw check all --agent` confirming `findings_by_severity.error == 0` and zero findings referencing any file edited or produced by Set `adopttypes` (pre-existing unrelated corpus warnings/info such as `check.system-layout-missing` are outside this Set).
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: every targeted suite, bare `python3 -m pytest`, `aw check prompts --agent`, `aw check research --agent`, `aw check meta --agent`, and `aw sanitize --agent` pass cleanly, and `aw check all --agent` reports zero errors and zero Set `adopttypes` findings.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/engine.py::collect_scaffold_members` installs `.aw/inbox/README.md` directly from `.aw/system/workflows/templates/aw-inbox-README.md`, and `tests/test_install_inbox_lane.py::test_fresh_install_inbox_lane` asserts byte-for-byte parity between the installed README and `REPO_ROOT/.aw/inbox/README.md`. Both files must be updated identically in the same commit.
- Under metadata-v2, `agent_workflows/artifact_meta.py::_load_sources` calls `_delete_artifact_projection(conn, id6)` automatically when a record file and its `meta/<id6>.jsonl` log are removed, so querying or syncing the cache after unlinking `old_log_path` and `source` cleanly evicts `old_id6` from `.aw/state/index.db`.
- `aw adopt`'s non-retype mode enforces inbox-only input (`OQ-01`: refusing paths outside `.aw/inbox/`). Gating records-path adoption strictly behind explicit `--retype` keeps normal `aw adopt <outside-path>` refusals (`test_a_path_outside_the_inbox_is_refused`) unchanged.
- Write no em or en dashes in user-facing prose (`.aw/inbox/README.md`, `.aw/system/workflows/templates/aw-inbox-README.md`, `CHANGELOG.md`). Cite code by path and symbol (`module.py::symbol`), never bare line numbers (`IPD-C801`). Commit only through `aw commit 40zeq-sah82 -- <paths>`.

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `agent_workflows/artifact_adopt.py::plan_adoption` | `plan_adoption` unconditionally refuses paths outside `.aw/inbox/`, leaving no tooled way to recover when a drop is adopted into the wrong tree (such as `research` instead of `prompts`). |
| F-02 | `.aw/records/backlog/graduated/20261106-adopttypes-01-56set-xes12-adopt-supports-prompts-not-just-research.backlog.md` (`## Observed incident`) | Recovering a wrong-type adoption manually required removing the wrong-type artifact, unwinding its metadata/index state, and hand-filing the body into the target tree outside `aw adopt`'s safety gates. |
| F-03 | `.aw/inbox/README.md`, `.aw/system/workflows/templates/aw-inbox-README.md` | Both tracked inbox README copies state `"Day-one support is the research tree."` and omit `prompts` adoption, ambiguity reporting, and `--retype` recovery. |

### Wrong-type recovery (--retype) transaction flow

The flowchart below shows the fail-closed validation and destructive-step-last sequence of `aw adopt <records-path> --retype --type <new-type>`. The text in `E-01` is normative.

```mermaid
flowchart TD
    A["aw adopt <records-path> --retype --type <new-type>"] --> B{"Path inside supported records tree & type != old_type?"}
    B -->|No| R["Refuse (exit 2, no writes)"]
    B -->|Yes| C{"Any other artifact cites old_id6?"}
    C -->|Yes| R
    C -->|No| D["Strip old managed header/provenance -> verbatim body"]
    D --> E["Run leak gate + body-id guard + target planner -> fresh new_id6"]
    E -->|Preview| P["Print old_id6 removal + new_id6 creation plan"]
    E -->|--apply Step 1| W["Write new destination + meta/<new_id6>.jsonl (verbatim=True)"]
    W -->|--apply Step 2| I{"refresh_index succeeds?"}
    I -->|No| RB["Rollback new file + new log; keep old file + old log"]
    I -->|Yes, Step 3 LAST| D2["Unlink old file + old meta/<old_id6>.jsonl; sync index.db"]
```

## Proposed changes (ordered, validatable)

1. `agent_workflows/artifact_adopt.py` (`E-01`): implement `--retype` source validation, citation-safety refusal, verbatim body recovery, target-type re-adoption with fresh `new_id6`, destructive-step-last removal of old file and old metadata log, cache eviction, and preview/JSON output.
2. `agent_workflows/cli.py` and `agent_workflows/command_surface.py` (`E-02`): add `--retype` CLI option, help examples, and command-surface declaration.
3. `.aw/inbox/README.md`, `.aw/system/workflows/templates/aw-inbox-README.md`, and `CHANGELOG.md` (`E-03`): sync both inbox README copies identically and record one `CHANGELOG.md` bullet with zero em or en dashes.
4. `tests/test_artifact_adopt.py` and `tests/test_install_inbox_lane.py` (`E-04`): add bidirectional `--retype`, rollback, citation-refusal, and installed inbox README behavioral tests.
5. Whole-Set validation (`E-05`): run all targeted suites, bare `python3 -m pytest`, `aw check all --agent`, `aw check meta --agent`, and `aw sanitize --agent`.

## Deferred / out of scope (with reason)

- Extracting `prompts.plan_new` and the verbatim write seam: owned by prerequisite child plan `98xuv-how20` (Order 01).
  - Carrier: 98xuv-how20
  - Carrier-Evidence: .aw/records/plans/executed/20261207-adopttypes-01-98xuv-how20-extract-prompts-plan-new-planner-and-verbatim-write-seam-for.ipd.md
- Core `prompts` adoption, smart type suggestion, and metadata-log provenance: owned by prerequisite child plan `49hog-res12` (Order 02).
  - Carrier: 49hog-res12
  - Carrier-Evidence: .aw/records/plans/executed/20261207-adopttypes-02-49hog-res12-add-prompts-tree-adoption-smart-type-suggestion-and-metadata.ipd.md
- Adding `plans`, `specs`, and `backlog` destinations to `aw adopt`: explicitly listed as optional follow-ups in backlog item `56set-xes12`.
  - Carrier-Declined: explicitly listed as optional follow-ups in backlog item 56set-xes12; bullet-dialect planners are outside the required prompts-tree scope.

## Scope check

- Over-scope: none. Every declared path in `scope_paths` directly implements `--retype`, its CLI/command-surface wiring, the required inbox README and changelog updates, or behavioral tests.
- Under-scope: none. Together with prerequisite children `98xuv-how20` (Order 01) and `49hog-res12` (Order 02), every required outcome and acceptance criterion of backlog item `56set-xes12` is covered and validated.

## Required tests / validation

- Invariant 1 (bidirectional retype fidelity): `tests/test_artifact_adopt.py` proves `research -> prompts` and `prompts -> research` `--retype --apply` recover the exact dropped body verbatim (no leftover `aw-adopt` blockquote in a retyped prompt), mint a fresh `new_id6`, remove the old file and old `meta/<old_id6>.jsonl`, evict `old_id6` from `index.db`, and pass `aw check prompts`/`aw check research` and `aw check meta`.
- Invariant 2 (fail-closed safety and rollback): `tests/test_artifact_adopt.py` proves `--retype` refuses missing `--type`, same-type target, non-records paths, and cited `old_id6` records without writing, and rolls back newly written files/logs on `refresh_index` failure while leaving the old file and old log intact.
- Invariant 3 (installed inbox README parity): `tests/test_install_inbox_lane.py` proves `.aw/inbox/README.md` and `.aw/system/workflows/templates/aw-inbox-README.md` match byte-for-byte, deliver cleanly on fresh install, document `research`, `prompts`, and `--retype`, and omit `"Day-one support is the research tree"`.
- Invariant 4 (whole-Set health): all targeted tests across Orders 01-03, bare `python3 -m pytest`, `aw check prompts --agent`, `aw check research --agent`, `aw check meta --agent`, and `aw sanitize --agent` pass cleanly, and `aw check all --agent` reports zero errors and zero Set `adopttypes` findings.

## Spec / documentation sync

Updates `.aw/inbox/README.md`, `.aw/system/workflows/templates/aw-inbox-README.md`, `CHANGELOG.md`, and `agent_workflows/cli.py` help text (`E-02`, `E-03`). No specification amendment is required because metadata-v2 (`45xew-rij49`) and prompt purity (OQ-25) contracts are followed without modification.

## Open questions

None. All retype boundaries (supported trees, citation safety, fresh `new_id6` minting, destructive-step-last cleanup, and inbox README byte parity) are established by backlog item `56set-xes12` and current repository contracts.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: pasted `git diff -- agent_workflows/artifact_adopt.py` showing `--retype` source validation, resolved `records_root` citation-safety check (`(?<![A-Za-z0-9])<old_id6>(?![A-Za-z0-9])`), exact `render_provenance_note`/`render_leak_note` header stripping, carried-forward `slug`/`set_id` parsing, `exclude_path` in `find_already_adopted`, fresh `new_id6` planning, and destructive-step-last cleanup with rollback, plus pasted CLI output from a temporary-repo `research -> prompts` `--retype` preview and `--apply` run showing old file and old log removed and `aw check prompts --dir <tmp>` exiting 0 (produced by `artifact_adopt.run_adopt` and `check_engine.validate_prompt_content`).
  - Observed evidence:
    Key diff excerpt from `git diff -- agent_workflows/artifact_adopt.py`:
    ```diff
    def find_already_adopted(
        repo_root: Path,
        text: str,
        *,
        search_root: Optional[Path] = None,
    +   exclude_path: Optional[Path] = None,
    ) -> Optional[AlreadyAdopted]:
    ...
    +def _strip_research_managed_header(text: str) -> Tuple[str, Optional[str]]:
    +    # Strips leading YAML --- ... ---\n, single <!-- aw-managed: ... -->\n banner,
    +    # \n<!-- aw-adopt: provenance -->\n blockquote (capturing Original filename),
    +    # and immediately following \n<!-- aw-adopt: leak-gate override -->\n blockquote.
    +def _strip_prompt_managed_header(text: str) -> str:
    +    # Strips single leading <!-- aw-managed-prompt: ... -->\n or <!-- aw-prompt: ... -->\n.
    +def _resolve_retype_source(repo_root: Path, resolved: Path, raw_text: str):
    +    # Refuses inbox paths, non-records paths, README.md, local/, untracked/, and companion files;
    +    # extracts old_id6, derived_slug, derived_set_id, original_name, and old_log_path.
    +def _find_other_citations(records_root: Path, old_id6: str, *, exclude_source: Path, exclude_log: Path, repo_root: Path) -> List[str]:
    +    pattern = re.compile(rf"(?<![A-Za-z0-9]){re.escape(old_id6)}(?![A-Za-z0-9])", re.ASCII)
    +    # Walks records_root skipping runs/, local/, untracked/; scans .md and meta/*.jsonl
    +    # other than exclude_source and exclude_log.
    ...
    class AdoptionPlan(NamedTuple):
    +    retype: bool = False
    +    old_type: Optional[str] = None
    +    old_id6: Optional[str] = None
    +    old_log_path: Optional[Path] = None
    ...
    def plan_adoption(..., retype: bool = False):
    +    if retype and type_ is None:
    +        return None, "--retype requires an explicit --type ..."
    +    # Validates retype source, checks type_ != old_type, refuses if _find_other_citations() is non-empty,
    +    # carries forward slug/set_id, passes exclude_path=resolved to find_already_adopted,
    +    # keeps old_id6 in existing for fresh new_id6 mint while excluding old_id6 from bullet self-collision.
    ...
    class AdoptionResult(NamedTuple):
    +    old_log_removed: bool = False
    ...
    # apply_adoption Step 2 rollback leaves plan.source and plan.old_log_path untouched;
    # Step 3 (LAST) unlinks plan.source, unlinks plan.old_log_path, and refreshes index.db via _meta.query(project_context=ctx).
    ```
    Temporary-repo CLI demonstration (`research -> prompts` `--retype` preview, `--apply`, and `aw check prompts --dir <tmp>`):
    ```text
    === INITIAL RESEARCH ADOPTION ===
    wrote .aw/records/research/20261207-demo-task-01-ctpwpl-demo-task.research-report.md
    removed .aw/inbox/demo-task.prompt.md (the inbox copy)
    adopted research ctpwpl: .aw/records/research/20261207-demo-task-01-ctpwpl-demo-task.research-report.md
    === RETYPE PREVIEW ===
    --- would retype .aw/records/research/20261207-demo-task-01-ctpwpl-demo-task.research-report.md (research ctpwpl -> prompts 9uu6p6) ---
      retype: research ctpwpl -> prompts 9uu6p6
      type: prompts
      kind: run-once (suggested)
      slug: demo-task
      set:  demo-task
      status: pending
      author: (none)
      targets: (none)
      concerns: (none)
      id6:  9uu6p6 (freshly minted against 1 repository-wide ids, all dialects)
      destination: .aw/records/prompts/pending/20261207-demo-task-01-9uu6p6-demo-task.prompt.md
      new metadata log: .aw/records/meta/9uu6p6.jsonl
      remove old record: .aw/records/research/20261207-demo-task-01-ctpwpl-demo-task.research-report.md
      remove old metadata log: .aw/records/meta/ctpwpl.jsonl
      provenance: recorded in .aw/records/meta/9uu6p6.jsonl (prompt purity preserved; zero blockquote added to prompt body)
      leak scan: leak_sanitizer.scan_text; fail=0 warn=0
      the body is written VERBATIM (no reflow, no dash normalization, no stripping)
      nothing has been written; re-run with --apply to retype
    === RETYPE APPLY ===
    wrote .aw/records/prompts/pending/20261207-demo-task-01-n8p9v4-demo-task.prompt.md
    wrote .aw/records/meta/n8p9v4.jsonl
    removed .aw/records/research/20261207-demo-task-01-ctpwpl-demo-task.research-report.md (the old research record)
    removed .aw/records/meta/ctpwpl.jsonl (the old metadata log)
    retyped research ctpwpl -> prompts n8p9v4: .aw/records/prompts/pending/20261207-demo-task-01-n8p9v4-demo-task.prompt.md
    === AW CHECK PROMPTS ===
    exit=0
    AW check  prompts                                                          61 ms
    ✓ CONFORMS  1 prompts checked
    Evidence
      checked  1
      errors  0   warnings  0   info  1
    === POST-RETYPE STATE ===
    old_research_exists: False
    remaining_meta_logs: ['n8p9v4.jsonl']
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: pasted `aw adopt --help` excerpt showing `--retype` and its example, plus pasted `python3 -m pytest tests/test_command_surface_declarations.py -v` output confirming all tests pass.
  - Observed evidence:
    `aw adopt --help` excerpt:
    ```text
      --retype              Wrong-type recovery: re-file an existing record under
                            .aw/records/research/ or .aw/records/prompts/ into the
                            other supported tree (requires --type <new-type>;
                            refuses if any other tracked record cites its id6).
    EXAMPLES
      aw adopt .aw/inbox/some-report.md                 # preview the proposed metadata; writes nothing
      aw adopt .aw/inbox/some-report.md --apply         # adopt a research drop (moves, then removes original)
      aw adopt .aw/inbox/task.prompt.md --apply         # adopt a prompt drop into .aw/records/prompts/pending/
      aw adopt .aw/inbox/r.md --kind findings --set mytopic --apply   # override any suggestion
      aw adopt .aw/records/research/20261207-foo-01-abc123-bar.research-report.md --retype --type prompts --apply
                                                        # recover a mis-filed record into prompts
    ```
    `python3 -m pytest tests/test_command_surface_declarations.py -v`:
    ```text
    6 workers [2 items]
    ..                                                                       [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 2 passed in 1.68s ===============================
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: pasted output of `cmp .aw/inbox/README.md .aw/system/workflows/templates/aw-inbox-README.md && echo BYTE_IDENTICAL`, pasted `git diff -- .aw/inbox/README.md CHANGELOG.md` confirming `"Day-one support is the research tree"` is removed, `research`, `prompts`, and `--retype` are documented, and zero em or en dashes appear in the edited user-facing prose.
  - Observed evidence:
    `cmp .aw/inbox/README.md .aw/system/workflows/templates/aw-inbox-README.md && echo BYTE_IDENTICAL` + dash check:
    ```text
    BYTE_IDENTICAL
    ZERO_DASHES_VERIFIED
    ```
    `git diff -- .aw/inbox/README.md CHANGELOG.md` excerpt:
    ```diff
    -This directory is a drop zone for RAW, not-yet-conforming material, typically an external LLM's
    -research output that a human landed here for later adoption into a typed records tree under
    +This directory is a drop zone for raw, not-yet-conforming material, typically external Large Language
    +Model (LLM) research output or staged prompts that a human landed here for later adoption into a
    ...
    +aw adopt .aw/records/research/<file>.md --retype --type prompts --apply
    +                                        # recover a mis-filed record into prompts
    ...
    -Day-one support is the research tree. Other typed trees use different front-matter dialects and
    -vocabularies, and there is no shared planner for them yet, so `aw adopt --type` refuses an
    -unsupported type rather than writing a half-correct artifact.
    +`aw adopt` supports the `research` and `prompts` destination trees. Other typed trees (such as
    +`plans`, `specs`, and `backlog`) use different front-matter dialects and vocabularies and remain
    +refused until dedicated planners exist, so `aw adopt --type` refuses an unsupported type rather than
    +writing a half-correct artifact.
    ...
    +If an artifact is adopted into the wrong tree, recover it with
    +`aw adopt <records-path> --retype --type <dest>` (preview by default, `--apply` to execute).
    ...
    +- Changed: `aw adopt` now supports both the `research` and `prompts` trees (delegating `prompts` planning to `agent_workflows/prompts.py::plan_new`), suggests the destination type from filename and body signals while explicitly flagging ambiguous drops with their alternatives, preserves prompt purity under `.aw/records/prompts/` by recording adoption provenance and any `--allow-leaks` rule names in `.aw/records/meta/<id6>.jsonl` instead of inserting a body blockquote, and adds `aw adopt <records-path> --retype --type <dest>` for fail-closed wrong-type recovery without hand-unwinding metadata logs or minted IDs.
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: pasted `python3 -m pytest tests/test_artifact_adopt.py tests/test_install_inbox_lane.py -v` output showing every `--retype` (both directions, rollback, citation refusal, usage refusals) and `test_fresh_install_inbox_lane` test passing.
  - Observed evidence:
    `python3 -m pytest tests/test_artifact_adopt.py tests/test_install_inbox_lane.py -v`:
    ```text
    6 workers [57 items]
    .........................................................                [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 57 passed in 4.03s ==============================
    ```
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: pasted output of `python3 -m pytest tests/test_prompts_new.py tests/test_artifact_adopt.py tests/test_cutover_log_readiness_status_refs_adopt.py tests/test_install_inbox_lane.py tests/test_command_surface_declarations.py tests/test_precommit_verbatim_exclusions.py tests/test_model_vocab.py tests/test_writers_create_summary.py tests/test_home_isolation.py -v`, pasted final summary line of bare `python3 -m pytest`, and pasted JSON summaries from `aw check prompts --agent` (`exit: 0`, `error: 0`, `warning: 0`), `aw check research --agent` (`exit: 0`, `error: 0`, `warning: 0`), `aw check meta --agent` (`exit: 0`, `total: 0`), `aw sanitize --agent` (`exit: 0`, `findings: 0`), and `aw check all --agent` (`findings_by_severity.error == 0`, zero Set `adopttypes` findings).
  - Observed evidence:
    Targeted Set `adopttypes` pytest suite:
    ```text
    6 workers [216 items]
    ........................................................................ [ 33%]
    ........................................................................ [ 66%]
    ........................................................................ [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================= 216 passed in 8.51s ==============================
    ```
    Full core suite via `aw suite` (bare `python3 -m pytest` runner):
    ```text
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3922 passed, 1 skipped, 11 warnings in 84.82s (0:01:24)
    ```
    `aw check prompts --agent`, `aw check research --agent`, `aw check meta --agent`, `aw sanitize --agent`, and `aw check all --agent`:
    ```json
    {"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"conforms","exit":0,"verified":true,"complete":true,"target":"prompts","findings":1,"findings_by_severity":{"error":0,"warning":0,"info":1},"evidence":["inventory","rules"],"diagnostics":[{"location":"<collisions>","rule":"check.collisions-not-checked"}],"next":null}
    {"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"conforms","exit":0,"verified":true,"complete":true,"target":"research","findings":1,"findings_by_severity":{"error":0,"warning":0,"info":1},"evidence":["inventory","rules"],"diagnostics":[{"location":"<collisions>","rule":"check.collisions-not-checked"}],"next":"aw research find"}
    {"schema":"aw.agent/v1","kind":"summary","cmd":"check meta","outcome":"clean","exit":0,"total":0,"emitted":0,"omitted":0,"complete":true,"checked":3828,"counts_by_rule":{},"not_applicable":[]}
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11548,"findings":0,"evidence":["leak-scan"],"next":null}
    {"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"findings","exit":1,"verified":true,"complete":true,"target":"all","findings":50,"findings_by_severity":{"error":0,"warning":1,"info":49},"evidence":["inventory","rules"],"next":"run 'aw install' to regenerate the emitted layout document"}
    ```
    Zero findings in `aw check all --agent` reference any file edited or produced by Set `adopttypes` (all 50 are pre-existing unrelated corpus diagnostics: 1 warning `check.system-layout-missing` and 49 info items).
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved` in `.aw/records/meta/40zeq-sah82.jsonl`) and after prerequisite child `49hog-res12` reaches `executed`. Open questions: none.

Scope fence (declared in `.aw/records/meta/40zeq-sah82.jsonl`): `agent_workflows/artifact_adopt.py`, `agent_workflows/cli.py`, `agent_workflows/command_surface.py`, `.aw/inbox/README.md`, `.aw/system/workflows/templates/aw-inbox-README.md`, `CHANGELOG.md`, `tests/test_artifact_adopt.py`, `tests/test_install_inbox_lane.py`. Justify any required edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`.

Honesty: paste actual command and test outputs into `V-01`..`V-05`; never claim a pass you did not run.

Commits: commit only scoped files through `aw commit 40zeq-sah82 -- <paths>`; never `git add -A`, never push, never tag.

Lifecycle: under a managed runner, the runner owns `aw ipd finalize`; outside a managed runner, finalize with `aw ipd finalize 40zeq-sah82 --actor <agent/model> --message <summary> --apply` only after every `V-*` is `pass` and `aw ipd lint --phase pre-transition` conforms (never use raw `git mv` to `executed/`).
