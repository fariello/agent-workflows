---
subject: 98xuv-how20
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/98xuv-how20.jsonl; use `aw show 98xuv-how20`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 98xuv-how20

## Subject-Path

.aw/records/plans/pending/20261207-adopttypes-01-98xuv-how20-extract-prompts-plan-new-planner-and-verbatim-write-seam-for.ipd.md

## Round 1

Pre-execution plan review conducted 2026-12-08 at `standard` tier against the current repository state. Structural preflight `aw ipd lint --phase author --agent` passed (exit 0, `outcome: clean`, 0 findings). Every cited source module, test module, and record (`agent_workflows/prompts.py`, `agent_workflows/artifact_core.py`, `agent_workflows/artifact_meta.py`, `agent_workflows/artifact_naming.py`, `agent_workflows/research_cmd.py`, `agent_workflows/lifecycle_dirs.py`, `agent_workflows/check_engine.py`, `pyproject.toml`, `.aw/config/project.json`, `tests/test_prompts_new.py`, `tests/test_precommit_verbatim_exclusions.py`, `tests/test_artifact_meta_write.py`, backlog item `56set-xes12`, and sibling child plan `49hog-res12`) was verified directly from repository files. Five findings (`PR-001`..`PR-005`: 1 BLOCKER, 1 HIGH, 1 MEDIUM, 2 LOW) were identified, all with `Low` overall Remediation Risk, and fixed in place. One reversible design decision resolved from repository evidence was recorded in `### Decisions` (`D-1`). Post-revision `aw ipd lint --phase review-finalize --agent`, `aw check meta`, and `aw sanitize --agent` all passed cleanly. Zero blocking open questions remain.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Goal` | Cited backlog item `56set-xes12` under `.aw/records/backlog/open/` | Cites graduated backlog item `56set-xes12` under `.aw/records/backlog/graduated/` | Check R1 / Check P (`PR-005`) |
| `E-01` item 2, `V-01` | Forwarded `verbatim` only to `_core.atomic_write` in `artifact_meta.create` | Also records `"verbatim": True` in `journal_data` when `verbatim` is `True` and forwards `verbatim=bool(j_data.get("verbatim", False))` in `artifact_meta.repair` | Check R1 / R4 (`PR-002`) |
| `E-02` item 3 bullets 7-8, `E-04` item 1, `V-02`, `V-04` | Used `core.mint_id6` (legacy 6-char only) when `allocated_id` is `None` and did not exclude `bool` for `order` | Uses `core.allocate_artifact_id(..., hold_lock=False)` (honoring `id10` issuance mode and catching `ArtifactIdAllocationError`), rejects `bool` for `order`, and tests both in `E-04` | Check R1 / R4 (`PR-001`, `PR-004`) |
| `E-03` item 1, `V-03` | Used unexpanded `CLI` and omitted pre-lock validation of `--status` and calendar `--date` | Expands `Command-Line Interface (CLI)` on first use and includes pre-lock validation of `--status` and calendar `--date` | Check P / R2 (`PR-004`) |
| `E-05` item 1, `V-01`, `V-03`, `V-04`, `V-05` | Passed `-o addopts=""` on targeted `pytest` runs (disabling `-n auto --dist=worksteal`) | Runs targeted `python3 -m pytest <paths> -v` under default `addopts` | Check R2 / R4 (`PR-003`) |
| `## Scope check` | Used legacy `Scope-Path` phrasing | Uses `scope_paths` | Check P (`PR-005`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

- Checked: `.aw/records/meta/98xuv-how20.jsonl` (`plan_role: child`, `order: 1`, `set: adopttypes`, `from_backlog: 56set-xes12`, `blocks_release: 60zop-sep21`, `item_dependencies: none`, 4 `scope_paths`), plan file (5 `E-*` items across 3 task groups, 5 `V-*` items).

1. Yes — introduces the `prompts.plan_new` / `PlannedPrompt` interface relied on by sibling plan `49hog-res12` (Order 02), adds a keyword-only `verbatim: bool = False` contract to core writers `artifact_core.atomic_write` and `artifact_meta.create`, and routes non-pending prompt statuses to `root / status`.
2. No — modifies no leak-sanitizer, commit-helper, worktree-isolation, merge-lock, or sandbox guard code.
3. No — cohesive 5-item plan across 3 task groups touching 3 related production modules and 1 test file.
4. Yes — `scope_paths` declares all 4 files (`agent_workflows/prompts.py`, `agent_workflows/artifact_core.py`, `agent_workflows/artifact_meta.py`, `tests/test_prompts_new.py`).
5. Yes — a defect in `artifact_core.atomic_write`, `artifact_meta.create`/`repair`, or `prompts.plan_new` ID allocation affects every artifact write or breaks `id10` issuance across adopted prompts.

AW-TIER: standard

### Step R1

