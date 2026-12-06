---
id: 13nor-yaz62
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/13nor-yaz62.jsonl; use `aw show 13nor-yaz62`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Wire normalized artifact selectors into query and mutation CLI commands

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

Wire the shared normalized artifact selector flags (`97dup-pot89`) into all query and mutation CLI commands and resolve existing short-flag collisions (spec `12com-duv52` R-02, R-05, R-06).

## Scope

Attach `selectors.add_selector_args`, `selectors.parse_selector_namespace`, and `selectors.filter_records` (all from `97dup-pot89`) for `aw att`/`next`, `aw find`/`search`, `aw partition`, `aw show`, `aw set`, `aw group`, `aw rename`, `aw archive`, `aw index`, and `aw ipd board`, REPLACING each command's existing overlapping registrations; add a `dest_prefix` keyword to `add_selector_args`/`parse_selector_namespace` so `aw set` selector values never reach the write paths that read `args.priority`/`args.status`/`args.date`; move `aw att -d` (`--details`) to `--details`/`--desc`/`-desc`; hide the misspelled `--arcive-state` spelling; rename `aw specs set --date` (the only history-date write override; top-level `aw set` has no `--date`) to `--history-date` and add `--history-date` to top-level `aw set`; rename the `aw group`/`aw rename` mutation date option from `--date` to `--new-date` (dest unchanged); drop the `-p` short form of `--paths` on `aw find` and `aw search` and the `-S` short form of `--short` on `aw search`; stop `_reconstruct_apply_command` from dropping a selector `-d` value; amend spec `12com-duv52` R-05/R-06 to match; update every test that uses a moved short flag. EXCLUDES runner CLIs (`agy`, `oc`), shell completions, and docs (`45qob-cuk24`), and leaves `aw check`, `aw specs note --date`, and `aw specs migrate --date` unchanged.

## Goal

Ensure every query and mutation CLI command (`att`/`next`, `find`/`search`, `partition`, `show`, `set`, `group`, `rename`, `archive`, `index`, and `ipd board`) uses the shared normalized selector flags from `97dup-pot89` with zero short-flag collisions.

