---
subject: 37yov-xey14
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/37yov-xey14.jsonl; use aw show 37yov-xey14; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 37yov-xey14

## Round 1

This review ran at local HEAD `4e6ee9406` in an isolated runner review-sweep lane worktree. The target plan `.aw/records/plans/pending/20261121-fixh1codemod-01-37yov-xey14-map-h1-heading-titles-on-backlog-and-prompt-fixtures-in-fixt.ipd.md` was committed and clean at turn start, so no pre-review snapshot commit was needed. It is Order 1 of Set `96pah-woy68`, graduated from backlog `96pah-woy68` (`Work-Kind: bug`, `Status: graduated`), and carries `- Blocks-Release: next`. Before edits, `aw ipd lint --phase author --agent` returned `clean` (exit 0, 0 findings).

The central result: the approach is sound and every code claim in the plan matched `tools/fixture_codemod.py` and `tests/record_builder.py` at HEAD. Two rewrite shapes the plan did not cover would still emit a wrong replacement (F1, F2), and one of them occurs in a live test module today. The test work was one oversized E-item and is now two (F3).

AW-TIER: standard

### Step T

- Checked: the five tier questions in `steps/t-tier.md`.

1. No: no command-line flag, refusal reason code, or spec text changes. `tools/README.md` does not document H1 handling.
2. No: the plan changes test tooling (`tools/fixture_codemod.py`) and tests only.
3. No: five E-items after the split, five Scope-Paths, no sandbox or commit-guard code.
4. Yes: `- Scope-Paths:` is present and covers every file the E-items edit.
5. Low: a wrong rewrite is caught by the codemod's own per-module pytest equivalence proof, which reverts a breaking site.

`AW-TIER: standard`

### Step R1

- Checked: `tools/fixture_codemod.py::_parse_bullet_site` (skips a leading `# ` line), `_plan_site` step 5 (type inference), step 7 heading-title handling (`ipd`/`spec` to `title`, `release` to `version` via `setdefault`), the field loop (`summary` and `short-description` labels map through `_registry_field_map`), and the body branch (`# Release:` and `# Walkthrough:` prepends); `_infer_type_from_template` (returns `""` for titleless headings, `None` for no match); `_template_to_value_expr` (a whole-value single placeholder returns the bare expression); `_PROMPT_COMMENT_SITE_RE`; `tests/record_builder.py::RecordBuilder.backlog` (`summary="Demo backlog item"`, no H1) and `RecordBuilder.prompt` (`short_description="Demo staged prompt"`, `# Prompt: {short_description}\n\nPrompt body.\n` when `body is None`).
- Found F1: for `f"# Backlog Item {idx}\n\n..."`, `_infer_type_from_template` returns the title as one bare placeholder, so `_template_to_value_expr` yields `idx` and the planned `setdefault("summary", title_vexpr.code)` emits `summary=idx`. `RecordBuilder().backlog(id6="bkl001", summary=1, status="open", text_only=True)` raised `AttributeError: 'int' object has no attribute 'strip'`. The live site `tests/test_partition_set_cohesion.py::test_partition_split_sets_for_backlog` has this exact shape with an `int` `idx`. The equivalence proof would revert it as `not-equivalent`, so the bug the plan fixes would recur on the one live titled site. Fixed: E-01 step 3 wraps a bare placeholder as `str(<expr>)` (or `format(<expr>, '<spec>')`), E-05 case (j) tests it, and E-03 expects `summary=str(bkl_tag)`.
- Found F2: a bullet-dialect prompt with an H1 and no `## ` section gets no `body`, so `RecordBuilder.prompt` renders `# Prompt: {short_description}\n\nPrompt body.\n`. A probe rendered `short_description="Audit cache parity"` as `# Prompt: Audit cache parity` followed by `Prompt body.`, which changes a path-inferred `# Audit cache parity` heading and adds text. Fixed: E-01 step 4 emits `body=<raw_h1_line>` in that case; E-05 case (e) asserts it; the flowchart shows the third branch.
- Found F5: the F-04 census (23 sites, naming `tests/test_readers_attention.py`, `tests/test_status_set.py`, and others) is stale. Re-running `analyze_module` over all 784 `tests/test_*.py` modules (0 errors) found 7 backlog or prompt rewrite sites, of which only one carries a non-empty H1 title (the F1 site). Fixed: F-04 now records the re-measure and says the regression tests, not the live corpus, carry the proof.