- Checked: `.aw/records/meta/98xuv-how20.jsonl`, `.aw/records/meta/56set-xes12.jsonl`, `.aw/records/backlog/graduated/20261106-adopttypes-01-56set-xes12-adopt-supports-prompts-not-just-research.backlog.md`, `.aw/config/project.json:44-46`, `pyproject.toml:200-228`, `agent_workflows/prompts.py` (`PROMPT_KINDS`, `DEFAULT_STATUS`, `PENDING_BUCKET`, `_existing_names`, `next_order_for_set`, `_existing_id6s`, `_resolve_set_id`, `build_prompt_name`, `_today_iso`, `run_new`), `agent_workflows/artifact_core.py` (`mint_id6`, `allocate_artifact_id`, `allocate_and_create`, `kebab_slug`, `_VERBATIM_PRESERVED_SEGMENTS`, `normalize_artifact_markdown`, `atomic_write`), `agent_workflows/artifact_meta.py` (`render_in_file_mirror`, `create`, `repair`), `agent_workflows/artifact_naming.py` (`build_clustered_name`, `parse_clustered`, `_CLUSTERED_RE`), `agent_workflows/research_cmd.py` (`_mint_research_id6`, `plan_new`), `agent_workflows/lifecycle_dirs.py` (`LIFECYCLE_SUBDIRS`), `agent_workflows/check_engine.py` (`validate_prompt_content`), `tests/test_prompts_new.py`, `tests/test_precommit_verbatim_exclusions.py`, `tests/test_artifact_meta_write.py`, and sibling plan `49hog-res12` (`E-02` item 4). All symbols resolved; `PR-001`, `PR-002`, `PR-003`, `PR-004`, and `PR-005` were caught and fixed.

### Step R2

- Checked: `E-01`..`E-05` and `V-01`..`V-05` 1:1 bijection, `scope_paths` fence, `item_dependencies: none`, `aw ipd lint --phase author --agent` (clean) and `--phase review-finalize --agent` (clean), interface alignment with Order 02 `49hog-res12`, no hardcoded mutable-tree counts, and complete execution contract in `## Approval and execution gate` (human approval, resolved open questions, scope fence with `--scope-reason`/`--scope-ack`, honesty rule, path-scoped `aw commit` and never-push, conditional worker-lane vs standalone `aw ipd finalize`). Fixed `PR-003`, `PR-004`.

### Step R3

- Checked: full security and privacy rubric across `artifact_core.atomic_write`, `artifact_meta.create`/`repair`, and `prompts.plan_new`/`run_new`. `verbatim=True` is strictly opt-in (`default=False`), preserves `_VERBATIM_PRESERVED_SEGMENTS` and `.pre-commit-config.yaml` parity (`test_precommit_verbatim_exclusions.py`), and `prompts.plan_new` validates `summary` via `attention_contract.refuse_unsafe_descriptive(..., bound_length=True)` and blocks `'-->'` and `'|'` against HTML-comment breakout. `plan_new` performs zero writes and creates no lock files (`hold_lock=False`).

### Step R4

- Checked: engineering rubric (A correctness/atomicity/crash recovery via `journal_data` and `repair`, C reuse of `build_prompt_name`, `_resolve_set_id`, `LIFECYCLE_SUBDIRS["prompts"]`, and `allocate_artifact_id`, D anti-regression preserving `aw prompts new` CLI contract and `id10` issuance mode, E concrete behavioral tests with zero P16 source inspection and xdist-enabled pytest invocations, F KISS opt-in keyword parameter, right-sizing across 5 focused E-items, and truthful `## Spec / documentation sync`). Fixed `PR-001`, `PR-002`, `PR-003`, `PR-004`.

### Step S5