```mermaid
flowchart LR
    ATT["aw att / next"] --> SEL["selectors.add_selector_args + filter_records"]
    FIND["aw find / search"] --> SEL
    PART["aw partition"] --> SEL
    MUT["aw show / set / group / rename / archive / index / ipd board"] --> SEL
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Shared builder extension and query surfaces (`att`/`next`, `find`, `search`, `partition`)

Common rules for every E-item in this plan (each item cites them as "the common rules"):

- Register selector flags only through `selectors.add_selector_args` and read them only through `selectors.parse_selector_namespace`; never re-type a selector spelling in `cli.py`. Before adding the builder to a parser, DELETE every existing registration on that parser whose option string the builder also registers, or argparse raises `ArgumentError: argument -t/--type: conflicting option strings` at parser build time (measured at review by re-adding `-t/--type` to the `aw att` parser).
- A `ValueError` from `parse_selector_namespace`, `parse_date_expr`, or `parse_time_expr` (`97dup-pot89` E-01/E-02 raise it and leave the exit code to this plan) exits 2: a human caller gets `term.status("fail", "<command>: <message>")`, and an `--agent`/`--json` caller gets a `CommandResult(status="cannot-run", exit_code=2, summary=<message>)`, the shape `_run_plans` already uses for an unrecognized `--status` (`cli.py` around line 12996). The message keeps the offending token verbatim (`12com-duv52` R-03).
- Call `selectors.filter_records` only when `not spec.is_empty` (the `SelectorSpec.is_empty` property from `97dup-pot89` E-01), so a command run without selector flags does no extra file reads and no git pass, and its output stays byte-identical.
- Every new behavioral test drives the real CLI (`cli.main([...])` or `support.run_cli`) against a temporary repository and asserts on exit codes and output (GUIDING_PRINCIPLES P16). Mark each NEW test class `@pytest.mark.core` so the bare `python3 -m pytest` merge gate runs it; do not add a module-level `core` marker to `tests/test_attention.py`, `tests/test_cli_find.py`, or `tests/test_partition.py`, which do not carry one today.

- [x] E-05 Add a `dest_prefix: str = ""` keyword to `selectors.add_selector_args` and `selectors.parse_selector_namespace` (preserving `97dup-pot89` E-01's `include_types: bool = True` keyword), and add a `metadata_schema: 2`-aware per-path record adapter, both in `agent_workflows/selectors.py`.
  - `dest_prefix`: when non-empty, every selector `dest` the builder registers is prefixed (for example `sel_status`, `sel_not_status`, `sel_priority`, `sel_date`), and `parse_selector_namespace(args, *, include_types=True, dest_prefix="")` reads the prefixed names. The default `""` keeps `97dup-pot89` behavior unchanged; when `dest_prefix == ""` and `not_status` is unset, also honor legacy `getattr(args, "status_not", None)` so hand-constructed test namespaces (`tests/test_attention.py:1204`, `tests/test_partition.py:1724,1855`, `tests/test_cutover_log_checkers.py:77`, `tests/test_review_unreviewed_deps.py:218`) keep working. Only mutation verbs (`aw set`, `aw group`, `aw rename`, `aw archive`) pass a prefix; it exists because `status_set.py` reads `args.priority` as a value to WRITE, reads `args.status` through `_RETRY_FLAG_ALLOWLIST` (`agent_workflows/status_set.py::_RETRY_FLAG_ALLOWLIST:2452`), and reads `args.date` (`agent_workflows/status_set.py:1760,3391`), so an unprefixed selector `-p high` on `aw set` would be written into the artifact as its priority.
  - Record adapter: `selector_records(repo_root, paths) -> list[SelectorRecord]`, where `SelectorRecord` is a frozen dataclass carrying the attributes `filter_records` reads (`id`, `path`, `tree`, `native_status`, `attention_class`, `priority`, `readiness`). Under `metadata_schema: 2` (`.aw/config/project.json:43`), tracked artifact files carry only the two-key YAML mirror (`id`, `status`) while `priority`, `readiness`, and `set_id` live in `.aw/records/meta/<id6>.jsonl` (cached in `.aw/state/index.db`). Therefore `selector_records` MUST read log/index state first (reusing `selectors._cached_states_by_path` or `artifact_meta.read(mirror_id6, project_context=ctx)` under `artifact_meta.ephemeral_if_uninitialized()` when `.aw/records/meta/<id6>.jsonl` exists, following `agent_workflows/selectors.py::_declares_typed_subject:1328-1344`), and fall back to `artifact_meta.read_text(text, record_type=...)` only for legacy inline-metadata files without a metadata log. (`status_set.ArtifactRecord` carries none of priority, readiness, or attention class.) Derive `attention_class` with `attention_contract.class_of(tree, native_status)` imported lazily, and use `None` when it raises `attention_contract.UnknownNativeStatus`. Do NOT call `attention.scan` (measured at Round 1 review: about 6.27 seconds over all trees, against 0.8 to 1.2 seconds for a whole `aw find`). `selectors.py` must still not import `attention` (`97dup-pot89` E-03).
  - Tests: in `tests/test_normalized_selectors.py` (created by `97dup-pot89`; supply `--scope-reason` at finalize because this file is outside the migrated `scope_paths` checkpoint), a parser built with `dest_prefix="sel_"` parses `-p high -s draft` into `sel_priority`/`sel_status` and leaves `priority`/`status` unset; `selector_records` returns priority, readiness, native status, and attention class for BOTH a `metadata_schema: 2` log-format plan/spec/backlog item (where the `.md` file has only `id`/`status` and `priority`/`readiness` live in `.aw/records/meta/<id6>.jsonl`) and a legacy inline-metadata record.
  - Depends on: none
  - Expected outcome: A caller can attach selector flags without touching any existing `dest`, and can filter an arbitrary list of `metadata_schema: 2` or legacy artifact paths with `filter_records` without a whole-tree scan.
  - Execution state: performed

- [x] E-01 Wire the selectors into `aw att` / `aw next` (`agent_workflows/cli.py` parser around lines 6098-6335, and `agent_workflows/attention.py`), following the common rules.
  - Parser: delete the `aw att` registrations of `--type`/`-t` (dest `types`), `--status`/`-s`, `--status-not`/`-S` (formerly `dest="status_not"` at `cli.py:6271`), `--priority`/`-p`, and `--readiness`/`-r`, and call `add_selector_args(p_attention)`; keep every other `aw att` flag (`-o`, `-id`, `-b`, `-a`, `-ac`, `-na`, and the rest) unchanged. `att`, `attention`, and `next` share this one parser. Update `tests/test_attention.py:1166,1169` from `.status_not` to `.not_status` to match `97dup-pot89` E-01's canonical `dest="not_status"`.
  - `-d`: re-register `--details` (dest `details`, `store_true`) with the visible alias `--desc`, and register `-desc` in a separate `add_argument` call with the same `dest`, `action="store_true"`, `default=argparse.SUPPRESS`, and `help=argparse.SUPPRESS`, so `-d` is free for the selector filename-date flag. Update the `attention.py` docstring ("identically to `aw att -d`") to say `aw att --details`.
  - `--arcive-state`: it already sits in one `_RunStatusAction` call with `--active-state`, `--archive-state`, `--run-status`, `--runs-status`, `-as`, and `-ars` (`agent_workflows/cli.py:6318`), so the "typo fix" is to HIDE the misspelling, not to add a spelling. Remove `--arcive-state` from that call and register it in a separate call inside the same mutually exclusive group with `dest="run_status"`, `action=_RunStatusAction`, and `help=argparse.SUPPRESS`. Keep the `run_status`, `arcive_state`, and `active_state` namespace attributes, because `agent_workflows/cli.py::_RunStatusAction:1384` sets all three, `agent_workflows/attention.py` reads them, and `tests/test_attention.py`, `tests/test_attention_excluded_tree_selector.py`, and `tests/test_empty_result_convention_doc.py` build namespaces with them. Update the `agent_workflows/attention.py:4339` docstring to name `--active-state`.
  - Filtering: in `agent_workflows/attention.py` (around lines 4923-5095), build the filters from `parse_selector_namespace(args)` and apply `filter_records` to the scanned items, so the new dimensions (`-T`, `-P`, `-R`, set id, `-d/-D`, `--mtime`, `--ctime`) work and the existing ones keep their answers.
  - `-o` help text: say that `mtime` and `ctime` are git history times with a stat fallback (the help-text half `97dup-pot89` E-03 leaves to this plan), and that in `--mtime`/`--ctime` relative windows `m` means MINUTES.
  - Tests (`tests/test_attention.py`): `-T`, `-P`, `-R`, `--sid`/`-sid`, `--nsid`/`-nsid`, `-d 2026`, `-D`, and `--mtime 7d` narrow the output; `--desc` and `-desc` show details; `-d` no longer means details; `--arcive-state running` still parses to `run_status == ["running"]` and is absent from `format_help()`; `-d 2026-13-40` exits 2 naming the token; existing lines 1166 and 1169 assert `.not_status`.
  - Depends on: E-05
  - Expected outcome: `aw att` accepts the full `12com-duv52` R-02 matrix, `--desc`/`-desc` show details, and `--arcive-state` still works but is hidden from `--help`.
  - Execution state: performed

- [x] E-06 Wire the selectors into `aw find` (`agent_workflows/cli.py`: the noun-verb loop around lines 5518-5760 and `agent_workflows/cli.py::_run_find_impl:16919`), following the common rules.
  - Parser: on the `find` parser only, stop registering the loop's `--status` (a single `Store`), `--status-not`/`-S`, `--set`, and `--date` (help "Date (YYYYMMDD; default preserves existing date or today)", a mutation value that no find code path reads), drop the `-p` short form from `--paths` (keep `--paths`), and call `add_selector_args(_p, allow_set_alias=True)`. `find` has a positional TYPE and no `-t` today: the positional TYPE resolves the base type set as it does now, and `-t`/`-T` then narrow and exclude within it, so a disjoint pair returns an empty result under the repository's empty-result convention.
  - Readers: find consumes `--status` as one string today (`plans_index.query`, `cli.py` lines 16083-16459, `16977-17045`, and the `explicit_flags` namespace). Remove the `status`, `status_not`, and `set` values from those backend calls and from `explicit_flags`, and instead apply `filter_records(selector_records(repo_root, matched_paths), spec)` to the matched paths. Keep the `65neb-hiq83` status validation by validating each selector status value with the same rule. `agent_workflows/cli.py::_build_find_continuation_parts:16853` echoes each selector value with its canonical long spelling.
  - Tests (`tests/test_cli_find.py`): `aw find plans -p high`, `-P low`, `-r go`, `--sid <set>`, `--set <set>` (the compatibility alias), `-s a -s b`, `-S done`, and `-d 2026` each select the expected records; `--paths` prints paths; `-p` without a value is a usage error, not paths mode.
  - Depends on: E-05
  - Expected outcome: `aw find` accepts the R-02 matrix, `-p` means priority, `--paths` prints paths, and existing `--status`/`--set` invocations give the same answers as before.
  - Execution state: performed

- [x] E-07 Wire the selectors into `aw search` (`agent_workflows/cli.py`: the `search` branch of the noun-verb loop around lines 5600-5740 and `agent_workflows/cli.py::_run_search:17655`), following the common rules.
  - Parser: delete search's own `--type`/`-t`/`--tree` (dest `types`), `--status`/`-s`, and `--status-not` registrations and the loop's `--set` and `--date` on `search`, drop the `-p` short form from `--paths` and the `-S` short form from `--short` (keep both long forms), and call `add_selector_args(_p, allow_set_alias=True)`. `-n` (line numbers), `-l` (files only), and `-F` (full) are not selector spellings and stay. Spec `12com-duv52` R-05 names only `search -S`; search ALSO has `-p/--paths` (used 16 times in `tests/test_cli_search.py`), which collides with selector `-p`, so E-10 adds it to R-05.
  - Readers: `_run_search` reads `types`, `status`, and `status_not` as lists today (`cli.py:17699-17786`); route them through `parse_selector_namespace(args)` and apply `filter_records(selector_records(repo_root, candidate_paths), spec)` before the regex pass, so `-p`, `-r`, set id, and the date/time dimensions also narrow the search. Preserve the `"status_not"` key in JSON `data["data"]["filters"]` when `spec.not_statuses` is non-empty (pinned by `tests/test_cli_search.py::test_status_not_json_metadata:357-373`).
  - Tests (`tests/test_cli_search.py`): `-p high`, `-S done`, `-T backlog`, and `--sid <set>` narrow results; `--short` and `--paths` keep their output formats; JSON `filters.status_not` metadata stays intact.
  - Depends on: E-05
  - Expected outcome: `aw search` accepts the R-02 matrix, and `--paths` and `--short` work in their long forms only.
  - Execution state: performed

- [x] E-02 Wire the selectors into `aw partition` (`agent_workflows/cli.py` parser around line 5309-5430 and `agent_workflows/partition.py`), following the common rules.
  - Parser: keep partition's own `-t`/`--type`/`--tree` (dest `artifact_type`, a single `Store` with choices `plans`/`backlog`/`specs` and type inference from selectors), because one partition run schedules exactly one tree and Set cohesion depends on that; call `add_selector_args(p_partition, include_types=False)` after deleting partition's `-s`/`--status`, `--status-not`, and `-p`/`--priority` registrations. `-T` is therefore not offered on partition; E-10 records this in `12com-duv52` R-06. `-n/--shards` and `-o/--order-by` are not selector spellings and stay.
  - Readers: `_run_partition_impl` reads `status`, `status_not`, and `priority` as lists and passes them to `agent_workflows/partition.py::collect:1700`; read them from `parse_selector_namespace(args, include_types=False)` instead, and apply `filter_records` to `collect`'s result for readiness, set id, and the date/time dimensions. Map the `ValueError` through the existing `except ValueError` blocks in `agent_workflows/partition.py`, which already return 2. Preserve Set cohesion, `--split-sets`, `--allow-partial-sets`, and explicit re-review admission.
  - Tests (`tests/test_partition.py`): `-P low`, `-r go-pending-approval`, `--sid <set>`, and `-d 2026` narrow the candidates; an invalid `--mtime 7x` exits 2; existing `-s`/`-p` invocations give the same shards.
  - Depends on: E-05
  - Expected outcome: `aw partition` filters candidates with the same `SelectorSpec` as `aw att` and `aw find`, and exits 2 on an invalid date or time expression.
  - Execution state: performed

### Task group 2: Inspection and mutation surfaces (`show`, `archive`, `index`, `ipd board`, `group`, `rename`, `set`)

Safety rule for the mutation verbs (`set`, `group`, `rename`, `archive`): selector flags only NARROW the targets the command already resolves; they never widen them. `aw set` keeps its rule that at least one positional target selector is required (`agent_workflows/status_set.py`, "aw set: at least one target selector (id6, setid, or filename) is required."), `aw group` and `aw rename` keep requiring a positional selector or `--id`, and `aw archive` filters only the candidates its own target or age sweep produced. Flags alone never select a mutation target set, so the bulk-write confirmation refusal in `agent_workflows/status_set.py` still sees every write it saw before. These four verbs pass `dest_prefix="sel_"` and `allow_set_alias=False`, because `--set` on `group`/`rename` is the NEW Set id (`plans_refs.py`, `research_refs.py`, `artifact_rename.py`).

- [x] E-03 Wire the selectors into the read-only inspection verbs `aw show`, `aw archive` (preview), `aw index`, and `aw ipd board` in `agent_workflows/cli.py`, following the common rules.
  - `aw show` (`agent_workflows/cli.py::_run_show:14505`; today only `action_ref`, `--history`, and `--format`): call `add_selector_args(p_show)`, and apply `filter_records(selector_records(repo_root, unique), spec)` to the hits `selectors.resolve_selectors` returns. When the token matched records but the filter removed all of them, emit an empty result that names the active filter, NOT the `selector_tokens_naming_no_artifact` refusal, which would falsely say the token names no artifact.
  - `aw archive` (`type_or_target`, `target`, `-a/--age`, `--keep`, `--keep-last`, `--apply`, `--force`): call `add_selector_args(p_archive, dest_prefix="sel_", allow_set_alias=False)`; `-a/--age` is not a selector spelling and stays. Apply `filter_records` to the candidate list after `plans_archive.sweep_candidates` and `research_archive.sweep_candidates`, and to the explicit-target list from `plans_archive._find_targets`, before the preview is printed and before any `--apply` move.
  - `aw index`: `agent_workflows/meta_cli.py::index_alias:873-916` only rebuilds the cache or runs `--check`; it lists nothing, so a selector cannot narrow anything. On the `index` parser, replace the noun-verb loop's `--status`, `--status-not`/`-S`, `--set`, and `--date` with `add_selector_args(_p)` so the flags parse uniformly, and when `not spec.is_empty`, add one `info` diagnostic (or stderr line for a human) saying selector flags are accepted and ignored by `aw index` and naming `aw find` as the listing command, exactly as `index_alias` already treats `--limit`. Record this meaning in spec `12com-duv52` R-06 (E-10).
  - `aw ipd board` (`agent_workflows/cli.py::_run_plans:13079`): replace `--status` (dest `status_filter`, a single value) and `--status-not` (`dest="status_not_filter"`, `cli.py:2486`) with `add_selector_args(p_ipd_board, include_types=False)`; parse with `parse_selector_namespace(args, include_types=False)`, map the parsed status values onto the existing validation (each value must satisfy `plans_mod.normalize_status(v) in plans_mod.RECOGNIZED`, else exit 2 with the existing "Unrecognized --status" message) and filtering, and apply `filter_records` to the board rows for the remaining dimensions.
  - Tests: `tests/test_cli_show.py` (`-s`, `--sid`, and a filter that empties the hits), `tests/test_plans_archive_selectors.py` (`-s`/`-d` narrow an archive preview; nothing outside the narrowed set moves under `--apply`), `tests/test_index_aliases.py` (`aw index plans -s draft` exits as before and prints the ignored-flags notice), and `tests/test_plans_board.py` (`aw ipd board -s approved`, `-S executed`, and `--status bogus` exiting 2).
  - Depends on: E-05
  - Expected outcome: `aw show`, `aw archive`, `aw index`, and `aw ipd board` accept the R-02 matrix (board without `-t/-T`), narrow their output where they list records, and leave unfiltered output unchanged.
  - Execution state: performed

- [x] E-08 Wire the selectors into `aw group` and `aw rename` (the noun-verb loop in `agent_workflows/cli.py` around lines 5518-5760, and `agent_workflows/cli.py::_reconstruct_apply_command:15406`), following the common rules and the mutation safety rule.
  - Mutation date (OQ-01, resolved by the maintainer 2026-11-25, option A): the loop registers `--date` on `group` and `rename` (`agent_workflows/cli.py:5736`) as a MUTATION value, the new filename date, read in `agent_workflows/research_refs.py`. On `group` and `rename` ONLY, register that option as `--new-date` with `dest="date"` and the same `default=None` and help text, and do not register the loop's `--date` there. Because the `dest` stays `date`, `research_refs.py` and every other reader stay unchanged. The selector `-d/--date` and `-D/--date-not` then filter by filename date on these two verbs exactly as on every other selecting command. Leave `aw research set-assign --date` (`cli.py:4323`) and the other `aw research`/`aw specs`/`aw prompts`/`aw backlog` creation or note `--date` options unchanged; they are not in spec `12com-duv52` R-06 and register their own parsers. No existing test or doc passes `--date` to the noun-verb `group` or `rename` (verified at Round 2 review), so there are no callers to migrate. A hidden `--date` alias for the mutation date is impossible here, because the selector owns `--date` on these parsers.
  - Parser: on `group` and `rename`, delete the loop's `--status` (no `group`/`rename` code path reads it; verified at Round 1 review) and `--status-not`/`-S`, then call `add_selector_args(_p, dest_prefix="sel_", allow_set_alias=False)` after registering `--new-date`. The prefix keeps the selector date at `sel_date`, which never shadows the mutation `date`. `--new-date`, `--set`, `--slug`, `--order`, `--id`, `--rename`, `--no-refs`, `--to-id6`, `--force`, and `--allow-invalid-order` stay as mutation options.
  - Filtering: apply `filter_records` to the records the positional selectors resolve before planning the moves; a selector flag never adds a record.
  - `_reconstruct_apply_command` (`agent_workflows/cli.py:15406`): it rebuilds the `--apply` retry from `sys.argv` and today skips `-d` plus the next token as if `-d` were `--dir`, but the `group`/`rename` parsers register `--dir` with no `-d`. Skip only `--dir` and `--dir=`, so a selector `-d 2026` survives into the printed `--apply` command and the retry cannot widen the move.
  - Tests: `tests/test_artifact_group.py`, `tests/test_artifact_rename.py`, and `tests/test_plans_rename_selectors.py`: `-s`/`-d`/`--sid` narrow the preview, nothing outside the narrowed set is renamed under `--apply`, the printed `--apply` command keeps `-d <value>`, `--new-date 20261201` sets the new filename date, and `-d 2026` with `--new-date 20261201` on one invocation narrows by the old date while writing the new one.
  - Depends on: E-05
  - Expected outcome: `aw group` and `aw rename` accept the selector flags (including `-d/--date` as a filter) as narrowing filters, take the new filename date from `--new-date`, and print an `--apply` command that reproduces the narrowed selection.
  - Execution state: performed

- [x] E-09 Wire the selectors into top-level `aw set` and rename the history-date override, in `agent_workflows/cli.py` and `agent_workflows/status_set.py`, following the common rules and the mutation safety rule.
  - Correct target: spec `12com-duv52` R-05 and the earlier text of this plan say to rename `aw set`'s `--date`, but top-level `aw set` has NO `--date` (its own options are `-m`, `-y`, and the positional `args`). The only history-date write override on a `set` command is `aw specs set --date` (and its `aw spec set` spelling; `agent_workflows/cli.py:8019`), which `run_set_command` reads only for specs (`agent_workflows/status_set.py:1760,3391`). Rename that option to `--history-date` with `dest="history_date"`, update those two readers and `agent_workflows/status_set.py::_spec_date_refusal:806-815` (so the schema-2 refusal says `--history-date is refused once metadata_schema is 2`), change the retry allow-list entry `("date", "--date", True)` (`agent_workflows/status_set.py::_RETRY_FLAG_ALLOWLIST:2475`) to `("history_date", "--history-date", True)`, and add the same `--history-date` option to top-level `aw set`, where it applies only to spec targets exactly as on `aw specs set`. Keep no hidden `--date` alias (decision `D-2`; the flag is unreleased, absent from tag `v1.3.0-rc.1`). `aw specs note --date` (`cli.py:8050`), `aw specs migrate --date` (`cli.py:8095`), and `aw backlog note --date` (`cli.py:7633`) select nothing and stay unchanged.
  - Selectors: attach `add_selector_args(p_set, dest_prefix="sel_", allow_set_alias=False)` to top-level `aw set` ONLY. Never attach them to `aw specs set`, `aw backlog set`, or `aw ipd set`, where `--status` is the target status and `--priority` is a value to write. In `run_set_command`, apply `filter_records` to `matched_records` after positional resolution and before the orchestrator sort and the confirmation refusal.
  - Retry command: `agent_workflows/status_set.py::_retry_command:2480` emits only scalar allow-list values today. Extend it so each element of every non-empty `sel_*` list is emitted with its canonical long spelling, so the printed retry of a refused bulk write keeps its narrowing.
  - Tests: `tests/test_status_set.py` (`aw set reviewed <setid> -s to-review` writes only the matching plans; `-p high` on `aw set` writes no priority; flags without a positional selector still fail with the existing message; the refused bulk write's retry command carries `--status to-review`) and `tests/test_event_overrides.py` (`test_specs_set_date_is_refused_at_schema_2_and_leaves_the_fixture_byte_identical:210-223`: `--history-date` replaces `--date` and updates the schema-2 refusal assertion to `"--history-date is refused once metadata_schema is 2"`, adds a `schema=1` temp-repo test proving `--history-date` writes the requested history date for `aw specs set` and `aw set`, and asserts `aw specs set --date` exits 2 as a usage error).
  - Depends on: E-05
  - Expected outcome: `aw set` narrows its targets with selector flags without changing any written value, `aw specs set --history-date` and `aw set --history-date` override the spec history date on pre-schema-2 repos (and refuse cleanly at `metadata_schema: 2`), and `-d`/`--date` on `aw set` select by filename date.
  - Execution state: performed

### Task group 3: Spec amendment and existing-test migration

- [x] E-10 Amend spec `12com-duv52` (`.aw/records/specs/to-review/20261122-specnormsel-01-12com-duv52-normalized-selectors-show-and-verb-first-cli.spec.md`, still `to-review`) so its contract matches what this plan builds: in R-05, retarget the history-date rename from `aw set` to `aw specs set`/`aw spec set` (with `aw set` gaining `--history-date`), add `aw search -p` (`--paths`) to the moved short flags, and state that the `aw group`/`aw rename` mutation date moves from `--date` to `--new-date` so `-d/--date` filters there as everywhere else; in R-06, state that `aw partition` offers no `-T` because one run schedules one tree, that `aw ipd board` offers no `-t/-T`, and that `aw index` accepts and ignores selector flags with a notice; in AC-03, replace "`aw set` (`--history-date`)" with "`aw set` and `aw specs set` (`--history-date`)". Record the amendment via `aw specs note 12com-duv52 --message "..."` naming plan `13nor-yaz62` (under `metadata_schema: 2`, this appends a `note` event to `.aw/records/meta/12com-duv52.jsonl` rather than writing a `## Workflow history` section in the spec body; supply `--scope-reason` at finalize for `.aw/records/meta/12com-duv52.jsonl`).
  - Depends on: E-03, E-08, E-09
  - Expected outcome: Spec `12com-duv52` R-05, R-06, and AC-03 describe the flags this plan ships, and `aw show 12com-duv52 --history` records the amendment note naming `13nor-yaz62`, so `45qob-cuk24` (completions and docs) is reviewed against the shipped contract.
  - Execution state: performed

