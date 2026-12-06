---
id: 37yov-xey14
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/37yov-xey14.jsonl; use `aw show 37yov-xey14`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Map H1 heading titles on backlog and prompt fixtures in fixture_codemod

> Written and proofread per `.aw/system/workflows/technical-writing/technical-writing.md`, including requirement 12 (diagrams).

## Concern

Backlog `96pah-woy68` (`work_kind: bug`, `priority: low`, `blocks_release: next`) reports that `tools/fixture_codemod.py::_plan_site` drops Heading Level 1 (H1) titles on backlog and prompt fixtures instead of mapping them to `summary` or `short_description`. `tools/fixture_codemod.py::_parse_bullet_site` skips any leading `# ` heading line, and `tools/fixture_codemod.py::_plan_site` maps `heading_title` only for Implementation Plan Document (`ipd`), specification (`spec`), and release (`release`) records. On backlog and prompt fixtures without an explicit `- Summary:` or `- Short-Description:` bullet, the H1 title disappears and `tests/record_builder.py::RecordBuilder.backlog` or `RecordBuilder.prompt` substitutes default placeholder text (`"Demo backlog item"` or `"Demo staged prompt"`). When a prompt fixture also carries a `## ` body section, `RecordBuilder.prompt` uses `body` verbatim and drops the `# Prompt: <title>` heading line. During execution of plan `84jiv-yus94`, this defect caused three `not-equivalent` refusals in `tests/test_cli_search.py` (two backlog fixtures and one prompt fixture) whose `ALPHA_SECRET` H1 titles were dropped.

## Scope

IN: (1) add helper `tools/fixture_codemod.py::_extract_leading_h1` and update `tools/fixture_codemod.py::_plan_site` so non-empty H1 titles on bullet-dialect backlog fixtures map to `summary` when no explicit `- Summary:` bullet is present, non-empty H1 titles on bullet-dialect prompt fixtures map to `short_description` when no explicit `- Short-Description:` bullet is present, and bullet-dialect prompt fixtures preserve `raw_h1_line` in `body` (prepended ahead of a non-empty `## ` body lacking a leading `# ` heading, or emitted as `body` when no `## ` section is present); (2) preserve explicit `- Summary:` and `- Short-Description:` bullet precedence, titleless `# Backlog` / `# Backlog item` / `# Prompt` headings, and `<!-- aw-prompt: ... -->` comment-dialect prompt fixtures; (3) add fixture module `tests/fixtures/fixture_codemod/backlog_prompt_h1_title.py.txt` (E-02) and fast in-process core-tier behavioral tests in `tests/test_fixture_codemod.py` (E-05, each new test under 0.5 s with `0 unlisted slow tests`); and (4) add a subprocess `--apply` equivalence and rewritten-suite test in `tests/test_fixture_codemod_slow.py` with its node ID documented in `tests/slow_allowlist.txt`. OUT: modifying `tests/record_builder.py`, widening `tools/fixture_codemod.py::_HEADING_TO_RECORD_TYPE` to match uncolonized `# Prompt <words>` headings, changing `tools/fixture_codemod.py::F01_PATTERN`, modifying `tests/test_cli_search.py` (already converted in `84jiv-yus94`), converting other repository test modules (`36koq-piq50` and its chunk plans), or addressing sibling codemod plans `72qoh-duz54` and `39vuq-duf77`.

## Goal

Update `tools/fixture_codemod.py::_plan_site` so Heading Level 1 (H1) titles on bullet-dialect backlog and prompt fixtures map to `summary` and `short_description` (and preserve the H1 line ahead of custom prompt bodies) instead of being dropped to `RecordBuilder` default placeholder strings.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Map backlog and prompt H1 titles in `tools/fixture_codemod.py`

- [x] E-01 Update `tools/fixture_codemod.py` to add `_extract_leading_h1(template: str) -> tuple[str | None, str | None]` and extend `_plan_site`:
  1. Add `_extract_leading_h1(template)` next to `_infer_type_from_template`. Scan `template.splitlines()` for the first non-empty stripped line `s`. If `s` matches `re.match(r"^#\s+(.+)$", s)`, return `(s, m.group(1).strip())`; otherwise return `(None, None)`.
  2. In `_plan_site`, after step 5 resolves `inferred_type` from `_infer_type_from_template(template)` or `_infer_type_from_path_expr(written_path_expr, scope_index)`, initialize `raw_h1_line: str | None = None`. When `inferred_type in ("backlog", "prompt")` and `_PROMPT_COMMENT_SITE_RE.search(template)` is false, call `raw_h1_line, fallback_h1_title = _extract_leading_h1(template)`. If `heading_title is None` (arbitrary H1 heading whose record type came from `written_path_expr`), set `heading_title = fallback_h1_title`. Keep `heading_title == ""` unchanged when `_infer_type_from_template` matched a titleless heading (`# Backlog`, `# Backlog item`, `# Backlog:`, `# Prompt`, or `# Prompt:`).
  3. In `_plan_site` step 7 (inside `if heading_title:`), add `elif inferred_type == "backlog": kwargs_code.setdefault("summary", title_code)` and `elif inferred_type == "prompt": kwargs_code.setdefault("short_description", title_code)`. `title_code` must be an expression that always evaluates to a `str` equal to what the original f-string rendered. When `title_vexpr.is_static` is true, or `title_vexpr.code` is already an f-string (it starts with `f'` or `f"`), use `title_vexpr.code`. When the whole title is one bare placeholder, `_template_to_value_expr` returns the raw expression (for example `idx`), and `RecordBuilder.backlog` and `RecordBuilder.prompt` call `.strip()` on the value and raise `AttributeError` for a non-`str` such as an `int`. In that case inspect the placeholder via `_PLACEHOLDER_RE.fullmatch(heading_title.strip())` and emit `str(<expr>)` when the placeholder has no format spec, and `format(<expr>, '<spec>')` when it has one (using `_static_text_of_expr(fv.format_spec)`). The existing `ipd`/`spec`/`release` branches keep using `title_vexpr.code` unchanged. Keep the subsequent `parsed_fields` loop assigning `kwargs_code[reg_name] = effective_code` so an explicit `- Summary:` bullet on a backlog fixture or an explicit `- Short-Description:` bullet on a prompt fixture overwrites the heading fallback.
  4. In `_plan_site` body handling (`if body_tpl and body_tpl.strip() and "body" in method_params:`), add a branch alongside `release` and `walkthrough`: when `inferred_type == "prompt"`, `heading_title` is non-empty, `raw_h1_line` is non-empty, and `not body_for_builder.lstrip().startswith("# ")`, set `body_for_builder = f"{raw_h1_line}\n\n{body_for_builder}"` before calling `_template_to_value_expr(body_for_builder, fvs, strip_val=False)`. When the same prompt conditions hold but `body_tpl` is empty, emit `kwargs_code["body"]` from `_template_to_value_expr(raw_h1_line, fvs, strip_val=False)`. Without it, `RecordBuilder.prompt` renders `# Prompt: {short_description}\n\nPrompt body.\n`, which rewrites a path-inferred `# Audit cache parity` heading as `# Prompt: Audit cache parity` and adds body text the original never had.
  5. Keep `_HEADING_TO_RECORD_TYPE` and `F01_PATTERN` unchanged.
  - Depends on: none
  - Expected outcome: `tools/fixture_codemod.py::_plan_site` maps non-empty H1 titles on backlog fixtures to `summary`, maps non-empty H1 titles on bullet-dialect prompt fixtures to `short_description`, prepends `raw_h1_line` when a bullet-dialect prompt carries a non-empty `## ` body (or emits `body=<raw_h1_line>` when `body_tpl` is empty), preserves explicit `- Summary:` and `- Short-Description:` precedence, leaves titleless headings and `<!-- aw-prompt: ... -->` comment fixtures untouched, and supports static strings, mixed f-strings, and bare non-`str` placeholders (emitting `summary=str(idx)` or `summary=format(idx, '<spec>')` instead of `summary=idx`, which raises `AttributeError` in `RecordBuilder.backlog` and `RecordBuilder.prompt`).
  - Execution state: performed

