---
id: 45qob-cuk24
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/45qob-cuk24.jsonl; use `aw show 45qob-cuk24`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Wire normalized artifact selectors into runner CLIs, shell completions, and docs

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

Complete Set `selectors` by wiring the normalized artifact selector flags into the `aw oc run`/`review` and `aw agy run`/`review` queue builders, moving `aw agy exec -p` to `--prompt`, updating shell completions, command declarations, and docs, and running whole-Set cross-command parity verification (spec `12com-duv52` R-05, R-06, AC-03).

## Scope

Add one queue-filter seam in `agent_workflows/runner_shared.py::_initialize_run_core_once` that narrows the expanded selection with `selectors.filter_records`; register `selectors.add_selector_args(start, include_types=False)` on the `start` subparser of both drivers (`agent_workflows/oc_runipd.py`, `agent_workflows/agy_runipd.py`), keeping the runner's own run-type `--type` (spec `76hik-sih74` Section 2.1); drop `-p` from `aw agy exec` (`agent_workflows/agy_run.py`, its tests, and `tools/README.md`); extend `agent_workflows/completion.py::_is_status_position` for `--not-status`, runner leaves, and the other artifact-selecting commands (relying on the already-shipped `_attach_delegated_subtrees` for runner flag completion), and update stale `legacy_flags` in `agent_workflows/command_surface.py`; amend spec `12com-duv52` R-06/AC-03 for the runner type exception and record the note via `aw specs note`; document the selector flags in `docs/cli-output-contract.md` Section 16 and `CHANGELOG.md`; add whole-Set parity tests. EXCLUDES verb-first top-level commands (`cliverbs` Set), every non-runner command surface (owned by `13nor-yaz62`), and `tests/test_record_builder_slow.py` (owned by `13nor-yaz62` E-04).

## Goal

Finish normalizing artifact selectors for the runner commands: `aw oc run`/`review` and `aw agy run`/`review` narrow the queue they build with the same selector flags `aw att` and `aw find` use, `aw agy exec` stops claiming `-p`, shell completion offers status values for `--not-status` and the runner/selector leaves alongside the delegated runner flags, and the docs describe the selector grammar once. Then verify cross-command parity across the whole `selectors` Set.