### Step R2

- Checked: the E/V bijection, `Depends on` edges, Scope-Paths completeness, the right-sizing rule, the 10-second serial budget of `tests/test_fixture_codemod.py`, and whether each V-item demands concrete evidence.
- Found F3: E-02 bundled two files and about eleven test cases (the fixture module, its own CLI and reader assertions, and the in-process core tests), and V-02 checked them together. That breaks the one-step-per-E-item rule the plan itself states. Fixed: E-02 is now the fixture module alone; new E-05 holds the core tests; V-02 and new V-05 check each with its own evidence; E-03 depends on E-01 and E-02, and E-04 on E-03 and E-05.
- Found F4: E-02 said the fixture's tests should assert that `search` and `read_text` "observe the preserved H1 titles", without naming outcomes. The fixture's own tests are the only thing that makes E-03's equivalence proof fail before E-01, so they must be discriminating. Fixed: E-02 names the measured outcomes (below), requires exactly three record literals (E-03 asserts `totals["sites"] == 3`), and forbids `ALPHA_SECRET` or `BETA_BODY` in filenames so a hit can only come from record text.
- Found F6: E-02 called `analyze_module` and `apply_rewrites_to_source` in process without saying how to import a module from `tools/`, which has no `__init__.py`. Fixed: E-05 names `from tools import fixture_codemod`, the pattern `tests/test_dead_status_token_scan.py` already uses.
- Budget: `python3 -m pytest -o addopts="" -n 0 -q --durations=3 tests/test_fixture_codemod.py` printed `11 passed in 8.51s` and `0 unlisted slow tests`. E-05 keeps new tests in process and states the `96joc-von20` E-09 fallback if the bound is still exceeded.

### Step R3

- Checked (short form): the change rewrites test source text and the tests run in temporary directories. No credentials, network, shell interpolation, or user configuration is touched. `_pytest_workdir_and_env` already strips xdist variables and sets `PYTHONDONTWRITEBYTECODE`.
- No security finding.

### Step R4

- Checked by probe at `4e6ee9406`: the three fixture shapes in E-02 were written to a temporary repository twice, once as the legacy literals and once as the hand-built `RecordBuilder` equivalents E-03 expects. In both, `search -p ALPHA_SECRET` returned 0 naming all three files, `search BETA_BODY` returned 1, and `search -F -p BETA_BODY` returned 0 naming the `bkl001` and `prm001` files. `artifact_meta.read_text` read `prm001` as `status == "reviewed"` in both. So E-03's expected replacements are equivalent and E-02's assertions are satisfiable.
- Checked: at HEAD, `analyze_module` on those shapes rewrites the two backlog sites to `standard` and the prompt site to `invalid-input` with `raw_fields={'Status': 'reviewed'}` but no `summary` or `short_description`, which confirms the defect and E-03's class counts.
- Checked: a comment-dialect prompt with a post-comment `# Prompt: Kept Title` already rewrites with that line in `body`, which confirms `OQ-02`.
- `python3 -m mypy tools/fixture_codemod.py` printed `Success: no issues found in 1 source file`.

### Step S5

- Checked: `OQ-01` and `OQ-02` are resolved from repository evidence that this review re-verified. The three judgement calls this review made are recorded in Decisions D1 to D3 and are reversible. No question needs a human answer before approval.

### Pass 2