- [x] E-04 Migrate every existing test that uses a moved short flag, and run the whole validation.
  - Moved-flag users verified at review: `aw find -p` meaning paths in `tests/test_find_filters.py` (19 uses), `tests/test_cli_find.py` (lines 62, 81, 275, 377, 388, 398), `tests/test_cutover_log_cli_creators_and_find.py` (lines 233, 535, 603; added after Round 2, so supply `--scope-reason` at finalize), `tests/test_index_aliases.py:303` (`_run(repo, ["find", *argv, "-p"])`), and `tests/test_record_builder_slow.py:57` (`support.run_cli("find", "-p", ...)`; marked `slow`); `aw search -p` meaning paths in `tests/test_cli_search.py` (15 uses) and `aw search -S` meaning short at line 200. Change each to `--paths` or `--short`. `aw att -d` meaning details has no CLI test user (the details tests call the renderer with `details=True`). `tests/test_completion.py` (`aw find backlog -S g`) keeps its meaning, because `-S` stays "not status" on `find`; its candidate lists belong to `45qob-cuk24`.
  - Depends on: E-01, E-02, E-03, E-05, E-06, E-07, E-08, E-09, E-10
  - Expected outcome: No test uses `-p` or `-S` in a meaning this plan removed, and every command in `## Required tests / validation` exits 0.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Parser facts (argparse dump of `cli._build_parser()` at review, `AW_NO_REEXEC=1`): `att`, `attention`, and `next` share one parser; `spec` and `specs` share one. `aw att` already has append flags `-t` (dest `types`), `-s`, `-S` (dest `status_not`), `-p`, and `-r`, plus `-d` meaning `--details`. `aw find` has `-p/--paths`, a single-`Store` `--status`, `--status-not/-S`, `--set`, `--date`, and a positional TYPE, but no `-t`. `aw search` has `-p/--paths`, `-S/--short`, `-n`, `-l`, `-F`, an append `-t/--type/--tree` (dest `types`), an append `-s/--status`, and `--status-not` with no short form. `aw partition` has `-t/--type/--tree` (dest `artifact_type`, single `Store`), append `-s`, `--status-not`, and `-p`, plus `-n/--shards` and `-o/--order-by`. Top-level `aw set` has `-m`, `-y`, and positional `args` and NO `--date`, `--status`, or `--priority`; `aw specs set` has `--status`, `--priority`, and `--date`. `aw ipd board` has `--status` (dest `status_filter`) and `--status-not` (dest `status_not_filter`). `aw show` has `action_ref`, `--history`, and `--format`. `aw archive` has `type_or_target`, `target`, `-a/--age`, `--keep`, `--keep-last`, `--apply`, and `--force`.
