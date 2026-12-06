---
id: 97dup-pot89
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/97dup-pot89.jsonl; use `aw show 97dup-pot89`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Build shared normalized selector spec, parser builder, and durable date/time filter engine

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

Implement the single shared artifact-selector flag specification, expression parser, batched git/history timestamp helper, and predicate engine (spec `12com-duv52` R-01 through R-04).

## Scope

Add `SelectorSpec`, `add_selector_args`, `parse_selector_namespace`, `parse_date_expr`, `parse_time_expr`, `batched_artifact_timestamps`, and `filter_records` in `agent_workflows/selectors.py`; move the existing `aw att` filter-token parsing and `matches_status`/`matches_priority`/`matches_readiness` semantics into `selectors.py` as the single authority, leaving `agent_workflows/attention.py` names as thin delegates; align `aw att --order-by mtime|ctime` in `agent_workflows/attention.py` to compute `selectors.batched_artifact_timestamps` once per sort; correct the stale "filesystem time" comments on `ctime`/`mtime` in `agent_workflows/attention_contract.py::ORDER_KEYS`; add behavioral tests in `tests/test_normalized_selectors.py` and `tests/test_attention.py`. EXCLUDES wiring CLI subcommands in `agent_workflows/cli.py` and the `--details`/`--desc` move (`13nor-yaz62`), and runner CLIs/completions (`45qob-cuk24`).

## Goal

Create one authoritative selector flag builder, date/time expression parser, durable git/history timestamp lookup, and record filter engine in `agent_workflows/selectors.py`, and align `agent_workflows/attention.py` mtime/ctime sorting to use that exact timestamp authority.