- Re-read the revised plan end to end. E-01 to E-05 map one-to-one to V-01 to V-05, `Highest E allocated: 05`, and the flowchart shows the new edges. `aw ipd lint --phase author --agent` returned `clean` (exit 0, 0 findings) after the edits.
- `AW-REVIEW: DONE`

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F1 | HIGH | IN-SCOPE | R1 / Correctness | `tools/fixture_codemod.py::_template_to_value_expr` (bare placeholder); `tests/test_partition_set_cohesion.py::test_partition_split_sets_for_backlog` `f"# Backlog Item {idx}\n\n"`; probe `summary=1` -> `AttributeError` | A bare non-`str` placeholder title would be emitted as `summary=idx` and crash `RecordBuilder.backlog`, on the one live titled site. | C:Low;U:Low;S:Low;F:Low;Overall:Low | FIXED | E-01 step 3 emits `str(<expr>)`; E-05 case (j); E-03 expects `summary=str(bkl_tag)`. |
| F2 | MEDIUM | IN-SCOPE | R1 / Equivalence | `tests/record_builder.py::RecordBuilder.prompt` default `initial_text`; probe rendered `# Prompt: Audit cache parity` plus `Prompt body.` | A bullet prompt with an H1 and no `## ` section would gain a changed heading and placeholder body text. | C:Low;U:Low;S:Low;F:Low;Overall:Low | FIXED | E-01 step 4 emits `body=<raw_h1_line>`; E-05 case (e); flowchart branch. |
| F3 | MEDIUM | IN-SCOPE | R2 / Right-sizing | Plan E-02 (two files, about eleven cases, one V-item) | One E-item held the fixture module and the whole core test set. | C:Low;U:Low;S:Low;F:Low;Overall:Low | FIXED | Split into E-02 (fixture) and E-05 (core tests) with V-02 and V-05; dependencies updated. |
| F4 | MEDIUM | IN-SCOPE | R2 / Validation strength | Plan E-02 item 1 "observe the preserved H1 titles"; E-03 `totals["sites"] == 3` | The fixture's own assertions, which make the equivalence proof discriminating, were unnamed, and the site count was not pinned. | C:Low;U:Low;S:Low;F:Low;Overall:Low | FIXED | E-02 names measured exit codes and matches, exactly three literals, and token-free filenames. |
| F5 | LOW | IN-SCOPE | R1 / Stale evidence | `analyze_module` over 784 modules at `4e6ee9406`: 7 backlog or prompt sites, 1 titled | F-04's 23-site census named modules that no longer yield such sites. | C:Low;U:Low;S:Low;F:Low;Overall:Low | FIXED | F-04 rewritten with the re-measure. |
| F6 | LOW | IN-SCOPE | R2 / Executability | `ls tools/__init__.py` -> no such file; `tests/test_dead_status_token_scan.py` `from tools.dead_status_token_scan import` | In-process tests did not say how to import the tool. | C:Low;U:Low;S:Low;F:Low;Overall:Low | FIXED | E-05 names `from tools import fixture_codemod`. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D1 | How should a bare placeholder title become a `str`? | `str(<expr>)`, or `format(<expr>, '<spec>')` with a spec | Refuse as `dynamic-construction`; always emit an f-string | `f"{x}"` equals `str(x)` and `f"{x:spec}"` equals `format(x, spec)`; refusing would leave the live site to hand conversion, the defect being fixed | yes |
| D2 | Split E-02 or keep it whole? | Split into E-02 and E-05 | Keep one E-item | The plan's own right-sizing rule; the two parts have separate evidence | yes |
| D3 | What body does a titled bullet prompt with no `## ` section get? | `body=<raw_h1_line>` | Leave `body` unset | Unset renders a different heading and adds `Prompt body.`, measured by probe | yes |

### Proofreading

Checked the plan against all 12 numbered requirements of `.aw/system/workflows/technical-writing/technical-writing.md`.

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| Front matter | `Highest E allocated: 04` | `05` | F3 |
| Scope | Fixture and core tests as one item | Names E-02 and E-05 | F3 |
| E-01 steps 3 and 4, expected outcome | `setdefault(..., title_vexpr.code)`; body prepend only | `str()` wrapping for bare placeholders; `body=<raw_h1_line>` when no `## ` section | F1, F2 |
| E-02, new E-05, E-03, E-04 | One combined test item; vague fixture assertions | Fixture item with measured outcomes; separate core-test item; corrected dependencies and allowlist format | F3, F4, F6 |
| Findings F-04, F-05 | 23-site census; one baseline | Re-measured census; second baseline | F5 |
| Proposed changes, flowchart | Four steps, linear order, two body branches | Five steps, branching order, three body branches | F2, F3; requirement 12 |
| Validation | V-02 covered both test files | V-02 for the fixture, new V-05 for core tests | F3 |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

## Round 2

This re-review ran non-interactively in an isolated review-sweep lane worktree (`run-20261204T173843Z-3287941`) after `37yov-xey14` was demoted from `approved` to `to-review` (`stale-review` following the `45xew-rij49`/`85zam-nus69` metadata-v2 log-format cutover). The target plan `.aw/records/plans/pending/20261121-fixh1codemod-01-37yov-xey14-map-h1-heading-titles-on-backlog-and-prompt-fixtures-in-fixt.ipd.md` was committed and unmodified, so no pre-review snapshot commit was made. Preflight `aw ipd lint --phase author --agent` returned `clean` (`0` findings).