- The noun-verb loop (`cli.py` around lines 5518-5745) registers the same `--status`, `--status-not/-S`, `--id`, `--set`, `--topic`, `--limit`, `--slug`, `--order`, `--date`, `--rename`, `--apply`, `--no-refs`, `--to-id6`, and `--force` on `check`, `find`, `search`, `index`, `rename`, and `group`, so each verb's selector wiring must delete the overlapping registrations for that verb only. `aw check` is not in spec `12com-duv52` R-06 and keeps its flags.
- Re-registering an option string that a parser already has raises `argparse.ArgumentError` ("conflicting option strings") when the parser is built (measured at review). With `allow_abbrev=False` (`_AwArgumentParser`), `-nsid x -n 3`, `-desc`, `-sdraft`, and `-sid abc` parse without conflict.
- Release state: `aw specs set --date`, `aw att --details`, `--arcive-state`, and the noun-verb `--date` are all absent from tag `v1.3.0-rc.1` (the latest tag), and release `2.0.0` is `planned`, so every flag this plan renames is unreleased.
- `aw specs set --date` (renamed to `--history-date` in E-09) is refused once `metadata_schema` is 2 (`agent_workflows/status_set.py::_spec_date_refusal:806-815`; spec `45xew-rij49`). This repository's `.aw/config/project.json:43` is now at `"metadata_schema": 2` (cutover landed 2026-12-03), so `--history-date` is refused here and writes only in pre-schema-2 repositories; `tests/test_event_overrides.py` covers both cases in isolated temporary repositories.
- Core marker: `tests/test_index_aliases.py`, `tests/test_event_overrides.py`, `tests/test_status_set.py`, and `tests/test_cli_search.py` carry a module-level `pytest.mark.core`; `tests/test_cli_find.py`, `tests/test_attention.py`, `tests/test_partition.py`, `tests/test_find_filters.py`, and `tests/test_completion.py` do not; `tests/test_record_builder_slow.py` is marked `slow`.
- `aw runs` (`-s`/`-S`), `aw runners` (`-t`), and `pwatch` (`-r`/`-R`/`-d`) are exempt from selector short-flag normalization per spec `12com-duv52` R-05.

