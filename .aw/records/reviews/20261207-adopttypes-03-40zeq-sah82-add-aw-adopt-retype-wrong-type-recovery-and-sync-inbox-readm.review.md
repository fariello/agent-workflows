---
subject: 40zeq-sah82
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/40zeq-sah82.jsonl; use `aw show 40zeq-sah82`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 40zeq-sah82

## Subject-Path

.aw/records/plans/pending/20261207-adopttypes-03-40zeq-sah82-add-aw-adopt-retype-wrong-type-recovery-and-sync-inbox-readm.ipd.md

## Round 1

Pre-execution plan review conducted 2026-12-08 at `standard` tier against the current repository state. Structural preflight `aw ipd lint --phase author --agent` passed (exit 0, `outcome: clean`, 0 findings). Every cited source module, template, test module, and record (`agent_workflows/artifact_adopt.py`, `agent_workflows/artifact_meta.py`, `agent_workflows/engine.py`, `agent_workflows/cli.py`, `agent_workflows/command_surface.py`, `.aw/inbox/README.md`, `.aw/system/workflows/templates/aw-inbox-README.md`, `CHANGELOG.md`, `pyproject.toml`, `tests/test_install_inbox_lane.py`, `tests/test_artifact_adopt.py`, backlog item `56set-xes12`, and prerequisite child plans `98xuv-how20` and `49hog-res12`) plus live `aw check prompts --agent`, `aw check research --agent`, `aw check meta --agent`, and `aw check all --agent` baseline behavior were verified directly. Four findings (`PR-001`..`PR-004`: 1 BLOCKER, 1 HIGH, 1 MEDIUM, 1 LOW) were identified, all with `Low` overall Remediation Risk, and fixed in place. One reversible decision resolved from repository evidence was recorded in `### Decisions` (`D-1`). Post-revision `aw ipd lint --phase review-finalize --agent`, `aw check meta`, and `aw sanitize --agent` all passed cleanly. Zero blocking open questions remain.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Goal`, `## Findings` `F-02`, `E-02` heading, `## Scope check` | Cited `56set-xes12` under `.aw/records/backlog/open/`, used unexpanded `CLI`, and wrote legacy `Scope-Path` | Cites graduated `56set-xes12` under `.aw/records/backlog/graduated/`, expands `Command-Line Interface (CLI)` on first use, and writes `scope_paths` | Check R1 / Check P (`PR-004`) |
| `E-01` items 2-3, `V-01` | Hardcoded `.aw/records/` with a word-bounded regex, omitted exact `render_provenance_note`/`render_leak_note` leading-newline stripping, and omitted `exclude_path` in `find_already_adopted` and `parse_name`/`parse_clustered` extraction for carried-forward `slug`/`set_id` | Uses resolved `records_root` (excluding `source`, `old_log_path`, and ephemeral `runs/`/`local/`/`untracked/`) with non-alphanumeric boundary matching (`(?<![A-Za-z0-9])<old_id6>(?![A-Za-z0-9])`), specifies exact `render_provenance_note`/`render_leak_note` newline separators, passes `exclude_path=resolved` to `find_already_adopted`, and extracts carried-forward `slug`/`set_id` via `parse_name`/`parse_clustered`/metadata log | Check R1 / R4 (`PR-002`) |
| `E-05` item 1, `V-02`, `V-04`, `V-05` | Passed `-o addopts=""` on targeted pytest runs (disabling `-n auto --dist=worksteal`) | Runs targeted `python3 -m pytest <paths> -v` under default `addopts` | Check R2 / R4 (`PR-003`) |
| `E-05` item 3, `## Required tests / validation`, `V-05` | Demanded `aw check all --agent` exit 0 with zero findings (unsatisfiable on live corpus: exit 1 with 50 pre-existing unrelated warning/info findings) | Verifies `aw check prompts --agent`, `aw check research --agent`, `aw check meta --agent`, and `aw sanitize --agent` exit 0 cleanly, plus `aw check all --agent` reporting `findings_by_severity.error == 0` and zero Set `adopttypes` findings | Check R2 / R4 (`PR-001`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

- Checked: `.aw/records/meta/40zeq-sah82.jsonl` (`plan_role: child`, `order: 3`, `set: adopttypes`, `from_backlog: 56set-xes12`, `blocks_release: 60zop-sep21`, `item_dependencies: executed:49hog-res12`, 8 `scope_paths`), plan file (5 `E-*` items across 3 task groups, 5 `V-*` items).

1. Yes — introduces public CLI flag `--retype` on `aw adopt`, updates `command_surface.py` and `AdoptionPlan`/`AdoptionResult`, and updates user-facing `.aw/inbox/README.md`, its installer template, and `CHANGELOG.md`.
2. Yes — modifies `agent_workflows/artifact_adopt.py`, which guards the inbox-only adoption boundary, runs the leak gate, and performs destructive removal of both an existing tracked record and its metadata log under `--retype`.
3. No — cohesive 5-item plan across 3 task groups covering `--retype`, its CLI/doc sync, and whole-Set verification across 8 directly related paths.
4. Yes — `scope_paths` declares all 8 modified files.
5. Yes — a buggy header stripper, weak citation check, or broken rollback during `--retype` could corrupt or lose a tracked record or leave dangling citations.

AW-TIER: standard

### Step R1

- Checked: `.aw/records/meta/40zeq-sah82.jsonl`, `.aw/records/meta/56set-xes12.jsonl`, `.aw/records/backlog/graduated/20261106-adopttypes-01-56set-xes12-adopt-supports-prompts-not-just-research.backlog.md`, `.aw/inbox/README.md`, `.aw/system/workflows/templates/aw-inbox-README.md` (verified byte-identical at baseline, line 50 `"Day-one support is the research tree."`), `CHANGELOG.md:1-45`, `pyproject.toml:200-228`, `agent_workflows/artifact_adopt.py:729-748,798-811`, `agent_workflows/artifact_meta.py:2542-2551,4763,4925-5030`, `agent_workflows/engine.py:7780,7933`, `tests/test_install_inbox_lane.py:1-120`, plus live `aw check prompts --agent`, `aw check research --agent`, `aw check meta --agent`, and `aw check all --agent`. All symbols resolved; `PR-001`..`PR-004` were caught and fixed.

### Step R2

- Checked: `E-01`..`E-05` and `V-01`..`V-05` 1:1 bijection, `scope_paths` fence, `item_dependencies: executed:49hog-res12`, `aw ipd lint --phase author --agent` (clean) and `--phase review-finalize --agent` (clean), runtime-demonstration reachability of `V-01` (`artifact_adopt.run_adopt` + `check_engine.validate_prompt_content`), evidence feasibility of `E-05`/`V-05` (catching unsatisfiable `aw check all --agent` exit-0 demand `PR-001`), and complete execution contract in `## Approval and execution gate`. Fixed `PR-001`, `PR-003`.

### Step R3

- Checked: full security and privacy rubric on `--retype`. Non-retype `aw adopt` retains strict inbox-only containment (`OQ-01`); `--retype` restricts input strictly to supported records trees (`research` and `prompts`, excluding `README.md`, `local/`, `untracked/`), fails closed on any external citation to `old_id6` across `records_root`, re-runs `scan_drop_for_leaks` and colliding bullet `- Id:` checks, mints a fresh `new_id6`, orders destructive deletion of `source` and `old_log_path` strictly last with full rollback on failure, and enforces zero em/en dashes across user-facing prose (`.aw/inbox/README.md`, template, `CHANGELOG.md`).

### Step R4

- Checked: engineering rubric (A correctness, exact verbatim header stripping, non-alphanumeric boundary citation scan for `id6` and `id10`, destructive-step-last cleanup + cache eviction via `_load_sources`/`_delete_artifact_projection`, C reuse of `prompts.plan_new`, `research_cmd.plan_new`, `artifact_meta.create(..., verbatim=True)`, and `engine.collect_scaffold_members` template parity, D anti-regression keeping non-retype inbox containment intact, E concrete behavioral tests and xdist-enabled pytest runs, F KISS single-flag recovery, right-sizing across 5 focused E-items, and truthful `## Spec / documentation sync`). Fixed `PR-001`, `PR-002`, `PR-003`.

### Step S5

- Checked: `## Open questions` (`None`), all four findings (`PR-001`..`PR-004`, all `FIXED`, `Low` overall Remediation Risk), and all `Deferred / out of scope` entries (carrying `- Carrier: 98xuv-how20`, `- Carrier: 49hog-res12`, and `- Carrier-Declined:`). Recorded reversible decision `D-1` in `### Decisions`. Zero blocking open questions or unescalated findings remain.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | BLOCKER | IN-SCOPE | R2 Executability / R4 Testing (Evidence Feasibility) | live `aw check all --agent` (`exit: 1`, `findings: 50`, `error: 0`, `warning: 1`, `info: 49`), live `aw check prompts --agent` (`exit: 0`, `error: 0`, `warning: 0`), live `aw check research --agent` (`exit: 0`, `error: 0`, `warning: 0`), live `aw check meta --agent` (`exit: 0`, `total: 0`), plan `E-05` item 3 (`L79`), `## Required tests / validation` (`L145`), `V-05` (`L180`) | `E-05` item 3 and `V-05` demanded `aw check all --agent` exit `0` with `zero findings`, which is unsatisfiable on the live repository corpus because `aw check all --agent` exits `1` with 50 pre-existing unrelated warning/info findings (`check.system-layout-missing`, `check.spec-criteria-uncovered`, `check.source-test-citation-dangling`, `check.ipd-carrier-finished-unverified`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-05` item 3, `## Required tests / validation`, and `V-05` to verify `aw check prompts --agent` (`exit 0`, `error: 0`, `warning: 0`), `aw check research --agent` (`exit 0`, `error: 0`, `warning: 0`), `aw check meta --agent` (`exit 0`, `total: 0`), `aw sanitize --agent` (`exit 0`, `findings: 0`), and `aw check all --agent` with `findings_by_severity.error == 0` and zero findings touching Set `adopttypes` files (recommendation strength: very strong). |
| PR-002 | HIGH | IN-SCOPE | R1 References / R4 Correctness & Data Integrity | `agent_workflows/artifact_adopt.py:729-748,798-811` (`render_leak_note`, `render_provenance_note`), `agent_workflows/artifact_meta.py:2542-2551` (`render_in_file_mirror`), plan `E-01` items 2-3 (`L26,L28,L30`), `V-01` (`L160`) | Three precision gaps in `--retype`: (1) `render_provenance_note` and `render_leak_note` each emit a leading `\n` before their HTML comment and a trailing `\n`, which `E-01` item 2 bullet 5(a) did not specify stripping (risking a stray leading newline breaking verbatim body equality); (2) `E-01` item 2 bullet 4 hardcoded `.aw/records/` instead of resolved `records_root`, used a bare word-bounded regex (`\b` splits on `-` in `id10`), and did not exclude ephemeral `runs/`/`local/`/`untracked/`; (3) `E-01` item 3 did not specify passing `exclude_path=resolved` to `find_already_adopted` or extracting carried-forward `slug`/`set_id` via `parse_name`/`parse_clustered`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01` items 2-3 and `V-01` to strip the exact `render_provenance_note`/`render_leak_note` separator newlines, scan resolved `records_root` (excluding `source`, `old_log_path`, and `runs/`/`local/`/`untracked/`) with `(?<![A-Za-z0-9])<old_id6>(?![A-Za-z0-9])`, pass `exclude_path=resolved` to `find_already_adopted`, and extract carried-forward `slug`/`set_id` via `parse_name`/`parse_clustered`/metadata log (recommendation strength: very strong). |
| PR-003 | MEDIUM | IN-SCOPE | R2 Executability / R4 Testing | `pyproject.toml:200-228` (`[tool.pytest.ini_options]`, `addopts`), plan `E-05` (`L77`), `V-02` (`L165`), `V-04` (`L175`), `V-05` (`L180`) | Targeted pytest commands passed `-o addopts=""`, disabling `-n auto --dist=worksteal` against repository policy (`pyproject.toml:215-227`); explicit test file paths already run every non-slow test they name under default `addopts`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Removed `-o addopts=""` from `E-05` and `V-02`/`V-04`/`V-05` so targeted runs use `python3 -m pytest <paths> -v` under default `addopts` (recommendation strength: strong). |
| PR-004 | LOW | IN-SCOPE | R1 References / Check P | `.aw/records/meta/56set-xes12.jsonl` (seq 3-4), `.aw/records/backlog/graduated/20261106-adopttypes-01-56set-xes12-adopt-supports-prompts-not-just-research.backlog.md:1-4`, plan `## Goal` (`L12`), `E-02` (`L40`), `## Findings` `F-02` (`L96`), `## Scope check` (`L137`) | `## Goal` and `F-02` cited `.aw/records/backlog/open/20261106-adopttypes-01-56set-xes12-adopt-supports-prompts-not-just-research.backlog.md` (already `graduated/`); `E-02` used unexpanded `CLI`; `## Scope check` used legacy `Scope-Path` wording instead of `scope_paths`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Goal` and `F-02` to cite graduated `56set-xes12` under `.aw/records/backlog/graduated/`, expanded `Command-Line Interface (CLI)` in `E-02`, and normalized `scope_paths` in `## Scope check` (recommendation strength: very strong). |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | How should `E-05`/`V-05` express the repository check bar given that `aw check all --agent` exits `1` on baseline with 50 pre-existing unrelated warning/info findings? | Require `exit 0` clean/conforming results on `aw check prompts --agent`, `aw check research --agent`, `aw check meta --agent`, and `aw sanitize --agent`, plus `findings_by_severity.error == 0` and zero findings referencing Set `adopttypes` files on `aw check all --agent`. | Keep the literal `aw check all --agent` exit-0 / zero-findings bar (unsatisfiable at execution time without fixing 50 unrelated out-of-scope corpus findings). | Live measurement of `aw check all --agent`, `aw check prompts --agent`, `aw check research --agent`, `aw check meta --agent`, and `aw sanitize --agent` on the clean baseline tree. | yes |
