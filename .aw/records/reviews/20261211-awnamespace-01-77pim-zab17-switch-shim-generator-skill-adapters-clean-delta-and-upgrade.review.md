---
subject: 77pim-zab17
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/77pim-zab17.jsonl; use `aw show 77pim-zab17`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 77pim-zab17

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal` | Unexpanded `IPD` acronym and one 52-word multi-clause sentence omitting `migration_compact.py` and ownership-manifest pruning | Expanded `Implementation Plan Document (IPD)`, split into concise active sentences, and included compact-migration lookup and ownership-manifest pruning | Technical writing reqs 1, 2, 8; scope parity (`PR-001`, `PR-004`, `PR-007`) |
| `E-01`, `V-01`, `E-05`, `V-05`, `## Project conventions discovered`, `## Findings`, `## Proposed changes`, Mermaid flowchart | Hardcoded live counts (`26`/`54`), ambiguous `shim_command_name` prefix wording, empty-dir cleanup only on `unlink` without containment bounds, no ownership-manifest key cleanup on prune, and no modified-bare-shim preservation test | Re-derived counts from `engine.parse_manifest` (keeping 26/54 as authoring context), specified idempotent `shim_command_name` and `shim_body` normalization, added containment-guarded post-`git rm`/post-`unlink` skill subdir cleanup and non-declined manifest key removal, and added a user-modified legacy bare-shim preservation case | Re-derivation convention, upgrade safety, and test coverage (`PR-004`, `PR-005`, `PR-006`) |
| `E-02`, `V-02`, `## Findings`, `## Proposed changes`, Mermaid `erDiagram` | Omitted `agent_workflows/migration_compact.py::CompactProjection.shim_for`, merged OpenCode's 4-shim and Claude's 3-shim `clean_delta` lists into one ambiguous 4-item phrase, and hardcoded `64 skill packages` | Added `agent_workflows/migration_compact.py` (`CompactProjection.shim_for` using `engine.shim_command_name`), listed the exact 4 OpenCode and 3 Claude `clean_delta` paths, re-derived skill count from `engine.parse_manifest`, and updated `erDiagram` | Prevent `tests/test_migration_compact_shims.py` breakage and `clean_delta` manifest count drift (`PR-001`, `PR-005`, `PR-006`, `PR-007`) |
| `E-03`, `V-03`, `E-04`, `V-04`, `## Required tests / validation`, `## Spec / documentation sync` | Updated only `/commands`, top-paragraph `/askme`/`/aw askme`, and `/whatnext` in `engine.py::agents_pointer_prose`; omitted `tests/test_first_review_reconcile_gate.py`; did not state preservation of legacy `via /askme:` record format in `askme.md`; mentioned refreshing a nonexistent `askme.md` entry in `.aw/system/managed-sections.json` | Updated all live bare slash commands in `agents_pointer_prose` (`/aw-askme` in both sections, `/aw-whatnext`, `/aw-plan-review`, `/aw-spec-review`, `/aw-setup-repo`), added `tests/test_first_review_reconcile_gate.py` to `scope_paths`, `E-04`, `V-04`, and `## Required tests / validation`, explicitly preserved `via /askme:` in `askme.md#Record project decisions`, and removed the nonexistent `managed-sections.json` `askme.md` note | Complete D178 `AGENTS.md` migration and keep `tests/test_first_review_reconcile_gate.py` and `tests/test_askme_command_delivery.py` green (`PR-002`, `PR-006`) |
| `## Approval and execution gate` | Unconditionally instructed executor to run `aw ipd finalize 77pim-zab17 ... --apply`, omitted `migration_compact.py` in cohesion rationale, and packed cohesion rationale into one 56-word sentence | Rewrote item 5 with conditional runner (`AW_EXECUTION_ROLE=worker`) vs standalone finalize ownership, updated cohesion rationale to name `migration_compact.py` and 19 test modules in two clear sentences, and explicitly noted `--scope-reason`/`--scope-ack` | Satisfy R2 / S7 execution-contract rules and technical writing req 2 (`PR-003`, `PR-007`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguities remain. | None | None | very strong |

### Step T

1. Public interface, spec, contract, or workflow instructions: **Yes** - changes generated slash-command shim filenames to `/aw-<verb>`, removes the unreleased `/aw` dispatcher (`aw.md` and `.agents/skills/aw/`), changes `clean_delta` default adapter paths, updates `migration_compact` shim lookup, updates `AGENTS.md` managed pointer prose, and provides the generator contract consumed by Orders 02 (`99yeq-guw46`) and 03 (`33neb-cev11`) in Set `awnamespace`.
2. Private data, commits, worktree isolation, merges to main, or sandbox guards: **No** - does not touch leak-sanitizer, commit lock, lane containment, egress policy, or sandbox profile modules (`prune_stale` file deletion safety is audited under full R3).
3. Large or cross-cutting scope: **Yes** - five execution items across two task groups touching five core Python modules, one workflow body, `AGENTS.md`, `.aw/system/managed-sections.json`, and 19 test modules (`Size assessment: exception`).
4. Declared `scope_paths`: **Yes** - `.aw/records/meta/77pim-zab17.jsonl` declared 25 paths; review added `agent_workflows/migration_compact.py` and `tests/test_first_review_reconcile_gate.py` via `aw ipd scope add` (27 paths total).
5. Risk of data loss, breaking existing behavior, or hard-to-undo errors: **Yes** - a defect in `prune_stale` or `is_stale_shim_customized` could delete user-modified shims or leave empty skill directories/stale manifest records on upgrade, and breaking `CompactProjection.shim_for` or `AGENTS.md` self-consistency breaks the core test gate and downstream Set plans.

Assigned tier: `complex`.

### Step R1

- Checked: `DECISIONS.md` D178, backlog `50gov-zib19`, `.aw/system/workflows/index.md` live manifest census (64 rows: 26 non-catalog, 31 `assess-*`, 7 `advise-*`), `agent_workflows/engine.py` (`shim_body`, `aw_dispatcher_shim`, `validate_shim_grammar`, `is_concern_catalog_row`, `generate_shim_members`, `agents_pointer_prose`, `collect_target_framework_files`, `prune_stale`, `is_stale_shim_customized`, `in_framework_namespace`, `_install_into_repo_impl`), `agent_workflows/host_adapters.py` (`_render_trigger_description`, `build_skill_package`, `build_aw_router_skill_package`, `validate_skill_package`, `generate_adapter_bundle`, `DEFAULT_SKILL_MAIN_BUDGET_BYTES`), `agent_workflows/clean_delta.py` (`build_default_adapter_manifest`), `agent_workflows/migration_compact.py` (`CompactProjection.shim_for`, `old_invocation_still_works`), `agent_workflows/reporting_contract.py`, `agent_workflows/manifest.py`, `tools/regen_agents_block.py`, `.aw/system/workflows/askme/askme.md`, `.aw/system/managed-sections.json`, and all 19 affected test modules plus callers across `agent_workflows/`, `tools/`, and `tests/`.
- Verified `agent_workflows/migration_compact.py::CompactProjection.shim_for:452-456` hardcodes `"/{0}.md".format(command)`, which breaks `tests/test_migration_compact_shims.py` once `generate_shim_members` emits `aw-<verb>.md` (`PR-001`).
- Verified `agent_workflows/engine.py::agents_pointer_prose:1789-1790,1805,1840,1871` carries four additional bare slash-command references (`/plan-review` x2, `/spec-review`, `/setup-repo`, `/askme`) pinned by `tests/test_first_review_reconcile_gate.py:242-243` (`PR-002`).
- Verified `agent_workflows/clean_delta.py::build_default_adapter_manifest:283-308` defines 4 OpenCode paths and 3 Claude paths (not 4 Claude paths), `.aw/system/managed-sections.json` contains no `.aw/system/workflows/askme/askme.md` key, and `tests/test_askme_command_delivery.py:486-488` pins the legacy `via /askme:` record format in `askme.md:279` (`PR-006`).
- Verified all 64 skill packages remain well below `DEFAULT_SKILL_MAIN_BUDGET_BYTES = 8192` after adding `/aw-<verb>` to non-catalog triggers (max 1707 bytes for `verify-execution`), and `is_stale_shim_customized` returns `False` on all 52 current `aw` and `legacy` layout shims including `aw.md`, `askme.md`, `plain.md`, and deprecated bare shims.

### Step R2

- Checked: `aw ipd lint --phase author --agent` (exit 0, conforming; info `IPD-Z603`), `aw ipd lint --phase review-finalize --agent` after revisions (exit 0, conforming; info `IPD-Z603`), E/V 1:1 bijection (`E-01`..`E-05` to `V-01`..`V-05`), `scope_paths` parity (27 declared paths match every modified source/config/doc/test file 1:1), `item_dependencies: none`, runtime-demonstration reachability of all `V-01`..`V-05` demands, re-derivation convention (`PR-005`), and execution contract (`PR-003`).
- Fixed unconditional `aw ipd finalize` instruction in Execution contract item 5 to state conditional runner (`AW_EXECUTION_ROLE=worker`) vs standalone ownership (`PR-003`).
- Replaced hardcoded live manifest counts (`26`/`54`/`64`) in `E-01`/`V-01`, `E-02`/`V-02`, and `E-05` bars with re-derived expressions over `engine.parse_manifest` (`PR-005`).
- Verified zero disguised human preconditions (`IPD-Q502`); all policy decisions are settled by `DECISIONS.md` D178.

### Step R3

- Checked: `agent_workflows/engine.py::prune_stale:3283-3371`, `in_framework_namespace:2527-2542`, `is_stale_shim_customized:4903-5015`, `_system_member_destination:2683-2725`.
- Identity/authorization and secrets: not applicable to local generator/installer; no secrets, network calls, or privilege bypasses introduced.
- File-deletion safety: preserved `in_framework_namespace` guard, backup-before-delete behavior, and customization check before pruning stale shims. Hardened `E-01` item 6 to require resolved path containment strictly below `repo_root / resolve_skills_dir(target_layout)` during empty-directory `rmdir` cleanup so symlinks or traversal cannot escape `skills_dir` or delete `skills_dir` itself, and expanded `E-05` to verify preservation of a genuinely user-modified legacy bare shim (`PR-004`).

### Step R4

- Checked: Engineering rubric A (correctness/atomicity/idempotence), C (canonical mechanism reuse, no duplicate paths), D (anti-regression and domain invariants), E (testing/verification), F (KISS, guiding principles P1-P16), right-sizing/conceptual density per E-item, and spec/doc sync truthfulness.
- Identified and fixed missing `agent_workflows/migration_compact.py` update (`PR-001`), missing `agents_pointer_prose` slash-command updates and `tests/test_first_review_reconcile_gate.py` (`PR-002`), `prune_stale` empty-dir cleanup across `git rm` + `unlink` and stale manifest key removal (`PR-004`), and `clean_delta` / `shim_command_name` / `askme.md` specification precision (`PR-006`).
- Verified each E-item (`E-01`..`E-05`) is focused on one cohesive concern and executable in one pass without P16 code-pinning checks.

### Step R5

- Checked: All eight reviewer personas from `.aw/system/workflows/release-review/00-run-protocol.md#Review mindset: the eight reviewer personas`:
  - QA/QC: surfaced `CompactProjection.shim_for` breakage (`PR-001`), residual bare slash commands in `AGENTS.md` (`PR-002`), and stale manifest key accumulation after upgrade (`PR-004`).
  - Testing/regression: surfaced missing `tests/test_first_review_reconcile_gate.py` (`PR-002`), hardcoded live manifest count bars (`PR-005`), and missing user-modified legacy bare-shim upgrade test case (`PR-004`).
  - UI/UX: verified consistent `/aw-<verb>` naming across shims, skill triggers, `AGENTS.md`, and `askme.md`, with warning preserved for user-modified shims.
  - Architect: verified single-source-of-truth reuse of `engine.shim_command_name` across `engine.py`, `migration_compact.py`, and downstream Order 02 (`99yeq-guw46`).
  - Software engineer: hardened `shim_command_name` idempotency, `shim_body` prefix normalization, exact `clean_delta` path lists, and containment-guarded `rmdir` cleanup (`PR-004`, `PR-006`).
  - Power user: confirmed clean idempotent re-runs and zero false customization warnings when upgrading unmodified pre-2.0.0 shims.
  - Novice: confirmed `IPD` expanded on first use, clear `## Goal`, and consistent `ownership manifest` terminology matching diagrams (`PR-007`).
  - Stakeholder: confirmed full fidelity to `DECISIONS.md` D178 and backlog `50gov-zib19` without breaking `main` between Set orders.

### Step R6

- Checked: Plan size (`5` E-items across `2` task groups, `27` declared `scope_paths`, `Size assessment: exception`) and atomic cohesion across generator, compact-migration lookup, `AGENTS.md` pointer self-consistency, and the 19 test modules.
- Split-Recommended: no
- Rationale: `77pim-zab17` is already Order 01 of a 3-child Set (`awnamespace`) partitioned along clean atomic boundaries. Splitting the generator changes in `engine.py`, `host_adapters.py`, `clean_delta.py`, and `migration_compact.py` from the 19 test modules or from `AGENTS.md` regeneration would leave `main` red between plans.

### Step R7

- Checked: Set `awnamespace` orchestrator `21yuf-zam62` (Order 00) and sibling children `99yeq-guw46` (Order 02, `depends: executed:77pim-zab17`) and `33neb-cev11` (Order 03, `depends: executed:99yeq-guw46`).
- Verified interface alignment: Order 02 `E-01` references `engine.shim_command_name` defined by Order 01 `E-01`, and Order 02 `E-04` consumes `engine.generate_shim_members` and `host_adapters.generate_adapter_bundle` from Order 01.
- Verified scope partitions: zero overlap with Orders 02/03 on `engine.py`, `host_adapters.py`, `clean_delta.py`, `migration_compact.py`, `reporting_contract.py`, `AGENTS.md`, or any of Order 01's 19 test modules. Sequential edits to `.aw/system/managed-sections.json` and `.aw/system/workflows/askme/askme.md` are serialized by `executed:` dependencies.
- Cross-plan observation (outside this single-plan review scope): orchestrator `21yuf-zam62` E-01 summary does not yet mention `migration_compact.py`, and sibling plans `99yeq-guw46` and `33neb-cev11` carry similar unconditional `aw ipd finalize` gate lines; those siblings are `to-review` and will be updated in their own `/plan-review` passes.

### Step S5

- Checked: `## Open questions` in `77pim-zab17`, `DECISIONS.md` D178, backlog `50gov-zib19`, and all findings `PR-001`..`PR-007`.
- Zero open questions remain; zero disguised human preconditions (`IPD-Q502`); zero findings left `OPEN` or `DEFERRED`. Two reversible implementation clarifications resolved from repository evidence are recorded in `### Decisions` below.

### Step S6

- Checked: Re-reviewed the complete revised plan after adding `agent_workflows/migration_compact.py` and `tests/test_first_review_reconcile_gate.py` to `scope_paths` and applying all `PR-001`..`PR-007` edits.
- Verified `aw ipd lint --phase review-finalize --agent` exits 0 (`outcome: clean`, `error: 0`, `warning: 0`), `E-04`, `V-04`, and `scope_paths` match 1:1 (19 test modules + 8 source/config/doc paths = 27 paths), all diagrams match revised text, and zero new issues or ambiguities were introduced. No further pass required.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | BLOCKER | UNDER-SCOPE | R1 / R4 (Correctness & anti-regression) | `agent_workflows/migration_compact.py::CompactProjection.shim_for:452-456`; `agent_workflows/migration_compact.py::old_invocation_still_works:647-650`; `tests/test_migration_compact_shims.py:201-208,281-287` | `CompactProjection.shim_for` hardcodes `"/{0}.md".format(command)`, so switching `engine.generate_shim_members` to `aw-<verb>.md` causes `shim_for` to return `{}` and `old_invocation_still_works` to return `False`, immediately failing `tests/test_migration_compact_shims.py`. `agent_workflows/migration_compact.py` was absent from `E-02` and `scope_paths`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `agent_workflows/migration_compact.py` to `scope_paths` via `aw ipd scope add`, added `E-02` item 3 updating `CompactProjection.shim_for` to match `engine.shim_command_name(command)`, and updated `## Goal`, `## Project conventions`, `F-06`, `## Proposed changes`, `erDiagram`, `V-02`, and cohesion rationale. Recommendation strength: very strong. |
| PR-002 | HIGH | UNDER-SCOPE | R1 / R4 / R7 (Completeness & anti-regression) | `agent_workflows/engine.py::agents_pointer_prose:1789-1790,1805,1840,1871`; `tests/test_first_review_reconcile_gate.py::test_agents_template_carves_out_structured_review_workflows:233-243` | `E-03` item 1 missed four live bare slash-command references in `engine.py::agents_pointer_prose` (`/plan-review` x2, `/spec-review`, `/setup-repo`, and a second `/askme` in `### Ask self-contained questions`) that no sibling plan in Set `awnamespace` edits, and updating lines 1789-1790 requires updating `tests/test_first_review_reconcile_gate.py:242-243`, which was absent from `E-04` and `scope_paths`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Expanded `E-03` item 1 and `V-03` to update all live slash-command references in `agents_pointer_prose` to `/aw-<verb>`, and added `tests/test_first_review_reconcile_gate.py` to `scope_paths`, `E-04`, `## Required tests / validation`, `## Spec / documentation sync`, and `V-04`. Recommendation strength: very strong. |
| PR-003 | HIGH | IN-SCOPE | R2 / S7 (Execution contract) | `.aw/records/plans/pending/20261211-awnamespace-01-77pim-zab17-switch-shim-generator-skill-adapters-clean-delta-and-upgrade.ipd.md:200`; `.aw/system/workflows/plan-review/steps/r2-executability.md:59-62`; `.aw/system/workflows/plan-review/steps/s7-finalize.md:33-36` | Execution contract item 5 unconditionally instructed the executor to run `aw ipd finalize 77pim-zab17 ... --apply`, violating plan-review rules requiring conditional runner (`AW_EXECUTION_ROLE=worker`) vs standalone finalize ownership. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Rewrote Execution contract item 5 to require finalization unconditionally while assigning `aw ipd finalize` ownership to the runner when `AW_EXECUTION_ROLE=worker` and to the executor in standalone sessions (never hand-running `git mv`). Recommendation strength: very strong. |
| PR-004 | MEDIUM | UNDER-SCOPE | R3 / R4 (Security, upgrade integrity & testing) | `agent_workflows/engine.py::prune_stale:3354-3371`; `agent_workflows/manifest.py::Manifest:161,189-225`; plan `E-01` item 6 and `E-05` item 1 | `E-01` item 6 restricted empty skill-subdir cleanup to `unlink` without explicit path-containment guardrails and did not remove pruned non-declined keys from `plan.manifest.files` (leaving 56 stale entries in target repos' ownership manifests on upgrade); `E-05` tested preservation only on an unrelated filename (`custom-user.md`), not on a user-modified legacy bare shim. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01` item 6 to clean empty skill subdirectories strictly below `skills_dir` with resolved path-containment verification after both `git rm` and `unlink` and pop non-declined pruned keys from `plan.manifest.files` (`D-1`); added a user-modified legacy bare-shim case and manifest-cleanup assertions to `E-05`, `V-05`, and the pruning flowchart. Recommendation strength: strong. |
| PR-005 | MEDIUM | IN-SCOPE | R2 (Re-derivation convention) | `.aw/system/workflows/plan-review/steps/r2-executability.md:67`; plan `E-01` Expected outcome, `V-01`, `E-02` Expected outcome, `V-02`, `E-05` item 2 | Acceptance criteria hardcoded mutable live manifest counts (`26`/`54` shims, `64` skills) as execution bars even though the manifest grew from 25 to 26 verbs between 2026-12-08 and 2026-12-11. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Rewrote `E-01`, `V-01`, `E-02`, `V-02`, and `E-05` to re-derive expected shim and skill counts from `engine.parse_manifest` at execution time while keeping 26/54/64 as authoring context only. Recommendation strength: strong. |
| PR-006 | MEDIUM | IN-SCOPE | R1 / R4 (Specification precision) | `agent_workflows/clean_delta.py::build_default_adapter_manifest:283-308`; `agent_workflows/engine.py::shim_body:1153-1192`; `.aw/system/workflows/askme/askme.md:279`; `tests/test_askme_command_delivery.py:486-488`; `.aw/system/managed-sections.json` | Three specification ambiguities: `E-02` item 2 conflated OpenCode's 4-path list with Claude's 3-path list; `E-01` items 1 and 4 left `shim_command_name` idempotency and `shim_body` prefix normalization loose; `E-03` items 2-3 omitted preserving the legacy `via /askme:` record format in `askme.md:279` and referenced a nonexistent `askme.md` entry in `.aw/system/managed-sections.json`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Specified exact 4 OpenCode and 3 Claude `clean_delta` paths in `E-02`/`V-02`, explicit idempotent `shim_command_name` and `removeprefix` normalization in `E-01`/`V-01`, explicit preservation of `via /askme:` in `askme.md#Record project decisions` (`D-2`), and removed the nonexistent `managed-sections.json` `askme.md` note in `E-03`. Recommendation strength: strong. |
| PR-007 | LOW | IN-SCOPE | P (Technical writing standard) | `.aw/system/workflows/technical-writing/technical-writing.md:29-46`; plan `## Goal`, `erDiagram`, `flowchart TD`, `## Approval and execution gate` | `IPD` was not expanded on first use; `## Goal` and cohesion rationale contained 50+ word multi-clause sentences; terminology alternated between `manifest hash` and `OWNERSHIP_MANIFEST`; diagrams did not yet reflect `migration_compact.py` or ownership-manifest key pruning. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Expanded `Implementation Plan Document (IPD)` in `## Goal`, split long sentences, standardized on `ownership manifest`, and synchronized both Mermaid diagrams with the revised text. Recommendation strength: strong. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | Should `engine.py::prune_stale` remove pruned non-declined keys from `plan.manifest.files` on non-dry-run upgrade? | Remove `rel` from `plan.manifest.files` in non-dry-run mode when `plan.manifest is not None` and `not plan.manifest.is_declined(rel)`. | Leave pruned keys in `plan.manifest.files` indefinitely (rejected: accumulates 56 stale `aw.md`, bare `<verb>.md`, and `.agents/skills/aw/*` entries in every upgraded target repo's `.aw/system/managed-sections.json`), or drop declined tombstones too (rejected: violates `manifest.Manifest.mark_declined` contract). | `agent_workflows/engine.py::prune_stale:3354-3371`; `agent_workflows/manifest.py::Manifest.mark_declined:213-225`. | yes |
| D-2 | Should `E-03` rewrite the legacy `via /askme:` record-format shape in `.aw/system/workflows/askme/askme.md#Record project decisions`? | Update only `## Recognize the request` trigger lines to `/aw-askme` and preserve `via /askme:` in `## Record project decisions` (line 279). | Rewrite `via /askme:` to `via /aw-askme:` in Order 01 (rejected: `via /askme:` is explicitly pinned as a legacy Markdown resolution record format by `tests/test_askme_command_delivery.py:486-488`, and `E-03` already scoped `askme.md` edits to `## Recognize the request`). | `.aw/system/workflows/askme/askme.md:279`; `tests/test_askme_command_delivery.py:485-488`. | yes |

### Verdict

- Verdict: `APPROVE WITH REVISIONS APPLIED`
- Readiness: `go-pending-approval`
- Review depth: `complex`