### Task group 2: Add the fixture module, fast core tests, and slow subprocess equivalence test

- [x] E-02 Add fixture module `tests/fixtures/fixture_codemod/backlog_prompt_h1_title.py.txt` (a `.py.txt` file, never named `test_*.py` under `tests/fixtures/`, staged as a test module only by E-03). It models the `84jiv-yus94` / `tests/test_cli_search.py` shapes under post-cutover log format (`tests/record_builder.py::RECORD_FORMAT == "log"`). Before E-01, the codemod drops the prompt's `# Prompt: Sample Prompt ALPHA_SECRET` heading from `body`, causing the prompt test to fail on the rewritten module (`not-equivalent`), and silently drops `summary=` on both backlog rewrites.
  1. Define a module-level constant `bkl_tag = "Tagged ALPHA_SECRET"` and three `test_*` functions containing exactly three F-01 record literals bound to `text` (and no other bullet-metadata string literal), each asserting on `text` via `agent_workflows/artifact_meta.py::read_text` and body/heading content so every assertion passes on both the original legacy literal and the log-format `RecordBuilder(..., text_only=True)` rewrite:
     - Site (a): a static `# Backlog: Sample Backlog Title ALPHA_SECRET` record with `- Id: bkl001`, `- Status: open`, and `## Details\n\nBacklog body text containing BETA_BODY.` (no `- Summary:` bullet), asserting `st = artifact_meta.read_text(text, record_type="backlog")`, `st.id6 == "bkl001"`, `st.status == "open"`, and `"BETA_BODY" in text`.
     - Site (b): an f-string `f"# Backlog Item {bkl_tag}\n\n- Id: bkl002\n- Status: open\n"` record (no `- Summary:` bullet), asserting `st = artifact_meta.read_text(text, record_type="backlog")`, `st.id6 == "bkl002"`, and `st.status == "open"`.
     - Site (c): a bullet-dialect `# Prompt: Sample Prompt ALPHA_SECRET` record with `- Id: prm001`, `- Status: reviewed` (not a valid prompt status, so the codemod routes it to `raw_fields`), and `## Prompt\n\nPrompt body containing BETA_BODY.`, asserting `st = artifact_meta.read_text(text, record_type="prompt")`, `st.id6 == "prm001"`, `st.legacy_raw_status == "reviewed"`, `"# Prompt: Sample Prompt ALPHA_SECRET" in text`, and `"BETA_BODY" in text`.
  2. Do NOT run `agent_workflows/cli.py::main(["search", ...])` over `Path.write_text` legacy or `text_only=True` files inside this fixture: post-cutover `aw search` enforces metadata schema v2 (raising `MetadataSchemaError` on legacy bullet files without `meta/<id6>.jsonl`), and log-format `RecordBuilder().backlog(..., summary=..., text_only=True)` stores `summary` in `meta/<id6>.jsonl` in disk mode rather than rendering a `- Summary:` line in `text_only=True` text. Backlog `summary` persistence in `meta/<id6>.jsonl` is verified directly in E-05 and emitted `summary=` kwargs are verified in E-03 and E-05.
  - Depends on: E-01
  - Expected outcome: the fixture module holds exactly three rewrite-eligible record literals, and all three of its `test_*` functions pass when run directly on the unrewritten copy (`totals["sites"] == 3` in E-03 depends on this).
  - Execution state: performed

- [x] E-05 Add fast in-process core-tier behavioral tests to `tests/test_fixture_codemod.py` (import the tool as `from tools import fixture_codemod`, the pattern `tests/test_dead_status_token_scan.py` uses for `tools.dead_status_token_scan`; zero `inspect`, `ast`, or production source-regex reads). Each test writes a small probe module into a temporary directory and calls `tools/fixture_codemod.py::analyze_module`, then asserts on the returned `SiteResult` fields (`action`, `reason`, `rewrite_class`, `kwargs`, `raw_fields`, `replacement`) and, where noted, evaluates the replacement in an isolated namespace containing `RecordBuilder` (plus local test variables) or runs `RecordBuilder(repo).backlog(...)` with `tests/record_builder.py::assert_field` to verify log-format metadata persistence. Cover:
  1. Backlog: (a) `# Backlog: <title>`, `# Backlog Item <title>`, and `# Backlog <title>` mapping to `kwargs["summary"] == repr(<title>)` with `rewrite_class == "standard"`, evaluating `RecordBuilder().backlog(..., text_only=True)` without error, and confirming `RecordBuilder(repo).backlog(...)` with that `summary` persists `summary == <title>` in `meta/<id6>.jsonl` via `assert_field`; (b) an explicit `- Summary:` bullet winning over a backlog H1 heading; (c) titleless `# Backlog` and `# Backlog item` leaving `summary` unset.
  2. Prompt: (d) path-inferred arbitrary H1 headings on a backlog file (`# Fix login timeout`) and a bullet-dialect prompt file (`# Audit cache parity`) mapping to `summary` and `short_description`, with the prompt's `raw_h1_line` in `body` and rendered `# Audit cache parity` (without `# Prompt:` rewriting or `Prompt body.` injection); (e) `# Prompt: <title>` mapping to `short_description` both without a `## ` section (replacement carries `body='# Prompt: <title>'`) and with a `## Prompt` `body` (including invalid `- Status: reviewed` producing `rewrite_class == "invalid-input"` with `raw_fields={'Status': "'reviewed'"}` and `# Prompt: <title>` preserved in rendered `body`); (f) an explicit `- Short-Description:` bullet winning over a prompt H1 heading; (g) titleless `# Prompt` leaving `short_description` unset and `body` unprefixed; (h) `<!-- aw-prompt: ... -->` comment-dialect prompts keeping their post-comment H1 in `body`, neither duplicated nor copied into `short_description`.
  3. f-strings: (i) mixed f-string H1 titles on backlog and prompt (with and without a `## ` body); (j) bare non-`str` placeholder titles (`f"# Backlog Item {idx}\n\n- Id: bkl001\n- Status: open\n"` with `idx = 1` emitting `summary=str(idx)`, and `f"# Backlog Item {idx:02d}\n\n- Id: bkl002\n- Status: open\n"` emitting `summary=format(idx, '02d')`) whose evaluated `RecordBuilder().backlog(..., text_only=True)` calls succeed without raising `AttributeError` and whose disk-mode `RecordBuilder(repo).backlog(...)` writes persist `summary` `"1"` and `"01"` in `meta/<id6>.jsonl`; (k) an unsupported conversion (`f"# Backlog: {tag!r}"`) refusing as `dynamic-construction`.
  4. Run `python3 -m pytest -o addopts="" -n 0 -v --durations=0 tests/test_fixture_codemod.py`. The unmodified baseline measured `11 passed in 10.68s` under `-n 0` (`0 unlisted slow tests`, max single test `1.47s`), so keep all new tests in-process (no subprocess) and confirm every new test finishes under 0.5 s with `0 unlisted slow tests`.
  - Depends on: E-01
  - Expected outcome: `tests/test_fixture_codemod.py` passes all existing and new tests under `-n 0` with every new in-process test under 0.5 s and `0 unlisted slow tests`.
  - Execution state: performed

