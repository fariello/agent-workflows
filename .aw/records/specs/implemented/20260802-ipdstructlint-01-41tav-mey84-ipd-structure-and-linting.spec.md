---
id: 41tav-mey84
status: implemented
---
<!-- aw-managed: metadata lives in .aw/records/meta/41tav-mey84.jsonl; use `aw show 41tav-mey84`; agents read .aw/AGENT_QUICKSTART.md -->
# Specification: IPD structure, stable E-*/V-* mapping, lifecycle state, and deterministic linting

Evidence base: `.agents/docs/research/20260731-checklist-placement/`, containing three independent model reports, a consolidated reconciliation, and the gpt-5.6 revision + change-rationale that produced this version. This draft takes up the study's high-confidence recommendations and makes additional engineering decisions needed to produce an implementable, deterministic contract, subject to maintainer review.

Maintainer scope caveats applied to the implementation IPD Set (not open design questions, but boundaries on how far to go):

- The "one canonical machine-readable schema" of Section 3 is a strong SHOULD and a direction, NOT a mandate to build a heavyweight schema-and-generator subsystem if a proportionate mechanism (for example one shared constants module plus parity tests) achieves single-source-of-truth. The implementation IPD chooses the lightest mechanism that prevents cross-file drift; it MUST NOT balloon the Set into a schema-engine project.
- The canonical H2 sequence in Section 4.3 was VERIFIED against the current child template (`.agents/workflows/assess/templates/ipd.md`) on 2026-08-02 and matches it, including `## Project conventions discovered (Step 0)` which the original draft had dropped. The implementation IPD's discovery step MUST re-confirm the live template order at execution time before generating anything.

## Revised by

an external gpt-5.6 review (revision + change-rationale filed under the research bundle below). The maintainer asked to LOOK AT this gpt-5.6-revised draft; the maintainer has NOT formally approved it and has NOT adopted it as the working spec. It remains a draft pending maintainer review and approval.

## Origin

checklist-placement and instruction-audit research study

## Implementation state

no IPD has executed against this specification. Formal maintainer approval of THIS specification is an explicit prerequisite to executing the implementation IPD Set (see Section 18).

## Scope

new and nonterminal Implementation Plan Documents (IPDs); legacy terminal IPDs are grandfathered as defined in Section 13

## 1. Purpose and problem statement

The IPD convention places an execution checklist, `## Detailed Implementation Checklist (TODO)`, near the beginning and a validation checklist, `## Validation and cross-check (verify before reporting done)`, near the end. A capable model authoring a real IPD Set moved the execution checklist to the bottom in seven of seven files despite the intended convention.

The best current explanation is an instruction-system defect, not a demonstrated model-attention failure. The convention used relational phrases such as “near the top” and “near the end,” did not enumerate a complete structural contract, did not define the unit of the execution-to-validation mapping, and did not provide deterministic enforcement. A capable model could therefore produce a coherent but unintended structure without violating a precisely stated invariant.

This specification converts deterministic properties into deterministic checks and reserves model or human judgment for semantic questions. The implementation MUST distinguish:

- **Deterministic structure and state:** heading identity and order, identifier syntax and uniqueness, execution-to-validation cardinality, required fields, legal checkbox/result combinations, parseable question status, plan-kind schema, and lifecycle/path consistency.
- **Semantic judgment:** completeness of the plan, whether an action is meaningfully atomic, correctness of proposed changes, adequacy and authenticity of evidence, whether a question is genuinely blocking, and whether a plan is appropriately scoped.

The deterministic checker reduces the modeled defect surface when it runs successfully. It does not make an IPD correct, prevent every possible defect, or replace semantic review.

## 2. Adopted research findings and limits

The following findings control this design:

- The optimal physical placement of the two checklists is unknown. No located study directly tested these IPD layouts in iterative coding-agent execution. Top execution and bottom validation is a defensible provisional default, not a proven optimum.
- Physical placement is a secondary control. Atomic actions, observable expected outcomes, independently inspectable evidence, a distinct validation pass, and rejectable lifecycle gates more directly address false completion.
- “Lost in the middle” is principally a retrieval finding and does not prove where an execution checklist belongs.
- Provider guidance about instruction placement varies by model and task. It supports boundary salience and phase-local reminders, not one universal physical order.
- Execution and validation are distinct semantic states and SHOULD remain separate by default.
- A mutable checklist MUST NOT be duplicated. Short immutable phase instructions MAY be repeated at the relevant boundary.
- A linter can reject modeled structural and state defects. It cannot establish semantic coverage, code correctness, evidence truth, or meaningful atomicity.
- The dissenting proposal to merge execution and validation for weaker models was not supported by direct comparative evidence. A merged-ledger variant remains an experimental possibility, not part of the version 1 contract.

This specification does not assert that checklist placement prevents premature completion, evidence generation forces chain-of-thought, structural linting prevents all drift, or weaker models are always more position-sensitive.

## 3. Normative language and canonical source of truth

The terms `MUST`, `MUST NOT`, `REQUIRED`, `SHOULD`, `SHOULD NOT`, and `MAY` are normative.

One machine-readable IPD schema MUST be the canonical source for:

- supported IPD kinds;
- required and optional headings by kind;
- heading order and permitted optional-section intervals;
- exact checklist heading text;
- metadata-block fields and allowed values (see Section 4.4);
- identifier grammar;
- the E-* allocation watermark field and its rules (see Section 5.6);
- execution and validation field grammar;
- lint checkpoints and legal state combinations;
- warning thresholds;
- legacy applicability.

Templates, documentation, embedded workflow instructions, and the linter MUST be generated from this schema or tested against it. Duplicated rubric or template content MUST have a parity test. A version label alone is insufficient.

The implementation IPD MAY select the schema's repository path after confirming repository conventions. The selected path MUST then be authoritative and documented; no second independently maintained structural definition is permitted.

## 4. Document parsing and applicability

### 4.1 Markdown parsing

The linter MUST parse Markdown structurally or use an equivalent fence-aware parser. It MUST NOT identify headings or checkboxes with naïve whole-file regular expressions.

For structural checks, the parser MUST ignore apparent headings and task markers inside:

- fenced code blocks;
- indented code blocks;
- YAML or other supported front matter;
- quoted examples when the Markdown parser represents them as block quotations.

Required section headings are top-level H2 nodes outside those constructs. “Immediately after” and “immediately before” refer to adjacency in the sequence of top-level H2 nodes, not physical line adjacency. Content is expected between adjacent H2 headings.

### 4.2 Plan-kind selection

A canonical metadata field (`plan_role`, stored in `.aw/records/meta/<id6>.jsonl` and set via `aw ipd scaffold --kind <child|orchestrator>`, replacing the quoted legacy `Kind` field; see Section 4.4) MUST identify the plan role. At minimum, the schema MUST distinguish ordinary child IPDs from orchestrator IPDs. The linter MUST select the heading schema from `plan_role` and MUST reject a missing or unknown plan role for new IPDs.

The ordinary and orchestrator templates have different complete H2 sequences (both fully enumerated in Section 4.3), but both MUST satisfy these invariants:

- the execution checklist heading occurs exactly once and is the next H2 after `## Goal`;
- the validation checklist heading occurs exactly once and is the H2 immediately before `## Approval and execution gate`.

Both invariants apply to the orchestrator kind as well as the child kind. The orchestrator's coordination sections (`## Child IPDs, sequence, and dependencies`, `## Completion criteria`, `## Cross-IPD validation`) follow the execution checklist, not precede it.

### 4.3 Metadata and H2 order are separate contracts

Plan metadata (Section 4.4, stored in `.aw/records/meta/<id6>.jsonl` with a two-key `id`/`status` YAML front-matter mirror and `aw-managed` banner per spec `45xew-rij49` 4.1) is not an H2 section and MUST be validated separately. Records carry no `## Workflow history` section after the metadata cutover (`aw show <id6> --history` renders the event log). Both H2 sequences below match the post-cutover templates under `.aw/system/workflows/assess/templates/`:

The ordinary child-IPD H2 sequence is:

1. `## Goal`
2. `## Detailed Implementation Checklist (TODO)`
3. `## Project conventions discovered (Step 0)`
4. `## Findings`
5. `## Proposed changes (ordered, validatable)`
6. `## Deferred / out of scope (with reason)`
7. `## Scope check`
8. `## Required tests / validation`
9. `## Spec / documentation sync`
10. `## Open questions`
11. `## Validation and cross-check (verify before reporting done)`
12. `## Approval and execution gate`

The orchestrator-IPD H2 sequence is:

1. `## Goal`
2. `## Detailed Implementation Checklist (TODO)`
3. `## Child IPDs, sequence, and dependencies`
4. `## Completion criteria (the whole Set is done only when)`
5. `## Cross-IPD validation`
6. `## Deferred / out of scope (with reason)`
7. `## Scope check`
8. `## Required tests / validation`
9. `## Open questions`
10. `## Validation and cross-check (verify before reporting the Set complete)`
11. `## Approval and execution gate`

Heading names are the live-template names, chosen as the single exact contract for both spec and templates: `## Findings` (bare), `## Deferred / out of scope (with reason)`, `## Project conventions discovered (Step 0)`. The child and orchestrator validation headings are intentionally kind-specific: the child uses `## Validation and cross-check (verify before reporting done)` and the orchestrator uses `## Validation and cross-check (verify before reporting the Set complete)`. The linter selects the correct validation-heading text by kind. Both are the H2 immediately before `## Approval and execution gate`.

The orchestrator omits `## Findings`, `## Proposed changes (ordered, validatable)`, `## Spec / documentation sync`, and `## Project conventions discovered (Step 0)` (it changes no product files itself) and adds the three coordination sections. Both sequences are enumerated completely in the canonical schema; "uses its own order" without an enumerated schema is not sufficient.

Before implementation, the implementation IPD MUST compare both sequences with the current canonical templates. Any intentional removal or rename of an existing required section MUST be recorded as a separate design decision rather than occurring incidentally through template generation. Moving the orchestrator execution checklist to immediately after `## Goal` is such a recorded decision (Order 04).

Optional H2 sections, if any, MUST be named explicitly and assigned a permitted interval between two required headings. Unenumerated H2 sections MUST produce an error for new IPDs unless the schema explicitly permits extension headings.

### 4.4 Plan metadata, front-matter mirror, and event log (spec `45xew-rij49` 4.1-4.2)