Static inspection and an isolated temporary-directory probe (zero repository writes) confirmed that `tools/fixture_codemod.py::_plan_site` still drops H1 titles on backlog and prompt fixtures and that both `RecordBuilder.backlog(summary=1)` and `RecordBuilder.prompt(short_description=1)` still raise `AttributeError`. However, under post-cutover log format (`RECORD_FORMAT == "log"`), `RecordBuilder.backlog(..., text_only=True)` emits only the two-key YAML mirror (`id`, `status`), managed banner, and `body` (no `- Summary:` bullet and no H1), and `aw search` enforces metadata schema v2 (`MetadataSchemaError` on legacy bullet files without `meta/<id6>.jsonl`). In addition, `E-04`/`V-04` ran pre-transition lint inside `E-04`, and `E-05`/`V-05` demanded `< 10s` for `tests/test_fixture_codemod.py` whose unmodified baseline now runs in `10.68s`. All five findings (`PR-201` through `PR-205`) were fixed in place and reconciled across the plan and flowchart.

`AW-TIER: standard`
`AW-REVIEW: DONE`

### Step T

1. No: no spec, CLI flag, refusal reason code, or file format changes; `tools/README.md` does not document backlog/prompt H1 handling.
2. No: none of the guard modules is touched; the change is in `tools/fixture_codemod.py` and tests only.
3. Moderately: 5 E-items across one production module, a new fixture module, two test modules, and `tests/slow_allowlist.txt`.
4. Yes: `scope_paths` (inspected via `aw show 37yov-xey14`) lists all five files (`tools/fixture_codemod.py`, `tests/test_fixture_codemod.py`, `tests/test_fixture_codemod_slow.py`, `tests/fixtures/fixture_codemod/backlog_prompt_h1_title.py.txt`, `tests/slow_allowlist.txt`).
5. Low to medium: a wrong rewrite would drop or alter titles/bodies on backlog or prompt fixtures, though the apply-time equivalence proof reverts breaking sites.

Tier: standard.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| E-02, V-02, E-03, V-03 | Fixture drove `cli.main(["search", ...])` over `Path.write_text` legacy and `text_only=True` files (which raises `MetadataSchemaError` on legacy files and misses `bkl001`/`bkl002` in `text_only=True`) | Three `test_*` functions asserting `artifact_meta.read_text` id/status and body/prompt-H1 content (verified by temp-dir probe: 1 `not-equivalent` unpatched -> 0 patched, 3/3 nested tests passing); `E-03` pins emitted `summary=` / `short_description=` / `body=` / `raw_fields=` | PR-201 |
| E-05, V-05 | Asserted rendered `"- Summary: <title>"` and `"- Summary: 1"` on `text_only=True` output; demanded `< 10s` module total and moving an existing subprocess test if exceeded | Asserts `SiteResult.kwargs`/`replacement`, non-raising `text_only=True` evaluation, and disk-mode `RecordBuilder(repo).backlog(...)` `assert_field(..., "summary", ...)` persistence (including `str(idx)` and `format(idx, '02d')`), with each new in-process test under 0.5 s and `0 unlisted slow tests` | PR-201, PR-203 |
| E-04, V-04, Required tests, POST-GATE LIFECYCLE | Ran `aw ipd lint --phase pre-transition` inside `E-04`; omitted `aw ipd begin` for standalone executors | Moved pre-transition lint out of `E-04`/`V-04` to `POST-GATE LIFECYCLE` and added `aw ipd begin 37yov-xey14` for standalone execution | PR-202 |
| Project conventions, E-01 Expected outcome, F-03, F-04, F-05, OQ-01 | Described legacy `- Summary:` bullet and `<!-- aw-prompt: ... | Short-Description: ... -->` comment rendering, 7-site corpus census, and `8.51s` baseline | Updated to log-format `RecordBuilder.backlog` / `RecordBuilder.prompt` behavior, current HEAD 21-site corpus (5 titled backlog sites), and `10.68s` / `5.53s` baselines | PR-203, PR-204 |
| Flowchart, Concern, E-04, Scope check, V-04, Approval and execution gate | Flowchart cited `title_vexpr.code` and included `lint` in `E-04`; prose used legacy `- Scope-Paths:` / `- Status:` / `- Item-Dependencies:` / `- Blocks-Release:` bullet names | Flowchart uses `title_code` and removes `lint` from `E-04`; plan uses post-cutover metadata-log field names (`scope_paths`, `status`, `item_dependencies`, `blocks_release`) | PR-205 |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | - | None remaining. Every post-cutover discrepancy was verified statically and demonstrated in an isolated temp-dir probe; the plan has zero em or en dashes. | - | - | - |