## Findings

- Each selecting command hand-registers its own subset of selector flags with different types (single `Store` on `find --status` and `ipd board --status`, `append` on `att`/`search`/`partition`), different short forms, and different dests, so the same spelling means different things across commands (`-p` is priority on `att`/`partition` and paths on `find`/`search`; `-S` is not-status on `att`/`find` and short output on `search`; `-d` is details on `att`).
- The status-set write path reads `args.priority`, `args.status`, and `args.date` as values to write or echo, so selector flags on `aw set` need dests that no write path reads (E-05 `dest_prefix`).
- The noun-verb `--date` on `aw group`/`aw rename` sets the new filename date, which collides with the selector `-d/--date` filter; the maintainer chose to rename it to `--new-date` (OQ-01, E-08).
- The `--apply` retry rebuilt by `_reconstruct_apply_command` drops any `-d <value>` pair, which would silently widen a narrowed `group`/`rename` (E-08).
- The record type `status_set.ArtifactRecord` carries no priority, readiness, or attention class, and the only scan that does (`attention.scan`) takes about 6 seconds, so a per-path adapter is needed (E-05).
- Spec `12com-duv52` R-05 names the wrong command for the history-date rename and omits `search -p`; E-10 amends it.

## Proposed changes (ordered, validatable)

1. Extend the shared builder with `dest_prefix` and a per-path record adapter (`E-05`).
2. Wire `aw att`/`next`, hide `--arcive-state`, and move `-d` to `--details`/`--desc` (`E-01`).
3. Wire `aw find` and `aw search`, dropping `-p` for paths and search's `-S` for short (`E-06`, `E-07`).
4. Wire `aw partition` (`E-02`).
5. Wire the read-only inspection verbs `aw show`, `aw archive`, `aw index`, and `aw ipd board` (`E-03`).
6. Wire `aw group`/`aw rename`, move their mutation date to `--new-date`, and fix the `--apply` retry (`E-08`).
7. Wire `aw set` and rename `aw specs set --date` to `--history-date` (`E-09`).
8. Amend spec `12com-duv52` (`E-10`).
9. Migrate existing moved-flag tests and run the full validation (`E-04`).

```mermaid
flowchart LR
    E05["E-05 dest_prefix + record adapter"] --> Q["E-01 att, E-06 find, E-07 search, E-02 partition"]
    E05 --> R["E-03 show, archive, index, ipd board"]
    E05 --> M["E-08 group/rename, E-09 set"]
    R --> E10["E-10 spec amendment"]
    M --> E10
    Q --> E04["E-04 test migration + validation"]
    E10 --> E04
```

## Deferred / out of scope (with reason)

- Runner CLIs (`agy`, `oc`), shell completions (`agent_workflows/completion.py`, `tests/test_completion.py`), and user docs: owned by Order 03 (`45qob-cuk24`).
  - Carrier: 45qob-cuk24
- `aw check`, `aw specs note --date`, and `aw specs migrate --date`: not artifact-selecting surfaces in spec `12com-duv52` R-06, so they keep their flags.
  - Carrier-Declined: not in the R-06 command list; no selection happens on these verbs.

## Scope check

- Over-scope: none; this plan touches only query and mutation CLI surfaces, the shared builder extension they need, the spec text describing them, and their tests.
- Under-scope: none known after review; every non-runner command in spec `12com-duv52` R-06 has an E-item.
- Size: 10 E-items and 20 work Scope-Paths exceed the `IPD-Z603` guidance (about 5 E-items and 8 work Scope-Paths). This is advisory. Each E-item is one command surface with its own V-item, so the plan can be executed one item at a time; splitting it into a query child (E-05, E-01, E-06, E-07, E-02) and a mutation child (E-03, E-08, E-09, E-10, E-04) is a reasonable alternative a human may choose at approval.

## Required tests / validation

- `python3 -m pytest -o addopts="" -q -n auto tests/test_normalized_selectors.py tests/test_attention.py tests/test_cli_find.py tests/test_find_filters.py tests/test_cutover_log_cli_creators_and_find.py tests/test_cli_search.py tests/test_partition.py tests/test_partition_set_cohesion.py tests/test_cli_show.py tests/test_plans_archive_selectors.py tests/test_index_aliases.py tests/test_plans_board.py tests/test_artifact_group.py tests/test_artifact_rename.py tests/test_plans_rename_selectors.py tests/test_status_set.py tests/test_event_overrides.py tests/test_attention_excluded_tree_selector.py tests/test_empty_result_convention_doc.py tests/test_record_builder_slow.py` (the `-o addopts=""` reset also runs the `slow` file).
- The bare core gate: `python3 -m pytest`.
- `python3 -m mypy agent_workflows/cli.py agent_workflows/partition.py agent_workflows/status_set.py agent_workflows/attention.py agent_workflows/selectors.py`
- `aw specs check` (after E-10), `aw attention --check`, and `aw sanitize --agent`.

## Spec / documentation sync

- Implements spec `12com-duv52` R-02, R-05, and the query and mutation portion of R-06 (`12com-duv52` AC-03). Spec `12com-duv52` is still `to-review`.
- Amends spec `12com-duv52` R-05, R-06, and AC-03 (E-10, declared in `scope_paths`), because R-05 names `aw set` for a `--date` flag that only `aw specs set` has, and omits the `aw search -p` collision; leaving the spec unchanged would make `45qob-cuk24` document and complete flags that do not exist.
- Reference docs and shell completions sync in Order 03 (`45qob-cuk24`), which must advertise `--new-date` (not `--date`) as the `aw group`/`aw rename` mutation date and `-d/--date` as their filename-date filter. Cross-plan note: `45qob-cuk24` lists `tests/test_record_builder_slow.py` as its own but its `scope_paths` omits it; this plan now owns the `find -p` change there (E-04). `15vom-fum68` (Set `cliverbs`, Order 02, depends on `45qob-cuk24`) restructures `aw show` later and must keep the selector flags E-03 adds.

## Open questions