```mermaid
flowchart LR
    ARGS["CLI argparse Namespace"] --> BUILD["selectors.parse_selector_namespace"]
    BUILD --> SPEC["SelectorSpec (type/status/priority/readiness/set/date/mtime/ctime)"]
    SPEC --> FILTER["selectors.filter_records"]
    FILTER -. "mtime/ctime only" .-> TIME["selectors.batched_artifact_timestamps (git log + stat fallback)"]
    TIME -. "ArtifactTimes map" .-> FILTER
    FILTER --> OUT["Filtered artifact list"]
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Shared selector spec, argparse builder, and date/time parser

- [x] E-01 Add `SelectorSpec` (a frozen dataclass of normalized include/exclude token sets per dimension, parsed date/mtime/ctime expressions, and an `is_empty` property that is true when every dimension is empty), `add_selector_args(parser, *, include_types=True, allow_set_alias=True)`, and `parse_selector_namespace(args, *, include_types=True)` in `agent_workflows/selectors.py` implementing spec `12com-duv52` R-01, R-02, and the `46pir-taf44` OQ-01/OQ-05 rules recorded in the spec. Register EVERY row of the `12com-duv52` R-02 matrix, with the first-listed long form as the canonical `--help` spelling, every other spelling an alias, and these canonical `dest` names:
  - Type/tree (registered only when `include_types=True`): `-t`/`--type`/`--tree` (`dest="types"`) and `-T`/`--not-type` (alias `--type-not`, `dest="not_types"`).
  - Status: `-s`/`--status` (`dest="status"`) and `-S`/`--not-status` (alias `--status-not`, `dest="not_status"`).
  - Priority: `-p`/`--priority` (`dest="priority"`) and `-P`/`--not-priority` (alias `--priority-not`, `dest="not_priority"`).
  - Readiness: `-r`/`--readiness` (`dest="readiness"`) and `-R`/`--not-readiness` (alias `--readiness-not`, `dest="not_readiness"`).
  - Set id: `--set-id`/`--sid` (hidden `-sid`; compatibility alias `--set` only when `allow_set_alias=True`, because authoring commands such as `aw ipd scaffold --set` own `--set`; `dest="set_id"`) and `--not-set-id`/`--nsid` (hidden `-nsid`, alias `--set-id-not`, `dest="not_set_id"`).
  - Filename date: `-d`/`--date` (`dest="date"`) and `-D`/`--not-date` (alias `--date-not`, `dest="not_date"`).
  - Modified time: `--modified-time`/`--mtime` (hidden `-mtime`, `dest="mtime"`) and `--not-modified-time`/`--not-mtime` (aliases `--mtime-not`, `-nmtime`, `dest="not_mtime"`).
  - Created time: `--created-time`/`--ctime` (hidden `-ctime`, `dest="ctime"`) and `--not-created-time`/`--not-ctime` (aliases `--ctime-not`, `-nctime`, `dest="not_ctime"`).
  - Every flag uses `action="append"` and supports comma-separated values (`12com-duv52` R-02). MOVE the token parsers `parse_filter_tokens`, `parse_type_filters` (with `TYPE_ALIASES`), `parse_status_filters`, `parse_priority_filters` (with `_PRIORITY_FILTER_ALIASES`), and `parse_readiness_filters` from `agent_workflows/attention.py` (`TYPE_ALIASES` through `parse_readiness_filters`, around lines 2466-2580) into `agent_workflows/selectors.py` unchanged, leaving same-named delegates and a re-exported `TYPE_ALIASES` name in `agent_workflows/attention.py` (`agent_workflows/cli.py::_run_search:17709-17786` and `agent_workflows/partition.py::collect:1751` call them). `parse_selector_namespace` reads every namespace attribute with `getattr(args, ..., None)` so namespaces without selector attributes parse to an empty spec; when `include_types=False`, it ignores `args.types` and `args.not_types` so callers whose own `--type` uses `dest="types"` (such as `agent_workflows/runner_shared.py:19628`) do not leak run types into `SelectorSpec`. Normalize type/status/priority/readiness through the moved parsers and set ids through `parse_filter_tokens` so comma splitting, `med` meaning `medium`, and `_`/`-` equivalence behave as `aw att` does today; for date/mtime/ctime flags, split on commas and strip whitespace without lowercasing before calling `parse_date_expr`/`parse_time_expr` so invalid tokens stay verbatim in error messages.
  - Hidden spellings: the single-dash multi-letter forms (`-sid`, `-nsid`, `-mtime`, `-ctime`, `-nmtime`, `-nctime`, per `46pir-taf44` OQ-01) and the `--<field>-not` forms (per `46pir-taf44` OQ-05) stay out of `--help`; every other spelling is shown. Hide one by registering it in a separate `add_argument` call with the same `dest`, `action="append"`, `default=argparse.SUPPRESS`, and `help=argparse.SUPPRESS`. Measured at Round 1 review: this both parses (`-S a --status-not b` yields `['a', 'b']`) and keeps the alias out of the usage line.
  - Pass `parse_date_expr`/`parse_time_expr` errors through unchanged as `ValueError`; do not call `parser.error` here. Mapping a `ValueError` to exit code 2 is the CLI caller's job, owned by `13nor-yaz62` and `45qob-cuk24`.
  - Depends on: none
  - Expected outcome: Any `argparse.ArgumentParser(allow_abbrev=False)` (the setting `agent_workflows/cli.py::_AwArgumentParser` forces) wired with `selectors.add_selector_args` accepts every R-02 spelling, including `-sid x -s done -nsid y`, `-sdraft`, `-nmtime 24h`, `-mtime 7d`, and `-ctime ..20261101`, and produces the same `SelectorSpec` for equivalent spellings; `--help` omits exactly the hidden spellings named above; `parse_selector_namespace(args, include_types=False)` ignores a pre-existing `args.types` and returns an empty `SelectorSpec` (`is_empty is True`) when no other selector flag is set; and the existing `attention.parse_*_filters` callers return the same values as before the move.
  - Execution state: performed

- [x] E-02 Add pure date/time expression parsers (`parse_date_expr`, `parse_time_expr`) and the batched timestamp resolver (`batched_artifact_timestamps(repo_root, rel_paths) -> dict[str, ArtifactTimes]`) in `agent_workflows/selectors.py` implementing spec `12com-duv52` R-03 and R-04.
  - Expression grammar (both parsers): exact dates (`YYYYMMDD`, `YYYY-MM-DD`), prefixes (`2026`, `202611`), closed and open ranges (`A..B`, `A..`, `..B`, both bounds inclusive at day granularity), comparators (`>=`, `<=`, `>`, `<`), and, for `parse_time_expr` only, relative windows `Nd`, `Nh`, `Nm` where `N` is a positive integer (`>= 1`) meaning "within the last N days/hours/minutes" (`m` is MINUTES, as spec `12com-duv52` R-03 writes `Nm`; this deliberately differs from `agent_workflows/run_viewer.py::parse_since_timestamp:456-488`, where `m` means months, and the help text must say so).
  - Time semantics: calendar dates and prefixes are interpreted in the LOCAL time zone (a user typing `20261122` means their own day). Comparators on timestamps use the same local day boundaries as ranges: `>=YYYYMMDD` matches from `00:00:00` of that day onward, `<YYYYMMDD` matches strictly before `00:00:00` of that day, `<=YYYYMMDD` includes the entire local day (strictly before `00:00:00` of the next day), and `>YYYYMMDD` excludes the entire local day (from `00:00:00` of the next day onward). Relative windows are measured back from an injectable `now` (an aware datetime, default `datetime.now(timezone.utc)`); all comparisons use aware datetimes. Filename dates (`--date`) compare the 8-digit filename prefix as a calendar date, with no time zone involved.
  - Errors: raise `ValueError` whose message quotes the offending token verbatim, for example `invalid date expression '2026-13-40'`; an empty range `..`, an inverted range `B..A`, a relative window passed to `parse_date_expr` (such as `'7d'`), a zero or negative window (such as `'0d'` or `'-7d'`), and an unknown unit all raise.
  - Timestamp source: find the git repository that actually holds the records by resolving `project_context.record_git_root(project_context.project_records_dir(repo_root))` (falling back to `project_context.record_git_root(repo_root)` when no separate records git root exists, or grouping resolved paths by their enclosing `record_git_root`). Run ONE `git log -M --diff-filter=AMR --format=%x1e%at --name-status -z` pass per git root (fixed argv list, `shell=False`) over the WHOLE history with no pathspec, and walk it newest-first in Python, following the manual rename-chain pattern of `agent_workflows/ipd_lifecycle.py::derive_baseline:3589-3617` (which uses `--format=%x01%H` with tabs; here `%x1e%at` with `-z` gives NUL-safe paths) and the single-pass index pattern of `agent_workflows/artifact_audit.py::FinalizeEvidenceIndex:230`. No pathspec, because `-M` cannot pair a rename whose source lies outside the pathspec, so a scoped pass would report the `aw migrate-layout` move from `.agents/` to `.aw/records/` as a creation; measured at Round 1 review (2026-11-24), the unscoped pass cost no more than a scoped one (about 2.4 seconds unscoped versus 2.3 to 3.1 seconds scoped). Modified time is the newest commit touching the current path. Created time is the oldest commit in the path's RENAME CHAIN: when a commit renamed `OLD -> CURRENT`, keep following `OLD` in older commits. Rename-following is required, not optional, because every plan reaches `executed/` through a `git mv`, so a per-path "first commit" would report the finalize move as the creation time. `git log --follow` is not used: it accepts only one path and was measured missing the `aw migrate-layout` renames (see `agent_workflows/ipd_lifecycle.py::derive_baseline:3589-3592`).
  - Fallback and precedence per path: an untracked path, or any path when git is unavailable or the root is not a repository, uses `stat()` for both (`st_mtime` for modified; `st_birthtime` where the platform provides it, else `st_mtime`, for created, never Linux `st_ctime`, which is inode change time). A tracked path with uncommitted working-tree changes, detected by one `git status --porcelain -z` call (fixed argv list, `shell=False`), uses `stat().st_mtime` for modified time and keeps its git creation time. A path absent from both git history and disk (`stat()` raises `OSError`, such as a synthetic `lanes` item or a missing file) is omitted from the returned dict rather than raising. Store aware datetimes (`created`, `modified`) and the source (`"git"` or `"stat"`) on `ArtifactTimes` so tests and callers can tell them apart. When the git root differs from `repo_root` (a companion records root), map git's root-relative paths back to the caller's `rel_paths` keys.
  - Cost: exactly two git subprocesses per call per git root regardless of path count, no subprocess per file. Measured at Round 1 review (2026-11-24, 14564 commits): the unscoped `-M --name-status` pass took about 2.4 seconds and `git status` about 0.02 seconds, so callers must invoke the resolver only when a time filter or time sort is actually requested.
  - Depends on: E-01
  - Expected outcome: Filename-date matching and git/stat created/modified timestamp matching evaluate deterministically with two git subprocesses per git root, a plan moved from `pending/` to `executed/` by `git mv` keeps its original creation time, and missing paths are omitted without raising.
  - Execution state: performed

### Task group 2: Predicate engine and `attention.py` timestamp alignment

- [x] E-03 Add `filter_records(records, spec, *, repo_root=None, now=None, times=None)` in `agent_workflows/selectors.py` and align `agent_workflows/attention.py` with it.
  - Semantics: AND across dimensions, OR within the repeated values of one dimension, and any exclusion match removes the record. For filename-date, mtime, and ctime filters, a record carrying no value on that dimension does not match an include filter and is not excluded by an exclude filter.
  - Single authority, no duplicate matchers: MOVE the bodies of `matches_status`, `matches_priority`, and `matches_readiness` from `agent_workflows/attention.py` (around lines 2640-2754) into `agent_workflows/selectors.py` as attribute-reading functions, and leave same-named delegates in `agent_workflows/attention.py` so `cli.py` and `tests/test_attention.py` keep working unchanged; `filter_records` uses these and the parsers E-01 moved. Preserve their current behavior exactly: status matches `native_status` OR `attention_class` with `_`/`-` interchangeable; `-` or `none` selects a record whose priority or readiness is absent.
  - No import cycle: `agent_workflows/attention.py` already imports `selectors` (`from agent_workflows import selectors as _sel`, line 47), so `agent_workflows/selectors.py` must not import `attention`. `filter_records` reads records by attribute (`id`, `path`, `tree`, `native_status`, `attention_class`, `priority`, `readiness`), which `agent_workflows/attention.py::Item` already satisfies. Extract set id from `agent_workflows/artifact_naming.py::parse_clustered` / `parse_clustered_prefix` on the basename (matching `agent_workflows/attention.py::_name_grammar_fields:1048-1061`). Extract filename date from that match first, and fall back to a leading 8-digit `YYYYMMDD` prefix (`^\d{8}(?:-|$)`) validated as a real calendar date so non-clustered legacy or dated-slug filenames also match `-d`/`-D` (`12com-duv52` R-02).
  - Timestamps: `filter_records` calls `batched_artifact_timestamps` once, only when `spec` carries an mtime or ctime expression, unless the caller passes a precomputed `times` map.
  - `attention.py`: in `agent_workflows/attention.py::sort_items_with_notices` (around lines 1270-1332), when `mtime` or `ctime` is among the requested keys, resolve `repo_root` when `repo_root is None` using the same `project_context.resolve_verb_repo_root(None)` + `is_project_dir` fallback already used for `runs` (falling back to `Path.cwd()` if still `None`), compute `selectors.batched_artifact_timestamps(eff_root, [it.path for it in items])` ONCE (the same place `depths` and `run_map` are computed today), and pass the map into `agent_workflows/attention.py::_order_key` (around lines 1128-1233), whose `ctime`/`mtime` branch reads the map and returns `(_PRESENT, -ts.timestamp())` instead of calling `stat()` per item. An item missing from the map sorts LAST (`(_ABSENT, 0.0)`), as today. Do not run the git pass for any other key, so `aw att` without `-o mtime|ctime` pays nothing.
  - Stale text: update the `agent_workflows/attention.py` module docstring ("no timestamps/mtime/locale", line 13) and the `agent_workflows/attention.py::sort_items` docstring ("no timestamps, mtime or locale involved", line 1258) to say the default order uses no timestamps while `-o mtime|ctime` reads `selectors.batched_artifact_timestamps`; change the `ctime`/`mtime` comments in `agent_workflows/attention_contract.py::ORDER_KEYS` (lines 112-113) from "filesystem" time to "git history time, stat fallback". This is a comment and docstring change only, and the `-o` help text in `cli.py` stays with `13nor-yaz62`.
  - Depends on: E-02
  - Expected outcome: `selectors.filter_records` filters `attention.Item` records with the same answers the existing `aw att --status/--priority/--readiness` filters give, and `attention.py` mtime/ctime sort keys equal the `--mtime`/`--ctime` filter timestamps across git commits, renames, and uncommitted working-tree changes, with one batched lookup per sort.
  - Execution state: performed

### Task group 3: Behavioral tests

- [x] E-04 Create `tests/test_normalized_selectors.py` (with `pytestmark = pytest.mark.core`, as `tests/test_selector_resolver_matrix.py` does) and extend `tests/test_attention.py` (decorating the new test class with `@pytest.mark.core`, without adding a module-level marker to `tests/test_attention.py`) with behavioral tests that call the functions and assert on returned values, never on source text. Cover:
  - (a) Every R-02 spelling listed in E-01, each parsed by a real `argparse.ArgumentParser(allow_abbrev=False)` built with `add_selector_args`, asserting equal `SelectorSpec` values for equivalent spellings, comma and repeat splitting (including set ids and date/time expressions), `--set` present only with `allow_set_alias=True`, hidden aliases absent from `format_help()` output, `parse_selector_namespace(args, include_types=False)` ignoring a pre-existing `args.types`, and `SelectorSpec.is_empty`.
  - (b) Expression forms: exact, prefix, closed and open `..` ranges, each comparator including day-boundary timestamps (`<=20261122` includes midday on `2026-11-22`, `>20261122` excludes it), `7d`/`24h`/`30m` against a fixed injected `now`, and a `ValueError` whose message contains the offending token verbatim for each malformed case named in E-02 (including `parse_date_expr("7d")`, `0d`, `-7d`, `..`, inverted range, and bad date/unit).
  - (c) Timestamps in a temporary `git init` repository with commits made under fixed `GIT_AUTHOR_DATE`/`GIT_COMMITTER_DATE`: created and modified times equal the commit dates after `os.utime` resets the file times; a file renamed by `git mv` in a later commit keeps its ORIGINAL creation time; an untracked file and a non-git directory use `stat()`; a tracked file with an uncommitted edit uses `stat()` for modified and git for created; a missing/non-existent path is omitted cleanly without raising; and the resolver gives the same answer for a path whether it is asked about alone or among 50 paths.
  - (d) `filter_records` parity: for a fixed list of `attention.Item` values (including a non-clustered `YYYYMMDD-...` filename), `filter_records` with status/priority/readiness specs returns exactly the items the existing `attention.matches_status`/`matches_priority`/`matches_readiness` select (including `-`/`none` and `med`), and `-d`/`-D` match the non-clustered dated filename while absent dates/times neither match include filters nor trigger exclude filters.
  - (e) `attention.sort_items(..., order_by="mtime")` and `"ctime"` order items by the same timestamps `batched_artifact_timestamps` returns, with a missing/non-existent path sorting last while an untracked file in a non-git directory sorts by its `stat()` time, and with `repo_root=None` resolving cleanly.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: All new and existing selector and attention tests pass under `python3 -m pytest`, and `python3 -m mypy agent_workflows/selectors.py agent_workflows/attention.py agent_workflows/attention_contract.py` passes cleanly.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/selectors.py` already owns selector resolution (`resolve`, `resolve_selectors`, `scan_once`, `filename_slot_id6`, `id6_ownership`, `resolve_for_mutation`). Its former loose-whitespace readers (`read_front_matter_status`, etc.) were deleted by metastore `64mar-tej41` in favor of `artifact_meta.read_loose_status`.