### Step R1

- Checked: `tools/fixture_codemod.py` (`_plan_site`, `_parse_bullet_site`, `_infer_type_from_template`, `_template_to_value_expr`, `_HEADING_TO_RECORD_TYPE`, `_PROMPT_COMMENT_SITE_RE`, `_registry_field_map`, `F01_PATTERN`, `analyze_module`), `tests/record_builder.py` (`RECORD_FORMAT`, `RecordBuilder.backlog`, `RecordBuilder.prompt`, `assert_field`), `agent_workflows/cli.py::_run_search`, `agent_workflows/migrations/chain.py::require_current_schema`, `tests/test_cli_search.py`, `tests/test_fixture_codemod.py`, `tests/test_fixture_codemod_slow.py`, `tests/slow_allowlist.txt`, `tests/test_partition_set_cohesion.py`, `tests/test_readers_attention.py::test_prompts_tree_attention_pin`, `tests/test_dead_status_token_scan.py`, `tools/README.md`, and corpus scan across all `tests/test_*.py` modules.
- Found stale pre-cutover `RecordBuilder` rendering descriptions and stale 7-site corpus census (`PR-204`), plus flowchart label drift (`PR-205`). All fixed and swept.

### Step R2

- Checked: E/V bijection 5/5 (`E-01..E-05` -> `V-01..V-05`), `highest_e_allocated: 05`, acyclic dependencies (`E-01 -> E-02 -> E-03 -> E-04` and `E-01 -> E-05 -> E-04`), `scope_paths` (5 files), `item_dependencies: []`, `from_backlog: 96pah-woy68`, `blocks_release: next`, post-gate lifecycle contract.
- Found broken post-cutover fixture/test assertions (`PR-201`), circular pre-transition lint inside `E-04` and missing `aw ipd begin` (`PR-202`), unsatisfiable `< 10s` module-total bar (`PR-203`), and legacy bullet names for `37yov-xey14`'s own metadata (`PR-205`). All fixed and verified via isolated temp-dir probe and `aw ipd lint --phase review-finalize --agent`.

### Step R3

- Checked: full security/privacy rubric. `title_code` and `body` expressions come from AST-parsed local test literals validated by `ast.parse(replacement, mode="eval")`; `apply_and_prove_module` reverts atomically on mismatch or exception; `E-05` evaluates replacements in isolated namespaces; `E-04` runs `aw sanitize --agent`. No security finding.

### Step R4

- Checked: correctness (`str(...)` / `format(...)` wrapping avoids `AttributeError` on bare non-`str` placeholders in both `RecordBuilder.backlog` and `RecordBuilder.prompt`), architecture/reuse (matches existing `release` and `walkthrough` heading-prepend pattern), anti-regression invariants (`_HEADING_TO_RECORD_TYPE`, `F01_PATTERN`, explicit bullet precedence, comment-dialect prompts), testing/verification (in-process core tests + disk-mode `assert_field` + slow subprocess apply equivalence + nested pytest), KISS/P16 compliance, right-sizing (5 focused E-items, 5 `scope_paths`), and spec/doc sync (`tools/README.md` verified accurate as N/A).

### Step S5