Under spec `45xew-rij49` 4.1-4.2 (superseding this specification's pre-cutover `- Field: value` bullet block), every `aw`-owned metadata field and the full event history of a plan live in its tracked, append-only JSONL event log at `.aw/records/meta/<id6>.jsonl`, served through `artifact_meta` and its disposable SQLite cache `.aw/state/index.db`. The `.ipd.md` file itself carries ONLY a two-key YAML front-matter mirror (`id` and `status`, in that order) and the single-line `<!-- aw-managed: metadata lives in .aw/records/meta/<id6>.jsonl; use `aw show <id6>`; agents read .aw/AGENT_QUICKSTART.md -->` banner before `# <Title>`, with prose fields (`Concern`, `Scope`, etc.) in the Markdown body and no `## Workflow history` section.

Write and update plan metadata ONLY through `aw` commands (`aw ipd scaffold`, `aw ipd set`, `aw ipd dependencies set`, `aw ipd coverage`, `aw meta log-review`, `aw ipd finalize`, `aw describe`, `aw group plans`, `aw rename plans`, `aw archive plans`); inspect metadata and history with `aw show <id6>` and `aw show <id6> --history`; check and repair mirror drift with `aw check meta` and `aw meta repair <id6>`. Never hand-edit `.aw/records/meta/<id6>.jsonl` or the front-matter mirror. The closed field registry in `artifact_meta` rejects unknown fields.

Required logical fields (all IPDs): `Date` (filename date / creation timestamp), `plan_role` (`child` or `orchestrator`, replacing the quoted legacy `Kind` bullet), `Status`, `Author`, `Id` (prose `Concern` and `Scope` live in body sections).

Optional field (all IPDs): `Highest E allocated` (the allocation watermark, Section 5.6; REQUIRED once any `E-*` has been assigned, maintained by `aw ipd sync`).

Recognized-but-optional fields (all IPDs): `Scope-Paths` (Section 4.5), `Priority`, and `Work-Kind` (log field `work_kind`) are recognized fields that are NOT in the always-required set; their requirement is CONDITIONAL at the ready-to-execute lint gate (Section 9.2), not at the always-on `author` metadata check. The reserved sentinel `grandfathered` provides audit-tracked exemption for pre-cutoff records.

Optional field: `Attended` (amended 2026-10-17, direct fix, no plan; CLI flag added 2026-12-08). `attended: required` in `.aw/records/meta/<id6>.jsonl` (replacing the quoted legacy `- Attended: required` bullet) declares that the plan needs a human present while it runs (for example it asks the maintainer live questions). Operators set or clear it with `aw ipd set <status> <id6> --attended required|-` (or status-omitted `aw ipd set --attended required|- <id6>`, and `aw set` when targeting plans). It is the only accepted value; any other value is a metadata error (`IPD-M104`) and absence means the plan may run unattended. `aw oc run` / `aw agy run` never dispatch such a plan as a HEADLESS turn. At a terminal (and not `--unattended`) the entry stays queued, marked `attended`, and at its turn the runner opens an interactive agent session for it in the item's worktree and continues the queue when that session exits; otherwise the entry is frozen `not-run` with `needs_input` and refusal code `attended-session-required`, re-checked at dispatch. `aw work begin <id6>` opens the same interactive session at a terminal (amended 2026-10-18, backlog `70xod-wod58`, DECISIONS D176; interim until runner turns can ask questions, Set `qchan`). A runner turn that discovers the need records a `proposal` of kind `needs-attended`, and the runner records the field in the plan's metadata log instead of filing a new record.

Optional field: `Main-Checkout` (amended 2026-12-09, Set `fixisolrunner`, plans `40yav-sod75`, `32gob-zos43`, and `76dar-zut26`, backlog `61yor-giy46`). `main_checkout: required` in `.aw/records/meta/<id6>.jsonl` declares that an attended plan MUST execute directly in the main checkout without worktree isolation. Operators set it on `aw ipd scaffold --attended required --main-checkout required`, or set and clear it with `--main-checkout required|-` on `aw ipd set` (including status-omitted single-selector updates such as `aw ipd set --main-checkout required <id6>`) and `aw set` when targeting plans. Only `"required"` (case-insensitive) is accepted; any other value is a metadata error (`IPD-M104`). `Main-Checkout: required` MUST be paired with `Attended: required`: `aw ipd scaffold`, `aw ipd set`, and `aw set` MUST refuse an unpaired `--main-checkout required`, a non-plan target, or clearing `--attended -` while `main_checkout: required` remains active (unless `--main-checkout -` is passed in the same call) at exit 2 before writing any record, and `aw ipd lint` MUST emit `IPD-M104` if `Main-Checkout: required` appears without `Attended: required`. Ordinary `attended: required` plans without `main_checkout: required` retain default worktree isolation. For an attended execute plan declaring `main_checkout: required`, `agent_workflows/runner_shared.py::execute_item_core` (driving both `aw oc run` and `aw agy run` via `effective_item_isolation`) and `aw work begin` (`agent_workflows/work_cmd.py::run_work_begin`) disable worktree isolation and launch directly in the main checkout without allocating a worktree or lease. Both entry points MUST fail closed before launch when the tracked base is dirty (`evaluate_clean_base_for_launch(..., shared_tree=True)`, enforced even under `--no-self-finalize` while allowing gitignored files) or when `peer_drivers` detects any live or unprobeable peer driver (`main-checkout-peer-driver-active` in runners, exit 1 in `aw work begin`); runners MUST also fail closed (`main-checkout-hardened-conflict`) under `execution_profile == "hardened"`.

Optional field: `Local-Inputs` (amended 2026-12-09, Set `fixisolrunner`, plans `40yav-sod75`, `32gob-zos43`, and `76dar-zut26`, backlog `61yor-giy46`). `local_inputs` in `.aw/records/meta/<id6>.jsonl` stores a non-empty list of normalized, concrete repo-relative file paths from the main checkout to stage into an isolated lane worktree. Operators set comma-separated paths on `aw ipd scaffold --local-inputs <paths>`, or set and clear them with `--local-inputs <paths>|-` on `aw ipd set` (including status-omitted single-selector updates such as `aw ipd set --local-inputs <paths> <id6>`) and `aw set` when targeting plans. Validation (`agent_workflows/ipd_schema.py::validate_local_input_path` and `parse_local_inputs`) MUST reject empty or whitespace-only values, directories or trailing path separators (`/` or `\`), `.` or `./` or empty or interior `.` segments, `..` traversal, case-insensitive `.git` segments, absolute paths or Windows drive prefixes (`^[A-Za-z]:`, checked before and after `./` normalization), NUL and control characters, and glob metacharacters (`*`, `?`, `[`, `]`). CLI commands MUST refuse invalid values or non-plan targets at exit 2 without writing, and `aw ipd lint` MUST emit `IPD-M104` on any invalid entry or empty list. `local_inputs` applies to both attended and unattended isolated execute plans. In `aw work begin`, `run_work_begin` validates all source files (including refusing git-tracked files) before allocating a worktree and exits 2 with zero leaked worktrees or leases if any entry is missing or invalid. In isolated execute turns (`agent_workflows/runner_shared.py::execute_item_core`) and `aw work begin`, `agent_workflows/lane_containment.py::stage_local_inputs` stages declared files in two phases before prompt build and worker launch: Phase 1 validates every source and destination without writing to the lane, refusing missing sources, symlinks, containment escapes, git-tracked files, or unexplained pre-existing lane files while preserving worker-modified copies whose SHA-256 differs from a prior staging manifest; Phase 2 copies remaining files atomically as read-only (`0444`) regular files and writes the SHA-256 manifest `.aw/state/local-inputs-staged.json`. `agent_workflows/lane_containment.py::driver_written_lane_paths` accounts for the manifest and digest-verified untouched copies so lane teardown stays clean while preserving worker-modified copies, and `runner_shared.py::build_prompt` emits a `## Staged local inputs` block listing staged lane-relative paths. If any declared file is missing or invalid during a runner turn, the runner MUST tear down the clean freshly allocated lane, record refusal code `local-input-missing` and event `lane-local-inputs-missing`, mark `fail-gate`, and exit before launching a worker.

Optional field: `Review-Depth` (amended 2026-10-25, plan `34xuv-kep69`, Set `revsteps`, Order 02; source spec `34var-nim29` Section 7.2; spec `45xew-rij49` 4.2c). Closed enum `simple`, `standard`, `complex`, or `orchestrator`. Recorded in `.aw/records/meta/<id6>.jsonl` by `aw meta log-review --review-depth ...` during review finalization; not part of the reviewed contract. Any value outside the closed enum is a metadata error (`IPD-M104`). Absence is silent.

Optional field: `Pipeline` (amended 2026-12-21, Set `qpipe`, plans `90bof-xow27`, `39zuj-qah75`, and `29mem-vag24`; source spec `96kuv-bif43` Sections 4.2, 7.1, and `R-06`). Stored as `pipeline` in `.aw/records/meta/<id6>.jsonl` and recognized in `ipd_schema.META_RECOGNIZED` with the closed enum `standard` or `quick`. Absence defaults to `standard` and produces no diagnostic. Any present value outside `{"standard", "quick"}` is a metadata error (`IPD-M104`) and MUST NOT default silently to `standard`. Operators write `pipeline: quick` through `aw ipd quick` or its `aw ipd scaffold --quick` alias. The field records author intent for the quick pipeline and confers no gate bypass by itself: under Part 1 it changes no review, approval, or finalize gate, and a `pipeline: quick` plan edited after creation to violate any Section 3.2 mechanical admission rule receives a non-blocking `IPD-M114` advisory (Section 10 item 22) and takes the standard pipeline.

Post-execution scope fields (amended 2026-10-09, plan `61jex-fod77`; updated by spec `45xew-rij49` 4.2c, 4.4): `aw ipd finalize` writes `scope_result`, `out_of_scope_paths`, and `widened_paths` in the same append as the `transition` to `executed` in `.aw/records/meta/<id6>.jsonl` (replacing the quoted legacy `- Scope-Exceeded: <path> (<reason>); ...` bullet; migrated checkpoints preserve legacy values in `scope_exceeded_raw`). Generic `set` of these fields outside finalize is refused.

Conditional fields:

- `Set` and `Order` are REQUIRED together when the IPD belongs to an ordered Set and MUST both be absent otherwise; one present without the other is an error.
  THE `Set` VALUE'S SETID IS LENGTH-BOUNDED (added 2026-09-23, plan `90noc-joc23`; catalog invariant I-17, spec `53kus-woy60` N8 normative). The setid is the leading token before any parenthetical. A setid of more than 24 characters is a metadata ERROR reported as `IPD-M109`, which is a DEDICATED code rather than the generic `IPD-M104` metadata-field bucket, so the refusal is routable by a consumer and assertable by a test. A setid of 15 to 24 characters is a non-blocking ADVISORY carried in `LintResult.advisories` (also `IPD-M109`), leaving the disposition `conforming`: 14 or fewer is strongly preferred, and nothing about the warn band blocks a plan. The comparison is strictly `> 24`, because the longest setid in the corpus is EXACTLY 24 characters and an off-by-one would refuse a live record.
  THE TWO TIERS LIVE IN DIFFERENT PLACES, AND THAT IS A CORRECTNESS CONSTRAINT RATHER THAN A STYLE CHOICE. The ERROR is emitted by `ipd_schema.validate_metadata`, which is PURE, so it applies the shipped default maximum and needs no repository. The ADVISORY needs the per-repository cutover date (`cutovers.setid_length`) to suppress a pre-cutover plan, and reading it is I/O, so it is merged in `ipd_lint.lint_file` exactly as the review-escalation and durable-carrier rules are. A text-only `lint_text` call therefore cannot report the advisory, by design. A pre-cutover plan is SUPPRESSED rather than downgraded, for the reason recorded at `CITATION_ANCHOR_CUTOVER_DATE`: a downgrade is a no-op for a rule already advisory in both tiers, and mass advisories on plans nobody is editing are ones readers learn to skip. A terminal plan never reaches the check at all (`lint_text` returns the `legacy` disposition first).
- `Approval` is REQUIRED when and only when `status` is `approved`; it is written ONLY in the same append as the `transition` to `approved` via `aw ipd set approved <id6> --by-human` and cleared automatically in the same append when leaving `approved` (generic `set` is refused, spec `45xew-rij49` 4.4).
- `Readiness` is REQUIRED for any plan whose `status` is `reviewed` or at the ready-to-execute tier (`approved`/`auto-approved`), and records the structured review outcome (`go`, `go-pending-approval`, `no-go`) written ONLY by a gate `review` event via `aw meta log-review` (added 2026-10-07, plan `75zux-dap64`, Set `rdyreq`; spec `45xew-rij49` 4.1a, 4.4). Absence or a blank value at these statuses is a metadata ERROR reported as `IPD-M113` at every checkpoint. The field is OPTIONAL at `draft` and `to-review`, and MUST NOT be written by a generic `set`: running `/plan-review` (which calls `aw meta log-review`) writes the event and satisfies the requirement; stepping backward to `draft` or `to-review` clears `readiness` in the same append.
- `Quarantine`, `Quarantine owner`, and `Quarantine follow-up` are REQUIRED together on a quarantined nonterminal plan (Section 13.3) and MUST all be absent otherwise; any one present without the other two is an error.
- `Scope-Paths`, `Priority`, and `Work-Kind` are REQUIRED at the `pre-execution` checkpoint and for any plan whose `status` is at the ready-to-execute tier (`approved`/`auto-approved`); they are OPTIONAL at every earlier drafting/review phase and on terminal (grandfathered) records. For `Scope-Paths`, see Section 4.5 for its grammar and Section 9.2 for the checkpoint rule. For `Priority` and `Work-Kind`, the shared vocabularies are `low|medium|high` (Priority) and `bug|feature|chore|security|followup` (Work-Kind); `grandfathered` is the recognized audit exemption sentinel.
- WHERE `Priority` AND `Work-Kind` ARE DECIDED (amended 2026-09-24, planprio `17mox-xoc89`, maintainer ruling). Both are decided where the work is FIRST RECORDED, so that the ready-to-execute requirement above is a backstop that should never fire on a healthy path: (1) for backlog-originated work, on the backlog item, where `aw backlog new` REFUSES without `--priority` and `--work-kind` (there is no default, because a defaulted value is one nobody chose); (2) `aw ipd scaffold --from-backlog <id6>` INHERITS both from that item, together with its `blocks_release`, and records `from_backlog`; an explicit `--priority`/`--work-kind` overrides the inherited value; (3) without `--from-backlog`, the scaffold IS the first recording, so it REFUSES unless both are passed. The `unresolved` sentinel remains the value `build_skeleton` writes when called with no values, where the gate refuses it. `aw ipd set` to a ready-to-execute status REFUSES a plan whose `Priority` or `Work-Kind` is missing or undecided, counting a value passed in the same call; `grandfathered` passes there as it passes the gate.

Field rules:

- `Date`: an ISO calendar date (`YYYY-MM-DD`, a real calendar date; in `.aw/records/meta/<id6>.jsonl`, new creations record a full UTC `create.at` timestamp alongside the local-clock `filename_date`, per spec `45xew-rij49` 4.2b). A present-but-unparseable date value is an `IPD-M104` metadata error, while an absent field remains `IPD-M101`.
- `plan_role` (replacing the quoted legacy `Kind` bullet): one of `child` or `orchestrator`. Missing or unknown plan role is an error for new IPDs.
- `Status`: one of the recognized readiness values (Section 9.1), authoritative in `.aw/records/meta/<id6>.jsonl` and mirrored in the front-matter `status` key. Directories carry disposition; `status` carries lifecycle state.
- `Set`: a lowercase-kebab identifier shared by the ordered Set.
- `Order`: an integer. For `plan_role: orchestrator`, `Order` MUST be `0` (the orchestrator exception to the otherwise 1-based child rule). For `plan_role: child`, `Order` MUST be an integer `>= 1`. An orchestrator with `Order` other than `0`, or a child with `Order: 0` or a non-positive `Order`, is an error.

Permitted path/status/plan-role/order combinations:

- A pre-terminal `status` (Section 9.1) requires the file to live under `.aw/records/plans/pending/` (or the standing `reusable/` directory for status `reusable`).
- A terminal `status` (`executed`, `superseded`, `not-executed`) requires the file to live in the matching terminal directory; `status` mirrors the directory.
- `plan_role: orchestrator` requires `Order: 0`; `plan_role: child` requires `Order >= 1`.
- Any combination of persisted `status`, directory, kind, and requested lint checkpoint that the schema does not permit MUST be an error (Section 9.1).

Plan metadata is validated separately from the H2 order. A metadata error and an H2-order error are distinct diagnostics.

### 4.5 The `Scope-Paths` allowlist (machine-readable declared scope)

`scope_paths` (`Scope-Paths`) is a recognized-but-optional metadata field stored in `.aw/records/meta/<id6>.jsonl` that declares, in a machine-comparable form, the repo-relative paths a plan is permitted to change. Free-form scope prose in the plan body is not comparable against the actually-changed paths, so an executor can silently expand file scope and no deterministic check catches it. `scope_paths` is the substrate the finalize transaction (the `aw ipd finalize` two-way scope reconciliation) compares against the real changed paths.

Value grammar. The `Scope-Paths` value is EITHER the reserved sentinel `grandfathered` OR a comma-separated allowlist of repo-relative literal paths and bounded pathspecs:

- Repo-relative only: an absolute path (leading `/` or `\`) or a Windows drive/UNC path is an error.
- No parent escape: any `..` path segment is an error (a plan cannot scope outside the repo).
- No repo-wide blast radius: a bare `*` or `**`, a root-level glob (a first segment of `*`/`**`, or a single-segment filename glob such as `*.py` at the repo root), and the repo root itself (`.`, `./`, `/`) are errors.
- Bounded pathspecs are allowed: an entry whose leading segment is a concrete directory bounds the blast radius, so `tests/`, `agent_workflows/**`, `agent_workflows/*.py`, and `docs/**/*.md` are all legal.
- The sentinel `grandfathered` is a WHOLE-VALUE marker; it MUST NOT be mixed with real path entries.
- The scaffold placeholder is NOT a path (amended 2026-09-24, planprio `17mox-xoc89`): a value whose first token is `TODO` (what `aw ipd scaffold` writes) is an error, so a plan approved with the placeholder still in place is refused rather than linting clean with one bogus relative entry.
- Match semantics: a `**` segment matches zero or more whole path segments, any other glob character matches within a single segment only, and the portion after `**` must match.

Implicit lifecycle-artifact allowances. A plan's own lifecycle artifacts are always in scope and need NOT be listed: the plan file itself under `.aw/records/plans/**` and its metadata log `.aw/records/meta/<id6>.jsonl` (spec `45xew-rij49` 4.4). A GENERATED file the plan produces is NOT implicitly exempt; it MUST be declared like any other path.

Status-agnostic record entries (recommended, optional). A `.aw/records/` artifact SHOULD be declared as `.aw/records/<type>/**/<exact-filename>` so a status move does not stale it. The form is legal under the existing grammar and matches only that basename across any status directory. Two costs apply: an entry ADDED in that form mid-execution is not widening-eligible (under the anti-neutering rule), while one declared at authoring is frozen in the receipt and needs no widening; and neither `check.scope-path-target-stale` nor the runner's dispatch-time stale-target refusal examines glob entries, so a mistyped one is neither reported nor refused and surfaces only at finalize as declared-but-unmodified, which a runner auto-acknowledges (F-03, F-06, D170). The literal form stays valid.

The grandfather sentinel. To introduce `Scope-Paths` without retroactively blocking the already-reviewed pending backlog, a pre-cutoff plan carries the explicit per-plan marker `grandfathered` in its logged `scope_paths`. The lint gate treats `grandfathered` as advisory-satisfied (non-blocking); a plan declaring a real allowlist is validated against the grammar above (a malformed allowlist is a blocking error); a plan with NO `Scope-Paths` field at all is hard-required (blocked) at the ready-to-execute gate. New or independently re-reviewed plans are expected to declare a real allowlist rather than carry the sentinel.

## 5. Stable execution and validation identifiers

### 5.1 Identifier grammar

- An execution identifier MUST match `E-[0-9]{2,}`.
- A validation identifier MUST match `V-[0-9]{2,}`.
- Identifiers are scoped to one IPD.
- The initial sequence SHOULD use `E-01`, `E-02`, and so forth.
- More than 99 items remains syntactically representable, although the plan-size warning and semantic review should make such a plan exceptional.
- An identifier is stable once assigned. Reordering an item MUST NOT change its identifier.
- Gaps are legal and MUST NOT trigger renumbering.
- New items receive the next unused numeric suffix greater than the highest suffix EVER assigned in that IPD, as recorded by the allocation watermark of Section 5.6, not merely the highest suffix currently present. This survives deletion of the current highest item.

### 5.2 Execution checklist grammar

Only executable leaves in `## Detailed Implementation Checklist (TODO)` are checkboxes. Grouping headings and descriptive parent items MUST NOT be checkboxes.

Each executable leaf MUST have this logical shape:

```markdown
- [ ] E-01 <one observable action>
  - Depends on: <comma-separated E-* identifiers or none>
  - Expected outcome: <observable result>
  - Action receipt: <commit:<sha> | repo/path | cmd:... (optional until pre-transition on child plans)>
  - Execution state: pending
```

`Depends on:` is optional only when the schema defines its absence as equivalent to `none`. `Expected outcome:` and `Execution state:` are REQUIRED.

`Action receipt:` (and its recognized alias `Artifact binding:`) is OPTIONAL during authoring, review, and `pre-execution`, and is REQUIRED at `pre-transition` for post-cutover child plans governed by `agent_workflows/ipd_lint.py::exec_evidence_applies` (Section 10 rule 23). An executor records one or more concrete receipt references such as `commit:<sha>`, a repository-relative path (with optional durable anchor), a captured `cmd:...` command, or an evidence identifier. `aw ipd scaffold --plan-role child` emits an empty `- Action receipt:` bullet before `- Execution state: pending` (orchestrator scaffolds omit it), and `aw ipd sync` preserves populated `Action receipt:` and `Artifact binding:` fields without modifying them.

Allowed execution states are:

- `pending`: action has not been performed;
- `performed`: action was performed; this does not mean it was validated;
- `blocked`: action cannot currently be performed and the reason is recorded in an indented `Execution note:` field;
- `failed`: the action was attempted but did not complete successfully and the reason is recorded in `Execution note:`.

The execution checkbox and state MUST agree:

| Execution state | Checkbox |
|---|---|
| `pending` | unchecked |
| `performed` | checked |
| `blocked` | unchecked |
| `failed` | unchecked |

`Execution note:` is REQUIRED for `blocked` and `failed` and OPTIONAL otherwise.

### 5.3 Validation checklist grammar and bijection

For every `E-NN`, exactly one `V-NN` MUST exist, and `V-NN` MUST target `E-NN`. Every `V-NN` MUST target an existing execution item. Matching numeric suffixes are the canonical mapping; additional many-to-one or one-to-many mappings are not permitted in version 1.

Multiple validation items MAY cite the same independently captured artifact or test run. The one-to-one row mapping does not require duplicate execution of the same test.

Each validation row MUST have this logical shape:

```markdown
- [ ] V-01 validates E-01
  - Required evidence: <falsifiable evidence criterion authored before approval>
  - Observed evidence:
  - Result: pending
```

A `V-*` row MAY also carry one of the optional structured binding sub-fields `Evidence binding:`, `Evidence ID:`, or `Evidence ref:` (`agent_workflows/ipd_schema.py::EVIDENCE_BINDING_FIELDS`) to bind the validation explicitly to a commit, repository-relative path, command, or captured evidence identifier. When present, `aw ipd sync` preserves the field, `agent_workflows/ipd_schema.py::validation_evidence_error` counts it toward concrete evidence checks, and `agent_workflows/ipd_lifecycle.py::verify_candidate_evidence_bindings` verifies any cited commit or repository-relative path against candidate repository state during `finalize_precheck`.

`Observed evidence:` and `Execution note:` MAY carry their value on the field line, on following lines beneath it, or both, and the linter reads the field line plus that continuation as one value. The continuation block uses a blank-tolerant, fence-aware termination rule:

- A blank line does not end the block.
- A fenced code block (a line whose stripped form opens with ``` or ~~~) is absorbed whole, dropping the fence marker lines themselves and absorbing the fenced body unconditionally.
- Outside a fenced region, the block terminates at a line matching the sub-field pattern (`_SUBFIELD_RE`) whose leading indentation width is less than or equal to the parent sub-field bullet's indentation width (with tabs expanded to 4-column stops, matching `_structural_lines`), a line starting with `- [` (the next checklist leaf), a line starting with `#` (a heading), or any other non-indented line. More-indented nested `- Key: value` bullets are absorbed into the continuation block.

Allowed validation results are:

- `pending`: validation has not completed;
- `pass`: required evidence was inspected and supports the expected outcome;
- `blocked`: validation cannot currently be completed and the reason is recorded in `Observed evidence:`;
- `failed`: inspected evidence does not support the expected outcome, with the failure recorded in `Observed evidence:`.

The validation checkbox, result, and evidence MUST agree:

| Result | Checkbox | Observed evidence |
|---|---|---|
| `pending` | unchecked | empty |
| `pass` | checked | nonempty |
| `blocked` | unchecked | nonempty explanation |
| `failed` | unchecked | nonempty failure evidence |

The execution and validation states MUST also agree:

- A validation result of `pass` or `failed` requires the matching execution state to be `performed`.
- A validation result of `blocked` MAY correspond to an execution state of `pending`, `blocked`, `failed`, or `performed`, but the observed-evidence explanation MUST identify the blocking condition.
- A matching execution state of `blocked` or `failed` MUST NOT have validation result `pass`.

### 5.4 Evidence requirements

`Required evidence:` is authored before approval and MUST describe evidence capable of revealing failure, not merely a confirmation instruction. Examples include:

- a diff or repository location showing the intended change;
- a tool-captured command, arguments, exit status, and retained output artifact;
- a test report or structured result file;
- a generated artifact with an independently inspectable path or identifier;
- a documented human observation when tool capture is impossible.

`Required evidence:` is authored before approval and executed later, so it MUST be expressed in terms that survive a refactor that changes no behaviour (evidence durability). In particular, a collected test count and a test function name are not durable, because both are artifacts of test organization rather than stable authored facts; the demand must instead specify the behaviour pinned plus the mechanism that pins it. When the named mechanism has been reorganized (such as into a table-driven suite), the executor substitutes the successor and records the substitution, rather than either reporting the item unverifiable or silently swapping in different evidence. This durability requirement is a convention enforced during review, not by tooling: the linter does not and will not check evidence durability.

`Required evidence:` that demands the software be observed doing something (such as a run, a dispatch, a state transition, or a queue re-evaluation)—as distinct from items demanding a diff, a file's content, a test result, or a search result, which are reachable by construction—MUST be producible by some code path at execution time (runtime-demonstration reachability). The author or reviewer must name the code path (by symbol, per Section 10.2's citation rule) that would produce the demanded observation or name the sibling `E-*` that creates that path within the same plan. When neither exists, the demand is UNDER-SCOPE, and the remedy is to add the `E-*` that makes the demonstration reachable or rewrite the demand down to what is observable, recording which remedy was chosen. This reachability requirement is a convention enforced during review, not by tooling: the linter does not and will not check evidence reachability. Runtime-demonstration reachability governs the authoring and review of evidence demands; it does not license an executor calling an incomplete item “unreachable” to pass `pre-transition` (Section 9.2).

`Observed evidence:` SHOULD point to independently inspectable state. Model-pasted or model-narrated output is not automatically external evidence. When tooling permits, command evidence SHOULD be captured by the tool or wrapper that ran the command and referenced by path, digest, run identifier, or other durable locator. A multi-line pasted transcript is the expected shape for command evidence and needs no summary line on the `Observed evidence:` field line itself.

For post-cutover child plans governed by `agent_workflows/ipd_lint.py::exec_evidence_applies`, `pre-transition` validation enforces structural concreteness via `agent_workflows/ipd_schema.py::validation_evidence_error` (`IPD-S410`): `Observed evidence:` (together with any optional `Evidence binding:` / `Evidence ID:` / `Evidence ref:` field) MUST reject placeholder tokens, bare confirmation words, and arbitrary prose lacking a concrete reference (command, exit status or test outcome, commit SHA, repository-relative path, diff, or captured artifact/evidence identifier), and requires the matching `E-*` item to carry a valid action receipt. During `agent_workflows/ipd_lifecycle.py::finalize_precheck`, `agent_workflows/ipd_lifecycle.py::verify_candidate_evidence_bindings` additionally verifies that cited commits resolve in the candidate repository and cited repository-relative paths remain inside the repository root and exist in the candidate checkout or `changed_paths`.

The linter checks presence, state consistency, structural concreteness, and candidate-state binding resolution. Per Section 10.1's hard boundary, it MUST NOT claim that observed evidence is semantically true, complete, relevant, or sufficient.

### 5.5 Checkboxes outside the two checklist sections

Checkboxes outside the execution and validation sections are governed by their section-specific schema. The linter MUST NOT misclassify approval-gate, reviewer, or other permitted checkboxes as `E-*` or `V-*` items. Inside the execution section, every task-list leaf MUST be an `E-*` item. Inside the validation section, every task-list leaf MUST be a `V-*` item.

### 5.6 Allocation watermark (never reuse a deleted suffix)

Pre-approval deletion of the current highest `E-*` item and its untouched pending `V-*` skeleton is permitted (Section 6.1). Without a persistent record, the remaining document would not reveal that the deleted suffix was ever used, and a later `sync` could reuse it, violating stable and monotonically increasing identity.

To prevent reuse, each IPD records an allocation watermark (`highest_e_allocated`, replacing the quoted legacy `- Highest E allocated: NN` bullet) in `.aw/records/meta/<id6>.jsonl`, maintained by `aw ipd sync`:

- `NN` is the largest numeric suffix EVER assigned to an `E-*` item in this IPD, whether or not that item still exists.
- The field is REQUIRED once any `E-*` item has been assigned; before the first `E-*` is assigned it MAY be `00` or absent (the schema fixes which; the recommended initial value is `00`).
- `aw ipd sync` MUST allocate the next suffix as `Highest E allocated + 1` and MUST then advance `Highest E allocated` to the newly allocated value. It MUST NOT decrease the watermark.
- The watermark MUST be greater than or equal to the largest `E-*` suffix currently present in the document; a watermark smaller than a present `E-*` suffix is an error.
- Deleting the current highest `E-*` item MUST NOT decrease the watermark; the tombstone survives as the watermark value.

The watermark is the chosen lightweight persistent mechanism (an explicit per-IPD tombstone), preferred over per-item tombstone rows because it adds one metadata field rather than retaining dead checklist rows. The canonical schema owns the field definition, `artifact_meta` stores it, `aw ipd sync` maintains it, and Section 16.2 tests deleting the highest item and then adding another to confirm no reuse.

## 6. Tool-assisted authoring

The `aw ipd` command group SHOULD provide separate, explicit operations:

- `aw ipd scaffold`: create a new conformant IPD skeleton from the canonical schema and template;
- `aw ipd sync`: assign IDs to new execution leaves, maintain the allocation watermark, add missing pending validation skeletons, and report inconsistencies without changing existing stable IDs;
- `aw ipd lint`: perform read-only deterministic checks.

### 6.1 Synchronization safety

`aw ipd sync` MUST be non-destructive by default:

- It MUST preserve every existing `E-*` and `V-*` identifier.
- It MUST preserve nonempty `Required evidence:`, `Observed evidence:`, notes, results, and checkbox state.
- It MUST NOT reorder user-authored actions or validation rows unless an explicit safe formatting operation is separately requested.
- It MAY remove a pending `V-*` row automatically only when its matching `E-*` was removed before approval and the validation row contains no observed evidence, nonpending result, or manual content. Removing the row MUST NOT decrease the allocation watermark (Section 5.6).
- It MUST refuse destructive synchronization after execution has begun.
- If an approved or executing plan requires structural changes, the tool MUST stop and require the plan's existing amendment/re-review workflow, recording the transition in `.aw/records/meta/<id6>.jsonl` via `aw ipd set`.

Authors MAY write action text manually. They SHOULD use `aw ipd sync` rather than hand-assigning identifiers or copying validation skeletons.

### 6.2 Writing-command safety contract

`aw ipd scaffold` and `aw ipd sync` are the only `aw ipd` operations that write files (`aw ipd lint` is read-only, Section 10). Both MUST follow this safety contract, defined here rather than in implementation discovery:

- Default behavior is preview/dry-run: the command prints the diff or the file it WOULD write and makes no filesystem change unless `--apply` (or the repository's established apply flag) is passed explicitly. This mirrors the repository's existing write-tool precedent (dry-run by default, explicit `--apply`).
- `aw ipd scaffold` MUST enforce that every scaffolded plan carries `Set`/`Order` metadata and that the destination path (derived or explicit `--path`) follows the canonical clustering grammar (`YYYYMMDD-<setid>-NN-<id6>-<slug>.ipd.md`) unless `--legacy-name` is passed.
- `aw ipd scaffold` MUST refuse to overwrite an existing path unless an explicit overwrite flag is passed; the default is refusal with an actionable diagnostic.
- Writes MUST be atomic or recoverable (for example write-to-temp-then-rename), so an interrupted apply never leaves a partially written IPD.
- `aw ipd sync` MUST preserve all authored content per Section 6.1 and MUST refuse to write after execution has begun (Section 6.1), directing the author to the amendment/re-review workflow.
- Both commands MUST emit actionable diagnostics and use the exit-code contract of Section 10 (`0` success, `1` a refusal or conformance problem the caller must fix, `2` invocation/internal failure); an internal failure MUST NOT be reported as a successful write.

The canonical schema and Order 03 own the exact flag spellings; the behavior above is fixed by this specification and is tested (Section 16.2).

## 7. Blocking-question grammar

Every question under `## Open questions` MUST be represented by an H3 and structured fields:

```markdown
### OQ-01: <question>

- Blocking: yes
- Status: open
- Owner: <person, role, agent, event, or none>
- Resolution or deferral rationale:
```

Allowed values are:

- `Blocking:`: `yes` or `no`;
- `Status:`: `open`, `resolved`, or `deferred`.

State rules:

- `Blocking: yes` and `Status: open` is rejected at EVERY checkpoint, including `author` and `review-finalize`. AMENDED 2026-09-08 (askme): this rule previously read "permitted during authoring and review but rejected at `pre-execution`", and the narrower version was measured insufficient. Because `check_open_questions` is called unconditionally while `check_checkpoint` is not, a DEFAULT `aw ipd lint` reported `conforming` for a plan carrying `Blocking: yes` / `Status: open`, so an agent could author a plan, hand it to a human, and report completion with its load-bearing question never asked. Permitting the state during authoring assumed the question would be asked before `pre-execution`; nothing enforced that, and nothing recorded whether it had happened. The question is the author's to ASK (`/askme`), so the state is now refused wherever it is seen. Refusal names the remedy: ask and record (`Status: resolved` plus a rationale), or, if it does not actually block, set `Blocking: no`. NOTE the scope: only `Blocking: yes` is refused. A `Blocking: no` open question stays legal at every checkpoint, per the rule below, because that is the normal state of a plan in progress (measured 2026-09-08: 66 of 103 pending plans carried one, against 14 carrying a blocking one).
- `Blocking: yes` and `Status: deferred` is invalid.
- `Status: resolved` requires a nonempty `Resolution or deferral rationale:`.
- `Status: deferred` requires `Blocking: no`, a nonempty owner or trigger, and a nonempty rationale.
- `Status: open` with `Blocking: no` MAY remain at execution start if the semantic reviewer confirms that it cannot alter correctness, security, scope, architecture, acceptance criteria, or any current `E-*` or `V-*` item.

The linter checks the declared fields and their consistency. The semantic reviewer decides whether the author's `Blocking:` classification is credible.

If there are no open questions, the section MUST contain one canonical non-question marker defined by the schema, rather than a fabricated `OQ-*` entry.

## 8. Plan-size warning and cohesion exception

The version 1 default warning thresholds are:

- more than 5 task-group H3 sections inside the execution checklist; or
- more than 18 executable `E-*` leaves.

Exceeding either threshold does not automatically invalidate the plan. It requires a size assessment in `## Approval and execution gate`:

```markdown
- Size assessment: standard
- Cohesion rationale: not required
```

Allowed size assessments are:

- `standard`: neither threshold is exceeded;
- `exception`: a threshold is exceeded and the plan remains cohesive enough to keep intact.

For `exception`, `Cohesion rationale:` MUST contain a substantive one-sentence explanation. The linter emits a warning for the exceeded threshold and an error if the required exception rationale is missing or inconsistent. Semantic review determines whether the rationale is adequate or whether the work should become an orchestrated Set.

The thresholds are warnings and review triggers, not targets. Authors MUST NOT pad a small plan to approach them or split a cohesive plan merely to avoid them.

### 8.1 Per-E-item density heuristic (advisory)

In addition to the count-based structural thresholds above, the linter evaluates each `E-*` item using a deterministic density heuristic (`IPD-Z602`) that flags action text appearing to bundle multiple independent deliverables or test-surfaces.

The heuristic evaluates whether each E-item addresses exactly **one concern** and is **executable in one focused pass** (aligned with the canonical definition in `plan-review.md` and `review-rubric.md`). It detects signals such as explicit multi-part deliverable enumerations, multiple independent test-surfaces across subsystems, or chained coordinate conjunctions joining distinct major deliverables.

This signal is strictly ADVISORY:
- It produces an informational diagnostic (`IPD-Z602`) surfaced through `aw ipd lint` output and `--agent` result records.
- It does NOT fail structural conformance or gate lifecycle transitions (a structurally-valid plan with an advisory retains `conforming` disposition and exit code 0).
- Semantic reviewers and authors use the advisory alongside the review rubric (`.aw/system/workflows/plan-review/steps/r4-engineering.md`, `.aw/system/workflows/plan-review/steps/r6-decomposition.md#Shared grouping rule`) to compare keeping, reorganizing `E-*` items inside one IPD, or splitting into child IPDs (an advisory never forces a child-plan split on its own).

### 8.2 Followability guidance (advisory, `IPD-Z603`)

Added 2026-11-08 (research `22weq-nix66`; maintainer ruling 2026-11-08: "We don't want overly large and complex plans. ... We want agents to make plans that obtuse and not-too-smart agents won't mess up when they can't hold too much in their head."). A plan must be followable by a modest executor. The linter gives ADVISORY guidance toward that, measured from 425 runner execute turns of this repository: plans with at most 5 E-items finished cleanly on the first attempt 62 to 66% of the time and plans with 8 or more 40%; a typical clean E-item changed about one file.

For a child plan dated 2026-11-08 or later, `IPD-Z603` advises when:

- the plan holds more than 5 E-items;
- the plan declares more than 8 work Scope-Paths entries (the plan's own `.ipd.md` file and amended `.spec.md` files are not counted);
- one E-item names more than 8 distinct concrete units (backticked `module.symbol` references and file paths, including paths inside a quoted command): one item should be one step, not a list;
- a V-item's Required evidence asks only for a suite-level pass (it mentions the suite, names no concrete unit, and asks for no diff, listing, per-item output, before/after comparison or demonstrated behavior). A suite line beside specific evidence is fine. This signal is a heuristic: measured on 9,024 V-items it fired on 66, about 70% of them correctly.

These are guidance, NOT caps. `IPD-Z603` never changes a disposition, an exit status or a lifecycle gate, and the existing Section 8 thresholds and `Size assessment` mechanism are unchanged. Orchestrator plans are exempt (their items are one CONFIRM check per child). During review, counts scale scrutiny (at 8+ `E-*` items or 13+ work `Scope-Paths`, compare a concrete alternative and document how omission, coordination, and recovery risks are contained) rather than forcing a child-plan split (research `32sum-ken83`). The thresholds should be re-measured after more runner history accumulates.

## 9. Lint checkpoints and lifecycle state

### 9.1 Persisted status versus lint checkpoint

The plan's persisted `Status:` and the linter's checkpoint are distinct concepts. `Status:` records the repository lifecycle state. A lint checkpoint specifies the transition or review boundary being evaluated.

The persisted readiness vocabulary is the repository's existing vocabulary (authoritative source: `agent_workflows/plans.py`; DECISIONS D52 and D65) and MUST be preserved unless a separate migration decision changes it. The recognized values are:

- pre-terminal (file lives in `.agents/plans/pending/`): `draft`, `to-review`, `reviewed`, `approved`, `auto-approved`;
- terminal (file lives in the matching directory; `Status` mirrors the directory): `executed`, `superseded`, `not-executed` (`done` is an accepted alias for `executed`);
- standing: `reusable`.

`auto-approved` is a real, supported value (D65): a sibling of `approved` at the ready-to-execute tier that records an automated checker (not a human) clearing a low-complexity mechanical corrective; it is NOT human approval. The schema and linter MUST recognize it. The metadata log (`.aw/records/meta/<id6>.jsonl`, mirrored in front matter, Section 4.4) carries these values in `status`, which is the single source of truth for readiness; the orchestrator exception is that `plan_role: orchestrator` uses `Order: 0` while children use `Order >= 1`.

The required lint checkpoints are:

- `author`: structural validity while drafting;
- `review-finalize`: readiness to leave review;
- `pre-execution`: readiness to begin execution;
- `pre-transition`: readiness to perform the terminal lifecycle transaction;
- `post-transition`: correctness after that transaction.

The canonical schema MUST map every supported persisted status and directory to the checks safe to run automatically. The implementation MUST preserve the repository's existing status vocabulary unless a separate migration decision changes it.

`aw ipd lint FILE` MAY infer a conservative default check from front matter and path, but it MUST NOT infer that a transition gate is being requested. Gatekeeping calls MUST specify the checkpoint explicitly:

```bash
aw ipd lint --phase pre-execution FILE
aw ipd lint --phase pre-transition FILE
aw ipd lint --phase post-transition FILE
```

An incompatible `Status:`, directory, kind, and requested phase combination MUST be an error.

### 9.2 State rules by checkpoint

| Checkpoint | Minimum state requirements |
|---|---|
| `author` | Required structure is present; IDs and mappings are valid for all authored items; execution may remain `pending`; validation results remain `pending`; placeholders are allowed only where the schema explicitly permits them during drafting; no `Blocking: yes` question is `open` (amended 2026-09-08, askme; see Section 7). |
| `review-finalize` | No structural placeholders remain; every action has an observable expected outcome; every validation row has nonplaceholder required evidence; the size assessment is consistent; structural question fields are valid; no `Blocking: yes` question is `open` (amended 2026-09-08, askme; see Section 7). Semantic adequacy is reviewed separately. |
| `pre-execution` | `review-finalize` passes; no declared blocking question remains unresolved; the persisted lifecycle state authorizes execution; no action has an illegal pre-execution state; a `Scope-Paths` value is present (Section 4.5) - a plan with NO `Scope-Paths` field is a blocking error, a `Scope-Paths: grandfathered` marker is advisory-satisfied (non-blocking), and a real allowlist is validated against the Section 4.5 grammar (malformed is a blocking error); `Priority` and `Work-Kind` values are present - a plan missing either field or carrying an unresolved scaffold placeholder is a blocking error, while `grandfathered` is advisory-satisfied (non-blocking) and valid vocabulary values pass. This same `Scope-Paths`, `Priority`, and `Work-Kind` requirement also applies to any plan whose persisted `Status` is at the ready-to-execute tier (`approved`/`auto-approved`), so an approved plan cannot slip through without them. |
| `pre-transition` | Every current `E-*` is checked with `Execution state: performed`; every `V-*` is checked with `Result: pass`; every `Observed evidence:` is nonempty; for post-cutover child plans where `agent_workflows/ipd_lint.py::exec_evidence_applies` is true, every `E-*` carries a valid `Action receipt:` (or `Artifact binding:`) (`IPD-S409`), every `V-*` carries structurally concrete `Observed evidence:` (or optional `Evidence binding:` / `Evidence ID:` / `Evidence ref:`) bound to a valid matching `E-*` receipt (`IPD-S410`), and `agent_workflows/ipd_lifecycle.py::finalize_precheck` verifies candidate-state commit and repository-relative path bindings (`agent_workflows/ipd_lifecycle.py::verify_candidate_evidence_bindings`); no unresolved blocking condition remains; the plan is not already in a terminal directory or status. |
| `post-transition` | `pre-transition` evidence remains valid; terminal status, workflow-history entry, terminal directory, and lifecycle commit agree under repository conventions. |

An item that becomes unnecessary MUST be removed or superseded through the plan's amendment and re-review process. The executor MUST NOT call an incomplete item “unreachable” to pass `pre-transition`.

## 10. Deterministic linter contract

`aw ipd lint` MUST make no model calls, require no network access, and perform no writes.

For a new or migrated IPD, it MUST check at least:

1. front matter parses and required fields have allowed values;
2. plan kind selects a known schema;
3. required H2 headings occur exactly once and in canonical order;
4. optional headings occur only where permitted;
5. the execution heading is the next H2 after `## Goal`;
6. the validation heading is the H2 immediately before `## Approval and execution gate`;
7. execution identifiers and validation identifiers match the grammar and are unique;
8. every `E-*` has exactly one matching `V-*`, and every `V-*` targets its matching `E-*`;
9. task-list items within each checklist section use the correct identifier family;
10. required execution, validation, question, and size-assessment fields exist;
11. checkbox, execution-state, validation-result, and evidence-presence combinations are legal;
12. dependency targets exist, are not self-references, and do not form a detectable cycle;
13. declared question fields and states are structurally consistent for the requested checkpoint;
14. size thresholds and exception fields are consistent, and per-E-item density advisories (`IPD-Z602`) are surfaced advisory-only;
15. persisted status, directory, plan kind, requested checkpoint, and legacy applicability are compatible;
16. terminal status, log event history, directory, and lifecycle-commit metadata agree at `post-transition` to the extent repository state makes them deterministically observable (`IPD-S405`: an executed plan carries an `executed` transition event in `.aw/records/meta/<id6>.jsonl`, read through `artifact_meta.history`);
17. em and en dashes in authored prose are reported as advisory `IPD-C802`, never blocking, with no authoring-date cutover (spec `26suj-qic41` R-07); formerly rule code `IPD-D701` stays retired. Any other Markdown style rules delegated to this command are applied only to authored prose outside code, with front matter values exempted by schema and other explicitly excluded constructs.
18. code citations in authored prose carry a DURABLE ANCHOR (Section 10.2), surfaced advisory-only (`IPD-C801`) and gated on an authoring-date cutover so plans predating the rule are silent.
19. for an orchestrator plan at the `review-finalize` and `pre-execution` checkpoints, that it is ready for review per spec `76hik-sih74` Section 2.5d (`IPD-S408`), evaluating conditions 1 to 3 directly and condition 4 by READING the plan's coverage attestation from `.aw/records/meta/<id6>.jsonl` (spec `76hik-sih74` 2.5e, spec `45xew-rij49` 4.4), never by asking a model. An absent coverage record, or one whose fingerprint does not match the current text, is an error that names `aw ipd coverage <id6>` as the remedy. Because the event log is tracked, the result is the same on every clone and in CI. At the `author` checkpoint the rule is advisory only, so a plan being written is not refused for children not yet written.
20. that coverage fields (`coverage`, `coverage_fingerprint`) are either wholly absent or written by an `op: coverage` event (`aw ipd coverage <id6>`) in `.aw/records/meta/<id6>.jsonl` (`IPD-M112`), at every checkpoint, as an error (replacing the quoted legacy `- Coverage:` bullet plus `## Workflow history` attestation; an incomplete or unattested record is a defect at any stage, unlike a missing child).
21. that a plan at `reviewed` or ready-to-execute status (`approved`/`auto-approved`) carries a non-empty `readiness` value written by a gate `review` event via `aw meta log-review` (`IPD-M113`), at every checkpoint, as an error (a plan claiming review cleared it or ready to execute must carry the review's readiness output; absences must be resolved by running `/plan-review`).
22. that a plan carrying `pipeline: quick` satisfies all eight mechanical admission rules of spec `96kuv-bif43` Section 3.2 evaluated on the plan's current text, metadata state, and unified open questions (`agent_workflows/quick_pipeline.py::evaluate_plan_admission`, invoked by `ipd_lint.check_quick_pipeline_fallback`). Each post-creation violation MUST be emitted strictly as a non-blocking advisory (`IPD-M114`) in `LintResult.advisories` (included in `_ALWAYS_VISIBLE_ADVISORY_CODES` so default human output displays it without `--detail`), naming the violated rule and stating that the plan will take the standard pipeline. `IPD-M114` MUST NOT change the lint disposition to `error`, and it leaves every pre-existing standard lint rule (such as `IPD-Q501` for an open blocking question) unchanged.
23. at `pre-transition` for plans where `agent_workflows/ipd_lint.py::exec_evidence_applies` is true (gated on `agent_workflows/ipd_lint.py::EXEC_EVIDENCE_CUTOVER_DATE`, exempting orchestrator plans, plans dated strictly before the cutover date, and undated fixtures without a parseable `YYYY-MM-DD` date): (a) every `E-*` row carries a valid `Action receipt:` or `Artifact binding:` validated by `agent_workflows/ipd_schema.py::execution_receipt_error`, emitting `IPD-S409` on failure; and (b) every `V-*` row carries structurally concrete `Observed evidence:` (optionally supplemented by `Evidence binding:`, `Evidence ID:`, or `Evidence ref:`) bound to a valid matching `E-*` receipt and validated by `agent_workflows/ipd_schema.py::validation_evidence_error`, emitting `IPD-S410` on failure. In addition, `agent_workflows/ipd_lifecycle.py::finalize_precheck` invokes `agent_workflows/ipd_lifecycle.py::verify_candidate_evidence_bindings` (using the same `exec_evidence_applies` gate and `agent_workflows/ipd_schema.py::parse_action_receipt_tokens` parser) to reject unresolved commits and missing or repository-escaping paths with retryable `IPD-S409` (`E-*`) and `IPD-S410` (`V-*`) findings while preserving Section 10.1's hard boundary (structural concreteness and candidate-state binding, never semantic truth).

Rule 19 is the one orchestrator-specific REFUSAL this command applies beyond `IPD-S407`. It does not change what `pre-transition` requires of an orchestrator (spec `95mon-hep29` R-5 and R-12 point 3): `plan_role`-parity (quoted legacy `Kind`-parity) at `pre-transition` is unchanged. The check is the shared function, not a second implementation, so `aw ipd lint`, `aw check plans` and `aw ipd set` report identical findings for the same plan.

The linter MAY detect exact prohibited lifecycle commands or reserved markers inside the execution checklist, but it MUST NOT claim semantic certainty that arbitrary prose does or does not describe a lifecycle transition. The template excludes terminal transition from the execution list; semantic review enforces the general prohibition.

Diagnostics SHOULD use stable rule codes and include file and source location, for example:

```text
path/to/plan.md:84:1 IPD-E201 duplicate execution id E-04
```

Recommended exit behavior:

- `0`: no errors; warnings may be present;
- `1`: one or more conformance errors;
- `2`: invocation, parser, schema-loading, or internal-tool failure.

The tool MUST distinguish a conforming result from inability to run. An internal failure MUST never be reported as a passing lint.

### 10.1 Hard boundary

A passing lint means only that the document conforms to the modeled structural and state contract for the requested checkpoint. It does not establish:

- semantic coverage;
- correctness or safety of proposed changes;
- whether an action is meaningfully atomic;
- truth, relevance, independence, or sufficiency of observed evidence;
- correctness of blocking/nonblocking classification;
- successful execution outside deterministically observable repository state.

### 10.2 Code-citation anchors (a citation MUST name something that survives to execution)

An IPD cites code so that a LATER reader (a reviewer, and above all an executor) can find the construct the author was describing. A bare `file:line` reference cannot serve that purpose, because it is true only at the instant it is written and an IPD is deliberately read long after that instant: a plan is authored, reviewed, approved, and then executed days later, while other agents commit to the same files in a shared checkout.

THE FAILURE MODE IS SILENT MISDIRECTION, NOT A DANGLING POINTER, AND THAT IS WHY THE RULE KEYS ON FORM AND NOT ON RESOLVABILITY. A drifted line number almost never points at nothing; it points at OTHER, VALID, PLAUSIBLE-LOOKING code. A reference that dangles announces itself and costs a reader one search. A reference that has DRIFTED announces nothing, so the reader studies the wrong construct, believes the plan described it, and reasons onward from a false premise. Measured on plan `42zuv-wuv57` in this repository: every core code anchor it carried had drifted before it executed; one landed on a dictionary initialization instead of the branch it described, and another landed on a blank line. Scanning the same corpus for PROVABLY dead citations (file gone, or line past end of file) found almost none, which is the symptom restated rather than reassurance: an offset stays syntactically valid while becoming semantically wrong.

REVIEW IS NOT THE REMEDY, which is why this is a contract rule rather than a reviewer instruction. `42zuv-wuv57` was reviewed twice and its history records that every line number in it was measured at HEAD. That record was TRUE when written. No amount of verification can preserve a reference type that expires by construction.

Therefore an IPD citing a location in code MUST anchor it durably, in this order of preference:

- (a) a SYMBOL PATH: `module.function`, `Class.method`, a rule-registry row named by its rule id, a dict key, a module-level constant. A symbol survives insertion, deletion, reflow, and a file move.
- (b) a QUOTED CONTENT STRING unique enough to locate by search, for a construct with no symbol of its own. For a branch, cite the literal it emits (for example, the branch whose message contains `different type`).
- (c) a LINE NUMBER only as a trailing convenience APPENDED to (a) or (b), never as the sole anchor. `check_engine.check_collisions` (`check_engine.py:897-905`) is conforming; `check_engine.py:897-905` alone is not.

THE ONE LEGITIMATE EXCEPTION, stated so the rule is not read as absolute: a citation whose SUBJECT IS THE LINE ITSELF is correctly a line number. A lint diagnostic's reported position, a traceback frame, and a diff hunk quoted as evidence are all reporting an offset as the FACT AT ISSUE rather than using it as a pointer to a construct. The same applies to a point-in-time findings report about a tree at a known commit, which is consumed in the sitting it is written in.

ENFORCEMENT IS ADVISORY-ONLY AND DATE-GATED, deliberately. Any check on citation FORM is a heuristic over prose, so it will produce false positives (prose that legitimately mentions an offset, a quoted diagnostic). A gate that false-positives trains authors to bypass it, so the linter surfaces this as an `info` advisory (`IPD-C801`) that never changes the conformance disposition or the process exit status. It is additionally suppressed for any plan whose creation or filename date precedes the rule's cutover, so it reports on plans being AUTHORED rather than on a corpus nobody is editing; a plan with no parseable date is treated as pre-cutover, because the missing-date complaint is already owned by `IPD-M101` and this rule must not invent a second consequence for it. Existing citations are NOT retrofitted: they were true when written, and rewriting them across in-flight plans would risk corrupting evidence in work being executed. The correct posture toward an older plan's offset is to treat it as a HINT and locate the construct by symbol or by searching for the quoted message.

THE ANCHOR MUST ACCOMPANY THE CITATION IN PROXIMITY AND WITHIN ITS LOGICAL UNIT (amended 2026-10-01, Set 60cux-muf15 56boy-yiv11). Judging citations against whole physical lines caused detector blindness: long lines in post-cutover plans (median 580 characters, >80% over 300) almost always contained an unrelated backticked token far away, causing the original rule to flag none of the post-cutover citations (0% flag rate; measured as 0 of 247 at authoring, 0 of 331 at review, and 0 of 422 at execution). Stratifying the pre-cutover corpus demonstrated the length confound, with flag rate dropping monotonically from 91% (<100 chars) to 65% (100-299), 41% (300-599), and 21-22% (600+ chars). To restore discrimination, an anchor must appear within the citation's logical unit (a bullet plus its continuation lines, with table rows judged cell by cell) and within a proximity window (default 80 characters, `CITATION_ANCHOR_PROXIMITY_WINDOW`).

THE ADVISORY TIER IS A MEASURED FINAL POSITION, NOT A PROVISIONAL ONE, AND PROMOTION TO A GATING SEVERITY IS REFUSED. Backlog `60cux-muf15` asked whether to promote `IPD-C801` to a gate if its post-cutover false-positive rate proved low. That question was answered with a measured refusal for two reasons. First, a rule that flags nothing has an undefined rather than a low false-positive rate, so promoting the uncorrected rule would have shipped an unjustified, inert gate. Second, even with the corrected detector discriminating at ~30% flag rate, a form heuristic over prose carries an accepted residual false positive by construction (roughly 4-5% of flags are pasted diagnostic output like `file:NNN:<code>` where the line is the subject, matching the legitimate exception above). As established by precedent (`check.setid-collision`) and documented in backlog `68yig-zar56`, promoting a form heuristic with known false positives to a gating severity trains authors to bypass checks. The `info` advisory tier is therefore the durable contract position.

EXISTENCE CHECK AND TECHNICAL-ARTIFACT SCOPE (amended 2026-12-21, Set `revsteps2` `79rov-coh11` E-05, per specification `34var-nim29` Section 11.3 and Section 17.2). Four rules apply across the repository:

1. Line numbers are hints in every technical artifact, never authority.
2. The `IPD-C801` form check stays advisory-only (`info` severity) and never blocks a plan.
3. Existing citations are not rewritten.
4. The advisory `aw check citations` resolver specified in `34var-nim29` Section 11.2 (`agent_workflows/citation_resolver.py`, rule `check.citation-unresolved`) is the existence check for durable citations. It verifies targets at the current commit, reports unresolved citations as `info` advisories, and never blocks a plan (`34var-nim29` MD-10).

## 11. Lifecycle gate and terminal transaction

At execution START, the authoritative single-IPD entry `aw ipd begin <plan> --actor <agent/model>` runs the `pre-execution` gate and, on conformance, freezes the plan's requirements and `Scope-Paths` and writes a LOCAL, gitignored execution-start receipt under `.aw/state/ipd-lifecycle/<id6>.receipt.json` binding `{plan Id, plan content digest, frozen requirement/scope digest, base HEAD, actor/model, timestamp}`. The receipt is the durable, independently-inspectable proof that the approved plan and its scope passed the gate at a specific base HEAD; it is fail-closed (any non-conforming/unrunnable gate, an unversioned/ambiguous base HEAD, an uncommitted change to a path INSIDE the plan's frozen `Scope-Paths`, a missing actor, or an interrupted write leaves NO valid receipt and therefore NO execution authority), atomic, and resumable. The baseline dirty-check is PATH-OVERLAP-scoped, not whole-tree (the same OQ-01 path-overlap rule that governs receipt lifetime): `begin` refuses only when uncommitted work touches the plan's own `Scope-Paths`; uncommitted work on DISJOINT paths is allowed so a concurrent multi-agent workflow (one agent executing while others edit unrelated paths) is not thrashed. It PERSISTS across unrelated intervening commits and is invalidated only by an intervening commit that touched a path inside the plan's `Scope-Paths` (that path-overlap collision check is enforced by the finalize transaction, not by `begin`) or by a change to the plan's frozen contract: the frozen `Scope-Paths` plus each E/V item's whole action block (re-keyed from `plan_content_digest` onto `frozen_region_digest` by `49tov-xit60`, and widened from opening-line extraction to the whole action block by `67vev-yaj13` `57mod-vak74`; accepted one-time receipt invalidation noted), excluding checkbox marks, indented sub-fields, execution/validation state and workflow history. The receipt mutates no tracked file and is never committed.

FINALIZING WITHOUT A RECEIPT (legacyfin `60vux-heg35`). When no receipt exists and the plan is not already finalized, finalize does not refuse unconditionally; it distinguishes whether `aw ipd begin` was AVAILABLE when the plan was approved, using the repository's stamped `ipd_begin_receipt` cutover in `.aw/config/project.json` (`config.plan_predates_cutover`, fail closed when no cutover resolves):

- LEGACY (the plan's approval commit predates the cutover): finalize derives the baseline from git, namely the oldest commit (tracing renames) whose version of the plan has status `approved` (via `artifact_meta.read_at`), builds an IN-MEMORY receipt from that commit's plan text with the same pure helpers `begin` uses, and proceeds with no flag. The receipt is never written to disk. The result carries a NOTICE (human stderr; `IPD-FINALIZE-NO-RECEIPT` warning diagnostic in agent/JSON output) and the terminal transition event names the commit used.
- SKIPPED (approved on or after the cutover): finalize refuses, names `aw ipd begin` as the corrective step, and offers `--without-receipt REASON`. With a non-empty reason it proceeds on the same git-derived baseline and records the reason in the history entry; an empty reason is refused.
- UNDERIVABLE (git finds no approved version): refuses in both cases and names `--without-receipt REASON --base COMMIT`; `--base` replaces the derived commit.

The scope audit, currency check and every other finalize gate run unchanged against the derived baseline. STATED LIMIT: the real receipt froze the base at execution start, which follows approval, so work committed between approval and the real start is attributed to the plan, and work done before approval escapes the scope audit; the recorded commit lets a reviewer judge that. `aw commit <plan>` and `aw test <id6>` warn on stderr (exit code unchanged) when an approved, non-legacy plan has no receipt, which is where skipping `begin` can still be corrected.

Terminal `status` change, metadata-log event append, file move, and lifecycle commit MUST NOT be `E-*` or `V-*` items whose completion is required before transition.

The executor MUST run `aw ipd lint --phase pre-transition FILE` (performed automatically inside `aw ipd finalize`). Only after it exits `0` may `aw ipd finalize <plan> --actor <agent/model> --message <summary> --apply` perform the terminal transaction:

1. append the attributed `transition` (`-> executed`) and finalize scope fields (`scope_result`, `out_of_scope_paths`, `widened_paths`) to `.aw/records/meta/<id6>.jsonl`;
2. update the front-matter `status` mirror to `executed`;
3. move the IPD to its required terminal directory (`.aw/records/plans/executed/`);
4. create the required path-scoped lifecycle commit;
5. run `aw ipd lint --phase post-transition MOVED_FILE`;
6. report the lifecycle commit identifier and any post-transition failure.

The transaction SHOULD be implemented so that failure before commit leaves an observable, recoverable state. The workflow MUST NOT report successful terminal transition if the post-transition check fails.

## 12. Review integration and enforcement

Once `aw ipd lint` exists, `plan-review`, `plan-review-long`, and the authoritative execution/lifecycle enforcement path (Section 12.1) MUST invoke it at their applicable checkpoints. They MUST NOT replace invocation with a prose instruction to “apply the same checks.”

- Structural preflight runs before semantic review.
- A structural error becomes a distinct structural finding and MUST be repaired before semantic review can produce a passing verdict.
- After review edits, `review-finalize` lint runs again.
- Execution fails closed if `pre-execution` lint cannot run or returns nonzero.
- Terminal transition fails closed if `pre-transition` lint cannot run or returns nonzero.
- Post-transition failure is reported as incomplete lifecycle finalization and MUST be repaired; it is not silently treated as success.

During the bootstrap implementation that creates the tool, the implementation IPD MAY use an explicit manual preflight. That exception ends when the linter is available. The review record MUST say `machine preflight unavailable: bootstrap` rather than imply machine verification occurred.

Pre-commit or CI integration MAY be deferred from version 1, provided all authoritative review, execution, and transition workflows invoke the linter unconditionally. Repository hook integration remains recommended defense in depth.

### 12.1 The authoritative execution and lifecycle enforcement path

Repository fact verified on 2026-08-02: there is NO authoritative general IPD execution or pre-transition workflow in `.agents/workflows/`. `verify-execution` is POST-execution only (it cross-checks an already-executed plan and never gates `pre-execution` or `pre-transition`). Therefore an "execution/lifecycle workflow docs" reference cannot be satisfied by an existing file, and the design MUST create the missing authoritative path rather than point at nothing.

Decision: the implementation Set creates a new authoritative execution-and-transition workflow document, `.agents/workflows/ipd-lifecycle/ipd-lifecycle.md` (with a sibling `README.md`), owned by Order 05. It is the single authoritative entry point for beginning execution of an approved IPD and for performing the terminal lifecycle transaction. Its exact lint checkpoints are:

- at execution start, it MUST run `aw ipd lint --phase pre-execution FILE`; execution proceeds only on exit `0`;
- at the terminal transaction, it MUST run `aw ipd lint --phase pre-transition FILE`, perform the Section 11 transaction only on exit `0`, then run `aw ipd lint --phase post-transition MOVED_FILE`.

Fail-closed rules for this path:

- exit `1` (conformance error) blocks the transition and is surfaced as a structural finding to repair; the workflow MUST NOT proceed;
- exit `2` (invocation/parser/internal failure) blocks the transition and MUST NOT be treated as a pass; the tool being unable to run is a hard stop, not a skip;
- before the lifecycle commit, a failure leaves the plan in its pre-transition directory and status with no partial move (recoverable by re-running after repair);
- after the lifecycle commit, a failing `post-transition` check is reported as incomplete lifecycle finalization and repaired with a corrective follow-up; it is never reported as a successful transition.

The only permitted exception is the labeled bootstrap exception (`machine preflight unavailable: bootstrap`) that applies solely while this implementation Set is creating the tool, and it ends when `aw ipd lint` exists. Section 15 lists this workflow as a required implementation component and Order 05 names the exact file to create; Section 16.3 and 16.5 test the fail-closed behavior for exit `1` and exit `2` and the full `post-transition` consistency check.

## 13. Rollout and legacy behavior

### 13.1 New and existing nonterminal plans

- Every IPD created after adoption MUST use the new schema.
- Existing nonterminal IPDs MUST be migrated, re-authored, or explicitly quarantined (Section 13.3) before authoritative review or execution under the new convention.
- Repository-wide lint SHOULD target new and migrated nonterminal IPDs and MUST report quarantined plans explicitly (Section 13.3), never silently skipping them or calling them conforming.
- The already drafted, uncommitted research-org IPD Set is re-authored after this IPD-system Set lands, consistent with the maintainer's IPD-system-first sequencing decision. During this bootstrap it is explicitly quarantined (Section 13.3), not migrated in place, because it is deliberately not being pursued in its current shape and will be re-authored to the new schema immediately after this Set. Its bootstrap disposition is therefore `quarantined` with reason "pending re-authoring to the new schema after the IPD-system Set", owner "the IPD-system Set follow-up", and follow-up condition "re-author to the new schema".

### 13.2 Grandfathered terminal plans

Existing terminal IPDs are not retrofitted. Repository-wide lint skips them unless explicitly requested.

Direct lint of a grandfathered file MUST behave explicitly rather than silently pass:

- without a legacy flag, report `legacy/not evaluated` and a non-passing informational outcome defined by the CLI contract;
- with an explicit legacy option, run only the reduced legacy checks defined in the canonical schema;
- with an explicit migration option or after manual migration, run the current schema.

Legacy files MUST NOT be described as conforming to the new contract merely because they were skipped.

### 13.2a Legacy-format nonterminal plans (legacyfin `60vux-heg35`)

A NONTERMINAL plan whose date precedes the repository's stamped `ipd_plan_format` cutover is judged at the `pre-execution`, `pre-transition` and `post-transition` checkpoints by a REDUCED check: the format-only findings are dropped (`IPD-M101` except for `Id`, `Status` and `Date`; the Approval-required clause of `IPD-M104`; `IPD-M103`; `IPD-M106` missing; `IPD-M110`; `IPD-M111`; `IPD-M113`; `IPD-H201`..`IPD-H205`; `IPD-I301`..`IPD-I304`; `IPD-Z601`/`IPD-Z602`; `IPD-N001`), while identity, status validity, the checkpoint state rules, blocking open questions, a declared `Scope-Paths`, and dependency resolution are kept. Every such result carries the advisory `IPD-L001`, so the downgrade is always visible. The `author` and `review-finalize` checkpoints keep the full check, because a plan being authored or reviewed now must meet the current format. A plan dated on or after the cutover, or any plan in a repository with no stamped cutover, gets the full check. No field is written into a legacy plan to satisfy the format: a derived `Author` may be wrong and a tool-written `Readiness` is an unattested review claim. STATED LIMIT: a legacy plan with no E/V leaves passes the pre-transition state rule vacuously; the reduced check proves recorded state, not that the work was itemized.

`aw migrate-layout` stamps both cutovers (`ipd_begin_receipt`, `ipd_plan_format`) at migration time through `config.sync_cutovers_on_install`, which never overwrites an existing date, so every plan the migration brings in is legacy for both rules. The introduction dates registered in `config.KNOWN_FEATURE_CUTOVERS` are 2026-08-24 (`aw ipd begin`, `94f36a10b`) and 2026-10-08 (`IPD-M113`, the newest required format element).

The old pre-cutover bullet format annotated header values in place, and the reduced check reads what those values MEAN (legacyfin `75wun-hin58`): a quoted legacy `- Status:` that LEADS with a recognized status (`approved (2026-09-25; executing)`) is judged as that status, both for `IPD-M104` and for the checkpoint's status rule, and an approval value beside a leading `approved` is accepted; a quoted legacy `- Date:` that leads with a valid ISO calendar date (`2026-09-14 20:10`) satisfies the Date rule. A value that leads with nothing recognizable still refuses. When finalize updates such a legacy plan's status, it records the prior value verbatim (`prior_status`, formerly `- Prior-Status:`). When the repository has NO stamped `ipd_plan_format` cutover and format-only findings fire at a lifecycle checkpoint, lint adds the advisory `IPD-L002` naming the missing cutover and `aw install` as the remedy; finalize's receipt refusal says the same for `ipd_begin_receipt`. Neither changes a disposition.

The finalize scope audit excuses PURE layout-migration renames in `base..HEAD`: a rename git reports at 100% similarity from `.agents/` or `workflow-artifacts/` into `.aw/` is not this plan's work, so it demands no `--scope-reason` and is not an in-scope collision. A moved file whose content also changed falls below 100% and is judged as before. The excused count is recorded as `layout_migration_renames_excused` in the scope audit. After the lifecycle commit, a plans-index finding located on a DIFFERENT plan file (`id-missing`, `id-invalid`, `name-metadata-mismatch`) is reported as a finalize warning and the transaction completes; a stale or missing manifest, a dangling citation, or a finding on the finalized plan itself still leaves the transaction committed-incomplete.

### 13.3 Quarantine of nonterminal plans

Quarantine is a first-class disposition for a nonterminal IPD that is not yet migrated and not being pursued in its current shape, so it must not block adoption yet must never be silently skipped or reported as conforming. Quarantine semantics are defined here and in Order 01 (schema), implemented in Order 02 (linter behavior), and applied in Order 06 (migration).

Representation: quarantine is declared in the plan's metadata log (`.aw/records/meta/<id6>.jsonl`, Section 4.4; replacing the quoted legacy `- Quarantine:` / `- Quarantine owner:` / `- Quarantine follow-up:` bullets) by the `quarantine`, `quarantine_owner`, and `quarantine_follow_up` fields. A plan carrying `quarantine` is a quarantined plan; the three fields are required together (one present without the others is an error).

- Which plans may be quarantined: only nonterminal (pre-terminal) IPDs. A terminal plan is grandfathered (Section 13.2), not quarantined.
- Who authorizes it: the maintainer, or an agent acting under an explicit maintainer decision recorded in `.aw/records/meta/<id6>.jsonl`; the recorded owner names the authorizer or triggering follow-up.
- Location: the plan REMAINS in `.aw/records/plans/pending/` (it is not moved); the metadata log marks it. This avoids inventing a new directory and keeps the plan visible on the board.
- Direct lint behavior (`aw ipd lint FILE` on a quarantined file): report an explicit `quarantined` disposition and a non-passing informational outcome (distinct from both `pass` and `legacy/not evaluated`); do not run the full new-schema conformance checks against it and do not report it as conforming.
- Repository-wide lint behavior: report quarantined plans in a distinct `quarantined` category with their recorded reason; they are neither counted as conforming nor silently dropped. The repository scan MUST distinguish conforming, quarantined, grandfathered, and erroneous plans.
- Outcome classification: `quarantined` is a non-passing informational outcome; it is not `pass`, not a warning, and not a hard error. Repository-wide lint MUST NOT report overall success while treating a quarantined plan as if it conformed, and MUST make the quarantined count visible.
- Recorded fields: `quarantine` (reason), `quarantine_owner` (owner or trigger), `quarantine_follow_up` (the expiry or follow-up condition, for example "re-author to the new schema after the IPD-system Set").

Quarantine MUST NOT be used to pass a plan that should be an error; a structurally broken plan that is being actively pursued is an error, not a quarantine.

## 14. Canonical authored example

```markdown
## Goal

<short goal>

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the
action. That mark is not validation.

### Task group 1: <short title>

- [x] E-01 `<file>` (`<symbol>`): <one observable action>.
  - Depends on: none
  - Expected outcome: <observable result>
  - Execution state: performed

<Project conventions, Findings, Proposed changes, Deferred / out of scope,
Scope check, Required tests / validation, Spec / documentation sync>

## Open questions

No open questions.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a
`V-*` item complete from memory or from the matching execution checkmark.

- [x] V-01 validates E-01
  - Required evidence: <falsifiable evidence criterion>
  - Observed evidence:
    $ python3 -m pytest
    1 passed
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

<approval, execution, pre-transition, and post-transition rules>
```

The canonical no-open-questions marker MUST be defined once in the schema. The example above uses `No open questions.` provisionally.

## 15. Required implementation components

The implementation IPD Set MUST cover:

1. the canonical machine-readable schema and schema tests, including the metadata-block contract (Section 4.4), the allocation watermark (Section 5.6), and quarantine semantics (Section 13.3);
2. ordinary child and orchestrator templates generated from or checked against the schema, with the orchestrator execution checklist immediately after `## Goal`;
3. `ipd-spec` updates and removal of ambiguous “near” language;
4. `aw ipd scaffold` with the writing-command safety contract (Section 6.2);
5. non-destructive `aw ipd sync` with watermark maintenance (Section 5.6) and the writing-command safety contract (Section 6.2);
6. read-only `aw ipd lint` with explicit checkpoints, legacy disposition, and quarantine disposition;
7. the execution/validation state model and stable-ID rules including the allocation watermark;
8. structured open-question and size-exception grammar;
9. lifecycle-gate and post-transition fixes;
10. structural-preflight integration into `plan-review`, `plan-review-long`, `review-rubric`, and the NEW authoritative execution-and-transition workflow `.agents/workflows/ipd-lifecycle/ipd-lifecycle.md` (Section 12.1), which does not exist today and MUST be created;
11. parity tests for embedded and standalone rubric/report-template content, and replacement of the always-loaded structural prose in `agent_workflows/engine.py` `agents_pointer_prose()` (and the regenerated `AGENTS.md`) with a thin pointer;
12. documentation, DECISIONS pointer, and thin `AGENTS.md` pointer;
13. migration or explicit quarantine (Section 13.3) of existing nonterminal IPDs, including the explicit bootstrap quarantine of the research-org Set;
14. dogfooding against this repository's nonterminal IPDs, distinguishing conforming, quarantined, grandfathered, and erroneous plans;
15. tests and fixtures defined in Section 16.

The E-*/V-* convention remains IPD-specific and does not alter the research-org convention directly. The research-org IPD Set is re-authored to this shape after the IPD-system Set lands.

## 16. Required tests and acceptance criteria

The implementation MUST include table-driven fixtures covering at least:

Each case below is mandatory. The implementation IPD Set MUST map each case to an explicit execution (`E-*`) and validation (`V-*`) item; a case MUST NOT be absorbed silently into a broad phrase such as "checkpoint cases" or "full state tests".

### 16.1 Parser, heading, and metadata tests

- conforming ordinary (child) plan;
- conforming orchestrator plan;
- missing required heading;
- duplicate required heading;
- renamed required heading;
- out-of-order required headings;
- an apparent H2 inside a fenced code block;
- an apparent H2 inside an indented code block;
- an apparent H2 inside a block quotation;
- an apparent H2 inside YAML front matter;
- a heading-like or checkbox-like line inside the canonical bullet metadata block treated as metadata, not structure;
- optional heading in an allowed interval (accepted);
- optional heading in a forbidden interval (rejected);
- invalid or unknown plan kind;
- missing plan kind;
- invalid or missing required metadata field;
- duplicate metadata field;
- unknown metadata field for a new IPD;
- an orchestrator with `Order` other than `0`, and a child with `Order: 0` or non-positive `Order`, each rejected;
- an incompatible status/directory/kind/checkpoint combination rejected.

### 16.2 Identifier, watermark, and synchronization tests

- duplicate IDs;
- malformed IDs;
- missing validation mapping;
- duplicate validation mapping;
- orphaned validation mapping (a `V-*` with no matching `E-*`);
- more than 99 syntactically valid IDs;
- reordering without renumbering;
- adding an item assigns the next unused suffix;
- gaps remain stable;
- deleting the highest assigned `E-*` (and its untouched pending `V-*`) then adding a new item assigns a suffix ABOVE the watermark, never reusing the deleted suffix;
- a metadata watermark smaller than a present `E-*` suffix is an error;
- synchronization preserves authored evidence and state;
- destructive synchronization is refused after execution begins;
- removed pending draft item removes only its untouched pending validation skeleton;
- every writing command (`scaffold`, `sync`) defaults to dry-run/preview and writes only under explicit apply;
- `scaffold` refuses to overwrite an existing path without an explicit overwrite flag;
- an interrupted or failed write leaves no partially written IPD (atomic/recoverable).

### 16.3 State-machine and lifecycle tests

- every legal and illegal execution checkbox/state pair;
- every legal and illegal validation checkbox/result/evidence combination;
- every E/V cross-state conflict between a matching pair;
- checkpoint-specific placeholder rules;
- `pre-transition` rejects any nonperformed E, nonpassing V, unchecked V, or empty observed evidence;
- `post-transition` checks full status/history/path/commit consistency after the transaction.

### 16.4 Question and size tests

- open blocking question rejected at EVERY checkpoint (amended 2026-09-08, askme; formerly `pre-execution` only, see Section 7);
- resolved blocking question accepted with rationale;
- deferred blocking question rejected;
- deferred nonblocking question requires owner/trigger and rationale;
- size warning at each threshold boundary (group threshold and leaf threshold);
- missing exception rationale rejected;
- present exception rationale accepted;
- `standard` assessment rejected when a threshold is exceeded.

### 16.5 Status, enforcement, legacy, quarantine, and parity tests

- every supported persisted status is recognized, including `auto-approved`;
- authoritative workflows fail closed on linter exit `1`;
- authoritative workflows fail closed on linter exit `2`;
- linter exit `0`, `1`, and `2` are distinct and never conflated;
- bootstrap-unavailable state is labeled accurately (`machine preflight unavailable: bootstrap`);
- repository scans skip grandfathered terminal files without calling them conforming;
- direct grandfathered-file invocation WITHOUT a legacy option reports explicit `legacy/not evaluated`;
- explicit reduced legacy checking under the legacy option;
- migrated legacy file is checked under the current schema;
- quarantined nonterminal file reports the explicit `quarantined` disposition (not a pass, not silently skipped);
- diagnostics contain a stable rule code, file path, line, and column;
- em and en dashes in authored prose are reported as advisory `IPD-C802`, never blocking (an IPD containing em/en dashes still lints conforming, with no authoring-date cutover, spec `26suj-qic41` R-07); `IPD-D701` stays retired;
- an intentionally desynchronized parity fixture fails, and a missing required dependency (for example `report-template.md`) fails explicitly;
- repository dogfood distinguishes conforming, quarantined, grandfathered, and erroneous plans, and never calls a skipped file conforming.

Acceptance requires all tests to pass, parity checks to pass, and dogfood lint to pass (conforming plans pass; quarantined and grandfathered plans report their explicit dispositions) for the repository's nonterminal IPDs. Semantic review remains a separate acceptance gate.

## 17. Deferred experiment and open implementation details

The controlled authoring/review and execution/false-completion experiment proposed by the research is deferred. Top-execution/bottom-validation remains explicitly provisional and MUST NOT be described as empirically optimal.

The following implementation details may be resolved in the implementation IPD without changing this design:

- exact canonical-schema file path;
- Markdown parsing library;
- precise CLI spelling for legacy and migration options;
- exact mapping from the repository's existing persisted statuses to conservative default lint checks;
- whether pre-commit and CI integration lands in version 1 or a follow-up, provided authoritative workflow invocation is mandatory in version 1.

The following are not open decisions:

- IDs are stable and are never automatically renumbered.
- The allocation watermark records the highest suffix ever assigned and is never decreased, so a deleted suffix is never reused.
- Explicit `--phase` is required at transition gates.
- The linter is read-only and fail-closed in authoritative workflows.
- Plan metadata lives in `.aw/records/meta/<id6>.jsonl` with a two-key `id`/`status` YAML front-matter mirror and `aw-managed` banner (spec `45xew-rij49` 4.1-4.2; replacing the pre-cutover bullet metadata block).
- The authoritative execution-and-transition path is a NEW workflow (`.agents/workflows/ipd-lifecycle/ipd-lifecycle.md`), created by this Set (Section 12.1).
- Quarantine is a metadata-declared, explicitly reported, non-passing disposition (Section 13.3).
- Execution and validation remain separate physical sections in version 1.
- The mutable checklist is never duplicated.
- Semantic review remains mandatory.

## 18. Approval and next step

This specification was APPROVED by the human maintainer on 2026-08-03 ("Approved. Go."), after the independent Codex gpt-5.6 review of the implementation Set and the provenance correction. Prerequisite (a) formal maintainer approval of THIS specification is now satisfied. Prerequisite (b) the implementation Set was independently reviewed (Codex gpt-5.6, 2026-08-03) and approved by the maintainer in the same instruction; execution proceeds in dependency order (Order 01 through 06), pausing only to STOP-and-report on a genuine blocker, out-of-scope decision, or unresolved question. The components to implement are in Section 15.

After the IPD-system Set lands:

1. migrate or re-author applicable nonterminal IPDs;
2. re-author the research-org Set to the new structure;
3. run dogfood lint and semantic review;
4. record adoption in DECISIONS and the relevant documentation;
5. consider the deferred controlled experiment if empirical layout optimization becomes valuable.