### OQ-01: What should the group/rename mutation `--date` become?
- Blocking: yes
- Status: resolved
- Owner: maintainer
- Finding: PR-004
- Carrier: 46pir-taf44
- Resolution or deferral rationale: RESOLVED 2026-11-25 by the maintainer (terminal channel): option A. Rename the `group`/`rename` mutation option string to `--new-date`, keeping `dest="date"`, so `-d/--date` filters uniformly; E-08, V-08, and E-10 implement it. Question as posed: `aw group` and `aw rename` use `--date` today to SET the new filename date (`research_refs.py` lines 765 and 866), and spec `12com-duv52` R-02 gives `-d/--date` to every selecting command as a filename-date FILTER. Option A (recommended, medium strength): rename the mutation option string to `--new-date`, keeping `dest="date"`, so `-d/--date` filters uniformly. Option B: keep the mutation `--date` and offer no `-d/--date`/`-D` filter on these two verbs, recorded in R-05. The flag is unreleased (absent from tag `v1.3.0-rc.1`), so either choice is reversible before 2.0.0.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

Every pytest evidence block below must show test names (for example `python3 -m pytest -o addopts="" -v <file> -k <expr>`) and the `N passed` summary line.

- [x] V-01 validates E-01
  - Required evidence: Pasted pytest output from `tests/test_attention.py` proving that `aw att` narrows output with `-T`, `-P`, `-R`, `--sid`/`-sid`, `--nsid`/`-nsid`, `-d 2026`, `-D`, and `--mtime 7d`; that `--desc` and `-desc` show details and `-d` no longer does; that `--arcive-state running` parses to `run_status == ["running"]` and is absent from `format_help()`; and that `-d 2026-13-40` exits 2 with the token in the message.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -v tests/test_attention.py -k "AttentionNormalizedSelectorsTests or AttentionFilteringTests"
    tests/test_attention.py::AttentionNormalizedSelectorsTests::test_invalid_date_expression_exits_2_naming_token PASSED [ 16%]
    tests/test_attention.py::AttentionNormalizedSelectorsTests::test_desc_and_single_dash_desc_show_details_and_d_is_date PASSED [ 33%]
    tests/test_attention.py::AttentionNormalizedSelectorsTests::test_arcive_state_hidden_from_help_but_still_parses PASSED [ 50%]
    tests/test_attention.py::AttentionNormalizedSelectorsTests::test_selector_dimensions_narrow_output PASSED [ 66%]
    tests/test_attention.py::AttentionFilteringTests::test_token_parsing_and_item_filtering PASSED [ 83%]
    tests/test_attention.py::AttentionFilteringTests::test_cli_filtering_and_open_questions PASSED [100%]
    ======================= 6 passed, 83 deselected in 0.79s =======================
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Pasted pytest output from `tests/test_partition.py` and `tests/test_partition_set_cohesion.py` proving `aw partition` narrows candidates with `-P`, `-r`/`-R`, `--sid`/`--nsid`, `-d`/`-D`, `--mtime`, and `--ctime`; that `--mtime 7x` exits 2; and that existing `-s`/`-p` runs and Set-cohesion tests give unchanged shards.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -v tests/test_partition.py -k "TestPartitionNormalizedSelectors"
    tests/test_partition.py::TestPartitionNormalizedSelectors::test_partition_filters_by_priority_readiness_set_date_and_times PASSED [ 50%]
    tests/test_partition.py::TestPartitionNormalizedSelectors::test_partition_invalid_mtime_exits_2_naming_token PASSED [100%]
    ======================= 2 passed, 36 deselected in 0.41s =======================

    $ python3 -m pytest -o addopts="" -v tests/test_partition_set_cohesion.py
    tests/test_partition_set_cohesion.py::test_selection_with_no_orchestrators PASSED [  3%]
    tests/test_partition_set_cohesion.py::test_render_set_block_bubbles_colors_and_same_set_cause_dedup PASSED [  7%]
    tests/test_partition_set_cohesion.py::test_standalone_approved_prereq_satisfies_orchestrated_set PASSED [ 11%]
    tests/test_partition_set_cohesion.py::test_partition_prerequisite_already_executed_on_disk PASSED [ 15%]
    tests/test_partition_set_cohesion.py::test_all_children_finished_except_orchestrator PASSED [ 19%]
    tests/test_partition_set_cohesion.py::test_unsatisfied_dependency_lists_prereqs_and_inspect_commands PASSED [ 23%]
    tests/test_partition_set_cohesion.py::test_partition_action_review_admits_explicit_rereview_ids_and_guards_sets_and_orchestrators PASSED [ 26%]
    tests/test_partition_set_cohesion.py::test_partition_set_with_executed_orchestrator_and_unsatisfied_child PASSED [ 30%]
    tests/test_partition_set_cohesion.py::test_review_partition_hints_review_unreviewed_deps_when_relevant PASSED [ 34%]
    tests/test_partition_set_cohesion.py::test_color_and_no_color PASSED     [ 38%]
    tests/test_partition_set_cohesion.py::test_backlog_and_specs_unaffected PASSED [ 42%]
    tests/test_partition_set_cohesion.py::test_agent_refusal_record PASSED   [ 46%]
    tests/test_partition_set_cohesion.py::test_cohesion_orchestrator_and_children_share_shard PASSED [ 50%]
    tests/test_partition_set_cohesion.py::test_partition_split_sets_review_keeps_orchestrator_in_shards PASSED [ 53%]
    tests/test_partition_set_cohesion.py::test_allow_partial_sets_selector_setid PASSED [ 57%]
    tests/test_partition_set_cohesion.py::test_oversized_set_kept_whole PASSED [ 61%]
    tests/test_partition_set_cohesion.py::test_partition_unsatisfied_cross_set_dependency_refusal PASSED [ 65%]
    tests/test_partition_set_cohesion.py::test_partition_split_sets_and_single_shard_hint_for_plans PASSED [ 69%]
    tests/test_partition_set_cohesion.py::test_unauthored_child_row_refusal PASSED [ 73%]
    tests/test_partition_set_cohesion.py::test_default_refusal_incomplete_set PASSED [ 76%]
    tests/test_partition_set_cohesion.py::test_max_truncation_refusal PASSED [ 80%]
    tests/test_partition_set_cohesion.py::test_filtered_out_child_and_setid_selection PASSED [ 84%]
    tests/test_partition_set_cohesion.py::test_allow_partial_sets PASSED     [ 88%]
    tests/test_partition_set_cohesion.py::test_partition_set_with_active_child_blocks_batch PASSED [ 92%]
    tests/test_partition_set_cohesion.py::test_partition_split_sets_for_backlog PASSED [ 96%]
    tests/test_partition_set_cohesion.py::test_partition_executed_orchestrator_mixed_sibling_statuses_does_not_refuse PASSED [100%]
    ============================== 26 passed in 3.38s ==============================
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Pasted pytest output with one named test per command: `tests/test_cli_show.py` (`aw show` with `-s` and `--sid`, and the filtered-to-empty result that is not the no-artifact refusal), `tests/test_plans_archive_selectors.py` (an archive preview narrowed by `-s`/`-d`, and no file outside the narrowed set moved under `--apply`), `tests/test_index_aliases.py` (`aw index plans -s draft` exit code unchanged plus the ignored-flags notice), and `tests/test_plans_board.py` (`aw ipd board -s approved`, `-S executed`, and `--status bogus` exiting 2).
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -v tests/test_cli_show.py tests/test_plans_archive_selectors.py tests/test_index_aliases.py tests/test_plans_board.py -k "NormalizedSelectors or test_index_accepts_and_ignores_selector_flags_with_notice"
    tests/test_index_aliases.py::test_index_accepts_and_ignores_selector_flags_with_notice PASSED [ 25%]
    tests/test_plans_archive_selectors.py::TestArchiveNormalizedSelectors::test_archive_preview_and_apply_narrowed_by_status_and_date PASSED [ 50%]
    tests/test_cli_show.py::ShowNormalizedSelectorsTests::test_show_narrows_with_status_and_sid_and_filtered_empty_is_exit_0 PASSED [ 75%]
    tests/test_plans_board.py::BoardNormalizedSelectorsTests::test_ipd_board_normalized_selectors PASSED [100%]
    ======================= 4 passed, 40 deselected in 1.02s =======================
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Pasted output of `git grep -n -E '"(find|search)"[^]]*"-p"|"search"[^]]*"-S"' tests/` returning no line in which `-p` means paths or search's `-S` means short; and pasted runner output, with summary lines and exit codes, of every command in `## Required tests / validation` (the targeted pytest run, the bare `python3 -m pytest`, `mypy`, `aw specs check`, `aw attention --check`, and `aw sanitize --agent`), all exiting 0.
  - Observed evidence:
    ```text
    $ git grep -n -E '"(find|search)"[^]]*"-p"|"search"[^]]*"-S"' tests/
    tests/test_cli_find.py:511:                parser.parse_args(["find", "plans", "-p"])
    tests/test_cli_search.py:421:            rc, out = _run2("search", "-p", "high", "--paths", "ALPHA_SEL")
    tests/test_cli_search.py:428:            rc, out = _run2("search", "-S", "done", "--paths", "ALPHA_SEL")
    (All 3 hits are new selector tests asserting -p is priority / usage error and -S is not-status; 0 hits use -p for paths or search -S for short.)

    $ python3 -m pytest -o addopts="" -q -n auto tests/test_normalized_selectors.py tests/test_attention.py tests/test_cli_find.py tests/test_find_filters.py tests/test_cutover_log_cli_creators_and_find.py tests/test_cli_search.py tests/test_partition.py tests/test_partition_set_cohesion.py tests/test_cli_show.py tests/test_plans_archive_selectors.py tests/test_index_aliases.py tests/test_plans_board.py tests/test_artifact_group.py tests/test_artifact_rename.py tests/test_plans_rename_selectors.py tests/test_status_set.py tests/test_event_overrides.py tests/test_attention_excluded_tree_selector.py tests/test_empty_result_convention_doc.py tests/test_record_builder_slow.py
    453 passed in 13.24s (exit 0)

    $ aw suite   # runs full bare core suite (python3 -m pytest)
    3318 passed, 1 skipped, 11 warnings in 53.77s (exit 0)

    $ python3 -m mypy agent_workflows/cli.py agent_workflows/partition.py agent_workflows/status_set.py agent_workflows/attention.py agent_workflows/selectors.py
    Success: no issues found in 5 source files (exit 0)

    $ aw specs check
    aw specs check: 53 specs checked. (exit 0)

    $ aw attention --check
    aw attention --check: the view is valid. 3732 items checked, 0 violations. (exit 0)

    $ aw sanitize --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11322,"findings":0,"evidence":["leak-scan"],"next":null} (exit 0)
    ```
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: Pasted pytest output from `tests/test_normalized_selectors.py` proving a parser built with `dest_prefix="sel_"` stores `-p high -s draft` in `sel_priority`/`sel_status` and leaves `priority`/`status` unset, that the default prefix still produces `97dup-pot89`'s dests (and honors legacy `status_not` fallback when `dest_prefix == ""` and `not_status` is absent, while `include_types=False` ignores `args.types`), and that `selector_records` returns priority, readiness, native status, and attention class for BOTH a `metadata_schema: 2` log-format plan/spec/backlog item (body carrying only `id`/`status` while `priority`/`readiness` live in `.aw/records/meta/<id6>.jsonl`) and a legacy inline-metadata record.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -v tests/test_normalized_selectors.py -k "DestPrefixAndSelectorRecordsTests"
    tests/test_normalized_selectors.py::DestPrefixAndSelectorRecordsTests::test_dest_prefix_isolates_selector_dests PASSED [ 33%]
    tests/test_normalized_selectors.py::DestPrefixAndSelectorRecordsTests::test_selector_records_schema2_log_and_legacy_inline PASSED [ 66%]
    tests/test_normalized_selectors.py::DestPrefixAndSelectorRecordsTests::test_default_prefix_and_legacy_status_not_fallback PASSED [100%]
    ======================= 3 passed, 17 deselected in 0.22s =======================
    ```
  - Result: pass

- [x] V-06 validates E-06
  - Required evidence: Pasted pytest output from `tests/test_cli_find.py` proving `aw find plans -p high`, `-P low`, `-r go`, `--sid <set>`, `--set <set>`, `-s a -s b`, `-S done`, and `-d 2026` select the expected records; that `--paths` prints paths; and that a bare `-p` is a usage error.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -v tests/test_cli_find.py -k "FindNormalizedSelectorsTests"
    tests/test_cli_find.py::FindNormalizedSelectorsTests::test_bare_dash_p_is_usage_error_not_paths_mode PASSED [ 50%]
    tests/test_cli_find.py::FindNormalizedSelectorsTests::test_find_selector_flags_and_paths_mode PASSED [100%]
    ======================= 2 passed, 12 deselected in 0.49s =======================
    ```
  - Result: pass