- `agent_workflows/attention.py::_order_key` (around lines 1128-1233) sorts `mtime` and `ctime` by calling `f.stat()` once per item, and `agent_workflows/attention.py::sort_items_with_notices` (around lines 1270-1332) calls `_order_key` once per item; `depths` and `run_map` (including the `repo_root is None` fallback) are already computed once per sort in `sort_items_with_notices`, which is where a timestamp map belongs.
- `agent_workflows/attention.py` already owns the `aw att` filter vocabulary: `TYPE_ALIASES` and `parse_type_filters` through `parse_readiness_filters` (around lines 2466-2580, with `_PRIORITY_FILTER_ALIASES` for `med`), and `matches_status`/`matches_priority`/`matches_readiness` (around lines 2640-2754). `agent_workflows/cli.py::_run_search` (around lines 17709-17786) and `agent_workflows/partition.py::collect` (around line 1751) call some of them.
- `agent_workflows/attention.py` imports `selectors as _sel` at line 47, so `agent_workflows/selectors.py` cannot import `attention`.
- Batched `git log` precedents to reuse: `agent_workflows/ipd_lifecycle.py::derive_baseline` (around lines 3589-3617; manual newest-first rename-chain walk, with the note that `--follow` missed `aw migrate-layout` renames) and `agent_workflows/artifact_audit.py::FinalizeEvidenceIndex` (around line 230; one pass answers every row).
- `agent_workflows/project_context.py::record_git_root` (around line 1417) finds the git repository that holds a record file or records directory; pass `project_context.project_records_dir(repo_root)` (or a resolved record file path), NOT `repo_root`, so companion records roots resolve to the companion git repo.
- Empirically verified at Round 1 review (2026-11-24) with Python 3.14 and `allow_abbrev=False` (the setting `agent_workflows/cli.py::_AwArgumentParser` forces): `-sid x -s done -nsid y`, `-sdraft`, `-sidle` (as `-s idle`), `-mtime 7d`, `-nmtime 24h`, and `-desc` all parse as intended because an exact option string wins over a short option with an attached value. A hidden alias registered in its own `add_argument` call with `default=argparse.SUPPRESS, help=argparse.SUPPRESS` parses and stays out of `--help`.
- At Round 1 review (2026-11-24), `python3 -m mypy agent_workflows/selectors.py agent_workflows/attention.py` passed (`Success: no issues found in 2 source files`, about 6 seconds).
- `tests/test_attention.py` carries no module-level `pytest.mark.core` marker, so new test classes added there must be marked `@pytest.mark.core` to run under the bare `python3 -m pytest` merge gate.
- Run `python3 -m pytest` bare (no `-n0`, extra `-q`, or `-p no:randomly`); write behavioral tests only (no source inspection).