```mermaid
flowchart LR
    CLI["aw oc/agy run, review (REMAINDER forwarders)"] --> START["driver start parser: add_selector_args(include_types=False)"]
    START --> SEAM["runner_shared._initialize_run_core_once: expand_selectors, then filter_records"]
    SEAM --> GATES["draft gate, dependency closure, mixed-type gate, queue freeze"]
    START --> COMP["completion._attach_delegated_subtrees: introspected runner flags"]
    COMP --> SHELL["complete_query + bash/zsh/fish + _is_status_position"]
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

Common rules for every E-item in this plan (each item cites them as "the common rules"):

- Register selector flags only through `selectors.add_selector_args` (from `97dup-pot89`, extended with `dest_prefix` and `selector_records` by `13nor-yaz62` E-05) and read them only through `selectors.parse_selector_namespace(args, include_types=False)`; never re-type a selector spelling in a driver. Re-registering an option string a parser already has raises `argparse.ArgumentError: conflicting option string` when the parser is built (measured at review on both drivers with `include_types=True`: `argument -t/--type/--tree: conflicting option string: --type`). Passing `include_types=False` to `parse_selector_namespace` is mandatory so the runner's own `--type` (`dest="types"`) never leaks into `SelectorSpec.types` (`97dup-pot89` E-01).
- A `ValueError` from `parse_selector_namespace`, `parse_date_expr`, or `parse_time_expr` becomes `runner_shared.RunFlagRefusal(<message>)` (a `DriverError` subclass, `agent_workflows/runner_shared.py::RunFlagRefusal`, around line 20112), which both drivers' `main` already print as `runipd: <message>` and exit 2 before any run directory exists. The message keeps the offending token verbatim (`12com-duv52` R-03).
- Call `selectors.filter_records` only when `not spec.is_empty` (`97dup-pot89` E-01), so a run started without selector flags (including a `--type spec` run) does no extra file reads and no git pass, and its queue stays identical.
- Every new behavioral test drives the real entry point (`oc_runipd.main([...])`, `agy_runipd.main([...])`, `cli.main([...])`, `completion.complete_query([...])`, or `agy_run.parse_args([...])`) against a temporary repository and asserts on exit codes, frozen run state, and output, never on source text (GUIDING_PRINCIPLES P16). Mark each NEW test class `@pytest.mark.core` so the bare `python3 -m pytest` merge gate runs it; `tests/test_oc_runipd.py`, `tests/test_agy_run.py`, and `tests/test_completion.py` carry no module-level marker today and must not gain one, while `tests/test_runner_shared.py` and `tests/test_normalized_selectors.py` already carry `pytestmark = pytest.mark.core`.

### Task group 1: Runner queue filtering

- [x] E-01 Add the selector filter seam to `agent_workflows/runner_shared.py::_initialize_run_core_once` (around line 42354), following the common rules.
  - Placement: immediately after `queue_ids = expand_selectors_fn(manifest, args.selectors, repo=repo, types=run_types)` (around line 42451, inside the `_scan_selectors.scan_once()` block) and BEFORE the `is_status_selector` draft gate, so every later gate (draft admission, `expand_dependency_closure`, `resolve_selected_artifact_paths`, the mixed-type gate, and the queue freeze) sees only the narrowed selection.
  - Parse: call `selectors.parse_selector_namespace(args, include_types=False)` once right next to `resolve_run_types` (around line 42430), ahead of the run directory, mapping a `ValueError` to `RunFlagRefusal` per the common rules. `parse_selector_namespace` uses `getattr` defaults so a namespace built without the selector flags (`resume`, older test fixtures) parses to an empty spec (`spec.is_empty is True`), and `include_types=False` guarantees a runner `--type` (`args.types`) is ignored.
  - Records: when `not spec.is_empty`, resolve each id in `queue_ids` to its manifest entry with `lookup_manifest_artifact(manifest, repo, id6)` (around line 17707; every entry carries a repo-relative or logical `.aw/records/...` `"file"`: plans `rec.rel_path`, specs `rec.file`, backlog `rel`), catching `DriverError` or empty `"file"` so any id whose path cannot be resolved stays in `queue_ids` unfiltered for downstream error reporting. Build records with `selectors.selector_records(repo, paths)`, run `selectors.filter_records(records, spec, repo_root=repo)`, and keep the ids whose `SelectorRecord.id` survives (plus any unresolved ids), preserving the original `queue_ids` order.
  - Expanded selection: the filter narrows the expanded selection only. The dependency closure that follows may still add prerequisites that do not match the filter, because `--with-dependencies` asks for them explicitly; state this in the `start` description E-02 adds.
  - Empty result: when `queue_ids` was non-empty before filtering and the filter removes every id, raise `EmptyStatusSelection("No items in 'to-review' state match the selector filters (<summary>)")` (exit 0, `agent_workflows/runner_shared.py::EmptyStatusSelection`, line 309) when `is_review_selector(args.selectors)` is true, and otherwise `DriverError("No queued artifacts match the selector filters (<summary>)")` (exit 2), where `<summary>` names each active filter dimension and its values, so an operator can tell a filter-emptied queue from a misspelled selector. When `queue_ids` was already empty before filtering, leave the existing downstream empty-queue handling unchanged.
  - Freeze: record the parsed filter in run state (`state["options"]` around line 43240) by adding `options["selector_filter"]` (a JSON-serializable `dict[str, list[str]]` of the non-empty dimensions serialized from the raw stripped filter tokens/normalized enum values so `atomic_write_json` never sees non-JSON expression objects, or absent when `spec.is_empty`) next to `**freeze_run_policy_flags(args, repo=repo)`, so `aw runs` and a later `resume` show which filter built the queue. Do not re-apply it on resume: the queue is already frozen.
  - Tests (in `tests/test_runner_shared.py`, new `@pytest.mark.core` class `SelectorQueueFilterTests`, using a temporary repository built with `tests/record_builder.py::RecordBuilder(repo).plan(..., priority=..., set_name=..., when=...)` writing `metadata_schema: 2` logs, following the `_repo_with_statuses` pattern in `tests/test_oc_runipd.py::_repo_with_statuses`, around line 5005): `oc_runipd.main(["all", "-p", "high", "--repo", R, "--prepare-only"])` freezes a queue holding only the high-priority approved plan and records `options["selector_filter"]`; `-P high` excludes it; `--sid demo` and `--nsid demo` narrow by Set; `-d 2026` keeps plans whose filename date is in 2026 and serializes `options["selector_filter"]` cleanly to `state.json`; a filter matching nothing exits 2 with the filter summary on stderr and creates no run directory; `reviews -p high` matching nothing exits 0; `--mtime 7x` exits 2 naming `7x`; `reviews --type spec` without selector flags does NOT leak `--type` into `options["selector_filter"]`; and an unfiltered run freezes the same queue as before with no `selector_filter` option.
  - Depends on: none
  - Expected outcome: Both hosts' queue builds narrow the expanded selection by every R-02 dimension except type, ignore the runner's `--type` in `SelectorSpec`, refuse a bad expression with exit 2, report a filter-emptied queue distinctly, freeze JSON-serializable filter metadata, and leave unfiltered runs unchanged.
  - Execution state: performed

- [x] E-02 Register the selector flags on both drivers' `start` subparsers and refuse them on `resume`, following the common rules.
  - Registration: in `agent_workflows/oc_runipd.py::build_parser` (`start` subparser around line 5007, after `runner_shared.register_run_policy_flags(start)` at line 5139) and `agent_workflows/agy_runipd.py::build_parser` (`start` around line 4177, after line 4331), call `selectors.add_selector_args(start, include_types=False)`. `include_types=False` keeps the runner's own repeatable `--type` (dest `types`, `RUN_TYPE_CHOICES` of `ipd`/`spec`/`backlog`/`prompt`/`research`/`release`/`walkthrough`, spec `76hik-sih74` Section 2.1, `agent_workflows/runner_shared.py::RUN_TYPE_CHOICES`, line 18008, and `register_run_policy_flags`, around line 19641) as the one type selector, so the drivers offer no `-t`, `--tree`, `-T`, or `--not-type` (Decision D-1). No `dest_prefix` is needed: no driver or `runner_shared` reader uses the dests `status`, `priority`, `readiness`, `date`, `set_id`, or any `not_*` dest (verified at Round 2 review).
  - Abbreviations: the driver parsers use the default `allow_abbrev=True`, so adding `--status`, `--set-id`, `--date`, `--created-time`, and `--modified-time` makes the previously unique prefixes `--st`, `--sta`, `--se`, `--c`, `--mo`, and `--mod` ambiguous on both drivers plus `--da` on `oc_runipd` (re-measured at Round 2 review against live flags including `--prompt`/`--pre-prompt`/`--post-prompt`, where `--p`/`--pr` were already ambiguous). Accept this: no test, doc, or workflow body passes one of these prefixes, and the full spellings keep working. Do NOT set `allow_abbrev=False` on the driver parsers in this plan, because that would also break every other abbreviation an operator may type today, which is out of scope.
  - Help: add one sentence to the `start` description in both drivers stating that the selector flags narrow the expanded selection, that `--type` selects the artifact type, and that `--with-dependencies` may add prerequisites outside the filter.
  - Resume: the `resume` subparsers (`oc_runipd.py` line 5188, `agy_runipd.py` line 4351) do NOT register the selector flags, so `resume <run-id> -p high` keeps failing at parse time with `unrecognized arguments` and exit 2 (measured at review), which is the correct refusal for a frozen queue. Do not add them to `refuse_frozen_flags_on_resume`.
  - Forwarding: `aw oc run`, `aw oc review`, `aw agy run`, and `aw agy review` forward their argv verbatim (`agent_workflows/cli.py` around lines 21559-21650 and `expand_host_review_argv` at line 21234, which prepends `"reviews"` when the first token starts with `"-"` and appends `"--action", "review"`), so registering on the driver `start` parser is the whole wiring; `cli.py` needs no change.
  - Tests (in `tests/test_oc_runipd.py`, new `@pytest.mark.core` class `SelectorFlagRegistrationTests`): for both `oc_runipd.build_parser()` and `agy_runipd.build_parser()`, `start` parses `all -sid x -s done -nsid y -sdraft -mtime 7d -nmtime 24h -p high --type spec` into the selector dests plus `types == ["spec"]`; `start` rejects `-t plans` and `-T plans` with exit 2; `resume RUN -p high` exits 2; `cli.main(["oc", "run", "all", "-p", "high", "--repo", R, "--prepare-only"])` and the `agy` equivalent reach the driver and freeze the filtered queue; and `aw oc review -p high --repo R --prepare-only` keeps its `reviews` default selector.
  - Depends on: E-01
  - Expected outcome: `aw oc run`/`review` and `aw agy run`/`review` accept every R-02 selector spelling except the type pair, keep `--type` as the run-type flag, and refuse selector flags on `resume`.
  - Execution state: performed

- [x] E-03 Move `aw agy exec`'s inline prompt flag from `-p`/`--prompt` to `--prompt` only, in `agent_workflows/agy_run.py`, its tests, and `tools/README.md`.
  - `agent_workflows/agy_run.py` is the `aw agy exec` core (a one-shot Antigravity prompt runner), not a queue runner, so it gets NO selector flags; spec `12com-duv52` R-05 only asks that it release `-p`. Remove `"-p"` from the `("--prompt", "-p")` registration (`agent_workflows/agy_run.py::build_parser`, dest `prompt_target`, lines 197-203) and from the module docstring and help epilog (lines 23, 132, 135; change the example to `--prompt`).
  - Keep the two `"-p"` tokens that build the EXTERNAL `agy` binary's own argv (`agent_workflows/agy_run.py` line 660 and `agent_workflows/agy_runipd.py` line 2522): they are the Antigravity CLI's flag, not ours.
  - No alias: `agy_run.py` was added on 2026-08-28 (`4579ba873`), after the latest tag `v1.3.0-rc.1`, so no released user depends on `-p`.
  - Migrate callers: `tests/test_agy_run.py` (15 uses of `"-p"` meaning prompt: lines 82, 89, 91, 93, 110, 120, 125, 131, 137, 142, 145, 148, 151, 392, 408), `tests/test_agy_tools_graduation.py` (lines 135, 137, 154, 155, where the forwarded argv assertions become `["--prompt", ...]`), and `tools/README.md` (all four `aw agy exec` inline-prompt lines: lines 35, 42, 43, and 46; leave pytest `-p no:xdist` / `-p no:randomly` on lines 469 and 561 untouched).
  - Tests: in `tests/test_agy_run.py`, new `@pytest.mark.core` class `PromptFlagTests`: `agy_run.parse_args(["--prompt", "x"]).prompt_target == "x"`, and `agy_run.parse_args(["-p", "x"])` exits 2.
  - Depends on: none
  - Expected outcome: `aw agy exec --prompt "..."` works, `aw agy exec -p "..."` exits 2 with a usage error, and the external `agy -p` invocation is unchanged.
  - Execution state: performed

### Task group 2: Completion, command declarations, and docs

- [x] E-04 Extend `agent_workflows/completion.py::_is_status_position` for `--not-status` and all selector-bearing leaves, and update the stale `legacy_flags` in `agent_workflows/command_surface.py`.
  - Automatic runner & CLI flag completion (already shipped via `d2e6a99cb`): flags registered on `cli.py` parsers (wired by `13nor-yaz62`) and on delegated REMAINDER drivers (`oc_runipd.build_parser()`, `agy_runipd.build_parser()`, and `agy_run.build_parser()`) are ALREADY introspected by `agent_workflows/completion.py::_attach_delegated_subtrees` (lines 266-399) into `introspect_cli_tree`, `complete_query`, and all three static shell generators (bash, zsh, fish), with hidden `argparse.SUPPRESS` aliases excluded automatically by `_flags_of`. Do NOT add a duplicate static runner candidate list or a `selectors.SELECTOR_FLAG_SPELLINGS` constant in `agent_workflows/selectors.py` (acknowledge unmodified `agent_workflows/selectors.py` with `--scope-ack` at finalize). Because E-02 registers selector flags on `oc_runipd`/`agy_runipd` `start` (`include_types=False`) and E-03 drops `-p` from `agy_run`, `DelegatedAndFlagCompletionTests` verifies all runner and `agy exec` flag completions automatically across `complete_query` and driven bash/zsh/fish.
  - Status positions (`agent_workflows/completion.py::_is_status_position`, around line 1594):
    1. Add `"--not-status"` alongside `"--status"`, `"--status-not"`, `"-s"`, and `"-S"` (line 1608).
    2. Map runner queue leaves to `"all"`: when `cmd in ("oc", "opencode", "agy", "antigravity")` and `len(words) > 2 and words[2] in ("run", "runipd", "runagy", "review")`, or when `cmd == "run"` and `len(words) > 2 and words[2] in ("as", "ipd")`, return `"all"`. Explicitly do NOT match `agy exec` (where `-s` is `--session-id`, not status) or `sessions`/`view`/`prompt`/`integrate`.
    3. Map the remaining `13nor-yaz62` artifact-selecting verbs: for `"group"`, `"rename"`, and `"archive"`, return `words[2]` if `len(words) > 2 and words[2] in ("plans", "specs", "backlog", "research")` else `"all"`; for `"show"` and `"set"`, return `"all"` (`aw ipd set`/`aw specs set`/`aw backlog set` already return their owning type via `_ENTITY_RECORD_TYPE` before reaching this branch).
  - `command_surface.py` `legacy_flags`: after `13nor-yaz62`, `specs set` (around line 1834, `"--date"` at line 1849) lists `--date`, which `13nor-yaz62` E-09 renames to `--history-date`; `rename` (line 587, `"--date"` at line 597) and `group` (line 607, `"--date"` at line 616) list `--date`, whose mutation meaning `13nor-yaz62` E-08 moves to `--new-date`; top-level `set` (around line 734) gains `--history-date`; `search` (line 551, `"--short"` at line 565) keeps `--short`. Update each tuple (idempotently if already updated) to match the post-`13nor-yaz62` option strings. Run `tests/test_specs_evidence_gate_parity.py::test_set_declaration_agreement` (lines 693-712) and `tests/test_group_verb_policy.py::test_group_and_rename_command_surface_declarations` (lines 1023-1054), and verify zero mismatches across all `COMMAND_INVENTORY` `legacy_flags` (a measured Round 2 sweep over all 192 declarations found zero mismatches today).
  - Tests (in `tests/test_completion.py`, new `@pytest.mark.core` class `SelectorCompletionTests`): `complete_query(["aw", "oc", "run", "--p"], 3)` includes `--priority` and excludes `--tree`; `complete_query(["aw", "agy", "review", "--n"], 3)` includes `--not-status` and `--nsid`; `complete_query(["aw", "agy", "exec", "-"], 3)` excludes `-p` and includes `--prompt`; `complete_query(["aw", "find", "specs", "--not-status", "i"], 4)` returns spec statuses; `complete_query(["aw", "oc", "run", "--not-status", "a"], 4)` and `complete_query(["aw", "agy", "review", "-S", "d"], 4)` return attention statuses; `complete_query(["aw", "agy", "exec", "-s", "a"], 4)` returns `[]` (never status values); `complete_query(["aw", "show", "--not-status", "a"], 3)` and `complete_query(["aw", "group", "plans", "-s", "a"], 4)` return statuses; `complete_query(["aw", "find", "--pa"], 2)` includes `--paths`; `complete_query(["aw", "att", "--de"], 2)` includes `--desc` and `--details`; `complete_query(["aw", "group", "--new"], 2)` includes `--new-date`; and `generate_bash_completion()` contains `--priority` under the `oc` `run` case. `CompleteQueryLatencyTests` and `DelegatedAndFlagCompletionTests` must still pass unchanged.
  - Depends on: E-02, E-03
  - Expected outcome: `aw __complete` and the generated bash, zsh, and fish scripts offer the selector flags on every artifact-selecting command (including the delegated runners), complete statuses for `--not-status` and all selector-bearing leaves without misclassifying `aw agy exec -s`, and every `legacy_flags` tuple names only option strings the parser accepts.
  - Execution state: performed

- [x] E-05 Amend spec `12com-duv52`, document the selector grammar, record the change in `CHANGELOG.md`, add the whole-Set parity tests, and run the full validation.
  - Spec: in `.aw/records/specs/to-review/20261122-specnormsel-01-12com-duv52-normalized-selectors-show-and-verb-first-cli.spec.md`, amend R-06 and AC-03 to state that `aw oc run`/`review` and `aw agy run`/`review` take every R-02 dimension except type, whose selector is the runner's own repeatable `--type` (spec `76hik-sih74` Section 2.1), and that `agy_run --prompt` belongs to `aw agy exec`. Record the amendment via `aw specs note 12com-duv52 --message "..."` naming plan `45qob-cuk24` (under `metadata_schema: 2`, this appends a `note` event to `.aw/records/meta/12com-duv52.jsonl`; supply `--scope-reason` at finalize for `.aw/records/meta/12com-duv52.jsonl`).
  - Docs: add `## 16. Artifact Selector Flags` to `docs/cli-output-contract.md` after Section 15 (line 599), containing the R-02 flag table (canonical spelling, aliases, hidden spellings), the R-03 expression grammar with one example per form (`2026`, `20261101..20261130`, `..20261101`, `>=20261101`, `7d`, `24h`, `30m` meaning minutes), the semantics (AND across dimensions, OR within one, exclusions remove), the per-command exceptions (`aw partition` and `aw ipd board` have no `-T`, `aw ipd board` has no `-t`, the runners use `--type`, `aw index` ignores selector flags with a notice), the renamed flags (`aw att --details`/`--desc`, `aw find --paths`, `aw search --paths`/`--short`, `aw specs set --history-date`, `aw set --history-date`, `aw group`/`aw rename --new-date`, `aw agy exec --prompt`), and the exempt operational commands (`aw runs -s/-S`, `aw runners -t`, `pwatch`). Write no em or en dashes. Do not cite a `tests/test_*.py` path that does not exist (`tests/test_docs_test_citations.py` fails on a dangling citation).
  - `CHANGELOG.md`: add one `- Changed:` bullet under `## 2.0.0 (pending)` (line 7) naming the uniform selector flags and every renamed flag above, in user-facing prose with no em or en dashes.
  - Parity tests (in `tests/test_normalized_selectors.py`, created by `97dup-pot89`, module marker already `core`): build one temporary `metadata_schema: 2` fixture repository using `RecordBuilder(repo).plan(...)` with plans differing in `priority`, `set_name`, and `when` (filename date); assert that `aw att`, `aw find plans`, `aw search`, `aw partition`, `aw show`, `aw ipd board`, and `oc_runipd.main([... "--prepare-only"])` select the same id6 set for each of `-p high`, `-P high`, `--sid demo`, `--nsid demo`, and `-d 2026` (comparing id6 sets parsed from `--agent`/`--json` output or frozen run state); and that `aw runs -s` and `aw runners -t` parse exactly as before (`cli._build_parser()` option strings for `runs` include `-s`, `-S`, and `runners` include `-t`, each with its current dest).
  - Validation: run every command in `## Required tests / validation` and paste the output.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: The spec states the runner type exception and `aw show 12com-duv52 --history` records the note, the docs and changelog describe the shipped flags, the parity tests show one grammar across commands, and every validation command exits 0.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Forwarders: `aw oc run`/`runipd`, `aw agy run`/`runipd`/`runagy`, `aw oc review`, and `aw agy review` pass their argv verbatim to `oc_runipd.main`/`agy_runipd.main` (`agent_workflows/cli.py` lines 21559-21650; `expand_host_review_argv` line 21234 prepends `"reviews"` when the first token starts with `"-"` and appends `"--action", "review"`). The driver's `build_parser()` owns every flag; `docs/cli-output-contract.md` Section 1.3 documents this.