- Checked: `## Open questions` (`None`), all five findings (`PR-001`..`PR-005`, all `FIXED`, `Low` overall Remediation Risk), and all `Deferred / out of scope` items (carrying `- Carrier: 49hog-res12`, `- Carrier: 40zeq-sah82`, and `- Carrier-Declined:`). Recorded reversible decision `D-1` in `### Decisions`. Zero blocking open questions or unescalated findings remain.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | BLOCKER | IN-SCOPE | R1 References / R4 Correctness & Anti-Regression | `agent_workflows/artifact_core.py:336-355` (`mint_id6`), `agent_workflows/artifact_core.py:530-564` (`allocate_artifact_id`), `agent_workflows/research_cmd.py:58-69,314-317` (`_mint_research_id6`, `plan_new`), `.aw/config/project.json:44-46` (`issuance_mode: "id10"`), plan `E-02` (`L40`), `E-04` (`L57-63`) | `E-02` item 3 bullet 8 instructed `prompts.plan_new` to mint IDs via `core.mint_id6(...)` when `allocated_id` is `None`. `core.mint_id6` unconditionally calls `generate_id6` and ignores the repository's configured `artifact_ids.issuance_mode` (`"id10"` per spec `76yeh-wib20` R3), causing every prompt adopted through `prompts.plan_new` (including Order 02 `49hog-res12`) to emit a legacy 6-character ID instead of an `id10`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02` item 3 bullet 8, `V-02`, `E-04` item 1, and `V-04` to allocate IDs via `core.allocate_artifact_id(repo_root, existing=collision_pool \| {resolved_set}, hold_lock=False)` (catching `core.ArtifactIdAllocationError` and returning `(None, str(exc))`, matching `research_cmd._mint_research_id6`) and added a behavioral test verifying `id10` issuance mode (recommendation strength: very strong). |
| PR-002 | HIGH | IN-SCOPE | R1 References / R4 Correctness & Data Integrity | `agent_workflows/artifact_meta.py:9854-9890` (`create`), `agent_workflows/artifact_meta.py:9911-9926` (`repair`), plan `E-01` item 2 (`L22`), `V-01` (`L147`) | `E-01` item 2 forwarded `verbatim` to `_core.atomic_write` inside `artifact_meta.create`, but did not persist `verbatim` into `journal_data` or forward it in `artifact_meta.repair` (`L9924`), so crash recovery of an interrupted `verbatim=True` create would silently normalize the written file. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01` item 2 and `V-01` to store `"verbatim": True` in `journal_data` when `verbatim` is `True` (keeping `journal_data` unchanged for default `verbatim=False`) and forward `verbatim=bool(j_data.get("verbatim", False))` to `_core.atomic_write` in `artifact_meta.repair` (recommendation strength: strong). |
| PR-003 | MEDIUM | IN-SCOPE | R2 Executability / R4 Testing | `pyproject.toml:200-228` (`[tool.pytest.ini_options]`, `addopts`), plan `E-05` (`L70`), `V-01` (`L147`), `V-03` (`L157`), `V-04` (`L162`), `V-05` (`L167`) | Targeted test commands passed `-o addopts=""`, which strips `-n auto --dist=worksteal` and disables xdist parallelism against repository test policy (`pyproject.toml:215-227`); explicit test file paths already run every non-slow test they name under default `addopts`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Removed `-o addopts=""` from `E-05` and `V-01`/`V-03`/`V-04`/`V-05` so targeted runs use `python3 -m pytest <paths> -v` under default `addopts` (recommendation strength: strong). |
| PR-004 | LOW | IN-SCOPE | R2 Executability / R4 Correctness / Check P | `agent_workflows/prompts.py:309-355` (`run_new`), `agent_workflows/artifact_core.py:549`, plan `E-02` (`L39`), `E-03` (`L46-47`), `E-04` (`L61`), `V-02` (`L152`), `V-03` (`L157`), `V-04` (`L162`) | `E-02` item 3 bullet 7 required an integer `order` without excluding Python `bool` (`isinstance(True, int)` is `True`), and `E-03` item 1 omitted pre-lock validation of `--status` (against `LIFECYCLE_SUBDIRS["prompts"]`) and calendar `--date` (`datetime.date.fromisoformat`) as well as expanding `CLI` on first use. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02`, `E-03`, `E-04`, and `V-02`..`V-04` to reject `bool` for `order`, validate `--status` and calendar `--date` before acquiring the allocation lock in `run_new`, and expand `Command-Line Interface (CLI)` on first use (recommendation strength: strong). |
| PR-005 | LOW | IN-SCOPE | R1 References / Check P | `.aw/records/meta/56set-xes12.jsonl` (seq 3-4), `.aw/records/backlog/graduated/20261106-adopttypes-01-56set-xes12-adopt-supports-prompts-not-just-research.backlog.md:1-4`, plan `## Goal` (`L12`), `## Scope check` (`L125`) | `## Goal` cited `.aw/records/backlog/open/20261106-adopttypes-01-56set-xes12-adopt-supports-prompts-not-just-research.backlog.md`, whereas `56set-xes12` already graduated to `.aw/records/backlog/graduated/`; `## Scope check` used legacy `Scope-Path` wording instead of `scope_paths`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Goal` to cite graduated backlog item `56set-xes12` at its `.aw/records/backlog/graduated/` path and normalized `scope_paths` in `## Scope check` (recommendation strength: very strong). |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | When `prompts.plan_new` is called with `allocated_id=None`, should it pass `hold_lock=False` to `core.allocate_artifact_id` (matching `research_cmd._mint_research_id6`) or acquire `artifact_allocation_lock`? | Pass `hold_lock=False` so `prompts.plan_new` remains pure and lock-free during dry-run previews and never deadlocks non-reentrant `platform_lock` when called from an outer lock-holding caller. | Pass `hold_lock=True` (writes a lock file during dry-run planning, violating `plan_new`'s zero-filesystem-write contract, and risks deadlocking any caller holding `artifact_allocation_lock`). | `agent_workflows/research_cmd.py:58-69` (`_mint_research_id6`) and `agent_workflows/artifact_core.py:377-379,543-547` (`artifact_allocation_lock`, `allocate_artifact_id`). | yes |