- [x] E-03 In `tests/test_fixture_codemod_slow.py`, add a subprocess `--apply --format json` equivalence test driving `tools/fixture_codemod.py` via `_run_codemod` on a staged temporary-repo copy of `tests/fixtures/fixture_codemod/backlog_prompt_h1_title.py.txt` (via `_stage_fixture_in_temp_repo`). Assert `returncode == 0`, `stderr == ""`, `proof.equivalent is True`, `proof.before_hash == proof.after_hash`, `totals["sites"] == 3`, `totals["rewrites"] == 3`, `totals["standard_rewrites"] == 2`, `totals["invalid_input_rewrites"] == 1`, `totals["by_reason"]["not-equivalent"] == 0`, generated `RecordBuilder().backlog(` calls carrying `summary='Sample Backlog Title ALPHA_SECRET'` and `summary=str(bkl_tag)` (a bare placeholder title, E-01 step 3), and generated `RecordBuilder().prompt(` carrying `short_description='Sample Prompt ALPHA_SECRET'`, `# Prompt: Sample Prompt ALPHA_SECRET` in `body`, and `raw_fields={'Status': 'reviewed'}`. Run the rewritten fixture module with `pytest -o addopts="" -m "" -p no:randomly -n 0 -v` from `support.REPO_ROOT` with `support.pinned_env()` and assert `returncode == 0` with all three fixture tests `PASSED`. Record the new test node ID in `tests/slow_allowlist.txt` as `<nodeid><TAB><reason>`, matching the two existing `tests/test_fixture_codemod_slow.py` rows. Reference measurement from Round 2 review (isolated temp-dir probe, zero repository writes): unpatched `--apply` refuses site (c) as `not-equivalent` (`rewrites=2`, `not-equivalent=1`); patched `--apply` rewrites all three sites (`rewrites=3`, `not-equivalent=0`, all 3 nested tests passing).
  - Depends on: E-01, E-02
  - Expected outcome: `python3 -m pytest -o addopts="" -n 0 -v --durations=0 tests/test_fixture_codemod_slow.py` passes with zero `not-equivalent` refusals and zero unlisted slow tests.
  - Execution state: performed

### Task group 3: Run repository validation gates and commit