- Queue build: both drivers call `agent_workflows/runner_shared.py::_initialize_run_core_once` (line 42354), which resolves `--type` with `resolve_run_types` (line 42430) and expands selectors with `expand_selectors_fn` (line 42451) inside one `_scan_selectors.scan_once()` block, then runs the draft gate, dependency closure, mixed-type gate, and freezes `state["options"]` (lines 43240-43269) via `atomic_write_json`.
- Type vocabularies differ: the runner `--type` (`dest="types"`, `agent_workflows/runner_shared.py::RUN_TYPE_CHOICES`, line 18008) takes `ipd`, `spec`, `backlog`, `prompt`, `research`, `release`, `walkthrough`, while selector `-t` takes tree names normalized by `attention.TYPE_ALIASES` (`ipd` maps to `plans`). `97dup-pot89` E-01 added `include_types: bool = True` to `parse_selector_namespace` specifically so `45qob-cuk24` can pass `include_types=False` and avoid reading `args.types`.
- Driver parsers use `allow_abbrev=True` (unlike `cli.py`'s `_AwArgumentParser`, which forces `False`). At Round 2 review (including `--prompt`/`--pre-prompt`/`--post-prompt` from `e8be54fe0`), adding selector flags (`include_types=False`) makes six previously unique prefixes ambiguous on both drivers (`--c`, `--mo`, `--mod`, `--se`, `--st`, `--sta`) plus `--da` on `oc_runipd`.
- `agent_workflows/agy_run.py` is the `aw agy exec` core; its `-p` (dest `prompt_target`) is unreleased (added 2026-08-28, after tag `v1.3.0-rc.1`).
- Completion: `agent_workflows/completion.py::_attach_delegated_subtrees` (lines 266-399, landed in `d2e6a99cb`) already walks `oc_runipd.build_parser()`, `agy_runipd.build_parser()`, and `agy_run.build_parser()`, attaching their visible flags onto `introspect_cli_tree`, `complete_query`, and all three static shell generators (pinned by `tests/test_completion.py::DelegatedAndFlagCompletionTests`, lines 3468-3661). `_is_status_position` (line 1594) still lacks `--not-status`, runner leaves, and `13nor-yaz62`'s other selecting verbs. `tests/test_completion.py` carries no module-level marker, and `CompleteQueryLatencyTests` bounds a query at 250 milliseconds.
- Sibling facts from `97dup-pot89` and `13nor-yaz62` (both Round-2 `reviewed`): `97dup-pot89` E-01 exposes `SelectorSpec.is_empty` and `parse_selector_namespace(args, *, include_types=True)`; `13nor-yaz62` E-05 adds `dest_prefix` and `metadata_schema: 2`-aware `selectors.selector_records`; `aw group`/`aw rename` mutation date becomes `--new-date` (dest `date`); `aw specs set --date` becomes `--history-date` and top-level `aw set` gains `--history-date`, with no hidden alias; `aw att -d` becomes `--details`/`--desc`/`-desc`; `aw find -p` and `aw search -p` become `--paths`; `aw search -S` becomes `--short`; `aw index` ignores selector flags with a notice; `aw partition` has no `-T` and `aw ipd board` no `-t/-T`; `13nor-yaz62` E-04 owns the `find -p` change in `tests/test_record_builder_slow.py`.
- `metadata_schema: 2` (`5079765c0`, 2026-12-03): artifact priority, readiness, and set metadata live in `.aw/records/meta/<id6>.jsonl`, not inline plan bullets; tests build fixtures with `tests/record_builder.py::RecordBuilder`.
- `aw runs` (`-s`/`-S`), `aw runners` (`-t`), and `pwatch` (`-r`/`-R`/`-d`) are exempt from selector short-flag normalization per spec `12com-duv52` R-05.
- User-facing documentation (`docs/`, `CHANGELOG.md`, `tools/README.md`) must contain no em or en dashes (all three currently have 0 lines containing en or em dashes).

## Findings

- The runner queue is built in `agent_workflows/runner_shared.py::_initialize_run_core_once`, which the original plan did not name, so wiring the drivers alone would parse the flags and ignore them; and `parse_selector_namespace` must be called with `include_types=False` so the runner's `dest="types"` never leaks into `SelectorSpec` (E-01).
- Registering the full selector builder on the drivers fails at parser build time because the runner already owns `--type` with a different vocabulary; the runner keeps its `--type` and takes every other dimension (E-02, D-1).
- `aw agy exec` is a one-shot prompt runner with no queue, so it needs only the `-p` release, plus migration of 19 test lines and four `tools/README.md` examples (E-03).
- Delegated runner flag completion already works via `completion._attach_delegated_subtrees` (`d2e6a99cb`), so no static runner candidate list or `selectors.py` constant is needed; `_is_status_position` still lacks `--not-status`, runner leaves, and `13nor-yaz62`'s selecting verbs (E-04).
- Several `command_surface.py` `legacy_flags` tuples name flags `13nor-yaz62` renames (`specs set`, `rename`, `group`, `set`), and declaration parity tests assert those tuples against the real parser (E-04).

## Proposed changes (ordered, validatable)

1. Filter the expanded runner selection in `runner_shared.py` (`include_types=False`) and freeze a JSON-serializable `selector_filter` (`E-01`).
2. Register the selector flags on both drivers' `start` parsers with `include_types=False` (`E-02`).
3. Release `-p` on `aw agy exec` and migrate its callers (`E-03`).
4. Extend `completion._is_status_position` for `--not-status` and selector-bearing leaves, and update `command_surface.py` `legacy_flags` (`E-04`).
5. Amend the spec (with `aw specs note`), document the grammar, record the changelog entry, add parity tests, and validate (`E-05`).

```mermaid
flowchart LR
    E01["E-01 runner_shared filter seam"] --> E02["E-02 driver start registration"]
    E02 --> E04["E-04 completion _is_status_position + legacy_flags"]
    E03["E-03 agy exec --prompt"] --> E04
    E04 --> E05["E-05 spec, docs, changelog, parity, validation"]
```

## Deferred / out of scope (with reason)

- Verb-first top-level commands (`aw rev`, `aw exec`, `aw grad`, `aw validate`, `aw approve`) and unified `aw show` views: implemented in Set `cliverbs` (`17vin-nan46`) after `45qob-cuk24` executes.
  - Carrier: 17vin-nan46
- Selector type filtering (`-t`/`-T`) on the runners: replaced by the runner's own `--type` (D-1); a separate `--not-type` for runs has no requester.
  - Carrier-Declined: the runner `--type` already selects types; no exclusion use case is recorded.
- Setting `allow_abbrev=False` on the driver parsers: changes every abbreviation an operator may type today, unrelated to selectors.
  - Carrier-Declined: no reported need; full spellings keep working.

## Scope check

- Over-scope: none; every item serves a runner, completion, documentation, or verification requirement of spec `12com-duv52` R-05, R-06, or AC-03.
- Under-scope: none known after review; the queue seam, both drivers, `aw agy exec`, completion, declarations, docs, and parity tests each have an E-item.
- Size: 5 E-items and 17 declared work `scope_paths` (`aw ipd lint` advisory `IPD-Z603`; `agent_workflows/selectors.py` is left unmodified after `d2e6a99cb` and acknowledged via `--scope-ack`, while `.aw/records/meta/12com-duv52.jsonl` is updated by `aw specs note` and justified via `--scope-reason`). The path count exceeds the `IPD-Z603` guidance of about 8, because each production change carries its own test file and the doc homes are separate files; this is advisory, and each E-item names its own files.

## Required tests / validation

- `python3 -m pytest -o addopts="" -q -n auto tests/test_runner_shared.py tests/test_oc_runipd.py tests/test_agy_runipd_cli.py tests/test_agy_run.py tests/test_agy_tools_graduation.py tests/test_completion.py tests/test_command_surface_declarations.py tests/test_specs_evidence_gate_parity.py tests/test_group_verb_policy.py tests/test_normalized_selectors.py tests/test_flag_surface_uniformity.py tests/test_spec_review_dispatch.py tests/test_typed_queue_entries.py tests/test_docs_test_citations.py tests/test_cli_agent_protocol_doc.py tests/test_empty_result_convention_doc.py`
- The bare core gate: `python3 -m pytest`.
- `python3 -m mypy agent_workflows/runner_shared.py agent_workflows/oc_runipd.py agent_workflows/agy_runipd.py agent_workflows/agy_run.py agent_workflows/completion.py agent_workflows/command_surface.py agent_workflows/selectors.py`
- `aw specs check`, `aw attention --check`, and `aw sanitize --agent`.

## Spec / documentation sync

- Implements spec `12com-duv52` R-05 (the `agy_run --prompt` move), the runner and completion portion of R-06, and AC-03. Spec `12com-duv52` is still `to-review` (not `approved`), so the human approving this plan should know the spec may still change before approval.
- Amends spec `12com-duv52` R-06 and AC-03 (E-05, declared in `scope_paths`; note recorded via `aw specs note` in `.aw/records/meta/12com-duv52.jsonl`), because the runners cannot take selector `-t`/`--type` without breaking the shipped run-type `--type` of spec `76hik-sih74` Section 2.1; leaving the spec unchanged would make AC-03 demand a flag the runners cannot register.
- Adds `docs/cli-output-contract.md` Section 16 and a `CHANGELOG.md` entry (E-05), and updates `tools/README.md` (E-03).

## Open questions

None open. The runner `--type` collision was settled from repository evidence (D-1): the runner flag is shipped spec behavior, and the `13nor-yaz62` partition precedent (`include_types=False`) already handles a command that owns its own type flag.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

Every pytest evidence block below must show test names (for example `python3 -m pytest -o addopts="" -v <file> -k <expr>`) and the `N passed` summary line.

- [x] V-01 validates E-01
  - Required evidence: Pasted pytest output from `tests/test_runner_shared.py -k SelectorQueueFilterTests` showing, through `oc_runipd.main([... "--prepare-only"])` (the queue build in `agent_workflows/runner_shared.py::_initialize_run_core_once` that E-01 changes), that `-p high`, `-P high`, `--sid`, `--nsid`, and `-d 2026` each freeze the expected queue and JSON-serializable `options.selector_filter`; that a filter matching nothing exits 2 with the filter summary and no run directory; that `reviews` filtered to nothing exits 0; that `--mtime 7x` exits 2 naming `7x`; that `reviews --type spec` without selector flags does not leak `--type` into `options.selector_filter`; and that an unfiltered run freezes the unchanged queue with no `selector_filter`.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -v tests/test_runner_shared.py -k SelectorQueueFilterTests
    tests/test_runner_shared.py::SelectorQueueFilterTests::test_priority_include_and_exclude PASSED [ 20%]
    tests/test_runner_shared.py::SelectorQueueFilterTests::test_date_filter_and_json_serialization PASSED [ 40%]
    tests/test_runner_shared.py::SelectorQueueFilterTests::test_empty_filter_results_and_bad_expression PASSED [ 60%]
    tests/test_runner_shared.py::SelectorQueueFilterTests::test_type_flag_does_not_leak_and_unfiltered_run_has_no_selector_filter PASSED [ 80%]
    tests/test_runner_shared.py::SelectorQueueFilterTests::test_set_id_include_and_exclude PASSED [100%]
    ====================== 5 passed, 145 deselected in 2.54s =======================
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Pasted pytest output from `tests/test_oc_runipd.py -k SelectorFlagRegistrationTests` showing, for both `oc_runipd` and `agy_runipd`, the combined `start` parse with `--type spec`, `-t`/`-T` rejected with exit 2, `resume RUN -p high` exiting 2, and `cli.main(["oc", "run", ...])`, `cli.main(["agy", "run", ...])`, and `aw oc review -p high` reaching the driver (the forwarding in `agent_workflows/cli.py` around lines 21559-21650 and `expand_host_review_argv` at line 21234 that E-02 relies on) and freezing the filtered queue.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -v tests/test_oc_runipd.py -k SelectorFlagRegistrationTests
    tests/test_oc_runipd.py::SelectorFlagRegistrationTests::test_both_drivers_parse_selector_flags_with_run_type_and_reject_t_and_resume PASSED [ 50%]
    tests/test_oc_runipd.py::SelectorFlagRegistrationTests::test_cli_forwarders_oc_and_agy_run_and_oc_review_freeze_filtered_queue PASSED [100%]
    ====================== 2 passed, 177 deselected in 1.19s =======================
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Pasted pytest output from `tests/test_agy_run.py` (including `PromptFlagTests`) and `tests/test_agy_tools_graduation.py` showing `--prompt` accepted, `-p` exiting 2, and the migrated forwarding assertions passing; plus pasted `git grep -n -E 'agy exec.*-p\b' tools/README.md` returning zero matches.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -v tests/test_agy_run.py tests/test_agy_tools_graduation.py
    tests/test_agy_tools_graduation.py::AgyExecSurfaceTests::test_forwarding_delegates_to_packaged_core PASSED [  6%]
    tests/test_agy_tools_graduation.py::AgyExecSurfaceTests::test_exec_does_not_route_to_runipd PASSED [ 11%]
    tests/test_agy_run.py::PromptFlagTests::test_prompt_long_flag_accepted_and_short_p_rejected PASSED [ 55%]
    tests/test_agy_run.py::AgyRunArgParseTests::test_explicit_prompt_mode PASSED [ 93%]
    ============================== 59 passed in 0.71s ==============================

    $ git grep -n -E 'agy exec.*-p\b' tools/README.md
    (0 matches, exit 1)
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Pasted pytest output from `tests/test_completion.py -k "SelectorCompletionTests or CompleteQueryLatencyTests or CompletionSurfaceParityTests or DelegatedAndFlagCompletionTests"`, `tests/test_specs_evidence_gate_parity.py -k set_declaration_agreement`, `tests/test_group_verb_policy.py -k test_group_and_rename_command_surface_declarations`, and `tests/test_command_surface_declarations.py`, showing delegated runner selector candidates, `agy exec` excluding `-p`, `--not-status` and runner/selector leaf status completion (with `agy exec -s` returning `[]`), the `--paths`/`--desc`/`--new-date` candidates, the unchanged latency bound, and every `legacy_flags` tuple accepted by its parser.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -v tests/test_completion.py -k "SelectorCompletionTests or CompleteQueryLatencyTests or CompletionSurfaceParityTests or DelegatedAndFlagCompletionTests"
    tests/test_completion.py::DelegatedAndFlagCompletionTests::test_zsh_and_fish_include_delegated_flags_and_choices PASSED [ 10%]
    tests/test_completion.py::DelegatedAndFlagCompletionTests::test_delegated_parsers_complete_all_flags_in_query_and_bash PASSED [ 20%]
    tests/test_completion.py::DelegatedAndFlagCompletionTests::test_synthetic_parser_does_not_attach_delegated_aw_trees PASSED [ 30%]
    tests/test_completion.py::DelegatedAndFlagCompletionTests::test_every_command_path_flags_complete_in_query PASSED [ 40%]
    tests/test_completion.py::DelegatedAndFlagCompletionTests::test_full_auto_flag_choices_and_per_command_scoping PASSED [ 50%]
    tests/test_completion.py::CompletionSurfaceParityTests::test_both_surfaces_return_the_same_static_candidates PASSED [ 60%]
    tests/test_completion.py::CompleteQueryLatencyTests::test_representative_query_within_budget PASSED [ 70%]
    tests/test_completion.py::SelectorCompletionTests::test_runner_and_agy_exec_flag_completion PASSED [ 80%]
    tests/test_completion.py::SelectorCompletionTests::test_status_value_completion_and_agy_exec_exclusion PASSED [ 90%]
    tests/test_completion.py::SelectorCompletionTests::test_renamed_flags_and_bash_oc_run_selector_completion PASSED [100%]
    ====================== 10 passed, 29 deselected in 2.06s =======================

    $ python3 -m pytest -o addopts="" -v tests/test_specs_evidence_gate_parity.py -k set_declaration_agreement
    tests/test_specs_evidence_gate_parity.py::SpecsEvidenceGateParityTests::test_set_declaration_agreement PASSED [100%]
    ======================= 1 passed, 7 deselected in 0.44s ========================

    $ python3 -m pytest -o addopts="" -v tests/test_group_verb_policy.py -k test_group_and_rename_command_surface_declarations
    tests/test_group_verb_policy.py::test_group_and_rename_command_surface_declarations PASSED [100%]
    ======================= 1 passed, 40 deselected in 0.50s =======================

    $ python3 -m pytest -o addopts="" -v tests/test_command_surface_declarations.py
    tests/test_command_surface_declarations.py::CommandSurfaceDeclarationsTests::test_zero_undeclared_parser_leaves PASSED [ 50%]
    tests/test_command_surface_declarations.py::CommandSurfaceDeclarationsTests::test_zero_unreachable_command_declarations PASSED [100%]
    ============================== 2 passed in 1.51s ===============================

    COMMAND_INVENTORY legacy_flags sweep: Total decls: 200, mismatches: 0
    ```
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: Pasted diff excerpts of the spec R-06/AC-03 amendment (plus `aw show 12com-duv52 --history` showing the `45qob-cuk24` note), `docs/cli-output-contract.md` Section 16, and the `CHANGELOG.md` bullet; pasted `grep -nP '[\x{2013}\x{2014}]' docs/cli-output-contract.md CHANGELOG.md tools/README.md` returning 0 matches; pasted pytest output of the parity tests in `tests/test_normalized_selectors.py` with names; and pasted runner output, with summary lines and exit codes, of every command in `## Required tests / validation` (the targeted pytest run, the bare `python3 -m pytest`, `mypy`, `aw specs check`, `aw attention --check`, and `aw sanitize --agent`), all exiting 0.
  - Observed evidence:
    ```diff
    diff --git a/.aw/records/specs/to-review/20261122-specnormsel-01-12com-duv52-normalized-selectors-show-and-verb-first-cli.spec.md b/.aw/records/specs/to-review/20261122-specnormsel-01-12com-duv52-normalized-selectors-show-and-verb-first-cli.spec.md
    @@ -65,7 +65,7 @@
    -- **R-06 (Full CLI, runner, and completion coverage)**: ... `aw oc run`/`review`, `aw agy run`/`review`, and `agent_workflows/completion.py` must all attach and complete the normalized selector flags.
    +- **R-06 (Full CLI, runner, and completion coverage)**: ... `aw oc run`/`review` and `aw agy run`/`review` (which take every R-02 dimension except type and keep the runner's own repeatable `--type` from spec `76hik-sih74` Section 2.1, offering no `-t`, `--tree`, `-T`, or `--not-type`), and `agent_workflows/completion.py` must all attach and complete the normalized selector flags.
    @@ -90,7 +90,7 @@
    -- **AC-03**: ... `aw oc run`, and `aw agy run` all accept the normalized selector flags; ... and `agy_run --prompt` work cleanly; `aw runs -s/-S` and `aw runners -t` remain unchanged.
    +- **AC-03**: ... `aw oc run`/`review`, and `aw agy run`/`review` all accept the normalized selector flags (with `aw oc run`/`review` and `aw agy run`/`review` accepting every R-02 dimension except type and keeping the runner's own repeatable `--type` from spec `76hik-sih74` Section 2.1); ... and `aw agy exec --prompt` (`agent_workflows/agy_run.py`) work cleanly; `aw runs -s/-S` and `aw runners -t` remain unchanged.

    diff --git a/docs/cli-output-contract.md b/docs/cli-output-contract.md
    +## 16. Artifact Selector Flags
    +### 16.1 Uniform Flag Matrix ... ### 16.2 Date and Timestamp Expression Grammar ... ### 16.3 Evaluation Semantics ... ### 16.4 Command Coverage, Exceptions, Renamed Flags, and Exemptions

    diff --git a/CHANGELOG.md b/CHANGELOG.md
    +- Changed: normalized artifact selector flags (`-t`/`-T`, `-s`/`-S`, `-p`/`-P`, `-r`/`-R`, `--sid`/`--nsid`, `-d`/`-D`, `--mtime`/`--not-mtime`, `--ctime`/`--not-ctime`, plus `--<field>-not` and single-dash aliases) across `aw att`/`next`, `aw find`, `aw search`, `aw partition` (no `-T`), `aw show`, `aw set`, `aw group`, `aw rename`, `aw archive`, `aw index` (accepted and ignored with a notice), `aw ipd board` (no `-t`/`-T`), `aw oc run`/`review`, and `aw agy run`/`review` (which keep their own `--type`), with matching shell completion. Conflicting flags moved to `aw att --details`/`--desc`, `aw find --paths`, `aw search --paths`/`--short`, `aw specs set`/`aw set --history-date`, `aw group`/`aw rename --new-date`, and `aw agy exec --prompt`; operational commands (`aw runs -s/-S`, `aw runners -t`, `pwatch`) remain unchanged.
    ```
    ```text
    $ aw show 12com-duv52 --history
       5  2026-12-05T01:13:41.671418+00:00  note        aw specs  Amended R-06 and AC-03 per plan 45qob-cuk24: aw oc run/review and aw agy run/review take every R-02 selector dimension except type, keeping the runner's own repeatable --type (spec 76hik-sih74 Section 2.1, no -t/--tree/-T/--not-type), and clarified that --prompt in agent_workflows/agy_run.py belongs to aw agy exec.

    $ grep -nP '[\x{2013}\x{2014}]' docs/cli-output-contract.md CHANGELOG.md tools/README.md
    (0 matches, exit 1)

    $ python3 -m pytest -o addopts="" -v tests/test_normalized_selectors.py -k WholeSetSelectorParityTests
    tests/test_normalized_selectors.py::WholeSetSelectorParityTests::test_cross_command_selector_parity_set_id PASSED [ 33%]
    tests/test_normalized_selectors.py::WholeSetSelectorParityTests::test_exempt_operational_commands_runs_and_runners_unchanged PASSED [ 66%]
    tests/test_normalized_selectors.py::WholeSetSelectorParityTests::test_cross_command_selector_parity_priority_and_date PASSED [100%]
    ======================= 3 passed, 20 deselected in 2.43s =======================

    $ python3 -m pytest -o addopts="" -q -n auto tests/test_runner_shared.py tests/test_oc_runipd.py tests/test_agy_runipd_cli.py tests/test_agy_run.py tests/test_agy_tools_graduation.py tests/test_completion.py tests/test_command_surface_declarations.py tests/test_specs_evidence_gate_parity.py tests/test_group_verb_policy.py tests/test_normalized_selectors.py tests/test_flag_surface_uniformity.py tests/test_spec_review_dispatch.py tests/test_typed_queue_entries.py tests/test_docs_test_citations.py tests/test_cli_agent_protocol_doc.py tests/test_empty_result_convention_doc.py
    603 passed, 1 skipped in 45.02s (exit 0)

    $ aw suite
    3351 passed, 1 skipped, 11 warnings in 118.81s (0:01:58) (exit 0)

    $ python3 -m mypy agent_workflows/runner_shared.py agent_workflows/oc_runipd.py agent_workflows/agy_runipd.py agent_workflows/agy_run.py agent_workflows/completion.py agent_workflows/command_surface.py agent_workflows/selectors.py
    Success: no issues found in 7 source files (exit 0)

    $ aw specs check
    aw specs check: 53 specs checked. (exit 0)

    $ aw attention --check
    aw attention --check: the view is valid. 3733 items checked, 0 violations. (exit 0)

    $ aw sanitize --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11324,"findings":0,"evidence":["leak-scan"],"next":null} (exit 0)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: one selector grammar carried to the runner queue build and the surfaces that advertise it (completion, declarations, docs); E-01 and E-02 are the runner wiring, E-03 is the one remaining R-05 collision, and E-04/E-05 make the shipped flags discoverable and verified.

Execute only after human approval (`status: approved`, recorded with `aw set approved 45qob-cuk24 --by-human`) and after `13nor-yaz62` is executed (`item_dependencies: executed:13nor-yaz62` in `.aw/records/meta/45qob-cuk24.jsonl`). Open questions: none open.

Scope fence: the paths in `scope_paths` (recorded in `.aw/records/meta/45qob-cuk24.jsonl`, inspected with `aw show 45qob-cuk24`) are a declaration. If execution must edit a file outside the fence (such as `.aw/records/meta/12com-duv52.jsonl` updated by `aw specs note`), make the needed edit and justify it at finalize (`--scope-reason`), and acknowledge any declared path left unmodified (`--scope-ack`, including `agent_workflows/selectors.py`).

Safety rule: uncommitted changes and untracked files you did not create are not yours; never revert, stage, commit, discard, reformat, or clean up another party's work. Stop and report if a file you must edit has an unresolvable concurrent-edit conflict.

Honesty rule: run all required tests and checks and paste the ACTUAL runner output and summary lines; never claim a result you did not run.

Commits: commit only files modified for this plan through `aw commit 45qob-cuk24 -- <paths>`; never `git add -A`, a bare `git add`, `git commit -a`, or `--no-verify`; never push without explicit human instruction.

Lifecycle transition: this plan moves to `.aw/records/plans/executed/` only through `aw ipd finalize`, never a hand `git mv`, and only after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass` with pasted evidence. When `aw oc run` or `aw agy run` executes this plan, the runner owns retirement to `executed/` and runs finalize automatically upon task completion; when executed standalone by hand or by a direct agent turn, the executor runs `aw ipd finalize 45qob-cuk24`.