- Checked: `OQ-01` and `OQ-02` remain resolved from repository evidence (with `OQ-01` updated to post-cutover log format and Round 2 temp-dir demonstration). No open question requires human input; every Round 2 decision is reversible and recorded below.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-201 | BLOCKER | IN-SCOPE | R2 Executability / Testing | `tests/record_builder.py:79` (`RECORD_FORMAT = "log"`), `tests/record_builder.py:1185-1255` (`RecordBuilder.backlog`), `agent_workflows/cli.py:19074` (`_run_search`), `agent_workflows/migrations/chain.py:341` (`MetadataSchemaError`) | Under log format, E-02's `cli.main(["search", ...])` over `Path.write_text` legacy files raises `MetadataSchemaError`, `RecordBuilder().backlog(..., summary=..., text_only=True)` emits no `- Summary:` line or H1 (so `aw search` misses `bkl001`/`bkl002`), and E-05's assertions for rendered `"- Summary: <title>"` and `"- Summary: 1"` fail unconditionally. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Rewrote E-02, V-02, E-03, V-03, E-05, and V-05 for log-format behavior (temp-dir probe: 1 `not-equivalent` unpatched -> 0 patched, 3/3 nested tests passing; disk-mode `assert_field` verifies `summary` persistence); strength: very strong. |
| PR-202 | MEDIUM | IN-SCOPE | R2 Lifecycle | Plan `E-04` line 63, `V-04` line 204, `POST-GATE LIFECYCLE` line 226; `aw ipd finalize --help` | `E-04` and `V-04` ran `aw ipd lint --phase pre-transition` inside `E-04` (which refuses while `E-04` and `V-*` are `pending`), and `POST-GATE LIFECYCLE` omitted `aw ipd begin` for standalone executors. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Moved pre-transition lint to `POST-GATE LIFECYCLE` and added `aw ipd begin 37yov-xey14` for standalone execution; strength: very strong. |
| PR-203 | MEDIUM | IN-SCOPE | R2 Executability / R4 Performance | `tests/test_fixture_codemod.py` unmodified baseline measured `11 passed in 10.68s` under `-n 0` (`0 unlisted slow tests`, max `1.47s`) | E-05 and V-05 demanded a module total `< 10s` under `-n 0` (and moving an unrelated existing test if exceeded), which is already exceeded by the unmodified baseline. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced `< 10s` module-total bar with in-process new tests under 0.5 s and `0 unlisted slow tests`, removing the instruction to relocate existing tests; strength: very strong. |
| PR-204 | LOW | IN-SCOPE | R1 References | `tools/fixture_codemod.py::analyze_module` across `tests/test_*.py` (21 backlog/prompt sites, 5 titled backlog sites); `tests/record_builder.py:1185-1521` | `Project conventions`, `E-01` Expected outcome, `F-04`, and `OQ-01` described removed legacy `- Summary:` / `<!-- aw-prompt: ... | Short-Description: ... -->` rendering and a stale 7-site census naming already-converted `test_partition_split_sets_for_backlog`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated rendering descriptions and corpus census to current HEAD while keeping existing repo test-module conversions out of scope; strength: strong. |
| PR-205 | LOW | IN-SCOPE | R2 Executability / Diagrams | Flowchart lines 108, 117-118; `.aw/records/meta/37yov-xey14.jsonl` (`aw show 37yov-xey14`) | Flowchart cited `title_vexpr.code` (disagreeing with E-01's `title_code`) and included `lint` in `E-04`; prose used legacy `- Scope-Paths:` / `- Status:` / `- Item-Dependencies:` / `- Blocks-Release:` bullet names for `37yov-xey14`'s own metadata. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Synchronized flowchart labels and updated plan metadata references to post-cutover log field names; strength: strong. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | How should `backlog_prompt_h1_title.py.txt` and `E-05` test backlog `summary` and prompt H1 preservation in log format? | Keep `E-02`/`E-03` on `artifact_meta.read_text` + prompt H1/body assertions (discriminating unpatched vs patched `--apply`) and verify `summary=` kwargs + disk-mode `RecordBuilder(repo).backlog` `assert_field` persistence in `E-05` | Keep `cli.main(["search", ...])` and `"- Summary:"` checks (rejected: crashes with `MetadataSchemaError` and fails on log-format `text_only=True` output) | `tests/record_builder.py:1185-1521`; temp-dir probe; PR-201 | yes |
| D-2 | What timing bar should `E-05`/`V-05` enforce on `tests/test_fixture_codemod.py`? | Keep new tests in-process under 0.5 s each with `0 unlisted slow tests` | Keep `< 10s` module total and relocate existing `96joc-von20` tests (rejected: unmodified baseline is `10.68s` and relocating unrelated tests is out of scope) | Solo timing run (`11 passed in 10.68s`); PR-203 | yes |
| D-3 | Review tier for Round 2 | standard | simple, complex | Step T answers 3 and 5 | yes |

### Plans reviewed and not reviewed

- ELIGIBLE: .aw/records/plans/pending/20261121-fixh1codemod-01-37yov-xey14-map-h1-heading-titles-on-backlog-and-prompt-fixtures-in-fixt.ipd.md (reviewed; APPROVE WITH REVISIONS APPLIED; PR-201..PR-205 FIXED)
- NOT REVIEWED: (none)