## Findings

- Current selector logic is duplicated across `cli.py`, `attention.py`, `partition.py`, and `find`, with no shared `SelectorSpec` or date/time filter engine.
- Raw `st_ctime` on Linux is inode change time and git checkouts/worktrees reset `st_mtime`/`st_ctime`, making raw `stat()` unsuitable as the primary timestamp source.
- Plans move from `pending/` to `executed/` through `git mv`, and `aw migrate-layout` moved every record from `.agents/` to `.aw/records/`, so a creation time that ignores renames would report a move as a creation for most records.
- No existing test covers `aw att --order-by mtime` or `ctime`, so the E-03 sort change has no regression net until E-04 adds one.
- Measured at Round 1 review (2026-11-24): `aw att` and `aw att -o mtime` each took about 16 seconds end to end on this repository, and the batched history pass added about 2.4 seconds when it ran, which is why E-03 runs it only for a time key.

## Proposed changes (ordered, validatable)

1. Move the `aw att` token parsers into `agent_workflows/selectors.py` and add `SelectorSpec`, `add_selector_args`, and `parse_selector_namespace` there (`E-01`).
2. Add `parse_date_expr`, `parse_time_expr`, and the rename-aware `batched_artifact_timestamps` to `agent_workflows/selectors.py` (`E-02`).
3. Move the `aw att` matchers into `selectors.py` behind `attention.py` delegates (the parsers move in `E-01`), add `filter_records`, and compute one timestamp map per `mtime`/`ctime` sort in `attention.sort_items_with_notices` (`E-03`).
4. Add behavioral tests in `tests/test_normalized_selectors.py` and `tests/test_attention.py` (`E-04`).