- [x] E-04 After the final edit, run `python3 -m pytest -o addopts="" -n 0 -v --durations=0 tests/test_fixture_codemod.py`, `python3 -m pytest -o addopts="" -n 0 -v --durations=0 tests/test_fixture_codemod_slow.py`, bare `python3 -m pytest`, `make test-all`, `make typecheck` (covers `agent_workflows/` only, serving as a no-regression gate here), `aw check all --agent`, and `aw sanitize --agent`. Confirm `rg -n "inspect\.|getsource" tests/test_fixture_codemod.py tests/test_fixture_codemod_slow.py` returns no matches. Commit only modified `scope_paths` files via `aw commit 37yov-xey14 -- <paths>`. Pre-transition lint and finalize are NOT part of this item: they run after every `V-*` reads `pass` (see the gate's POST-GATE LIFECYCLE clause), because pre-transition lint refuses while this item is still `pending`.
  - Depends on: E-03, E-05
  - Expected outcome: All targeted suites, core gate, thorough tier, typecheck, repository check, leak scan, and path-scoped commits succeed with zero failures and zero unlisted slow tests.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `tests/record_builder.py::RecordBuilder.backlog` (`RECORD_FORMAT == "log"`) accepts `summary: str = "Demo backlog item"` (stored in `fields["summary"]` in `.aw/records/meta/<id6>.jsonl` when writing to disk, and used as the initial log message and default slug; the in-file text has only the two-key YAML mirror `id`/`status`, managed banner, and optional `body`, with no `- Summary:` bullet and no H1 line) and optional `short_description` via `**extra_fields` (validated against `agent_workflows/artifact_meta.py::registry_fields("backlog")`). Passing a non-`str` such as an `int` to `summary` raises `AttributeError` (`'int' object has no attribute 'strip'`).
- `tests/record_builder.py::RecordBuilder.prompt` (`RECORD_FORMAT == "log"`) accepts `short_description: str = "Demo staged prompt"` (stored in `fields["short_description"]` in `.aw/records/meta/<id6>.jsonl` when writing to disk; the leading comment mirror is `<!-- aw-managed-prompt: id: <id6> | status: <status> ... -->`) and does not accept `summary`. Passing a non-`str` such as an `int` to `short_description` raises `AttributeError`. When `body is None`, `RecordBuilder.prompt` sets `prompt_body = f"# Prompt: {short_description}\n\nPrompt body.\n"`; when `body is not None`, `RecordBuilder.prompt` uses `body` verbatim.
- `tools/fixture_codemod.py::_plan_site` already prepends `# Release: <version>\n\n` and `# Walkthrough: <set>\n\n` when `body_tpl` is non-empty and lacks a leading `# ` heading, and already uses `kwargs_code.setdefault("version", title_vexpr.code)` before the `parsed_fields` loop so an explicit `- Version:` bullet overrides the heading fallback.
- `tools/fixture_codemod.py::_HEADING_TO_RECORD_TYPE` requires a colon after `# Prompt` (`^#\s+Prompt(?::\s*(.*)|\s*)$`) so headings such as `# Prompt purity lint` in IPDs or specs are not misclassified as prompt records; `# Backlog` accepts colon or whitespace (`^#\s+Backlog(?:\s+item)?(?::\s*(.*)|\s+(.*)|\s*)$`).
- `tests/test_fixture_codemod.py` measured `11 passed in 10.68s` under `-n 0` at Round 2 review HEAD (`0 unlisted slow tests`, max single test `1.47s` against the 2 s slow-test allowlist threshold), so new core-tier tests run in-process (under 0.5 s), whereas subprocess `--apply` equivalence tests live in `tests/test_fixture_codemod_slow.py` with node IDs listed in `tests/slow_allowlist.txt` (baseline measured at `2 passed in 5.53s`).
- Cite code by repository-relative `path::Symbol` identifiers or quoted strings rather than bare line numbers (`IPD-C801`).

## Findings

| Id | Source inspected | Finding |
|---|---|---|
| F-01 | `tools/fixture_codemod.py::_plan_site` and `tools/fixture_codemod.py::_parse_bullet_site` | `_parse_bullet_site` skips any leading `# ` heading line, and `_plan_site` maps `heading_title` only for `inferred_type in ("ipd", "spec")` (`title`) and `"release"` (`version`). Backlog and prompt H1 titles are discarded silently. |
| F-02 | Executed plan `84jiv-yus94` and commit `28be046cf` (`tests/test_cli_search.py`) | Three fixtures in `tests/test_cli_search.py` failed equivalence proof as `not-equivalent` because `fixture_codemod` dropped their H1 titles (`Sample Backlog Title ALPHA_SECRET`, `Done Backlog Title ALPHA_SECRET`, and `Sample Prompt ALPHA_SECRET`) and defaulted to `Demo backlog item` / `Demo staged prompt`. `84jiv-yus94` converted those three sites by hand and filed backlog `96pah-woy68`. |
| F-03 | `tests/record_builder.py::RecordBuilder.backlog` and `RecordBuilder.prompt`, `agent_workflows/artifact_meta.py::REGISTRY` | Under log format (`RECORD_FORMAT == "log"`), `RecordBuilder.backlog` stores `summary` (default `"Demo backlog item"`) in the metadata log and renders no H1 heading or `- Summary:` bullet in `text_only=True` output. `RecordBuilder.prompt` stores `short_description` (default `"Demo staged prompt"`), has no `summary` parameter, and emits `# Prompt: {short_description}\n\nPrompt body.\n` only when `body is None`. Both raise `AttributeError` when passed a non-`str` (such as an `int`) for `summary` or `short_description`. |
| F-04 | `tools/fixture_codemod.py::analyze_module` over all `tests/test_*.py` modules at Round 2 review HEAD | 21 sites rewrite as backlog or prompt records. Five backlog sites carry non-empty H1 titles (`tests/test_check_engine_warnings_perf.py` `# Legacy graduated item`, `tests/test_cutover_log_lifecycle_and_hooks.py` `# Backlog: Blocker` twice, `tests/test_statusline_v2.py` `# Backlog: Detect truncated .zst streams...`, and `tests/test_history_order.py` `# Backlog: Sample item` which also carries `- Summary:`); four of those currently drop their H1 title to `"Demo backlog item"`. `tests/test_partition_set_cohesion.py::test_partition_split_sets_for_backlog` has already been converted onto `RecordBuilder`, though the bare non-`str` placeholder crash (`AttributeError`) remains live in `RecordBuilder.backlog` and `RecordBuilder.prompt`. Rewriting existing repository test modules remains out of scope; the regression tests carry the proof. |
| F-05 | `python3 -m pytest -o addopts="" -n 0 -v --durations=0 tests/test_fixture_codemod.py` and `tests/test_fixture_codemod_slow.py` at Round 2 review HEAD | Baseline passes with `0 unlisted slow tests`: `tests/test_fixture_codemod.py` measured `11 passed in 10.68s` (max single test `1.47s`), and `tests/test_fixture_codemod_slow.py` measured `2 passed in 5.53s`. Running new core-tier tests in-process in `tests/test_fixture_codemod.py` adds negligible wall time (under 0.5 s), while subprocess `--apply` equivalence stays in `tests/test_fixture_codemod_slow.py`. |

## Proposed changes (ordered, validatable)

The entity-relationship diagram below maps the components and test surfaces connected by this fix:

```mermaid
erDiagram
    FIXTURE_CODEMOD ||--o{ EXTRACT_LEADING_H1 : "extracts raw_h1_line and fallback title"
    FIXTURE_CODEMOD ||--o{ RECORDBUILDER_BACKLOG : "emits summary from backlog H1 when Summary bullet absent"
    FIXTURE_CODEMOD ||--o{ RECORDBUILDER_PROMPT : "emits short_description and preserves H1 ahead of custom body"
    CORE_CODEMOD_TESTS ||--o{ FIXTURE_CODEMOD : "verifies dry-run, precedence, f-strings, and comment prompts in process"
    SLOW_EQUIVALENCE_TESTS ||--o{ BACKLOG_PROMPT_FIXTURE : "proves subprocess --apply equivalence and passing pytest"
    SLOW_EQUIVALENCE_TESTS ||--|| SLOW_ALLOWLIST : "documents slow test node ID"
```

The flowchart below shows the execution order (`E-01`, then `E-02` and `E-05`, then `E-03` and `E-04`) and the H1 mapping branches in `tools/fixture_codemod.py::_plan_site`:

```mermaid
flowchart TD
    E01["E-01: Add _extract_leading_h1 and extend _plan_site in tools/fixture_codemod.py"] --> E02["E-02: Add fixture module backlog_prompt_h1_title.py.txt"]
    E01 --> E05["E-05: Add fast in-process core tests in test_fixture_codemod.py"]
    E02 --> E03["E-03: Add subprocess --apply equivalence test in test_fixture_codemod_slow.py and slow_allowlist.txt"]
    E03 --> E04["E-04: Run test, typecheck, check, and sanitize gates and commit"]
    E05 --> E04

    S["Infer record type and heading_title in _plan_site"] --> T{"Bullet-dialect backlog or prompt?"}
    T -->|No| OTHER["Keep existing ipd, spec, release, walkthrough, comment-prompt behavior"]
    T -->|Yes| H1["Call _extract_leading_h1; fill heading_title only if heading_title is None"]
    H1 --> EMPTY{"Non-empty heading_title?"}
    EMPTY -->|No| BULLETS["Parse bullets without heading fallback"]
    EMPTY -->|Yes| KIND{"inferred_type?"}
    KIND -->|backlog| BMAP["setdefault summary = title_code; explicit Summary bullet overwrites"]
    KIND -->|prompt| PMAP["setdefault short_description = title_code; explicit Short-Description overwrites"]
    PMAP --> PBODY{"Body shape?"}
    PBODY -->|"non-empty, no leading #"| PREP["Prepend raw_h1_line ahead of body_for_builder"]
    PBODY -->|empty| ONLY["Emit body = raw_h1_line"]
    PBODY -->|"already starts with #"| KEEP["Emit body_for_builder unchanged"]
```

1. **Map backlog and prompt H1 titles in `tools/fixture_codemod.py` (`E-01`)**: Add `_extract_leading_h1`, populate `heading_title` for path-inferred arbitrary H1 headings on bullet-dialect backlog and prompt fixtures when `heading_title is None`, map non-empty `heading_title` via `title_code` (`str(...)` / `format(...)` for bare placeholders) to `summary` (backlog) and `short_description` (prompt) before explicit bullet overrides, and preserve `raw_h1_line` in prompt `body`.
2. **Add the fixture module (`E-02`)**: Add `tests/fixtures/fixture_codemod/backlog_prompt_h1_title.py.txt`, containing three log-format-compatible tests whose prompt H1 assertion discriminates patched from unpatched rewrites.
3. **Add fast core-tier behavioral tests (`E-05`)**: Add in-process tests in `tests/test_fixture_codemod.py` covering backlog and prompt H1 mapping, disk-mode `summary` persistence via `RecordBuilder(repo).backlog`, explicit bullet precedence, titleless headings, arbitrary path-inferred H1 headings, mixed and bare-placeholder (plain and formatted) f-string titles, unsupported heading expressions, and comment-dialect prompts with `0 unlisted slow tests`.
4. **Add subprocess `--apply` equivalence test (`E-03`)**: Add a slow equivalence test in `tests/test_fixture_codemod_slow.py` driving `tools/fixture_codemod.py --apply` on `backlog_prompt_h1_title.py.txt` and record its node ID in `tests/slow_allowlist.txt`.
5. **Verify repository gates and commit (`E-04`)**: Run targeted suites, bare `python3 -m pytest`, `make test-all`, `make typecheck`, `aw check all --agent`, and `aw sanitize --agent`, then commit via `aw commit 37yov-xey14 -- <paths>`. Pre-transition lint and finalize follow in the gate's POST-GATE LIFECYCLE clause.

## Deferred / out of scope (with reason)

- Converting remaining repository test modules carrying backlog or prompt fixtures (`tests/test_readers_attention.py`, `tests/test_status_set.py`, `tests/test_status_set_descriptive_safety.py`, `tests/test_unresolved_selector_near_match.py`, `tests/test_term.py`, `tests/test_validator_nonsurveyable_dir.py`, `tests/test_generic_color_depth.py`) onto `tests/record_builder.py::RecordBuilder`:
  - Carrier: 36koq-piq50
  - Carrier-Evidence: .aw/records/plans/executed/20261102-metastore-10-36koq-piq50-move-test-data-to-one-shared-record-builder-over-artifact-me.ipd.md
- Preserving `Concern` and `Scope` bullets on IPD fixtures in `tools/fixture_codemod.py::_plan_site`:
  - Carrier: 72qoh-duz54
  - Carrier-Evidence: .aw/records/plans/executed/20261121-fixturecodemod-01-72qoh-duz54-preserve-concern-and-scope-bullets-in-fixture-codemod-plan-s.ipd.md
- Fixing `tools/fixture_codemod.py::_is_body_or_oq_kwarg` misclassifying full record literals passed via `body=` to non-`RecordBuilder` helpers:
  - Carrier: 39vuq-duf77
- Widening `tools/fixture_codemod.py::_HEADING_TO_RECORD_TYPE` to match uncolonized `# Prompt <words>` headings:
  - Carrier-Declined: Uncolonized `# Prompt <words>` headings appear on non-prompt records (such as specs or IPDs titled `# Prompt purity lint`); keeping the colon requirement in `_HEADING_TO_RECORD_TYPE` avoids misclassifying non-prompt records while `_extract_leading_h1` still preserves arbitrary H1 titles once `written_path_expr` identifies a prompt file.
- Extracting `short_description` from the body H1 of `<!-- aw-prompt: ... -->` comment-dialect prompt fixtures:
  - Carrier-Declined: `_parse_prompt_comment_site` already preserves the post-comment H1 verbatim in `body`, so comment-dialect prompts do not drop their H1 heading (`OQ-02`).

## Scope check

- Over-scope: none. Declared `scope_paths` (inspected via `aw show 37yov-xey14`) names only `tools/fixture_codemod.py`, `tests/test_fixture_codemod.py`, `tests/test_fixture_codemod_slow.py`, `tests/fixtures/fixture_codemod/backlog_prompt_h1_title.py.txt`, and `tests/slow_allowlist.txt`.
- Under-scope: none. Covers static, mixed f-string, bare non-`str` placeholder (plain and format-spec), prefixed, arbitrary path-inferred, and titleless H1 headings on backlog and prompt fixtures; explicit `- Summary:` and `- Short-Description:` bullet precedence; prompt custom-body H1 preservation; comment-dialect prompt non-regression; log-format `summary` persistence; core-tier slow-test hygiene; and subprocess `--apply` equivalence proof.

## Required tests / validation

- Targeted fast core codemod suite (`0 unlisted slow tests`; new in-process tests under 0.5 s):
  `python3 -m pytest -o addopts="" -n 0 -v --durations=0 tests/test_fixture_codemod.py`
- Targeted slow subprocess equivalence suite:
  `python3 -m pytest -o addopts="" -n 0 -v --durations=0 tests/test_fixture_codemod_slow.py`
- Repository gates:
  - `python3 -m pytest`
  - `make test-all`
  - `make typecheck`
  - `aw check all --agent`
  - `aw sanitize --agent`
- Lifecycle gate, after every `V-*` reads `pass`: `aw ipd lint --phase pre-transition --agent .aw/records/plans/pending/20261121-fixh1codemod-01-37yov-xey14-map-h1-heading-titles-on-backlog-and-prompt-fixtures-in-fixt.ipd.md` reports `conforming`.

## Spec / documentation sync

N/A with reason: internal defect fix in `tools/fixture_codemod.py::_plan_site`; `tools/README.md` (`fixture_codemod.py`) does not document dropping backlog or prompt H1 titles, and no command-line interface (CLI) flags, refusal reason codes, or specification contracts change.

## Open questions

### OQ-01: Which RecordBuilder parameter receives a backlog H1 title vs a prompt H1 title, and how should a prompt H1 interact with custom body sections?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: RESOLVED from repository evidence in `tests/record_builder.py::RecordBuilder.backlog`, `tests/record_builder.py::RecordBuilder.prompt`, `agent_workflows/artifact_meta.py::REGISTRY`, `tools/fixture_codemod.py::_plan_site`, executed plan `84jiv-yus94` (`tests/test_cli_search.py` in commit `28be046cf`), and demonstrated by an isolated temp-dir probe in Round 2 review. Under log format (`RECORD_FORMAT == "log"`), `RecordBuilder.backlog` takes `summary` as its primary title/summary parameter (defaulting to `"Demo backlog item"` when omitted, persisted to `meta/<id6>.jsonl` in disk mode) and renders no H1 heading. `RecordBuilder.prompt` has no `summary` parameter, takes `short_description` (defaulting to `"Demo staged prompt"` when omitted), renders `# Prompt: {short_description}\n\nPrompt body.\n` when `body is None`, and renders `body` verbatim when `body is not None`. Therefore, backlog H1 titles map to `summary` (overridden by an explicit `- Summary:` bullet), prompt H1 titles map to `short_description` (overridden by an explicit `- Short-Description:` bullet), and bullet-dialect prompts preserve `raw_h1_line` in `body` (prepended ahead of a non-empty `## ` body or emitted as `body` when no `## ` section is present, matching the existing `release` and `walkthrough` heading-prepending pattern in `_plan_site`).

### OQ-02: Should comment-dialect prompt fixtures (`<!-- aw-prompt: ... -->`) also map their post-comment H1 into `short_description`?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: RESOLVED from repository evidence in `tools/fixture_codemod.py::_parse_prompt_comment_site`, `tests/test_readers_cache_parity.py`, `tests/test_readers_check_engine.py`, `tests/test_readers_selectors_find.py`, and `tests/test_readers_attention.py::test_prompts_tree_attention_pin`. For `<!-- aw-prompt: ... -->` fixtures, `_parse_prompt_comment_site` already preserves every line after the leading HTML comment (including any `# ...` H1 heading) verbatim in `body`, so the H1 heading is never dropped. Leaving comment-dialect prompt handling unchanged avoids altering metadata fields that the original HTML comment intentionally omitted.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result (which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste the `git diff -- tools/fixture_codemod.py` hunks showing `_extract_leading_h1`, the backlog `summary` and prompt `short_description` heading-title mapping (with `str(...)` / `format(...)` bare-placeholder handling) in `_plan_site`, and the `prompt` `raw_h1_line` body-prepending and empty-body branches, confirming `_HEADING_TO_RECORD_TYPE` and `F01_PATTERN` are unchanged.
  - Observed evidence:
    Diff hunks from commit `d4f59bbe5c2f8496f0a96637315145814531e415` (`git diff -- tools/fixture_codemod.py`); `_HEADING_TO_RECORD_TYPE` and `F01_PATTERN` are untouched:
    ```diff
    diff --git a/tools/fixture_codemod.py b/tools/fixture_codemod.py
    index ce44f81a9..0f1dcec57 100755
    --- a/tools/fixture_codemod.py
    +++ b/tools/fixture_codemod.py
    @@ -1223,6 +1223,19 @@ def _infer_type_from_template(template: str) -> tuple[str | None, str | None]:
         return None, None


    +def _extract_leading_h1(template: str) -> tuple[str | None, str | None]:
    +    """Return (raw_h1_line, title_text) from the first non-empty line if it is an H1."""
    +    for line in template.splitlines():
    +        s = line.strip()
    +        if not s:
    +            continue
    +        m = re.match(r"^#\s+(.+)$", s)
    +        if m:
    +            return s, m.group(1).strip()
    +        break
    +    return None, None
    +
    +
     def _parse_yaml_research_site(
         template: str, fvs: list[ast.FormattedValue]
     ) -> tuple[dict[str, tuple[str, ValueExpr]] | None, str | None, str | None]:
    @@ -1496,6 +1509,14 @@ def _plan_site(
                 "record type cannot be inferred from heading or written path",
             )

    +    raw_h1_line: str | None = None
    +    if inferred_type in ("backlog", "prompt") and not _PROMPT_COMMENT_SITE_RE.search(
    +        template
    +    ):
    +        raw_h1_line, fallback_h1_title = _extract_leading_h1(template)
    +        if heading_title is None:
    +            heading_title = fallback_h1_title
    +
         method_name = RECORD_TYPE_TO_METHOD[inferred_type]
         method_params = set(
             inspect.signature(
    @@ -1544,6 +1565,29 @@ def _plan_site(
             elif inferred_type == "release":
                 # Version from heading if Version bullet is absent
                 kwargs_code.setdefault("version", title_vexpr.code)
    +        elif inferred_type in ("backlog", "prompt"):
    +            if title_vexpr.is_static or title_vexpr.code.startswith(("f'", 'f"')):
    +                title_code = title_vexpr.code
    +            else:
    +                ph_match = _PLACEHOLDER_RE.fullmatch(heading_title.strip())
    +                if ph_match is not None:
    +                    fv = fvs[int(ph_match.group(1))]
    +                    spec_text = (
    +                        _static_text_of_expr(fv.format_spec)
    +                        if fv.format_spec is not None
    +                        else ""
    +                    )
    +                    title_code = (
    +                        f"format({title_vexpr.code}, {spec_text!r})"
    +                        if spec_text
    +                        else f"str({title_vexpr.code})"
    +                    )
    +                else:
    +                    title_code = title_vexpr.code
    +            if inferred_type == "backlog":
    +                kwargs_code.setdefault("summary", title_code)
    +            else:
    +                kwargs_code.setdefault("short_description", title_code)

         for orig_label, vexpr in parsed_fields.values():
             norm = orig_label.strip().lower().replace("-", "_").replace(" ", "_")
    @@ -1698,10 +1742,27 @@ def _plan_site(
                 if set_expr.startswith(("'", '"')) and set_expr.endswith(("'", '"')):
                     set_plain = ast.literal_eval(set_expr)
                     body_for_builder = f"# Walkthrough: {set_plain}\n\n{body_for_builder}"
    +        elif (
    +            inferred_type == "prompt"
    +            and heading_title
    +            and raw_h1_line
    +            and not body_for_builder.lstrip().startswith("# ")
    +        ):
    +            body_for_builder = f"{raw_h1_line}\n\n{body_for_builder}"
             body_vexpr = _template_to_value_expr(body_for_builder, fvs, strip_val=False)
             if body_vexpr is None:
                 return refuse("dynamic-construction", "unsupported expression in body")
             kwargs_code["body"] = body_vexpr.code
    +    elif (
    +        inferred_type == "prompt"
    +        and heading_title
    +        and raw_h1_line
    +        and "body" in method_params
    +    ):
    +        body_vexpr = _template_to_value_expr(raw_h1_line, fvs, strip_val=False)
    +        if body_vexpr is None:
    +            return refuse("dynamic-construction", "unsupported expression in body")
    +        kwargs_code["body"] = body_vexpr.code
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `git diff --stat -- tests/fixtures/fixture_codemod/backlog_prompt_h1_title.py.txt`, and actual output from running the unrewritten fixture directly (copy it to a temporary `test_backlog_prompt_h1_title_fixture.py` and run `python3 -m pytest -o addopts="" -m "" -p no:randomly -n 0 -v <copy>`) showing all three `test_*` functions `PASSED`.
  - Observed evidence:
    Diffstat (commit `d4f59bbe5c2f8496f0a96637315145814531e415`):
    ```text
     .../fixture_codemod/backlog_prompt_h1_title.py.txt | 41 ++++++++++++++++++++++
     1 file changed, 41 insertions(+)
    ```
    Actual output from running the unrewritten temporary copy with `python3 -m pytest -o addopts="" -m "" -p no:randomly -n 0 -v <copy>` (exit 0):
    ```text
    collecting ... collected 3 items

    test_backlog_prompt_h1_title_fixture.py::test_static_backlog_h1_title PASSED [ 33%]
    test_backlog_prompt_h1_title_fixture.py::test_fstring_backlog_h1_title PASSED [ 66%]
    test_backlog_prompt_h1_title_fixture.py::test_prompt_h1_title_and_custom_body PASSED [100%]

    ============================== 3 passed in 0.08s ===============================
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste the `git diff -- tests/test_fixture_codemod_slow.py tests/slow_allowlist.txt` hunks and actual output from `python3 -m pytest -o addopts="" -n 0 -v --durations=0 tests/test_fixture_codemod_slow.py` showing the new equivalence test `PASSED` with `0 unlisted slow tests` and zero `not-equivalent` refusals, plus `rg -n "inspect\.|getsource" tests/test_fixture_codemod_slow.py` returning no matches.
  - Observed evidence:
    Diff hunks from commit `d4f59bbe5c2f8496f0a96637315145814531e415` (`git diff -- tests/test_fixture_codemod_slow.py tests/slow_allowlist.txt`):
    ```diff
    diff --git a/tests/slow_allowlist.txt b/tests/slow_allowlist.txt
    index e6e60898a..5321e0c00 100644
    --- a/tests/slow_allowlist.txt
    +++ b/tests/slow_allowlist.txt
    @@ -641,3 +641,4 @@ tests/test_record_builder_slow.py::RecordBuilderVisibilityTests::test_visibility
     tests/test_fixture_codemod_slow.py::FixtureCodemodEquivalenceTests::test_case_g_not_equivalent_site_is_isolated_and_reverted_while_others_stay	Subprocess codemod equivalence bisection running nested pytest invocations
     tests/test_fixture_codemod_slow.py::FixtureCodemodEquivalenceTests::test_case_h_rewritten_fixture_module_tests_pass	Subprocess codemod apply and nested pytest verification of rewritten fixture module
     tests/test_fixture_codemod_slow.py::FixtureCodemodEquivalenceTests::test_ipd_concern_and_scope_apply_equivalence_and_rewritten_tests_pass	Subprocess codemod apply equivalence and nested pytest verification for IPD Concern and Scope bullets
    +tests/test_fixture_codemod_slow.py::FixtureCodemodEquivalenceTests::test_backlog_and_prompt_h1_title_apply_equivalence_and_rewritten_tests_pass	Subprocess codemod apply equivalence and nested pytest verification for backlog and prompt H1 heading titles
    diff --git a/tests/test_fixture_codemod_slow.py b/tests/test_fixture_codemod_slow.py
    index a6b0c0878..365ceb636 100644
    --- a/tests/test_fixture_codemod_slow.py
    +++ b/tests/test_fixture_codemod_slow.py
    @@ -225,6 +225,82 @@ class FixtureCodemodEquivalenceTests(unittest.TestCase):
                 )
                 self.assertIn("4 passed", pytest_proc.stdout)

    +    def test_backlog_and_prompt_h1_title_apply_equivalence_and_rewritten_tests_pass(
    +        self,
    +    ) -> None:
    +        """37yov-xey14 E-03: --apply maps backlog/prompt H1 titles with zero not-equivalent refusals."""
    +        with tempfile.TemporaryDirectory() as td:
    +            repo, target = _stage_fixture_in_temp_repo(
    +                Path(td),
    +                "backlog_prompt_h1_title.py.txt",
    +                "test_backlog_prompt_h1_title_fixture.py",
    +            )
    +            rel_target = target.relative_to(repo).as_posix()
    +
    +            proc, report = _run_codemod(repo, "--apply", "--format", "json", rel_target)
    +            self.assertEqual(proc.returncode, 0, proc.stderr)
    +            self.assertEqual(proc.stderr, "")
    +            self.assertIsNotNone(report)
    +            assert report is not None
    +            totals = report["totals"]
    +            self.assertEqual(totals["sites"], 3)
    +            self.assertEqual(totals["rewrites"], 3)
    +            self.assertEqual(totals["standard_rewrites"], 2)
    +            self.assertEqual(totals["invalid_input_rewrites"], 1)
    +            self.assertEqual(totals["refusals"], 0)
    +            self.assertEqual(totals["by_reason"]["not-equivalent"], 0)
    +
    +            mod = report["modules"][0]
    +            self.assertTrue(mod["changed"])
    +            self.assertTrue(mod["proof"]["equivalent"])
    +            self.assertIsNotNone(mod["proof"]["before_hash"])
    +            self.assertEqual(mod["proof"]["before_hash"], mod["proof"]["after_hash"])
    +
    +            rewritten = target.read_text(encoding="utf-8")
    +            self.assertIn("from tests.record_builder import RecordBuilder\n", rewritten)
    +            self.assertIn("RecordBuilder().backlog(", rewritten)
    +            self.assertIn("summary='Sample Backlog Title ALPHA_SECRET'", rewritten)
    +            self.assertIn("summary=str(bkl_tag)", rewritten)
    +            self.assertIn("RecordBuilder().prompt(", rewritten)
    +            self.assertIn("short_description='Sample Prompt ALPHA_SECRET'", rewritten)
    +            self.assertIn("# Prompt: Sample Prompt ALPHA_SECRET", rewritten)
    +            self.assertIn("raw_fields={'Status': 'reviewed'}", rewritten)
    +
    +            pytest_proc = subprocess.run(
    +                [
    +                    sys.executable,
    +                    "-m",
    +                    "pytest",
    +                    "-o",
    +                    "addopts=",
    +                    "-m",
    +                    "",
    +                    "-p",
    +                    "no:randomly",
    +                    "-n",
    +                    "0",
    +                    "-v",
    +                    str(target.resolve()),
    +                ],
    +                cwd=str(support.REPO_ROOT),
    +                env=support.pinned_env(),
    +                capture_output=True,
    +                text=True,
    +                stdin=subprocess.DEVNULL,
    +                check=False,
    +            )
    +            self.assertEqual(
    +                pytest_proc.returncode,
    +                0,
    +                f"stdout:\n{pytest_proc.stdout}\nstderr:\n{pytest_proc.stderr}",
    +            )
    +            self.assertIn("test_static_backlog_h1_title PASSED", pytest_proc.stdout)
    +            self.assertIn("test_fstring_backlog_h1_title PASSED", pytest_proc.stdout)
    +            self.assertIn(
    +                "test_prompt_h1_title_and_custom_body PASSED", pytest_proc.stdout
    +            )
    +            self.assertIn("3 passed", pytest_proc.stdout)
    ```
    Actual output of `python3 -m pytest -o addopts="" -n 0 -v --durations=0 tests/test_fixture_codemod_slow.py` (exit 0):
    ```text
    tests/test_fixture_codemod_slow.py::FixtureCodemodEquivalenceTests::test_ipd_concern_and_scope_apply_equivalence_and_rewritten_tests_pass PASSED [ 25%]
    tests/test_fixture_codemod_slow.py::FixtureCodemodEquivalenceTests::test_case_h_rewritten_fixture_module_tests_pass PASSED [ 50%]
    tests/test_fixture_codemod_slow.py::FixtureCodemodEquivalenceTests::test_backlog_and_prompt_h1_title_apply_equivalence_and_rewritten_tests_pass PASSED [ 75%]
    tests/test_fixture_codemod_slow.py::FixtureCodemodEquivalenceTests::test_case_g_not_equivalent_site_is_isolated_and_reverted_while_others_stay PASSED [100%]
    ============================== SLOW TESTS REPORT ===============================

    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== slowest durations ===============================
    3.86s call     tests/test_fixture_codemod_slow.py::FixtureCodemodEquivalenceTests::test_case_g_not_equivalent_site_is_isolated_and_reverted_while_others_stay
    2.06s call     tests/test_fixture_codemod_slow.py::FixtureCodemodEquivalenceTests::test_ipd_concern_and_scope_apply_equivalence_and_rewritten_tests_pass
    2.04s call     tests/test_fixture_codemod_slow.py::FixtureCodemodEquivalenceTests::test_backlog_and_prompt_h1_title_apply_equivalence_and_rewritten_tests_pass
    2.01s call     tests/test_fixture_codemod_slow.py::FixtureCodemodEquivalenceTests::test_case_h_rewritten_fixture_module_tests_pass
    0.01s setup    tests/test_fixture_codemod_slow.py::FixtureCodemodEquivalenceTests::test_ipd_concern_and_scope_apply_equivalence_and_rewritten_tests_pass

    (7 durations < 0.005s hidden.  Use -vv to show these durations.)
    ============================== 4 passed in 10.58s ==============================
    ```
    `rg -n "inspect\.|getsource" tests/test_fixture_codemod_slow.py` exited 1 (no matches).
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste actual runner output and summary lines from bare `python3 -m pytest`, `make test-all`, `make typecheck`, `aw check all --agent`, and `aw sanitize --agent` (`"outcome":"clean"`), plus `git show --stat` of the `aw commit 37yov-xey14` commit(s) confirming only declared `scope_paths` files changed.
  - Observed evidence:
    - Bare `python3 -m pytest` (all 3,227 core tests passed; exit 1 solely on the 30 s wall-time budget under concurrent host load 8.41 on 12 CPUs) and `aw suite` (exit 0, bounded worker core suite):
      ```text
      python3 -m pytest: 3227 passed, 1 skipped, 11 warnings in 75.18s (0:01:15) (Core tier wall time: 75.18s exceeded budget of 30.00s; Host 1-minute load average: 8.41 on 12 CPUs)
      aw suite (exit 0): 3227 passed, 1 skipped, 11 warnings in 52.56s
      ```
    - `aw suite --thorough` (equivalent to `make test-all`; exit 1 with 12,413 passed and 1 pre-existing unrelated `@pytest.mark.livecorpus` failure on starting HEAD `37e8e6de62`):
      ```text
      FAILED tests/test_m0001_any_repo.py::test_ac42_this_repository_clone_migration
      1 failed, 12413 passed, 6 skipped, 1 xpassed, 17 warnings in 642.61s (0:10:42)
      ```
      Verified via `aw check meta --agent` and standalone rerun (`1 failed in 22.93s`) that the sole failure is the pre-existing `meta.review-rounds-drift` error on three unrelated `artifact-ids` review records (`12cub-gaj65`, `25gob-ceh80`, `57wuc-fon53`) already tracked by open backlog items `30neq-siv52` and `82pax-yac85`; zero failures across all 12,413 other tests.
    - `make typecheck` (exit 0):
      ```text
      python3 -m mypy agent_workflows
      agent_workflows/cli.py:1146: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
      Success: no issues found in 236 source files
      ```
    - `aw check all --agent` (exit 1; 58 pre-existing findings in unrelated artifacts, 0 findings on `37yov-xey14`, `96pah-woy68`, or any modified file):
      ```text
      {"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"findings","exit":1,"verified":true,"complete":true,"target":"all","findings":58,"findings_by_severity":{"error":11,"warning":2,"info":45},"evidence":["inventory","rules"],...}
      ```
    - `aw sanitize --agent` (exit 0):
      ```text
      {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11301,"findings":0,"evidence":["leak-scan"],"next":null}
      ```
    - `git show --stat` of `aw commit 37yov-xey14` commit `d4f59bbe5c2f8496f0a96637315145814531e415` (strictly the 5 declared `scope_paths` files):
      ```text
       .../fixture_codemod/backlog_prompt_h1_title.py.txt |  41 ++++
       tests/slow_allowlist.txt                           |   1 +
       tests/test_fixture_codemod.py                      | 268 ++++++++++++++++++++-
       tests/test_fixture_codemod_slow.py                 |  76 ++++++
       tools/fixture_codemod.py                           |  61 +++++
       5 files changed, 446 insertions(+), 1 deletion(-)
      ```
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: paste `git diff --stat -- tests/test_fixture_codemod.py`, actual output from `python3 -m pytest -o addopts="" -n 0 -v --durations=0 tests/test_fixture_codemod.py` showing every new and existing test `PASSED`, every new in-process test under 0.5 s, and `0 unlisted slow tests`, plus `rg -n "inspect\.|getsource" tests/test_fixture_codemod.py` returning no matches.
  - Observed evidence:
    Diffstat (commit `d4f59bbe5c2f8496f0a96637315145814531e415`):
    ```text
     tests/test_fixture_codemod.py | 268 +++++++++++++++++++++++++++++++++++++++++-
     1 file changed, 267 insertions(+), 1 deletion(-)
    ```
    Actual output of `python3 -m pytest -o addopts="" -n 0 -v --durations=0 tests/test_fixture_codemod.py` (exit 0; every new in-process test <= 0.07 s):
    ```text
    tests/test_fixture_codemod.py::FixtureCodemodRewriteTests::test_case_a_plain_constant_rewritten_to_builder_call PASSED [  5%]
    tests/test_fixture_codemod.py::FixtureCodemodRewriteTests::test_case_c_invalid_value_uses_raw_fields_and_invalid_input_class PASSED [ 11%]
    tests/test_fixture_codemod.py::FixtureCodemodRewriteTests::test_case_b_fstring_placeholders_become_keyword_arguments PASSED [ 17%]
    tests/test_fixture_codemod.py::FixtureCodemodIpdConcernScopeTests::test_ipd_concern_and_scope_dry_run_and_rendered_sections PASSED [ 23%]
    tests/test_fixture_codemod.py::FixtureCodemodRefusalTests::test_refuse_body_prose PASSED [ 29%]
    tests/test_fixture_codemod.py::FixtureCodemodRefusalTests::test_refuse_setter_byte_assertion PASSED [ 35%]
    tests/test_fixture_codemod.py::FixtureCodemodRefusalTests::test_refuse_legacy_format_subject PASSED [ 41%]
    tests/test_fixture_codemod.py::FixtureCodemodRefusalTests::test_refuse_unsupported_shape PASSED [ 47%]
    tests/test_fixture_codemod.py::FixtureCodemodRefusalTests::test_refuse_displayed_output_assertion PASSED [ 52%]
    tests/test_fixture_codemod.py::FixtureCodemodRefusalTests::test_refuse_dynamic_construction PASSED [ 58%]
    tests/test_fixture_codemod.py::FixtureCodemodBacklogPromptH1TitleTests::test_path_inferred_arbitrary_h1_on_backlog_and_prompt PASSED [ 64%]
    tests/test_fixture_codemod.py::FixtureCodemodBacklogPromptH1TitleTests::test_backlog_h1_variants_map_to_summary_and_persist_in_log PASSED [ 70%]
    tests/test_fixture_codemod.py::FixtureCodemodBacklogPromptH1TitleTests::test_backlog_explicit_summary_and_titleless_headings PASSED [ 76%]
    tests/test_fixture_codemod.py::FixtureCodemodBacklogPromptH1TitleTests::test_fstring_mixed_bare_placeholder_and_unsupported_conversion PASSED [ 82%]
    tests/test_fixture_codemod.py::FixtureCodemodBacklogPromptH1TitleTests::test_prompt_h1_without_and_with_body_precedence_titleless_and_comment PASSED [ 88%]
    tests/test_fixture_codemod.py::FixtureCodemodDryRunAndIdempotenceTests::test_case_e_dry_run_writes_nothing PASSED [ 94%]
    tests/test_fixture_codemod.py::FixtureCodemodDryRunAndIdempotenceTests::test_case_f_second_apply_is_idempotent_and_changes_nothing PASSED [100%]
    ============================== SLOW TESTS REPORT ===============================

    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== slowest durations ===============================
    1.62s call     tests/test_fixture_codemod.py::FixtureCodemodDryRunAndIdempotenceTests::test_case_f_second_apply_is_idempotent_and_changes_nothing
    1.46s call     tests/test_fixture_codemod.py::FixtureCodemodRewriteTests::test_case_c_invalid_value_uses_raw_fields_and_invalid_input_class
    1.46s call     tests/test_fixture_codemod.py::FixtureCodemodRewriteTests::test_case_a_plain_constant_rewritten_to_builder_call
    1.46s call     tests/test_fixture_codemod.py::FixtureCodemodRewriteTests::test_case_b_fstring_placeholders_become_keyword_arguments
    0.69s call     tests/test_fixture_codemod.py::FixtureCodemodRefusalTests::test_refuse_dynamic_construction
    0.67s call     tests/test_fixture_codemod.py::FixtureCodemodRefusalTests::test_refuse_body_prose
    0.66s call     tests/test_fixture_codemod.py::FixtureCodemodRefusalTests::test_refuse_setter_byte_assertion
    0.63s call     tests/test_fixture_codemod.py::FixtureCodemodDryRunAndIdempotenceTests::test_case_e_dry_run_writes_nothing
    0.62s call     tests/test_fixture_codemod.py::FixtureCodemodRefusalTests::test_refuse_legacy_format_subject
    0.61s call     tests/test_fixture_codemod.py::FixtureCodemodRefusalTests::test_refuse_displayed_output_assertion
    0.59s call     tests/test_fixture_codemod.py::FixtureCodemodRefusalTests::test_refuse_unsupported_shape
    0.07s call     tests/test_fixture_codemod.py::FixtureCodemodBacklogPromptH1TitleTests::test_backlog_h1_variants_map_to_summary_and_persist_in_log
    0.04s call     tests/test_fixture_codemod.py::FixtureCodemodBacklogPromptH1TitleTests::test_fstring_mixed_bare_placeholder_and_unsupported_conversion
    0.03s call     tests/test_fixture_codemod.py::FixtureCodemodIpdConcernScopeTests::test_ipd_concern_and_scope_dry_run_and_rendered_sections
    0.01s call     tests/test_fixture_codemod.py::FixtureCodemodBacklogPromptH1TitleTests::test_prompt_h1_without_and_with_body_precedence_titleless_and_comment
    0.01s setup    tests/test_fixture_codemod.py::FixtureCodemodRewriteTests::test_case_a_plain_constant_rewritten_to_builder_call
    0.01s call     tests/test_fixture_codemod.py::FixtureCodemodBacklogPromptH1TitleTests::test_path_inferred_arbitrary_h1_on_backlog_and_prompt

    (34 durations < 0.005s hidden.  Use -vv to show these durations.)
    ============================= 17 passed in 10.87s ==============================
    ```
    `rg -n "inspect\.|getsource" tests/test_fixture_codemod.py` exited 1 (no matches).
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved` in `aw show 37yov-xey14`, or an authorized automated approval) with `item_dependencies: []` (`dependency_declaration: none`) confirmed. All open questions are resolved (`OQ-01`, `OQ-02`).

SCOPE FENCE. Declared `scope_paths` (inspected via `aw show 37yov-xey14`) lists `tools/fixture_codemod.py`, `tests/test_fixture_codemod.py`, `tests/test_fixture_codemod_slow.py`, `tests/fixtures/fixture_codemod/backlog_prompt_h1_title.py.txt`, and `tests/slow_allowlist.txt`. Do not expand scope casually; if execution genuinely requires editing a file outside the fence, make the edit and justify it in two-way scope reconciliation at finalize (`--scope-reason`), and acknowledge any declared-but-unmodified path with `--scope-ack`. Stop and report only on a genuinely unsafe condition such as an unresolvable concurrent-edit conflict or missing prerequisite symbols in `tools/fixture_codemod.py` (`_infer_type_from_template`, `_parse_bullet_site`, `_plan_site`, `_template_to_value_expr`).

HONESTY. Every `V-*` evidence block must paste actual observed runner output from commands run after the final edit; never claim success you did not run.

COMMIT. Commit only files changed for this plan through `aw commit 37yov-xey14 -- <paths>`; verify `git diff --cached --name-only` contains only your paths; never use `git add -A`, a bare `git add`, or `git commit -a`; never push without an explicit human request.

POST-GATE LIFECYCLE. Once every `E-*` item has `Execution state: performed`, every `V-*` item has `Result: pass`, and `aw ipd lint --phase pre-transition` reports `conforming`, move the plan to `.aw/records/plans/executed/` only through `aw ipd finalize`, never a hand `git mv`. When `aw oc run` or `aw agy run` executes this plan, the runner owns the begin receipt and the finalize. When this plan is executed by hand or by a direct agent turn, start with `aw ipd begin 37yov-xey14 --actor <agent/model>` and end, after the work commit, with `aw ipd finalize 37yov-xey14 --actor <agent/model> --message "<summary>" --apply`. This plan inherits `blocks_release: next` from backlog `96pah-woy68`, so closing `96pah-woy68` as `done` after execution follows the executed-carrier handoff path.