- [x] V-07 validates E-07
  - Required evidence: Pasted pytest output from `tests/test_cli_search.py` proving `aw search` narrows results with `-p high`, `-S done`, `-T backlog`, and `--sid <set>`, that `--short` and `--paths` keep their output formats, and that JSON `filters.status_not` metadata (`test_status_not_json_metadata`) still passes.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -v tests/test_cli_search.py -k "test_normalized_selector_flags_on_search or test_status_not_json_metadata"
    tests/test_cli_search.py::SearchOptionsTests::test_normalized_selector_flags_on_search PASSED [ 50%]
    tests/test_cli_search.py::SearchOptionsTests::test_status_not_json_metadata PASSED [100%]
    ======================= 2 passed, 15 deselected in 0.43s =======================
    ```
  - Result: pass

- [x] V-08 validates E-08
  - Required evidence: Pasted pytest output from `tests/test_artifact_group.py`, `tests/test_artifact_rename.py`, and `tests/test_plans_rename_selectors.py` proving `-s`, `--sid`, and `-d` narrow the preview; that no file outside the narrowed set is renamed under `--apply`; that the printed `--apply` command keeps `-d <value>`; that `--new-date 20261201` sets the new filename date; that `-d 2026 --new-date 20261201` filters by the old date and writes the new one; and that `aw group --help` lists `--new-date` and `-d/--date` as distinct options.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -v tests/test_artifact_group.py tests/test_artifact_rename.py tests/test_plans_rename_selectors.py -k "NormalizedSelectors or TestPlansRenameAndGroupSelectorNarrowing"
    tests/test_artifact_rename.py::TestRenameNormalizedSelectors::test_rename_research_with_new_date_and_date_filter PASSED [ 25%]
    tests/test_artifact_group.py::TestGroupNormalizedSelectors::test_group_narrows_with_date_and_writes_new_date PASSED [ 50%]
    tests/test_artifact_group.py::TestGroupNormalizedSelectors::test_group_help_lists_new_date_and_selector_date_distinctly PASSED [ 75%]
    tests/test_plans_rename_selectors.py::TestPlansRenameAndGroupSelectorNarrowing::test_plans_group_and_rename_narrowed_by_status_sid_and_date PASSED [100%]
    ======================= 4 passed, 30 deselected in 0.85s =======================
    ```
  - Result: pass