```mermaid
flowchart TD
    REQ["sort or filter request"] --> NEED{"mtime or ctime key or expression?"}
    NEED -- no --> NOGIT["no git call"]
    NEED -- yes --> LOG["one git log -M --name-status pass"]
    LOG --> CHAIN["walk newest-first, follow OLD -> NEW renames"]
    NEED -- yes --> STATUS["one git status --porcelain pass"]
    CHAIN --> PER{"per path"}
    STATUS --> PER
    PER -- "tracked, clean" --> GIT["created = oldest in chain, modified = newest"]
    PER -- "tracked, dirty" --> MIX["created = git, modified = stat mtime"]
    PER -- "untracked or no git" --> STAT["stat for both"]
    PER -- "missing on disk and not in git" --> OMIT["omitted from map (sorts last)"]
```

## Deferred / out of scope (with reason)

- Wiring `add_selector_args` into `cli.py` query/mutation commands: owned by Order 02 (`13nor-yaz62`).
  - Carrier: 13nor-yaz62
- Wiring `add_selector_args` into `agy`/`oc` runners and shell completions: owned by Order 03 (`45qob-cuk24`).
  - Carrier: 45qob-cuk24

## Scope check

- Over-scope: none; touches only `selectors.py`, `attention.py`, comments in `attention_contract.py`, and their tests. The `--details`/`--desc` alias is not built here; `13nor-yaz62` owns it.
- Under-scope: none after review; E-01 registers the full `12com-duv52` R-02 matrix with explicit canonical `dest` names and `include_types` handling (`45qob-cuk24` should pass `include_types=False` to `parse_selector_namespace` so the runner's `dest="types"` is not read as a selector filter), and E-02 states the companion-root git lookup, rename, dirty-file, missing-file, day-boundary, time-zone, and `now` semantics.
- Exit code 2 for an invalid expression (spec `12com-duv52` R-03) is delivered by the CLI callers in `13nor-yaz62` and `45qob-cuk24`, which catch the `ValueError` this plan raises; this plan only guarantees the message names the token.

## Required tests / validation

- `python3 -m pytest tests/test_normalized_selectors.py tests/test_attention.py tests/test_selector_resolver_matrix.py tests/test_selector_scan_once.py tests/test_selector_precedence_outcomes.py`
- `python3 -m pytest` (bare core tier, the runner merge gate)
- `python3 -m mypy agent_workflows/selectors.py agent_workflows/attention.py agent_workflows/attention_contract.py`
- `aw sanitize --agent`

## Spec / documentation sync

- Implements spec `12com-duv52` R-01 through R-04 and satisfies `12com-duv52` AC-01 and `12com-duv52` AC-02 at the library level. No spec text changes. CLI help and docs updates live in Orders 02 and 03.
- Spec `12com-duv52` is at `to-review`, not `approved`, at the time of this review; this plan follows its current text, and the human approving this plan should know the spec may still change.

## Open questions

None; all design questions were resolved in `46pir-taf44` and codified in spec `12com-duv52`. The rename-following creation time, dirty-file precedence, local-time calendar dates, and `m` meaning minutes were settled at Round 1 review (`D-1` to `D-3`), and the companion-root git lookup, canonical `dest` / `include_types=False` namespace contract, comparator day boundaries, and non-clustered `YYYYMMDD` filename fallback were settled at Round 2 review (`D-1` to `D-3`).

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Pasted pytest output from `tests/test_normalized_selectors.py` (test names visible, for example via `python3 -m pytest -o addopts="" -v tests/test_normalized_selectors.py`) proving `add_selector_args` and `parse_selector_namespace` parse EVERY `12com-duv52` R-02 spelling listed in E-01, including `--modified-time`/`--created-time`, `--not-modified-time`/`--not-created-time`, `--not-mtime`/`--mtime-not`/`-nmtime`, `--not-ctime`/`--ctime-not`/`-nctime`, `--set-id`/`--sid`/`-sid`, `--not-set-id`/`--nsid`/`-nsid`/`--set-id-not`, `--tree`, and `--set` gated by `allow_set_alias`; comma-separated and repeated inputs; hidden aliases absent from `format_help()`; `parse_selector_namespace(args, include_types=False)` ignoring a pre-existing `args.types`; and `SelectorSpec.is_empty`. This is the library half of `12com-duv52` AC-01.
  - Observed evidence:
    Command: `python3 -m pytest -o addopts="" -v tests/test_normalized_selectors.py` (exit 0)
    ```text
    tests/test_normalized_selectors.py::SelectorArgBuilderAndNamespaceTests::test_hidden_aliases_absent_from_help_and_visible_spellings_present PASSED [ 41%]
    tests/test_normalized_selectors.py::SelectorArgBuilderAndNamespaceTests::test_include_types_false_ignores_preexisting_args_types_and_is_empty PASSED [ 47%]
    tests/test_normalized_selectors.py::SelectorArgBuilderAndNamespaceTests::test_comma_and_repeat_splitting_across_dimensions PASSED [ 52%]
    tests/test_normalized_selectors.py::SelectorArgBuilderAndNamespaceTests::test_allow_set_alias_gate PASSED [ 58%]
    tests/test_normalized_selectors.py::SelectorArgBuilderAndNamespaceTests::test_attention_parser_delegates_match_selectors PASSED [ 64%]
    tests/test_normalized_selectors.py::SelectorArgBuilderAndNamespaceTests::test_every_r02_spelling_and_equivalence PASSED [ 70%]
    tests/test_normalized_selectors.py::SelectorArgBuilderAndNamespaceTests::test_combined_single_dash_and_attached_short_flags PASSED [ 76%]
    17 passed in 1.45s
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Pasted pytest output from `tests/test_normalized_selectors.py` proving `parse_date_expr`, `parse_time_expr`, and `batched_artifact_timestamps` handle exact dates, prefixes, closed/open `..` ranges, comparators with local day boundaries (`<=` inclusive, `>` exclusive), relative `7d`/`24h`/`30m` windows against an injected `now`, an invalid-expression `ValueError` whose message contains the offending token verbatim (including `parse_date_expr("7d")`, `0d`, `-7d`, `..`, inverted range, and bad date/unit), real git commit timestamps surviving `os.utime` resets, a `git mv` rename keeping the original creation time, the dirty tracked file (stat modified, git created), the untracked and non-git `stat()` fallback, and a missing/non-existent path omitted cleanly without raising. This is the library half of `12com-duv52` AC-02.
  - Observed evidence:
    Command: `python3 -m pytest -o addopts="" -v tests/test_normalized_selectors.py` (exit 0)
    ```text
    tests/test_normalized_selectors.py::BatchedArtifactTimestampsTests::test_companion_records_git_root_maps_back_to_caller_rel_paths PASSED [ 17%]
    tests/test_normalized_selectors.py::BatchedArtifactTimestampsTests::test_non_git_directory_uses_stat_fallback PASSED [ 23%]
    tests/test_normalized_selectors.py::BatchedArtifactTimestampsTests::test_git_commits_utime_rename_dirty_untracked_and_missing PASSED [ 29%]
    tests/test_normalized_selectors.py::BatchedArtifactTimestampsTests::test_single_path_matches_50_path_batch PASSED [ 35%]
    tests/test_normalized_selectors.py::DateAndTimeExpressionTests::test_parse_time_expr_relative_windows_days_hours_minutes PASSED [ 82%]
    tests/test_normalized_selectors.py::DateAndTimeExpressionTests::test_invalid_expressions_raise_value_error_quoting_verbatim_token PASSED [ 88%]
    tests/test_normalized_selectors.py::DateAndTimeExpressionTests::test_parse_date_expr_forms PASSED [ 94%]
    tests/test_normalized_selectors.py::DateAndTimeExpressionTests::test_parse_time_expr_local_day_boundaries PASSED [100%]
    17 passed in 1.45s
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Pasted pytest output from `tests/test_normalized_selectors.py` and `tests/test_attention.py` proving `filter_records` evaluates combined include/exclude filters (including non-clustered `YYYYMMDD` filenames and absent dates/times), returns the same items as the existing `attention.matches_status`/`matches_priority`/`matches_readiness` (including `-`/`none` and `med`), and that `attention.sort_items(..., order_by="mtime"|"ctime")` orders by the timestamps `selectors.batched_artifact_timestamps` returns (with a missing path sorting last, an untracked file sorting by `stat()`, and `repo_root=None` resolving cleanly); plus the pasted `git diff` of `agent_workflows/attention.py` showing the timestamp map computed once in `sort_items_with_notices` and the updated docstrings.
  - Observed evidence:
    Commands: `python3 -m pytest -o addopts="" -v tests/test_normalized_selectors.py` (exit 0) and `python3 -m pytest -o addopts="" -v tests/test_attention.py -k AttentionOrderByGitAndStatTimestampsTests` (exit 0):
    ```text
    tests/test_normalized_selectors.py::FilterRecordsParityAndSemanticsTests::test_combined_include_exclude_nonclustered_date_and_absent_values PASSED [  5%]
    tests/test_normalized_selectors.py::FilterRecordsParityAndSemanticsTests::test_parity_with_attention_matchers PASSED [ 11%]
    17 passed in 1.45s

    tests/test_attention.py::AttentionOrderByGitAndStatTimestampsTests::test_sort_by_mtime_and_ctime_matches_batched_artifact_timestamps PASSED [ 50%]
    tests/test_attention.py::AttentionOrderByGitAndStatTimestampsTests::test_sort_by_mtime_in_non_git_dir_uses_stat_and_puts_missing_last PASSED [100%]
    2 passed, 83 deselected in 1.37s
    ```
    Excerpt of `git diff -- agent_workflows/attention.py` (docstrings, `_order_key`, `sort_items_with_notices`):
    ```diff
    @@ -8,9 +8,10 @@
    -Determinism (spec Section 8.5): full scan every run; repo-relative POSIX paths; sort by class order,
    -then normalized path, then id; UTF-8; LF; one final newline; fixed JSON key order/indent/separators;
    -no timestamps/mtime/locale; `last_history_at` parsed from history, never mtime.
    +Determinism (spec Section 8.5): full scan every run; repo-relative POSIX paths; default order
    +sorts by class order, then normalized path, then id, with no timestamps, mtime, or locale;
    +UTF-8; LF; one final newline; fixed JSON key order/indent/separators; `-o mtime` and `-o ctime`
    +read `selectors.batched_artifact_timestamps`; `last_history_at` is parsed from history, never mtime.
    @@ -2516,9 +2523,10 @@ def sort_items(
    -    byte, because that order is a pinned contract (`xprio`) and not merely a default. Every other key
    -    prepends its own component and then FALLS THROUGH to that same tail, so every order is TOTAL and
    -    stable across runs, with no timestamps, mtime or locale involved.
    +    byte, because that order is a pinned contract (`xprio`) and not merely a default. The default
    +    order uses no timestamps, mtime, or locale; `-o mtime` and `-o ctime` read
    +    `selectors.batched_artifact_timestamps` once per sort. Every non-default key prepends its own
    +    component and then FALLS THROUGH to that same tail, so every order is TOTAL and deterministic.
    @@ -2584,9 +2592,32 @@ def sort_items_with_notices(
    +    times_map: Optional[Dict[str, _sel.ArtifactTimes]] = None
    +    if any(k in ("mtime", "ctime") for k in keys):
    +        eff_root = repo_root
    +        if eff_root is None:
    +            ...
    +        if eff_root is None:
    +            eff_root = Path.cwd()
    +        times_map = _sel.batched_artifact_timestamps(
    +            eff_root, [it.path for it in items]
    +        )
         def key(it: Item) -> Tuple:
             return (
    -            tuple(_order_key(it, k, depths, repo_root, run_map) for k in keys),
    +            tuple(
    +                _order_key(it, k, depths, repo_root, run_map, times_map) for k in keys
    +            ),
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Pasted runner output, with the `N passed` summary lines and exit codes, from every command in `## Required tests / validation`: the targeted `python3 -m pytest tests/test_normalized_selectors.py tests/test_attention.py tests/test_selector_resolver_matrix.py tests/test_selector_scan_once.py tests/test_selector_precedence_outcomes.py`, the bare `python3 -m pytest`, `python3 -m mypy agent_workflows/selectors.py agent_workflows/attention.py agent_workflows/attention_contract.py`, and `aw sanitize --agent`, all exiting 0.
  - Observed evidence:
    1. `python3 -m pytest tests/test_normalized_selectors.py tests/test_attention.py tests/test_selector_resolver_matrix.py tests/test_selector_scan_once.py tests/test_selector_precedence_outcomes.py` -> exit 0:
       `131 passed in 17.69s` (0 unlisted slow tests)
    2. `aw suite` (bare core-tier `python3 -m pytest`) -> exit 0:
       `3165 passed, 1 skipped, 11 warnings in 107.48s (0:01:47)`
    3. `python3 -m mypy agent_workflows/selectors.py agent_workflows/attention.py agent_workflows/attention_contract.py` -> exit 0:
       `Success: no issues found in 3 source files`
    4. `aw sanitize --agent` -> exit 0:
       `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11287,"findings":0,"evidence":["leak-scan"],"next":null}`
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`status: approved`, recorded with `aw set approved 97dup-pot89 --by-human`). Open questions: none open.

Scope fence: the paths in `scope_paths` (recorded in `.aw/records/meta/97dup-pot89.jsonl`, inspected with `aw show 97dup-pot89`) are a declaration. If execution must edit a file outside the fence, make the needed edit and justify it at finalize (`--scope-reason`), and acknowledge any declared path left unmodified (`--scope-ack`).

Safety rule: uncommitted changes and untracked files you did not create are not yours; never revert, stage, commit, discard, reformat, or clean up another party's work. Stop and report if a file you must edit has an unresolvable concurrent-edit conflict.

Honesty rule: run all required tests and checks and paste the ACTUAL runner output and summary lines; never claim a result you did not run.

Commits: commit only files modified for this plan through `aw commit 97dup-pot89 -- <paths>`; never `git add -A`, a bare `git add`, `git commit -a`, or `--no-verify`; never push without explicit human instruction.

Lifecycle transition: this plan moves to `.aw/records/plans/executed/` only through `aw ipd finalize`, never a hand `git mv`, and only after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass` with pasted evidence. When `aw oc run` or `aw agy run` executes this plan, the runner owns retirement to `executed/` and runs finalize automatically upon task completion; when executed standalone by hand or by a direct agent turn, the executor runs `aw ipd finalize 97dup-pot89`.