- [x] V-09 validates E-09
  - Required evidence: Pasted pytest output from `tests/test_status_set.py` proving `aw set reviewed <setid> -s to-review` writes only matching plans, `aw set ... -p high` writes no priority, selector flags without a positional selector fail with the existing message, and the refused bulk write's retry command carries `--status to-review`; and from `tests/test_event_overrides.py` proving `aw specs set --history-date` and `aw set --history-date` write the requested history date (and are refused at `metadata_schema` 2) and `aw specs set --date` exits 2 as a usage error.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -v tests/test_status_set.py tests/test_event_overrides.py -k "NormalizedSelectors or history_date or specs_set_date"
    tests/test_status_set.py::TestSetNormalizedSelectors::test_set_narrows_targets_and_does_not_write_selector_priority PASSED [ 20%]
    tests/test_status_set.py::TestSetNormalizedSelectors::test_set_flags_without_positional_selector_still_fail PASSED [ 40%]
    tests/test_status_set.py::TestSetNormalizedSelectors::test_set_refused_bulk_write_retry_command_keeps_selector_flags PASSED [ 60%]
    tests/test_event_overrides.py::test_history_date_accepted_and_propagated_on_schema_1_for_specs_set_and_set PASSED [ 80%]
    tests/test_event_overrides.py::test_specs_set_date_is_refused_at_schema_2_and_leaves_the_fixture_byte_identical PASSED [100%]
    ====================== 5 passed, 115 deselected in 2.22s =======================
    ```
  - Result: pass

- [x] V-10 validates E-10
  - Required evidence: Pasted `git diff` of the `12com-duv52` spec showing the amended R-05, R-06, and AC-03 text, pasted `aw show 12com-duv52 --history` (or `git diff` of `.aw/records/meta/12com-duv52.jsonl`) showing the `aw specs note` entry naming `13nor-yaz62`, and pasted `aw specs check` output exiting 0.
  - Observed evidence:
    ```diff
    diff --git a/.aw/records/specs/to-review/20261122-specnormsel-01-12com-duv52-normalized-selectors-show-and-verb-first-cli.spec.md b/.aw/records/specs/to-review/20261122-specnormsel-01-12com-duv52-normalized-selectors-show-and-verb-first-cli.spec.md
    @@ -59,12 +59,13 @@
     - **R-05 (Collision resolution on artifact-selecting commands)**:
    -  - On `aw att` / `aw next`: move `-d` (`--details`) to `--details` / `--desc` (hidden alias `-desc`), and fix the `--arcive-state` option typo in `agent_workflows/cli.py`.
    -  - On `aw set`: rename the history-date write-override `--date` to `--history-date` so `-d` / `--date` unambiguously selects by filename date.
    -  - On `aw find` and `aw search`: move `-p` (`--paths`) to `--paths` and `-S` (`--short`) to `--short`.
    +  - On `aw att` / `aw next`: move `-d` (`--details`) to `--details` / `--desc` (hidden alias `-desc`), and hide the misspelled `--arcive-state` option in `agent_workflows/cli.py` while keeping `--active-state` visible.
    +  - On `aw specs set` / `aw spec set`: rename the history-date write-override `--date` to `--history-date` (and add `--history-date` to top-level `aw set` for spec targets; both refuse once `metadata_schema` is 2) so `-d` / `--date` on `aw set` unambiguously selects by filename date.
    +  - On `aw group` and `aw rename`: rename the mutation filename-date option from `--date` to `--new-date` (keeping `dest="date"`) so `-d` / `--date` and `-D` / `--not-date` filter by filename date uniformly across selecting commands.
    +  - On `aw find` and `aw search`: move `-p` (`--paths`) to `--paths` (on both `aw find` and `aw search`) and `-S` (`--short`) to `--short` (on `aw search`).
       - On `agent_workflows/agy_run.py`: move inline `-p` (`--prompt`) to `--prompt`.
       - Non-artifact operational commands (`aw runs`, `aw runners`, `pwatch`) are explicitly exempt and keep their existing short flags.
    -- **R-06 (Full CLI, runner, and completion coverage)**: `aw att`/`next`, `aw find`/`search`, `aw partition`, `aw show`, `aw set`, `aw group`, `aw rename`, `aw archive`, `aw index`, `aw ipd board`, `aw oc run`/`review`, `aw agy run`/`review`, and `agent_workflows/completion.py` must all attach and complete the normalized selector flags.
    +- **R-06 (Full CLI, runner, and completion coverage)**: `aw att`/`next`, `aw find`/`search`, `aw partition` (which keeps its single-tree `-t`/`--type`/`--tree` and offers no `-T` because one run schedules one tree), `aw show`, `aw set`, `aw group`, `aw rename`, `aw archive`, `aw index` (which accepts and ignores selector flags with an informational notice pointing to `aw find`), `aw ipd board` (which offers no `-t`/`-T` because it spans plans only), `aw oc run`/`review`, `aw agy run`/`review`, and `agent_workflows/completion.py` must all attach and complete the normalized selector flags.
    @@ -89,7 +90,7 @@
    -- **AC-03**: `aw att`, `aw find`, `aw search`, `aw partition`, `aw show`, `aw set` (`--history-date`), `aw group`, `aw rename`, `aw archive`, `aw index`, `aw ipd board`, `aw oc run`, and `aw agy run` all accept the normalized selector flags; `aw att --desc`/`-desc`, `aw find --paths`, `aw search --short`, and `agy_run --prompt` work cleanly; `aw runs -s/-S` and `aw runners -t` remain unchanged.
    +- **AC-03**: `aw att`, `aw find`, `aw search`, `aw partition`, `aw show`, `aw set` and `aw specs set` (`--history-date`), `aw group`, `aw rename`, `aw archive`, `aw index`, `aw ipd board`, `aw oc run`, and `aw agy run` all accept the normalized selector flags; `aw att --desc`/`-desc`, `aw find --paths`, `aw search --paths`, `aw search --short`, `aw group`/`aw rename --new-date`, and `agy_run --prompt` work cleanly; `aw runs -s/-S` and `aw runners -t` remain unchanged.
    ```
    ```text
    $ aw show 12com-duv52 --history
    seq 4  2026-12-05T00:00:26.179563+00:00  note  aw specs  Amended R-05, R-06, and AC-03 per plan 13nor-yaz62: retargeted --history-date rename to aw specs set/aw spec set (with aw set gaining --history-date), added aw search -p (--paths) and aw group/aw rename --new-date, and documented aw partition (no -T), aw ipd board (no -t/-T), and aw index (selector flags accepted and ignored with notice).

    $ aw specs check
    aw specs check: 53 specs checked. (exit 0)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: one CLI grammar applied across every non-runner selecting command; each E-item is one command surface with its own V-item, and all of them depend on the one builder extension in E-05.

Execute only after human approval (`status: approved`, recorded with `aw set approved 13nor-yaz62 --by-human`). Open questions: none open (OQ-01 resolved 2026-11-25).

Scope fence: the paths in `scope_paths` (recorded in `.aw/records/meta/13nor-yaz62.jsonl`, inspected with `aw show 13nor-yaz62`) are a declaration. If execution must edit a file outside the fence (including `tests/test_normalized_selectors.py`, `tests/test_cutover_log_cli_creators_and_find.py`, and `.aw/records/meta/12com-duv52.jsonl`), make the needed edit and justify it at finalize (`--scope-reason`), and acknowledge any declared path left unmodified (`--scope-ack`).

Safety rule: uncommitted changes and untracked files you did not create are not yours; never revert, stage, commit, discard, reformat, or clean up another party's work. Stop and report if a file you must edit has an unresolvable concurrent-edit conflict.

Honesty rule: run all required tests and checks and paste the ACTUAL runner output and summary lines; never claim a result you did not run.

Commits: commit only files modified for this plan through `aw commit 13nor-yaz62 -- <paths>`; never `git add -A`, a bare `git add`, `git commit -a`, or `--no-verify`; never push without explicit human instruction.

Lifecycle transition: this plan moves to `.aw/records/plans/executed/` only through `aw ipd finalize`, never a hand `git mv`, and only after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass` with pasted evidence. When `aw oc run` or `aw agy run` executes this plan, the runner owns retirement to `executed/` and runs finalize automatically upon task completion; when executed standalone by hand or by a direct agent turn, the executor runs `aw ipd finalize 13nor-yaz62`.
